"""Keywords and costs about what is paid: what the parser makes of them, and that in play.

What is expected was written from the text of the cards, not from their definitions.
"""

import json
from typing import Any

import pytest
from test_library import Table

from mtg_cards import Parser, Refused
from mtg_sim import _native
from mtg_sim import types as T

SUBTYPES = ["Aura", "Bear", "Bird", "Elf", "Forest", "Goblin", "Human", "Island", "Merfolk"]
SUBTYPES += ["Mountain", "Snake", "Spirit", "Swamp", "Vehicle", "Wizard"]
PARSER = Parser(SUBTYPES)


def card(text: str, types: str = "Creature — Bear", cost: str = "{1}{G}", **more: str) -> Any:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": cost, "type_line": types}
    if "Creature" in types or "Vehicle" in types:
        c |= {"power": "2", "toughness": "2"}
    return c | {"oracle_text": text} | more


def abilities(c: Any) -> Any:
    return json.loads(_native.read_cards(f"[{PARSER.card(c)}]"))[0]["abilities"]


def written(ron: str) -> Any:
    text = f'[(name: "Test Card", types: [Creature], power: 2, toughness: 2, abilities: [{ron}])]'
    return json.loads(_native.read_cards(text))[0]["abilities"]


OTHERS = "In(Graveyard), OwnedBy(You), Other"
ENTERS = "Triggered(when: Moves(what: [This], to: Battlefield), body: "


@pytest.mark.parametrize(
    ("text", "ron"),
    [
        # ---- Keywords ----
        (
            "Escape—{1}{B}, Exile three other cards from your graveyard.\n"
            "Test Card escapes with two +1/+1 counters on it.",
            f'Named(word: Escape, cost: [Mana("{{1}}{{B}}"), Exile(what: [{OTHERS}], count: N(3))]),'
            ' Replace(would: Enter(), only_if: Paid("Escape"),'
            ' does: [Counters(kind: "+1/+1", count: N(2))])',
        ),
        ("Emerge {5}{U}", 'Named(word: Emerge, cost: [Mana("{5}{U}")])'),
        (
            "Emerge from artifact {5}{U}",
            'Named(word: EmergeFrom, what: [Type(Artifact)], cost: [Mana("{5}{U}")])',
        ),
        ("Goblin offering", 'Named(word: Offering, what: [Subtype("Goblin")])'),
        ("Artifact offering", "Named(word: Offering, what: [Type(Artifact)])"),
        ("Megamorph {3}{G}", 'Morph(cost: [Mana("{3}{G}")], mega: true)'),
        ("Morph—Pay 5 life.", "Morph(cost: [Life(N(5))])"),
        ("Disguise {R/W}", 'Morph(cost: [Mana("{R/W}")], disguise: true)'),
        (
            "Morph—Return two Islands you control to their owner's hand.",
            'Morph(cost: [Return(what: [Subtype("Island"), ControlledBy(You)], count: N(2))])',
        ),
        (
            "Evoke—Exile a blue card from your hand.",
            "Named(word: Evoke, cost: [Exile(what: [In(Hand), OwnedBy(You), Color(Blue)])])",
        ),
        (
            "Recover—Pay half your life, rounded up.",
            "Named(word: Recover, cost: [Life(Half(of: Life(You), up: true))])",
        ),
        ("Unearth—Pay eight {E}.", "Named(word: Unearth, cost: [Energy(N(8))])"),
        ("Affinity for Goblins", 'Named(word: Affinity, what: [Subtype("Goblin")])'),
        ("Affinity for tokens", "Named(word: Affinity, what: [Token])"),
        ("Affinity for snow lands", "Named(word: Affinity, what: [Type(Land), Supertype(Snow)])"),
        ("Reinforce 2—{2}{W}", 'Named(word: Reinforce, n: N(2), cost: [Mana("{2}{W}")])'),
        ("Reinforce X—{X}{W}", 'Named(word: Reinforce, n: X, cost: [Mana("{X}{W}")])'),
        ("Impending 4—{1}{U}{U}", 'Named(word: Impending, n: N(4), cost: [Mana("{1}{U}{U}")])'),
        ("Vanishing", "Named(word: Vanishing, n: N(0))"),
        ("Transfigure {1}{B}", 'Named(word: Transfigure, cost: [Mana("{1}{B}")])'),
        ("Aura swap {2}{U}", 'Named(word: AuraSwap, cost: [Mana("{2}{U}")])'),
        ("Mutate {1}{U}", 'Named(word: Mutate, cost: [Mana("{1}{U}")])'),
        ("Living metal", "Keyword(LivingMetal)"),
        ("Mayhem", "Keyword(MayhemFree)"),
        (
            "Forecast — {1}{W}, Reveal this card from your hand: Tap target creature.",
            'Named(word: Forecast, ability: Activated(cost: [Mana("{1}{W}")],'
            " body: (targets: [(what: [Type(Creature)])], effects: [Tap(Target(0))])))",
        ),
        (
            "Cumulative upkeep {W} or {U}",
            'Named(word: CumulativeUpkeep, cost: [OneOf([[Mana("{W}")], [Mana("{U}")]])])',
        ),
        ("Cumulative upkeep—Draw a card.", "Named(word: CumulativeUpkeep, cost: [Draw(N(1))])"),
        ("Cumulative upkeep—Add {R}.", "Named(word: CumulativeUpkeep, cost: [AddMana([Red])])"),
        (
            "Cumulative upkeep—Pay {B} and 1 life.",
            'Named(word: CumulativeUpkeep, cost: [Mana("{B}"), Life(N(1))])',
        ),
        (
            "Ninjutsu abilities you activate cost {1} less to activate.",
            'CostChange(of: Abilities(activated_by: You, word: Ninjutsu), by: Less(mana: "{1}"))',
        ),
        # ---- Whether it was paid ----
        (
            f"{'Escape—{B}, Exile two other cards from your graveyard.'}\n"
            "When Test Card enters, sacrifice it unless it escaped.",
            f'Named(word: Escape, cost: [Mana("{{B}}"), Exile(what: [{OTHERS}], count: N(2))]),'
            f' {ENTERS}(effects: [If(cond: Not(Paid("Escape")),'
            " then: [Sacrifice(who: You, what: [This])])]))",
        ),
        (
            "Surge {1}{R}\nWhen this creature enters, if its surge cost was paid, draw a card.",
            'Named(word: Surge, cost: [Mana("{1}{R}")]), Triggered(when: Moves(what: [This],'
            ' to: Battlefield), only_if: Paid("Surge"), body: (effects: [Draw(who: You)]))',
        ),
        (
            "As an additional cost to cast this spell, you may waterbend {2}.\n"
            "When Test Card enters, discard a card unless her additional cost was paid.",
            'OptionalCost(name: "extra", cost: [Waterbend("{2}")]),'
            f' {ENTERS}(effects: [If(cond: Not(Paid("extra")), then: [Discard(who: You)])]))',
        ),
        (
            "At the beginning of your upkeep, sacrifice this creature unless you pay {G}{G}.",
            "Triggered(when: Step(step: Upkeep, whose: You), body: (effects: [MayPay("
            'cost: [Mana("{G}{G}")], or_else: [Sacrifice(who: You, what: [This])])]))',
        ),
        # ---- X ----
        (
            "Morph {X}{X}{R}\nWhen this creature is turned face up, draw X cards.",
            'Morph(cost: [Mana("{X}{X}{R}")]), Triggered(when: TurnedFaceUp(what: [This]),'
            " body: (effects: [Draw(who: You, count: X)]))",
        ),
        (
            "As an additional cost to cast this spell, pay X life.\n"
            "When Test Card enters, draw X cards.",
            f"AdditionalCost([Life(X)]), {ENTERS}(effects: [Draw(who: You, count: X)]))",
        ),
        # ---- Costs ----
        (
            "Exile this creature: Draw a card.",
            "Activated(cost: [Exile(what: [This])], body: (effects: [Draw(who: You)]))",
        ),
        (
            "Bloodrush — {R}, Discard this card: Draw a card.",
            'Activated(cost: [Mana("{R}"), Discard(what: [This])], zone: Hand,'
            " body: (effects: [Draw(who: You)]))",
        ),
        (
            "Exile this card from your hand: Add {R}.",
            "Activated(cost: [Exile(what: [In(Hand), This])], zone: Hand,"
            " body: (effects: [AddMana([Red])]))",
        ),
        (
            "Discard your hand: Draw a card.",
            "Activated(cost: [Discard(what: [], count: HandSize(You))],"
            " body: (effects: [Draw(who: You)]))",
        ),
        (
            "{T}, Pay {E}{E}: Draw a card.",
            "Activated(cost: [Tap, Energy(N(2))], body: (effects: [Draw(who: You)]))",
        ),
        (
            "Put a -1/-1 counter on this creature: Untap this creature.",
            'Activated(cost: [PutCounters(kind: "-1/-1")], body: (effects: [Untap(This)]))',
        ),
        (
            "Remove a +1/+1 counter from a creature you control: Draw a card.",
            'Activated(cost: [RemoveCounters(kinds: ["+1/+1"], from: [Type(Creature),'
            " ControlledBy(You)])], body: (effects: [Draw(who: You)]))",
        ),
        (
            "Remove three quest counters from Test Card and sacrifice it: Draw a card.",
            'Activated(cost: [RemoveCounters(kinds: ["quest"], count: N(3)),'
            " Sacrifice(what: [This])], body: (effects: [Draw(who: You)]))",
        ),
        (
            "Return a land you control to its owner's hand: Draw a card.",
            "Activated(cost: [Return(what: [Type(Land), ControlledBy(You)])],"
            " body: (effects: [Draw(who: You)]))",
        ),
        (
            "Tap another untapped Merfolk you control: Draw a card.",
            'Activated(cost: [TapUntapped(what: [Subtype("Merfolk"), Other])],'
            " body: (effects: [Draw(who: You)]))",
        ),
        (
            "Exile the top two cards of your library: Draw a card.",
            "Activated(cost: [Exile(what: [In(Library), Among(Top(count: N(2)))], count: N(2))],"
            " body: (effects: [Draw(who: You)]))",
        ),
        (
            "{1}, Mill a card: Draw a card.",
            'Activated(cost: [Mana("{1}"), Mill(N(1))], body: (effects: [Draw(who: You)]))',
        ),
        (
            "As an additional cost to cast this spell, sacrifice an artifact or creature"
            " or pay {4}.",
            "AdditionalCost([OneOf([[Sacrifice(what: [OneOf([Type(Artifact), Type(Creature)])])],"
            ' [Mana("{4}")]])])',
        ),
        (
            "Ward—Pay {2} or 3 life.",
            'Named(word: Ward, cost: [OneOf([[Mana("{2}")], [Life(N(3))]])])',
        ),
    ],
)
def test_lines(text: str, ron: str) -> None:
    assert abilities(card(text)) == written(ron)


@pytest.mark.parametrize(
    ("text", "what", "n"),
    [
        ("artifact", "Type(Artifact)", "N(1)"),
        ("two creatures", "Type(Creature)", "N(2)"),
        ("one or more Goblins", 'Subtype("Goblin")', "OrMore(N(1))"),
        ("one or more", "", "OrMore(N(1))"),
    ],
)
def test_craft(text: str, what: str, n: str) -> None:
    made = abilities(card(f"Craft with {text} {{2}}{{W}}", "Artifact"))
    assert made == written(
        f'Named(word: Craft, what: [{what}], n: {n}, cost: [Mana("{{2}}{{W}}")])'
    )


@pytest.mark.parametrize(
    "text",
    [
        "Escape—{B}, Exile two cards.",
        # Nothing says that it can have been.
        "When Test Card enters, sacrifice it unless it escaped.",
        "When this creature enters, if its surge cost was paid, draw a card.",
        "When Test Card enters, draw a card if this spell's additional cost was paid.",
        # An optional cost that nothing asks about.
        "As an additional cost to cast this spell, you may sacrifice a creature.",
        "Craft with two that share a card type {6}",
        "Craft with a Dinosaur {4}",
        "Craft with four or more nonlands with activated abilities {4}",
        "Craft with four or more red instant and/or sorcery cards {4}",
        "Reinforce X—{1}{W}",
        "Reinforce 1—{X}{W}",
        "Impending X—{X}{W}",
        # An X that nothing asks for, or that nobody announces.
        "Morph {X}{R}",
        "Kicker {X}",
        "Flashback—Exile X cards from your graveyard.",
        "When this creature enters, draw X cards.",
        # The card in the hand isn't "this creature" elsewhere.
        "Forecast — {W}, Reveal this card from your hand: Test Card gets +1/+1 until end of turn.",
        "Cumulative upkeep—An opponent gains 1 life.",
        "Flashback costs you pay cost {2} less.",
        # X can't be 0, or there could be counters of different kinds.
        "Remove one or more +1/+1 counters from Test Card: Draw a card.",
        "Remove two counters from Test Card: Draw a card.",
        # How many doesn't matter to anything.
        "Remove any number of charge counters from Test Card: Draw a card.",
        # The engine would count them once they are gone.
        "Remove all ki counters from Test Card: You gain 1 life for each ki counter removed this"
        " way.",
        # Which counters were these?
        "Remove any number of ki counters from Test Card: You gain 1 life for each charge counter"
        " removed this way.",
        # If one isn't to happen, is the other?
        "When this creature enters, draw a card and discard a card unless you pay {1}.",
        # The engine doesn't ask for X as a mana ability is activated.
        "{T}, Remove any number of storage counters from Test Card: Add {W} for each storage"
        " counter removed this way.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text))


# ---- In play ----


def known(name: str, text: str, types: str = "Creature — Bear", cost: str = "{1}{G}", **more: Any):  # type: ignore[no-untyped-def]
    """Its name, once the engine knows this card."""
    c = card(text, types, cost, name=name) | more
    if name not in _native.names_of_all():
        _native.add_cards(f"[{PARSER.card(c)}]")
    return name


def two_faced(
    name: str, front: tuple[str, str], back: tuple[str, str], cost: str, **more: str
) -> str:
    """The same for one with a back, which is named "[Name] Back"."""
    faces = [
        card(front[1], front[0], cost, name=name),
        card(back[1], back[0], "", name=name + " Back") | {"color_indicator": ["W"]},
    ]
    if name not in _native.names_of_all():
        whole = {"name": name, "layout": "transform", "card_faces": faces} | more
        _native.add_cards(f"[{PARSER.card(whole)}]")
    return name


class Paying(Table):
    """A table where X, and which of several costs to pay, are chosen by the test."""

    x = 0
    #: Which kind of option to take, if there is one.
    way: Any = T.PayNormalCost
    part = 0

    def answer(self, picks: list[Any], yes: bool, kicked: bool) -> None:
        d = self.game.decision
        assert d
        k = d.kind
        if isinstance(k, T.AskNumber):
            self.game.submit(T.Number(max(k.min, min(self.x, k.max))))
            return
        if isinstance(k, T.ChooseOne):
            wanted = [i for i, o in enumerate(k.options) if isinstance(o, self.way)]
            parts = [i for i, o in enumerate(k.options) if o == T.PayWith(self.part)]
            if wanted or parts:
                self.game.submit(T.Choose((wanted or parts)[0]))
                return
        super().answer(picks, yes, kicked)

    def special(self, wanted: type, *picks: Any, **how: Any) -> None:
        """Take the only option of this kind."""
        d = self.game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        [i] = [i for i, o in enumerate(d.kind.options) if isinstance(o, wanted)]
        self.game.submit(T.Choose(i))
        self.settle(*picks, **how)

    def can(self, kind: type, name: str) -> bool:
        return bool(self.options(kind, name))

    def counters(self, name: str) -> dict[str, int]:
        return dict(self.the(name).counters)


ESCAPER = known(
    "Paid Escaper",
    "When this creature enters, sacrifice it unless it escaped.\n"
    "Escape—{2}{B}, Exile two other cards from your graveyard.\n"
    "This creature escapes with a +1/+1 counter on it.",
    cost="{B}",
)


def test_escape() -> None:
    t = Paying(hand=[ESCAPER], graveyard=["Runeclaw Bear", "Grizzly Bears"])
    t.cast(ESCAPER)
    assert t.names("graveyard") == ["Grizzly Bears", ESCAPER, "Runeclaw Bear"]
    t.cast(ESCAPER)
    assert t.size(ESCAPER) == (3, 3)
    assert t.names("exile") == ["Grizzly Bears", "Runeclaw Bear"]
    assert not Paying(graveyard=[ESCAPER, "Runeclaw Bear"]).can(T.Cast, ESCAPER)


def test_disturb() -> None:
    name = two_faced(
        "Paid Ghost",
        ("Creature — Human", "Disturb {1}{W}"),
        (
            "Creature — Spirit",
            "Flying\nIf Paid Ghost Back would be put into a graveyard from anywhere,"
            " exile it instead.",
        ),
        "{W}",
    )
    t = Paying(hand=["Murder"], graveyard=[name])
    t.special(T.CastAs)
    assert t.names() == [name + " Back"]
    assert "Flying" in t.keywords(name + " Back")
    t.cast("Murder", name + " Back")
    assert t.names("exile") == [name]


def test_craft_in_play() -> None:
    name = two_faced(
        "Paid Bricks",
        ("Artifact", "Craft with one or more creatures {W}"),
        ("Artifact", "When this artifact enters, you gain 2 life."),
        "{W}",
    )
    t = Paying([name, "Runeclaw Bear"], graveyard=["Grizzly Bears"])
    t.activate(name, "Runeclaw Bear", "Grizzly Bears")
    assert t.names() == [name + " Back"]
    assert t.life() == (22, 20)
    assert t.names("exile") == ["Grizzly Bears", "Runeclaw Bear"]


def test_more_than_meets_the_eye() -> None:
    name = two_faced(
        "Paid Robot",
        (
            "Legendary Artifact Creature — Bear",
            "More Than Meets the Eye {1}{W}\n{1}: Convert Paid Robot.",
        ),
        ("Legendary Artifact — Vehicle", "Living metal\n{2}: Convert Paid Robot Back."),
        "{4}{W}",
        layout="transform",
    )
    t = Paying(hand=[name])
    t.special(T.CastAs)
    # It is a creature during its controller's turn.
    assert t.the(name + " Back").types == {"Artifact", "Creature"}
    t.activate(name + " Back")
    assert t.names() == [name]
    t.activate(name)
    t.to("Upkeep")
    assert t.the(name + " Back").types == {"Artifact"}


def test_emerge() -> None:
    name = known("Paid Emerger", "Emerge {5}{G}", cost="{8}{G}")
    # 25 lands could pay for it anyway, so what it is cast for is asked.
    t = Paying(["Runeclaw Bear"], hand=[name])
    t.way = (T.PayAlternativeCost, T.CastWith)
    t.cast(name)
    assert t.names() == [name]
    assert t.names("graveyard") == ["Runeclaw Bear"]
    assert sum(c.tapped for c in t.cards()) == 4  # {5}{G} less the 2 of a Bear.


def test_offering() -> None:
    name = known("Paid Patron", "Bear offering", cost="{5}{G}{G}")
    t = Paying(["Runeclaw Bear"], hand=[name], step="Draw")
    t.cast(name)
    assert t.names() == [name]
    assert sum(c.tapped for c in t.cards()) == 5  # {5}{G}{G} less {1}{G}.


def test_megamorph() -> None:
    name = known(
        "Paid Turner", "Megamorph {1}{G}\nWhen this creature is turned face up, you gain 1 life."
    )
    t = Paying(hand=[name])
    t.special(T.CastAs)
    t.special(T.TurnFaceUp)
    assert t.size(name) == (3, 3)
    assert t.life() == (21, 20)


def test_morph_for_x() -> None:
    name = known(
        "Paid Trumpeter", "Morph {X}{X}{R}\nWhen this creature is turned face up, you gain X life."
    )
    t = Paying(hand=[name])
    t.special(T.CastAs)
    t.x = 3
    t.special(T.TurnFaceUp)
    assert t.life() == (23, 20)


def test_morph_for_other_costs() -> None:
    name = known("Paid Seer", "Morph—Return two Islands you control to their owner's hand.")
    t = Paying(hand=[name])
    t.special(T.CastAs)
    t.special(T.TurnFaceUp)
    assert t.size(name) == (2, 2)
    assert [c.name for c in t.cards("hand")] == ["Island", "Island"]
    name = known("Paid Watcher", "Morph—Reveal a white card in your hand.")
    for hand, able in ((["Savannah Lions"], True), (["Runeclaw Bear"], False)):
        t = Paying(hand=[name, *hand])
        t.special(T.CastAs)
        d = t.game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        assert any(isinstance(o, T.TurnFaceUp) for o in d.kind.options) == able


def test_evoke_by_exiling() -> None:
    name = known(
        "Paid Grief",
        "When this creature enters, you gain 3 life.\nEvoke—Exile a white card from your hand.",
    )
    t = Paying(hand=[name, "Savannah Lions", "Runeclaw Bear"])
    t.way = T.PayAlternativeCost
    t.cast(name)
    assert t.names() == []
    assert (t.life(), t.names("exile")) == ((23, 20), ["Savannah Lions"])


def test_recover() -> None:
    name = known("Paid Assassin", "Recover—Pay half your life, rounded up.")
    t = Paying(["Runeclaw Bear"], hand=["Murder"], graveyard=[name])
    t.cast("Murder", "Runeclaw Bear")
    assert (t.life(), t.names("hand")) == ((10, 20), [name])


def test_affinity_and_reinforce() -> None:
    name = known("Paid Friend", "Affinity for Forests\nReinforce 2—{1}{G}", cost="{6}{G}")
    t = Paying(hand=[name])
    t.cast(name)
    assert sum(c.tapped for c in t.cards()) == 2  # Five Forests.
    t = Paying(["Runeclaw Bear"], hand=[name])
    t.activate(name, "Runeclaw Bear")
    assert t.size("Runeclaw Bear") == (4, 4)


def test_transfigure_and_aura_swap() -> None:
    name = known("Paid Wither", "Transfigure {B}", cost="{1}{G}")
    t = Paying([name], library={"Runeclaw Bear": 1, "Forest": 5})
    t.activate(name, "Runeclaw Bear")
    assert (t.names(), t.names("graveyard")) == (["Runeclaw Bear"], [name])
    wings = known(
        "Paid Wings",
        "Enchant creature\nEnchanted creature has flying.\nAura swap {2}{U}",
        "Enchantment — Aura",
    )
    t = Paying(["Runeclaw Bear"], hand=[wings, "Holy Strength"])
    t.cast(wings, "Runeclaw Bear")
    t.activate(wings, "Holy Strength")
    assert t.size("Runeclaw Bear") == (3, 4)
    assert t.names("hand") == [wings]


def test_forecast() -> None:
    name = known(
        "Paid Caster",
        "Draw a card.\nForecast — {1}{W}, Reveal this card from your hand: You gain 1 life.",
        "Sorcery",
    )
    t = Paying(hand=[name], step="Upkeep")
    t.activate(name)
    assert (t.life(), t.names("hand")) == ((21, 20), [name])
    assert not t.can(T.Activate, name)
    assert not Paying(hand=[name]).can(T.Activate, name)


def test_impending() -> None:
    name = known("Paid Overlord", "Impending 4—{G}", "Enchantment Creature — Bear", "{4}{G}")
    t = Paying(hand=[name])
    t.way = T.PayAlternativeCost
    t.cast(name)
    assert t.the(name).types == {"Enchantment"}
    assert t.counters(name) == {"time": 4}
    t.to("End")
    t.to("Upkeep")
    assert t.counters(name) == {"time": 3}


def test_mutate() -> None:
    name = known(
        "Paid Drakkis",
        "Mutate {1}{G}\nFlying\nWhenever this creature mutates, draw a card.",
        "Creature — Bird",
        "{3}{G}",
        layout="mutate",
    )
    t = Paying(["Runeclaw Bear"], hand=[name])
    t.way = T.PayAlternativeCost
    t.cast(name, "Runeclaw Bear")
    [c] = [c for c in t.cards() if c.name in (name, "Runeclaw Bear")]
    assert len(c.parts) == 2
    assert t.drawn() == 1


def test_cumulative_upkeeps() -> None:
    draws = known("Paid Vortex", "Cumulative upkeep—Draw a card.", "Enchantment")
    pays = known("Paid Darkness", "Cumulative upkeep—Pay {B} and 1 life.", "Enchantment")
    either = known("Paid Eater", "Cumulative upkeep {W} or {U}", "Enchantment")
    t = Paying([draws, pays, either], step="End", active=1)
    t.to("Draw")
    assert t.names() == sorted([draws, pays, either])
    assert t.drawn() == 2  # Its own, and that of the turn.
    assert t.life() == (19, 20)
    assert sum(c.tapped for c in t.cards()) == 2


def test_keyword_costs_less() -> None:
    name = known("Paid Teacher", "Cycling abilities you activate cost {2} less to activate.")
    cycler = known("Paid Cycler", "Cycling {2}")
    t = Paying([name], hand=[cycler])
    t.activate(cycler)
    assert t.drawn() == 1
    assert not any(c.tapped for c in t.cards())


def test_optional_cost() -> None:
    name = known(
        "Paid Bender",
        "As an additional cost to cast this spell, you may sacrifice an artifact.\n"
        "When this creature enters, discard a card unless its additional cost was paid.",
    )
    for kicked in (True, False):
        t = Paying(["Sol Ring"], hand=[name, "Runeclaw Bear"])
        t.cast(name, kicked=kicked)
        assert t.names("hand") == (["Runeclaw Bear"] if kicked else [])
        assert t.names("graveyard") == (["Sol Ring"] if kicked else ["Runeclaw Bear"])


def test_surge_cost_was_paid() -> None:
    name = known(
        "Paid Surger",
        "Surge {G}\nWhen this creature enters, if its surge cost was paid, you gain 2 life.",
    )
    for way, life in ((T.PayAlternativeCost, 22), (T.PayNormalCost, 20)):
        t = Paying(hand=["Sol Ring", name])
        t.cast("Sol Ring")
        t.way = way
        t.cast(name)
        assert t.life() == (life, 20)


def test_x_of_other_costs() -> None:
    name = known("Paid Play", "You gain X life.\nFlashback {X}{G}", "Sorcery", "{X}{G}")
    t = Paying(hand=[name])
    t.x = 2
    t.cast(name)
    assert t.life() == (22, 20)
    t.x = 5
    t.cast(name)
    assert t.life() == (27, 20)
    name = known(
        "Paid Dreams",
        "As an additional cost to cast this spell, discard X cards.\nDraw X cards.",
        "Sorcery",
    )
    t = Paying(hand=[name, "Runeclaw Bear", "Grizzly Bears"])
    t.x = 2
    t.cast(name)
    assert t.drawn() == 2
    assert t.names("graveyard") == ["Grizzly Bears", name, "Runeclaw Bear"]
    name = known("Paid Gadwick", "When this creature enters, draw X cards.", cost="{X}{G}")
    t = Paying(hand=[name])
    t.x = 3
    t.cast(name)
    assert t.drawn() == 3


def test_suspended_again() -> None:
    name = known(
        "Paid Refrain",
        "Draw a card. Exile Paid Refrain with three time counters on it.\nSuspend 3—{2}{U}",
        "Sorcery",
    )
    t = Paying(hand=[name])
    t.cast(name)
    [c] = t.cards("exile")
    assert (c.name, dict(c.counters), t.drawn()) == (name, {"time": 3}, 1)


# ---- Costs in play ----


def test_costs_from_the_hand() -> None:
    rush = known("Paid Rusher", "{1}{R}, Discard this card: It deals 2 damage to any target.")
    t = Paying(hand=[rush], theirs=["Runeclaw Bear"])
    t.activate(rush, "Runeclaw Bear")
    assert t.names("graveyard") == [rush]
    assert t.names("graveyard", 1) == ["Runeclaw Bear"]
    ape = known("Paid Ape", "Exile this card from your hand: Add {R}.")
    t = Paying(hand=[ape])
    t.activate(ape)
    assert t.names("exile") == [ape]
    assert t.game.observe(0).players[0].mana == ("Red",)


def test_any_number_of_counters() -> None:
    name = known(
        "Paid Bottle",
        "{1}: Put an elixir counter on this artifact.\n{T}, Remove any number of elixir counters"
        " from this artifact: You gain 2 life for each elixir counter removed this way.",
        "Artifact",
    )
    t = Paying([name])
    for _ in range(3):
        t.activate(name)
    t.x = 2
    t.activate(name, nth=1)
    assert (t.life(), t.counters(name)) == ((24, 20), {"elixir": 1})


def test_only_your_own_are_returned() -> None:
    name = known("Paid Ranger", "Return a creature you control to its owner's hand: Draw a card.")
    t = Paying([name], theirs=["Runeclaw Bear"])
    t.activate(name)
    assert t.names(player=1) == ["Runeclaw Bear"]
    assert t.names("hand") == [name]


def test_one_cost_or_the_other() -> None:
    name = known(
        "Paid Axe",
        "As an additional cost to cast this spell, discard a card or pay {5}.\nYou gain 1 life.",
        "Sorcery",
        "{R}",
    )
    for part, tapped in ((0, 1), (1, 6)):
        t = Paying(hand=[name, "Runeclaw Bear"])
        t.part = part
        t.cast(name)
        assert sum(c.tapped for c in t.cards()) == tapped
        assert t.names("hand") == (["Runeclaw Bear"] if part else [])


def test_unless_you_pay() -> None:
    name = known(
        "Paid Hawk",
        "When this creature enters, sacrifice it unless you return an artifact you control to its"
        " owner's hand.",
    )
    for mine, yes, there in (
        (["Sol Ring"], True, True),
        (["Sol Ring"], False, False),
        ([], True, False),
    ):
        t = Paying(mine, hand=[name])
        t.cast(name, yes=yes)
        assert (name in t.names()) == there
        assert ("Sol Ring" in t.names("hand")) == (there and bool(mine))


def test_energy_and_the_rest() -> None:
    name = known(
        "Paid Engine",
        "When this artifact enters, you get {E}{E}.\n"
        "Pay {E}{E}: You gain 1 life.\n"
        "Exile the top two cards of your library: You gain 2 life.\n"
        "Exile another creature card from your graveyard: You gain 3 life.\n"
        "Mill a card: You gain 4 life.\n"
        "Exile this artifact: You gain 5 life.",
        "Artifact",
    )
    t = Paying(hand=[name], graveyard=["Runeclaw Bear"])
    t.cast(name)
    t.activate(name)
    assert t.life() == (21, 20)
    # What can't be paid can't be activated, so the others are counted without it.
    t.activate(name, nth=0)
    assert (t.life(), len(t.cards("exile"))) == ((23, 20), 2)
    t.activate(name, nth=1)
    assert (t.life(), len(t.cards("exile"))) == ((26, 20), 3)
    t.activate(name, nth=1)
    assert (t.life(), len(t.cards("graveyard"))) == ((30, 20), 1)
    t.activate(name, nth=2)
    assert (t.life(), t.names()) == ((35, 20), [])
