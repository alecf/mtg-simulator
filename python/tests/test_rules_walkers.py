"""What planeswalkers say, from Oracle text to play.

What is expected here was written from the text and the rules, not from the definitions.
"""

import re
from typing import Any

import pytest
from test_library import OPPONENT, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native
from mtg_sim import types as T

PARSER = Parser(
    [
        "Mountain",
        *("Ajani", "Angel", "Bear", "Dragon", "God", "Human", "Jace", "Ninja", "Pest", "Soldier"),
        *("Spirit", "Wizard", "Zombie", "Gideon", "Nissa"),
    ]
)
WALKER = "Legendary Planeswalker — Jace"
SORCERY = "Sorcery"


def card(text: str, types: str = WALKER, **more: Any) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}{G}", "type_line": types}
    if "Creature" in types:
        c |= {"power": "2", "toughness": "2"}
    if "Planeswalker" in types:
        c["loyalty"] = "4"
    return c | {"oracle_text": text} | more


def meaning(text: str, types: str = WALKER, **more: Any) -> str:
    ron = PARSER.card(card(text, types, **more))
    _native.read_cards(f"[{ron}]")
    return ron


def new(name: str, text: str, types: str = WALKER, **more: Any) -> str:
    """The engine gets this card, once."""
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def turns_into(name: str, text: str, back: str, back_text: str, **more: Any) -> str:
    """A creature with a planeswalker on its back."""
    faces = [
        card(text, "Legendary Creature — Human", name=name),
        card(back_text, name=back, mana_cost="", color_indicator=["U"]) | more,
    ]
    whole = {"name": f"{name} // {back}", "layout": "transform", "card_faces": faces}
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(whole)}]")
    return name


def attack_it(t: Table, target: str, *names: str) -> None:
    """The active player attacks this permanent, and nobody blocks."""
    whom = t.the(target).id
    while (d := t.game.decision) and d.reason != "Attackers":
        t.game.submit(T.Choose(0))
    t.game.submit(T.Attack({t.the(n).id: whom for n in names}))
    t.to("PostcombatMain")


# ---- From a line to its meaning ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Test Card can be your commander.", "DeckRule(CanBeCommander)"),
        (
            '−7: You get an emblem with "Whenever you cast a spell, this emblem deals 5 damage to any '
            'target."',
            "Emblem(abilities: [Triggered(when: Casts(who: You), body: (targets: [(what: "
            "[AnyTarget])], effects: [Damage(to: Target(0), amount: N(5))]))])",
        ),
        (
            '−4: You get an emblem with "Artifact creatures you control get +1/+1" and "Artifact '
            'spells you cast cost {1} less to cast."',
            "Emblem(abilities: [Static(what: [Type(Creature), Type(Artifact), ControlledBy(You)], "
            "does: [Boost(power: N(1), toughness: N(1))]), CostChange(of: Spells(cast_by: You, "
            'what: [Type(Artifact)]), by: Less(mana: "{1}"))])',
        ),
        (
            '+2: Each opponent gets an emblem with "At the beginning of your upkeep, this emblem '
            'deals 1 damage to you."',
            "Emblem(who: Opponents, abilities: [Triggered(when: Step(step: Upkeep, whose: You), "
            "body: (effects: [Damage(to: You, amount: N(1))]))])",
        ),
        (
            "0: Until end of turn, Test Card becomes a 4/4 Human Soldier creature with "
            "indestructible that's still a planeswalker. Prevent all damage that would be dealt to "
            "him this turn.",
            "[Lasting(what: This, does: [CardTypes(types: [Creature], keep: true), Subtypes(types: "
            '["Human", "Soldier"], keep: true), Base(power: N(4), toughness: N(4)), '
            "Gain([Keyword(Indestructible)])]), Rules(rules: [Replace(would: Damage(to: [This]), "
            "does: [Prevent(None)])])]",
        ),
        # Without "still", it isn't a planeswalker then. [CR 205.1a]
        (
            "As long as Test Card has seven or more loyalty counters on him, he's a 7/7 Dragon God "
            "creature with flying and indestructible.",
            "does: [CardTypes(types: [Creature])",
        ),
        (
            "Prevent all damage that would be dealt to Test Card during your turn.",
            "Replace(would: Damage(to: [This]), only_if: TurnOf(You), does: [Prevent(None)])",
        ),
    ],
)
def test_lines(text: str, expected: str) -> None:
    assert expected in meaning(text)


def test_short_names() -> None:
    text = (
        "Whenever you gain life, put a loyalty counter on Ajani.\n"
        "−2: Create a 2/2 white Soldier creature token named Ajani's Pridemate.\n"
        "−3: Destroy target Ajani planeswalker."
    )
    ron = meaning(text, "Legendary Planeswalker — Ajani", name="Ajani Resolute")
    assert 'PutCounters(kind: "loyalty", on: This)' in ron
    assert 'name: "Ajani\'s Pridemate"' in ron
    assert 'Subtype("Ajani")' in ron
    # Only legendary cards are called by the first word of their name.
    with pytest.raises(Refused):
        meaning("When Ajani enters, draw a card.", "Creature — Human", name="Ajani Resolute")


@pytest.mark.parametrize(
    "text",
    [
        "0: Test Card becomes a Human creature with power and toughness each equal to 4.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


# ---- In play ----


def test_an_emblem_deals_damage() -> None:
    name = new(
        "Test Pyromancer",
        '−2: You get an emblem with "Whenever you cast a spell, this emblem deals 5 damage to any '
        'target."',
        loyalty="2",
    )
    t = Table([name], ["Divination"], theirs=["Centaur Courser"])
    t.activate(name)
    assert t.names() == []
    t.cast("Divination", OPPONENT)
    assert t.life() == (20, 15)


def test_an_emblem_of_the_opponent() -> None:
    name = new(
        "Test Inferno",
        '+2: Each opponent gets an emblem with "At the beginning of your upkeep, this emblem deals 1 '
        'damage to you."',
    )
    t = Table([name])
    t.activate(name)
    assert t.the(name).loyalty == 6
    t.to("Draw")  # Of the opponent.
    assert t.life() == (20, 19)
    t.to("PostcombatMain")
    t.to("Draw")
    assert t.life() == (20, 19)


def test_a_creature_that_turns_into_a_planeswalker() -> None:
    name = turns_into(
        "Test Healer",
        "{1}: Exile Test Healer, then return her to the battlefield transformed under her owner's "
        "control. If you do, create a 2/2 black Zombie creature token.",
        "Test Necromancer",
        "+2: You gain 1 life.",
        loyalty="3",
    )
    t = Table([name])
    # Twice at once: the second time there is nothing left to exile, and no Zombie.
    [i] = t.options(T.Activate, name)
    t.game.submit(T.Choose(i))
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer([], True, False)
    t.activate(name)
    assert t.names() == ["Test Necromancer", "Zombie Token"]
    assert t.the("Test Necromancer").loyalty == 3
    # It is a new object, so its abilities can be activated. [CR 400.7]
    t.activate("Test Necromancer")
    assert t.the("Test Necromancer").loyalty == 5 and t.life() == (21, 20)
    assert t.options(T.Activate, "Test Necromancer") == []


def test_a_planeswalker_that_fights() -> None:
    name = new(
        "Gideon Tested",
        "0: Until end of turn, Gideon becomes a 4/4 Human Soldier creature with indestructible "
        "that's still a planeswalker. Prevent all damage that would be dealt to him this turn.",
        "Legendary Planeswalker — Gideon",
    )
    t = Table([name], ["Lightning Bolt"])
    t.activate(name)
    assert t.size(name) == (4, 4) and t.keywords(name) == {"Indestructible"}
    t.cast("Lightning Bolt", name)
    assert t.the(name).loyalty == 4 and t.the(name).damage == 0
    t.attack(name)
    assert t.life() == (20, 16)
    t.to("Upkeep")
    assert t.the(name).types == {"Planeswalker"}


def test_a_planeswalker_that_is_a_creature_for_a_while() -> None:
    name = new(
        "Test Bane",
        "During your turn, as long as Test Bane has one or more loyalty counters on him, he's a 3/4 "
        "Ninja creature and has hexproof.\n+1: You gain 1 life.",
    )
    t = Table([name])
    assert t.size(name) == (3, 4) and t.keywords(name) == {"Hexproof"}
    t.activate(name)  # He has it whatever he is.
    assert dict(t.the(name).counters) == {"loyalty": 5}
    t.attack(name)
    assert t.life() == (21, 17)
    t.to("Upkeep")
    assert t.the(name).types == {"Planeswalker"} and t.keywords(name) == set()


def test_loyalty_x() -> None:
    name = new("Test Steward", "+2: Scry 2.", mana_cost="{X}{G}{U}", loyalty="X")
    t = Table([], [name])
    t.cast(name)
    n = t.the(name).loyalty
    lands = [c for c in t.cards() if c.tapped]
    assert n == len(lands) - 2 and n > 0


def test_enters_with_more_loyalty() -> None:
    name = new(
        "Test Shadow",
        "Test Shadow enters with a number of loyalty counters on him equal to the number of "
        "Mountains you control.\n+1: Scry 1.",
        loyalty="1",
    )
    t = Table([], [name])
    t.cast(name)
    assert t.the(name).loyalty == 6


def test_twice_in_a_turn() -> None:
    name = new(
        "Test Dancer",
        "Whenever you gain life, you may activate loyalty abilities of Test Dancer twice this turn "
        "rather than only once.\n+1: Scry 1.\n+2: You gain 1 life.",
    )
    t = Table([name])
    t.activate(name, nth=0)
    assert t.options(T.Activate, name) == []
    t = Table([name])
    t.activate(name, nth=1)
    t.activate(name, nth=0)
    assert t.the(name).loyalty == 7 and t.options(T.Activate, name) == []


def test_attacking_a_planeswalker() -> None:
    name = new("Test Target", "+1: Scry 1.")
    t = Table(["Centaur Courser"], theirs=[name])
    attack_it(t, name, "Centaur Courser")
    assert t.the(name).loyalty == 1 and t.life() == (20, 20)
    t = Table(["Craw Wurm"], theirs=[name])
    attack_it(t, name, "Craw Wurm")
    assert t.names(player=1) == [] and t.names("graveyard", 1) == [name]


# ---- Everything of a player, life totals, turns, and what players can't do ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Destroy all creatures target opponent controls.",
            "Destroy(All([Type(Creature), ControlledBy(Target(0))]))",
        ),
        (
            "Destroy all permanents except for artifacts and lands.",
            "Destroy(All([Not(OneOf([Type(Artifact), Type(Land)]))]))",
        ),
        ("Exile target creature that's one or more colors.", "Not(Colorless)"),
        (
            "Target creature doesn't untap during its controller's next untap step.",
            "Rules(rules: [Cant(what: UntapInStep([Among(Target(0))]))], "
            "until: AfterUntap(Controller(Target(0))))",
        ),
        (
            "Test Card deals 3 damage to target creature. Other creatures can't attack this turn.",
            "Cant(what: Attack(what: [Type(Creature), Not(Among(Target(0)))]))",
        ),
        (
            "Your opponents can't gain life this turn. Draw a card.",
            "[Rules(rules: [Cant(what: GainLife(Opponents))]), Draw(who: You)]",
        ),
        (
            "Target player gains 3 life. That player can't gain life this turn.",
            "Rules(rules: [Cant(what: GainLife(Target(0)))])",
        ),
        (
            "Until your next turn, creature spells you cast cost {1} less to cast.",
            "until: NextTurn(You)",
        ),
        (
            "Until end of turn, if one or more tokens would be created under your control, "
            "twice that many of those tokens are created instead.",
            "Rules(rules: [Replace(would: CreateTokens(who: You), "
            "does: [Amount(Times(2, TriggeringAmount))])])",
        ),
        # Asked once, as it resolves. [CR 608.2c]
        (
            "If you control a creature with power 4 or greater, creatures can't block this turn.",
            "then: [Rules(rules: [Cant(what: Block(what: [Type(Creature)]))])]",
        ),
        (
            "Exile each opponent's graveyard.",
            "Move(what: All([In(Graveyard), OwnedBy(Opponents)]), to: Exile)",
        ),
    ],
)
def test_effects(text: str, expected: str) -> None:
    assert expected in meaning(text, SORCERY)


@pytest.mark.parametrize(
    "text",
    [
        "Destroy all creatures except for artifacts and creatures you control.",
        "Other creatures can't attack this turn.",
        "Mill three cards. When you do, exile it.",
        "Each player chooses an artifact and a creature, then sacrifices the rest.",
    ],
)
def test_effects_that_are_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text, SORCERY)


def test_a_player_and_their_creatures() -> None:
    name = new(
        "Test Wave",
        "Test Wave deals 2 damage to target player or planeswalker and each creature that player or "
        "that planeswalker's controller controls.",
        SORCERY,
    )
    walker = new("Test Target", "+1: Scry 1.")
    t = Table(["Runeclaw Bear"], [name], theirs=["Runeclaw Bear", "Centaur Courser", walker])
    t.cast(name, OPPONENT)
    assert t.life() == (20, 18) and t.the(walker).loyalty == 4
    assert t.names() == ["Runeclaw Bear"] and t.names(player=1) == ["Centaur Courser", walker]
    t = Table(["Runeclaw Bear"], [name], theirs=["Runeclaw Bear", walker])
    t.cast(name, t.the(walker).id)
    assert t.life() == (20, 20) and t.the(walker).loyalty == 2
    assert t.names() == ["Runeclaw Bear"] and t.names(player=1) == [walker]


def test_life_totals() -> None:
    name = new("Test Reckoning", "−3: Target opponent's life total becomes 10.")
    t = Table([name])
    t.activate(name)
    assert t.life() == (20, 10)


def test_an_untap_step_that_is_skipped() -> None:
    name = new(
        "Test Architect",
        "−4: Tap all permanents target opponent controls. That player skips their next untap step.",
    )
    t = Table([name], theirs=["Runeclaw Bear"])
    t.activate(name)
    t.to("Upkeep")
    assert all(c.tapped for c in t.cards(player=1))
    t.to("End")
    t.to("Upkeep")  # Mine,
    t.to("End")
    t.to("Upkeep")  # and theirs again.
    assert not any(c.tapped for c in t.cards(player=1))


def test_an_extra_turn() -> None:
    name = new("Test Warp", "Target player takes an extra turn after this one.", SORCERY)
    for who, active in ((T.Player(0), 0), (OPPONENT, 1)):
        t = Table([], [name])
        t.cast(name, who)
        t.to("Upkeep")
        assert t.game.observe(0).active == active
        t.to("End")
        t.to("Upkeep")
        assert t.game.observe(0).active == 1


def test_an_emblem_that_wins() -> None:
    name = new(
        "Test Queen",
        '−4: You get an emblem with "Whenever a creature you control deals combat damage to a '
        'player, that player loses the game."',
    )
    t = Table([name, "Runeclaw Bear"])
    t.activate(name)
    while (d := t.game.decision) is not None:
        if d.reason == "Attackers":
            t.game.submit(T.Attack({t.the("Runeclaw Bear").id: OPPONENT}))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    assert t.game.outcome and t.game.outcome.winner == 0


def test_an_empty_library_wins() -> None:
    name = new(
        "Test Mysteries",
        "If you would draw a card while your library has no cards in it, you win the game instead.\n"
        "+1: Draw a card.",
    )
    t = Table([name], library={})
    t.activate(name)
    assert t.game.outcome and t.game.outcome.winner == 0
    t = Table([name])
    t.activate(name)
    assert t.game.outcome is None and t.drawn() == 1


def test_one_card_each_turn() -> None:
    name = new("Test Veils", "Each opponent can't draw more than one card each turn.")
    t = Table([], ["Divination"], theirs=[name])
    t.cast("Divination")
    assert t.drawn() == 1
    t = Table([name], ["Divination"])
    t.cast("Divination")
    assert t.drawn() == 2


def test_only_as_a_sorcery() -> None:
    name = new(
        "Test Raveler", "Each opponent can cast spells only any time they could cast a sorcery."
    )
    bolt = "Lightning Bolt"

    def when(mine: list[str], theirs: list[str], step: str) -> bool:
        t = Table(mine, [bolt], theirs=theirs)
        t.to(step)
        return bool(t.options(T.Cast, bolt))

    assert when([], [name], "PostcombatMain") and not when([], [name], "End")
    assert when([name], [], "PostcombatMain") and when([name], [], "End")
    # In the turn of the other player as well.
    for mine, theirs, can in (([name], [], True), ([], [name], False)):
        t = Table(mine, [bolt], theirs=theirs, active=1)
        t.game.submit(T.Choose(0))
        assert t.game.decision and t.game.decision.player == 0
        assert bool(t.options(T.Cast, bolt)) == can


def test_abilities_that_cannot_be_activated() -> None:
    name = new(
        "Test Matrix",
        "Activated abilities of artifacts can't be activated unless they're mana abilities.",
        "Artifact",
    )
    pinger = new("Test Pinger", "{1}: You gain 1 life.", "Artifact")
    t = Table([name, pinger])
    assert t.options(T.Activate, pinger) == []
    assert Table([pinger]).options(T.Activate, pinger)


def test_twice_that_many_tokens() -> None:
    name = new(
        "Test Doubler",
        "If one or more tokens would be created under your control, twice that many of those tokens "
        "are created instead.\n+1: Create a 1/1 white Soldier creature token.",
    )
    t = Table([name])
    t.activate(name)
    assert t.names() == ["Soldier Token", "Soldier Token", name]


def test_an_emblem_that_prevents_all_but_one() -> None:
    name = new(
        "Test Steadfast",
        '−2: You get an emblem with "If a source would deal damage to you or a planeswalker you '
        'control, prevent all but 1 of that damage."',
    )
    t = Table([name], ["Lightning Bolt", "Lightning Bolt"])
    t.activate(name)
    t.cast("Lightning Bolt", T.Player(0))
    assert t.life() == (19, 20)
    t.cast("Lightning Bolt", name)
    assert t.the(name).loyalty == 1


def test_when_you_do() -> None:
    name = new(
        "Test Scions",
        "−2: Draw four cards. When you do, Test Scions deals damage to any target equal to the "
        "number of cards in your hand.",
    )
    t = Table([name], ["Shock"])
    t.activate(name, OPPONENT)
    assert t.life() == (20, 15)


def test_the_rest_is_sacrificed() -> None:
    name = new(
        "Test Avenger",
        "−1: Each opponent chooses an artifact, a creature, an enchantment, and a planeswalker from "
        "among the nonland permanents they control, then sacrifices the rest.",
    )
    t = Table(
        [name, "Runeclaw Bear", "Craw Wurm"],
        theirs=["Runeclaw Bear", "Craw Wurm", "Mind Stone", "Mind Stone"],
    )
    t.activate(name)
    assert len(t.names(player=1)) == 2 and "Mind Stone" in t.names(player=1)
    assert len(t.cards(player=1)) == 27  # No land is lost,
    assert len(t.names()) == 3  # and nothing of mine.


def test_the_greatest_is_sacrificed() -> None:
    name = new(
        "Test Doom",
        "Each opponent sacrifices a creature with the greatest power among creatures that player "
        "controls.",
        SORCERY,
    )
    t = Table(["Craw Wurm"], [name], theirs=["Runeclaw Bear", "Centaur Courser", "Mind Stone"])
    t.cast(name)
    assert t.names(player=1) == ["Mind Stone", "Runeclaw Bear"] and t.names() == ["Craw Wurm"]


def test_who_cannot_discard() -> None:
    name = new(
        "Test Waker",
        "+1: Each player discards a card. Each opponent who can't loses 3 life.",
    )
    t = Table([name], ["Shock"], their_hand=["Shock"])
    t.activate(name)
    assert t.life() == (20, 20) and t.names("graveyard", 1) == ["Shock"]
    t = Table([name])
    t.activate(name)
    assert t.life() == (20, 17)


def test_no_loss_as_long_as() -> None:
    name = new(
        "Gideon Trying",
        "0: You get an emblem with \"As long as you control a Gideon planeswalker, you can't lose "
        "the game and your opponents can't win the game.\"",
        "Legendary Planeswalker — Gideon",
    )
    t = Table([name], ["Divination"], library={})
    t.activate(name)
    t.cast("Divination")
    assert t.game.outcome is None
    t = Table([name], ["Divination"], library={})
    t.cast("Divination")
    assert t.game.outcome and t.game.outcome.winner == 1


def test_counters_on_creatures_and_planeswalkers() -> None:
    name = new(
        "Test Greatheart",
        "−2: Put a +1/+1 counter on each creature you control and a loyalty counter on each other "
        "planeswalker you control.",
    )
    other = new("Test Target", "+1: Scry 1.")
    t = Table([name, other, "Runeclaw Bear"], theirs=["Runeclaw Bear"])
    t.activate(name)
    assert t.the(name).loyalty == 2 and t.the(other).loyalty == 5
    assert [c.power for p in (0, 1) for c in t.cards(player=p) if c.name == "Runeclaw Bear"] == [
        3,
        2,
    ]


def test_control_of_a_turn() -> None:
    name = new("Test Tyrant", "−4: You control target player during that player's next turn.")
    t = Table([name], their_hand=["Shock"])
    t.activate(name, OPPONENT)
    t.to("Upkeep")
    assert t.game.observe(0).active == 1
    assert t.game.decision and t.game.decision.player in (0, 1)


def test_tapping_none_is_tapping_any_number() -> None:
    """The ruling about Teferi Akosa of Zhalfir: the ability triggers, and X is 0."""
    ron = meaning(
        "Tap any number of untapped creatures you control. When you do, destroy target creature "
        "with mana value X or less, where X is the number of creatures tapped this way.",
        SORCERY,
    )
    assert "Reflexive(x: Count(" in ron and "If(" not in ron


def test_nothing_that_follows_if_you_do_happens_otherwise() -> None:
    """[CR 608.2c] Without a sacrifice nobody searches, and nobody shuffles."""
    text = (
        "Sacrifice a creature. If you do, search your library for a creature card, reveal it, "
        "put it into your hand, then shuffle."
    )
    ron = meaning(text, SORCERY)
    assert ron.count("Shuffle") == 1
    outside = re.sub(r"then: \[.*", "", ron[ron.index("effects:") :])
    assert "Shuffle" not in outside and "Search" not in outside
