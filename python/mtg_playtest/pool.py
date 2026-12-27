"""What the parser makes of every card, on all processors, and what a change to it did.

mtg-cards pool                   how many are understood, and why the others aren't
mtg-cards pool --save            keep that, to compare with
mtg-cards pool --diff [WORDS]    what is new, lost, or different since then; only cards with WORDS
mtg-cards pool --write           write `library.ron` anew: what a change to the parser made different, too
mtg-cards pool --why WORDS       the cards refused for a reason with these words in it
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from typing import Any

import mtg_cards
from mtg_cards import Parser, Refused
from mtg_cards.parse import all_subtypes
from mtg_sim import _native, library

from .oracle import Texts
from .translate import engine_name, same_form

KEPT = Path(__file__).resolve().parents[2] / "target/cards/pool.json"
#: What the last run came to, for the next one if nothing changes until then.
LAST = KEPT.with_name("last.json")
#: What it came to, or "!" and why not.
Made = dict[str, str]

_texts: dict[str, dict[str, Any]] = {}
_parser: list[Parser] = []


def _some(names: list[str]) -> Made:
    out: Made = {}
    for name in names:
        try:
            ron = _parser[0].card(_texts[name])
            _native.read_cards(f"[{ron}]")
            out[name] = ron
        except Refused as e:
            out[name] = f"!{e}"
        except ValueError as e:
            out[name] = f"!UNREADABLE {e}"
        except Exception as e:  # A mistake in a rule. It must not hide what the others do.
            out[name] = f"!CRASH {type(e).__name__}: {e}"
    return out


def _depends_on(texts: Texts) -> str:
    """Stands for the parser, the engine, and the texts as they are now."""
    out = hashlib.sha256()
    for path in sorted(Path(mtg_cards.__file__).parent.rglob("*.py")):
        out.update(str(path).encode() + path.read_bytes())
    for path in (Path(__file__), Path(_native.__file__), texts.path):
        out.update(f"{path} {path.stat().st_size} {path.stat().st_mtime_ns}".encode())
    return out.hexdigest()


def make_all(texts: Texts, jobs: int | None = None, last: Path | None = None) -> Made:
    """`last`: a file with what it came to last time, which counts if nothing has changed since."""
    now = _depends_on(texts) if last else ""
    if last and last.exists():
        kept = json.loads(last.read_text(encoding="utf-8"))
        if kept["of"] == now:
            return dict(kept["made"])
    names = list(texts.cards)
    jobs = jobs or max(1, (os.cpu_count() or 2) // 3)
    size = 200
    parts = [names[i : i + size] for i in range(0, len(names), size)]
    _texts.update(texts.cards)
    _parser[:] = [Parser(all_subtypes(_texts.values()))]
    out: Made = {}
    # Forked, they have all that was loaded here and needn't load it again.
    with ProcessPoolExecutor(jobs, mp_context=get_context("fork")) as pool:
        for made in pool.map(_some, parts):
            out |= made
    if last:
        last.parent.mkdir(parents=True, exist_ok=True)
        part = last.with_suffix(f".{os.getpid()}")
        part.write_text(json.dumps({"of": now, "made": out}), encoding="utf-8")
        part.replace(last)
    return out


def changed(a: str, b: str) -> tuple[str, str]:
    """The parts in which they differ, with a little of what is around them."""
    start = len(os.path.commonprefix([a, b]))
    end = min(len(os.path.commonprefix([a[::-1], b[::-1]])), min(len(a), len(b)) - start)
    return a[max(0, start - 60) : len(a) - end + 20], b[max(0, start - 60) : len(b) - end + 20]


def meaning(ron: str) -> Any:
    """Whatever the slots are called, in the order in which they are named."""
    names: dict[str, str] = {}
    ron = re.sub(
        r'(slot: |Slot\()"([^"]*)"',
        lambda m: f'{m[1]}"{names.setdefault(m[2], str(len(names)))}"',
        ron,
    )
    return same_form(json.loads(_native.read_cards(f"[{ron}]")))


def understood(made: Made) -> int:
    return sum(not r.startswith("!") for r in made.values())


def compare(old: Made, new: Made, texts: Texts, only: str = "", most: int = 400) -> bool:
    """Prints what differs. False if a card was lost, or can't be read by the engine."""

    def shown(names: list[str], what: str) -> None:
        print(f"\n## {len(names)} {what}")
        for n in names[:most]:
            print(f"\n{n}\n  {texts.of(n) or ''}".replace("\n", "\n  "))
            if what == "DIFFERENT":
                for sign, part in zip("-+", changed(old[n], new[n]), strict=True):
                    print(f"  {sign} {part}")
            else:
                print(f"  + {new.get(n, '')}")
        if len(names) > most:
            print(f"... and {len(names) - most} more")

    ok = {n for n, r in new.items() if not r.startswith("!")}
    was = {n for n, r in old.items() if not r.startswith("!")}

    def fits(name: str) -> bool:
        return bool(re.search(only, texts.of(name) or "", re.I))

    bad = [n for n, r in new.items() if r.startswith(("!UNREADABLE", "!CRASH"))]
    lost = sorted(was - ok)
    differ = [
        n for n in sorted(was & ok) if old[n] != new[n] and meaning(old[n]) != meaning(new[n])
    ]
    shown([n for n in sorted(ok - was) if fits(n)], "NEW")
    shown([n for n in differ if fits(n)], "DIFFERENT")
    shown(lost, "LOST")
    shown(bad, "BROKEN (the rule crashed, or the engine can't read what it gave)")
    print(f"\n{len(was)} understood before, {len(ok)} now: {len(ok - was)} new, {len(lost)} lost, "
          f"{len(differ)} different, {len(bad)} broken")  # fmt: skip
    return not lost and not bad


def write(made: Made, texts: Texts) -> None:
    """What the parser refuses (any more) goes: a missing card is better than a wrong one."""
    own = {str(c["name"]) for c in json.loads(_native.definitions())} - library.cards.keys()
    # Written by hand since the library had them: that version is the one played. Or what is
    # missing for a right one was: then the parser's is wrong too.
    own |= library.written.keys() | library.waiting()
    was = {n: r for n, r in library.read(library.PATH).items() if n not in own}
    new = {engine_name(texts.cards[n]): r for n, r in made.items() if not r.startswith("!")}
    new = {n: r for n, r in new.items() if n not in own}
    gone = {engine_name(texts.cards[n]) for n in made} & was.keys() - new.keys()
    now = {n: r for n, r in was.items() if n not in gone} | new
    library.write(now)
    print(f"{len(new.keys() - was.keys())} cards added, {len(now)} in the library")
    print(f"{len(gone)} taken out, which the parser refuses: {', '.join(sorted(gone)[:50])}")


def main(args: list[str]) -> None:
    texts = Texts()
    texts.update()
    made = make_all(texts, last=LAST)
    if args[:1] == ["--save"]:
        KEPT.parent.mkdir(parents=True, exist_ok=True)
        KEPT.write_text(json.dumps(made), encoding="utf-8")
        print(f"{understood(made)} of {len(made)} understood; kept in {KEPT}")
    elif args[:1] == ["--diff"]:
        if not KEPT.exists():
            sys.exit("nothing to compare with: `mtg-cards pool --save` first")
        old = json.loads(KEPT.read_text(encoding="utf-8"))
        sys.exit(not compare(old, made, texts, " ".join(args[1:])))
    elif args[:1] == ["--write"]:
        write(made, texts)
    elif args[:1] == ["--why"]:
        words = " ".join(args[1:])
        found = [n for n, r in made.items() if r.startswith("!") and re.search(words, r, re.I)]
        found.sort(key=lambda n: texts.cards[n].get("edhrec_rank") or 10**9)
        for n in found[:60]:
            print(f"\n# {n}   ({made[n][1:]})\n{texts.of(n)}")
        print(f"\n{len(found)} cards")
    else:
        known = set(_native.names_of_all())
        open_ = [
            n
            for n, r in made.items()
            if r.startswith("!") and engine_name(texts.cards[n]) not in known
        ]
        print(f"{understood(made)} of {len(made)} understood; {len(open_)} can't be played yet")
        why = Counter(re.sub(r"[\"'].*", "", made[n][1:])[:40] for n in open_)
        for reason, many in why.most_common(20):
            print(f"{many:6} {reason}")
        print()
        for reason, many in Counter(made[n][1:][:110] for n in open_).most_common(60):
            print(f"{many:6} {reason}")
