"""Definitions from Oracle text (mtg_cards), and cards added while the program runs."""

import json
import threading
from pathlib import Path
from typing import Any

import pytest

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_playtest import translate
from mtg_playtest.batch import Book
from mtg_playtest.cards import Similar
from mtg_playtest.decks import read
from mtg_playtest.oracle import Texts
from mtg_playtest.server import App
from mtg_playtest.session import Session
from mtg_sim import _native, library

SUBTYPES = [
    "Aura",
    "Bear",
    "Elf",
    "Equipment",
    "Forest",
    "Goblin",
    "Human",
    "Mountain",
    "Spirit",
    "Warrior",
    "Wizard",
]
PARSER = Parser(SUBTYPES)


def card(text: str, types: str = "Creature — Bear", **more: str) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}{G}", "type_line": types}
    if types.startswith("Creature"):
        c |= {"power": "2", "toughness": "2"}
    return c | {"oracle_text": text} | more


def abilities(c: dict[str, Any]) -> Any:
    return json.loads(_native.read_cards(f"[{PARSER.card(c)}]"))[0]["abilities"]


def written(ron: str) -> Any:
    text = f'[(name: "Test Card", types: [Creature], power: 2, toughness: 2, abilities: [{ron}])]'
    return json.loads(_native.read_cards(text))[0]["abilities"]


@pytest.mark.parametrize(
    ("text", "ron"),
    [
        ("Flying, trample", "Keyword(Flying), Keyword(Trample)"),
        ("Ward {2} (Reminder.)", 'Named(word: Ward, cost: [Mana("{2}")])'),
        ("Test Card enters tapped.", "Replace(would: Enter(), does: [Tapped])"),
        (
            "When this creature dies, you may draw a card.",
            "Triggered(when: Moves(what: [This], from: Battlefield, to: Graveyard),"
            " body: (effects: [May(then: [Draw(who: You)])]))",
        ),
        (
            "Other Elves you control get +1/+1 and have haste.",
            'Static(what: [Subtype("Elf"), Other, ControlledBy(You)],'
            " does: [Boost(power: N(1), toughness: N(1)), Gain([Keyword(Haste)])])",
        ),
        (
            "{T}, Sacrifice a Goblin: Target player loses 2 life and you gain 2 life.",
            'Activated(cost: [Tap, Sacrifice(what: [Subtype("Goblin")])], body: ('
            "targets: [(what: [Player])], effects: [LoseLife(who: Target(0), amount: N(2)),"
            " GainLife(who: You, amount: N(2))]))",
        ),
        (
            "At the beginning of each upkeep, if no spells were cast last turn, transform this creature.",
            "Triggered(when: Step(step: Upkeep, whose: Players),"
            " only_if: Not(Exists([Player, SpellsCastLastTurn(Ge, 1)])),"
            " body: (effects: [Transform(This)]))",
        ),
        (
            "At the beginning of each upkeep, if a player cast two or more spells last turn,"
            " transform this creature.",
            "Triggered(when: Step(step: Upkeep, whose: Players),"
            " only_if: Exists([Player, SpellsCastLastTurn(Ge, 2)]),"
            " body: (effects: [Transform(This)]))",
        ),
        (
            "At the beginning of each upkeep, if you lost life last turn, draw a card.",
            "Triggered(when: Step(step: Upkeep, whose: Players),"
            " only_if: Happened(when: LosesLife(who: You), during: LastTurn),"
            " body: (effects: [Draw(who: You)]))",
        ),
        ("Daybound", "Keyword(Daybound)"),
        (
            "If it's neither day nor night, it becomes day as this creature enters.",
            "Replace(would: Enter(what: [This]), does: [First([If("
            "cond: Not(AnyOf([Time(Day), Time(Night)])), then: [BecomeTime(Day)])])])",
        ),
        (
            "Whenever day becomes night or night becomes day, draw a card.",
            "Triggered(when: TimeChanges, body: (effects: [Draw(who: You)]))",
        ),
        (
            "When this creature enters, if it's night, you gain 2 life.",
            "Triggered(when: Moves(what: [This], to: Battlefield), only_if: Time(Night),"
            " body: (effects: [GainLife(who: You, amount: N(2))]))",
        ),
        (
            "When this creature dies, it becomes night.",
            "Triggered(when: Moves(what: [This], from: Battlefield, to: Graveyard),"
            " body: (effects: [BecomeTime(Night)]))",
        ),
        (
            "When this creature enters, airbend up to one other target creature or spell.",
            "Triggered(when: Moves(what: [This], to: Battlefield), body: (targets: [(what: ["
            "OneOf([AllOf([In(Battlefield), Type(Creature)]), AllOf([In(Stack), Spell])]), Other],"
            " min: N(0))], effects: [Act(act: Airbend, what: Target(0))]))",
        ),
        (
            "When this creature enters, earthbend 2.",
            "Triggered(when: Moves(what: [This], to: Battlefield), body: (targets: [(what: ["
            "Type(Land), ControlledBy(You)])],"
            " effects: [Act(act: Earthbend, what: Target(0), count: N(2))]))",
        ),
        (
            "Waterbend {3}, {T}: Goad target creature.",
            'Activated(cost: [Waterbend("{3}"), Tap], body: (targets: [(what: [Type(Creature)])],'
            " effects: [Lasting(what: Target(0), does: [Goaded], until: NextTurn(You))]))",
        ),
        (
            "When this creature dies, investigate twice.",
            "Triggered(when: Moves(what: [This], from: Battlefield, to: Graveyard),"
            " body: (effects: [Act(act: Investigate), Act(act: Investigate)]))",
        ),
    ],
)
def test_what_lines_mean(text: str, ron: str) -> None:
    assert abilities(card(text)) == written(ron)


def test_it_is_what_the_sentence_before_was_about() -> None:
    """Not the land: this is on Fearless Fledgling."""
    enters = "Whenever a land you control enters, "
    grow = "put a +1/+1 counter on this creature"
    [made] = abilities(card(f"{enters}{grow}. It gains flying until end of turn."))
    [_, lasting] = made["Triggered"]["body"]["effects"]
    assert lasting["Lasting"]["what"] == "This"
    # Without such a sentence, it is what the event was about.
    [made] = abilities(
        card("Whenever a creature you control attacks, it gains flying until end of turn.")
    )
    [lasting] = made["Triggered"]["body"]["effects"]
    assert lasting["Lasting"]["what"] == "Triggering"
    # Within one sentence it could be either, and so it could after both were mentioned.
    for rest in (
        f"{grow} and it gains flying until end of turn.",
        "this creature deals 1 damage to it. It gains flying until end of turn.",
    ):
        with pytest.raises(Refused):
            PARSER.card(card("Whenever a creature you control attacks, " + rest))


def test_attackers_that_are_gone_count() -> None:
    [change, _] = abilities(
        card("This spell costs {1} less to cast for each creature that attacked this turn.\nMenace")
    )
    assert change["CostChange"]["times"] == {"AttackedWith": "Players"}


def test_all_that_happens_instead() -> None:
    """The second part as well: this is on Rancid Earth."""
    cond = "If you control a creature, instead destroy that land and you gain 1 life."
    spell = (
        "Spell(targets: [(what: [Type(Land)])], effects: [If(cond: Exists([Type(Creature),"
        " ControlledBy(You)]), then: [Destroy(Target(0)), GainLife(who: You, amount: N(1))],"
        " or_else: [Destroy(Target(0))])])"
    )
    assert abilities(card(f"Destroy target land. {cond}", "Sorcery")) == written(spell)
    # Not if it begins with something else.
    with pytest.raises(Refused):
        PARSER.card(card(f"Draw a card. {cond}", "Sorcery"))


@pytest.mark.parametrize(
    "text",
    [
        "Flying\nWhenever this creature attacks, juggle.",
        # All of a line, not its beginning.
        "When this creature enters, draw a card. You can't cast spells this turn.",
        # What "it" is.
        "When this creature enters, put a +1/+1 counter on target creature. It gains haste until end of turn.",
        "Sacrifice a creature: You gain life equal to its toughness.",
        "When this creature enters, exile target creature. Untap it.",
        "When this creature enters, airbend target creature. Untap it.",
        # Other than the target, or than this?
        "When this creature enters, target creature gets +1/+1 until end of turn for each other creature you control.",
        # Is the creature tapped, too?
        "When this creature enters, destroy target tapped artifact or creature.",
        "Whenever a creature enters, put X +1/+1 counters on this creature.",
        "Kicker {2}",
        # Otherwise what?
        "{T}: If it's night, it becomes day. Otherwise, it becomes night.",
        # That player's last turn, not the turn before this one.
        "At the beginning of each upkeep, if a player attacked you during their last turn, draw a card.",
    ],
)
def test_refusing_what_is_unclear(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text))


def test_refusing_other_kinds_of_cards() -> None:
    for c in (
        card("", power="*"),
        card("", layout="transform"),
        card("I — Draw a card.", "Enchantment — Saga"),
        card("", "Creature — Juggler"),
        card("Draw a card.", "Sorcery", mana_cost="{X}{U}"),
    ):
        with pytest.raises(Refused):
            PARSER.card(c)


@pytest.fixture
def texts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Texts:
    monkeypatch.setattr(library, "PATH", tmp_path / "library.ron")
    cards = [
        card("Flying", name="Test Flier"),
        card("Whenever this creature attacks, juggle.", name="Test Juggler"),
        card(
            "Test Bolt deals 3 damage to any target.", "Instant", name="Test Bolt", mana_cost="{R}"
        ),
    ]
    kept = tmp_path / "oracle.json"
    kept.write_text(
        json.dumps({"texts": {"Test Flier": "Flying"}, "printed": {c["name"]: c for c in cards}})
    )
    return Texts(kept)


def test_playing_cards_made_from_their_text(texts: Texts) -> None:
    app = App(texts)
    out = app.handle("new", {"deck": "4 test juggler\n4 Test Flier\n4 No Such Card\n40 Forest"})
    assert set(out["missing"]) == {"test juggler", "No Such Card"}
    assert "juggle" in out["why"]["test juggler"]
    assert out["why"]["No Such Card"] == "no card has this name"
    assert "Test Juggler" not in mtg_sim.card_names()

    out = app.handle("new", {"deck": "30 Test Bolt\n30 Mountain"})
    assert out["translated"] == ["Test Bolt"] and out["game"]
    s = Session(read("30 Test Bolt\n30 Mountain"), seed=1)
    for wanted in ("No", "Play Mountain", "Cast Test Bolt", "Choose the opponent"):
        options = [o["text"] for o in s.view(0)["question"]["options"]]
        s.pick(0, options.index(wanted))
    while s.view(0)["players"][1]["life"] == 20:
        s.pick(0, [o["text"] for o in s.view(0)["question"]["options"]].index("Pass"))
    assert s.view(0)["players"][1]["life"] == 17
    # A deck without any says nothing about them.
    assert app.handle("new", {"deck": "60 Forest"})["translated"] == []


def faces(layout: str, *parts: dict[str, object]) -> dict[str, object]:
    name = " // ".join(str(p["name"]) for p in parts)
    return {"name": name, "layout": layout, "card_faces": list(parts), "type_line": ""}


def test_cards_with_two_faces() -> None:
    front = card("{2}: Transform this creature.", name="Test Front")
    back = card("Flying", name="Test Back") | {"mana_cost": "", "color_indicator": ["U"]}
    [made] = json.loads(_native.read_cards(f"[{PARSER.card(faces('transform', front, back))}]"))
    assert made["name"] == "Test Front" and made["other"]["Back"]["name"] == "Test Back"
    assert made["other"]["Back"]["color_indicator"] == ["Blue"]
    with pytest.raises(Refused):
        PARSER.card(faces("transform", front, back | {"oracle_text": "Something else."}))


def test_prototype_cards() -> None:
    text = "Prototype {2}{R} — 3/2 (You may cast this spell with different mana cost.)\nHaste"
    c = card(text, "Artifact Creature — Bear", layout="prototype", power="6", toughness="4")
    [found] = json.loads(_native.read_cards(f"[{PARSER.card(c)}]"))
    ron = (
        '(name: "Test Card", mana_cost: "{1}{G}", types: [Artifact, Creature], subtypes: ["Bear"],'
    )
    ron += " power: 6, toughness: 4, abilities: [Keyword(Haste)],"
    ron += ' other: Prototype(mana_cost: "{2}{R}", power: 3, toughness: 2))'
    assert found == json.loads(_native.read_cards(f"[{ron}]"))[0]


def test_looking_for_cards() -> None:
    start = "When this creature enters, look at the top four cards of your library. "
    end = " Put the rest on the bottom of your library in a random order."
    found = "You may reveal an artifact card from among them and put it into your hand."
    assert "random" in str(abilities(card(start + found + end)))
    abilities(card(start + "Put up to two land cards from among them onto the battlefield." + end))
    # It isn't said what happens if there is none.
    with pytest.raises(Refused):
        PARSER.card(card(start + "Put a land card from among them onto the battlefield." + end))


def test_drafts_leave_open_only_what_is_not_understood() -> None:
    odd = "Whenever this creature sneezes, draw a card."
    draft = PARSER.draft(card(f"Flying\n{odd}"))
    assert "[Keyword(Flying), TODO1]" in draft.ron
    assert [line for line, _ in draft.holes] == ["Whenever ~ sneezes, draw a card."]
    # Only drafts have holes.
    with pytest.raises(Refused):
        PARSER.card(card(odd))


def test_blocked_cards_are_not_tried(texts: Texts, monkeypatch: pytest.MonkeyPatch) -> None:
    texts.cards["Test Blocked"] = card("Flying", name="Test Blocked")
    monkeypatch.setattr(translate, "blocked", lambda: {"Test Blocked": "wings"})
    why = translate.add(["Test Blocked"], texts)
    assert why == {"Test Blocked": "the engine can't do this yet: wings"}


def test_comparing_with_the_printed_card(texts: Texts) -> None:
    book, printed = Book(texts), texts.cards["Test Flier"]
    [ours] = json.loads(_native.read_cards(f"[{PARSER.card(printed)}]"))
    assert book.wrong_frame(ours, printed) == []
    assert book.wrong_frame(ours | {"power": 3}, printed) == ["power is 2 on the card, not 3"]


def test_the_most_similar_examples() -> None:
    examples = Similar([("Draw a card.", "a"), ("Destroy target land.", "b"), ("Scry 2.", "c")])
    assert examples.to("Destroy target land and draw", 1) == ["b"]


def test_cards_are_kept_for_good(tmp_path: Path) -> None:
    kept = tmp_path / "library.ron"
    one, two = 'Test Kept "Quoted"', "Test Also Kept"
    library.keep({one: PARSER.card(card("Flying", name=one))}, kept)
    library.keep({two: PARSER.card(card("Reach", name=two))}, kept)
    found = library.read(kept)
    assert list(found) == [two, one]


def test_loading_what_was_kept(tmp_path: Path) -> None:
    lines = [
        PARSER.card(card("Flying", name="Test Loaded")),
        '(name: "Test Of Old", types: [Land], no_longer_there: 1)',
        '(name: "Hill Giant", types: [Land])',
    ]
    kept = tmp_path / "library.ron"
    kept.write_text(library.HEADER + "[\n" + "".join(f"{x},\n" for x in lines) + "]\n")
    # One that can't be read any more doesn't take the others with it.
    with pytest.warns(UserWarning, match="Test Of Old"):
        library.load(kept)
    assert "Test Loaded" in mtg_sim.card_names() and "Test Loaded" in library.cards
    assert "Test Of Old" not in mtg_sim.card_names()
    # The engine's own version of a card stays.
    assert "Hill Giant" not in library.cards


def test_what_is_kept_can_still_be_read() -> None:
    """The format of cards may have changed since."""
    for name, ron in library.read(library.PATH).items():
        assert json.loads(_native.read_cards(f"[{ron}]"))[0]["name"] == name


def test_adding_cards_leaves_games_alone(texts: Texts) -> None:
    assert not translate.add(["Test Flier"], texts)
    deck = "30 Test Flier\n30 Forest"
    game = mtg_sim.Game([deck, deck], seed=3, first=0)
    before = game.observe(0)
    # All of a list or nothing, and no card twice.
    with pytest.raises(ValueError):
        _native.add_cards(
            '[(name: "Test New", types: [Land]), (name: "Test Flier", types: [Land])]'
        )
    assert "Test New" not in mtg_sim.card_names()
    _native.add_cards('[(name: "Test New", types: [Land])]')
    assert "Test New" in mtg_sim.card_names()
    assert game.observe(0) == before
    # From several threads at once.
    ts = [threading.Thread(target=mtg_sim.Game, args=([deck, deck],)) for _ in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
