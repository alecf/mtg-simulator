"""Where in a library a card goes: one real card for each place and each thing that is put there.

What is expected was written from the cards' Oracle text. Where a place is missing for a thing, no card says it.
"""

import re
from pathlib import Path

import pytest
from test_rules_choices import all_printed

import mtg_cards
from mtg_cards import Refused
from mtg_cards.tucking import shuffled_in, top_or_bottom, tuck

TOP, BOTTOM, ANYWHERE = "", ", bottom: true", ", bottom: true, random: true"
IT, HAND, YARD = 'Slot("it")', "[In(Hand), OwnedBy(You)]", "All([In(Graveyard), OwnedBy(You)])"
REST = 'Those(Slot("it"), [Not(Among(Slot("it 2")))])'


def moved(what: str, how: str) -> str:
    return f"Move(what: {what}, to: Library{how})"


def ordered(zone: str, n: str, what: str = IT) -> str:
    """Whoever puts them there says in which order."""
    return f'{zone}, min: {n}, max: {n}, ordered: true, slot: "it"), {moved(what, TOP)}'


CARDS = {
    # On top
    ("top", "target", "Uproot"): moved("Target(0)", TOP),
    ("top", "that card", "Undying Beast"): moved("Now(This)", TOP),
    ("top", "from a hand", "Prying Questions"): "Choose(who: Target(0), from: [In(Hand), "
    f'OwnedBy(Target(0))], slot: "it"), {moved(IT, TOP)}',
    ("top", "from a graveyard", "Reclaim"): moved("Target(0)", TOP),
    ("top", "itself", "Wayward Soul"): moved("This", TOP),
    ("top", "a countered spell", "Memory Lapse"): "CounterTo(what: Target(0), to: Library)",
    # On top in any order
    ("top, any order", "targets", "Misinformation"): ordered(
        "Choose(from: [In(Graveyard), Among(Target(0))]", "Count(Target(0))"
    ),
    ("top, any order", "from a hand", "Brainsurge"): ordered(f"Choose(from: {HAND}", "N(2)"),
    ("top, any order", "from a graveyard", "Stillness in Motion"): ordered(
        "Choose(from: [In(Graveyard), OwnedBy(You)]", "N(5)"
    ),
    # They never leave the library.
    ("back in any order", "those cards", "Index"): "min: Count(Slot(\"it\")), max: Count(Slot(\"it\")), "
    'ordered: true, slot: "it 2"), Arrange(Slot("it 2"))',
    # On the bottom
    ("bottom", "target", "Mystic Repeal"): moved("Target(0)", BOTTOM),
    ("bottom", "that card", "Lurking Predators"): f"May(then: [{moved(IT, BOTTOM)}])",
    ("bottom", "the rest", "Sleight of Hand"): moved(REST, BOTTOM),
    ("bottom", "from a hand", "Amass the Components"): f'from: {HAND}, slot: "it"), {moved(IT, BOTTOM)}',
    ("bottom", "from a graveyard", "Soldevi Digger"): moved(
        "All([In(Graveyard), OwnedBy(You), Topmost([])])", BOTTOM
    ),
    ("bottom", "itself", "Seasons Past"): moved("This", BOTTOM),
    ("bottom", "all permanents of a kind", "Hallowed Burial"): moved("All([Type(Creature)])", BOTTOM),
    ("bottom", "a countered spell", "Spell Crumple"): "CounterTo(what: Target(0), to: Library, bottom: true)",
    ("bottom, any order", "the rest", "Impulse"): moved(REST, BOTTOM),
    ("bottom, any order", "a hand", "Mindmoil"): f"Move(what: All({HAND}), to: Library, bottom: true, slot: ",
    ("bottom, any order", "from a graveyard", "Bow of Nylea"): moved("Target(0)", BOTTOM),
    ("bottom, random order", "the rest", "Shimmer of Possibility"): moved(REST, ANYWHERE),
    ("bottom, random order", "a graveyard", "Endurance"): moved(
        "All([In(Graveyard), OwnedBy(Target(0))])", ANYWHERE
    ),
    # So many from the top
    ("second from the top", "target", "Chronostutter"): moved("Target(0)", ", nth: 2"),
    ("third from the top", "that card", "Long-Term Plans"): moved(IT, ", nth: 3"),
    ("third from the top", "itself", "Enigma Sphinx"): moved("Now(This)", ", nth: 3"),
    ("beneath the top X", "target", "Unexpectedly Absent"): moved("Target(0)", ", beneath: X"),
    ("beneath as many as were rolled", "target", "Underdark Rift"): moved(
        "Target(0)", ', beneath: Stored("roll")'
    ),
    # Whichever somebody chooses
    ("top or bottom, you choose", "target", "Not Forgotten"): f"May(then: [{moved('Target(0)', TOP)}], "
    f"or_else: [{moved('Target(0)', BOTTOM)}])",
    ("top or bottom, its owner chooses", "target", "Misleading Motes"): "May(who: Owner(Target(0)), "
    f"then: [{moved('Target(0)', TOP)}], or_else: [{moved('Target(0)', BOTTOM)}])",
    ("second from the top or bottom", "target", "Lost Days"): "May(who: Owner(Target(0)), "
    f"then: [{moved('Target(0)', ', nth: 2')}], or_else: [{moved('Target(0)', BOTTOM)}])",
    ("top or bottom, you choose", "a countered spell", "Hinder"): "May(then: [CounterTo(what: Target(0), "
    "to: Library)], or_else: [CounterTo(what: Target(0), to: Library, bottom: true)])",
    # Shuffled in, by whoever the library belongs to
    ("shuffled in", "target", "Rishadan Pawnshop"): f"{moved('Target(0)', TOP)}, Shuffle(who: Owner(Target(0)))",
    ("shuffled in", "the rest", "Worldpurge"): moved('All([In(Hand), Not(Among(Slot("it")))])', TOP)
    + ", Shuffle(who: Players)",
    ("shuffled in", "a hand and a graveyard", "Timetwister"): moved(
        "Each([All([In(Hand)]), All([In(Graveyard)])])", TOP
    )
    + ", Shuffle(who: Players)",
    ("shuffled in", "a graveyard", "Feldon's Cane"): f"{moved(YARD, TOP)}, Shuffle()",
    ("shuffled in", "itself", "Cerulean Sphinx"): f"{moved('This', TOP)}, Shuffle(who: Owner(This))",
    ("shuffled in", "all permanents", "Warp World"): moved('Slot("old")', TOP) + ", Shuffle(who: Players)",
}  # fmt: skip


@pytest.mark.parametrize(("place", "thing", "name"), CARDS)
def test_where_it_goes(place: str, thing: str, name: str) -> None:
    cards, parser = all_printed()
    assert CARDS[place, thing, name] in parser.card(cards[name])


def test_only_one_place_writes_it() -> None:
    """Rules say where a card goes in the words of the card: `tuck(IT, "on the bottom of your library")`."""
    here = Path(mtg_cards.__file__).parent
    found = {
        str(f.relative_to(here)): len(re.findall(r"to: Library(?!\\)", text))
        for f in here.rglob("*.py")
        if "to: Library" in (text := f.read_text())
    }
    # `library` only looks for it, with an escaped bracket, in what was written before.
    assert [f for f, n in found.items() if n and f != "tucking.py"] == []


def test_words_that_are_not_known() -> None:
    for words in ("on the side of your library", "into your library ninth from the top", "into your hand",
                  "on the bottom of your library, tapped", "on your choice of the top or bottom of your library"):  # fmt: skip
        with pytest.raises(Refused):
            tuck("This", words)
    with pytest.raises(Refused):  # The engine can't put a countered spell there.
        tuck("Target(0)", "into its owner's library second from the top", act="CounterTo")


def test_the_same_by_hand() -> None:
    assert tuck("This", "on the bottom of its owner's library") == moved("This", BOTTOM)
    assert tuck("This", "into your library third from the top") == moved("This", ", nth: 3")
    assert shuffled_in("This") == [moved("This", TOP), "Shuffle()"]
    assert top_or_bottom("This", nth=2).startswith(f"May(then: [{moved('This', ', nth: 2')}], ")
