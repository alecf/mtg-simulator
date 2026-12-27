"""Cards that were made from their text by a program, kept for good in `library.ron`.

They are as much a part of the engine as its own ones: `import mtg_sim` adds them, so every deck and
every game can have them. One line is one card, in the order of their names.
"""

from __future__ import annotations

import os
import re
import warnings
from collections.abc import Mapping
from pathlib import Path

from . import _native

PATH = Path(__file__).with_name("library.ron")
HEADER = """\
// Made from Oracle text by `mtg_cards`, not by hand, and kept by `mtg_sim.library`.
// To have a card made again, delete its line. To write it by hand, move it to `crates/cards/data`.
"""
NAME = re.compile(r'\(name: "((?:[^"\\]|\\.)*)"')

#: Those that could be used, with their definitions.
cards: dict[str, str] = {}


def read(path: Path) -> dict[str, str]:
    """The definitions in such a file."""
    if not path.exists():
        return {}
    lines = [x.strip().removesuffix(",") for x in path.read_text(encoding="utf-8").splitlines()]
    return {m[1].replace('\\"', '"'): x for x in lines if (m := NAME.match(x))}


def load(path: Path | None = None) -> None:
    """Add the cards of the file. The engine's own version of a card comes first."""
    found = read(path or PATH)
    if not found:
        return
    own = {name for name in _native.names_of_all() if name in found}
    new = {n: x for n, x in found.items() if n not in own}
    try:
        _native.add_cards(f"[{','.join(new.values())}]")
        cards.update(new)
    except ValueError:
        # The format has changed since. Leave out only the cards that need it as it was.
        for name, ron in new.items():
            try:
                _native.add_cards(f"[{ron}]")
                cards[name] = ron
            except ValueError as e:
                warnings.warn(f"{name} in {PATH.name} can't be used: {e}", stacklevel=2)


def keep(new: Mapping[str, str], path: Path | None = None) -> None:
    """Add these cards now, and for good."""
    _native.add_cards(f"[{','.join(new.values())}]")
    cards.update(new)
    path = path or PATH
    # Another program may have added some.
    every = read(path) | dict(new)
    part = path.with_suffix(f".{os.getpid()}")
    lines = [f"{every[n]},\n" for n in sorted(every)]
    part.write_text(HEADER + "[\n" + "".join(lines) + "]\n", encoding="utf-8")
    part.replace(path)


load()
