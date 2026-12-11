from __future__ import annotations

from dataclasses import dataclass

from Options import (
    Choice,
    DeathLink,
    DefaultOnToggle,
    OptionSet,
    PerGameCommonOptions,
    Range,
    StartInventoryPool,
    Toggle,
    Visibility,
)

from .data import AIR_ACCELERATE_CAP, unlockable_chapters_of

_CAMPAIGN_KEYS = (
    "half_life", "opposing_force", "blue_shift", "they_hunger",
    "aom_classic", "aom_dc1", "aom_dc2", "aom_dc3",
)

# Each campaign's own ceiling: the missions that can be finished before its seal
# opens. That is everything except the finale, and except any mission sealed
# alongside the finale: Blue Shift's Power Struggle, which this very count
# opens, so it can never be one of the missions counted toward it.
#
# Blue Shift's ceiling is therefore 5 where it used to be 6. A Range refuses an
# out-of-range value rather than clamping it, so a Blue Shift YAML that spells
# out the old default of 6 has to be edited down. Deliberate: the alternative is
# a setting that silently means something other than what it says.
_MAX = {key: len(unlockable_chapters_of(key)) for key in _CAMPAIGN_KEYS}

MAX_MISSIONS = _MAX["half_life"]


class MissionsRequired(Range):
    """How many Half-Life missions open Worlds Collide.

    Independent of every other campaign's setting.
    """

    display_name = "Missions Required"
    range_start = 1
    range_end = _MAX["half_life"]
    default = _MAX["half_life"]


class OpposingForceMissionsRequired(Range):
    """How many Opposing Force missions open Worlds Collide.

    Independent of every other campaign's setting. Ignored unless Opposing Force
    is in the seed.
    """

    display_name = "Opposing Force Missions Required"
    range_start = 1
    range_end = _MAX["opposing_force"]
    default = _MAX["opposing_force"]


class BlueShiftMissionsRequired(Range):
    """How many Blue Shift missions open Power Struggle.

    Power Struggle and A Leap of Faith are together, so only 5 missions in this.

    Independent of every other campaign's setting. Ignored unless Blue Shift is
    in the seed.
    """

    display_name = "Blue Shift Missions Required"
    range_start = 1
    range_end = _MAX["blue_shift"]
    default = _MAX["blue_shift"]


class TheyHungerMissionsRequired(Range):
    """How many They Hunger episodes open Episode 3.

    Independent of every other campaign's setting. Ignored unless They Hunger is
    in the seed. There are only two other episodes, so this is 1 or 2.
    """

    display_name = "They Hunger Missions Required"
    range_start = 1
    range_end = _MAX["they_hunger"]
    default = _MAX["they_hunger"]


class AomClassicMissionsRequired(Range):
    """How many Afraid of Monsters missions open its finale, Heaven.

    Independent of every other campaign's setting. Ignored unless Afraid of
    Monsters is in the seed. Lowered to fit when the intro mission is excluded.
    """

    display_name = "Afraid of Monsters Missions Required"
    range_start = 1
    range_end = _MAX["aom_classic"]
    default = _MAX["aom_classic"]


class AomDirectorsCutMissionsRequired(Range):
    """How many Director's Cut missions open its finale, Heaven.

    Independent of every other campaign's setting. Ignored unless the Director's
    Cut is in the seed. Ending 1 has one mission fewer than endings 2 and 3; a
    number above what the chosen ending has is lowered to fit.
    """

    display_name = "AoM Director's Cut Missions Required"
    range_start = 1
    range_end = max(_MAX["aom_dc1"], _MAX["aom_dc2"], _MAX["aom_dc3"])
    default = max(_MAX["aom_dc1"], _MAX["aom_dc2"], _MAX["aom_dc3"])


class LogicDifficulty(Choice):
    """How much firepower logic assumes you need to clear a mission.

    strict: a mission is only expected of you once you own a weapon suited to it.
    Anything from We've Got Hostiles onward wants a firearm; Forget About Freeman
    and Lambda Core want something heavier than a pistol; Xen onward wants the Tau
    cannon and the RPG by name, plus the long jump module and HEV suit when those
    are shuffled. Safe for anyone, and the default.

    loose: weapon requirements are dropped entirely, so the generator may expect
    you to clear Surface Tension with a crowbar and will happily place your only
    gun behind a mission that assumes you already have one. The equipment gates on
    Xen still apply.

    Gates are per mission, not per part: being in logic means the mission is
    enterable, not that every corner of it is comfortable.
    """

    display_name = "Logic Difficulty"
    option_strict = 0
    option_loose = 1
    default = 0


class Chargesanity(DefaultOnToggle):
    """Every health charger, HEV charge panel and Xen healing pool is a check.

    - Health chargers and HEV charge panels: sent the moment you press use on
      one. An empty one counts, so this is about finding them rather than
      needing them.
    - Xen healing pools: the glowing pools on Xen that heal you while you stand
      in them, in Half-Life's Xen missions, Opposing Force and Blue Shift's
      Focal Point. Sent the moment you step into one.

    Turn it off and the seed drops to the mission, map and weapon checks, which
    makes for a much shorter run with far less filler.
    """

    display_name = "Chargesanity"


class IncludeHalfLife(DefaultOnToggle):
    """Include the Half-Life campaign in the seed.

    18 missions, ending at Nihilanth. Turn every campaign off and this one comes
    back on regardless, because a seed has to contain something.
    """

    display_name = "Include Half-Life"


class IncludeOpposingForce(Toggle):
    """Include the Opposing Force campaign in the seed.

    10 missions, ending at Worlds Collide, and nine weapons Half-Life does not
    have: the SAW, the sniper rifle, the displacer, the spore launcher, the
    barnacle grapple and the rest. They join one shared pool, so enabling this
    puts Opposing Force weapons in Half-Life's missions and the other way round.
    """

    display_name = "Include Opposing Force"


class IncludeBlueShift(Toggle):
    """Include the Blue Shift campaign in the seed.

    6 missions, ending at Power Struggle. It brings no weapons of its own: in
    Sven Co-op it uses Half-Life's, down to the crowbar: so it is the campaign
    that most wants another one enabled alongside it for variety.
    """

    display_name = "Include Blue Shift"


class IncludeTheyHunger(Toggle):
    """Include the They Hunger campaign in the seed.

    3 missions across 19 maps, ending at Episode 3, and nine weapons of its own
    from the tommy gun to the tesla gun.

    Under strict logic, Episode 1 is enterable with a melee weapon and everything
    after it expects a gun: Half-Life's and Opposing Force's weapons work here too. 
    Loose logic drops that as it drops every weapon gate.
    """

    display_name = "Include They Hunger"


class IncludeAomClassic(Toggle):
    """Include the original Afraid of Monsters campaign in the seed.

    **Not part of Sven Co-op.** Everyone playing has to install the Afraid of
    Monsters map pack first; see the setup guide.

    7 missions across 21 maps, ending at Heaven, and five weapons of its own. It
    has no terminals in the hub: use `!warp aom 1` and so on.
    """

    display_name = "Include Afraid of Monsters"


class IncludeAomDirectorsCut(Toggle):
    """Include Afraid of Monsters: Director's Cut in the seed.

    **Not part of Sven Co-op.** It comes in the same map pack as the original,
    which everyone playing has to install first; see the setup guide.

    7 or 8 missions across 22 to 27 maps, depending on the ending, and twelve
    weapons of its own. It has no terminals in the hub: use `!warp dc1 1` for
    ending 1, `!warp dc2 1` for ending 2 and `!warp dc3 1` for ending 3.
    """

    display_name = "Include AoM: Director's Cut"


class AomDirectorsCutEnding(Choice):
    """Which Director's Cut ending the seed plays.

    Each ending is its own copy of the campaign with a different middle. Ignored
    unless the Director's Cut is in the seed.

    - Ending 1: 7 missions, 22 maps, with the car ride.
    - Ending 2: 8 missions, 25 maps.
    - Ending 3: 8 missions, 27 maps, the longest.

    Ending 4 is a hidden door late in the other three and is not part of the
    randomizer.
    """

    display_name = "AoM Director's Cut Ending"
    option_ending_1 = 1
    option_ending_2 = 2
    option_ending_3 = 3
    default = 3


class ExcludeIntroMissions(DefaultOnToggle):
    """Leave every campaign's scene-setting mission out of the seed.

    One per campaign that has one, dropped together:

    - **Black Mesa Inbound** (Half-Life): the tram ride in.
    - **Incoming** (Opposing Force): the osprey ride in.
    - **Living Quarters Outbound** (Blue Shift): the tram ride the other way.
    - **Prologue** (both Afraid of Monsters campaigns): training and the dream.

    Note that these missions don't have terminals in the hub and can only be
    reached via the '!warp' command.
    """

    display_name = "Exclude Intro Missions"


class IncludeBlackMesaInbound(Toggle):
    """Deprecated: use `exclude_intro_missions`.

    Kept so a YAML written before the other campaigns existed still generates the
    seed it always did. Setting it to false still drops Black Mesa Inbound, and
    only Black Mesa Inbound; `exclude_intro_missions` is the one that covers
    Opposing Force's and Blue Shift's as well.

    Hidden rather than removed: it no longer appears in the options creator or in
    a generated template, so nobody picks it up by accident, but an existing YAML
    that sets it still works instead of failing to generate.
    """

    display_name = "Include Black Mesa Inbound (deprecated)"
    visibility = Visibility.none


class RandomStartingWeapon(DefaultOnToggle):
    """Start with a random melee weapon instead of the crowbar.

    Picked from the campaigns in your seed, so an Opposing Force run can open
    with its pipe wrench or combat knife and They Hunger with its spanner. With
    only Half-Life or Blue Shift enabled there is nothing but the crowbar to pick,
    and the setting changes nothing.

    Whichever melee weapon it lands on replaces the crowbar rather than joining
    it, and the crowbar becomes an ordinary item in the pool: the crowbars lying
    in the levels are refused until it is sent to you.

    You always keep the medkit.
    """

    display_name = "Random Starting Weapon"


class AllowRestrictedStartingWeapon(Toggle):
    """Let `random_starting_weapon` also roll a campaign's own melee weapon.

    Today that means They Hunger's spanner and Afraid of Monsters' knives, hammer
    and axe, each only when its campaign is in the seed. Their maps register them
    rather than the game shipping them, so they do not exist anywhere else. If you
    start with one you are empty-handed in every other campaign until a real
    weapon arrives.

    Anything past the point you would have picked up your first melee weapon is 
    technically out of logic until you are given something, so this is off unless 
    you want the rough edge.
    """

    display_name = "Allow Restricted Starting Weapon"


class ShuffleHevSuit(Toggle):
    """Shuffle each campaign's armour into the item pool.

    Exactly these three items, each only in a seed that includes a campaign it
    belongs to:

    - HEV Suit: Half-Life and They Hunger.
    - PCV: Opposing Force.
    - Security Armor: Blue Shift (its vests and helmets are refused until it
      arrives).

    What the item controls is armour on that campaign's maps: until it arrives,
    armour there is held at zero from every source. The suit itself, and with it
    the HUD, you always have.

    The Xen missions expect that you have the HEV Suit.

    When off, you have all three from the start.
    """

    display_name = "Shuffle Armor (HEV Suit, PCV, Security Armor)"


class ShuffleLongJump(Toggle):
    """Shuffle the Long Jump Module into the item pool. That one item only.

    Either way, Half-Life's Xen missions expect that you have it.

    When on, you cannot long jump until the item arrives.

    When off, the module stays where the campaign hands it over, at the end of
    Lambda Core: picking it up there sends it to you like any other item, so you
    keep it into Xen however you get there.
    """

    display_name = "Shuffle Long Jump Module"


class ShuffleFlashlight(Toggle):
    """Shuffle the Flashlight into the item pool. That one item only: Sven Co-op
    has no night vision, so Opposing Force uses the same Flashlight.

    Until the Flashlight arrives, the flashlight key does nothing for anyone in
    the lobby, on every campaign's maps. The hub is always lit.

    When off, you have it from the start, as always.
    """

    display_name = "Shuffle Flashlight"


class MeleeThrow(Toggle):
    """Add Melee Throw to the item pool.

    Once it arrives, secondary fire throws the crowbar (and its local faces: the
    combat knife, the umbrella). It hits four times as hard as a swing and lands
    on the floor; walk over it to pick it back up, or it returns to you by itself
    after ten seconds.

    When off, there is no throw at all.
    """

    display_name = "Add Melee Throw"


class ProgressiveAirAcceleration(Toggle):
    """Add Progressive Air Acceleration items to the item pool.

    Air acceleration (`sv_airaccelerate`) is how much you can steer and gain
    speed in mid-air by strafing. It starts at Air Acceleration Minimum and each
    item raises it a step, the last one reaching Air Acceleration Maximum. Steps
    start at 2 and grow by about a tenth each, so the count follows from the two
    bounds: 15 items for the defaults, 23 for the full 0 to 150.

    It is a server setting, so the whole lobby shares it. When off, air
    acceleration is left at whatever the server has (10 by default).
    """

    display_name = "Progressive Air Acceleration"


class AirAccelerationMinimum(Range):
    """Air acceleration before any Progressive Air Acceleration item arrives.
    Ignored unless Progressive Air Acceleration is on. The default is 10; 0 is no
    air control at all."""

    display_name = "Air Acceleration Minimum"
    range_start = 0
    range_end = AIR_ACCELERATE_CAP
    default = 10


class AirAccelerationMaximum(Range):
    """Air acceleration once every Progressive Air Acceleration item has
    arrived. Ignored unless Progressive Air Acceleration is on. Gains past 150
    are negligible, so that is the ceiling."""

    display_name = "Air Acceleration Maximum"
    range_start = 0
    range_end = AIR_ACCELERATE_CAP
    default = 100


class IncludeMicrowave(Toggle):
    """The break room microwave in Anomalous Materials is a check.

    One press only starts it beeping: keep pressing its button until the
    casserole inside explodes.
    """

    display_name = "Include Microwave"


class LobbyDeathLink(Choice):
    """Whether one player's death takes the rest of the lobby with it.

    Sven Co-op is co-operative and the slot is the whole lobby, so a DeathLink
    normally means everybody: one player dies, the lobby gibs, and one DeathLink
    goes out to the multiworld. This setting separates those two halves.

      on           the lobby gibs wherever you are. The default, and what
                   DeathLink has always done here.
      non_arcade   the lobby gibs in the campaigns, but never on Suspension:
                   a bridge run is long, deaths there are the medal's business,
                   and one player's mistake need not end it for seven others.
      off          nobody else dies for your death. The DeathLink still goes
                   out, so other worlds are unaffected.

    Only your own deaths are governed by this. A DeathLink *arriving* from
    another world still takes the lobby, whatever this says: being killed by it
    is what receiving one means, and there is nothing else it could do to a slot
    that is eight people.

    `death_link: false` overrides this to off. There is no lobby wipe without a
    DeathLink to be the point of it.
    """

    display_name = "Lobby DeathLink"
    option_on = 0
    option_non_arcade = 1
    option_off = 2
    default = 0


class DeathLinkAmnesty(Range):
    """How many deaths the lobby is forgiven before one is sent to the multiworld.

    Only outgoing DeathLinks are affected. Inside Sven Co-op the rule never
    changes: any death still gibs the whole lobby, and the death message says how
    much amnesty is left. Once the allowance runs out the next death goes out to
    the multiworld and the allowance starts again.

    0 sends every death. The default forgives four.
    """

    display_name = "DeathLink Amnesty"
    range_start = 0
    range_end = 20
    default = 4


class TrapPercentage(Range):
    """Percentage of your filler items replaced by traps.

    Seven exist, all of them the whole lobby's problem, and each picked by its
    weight below:

    - Scientist Trap: four scientists, one of each variant, appear around every
      player.
    - Headcrab Trap: four headcrabs each, same idea, considerably less friendly.
    - Butterfingers Trap: everyone drops the weapon they are holding. The suit
      reissues it after half a minute if you cannot find it again (see
      Butterfingers Reissue).
    - Bot Swarm Trap: six crowbar-wielding bots appear around the lobby, run
      about crouch-jumping over things, and swing at whatever they bump into:
      players included.
    - Bunny Hop Trap: everyone jumps every time they land, for fifteen seconds.
    - Sticky Key Trap: everyone is pushed along one movement direction (forward,
      back, or a strafe) for fifteen seconds. You are told which.
    - Reload Trap: the weapon in everyone's hands reloads from empty. The clip
      goes back into the reserve first, so no ammo is lost.
    """

    display_name = "Trap Percentage"
    range_start = 0
    range_end = 100
    default = 15


class ButterfingersReissue(DefaultOnToggle):
    """Whether the suit hands back a weapon the Butterfingers Trap knocked away.

    When on, it comes back after half a minute if you have not picked it up.

    When off, you have to go and get it. The suit only steps in once you have no
    weapons left at all. Moving to another map still returns it.
    """

    display_name = "Butterfingers Reissue"


class ScientistTrapWeight(Range):
    """How often the Scientist Trap is picked when a filler slot becomes a trap,
    relative to the other trap weights. 0 leaves it out.
    """

    display_name = "Scientist Trap Weight"
    range_start = 0
    range_end = 100
    default = 25


class HeadcrabTrapWeight(Range):
    """How often the Headcrab Trap is picked when a filler slot becomes a trap,
    relative to the other trap weights. 0 leaves it out.
    """

    display_name = "Headcrab Trap Weight"
    range_start = 0
    range_end = 100
    default = 25


class ButterfingersTrapWeight(Range):
    """How often the Butterfingers Trap is picked when a filler slot becomes a trap,
    relative to the other trap weights. 0 leaves it out.
    """

    display_name = "Butterfingers Trap Weight"
    range_start = 0
    range_end = 100
    default = 25


class BotSwarmTrapWeight(Range):
    """How often the Bot Swarm Trap is picked when a filler slot becomes a trap,
    relative to the other trap weights. 0 leaves it out.
    """

    display_name = "Bot Swarm Trap Weight"
    range_start = 0
    range_end = 100
    default = 25


class BunnyHopTrapWeight(Range):
    """How often the Bunny Hop Trap is picked when a filler slot becomes a trap,
    relative to the other trap weights. 0 leaves it out.
    """

    display_name = "Bunny Hop Trap Weight"
    range_start = 0
    range_end = 100
    default = 25


class StickyKeyTrapWeight(Range):
    """How often the Sticky Key Trap is picked when a filler slot becomes a trap,
    relative to the other trap weights. 0 leaves it out.
    """

    display_name = "Sticky Key Trap Weight"
    range_start = 0
    range_end = 100
    default = 25


class ReloadTrapWeight(Range):
    """How often the Reload Trap is picked when a filler slot becomes a trap,
    relative to the other trap weights. 0 leaves it out.
    """

    display_name = "Reload Trap Weight"
    range_start = 0
    range_end = 100
    default = 25


# --- Suspension -----------------------------------------------------------
#
# The arcade map. Off by default, and every one of these does nothing at all
# while `suspension` is false.


class IncludeSuspension(Toggle):
    """Include Suspension, the arcade map, in the seed.

    Not a campaign: one map, shipped with Sven Co-op, where a class-based squad
    fights along a suspension bridge in eight sections at a difficulty the lobby
    votes for. It has no hub console, so you reach it with `!warp suspension`.

    It adds its own items: seven of the eight classes, plus Progressive
    Suspension Difficulty. I has its own goal: a run cleared with every one of
    the eight classes at your capped difficulty. Everything else in the seed is
    unaffected.

    The Juggernaut is not an item. The map keeps it behind a run cleared with
    each of the other seven, which is where it stays.
    """

    display_name = "Include Suspension"


class SuspensionClassanity(DefaultOnToggle):
    """Every section is a separate check for every class that clears it.

    Off, each section is one check per difficulty: 8 per tier, whoever plays
    whatever. On, it is one check per section per class per difficulty, and any
    player in the lobby holding that class when the section falls sends it.

    On, with an Insane cap, that is 256 checks. Suspension then dwarfs the four
    campaigns put together, and is meant for a full lobby, as it'd be a lot of
    work with minimal players.
    """

    display_name = "Suspension Classanity"


class SuspensionMaxDifficulty(Choice):
    """Hardest Suspension tier in logic.

    Difficulty is the team's shared ticket pool, voted for in the lobby. Fewer
    tickets is harder (each is a single life); when they run out the round becomes 
    survival and the next wipe loses it:

      easy     50 tickets
      medium   25 tickets
      hard     10 tickets
      insane    1 ticket

    **Above Medium is not recommended unless you know what you are asking for.**
    This is the cap the goal is measured at: winning the seed means a run cleared
    with each of the eight classes *at this tier*. Hard is ten tickets for the
    whole team and Insane is one, on a map that expects a full lobby, so a Hard
    or Insane cap could mean dozens of attempts per class.
    """

    display_name = "Suspension Max Difficulty"
    option_easy = 0
    option_medium = 1
    option_hard = 2
    option_insane = 3
    default = 2


class SuspensionRequiredAward(Choice):
    """Hardest medal that is a check, on every tier.

    The medal is scored on the team's *total* deaths for a won run:

      platinum   0 deaths
      gold       up to 5
      silver     up to 10
      bronze     up to 20
      stone      up to 30
      noob       more than 30

    Medals roll down: earning one sends every easier one on that tier too, so
    nobody has to throw a run to collect the bad ones. This setting decides how
    far up the ladder goes: pick platinum and a flawless run is a check.

    It is also what `suspension_goal_requires_award` measures the goal against,
    so **above Silver is not recommended unless you know what you are asking
    for**: gold is five team deaths across a whole run and platinum is none at
    all, on every one of the eight class clears the goal needs. Leave that option
    off and this is only about which medals send checks.
    """

    display_name = "Suspension Required Award"
    option_noob = 0
    option_stone = 1
    option_bronze = 2
    option_silver = 3
    option_gold = 4
    option_platinum = 5
    default = 2


class SuspensionGoalClasses(OptionSet):
    """Which classes a run has to be cleared with to win Suspension.

    All eight by default, at your capped difficulty, which is the whole of the
    goal. Naming fewer shortens it: `[assault, medic]` is won by clearing the
    bridge once as each of those two and never touching the other six.

    The Juggernaut is the expensive one. The map only opens it after a run has
    been cleared with each of the other seven, so leaving it in means those
    seven clears are needed whether or not they are named here, and taking it
    out is what makes a short list actually short.

    Both spellings are accepted, the lobby's sign and the map's own entity name:
    Assault is `soldier`, Grenadier is `gl_soldier`, Pointman is `shotty`,
    Support is `saw`. An empty list means all eight.
    """

    display_name = "Suspension Goal Classes"
    valid_keys = frozenset({
        "assault", "grenadier", "pointman", "support",
        "sniper", "medic", "engineer", "juggernaut",
        # The map's names for the four that disagree with their signs.
        "soldier", "gl_soldier", "shotty", "saw",
    })
    default = frozenset({
        "assault", "grenadier", "pointman", "support",
        "sniper", "medic", "engineer", "juggernaut",
    })


class SuspensionGoalRequiresAward(Toggle):
    """The goal needs the medal as well as the clears.

    Off, Suspension is won by clearing a run with each of the eight classes at
    your capped difficulty, however many times the team died doing it.

    On, those clears must also have earned `suspension_required_award` at that
    tier, so with the award at gold, every class has to be cleared in a run
    costing the team five deaths or fewer. That is a much harder seed than the
    same options with this off, and it is an option to leave alone if you are
    not sure.
    """

    display_name = "Suspension Goal Requires Award"


class SuspensionMaxAwardsArePriority(Toggle):
    """Make the hardest medal a priority location on every tier.

    With `suspension_required_award` at gold and a hard cap, that is the gold
    medal on easy, medium and hard: three locations the generator is told to put
    progression behind. Lesser medals are never priority.
    """

    display_name = "Suspension Max Awards Are Priority"


class SuspensionDifficultyRolldown(DefaultOnToggle):
    """Clearing a section also sends that section's easier tiers.

    Off, a section check belongs to the tier you actually played, and the eight
    sections have to be cleared once per tier. On, clearing section 3 on Hard
    also sends section 3 on Medium and Easy for the same class.

    Medals always roll down regardless of this setting. This is only about
    sections and clears.
    """

    display_name = "Suspension Difficulty Rolldown"


class SuspensionStartingClass(Choice):
    """The Suspension class you start the seed holding.

    Six of the other seven are items. The Juggernaut is neither: it is not in
    the pool at all, and the map opens it once a run has been cleared with each
    of the other seven.
    """

    display_name = "Suspension Starting Class"
    option_random_class = 0
    option_assault = 1
    option_grenadier = 2
    option_pointman = 3
    option_support = 4
    option_sniper = 5
    option_medic = 6
    option_engineer = 7
    # What the map's own entities call them, which is what this option used to
    # take. The sign in the lobby and the entity behind it disagree - the booth
    # that hands out a shotgun is `shotty` and reads Pointman - so both spell
    # the same choice.
    alias_soldier = 1
    alias_gl_soldier = 2
    alias_shotty = 3
    alias_saw = 4
    default = 0


@dataclass
class HalfLifeSvenOptions(PerGameCommonOptions):
    include_half_life: IncludeHalfLife
    include_opposing_force: IncludeOpposingForce
    include_blue_shift: IncludeBlueShift
    include_they_hunger: IncludeTheyHunger
    missions_required: MissionsRequired
    opposing_force_missions_required: OpposingForceMissionsRequired
    blue_shift_missions_required: BlueShiftMissionsRequired
    they_hunger_missions_required: TheyHungerMissionsRequired
    include_aom_classic: IncludeAomClassic
    aom_classic_missions_required: AomClassicMissionsRequired
    include_aom_directors_cut: IncludeAomDirectorsCut
    aom_directors_cut_ending: AomDirectorsCutEnding
    aom_directors_cut_missions_required: AomDirectorsCutMissionsRequired
    logic_difficulty: LogicDifficulty
    exclude_intro_missions: ExcludeIntroMissions
    include_black_mesa_inbound: IncludeBlackMesaInbound
    chargesanity: Chargesanity
    include_microwave: IncludeMicrowave
    random_starting_weapon: RandomStartingWeapon
    allow_restricted_starting_weapon: AllowRestrictedStartingWeapon
    shuffle_hev_suit: ShuffleHevSuit
    shuffle_longjump: ShuffleLongJump
    shuffle_flashlight: ShuffleFlashlight
    melee_throw: MeleeThrow
    progressive_air_acceleration: ProgressiveAirAcceleration
    air_acceleration_minimum: AirAccelerationMinimum
    air_acceleration_maximum: AirAccelerationMaximum
    trap_percentage: TrapPercentage
    butterfingers_reissue: ButterfingersReissue
    scientist_trap_weight: ScientistTrapWeight
    headcrab_trap_weight: HeadcrabTrapWeight
    butterfingers_trap_weight: ButterfingersTrapWeight
    bot_swarm_trap_weight: BotSwarmTrapWeight
    bunny_hop_trap_weight: BunnyHopTrapWeight
    sticky_key_trap_weight: StickyKeyTrapWeight
    reload_trap_weight: ReloadTrapWeight
    suspension: IncludeSuspension
    suspension_classanity: SuspensionClassanity
    suspension_max_difficulty: SuspensionMaxDifficulty
    suspension_required_award: SuspensionRequiredAward
    suspension_goal_classes: SuspensionGoalClasses
    suspension_goal_requires_award: SuspensionGoalRequiresAward
    suspension_max_awards_are_priority: SuspensionMaxAwardsArePriority
    suspension_difficulty_rolldown: SuspensionDifficultyRolldown
    suspension_starting_class: SuspensionStartingClass
    start_inventory_from_pool: StartInventoryPool
    death_link: DeathLink
    lobby_death_link: LobbyDeathLink
    death_link_amnesty: DeathLinkAmnesty
