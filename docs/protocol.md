# The file bridge

Sven Co-op's AngelScript API has no sockets, but plugins may read and write
inside `scripts/plugins/store/`. The Python client owns the connection to the
Archipelago server; the plugin and the client talk through two files in

```
<Sven Co-op>/svencoop/scripts/plugins/store/archipelago/
    checkdata.txt   generated, read-only at runtime
    ap_in.txt       client -> game
    ap_out.txt      game -> client
    ap_pending.txt  plugin-owned, survives a map change
    ap_amnesty.txt  plugin-owned, DeathLink amnesty remaining
```

The client polls every 0.2 s, the plugin every 0.25 s, so a check reaches the
server and an item reaches the player in well under a second.

## Design rules

**The client is the source of truth.** That cuts both ways: the plugin must not
make decisions by consulting its cached copy of a client-owned flag. `DEATH` is
reported on every death and the client decides whether it becomes a DeathLink,
because gating in the plugin means a stale snapshot silently swallows deaths with
nothing in either log to explain it. DeathLink amnesty is the one exception, and
only because the death message has to name the remaining allowance at the instant
of the death: the client sends the allowance, the plugin counts it down and tags
the `DEATH` line, and the client still has the final say on whether anything
leaves the lobby.

The plugin holds no state in memory that matters across a map change. On every map load it re-reads `checkdata.txt` and waits for
the next snapshot. A plugin reload, a map change, or a server restart therefore
costs nothing. The two things that genuinely must outlive a map change are small
files alongside the bridge: `ap_pending.txt` (a queued return to the hub) and
`ap_amnesty.txt` (how much DeathLink amnesty is left).

**The snapshot is idempotent, events are not.** `ap_in.txt` is a complete
picture, rewritten whenever it changes and safe to apply any number of times.
Anything that must happen exactly once: a filler item grant, an incoming
DeathLink: cannot live there, because it would fire again on the next map load.
Those ride as sequenced `event=` lines instead.

**Events are acknowledged, not counted.** The plugin acts on an event, writes
`ACK|<seq>` and the client then drops that line from the snapshot. The plugin
does not have to persist a cursor: if it restarts mid-flight, the event is still
in the snapshot and gets applied on the way back up.

**The snapshot is written only when it changes.** Not when `now=` moves on. An
earlier version rewrote it on every poll while anything was pending, so the
plugin reparsed and re-ACKed the entire pending set several times a second. With
the few hundred filler items a finished game releases at once, that saturated the
bridge and starved everything else going through it.

**At most 16 events are in flight at a time.** The rest wait in a backlog and
drain as the game acknowledges what it has. Nothing is dropped. `DEATHLINK` and
`CHAT` bypass the window, because both are time-sensitive and the plugin discards
a DeathLink older than ten seconds.

## `ap_out.txt`: game to client

Append-only. The client keeps a byte cursor and only consumes complete lines, so
a line the plugin is midway through writing is picked up whole on the next poll.
If the file shrinks, the client treats it as a new game session and rewinds.

| Line | Meaning |
| --- | --- |
| `HELLO\|<map>` | plugin started on this map; client replies with a forced snapshot |
| `CHECK\|<location id>` | a location was collected |
| `COMPLETE\|<chapter key>` | a mission was finished |
| `GOAL\|<chapter key>` | a finale fell, or `suspension` for a run cleared as the Juggernaut at the capped tier; the client sends `StatusUpdate: CLIENT_GOAL` once every goal in the seed has had one |
| `DEATH\|<player>\|<cause>\|<forgiven>` | a player died; sent unconditionally. `forgiven` is `1` when DeathLink amnesty absorbed it, so the client does not report it onward |
| `CHAT\|<player>\|<message>` | in-game chat, for relaying to multiworld chat |
| `SETTING\|<key>=<value>` | the host changed a machine preference in game (today only `custom_bots`); the plugin has already written `ap_prefs.txt`, so the client only logs it |
| `ACK\|<seq>` | event consumed; client may drop it |

The plugin writes `CHECK` and `COMPLETE` only while the snapshot says
`connected=1`. A check refused while the client is away is not marked sent, so
the next touch or sweep sends it, and arriving on a map sends its "Reached" again
once the client reconnects. A mission finished while disconnected is not counted
at all: the game says it "could not be recorded" rather than let the client put
toward a seal a completion the server never got.

## `ap_in.txt`: client to game

A full snapshot, written to a temp file and renamed so the plugin never reads a
half-written one. The plugin reads it whole every poll and early-outs if the text
is byte-identical to what it last parsed.

It compares content, never length. `connected=1` and `connected=0` are the same
size, as are the other flags, so a size check would let the plugin freeze on a
stale snapshot indefinitely with no symptom other than things quietly not
happening.

`session` identifies one run of the client. The client's event sequence restarts
at 1 each launch, so when the session changes the plugin resets its
high-water mark; otherwise every event from a restarted client would look
already-applied and be ACKed away without running.

`slot` is `<seed name>:<slot number>`, and it is the *only* thing the plugin
resets its run state on: which checks it has sent, which mission it thinks is
being played, where the lobby is. The session cannot do that job and was wrong
both ways round when it tried: it changes when the same slot reconnects from a
restarted client, which should move nobody, and does not change when a different
slot is connected from the client already running, which is the case that makes
everything remembered wrong. An empty `slot` is a disconnected client rather
than a new run, so the last one named stands.

`data_version` is the generator's fingerprint of the id registry and of the ids
this build actually ships. The plugin refuses to send checks while it disagrees
with its own copy in `checkdata.txt`, because two halves numbering locations
differently is worse than a bridge that visibly does nothing.

`lobby_death_link` is `on`, `non_arcade` or `off`: whether one player's death
takes the rest of the lobby with it, and where. It is separate from `death_link`,
which is only about the multiworld: a seed can report deaths without gibbing
seven other people, or spare the arcade map alone, where a run is long and a
death is already counted against the medal. The client resolves the interaction
before the plugin sees it and sends `off` whenever `death_link` is off, rather
than leaving the game to reason about two flags. An older client sends no line
at all, which reads as `on`: the only behaviour there has ever been.

```
session=9f3c1ab2
slot=Seed1234:3
data_version=3386abff3877
connected=1
goal_open=0
death_link=1
lobby_death_link=non_arcade
death_link_amnesty=4
chapters=blast_pit,office_complex
goals_open=nihilanth
excluded=black_mesa_inbound
items=RPG;Shotgun
ungated=item_longjump
starting=weapon_crowbar;weapon_medkit
remote=office_complex
butterfingers_reissue=1
air_accelerate=-1
melee_throw=0
now=1786000000
event=4|ITEM|Ammo Cache|1786000000
event=5|DEATHLINK|PlayerTwo~a gargantua|1786000001
```

`chapters` and `excluded` are comma separated; `items` and `ungated` are
semicolon separated because item names may legitimately contain commas.

A seed containing Suspension adds seven more lines, and a seed without it adds
none at all:

```
sus_on=1
sus_classanity=0
sus_rolldown=0
sus_tiers=easy,medium,hard
sus_awards=bronze,stone,noob
sus_open=1
sus_classes=medic,sniper
```

`sus_open` is a *count*: how many `Progressive Suspension Difficulty` items have
arrived, and so the index of the hardest tier the lobby may vote for. It cannot
ride in `items`, which is a set of names and can only say whether one arrived at
all. `sus_tiers` is easiest first and `sus_awards` hardest first, and both are
already narrowed to what the YAML asked for: a tier or a medal missing from these
lists has no checks in this seed.

`sus_classes` is the classes the lobby may enter, and seven of the eight get
there by an item arriving. The eighth is the Juggernaut, which has no item: the
map opens it once a run has been cleared with each of the others, so the client
works that out from the seven clears it has seen checked and adds the class to
this list itself. Nothing about it is sent as an item, and the plugin is told the
same way it is told about everything else.

Suspension's goal is not in this file at all. Winning the arcade is a set of
checks: one clear per class in `suspension_goal_classes` at the capped tier, and
the medal too where the YAML asks for it: rather than an event the game could
report, so the client decides it from the server's checked locations. That is
also why releasing those clears from the server console counts. The plugin sends
`GOAL|<chapter key>` for campaign finales and nothing at all for the arcade.

`excluded` is the missions the seed left out. It is not the same as "locked": no
item will ever unlock them, so the game reports "not in this seed" rather than
leaving the player waiting for a key that does not exist. A campaign switched off
in the YAML arrives as every one of its missions listed here, which is why
campaign toggles needed no plugin changes at all.

`goals_open` is the finales that are unsealed, one per campaign. Each campaign
has its own `missions_required` setting and its own count, so they open
independently; `goal_open` above is the same answer collapsed into one bool for a
plugin that predates the list, and it is deliberately true only when *every*
finale is open, since an older plugin cannot tell which one is meant and opening
the wrong one early is worse than opening the right one late.

The plugin reports a finished finale as `GOAL|<chapter key>` but never decides
what it amounts to: only the client knows which other campaigns are in the seed,
so it is the client that holds back `CLIENT_GOAL` until all of them are done.

`ungated` is classnames, not item names, and it is the seed saying "this one is
not mine". The plugin neither grants nor removes them and lets their pickups be
collected, so the campaign hands them out on its own schedule. It exists because
"not shuffled" has two possible meanings and the equipment splits between them:
the HEV suit has to be reported in `items`, since the suit item is the only thing
that ever turns armour on, while the long jump module is handed out by the
campaign itself from Forget About Freeman onward and only needs to be left alone.
Reporting the module as owned instead granted it from the first spawn of the run.

An older client sends no `ungated` line, which parses as an empty list and
reproduces the previous behaviour exactly.

`checked` and `missing` are location ids, and they are what `!tracker` prints.
Both are sent because between them they say which locations the seed contains at
all: an id in neither list was dropped by `chargesanity` or by a campaign left
out, and the tracker skips those rather than showing a check nobody can make.
They are the client's own `checked_locations` and `missing_locations`, so the
plugin never has to infer progress from the checks it happens to have sent this
session.

`starting` is the classnames the run opens with and the plugin must never take
away, which `random_starting_weapon` turns into a per-seed answer: the melee half
can be a pipe wrench or a spanner rather than the crowbar. It overrides the `S`
records in `checkdata.txt`, which are the default rather than the truth. An empty
list means the client has nothing to say and the file's records stand: never
"start with nothing", since taking a player's only melee weapon away is not a
state the bridge should be able to express.

Starting weapons are checked before gates, which is what lets the crowbar be both
a starting weapon and a `K` record: by default it is yours, and in a seed that
started you with something else the gate refuses it, because no item named
"Crowbar" is ever in a pool.

`remote` is the missions complete on the server but never finished on this
machine for this slot: collected, released, or played elsewhere. The client keeps
the ones finished here in `ap_completed.json` beside the bridge files, per slot,
and `/newrun` forgets them. The game lists the rest with their open or locked
status and "(Remote Complete)" after it. Absent (an older client) means none.

`butterfingers_reissue` is the seed's option: `0` keeps a dropped weapon on the
floor past the timer unless the player has nothing else to fight with. Absent
means `1`, the only behaviour there was.

`air_accelerate` is the `sv_airaccelerate` Progressive Air Acceleration asks
for, worked out by the client from the seed's bounds and the items received; the
plugin holds the cvar there and puts the server's own value back at `-1`.

`melee_throw` is `1` when Melee Throw is in the seed's pool, so a throw before
it arrives is refused out loud rather than silently.

`now` is the client's wall clock at write time. Event freshness is judged by
comparing an event's timestamp against `now` from the same snapshot, so the two
sides never have to agree on a clock: and a DeathLink that arrived during a map
load is correctly recognised as stale rather than killing you on arrival.

### Event lines

`event=<seq>|<kind>|<payload>|<unixtime>`

| Kind | Payload |
| --- | --- |
| `ITEM` | filler item name |
| `TRAP` | trap name, queued on arrival and sprung once the level has been settled for five seconds |
| `DEATHLINK` | `<source>~<cause>` |
| `CHAT` | a line of multiworld chat to print in game |
| `SETTING` | `<key>=<value>`: the client changed a machine preference (`/toggle_custom_bots`); it has already written `ap_prefs.txt` |

Player names and chat text are the only operator-controlled values in the
protocol, so both sides strip `|` and newlines out of them before they are
written. Everything else is generated and cannot desync the parser.

The DeathLink payload joins its two fields with `~` because the plugin splits the
event line on `|`.

## `checkdata.txt`

Generated by `tools/gen_checkdata.py` through the same loader the apworld reads,
which is what stops location ids drifting between the two halves.
Pipe-delimited so AngelScript can parse it with a single `string.Split("|")`.

| Record | Fields |
| --- | --- |
| `V` | format version (4 since the arcade map; every addition so far is ignored harmlessly by an older plugin) |
| `M` | campaign key, name, goal chapter |
| `C` | index, key, name, comma-separated maps, is_goal, campaign key |
| `P` | hub console targetname, the chapter its button enters |
| `L` | id, map, trigger type, trigger arg, name |
| | `map_reached` has no arg; `chapter_complete` carries the chapter key; `charger` carries `<classname>:<brush model>`, e.g. `func_recharge:*79`, plus `@<origin>` when one brush carries two units; `weapon_pickup` carries the comma-separated classnames |
| | `suspension_section` carries `<section>:<class>:<tier>`, `suspension_clear` carries `<class>:<tier>` and `suspension_award` carries `<medal>:<tier>`. An empty class is the classless variant a seed without classanity uses |
| `K` | classname, item name: pickup refused until that item is held |
| `S` | classname always granted (the crowbar and the medkit), the default a snapshot's `starting` may override |
| `R` | classname, comma-separated campaigns whose maps it may be granted on |
| `T` | map, the map it leads to, `x y z`: a changelevel, for `!find` and `!trace` on a later part's Reached or a mission's Complete (format 6) |

`microwave` locations carry the targetname whose firing sends them as their
`arg`. The plugin answers to that name with a `trigger_changevalue` of its own,
the same trick the arcade map's signals use.

## `ap_prefs.txt`

`key=value` lines in the bridge folder: this machine's preferences, kept across
sessions and seeds, and written by both sides. Today only `custom_bots`: `0`
makes Bot Swarm's bots wear only the models listed in `bot_models_stock.txt`
(the game's own folder), so nobody in the lobby has to download one. Missing
means `1`. The host sets it in game with `!custombots` or `.ap_custom_bots`, or
in the client with `/toggle_custom_bots`. `/uninstall` removes it with the rest
of the bridge folder.

The arcade map adds its own records, all scoped by its key so a second one would
not collide:

| Record | Fields |
| --- | --- |
| `X` | key, name, map, goal class, start signal, end signal |
| `Y` | arcade, tier key, name, tickets, vote button, ticket signal |
| `Z` | arcade, section key, index, name, clear signal |
| `W` | arcade, class key, name, the targetname the map gives the player, booth signal, map-gated, and the teleport destination its lobby portal sends to |
| `A` | arcade, medal key, name, most deaths that still earns it |
| `J` | arcade, volume name, mins, maxs: a box the plugin watches |
| `G` | arcade, part, targetname, classname: the Juggernaut seal |
| `E` | arcade, class, field, value: how to grant a class without its booth |

There are four kinds of `J`, all measured out of `suspension.bsp` by the
generator:

| Volume | What it is |
| --- | --- |
| `portal` | the Juggernaut's doorway, which the plugin watches so it can grant that class itself on the tiers where the map's own booth is inert |
| `pad` | where that booth would have teleported them, watched for the same reason |
| `booths` | the ring of eight class portals, which is the region a player has to be put back out of while their class is locked |
| `face_<class>` | one portal of that ring, which is how the plugin tells whose booth somebody walked into |

Measured at build time rather than asked of the engine, because the engine
cannot be asked: `absmin`/`absmax` belong to its link state and a locked portal
is deliberately not linked, so the numbers are whatever they last were. Nor can
a booth be reasoned about from one face. The eight portals are the eight faces of
an octagon standing in the middle of the lobby: four axis-aligned slabs four
units thick and four diagonal ones the compiler records as squares: so the
booths are what the ring *encloses*, and the far side of any one face is the room
everybody is walking through. Both mistakes shipped, and between them they
bounced players off thin air in the middle of the bridge. The plugin tests the
ring's inscribed circle rather than its bounding box, since an octagon's corners
are room and not booth.

The signals on `Y`, `Z` and `X` are names the map already fires. The plugin
creates its own `trigger_changevalue` entities answering to them at map start, so
the map's own multi_managers advance the plugin's counters as a side effect of
running normally. That is why none of this needs a hook the API does not have:
a multi_manager fires targets by name, and `trigger_script` would resolve its
function against the map's script rather than the plugin's.

The optional seventh field on `L` is `x y z`, and it is what `!find` points at.
Only the kinds that are a *place* carry one: a charger's brush-model centre
shifted by its `origin`, and the spot on the floor where a weapon's earliest copy
sits. Reaching a map is not somewhere a player can be pointed, so those have
none. 199 of the 706 locations have a position, and a plugin reading the older
six-field form ignores the field entirely. Suspension's carry none: a section or
a medal is an event, not a place.

Chargers are the reason the generator parses BSP lump 14 at all: a
`func_healthcharger` has no `origin` key, so its bounding box is the only record
of where in the world it is.

A charger's identity is its brush model, because it has no targetname and that is
the only handle the BSP and the running game share. That breaks when a mapper
reuses a brush and shifts the copy with an `origin` key: `ba_canal1` builds two
health chargers from `*196`, 80 units apart, and both can be drunk from. The
offset one is keyed `func_healthcharger:*196@0 80 0`. Only shifted copies carry
the suffix, so the plugin tries the offset form first and falls back to the plain
one, and every charger id that existed before is untouched.

`R` exists because They Hunger's weapons are not weapons Sven Co-op ships. Its
spanner, tommy gun, tesla gun and the rest are custom entities registered by
`scripts/maps/hunger/weapons/`, so the classnames only exist while one of its
maps is running and `GiveNamedItem` anywhere else has nothing to build. The
plugin holds such an item back rather than dropping it: the loadout is reapplied
on every spawn and map change, so it lands the moment the player is somewhere the
weapon is real. Afraid of Monsters' weapons are the same, and the Director's Cut's
list all three of its endings. Half-Life's and Opposing Force's are all in `server.dll`
and carry no `R` record.

Every `L` record carries a map, but `weapon_pickup` is the one type the plugin
does **not** filter by it: that field is only where the apworld anchors the
check's logic, and the plugin matches on classname anywhere in the campaign.

`P` is a table rather than a rule because the hub numbers its consoles
differently in each campaign it fronts: Half-Life's are unpadded and start at
`hl_ch1` (its mission 0 has no console), Opposing Force's are zero padded and
skip `of_ch06` entirely, Blue Shift runs `bs_ch01`-`bs_ch06` and They Hunger
`th_ep01`-`th_ep03`. Deriving the mission from the digits in a targetname was
correct for Half-Life alone and would silently send an Opposing Force player one
mission past the console they pressed.

`index` stays global across every campaign, because it is what `!warp <n>` takes
in game and a number has to mean one mission whichever campaigns a seed contains.
Half-Life is first, so its numbering is unchanged.

A seed does not necessarily contain every location in this file: `chargesanity`,
`include_black_mesa_inbound` and the campaign toggles can drop whole groups, and
the file always describes every campaign whether or not a seed uses it. The
plugin still fires them; the client drops any check that is not in its slot's
location list rather than reporting a location the seed has never heard of.

`tests/test_campaign_data.py` fails if this file and `data/` disagree, so
regenerate after any data change:

```
python tools/build_campaign_data.py --maps "<Sven Co-op>/svencoop/maps"
python tools/gen_checkdata.py
```
