"""Generate `apworld/half_life_sven/data/` from the shipped BSPs.

The Half-Life campaign maps are the source of truth for what a location can be:
we only ever create a check for something that provably exists in the map file.
The generated JSON is committed, so neither the apworld nor the client needs Sven
Co-op installed: only this tool does.

Output is one file per campaign under `data/campaigns/`, plus `data/index.json`
for what is genuinely shared: the data version, the weapon pool, the logic groups
and the starting weapons. `data/__init__.py` merges them back into the single
dict the rest of the project reads.

Usage:
    python tools/build_campaign_data.py --maps "<...>/svencoop/maps"
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
from collections.abc import Iterable
from pathlib import Path

import suspension_layout as sus
from bsp_entities import brush_model_bounds, brush_model_centres, load_map
from campaign_layout import (
    PICKUP_ONLY_WEAPONS,
    CAMPAIGNS,
    CAMPAIGN_OF_CHAPTER,
    CHAPTERS,
    ABILITY_ITEMS,
    CHARGER_CLASSNAMES,
    CLASSNAME_TO_ITEM,
    EQUIPMENT_SHARING_PICKUP,
    FIRED_CHECKS,
    HEALING_POOL_CLASSNAMES,
    DEFAULT_CAMPAIGN,
    ENABLED_LOCATION_TYPES,
    ENDGAME_CHAPTERS,
    GOAL_CHAPTERS,
    GOAL_REQUIRES,
    IGNORED_MONSTERS,
    ITEM_ID_BASE,
    KILL_MILESTONE_FRACTIONS,
    LOCATION_GATES,
    LOCATION_ID_BASE,
    MAP_GATES,
    MIN_LOCATIONS_PER_MAP,
    NOTABLE_MONSTERS,
    OPTIONAL_ITEMS,
    REQUIREMENT_GROUPS,
    RESTRICTED_CLASSNAMES,
    UNREACHABLE_CHARGERS,
    WEAPON_ALIASES,
    STARTING_WEAPONS,
    WEAPON_CAMPAIGN,
    WEAPON_CARRIERS,
    WEAPON_DECLARERS,
    WEAPON_ITEMS,
    CHAPTER_GATES,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "apworld" / "half_life_sven" / "data"
INDEX_NAME = "index.json"
CAMPAIGN_SUBDIR = "campaigns"

# Trigger types for the arcade maps. Named like the campaign ones because the
# world filters both the same way, by trigger type.
SUSPENSION_SECTION = "suspension_section"
SUSPENSION_CLEAR = "suspension_clear"
SUSPENSION_AWARD = "suspension_award"

# Append-only registry of every id ever handed out.
#
# Ids used to be positional, which meant changing which location types are
# generated silently reassigned all of them: an existing seed would resolve a
# check to whatever location now happened to sit at that index. Keys here are
# derived from what a location *is*, not where it lands in the list, and an id is
# never reused for something else.
IDS_PATH = REPO_ROOT / "apworld" / "half_life_sven" / "data" / "ids.json"

SUPPLY_CLASSNAMES = {
    "item_battery": "Battery",
    "item_healthkit": "Health Kit",
}


def part_label(chapter_maps: list[str], map_name: str) -> str:
    """`Part 3` for multi-map chapters, empty for single-map ones."""
    if len(chapter_maps) == 1:
        return ""
    return f"Part {chapter_maps.index(map_name) + 1}"


def spawn_point(ents: list[dict[str, str]]) -> tuple[float, float, float] | None:
    """Where players arrive, for numbering things in the order they meet them."""
    for classname in ("info_player_start", "info_player_deathmatch"):
        for entity in ents:
            if entity.get("classname", "") == classname and entity.get("origin"):
                return entity_origin(entity["origin"])
    return None


# How much dearer a unit of height is than a unit of floor, for judging how far
# away something really is. The same weighting `!find` uses in game: 800 units
# across a floor is a walk, 800 units up is a hunt for the stairs.
VERTICAL_PENALTY = 3.0


def walk_score(
    origin: tuple[float, float, float], target: tuple[float, float, float]
) -> float:
    dx = target[0] - origin[0]
    dy = target[1] - origin[1]
    dz = target[2] - origin[2]
    return math.hypot(dx, dy) + VERTICAL_PENALTY * abs(dz)


def entity_origin(raw: str) -> tuple[float, float, float]:
    parts = raw.split()
    if len(parts) != 3:
        return (0.0, 0.0, 0.0)
    try:
        return (float(parts[0]), float(parts[1]), float(parts[2]))
    except ValueError:
        return (0.0, 0.0, 0.0)


def normalise_origin(raw: str) -> str:
    """`0 80 0` as the running game will report it, or "" for no offset.

    Written as integers because that is what the engine hands back for a brush
    entity's origin and what the plugin will rebuild the key from; a mapper's
    "0 80.0 0" and the engine's "0 80 0" have to be the same string.
    """
    parts = raw.split()
    if len(parts) != 3:
        return ""
    try:
        values = [int(round(float(p))) for p in parts]
    except ValueError:
        return ""
    if not any(values):
        return ""  # no offset; this is the brush where the compiler put it
    return " ".join(str(v) for v in values)


def is_charger_unit(entity: dict[str, str]) -> bool:
    """Is this entity something chargesanity makes a check of?

    The wall units always are. A `trigger_hurt` only when its damage is
    negative, which is what makes it a healing pool rather than lava.
    """
    classname = entity.get("classname", "")
    if classname in CHARGER_CLASSNAMES:
        return True
    if classname in HEALING_POOL_CLASSNAMES:
        try:
            return float(entity.get("dmg", "0")) < 0
        except ValueError:
            return False
    return False


def brush_model_index(entity: dict[str, str]) -> int:
    """Numeric part of a brush entity's `*N` model, for a deterministic order."""
    model = entity.get("model", "")
    return int(model[1:]) if model[1:].isdigit() else -1


def weapon_display(classname: str) -> str:
    """Human name for a pickup classname, falling back to a tidied classname."""
    item = CLASSNAME_TO_ITEM.get(classname)
    if item:
        return item
    tidy = classname.replace("weapon_", "").replace("item_", "").replace("_", " ")
    return tidy.title()


class IdRegistry:
    """Append-only map of stable key -> id, persisted across regenerations."""

    def __init__(self, path: Path) -> None:
        self.path = path
        if path.exists():
            self.data: dict[str, dict[str, int]] = json.loads(
                path.read_text(encoding="utf-8")
            )
        else:
            self.data = {}
        self.data.setdefault("locations", {})
        self.data.setdefault("items", {})

    def get(self, kind: str, key: str, base: int) -> int:
        table = self.data[kind]
        if key not in table:
            # Next free id, never one that has been retired: an id must not come
            # to mean a different location than it did in an existing seed.
            table[key] = base + len(table)
        return table[key]

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=1, sort_keys=True) + "\n",
                             encoding="utf-8")

    def fingerprint(self, live: Iterable[str] = ()) -> str:
        """Short digest of the id map *and* of what this build actually uses.

        Written into both the apworld and the plugin's data file so a mismatched
        pair can be detected instead of quietly sending the wrong checks.

        The registry alone is not enough, because it is append-only: *removing* a
        location leaves it untouched, so the two halves agreed on the version
        while disagreeing on the location set. That is the worse direction of the
        mismatch: an apworld holding a check the plugin will never send is a
        seed nobody can finish: and it went undetected when Unforeseen
        Consequences lost its sealed-off charger.
        """
        payload = json.dumps(
            {"registry": self.data, "live": sorted(live)}, sort_keys=True
        ).encode("utf-8")
        return hashlib.sha1(payload).hexdigest()[:12]


def live_ids(locations: Iterable[dict], items: Iterable[dict]) -> list[str]:
    """The ids a build actually ships, as the fingerprint's input."""
    return (
        [f"L{location['id']}" for location in locations]
        + [f"I{item['id']}" for item in items]
    )


def location_key(chapter_key: str, map_name: str, trigger: dict) -> str:
    """Identity of a location, independent of its wording or list position."""
    kind = trigger["type"]
    if kind == "pickup":
        arg = ",".join(trigger["classnames"])
    elif kind == "kill":
        arg = trigger["classname"]
    elif kind == "kill_count":
        arg = str(trigger["count"])
    elif kind == "chapter_complete":
        arg = trigger["chapter"]
    elif kind == "charger":
        # The origin is only present on a brush shared by two chargers, so every
        # key written before this change is byte-identical to what it was.
        arg = f"{trigger['classname']}:{trigger['model']}"
        if trigger.get("origin"):
            arg += f"@{trigger['origin']}"
    elif kind == "weapon_pickup":
        # A campaign-wide location: its identity is the weapon, not where the
        # earliest copy happens to sit. Anchoring the key to the map would
        # renumber it if a nearer pickup were ever found.
        #
        # Half-Life's spelling of this key predates the other campaigns and is
        # kept exactly as it was, so its ids do not move. Every other campaign
        # scopes the key to itself, since each one gets its own "first shotgun".
        weapon = ",".join(sorted(trigger["classnames"]))
        campaign = CAMPAIGN_OF_CHAPTER.get(chapter_key, DEFAULT_CAMPAIGN)
        if campaign == DEFAULT_CAMPAIGN:
            return f"*|*|{kind}|{weapon}"
        return f"{campaign}|*|{kind}|{weapon}"
    elif kind in (SUSPENSION_SECTION, SUSPENSION_CLEAR, SUSPENSION_AWARD):
        # Scoped by tier rather than by map: an arcade map is one map, and what
        # makes two of its checks different is the tier, the section and the
        # class. `*` is the classless variant, which a seed without classanity
        # uses in place of the eight per-class ones.
        difficulty = trigger["difficulty"]
        if kind == SUSPENSION_SECTION:
            arg = f"section|{trigger['section']}:{trigger['class'] or '*'}"
        elif kind == SUSPENSION_CLEAR:
            arg = f"clear|{trigger['class'] or '*'}"
        else:
            arg = f"award|{trigger['award']}"
        return f"{chapter_key}|{difficulty}|{arg}"
    else:
        arg = ""
    return f"{chapter_key}|{map_name}|{kind}|{arg}"


class LocationBuilder:
    """Assigns stable ids and guarantees unique, readable location names."""

    def __init__(self, registry: IdRegistry) -> None:
        self.registry = registry
        self.locations: list[dict] = []
        self._used_names: set[str] = set()

    def add(self, chapter: dict, map_name: str, base_name: str, trigger: dict,
            requires: str | None = None, prefixed: bool = True,
            position: tuple[float, float, float] | None = None,
            gates: dict | None = None) -> dict:
        # Campaign-wide locations skip the mission prefix: the mission is only
        # where logic hangs them, not where the player will find the thing.
        name = self._unique(f"{chapter['name']}: {base_name}" if prefixed else base_name)
        key = location_key(chapter["key"], map_name, trigger)
        location = {
            "id": self.registry.get("locations", key, LOCATION_ID_BASE),
            "name": name,
            "chapter": chapter["key"],
            "map": map_name,
            "trigger": trigger,
        }
        if requires:
            location["requires"] = requires
        # A gate on this one location, in a mission gate's shape. Absent for all
        # but a handful, and from data built before any existed.
        if gates:
            location["gates"] = gates
        # Where it is in the world, for `!find`. Whole units: the command is a
        # compass, and nobody needs a check located to the nearest thousandth.
        if position is not None:
            location["position"] = [int(round(value)) for value in position]
        self.locations.append(location)
        return location

    def _unique(self, name: str) -> str:
        if name not in self._used_names:
            self._used_names.add(name)
            return name
        for suffix in range(2, 100):
            candidate = f"{name} #{suffix}"
            if candidate not in self._used_names:
                self._used_names.add(candidate)
                return candidate
        raise RuntimeError(f"could not make {name!r} unique")


MAKER_CLASSNAMES = {"monstermaker", "squadmaker"}


def spawned_classname(entity: dict[str, str]) -> str:
    """What the entity puts in the map: a maker's monster, else itself."""
    classname = entity.get("classname", "")
    if classname in MAKER_CLASSNAMES:
        return entity.get("monstertype", "")
    return classname


def carried_by_hostile(entity: dict[str, str], wanted: set[str]) -> bool:
    """A monster (or a maker of one) that drops one of these weapons on death."""
    spawned = spawned_classname(entity)
    return any(spawned in WEAPON_CARRIERS.get(c, ()) for c in wanted)


def holds_weapon(entity: dict[str, str], wanted: set[str]) -> bool:
    """A copy of one of these weapons, lying about, spawned by a maker, or
    carried by an enemy that drops it.

    Crush Depth hands over the displacer from a `monstermaker`, which leaves no
    `weapon_displacer` in the map until it fires. No map places a shock roach at
    all: shock troopers carry them.

    Afraid of Monsters marks its survival-mode spares with a globalname and
    deletes them when survival is off, which the plugin always makes it. Its
    random spawns are a `weaponmaker` and count for nothing here: no one visit
    is sure to hold one.
    """
    if entity.get("globalname") == "survival_weapons":
        return False
    return spawned_classname(entity) in wanted or carried_by_hostile(entity, wanted)


def campaigns_holding(
    chapters: list[dict], entities: dict[str, list[dict[str, str]]],
    classnames: list[str],
) -> list[str]:
    """Every campaign whose maps actually contain one of these classnames.

    Read from the BSPs rather than taken from whichever campaign declared the
    item, because they are not the same question. Half-Life declares the shotgun,
    but Opposing Force and Blue Shift are full of them: and attributing the item
    to Half-Life alone left an Opposing Force seed with shotguns it could never be
    given the item for, so they sat in the levels permanently refused.
    """
    wanted = set(classnames)
    found: list[str] = []

    for chapter in chapters:
        campaign = chapter["campaign"]
        if campaign in found:
            continue
        for map_name in chapter["maps"]:
            if any(holds_weapon(e, wanted) for e in entities[map_name]):
                found.append(campaign)
                break

    return found


def weapon_sources(
    campaign, chapters: list[dict], entities: dict[str, list[dict[str, str]]],
    item_name: str, classnames: list[str],
) -> list[tuple[dict, str, dict | None]]:
    """Every mission's first copy of this weapon, as `(chapter, map, entity)`.

    Missions are played in any order, so the first copy in campaign order says
    nothing about which one a player meets first. Each mission's own first copy
    is a way to the check, and logic takes any of them. A hand-placed anchor
    stands in for its mission's copy with no entity, since it is handed over;
    copies nobody can reach are passed over for the next one in that mission.
    """
    wanted = set(classnames)
    forced = campaign.weapon_anchors.get(item_name)
    skip = set(campaign.unreachable_copies.get(item_name, ()))
    found: list[tuple[dict, str, dict | None]] = []
    for chapter in chapters:
        if forced in chapter["maps"]:
            found.append((chapter, forced, None))
            continue
        for map_name in chapter["maps"]:
            if map_name in skip:
                continue
            entity = next(
                (e for e in entities[map_name] if holds_weapon(e, wanted)), None
            )
            if entity is not None:
                found.append((chapter, map_name, entity))
                break
    if forced and not any(m == forced for _, m, _ in found):
        raise SystemExit(
            f"{campaign.key}: anchor map {forced} for {item_name} "
            f"is not in any of its missions"
        )
    return found


def source_record(
    campaign, item_name: str, chapter: dict, map_name: str, entity: dict | None,
) -> dict:
    """One way to a weapon check, as the apworld and the plugin read it."""
    record: dict = {"chapter": chapter["key"], "map": map_name}
    if entity is not None:
        record["position"] = [
            int(round(v)) for v in entity_origin(entity.get("origin", ""))
        ]
        # Only an enemy's drop is marked; anything else is lying about. Absent
        # from data built before carriers counted.
        if carried_by_hostile(entity, set(WEAPON_ITEMS.get(item_name, ()))):
            record["drop"] = "hostile"
    gates = campaign.weapon_source_gates.get(map_name, {}).get(item_name)
    if gates:
        record["gates"] = gates
    return record


def map_exits(
    ents: list[dict[str, str]], centres: dict[str, tuple[float, float, float]]
) -> list[list]:
    """`[[to map, x, y, z], ...]`: every changelevel on a map and where it is.

    A brush trigger at its brush's centre, a point one at its origin. One that
    something else fires (a Xen teleport, a scripted exit) still stands where
    the way on is, near enough to point at.
    """
    exits = []
    for entity in ents:
        if entity.get("classname") != "trigger_changelevel" or not entity.get("map"):
            continue
        centre = centres.get(entity.get("model", ""))
        offset = entity_origin(entity.get("origin", ""))
        if centre is None:
            if "origin" not in entity:
                continue
            centre = (0.0, 0.0, 0.0)
        exits.append([entity["map"]] + [int(round(centre[i] + offset[i])) for i in range(3)])
    return sorted(exits)


def find_map(maps_dirs: list[Path], map_name: str) -> Path:
    """The first folder holding this map. Campaigns a player installs
    themselves usually sit in `svencoop_addon/maps`, apart from the stock ones."""
    for maps_dir in maps_dirs:
        bsp = maps_dir / f"{map_name}.bsp"
        if bsp.exists():
            return bsp
    searched = ", ".join(str(d) for d in maps_dirs)
    raise SystemExit(f"missing map: {map_name}.bsp (looked in {searched})")


def build(maps_dirs: list[Path], registry: IdRegistry) -> dict:
    # `index` stays global across every campaign, because it is what `!warp <n>`
    # takes in game and a number has to mean one mission whichever campaigns a
    # seed contains. Half-Life is first, so its numbering is unchanged.
    chapters = [
        {
            "key": key,
            "name": name,
            "maps": maps,
            "index": index,
            "campaign": CAMPAIGN_OF_CHAPTER[key],
        }
        for index, (key, name, maps) in enumerate(CHAPTERS)
    ]

    entities: dict[str, list[dict[str, str]]] = {}
    # `*N` -> bounding box centre, per map. The only way to place a brush entity,
    # which is what every charger is.
    centres: dict[str, dict[str, tuple[float, float, float]]] = {}
    for chapter in chapters:
        for map_name in chapter["maps"]:
            bsp = find_map(maps_dirs, map_name)
            entities[map_name] = load_map(bsp)
            centres[map_name] = brush_model_centres(bsp)

    builder = LocationBuilder(registry)

    enabled = ENABLED_LOCATION_TYPES

    for chapter in chapters:
        chapter_maps = chapter["maps"]
        for map_name in chapter_maps:
            ents = entities[map_name]
            label = part_label(chapter_maps, map_name)
            suffix = f" ({label})" if label else ""

            # Getting to a part of the campaign is the check. Every map counts,
            # including a mission's first, since entering it at all requires the
            # mission unlock.
            if "map_reached" in enabled:
                builder.add(
                    chapter,
                    map_name,
                    f"{label} Reached" if label else "Reached",
                    {"type": "map_reached", "map": map_name},
                )

            # Every health and HEV charger placed in the map is its own check.
            # The brush model index ("*58") is the only per-entity identity the
            # BSP and the running game both know, so ids are keyed to it.
            #
            # Except when a mapper reuses one brush and shifts the copy with an
            # `origin` key: `ba_canal1` has two health chargers 80 units apart
            # sharing `*196`. Those are two real units a player can drink from, so
            # they are two checks, told apart by the origin the engine will report
            # for each. Only the offset copies carry it, so every id that existed
            # before this stays exactly where it was.
            if "charger" in enabled:
                spawn = spawn_point(ents)
                # Sealed on the far side of a one-way transition, so the check
                # could never be sent. Dropped before the numbering, which is
                # why the map's remaining chargers close the gap rather than
                # skipping a number.
                unreachable = UNREACHABLE_CHARGERS.get(map_name, set())
                gated = LOCATION_GATES.get(map_name, {})
                for classname, display in {
                    **CHARGER_CLASSNAMES, **HEALING_POOL_CLASSNAMES
                }.items():
                    found = [
                        e for e in ents
                        if e.get("classname", "") == classname
                        and brush_model_index(e) >= 0
                        and f"{classname}:{e['model']}" not in unreachable
                        and is_charger_unit(e)
                    ]

                    # Numbered by how far they are from where players arrive,
                    # not by brush model index. The index is compile order and
                    # means nothing in play: Office Complex's two nearest units
                    # were numbered 5 and 6 because that is when the compiler
                    # happened to emit them, which reads as a mistake.
                    #
                    # Only the display name depends on this. Location ids key on
                    # `classname:model`, so renumbering moves no id.
                    def charger_score(entity: dict[str, str]) -> tuple[float, int]:
                        centre = centres[map_name].get(entity["model"])
                        if spawn is None or centre is None:
                            return (float(brush_model_index(entity)), 0)
                        offset = entity_origin(entity.get("origin", ""))
                        at = tuple(centre[i] + offset[i] for i in range(3))
                        return (walk_score(spawn, at), brush_model_index(entity))

                    chargers = sorted(found, key=charger_score)
                    shared = {
                        model for model in {e["model"] for e in chargers}
                        if len([e for e in chargers if e["model"] == model]) > 1
                    }
                    for number, entity in enumerate(chargers, start=1):
                        count = f" {number}" if len(chargers) > 1 else ""
                        trigger = {
                            "type": "charger", "map": map_name,
                            "classname": classname, "model": entity["model"],
                        }
                        origin = normalise_origin(entity.get("origin", ""))
                        if entity["model"] in shared and origin:
                            trigger["origin"] = origin

                        # The brush's own centre, shifted by whatever `origin`
                        # the mapper gave the entity: which is exactly how the
                        # engine will place it.
                        centre = centres[map_name].get(entity["model"])
                        position = None
                        if centre is not None:
                            offset = entity_origin(entity.get("origin", ""))
                            position = tuple(centre[i] + offset[i] for i in range(3))

                        builder.add(
                            chapter,
                            map_name,
                            f"{display}{count}{suffix}",
                            trigger,
                            position=position,
                            gates=gated.get(f"{classname}:{entity['model']}"),
                        )

            # One-off map events, sent when the map fires their targetname.
            # Placed where the entity it names stands, for `!find`. The plugin
            # hears the firing by answering to the same targetname.
            for kind, targetname, base_name in FIRED_CHECKS.get(map_name, ()):
                if kind not in enabled:
                    continue
                fired = next((e for e in ents if e.get("targetname") == targetname), None)
                if fired is None:
                    raise SystemExit(f"{map_name}: no entity named {targetname}")
                builder.add(
                    chapter,
                    map_name,
                    f"{base_name}{suffix}",
                    {"type": kind, "map": map_name, "fires": targetname},
                    position=entity_origin(fired.get("origin", "")),
                )

            # Every distinct pickup classname present in the map becomes one
            # check: collecting any instance of it fires the check once.
            if "pickup" in enabled:
                pickups = sorted({
                    e.get("classname", "") for e in ents
                    if e.get("classname", "").startswith("weapon_")
                    or e.get("classname", "") in ("item_suit", "item_longjump")
                })
                for classname in pickups:
                    builder.add(
                        chapter,
                        map_name,
                        f"{weapon_display(classname)}{suffix}",
                        {"type": "pickup", "map": map_name, "classnames": [classname]},
                    )

            # First kill of each notable monster actually placed in the map.
            if "kill" in enabled:
                present = sorted({
                    e.get("classname", "") for e in ents if e.get("classname", "") in NOTABLE_MONSTERS
                })
                for classname in present:
                    display, requirement = NOTABLE_MONSTERS[classname]
                    builder.add(
                        chapter,
                        map_name,
                        f"{display} Slain{suffix}",
                        {"type": "kill", "map": map_name, "classname": classname},
                        requires=requirement,
                    )

    # Top up sparse maps so no map is a dead stretch with nothing to find. Only
    # relevant when the entity-derived types are on; with one check per map by
    # definition, no map is sparse.
    if enabled & {"pickup", "kill_count"}:
        by_map: dict[str, int] = collections.Counter(
            location["map"] for location in builder.locations
        )
        for chapter in chapters:
            chapter_maps = chapter["maps"]
            for map_name in chapter_maps:
                ents = entities[map_name]
                label = part_label(chapter_maps, map_name)
                suffix = f" ({label})" if label else ""

                hostiles = [
                    e for e in ents
                    if e.get("classname", "").startswith("monster_")
                    and e.get("classname", "") not in IGNORED_MONSTERS
                ]

                if "pickup" in enabled:
                    for classname, display in SUPPLY_CLASSNAMES.items():
                        if by_map[map_name] >= MIN_LOCATIONS_PER_MAP:
                            break
                        if any(e.get("classname", "") == classname for e in ents):
                            builder.add(
                                chapter,
                                map_name,
                                f"{display}{suffix}",
                                {"type": "pickup", "map": map_name,
                                 "classnames": [classname]},
                            )
                            by_map[map_name] += 1

                if "kill_count" in enabled:
                    for fraction in KILL_MILESTONE_FRACTIONS:
                        if by_map[map_name] >= MIN_LOCATIONS_PER_MAP:
                            break
                        threshold = int(len(hostiles) * fraction)
                        if threshold < 5:
                            continue
                        builder.add(
                            chapter,
                            map_name,
                            f"{threshold} Kills{suffix}",
                            {"type": "kill_count", "map": map_name, "count": threshold},
                        )
                        by_map[map_name] += 1

    # One check per weapon: the first one you pick up. Missions are played in
    # any order, so each mission's own first copy is a source (see
    # `weapon_sources`) and logic accepts any of them. The earliest in campaign
    # order still names the check and is where `!find` points by default. The
    # per-map `pickup` type that fired on every copy is what read as noise. The
    # crowbar is here too even though you start with one.
    # Anchored per campaign, not once across all of them. A seed that leaves
    # Half-Life out would otherwise lose every check for a weapon the other
    # campaigns share with it, because the only anchor sat in a map it does not
    # contain. Each campaign gets its own "first shotgun" instead.
    if "weapon_pickup" in enabled:
        for campaign in CAMPAIGNS:
            campaign_chapters = [c for c in chapters if c["campaign"] == campaign.key]
            # The suit and the long jump module are checks too. Each campaign
            # hands the suit over somewhere: Gordon's HEV, Barney's uniform,
            # Shephard's vest are all `item_suit`: and walking up to it is as
            # much a moment as finding a gun.
            for item_name, classnames in {
                **WEAPON_ITEMS, **OPTIONAL_ITEMS
            }.items():
                if item_name in campaign.no_first_check:
                    continue
                sources = weapon_sources(
                    campaign, campaign_chapters, entities, item_name, classnames
                )
                if not sources:
                    continue  # not here; the check could never fire
                # The earliest source names the check and places it for
                # `!find`; logic accepts any of them.
                chapter, map_name, placed = sources[0]
                # What this campaign actually puts in the player's hands. They
                # Hunger reskins the pipe wrench into a shovel, and a check named
                # after a wrench sends people looking for the wrong thing.
                shown = WEAPON_ALIASES.get(campaign.key, {}).get(item_name, item_name)
                shown = campaign.equipment_aliases.get(item_name, shown)
                # Half-Life's names predate the other campaigns and stay as they
                # were; the rest say which campaign they belong to, since "First
                # Shotgun" now exists in more than one.
                label = (
                    f"First {shown}"
                    if campaign.key == DEFAULT_CAMPAIGN
                    else f"{campaign.name}: First {shown}"
                )
                position = entity_origin(placed.get("origin", "")) if placed else None
                builder.add(
                    chapter,
                    map_name,
                    label,
                    {"type": "weapon_pickup", "map": map_name,
                     "classnames": list(classnames)},
                    prefixed=False,
                    position=position,
                )["sources"] = [
                    source_record(campaign, item_name, c, m, e)
                    for c, m, e in sources
                ]

    # Chapter completion always comes last so it reads last in the list.
    if "chapter_complete" in enabled:
        for chapter in chapters:
            builder.add(
                chapter,
                chapter["maps"][-1],
                "Complete",
                {"type": "chapter_complete", "chapter": chapter["key"],
                 "map": chapter["maps"][-1]},
            )

    items = build_items(chapters, entities, registry)

    # What this build actually ships, so that dropping a location moves the
    # version even though the append-only registry keeps its id forever. The
    # arcade maps are built separately and folded into the same digest by
    # `main`, since one version has to cover everything the seed can contain.
    live = live_ids(builder.locations, items)

    return {
        "data_version": registry.fingerprint(live),
        "campaigns": [
            {
                "key": campaign.key,
                "name": campaign.name,
                "option": campaign.option,
                "missions_option": campaign.missions_option,
                "goal_chapter": campaign.goal_chapter,
                # The one mission its finale is never opened without, or "".
                "goal_requires": campaign.goal_requires,
                # "" where the campaign has no scene-setting mission to drop.
                "intro_chapter": campaign.intro_chapter,
                "chapters": [key for key, _, _ in campaign.chapters],
                # Melee weapons this campaign could open a run with, when
                # `random_starting_weapon` is on.
                "melee": campaign.melee,
                # `!warp of 3`, and the item that is armour on its maps.
                "short": campaign.short,
                "armour_item": campaign.armour_item,
                # Only where several campaigns share one include toggle.
                **({"variant": {"option": campaign.variant[0],
                                "value": campaign.variant[1]}}
                   if campaign.variant else {}),
                # Portal console targetname -> the mission its button enters.
                # A table rather than a rule, because the hub numbers its
                # consoles differently in every campaign.
                "consoles": {
                    console: key
                    for console, (key, _, _) in zip(campaign.consoles, campaign.chapters)
                    if console is not None
                },
            }
            for campaign in CAMPAIGNS
        ],
        "chapters": [
            {
                "key": chapter["key"],
                "name": chapter["name"],
                "maps": chapter["maps"],
                "index": chapter["index"],
                "campaign": chapter["campaign"],
                "is_goal": chapter["key"] in GOAL_CHAPTERS,
                "gates": CHAPTER_GATES.get(chapter["key"], {}),
                # Gates that begin on a later part of this mission rather than
                # at its door. Absent for all but a handful of missions, and
                # absent entirely from data built before they existed.
                "map_gates": {
                    m: MAP_GATES[m] for m in chapter["maps"] if m in MAP_GATES
                },
                # A mission that must be cleared before this one opens, on top
                # of whatever unlocks it. "" for all but a paired finale.
                "requires_chapter": GOAL_REQUIRES.get(chapter["key"], ""),
                # True where finishing means the last map *ended*, not that the
                # player arrived on it.
                "complete_on_endgame": chapter["key"] in ENDGAME_CHAPTERS,
                # Where each map's changelevels stand and where they lead, for
                # `!find` and `!trace` on a part's Reached or the Complete.
                "exits": {
                    m: map_exits(entities[m], centres[m]) for m in chapter["maps"]
                    if map_exits(entities[m], centres[m])
                },
            }
            for chapter in chapters
        ],
        "items": items,
        "locations": builder.locations,
        "requirement_groups": REQUIREMENT_GROUPS,
        "starting_weapons": STARTING_WEAPONS,
        # Classnames that only exist while their own campaign's map script is
        # running, so they can never be handed over anywhere else.
        "restricted_classnames": RESTRICTED_CLASSNAMES,
    }


def build_items(
    chapters: list[dict], entities: dict[str, list[dict[str, str]]],
    registry: IdRegistry,
) -> list[dict]:
    items: list[dict] = []

    def add(name: str, classification: str, **extra) -> None:
        # The item's name is already a stable identity.
        items.append({
            "id": registry.get("items", name, ITEM_ID_BASE),
            "name": name,
            "classification": classification,
            **extra,
        })

    for chapter in chapters:
        if chapter["key"] in GOAL_CHAPTERS:
            continue  # opened by mission count, never by an item
        add(
            f"{chapter['name']} Unlock",
            "progression",
            group="chapter",
            chapter=chapter["key"],
            campaign=chapter["campaign"],
        )

    # `campaign` is who introduced the weapon; `campaigns` is everywhere it can
    # actually be found, which is what decides whether a seed needs the item. The
    # two differ for every weapon more than one campaign ships.
    for name, classnames in WEAPON_ITEMS.items():
        add(
            name,
            "useful" if name in PICKUP_ONLY_WEAPONS else "progression",
            group="weapon",
            classnames=classnames,
            campaign=WEAPON_CAMPAIGN[name],
            campaigns=campaigns_holding(chapters, entities, classnames)
            or WEAPON_DECLARERS[name],
        )

    # Equipment belongs to the campaigns that armour or light with it, which is
    # what decides whether a seed has it at all.
    armour_campaigns: dict[str, list[str]] = {}
    for campaign in CAMPAIGNS:
        armour_campaigns.setdefault(campaign.armour_item, []).append(campaign.key)

    for name, classnames in OPTIONAL_ITEMS.items():
        extra = {}
        if name in armour_campaigns:
            extra["campaigns"] = armour_campaigns[name]
        add(name, "progression", group="optional", classnames=classnames, **extra)

    for name, (classification, classnames) in EQUIPMENT_SHARING_PICKUP.items():
        extra = {}
        if name in armour_campaigns:
            extra["campaigns"] = armour_campaigns[name]
        add(name, classification, group="optional", classnames=classnames, **extra)

    for name, classification in ABILITY_ITEMS.items():
        add(name, classification, group="ability")

    for name, classnames, weight in (
        ("Ammo Cache", ["ammo_generic"], 40),
        ("Medkit", ["item_healthkit"], 25),
        ("Armor Battery", ["item_battery"], 25),
        ("Health Charge", ["item_healthkit"], 10),
    ):
        add(name, "filler", group="filler", classnames=classnames, weight=weight)

    # Traps replace a share of the filler, set by `trap_percentage`. Each is a
    # nuisance rather than a punishment: nothing here can cost a run.
    for name, weight in (
        ("Scientist Trap", 25),
        ("Headcrab Trap", 25),
        ("Butterfingers Trap", 25),
        ("Bot Swarm Trap", 25),
        ("Bunny Hop Trap", 25),
        ("Sticky Key Trap", 25),
        ("Reload Trap", 25),
    ):
        add(name, "trap", group="trap", weight=weight)

    return items


def suspension_booth_volumes(maps_dir: Path) -> dict[str, dict[str, list[int]]]:
    """The class booths, read out of the BSP.

    The eight portals are the eight faces of an octagon standing in the middle of
    the lobby: four axis-aligned slabs four units thick and four diagonal ones,
    which the compiler records as squares. Walking into a face is what teleports
    a player to that class's pad, so with a portal switched off its face is a way
    into the octagon and no way out again. The plugin watches for that.

    Two kinds of box come out of this. `booths` is the octagon itself, every face
    included, which is the region a player has to be put back out of. `face_<key>`
    is one portal, which is how the plugin tells whose booth somebody walked into
    and therefore what to say to them.

    Measured here rather than in the game because the game's answer cannot be
    trusted: `absmin`/`absmax` belong to the engine's link state and the portal is
    deliberately not linked. It also cannot be reasoned about from a single face,
    which is the mistake that bounced players around the middle of the bridge:
    the booths are *inside* the ring, not on the far side of each face from the
    lobby.
    """
    bsp = maps_dir / f"{sus.MAP}.bsp"
    if not bsp.exists():
        raise SystemExit(f"missing map: {bsp}")

    entities = load_map(bsp)
    bounds = brush_model_bounds(bsp)

    portals = {
        entity.get("target", ""): entity.get("model", "")
        for entity in entities
        if entity.get("classname") == "trigger_teleport"
    }

    volumes: dict[str, dict[str, list[int]]] = {}
    faces: list[tuple[tuple[float, ...], tuple[float, ...]]] = []

    for entry in sus.CLASSES:
        model = portals.get(entry.portal, "")
        if model not in bounds:
            raise SystemExit(
                f"{bsp.name}: no trigger_teleport for {entry.key} ({entry.portal})"
            )

        mins, maxs = bounds[model]
        faces.append((mins, maxs))
        volumes[f"face_{entry.key}"] = {
            "mins": [int(math.floor(value)) for value in mins],
            "maxs": [int(math.ceil(value)) for value in maxs],
        }

    # The octagon is exactly what its faces enclose.
    volumes["booths"] = {
        "mins": [
            int(math.floor(min(face[0][axis] for face in faces))) for axis in range(3)
        ],
        "maxs": [
            int(math.ceil(max(face[1][axis] for face in faces))) for axis in range(3)
        ],
    }

    return volumes


def build_suspension(maps_dir: Path, registry: IdRegistry) -> dict:
    """The Suspension data file.

    Nothing here is read out of a BSP: the map's facts live in
    `suspension_layout.py`, and what this builds from them is the combinatorial
    part: one location per section per class per difficulty, the clears, and
    the medals.

    Every combination is emitted whether or not a seed uses it, exactly as the
    campaigns emit chargers a `chargesanity: false` seed leaves out. Options pick
    a subset at generation time; ids are assigned here once and never move.
    """
    locations: list[dict] = []

    def add(name: str, trigger: dict) -> None:
        key = location_key(sus.KEY, sus.MAP, trigger)
        locations.append({
            "id": registry.get("locations", key, LOCATION_ID_BASE),
            "name": name,
            # Everything on this map is one region, so the map is the anchor the
            # region builder groups by, the way a chapter's maps are.
            "chapter": sus.KEY,
            "map": sus.MAP,
            "trigger": trigger,
        })

    # `""` is the classless variant, which is what a seed without classanity
    # uses: the section, cleared by anyone, at that difficulty.
    class_keys = [""] + [entry.key for entry in sus.CLASSES]

    for difficulty in sus.DIFFICULTIES:
        for section in sus.SECTIONS:
            for class_key in class_keys:
                add(
                    sus.section_location_name(section, difficulty, class_key),
                    {
                        "type": SUSPENSION_SECTION,
                        "map": sus.MAP,
                        "section": section.key,
                        "difficulty": difficulty.key,
                        "class": class_key,
                    },
                )

    for difficulty in sus.DIFFICULTIES:
        for class_key in class_keys:
            add(
                sus.clear_location_name(difficulty, class_key),
                {
                    "type": SUSPENSION_CLEAR,
                    "map": sus.MAP,
                    "difficulty": difficulty.key,
                    "class": class_key,
                },
            )

    for difficulty in sus.DIFFICULTIES:
        for award in sus.AWARDS:
            add(
                sus.award_location_name(difficulty, award),
                {
                    "type": SUSPENSION_AWARD,
                    "map": sus.MAP,
                    "difficulty": difficulty.key,
                    "award": award.key,
                },
            )

    items: list[dict] = [
        {
            "id": registry.get("items", sus.class_item_name(entry), ITEM_ID_BASE),
            "name": sus.class_item_name(entry),
            "classification": "progression",
            "group": "suspension_class",
            "arcade": sus.KEY,
            "class": entry.key,
        }
        for entry in sus.CLASSES
    ]
    items.append({
        "id": registry.get("items", sus.PROGRESSIVE_DIFFICULTY_ITEM, ITEM_ID_BASE),
        "name": sus.PROGRESSIVE_DIFFICULTY_ITEM,
        "classification": "progression",
        "group": "suspension_difficulty",
        "arcade": sus.KEY,
    })

    return {
        "kind": "arcade",
        "arcade": {
            "key": sus.KEY,
            "name": sus.NAME,
            "map": sus.MAP,
            "option": sus.OPTION,
            "gated_class": sus.GATED_CLASS,
            # Logic, not the plugin: which classes can get explosives at all, and
            # the first section that cannot be finished without them.
            "explosive_classes": list(sus.EXPLOSIVE_CLASSES),
            "explosives_from_section": sus.EXPLOSIVES_FROM_SECTION,
            "start_signal": sus.START_SIGNAL,
            "end_signal": sus.END_SIGNAL,
            "jugger_volumes": sus.JUGGER_VOLUMES,
            # One per class: the room behind its doorway, which the plugin has to
            # keep players out of while the class is locked.
            "booth_volumes": suspension_booth_volumes(maps_dir),
            "jugger_seal": sus.JUGGER_SEAL,
            "difficulties": [
                {
                    "key": d.key,
                    "name": d.name,
                    "tickets": d.tickets,
                    "colour": d.colour,
                    "vote_button": d.vote_button,
                    "ticket_signal": d.ticket_signal,
                }
                for d in sus.DIFFICULTIES
            ],
            "sections": [
                {"key": s.key, "index": s.index, "name": s.name, "signal": s.signal}
                for s in sus.SECTIONS
            ],
            "classes": [
                {
                    "key": c.key,
                    "name": c.name,
                    "targetname": c.targetname,
                    "signal": c.signal,
                    "portal": c.portal,
                    "map_gated": c.map_gated,
                    "grant": c.grant,
                }
                for c in sus.CLASSES
            ],
            "awards": [
                {"key": a.key, "name": a.name, "deaths": a.deaths} for a in sus.AWARDS
            ],
        },
        "items": items,
        "locations": locations,
    }


def split(data: dict, extras: dict[str, dict] | None = None) -> dict[str, dict]:
    """Partition the built data into the files that get committed.

    Keyed by path relative to `data/`. Everything a single campaign owns goes in
    its own file; the rest is shared and stays in the index. Each partition keeps
    the relative order `build` produced, which is what lets the loader rebuild
    the chapter, campaign and item lists exactly as they were.

    `extras` are already-built files of another kind, the arcade maps, which
    are listed in the index after the campaigns so that a campaign is still what
    a seed falls back on.
    """
    campaign_of_chapter = {c["key"]: c["campaign"] for c in data["chapters"]}
    files: dict[str, dict] = {}

    for campaign in data["campaigns"]:
        key = campaign["key"]
        files[f"{CAMPAIGN_SUBDIR}/{key}.json"] = {
            "kind": "campaign",
            "campaign": campaign,
            "chapters": [c for c in data["chapters"] if c["campaign"] == key],
            # Only the mission unlocks. Weapons are shared: the same Shotgun item
            # is found across campaigns and must stay one item in one place.
            "items": [
                i for i in data["items"]
                if i.get("group") == "chapter" and i.get("campaign") == key
            ],
            "locations": [
                l for l in data["locations"]
                if campaign_of_chapter.get(l["chapter"]) == key
            ],
            # Classnames only this campaign's map script defines.
            "restricted_classnames": {
                classname: keys
                for classname, keys in data["restricted_classnames"].items()
                if key in keys
            },
        }

    files.update(extras or {})

    files[INDEX_NAME] = {
        "data_version": data["data_version"],
        # Order is load-bearing: chapters[0] is the intro mission and
        # campaigns[0] is the fallback campaign.
        "files": (
            [f"{CAMPAIGN_SUBDIR}/{c['key']}.json" for c in data["campaigns"]]
            + sorted(extras or ())
        ),
        "items": [i for i in data["items"] if i.get("group") != "chapter"],
        "requirement_groups": data["requirement_groups"],
        "starting_weapons": data["starting_weapons"],
    }
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--maps",
        type=Path,
        required=True,
        nargs="+",
        help="the svencoop/maps directory, then any others to search, such as"
             " svencoop_addon/maps for Afraid of Monsters",
    )
    parser.add_argument("--out", type=Path, default=DATA_DIR, help="the data directory")
    parser.add_argument("--ids", type=Path, default=IDS_PATH)
    args = parser.parse_args(argv)

    registry = IdRegistry(args.ids)
    known = len(registry.data["locations"])

    data = build(args.maps, registry)

    # Built after the campaigns so their ids keep the numbers they already have,
    # and folded into the one data version, which has to cover everything a seed
    # can contain or the plugin would accept data the client disagrees with.
    arcade = {
        f"{CAMPAIGN_SUBDIR}/{sus.KEY}.json": build_suspension(
            find_map(args.maps, sus.MAP).parent, registry
        )
    }
    data["data_version"] = registry.fingerprint(
        live_ids(data["locations"], data["items"])
        + live_ids(
            [l for part in arcade.values() for l in part["locations"]],
            [i for part in arcade.values() for i in part["items"]],
        )
    )
    registry.save()

    files = split(data, arcade)
    for name, payload in files.items():
        path = args.out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")

    added = len(registry.data["locations"]) - known
    progression = sum(1 for i in data["items"] if i["classification"] == "progression")
    print(f"wrote {len(files)} files into {args.out}")
    print(f"  data version: {data['data_version']}"
          + (f"  ({added} new location ids)" if added else ""))
    print(f"  chapters : {len(data['chapters'])}")
    print(f"  items    : {len(data['items'])} ({progression} progression)")
    print(f"  locations: {len(data['locations'])}")
    counts = collections.Counter(l["trigger"]["type"] for l in data["locations"])
    for kind, count in counts.most_common():
        print(f"    {kind:18} {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
