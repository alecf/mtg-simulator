"""Triggered abilities put together from who does what, and names of abilities before a dash."""

import pytest

from mtg_cards.parse import Parser, Refused, is_name

SUBTYPES = {"Goblin", "Clue", "Aura", "Wizard"}


def read(line: str, name: str = "Test Card") -> str:
    card = {
        "name": name, "mana_cost": "{1}", "type_line": "Artifact Creature — Goblin",
        "power": "1", "toughness": "1", "oracle_text": line, "layout": "normal",
    }  # fmt: skip
    text = Parser(SUBTYPES).card(card)
    return text[text.index("abilities: [") + 12 : text.rindex("])")]


@pytest.mark.parametrize(
    ("event", "when"),
    [
        ("one or more tokens you control enter",
         "Moves(what: [Token, ControlledBy(You)], to: Battlefield), together: true"),
        ("you commit a crime", "Does(act: CommitCrime, who: You)"),
        ("you face a dilemma", "Does(act: FaceDilemma, who: You)"),
        ("you scry or surveil", "AnyOf([Does(act: Scry, who: You), Does(act: Surveil, who: You)])"),
        ("you draw your second card each turn",
         "Draws(who: You), provided: Compare(HowOften(when: Draws(who: You)), Eq, N(2))"),
        ("an opponent casts their second spell each turn",
         "Casts(who: Opponents), provided: "
         "Compare(HowOften(when: Casts(who: TriggeringPlayer)), Eq, N(2))"),
        ("you gain life for the first time each turn",
         "GainsLife(who: You), provided: "
         "Compare(HowOften(when: GainsLife(who: You), during: Earlier), Eq, N(0)), per_turn: 1"),
        ("you cast an Aura spell from your graveyard",
         'Casts(who: You, what: [Subtype("Aura"), CastFrom(Graveyard)])'),
        ("you cast a spell that targets a creature you control",
         "Casts(who: You, what: "
         "[Targets([In(Battlefield), Type(Creature), ControlledBy(You)])])"),
        ("you sacrifice another Clue", 'Sacrifices(who: You, what: [Subtype("Clue"), Other])'),
        ("this creature attacks while saddled", "Attacks(what: [This, Designated(Saddled)])"),
        ("this creature and at least two other creatures attack",
         "AttacksWith(who: You, least: 3), provided: Is(This, [Attacking])"),
        ("a creature you control becomes the target of a spell an opponent controls",
         "Targeted(what: [In(Battlefield), Type(Creature), ControlledBy(You)], "
         "by: [Spell, ControlledBy(Opponents)])"),
        ("this creature blocks or becomes blocked by a white creature",
         "AnyOf([Blocks(what: [This], whom: [Type(Creature), Color(White)], each: true), "
         "BecomesBlocked(what: [This], by: [Type(Creature), Color(White)], each: true)])"),
    ],
)  # fmt: skip
def test_events(event: str, when: str) -> None:
    line = f"Whenever {event}, draw a card."
    assert read(line) == f"Triggered(when: {when}, body: (effects: [Draw(who: You)]))"


@pytest.mark.parametrize(
    ("line", "effect"),
    [
        # The creature, not the spell.
        ("Whenever you cast a spell that targets this creature, put a +1/+1 counter on it.",
         'PutCounters(kind: "+1/+1", on: This)'),
        ("Whenever this creature becomes blocked by a creature, destroy that creature.",
         "Destroy(TriggeringOther)"),
        ("Whenever this creature deals damage, you gain that much life.",
         "GainLife(who: You, amount: TriggeringAmount)"),
        ("Whenever a player taps a land for mana, this creature deals 1 damage to that player.",
         "Damage(to: TriggeringPlayer, amount: N(1))"),
    ],
)  # fmt: skip
def test_what_took_part(line: str, effect: str) -> None:
    assert read(line).endswith(f"body: (effects: [{effect}]))")


@pytest.mark.parametrize(
    "line",
    [
        # Which of them?
        "Whenever one or more Goblins you control attack, put a +1/+1 counter on it.",
        "Whenever a creature you control becomes blocked by a creature, destroy that creature.",
        "Whenever you draw a card, you gain that much life.",
        # Once for all of them, or once for each?
        "Whenever a creature you control attacks for the first time, draw a card.",
    ],
)
def test_refused(line: str) -> None:
    with pytest.raises(Refused):
        read(line)


def test_names_of_abilities() -> None:
    names = [
        "I. AM. TALKING!", "Master Tactician", "Throw ...", "10,000 Needles", "Nitro-9",
        "Landfall", "Council's dilemma",
    ]  # fmt: skip
    for name in names:
        assert is_name(name), name
    meant = [
        "I", "I, II", "IV", "Boast", "Exhaust", "Forecast", "Companion", "Max speed", "Solved",
        "To solve", "Prototype {1}{U}{U}", "+ {2}", "1 or 2", "20", "∞", "Power-up",
        "Each opponent faces a villainous choice",
    ]  # fmt: skip
    for word in meant:
        assert not is_name(word), word
    line = "Whenever this creature attacks, draw a card."
    assert read(f"I. AM. TALKING! — {line}") == read(line)


def test_suspending_from_a_hand() -> None:
    text = read(
        "Whenever this creature attacks, you may exile a card from your hand with a number of time "
        "counters on it equal to its mana value. If it doesn't have suspend, it gains suspend."
    )
    assert 'PutCounters(kind: "time", count: ManaValue(Slot("it")), on: Slot("it"))' in text
    assert "SuspendOnly" in text


@pytest.mark.parametrize(
    ("condition", "means"),
    [
        ("you have one or fewer cards in hand", "Compare(HandSize(You), Le, N(1))"),
        ("an opponent has eight or more cards in their graveyard",
         "Exists([Opponent, HasCards(Graveyard, Ge, N(8))])"),
        ("an opponent has three or more poison counters",
         'Exists([Opponent, CounterCount("poison", Ge, N(3))])'),
        ("an opponent controls more lands than you",
         "Exists([Opponent, Controls([Type(Land)], Gt, "
         "Count(All([Type(Land), ControlledBy(You)])))])"),
        ("you have more life than an opponent", "Exists([Opponent, Life(Lt, Life(You))])"),
        ("there are four or more permanent cards in your graveyard",
         "Compare(Count(All([Not(OneOf([Type(Instant), Type(Sorcery)])), "
         "In(Graveyard), OwnedBy(You)])), Ge, N(4))"),
        ("creatures you control have total power 8 or greater",
         "Compare(Power(All([Type(Creature), ControlledBy(You)])), Ge, N(8))"),
        ("you're the monarch", "Exists([Player, Among(You), Holds(Monarch)])"),
        ("it isn't a token", "Not(Is(This, [Token]))"),
        ("this creature has two or more charge counters on it",
         'Compare(Counters("charge", This), Ge, N(2))'),
        ("this creature is equipped",
         'Exists([Subtype("Equipment"), AttachedTo([Among(This)])])'),
        ("you've committed a crime this turn", "HasDone(You, [CommitCrime])"),
        ("a creature card left your graveyard this turn",
         "Happened(when: Moves(what: [Type(Creature), OwnedBy(You)], from: Graveyard))"),
        ("you haven't cast a spell from your hand this turn",
         "Not(Happened(when: Casts(who: You, what: [CastFrom(Hand)])))"),
        ("you control a Goblin and it's your turn",
         'AllOf([Exists([Subtype("Goblin"), ControlledBy(You)]), TurnOf(You)])'),
        # One that is both is enough.
        ("you control a Goblin and a Wizard",
         'AllOf([Exists([Subtype("Goblin"), ControlledBy(You)]), '
         'Exists([Subtype("Wizard"), ControlledBy(You)])])'),
        ("you control three or more creatures with different powers",
         "Compare(Different(Power, All([Type(Creature), ControlledBy(You)])), Ge, N(3))"),
    ],
)  # fmt: skip
def test_conditions(condition: str, means: str) -> None:
    line = f"When this creature enters, if {condition}, draw a card."
    assert f"only_if: {means}, body: " in read(line)


@pytest.mark.parametrize(
    "condition",
    [
        # What has moved isn't anything now.
        "it was a creature",
    ],
)
def test_refused_conditions(condition: str) -> None:
    with pytest.raises(Refused):
        read(f"When this creature enters, if {condition}, draw a card.")


def test_working_in_a_graveyard() -> None:
    text = read(
        "As long as this card is in your graveyard and you control a Goblin, creatures you control "
        "have flying."
    )
    assert "zone: Graveyard, does: [Gain([Keyword(Flying)])]" in text


def test_replacing_draws() -> None:
    text = read(
        "As long as you have one or fewer cards in hand, if you would draw one or more cards, you "
        "draw that many cards plus one instead."
    )
    assert text == (
        "Replace(would: DrawCards(who: You, at_least: 1), "
        "only_if: Compare(HandSize(You), Le, N(1)), "
        "does: [Do([Draw(who: You, count: Sum([TriggeringAmount, N(1)]))])])"
    )
