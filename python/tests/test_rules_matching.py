"""The shortcuts of the parser have to come to the same as doing without them."""

import re
from typing import Any

import pytest

import mtg_cards.parse as parse
from mtg_cards import Parser, Refused
from mtg_cards.matching import Finder, needed, replace_name
from mtg_cards.parse import Text

FINDERS: list[Finder[Any]] = [
    parse.FITTING, parse.KEYWORDS_FITTING, parse.LINES_FITTING, parse.SUFFIXES_FITTING,
]  # fmt: skip


SAID = [
    "Destroy target creature", "~ deals 3 damage to any target", "gets +1/+1 until end of turn",
    "creatures you control gain flying and get +2/+2 until end of turn", "you gain 3 life",
    "create two 1/1 white Soldier creature tokens with flying", "Devour artifact 2", "craft with artifact {3}",
    "creature with power 3 or less", "creature you control with a +1/+1 counter on it",
    "each opponent loses 2 life", "Draw a card", "target player discards two cards at random",
    "Return target creature card from your graveyard to your hand", "you may sacrifice another creature",
    "Max speed — ~ has flying.", "Exile target nonland permanent", "Overload {3}{U}", "CREATURE YOU CONTROL",
]  # fmt: skip


def test_no_pattern_that_fits_is_left_out() -> None:
    some = [*SAID, *(s[:1].lower() + s[1:] for s in SAID)]
    fitted = 0
    for finder in [*FINDERS, *(Finder(rules) for rules in parse.MORE.values())]:
        for text in some:
            found = [m.re.pattern for m, _ in finder.fits(text)]
            patterns = [finder.compiled(pattern) for pattern, _ in finder.rules]
            assert found == [p.pattern for p in patterns if p.fullmatch(text)], text
            fitted += len(found)
    assert fitted > 30


@pytest.mark.parametrize(
    ("pattern", "words"),
    [
        (r"(.+) deals (\d+) damage to (.+)", [[{"deals", "damage", "to"}]]),
        (r"draws? a card", [[{"draw", "a", "card"}, {"draws", "a", "card"}]]),
        (r"(.+)s you control", [[{"you", "control"}]]),  # "Creatures".
        (r"non(.+) card", [[{"card"}]]),
        (r"(?:(.+) )?tokens?", [[{"token"}, {"tokens"}] * 2]),
        (r"un(?:tap|do) it", [[{"untap", "it"}, {"undo", "it"}]]),
        (r"(?=.*\bgets\b)(.+)", [[{"gets"}]]),
        (r"(.+)\b(its|their)\b(.+)", [[{"its"}, {"their"}]]),
        (r"(?!gets)(.+)", []),
        (r"[a-z]+ it", [[{"it"}]]),
        (r".*", []),
    ],
)
def test_what_a_pattern_needs(pattern: str, words: list[list[set[str]]]) -> None:
    assert needed(re.compile(pattern)) == words


def test_rules_can_be_added_later() -> None:
    rules = [(re.compile("one (.+)"), 1)]
    finder = Finder(rules)
    assert [n for _, n in finder.fits("one two")] == [1]
    rules.append((re.compile("(.+) two"), 2))
    assert [n for _, n in finder.fits("one two")] == [1, 2]


def test_a_name_within_words_or_quotes() -> None:
    text = 'Fog, Foggy, un-Fog and Fog has "Fog", 6" Fog'
    assert replace_name(text, "Fog", "~") == '~, Foggy, un-Fog and ~ has "Fog", 6" ~'
    assert replace_name('Henzie "Toolbox" Torre dies', 'Henzie "Toolbox" Torre', "~") == "~ dies"


def test_what_is_remembered_depends_on_what_was_read_before() -> None:
    parser = Parser(["Elf"])
    before = Text(parser)
    with pytest.raises(Refused):
        before.effects("Destroy it.")
    after = Text(parser, it="Triggering")
    assert after.effects("Destroy it.") == ["Destroy(Triggering)"]
    for _ in range(2):  # The second time, targets have to be there as well.
        t = Text(parser)
        assert t.effects("Destroy target creature.") == ["Destroy(Target(0))"]
        assert t.targets == ["(what: [Type(Creature)])"]
        t.targets.append("changed")


def test_what_is_remembered_depends_on_the_card() -> None:
    parser = Parser([])
    for name in ("Fog", "Shock", "Fog"):
        parser.name = name
        cost, _ = Text(parser).cost("Discard another card named ~")
        assert cost == [f'Discard(what: [Named("{name}")])']

    asked: list[str] = []

    def about_it(t: Text, m: re.Match[str]) -> list[str]:
        asked.append(t.cards.about)
        return [t.cards.about]

    pattern = "say what it is about"
    parse.rule(pattern)(about_it)
    try:
        for text in ("one", "one", "two", "one"):
            parser.about = text
            assert Text(parser).effects(pattern + ".") == [text]
    finally:
        parse.EFFECTS.pop()
    assert asked == ["one", "two"]
