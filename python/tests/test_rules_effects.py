"""Effects on permanents from Oracle text: tokens, counters, sizes, control, copies.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from test_library import OPPONENT, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_cards.parse import all_subtypes
from mtg_playtest.oracle import Texts
from mtg_sim import _native
from mtg_sim import types as T

PARSER = Parser(all_subtypes(Texts().cards.values()))
YOURS = "Type(Creature), ControlledBy(You)"


def card(text: str, types: str, **more: str) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}", "type_line": types}
    if "Creature" in types:
        c |= {"power": "2", "toughness": "2"}
    return c | {"oracle_text": text} | more


def meaning(text: str, types: str = "Sorcery", **more: str) -> str:
    ron = PARSER.card(card(text, types, **more))
    _native.read_cards(f"[{ron}]")
    return ron


def new(name: str, text: str, types: str = "Sorcery", **more: str) -> str:
    """The engine gets this card, once."""
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


# ---- Numbers and descriptions ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("your life total", "Life(You)"),
        ("half your life total, rounded down", "Half(of: Life(You))"),
        ("2 plus the number of cards in your hand", "Sum([N(2), HandSize(You)])"),
        ("the number of cards in your hand minus 4", "Sum([HandSize(You), N(-4)])"),
        ("your devotion to black and red", "Devotion(to: [Black, Red])"),
        ("the total toughness of creatures you control", f"Toughness(All([{YOURS}]))"),
        ("the greatest power among creatures you control", f"Highest(Power, All([{YOURS}]))"),
        ("the number of colors among permanents you control", "ColorsAmong(All([ControlledBy(You)]))"),
        (
            "the number of differently named lands you control",
            "DifferentNames(All([Type(Land), ControlledBy(You)]))",
        ),
        (
            "twice the number of artifacts your opponents control",
            "Times(2, Count(All([Type(Artifact), ControlledBy(Opponents)])))",
        ),
    ],
)  # fmt: skip
def test_numbers(text: str, expected: str) -> None:
    assert f"GainLife(who: You, amount: {expected})" in meaning(f"You gain life equal to {text}.")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("creature with mana value X or less", "Type(Creature), ManaValue(Le, X)"),
        ("creature with power or toughness 1 or less",
         "Type(Creature), OneOf([Power(Le, N(1)), Toughness(Le, N(1))])"),
        ("creature with power less than or equal to the number of Islands you control",
         'Type(Creature), Power(Le, Count(All([Subtype("Island"), ControlledBy(You)])))'),
        ("creature with no counters on it", "Type(Creature), Not(HasCounter(None))"),
        ("creature without a +1/+1 counter on it", 'Type(Creature), Not(HasCounter("+1/+1"))'),
        ("permanent that isn't an Elf or a Goblin",
         'Not(OneOf([Subtype("Elf"), Subtype("Goblin")]))'),
        ("noncreature, nonland permanent", "Not(Type(Creature)), Not(Type(Land))"),
        ("creature with trample or haste", "Type(Creature), OneOf([Has(Trample), Has(Haste)])"),
        ("permanent you own but don't control", "OwnedBy(You), Not(ControlledBy(You))"),
        ("Aura attached to a creature", 'Subtype("Aura"), AttachedTo([Type(Creature)])'),
    ],
)  # fmt: skip
def test_descriptions(text: str, expected: str) -> None:
    assert f"(what: [{expected}])" in meaning(
        f"Destroy target {text}.", mana_cost="{X}{B}" if "X" in text else "{B}"
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Whenever this creature deals combat damage to a player, destroy target artifact that "
            "player controls.",
            "(what: [Type(Artifact), ControlledBy(TriggeringOther)])",
        ),
        (
            "Whenever this creature attacks, tap target creature defending player controls.",
            "(what: [Type(Creature), ControlledBy(Defender)])",
        ),
        # The spell that was cast, and not the creature that it is for.
        (
            "Whenever you cast a noncreature spell, target creature gets +X/+0 until end of turn, "
            "where X is that spell's mana value.",
            "Boost(power: ManaValue(Triggering))",
        ),
        (
            "Whenever you cast a spell, this creature deals damage equal to that spell's mana value "
            "to target creature.",
            "Damage(to: Target(0), amount: ManaValue(Triggering))",
        ),
    ],
)
def test_whose_and_which(text: str, expected: str) -> None:
    assert expected in meaning(text, "Creature — Bear")


@pytest.mark.parametrize(
    "text",
    [
        # Nobody defends.
        "When this creature enters, tap target creature defending player controls.",
        "When this creature enters, destroy target creature that player controls.",
        "When this creature enters, you gain life equal to that spell's mana value.",
        # Less than nothing isn't a bonus, which the format can't say. [CR 107.1b]
        "Target creature gets -X/-X until end of turn, where X is 7 minus the number of cards in "
        "your hand.",
        "Destroy target creature. Destroy target creature. You gain life equal to that creature's "
        "power.",
    ],
)
def test_which_is_not_clear(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Creature — Bear" if text.startswith("When") else "Sorcery"))


def test_a_number_that_is_a_difference() -> None:
    wisdom = new(
        "Test Difference", "You gain life equal to the number of cards in your hand minus 3."
    )
    # Less than nothing is nothing. [CR 107.1b]
    for hand, gained in ((["Forest"] * 5, 2), (["Forest"], 0)):
        t = Table(hand=[wisdom, *hand])
        before, _ = t.life()
        t.cast(wisdom)
        assert t.life()[0] == before + gained


def test_destroys_only_what_is_described() -> None:
    small = new("Test Small", "Destroy target creature with power or toughness 1 or less.")
    wall = new("Test Wall", "Defender", "Creature — Wall", power="0", toughness="5")
    t = Table(hand=[small], theirs=[wall, "Grizzly Bears"])
    t.cast(small, wall)
    assert t.names(player=1) == ["Grizzly Bears"]
    # A creature that is neither can't be a target, so the spell can't be cast.
    t = Table(hand=[small], theirs=["Grizzly Bears"])
    assert not t.options(T.Cast, small)


# ---- Tokens ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Create twice X 1/1 green Squirrel creature tokens.",
         'Create(count: Times(2, X), token: New(colors: [Green], types: [Creature], subtypes: ["Squirrel"]'),
        ("Create a tapped Powerstone token.", "Create(token: Named(Powerstone), tapped: true)"),
        ("Create a Tarmogoyf token.", 'Create(token: OfCard("Tarmogoyf"))'),
        ("Create two 1/1 white Soldier creature tokens that are attacking.",
         "power: N(1), toughness: N(1)), combat: Attacking())"),
        ("Create a Food token for each creature you control.",
         f"Create(count: Count(All([{YOURS}])), token: Named(Food))"),
        ("Create two Food tokens for each creature you control.",
         f"Create(count: Times(2, Count(All([{YOURS}]))), token: Named(Food))"),
        ("For each creature you control, create a token that's a copy of it.",
         f"Create(token: CopyOf(of: All([{YOURS}])))"),
        ("Target opponent creates two tokens that are copies of target creature you control.",
         "Create(who: Target(0), count: N(2), token: CopyOf(of: Target(1)))"),
    ],
)  # fmt: skip
def test_tokens(text: str, expected: str) -> None:
    assert expected in meaning(text, mana_cost="{X}{G}" if "X" in text else "{G}")


def test_a_token_that_much() -> None:
    """ "That many" is the damage dealt, and none is created without any."""
    elf = new("Test Lord", "Whenever this creature deals combat damage to a player, create that many "
              "1/1 green Elf Warrior creature tokens.", "Creature — Elf", power="3", toughness="3")  # fmt: skip
    for attackers in ([elf], []):
        t = Table([elf])
        t.attack(*attackers)
        assert t.names().count("Elf Warrior Token") == 3 * len(attackers)


def test_two_tokens_with_different_abilities() -> None:
    wurms = new("Test Wurms", "Create a 3/3 colorless Phyrexian Wurm artifact creature token with "
                "deathtouch and a 3/3 colorless Phyrexian Wurm artifact creature token with lifelink.")  # fmt: skip
    t = Table(hand=[wurms])
    t.cast(wurms)
    assert t.names() == ["Phyrexian Wurm Token"] * 2


def test_a_food_or_a_treasure() -> None:
    either = new("Test Either", "Create a Food token or a Treasure token.")
    t = Table(hand=[either])
    t.cast(either)
    assert t.names() in (["Food"], ["Treasure"], ["Food Token"], ["Treasure Token"])


# ---- Copies ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # All of its creature types and colors are said, or some are added. [CR 205.1a, 205.1b]
        ("it's a 1/1 green Frog",
         '[Is([Subtypes(types: ["Frog"]), Colors(colors: [Green]), Base(power: N(1), toughness: N(1))])]'),
        ("it's a 4/4 black Zombie in addition to its other colors and types",
         '[Is([Subtypes(types: ["Zombie"], keep: true), Colors(colors: [Black], keep: true), '
         "Base(power: N(4), toughness: N(4))])]"),
        ("it isn't legendary, is an artifact in addition to its other types, and has myriad",
         "[Is([Supertypes(lose: [Legendary]), CardTypes(types: [Artifact], keep: true), "
         "Gain([Keyword(Myriad)])])]"),
        ("its name is Mishra's Warform and it has flying and this ability",
         '[Is([Name("Mishra\'s Warform"), Gain([Keyword(Flying)])]), ThisAbility]'),
        ("it's an artifact and it loses all other card types", "[Is([CardTypes(types: [Artifact])])]"),
        ("it doesn't copy that creature's color", "[KeepsColor]"),
    ],
)  # fmt: skip
def test_exceptions(text: str, expected: str) -> None:
    found = meaning(f"{{1}}: This creature becomes a copy of target creature, except {text}.",
                    "Creature — Bear")  # fmt: skip
    assert f"BecomeCopy(of: Target(0), except: {expected})" in found


def test_becoming_a_copy_for_a_turn() -> None:
    shifter = new("Test Shifter", "{1}: This creature becomes a copy of target creature until end of "
                  "turn, except it's 7/5 and it has flying.", "Creature — Shapeshifter")  # fmt: skip
    t = Table([shifter], theirs=["Grizzly Bears"])
    t.activate(shifter, "Grizzly Bears")
    [copy] = [c for c in t.cards() if c.name == "Grizzly Bears"]
    assert (copy.power, copy.toughness) == (7, 5)
    t.to("Upkeep")
    assert t.size(shifter) == (2, 2)


def test_copying_a_spell() -> None:
    twin = new("Test Twin", "{1}: Copy target instant or sorcery spell you control. You may choose new "
               "targets for the copy.", "Artifact")  # fmt: skip
    gain = new("Test Gain", "You gain 3 life.", "Instant")
    t = Table([twin], [gain])
    before, _ = t.life()
    t.game.submit(T.Choose(t.options(T.Cast, gain)[0]))
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer([], True, False)
    t.activate(twin)
    assert t.life()[0] == before + 6
    # Without a spell there is no target.
    assert not Table([twin]).options(T.Activate, twin)


@pytest.mark.parametrize(
    "text",
    [
        "Create a 1/1 Soldier.",
        # How it is rounded isn't said.
        "Create half X Food tokens.",
        "Create a number of Food tokens.",
        # Who defends?
        "Create a 1/1 white Soldier creature token that's tapped and attacking that player.",
        "Create a token that's a copy of it.",
        "Create a token that's a copy of target creature, except it's shiny.",
        "Create a token that's a copy of target creature, except it's an artifact in addition to its "
        "other types and it loses all other card types.",
        "Copy it.",
        "Copy that spell.",
        "Copy target instant spell of your choice.",
    ],
)
def test_no_such_tokens_or_copies(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Sorcery", mana_cost="{X}{R}"))


# ---- Counters ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Double the number of +1/+1 counters on target creature.",
         'DoubleCounters(on: Target(0), kind: "+1/+1")'),
        ("Double the number of each kind of counter on target permanent.",
         "DoubleCounters(on: Target(0))"),
        ("Put a +1/+1 counter, a reach counter, and a deathtouch counter on target creature.",
         'PutCounters(kind: "deathtouch", on: Target(0))'),
        ("Remove all counters from target permanent.", "RemoveCounters(from: Target(0))"),
        ("Move a +1/+1 counter from target creature onto a second target creature.",
         'MoveCounters(kind: "+1/+1", count: N(1), from: Target(0), onto: Target(1))'),
        ("You get two rad counters.", 'PutCounters(kind: "rad", count: N(2), on: You)'),
        ("Put a +1/+1 counter on each creature target player controls.",
         "All([Type(Creature), ControlledBy(Target(0))])"),
    ],
)  # fmt: skip
def test_counters(text: str, expected: str) -> None:
    assert expected in meaning(text)


def test_doubling_counters() -> None:
    grow = new("Test Grow", "Put a +1/+1 counter on target creature, then double the number of +1/+1 "
               "counters on it.")  # fmt: skip
    twice = new("Test Twice", "Double the number of +1/+1 counters on each creature you control.")
    t = Table(["Grizzly Bears", "Runeclaw Bear"], [grow, twice])
    t.cast(grow, "Grizzly Bears")
    assert t.size("Grizzly Bears") == (4, 4)
    t.cast(twice)
    assert t.size("Grizzly Bears") == (6, 6)
    # Twice none is none.
    assert t.size("Runeclaw Bear") == (2, 2)


def test_counters_of_what_died() -> None:
    heir = new("Test Heir", "When this creature dies, put its counters on target creature you control.",
               "Creature — Bear")  # fmt: skip
    two = new(
        "Test Two Counters", "Put two +1/+1 counters and a flying counter on target creature."
    )
    end = new("Test End", "Destroy target creature.")
    t = Table([heir, "Grizzly Bears"], [two, end])
    t.cast(two, heir)
    t.cast(end, heir, "Grizzly Bears")
    assert t.size("Grizzly Bears") == (4, 4)
    t = Table([heir, "Grizzly Bears"], [end])
    t.cast(end, heir, "Grizzly Bears")
    assert t.size("Grizzly Bears") == (2, 2)


def test_moving_a_counter() -> None:
    move = new("Test Move", "{1}: Move a +1/+1 counter from target creature onto a second target "
               "creature.", "Artifact")  # fmt: skip
    grow = new("Test Grow 2", "Put a +1/+1 counter on target creature.")
    t = Table([move, "Grizzly Bears", "Runeclaw Bear"], [grow])
    t.cast(grow, "Grizzly Bears")
    t.activate(move, "Grizzly Bears", "Runeclaw Bear")
    assert (t.size("Grizzly Bears"), t.size("Runeclaw Bear")) == ((2, 2), (3, 3))
    # There is none left to move. [CR 122.5]
    t.activate(move, "Grizzly Bears", "Runeclaw Bear")
    assert (t.size("Grizzly Bears"), t.size("Runeclaw Bear")) == ((2, 2), (3, 3))


def test_different_counters_here_and_there() -> None:
    three = new("Test Three Sizes", "Put a +1/+1 counter on target creature and two +1/+1 counters on "
                "another target creature.")  # fmt: skip
    t = Table(["Grizzly Bears", "Runeclaw Bear"], [three])
    t.cast(three, "Grizzly Bears", "Runeclaw Bear")
    assert (t.size("Grizzly Bears"), t.size("Runeclaw Bear")) == ((3, 3), (4, 4))


@pytest.mark.parametrize(
    "text",
    [
        "Put a counter on target creature.",
        "Double the number of counters on it.",
        "Put a +1/+1 counter on target creature for each.",
        "Move a counter from target creature.",
        "Remove a counter from target creature.",
        "Put those counters on target creature.",
        "You get a shiny counter.",
    ],
)
def test_no_such_counters(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Sorcery"))


# ---- For a time ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Double target creature's power until end of turn.", "does: [Multiply(power: 2)]"),
        ("Triple the power and toughness of target creature until end of turn.",
         "does: [Multiply(power: 3, toughness: 3)]"),
        ("Switch target creature's power and toughness until end of turn.", "does: [Switch]"),
        # How long is said for both.
        ("Until end of turn, double target creature's power and it gains first strike.",
         "Lasting(what: Target(0), does: [Gain([Keyword(FirstStrike)])])"),
        ("Target creature becomes the color of your choice until end of turn.",
         'does: [ChosenColor(slot: "kind")]'),
        ("Target land becomes the basic land type of your choice until end of turn.",
         'does: [ChosenType(slot: "kind")]'),
        ("Choose a creature type. Destroy all creatures that aren't of the chosen type.",
         'Destroy(All([Type(Creature), Not(Chosen("type"))]))'),
        ("Creatures target player controls get -1/-1 until end of turn.",
         "Lasting(what: All([Type(Creature), ControlledBy(Target(0))])"),
        ("One or two target creatures gain flying until end of turn.", "min: N(1), max: N(2)"),
    ],
)  # fmt: skip
def test_for_a_time(text: str, expected: str) -> None:
    assert expected in meaning(text)


def test_twice_as_big_and_switched() -> None:
    twice = new("Test Double", "Double target creature's power until end of turn.")
    switch = new("Test Switch", "Switch target creature's power and toughness until end of turn.")
    t = Table(["Grizzly Bears"], [twice, switch])
    t.cast(twice, "Grizzly Bears")
    assert t.size("Grizzly Bears") == (4, 2)
    t.cast(switch, "Grizzly Bears")
    assert t.size("Grizzly Bears") == (2, 4)
    t.to("Upkeep")
    assert t.size("Grizzly Bears") == (2, 2)


def test_creatures_of_a_player() -> None:
    shrink = new("Test Shrink", "Creatures target player controls get -1/-1 until end of turn.")
    t = Table(["Grizzly Bears"], [shrink], ["Runeclaw Bear"])
    t.cast(shrink, OPPONENT)
    assert (t.size("Grizzly Bears"), t.size("Runeclaw Bear")) == ((2, 2), (1, 1))


def test_the_same_ones_stay_meant() -> None:
    riot = new("Test Riot", "Gain control of all creatures with power 2 or less until end of turn. Untap "
               "those creatures. They gain haste until end of turn.")  # fmt: skip
    t = Table(hand=[riot], theirs=["Grizzly Bears", "Hill Giant"])
    t.cast(riot)
    assert (t.names(), t.names(player=1)) == (["Grizzly Bears"], ["Hill Giant"])
    assert "Haste" in t.keywords("Grizzly Bears")
    t.to("Upkeep")
    assert t.names(player=1) == ["Grizzly Bears", "Hill Giant"]


@pytest.mark.parametrize(
    "text",
    [
        "Double target creature's loyalty until end of turn.",
        "Target creature becomes the name of your choice until end of turn.",
        "Creatures of the chosen type get +1/+1 until end of turn.",
        "You and creatures you control gain hexproof.",
        # Not only the one that this is attached to.
        "Each equipped creature and Equipment you control gains deathtouch until end of turn.",
    ],
)
def test_nothing_of_the_kind(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Sorcery"))


# ---- What is done to permanents ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Exchange control of two target creatures.", "ExchangeControl(what: Target(0))"),
        ("Attach target Equipment you control to target creature you control.",
         "Attach(what: Target(0), to: Target(1))"),
        ("Each player gains control of all creatures they own.",
         'Lasting(what: All([Type(Creature), OwnedBy(Slot("owner"))]), '
         'does: [Control(Slot("owner"))], until: Forever)'),
        ("Any number of target creatures you control phase out.", "Phase(out: Target(0))"),
        ("Draw a card at the beginning of your next upkeep.",
         "Delayed(ability: (when: Step(step: Upkeep, whose: You)"),
        # It is decided then. [CR 603.7]
        ("You may draw a card at the beginning of the next end step.",
         "body: (effects: [May(then: [Draw(who: You)])])"),
    ],
)  # fmt: skip
def test_done_to_permanents(text: str, expected: str) -> None:
    assert expected in meaning(text)


def test_only_what_was_destroyed_counts() -> None:
    gust = new(
        "Test Gust", "Destroy all artifacts. You gain 1 life for each artifact destroyed this way."
    )
    relic = new("Test Relic", "Indestructible", "Artifact")
    plain = new("Test Plain", "", "Artifact")
    t = Table([relic, plain, plain], [gust], [plain])
    t.cast(gust)
    assert t.life()[0] == t.life()[1] + 3
    t = Table([relic], [gust])
    t.cast(gust)
    assert t.life()[0] == t.life()[1]


def test_sacrificing_any_number() -> None:
    some = new("Test Some", "Sacrifice any number of creatures. You gain 2 life for each creature "
               "sacrificed this way.")  # fmt: skip
    t = Table(["Grizzly Bears", "Runeclaw Bear", "Hill Giant"], [some])
    t.cast(some, "Grizzly Bears", "Hill Giant")
    assert (t.names(), t.life()[0] - t.life()[1]) == (["Runeclaw Bear"], 4)
    t = Table(["Grizzly Bears"], [some])
    t.cast(some)
    assert (t.names(), t.life()[0] - t.life()[1]) == (["Grizzly Bears"], 0)


def test_only_untapped_ones_are_tapped() -> None:
    call = new("Test Call", "Tap any number of untapped creatures you control. You gain 4 life for each "
               "creature tapped this way.")  # fmt: skip
    t = Table(["Grizzly Bears", "Hill Giant"], [call, call])
    t.cast(call, "Grizzly Bears")
    assert t.life()[0] - t.life()[1] == 4
    t.cast(call)
    assert t.life()[0] - t.life()[1] == 4


def test_exchanging_control() -> None:
    swap = new("Test Swap", "Exchange control of target creature you control and target creature an "
               "opponent controls.")  # fmt: skip
    t = Table(["Grizzly Bears"], [swap], ["Hill Giant"])
    t.cast(swap, "Grizzly Bears", "Hill Giant")
    assert (t.names(), t.names(player=1)) == (["Hill Giant"], ["Grizzly Bears"])
    t.to("Upkeep")
    assert t.names() == ["Hill Giant"]


def test_phasing_out_and_in() -> None:
    fade = new("Test Fade", "Target creature phases out.", "Instant")
    t = Table(["Grizzly Bears"], [fade])
    t.cast(fade, "Grizzly Bears")
    assert t.names() == []
    # Before its controller's next untap step it isn't back. [CR 702.26a]
    t.to("Upkeep")
    assert t.names() == []
    t.to("End")
    t.to("Upkeep")
    assert t.names() == ["Grizzly Bears"]


def test_once_later() -> None:
    bolt = new("Test Later", "Target creature gets +3/+0 until end of turn. Destroy it at the beginning of "
               "the next end step.")  # fmt: skip
    t = Table(["Grizzly Bears", "Hill Giant"], [bolt])
    t.cast(bolt, "Grizzly Bears")
    assert t.size("Grizzly Bears") == (5, 2)
    t.to("End")
    t.settle()
    assert t.names() == ["Hill Giant"]


def test_a_card_next_turn() -> None:
    slow = new("Test Slow", "Draw a card at the beginning of the next turn's upkeep.")
    t = Table(hand=[slow])
    t.cast(slow)
    assert t.drawn() == 0
    t.to("Upkeep")
    t.settle()
    assert t.drawn() == 1


def test_what_the_sacrificed_equipment_was_attached_to() -> None:
    wings = new("Test Wings", "Sacrifice this Equipment: Equipped creature can't be blocked this turn. "
                "Sacrifice it at the beginning of the next end step.\nEquip {1}",
                "Artifact — Equipment")  # fmt: skip
    t = Table([wings, "Grizzly Bears", "Hill Giant"])
    t.activate(wings, "Grizzly Bears", nth=1)
    t.activate(wings, nth=0)
    assert t.names() == ["Grizzly Bears", "Hill Giant"]
    t.to("End")
    t.settle()
    assert t.names() == ["Hill Giant"]


def test_two_choices() -> None:
    text = (
        "You may tap or untap target permanent, then you may tap or untap another target permanent."
    )
    # Whoever doesn't want the first can still have the second.
    assert meaning(text).count("), May(then: ") == 1


@pytest.mark.parametrize(
    "text",
    [
        "Exchange control of two target permanents that share a type.",
        "Attach it to all creatures.",
        "Untap up to lands.",
        "Gain control of target creature for a while.",
        "Destroy all creatures. You gain 1 life for each creature exiled this way.",
    ],
)
def test_not_done(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Sorcery"))


# ---- What stays tapped, what is attached, and one for each ----


@pytest.mark.parametrize(
    ("text", "types", "expected"),
    [
        # "It" is the creature that was dealt damage, not this one.
        ("Whenever this creature deals combat damage to a creature, tap that creature and it doesn't "
         "untap during its controller's next untap step.", "Creature — Human",
         "effects: [Tap(TriggeringOther), Rules(rules: [Cant(what: "
         "UntapInStep([Among(TriggeringOther)]))], until: AfterUntap(Controller(TriggeringOther)))]"),
        # "That land" can't be the creature.
        ("Whenever a land you control enters, tap target creature an opponent controls. If that land is "
         "an Island, draw a card.", "Creature — Human", 'If(cond: Is(Triggering, [Subtype("Island")])'),
        ("Whenever equipped creature attacks, put a +1/+1 counter on it.\nEquip {1}",
         "Artifact — Equipment", 'PutCounters(kind: "+1/+1", on: Triggering)'),
        ("Enchant creature\nWhenever enchanted creature attacks, each other attacking creature gets "
         "+1/+0 until end of turn.", "Enchantment — Aura",
         "All([Type(Creature), Not(Among(Triggering)), Attacking])"),
        ("This creature gets +1/+1 for each Aura attached to it.", "Creature — Human",
         'power: Count(All([Subtype("Aura"), AttachedTo([Among(This)])]))'),
        ("Creatures you control that are enchanted get +1/+1.", "Enchantment",
         'ControlledBy(You), Among(Host(All([Subtype("Aura")])))'),
        ("For each opponent, create a 1/1 white Soldier creature token named "
         "Bob.", "Sorcery", 'Create(count: Count(Opponents), token: New(name: "Bob"'),
        ("Create a 3/2 colorless Vehicle artifact token with crew 1.", "Sorcery",
         'types: [Artifact], subtypes: ["Vehicle"], power: N(3), toughness: N(2)'),
        ("Target creature loses all creature types until end of turn.", "Instant",
         "does: [LoseSubtypes(Creature)]"),
        ("Return up to two target creature cards from your graveyard to the battlefield. Put a +1/+1 "
         "counter on each of those creatures.", "Sorcery",
         'slot: "made"), PutCounters(kind: "+1/+1", on: Slot("made"))'),
    ],
)  # fmt: skip
def test_which_one_is_meant(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


def test_staying_tapped() -> None:
    sleep = new("Test Sleep", "Tap up to two target creatures. Those creatures don't untap during their "
                "controllers' next untap steps.")  # fmt: skip
    t = Table(["Grizzly Bears"], [sleep], ["Hill Giant"])
    t.cast(sleep, "Grizzly Bears", "Hill Giant")

    def tapped() -> tuple[bool, bool]:
        return t.the("Grizzly Bears").tapped, t.the("Hill Giant").tapped

    assert tapped() == (True, True)
    t.to("Upkeep")  # Of the opponent, whose untap step was the giant's.
    assert tapped() == (True, True)
    t.to("End")
    t.to("Upkeep")
    assert tapped() == (True, True)
    t.to("End")
    t.to("Upkeep")
    assert tapped() == (True, False)
    t.to("End")
    t.to("Upkeep")
    assert tapped() == (False, False)


def test_a_token_for_each() -> None:
    march = new(
        "Test March", "For each artifact you control, create a 1/1 white Soldier creature token."
    )
    relic = new("Test Bauble", "", "Artifact")
    t = Table([relic, relic], [march], [relic])
    t.cast(march)
    assert t.names().count("Soldier Token") == 2
    t = Table(hand=[march], theirs=[relic])
    t.cast(march)
    assert t.names() == []


def test_only_equipped_ones() -> None:
    sword = new("Test Sword", "Equipped creature gets +1/+0.\nEquip {1}", "Artifact — Equipment")
    lord = new(
        "Test Quartermaster", "Creatures you control that are equipped get +2/+2.", "Enchantment"
    )
    t = Table([sword, lord, "Grizzly Bears", "Hill Giant"])
    assert t.size("Grizzly Bears") == (2, 2)
    t.activate(sword, "Grizzly Bears")
    assert (t.size("Grizzly Bears"), t.size("Hill Giant")) == ((5, 4), (3, 3))


@pytest.mark.parametrize(
    "text",
    [
        # Which one, when there are two?
        "Tap two target creatures. It doesn't untap during its controller's next untap step.",
        "For each creature you control, create a token for it.",
        "Destroy target creature. If that land is an Island, draw a card.",
        "Target creature doesn't untap during its controller's next three untap steps.",
    ],
)
def test_which_one_is_not_clear(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Sorcery"))


# ---- Things that were brought up before, and what X is ----


@pytest.mark.parametrize(
    ("text", "types", "expected"),
    [
        ("Exile target creature card from a graveyard. Put X +1/+1 counters on target creature, where X "
         "is the power of the card you exiled.", "Sorcery", "count: Power(Target(0)), on: Target(1)"),
        ("Whenever a creature you control dies, put X +1/+1 counters on target creature you control, "
         "where X is the power of the creature that died.", "Enchantment",
         "count: Power(Triggering), on: Target(0)"),
        # Another one than what is on the battlefield already, not than the land.
        ("Whenever a land you control enters, tap another target creature.", "Creature — Human",
         "targets: [(what: [Type(Creature), Other])]"),
        # What has just died is a card in the graveyard now.
        ("Whenever a creature you control dies, return another target creature card from your graveyard "
         "to your hand.", "Enchantment", "Not(Among(Now(Triggering)))"),
        ("Whenever one or more creatures attack you, those creatures get -1/-0 until end of turn.",
         "Enchantment", "Lasting(what: Triggering, does: [Boost(power: N(-1))])"),
        ("Draw a card for each opponent who controls three or more lands.", "Sorcery",
         "Count(All([Opponent, Controls([Type(Land)], Ge, N(3))]))"),
        ("Draw a card for each time you descended this turn.", "Sorcery", "count: Descended(You)"),
        ("Draw X cards, where X is the number of tokens you created this turn.", "Sorcery",
         "HowOften(when: Moves(what: [Token, OwnedBy(You)], to: Battlefield))"),
    ],
)  # fmt: skip
def test_what_came_before(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


def test_x_is_found_out_first() -> None:
    might = new("Test Might", "Target creature gets +X/+X until end of turn, where X is its power.")
    t = Table(["Hill Giant"], [might, might])
    t.cast(might, "Hill Giant")
    assert t.size("Hill Giant") == (6, 6)
    t.cast(might, "Hill Giant")  # The size of now, not of the first time.
    assert t.size("Hill Giant") == (12, 12)


def test_creatures_that_died_this_turn() -> None:
    meat = new("Test Meat", "Create a 3/3 green Beast creature token for each creature put into your "
               "graveyard from the battlefield this turn.")  # fmt: skip
    kill = new("Test Kill", "Destroy target creature.")
    t = Table(["Grizzly Bears", "Grizzly Bears"], [meat, kill, meat, kill], ["Hill Giant"])
    t.cast(meat)
    assert "Beast Token" not in t.names()
    t.cast(kill, "Hill Giant")  # Into the graveyard of the opponent.
    t.cast(kill, "Grizzly Bears")
    t.cast(meat)
    assert t.names().count("Beast Token") == 1


def test_who_lost_life_this_turn() -> None:
    pact = new("Test Tribute", "Draw a card for each opponent who lost life this turn.")
    ping = new("Test Ping", "Test Ping deals 1 damage to target opponent.")
    pain = new("Test Pain", "You lose 1 life.")
    t = Table(hand=[pact, pain, ping, pact])
    t.cast(pain)
    t.cast(pact)
    assert t.drawn() == 0
    t.cast(ping, OPPONENT)
    t.cast(pact)
    assert t.drawn() == 1


@pytest.mark.parametrize(
    "text",
    [
        "Exile two target creatures. You gain life equal to the exiled creature's power.",
        "Destroy target creature. You gain life equal to the power of the creature exiled this way.",
        "Create an X/X green Ooze creature token, where X is its power.",
        "Draw a card for each opponent who controls it.",
        "Draw a card for each creature that left this turn.",
    ],
)
def test_nothing_that_came_before(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Sorcery"))
