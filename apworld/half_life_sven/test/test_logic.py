"""World-specific logic tests.

Run these from an Archipelago source checkout:

    pytest test/general -k half_life
    pytest worlds/half_life_sven/test
"""

from BaseClasses import CollectionState
from . import HalfLifeSvenTestBase
from ..data import (
    CHAPTERS,
    CHAPTERS_BY_KEY,
    LOCATIONS,
    MELEE_STARTERS,
    UNLOCKABLE_CHAPTERS,
    unlockable_chapters_of,
)
from ..data.legacy import LEGACY_LOCATIONS, LEGACY_WEAPONS
from ..items import chapter_unlock_items, unlock_item_for_chapter


class StartingMissionMixin:
    """Every starting mission must be enterable with nothing but its unlock.

    Every location sits behind a mission entrance, so a gated starting mission
    means an empty sphere one and a fill failure. Asserted for each option set,
    because which missions qualify depends on logic difficulty and on whether the
    suit and long jump module are shuffled.
    """

    def test_the_starting_missions_are_reachable_from_nothing(self) -> None:
        world = self.multiworld.worlds[self.player]
        state = CollectionState(self.multiworld)

        for key in world.starting_chapters:
            chapter = CHAPTERS_BY_KEY[key]
            self.assertTrue(
                self.can_reach_entrance(f"Enter {chapter['name']}", state),
                f"{chapter['name']} was handed out as a starting mission but "
                f"cannot be entered with only its unlock item",
            )

    def test_the_seed_starts_with_one_mission(self) -> None:
        """One for the whole seed, from any included campaign, as long as one
        of them has a mission an item can open."""
        world = self.multiworld.worlds[self.player]
        if world.included_campaigns:
            self.assertEqual(len(world.starting_chapters), 1)
            (key,) = world.starting_chapters
            self.assertIn(CHAPTERS_BY_KEY[key]["campaign"], world.included_campaigns)

    def test_something_is_reachable_at_the_start(self) -> None:
        state = CollectionState(self.multiworld)
        reachable = [
            location for location in self.multiworld.get_locations(self.player)
            if location.can_reach(state)
        ]
        self.assertTrue(reachable, "sphere one is empty; fill cannot start")


class TestDefaults(StartingMissionMixin, HalfLifeSvenTestBase):
    options = {}

    def test_one_mission_is_precollected(self) -> None:
        precollected = [
            item for item in self.multiworld.precollected_items[self.player]
            if item.name in chapter_unlock_items
        ]
        self.assertEqual(len(precollected), 1)

    def test_precollected_unlock_is_not_also_in_the_pool(self) -> None:
        starting = {
            item.name for item in self.multiworld.precollected_items[self.player]
        }
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        for name in starting & set(chapter_unlock_items):
            self.assertNotIn(name, pool)

    def test_goal_missions_have_no_unlock_item(self) -> None:
        for chapter in CHAPTERS:
            if chapter["is_goal"]:
                self.assertNotIn(chapter["key"], unlock_item_for_chapter)

    def test_only_half_life_is_enabled_by_default(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertEqual(world.included_campaigns, ["half_life"])
        # And nothing from another campaign leaked into the pool.
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        self.assertNotIn("Displacer Cannon", pool)
        self.assertNotIn("Tommy Gun", pool)

    def test_the_crowbar_is_an_item_you_already_hold(self) -> None:
        """It exists, but a default seed starts you with it, so it is not in the pool."""
        world = self.multiworld.worlds[self.player]
        self.assertIn("Crowbar", world.item_name_to_id)

        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        self.assertNotIn("Crowbar", pool)
        self.assertNotIn("Crowbar", world.available_item_names)

    def test_removed_checks_stay_in_the_datapackage_but_not_the_seed(self) -> None:
        """An old seed still sends these ids, and Universal Tracker rejects the
        whole datapackage over one it cannot name."""
        world = self.multiworld.worlds[self.player]
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        placed = {loc.name for loc in self.multiworld.get_locations(self.player)}
        for name, (item_id, _) in LEGACY_WEAPONS.items():
            self.assertEqual(world.item_name_to_id.get(name), item_id)
            self.assertNotIn(name, pool)
        for location_id, (name, _) in LEGACY_LOCATIONS.items():
            self.assertEqual(world.location_name_to_id.get(name), location_id)
            self.assertNotIn(name, placed)
            # A group of the same name would make the name ambiguous in a YAML.
            self.assertNotIn(name, world.location_name_groups)
        for name in LEGACY_WEAPONS:
            self.assertNotIn(name, world.item_name_groups)

    def test_victory_needs_every_mission_by_default(self) -> None:
        """With the default missions_required, holding one mission short fails."""
        world = self.multiworld.worlds[self.player]
        self.assertEqual(
            world.options.missions_required.value,
            len(unlockable_chapters_of("half_life")),
        )

        state = self.multiworld.get_all_state(False)
        self.assertTrue(self.multiworld.completion_condition[self.player](state))


class TestMinimumMissions(StartingMissionMixin, HalfLifeSvenTestBase):
    options = {"missions_required": 1}

    def test_goal_opens_after_a_single_mission(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertEqual(world.options.missions_required.value, 1)
        state = self.multiworld.get_all_state(False)
        self.assertTrue(self.multiworld.completion_condition[self.player](state))


class TestEquipmentShuffled(StartingMissionMixin, HalfLifeSvenTestBase):
    options = {"shuffle_hev_suit": True, "shuffle_longjump": True}

    def test_equipment_is_in_the_pool(self) -> None:
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        self.assertIn("HEV Suit", pool)
        self.assertIn("Long Jump Module", pool)

    def test_xen_requires_the_long_jump_module(self) -> None:
        """Xen is unreachable on its unlock alone once the module is shuffled."""
        world = self.multiworld.worlds[self.player]
        state = self.multiworld.get_all_state(False)
        state.remove(world.create_item("Long Jump Module"))
        state.sweep_for_advancements()

        self.assertFalse(self.can_reach_entrance("Enter Xen", state))


class TestXenWeapons(HalfLifeSvenTestBase):
    options = {"logic_difficulty": "strict"}

    def test_xen_needs_both_the_tau_cannon_and_the_rpg(self) -> None:
        """Strict logic names these two outright, not a weapon tier."""
        world = self.multiworld.worlds[self.player]

        for missing in ("Tau Cannon", "RPG"):
            state = self.multiworld.get_all_state(False)
            state.remove(world.create_item(missing))
            state.sweep_for_advancements()

            for chapter in ("Xen", "Gonarch's Lair", "Interloper", "Nihilanth"):
                self.assertFalse(
                    self.can_reach_entrance(f"Enter {chapter}", state),
                    f"{chapter} is reachable without the {missing}",
                )

    def test_the_rest_of_the_campaign_is_not_tightened(self) -> None:
        """Only Xen onward names weapons; Surface Tension still takes any gun."""
        world = self.multiworld.worlds[self.player]
        state = self.multiworld.get_all_state(False)
        state.remove(world.create_item("Tau Cannon"))
        state.sweep_for_advancements()

        self.assertTrue(self.can_reach_entrance("Enter Surface Tension", state))


class TestEquipmentNotShuffled(StartingMissionMixin, HalfLifeSvenTestBase):
    options = {"shuffle_hev_suit": False, "shuffle_longjump": False}

    def test_equipment_is_absent_from_the_pool(self) -> None:
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        self.assertNotIn("HEV Suit", pool)
        self.assertNotIn("Long Jump Module", pool)

    def test_xen_is_reachable_without_equipment(self) -> None:
        state = self.multiworld.get_all_state(False)
        self.assertTrue(self.can_reach_entrance("Enter Xen", state))

    def test_half_life_xen_still_requires_the_long_jump_module(self) -> None:
        """Unshuffled only changes where it is, not that Xen asks for it."""
        # No sweep: it would walk to Lambda Core and pick the module up.
        state = self.multiworld.get_all_state(False)
        module = self.multiworld.get_location("First Long Jump Module", self.player).item
        if state.has(module.name, self.player):
            state.remove(module)
        for mission in ("Xen", "Gonarch's Lair", "Interloper", "Nihilanth"):
            self.assertFalse(self.can_reach_entrance(f"Enter {mission}", state), mission)

        state.collect(module, True)
        for mission in ("Xen", "Gonarch's Lair", "Interloper", "Nihilanth"):
            self.assertTrue(self.can_reach_entrance(f"Enter {mission}", state), mission)

    def test_the_long_jump_module_stays_at_its_vanilla_check(self) -> None:
        """Unshuffled, it is still an item, locked where Lambda Core hands it over."""
        location = self.multiworld.get_location("First Long Jump Module", self.player)
        self.assertIsNotNone(location.item)
        self.assertEqual(location.item.name, "Long Jump Module")
        self.assertTrue(location.locked)

        slot_data = self.multiworld.worlds[self.player].fill_slot_data()
        self.assertEqual(slot_data["placed_at_vanilla"], ["Long Jump Module"])
        self.assertNotIn("Long Jump Module", slot_data["shuffled_equipment"])


class TestPerCampaignArmour(StartingMissionMixin, HalfLifeSvenTestBase):
    options = {
        "include_half_life": True,
        "include_opposing_force": True,
        "shuffle_hev_suit": True,
    }

    def test_each_included_campaign_brings_its_own_armour(self) -> None:
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        self.assertIn("HEV Suit", pool)
        self.assertIn("PCV", pool)
        # Blue Shift is not in this seed, so neither is its armour.
        self.assertNotIn("Security Armor", pool)

    def test_slot_data_names_the_armour_for_each_campaign(self) -> None:
        slot_data = self.multiworld.worlds[self.player].fill_slot_data()
        self.assertEqual(slot_data["armour_items"]["opposing_force"], "PCV")
        self.assertEqual(slot_data["armour_items"]["blue_shift"], "Security Armor")
        self.assertIn("PCV", slot_data["shuffled_equipment"])
        self.assertNotIn("Security Armor", slot_data["shuffled_equipment"])


class TestFlashlightAndThrow(StartingMissionMixin, HalfLifeSvenTestBase):
    options = {"shuffle_flashlight": True, "melee_throw": True}

    def test_both_are_in_the_pool(self) -> None:
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        self.assertIn("Flashlight", pool)
        self.assertIn("Melee Throw", pool)


class TestFlashlightAndThrowOff(HalfLifeSvenTestBase):
    options = {"shuffle_flashlight": False, "melee_throw": False}

    def test_neither_is_in_the_pool(self) -> None:
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        self.assertNotIn("Flashlight", pool)
        self.assertNotIn("Melee Throw", pool)


class TestHealingPools(HalfLifeSvenTestBase):
    options = {"chargesanity": True}

    def test_xen_healing_pools_are_checks(self) -> None:
        names = {
            location.name for location in self.multiworld.get_locations(self.player)
        }
        self.assertIn("Xen: Healing Pool", names)


class TestTraps(HalfLifeSvenTestBase):
    options = {"trap_percentage": 50}

    def test_traps_replace_filler_not_progression(self) -> None:
        from BaseClasses import ItemClassification

        pool = [item for item in self.multiworld.itempool if item.player == self.player]
        traps = [i for i in pool if i.classification == ItemClassification.trap]
        progression = [
            i for i in pool if i.classification == ItemClassification.progression
        ]

        self.assertTrue(traps)
        # Every progression item is still in the pool; only filler gave way.
        self.assertEqual(len(progression), len(self.available_progression()))

    def available_progression(self) -> set:
        world = self.multiworld.worlds[self.player]
        return world.available_item_names - {
            unlock_item_for_chapter[key] for key in world.starting_chapters
        } - set(world.vanilla_placements)


class TestNoTraps(HalfLifeSvenTestBase):
    options = {"trap_percentage": 0}

    def test_the_default_pool_has_none(self) -> None:
        from BaseClasses import ItemClassification

        pool = [item for item in self.multiworld.itempool if item.player == self.player]
        self.assertFalse(
            [i for i in pool if i.classification == ItemClassification.trap]
        )


class TestChargesanityOff(StartingMissionMixin, HalfLifeSvenTestBase):
    options = {"chargesanity": False}

    def test_no_charger_locations_exist(self) -> None:
        charger_names = {
            entry["name"] for entry in LOCATIONS
            if entry["trigger"]["type"] == "charger"
        }
        names = {
            location.name for location in self.multiworld.get_locations(self.player)
        }
        self.assertFalse(names & charger_names)

    def test_the_weapon_and_mission_checks_survive(self) -> None:
        names = {
            location.name for location in self.multiworld.get_locations(self.player)
        }
        self.assertIn("First Shotgun", names)
        self.assertIn("Office Complex: Reached", names)

    def test_the_pool_shrinks_with_the_location_set(self) -> None:
        """Filler is sized from this slot's locations, so both drop together."""
        pool = [item for item in self.multiworld.itempool if item.player == self.player]
        non_event = [
            location for location in self.multiworld.get_locations(self.player)
            if location.address is not None
        ]
        # Equipment left at its vanilla check is placed there, not pooled.
        placed = self.multiworld.worlds[self.player].vanilla_placements
        self.assertEqual(len(pool) + len(placed), len(non_event))


class TestChargesanityOn(HalfLifeSvenTestBase):
    options = {"chargesanity": True}

    def test_charger_locations_exist(self) -> None:
        names = {
            location.name for location in self.multiworld.get_locations(self.player)
        }
        self.assertIn("Office Complex: Health Charger 1", names)


class TestBlackMesaInboundExcluded(StartingMissionMixin, HalfLifeSvenTestBase):
    options = {"include_black_mesa_inbound": False}

    def test_its_unlock_is_not_in_the_pool(self) -> None:
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        precollected = {
            item.name for item in self.multiworld.precollected_items[self.player]
        }
        unlock = unlock_item_for_chapter["black_mesa_inbound"]

        self.assertNotIn(unlock, pool)
        self.assertNotIn(unlock, precollected)

    def test_its_locations_do_not_exist(self) -> None:
        names = {
            location.name for location in self.multiworld.get_locations(self.player)
        }
        for name in names:
            self.assertFalse(name.startswith("Black Mesa Inbound"), name)

    def test_missions_required_drops_by_one(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertEqual(
            world.missions_required_for["half_life"],
            len(unlockable_chapters_of("half_life")) - 1,
        )

    def test_the_goal_is_still_reachable(self) -> None:
        state = self.multiworld.get_all_state(False)
        self.assertTrue(self.multiworld.completion_condition[self.player](state))


class TestEveryCampaign(StartingMissionMixin, HalfLifeSvenTestBase):
    options = {
        "include_half_life": True,
        "include_opposing_force": True,
        "include_blue_shift": True,
        "include_they_hunger": True,
    }

    def test_all_four_are_in_the_seed(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertEqual(
            world.included_campaigns,
            ["half_life", "opposing_force", "blue_shift", "they_hunger"],
        )

    def test_every_campaign_contributes_its_weapons(self) -> None:
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        precollected = {
            item.name for item in self.multiworld.precollected_items[self.player]
        }
        held = pool | precollected
        for name in ("Shotgun", "Displacer Cannon", "Tommy Gun"):
            self.assertIn(name, held)

    def test_winning_needs_all_four_finales(self) -> None:
        """One campaign cleared is not the seed cleared."""
        from ..data import victory_event

        world = self.multiworld.worlds[self.player]
        state = self.multiworld.get_all_state(False)
        self.assertTrue(self.multiworld.completion_condition[self.player](state))

        for campaign in world.included_campaigns:
            short = self.multiworld.get_all_state(False)
            short.remove(world.create_item(victory_event(campaign)))
            self.assertFalse(
                self.multiworld.completion_condition[self.player](short),
                f"the seed was won without finishing {campaign}",
            )


class TestOpposingForceOnly(StartingMissionMixin, HalfLifeSvenTestBase):
    options = {
        "include_half_life": False,
        "include_opposing_force": True,
    }

    def test_no_half_life_missions_are_in_the_seed(self) -> None:
        names = {
            location.name for location in self.multiworld.get_locations(self.player)
        }
        self.assertFalse([n for n in names if n.startswith("Office Complex")])
        self.assertTrue([n for n in names if n.startswith("Welcome To Black Mesa")])

    def test_it_keeps_its_own_weapon_checks(self) -> None:
        """A shared weapon's only check used to sit in a Half-Life map."""
        names = {
            location.name for location in self.multiworld.get_locations(self.player)
        }
        self.assertIn("Opposing Force: First Shotgun", names)

    def test_its_finale_is_the_only_goal(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertEqual(
            [c["key"] for c in world.goal_chapters], ["of_worlds_collide"]
        )


class BarnacleGrappleMixin:
    """Opposing Force is built around the grapple from Pit Worm's Nest part 4 on.

    A traversal requirement rather than a combat one, so unlike every other
    weapon gate it holds at both logic difficulties: which is why this mixin is
    run under strict and loose alike.
    """

    LATER_MISSIONS = ("Foxtrot Uniform", "The Package", "Worlds Collide")

    def without_the_grapple(self):
        world = self.multiworld.worlds[self.player]
        # Unswept until the grapple is gone, or the sweep collects the events
        # it opens and removing it afterwards takes none of them back.
        state = self.multiworld.get_all_state(perform_sweep=False)
        state.remove(world.create_item("Barnacle Grapple"))
        state.sweep_for_advancements()
        return state

    def test_the_grapple_is_in_the_pool(self) -> None:
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        self.assertIn("Barnacle Grapple", pool)

    def test_pit_worms_nest_part_4_needs_it(self) -> None:
        state = self.without_the_grapple()
        self.assertFalse(
            self.can_reach_entrance("Pit Worm's Nest: of4a4", state),
            "part 4 is reachable without the grapple",
        )

    def test_the_part_2_healing_pool_needs_it(self) -> None:
        """Across the gap the grapple crosses, under either logic."""
        state = self.without_the_grapple()
        location = self.multiworld.get_location(
            "Pit Worm's Nest: Healing Pool (Part 2)", self.player
        )
        self.assertFalse(location.can_reach(state))

    def test_the_earlier_parts_do_not(self) -> None:
        """Including part 3, which is where the grapple itself lies."""
        state = self.without_the_grapple()
        for map_name in ("of4a2", "of4a3"):
            self.assertTrue(
                self.can_reach_entrance(f"Pit Worm's Nest: {map_name}", state),
                f"{map_name} was gated on the grapple it comes before",
            )
        self.assertTrue(
            self.multiworld.get_location(
                "Opposing Force: First Barnacle Grapple", self.player
            ).can_reach(state),
            "the grapple's own pickup is behind the grapple",
        )

    def test_every_mission_after_it_needs_it(self) -> None:
        state = self.without_the_grapple()
        for name in self.LATER_MISSIONS:
            self.assertFalse(
                self.can_reach_entrance(f"Enter {name}", state),
                f"{name} is reachable without the grapple",
            )

    def test_the_missions_before_it_do_not(self) -> None:
        state = self.without_the_grapple()
        self.assertTrue(self.can_reach_entrance("Enter Pit Worm's Nest", state))
        self.assertTrue(self.can_reach_entrance("Enter Vicarious Reality", state))

    def test_the_seed_cannot_be_won_without_it(self) -> None:
        state = self.without_the_grapple()
        self.assertFalse(self.multiworld.completion_condition[self.player](state))


class TestBarnacleGrappleStrict(BarnacleGrappleMixin, HalfLifeSvenTestBase):
    options = {
        "include_half_life": False,
        "include_opposing_force": True,
        "logic_difficulty": "strict",
    }


class TestBarnacleGrappleLoose(BarnacleGrappleMixin, HalfLifeSvenTestBase):
    """The point of the `always` gate: loose logic drops weapon gates, not this one."""

    options = {
        "include_half_life": False,
        "include_opposing_force": True,
        "logic_difficulty": "loose",
    }

    def test_the_heavy_gate_really_is_dropped(self) -> None:
        """So the grapple is doing the work above, not the tier it sits beside."""
        world = self.multiworld.worlds[self.player]
        state = self.multiworld.get_all_state(False)
        for name in ("RPG", "SAW", "Displacer Cannon",
                     "Spore Launcher", "Sniper Rifle", "Shotgun", "MP5"):
            state.remove(world.create_item(name))
        state.sweep_for_advancements()

        self.assertTrue(self.can_reach_entrance("Enter Foxtrot Uniform", state))


class TestRandomStartingWeapon(StartingMissionMixin, HalfLifeSvenTestBase):
    options = {
        "include_half_life": True,
        "include_opposing_force": True,
        "include_they_hunger": True,
        "random_starting_weapon": True,
    }

    def melee_items(self) -> dict[str, str]:
        """Melee item name -> its classname, across the campaigns in this seed."""
        return {
            name: classnames[0]
            for campaign in ("half_life", "opposing_force", "they_hunger")
            for name, classnames in MELEE_STARTERS[campaign].items()
        }

    def test_it_starts_with_exactly_one_melee_weapon_and_the_medkit(self) -> None:
        world = self.multiworld.worlds[self.player]
        melee = set(self.melee_items().values())

        self.assertIn("weapon_medkit", world.starting_weapons)
        chosen = [c for c in world.starting_weapons if c in melee]
        self.assertEqual(len(chosen), 1, world.starting_weapons)

    def test_the_chosen_weapon_is_not_also_in_the_pool(self) -> None:
        """You cannot be sent a wrench you are already holding."""
        world = self.multiworld.worlds[self.player]
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        held = set(world.starting_weapons)

        chosen = [n for n, c in self.melee_items().items() if c in held]
        self.assertEqual(len(chosen), 1, world.starting_weapons)
        self.assertNotIn(chosen[0], pool)
        self.assertNotIn(chosen[0], world.available_item_names)

    def test_every_melee_weapon_it_passed_over_is_in_the_pool(self) -> None:
        """The crowbar included: a wrench start must leave a crowbar to find."""
        world = self.multiworld.worlds[self.player]
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        held = set(world.starting_weapons)

        for name, classname in self.melee_items().items():
            if classname not in held:
                self.assertIn(name, pool, name)


class TestStartingWeaponLeftAlone(StartingMissionMixin, HalfLifeSvenTestBase):
    options = {"include_opposing_force": True, "random_starting_weapon": False}

    def test_it_is_still_the_crowbar(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertEqual(world.starting_weapons, ["weapon_crowbar", "weapon_medkit"])

    def test_the_wrench_is_a_normal_item(self) -> None:
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        self.assertIn("Pipe Wrench", pool)
        # And the crowbar is not, since this seed hands it over on the first spawn.
        self.assertNotIn("Crowbar", pool)


class TestSharedWeaponsWithoutHalfLife(HalfLifeSvenTestBase):
    """A weapon Half-Life declared but another campaign is full of."""

    options = {"include_half_life": False, "include_opposing_force": True}

    def test_the_shotgun_is_still_an_item(self) -> None:
        world = self.multiworld.worlds[self.player]
        for name in ("Shotgun", "MP5", "RPG"):
            self.assertIn(name, world.available_item_names)

    def test_weapons_no_campaign_holds_are_left_out(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertNotIn("Tommy Gun", world.available_item_names)


class TestNoCampaignsEnabled(StartingMissionMixin, HalfLifeSvenTestBase):
    """A YAML can switch everything off; a seed still has to contain something."""

    options = {
        "include_half_life": False,
        "include_opposing_force": False,
        "include_blue_shift": False,
        "include_they_hunger": False,
    }

    def test_it_falls_back_to_half_life(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertEqual(world.included_campaigns, ["half_life"])


class TestIndependentMissionCounts(HalfLifeSvenTestBase):
    """Each campaign's finale answers to its own setting and no other."""

    options = {
        "include_half_life": True,
        "include_opposing_force": True,
        "missions_required": 1,
        "opposing_force_missions_required": 9,
    }

    def test_each_campaign_keeps_its_own_number(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertEqual(world.missions_required_for["half_life"], 1)
        self.assertEqual(world.missions_required_for["opposing_force"], 9)

    def test_finishing_one_campaign_does_not_open_the_other(self) -> None:
        from ..data import mission_complete_event

        world = self.multiworld.worlds[self.player]
        state = CollectionState(self.multiworld)
        # Nine Half-Life missions is more than enough for Nihilanth and nothing
        # at all for Worlds Collide.
        for _ in range(9):
            state.collect(world.create_item(mission_complete_event("half_life")), True)
        state.sweep_for_advancements()

        self.assertFalse(self.can_reach_entrance("Enter Worlds Collide", state))


class TestLooseLogic(StartingMissionMixin, HalfLifeSvenTestBase):
    options = {"logic_difficulty": "loose"}

    def test_weapon_gates_are_dropped(self) -> None:
        """Loose logic lets you into a late mission on its unlock alone."""
        world = self.multiworld.worlds[self.player]
        state = CollectionState(self.multiworld)
        state.collect(world.create_item(unlock_item_for_chapter["surface_tension"]), True)

        self.assertTrue(self.can_reach_entrance("Enter Surface Tension", state))


class TestPairedFinale(StartingMissionMixin, HalfLifeSvenTestBase):
    """Blue Shift's finale is the tail of Power Struggle, not a mission of its own.

    A Leap Of Faith is the escape cutscene: watching it means nothing until the
    mission it follows is behind you, so its entrance asks for that mission by
    name on top of `blue_shift_missions_required`.
    """

    options = {
        "include_half_life": False,
        "include_blue_shift": True,
        "blue_shift_missions_required": 1,
        "logic_difficulty": "loose",
    }

    def test_the_count_alone_does_not_open_it(self) -> None:
        from ..data import chapter_cleared_event, mission_complete_event

        world = self.multiworld.worlds[self.player]
        state = CollectionState(self.multiworld)
        # Far more missions than the one it asks for, and none of them the one.
        # Not swept: the count opens Power Struggle itself, and a sweep would
        # clear it, which is the very event this asks to be missing.
        for _ in range(6):
            state.collect(world.create_item(mission_complete_event("blue_shift")), True)
        self.assertFalse(self.can_reach_entrance("Enter A Leap Of Faith", state))

        state.collect(
            world.create_item(chapter_cleared_event("bs_power_struggle")), True
        )
        self.assertTrue(self.can_reach_entrance("Enter A Leap Of Faith", state))

    def test_power_struggle_has_no_unlock_item(self) -> None:
        """It shares the finale's seal, so nothing in any pool opens it."""
        self.assertNotIn("bs_power_struggle", unlock_item_for_chapter)

        pool = {
            item.name for item in self.multiworld.itempool if item.player == self.player
        }
        starting = {
            item.name for item in self.multiworld.precollected_items[self.player]
        }
        self.assertNotIn("Power Struggle Unlock", pool | starting)

    def test_the_count_opens_power_struggle(self) -> None:
        from ..data import mission_complete_event

        world = self.multiworld.worlds[self.player]
        state = CollectionState(self.multiworld)

        # Nothing finished yet: sealed, however many unlock items are held.
        self.assertFalse(self.can_reach_entrance("Enter Power Struggle", state))

        # One mission is what this seed asks for, and it is all it asks for:
        # no item, and no clearing of the mission it is paired with.
        state.collect(world.create_item(mission_complete_event("blue_shift")), True)
        state.sweep_for_advancements()
        self.assertTrue(self.can_reach_entrance("Enter Power Struggle", state))

    def test_clearing_power_struggle_grants_the_event(self) -> None:
        names = {
            location.name for location in self.multiworld.get_locations(self.player)
        }
        self.assertIn("Power Struggle: Cleared", names)

    def test_the_seed_is_still_winnable(self) -> None:
        state = self.multiworld.get_all_state(False)
        self.assertTrue(self.multiworld.completion_condition[self.player](state))


class TestWeaponSources(HalfLifeSvenTestBase):
    """A "First ..." check opens through any mission's first copy.

    Missions are played in any order, so the earliest copy in campaign order is
    not the one a player meets first. Loose logic, so no mission door asks for
    a weapon and only the unlock items decide what is open.
    """

    options = {
        "include_half_life": False,
        "include_opposing_force": True,
        "logic_difficulty": "loose",
    }

    def with_only(self, *chapter_keys: str):
        """Everything, but with only these missions' unlocks held."""
        world = self.multiworld.worlds[self.player]
        state = self.multiworld.get_all_state(False)
        for key, name in unlock_item_for_chapter.items():
            if key not in chapter_keys and CHAPTERS_BY_KEY[key]["campaign"] == "opposing_force":
                while state.has(name, self.player):
                    state.remove(world.create_item(name))
        state.sweep_for_advancements()
        return state

    def test_a_later_missions_copy_opens_it(self) -> None:
        """First Glock is anchored in Missing In Action; Vicarious Reality has one too."""
        location = self.multiworld.get_location("Opposing Force: First Glock", self.player)
        self.assertTrue(location.can_reach(self.with_only("of_vicarious_reality")))

    def test_a_mission_without_one_does_not(self) -> None:
        location = self.multiworld.get_location("Opposing Force: First Glock", self.player)
        self.assertFalse(location.can_reach(self.with_only("of_crush_depth")))

    def test_every_weapon_check_has_its_sources(self) -> None:
        for entry in LOCATIONS:
            if entry["trigger"]["type"] == "weapon_pickup":
                self.assertTrue(entry.get("sources"), entry["name"])
                self.assertEqual(entry["sources"][0]["map"], entry["map"], entry["name"])

    def test_the_displacer_gates_its_spots(self) -> None:
        world = self.multiworld.worlds[self.player]
        state = self.multiworld.get_all_state(False)
        state.remove(world.create_item("Displacer Cannon"))
        state.sweep_for_advancements()
        for name in (
            "Crush Depth: Health Charger (Part 2)",
            "Vicarious Reality: Healing Pool (Part 1)",
            "Pit Worm's Nest: Healing Pool (Part 1)",
        ):
            location = self.multiworld.get_location(name, self.player)
            self.assertFalse(location.can_reach(state), f"{name} without the displacer")
        state.collect(world.create_item("Displacer Cannon"), True)
        state.sweep_for_advancements()
        for name in (
            "Crush Depth: Health Charger (Part 2)",
            "Vicarious Reality: Healing Pool (Part 1)",
            "Pit Worm's Nest: Healing Pool (Part 1)",
        ):
            self.assertTrue(
                self.multiworld.get_location(name, self.player).can_reach(state), name
            )


class TestLegacyLocationNames(HalfLifeSvenTestBase):
    """A YAML written for an older release still names locations its way."""

    options = {"include_opposing_force": True}

    def test_old_names_resolve_to_the_current_ones(self) -> None:
        groups = self.multiworld.worlds[self.player].location_name_groups
        self.assertEqual(groups["Opposing Force - First Glock"], {"Opposing Force: First Glock"})
        self.assertEqual(groups["Opposing Force - First HEV Suit"], {"Opposing Force: First PCV"})
        # An alias that is also a real name would shadow that location.
        self.assertFalse(set(self.multiworld.worlds[self.player].location_names) & set(groups))

    def test_every_old_mission_check_name_resolves_to_one_location(self) -> None:
        """Mission checks once read `Mission - Thing`; they now read `Mission: Thing`."""
        groups = self.multiworld.worlds[self.player].location_name_groups
        chapter_names = {c["key"]: c["name"] for c in CHAPTERS}
        prefixed = [
            e for e in LOCATIONS
            if e["name"].startswith(chapter_names.get(e["chapter"], "\0") + ": ")
        ]
        self.assertTrue(prefixed)
        for entry in prefixed:
            name = chapter_names[entry["chapter"]]
            old = f"{name} - {entry['name'][len(name) + 2:]}"
            self.assertEqual(groups.get(old), {entry["name"]}, old)
        # A mission name holding ": " itself keeps it in the old name.
        self.assertEqual(
            groups["They Hunger: Episode 1 - Part 2 Reached"],
            {"They Hunger: Episode 1: Part 2 Reached"},
        )

    def test_old_names_are_accepted_in_exclude_locations(self) -> None:
        """What generation does to the option: verified, then groups expanded."""
        from BaseClasses import PlandoOptions
        from Options import ExcludeLocations

        world = type(self.multiworld.worlds[self.player])
        option = ExcludeLocations.from_any(
            ["Opposing Force - First Glock", "Opposing Force - First HEV Suit"]
        )
        option.verify(world, "Player1", PlandoOptions.bosses)
        excluded = option.value
        self.assertIn("Opposing Force: First Glock", excluded)
        self.assertIn("Opposing Force: First PCV", excluded)


class TestSlotDataNames(HalfLifeSvenTestBase):
    """Named as Half-Life: Anniversary names them, with the old key kept."""

    options = {"include_opposing_force": True}

    def test_both_seal_keys_carry_the_same_counts(self) -> None:
        slot_data = self.multiworld.worlds[self.player].fill_slot_data()
        self.assertEqual(
            slot_data["missions_required_by_campaign"],
            slot_data["campaign_missions_required"],
        )
        self.assertEqual(
            set(slot_data["missions_required_by_campaign"]),
            {"half_life", "opposing_force"},
        )

    def test_goal_chapters_maps_each_campaign_to_its_finale(self) -> None:
        slot_data = self.multiworld.worlds[self.player].fill_slot_data()
        self.assertEqual(
            slot_data["goal_chapters"],
            {"half_life": "nihilanth", "opposing_force": "of_worlds_collide"},
        )


class TestAomClassic(StartingMissionMixin, HalfLifeSvenTestBase):
    options = {"include_half_life": False, "include_aom_classic": True}

    def test_it_is_the_only_campaign(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertEqual(world.included_campaigns, ["aom_classic"])

    def test_it_has_its_own_weapons_and_not_the_directors_cuts(self) -> None:
        names = self.multiworld.worlds[self.player].available_item_names
        self.assertIn("AoM AK-47", names)
        self.assertNotIn("AoM DC P228", names)

    def test_the_alleys_want_a_gun(self) -> None:
        world = self.multiworld.worlds[self.player]
        state = CollectionState(self.multiworld)
        state.collect(world.create_item("AoM: Alleys Unlock"), prevent_sweep=True)
        self.assertFalse(self.can_reach_entrance("Enter AoM: Alleys", state))
        state.collect(world.create_item("AoM Beretta"), prevent_sweep=True)
        self.assertTrue(self.can_reach_entrance("Enter AoM: Alleys", state))


class TestAomDirectorsCut(StartingMissionMixin, HalfLifeSvenTestBase):
    """One toggle, and the ending option picks which of the three it means."""

    options = {
        "include_half_life": False,
        "include_aom_directors_cut": True,
        "aom_directors_cut_ending": "ending_2",
    }

    def test_only_the_chosen_ending_is_in_the_seed(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertEqual(world.included_campaigns, ["aom_dc2"])

    def test_every_weapon_is_in_the_seed(self) -> None:
        names = self.multiworld.worlds[self.player].available_item_names
        for name in ("AoM DC Knife", "AoM DC Glock", "AoM DC L85A1", "AoM DC Uzi"):
            self.assertIn(name, names)


class TestAomDirectorsCutEndingAlone(HalfLifeSvenTestBase):
    """Picking an ending does not by itself add the campaign."""

    options = {"aom_directors_cut_ending": "ending_1"}

    def test_it_is_still_a_half_life_seed(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertEqual(world.included_campaigns, ["half_life"])


class TestAomEndingOneMissionCount(HalfLifeSvenTestBase):
    """Ending 1 is a mission shorter, and the count is lowered to fit."""

    options = {
        "include_half_life": False,
        "include_aom_directors_cut": True,
        "aom_directors_cut_ending": "ending_1",
        "aom_directors_cut_missions_required": 7,
    }

    def test_the_seed_can_still_be_won(self) -> None:
        state = self.multiworld.get_all_state(False)
        self.assertTrue(self.multiworld.completion_condition[self.player](state))


class TestMeleeWeaponsGroup(HalfLifeSvenTestBase):
    def test_it_holds_every_campaigns_melee_weapons(self) -> None:
        groups = self.multiworld.worlds[self.player].item_name_groups
        self.assertEqual(
            groups["Melee Weapons"],
            {"Crowbar", "Pipe Wrench", "Spanner",
             "AoM Knife", "AoM DC Knife", "AoM DC Hammer", "AoM DC Axe"},
        )
        self.assertLessEqual(groups["Melee Weapons"], groups["Weapons"])


class TestDutyCallsBarrel(StartingMissionMixin, HalfLifeSvenTestBase):
    """Part 2 opens on an explosive barrel that has to be shot, at any logic."""

    options = {
        "include_half_life": False,
        "include_blue_shift": True,
        "logic_difficulty": "loose",
    }

    def state_with(self, *names: str):
        from ..data import REQUIREMENT_GROUPS

        world = self.multiworld.worlds[self.player]
        state = self.multiworld.get_all_state(perform_sweep=False)
        for name in REQUIREMENT_GROUPS["barrel_shooter"]:
            while state.has(name, self.player):
                state.remove(world.create_item(name))
        for name in names:
            state.collect(world.create_item(name), True)
        state.sweep_for_advancements()
        return state

    def test_part_2_needs_something_to_shoot_with(self) -> None:
        self.assertFalse(self.can_reach_entrance("Duty Calls: ba_canal1b", self.state_with()))

    def test_a_pistol_is_enough(self) -> None:
        self.assertTrue(self.can_reach_entrance("Duty Calls: ba_canal1b", self.state_with("Glock")))

    def test_so_is_the_rpg(self) -> None:
        self.assertTrue(self.can_reach_entrance("Duty Calls: ba_canal1b", self.state_with("RPG")))

    def test_the_mission_door_stays_open(self) -> None:
        self.assertTrue(self.can_reach_entrance("Enter Duty Calls", self.state_with()))


class TestShockRoach(HalfLifeSvenTestBase):
    options = {"include_opposing_force": True}

    def test_it_is_an_opposing_force_item_and_a_check(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertIn("Shock Roach", world.available_item_names)
        names = {location.name for location in self.multiworld.get_locations(self.player)}
        self.assertIn("Opposing Force: First Shock Roach", names)


class TestShockRoachHalfLifeOnly(HalfLifeSvenTestBase):
    def test_a_half_life_seed_has_none(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertNotIn("Shock Roach", world.available_item_names)


class TestBlueShiftOnlyWeapons(HalfLifeSvenTestBase):
    """Half-Life's weapons are built in and work on Blue Shift's maps."""

    options = {"include_half_life": False, "include_blue_shift": True}

    def test_it_gets_half_lifes_weapons(self) -> None:
        world = self.multiworld.worlds[self.player]
        for name in ("Crossbow", "Tau Cannon", "Gluon Gun", "Hivehand"):
            self.assertIn(name, world.available_item_names)

    def test_but_not_other_campaigns_own(self) -> None:
        world = self.multiworld.worlds[self.player]
        for name in ("Tommy Gun", "Displacer Cannon", "Shock Roach"):
            self.assertNotIn(name, world.available_item_names)


class TestSuspensionOnlyWeapons(HalfLifeSvenTestBase):
    options = {"include_half_life": False, "suspension": True}

    def test_no_campaign_weapons(self) -> None:
        world = self.multiworld.worlds[self.player]
        for name in ("Shotgun", "Crossbow", "Tau Cannon"):
            self.assertNotIn(name, world.available_item_names)


class TestNotOnlyTheRpg(HalfLifeSvenTestBase):
    """Strict Forget About Freeman and Lambda Core want more than the RPG."""

    options = {"logic_difficulty": "strict"}

    def state_with(self, *names: str):
        from ..data import REQUIREMENT_GROUPS

        world = self.multiworld.worlds[self.player]
        state = self.multiworld.get_all_state(perform_sweep=False)
        weapons = set(REQUIREMENT_GROUPS["heavy"]) | set(REQUIREMENT_GROUPS["not_rpg"])
        for name in weapons:
            while state.has(name, self.player):
                state.remove(world.create_item(name))
        for name in names:
            state.collect(world.create_item(name), True)
        state.sweep_for_advancements()
        return state

    def test_the_rpg_alone_is_not_enough(self) -> None:
        self.assertFalse(self.can_reach_entrance("Enter Lambda Core", self.state_with("RPG")))

    def test_the_rpg_and_a_pistol_are(self) -> None:
        self.assertTrue(
            self.can_reach_entrance("Enter Lambda Core", self.state_with("RPG", "Glock"))
        )

    def test_a_heavy_weapon_on_its_own_still_is(self) -> None:
        self.assertTrue(self.can_reach_entrance("Enter Lambda Core", self.state_with("Shotgun")))


class TestBlueShiftFlashlight(HalfLifeSvenTestBase):
    """Captive Freight's dark half and the chumtoad cave's snarks."""

    options = {
        "include_half_life": False,
        "include_blue_shift": True,
        "shuffle_flashlight": True,
        "logic_difficulty": "strict",
    }

    def state(self, flashlight: bool):
        world = self.multiworld.worlds[self.player]
        state = self.multiworld.get_all_state(perform_sweep=False)
        if not flashlight:
            state.remove(world.create_item("Flashlight"))
        state.sweep_for_advancements()
        return state

    def test_it_is_progression(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertTrue(world.create_item("Flashlight").advancement)

    def test_captive_freight_part_4_needs_it(self) -> None:
        entrance = "Captive Freight: ba_yard3a"
        self.assertFalse(self.can_reach_entrance(entrance, self.state(False)))
        self.assertTrue(self.can_reach_entrance(entrance, self.state(True)))


class TestBlueShiftFlashlightLoose(HalfLifeSvenTestBase):
    options = {
        "include_half_life": False,
        "include_blue_shift": True,
        "shuffle_flashlight": True,
        "logic_difficulty": "loose",
    }

    def test_captive_freight_does_not_need_it(self) -> None:
        world = self.multiworld.worlds[self.player]
        state = self.multiworld.get_all_state(perform_sweep=False)
        state.remove(world.create_item("Flashlight"))
        state.sweep_for_advancements()
        self.assertTrue(self.can_reach_entrance("Captive Freight: ba_yard3a", state))


class TestMicrowave(HalfLifeSvenTestBase):
    options = {"include_microwave": True}

    def test_it_is_a_check(self) -> None:
        names = {location.name for location in self.multiworld.get_locations(self.player)}
        self.assertIn("Anomalous Materials: Microwave (Part 1)", names)

    def test_slot_data_says_so(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertTrue(world.fill_slot_data()["include_microwave"])


class TestMicrowaveOff(HalfLifeSvenTestBase):
    def test_it_is_not_a_check_by_default(self) -> None:
        names = {location.name for location in self.multiworld.get_locations(self.player)}
        self.assertNotIn("Anomalous Materials: Microwave (Part 1)", names)


class TestAirAcceleration(HalfLifeSvenTestBase):
    options = {"progressive_air_acceleration": True}

    def test_the_count_follows_from_the_bounds(self) -> None:
        from ..data import AIR_ACCELERATE_ITEM, air_accelerate_steps

        pool = [i.name for i in self.multiworld.itempool if i.player == self.player]
        self.assertEqual(pool.count(AIR_ACCELERATE_ITEM), len(air_accelerate_steps(10, 100)))
        self.assertEqual(pool.count(AIR_ACCELERATE_ITEM), 15)

    def test_slot_data_carries_the_bounds(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertEqual(world.fill_slot_data()["air_acceleration"], [10, 100])


class TestAirAccelerationSwapped(HalfLifeSvenTestBase):
    options = {
        "progressive_air_acceleration": True,
        "air_acceleration_minimum": 150,
        "air_acceleration_maximum": 0,
    }

    def test_bounds_are_put_the_right_way_round(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertEqual(world.fill_slot_data()["air_acceleration"], [0, 150])
        pool = [i.name for i in self.multiworld.itempool if i.player == self.player]
        self.assertEqual(pool.count("Progressive Air Acceleration"), 23)


class TestAirAccelerationOff(HalfLifeSvenTestBase):
    def test_none_in_the_pool(self) -> None:
        pool = [i.name for i in self.multiworld.itempool if i.player == self.player]
        self.assertNotIn("Progressive Air Acceleration", pool)
        world = self.multiworld.worlds[self.player]
        self.assertIsNone(world.fill_slot_data()["air_acceleration"])


class TestAirAccelerationLadder(HalfLifeSvenTestBase):
    def test_values_walk_from_minimum_to_maximum(self) -> None:
        from ..data import air_accelerate_steps, air_accelerate_value

        steps = air_accelerate_steps(10, 100)
        self.assertEqual(air_accelerate_value(10, 100, 0), 10)
        self.assertEqual(air_accelerate_value(10, 100, len(steps)), 100)
        self.assertEqual(air_accelerate_value(10, 100, len(steps) + 5), 100)
        self.assertEqual(steps, sorted(steps))
        self.assertEqual(air_accelerate_steps(40, 40), [])


class TestTrapWeights(HalfLifeSvenTestBase):
    options = {
        "trap_percentage": 100,
        "scientist_trap_weight": 0,
        "headcrab_trap_weight": 0,
        "butterfingers_trap_weight": 0,
        "bot_swarm_trap_weight": 0,
        "bunny_hop_trap_weight": 0,
        "sticky_key_trap_weight": 0,
        "reload_trap_weight": 10,
    }

    def test_only_the_weighted_trap_appears(self) -> None:
        from ..items import trap_items

        pool = [i.name for i in self.multiworld.itempool if i.player == self.player]
        traps = {name for name in pool if name in trap_items}
        self.assertEqual(traps, {"Reload Trap"})


class TestTrapWeightsAllZero(HalfLifeSvenTestBase):
    options = {
        "trap_percentage": 100,
        "scientist_trap_weight": 0,
        "headcrab_trap_weight": 0,
        "butterfingers_trap_weight": 0,
        "bot_swarm_trap_weight": 0,
        "bunny_hop_trap_weight": 0,
        "sticky_key_trap_weight": 0,
        "reload_trap_weight": 0,
    }

    def test_no_traps_rather_than_a_crash(self) -> None:
        from ..items import trap_items

        pool = [i.name for i in self.multiworld.itempool if i.player == self.player]
        self.assertFalse([name for name in pool if name in trap_items])


class TestButterfingersReissueSlotData(HalfLifeSvenTestBase):
    options = {"butterfingers_reissue": False}

    def test_it_is_sent(self) -> None:
        world = self.multiworld.worlds[self.player]
        self.assertFalse(world.fill_slot_data()["butterfingers_reissue"])
