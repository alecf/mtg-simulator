"""Static abilities, what defines a card's characteristics, and how things enter.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import meaning, new
from test_library import OPPONENT, Table

from mtg_cards import Refused
from mtg_sim import types as T

STAR = {"power": "*", "toughness": "*"}


def wording(text: str, types: str = "Creature — Bear", **more: str) -> str:
    """What a card of this text means, or why it is refused."""
    from test_keywords_given import PARSER, card

    return PARSER.card(card(text, types, **more))


# ---- Power and toughness that an ability defines ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "This creature's power and toughness are each equal to the number of creatures you "
            "control.",
            "Count(All([Type(Creature), ControlledBy(You)]))",
        ),
        (
            "This creature's power and toughness are each equal to twice the number of Bears on "
            "the battlefield.",
            'Times(2, Count(All([Subtype("Bear")])))',
        ),
        (
            "This creature's power and toughness are each equal to your life total.",
            "Life(You)",
        ),
    ],
)
def test_what_defines_power_and_toughness(text: str, expected: str) -> None:
    assert expected in wording(text, **STAR)


def test_a_star_that_nothing_defines() -> None:
    with pytest.raises(Refused):
        wording("Flying", **STAR)


# [CR 208.2a]
def test_power_that_changes_with_the_board() -> None:
    text = (
        "This creature's power and toughness are each equal to the number of creatures you control."
    )
    crowd = new("Test Crowd", text, **STAR)
    bear, bolt = "Grizzly Bears", "Lightning Bolt"
    t = Table([crowd, bear], hand=[bear, bolt], theirs=[bear])
    assert t.size(crowd) == (2, 2)
    t.cast(bear)
    assert t.size(crowd) == (3, 3)


# [CR 208.2a, 107.1]
def test_toughness_that_is_one_more() -> None:
    text = (
        "This creature's power is equal to the number of card types among cards in all graveyards "
        "and its toughness is equal to that number plus 1."
    )
    lurker = new("Test Lurker", text, power="*", toughness="1+*")
    t = Table([lurker], graveyard=["Lightning Bolt", "Shock", "Forest"])
    assert t.size(lurker) == (2, 3)


# ---- How things enter ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "This creature enters tapped unless you control an Island.",
            'Not(Exists([Subtype("Island"), ControlledBy(You)]))',
        ),
        (
            "This creature enters with X +1/+1 counters on it, where X is the greatest power "
            "among other creatures you control.",
            "Highest(Power, All([Type(Creature), Other, ControlledBy(You)]))",
        ),
        (
            "Each other creature you control enters with an additional +1/+1 counter on it.",
            "Replace(would: Enter(what: [Type(Creature), Other, ControlledBy(You)])",
        ),
        (
            "You may have this creature enter as a copy of any creature on the battlefield, "
            "except it's 7/7.",
            "Base(power: N(7), toughness: N(7))",
        ),
    ],
)
def test_ways_to_enter(text: str, expected: str) -> None:
    assert expected in meaning(text)


@pytest.mark.parametrize(
    "text",
    [
        "This creature enters with a +1/+1 counter on it for each time it was admired.",
        "This creature enters tapped if you were late.",
        "As this creature enters, choose a favorite color.",
        "You may have this creature enter as a copy of any creature on the battlefield, except "
        "it's shy.",
        "Creatures your opponents control enter tapped and confused.",
        "As this creature enters, you may reveal a Bear card from your hand. If you do, it enters "
        "tapped.",
    ],
)
def test_ways_to_enter_that_are_not_known(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


# [CR 614.12]
def test_what_only_others_enter_with() -> None:
    chief = new(
        "Test Chief", "Each other Bear you control enters with an additional +1/+1 counter on it."
    )
    t = Table(hand=[chief, "Grizzly Bears", "Llanowar Elves"])
    t.cast(chief)
    t.cast("Grizzly Bears")
    t.cast("Llanowar Elves")
    assert t.size(chief) == (2, 2)
    assert t.size("Grizzly Bears") == (3, 3)
    assert t.size("Llanowar Elves") == (1, 1)


# [CR 614.12]
def test_tapped_only_for_the_opponents() -> None:
    warden = new("Test Warden", "Creatures your opponents control enter tapped.")
    t = Table([warden], hand=["Grizzly Bears"])
    t.cast("Grizzly Bears")
    assert not t.the("Grizzly Bears").tapped
    t = Table(hand=["Grizzly Bears"], theirs=[warden])
    t.cast("Grizzly Bears")
    assert t.the("Grizzly Bears").tapped


SNARL = (
    "As this land enters, you may reveal an Island or Swamp card from your hand. If you don't, "
    "this land enters tapped.\n{T}: Add {U}."
)


@pytest.mark.parametrize(
    ("other", "yes", "tapped"),
    [("Island", True, False), ("Island", False, True), ("Forest", True, True)],
)
def test_a_card_to_reveal(other: str, yes: bool, tapped: bool) -> None:
    snarl = new("Test Snarl", SNARL, "Land", mana_cost="")
    t = Table(hand=[snarl, other])
    t.land(snarl, yes=yes)
    assert t.the(snarl).tapped == tapped


# [CR 614.1c]
def test_counters_if_something_is_so() -> None:
    hungry = new(
        "Test Hungry",
        "This creature enters with two +1/+1 counters on it if a creature died this turn.",
    )
    t = Table(hand=[hungry], theirs=["Llanowar Elves"])
    t.cast(hungry)
    assert t.size(hungry) == (2, 2)
    t = Table(hand=[hungry, "Shock"], theirs=["Llanowar Elves"])
    t.cast("Shock", t.the("Llanowar Elves").id)
    t.cast(hungry)
    assert t.size(hungry) == (4, 4)


# [CR 707.9b, 707.9d]
def test_a_copy_except_for_something() -> None:
    big = new(
        "Test Big Copy",
        "You may have this creature enter as a copy of a creature you control, except it's 7/7 "
        "and it has flying.",
    )
    t = Table(["Llanowar Elves"], hand=[big], theirs=["Grizzly Bears"])
    t.cast(big, t.the("Llanowar Elves").id)
    elves = [c for c in t.cards() if c.name == "Llanowar Elves"]
    assert sorted((c.power, c.toughness) for c in elves) == [(1, 1), (7, 7)]


# ---- What is chosen as something enters ----


def choosing(t: Table, name: str, word: str) -> None:
    """Cast the card and choose this word (or the number of a word that it names) as it enters."""
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    for _ in range(50):
        d = t.game.decision
        assert d
        if d.reason == "Priority":
            if not t.game.observe(0).stack:
                return
            t.game.submit(T.Choose(0))
            continue
        options = list(getattr(d.kind, "options", ()))
        named = [i for i, o in enumerate(options) if word in str(o)]
        if named and d.reason not in ("ManaAbilities", "SpendMana"):
            t.game.submit(T.Choose(named[0]))
        else:
            t.answer([], True, False)


# [CR 607.2d]
def test_an_anchor_word() -> None:
    siege = new(
        "Test Siege",
        "As this enchantment enters, choose Khans or Dragons.\n"
        "• Khans — Creatures you control get +1/+1.\n"
        "• Dragons — Creatures you control have flying.",
        "Enchantment",
    )
    t = Table(["Grizzly Bears"], hand=[siege])
    choosing(t, siege, "index=0")
    assert t.size("Grizzly Bears") == (3, 3)
    assert "Flying" not in t.keywords("Grizzly Bears")
    t = Table(["Grizzly Bears"], hand=[siege])
    choosing(t, siege, "index=1")
    assert t.size("Grizzly Bears") == (2, 2)
    assert "Flying" in t.keywords("Grizzly Bears")


# [CR 607.2d]
def test_creatures_of_the_chosen_type() -> None:
    banner = new(
        "Test Banner",
        "As this artifact enters, choose a creature type.\n"
        "Creatures you control of the chosen type get +1/+1.",
        "Artifact",
    )
    t = Table(["Grizzly Bears", "Llanowar Elves"], hand=[banner])
    choosing(t, banner, "Bear")
    assert t.size("Grizzly Bears") == (3, 3)
    assert t.size("Llanowar Elves") == (1, 1)


# [CR 607.2d]
def test_the_chosen_player() -> None:
    spy = new(
        "Test Spy",
        "As this creature enters, choose an opponent.\nThis creature's power and toughness are "
        "each equal to the number of cards in the chosen player's hand.",
        **STAR,
    )
    t = Table(hand=[spy, "Shock"], their_hand=["Forest"] * 3)
    t.cast(spy)
    assert t.size(spy) == (3, 3)
    t.cast("Shock", OPPONENT)
    assert t.size(spy) == (3, 3)


# ---- Spells: what they cost, who can't cast them, and from where ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Blue spells and red spells you cast cost {1} less to cast.",
            "CostChange(of: Spells(cast_by: You, what: [OneOf([Color(Blue), Color(Red)])]), "
            'by: Less(mana: "{1}"))',
        ),
        (
            "Spells your opponents cast that target this creature cost {2} more to cast.",
            "CostChange(of: Spells(cast_by: Opponents, what: [Targets([This])]), "
            'by: More([Mana("{2}")]))',
        ),
        (
            "The second spell you cast each turn costs {1} less to cast.",
            "only_if: Compare(HowOften(when: Casts(who: You)), Eq, N(1))",
        ),
        (
            "Your opponents can't cast spells from anywhere other than their hands.",
            "Cant(what: Use(Spells(cast_by: Opponents, "
            "from: [Library, Graveyard, Exile, Command, Outside])))",
        ),
        (
            "Activated abilities of artifacts your opponents control can't be activated unless "
            "they're mana abilities.",
            "Cant(what: Use(Abilities(of: [Type(Artifact), ControlledBy(Opponents)], "
            "mana: false)))",
        ),
        (
            "During your turn, your opponents can't cast spells or activate abilities of artifacts.",
            "Cant(what: Use(Spells(cast_by: Opponents)), only_if: TurnOf(You)), "
            "Cant(what: Use(Abilities(activated_by: Opponents, of: [Type(Artifact)])), "
            "only_if: TurnOf(You))",
        ),
        # Both of them only as long as that is so.
        (
            "As long as you control an Island, you have hexproof and Bears you control get +1/+1.",
            'PlayersHave(have: [Keyword(Hexproof)], only_if: Exists([Subtype("Island"), '
            'ControlledBy(You)])), Static(what: [Subtype("Bear"), ControlledBy(You)], does: '
            '[Boost(power: N(1), toughness: N(1))], only_if: Exists([Subtype("Island"), '
            "ControlledBy(You)]))",
        ),
        (
            "You may look at the top card of your library any time.",
            "Shows(what: Top(), to: You)",
        ),
        (
            "As long as you control an Island, you may play lands from the top of your library.",
            "does: [Gain([MayPlayFrom(from: Library, what: [Type(Land)])])]",
        ),
    ],
)
def test_statics_about_spells(text: str, expected: str) -> None:
    assert expected in meaning(text)


@pytest.mark.parametrize(
    "text",
    [
        # Is the first half about Islands, too?
        "You have hexproof and Bears you control get +1/+1 as long as you control an Island.",
        "Spells with the chosen name can't be cast.",
        "Spells you cast that amuse a creature cost {1} less to cast.",
        "Spells you cast cost {X} less to cast.",
        "Spells you cast cost {1} less to cast. This effect can't be fun.",
        "Your opponents can't cast spells they like.",
        "Creature spells you control have cascade.",
        "The fourth spell you cast each turn costs {1} less to cast.",
    ],
)
def test_statics_about_spells_that_are_not_clear(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


def paid(t: Table) -> int:
    """How many lands have been tapped, each for one mana."""
    return sum(
        c.tapped for c in t.cards() if c.name in ("Plains", "Island", "Swamp", "Mountain", "Forest")
    )


# [CR 601.2f]
def test_the_first_creature_spell_each_turn() -> None:
    den = new(
        "Test Den",
        "The first creature spell you cast each turn costs {1} less to cast.",
        "Artifact",
    )
    t = Table([den], hand=["Grizzly Bears", "Grizzly Bears", "Divination"])
    t.cast("Divination")
    assert paid(t) == 3
    t.cast("Grizzly Bears")
    assert paid(t) == 4
    t.cast("Grizzly Bears")
    assert paid(t) == 6


# [CR 601.3]
def test_one_noncreature_spell_each_turn() -> None:
    hush = new(
        "Test Hush", "Each player can't cast more than one noncreature spell each turn.", "Artifact"
    )
    t = Table([hush], hand=["Shock", "Shock", "Grizzly Bears", "Grizzly Bears"])
    assert t.options(T.Cast, "Shock")
    t.cast("Shock", OPPONENT)
    assert not t.options(T.Cast, "Shock")
    t.cast("Grizzly Bears")
    assert t.options(T.Cast, "Grizzly Bears")


# [CR 701.6a]
def test_creature_spells_that_stay() -> None:
    herald = new("Test Herald", "Creature spells you control can't be countered.")
    for theirs, stays in ((["Grizzly Bears"], False), ([herald], True)):
        t = Table(theirs, hand=["Grizzly Bears", "Counterspell"])
        t.game.submit(T.Choose(t.options(T.Cast, "Grizzly Bears")[0]))
        while t.game.decision and t.game.decision.reason != "Priority":
            t.answer([], True, False)
        [bears] = t.game.observe(0).stack
        t.cast("Counterspell", bears.id)
        assert ("Grizzly Bears" in t.names("graveyard")) == (not stays)


# [CR 702.15b]
def test_spells_with_lifelink() -> None:
    fire = new("Test Fire", "Instant and sorcery spells you control have lifelink.")
    t = Table([fire], hand=["Shock"])
    t.cast("Shock", OPPONENT)
    assert t.life() == (22, 18)
    t = Table(theirs=[fire], hand=["Shock"])
    t.cast("Shock", OPPONENT)
    assert t.life() == (20, 18)


# [CR 604.6]
def test_a_creature_cast_from_the_graveyard() -> None:
    sprinter = new(
        "Test Sprinter",
        "You may cast this card from your graveyard if a creature died this turn. If you do, it "
        "enters with a +1/+1 counter on it.",
    )
    t = Table(hand=["Shock", sprinter], theirs=["Llanowar Elves"], graveyard=[sprinter])
    t.cast(sprinter)
    assert t.size(sprinter) == (2, 2)
    assert not t.options(T.Cast, sprinter)
    t.cast("Shock", t.the("Llanowar Elves").id)
    t.cast(sprinter)
    assert sorted((c.power, c.toughness) for c in t.cards() if c.name == sprinter) == [
        (2, 2),
        (3, 3),
    ]


# [CR 601.3]
def test_lands_from_the_graveyard() -> None:
    crucible = new("Test Crucible", "You may play lands from your graveyard.", "Artifact")
    t = Table([crucible], graveyard=["Forest", "Shock"])
    assert t.options(T.PlayLand, "Forest")
    assert not t.options(T.Cast, "Shock")
    t = Table(graveyard=["Forest"])
    assert not t.options(T.PlayLand, "Forest")


# ---- What is so only as long as something else is ----


# [CR 205.1a]
def test_a_god_without_enough_devotion() -> None:
    god = new(
        "Test God",
        "Indestructible\nAs long as your devotion to red is less than three, this creature isn't a "
        "creature.",
        "Enchantment Creature — Bear",
        mana_cost="{2}{R}",
    )
    t = Table([god], hand=["Goblin Piker", "Grizzly Bears", "Goblin Piker"])
    for card, creature in (("Goblin Piker", False), ("Grizzly Bears", False)):
        t.cast(card)
        assert ("Creature" in t.the(god).types) == creature
    t.cast("Goblin Piker")
    assert "Creature" in t.the(god).types
    assert "Enchantment" in t.the(god).types


AURA = "Enchantment — Aura"
ENCHANT = "Enchant creature\n"


@pytest.mark.parametrize(
    ("text", "bears", "elves"),
    [
        (
            "Enchanted creature gets +2/+2 as long as it's an Elf. Otherwise, it gets -1/-1.",
            (1, 1),
            (3, 3),
        ),
        ("Enchanted creature gets +1/+1. If it's an Elf, it gets +0/+3 instead.", (3, 3), (1, 4)),
        # Bears and Elves are there, and the other one of them is one other creature.
        ("Enchanted creature gets +2/+2 for each other creature you control.", (4, 4), (3, 3)),
        # And this is the only enchantment.
        ("Enchanted creature gets +2/+2 for each other enchantment you control.", (2, 2), (1, 1)),
        ("Enchanted creature gets +1/+1 for each Aura attached to it.", (3, 3), (2, 2)),
        (
            "Enchanted creature gets +0/+1 as long as its controller controls another creature.",
            (2, 3),
            (1, 2),
        ),
        (
            "Enchanted creature gets +0/+1 as long as its controller controls no other creatures.",
            (2, 2),
            (1, 1),
        ),
        ("Enchanted creatures you control get +1/+0.", (3, 2), (2, 1)),
    ],
)
def test_what_an_aura_does(text: str, bears: tuple[int, int], elves: tuple[int, int]) -> None:
    aura = new(f"Test Aura {hash(text)}", ENCHANT + text, AURA)
    for name, size in (("Grizzly Bears", bears), ("Llanowar Elves", elves)):
        t = Table(["Grizzly Bears", "Llanowar Elves"], hand=[aura])
        t.cast(aura, name)
        assert t.size(name) == size


# [CR 201.5a]
def test_the_equipment_in_the_ability_that_it_gives() -> None:
    torch = new(
        "Test Torch",
        'Equipped creature has "{T}, Sacrifice Test Torch: Test Torch deals 2 damage to any target."'
        "\nEquip {1}",
        "Artifact — Equipment",
    )
    t = Table([torch, "Grizzly Bears"])
    assert not t.options(T.Activate, "Grizzly Bears")
    t.activate(torch, "Grizzly Bears")
    t.activate("Grizzly Bears", OPPONENT)
    assert t.life() == (20, 18)
    assert (t.names(), t.names("graveyard")) == (["Grizzly Bears"], [torch])


# ---- The abilities of others, and those of cards in the hand ----


def test_the_abilities_of_cards_in_graveyards() -> None:
    ooze = new(
        "Test Ooze",
        "As long as this creature is on the battlefield, it has all activated abilities of all "
        "creature cards in all graveyards.",
    )
    t = Table([ooze], hand=["Shock"], theirs=["Prodigal Pyromancer"])
    assert not t.options(T.Activate, ooze)
    t.cast("Shock", t.the("Prodigal Pyromancer").id)
    t.activate(ooze, OPPONENT)
    assert t.life() == (20, 19)


# [CR 702.29a]
def test_cards_in_hand_that_have_cycling() -> None:
    mystic = new("Test Mystic", "Each creature card in your hand has cycling {1}{U}.")
    t = Table([mystic], hand=["Grizzly Bears", "Shock"], their_hand=["Grizzly Bears"])
    assert not t.options(T.Activate, "Shock")
    t.activate("Grizzly Bears")
    assert (t.names("graveyard"), t.drawn()) == (["Grizzly Bears"], 1)


# [CR 305.1, 601.3]
def test_colorless_spells_are_not_lands() -> None:
    forge = new("Test Forge", "You may cast colorless spells from your graveyard.", "Artifact")
    t = Table([forge], graveyard=["Forest", "Mind Stone", "Shock"])
    assert t.options(T.Cast, "Mind Stone")
    assert not t.options(T.Cast, "Shock")
    assert not [i for i in t.options(T.PlayLand, "Forest")]


# ---- What can't be a target, and what can't block ----


# [CR 115.4, 702.11b]
@pytest.mark.parametrize(
    ("text", "possible"),
    [
        ("black spells or abilities from black sources.", False),
        ("white or black spells.", False),
        ("spells your opponents control.", False),
        ("red spells or abilities from red sources.", True),
        ("Aura spells.", True),
    ],
)
def test_what_cannot_be_the_target(text: str, possible: bool) -> None:
    warded = new(f"Test Warded {text}", f"This creature can't be the target of {text}")
    t = Table(hand=["Doom Blade"], theirs=[warded, "Grizzly Bears"])
    t.game.submit(T.Choose(t.options(T.Cast, "Doom Blade")[0]))
    assert t.game.decision and isinstance(t.game.decision.kind, T.SelectObjects)
    assert (t.the(warded).id in t.game.decision.kind.candidates) == possible


def test_what_is_only_about_abilities_is_refused() -> None:
    """A card in a hand would be taken for the source of an ability."""
    with pytest.raises(Refused):
        new("Test Shanna", "This creature can't be the target of abilities your opponents control.")


def blockers(t: Table, attacker: str) -> set[int]:
    while t.game.decision and t.game.decision.reason != "Blockers":
        d = t.game.decision
        attack = T.Attack({t.the(attacker).id: OPPONENT})
        t.game.submit(attack if d.reason == "Attackers" else T.Choose(0))
        if t.game.observe(0).step == "PostcombatMain":
            return set()
    assert t.game.decision and isinstance(t.game.decision.kind, T.DeclareBlockers)
    return {b for b, _ in t.game.decision.kind.pairs}


# [CR 509.1b]
@pytest.mark.parametrize(
    ("text", "who"),
    [
        ("Creatures with power less than this creature's power can't block it.", ["Grizzly Bears"]),
        (
            "This creature can't be blocked except by artifact creatures and/or white creatures.",
            ["Ornithopter"],
        ),
        (
            "This creature can't be blocked by creatures with greater power.",
            ["Ornithopter", "Llanowar Elves", "Grizzly Bears"],
        ),  # fmt: skip
        ("Creatures your opponents control can't block.", []),
    ],
)
def test_what_cannot_block_it(text: str, who: list[str]) -> None:
    attacker = new(f"Test Attacker {text}", text)
    t = Table([attacker], theirs=["Ornithopter", "Llanowar Elves", "Grizzly Bears", "Hill Giant"])
    can = blockers(t, attacker)
    everyone = {"Ornithopter", "Llanowar Elves", "Grizzly Bears", "Hill Giant"}
    if text.startswith("Creatures with power"):
        who = [*who, "Hill Giant"]
    assert {n for n in everyone if t.the(n).id in can} == set(who)


# ---- Players ----


# [CR 119.7]
def test_life_that_cannot_change() -> None:
    emperor = new("Test Emperor", "Your life total can't change.")
    t = Table([emperor], hand=["Shock", "Shock"])
    t.cast("Shock", T.Player(0))
    assert t.life() == (20, 20)
    t.cast("Shock", OPPONENT)
    assert t.life() == (20, 18)


# [CR 614.12]
def test_counters_for_opponents_who_lost_life() -> None:
    gev = new(
        "Test Gev",
        "Other creatures you control enter with an additional +1/+1 counter on them for each "
        "opponent who lost life this turn.",
    )
    t = Table([gev], hand=["Grizzly Bears", "Shock", "Llanowar Elves"])
    t.cast("Grizzly Bears")
    assert t.size("Grizzly Bears") == (2, 2)
    t.cast("Shock", OPPONENT)
    t.cast("Llanowar Elves")
    assert t.size("Llanowar Elves") == (2, 2)


# ---- What happens instead, and how often ----


# [CR 603.2d]
def test_abilities_that_trigger_again() -> None:
    again = new(
        "Test Again",
        "If a creature entering causes a triggered ability of a permanent you control to trigger, "
        "that ability triggers an additional time.",
        "Artifact",
    )
    warden = "Soul Warden"
    t = Table([again, warden], hand=["Grizzly Bears"])
    t.cast("Grizzly Bears")
    assert t.life() == (22, 20)
    t = Table([warden], hand=["Grizzly Bears"], theirs=[again])
    t.cast("Grizzly Bears")
    assert t.life() == (21, 20)


# [CR 305.7]
def test_lands_that_are_something_else() -> None:
    moon = new("Test Moon", "Nonbasic lands are Mountains.", "Enchantment")
    t = Table([moon, "Azorius Chancery"])
    assert t.the("Azorius Chancery").subtypes == ("Mountain",)
    t = Table([moon])
    assert not [c for c in t.cards() if c.name == "Forest" and "Mountain" in c.subtypes]


@pytest.mark.parametrize(
    "text",
    [
        "Enchanted creature gets +2/+2 as long as it's happy. Otherwise, it gets -1/-1.",
        "Enchanted creature has flying. It gets +1/+1 instead as long as it's an Elf.",
        "Creatures you control have all activated abilities of all creatures except mana abilities.",
        "This creature can't be the target of spells or abilities from friends.",
        "Each creature card in your hand has cycling.",
        "Each creature card in your hand without flying has foretell {2}.",
        "This creature can't be blocked except by artifact creatures and/or happy creatures.",
        "This creature can't be blocked by enchanted creatures or enchantment creatures.",
        "Your opponents can't lose heart.",
        "Creatures can't attack you unless their controller pays {X}.",
        "No more than two creatures can attack you or somebody else each combat.",
        "If a creature entering causes a triggered ability to trigger, somebody sings.",
    ],
)
def test_statics_that_are_not_clear(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)
