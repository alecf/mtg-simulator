"""From what Claude writes about some cards to files in `mtg_sim/cards`, with every check on the way.

Claude writes as little as possible: only the lines that the parser doesn't understand, and tests::

    # Smuggler's Copter
    1: Triggered(when: ..., body: ...)
    - it loots
    me: Smuggler's Copter
    ...

    # Another Card
    needs: what the engine or its format has no way to say
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mtg_cards import Parser, Refused
from mtg_cards.parse import NUMBERS, all_subtypes
from mtg_sim import _native, library
from mtg_sim.library import Written

from . import examine, script
from .oracle import Texts
from .translate import engine_name

Json = Any


def text_hash(card: Json) -> str:
    """Stands for all that is printed on a card, to notice when that changes."""
    keys = ("mana_cost", "type_line", "oracle_text", "power", "toughness", "loyalty")
    faces = [card, *card.get("card_faces", [])]
    said = json.dumps([[f.get(k) for k in keys] for f in faces])
    return hashlib.sha256(said.encode()).hexdigest()[:8]


@dataclass
class Draft:
    """A definition with `TODO1` and so on in it, and the lines that belong there."""

    ron: str
    holes: list[tuple[str, str]]

    def filled(self, fills: Sequence[str]) -> str:
        return re.sub(r"TODO(\d+)", lambda m: fills[int(m[1]) - 1], self.ron)


class Book:
    """The printed cards, and what the parser makes of them."""

    def __init__(self, texts: Texts) -> None:
        self.texts = texts
        self.parser = Parser(all_subtypes(texts.cards.values()))
        self.by_name: dict[str, Json] = {}
        for card in texts.cards.values():
            self.by_name.setdefault(engine_name(card).lower(), card)
        for n, card in texts.cards.items():
            self.by_name[n.lower()] = card

    def find(self, name: str) -> Json | None:
        return self.by_name.get(re.sub(r"\s*//?\s*", " // ", name.strip()).lower())

    def text(self, card: Json) -> str:
        return self.texts.of(card["name"]) or ""

    def draft(self, card: Json) -> Draft:
        """With "*" as it is written for `Defines`, which its text calls for. Raises Refused."""
        made = self.parser.draft(card)
        ron, holes = made.ron, []
        for i, (line, why) in enumerate(made.holes, 1):
            if m := re.fullmatch(r"(?:power|toughness|loyalty) (.+)", line):
                least = re.match(r"\d+", m[1])
                ron = ron.replace(f"TODO{i}", least[0] if least else "0", 1)
            else:
                holes.append((line, why))
                ron = re.sub(rf"TODO{i}\b", f"TODO{len(holes)}", ron)
        return Draft(ron, holes)

    def wrong_frame(self, ours: Json, card: Json) -> list[str]:
        """What differs from the printed card, apart from the abilities."""
        try:
            [theirs] = json.loads(_native.read_cards(f"[{self.draft(without_text(card)).ron}]"))
        except (Refused, ValueError):
            theirs = plain_frame(card)
        out = []
        for a, b in ((ours, theirs), (other(ours), other(theirs))):
            for k in sorted(b.keys() - {"abilities", "other"}):
                if a.get(k) != b.get(k):
                    out.append(f"{k} is {b.get(k)} on the card, not {a.get(k)}")
        return out


def plain_frame(card: Json) -> Json:
    """Name and cost of a kind of card that the parser doesn't know."""
    first = card.get("card_faces", [card])[0]
    return {"name": engine_name(card), "mana_cost": first.get("mana_cost") or None}


def without_text(card: dict[str, Any]) -> dict[str, Any]:
    out = card | {"oracle_text": ""}
    if "card_faces" in card:
        out["card_faces"] = [without_text(f) for f in card["card_faces"]]
    return out


def other(definition: dict[str, Any]) -> dict[str, Any]:
    found = definition.get("other") or {}
    return next((v for v in found.values() if isinstance(v, dict)), {})


# ---- Checks ----


def renamed(text: str, old: str, new: str) -> str:
    # Some planeswalkers are called like their own subtype, which stays.
    there = rf"""(?<![\w'-])(?<!subtypes: \[")(?<!Subtype\("){re.escape(old)}(?![\w-])"""
    return re.sub(there, new.replace("\\", r"\\"), text)


def failing(w: Written, ron: str, name: str) -> str | None:
    """The first test that fails with this definition, under another name."""
    _native.add_cards(f"[{renamed(ron, w.name, name)}]")
    for test in script.tests_in(renamed(w.tests, w.name, name)):
        if why := script.run(test):
            return why
    return None


def examined(w: Written, card: Json | None, book: Book) -> list[str]:
    """Everything that is wrong with a card, apart from random games. The card is added first."""
    if card is None:
        return ["no card has this name"]
    if w.text != text_hash(card):
        return ["its printed text has changed since: compare it, then `mtg-cards try` it again"]
    if w.needs:
        return []
    try:
        [ours] = json.loads(_native.read_cards(f"[{w.ron}]"))
    except ValueError as e:
        return [f"the definition can't be read: {e}"]
    out = book.wrong_frame(ours, card)
    spans, lines = open_parts(w, card, book)
    for (a, b), line in zip(spans, lines, strict=True):
        found = examine.lint(w.name, line, w.ron[a:b])
        out += [] if w.despite else found
    out += examine.dangling(w.ron)
    if w.origin:
        return out + from_origin(w, card, book)
    if w.name not in _native.names_of_all():
        try:
            _native.add_cards(f"[{w.ron}]")
        except ValueError as e:
            return [*out, str(e)]
    tests = script.tests_in(w.tests)
    if not tests:
        return [*out, "it has no tests"]
    failed = [why for t in tests if (why := script.run(t))]
    if failed or w.untested:
        return out + failed
    # Only what was written for this card. The parser's own parts have been tried on many.
    tag = f"{w.name} {hashlib.sha256(w.ron.encode()).hexdigest()[:4]}"
    if failing(w, w.ron, f"{tag}-0"):
        return [*out, "its tests fail if the card has another name"]
    for i, (what, ron, strict) in enumerate(examine.mutants(w.ron, spans), 1):
        if not strict:
            continue
        try:
            unnoticed = failing(w, ron, f"{tag}-{i}") is None
        except (ValueError, script.Wrong):
            continue
        if unnoticed:
            out.append(f"no test notices the card {what}")
    return out


def open_parts(w: Written, card: Json, book: Book) -> tuple[list[tuple[int, int]], list[str]]:
    """The parts of a definition that the parser doesn't make by itself, and their lines."""
    try:
        draft = book.draft(card)
        spans = examine.fills(draft.ron, w.ron, w.parts)
    except Refused:
        spans = None
    if spans is not None:
        return spans, [line for line, _ in draft.holes]
    return [(0, len(w.ron))], [book.text(card)]


def in_parts(
    check: Callable[[Sequence[Path]], dict[str, list[str]]], paths: Sequence[Path]
) -> dict[str, list[str]]:
    """The same as `check`, with several programs at the same time."""
    # One core is left for whoever sits at this computer.
    # Each holds the whole library, and other checks run beside this one.
    workers = max(1, (os.cpu_count() or 2) // 3)
    size = max(4, min(40, len(paths) // workers + 1))
    parts = [paths[i : i + size] for i in range(0, len(paths), size)]
    if len(parts) < 2:
        return check(paths)
    with ProcessPoolExecutor(workers) as pool:
        return {k: v for part in pool.map(check, parts) for k, v in part.items()}


def check_quickly(paths: Sequence[Path]) -> dict[str, list[str]]:
    """Whether cards still do what their tests say, after a change to something else. It needs no
    connection, and takes some milliseconds for each card."""
    out: dict[str, list[str]] = {}
    known = set(_native.names_of_all())
    for path in paths:
        content = path.read_text(encoding="utf-8")
        try:
            w = library.parse_card(content)
            # Those of a card that waits for the engine are for later.
            tests = script.tests_in(w.tests) if w.ron else []
            problems = [why for t in tests if (why := script.run(t))]
        except (ValueError, script.Wrong) as e:
            out[path.name] = [str(e)]
            continue
        if path != library.path_of(w.name, path.parent.parent) or str(w) != content:
            problems.append("the file has another name, or something else in it")
        if w.ron and w.name not in known:
            problems.append("it can't be loaded")
        if w.ron and not w.tests and not (w.origin and library.path_of(w.origin).exists()):
            problems.append("it has no tests")
        if problems:
            out[w.name] = problems
    return out


def check_files(paths: Sequence[Path]) -> dict[str, list[str]]:
    """Everything that can be found wrong with these files."""
    texts = Texts()
    texts.update()
    book = Book(texts)
    out: dict[str, list[str]] = {}
    playing = []
    for path in paths:
        try:
            w = library.parse_card(path.read_text(encoding="utf-8"))
        except ValueError as e:
            out[path.name] = [str(e)]
            continue
        problems = examined(w, book.find(w.name), book)
        if path != library.path_of(w.name, path.parent.parent):
            problems.append(f"the file should be {library.path_of(w.name).name}")
        if str(w) != path.read_text(encoding="utf-8"):
            problems.append("the file has something else in it, or in another order")
        if w.ron and w.name not in _native.names_of_all():
            problems.append("it can't be loaded")
        elif w.ron:
            playing.append(w.name)
        if problems:
            out[w.name] = problems
    if playing and (bad := examine.play(playing)):
        out[", ".join(playing)] = bad
    return out


# ---- What Claude writes ----


@dataclass
class Entry:
    name: str
    fills: dict[int, str] = field(default_factory=dict)
    whole: str = ""
    needs: str = ""
    #: The parts of the format that look like it have been looked at.
    sure: bool = False
    untested: str = ""
    despite: str = ""
    tests: list[str] = field(default_factory=list)


def entries(text: str) -> list[Entry]:
    out: list[Entry] = []
    last = 0
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("# "):
            out.append(Entry(line[2:].strip()))
            last = 0
            continue
        if not line or not out:
            continue
        e = out[-1]
        if e.tests or line.startswith("- "):
            e.tests += ["", line] if line.startswith("- ") and e.tests else [line]
        elif m := re.fullmatch(r"(\d+): (.+)", line):
            last = int(m[1])
            e.fills[last] = m[2]
        elif m := re.fullmatch(r"(needs|untested|despite)(!)?: (.+)", line):
            setattr(e, m[1], m[3])
            e.sure |= bool(m[2])
        elif line.startswith("(name:") or e.whole:
            e.whole = f"{e.whole} {line}".strip()
        elif last:
            e.fills[last] += " " + line
        else:
            raise ValueError(f"{e.name}: what is {line!r}?")
    return out


def counted(fills: Sequence[str]) -> tuple[int, ...]:
    parts = tuple(map(examine.count_of, fills))
    return parts if set(parts) - {1} else ()


def assemble(e: Entry, card: Json, book: Book) -> Written:
    name, text = engine_name(card), text_hash(card)
    if e.needs:
        return Written(name, text, needs=e.needs)
    ron = e.whole
    parts: tuple[int, ...] = ()
    if not ron:
        try:
            draft = book.draft(card)
        except Refused as r:
            raise ValueError(
                f"write all of it, `(name: ...)`, since there is no draft: {r}"
            ) from None
        wanted = set(range(1, len(draft.holes) + 1))
        if missing := wanted - e.fills.keys():
            raise ValueError(f"TODO{min(missing)} is missing: {draft.holes[min(missing) - 1][0]}")
        if extra := e.fills.keys() - wanted:
            raise ValueError(
                f"the draft has no TODO{min(extra)}: what is written there would be lost"
            )
        fills = [e.fills[i].strip().rstrip(",") for i in sorted(wanted)]
        ron, parts = draft.filled(fills), counted(fills)
    return Written(
        name,
        text,
        ron=ron,
        parts=parts,
        untested=e.untested,
        despite=e.despite,
        tests="\n".join(e.tests),
    )


def outdated(text: str, book: Book) -> list[Path]:
    """Files of cards that are written differently now. A running program can't replace a card."""
    out = []
    for e in entries(text):
        if (card := book.find(e.name)) and (path := library.path_of(engine_name(card))).exists():
            try:
                if str(assemble(e, card, book)) != path.read_text(encoding="utf-8"):
                    out.append(path)
            except ValueError:
                pass
    return out


def attempt(
    text: str,
    book: Book,
    like: Callable[[str], list[str]] | None = None,
    folder: Path | None = None,
) -> tuple[dict[str, list[str]], list[Written]]:
    """Problems by card, and the cards without any, which are now in their files."""
    problems: dict[str, list[str]] = {}
    good: list[Written] = []
    for e in entries(text):
        card = book.find(e.name)
        if card is None:
            problems[e.name] = ["no card has this name"]
            continue
        path = library.path_of(engine_name(card), folder)
        try:
            w = assemble(e, card, book)
            if engine_name(card) in _native.names_of_all() and not path.exists():
                raise ValueError("the engine has this card already")
            if path.exists() and path.read_text(encoding="utf-8") == str(w):
                continue  # Tried and fine.
            if w.needs and like and not e.sure:
                # Giving up on a card is for good, so not without a second look.
                problems[w.name] = [
                    "is it none of these? If so, write `needs!: ...`",
                    *like(w.needs),
                ]
            elif found := examined(w, card, book):
                problems[w.name] = found
            else:
                good.append(w)
        except ValueError as x:
            problems[e.name] = [str(x)]
    names = [w.name for w in good if w.ron]
    if names and (bad := examine.play(names, book.texts)):
        # Which of them it was.
        for name in names:
            if alone := examine.play([name], book.texts) or (bad if len(names) == 1 else []):
                problems[name] = alone
        if not problems.keys() & set(names):
            problems[", ".join(names)] = bad
            names = []
        good = [w for w in good if w.needs or (w.name in names and w.name not in problems)]
    save(good, folder)
    return problems, good


# ---- The same line on other cards ----

TOKEN = re.compile(
    r"(?:\{[^}TQE]+\})+|(?<![\w+/-])\d+(?![\w/])|\b(?:"
    + "|".join(w for w, n in NUMBERS.items() if n > 1)
    + r")\b"
)
#: These are about something elsewhere on the card.
LINKED = re.compile(r"\bLinked\(|\bLink\(|link: |\bStored\(|\bNoted\(|\bPaid\(|\bX\b")
LINKED_WORDS = re.compile(r"\bchosen\b|exiled with|this way|\bkick|\bX\b|noted|mode")


def skeleton(line: str) -> str:
    """A line without its numbers and costs."""
    return TOKEN.sub("#", line)


def value(token: str) -> str:
    return token if token.startswith("{") else str(NUMBERS.get(token, token))


def carried(line: str, fill: str, to: str) -> str | None:
    """What a line means that is the same as another one but for its numbers and costs. None if it
    can't be told which number in the definition is which."""
    if LINKED.search(fill) or LINKED_WORDS.search(line) or skeleton(line) != skeleton(to):
        return None
    if line == to:
        return fill
    old, new = [value(t) for t in TOKEN.findall(line)], [value(t) for t in TOKEN.findall(to)]
    if len(set(old)) < len(old):
        return None
    places = []
    for a, b in zip(old, new, strict=True):
        # `Target(1)` is not a number of the text.
        pattern = rf'"{re.escape(a)}"' if a.startswith("{") else rf"(?<![\w+-])(?<!Target\(){a}\b"
        found = list(re.finditer(pattern, fill))
        if len(found) != 1:
            return None
        places.append((found[0].span(), f'"{b}"' if a.startswith("{") else b))
    for (start, end), b in sorted(places, reverse=True):
        fill = fill[:start] + b + fill[end:]
    return fill


def lines_of(w: Written, book: Book) -> dict[str, str]:
    """What was written for the lines of a card that the parser doesn't understand."""
    card = book.find(w.name)
    if card is None or not w.ron:
        return {}
    spans, lines = open_parts(w, card, book)
    if spans == [(0, len(w.ron))]:
        return {}
    return {line: w.ron[a:b] for (a, b), line in zip(spans, lines, strict=True)}


def derived(
    card: Json, known: dict[str, list[tuple[str, str]]], book: Book
) -> tuple[str, tuple[int, ...]] | None:
    """A card all of whose open lines are known from others."""
    cost = str(card.get("mana_cost", "")) + "".join(
        f.get("mana_cost", "") for f in card.get("card_faces", [])
    )
    if "X" in cost:
        return None
    try:
        draft = book.draft(card)
    except Refused:
        return None
    fills: list[str] = []
    for line, _ in draft.holes:
        found = {f for a, fill in known.get(skeleton(line), []) if (f := carried(a, fill, line))}
        if len(found) != 1:
            return None
        fills += found
    ron = draft.filled(fills)
    return (ron, counted(fills)) if fills and not examine.dangling(ron) else None


def spread(new: Iterable[Written], cards: Iterable[Json], book: Book) -> list[Written]:
    """Other cards that need nothing more than the lines of these ones."""
    out: list[Written] = []
    for w in new:
        known: dict[str, list[tuple[str, str]]] = {}
        for line, fill in lines_of(w, book).items():
            known.setdefault(skeleton(line), []).append((line, fill))
        if not known:
            continue
        for card in cards:
            name = engine_name(card)
            if (
                name == w.name
                or not any(skeleton(x) in known for x in book_lines(card, book))
                or any(name == o.name for o in out)
            ):
                continue
            if found := derived(card, known, book):
                ron, parts = found
                made = Written(name, text_hash(card), ron=ron, parts=parts, origin=w.name)
                if not examined(made, card, book):
                    _native.add_cards(f"[{ron}]")
                    out.append(made)
    names = [w.name for w in out]
    for i in range(0, len(names), 20):
        if examine.play(names[i : i + 20], book.texts):
            bad = {n for n in names[i : i + 20] if examine.play([n], book.texts)}
            out = [w for w in out if w.name not in bad]
    return out


def book_lines(card: Json, book: Book) -> list[str]:
    """As they are in drafts: a spell says all in one, so also that."""
    out: list[str] = []
    for face in card.get("card_faces", [card]):
        text = book.parser.clean(face)
        out += [*text.split("\n"), text]
    return out


def from_origin(w: Written, card: Json, book: Book) -> list[str]:
    path = library.path_of(w.origin)
    if not path.exists():
        return [f"it is made from {w.origin}, which isn't there"]
    origin = library.parse_card(path.read_text(encoding="utf-8"))
    if origin.origin:
        return [f"{w.origin} is itself made from another card"]
    known: dict[str, list[tuple[str, str]]] = {}
    for line, fill in lines_of(origin, book).items():
        known.setdefault(skeleton(line), []).append((line, fill))
    if derived(card, known, book) != (w.ron, w.parts):
        return [f"it isn't what {w.origin} gives"]
    return []


def save(cards: Iterable[Written], folder: Path | None = None) -> None:
    for w in cards:
        path = library.path_of(w.name, folder)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(w), encoding="utf-8")
