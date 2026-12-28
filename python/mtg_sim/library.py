"""Cards kept as data beside the engine, so that a new one needs no build.

`cards/` has those that somebody wrote and tested, one file for each, so that any number of people can
add some at the same time. `library.ron` has those that a program made from their text; there, one
line is one card, in the order of their names.

They are as much a part of the engine as its own ones: `import mtg_sim` adds them, so every deck and
every game can have them.
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import re
import time
import unicodedata
import warnings
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

from . import _native

PATH = Path(__file__).with_name("library.ron")
CARDS = Path(__file__).with_name("cards")
HEADER = """\
// Made from Oracle text by `mtg_cards`, not by hand, and kept by `mtg_sim.library`.
// To have a card made again, delete its line. To write it by hand, see `cards/`: that one comes first.
"""
#: In seconds, after which `mark` is made again.
MARKS_AGE = 30 * 24 * 60 * 60
NAME = re.compile(r'\(name: "((?:[^"\\]|\\.)*)"')

#: Those of `library.ron` that could be used, with their definitions.
cards: dict[str, str] = {}
#: The same for those of `cards/`.
written: dict[str, str] = {}


@dataclass(frozen=True)
class Written:
    """A file in `cards/`::

        // Goblin Guide | 5e3c9a01
        (name: "Goblin Guide", ...)

        - a test, see `mtg_playtest.script`
        ...

    After the name comes what stands for the Oracle text that it was written from. More comments
    can follow, such as `// from: Other Card`. A card that needs more than the engine has says
    `needs: what is missing` in the place of a definition.
    """

    name: str
    text: str
    ron: str = ""
    needs: str = ""
    #: The card with the same line, from which this one was made.
    origin: str = ""
    #: How many abilities each line is that the parser didn't understand, if any is more than one.
    parts: tuple[int, ...] = ()
    #: Why something can't be tested.
    untested: str = ""
    #: Why it is right although a word of the text seems to be missing.
    despite: str = ""
    tests: str = ""

    def __str__(self) -> str:
        out = [f"// {self.name} | {self.text}"]
        out += [f"// from: {self.origin}"] if self.origin else []
        out += [f"// parts: {' '.join(map(str, self.parts))}"] if self.parts else []
        out += [f"// untested: {self.untested}"] if self.untested else []
        out += [f"// despite: {self.despite}"] if self.despite else []
        out += [f"needs: {self.needs}" if self.needs else self.ron]
        return "\n".join(out) + "\n" + (f"\n{self.tests.strip()}\n" if self.tests else "")


def path_of(name: str, folder: Path | None = None) -> Path:
    """Where a card is, if it is in `cards/`."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", plain.replace("'", "")).strip("-")
    return (folder or CARDS) / slug[:2] / f"{slug}.card"


def parse_card(content: str) -> Written:
    head, _, tests = content.partition("\n\n")
    first, *rest = head.splitlines()
    name, bar, text = first.removeprefix("// ").rpartition(" | ")
    if not bar or not first.startswith("// "):
        raise ValueError(f"the first line should be `// Name | text`, not {first!r}")
    found: dict[str, str] = {}
    parts: tuple[int, ...] = ()
    for line in rest:
        kind, _, value = line.removeprefix("// ").partition(": ")
        if line.startswith("("):
            found["ron"] = line
        elif kind == "parts":
            parts = tuple(map(int, value.split()))
        elif kind in ("from", "untested", "despite", "needs"):
            found["origin" if kind == "from" else kind] = value
        else:
            raise ValueError(f"what is {line!r}?")
    if ("ron" in found) == ("needs" in found):
        raise ValueError("there should be one line with a definition, or one with `needs:`")
    return Written(name, text.strip(), tests=tests.strip(), parts=parts, **found)


def files(folder: Path | None = None) -> Iterator[Path]:
    folder = folder or CARDS
    if folder.is_dir():
        for part in sorted(os.scandir(folder), key=lambda e: e.name):
            if part.is_dir():
                names = (e.name for e in os.scandir(part.path) if e.name.endswith(".card"))
                yield from (Path(part.path, n) for n in sorted(names))


def definition_in(path: Path) -> str | None:
    """Quicker than `parse_card`, because every start of a program reads all of them."""
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("("):
                return line.strip()
            if not line.strip():
                break
    return None


def waiting(folder: Path | None = None) -> set[str]:
    """Those whose file says what the engine lacks: there is no right definition of them yet."""
    without = (p for p in files(folder) if definition_in(p) is None)
    return {parse_card(p.read_text(encoding="utf-8")).name for p in without}


def read(path: Path) -> dict[str, str]:
    """The definitions in a file like `library.ron`."""
    if not path.exists():
        return {}
    lines = [x.strip().removesuffix(",") for x in path.read_text(encoding="utf-8").splitlines()]
    return {m[1].replace('\\"', '"'): x for x in lines if (m := NAME.match(x))}


def add(found: Mapping[str, str], to: dict[str, str], where: str) -> None:
    """Those that can be used. The version of a card that is there already comes first."""
    if not found:
        return
    own = {name for name in _native.names_of_all() if name in found}
    new = {n: x for n, x in found.items() if n not in own}
    try:
        _native.add_cards(f"[{','.join(new.values())}]")
        to.update(new)
    except ValueError:
        # The format has changed since. Leave out only the cards that need it as it was.
        for name, ron in new.items():
            try:
                _native.add_cards(f"[{ron}]")
                to[name] = ron
            except ValueError as e:
                warnings.warn(f"{name} in {where} can't be used: {e}", stacklevel=3)


def mark(text: str) -> Path:
    """An empty file that is there if this engine could read all of this text before."""
    engine = Path(_native.__file__).stat()
    of = hashlib.sha256(f"{engine.st_size} {engine.st_mtime_ns} {text}".encode()).hexdigest()
    base = os.environ.get("XDG_CACHE_HOME")
    return (Path(base) if base else Path.home() / ".cache") / "mtg-playtest" / "checked" / of


def load(path: Path | None = None) -> None:
    """Add the cards of a file like `library.ron`. Nearly every program needs only a few of them, so the engine
    reads each of them when a deck has it. Only after a change it goes through all of them once."""
    path = path or PATH
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    checked = mark(text)
    # A mark that is lost, or can't be made, only means more work.
    known = os.path.exists(checked)
    found, wrong = _native.add_library(text, known)
    cards.update(found)
    for name, why in wrong:  # The format has changed since.
        warnings.warn(f"{name} in {path.name} can't be used: {why}", stacklevel=2)
    if not wrong and not known:
        with contextlib.suppress(OSError):
            checked.parent.mkdir(parents=True, exist_ok=True)
            for old in checked.parent.iterdir():
                if time.time() - old.stat().st_mtime > MARKS_AGE:
                    old.unlink()
            checked.touch()


def load_written(folder: Path | None = None) -> None:
    """Add the cards of a folder like `cards/`."""
    found = {}
    for path in files(folder):
        if (ron := definition_in(path)) and (m := NAME.match(ron)):
            found[m[1].replace('\\"', '"')] = ron
    add(found, written, "cards")


def keep(new: Mapping[str, str], path: Path | None = None) -> None:
    """Add these cards now, and for good."""
    _native.add_cards(f"[{','.join(new.values())}]")
    cards.update(new)
    path = path or PATH
    # Another program may have added some.
    write(read(path) | dict(new), path)


def write(every: Mapping[str, str], path: Path | None = None) -> None:
    path = path or PATH
    part = path.with_suffix(f".{os.getpid()}")
    lines = [f"{every[n]},\n" for n in sorted(every)]
    part.write_text(HEADER + "[\n" + "".join(lines) + "]\n", encoding="utf-8")
    part.replace(path)


# `./verify` leaves them out for tests that don't need them, so that those needn't run again for each
# new card.
if "MTG_NO_LIBRARY" not in os.environ:
    # What was written by hand comes first.
    load_written()
    load()
