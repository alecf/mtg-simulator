"""Cards that the engine doesn't have, made from their Oracle text if all of it is understood."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from mtg_cards import Parser, Refused
from mtg_cards.parse import all_subtypes
from mtg_sim import _native, library

from .oracle import Texts


def blocked() -> dict[str, str]:
    """What the engine can't do yet, found out once: files in `mtg_sim/cards` that say `needs:`."""
    found = (library.parse_card(p.read_text(encoding="utf-8")) for p in unwritten())
    return {w.name: w.needs for w in found}


def unwritten() -> Iterable[Path]:
    return (p for p in library.files() if library.definition_in(p) is None)


def engine_name(card: dict[str, Any]) -> str:
    """The engine has a card by its first name."""
    return str(card["name"] if card["layout"] == "normal" else card["name"].partition(" // ")[0])


def add(names: Iterable[str], texts: Texts) -> dict[str, str]:
    """Add these cards to the library of the engine, for good. For each that can't be, say why."""
    new, why = make(names, texts)
    if new:
        library.keep(new)
    return why


def make(names: Iterable[str], texts: Texts) -> tuple[dict[str, str], dict[str, str]]:
    """Definitions of those that are understood, and why the others aren't."""
    cards = texts.cards
    by_name = {n.lower(): c for n, c in cards.items()}
    # Cards with two names are asked for by the first one, too.
    for n, c in cards.items():
        by_name.setdefault(n.partition(" // ")[0].lower(), c)
    parser: Parser | None = None
    why: dict[str, str] = {}
    known = set(_native.names_of_all())
    new: dict[str, str] = {}
    lacking = blocked()
    for name in names:
        card = by_name.get(re.sub(r"\s*//?\s*", " // ", name).lower())
        if card is None:
            why[name] = {
                "ready": "no card has this name",
                "loading": "card data is still being fetched; try again in a minute",
            }.get(texts.state, "card data could not be fetched")
            continue
        if (own := engine_name(card)) in known:
            continue
        if own in lacking:
            why[name] = f"the engine can't do this yet: {lacking[own]}"
            continue
        parser = parser or Parser(all_subtypes(cards.values()))
        try:
            ron = parser.card(card)
            _native.read_cards(f"[{ron}]")
        except (Refused, ValueError) as e:
            why[name] = f"not understood: {e}"
            continue
        new[own] = ron
        known.add(own)
    return new, why


def same_form(x: Any, key: str = "") -> Any:
    """Filters without their order, which means nothing."""
    if isinstance(x, dict):
        return {k: same_form(v, k) for k, v in x.items()}
    if not isinstance(x, list):
        return x
    parts = [same_form(v) for v in x]
    unordered = {"what", "whom", "All", "OneOf", "AllOf", "Exists", "from", "source", "to", "of"}
    unordered |= {"Enchant", "Is", "types", "subtypes", "colors", "Those"}
    return sorted(parts, key=lambda p: json.dumps(p, sort_keys=True)) if key in unordered else parts


def main() -> None:
    """Try all cards, and compare the engine's own ones with what their texts give."""
    texts = Texts()
    texts.update()
    parser = Parser(all_subtypes(texts.cards.values()))
    definitions = json.loads(_native.definitions())
    own = {c["name"]: c for c in definitions if c["name"] not in library.cards}
    made: dict[str, Any] = {}
    unreadable: list[str] = []
    why: Counter[str] = Counter()
    for name, card in texts.cards.items():
        try:
            [made[engine_name(card)]] = json.loads(_native.read_cards(f"[{parser.card(card)}]"))
        except Refused as e:
            why[str(e)[:100]] += 1
        except ValueError as e:
            unreadable.append(f"{name}: {e}")
    both = made.keys() & own.keys()
    print(f"{len(made)} of {len(texts.cards)} cards understood, {len(unreadable)} unreadable")
    print(*unreadable, sep="\n")
    differ = sorted(n for n in both if same_form(made[n]) != same_form(own[n]))
    print(f"{len(both)} of them were written by hand as well; these differ: {', '.join(differ)}")
    print("Most common reasons for refusing:")
    for reason, n in why.most_common(25):
        print(f"{n:6} {reason}")


if __name__ == "__main__":
    main()
