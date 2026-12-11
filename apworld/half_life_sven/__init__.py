"""Archipelago world for the single-player campaigns shipped in Sven Co-op.

The Sven Co-op campaign portal (`-sp_campaign_portal`) is the hub, and it fronts
four campaigns: Half-Life, Opposing Force, Blue Shift and They Hunger. Afraid of
Monsters and its Director's Cut are two more the player installs separately and
reaches by `!warp`. A YAML toggle decides which of them a seed contains.

Within each, a mission is locked until its unlock item arrives and weapons must
be received before they can be picked up. Every enabled campaign hands you one of
its missions at the start, and every enabled campaign's finale is a goal: the
seed is won when all of them are done.
"""

from __future__ import annotations

from typing import Any, ClassVar

import settings
from BaseClasses import Tutorial
from Options import OptionGroup
from worlds.AutoWorld import WebWorld, World
from worlds.LauncherComponents import Component, Type, components, launch_subprocess

from .client.settings import SETTINGS_KEY

from .data import (
    ABILITY_ITEM_NAMES,
    AIR_ACCELERATE_ITEM,
    ARMOUR_ITEMS,
    CAMPAIGNS,
    CAMPAIGN_MISSION_OPTIONS,
    CAMPAIGN_OPTIONS,
    CAMPAIGN_VARIANTS,
    CHAPTERS,
    CHARGER_TRIGGER,
    DEFAULT_CAMPAIGN,
    FIXED_STARTING_WEAPONS,
    GOAL_COMPANIONS,
    INTRO_CHAPTER,
    INTRO_CHAPTERS,
    MICROWAVE_TRIGGER,
    OPTIONAL_ITEM_NAMES,
    STARTING_WEAPONS,
    SUSPENSION_AWARD,
    SUSPENSION_CLEAR,
    SUSPENSION_SECTION,
    VANILLA_PLACEMENTS,
    air_accelerate_bounds,
    air_accelerate_steps,
    melee_starters_for,
    suspension,
    suspension_victory_event,
    victory_event,
)
from .items import (
    HalfLifeSvenItem,
    create_item,
    filler_items,
    filler_weights,
    item_campaign,
    item_campaigns,
    item_classnames,
    item_name_groups,
    item_name_to_id,
    optional_items,
    suspension_class_items,
    suspension_difficulty_item,
    trap_items,
    unlock_item_for_chapter,
    weapon_items,
)
from .locations import (
    location_in_seed,
    location_name_groups,
    location_name_to_id,
    location_table,
)
from .options import (
    AirAccelerationMaximum,
    AirAccelerationMinimum,
    AllowRestrictedStartingWeapon,
    AomClassicMissionsRequired,
    AomDirectorsCutEnding,
    AomDirectorsCutMissionsRequired,
    BlueShiftMissionsRequired,
    BotSwarmTrapWeight,
    ButterfingersReissue,
    ButterfingersTrapWeight,
    Chargesanity,
    HalfLifeSvenOptions,
    HeadcrabTrapWeight,
    BunnyHopTrapWeight,
    IncludeAomClassic,
    IncludeAomDirectorsCut,
    IncludeBlueShift,
    IncludeHalfLife,
    IncludeMicrowave,
    IncludeOpposingForce,
    IncludeSuspension,
    IncludeTheyHunger,
    MeleeThrow,
    MissionsRequired,
    OpposingForceMissionsRequired,
    ProgressiveAirAcceleration,
    RandomStartingWeapon,
    ReloadTrapWeight,
    ScientistTrapWeight,
    ShuffleFlashlight,
    ShuffleHevSuit,
    ShuffleLongJump,
    StickyKeyTrapWeight,
    SuspensionClassanity,
    SuspensionDifficultyRolldown,
    SuspensionGoalClasses,
    SuspensionGoalRequiresAward,
    SuspensionMaxAwardsArePriority,
    SuspensionMaxDifficulty,
    SuspensionRequiredAward,
    SuspensionStartingClass,
    TheyHungerMissionsRequired,
    TrapPercentage,
)
from .regions import create_regions
from .rules import chapter_is_startable

GAME_NAME = "Half-Life (Sven Co-op)"


def launch_client(*args: str) -> None:
    from .client.launcher import launch

    launch_subprocess(launch, name="HalfLifeSvenClient", args=args)


components.append(
    Component(
        "Half-Life (Sven Co-op) Client",
        func=launch_client,
        component_type=Type.CLIENT,
        game_name=GAME_NAME,
        supports_uri=True,
    )
)


class HalfLifeSvenSettings(settings.Group):
    """This world's section of `host.yaml`."""

    class GameFolder(settings.UserFolderPath):
        """Your Sven Co-op installation: the folder that contains 'svencoop'.

        The client fills this in the first time you pick a folder, so you should
        not have to set it by hand.
        """

        description = "Sven Co-op installation folder"

    game_folder: GameFolder = GameFolder("")


class HalfLifeSvenWeb(WebWorld):
    theme = "dirt"
    tutorials = [
        Tutorial(
            "Multiworld Setup Guide",
            "A guide to setting up Half-Life (Sven Co-op) for Archipelago.",
            "English",
            "setup_en.md",
            "setup/en",
            ["hl1-sven-ap"],
        )
    ]

    # Grouped by what they change: which games, the item pool, which things
    # are checks, traps, and the arcade map. Anything left out (logic
    # difficulty, intro missions, DeathLink) stays in Game Options.
    option_groups = [
        OptionGroup(
            "Games",
            [IncludeHalfLife, MissionsRequired,
             IncludeOpposingForce, OpposingForceMissionsRequired,
             IncludeBlueShift, BlueShiftMissionsRequired,
             IncludeTheyHunger, TheyHungerMissionsRequired],
        ),
        # Campaigns Sven Co-op does not ship, which the player installs first.
        OptionGroup(
            "Other Campaigns",
            [IncludeAomClassic, AomClassicMissionsRequired,
             IncludeAomDirectorsCut, AomDirectorsCutEnding,
             AomDirectorsCutMissionsRequired],
        ),
        OptionGroup(
            "Item Pool",
            [RandomStartingWeapon, AllowRestrictedStartingWeapon, ShuffleHevSuit,
             ShuffleLongJump, ShuffleFlashlight, MeleeThrow,
             ProgressiveAirAcceleration, AirAccelerationMinimum,
             AirAccelerationMaximum],
        ),
        OptionGroup(
            "Checks",
            [Chargesanity, IncludeMicrowave],
        ),
        OptionGroup(
            "Traps",
            [TrapPercentage, ButterfingersReissue,
             ScientistTrapWeight, HeadcrabTrapWeight, ButterfingersTrapWeight,
             BotSwarmTrapWeight, BunnyHopTrapWeight, StickyKeyTrapWeight,
             ReloadTrapWeight],
        ),
        OptionGroup(
            "Suspension",
            [IncludeSuspension, SuspensionClassanity, SuspensionMaxDifficulty,
             SuspensionRequiredAward, SuspensionGoalClasses,
             SuspensionGoalRequiresAward, SuspensionMaxAwardsArePriority,
             SuspensionDifficultyRolldown, SuspensionStartingClass],
        ),
    ]


class HalfLifeSvenWorld(World):
    """Half-Life's campaign, played co-operatively in Sven Co-op, with every
    mission and every weapon locked behind Archipelago items."""

    game = GAME_NAME
    options_dataclass = HalfLifeSvenOptions
    options: HalfLifeSvenOptions
    web = HalfLifeSvenWeb()

    settings_key = SETTINGS_KEY
    settings: ClassVar[HalfLifeSvenSettings]

    item_name_to_id = item_name_to_id
    location_name_to_id = location_name_to_id
    item_name_groups = item_name_groups
    location_name_groups = location_name_groups

    unlock_item_for_chapter: ClassVar[dict[str, str]] = unlock_item_for_chapter

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # Items that exist in *this* slot's pool. Logic groups are filtered
        # against it so a rule never asks for an item nobody will ever receive.
        self.available_item_names: set[str] = set()
        # Campaigns this seed contains, in data/index.json order.
        self.included_campaigns: list[str] = []
        # The mission open from the first spawn: one for the whole seed (older
        # seeds, regenerated by the tracker, may carry one per campaign).
        self.starting_chapters: set[str] = set()
        # Missions left out of this seed: no regions, no checks, no unlock item,
        # and they do not count toward `missions_required`.
        self.excluded_chapters: set[str] = set()
        # Whole categories of check switched off in the YAML, by trigger type.
        self.excluded_triggers: set[str] = set()
        # `missions_required` clamped to each campaign's own size, since a
        # campaign cannot ask for more missions than it has.
        self.missions_required_for: dict[str, int] = {}
        # Classnames granted from the first spawn and never taken away. The
        # melee half is chosen per seed when `random_starting_weapon` is on.
        # Whatever these cover leaves the pool: you cannot be sent a wrench you
        # are already holding.
        self.starting_weapons: list[str] = list(STARTING_WEAPONS)
        # Unshuffled equipment that is still a real item, locked to the check
        # where the campaign hands it over: item -> location name.
        self.vanilla_placements: dict[str, str] = {}
        # Progressive Air Acceleration's `[minimum, maximum]`, or None when the
        # seed leaves `sv_airaccelerate` to the server.
        self.air_acceleration: list[int] | None = None

        #Suspension, the arcade map. All inert while it is switched off.
        self.suspension_enabled: bool = False
        # Its record from the data, or None in data built before it existed.
        self.suspension: dict[str, Any] | None = suspension()
        # Difficulty key -> how many Progressive Suspension Difficulty items it
        # takes. Easy is 0: everyone can already play it.
        self.suspension_tier_index: dict[str, int] = {}
        # Medal keys this seed makes checks of, easiest first.
        self.suspension_awards: list[str] = []
        # The hardest medal on each tier, when the YAML asks for those to be
        # priority locations.
        self.suspension_priority_awards: set[str] = set()
        # The class the seed starts holding. Never the Juggernaut.
        self.suspension_starting_class: str = ""
        # The classes the goal wants a run cleared with, all eight by default.
        self.suspension_goal_classes: list[str] = []
        self.suspension_difficulty_item: str = suspension_difficulty_item

    #generation ------------------------------------------------------

    @property
    def tracker_passthrough(self) -> dict[str, Any] | None:
        """The real seed's slot data, when Universal Tracker is re-generating.

        UT runs this world's generation locally to work out what is in logic, but
        two of our decisions are rolled rather than derived: which mission each
        campaign opens with, and which melee weapon the run starts with: so a
        local roll would disagree with the server about both. `interpret_slot_data`
        hands the real answers back and UT re-runs generation with them here.
        """
        return getattr(self.multiworld, "re_gen_passthrough", {}).get(self.game)

    def interpret_slot_data(self, slot_data: dict[str, Any]) -> dict[str, Any]:
        """Universal Tracker's hook. Returning it asks UT to generate again.

        Everything it needs is already in slot data, because the client needed it
        too: which campaigns are in, which missions were handed out at the start,
        what the run opened with, and what each finale is waiting on.
        """
        return slot_data

    def campaign_enabled(self, key: str) -> bool:
        """Whether the YAML asks for this campaign, by its toggle and, where
        several share that toggle, by the option that picks between them."""
        if not getattr(self.options, CAMPAIGN_OPTIONS[key]):
            return False
        if key not in CAMPAIGN_VARIANTS:
            return True
        option, value = CAMPAIGN_VARIANTS[key]
        return getattr(self.options, option).value == value

    def generate_early(self) -> None:
        passthrough = self.tracker_passthrough

        self.included_campaigns = [
            campaign["key"] for campaign in CAMPAIGNS
            if self.campaign_enabled(campaign["key"])
        ]
        if passthrough and passthrough.get("campaigns"):
            self.included_campaigns = [
                key for key in (c["key"] for c in CAMPAIGNS)
                if key in set(passthrough["campaigns"])
            ]
        # A seed has to contain something. Rather than refuse to generate, fall
        # back to the campaign this world started life as: unless the arcade
        # map is on, which is content in its own right and has a goal of its own,
        # so `suspension: true` with every campaign off is a Suspension-only seed
        # rather than a Half-Life one with a bridge attached.
        wants_arcade = bool(self.options.suspension) and self.suspension is not None
        if not self.included_campaigns and not wants_arcade:
            self.included_campaigns = [DEFAULT_CAMPAIGN]

        # A campaign that is switched off is excluded mission by mission, which
        # is machinery that already exists end to end: no regions, no checks, no
        # unlock items, and the game reports "not in this seed" at its consoles.
        for chapter in CHAPTERS:
            if chapter["campaign"] not in self.included_campaigns:
                self.excluded_chapters.add(chapter["key"])

        if self.options.exclude_intro_missions:
            self.excluded_chapters.update(INTRO_CHAPTERS)
        # Deprecated, and deliberately still obeyed: a YAML written before the
        # other campaigns existed says only this, and means only Half-Life's.
        if not self.options.include_black_mesa_inbound:
            self.excluded_chapters.add(INTRO_CHAPTER)
        if not self.options.chargesanity:
            self.excluded_triggers.add(CHARGER_TRIGGER)
        if not self.options.include_microwave:
            self.excluded_triggers.add(MICROWAVE_TRIGGER)

        # Both sets come straight from the seed under the tracker: it may be
        # working without the YAML, in which case its options are defaults and
        # would give it a different set of locations than the server has.
        if passthrough:
            self.excluded_chapters = set(passthrough.get("excluded_chapters", ()))
            self.excluded_triggers = set(passthrough.get("excluded_triggers", ()))
            # A seed from before the microwave was a check has none, though its
            # `excluded_triggers` does not say so.
            if not passthrough.get("include_microwave", False):
                self.excluded_triggers.add(MICROWAVE_TRIGGER)

        self.choose_starting_weapons()

        # Weapons come from the campaigns in the seed. Everything they bring goes
        # into one pool, so an Opposing Force seed with Half-Life enabled can hand
        # you a displacer in Black Mesa and a crossbow on Gene Worm.
        #
        # Membership is "does any campaign in this seed actually contain one",
        # not "which campaign declared it". Half-Life declares the shotgun and
        # Opposing Force is full of them, so attributing it to Half-Life alone
        # left an Opposing Force seed with shotguns and no shotgun item, which
        # meant every one of them refused for the whole run.
        #
        # Half-Life's weapons are in any seed with a campaign, contained or not.
        # They are built into the game and work on every campaign's maps, and
        # without them a Blue Shift seed never sees a crossbow, Tau cannon,
        # gluon gun or hivehand. They Hunger's stay with They Hunger: they exist
        # only on its own maps. A seed of nothing but the arcade map has no
        # campaign map to use any of them on.
        #
        # A weapon the seed opens with is not something to find. Matched by
        # classname rather than by item name, so it holds for every melee starter
        # alike: the crowbar included, which is an ordinary item that a default
        # seed simply happens to hand you before the run begins.
        held = set(self.starting_weapons)
        starting_items = {
            name for name, classnames in item_classnames.items()
            if classnames and held.issuperset(classnames)
        }
        self.available_item_names = {
            name for name in weapon_items
            if (
                set(item_campaigns.get(name, [item_campaign.get(name, DEFAULT_CAMPAIGN)]))
                & set(self.included_campaigns)
                or (self.included_campaigns and item_campaign.get(name) == DEFAULT_CAMPAIGN)
            )
            and name not in starting_items
        }
        # Equipment and abilities. Under the tracker, the seed's own answers:
        # it may be working without the YAML, and a seed rolled before an
        # option existed has to read as that option off.
        def toggled(option: str) -> bool:
            if passthrough is not None:
                return bool(passthrough.get(option, False))
            return bool(getattr(self.options, option))

        # A seed from before the per-campaign armour items had one HEV Suit for
        # every campaign, and no flashlight or ability items at all.
        legacy = passthrough is not None and "armour_items" not in passthrough
        armoured = {ARMOUR_ITEMS[key] for key in self.included_campaigns}

        for name in optional_items:
            if not toggled(OPTIONAL_ITEM_NAMES[name]):
                continue
            if name in ARMOUR_ITEMS.values():
                if legacy:
                    if name != "HEV Suit":
                        continue
                elif name not in armoured:
                    continue  # armour for a campaign this seed does not have
            elif legacy and name not in ("HEV Suit", "Long Jump Module"):
                continue
            if not self.included_campaigns:
                continue  # an arcade-only seed has no campaign to wear it in
            self.available_item_names.add(name)
        if not legacy:
            self.available_item_names.update(
                name for name, option in ABILITY_ITEM_NAMES.items() if toggled(option)
            )

        # Progressive Air Acceleration: several copies, counted from the two
        # bounds, so it is not one of `available_item_names`. Under the tracker,
        # the seed's own bounds; a seed from before it has none.
        if passthrough is not None:
            bounds = passthrough.get("air_acceleration")
            self.air_acceleration = list(bounds) if bounds else None
        elif self.options.progressive_air_acceleration and self.included_campaigns:
            self.air_acceleration = list(air_accelerate_bounds(
                self.options.air_acceleration_minimum.value,
                self.options.air_acceleration_maximum.value,
            ))

        # Unshuffled equipment that stays where the campaign puts it, as a real
        # item. Only where that check is in the seed; otherwise the campaign
        # simply hands it out ungated, as it always did.
        if passthrough is not None:
            placed = list(passthrough.get("placed_at_vanilla", ()))
        else:
            placed = [
                name for name in VANILLA_PLACEMENTS
                if not toggled(OPTIONAL_ITEM_NAMES[name])
                and location_in_seed(location_table[VANILLA_PLACEMENTS[name]],
                                     self.excluded_chapters)
            ]
        for name in placed:
            self.available_item_names.add(name)
            self.vanilla_placements[name] = VANILLA_PLACEMENTS[name]
        self.available_item_names.update(
            unlock_item_for_chapter[chapter["key"]]
            for chapter in self.included_chapters
            if chapter["key"] in unlock_item_for_chapter
        )

        # The seed opens with one mission playable, picked from every included
        # campaign's, and it has to be one a player with nothing but a crowbar
        # can actually walk into. Picking a gated mission (anything from We've
        # Got Hostiles on, under strict logic) leaves sphere one empty and fill
        # has nowhere to put its first item. The other campaigns open through
        # items, as Half-Life: Anniversary's world does.
        #
        # Only missions an item can open. A mission sealed behind its campaign's
        # count has no unlock item to precollect, and starting the run inside the
        # ending would defeat the seal anyway. A seed of nothing but the arcade
        # map has none and skips this.
        chapters = [
            chapter for chapter in self.included_chapters
            if chapter["key"] in unlock_item_for_chapter
        ]
        if chapters:
            # Under the tracker, every mission the *server* handed out, not a
            # fresh roll: opening the wrong one would put the whole run's logic
            # one mission out of step. Seeds from before this release handed out
            # one per campaign, and all of them are honoured.
            given = set((passthrough or {}).get("starting_chapters", ()))
            starting = [c for c in chapters if c["key"] in given]
            if not starting:
                candidates = [c for c in chapters if chapter_is_startable(self, c)]
                starting = [self.random.choice(candidates or chapters)]

            for chapter in starting:
                self.starting_chapters.add(chapter["key"])
                self.multiworld.push_precollected(
                    self.create_item(unlock_item_for_chapter[chapter["key"]])
                )

        # The arcade map, which shares the item pool and nothing else. Done after
        # the campaign items so its own additions cannot disturb them.
        self.setup_suspension(passthrough)

        # Each campaign's own setting, clamped to the missions it actually has in
        # this seed: excluding Black Mesa Inbound leaves Half-Life one short, and
        # asking for more than exist would seal a finale permanently.
        # The older key is read too, for a seed generated before the rename.
        given = (
            (passthrough or {}).get("missions_required_by_campaign")
            or (passthrough or {}).get("campaign_missions_required", {})
        )
        for campaign_key in self.included_campaigns:
            if campaign_key in given:
                # The server's number. A tracker running without the YAML would
                # otherwise use the option default and seal a finale too long.
                self.missions_required_for[campaign_key] = int(given[campaign_key])
                continue
            option = getattr(self.options, CAMPAIGN_MISSION_OPTIONS[campaign_key])
            # Missions that can be finished *before* the seal, which is not the
            # same as "missions that are not the finale": Blue Shift's Power
            # Struggle is now behind the seal too, so asking for six would wait on
            # a mission the count itself has to open first.
            available = len([
                chapter for chapter in self.included_chapters
                if chapter["campaign"] == campaign_key
                and not chapter["is_goal"]
                and chapter["key"] not in GOAL_COMPANIONS
            ])
            self.missions_required_for[campaign_key] = min(option.value, available)

    #Suspension ------------------------------------------------------

    def setup_suspension(self, passthrough: dict[str, Any] | None) -> None:
        """Decide which tiers, medals and classes this seed's arcade map has.

        Left entirely alone when the map is switched off, or when the data
        predates it: no region, no locations, no items, no goal.
        """
        self.suspension_enabled = bool(self.options.suspension) and self.suspension is not None
        if passthrough is not None and "suspension" in passthrough:
            self.suspension_enabled = bool(passthrough["suspension"])
        if not self.suspension_enabled:
            return

        arcade = self.suspension
        assert arcade is not None

        # Tiers up to the cap. Everything above it leaves the seed entirely, so
        # a hard-capped seed never places a check nobody can reach.
        cap = self.options.suspension_max_difficulty.value
        self.suspension_tier_index = {
            entry["key"]: index
            for index, entry in enumerate(arcade["difficulties"])
            if index <= cap
        }

        # Medals are ordered hardest first, and the option picks how far up the
        # ladder goes, so the tiers a seed contains are the easiest N of them.
        wanted = self.options.suspension_required_award.value + 1
        ladder = [entry["key"] for entry in arcade["awards"]]
        self.suspension_awards = ladder[-wanted:]

        if self.options.suspension_max_awards_are_priority:
            # The hardest one, which is the first of them in the data's order.
            hardest = self.suspension_awards[0]
            self.suspension_priority_awards = {
                entry["name"]
                for entry in self.suspension_locations
                if entry["trigger"]["type"] == SUSPENSION_AWARD
                and entry["trigger"]["award"] == hardest
                and entry["trigger"]["difficulty"] in self.suspension_tier_index
            }

        # The starting class, which is never the Juggernaut: that one opens per
        # tier by clearing a run with each of the other seven.
        startable = [
            entry["key"] for entry in arcade["classes"]
            if entry["key"] != arcade["gated_class"]
        ]
        # The option is spelled for the lobby sign; the data is keyed by the map's
        # entity name, and the two disagree: the booth that hands out a shotgun
        # is `shotty` and reads Pointman. Both spellings resolve here.
        by_option_key = {entry["key"]: entry["key"] for entry in arcade["classes"]}
        by_option_key.update({
            entry["name"].lower().replace(" ", "_"): entry["key"]
            for entry in arcade["classes"]
        })

        chosen = self.options.suspension_starting_class.current_key
        if passthrough and passthrough.get("suspension_starting_class"):
            chosen = passthrough["suspension_starting_class"]
        chosen = by_option_key.get(chosen, chosen)
        self.suspension_starting_class = (
            chosen if chosen in startable else self.random.choice(startable)
        )

        # Which classes the goal wants a clear with, in the data's order so the
        # list reads the way the lobby does. Both spellings resolve, the same way
        # the starting class does, and an empty list means all of them.
        all_classes = [entry["key"] for entry in arcade["classes"]]
        wanted_classes = {
            by_option_key.get(key, key)
            for key in self.options.suspension_goal_classes.value
        }
        if passthrough and passthrough.get("suspension_goal_classes"):
            wanted_classes = set(passthrough["suspension_goal_classes"])
        self.suspension_goal_classes = [
            key for key in all_classes if key in wanted_classes
        ] or list(all_classes)

        # Seven of the eight. The Juggernaut is not an item at all: the map opens
        # it once a run has been cleared with each of the others, and putting a
        # copy in the pool would have meant an item that unlocks something
        # already unlocked: or worse, one that does not, if it arrived first.
        self.available_item_names.update(
            suspension_class_items[key] for key in startable
        )
        if self.suspension_difficulty_item and len(self.suspension_tier_index) > 1:
            self.available_item_names.add(self.suspension_difficulty_item)

        self.multiworld.push_precollected(
            self.create_item(suspension_class_items[self.suspension_starting_class])
        )

    @property
    def suspension_locations(self) -> list[dict[str, Any]]:
        arcade = self.suspension
        if arcade is None:
            return []
        from .locations import locations_by_map

        return locations_by_map.get(arcade["map"], [])

    def suspension_includes(self, entry: dict[str, Any]) -> bool:
        """Is this Suspension check part of the seed?"""
        trigger = entry["trigger"]
        if trigger["difficulty"] not in self.suspension_tier_index:
            return False

        kind = trigger["type"]
        if kind == SUSPENSION_AWARD:
            return trigger["award"] in self.suspension_awards
        if kind == SUSPENSION_SECTION:
            # Classanity decides which half of the section checks a seed uses:
            # the per-class ones or the single classless one. Never both, or the
            # same section clear would pay out twice.
            per_class = bool(trigger["class"])
            return per_class == bool(self.options.suspension_classanity)
        if kind == SUSPENSION_CLEAR:
            # Both halves, always. The classless one is "a run was finished at
            # this tier"; the per-class ones are what the Juggernaut waits on,
            # and it waits on them whether or not classanity is on.
            return True
        return False

    def suspension_explosive_class_items(self) -> list[str]:
        """Class items whose class can get explosives on the bridge.

        Three of the eight. The restock crates equip by class targetname and
        name only these, and no other class's booth loadout carries anything
        explosive, so a lobby without one of them has nothing that can hurt the
        tank in section 4.
        """
        arcade = self.suspension
        if arcade is None:
            return []
        return sorted(
            suspension_class_items[key]
            for key in arcade.get("explosive_classes", ())
            if key in suspension_class_items
        )

    def suspension_needs_explosives(self, trigger: dict[str, Any]) -> bool:
        """Is this check past the tank?

        Sections from the tank onward, and everything that depends on finishing
        a run: the clear and every medal. Sections before it are reachable with
        any class: section 3's detonation pack is a map item anybody can carry.
        """
        arcade = self.suspension
        if arcade is None:
            return False

        first = arcade.get("explosives_from_section")
        if not first:
            return False

        if trigger["type"] != SUSPENSION_SECTION:
            return True  # a clear or a medal, which needs the whole run

        for section in arcade.get("sections", ()):
            if section["key"] == trigger.get("section"):
                return int(section["index"]) >= int(first)
        return False

    def suspension_shuffled_class_items(self) -> list[str]:
        """The seven class items that exist. Never the Juggernaut's."""
        arcade = self.suspension
        if arcade is None:
            return []
        return sorted(
            suspension_class_items[entry["key"]]
            for entry in arcade["classes"]
            if entry["key"] != arcade["gated_class"]
            and entry["key"] in suspension_class_items
        )

    def suspension_classes_required(self, class_key: str) -> list[str]:
        """Class items a check naming this class needs."""
        arcade = self.suspension
        if not class_key or arcade is None:
            return []
        if class_key != arcade["gated_class"]:
            return [suspension_class_items[class_key]]
        # The Juggernaut has no item. It opens once a run has been cleared with
        # each of the other seven, so in logic it stands behind all seven of
        # theirs: which is also the last thing the goal waits on.
        return self.suspension_shuffled_class_items()

    def suspension_goal_rule(self):
        """A run cleared with each class the goal names, at the hardest tier.

        In items that is one per class named: except the Juggernaut, which has
        none and stands behind the other seven, so naming it asks for all seven.
        The medal the goal may also want is a matter of skill rather than of
        inventory. Both of those are the client's to judge from what has actually
        been checked.
        """
        player = self.player
        names = sorted({
            item
            for key in self.suspension_goal_classes
            for item in self.suspension_classes_required(key)
        })
        tier = max(self.suspension_tier_index.values(), default=0)
        difficulty_item = self.suspension_difficulty_item

        def rule(state) -> bool:
            if not state.has_all(names, player):
                return False
            if tier and difficulty_item:
                return state.has(difficulty_item, player, tier)
            return True

        return rule

    def choose_starting_weapons(self) -> None:
        """Decide what the run opens with.

        The medkit always, plus one melee weapon. Left alone that is the crowbar,
        exactly as before; with `random_starting_weapon` it is any melee weapon
        the seed's campaigns could hand out, so an Opposing Force run can open on
        a pipe wrench and a They Hunger run on a spanner.

        Whatever it lands on replaces the crowbar rather than joining it, and the
        one it replaced becomes something to find: every melee weapon is an item,
        so a wrench start puts the crowbar in the pool and leaves the crowbars in
        the levels refused until it arrives.
        """
        candidates = melee_starters_for(
            self.included_campaigns,
            allow_restricted=bool(self.options.allow_restricted_starting_weapon),
        )

        # Under Universal Tracker, what the run actually opened with. A fresh roll
        # would take a different weapon out of the pool than the server did.
        passthrough = self.tracker_passthrough
        if passthrough and passthrough.get("starting_weapons"):
            self.starting_weapons = list(passthrough["starting_weapons"])
            return

        if not self.options.random_starting_weapon or not candidates:
            self.starting_weapons = list(STARTING_WEAPONS)
            return

        name = self.random.choice(sorted(candidates))
        self.starting_weapons = list(candidates[name]) + list(FIXED_STARTING_WEAPONS)

    @property
    def included_chapters(self) -> list[dict[str, Any]]:
        """Every mission this seed actually contains, goal mission included."""
        return [c for c in CHAPTERS if c["key"] not in self.excluded_chapters]

    @property
    def goal_chapters(self) -> list[dict[str, Any]]:
        """The finale of each campaign in the seed. Every one has to be cleared."""
        return [c for c in self.included_chapters if c["is_goal"]]

    def create_regions(self) -> None:
        create_regions(self)

    def create_item(self, name: str) -> HalfLifeSvenItem:
        return create_item(self, name)

    def create_items(self) -> None:
        pool: list[HalfLifeSvenItem] = []

        starting_unlocks = {
            unlock_item_for_chapter[key] for key in self.starting_chapters
        }
        if self.suspension_enabled and self.suspension_starting_class:
            starting_unlocks.add(
                suspension_class_items[self.suspension_starting_class]
            )

        for name in sorted(self.available_item_names):
            if name in starting_unlocks:
                continue  # already in the starting inventory
            if name == self.suspension_difficulty_item:
                continue  # progressive: several copies, added below
            if name in self.vanilla_placements:
                location = self.get_location(self.vanilla_placements[name])
                location.place_locked_item(self.create_item(name))
                continue
            pool.append(self.create_item(name))

        # One fewer than the number of tiers, since Easy needs none. Progressive,
        # so the nth copy opens the nth tier and the order is never in doubt.
        if self.suspension_enabled and self.suspension_difficulty_item:
            pool += [
                self.create_item(self.suspension_difficulty_item)
                for _ in range(max(len(self.suspension_tier_index) - 1, 0))
            ]

        pool += [
            self.create_item(AIR_ACCELERATE_ITEM)
            for _ in range(self.air_accelerate_item_count)
        ]

        remaining = len(self.multiworld.get_unfilled_locations(self.player)) - len(pool)
        if remaining < 0:
            raise AssertionError(
                f"{self.game}: {-remaining} more progression items than locations"
            )
        pool += [self.create_item(name) for name in self.get_filler_names(remaining)]

        self.multiworld.itempool += pool

    @property
    def air_accelerate_item_count(self) -> int:
        """How many Progressive Air Acceleration items this seed places."""
        if not self.air_acceleration:
            return 0
        return len(air_accelerate_steps(*self.air_acceleration))

    def trap_weight(self, name: str) -> int:
        """The YAML's weight for one trap, e.g. `headcrab_trap_weight`."""
        return getattr(self.options, name.lower().replace(" ", "_") + "_weight").value

    def get_filler_names(self, count: int) -> list[str]:
        """Fill the leftover locations, with `trap_percentage` of them traps."""
        traps = round(count * self.options.trap_percentage.value / 100)
        weights = [self.trap_weight(name) for name in trap_items]
        # Every trap weighted to 0 means no traps at all, not a crash.
        if not any(weights):
            traps = 0
        names = self.random.choices(trap_items, weights=weights, k=traps) if traps else []
        names += self.random.choices(
            filler_items, weights=filler_weights, k=count - traps
        )
        # Otherwise every trap lands in the same stretch of the pool.
        self.random.shuffle(names)
        return names

    def get_filler_item_name(self) -> str:
        return self.random.choices(filler_items, weights=filler_weights, k=1)[0]

    def set_rules(self) -> None:
        # Entrance rules are attached in `create_regions`; only the win condition
        # is left. Every campaign in the seed has to be finished, so it is one
        # Victory event per campaign rather than a single shared one: with one
        # name held four times, any finale would end the run.
        player = self.player
        victories = [victory_event(c["campaign"]) for c in self.goal_chapters]
        # Suspension is a goal of its own when it is in the seed: a run cleared
        # as the Juggernaut, at the hardest tier the YAML allows.
        if self.suspension_enabled:
            victories.append(suspension_victory_event())
        self.multiworld.completion_condition[player] = (
            lambda state, names=victories: all(state.has(name, player) for name in names)
        )

    #runtime ---------------------------------------------------------

    def fill_slot_data(self) -> dict[str, Any]:
        """Everything the client needs to drive the game without shipping its own
        copy of the seed's settings."""
        return {
            # Kept for a client older than multi-campaign seeds: it reads a single
            # number and a single goal, which is exactly Half-Life's pair.
            "missions_required": self.missions_required_for.get(
                DEFAULT_CAMPAIGN, self.options.missions_required.value
            ),
            "goal_chapter": next(
                (c["key"] for c in self.goal_chapters if c["campaign"] == DEFAULT_CAMPAIGN),
                self.goal_chapters[0]["key"] if self.goal_chapters else "",
            ),
            "campaigns": list(self.included_campaigns),
            # What each campaign's finale is waiting on. The client counts
            # completions per campaign and tells the game which finales are open.
            # Named as Half-Life: Anniversary's world names it. The older key
            # carries the same value for a client from before the rename.
            "missions_required_by_campaign": dict(self.missions_required_for),
            "campaign_missions_required": dict(self.missions_required_for),
            # Campaign -> its finale. Older seeds sent a sorted list of finales;
            # the client reads both.
            "goal_chapters": {c["campaign"]: c["key"] for c in self.goal_chapters},
            "starting_chapters": sorted(self.starting_chapters),
            # Missions that are not in this seed. The client tells the plugin, so
            # the in-game list says "not in this seed" rather than showing a
            # mission that stays locked forever with no explanation.
            "excluded_chapters": sorted(self.excluded_chapters),
            # Whole categories of check the YAML switched off, by trigger type.
            # The client does not need it, but Universal Tracker does: it may be
            # working without the YAML, and would otherwise expect chargers a
            # `chargesanity: false` seed does not contain.
            "excluded_triggers": sorted(self.excluded_triggers),
            # What the run opens with, and what the game must therefore never
            # take away. Per seed since `random_starting_weapon`, so the plugin
            # is told rather than reading the static list in checkdata.txt.
            "starting_weapons": list(self.starting_weapons),
            "death_link": bool(self.options.death_link),
            "death_link_amnesty": self.options.death_link_amnesty.value,
            "shuffle_hev_suit": bool(self.options.shuffle_hev_suit),
            "shuffle_longjump": bool(self.options.shuffle_longjump),
            "shuffle_flashlight": bool(self.options.shuffle_flashlight),
            "melee_throw": bool(self.options.melee_throw),
            # Also for the tracker: seeds from before this key had no microwave
            # check, though their `excluded_triggers` does not say so.
            "include_microwave": MICROWAVE_TRIGGER not in self.excluded_triggers,
            # `[minimum, maximum]` the client walks the items between, or None
            # when air acceleration is left to the server. Swapped and clamped
            # here so the client never has to second-guess them.
            "air_acceleration": self.air_acceleration,
            # Whether Butterfingers hands the weapon back after its timer, or
            # only once the player has no weapons left at all. Absent: on.
            "butterfingers_reissue": bool(self.options.butterfingers_reissue),
            # Unshuffled equipment that is a real item at its vanilla location,
            # so the client must gate its pickup like any other. Seeds from
            # before this existed left the long jump module ungated instead.
            "placed_at_vanilla": sorted(self.vanilla_placements),
            # Campaign -> the item that is armour on its maps. Its presence is
            # also what tells a client this seed has per-campaign armour: a seed
            # without it had the HEV Suit everywhere.
            "armour_items": dict(ARMOUR_ITEMS),
            # Equipment actually shuffled into this seed's pool. The options
            # alone cannot say: `shuffle_hev_suit` shuffles only the armour of
            # campaigns the seed includes, and everything else it names has to be
            # treated as held from the start.
            "shuffled_equipment": sorted(
                name for name in optional_items
                if name in self.available_item_names
                and name not in self.vanilla_placements
            ),
            # The arcade map. A client older than it sees `suspension: false` and
            # behaves exactly as it did; the plugin needs the rest to know which
            # tiers exist, which medals are checks, and how to score a run.
            "suspension": self.suspension_enabled,
            "suspension_classanity": bool(self.options.suspension_classanity),
            "suspension_difficulties": list(self.suspension_tier_index),
            "suspension_awards": list(self.suspension_awards),
            "suspension_rolldown": bool(self.options.suspension_difficulty_rolldown),
            "suspension_starting_class": self.suspension_starting_class,
            # The goal is the client's to judge, so it needs the terms: every
            # class cleared at the capped tier, and whether the medal counts too.
            "suspension_goal_requires_award": bool(
                self.options.suspension_goal_requires_award
            ),
            # The class the *map* gates, not the goal's. It is what the client
            # watches the seven other clears for, since that class has no item
            # and opens itself. Named `suspension_goal_class` once, back when the
            # goal was a run cleared as the Juggernaut, and the old spelling is
            # still sent for a client that reads it.
            "suspension_gated_class": (
                self.suspension["gated_class"] if self.suspension_enabled else ""
            ),
            "suspension_goal_class": (
                self.suspension["gated_class"] if self.suspension_enabled else ""
            ),
            "suspension_goal_classes": list(self.suspension_goal_classes),
            # Whether a death takes the rest of the lobby with it, and where.
            # Forced off without a DeathLink to be the point of it.
            "lobby_death_link": (
                self.options.lobby_death_link.current_key
                if self.options.death_link
                else "off"
            ),
        }
