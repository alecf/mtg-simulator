"""`mtg-cards`: what it takes to write the cards that the parser refuses, in as few words as possible.

mtg-cards brief DECK.txt       for each such card of a deck: a draft, what is open, and examples
mtg-cards brief "Goblin Guide" "Fire // Ice"
mtg-cards check                compare what was written with what is printed on the cards
mtg-cards coverage             try the parser on every card there is
mtg-cards import               add every card that it understands to the library, for good
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from mtg_cards import Parser, Refused
from mtg_cards.parse import all_subtypes
from mtg_sim import _native, library

from .decks import read
from .oracle import Texts
from .translate import add, engine_name, make
from .translate import main as coverage

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "crates/cards/data"
#: Where cards for playing are written by hand.
WRITTEN = DATA / "written.ron"


def words(text: str) -> set[str]:
    """The words, and each two next to each other."""
    w = re.findall(r"[a-z]+|[+-]\d|\{t\}", text.lower())
    return {*w, *(f"{a} {b}" for a, b in zip(w, w[1:], strict=False))}


class Similar:
    """Finds the examples whose text is most like another."""

    def __init__(self, examples: Iterable[tuple[str, str]]) -> None:
        self.all = [(words(text), text, shown) for text, shown in examples]
        self.seen = Counter(w for ws, _, _ in self.all for w in ws)

    def to(self, text: str, n: int) -> list[str]:
        wanted = words(text)

        def score(ws: set[str]) -> float:
            rare = sum(math.log(len(self.all) / self.seen[w]) for w in ws & wanted)
            return rare / math.sqrt(len(ws) + 4)

        best = sorted(self.all, key=lambda e: -score(e[0]))[:n]
        return [shown for ws, _, shown in best if score(ws) > 1]


def format_rows() -> list[tuple[str, str]]:
    """The tables of CARD_FORMAT.md: a wording, and how to write it."""
    out = []
    for line in (ROOT / "docs/CARD_FORMAT.md").read_text(encoding="utf-8").splitlines():
        cells = line.strip().strip("|").split(" | ", 1)
        if line.lstrip().startswith("| ") and len(cells) == 2 and "`" in cells[1]:
            out.append((cells[0], f"{cells[0].strip()} => {cells[1].strip()}"))
    return out


def definitions() -> dict[str, str]:
    """What was written by hand, each on one line."""
    out = {}
    for path in sorted(DATA.glob("*.ron")):
        text = re.sub(r"^\s*//.*\n", "", path.read_text(encoding="utf-8"), flags=re.M)
        for part in re.split(r"\n    (?=\(name: )", text)[1:]:
            ron = re.sub(r"\s+", " ", part).removesuffix(" ]").strip().rstrip(",")
            if m := re.match(r'\(name: "([^"]+)"', ron):
                out[m[1]] = ron
    return out


def common(reason: str, texts: Texts) -> int:
    """How many cards have this wording, whatever the numbers in it."""
    if not (m := re.search(r"(?:clause|static) (['\"])(.+)\1$", reason)):
        return 0
    # Up to a colon or a dash it may be about this card only.
    pattern = re.escape(m[2].rstrip("."))
    pattern = re.sub(r"\d+", r"\\d+", pattern).replace(re.escape("~"), "[^.\n]{2,40}?")
    find = re.compile(pattern, re.IGNORECASE)
    return sum(bool(find.search(t)) for n in texts.cards if (t := texts.of(n)))


def brief(names: list[str], texts: Texts) -> None:
    new, why = make(names, texts)
    if new:
        print(f"The parser makes {len(new)} of these by itself, when a deck with them is played.")
    by_name = {}
    for n, card in texts.cards.items():
        by_name[n.lower()] = by_name[engine_name(card).lower()] = card
    parser = Parser(all_subtypes(texts.cards.values()))
    own = definitions()
    rows = Similar(format_rows())
    done = Similar(
        (line, ron)
        for name, ron in own.items()
        if len(ron) < 700
        for line in (texts.of(name) or "").split("\n")
    )
    shown: set[str] = set()
    for name, reason in why.items():
        print(f"\n## {name}")
        if not reason.startswith("not understood"):
            print(reason)
            continue
        card = by_name[re.sub(r"\s*//?\s*", " // ", name).lower()]
        try:
            draft = parser.draft(card)
        except Refused as e:
            print(f"No draft ({e}).\n{card['type_line']}\n{texts.of(card['name'])}")
            continue
        print(draft.ron)
        for i, (line, hole) in enumerate(draft.holes, 1):
            print(f"TODO{i}: {line}")
            if (count := common(hole, texts)) > 5:
                print(f"  {hole} is on {count} cards: teach the parser")
            for like in [*rows.to(line, 3), *done.to(line, 2)]:
                if like not in shown:
                    shown.add(like)
                    print(f"  ~ {like}")


def check(texts: Texts, path: Path = WRITTEN) -> list[str]:
    """What differs from the printed cards, apart from the abilities."""
    parser = Parser(all_subtypes(texts.cards.values()))
    printed = {engine_name(c): c for c in texts.cards.values()}
    problems = []
    for ours in json.loads(_native.read_cards(path.read_text(encoding="utf-8"))):
        card = printed.get(ours["name"])
        if card is None:
            problems.append(f"{ours['name']}: no card has this name")
            continue
        silent = without_text(card)
        try:
            [theirs] = json.loads(_native.read_cards(f"[{parser.draft(silent).ron}]"))
        except (Refused, ValueError) as e:
            problems.append(f"{ours['name']}: compare this one by eye ({e})")
            continue
        for a, b in ((ours, theirs), (other(ours), other(theirs))):
            problems += [
                f"{ours['name']}: {k} is {b.get(k)}, not {a.get(k)}"
                for k in sorted(a.keys() | b.keys() - {"abilities", "other"})
                if k not in ("abilities", "other") and a.get(k) != b.get(k)
            ]
    return problems


def without_text(card: dict[str, Any]) -> dict[str, Any]:
    out = card | {"oracle_text": ""}
    if "card_faces" in card:
        out["card_faces"] = [without_text(f) for f in card["card_faces"]]
    return out


def other(definition: dict[str, Any]) -> dict[str, Any]:
    found = definition.get("other") or {}
    return next((v for v in found.values() if isinstance(v, dict)), {})


def main() -> None:
    match sys.argv[1:]:
        case ["coverage"]:
            coverage()
            return
        case ["brief", *names] if names:
            texts = Texts()
            texts.update()
            if len(names) == 1 and Path(names[0]).is_file():
                names = list(read(Path(names[0]).read_text(encoding="utf-8")).missing)
            brief(names, texts)
        case ["check"]:
            texts = Texts()
            texts.update()
            problems = check(texts)
            print(*problems, sep="\n") if problems else print("ok")
            sys.exit(bool(problems))
        case ["import"]:
            texts = Texts()
            texts.update()
            before = len(library.cards)
            why = add(texts.cards, texts)
            print(f"{len(library.cards) - before} cards added, {len(library.cards)} in the library")
            print(f"{len(why)} are not understood, or need more from the engine")
        case _:
            sys.exit(__doc__)
