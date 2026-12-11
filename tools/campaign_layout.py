"""Hand-authored campaign facts that cannot be derived from the BSPs.

Everything that *can* be read out of the maps (which weapons exist where, which
monsters are present, how the maps chain together) is derived in
`build_campaign_data.py`. This module holds only the editorial decisions:
which campaigns exist, chapter grouping and names, which weapon pickups map to
which Archipelago item, and the logic gates.

This is the file to edit when tuning logic. Nothing else hard-codes these facts.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# --- Campaigns ------------------------------------------------------------
#
# Sven Co-op ships four single-player conversions and one hub map that fronts
# all of them, `-sp_campaign_portal`. Each campaign is an independent run with
# its own missions, its own starting mission and its own finale, and a YAML
# toggle decides which of them are in a seed.
#
# Two facts about the hub drive the shape of this file.
#
# Its consoles are numbered, not named: the sign on each is a texture
# (`hl_ch01`, `of_ch07`, `ba_ch03`, and so on), so console N is simply "this
# campaign's Nth mission" and the mission *names* below are ours to choose. The
# numbering is not uniform, though. Half-Life's consoles are unpadded and start
# at 1 because its mission 0 has no console at all, Opposing Force's are padded
# and skip 06, and the rest run 01 upward. That is why `consoles` is an explicit
# list parallel to `chapters` rather than anything computed: the plugin gets a
# generated lookup table and never does arithmetic on a targetname.
#
# Chapter keys are permanent. `data/ids.json` keys every location by chapter,
# so renaming a key renumbers a location and breaks existing seeds. Names are
# free to change; keys are not. The Half-Life keys below are unchanged from when
# it was the only campaign, which is what keeps its ids stable.


@dataclass(frozen=True)
class Campaign:
    key: str
    name: str
    # YAML toggle that includes this campaign in a seed.
    option: str
    # YAML range deciding how many of this campaign's missions open its finale.
    # One per campaign and entirely independent: a seed with three campaigns has
    # three of these, and finishing missions in one never opens another's finale.
    # Half-Life's keeps the name it had when it was the only campaign.
    missions_option: str
    # (chapter key, display name, maps in campaign order).
    chapters: list[tuple[str, str, list[str]]]
    # Portal console for each chapter, positionally. None where the hub has no
    # console for that mission and `!warp` is the only way in.
    consoles: list[str | None]
    # The finale. Never unlocked by an item: it opens once `missions_required`
    # of this campaign's other missions are done, and finishing it is one of the
    # seed's goal conditions.
    goal_chapter: str
    # The mission that is scene-setting rather than a level: Half-Life's tram
    # ride, Blue Shift's ride the other way, Opposing Force's boot camp. Dropped
    # from the seed by `exclude_intro_missions`. Empty where a campaign has none
    #They Hunger opens straight into Episode 1.
    intro_chapter: str = ""
    # Weapons this campaign brings to the pool that no earlier one has. Shared
    # weapons (every campaign has a crowbar) are declared once, by Half-Life.
    #
    # Which campaigns a weapon is *available* in is not this: that is read out of
    # the maps at build time, so an Opposing Force seed can still be given a
    # shotgun even though Half-Life is the campaign that declared it.
    weapons: dict[str, list[str]] = field(default_factory=dict)
    # What this campaign can hand you to swing at things with. One of these
    # replaces the crowbar when `random_starting_weapon` is on, so every entry
    # has to be a melee weapon the campaign's own maps actually contain *and* one
    # the engine knows about everywhere: see `script_weapons`.
    melee: dict[str, list[str]] = field(default_factory=dict)
    # Where a weapon's "first" check belongs when the map has no entity for it.
    #
    # The anchor is normally the earliest map holding one, read out of the BSPs.
    # That misses a weapon handed over by an NPC or a `game_player_equip`, which
    # leaves no entity to find: Blue Shift's guard hands you the glock at the
    # security gun range, and the earliest actual glock entity is four missions
    # later in the yards. `{item name: map}` puts the check where the player
    # really gets it.
    weapon_anchors: dict[str, str] = field(default_factory=dict)
    # Items whose "First ..." check this campaign does not get, even though an
    # entity for it exists in its maps. Its id stays reserved in `ids.json`.
    no_first_check: list[str] = field(default_factory=list)
    # `{item name: [maps]}` whose copies do not count toward its "First ..."
    # check: an easter egg past a skylight, a prop behind glass. Each mission's
    # source moves on to its next map that holds one.
    unreachable_copies: dict[str, list[str]] = field(default_factory=dict)
    # `{map: {item name: gates}}` for a mission's first copy of a weapon that
    # sits past something its mission and map do not ask for. The same shape
    # as `LOCATION_GATES`.
    weapon_source_gates: dict[str, dict[str, dict[str, list[str]]]] = field(
        default_factory=dict
    )
    # What a shared weapon is called *here*, when this campaign reskins it into
    # something else. Sven Co-op does that with a `globalmodellist` in the map
    # .cfg: They Hunger's maps swap the pipe wrench's models for a shovel and the
    # hand grenade's for a stick of TNT, so a check reading "First Pipe Wrench"
    # names something the player never sees. Display only: the item, the
    # classname and the location id are all unchanged.
    weapon_aliases: dict[str, str] = field(default_factory=dict)
    # True when this campaign's weapons are custom entities its own map scripts
    # register (`g_CustomEntityFuncs.RegisterCustomEntity`) rather than weapons
    # built into the game. Those classnames only exist while one of its maps is
    # running, so they can be shuffled within the campaign but never handed over
    # anywhere else: `GiveNamedItem` on another campaign's map has nothing to make.
    script_weapons: bool = False
    # Mission entry gates, as `{chapter key: {"strict": [group, ...]}}`.
    #
    # `strict` is dropped under loose logic: it says the mission wants a real
    # weapon, not that the map refuses to let you past. `always` holds at every
    # difficulty and is for the places the geometry decides: Xen's long jump
    # module, and anything else a player simply cannot walk around.
    gates: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    # The same, one level down: `{map: {"strict"/"always": [group, ...]}}` for a
    # requirement that starts partway through a mission rather than at its door.
    #
    # A mission that hands you the thing it then demands needs this. Opposing
    # Force leaves the barnacle grapple in Pit Worm's Nest part 3 and expects it
    # from part 4 on; gating the mission would put parts 1-3, the grapple's own
    # pickup included, behind a weapon they do not need. The gate goes on the
    # seam between the two parts instead.
    map_gates: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    # One mission this campaign's finale is not unsealed without, whatever
    # `missions_required` says. For a finale that is really the tail of the
    # mission before it: Blue Shift ends on an outro you watch, so clearing it
    # only means something once Power Struggle is behind you.
    goal_requires: str = ""
    # Missions that are only finished when their last map *ends*, rather than
    # when the player arrives on it.
    #
    # A finale normally ends in a `game_end` that never changes level, so
    # arriving on its last map is the only moment the plugin can see. That reads
    # fairly where the last map is the ending: Half-Life's `hl_c18` is what
    # plays once Nihilanth is dead: and wrongly in two other shapes:
    #
    #   - the finale that *is* one map. Blue Shift's `ba_outro`: connecting to it
    #     cleared the campaign before a second of it had played.
    #   - the finale whose last map is a level you still have to fight through,
    #     because the map after it is unreachable in this port. Opposing Force's
    #     `of6a4b` ends the campaign itself rather than travelling to `of6a5`.
    #
    # Both are armed on arrival instead and credited when the map really ends.
    endgame_chapters: list[str] = field(default_factory=list)
    # What `!warp <short> <n>` calls this campaign, as in `!warp of 3`.
    short: str = ""
    # The item that switches armour on while playing this campaign's maps. Each
    # campaign hands over its own protective gear: Gordon's HEV suit,
    # Shephard's PCV, Barney's vest and helmet: and `shuffle_hev_suit` shuffles
    # every one the seed contains.
    armour_item: str = "HEV Suit"
    # What this campaign's own copy of a piece of equipment is called, for its
    # "First ..." check. Opposing Force's `item_suit` is the PCV, not an HEV
    # suit. Display only: the key and the id stay the equipment's own.
    equipment_aliases: dict[str, str] = field(default_factory=dict)
    # One-off map events that are checks, `{map: [(trigger type, targetname,
    # name)]}`: sent when the map fires that targetname. Each trigger type has
    # its own YAML switch.
    fired_checks: dict[str, list[tuple[str, str, str]]] = field(default_factory=dict)
    # `(option, value)` when several campaigns share one include toggle and a
    # second option picks between them. Afraid of Monsters: Director's Cut is
    # three near-copies of one campaign, one per ending, and a seed plays one.
    variant: tuple[str, int] | None = None


HALF_LIFE = Campaign(
    key="half_life",
    name="Half-Life",
    option="include_half_life",
    missions_option="missions_required",
    # Names come from the `## Chapter NN:` header in each map's shipped .cfg. The
    # spelling "Unforeseen Consequences" is corrected here (Valve's cfg misspells
    # it "Unforseen"), and hl_c18's cfg header is a copy-paste of chapter 11's:
    # it is really the endgame, so it is folded into the Nihilanth chapter.
    chapters=[
        ("black_mesa_inbound", "Black Mesa Inbound", ["hl_c00"]),
        ("anomalous_materials", "Anomalous Materials", ["hl_c01_a1", "hl_c01_a2"]),
        ("unforeseen_consequences", "Unforeseen Consequences", ["hl_c02_a1", "hl_c02_a2"]),
        ("office_complex", "Office Complex", ["hl_c03"]),
        ("weve_got_hostiles", "We've Got Hostiles", ["hl_c04"]),
        ("blast_pit", "Blast Pit", ["hl_c05_a1", "hl_c05_a2", "hl_c05_a3"]),
        ("power_up", "Power Up", ["hl_c06"]),
        ("on_a_rail", "On A Rail", ["hl_c07_a1", "hl_c07_a2"]),
        ("apprehension", "Apprehension", ["hl_c08_a1", "hl_c08_a2"]),
        ("residue_processing", "Residue Processing", ["hl_c09"]),
        ("questionable_ethics", "Questionable Ethics", ["hl_c10"]),
        (
            "surface_tension",
            "Surface Tension",
            ["hl_c11_a1", "hl_c11_a2", "hl_c11_a3", "hl_c11_a4", "hl_c11_a5"],
        ),
        ("forget_about_freeman", "Forget About Freeman", ["hl_c12"]),
        ("lambda_core", "Lambda Core", ["hl_c13_a1", "hl_c13_a2", "hl_c13_a3", "hl_c13_a4"]),
        ("xen", "Xen", ["hl_c14"]),
        ("gonarchs_lair", "Gonarch's Lair", ["hl_c15"]),
        ("interloper", "Interloper", ["hl_c16_a1", "hl_c16_a2", "hl_c16_a3", "hl_c16_a4"]),
        ("nihilanth", "Nihilanth", ["hl_c17", "hl_c18"]),
    ],
    # Mission 0 is the tram ride and the hub has no console for it.
    consoles=[None] + [f"hl_ch{n}" for n in range(1, 18)],
    goal_chapter="nihilanth",
    short="hl",
    # The tram ride: no weapons, no enemies, two checks.
    intro_chapter="black_mesa_inbound",
    # The break room microwave. Five buttons share its panel, each mastered by
    # the multisource the one before fired, so only the fifth press reaches
    # `microwavepopmm1_1`: the multi_manager that bursts the casserole.
    fired_checks={"hl_c01_a1": [("microwave", "microwavepopmm1_1", "Microwave")]},
    weapons={
        # One Archipelago item can cover several engine classnames. Sven Co-op
        # splits the MP5 into weapon_9mmAR and its own weapon_m16
        # (HLSPClassicMode.as maps m16 -> 9mmAR when Classic Mode is on), and the
        # Glock exists under both its Half-Life and Sven names, so both spellings
        # unlock together.
        #
        # The crowbar is an item like any other. In a default seed it is also a
        # starting weapon, and a weapon you already hold never joins the pool:
        # so it only becomes something to find when `random_starting_weapon`
        # hands you a wrench or a spanner instead.
        "Crowbar": ["weapon_crowbar"],
        "Glock": ["weapon_glock", "weapon_9mmhandgun"],
        ".357 Magnum": ["weapon_357"],
        "MP5": ["weapon_9mmAR", "weapon_m16"],
        "Shotgun": ["weapon_shotgun"],
        "Crossbow": ["weapon_crossbow"],
        "RPG": ["weapon_rpg"],
        "Tau Cannon": ["weapon_gauss"],
        "Gluon Gun": ["weapon_egon"],
        "Hivehand": ["weapon_hornetgun"],
        "Satchel Charge": ["weapon_satchel"],
        "Tripmine": ["weapon_tripmine"],
        "Snarks": ["weapon_snark"],
        "Hand Grenade": ["weapon_handgrenade"],
    },
    melee={"Crowbar": ["weapon_crowbar"]},
    gates={
        # From here on you are fighting armed marines, not headcrabs.
        "weve_got_hostiles": {"strict": ["ranged"]},
        "blast_pit": {"strict": ["ranged"]},
        "power_up": {"strict": ["ranged"]},
        "on_a_rail": {"strict": ["ranged"]},
        "apprehension": {"strict": ["ranged"]},
        "residue_processing": {"strict": ["ranged"]},
        "questionable_ethics": {"strict": ["ranged"]},
        "surface_tension": {"strict": ["ranged"]},
        # `heavy` alone is met by the RPG, which is no way to fight through
        # either; `not_rpg` asks for a second weapon alongside it.
        "forget_about_freeman": {"strict": ["heavy", "not_rpg"]},
        "lambda_core": {"strict": ["heavy", "not_rpg"]},
        # Xen: the long jump module is standard equipment from here on, and the
        # suit is what powers it. Strict logic names the two weapons by hand
        # rather than a tier: the alien grunt and Gonarch fights are not
        # something to walk into with a shotgun, so both the Tau cannon and the
        # RPG are required outright.
        "xen": {"strict": ["tau_cannon", "rpg"], "always": ["longjump", "suit"]},
        "gonarchs_lair": {"strict": ["tau_cannon", "rpg"], "always": ["longjump", "suit"]},
        "interloper": {"strict": ["tau_cannon", "rpg"], "always": ["longjump", "suit"]},
        "nihilanth": {"strict": ["tau_cannon", "rpg"], "always": ["longjump", "suit"]},
    },
)

# Ten consoles for 35 maps, so the grouping below is ours: it follows the map
# names' own act/sub-act structure, which is how the conversion divided them.
#
# The *names* are not ours: every one is the title the game itself shows when you
# arrive, read out of `svencoop/titles.txt` (`OF1A1TITLE` is "INCOMING", and so
# on) and matched to the map each group starts on. They were guessed from memory
# first and came out shifted a place against the maps, so `!ap` promised one
# chapter and dropped you in the one before it.
#
# The last two groups each span more than one of the game's own chapters, because
# the hub gives Opposing Force ten consoles and the game has twelve titles after
# boot camp; those are named for where the group starts and where it ends.
#
# Keys are deliberately left alone. They key every location id in `data/ids.json`,
# so renaming one renumbers a location and breaks a seed already being played.
# That leaves a few reading oddly against their names: `of_crush_depth` is "We
# Are Not Alone": which is worth a tidy-up before release and not during a run.
#
# `of4a5` is left out deliberately: nothing in any shipped map changelevels to it,
# so a check there could never fire and an item placed on it would be lost.
OPPOSING_FORCE = Campaign(
    key="opposing_force",
    name="Opposing Force",
    option="include_opposing_force",
    missions_option="opposing_force_missions_required",
    chapters=[
        # key                       name                    maps
        #
        # Taken from the hub's panels and from playing it, not from `titles.txt`:
        # that file's keys are named for retail Opposing Force's maps, and Sven
        # Co-op's port does not line up with them. `OF1A1TITLE` says "INCOMING",
        # but in this port `of1a1` is Welcome To Black Mesa and the osprey ride is
        # `of0a0`. Trusting the title keys shifted every mission a place.
        ("of_incoming", "Incoming", ["of0a0"]),
        ("of_welcome_to_black_mesa", "Welcome To Black Mesa", ["of1a1", "of1a2"]),
        ("of_we_are_pulling_out", "We Are Pulling Out",
         ["of1a3", "of1a4", "of1a4b"]),
        ("of_missing_in_action", "Missing In Action", ["of1a5", "of1a5b", "of1a6"]),
        ("of_friendly_fire", "Friendly Fire", ["of2a1", "of2a1b", "of2a2"]),
        ("of_we_are_not_alone", "We Are Not Alone", ["of2a4", "of2a5", "of2a6"]),
        ("of_crush_depth", "Crush Depth", ["of3a1", "of3a2"]),
        ("of_vicarious_reality", "Vicarious Reality", ["of3a4", "of3a5", "of3a6"]),
        ("of_pit_worms_nest", "Pit Worm's Nest", ["of4a1", "of4a2", "of4a3", "of4a4"]),
        ("of_foxtrot_uniform", "Foxtrot Uniform", ["of5a1", "of5a2", "of5a3", "of5a4"]),
        ("of_the_package", "The Package", ["of6a1", "of6a2", "of6a3"]),
        # `of6a5`, the Gene Worm fight, is left out for the same reason as
        # `of4a5`: this port does not play it. `of6a4b` still carries retail's
        # `trigger_changelevel` to it, but the func_button by the guard: the one
        # that should open the descent: fires a `trigger_relay` instead, which
        # puts up "Sven Co-op Opposing Force: thanks for playing!" and then a
        # `game_end` five seconds later. That is where the campaign stops, so
        # `of6a5` is a map with no way in, and a goal sitting on it never fired.
        ("of_worlds_collide", "Worlds Collide", ["of6a4", "of6a4b"]),
    ],
    # Read off the hub's own panels, in order:
    #
    #   01 Welcome To Black Mesa   07 Vicarious Reality
    #   02 We Are Pulling Out      08 Pit Worm's Nest
    #   03 Missing In Action       09 Foxtrot Uniform
    #   04 Friendly Fire           10 The Package
    #   05 We Are Not Alone        11 Worlds Collide
    #
    # Two missions have no panel and are reachable by `!warp` alone: Incoming,
    # which sits before the hub's first console the way Half-Life's tram ride
    # does, and Crush Depth, which is the hub's missing `of_ch06`.
    consoles=[
        None,                # Incoming
        "of_ch01", "of_ch02", "of_ch03", "of_ch04", "of_ch05",
        None,                # Crush Depth: the hub has no of_ch06
        "of_ch07", "of_ch08", "of_ch09", "of_ch10", "of_ch11",
    ],
    goal_chapter="of_worlds_collide",
    short="of",
    armour_item="PCV",
    equipment_aliases={"HEV Suit": "PCV"},
    # With `of6a5` gone the finale ends on `of6a4b`, and arriving there is not
    # finishing it: there is a whole map to fight through first. The `game_end`
    # on the button is the real ending and no changelevel follows it, so this is
    # credited the same way Blue Shift's outro is: armed on arrival, sent once the
    # map has actually ended.
    endgame_chapters=["of_worlds_collide"],
    # Incoming, the osprey ride in: Opposing Force's answer to the tram ride,
    # and what `exclude_intro_missions` drops. Boot Camp is the training course
    # rather than the intro: Half-Life's equivalent, the Hazard Course, is not
    # part of its campaign at all: so it stays in, console-less, reached by
    # `!warp` like Crush Depth.
    intro_chapter="of_incoming",
    unreachable_copies={
        # of2a4's tripmine sits beside the easter-egg minigun, past the skylight.
        "Tripmine": ["of2a4"],
        # So is the shotgun: it is in the same minigun room.
        "Shotgun": ["of2a4"],
        # Missing In Action's first glock is out of bounds; the source moves on
        # to the mission's next map. Reported from play 2026-09-30.
        "Glock": ["of1a5"],
        # Vicarious Reality's displacer is a prop in a self-teleport area, out
        # of reach. Crush Depth's is the real one.
        "Displacer Cannon": ["of3a5"],
        # Missing In Action's one trooper waits on a script that never lets it
        # be fought; the mission has no other.
        "Shock Roach": ["of1a5b"],
    },
    weapon_source_gates={
        # Crush Depth's shotgun and The Package's grenades are past displacer
        # teleports. Reported from play 2026-09-30.
        "of3a2": {"Shotgun": {"always": ["displacer_cannon"]}},
        "of6a2": {"Hand Grenade": {"always": ["displacer_cannon"]}},
    },
    weapons={
        "Desert Eagle": ["weapon_eagle"],
        "SAW": ["weapon_m249", "weapon_saw"],
        "Sniper Rifle": ["weapon_sniperrifle"],
        "Displacer Cannon": ["weapon_displacer"],
        "Spore Launcher": ["weapon_sporelauncher"],
        "Barnacle Grapple": ["weapon_grapple"],
        "Pipe Wrench": ["weapon_pipewrench"],
        # No map places one: every shock roach is carried by a shock trooper
        # and dropped when it dies. See `WEAPON_CARRIERS`.
        "Shock Roach": ["weapon_shockrifle"],
        # No minigun either. Opposing Force never had one: Sven Co-op's copy in
        # of2a4 is an easter egg past the skylight, reachable only by stacking
        # players, and there is no other. It stays a vanilla pickup.
        # No combat knife. Opposing Force's maps still place `weapon_knife`, but
        # this build of Sven Co-op has no such weapon: it is in neither
        # server.dll nor any map script: so those entities never spawn. As an
        # item it could never be granted and as a check it could never fire,
        # which is exactly the sort of location fill will hide progression behind.
    },
    # From `maps/ofglobal.gmr`, read out of the models it names. Most of that
    # list is the same weapon with soldier's hands and a nicer mesh, but the
    # crowbar is replaced outright: `v_crowbar.mdl` becomes `v_knife.mdl`, skin
    # `knife_blade.BMP`. Shephard carries a combat knife, not a crowbar.
    #
    # `weapon_knife` was its own entity once and is unsupported in this build:
    # Opposing Force's maps still place a few, and those never spawn: so the
    # knife reaches players the only way it can, as the crowbar's local face.
    weapon_aliases={"Crowbar": "Combat Knife"},
    melee={
        "Crowbar": ["weapon_crowbar"],
        "Pipe Wrench": ["weapon_pipewrench"],
    },
    gates={
        # Incoming, Welcome To Black Mesa and We Are Pulling Out are deliberately
        # ungated, the way Half-Life's first few are. Every campaign needs a
        # mission you can walk into with a melee weapon, or a seed that excludes
        # its intro has nowhere legal to start it: this campaign had exactly one
        # ungated mission, `exclude_intro_missions` took it, and the start fell
        # back to a gated mission that logic then refused to enter.
        "of_missing_in_action": {"strict": ["ranged"]},
        "of_friendly_fire": {"strict": ["ranged"]},
        "of_we_are_not_alone": {"strict": ["ranged"]},
        "of_crush_depth": {"strict": ["ranged"]},
        "of_vicarious_reality": {"strict": ["ranged"]},
        # The pit worm and the gene worm are both damage races.
        "of_pit_worms_nest": {"strict": ["heavy"]},
        # From Foxtrot Uniform on, the campaign assumes the grapple. It is left
        # in Pit Worm's Nest part 3 and every route afterwards is built around
        # swinging from barnacles, so this is geometry rather than firepower and
        # holds under loose logic too: see `map_gates` for part 4, which is
        # where the assumption actually starts.
        "of_foxtrot_uniform": {"strict": ["heavy"], "always": ["barnacle_grapple"]},
        "of_the_package": {"strict": ["heavy"], "always": ["barnacle_grapple"]},
        "of_worlds_collide": {"strict": ["heavy"], "always": ["barnacle_grapple"]},
    },
    map_gates={
        # Part 3 is where the grapple lies; part 4 is where you need it.
        "of4a4": {"always": ["barnacle_grapple"]},
    },
)

# Six consoles for the six missions after the tram ride, which has none: the
# same shape as Half-Life and Opposing Force. Names come from `titles.txt`, which
# is also where the seventh chapter came from: `BA_TELEPORTTITLE` is "A Leap of
# Faith", the trip to Xen and back, and grouping it in with Focal Point left one
# console with no mission to open.
#
# It brings no weapons of its own: in Sven Co-op it uses Half-Life's, down to the
# crowbar. Its only unique pickups are the armour vest and helmet, which are
# armour top-ups rather than items.
BLUE_SHIFT = Campaign(
    key="blue_shift",
    name="Blue Shift",
    option="include_blue_shift",
    missions_option="blue_shift_missions_required",
    chapters=[
        ("bs_living_quarters", "Living Quarters Outbound", ["ba_tram1", "ba_tram2", "ba_tram3"]),
        ("bs_insecurity", "Insecurity",
         ["ba_security1", "ba_security2", "ba_maint", "ba_elevator"]),
        ("bs_duty_calls", "Duty Calls",
         ["ba_canal1", "ba_canal1b", "ba_canal2", "ba_canal3"]),
        ("bs_captive_freight", "Captive Freight",
         ["ba_yard1", "ba_yard2", "ba_yard3", "ba_yard3a", "ba_yard3b",
          "ba_yard4", "ba_yard4a", "ba_yard5", "ba_yard5a"]),
        ("bs_focal_point", "Focal Point",
         ["ba_teleport1", "ba_xen1", "ba_xen2", "ba_xen3", "ba_xen4", "ba_xen5",
          "ba_xen6"]),
        ("bs_power_struggle", "Power Struggle",
         ["ba_teleport2", "ba_power1", "ba_power2"]),
        # The escape, and the last panel on the wall: so this is Blue Shift's
        # finale rather than Power Struggle.
        ("bs_leap_of_faith", "A Leap Of Faith", ["ba_outro"]),
    ],
    # No console for the tram ride, so these six cover the six after it, in the
    # order they are labelled in the hub: Insecurity, Duty Calls, Captive
    # Freight, Focal Point, Power Struggle, A Leap Of Faith.
    consoles=[None] + [f"bs_ch{n:02d}" for n in range(1, 7)],
    goal_chapter="bs_leap_of_faith",
    short="bs",
    armour_item="Security Armor",
    # A Leap Of Faith is the escape cutscene, not a level: Barney is teleported
    # through three scenes and the credits roll. Clearing it on its own says
    # nothing, so Blue Shift's goal is the pair: Power Struggle finished, then
    # the outro watched through to its `game_end`.
    goal_requires="bs_power_struggle",
    endgame_chapters=["bs_leap_of_faith"],
    # The tram ride again, from the other end of the shift.
    intro_chapter="bs_living_quarters",
    # Barney swings the same crowbar Gordon does.
    melee={"Crowbar": ["weapon_crowbar"]},
    # The gun range guard hands it over; there is no glock entity in either
    # security map, so the derived anchor landed in the yards instead.
    weapon_anchors={"Glock": "ba_security2"},
    # Focal Point part 3 (`ba_xen2`): the snarks are in the chumtoad cave at the bottom of
    # the pit, too dark to find without the flashlight at any logic difficulty.
    weapon_source_gates={"ba_xen2": {"Snarks": {"always": ["flashlight"]}}},
    # Barney has no HEV suit. Sven Co-op leaves an `item_suit` at the tram
    # spawn so the HUD works, which is not a moment worth a check.
    no_first_check=["HEV Suit"],
    gates={
        # Insecurity and Duty Calls stay ungated for the same reason: Barney is
        # armed with a crowbar and a borrowed pistol for the early shift, and a
        # campaign needs more than one legal place to begin.
        "bs_captive_freight": {"strict": ["ranged"]},
        "bs_focal_point": {"strict": ["ranged"]},
        "bs_power_struggle": {"strict": ["ranged"]},
        "bs_leap_of_faith": {"strict": ["ranged"]},
    },
    map_gates={
        # Duty Calls: past its first health charger and the crowbars, the way on
        # is opened by shooting an explosive barrel. Nothing melee reaches it,
        # so from part 2 on the mission needs a ranged weapon or the RPG at any
        # logic difficulty. The door stays ungated, so it can still start a run.
        "ba_canal1b": {"always": ["barrel_shooter"]},
        # Captive Freight: part 4 on is dark enough that strict logic wants the
        # flashlight.
        "ba_yard3a": {"strict": ["flashlight"]},
    },
)

# Three consoles, three episodes. Its check placement is still the plain shape
# every campaign gets for free: a check per map, per mission, per charger and
# per weapon: and the only logic it asserts is that you do not walk into
# Episode 2 or 3 with nothing but a melee weapon. `th_escape` is a standalone
# bonus map rather than part of any episode, so it is left out.
THEY_HUNGER = Campaign(
    key="they_hunger",
    name="They Hunger",
    option="include_they_hunger",
    missions_option="they_hunger_missions_required",
    chapters=[
        ("th_episode_1", "They Hunger: Episode 1",
         ["th_ep1_00", "th_ep1_01", "th_ep1_02", "th_ep1_03", "th_ep1_04", "th_ep1_05"]),
        ("th_episode_2", "They Hunger: Episode 2",
         ["th_ep2_00", "th_ep2_01", "th_ep2_02", "th_ep2_03", "th_ep2_04"]),
        ("th_episode_3", "They Hunger: Episode 3",
         ["th_ep3_00", "th_ep3_01", "th_ep3_02", "th_ep3_03", "th_ep3_04",
          "th_ep3_05", "th_ep3_06", "th_ep3_07"]),
    ],
    consoles=[f"th_ep{n:02d}" for n in range(1, 4)],
    goal_chapter="th_episode_3",
    short="th",
    weapons={
        "Colt 1911": ["weapon_colt1911"],
        "Taurus": ["weapon_th_taurus"],
        "Sawed-Off Shotgun": ["weapon_sawedoff"],
        "Grease Gun": ["weapon_greasegun"],
        "Tommy Gun": ["weapon_tommygun"],
        "M14": ["weapon_m14"],
        "M16A1": ["weapon_m16a1"],
        "Tesla Gun": ["weapon_teslagun"],
        "Spanner": ["weapon_spanner"],
    },
    # From `models/hunger/hungerglobal.txt`, the model replacement list its maps
    # load: and read out of the models themselves, because the replacement
    # *filenames* lie: `v_hungercrowbar.mdl` is internally `v_umbrella.mdl` and
    # skinned `Umbrella_Base.bmp`. They Hunger's melee weapon is the umbrella.
    #
    # Only the three that stop being recognisable are renamed. Its .357 is a
    # detective's revolver and its crossbow is a crossbow, so those keep their
    # names; a shovel is not a pipe wrench, a stick of dynamite is not a hand
    # grenade, and an umbrella is certainly not a crowbar.
    weapon_aliases={
        "Crowbar": "Umbrella",
        "Pipe Wrench": "Shovel",
        "Hand Grenade": "TNT",
    },
    # Every one of these is a custom entity registered by They Hunger's own map
    # scripts (`scripts/maps/hunger/weapons/`), not a weapon the game ships, so
    # none of them can be handed over outside its maps.
    script_weapons=True,
    # The crowbar and the wrench are built into the game, so they exist
    # everywhere: they just look like an umbrella and a shovel while you are
    # here, which is the whole charm of opening a They Hunger run with one.
    #
    # The spanner is the deliberate rough edge. It is script-registered, so a
    # seed that starts you with it leaves you empty-handed on any map that is not
    # They Hunger's, and logic does not model that: everything past the point you
    # would have found your first melee weapon is technically out of logic until
    # a real weapon arrives. Offered anyway, because it is only reachable when
    # They Hunger is in the seed and it is that campaign's own weapon.
    melee={
        "Crowbar": ["weapon_crowbar"],
        "Pipe Wrench": ["weapon_pipewrench"],
        "Spanner": ["weapon_spanner"],
    },
    # Episode 1 is where you find your first guns, so it stays enterable with a
    # melee weapon and is the only episode that can be handed out at the start.
    # Everything after it expects you to be armed with something that shoots:
    # its own or another campaign's, since this group covers both.
    gates={
        "th_episode_2": {"strict": ["ranged_they_hunger"]},
        "th_episode_3": {"strict": ["ranged_they_hunger"]},
    },
)

# Afraid of Monsters is not shipped with Sven Co-op: the player installs it. One
# download holds two campaigns, Classic and Director's Cut, with their own maps
# and their own script-registered weapons. The portal has no console for either,
# so `!warp` is the only way in.
#
# Both map scripts hand out a loadout on spawn, which the plugin's own spawn
# sweep takes back off like any campaign .cfg's. Neither has chargers or a suit.
AOM_CLASSIC = Campaign(
    key="aom_classic",
    name="Afraid of Monsters",
    option="include_aom_classic",
    missions_option="aom_classic_missions_required",
    chapters=[
        ("aomc_prologue", "AoM: Prologue", ["aom_training", "aom_intro", "aom_nightmare"]),
        ("aomc_hospital", "AoM: Hospital", ["aom_hospital", "aom_hospital2", "aom_garage"]),
        ("aomc_alleys", "AoM: Alleys", ["aom_backalley", "aom_darkalley"]),
        ("aomc_city", "AoM: City", ["aom_city", "aom_city2", "aom_city3"]),
        ("aomc_sick", "AoM: Sick", ["aom_sick", "aom_sick2", "aom_sick3"]),
        ("aomc_forest", "AoM: Forest",
         ["aom_forest", "aom_forhouse", "aom_forest2", "aom_forest3"]),
        ("aomc_heaven", "AoM: Heaven", ["aom_heaven1", "aom_heaven2", "aom_end"]),
    ],
    consoles=[None] * 7,
    goal_chapter="aomc_heaven",
    intro_chapter="aomc_prologue",
    endgame_chapters=["aomc_heaven"],
    short="aom",
    weapons={
        "AoM Knife": ["weapon_clknife"],
        "AoM Beretta": ["weapon_clberetta"],
        "AoM Shotgun": ["weapon_clshotgun"],
        "AoM Desert Eagle": ["weapon_cldeagle"],
        "AoM AK-47": ["weapon_clak47"],
    },
    script_weapons=True,
    # No crowbar lies in either campaign's maps, but the game ships it and it is
    # the one melee weapon that works in every campaign of a seed.
    melee={"Crowbar": ["weapon_crowbar"], "AoM Knife": ["weapon_clknife"]},
    # The hospital is where the first guns are, so it and the prologue stay
    # enterable with a melee weapon.
    gates={
        key: {"strict": ["ranged_aom_classic"]}
        for key in ("aomc_alleys", "aomc_city", "aomc_sick", "aomc_forest", "aomc_heaven")
    },
)

AOM_DC_WEAPONS: dict[str, list[str]] = {
    "AoM DC Knife": ["weapon_dcknife"],
    "AoM DC Hammer": ["weapon_dchammer"],
    "AoM DC Axe": ["weapon_dcaxe"],
    "AoM DC P228": ["weapon_dcp228"],
    "AoM DC Beretta": ["weapon_dcberetta"],
    "AoM DC Glock": ["weapon_dcglock"],
    "AoM DC Shotgun": ["weapon_dcshotgun"],
    "AoM DC Desert Eagle": ["weapon_dcdeagle"],
    "AoM DC Revolver": ["weapon_dcrevolver"],
    "AoM DC MP5K": ["weapon_dcmp5k"],
    "AoM DC Uzi": ["weapon_dcuzi"],
    "AoM DC L85A1": ["weapon_dcl85a1"],
}


def aom_directors_cut(ending: int, middle: list[tuple[str, str, list[str]]],
                      forest: list[str]) -> Campaign:
    """One ending's run. Each ending has its own copy of every map, and they
    differ only between the sewer and the forest."""
    def chapter(key: str, name: str, maps: list[str]) -> tuple[str, str, list[str]]:
        return (f"aomdc{ending}_{key}", f"AoM DC{ending}: {name}",
                [f"aomdc_{ending}{m}" for m in maps])

    chapters = [
        chapter("prologue", "Prologue", ["training", "intro", "nightmare"]),
        chapter("hospital", "Hospital", ["hospital", "hospital2", "garage"]),
        chapter("alleys", "Alleys", ["backalley", "darkalley", "sewer"]),
        *(chapter(*entry) for entry in middle),
        chapter("forest", "Forest",
                forest + ["afterforest", "angforest", "forhouse", "forest2", "forest3"]),
        chapter("heaven", "Heaven", ["heaven1", "heaven2", "end"]),
    ]
    goal = chapters[-1][0]
    return Campaign(
        key=f"aom_dc{ending}",
        name=f"AoM Director's Cut (Ending {ending})",
        option="include_aom_directors_cut",
        variant=("aom_directors_cut_ending", ending),
        missions_option="aom_directors_cut_missions_required",
        chapters=chapters,
        consoles=[None] * len(chapters),
        goal_chapter=goal,
        intro_chapter=chapters[0][0],
        endgame_chapters=[goal],
        short=f"dc{ending}",
        weapons=AOM_DC_WEAPONS,
        script_weapons=True,
        melee={
            "Crowbar": ["weapon_crowbar"],
            **{name: AOM_DC_WEAPONS[name]
               for name in ("AoM DC Knife", "AoM DC Hammer", "AoM DC Axe")},
        },
        # Every L85A1 the maps place shares its spot with the map's own setup
        # entities, not with anything a player walks past.
        no_first_check=["AoM DC L85A1"],
        gates={key: {"strict": ["ranged_aom_dc"]} for key, _, _ in chapters[2:]},
    )


# Ending 4 is not a choice: it is a voted side door late in the other three.
AOM_DC1 = aom_directors_cut(
    1,
    [("city", "City", ["city", "city2", "cityx"]),
     ("road", "Road", ["ridingcar", "carforest"])],
    [],
)
AOM_DC2 = aom_directors_cut(
    2,
    [("city", "City", ["city", "city2", "city3"]),
     ("sick", "Sick", ["sick", "sick2"]),
     ("garden", "Garden", ["sorgarden", "sorgarden2"])],
    ["arforest"],
)
AOM_DC3 = aom_directors_cut(
    3,
    [("city", "City", ["city", "city2", "city3", "city4", "cityz"]),
     ("sick", "Sick", ["sick", "sick2"]),
     ("garden", "Garden", ["sorgarden", "sorgarden2"])],
    ["arforest"],
)

CAMPAIGNS: list[Campaign] = [
    HALF_LIFE, OPPOSING_FORCE, BLUE_SHIFT, THEY_HUNGER,
    AOM_CLASSIC, AOM_DC1, AOM_DC2, AOM_DC3,
]

# The campaign that is always safe to fall back on when a YAML disables
# everything. Also the one whose data predates the others, hence its ids.
DEFAULT_CAMPAIGN = HALF_LIFE.key

CAMPAIGN_BY_KEY: dict[str, Campaign] = {c.key: c for c in CAMPAIGNS}

# --- Derived tables -------------------------------------------------------
#
# Everything below is assembled from CAMPAIGNS. Nothing here is editorial.

CHAPTERS: list[tuple[str, str, list[str]]] = [
    chapter for campaign in CAMPAIGNS for chapter in campaign.chapters
]

CAMPAIGN_OF_CHAPTER: dict[str, str] = {
    key: campaign.key for campaign in CAMPAIGNS for key, _, _ in campaign.chapters
}

GOAL_CHAPTERS: dict[str, str] = {c.goal_chapter: c.key for c in CAMPAIGNS}

# Finale -> the one mission that must be cleared before it opens, for the
# campaigns that pair the two. Absent everywhere else.
GOAL_REQUIRES: dict[str, str] = {
    c.goal_chapter: c.goal_requires for c in CAMPAIGNS if c.goal_requires
}

# Missions credited when their last map ends rather than when it loads.
# `{map: [(trigger type, targetname, name)]}`, every campaign's fired checks.
FIRED_CHECKS: dict[str, list[tuple[str, str, str]]] = {
    map_name: checks
    for campaign in CAMPAIGNS
    for map_name, checks in campaign.fired_checks.items()
}

ENDGAME_CHAPTERS: set[str] = {
    key for campaign in CAMPAIGNS for key in campaign.endgame_chapters
}

# The scene-setting mission of each campaign that has one, dropped together by
# `exclude_intro_missions`.
INTRO_CHAPTERS: dict[str, str] = {
    c.intro_chapter: c.key for c in CAMPAIGNS if c.intro_chapter
}

CHAPTER_GATES: dict[str, dict[str, list[str]]] = {
    key: gates for campaign in CAMPAIGNS for key, gates in campaign.gates.items()
}

# Gates that start partway through a mission, keyed by the map they begin on.
# Emitted onto the chapter that owns the map, so the apworld can hang the rule on
# the seam between two parts rather than on the mission door.
MAP_GATES: dict[str, dict[str, list[str]]] = {
    map_name: gates
    for campaign in CAMPAIGNS
    for map_name, gates in campaign.map_gates.items()
}

# Console targetname base -> chapter key, for every console the hub has.
PORTAL_CONSOLES: dict[str, str] = {
    console: key
    for campaign in CAMPAIGNS
    for console, (key, _, _) in zip(campaign.consoles, campaign.chapters)
    if console is not None
}

# --- Weapons --------------------------------------------------------------

WEAPON_ITEMS: dict[str, list[str]] = {
    name: classnames
    for campaign in CAMPAIGNS
    for name, classnames in campaign.weapons.items()
}

# Every campaign that declares a weapon, the first one being who introduced it.
# More than one only for the Director's Cut endings, which share an arsenal.
WEAPON_DECLARERS: dict[str, list[str]] = {}
for _campaign in CAMPAIGNS:
    for _name in _campaign.weapons:
        WEAPON_DECLARERS.setdefault(_name, []).append(_campaign.key)

WEAPON_CAMPAIGN: dict[str, str] = {
    name: keys[0] for name, keys in WEAPON_DECLARERS.items()
}

# Weapons that may only be handed over on their own campaign's maps, as
# classname -> the campaigns whose scripts define them.
#
# They Hunger's whole arsenal is like this: the spanner, the tommy gun, the tesla
# gun and the rest are custom entities its map scripts register, so on any other
# campaign's map the classname does not exist and `GiveNamedItem` has nothing to
# make. They still shuffle inside a They Hunger seed; they just cannot travel.
# Everything Half-Life and Opposing Force ship is in server.dll and travels fine.
RESTRICTED_CLASSNAMES: dict[str, list[str]] = {
    classname: WEAPON_DECLARERS[name]
    for campaign in CAMPAIGNS
    if campaign.script_weapons
    for name, classnames in campaign.weapons.items()
    for classname in classnames
}

# --- Unreachable placements ------------------------------------------------

# Chargers the BSP places that no player in this port can get to.
#
# Valve cut a chapter into maps by building the seam room into both halves, and
# single-player Half-Life lets you walk back through a transition into the copy.
# Sven Co-op's transitions are one way, so the copy on the far side is sealed:
# you arrive behind the wall it is on and nothing takes you back. The entity is
# still in the map, the derived table still finds it, and the check it produced
# could never be sent: which under `accessibility: full` holds the whole seed
# on a location nobody can collect.
#
# Keyed `{map: {classname:model, ...}}`, exactly how a charger's location id is
# keyed, so dropping one here leaves every other id untouched. The chargers the
# map keeps *are* renumbered, because they are numbered by distance from the
# spawn and the display name is all that depends on that.
#
# This cannot be derived. Whether a room is walled off is geometry, not entity
# data, so every entry here comes from someone playing the map and finding they
# could not reach it.
UNREACHABLE_CHARGERS: dict[str, set[str]] = {
    # Unforeseen Consequences, Part 2. `*1` is the health charger from the end of
    # Part 1, rebuilt 451 units from where Part 2 drops you and on the other side
    # of the wall you arrive behind.
    "hl_c02_a2": {"func_healthcharger:*1"},
    # Pit Worm's Nest, Part 2. Both of this map's health chargers come as a pair
    # with one half out of reach: `*76` sits 69 units above `*75` at the same
    # spot, and `*202` mirrors `*203` across the pit. In each pair only the one
    # left here can be used. Reported from play 2026-08-15.
    "of4a2": {"func_healthcharger:*76", "func_healthcharger:*202"},
    # Pit Worm's Nest, Part 3, which rebuilds that same pit room: `*138` and
    # `*137` sit at the very coordinates Part 2's pair does. The sealed half is
    # the *other* one here: Part 3 drops you on the far side, so it is the
    # `-544` copy that cannot be reached rather than the `+544` one.
    "of4a3": {"func_healthcharger:*138"},
}

# Gates on a single location, `{map: {"classname:model": gates}}`, for a check
# that sits past a requirement its mission and map do not have. The same
# `strict` / `always` shape as a mission gate.
LOCATION_GATES: dict[str, dict[str, dict[str, list[str]]]] = {
    # Pit Worm's Nest, Part 2: the healing pool is across the gap the grapple
    # crosses, which part 3 is where you find it.
    "of4a2": {"trigger_hurt:*143": {"always": ["barnacle_grapple"]}},
    # Vicarious Reality, Part 1: the healing pool is only reached by
    # self-teleporting with the displacer. Reported from play 2026-09-30.
    "of3a4": {"trigger_hurt:*247": {"always": ["displacer_cannon"]}},
    # Crush Depth, Part 2: the health charger is past a displacer teleport.
    "of3a2": {"func_healthcharger:*39": {"always": ["displacer_cannon"]}},
    # Pit Worm's Nest, Part 1: the pool is in the displacer's Xen room, not the
    # biodome. Once listed as sealed; reported reachable from play 2026-09-30.
    "of4a1": {"trigger_hurt:*10": {"always": ["displacer_cannon"]}},
    # Opposing Force's other displacer Xen rooms, once listed as sealed (a flood
    # fill cannot see the displacer's teleport). Each pool is reached through
    # its map's `info_displacer_xen_target`. Confirmed from play 2026-09-30.
    "of5a1": {"trigger_hurt:*160": {"always": ["displacer_cannon"]}},
    "of5a2": {"trigger_hurt:*101": {"always": ["displacer_cannon"]}},
    "of6a1": {"trigger_hurt:*45": {"always": ["displacer_cannon"]}},
    "of6a4": {"trigger_hurt:*78": {"always": ["displacer_cannon"]}},
    "of6a4b": {"trigger_hurt:*115": {"always": ["displacer_cannon"]}},
}

# What you start with when nothing randomises it: the crowbar, as it always was.
# `random_starting_weapon` replaces the melee half with one of MELEE_STARTERS,
# chosen per seed and sent through the snapshot rather than living here.
STARTING_WEAPONS = ["weapon_crowbar", "weapon_medkit"]

# Always yours whatever else changes.
FIXED_STARTING_WEAPONS = ["weapon_medkit"]

# Every melee weapon any campaign could open you with, as display name ->
# classnames. Names that are also weapon items (the wrench, the knife, the
# spanner) drop out of the pool for the seed that starts you with them.
MELEE_STARTERS: dict[str, list[str]] = {
    name: classnames
    for campaign in CAMPAIGNS
    for name, classnames in campaign.melee.items()
}

# campaign key -> {item name: what that campaign calls it}. Display only.
# campaign key -> {item name: the map its "first" check belongs on}.
WEAPON_ANCHORS: dict[str, dict[str, str]] = {
    campaign.key: campaign.weapon_anchors
    for campaign in CAMPAIGNS
    if campaign.weapon_anchors
}

WEAPON_ALIASES: dict[str, dict[str, str]] = {
    campaign.key: campaign.weapon_aliases
    for campaign in CAMPAIGNS
    if campaign.weapon_aliases
}

MELEE_CAMPAIGNS: dict[str, list[str]] = {}
for _campaign in CAMPAIGNS:
    for _name in _campaign.melee:
        MELEE_CAMPAIGNS.setdefault(_name, []).append(_campaign.key)

# Optional items, controlled by YAML toggles.
OPTIONAL_ITEMS: dict[str, list[str]] = {
    "HEV Suit": ["item_suit"],
    "Long Jump Module": ["item_longjump"],
    # Blue Shift's armour: the guard's vest and helmet. Both are pickups the
    # campaign leaves lying about, so both are what its "First" check is for,
    # and both are refused until the item arrives: armour you cannot wear.
    "Security Armor": ["item_armorvest", "item_helmet"],
}

# Optional items whose pickup is another item's entity, as `{item: (class,
# classnames)}`. The PCV is Opposing Force's `item_suit` in `of1a1`, where its
# "First" check already sits (it is the HEV Suit's anchor there, shown as the
# PCV). The classname stays the HEV Suit's to gate; what the PCV gates is armour
# on Opposing Force's maps. The flashlight is a key, not an entity.
EQUIPMENT_SHARING_PICKUP: dict[str, tuple[str, list[str]]] = {
    "PCV": ("progression", ["item_suit"]),
    # Progression: Blue Shift's dark stretches name it in their gates.
    "Flashlight": ("progression", []),
}

# Abilities: present only when their YAML toggle is on, absent (not granted)
# when it is off.
ABILITY_ITEMS: dict[str, str] = {
    "Melee Throw": "useful",
    # Several copies, each a step up `sv_airaccelerate`; see the world's
    # `data/__init__.py` for the ladder.
    "Progressive Air Acceleration": "useful",
}

# Every classname the plugin holds back until its item arrives, mapped to that
# item. A seed's starting weapons are checked ahead of this table, so a classname
# in here is still yours from the first spawn if the seed started you with it:
# which is how the crowbar is free in a default seed and something to find in one
# that opened on a wrench.
CLASSNAME_TO_ITEM: dict[str, str] = {
    classname: item
    for table in (WEAPON_ITEMS, OPTIONAL_ITEMS)
    for item, classnames in table.items()
    for classname in classnames
}

# --- Chargers -------------------------------------------------------------
#
# The wall-mounted health and HEV units. Every one placed in a map is a check:
# they are fixed, obvious, and spread through the levels, so finding one is a
# real piece of exploration rather than an arbitrary milestone.

CHARGER_CLASSNAMES: dict[str, str] = {
    "func_healthcharger": "Health Charger",
    "func_recharge": "HEV Charger",
}

# Xen's healing pools, which are checks for the same reason the wall units are:
# fixed, obvious, and the only thing on Xen that gives health back. A pool is a
# `trigger_hurt` with *negative* damage: the same entity as every hazard in the
# campaign, so the sign is the whole test. Checked by standing in one; under
# `chargesanity`, like the wall units.
HEALING_POOL_CLASSNAMES: dict[str, str] = {
    "trigger_hurt": "Healing Pool",
}

# --- Logic groups ---------------------------------------------------------

# Deliberately no They Hunger weapons in any of these groups. They cannot be
# carried outside its maps, so counting a tommy gun as "you have a gun" would let
# strict logic expect you to walk into We've Got Hostiles armed with something the
# engine will not give you there. They Hunger's own missions have no gates, so the
# groups lose nothing by leaving them out.

RANGED_WEAPONS = [
    "Glock",
    ".357 Magnum",
    "MP5",
    "Shotgun",
    "Crossbow",
    "Tau Cannon",
    "Gluon Gun",
    "Hivehand",
    "Snarks",
    # Opposing Force
    "Desert Eagle",
    "SAW",
    "Sniper Rifle",
    "Displacer Cannon",
    "Spore Launcher",
]

# Weapon items that only let the weapon be picked up, never put it in hands.
# Sven Co-op's shock roach is a carried item: nothing else can be drawn until it
# is dropped, so the plugin never grants it. Holding the item proves nothing
# about what the player can fight with, so it is in no requirement group and is
# useful rather than progression.
PICKUP_ONLY_WEAPONS = ["Shock Roach"]

# Enough punch to kill an armoured target in reasonable time.
HEAVY_WEAPONS = [
    "RPG",
    "Tau Cannon",
    "Gluon Gun",
    "Crossbow",
    ".357 Magnum",
    "Shotgun",
    "MP5",
    "SAW",
    "Sniper Rifle",
]

# The same question asked inside They Hunger, where its own guns count.
#
# It needs a group of its own because its weapons are script-registered and
# cannot be carried anywhere else: putting a tommy gun in `ranged` would let
# strict logic send you into We've Got Hostiles holding something the engine will
# not give you there. Half-Life's and Opposing Force's weapons are built into the
# game, so they work here as well and are included.
RANGED_WEAPONS_THEY_HUNGER = RANGED_WEAPONS + [
    "Colt 1911",
    "Taurus",
    "Sawed-Off Shotgun",
    "Grease Gun",
    "Tommy Gun",
    "M14",
    "M16A1",
    "Tesla Gun",
]

# The same again for Afraid of Monsters, whose guns are just as tied to its maps.
RANGED_WEAPONS_AOM_CLASSIC = RANGED_WEAPONS + [
    "AoM Beretta", "AoM Shotgun", "AoM Desert Eagle", "AoM AK-47",
]
RANGED_WEAPONS_AOM_DC = RANGED_WEAPONS + [
    "AoM DC P228", "AoM DC Beretta", "AoM DC Glock", "AoM DC Shotgun",
    "AoM DC Desert Eagle", "AoM DC Revolver", "AoM DC MP5K", "AoM DC Uzi",
    "AoM DC L85A1",
]

EXPLOSIVES = ["RPG", "Hand Grenade", "Satchel Charge", "Tripmine", "Spore Launcher"]

# Usable while swimming: the crowbar is, but ichthyosaurs realistically are not
# a melee fight, and grenades/tripmines do not work underwater.
UNDERWATER_WEAPONS = [
    "Glock", ".357 Magnum", "MP5", "Crossbow", "Tau Cannon", "Gluon Gun", "Hivehand",
    "Desert Eagle",
]

# --- Monster locations ----------------------------------------------------
#
# `(display name, requirement group or None)`. A monster only becomes a location
# in maps where the BSP actually contains one. Requirements are attached to the
# kill itself, which is how "you need a real weapon for this part of the level"
# is expressed without inventing sub-regions.

NOTABLE_MONSTERS: dict[str, tuple[str, str | None]] = {
    "monster_gargantua": ("Gargantua", "explosives"),
    "monster_bigmomma": ("Gonarch", "heavy"),
    "monster_nihilanth": ("Nihilanth", "heavy"),
    "monster_tentacle": ("Tentacle", None),
    "monster_ichthyosaur": ("Ichthyosaur", "underwater"),
    "monster_apache": ("Apache", "heavy"),
    "monster_osprey": ("Osprey", "heavy"),
    "monster_alien_grunt": ("Alien Grunt", "ranged"),
    "monster_alien_controller": ("Alien Controller", "ranged"),
    "monster_human_assassin": ("Assassin", "ranged"),
    "monster_sentry": ("Sentry Turret", "ranged"),
    "monster_turret": ("Ceiling Turret", "ranged"),
    "monster_miniturret": ("Mini Turret", "ranged"),
}

# Weapons no map places, only a monster that carries one and drops it when it
# dies: `{weapon classname: [monster classnames]}`. A carrier, or a maker that
# spawns one, counts as a copy of the weapon, and its source is marked as an
# enemy's drop so `!find` can say so.
WEAPON_CARRIERS: dict[str, list[str]] = {
    "weapon_shockrifle": ["monster_shocktrooper", "monster_shocktrooper_repel"],
}

# Single-weapon groups. A gate naming several groups requires one item from each,
# so a group of one is how "this exact weapon" is expressed.
REQUIREMENT_GROUPS: dict[str, list[str]] = {
    "ranged": RANGED_WEAPONS,
    "ranged_they_hunger": RANGED_WEAPONS_THEY_HUNGER,
    "ranged_aom_classic": RANGED_WEAPONS_AOM_CLASSIC,
    "ranged_aom_dc": RANGED_WEAPONS_AOM_DC,
    "heavy": HEAVY_WEAPONS,
    "explosives": EXPLOSIVES,
    "underwater": UNDERWATER_WEAPONS,
    "tau_cannon": ["Tau Cannon"],
    "rpg": ["RPG"],
    # Anything that sets off Duty Calls' explosive barrel, checked in play
    # 2026-10-01: guns, the RPG, grenades, satchels and snarks do; the
    # hivehand, the grapple and tripmines do not.
    "barrel_shooter": [w for w in RANGED_WEAPONS if w != "Hivehand"]
    + ["RPG", "Hand Grenade", "Satchel Charge"],
    "barnacle_grapple": ["Barnacle Grapple"],
    "displacer_cannon": ["Displacer Cannon"],
    # Every fighting weapon but the RPG. A gate checks each group on its own,
    # so the RPG alone satisfies `heavy` and `explosives` both; naming this
    # beside them asks for a second weapon.
    "not_rpg": list(dict.fromkeys(
        w for w in RANGED_WEAPONS + HEAVY_WEAPONS + EXPLOSIVES if w != "RPG")),
    "flashlight": ["Flashlight"],
}

# --- Which location types to generate -------------------------------------
#
# The entity-derived types (individual weapon pickups, "first kill of a
# gargantua", kill-count milestones) produced a lot of checks that read as
# arbitrary in play: the apache and tentacle at the start of Surface Tension are
# scenery you run past, not objectives.
#
# So a location is one of three things:
#   - "you got to this part of the campaign": one per map, plus one per mission
#     for finishing it.
#   - "you found a charger": one per health or HEV unit placed in a map.
#   - "you found a weapon for the first time": one per weapon, for the whole
#     campaign rather than per map. The same shotgun in three levels is one
#     discovery, which is what made the old per-map `pickup` type feel arbitrary.
#
# The generators for the other types are still here and still correct. Add the
# names back to re-enable them once we have worked out which ones earn a check.
ENABLED_LOCATION_TYPES = {
    "map_reached",
    "chapter_complete",
    "charger",
    "weapon_pickup",
    "microwave",
    # "pickup",  # the per-map variant, superseded by weapon_pickup
    # "kill",
    # "kill_count",
}

# --- Sizing ---------------------------------------------------------------

# Maps that end up with fewer locations than this get topped up with kill-count
# milestones, so sparse maps (most of Xen) still carry checks.
MIN_LOCATIONS_PER_MAP = 4

# Kill-count milestone thresholds, as a fraction of the map's placed monster count.
KILL_MILESTONE_FRACTIONS = [0.25, 0.5, 0.75]

# Monsters that are scenery or non-hostile and should not count toward anything.
IGNORED_MONSTERS = {
    "monster_scientist_dead",
    "monster_barney_dead",
    "monster_hgrunt_dead",
    "monster_hevsuit_dead",
    "monster_sitting_scientist",
    "monster_cockroach",
    "monster_rat",
    "monster_furniture",
    "monster_gman",
    "monster_generic",
    "monster_flyer_flock",
    "monster_leech",
}

# --- ID space -------------------------------------------------------------

ITEM_ID_BASE = 7_710_000
LOCATION_ID_BASE = 7_720_000
