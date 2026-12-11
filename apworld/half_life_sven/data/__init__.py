"""Loader for the generated campaign data.

`tools/build_campaign_data.py` produces all of it straight from the Sven Co-op
BSPs: `index.json` for what is shared across campaigns, and one file per campaign
under `campaigns/`. Everything downstream: the world, the client, and the
AngelScript plugin's `checkdata.txt`: reads the merged result, so there is
exactly one place where a location id is defined.

The split is on-disk layout only. `load_campaign()` returns the same single dict
it always did, and every name this module exports below is unchanged, so nothing
downstream knows or cares how many files it came from.
"""

from __future__ import annotations

import json
import pkgutil
from typing import Any

INDEX_FILE = "index.json"

# The kind of data file an entry holds. A campaign is a run of missions behind
# the hub; an arcade map is one standalone map with its own idea of progress, and
# the two are not the same shape at all.
KIND_CAMPAIGN = "campaign"
KIND_ARCADE = "arcade"


def _read(name: str) -> dict[str, Any]:
    """Read one JSON file out of this package.

    `pkgutil.get_data` rather than a filesystem read: when the world is shipped
    as a zipped `.apworld`, `__file__` points inside the archive and `open()`
    fails.
    """
    raw = pkgutil.get_data(__name__, name)
    if raw is None:
        raise FileNotFoundError(f"{__name__}/{name} is missing from the world package")
    return json.loads(raw.decode("utf-8"))


def load_campaign() -> dict[str, Any]:
    """Merge the index and every campaign file into the one dict.

    File order comes from `index.json` rather than from a directory listing,
    because order is load-bearing here: the first chapter is the intro mission
    and the first campaign is the one a seed falls back on.
    """
    index = _read(INDEX_FILE)

    campaigns: list[dict[str, Any]] = []
    arcades: list[dict[str, Any]] = []
    chapters: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = []
    locations: list[dict[str, Any]] = []
    restricted: dict[str, list[str]] = {}

    for file_name in index["files"]:
        part = _read(file_name)
        kind = part.get("kind", KIND_CAMPAIGN)
        if kind == KIND_CAMPAIGN:
            campaigns.append(part["campaign"])
            chapters.extend(part["chapters"])
            for classname, keys in part.get("restricted_classnames", {}).items():
                # Union rather than overwrite: nothing shares a restricted
                # classname today, but two campaigns shipping the same custom
                # weapon would.
                merged = restricted.setdefault(classname, [])
                merged.extend(key for key in keys if key not in merged)
        elif kind == KIND_ARCADE:
            # No chapters and no campaign record: an arcade map is not a run of
            # missions and must never reach `missions_required`, the hub console
            # table or the campaign fallback.
            arcades.append(part["arcade"])
        else:
            raise ValueError(f"{file_name}: unsupported data kind {kind!r}")

        items.extend(part.get("items", ()))
        locations.extend(part["locations"])

    return {
        "data_version": index["data_version"],
        "campaigns": campaigns,
        "arcades": arcades,
        "chapters": chapters,
        # Campaign-owned items first, in campaign order, then the shared pool.
        "items": items + index["items"],
        "locations": locations,
        "requirement_groups": index["requirement_groups"],
        "starting_weapons": index["starting_weapons"],
        "restricted_classnames": restricted,
    }


CAMPAIGN: dict[str, Any] = load_campaign()

CHAPTERS: list[dict[str, Any]] = CAMPAIGN["chapters"]
ITEMS: list[dict[str, Any]] = CAMPAIGN["items"]
LOCATIONS: list[dict[str, Any]] = CAMPAIGN["locations"]
REQUIREMENT_GROUPS: dict[str, list[str]] = CAMPAIGN["requirement_groups"]
STARTING_WEAPONS: list[str] = CAMPAIGN["starting_weapons"]

# --- Campaigns ------------------------------------------------------------
#
# Sven Co-op ships four single-player conversions behind one hub, and a YAML
# toggle decides which of them a seed contains. Each is a self-contained run: its
# own missions, its own starting mission, and its own finale, which is one of the
# seed's goal conditions.

CAMPAIGNS: list[dict[str, Any]] = CAMPAIGN["campaigns"]
CAMPAIGNS_BY_KEY: dict[str, dict[str, Any]] = {c["key"]: c for c in CAMPAIGNS}

# The one a seed falls back on when a YAML manages to switch everything off.
DEFAULT_CAMPAIGN: str = CAMPAIGNS[0]["key"]

CAMPAIGN_OPTIONS: dict[str, str] = {c["key"]: c["option"] for c in CAMPAIGNS}

# `{campaign key: (option, value)}` for campaigns sharing one include toggle, of
# which a second option picks the one the seed plays. Absent from data built
# before any existed.
CAMPAIGN_VARIANTS: dict[str, tuple[str, int]] = {
    c["key"]: (c["variant"]["option"], c["variant"]["value"])
    for c in CAMPAIGNS if c.get("variant")
}

# Melee weapons each campaign could open a run with, as display name ->
# classnames. `random_starting_weapon` picks one from the campaigns in the seed,
# which is how you end up starting an Opposing Force run with a pipe wrench.
MELEE_STARTERS: dict[str, dict[str, list[str]]] = {
    c["key"]: c.get("melee", {}) for c in CAMPAIGNS
}

# Whatever else changes, you always get the medkit. The melee half is the part a
# seed may replace, so it is not in here.
FIXED_STARTING_WEAPONS: list[str] = [
    classname for classname in STARTING_WEAPONS
    if classname not in {
        name
        for melee in MELEE_STARTERS.values()
        for classnames in melee.values()
        for name in classnames
    }
]


# Classnames that only exist while their own campaign's map script is running.
RESTRICTED_CLASSNAMES: dict[str, list[str]] = CAMPAIGN.get("restricted_classnames", {})


def melee_starters_for(
    campaign_keys: list[str], allow_restricted: bool = False
) -> dict[str, list[str]]:
    """Every melee weapon the campaigns in a seed could start you with.

    `allow_restricted` lets in weapons that exist only on their own campaign's
    maps: They Hunger's spanner and Afraid of Monsters' knives, hammer and axe.
    Off by default, because starting with one means empty hands everywhere else.
    """
    starters: dict[str, list[str]] = {}
    for key in campaign_keys:
        for name, classnames in MELEE_STARTERS.get(key, {}).items():
            if not allow_restricted and any(c in RESTRICTED_CLASSNAMES for c in classnames):
                continue
            starters[name] = classnames
    return starters

# Each campaign's own `missions_required`. Independent settings, so a seed with
# several campaigns has several of these and none of them affect each other.
CAMPAIGN_MISSION_OPTIONS: dict[str, str] = {
    c["key"]: c["missions_option"] for c in CAMPAIGNS
}

GOAL_CHAPTERS: list[dict[str, Any]] = [c for c in CHAPTERS if c["is_goal"]]

# Finale -> the one mission it is paired with, where a campaign has such a pair.
#
# Blue Shift is the case: A Leap Of Faith is the escape cutscene rather than a
# level, so clearing it only counts once Power Struggle is behind you. Its
# `missions_required` still applies; this is on top of it.
GOAL_PREREQUISITES: dict[str, str] = {
    c["key"]: c["requires_chapter"] for c in CHAPTERS if c.get("requires_chapter")
}

# Missions that share their finale's seal instead of having an unlock item.
#
# A paired finale is the tail of one mission rather than a level of its own, so
# the two are really one ending: A Leap Of Faith is the escape cutscene at the
# end of Power Struggle. Handing out a Power Struggle unlock made the pair
# incoherent: the item could open the run's last real mission long before the
# count that seals the ending it leads into, or arrive after it and hold the
# ending shut with nothing left to do about it.
#
# So the count opens the whole ending: the paired mission and, once it is
# cleared, the finale behind it. That is what `missions_required` already claimed
# to do, "How many Blue Shift missions open Power Struggle", and now does.
#
# Derived from the pairing rather than declared, so any campaign that gains a
# paired finale gets this for free, and campaign data written before the pairing
# existed simply has none.
GOAL_COMPANIONS: set[str] = {key for key in GOAL_PREREQUISITES.values() if key}

# Missions an item can open: everything that is neither a finale nor sealed
# alongside one. This is the list the unlock items are built from, so a mission
# leaving it is a mission with no item anywhere in the pool.
UNLOCKABLE_CHAPTERS: list[dict[str, Any]] = [
    c for c in CHAPTERS if not c["is_goal"] and c["key"] not in GOAL_COMPANIONS
]

CHAPTERS_BY_KEY: dict[str, dict[str, Any]] = {c["key"]: c for c in CHAPTERS}


def chapters_of(campaign_key: str) -> list[dict[str, Any]]:
    return [c for c in CHAPTERS if c["campaign"] == campaign_key]


def unlockable_chapters_of(campaign_key: str) -> list[dict[str, Any]]:
    """A campaign's missions minus everything its seal opens.

    Its finale, which no item ever unlocks, and the mission paired with that
    finale, which is now behind the same count. Doubly the right list for
    `missions_required`: these are the missions that can be finished *before* the
    seal, so asking for more than there are here would seal a campaign forever.
    """
    return [
        c for c in chapters_of(campaign_key)
        if not c["is_goal"] and c["key"] not in GOAL_COMPANIONS
    ]


# The largest `missions_required` any single campaign could satisfy. The option's
# range has to cover the biggest campaign; a value past the end of a smaller one
# is clamped per campaign at generation time.
MAX_MISSIONS_IN_A_CAMPAIGN: int = max(
    len(unlockable_chapters_of(c["key"])) for c in CAMPAIGNS
)

# Mission 0, Black Mesa Inbound: the tram ride. It has no console in the campaign
# portal, so `!warp 0` is the only way in.
INTRO_CHAPTER: str = CHAPTERS[0]["key"]

# The scene-setting mission of each campaign that has one: Half-Life's tram ride,
# Blue Shift's ride the other way, Opposing Force's boot camp. `exclude_intro_missions`
# drops all of them at once. They Hunger has none: it opens on Episode 1 proper.
INTRO_CHAPTERS: list[str] = [
    c["intro_chapter"] for c in CAMPAIGNS if c.get("intro_chapter")
]

# Items that only enter the pool when the matching YAML toggle is on. Each
# campaign's armour item follows the HEV suit's toggle, and only exists in a seed
# that includes a campaign it is armour for.
OPTIONAL_ITEM_NAMES = {
    "HEV Suit": "shuffle_hev_suit",
    "Long Jump Module": "shuffle_longjump",
    "PCV": "shuffle_hev_suit",
    "Security Armor": "shuffle_hev_suit",
    "Flashlight": "shuffle_flashlight",
}

# The armour items, and the campaigns each one is armour on. Read from the
# campaign data rather than declared, so the two cannot disagree.
ARMOUR_ITEMS: dict[str, str] = {
    c["key"]: c.get("armour_item", "HEV Suit") for c in CAMPAIGNS
}

# Abilities that only exist when their YAML toggle is on. Unlike the equipment
# above, off means the ability is absent, not granted.
ABILITY_ITEM_NAMES: dict[str, str] = {"Melee Throw": "melee_throw"}

# Of those, the ones that go back to behaving exactly as Half-Life does when the
# toggle is off, rather than being handed over at the start of the run.
#
# The two are not alike. Nothing but the HEV Suit item ever turns armour on, so an
# unshuffled suit has to be granted up front or the player has no armour for the
# whole run. The long jump module is different: the campaign gives it out itself,
# in Forget About Freeman and everything after it, so leaving it entirely alone is
# both possible and what "not shuffled" ought to mean. Granting it up front put a
# module in the player's legs ten missions before Half-Life would have.
VANILLA_WHEN_UNSHUFFLED = frozenset({"Long Jump Module"})

# How a seed rolled today leaves those alone: as a real item locked to the check
# where the campaign hands it over, rather than left ungated for the campaign to
# hand out. Every mission starts from the hub, so a module that only ever lived
# in one playthrough's inventory was gone again by the next warp; the item is
# sent back by the server and stays. Seeds from before this carry no
# `placed_at_vanilla` in slot data and keep the ungated behaviour.
VANILLA_PLACEMENTS: dict[str, str] = {"Long Jump Module": "First Long Jump Module"}

# Trigger type of the health / HEV charger checks, switched off by `chargesanity`.
CHARGER_TRIGGER = "charger"

# Trigger type of the Anomalous Materials microwave check, switched on by
# `include_microwave`.
MICROWAVE_TRIGGER = "microwave"

# --- Air acceleration ------------------------------------------------------
#
# Several copies, each a step up `sv_airaccelerate`. Not placed by the item
# loop, which places one copy of each. Matches Half-Life: Anniversary's world.
AIR_ACCELERATE_ITEM = "Progressive Air Acceleration"
# Past this, more air acceleration buys next to nothing.
AIR_ACCELERATE_CAP = 150


def _air_accelerate_ladder() -> list[int]:
    """Every value the items can stop at, 0 to the cap: steps of 2 at first,
    each about a tenth longer than the last."""
    ladder = [0]
    step = 2.0
    while ladder[-1] < AIR_ACCELERATE_CAP:
        ladder.append(min(ladder[-1] + round(step), AIR_ACCELERATE_CAP))
        step *= 1.1
    return ladder


AIR_ACCELERATE_LADDER: list[int] = _air_accelerate_ladder()


def air_accelerate_bounds(minimum: int, maximum: int) -> tuple[int, int]:
    """The two options clamped to 0..cap, swapped if given the wrong way round."""
    low, high = (max(0, min(int(v), AIR_ACCELERATE_CAP)) for v in (minimum, maximum))
    return min(low, high), max(low, high)


def air_accelerate_steps(minimum: int, maximum: int) -> list[int]:
    """What each item raises air acceleration to, in order, from the minimum.

    The ladder values strictly between the bounds, then the maximum itself: the
    last item lands exactly on the maximum. Equal bounds need no items.
    """
    low, high = air_accelerate_bounds(minimum, maximum)
    if low == high:
        return []
    return [v for v in AIR_ACCELERATE_LADDER if low < v < high] + [high]


def air_accelerate_value(minimum: int, maximum: int, received: int) -> int:
    """Air acceleration with `received` items: the minimum with none, the
    maximum once every item the seed placed has arrived."""
    steps = air_accelerate_steps(minimum, maximum)
    if received <= 0 or not steps:
        return air_accelerate_bounds(minimum, maximum)[0]
    return steps[min(received, len(steps)) - 1]

# --- Event items ----------------------------------------------------------
#
# One pair per campaign, because both are counted and the counts must not run
# together. `missions_required` asks how much of *this* campaign you have
# finished, so Opposing Force progress cannot unseal Nihilanth; and the win
# condition asks for every enabled campaign's finale, which needs one name each
# rather than one name held several times.
#
# Events carry no id and never reach the datapackage, so their names are free to
# change without touching an existing seed.

MISSION_COMPLETE = "Mission Complete"
VICTORY = "Victory"
CLEARED = "Cleared"


def mission_complete_event(campaign_key: str) -> str:
    return f"{CAMPAIGNS_BY_KEY[campaign_key]['name']} {MISSION_COMPLETE}"


def victory_event(campaign_key: str) -> str:
    return f"{VICTORY} ({CAMPAIGNS_BY_KEY[campaign_key]['name']})"


def chapter_cleared_event(chapter_key: str) -> str:
    """Finishing one *named* mission.

    The per-campaign counter cannot express this: it is a count, and a finale
    paired with a particular mission has to ask for that one. Only the missions
    in GOAL_PREREQUISITES get one, so this is one extra event in a Blue Shift
    seed and none anywhere else.
    """
    return f"{CHAPTERS_BY_KEY[chapter_key]['name']} {CLEARED}"


# --- Arcade maps ----------------------------------------------------------
#
# Standalone maps that are not part of any campaign and have no hub console.
# Suspension is the only one: eight sections of a wave defence along a bridge,
# eight classes, a difficulty the lobby votes for and a medal scored on deaths.
#
# It shares the item pool and the location id space with the campaigns and
# nothing else. Its own goal is independent, its locations are filtered by its
# own options, and none of it counts toward `missions_required`.

ARCADES: list[dict[str, Any]] = CAMPAIGN.get("arcades", [])
ARCADES_BY_KEY: dict[str, dict[str, Any]] = {a["key"]: a for a in ARCADES}

SUSPENSION_KEY = "suspension"

# Trigger types, matching `tools/build_campaign_data.py`.
SUSPENSION_SECTION = "suspension_section"
SUSPENSION_CLEAR = "suspension_clear"
SUSPENSION_AWARD = "suspension_award"
SUSPENSION_TRIGGERS = frozenset(
    {SUSPENSION_SECTION, SUSPENSION_CLEAR, SUSPENSION_AWARD}
)


def arcade(key: str) -> dict[str, Any]:
    return ARCADES_BY_KEY[key]


def suspension() -> dict[str, Any] | None:
    """The Suspension record, or None in data built before it existed."""
    return ARCADES_BY_KEY.get(SUSPENSION_KEY)


def suspension_victory_event() -> str:
    """Clearing a run as the Juggernaut, at the hardest tier the YAML allows."""
    return f"{VICTORY} (Suspension)"


EVENT_ITEM_NAMES: frozenset[str] = frozenset(
    [mission_complete_event(c["key"]) for c in CAMPAIGNS]
    + [victory_event(c["key"]) for c in CAMPAIGNS]
    + [chapter_cleared_event(key) for key in GOAL_PREREQUISITES.values()]
    + [suspension_victory_event()]
)
