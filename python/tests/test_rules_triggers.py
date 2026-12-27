"""What triggered abilities wait for, and what is known afterwards, from Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

from collections.abc import Sequence

import pytest
from test_keywords_given import card, meaning, new
from test_library import OPPONENT, Table

from mtg_cards import Parser, Refused
from mtg_sim import types as T

PARSER = Parser(["Bear", "Elf", "Goblin", "Human", "Island", "Swamp", "Wolf", "Zombie", "Wall"])
YOURS = "[Type(Creature), ControlledBy(You)]"


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        ("When you cast this spell", "when: Casts(who: You, what: [This]), zone: Stack"),
        (
            "Whenever you tap this creature for mana",
            "when: TappedForMana(what: [This, ControlledBy(You)])",
        ),
        (
            "Whenever a creature card is put into an opponent's graveyard from anywhere",
            "when: Moves(what: [Type(Creature), OwnedBy(Opponents), Not(Token)], to: Graveyard)",
        ),
        (
            "Whenever one or more creatures you control attack a player",
            "when: AttacksWith(who: You, whom: [Player])",
        ),
        (
            "Whenever you cast another spell with flash",
            "when: Casts(who: You, what: [Has(Flash), Other])",
        ),
        (
            "Whenever a creature you control or a creature spell you control becomes the target of "
            "a spell",
            "when: Targeted(what: [OneOf([AllOf([In(Battlefield), Type(Creature), "
            "ControlledBy(You)]), AllOf([In(Stack), Spell, Type(Creature), ControlledBy(You)])])], "
            "by: [Spell])",
        ),
        (
            "Whenever an opponent loses life for the first time during each of their turns",
            "when: LosesLife(who: Opponents), provided: AllOf([Compare(HowOften(when: "
            "LosesLife(who: TriggeringPlayer), during: Earlier), Eq, N(0)), "
            "TurnOf(TriggeringPlayer)]), together: true",
        ),
        (
            "Whenever you cast your second spell each turn",
            "when: Casts(who: You), provided: Compare(HowOften(when: Casts(who: You)), Eq, N(2))",
        ),
        # Several sources deal their damage at the same time, and that is one time. [CR 603.2c]
        ("Whenever this creature is dealt damage", "to: [This]), together: true"),
        ("Whenever you're dealt combat damage", "combat_only: true), together: true"),
        ("When you control no Swamps", "when: State("),
        (
            "Whenever an opponent is dealt 3 or more damage by a single source",
            "when: Damage(source: [], to: [Opponent]), "
            "provided: Compare(TriggeringAmount, Ge, N(3)), body",
        ),
        # Cards, so not tokens. [CR 108.2b]
        (
            "Whenever one or more cards are put into exile",
            "when: Moves(what: [Not(Token)], to: Exile), together: true",
        ),
    ],
)
def test_events(event: str, expected: str) -> None:
    text = f"{event}, draw a card."
    assert expected in PARSER.card(card(text))
    meaning(text)  # The engine can read it.


@pytest.mark.parametrize(
    "text",
    [
        # Once for each player who does it, and the engine would take them together.
        "Whenever a player mills one or more creature cards, draw a card.",
        # Two sources would make it two times.
        "Whenever an opponent loses life for the first time each turn, draw a card.",
        # Several creatures or one of them?
        "Whenever one or more creatures you control deal 3 or more damage to a player, draw a card.",
        # Once for all that a spell damages.
        "Whenever an instant or sorcery spell you control deals damage, draw a card.",
        # Not a word that anything means.
        "Whenever another creature you control or a Wall sneezes, draw a card.",
        "When this creature has blocked this turn, sacrifice it.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text))


# ---- In play ----


def fight(t: Table, attackers: Sequence[str], blocks: Sequence[tuple[str, str]]) -> None:
    """A combat in which the opponent blocks like this."""
    done = False
    while not (done and t.game.observe(0).step == "PostcombatMain"):
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            t.game.submit(T.Attack({t.the(n).id: OPPONENT for n in attackers}))
            done = True
        elif d.reason == "Blockers":
            t.game.submit(T.Block({t.the(b).id: (t.the(a).id,) for b, a in blocks}))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)


def test_damage_by_two_at_once_is_dealt_once() -> None:
    """[CR 603.2c]"""
    name = new(
        "Test Raptor",
        "Whenever this creature is dealt damage, draw a card.",
        "Creature — Bear",
        toughness="9",
    )
    t = Table([name], theirs=["Runeclaw Bear", "Goblin Piker"])
    fight(t, [name], [("Runeclaw Bear", name), ("Goblin Piker", name)])
    assert t.drawn() == 1
    t = Table([name])
    t.attack(name)
    assert t.drawn() == 0


def test_you_are_dealt_that_much_together() -> None:
    name = new("Test Vial", "Whenever you're dealt damage, you gain that much life.", "Enchantment")
    t = Table([name], ["Lightning Bolt"])
    t.cast("Lightning Bolt", T.Player(0))
    assert t.life() == (20, 20)


def test_leaving_without_dying() -> None:
    name = new(
        "Test Mage",
        "Whenever a creature you control leaves the battlefield without dying, draw a card.",
        "Enchantment",
    )
    t = Table([name, "Runeclaw Bear"], ["Unsummon", "Doom Blade"])
    t.cast("Unsummon", "Runeclaw Bear")
    assert t.drawn() == 1
    t = Table([name, "Runeclaw Bear"], ["Unsummon", "Doom Blade"])
    t.cast("Doom Blade", "Runeclaw Bear")
    assert t.drawn() == 0


def test_a_token_dies_too() -> None:
    """It is in the graveyard for a moment. [CR 111.7]"""
    new("Test Maker", "Create a 1/1 green Elf Warrior creature token.", "Sorcery")
    t = Table(["Test Mage"], ["Test Maker", "Lightning Bolt"])
    t.cast("Test Maker")
    t.cast("Lightning Bolt", "Elf Warrior Token")
    assert t.names() == ["Test Mage"] and t.drawn() == 0


def test_the_first_time_each_turn() -> None:
    name = new(
        "Test Cat",
        "Whenever you gain life for the first time during each of your turns, draw a card.",
    )
    new("Test Balm", "You gain 2 life.", "Instant")
    t = Table([name], ["Test Balm", "Test Balm"])
    t.cast("Test Balm")
    assert t.drawn() == 1
    t.cast("Test Balm")
    assert t.drawn() == 1 and t.life() == (24, 20)


def test_a_state() -> None:
    name = new("Test Hermit", "When you control a Goblin, sacrifice this creature.")
    t = Table([name], ["Goblin Piker", "Runeclaw Bear"])
    t.cast("Runeclaw Bear")
    assert name in t.names()
    t.cast("Goblin Piker")
    assert name not in t.names() and "Goblin Piker" in t.names()


def test_as_it_is_cast() -> None:
    """It happens before the spell resolves, and also if it is cast in vain."""
    name = new("Test Titan", "When you cast this spell, draw two cards.", "Creature — Bear")
    t = Table(hand=[name])
    t.cast(name)
    assert t.drawn() == 2 and t.names() == [name]
    # Entering isn't being cast.
    t = Table([name], ["Unsummon"])
    assert t.drawn() == 0


def test_two_events_of_one_ability() -> None:
    name = new(
        "Test Staff",
        "Whenever you cast a black spell or a Swamp you control enters, you gain 1 life.",
        "Artifact",
    )
    t = Table([name], ["Swamp", "Doom Blade", "Lightning Bolt"], ["Runeclaw Bear"])
    t.land("Swamp")
    assert t.life() == (21, 20)
    t.cast("Doom Blade", "Runeclaw Bear")
    assert t.life() == (22, 20)
    t.cast("Lightning Bolt", OPPONENT)
    assert t.life() == (22, 17)


def test_an_attack_by_two_or_more() -> None:
    name = new(
        "Test Horn",
        "Whenever two or more creatures you control attack a player, that player loses 1 life.",
        "Enchantment",
    )
    t = Table([name, "Runeclaw Bear", "Goblin Piker"])
    t.attack("Runeclaw Bear", "Goblin Piker")
    assert t.life() == (20, 15)
    t = Table([name, "Runeclaw Bear", "Goblin Piker"])
    t.attack("Runeclaw Bear")
    assert t.life() == (20, 18)


def test_a_spell_that_is_another_ones_kind() -> None:
    name = new("Test Mimic", "Whenever you cast a spell that's both red and white, draw a card.")
    t = Table([name], ["Lightning Helix", "Lightning Bolt"])
    t.cast("Lightning Bolt", OPPONENT)
    assert t.drawn() == 0
    t.cast("Lightning Helix", OPPONENT)
    assert t.drawn() == 1


def test_damage_of_so_much() -> None:
    name = new(
        "Test Champion",
        "Whenever a source you control deals 3 or more damage to a player, draw a card.",
        "Enchantment",
    )
    t = Table([name, "Runeclaw Bear", "Goblin Piker"], ["Lightning Bolt"])
    t.attack("Runeclaw Bear", "Goblin Piker")  # 4 together, but by two sources.
    assert t.drawn() == 0
    t.cast("Lightning Bolt", OPPONENT)
    assert t.drawn() == 1


# [CR 400.7]
def test_the_rest_goes_before_what_is_put_back() -> None:
    """On top of the library it is another object, which couldn't be told from the rest any more."""
    text = (
        "Look at the top three cards of your library. You may put one of those cards back on top "
        "of your library. Put the rest into your graveyard."
    )
    made = meaning(text, "Sorcery")
    assert made.index("to: Graveyard") < made.index("Arrange(")


def test_another_spell_than_the_one_it_was() -> None:
    with pytest.raises(Refused):
        PARSER.card(
            card("When this creature enters, if you've cast another spell this turn, draw a card.")
        )


# ---- What waits for a later time ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Counter target spell. At the beginning of your next main phase, add {C}.",
            "when: AnyOf([Step(step: PrecombatMain, whose: You), Step(step: PostcombatMain",
        ),
        (
            "Draw a card at the beginning of the next turn's upkeep.",
            "Delayed(ability: (when: Step(step: Upkeep, whose: Players), body: (effects: [Draw(",
        ),
        (
            "Target creature gets +2/+0 until end of turn. When that creature dies this turn, "
            "draw a card.",
            'Delayed(this_turn: true, next: true, ability: (when: Moves(what: [Among(Slot("',
        ),
        (
            "When you next cast a creature spell this turn, draw a card.",
            "Delayed(this_turn: true, next: true, ability: (when: Casts(who: You, "
            "what: [Type(Creature)])",
        ),
        (
            "Until end of turn, whenever a creature you control attacks, draw a card.",
            "Delayed(this_turn: true, ability: (when: Attacks(",
        ),
    ],
)
def test_for_later(text: str, expected: str) -> None:
    assert expected in meaning(text, "Instant")


@pytest.mark.parametrize(
    "text",
    [
        # Until the next turn, which a delayed ability can't be told.
        "Until your next turn, whenever a creature attacks you, draw a card.",
        # Which of the two dies?
        "Target creature you control fights target creature you don't control. "
        "When that creature dies this turn, draw a card.",
    ],
)
def test_later_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Instant"))


# [CR 603.7]
def test_back_at_the_next_end_step() -> None:
    new(
        "Test Blink",
        "Exile target creature you control. Return that card to the battlefield under its "
        "owner's control at the beginning of the next end step.",
        "Instant",
    )
    t = Table(["Runeclaw Bear"], ["Test Blink"])
    t.cast("Test Blink", "Runeclaw Bear")
    assert t.names() == [] and t.names("exile") == ["Runeclaw Bear"]
    t.to("End")
    assert t.names() == ["Runeclaw Bear"] and t.names("exile") == []


def test_one_that_returns_itself() -> None:
    """It is another object since it left, and only that one move is followed. [CR 400.7k]"""
    name = new(
        "Test Skitter",
        "Whenever another creature enters, exile this creature. Return it to the battlefield under "
        "its owner's control at the beginning of the next end step.",
    )
    t = Table([name], ["Runeclaw Bear"])
    t.cast("Runeclaw Bear")
    assert t.names() == ["Runeclaw Bear"] and t.names("exile") == [name]
    t.to("End")
    assert t.names() == ["Runeclaw Bear", name]


def test_a_card_that_returns_from_the_graveyard() -> None:
    name = new(
        "Test Impetus",
        "Enchant creature\nWhen enchanted creature dies, return this card to the battlefield at the "
        "beginning of the next end step.",
        "Enchantment — Aura",
    )
    t = Table(["Runeclaw Bear", "Goblin Piker"], [name, "Doom Blade"])
    t.cast(name, "Runeclaw Bear")
    t.cast("Doom Blade", "Runeclaw Bear")
    assert t.names() == ["Goblin Piker"]
    t.to("End")
    assert t.names() == ["Goblin Piker", name]


def test_return_with_haste() -> None:
    name = new(
        "Test Council",
        "At the beginning of your end step, you may exile this creature. If you do, return it to "
        "the battlefield under its owner's control at the beginning of your next upkeep. It gains "
        "haste.",
    )
    t = Table([name], step="PostcombatMain")
    t.to("End")
    assert t.names("exile") == [name]
    t.to("Upkeep")  # The opponent's.
    assert t.names("exile") == [name]
    t.to("PostcombatMain")
    t.to("Upkeep")  # Mine.
    assert t.names() == [name] and "Haste" in t.keywords(name)
    t = Table([name], step="PostcombatMain")
    t.to("End", yes=False)
    assert t.names() == [name] and "Haste" not in t.keywords(name)


def test_a_pact() -> None:
    new(
        "Test Pact",
        "Draw a card.\nAt the beginning of your next upkeep, pay {3}{U}{U}. If you don't, you lose "
        "the game.",
        "Instant",
        mana_cost="{0}",
    )
    for pays in (True, False):
        t = Table(hand=["Test Pact"])
        t.cast("Test Pact")
        for _ in range(400):
            d, view = t.game.decision, t.game.observe(0)
            if d is None or (view.turn == 7 and view.step == "Draw"):
                break
            if d.reason == "Priority":
                t.game.submit(T.Choose(0))
            else:
                t.answer([], pays, False)
        assert (t.game.decision is not None) == pays


def test_when_that_creature_dies_this_turn() -> None:
    new(
        "Test Verdict",
        "Target creature gets +1/+0 until end of turn. When that creature dies this turn, draw a "
        "card.",
        "Instant",
    )
    t = Table(["Runeclaw Bear", "Goblin Piker"], ["Test Verdict", "Doom Blade", "Lightning Bolt"])
    t.cast("Test Verdict", "Runeclaw Bear")
    t.cast("Lightning Bolt", "Goblin Piker")
    assert t.drawn() == 0
    t.cast("Doom Blade", "Runeclaw Bear")
    assert t.drawn() == 1
    # In a later turn it is too late.
    t = Table(["Runeclaw Bear"], ["Test Verdict", "Doom Blade"])
    t.cast("Test Verdict", "Runeclaw Bear")
    t.to("End")
    t.to("Upkeep")
    t.game.submit(T.Choose(0))  # The opponent passes.
    t.cast("Doom Blade", "Runeclaw Bear")
    assert t.drawn() == 0 and t.names() == []


def test_when_you_next_cast() -> None:
    """Only the next one."""
    new(
        "Test Doubler",
        "When you next cast an instant or sorcery spell this turn, copy that spell. You may choose "
        "new targets for the copy.",
        "Sorcery",
    )
    t = Table(hand=["Test Doubler", "Lightning Bolt", "Lightning Bolt", "Runeclaw Bear"])
    t.cast("Test Doubler")
    t.cast("Runeclaw Bear")
    t.cast("Lightning Bolt", OPPONENT, OPPONENT)
    assert t.life() == (20, 14)
    t.cast("Lightning Bolt", OPPONENT)
    assert t.life() == (20, 11)


# [CR 400.7k]
def test_all_that_returned_are_exiled_later() -> None:
    new(
        "Test Rally",
        "Return each creature card with mana value 2 or less from your graveyard to the "
        "battlefield. Exile those creatures at the beginning of your next upkeep.",
        "Instant",
    )
    t = Table(["Hill Giant"], ["Test Rally"], graveyard=["Runeclaw Bear", "Goblin Piker"])
    t.cast("Test Rally")
    assert t.names() == ["Goblin Piker", "Hill Giant", "Runeclaw Bear"]
    t.to("End")
    t.to("Upkeep")
    assert len(t.names()) == 3
    t.to("PostcombatMain")
    t.to("Upkeep")
    assert t.names() == ["Hill Giant"] and t.names("exile") == ["Goblin Piker", "Runeclaw Bear"]


# ---- Conditions ----


def test_pack_tactics() -> None:
    name = new(
        "Test Packmate",
        "Pack tactics — Whenever this creature attacks, if you attacked with creatures with total "
        "power 6 or greater this combat, draw a card.",
    )
    t = Table([name, "Runeclaw Bear", "Goblin Piker"])
    t.attack(name, "Runeclaw Bear", "Goblin Piker")
    assert t.drawn() == 1
    t = Table([name, "Runeclaw Bear", "Goblin Piker"])
    t.attack(name, "Runeclaw Bear")
    assert t.drawn() == 0


def test_only_from_the_graveyard() -> None:
    name = new(
        "Test Glory",
        "{2}{W}: Creatures you control gain flying until end of turn. Activate only if this card is "
        "in your graveyard.",
    )
    t = Table([name, "Runeclaw Bear"])
    assert t.options(T.Activate, name) == []
    t = Table(["Runeclaw Bear"], graveyard=[name])
    t.activate(name)
    assert "Flying" in t.keywords("Runeclaw Bear")


def test_eminence() -> None:
    text = (
        "Eminence — Whenever you cast another Bear spell, if ~ is in the command zone or on the "
        "battlefield, draw a card."
    ).replace("~", "Test Markov")
    name = new("Test Markov", text)
    made = PARSER.card(card(text, name=name))
    assert made.count("Triggered(") == 2 and made.count("zone: Command") == 1
    t = Table([name], ["Runeclaw Bear", "Goblin Piker"])
    t.cast("Goblin Piker")
    assert t.drawn() == 0
    t.cast("Runeclaw Bear")
    assert t.drawn() == 1
    # Neither there nor there.
    t = Table(hand=["Runeclaw Bear"], graveyard=[name])
    t.cast("Runeclaw Bear")
    assert t.drawn() == 0


def test_if_you_control_another() -> None:
    """It isn't another one itself."""
    name = new(
        "Test Raider", "When this creature enters, if you control another Bear, draw a card."
    )  # fmt: skip
    t = Table(hand=[name, name])
    t.cast(name)
    assert t.drawn() == 0
    t.cast(name)
    assert t.drawn() == 1


# [CR 400.7, 400.7k]
def test_what_was_moved_is_what_is_there() -> None:
    new(
        "Test Hunt",
        "Search your library for a creature card, put it onto the battlefield tapped, then shuffle. "
        "Untap that creature. It gains haste until end of turn.",
        "Sorcery",
    )
    t = Table(hand=["Test Hunt"], library={"Runeclaw Bear": 30})
    t.cast("Test Hunt", "Runeclaw Bear")
    assert "Haste" in t.keywords("Runeclaw Bear") and not t.the("Runeclaw Bear").tapped


def test_the_rest_is_still_told_apart() -> None:
    text = (
        "Look at the top three cards of your library. You may put a creature card from among them "
        "onto the battlefield. Put the rest on the bottom of your library in a random order."
    )
    assert "there" not in meaning(text, "Sorcery")


def test_a_card_exiled_from_a_library_may_be_played() -> None:
    new(
        "Test Theft",
        "Search target opponent's library for a card and exile it face down. Then that player "
        "shuffles. You may play that card for as long as it remains exiled.",
        "Sorcery",
    )
    t = Table(hand=["Test Theft"])
    t.cast("Test Theft", OPPONENT)
    [stolen] = t.cards("exile", 1)
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    assert any(getattr(o, "card", None) == stolen.id for o in d.kind.options)
