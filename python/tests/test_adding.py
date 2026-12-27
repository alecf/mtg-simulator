"""Cards that Claude writes: the language of their tests, what finds mistakes in them, and their files."""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from mtg_playtest import batch, cards, examine, pool, script
from mtg_playtest.batch import Book, attempt, carried, entries, text_hash
from mtg_playtest.oracle import Texts
from mtg_sim import _native, library


def outcome(lines: str) -> str | None:
    [test] = script.tests_in("- it\n" + lines)
    return script.run(test)


# ---- The language of tests ----


def test_who_can_block_and_how_many_targets() -> None:
    menace = "me: Boggart Brute\nopp: Hill Giant; Serra Angel\n"
    assert outcome(menace + "attack Boggart Brute | Hill Giant blocks Boggart Brute")
    flying = "me: Serra Angel\nopp: Hill Giant; Wind Drake\nattack Serra Angel | "
    assert outcome(flying + "Hill Giant cant block Serra Angel\n= opp life 16") is None
    assert "can block" in (outcome(flying + "Wind Drake cant block Serra Angel") or "")
    shock = "me hand: Shock\n= cast Shock targets me; opp "
    assert outcome(shock + "(1 to 1)") is None
    assert outcome(shock + "(0 to 1)")


@pytest.mark.parametrize(
    "lines",
    [
        # Targets, damage, and an answer that is a number.
        "me hand: Shock\nopp: Hill Giant\n= cast Shock targets me; opp; Hill Giant\n"
        "cast Shock -> Hill Giant\n= Hill Giant damage 2\n= me graveyard Shock\n= me untapped 19",
        "me hand: Blaze\ncast Blaze -> 3; opp\n= opp life 17",
        "me hand: Cryptic Command\nopp: Hill Giant\ncast Cryptic Command -> mode 2; mode 4; Hill Giant\n"
        "= opp hand Hill Giant\n= me hand Wastes\n= me library 29",
        # Something in response.
        "me hand: Shock\nopp hand: Counterspell\ncast Shock -> opp ...\nopp cast Counterspell -> Shock\n"
        "= opp life 20\n= me graveyard Shock",
        # Combat, with and without a block.
        "me: Hill Giant\nattack Hill Giant\n= opp life 17\n= Hill Giant tapped",
        "me: Hill Giant\nopp: Runeclaw Bear\nattack Hill Giant | Runeclaw Bear blocks Hill Giant\n"
        "= opp life 20\n= opp board none\n= Hill Giant damage 2",
        "me: Hill Giant (sick)\n= me cant attack Hill Giant",
        # What is known, the order of a library, and whose turn it is.
        "me: Goblin Guide\nopp library: Shock; Island\nattack Goblin Guide\n= me saw Shock\n= opp top Shock; Island",
        "me: Hill Giant (tapped)\nto my upkeep\n= Hill Giant untapped\n= Hill Giant 3/3\n= Hill Giant is Giant",
        "opp hand: Hill Giant\n= opp cant cast Hill Giant\nto opp main\n= opp can cast Hill Giant",
        "me: Hill Giant (+1/+1 2); Runeclaw Bear\n= Hill Giant 5/5\n= Hill Giant +1/+1 2\n= me board has Runeclaw Bear\n"
        "= me board lacks Shock",
        # Halves of a card, which is called by the first one.
        "me hand: Fire; Fire\n= me can cast Ice\ncast Ice -> opp's Hill Giant\n= me graveyard Fire\n"
        "= Hill Giant tapped".replace("me hand", "opp: Hill Giant\nme hand"),
        # Only a game with commanders knows what one is.
        "opp: Hill Giant (commander); Runeclaw Bear\nme hand: Slash the Ranks\ncast Slash the Ranks\n"
        "= opp board Hill Giant\n= opp life 20",
        # An attack that has to be made on the way.
        "opp: Hill Giant\nme hand: Disrupt Decorum\ncast Disrupt Decorum\n= Hill Giant is goaded\n"
        "to my upkeep\n= me life 17",
        # More than has to be chosen, of several.
        "me hand: Copy Enchantment\nopp: Glorious Anthem; Glorious Anthem; Leyline of Sanctity\n"
        "cast Copy Enchantment -> Leyline of Sanctity\n= me board Leyline of Sanctity",
        # Whom something can attack, and how many of its abilities can be activated.
        "me: Hill Giant\nopp: Jace Beleren\n= me can attack Hill Giant at Jace Beleren",
        "me: Jace Beleren\n= me can activate Jace Beleren #2\n= me cant activate Jace Beleren #3",
    ],
)
def test_what_a_test_can_say(lines: str) -> None:
    assert outcome(lines) is None


@pytest.mark.parametrize(
    ("lines", "why"),
    [
        ("me hand: Shock\ncast Shock -> opp\n= opp life 17", "it is 18"),
        ("me hand: Shock\ncast Shock -> opp; yes\n= opp life 18", "never asked for: yes"),
        ("me hand: Shock\ncast Shock -> Hill Giant\n= opp life 18", "never asked for: Hill Giant"),
        ("me: Hill Giant\ncast Hill Giant\n= opp life 18", "can't cast Hill Giant"),
        ("me: Jace Beleren\n= me cant activate Jace Beleren #2", "it can"),
        (
            "me: Hill Giant\nopp: Jace Beleren\n= me cant attack Hill Giant at Jace Beleren",
            "it can",
        ),
        ("me: Hill Gient\n= opp life 20", "there are Hill Giant"),
        ("me: Hill Giant\nattack Hill Giant", "it checks nothing"),
        ("me: Hill Giant\n= Hill Giant glows", "unknown"),
        ("me: Hill Giant\ndance\n= opp life 20", "unknown: dance"),
        # In the middle of a question nobody can do anything, which proves nothing about a card.
        ("me hand: Shock\nme graveyard: Shock\n= me hand none", "it is Shock"),
    ],
)
def test_a_test_that_is_wrong_says_so(lines: str, why: str) -> None:
    assert why in (outcome(lines) or "")


# ---- What finds mistakes ----


def test_words_that_are_forgotten() -> None:
    text = "Whenever ~ attacks, you may destroy target red creature an opponent controls."
    right = (
        "Triggered(when: Attacks(what: [This]), body: (targets: [(what: [Type(Creature), Color(Red),"
        " ControlledBy(Opponents)])], effects: [May(then: [Destroy(Target(0))])]))"
    )
    assert examine.lint("X", text, right) == []
    for word in ("targets", "Red", "Opponents", "May", "Creature"):
        assert examine.lint("X", text, right.replace(word, "Nothing")), word
    assert examine.dangling('Spell(effects: [Draw(who: Slot("it"))])')
    each = 'Rules(each: All([]), rules: [Replace(would: Damage(to: [Among(Slot("it"))]))])'
    assert not examine.dangling(each)
    assert examine.dangling("Spell(targets: [(what: [Player])], effects: [Draw(who: Target(1))])")
    assert not examine.dangling(
        "Spell(targets: [(what: [Player])], effects: [Draw(who: Target(0))])"
    )


def test_the_linter_accepts_the_library() -> None:
    """It would be ignored if it complained about what is right."""
    wrong = [n for n, ron in list(library.cards.items())[::7] if examine.dangling(ron)]
    assert wrong == []


def test_what_a_draft_leaves_open_is_found_again() -> None:
    draft = "abilities: [TODO1, Keyword(Flying), TODO2]"
    ron = 'abilities: [A(x: "a, b)"), B([1, 2]), Keyword(Flying), C(d: (1))]'
    spans = examine.fills(draft, ron, (2, 1))
    assert spans and [ron[a:b] for a, b in spans] == ['A(x: "a, b)"), B([1, 2])', "C(d: (1))"]
    assert examine.fills(draft, ron) is None


def test_every_part_is_left_out_once() -> None:
    ron = "abilities: [Keyword(Flying), Spell(only_if: TurnOf(You), effects: [Draw(who: You), Lose(N(2))])]"
    found = [r for _, r, strict in examine.mutants(ron, [(29, len(ron) - 1)]) if strict]
    assert any("Draw" not in r for r in found) and any("Lose" not in r for r in found)
    assert any("only_if" not in r for r in found) and any("N(3)" in r for r in found)
    # Not what the parser made.
    assert all("Keyword(Flying)" in r for r in found)


# ---- From one card to others ----


def test_the_same_line_with_other_numbers() -> None:
    line, fill = (
        "Discard three cards, then pay {2}{R}.",
        '[Discard(N(3)), Pay("{2}{R}"), To(Target(0))]',
    )
    assert carried(line, fill, line) == fill
    assert (
        carried(line, fill, "Discard five cards, then pay {W}.")
        == '[Discard(N(5)), Pay("{W}"), To(Target(0))]'
    )
    assert carried(line, fill, "Discard three cards, then pay {W} twice.") is None
    # Which of the two is which?
    assert carried("Draw 2, lose 2.", "[Draw(N(2)), Lose(N(2))]", "Draw 3, lose 2.") is None
    # About something else on the card.
    assert (
        carried("Return the exiled card.", '[Move(Linked("x"))]', "Return the exiled card.") is None
    )


# ---- Files, and all of it together ----


def printed(name: str, text: str, **more: Any) -> dict[str, Any]:
    return {
        "name": name, "layout": "normal", "mana_cost": "{1}{R}", "type_line": "Creature — Goblin",
        "power": "2", "toughness": "2", "oracle_text": text,
    } | more  # fmt: skip


@pytest.fixture
def book(tmp_path: Path) -> Book:
    sneeze = "Whenever this creature sneezes, it deals {} damage to each opponent."
    found = [
        printed("Adding One", "Haste\n" + sneeze.format(2)),
        printed("Adding Two", sneeze.format(3)),
        printed("Adding Three", "Flying"),
    ]
    kept = tmp_path / "oracle.json"
    kept.write_text(json.dumps({"texts": {c["name"]: c["oracle_text"] for c in found},
                                "printed": {c["name"]: c for c in found}}))  # fmt: skip
    return Book(Texts(kept))


ONE = """
# Adding One
1: Triggered(when: Attacks(what: [This]), body: (effects: [Damage(to: Opponents, amount: N(2))]))
- it hurts
me: Adding One
attack Adding One
= opp life 16
"""


@pytest.mark.parametrize(
    ("old", "new", "why"),
    [
        ("= opp life 16", "= me board Adding One", "no test notices"),
        ("= opp life 16", "= opp life 17", "it is 16"),
        ("1: Trig", "2: Trig", "TODO1 is missing"),
        ("amount: N(2)", "amount: N(3)", "it is 15"),
        ("1: Triggered(", "1: Trigered(", "can't be read"),
    ],
)
def test_nothing_wrong_is_kept(book: Book, tmp_path: Path, old: str, new: str, why: str) -> None:
    # A program can't replace a card, so each of these has another name.
    name = f"Wrong {why.title()}".replace("'", "")
    card = book.find("Adding One")
    assert card
    book.by_name[name.lower()] = card | {"name": name}
    problems, good = attempt(
        ONE.replace(old, new).replace("Adding One", name), book, folder=tmp_path
    )
    assert why in str(problems) and not good
    assert not list(library.files(tmp_path))


def test_good_cards_are_kept_and_give_others(book: Book, tmp_path: Path) -> None:
    folder = tmp_path / "cards"
    for c in (book.find("Adding One"), book.find("Adding Two")):
        assert c
        c["name"] = c["name"].replace("Adding", "Giving")
    fresh = Book(book.texts)
    fresh.by_name = {c["name"].lower(): c for c in book.texts.cards.values()}
    text = ONE.replace("Adding", "Giving")
    problems, good = attempt(text, fresh, folder=folder)
    assert not problems
    [path] = library.files(folder)
    assert path == folder / "gi" / "giving-one.card"
    assert library.parse_card(path.read_text()) == good[0]
    # The same line with another number.
    known = {batch.skeleton(k): [(k, v)] for k, v in batch.lines_of(good[0], fresh).items()}
    two = fresh.find("Giving Two")
    assert two
    made = batch.derived(two, known, fresh)
    assert made and "amount: N(3)" in made[0]
    # Once more changes nothing.
    assert attempt(text, fresh, folder=folder) == ({}, [])


def test_giving_up_needs_a_second_look(book: Book, tmp_path: Path) -> None:
    text = "# Adding Two\nneeds: noses"
    problems, good = attempt(text, book, lambda why: [f"like {why}"], tmp_path)
    assert "like noses" in problems["Adding Two"] and not good
    problems, [w] = attempt(text.replace("needs", "needs!"), book, lambda why: [], tmp_path)
    assert not problems and w.needs == "noses"
    assert library.definition_in(library.path_of("Adding Two", tmp_path)) is None


def test_a_word_that_is_missing_can_be_right(book: Book, tmp_path: Path) -> None:
    card = book.find("Adding One")
    assert card
    for name in ("Despite One", "Despite Two"):
        text = card["oracle_text"].replace("each opponent", "each opponent of a Goblin creature")
        book.by_name[name.lower()] = card | {"name": name, "oracle_text": text}
    problems, _ = attempt(ONE.replace("Adding One", "Despite One"), book, folder=tmp_path)
    assert '"creature"' in str(problems)
    answer = ONE.replace("Adding One\n1:", "Despite Two\ndespite: it is one itself\n1:")
    problems, [w] = attempt(answer.replace("Adding One", "Despite Two"), book, folder=tmp_path)
    assert not problems and w.despite == "it is one itself"


def test_reading_answers() -> None:
    [a, b] = entries(
        "# A, B // C\n1: X(\n  y)\n2: Z\n- t\nme: Q\n\n- u\n= opp life 1\n# D\nneeds: more"
    )
    assert (a.name, a.fills, b.needs) == ("A, B // C", {1: "X( y)", 2: "Z"}, "more")
    assert [t.title for t in script.tests_in("\n".join(a.tests))] == ["t", "u"]


def test_a_changed_text_is_noticed(book: Book) -> None:
    card = book.find("Adding Three")
    assert card
    w = library.Written("Adding Three", "00000000", ron="(name: 1)")
    assert "has changed since" in batch.examined(w, card, book)[0]
    assert text_hash(card) != text_hash(card | {"power": "3"})


def test_every_card_is_in_its_file() -> None:
    names = set(_native.names_of_all())
    for path in library.files():
        w = library.parse_card(path.read_text(encoding="utf-8"))
        assert path == library.path_of(w.name) and (w.needs or w.name in names)


def test_a_commit_with_only_the_cards(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-c", "user.name=T", "-c", "user.email=t@example.com", *args],
            cwd=tmp_path, check=True, capture_output=True, text=True,
        ).stdout.strip()  # fmt: skip

    git("init", "-q")
    (tmp_path / "engine").write_text("old")
    git("add", ".")
    git("commit", "-qm", "0")
    base = git("rev-parse", "HEAD")
    # Somebody is in the middle of something else.
    (tmp_path / "engine").write_text("new")
    git("add", "engine")
    (tmp_path / "one.card").write_text("card")
    (tmp_path / "target/cards").mkdir(parents=True)
    monkeypatch.setattr(cards, "ROOT", tmp_path)
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "T")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "t@example.com")
    commit = cards.commit_of(["one.card"], base, "Cards")
    assert git("diff", "--name-only", base, commit) == "one.card"
    assert git("diff", "--name-only", "--cached") == "engine"
    assert git("rev-parse", "HEAD") == base


def test_any_number_is_not_the_number_99() -> None:
    ron = '(name: "A", abilities: [Spell(targets: [(what: [Type(Land)], max: N(99))])])'
    done = [what for what, _, _ in examine.mutants(ron, [(0, len(ron))]) if "place of" in what]
    assert len(done) == 1 and done[0].startswith("N(1) ")


def test_the_library_leaves_out_what_was_written_by_hand(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Else there are two versions of a card, and a correction to one of them may change nothing."""
    path = tmp_path / "library.ron"
    by_hand = next(iter(library.written))
    library.write(
        {by_hand: library.written[by_hand], "Of the Parser": '(name: "Of the Parser")'}, path
    )
    monkeypatch.setattr(library, "PATH", path)
    pool.write({}, Texts())
    assert library.read(path).keys() == {"Of the Parser"}


def test_the_library_drops_what_the_parser_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It was understood wrongly before. What the parser wasn't asked about stays."""
    path, texts = tmp_path / "library.ron", Texts()
    texts.cards = {n: {"name": n, "layout": "normal"} for n in ("Wrong", "Right")}
    library.write({n: f'(name: "{n}")' for n in ("Wrong", "Right", "Unknown")}, path)
    monkeypatch.setattr(library, "PATH", path)
    right = '(name: "Right", mana_cost: "{1}")'
    pool.write({"Wrong": "!some words", "Right": right}, texts)
    assert library.read(path) == {"Right": right, "Unknown": '(name: "Unknown")'}


def test_the_library_leaves_out_what_waits_for_the_engine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The parser may think that it understands such a card, but somebody has found out better."""
    path, texts = tmp_path / "library.ron", Texts()
    texts.cards = {"Too Hard": {"name": "Too Hard", "layout": "normal"}}
    monkeypatch.setattr(library, "PATH", path)
    monkeypatch.setattr(library, "CARDS", tmp_path / "cards")
    file = library.path_of("Too Hard", tmp_path / "cards")
    file.parent.mkdir(parents=True)
    file.write_text("// Too Hard | f49c18ba\nneeds: something new\n", encoding="utf-8")
    pool.write({"Too Hard": '(name: "Too Hard")'}, texts)
    assert library.read(path) == {}
