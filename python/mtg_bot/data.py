"""Decks that people really played, from the public datasets of 17Lands.

    uv run --group bot python -m mtg_bot.data FDN DSK

The data comes from 17Lands (https://www.17lands.com/public_datasets), under CC BY 4.0. This fetches the file with
the games of each set, once, and takes decks from it at random: one from each draft, so that nobody counts twice.
What is in `data/` is never changed afterwards; `data/checksums.json` says what each file has to be.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import urllib.request
from collections import Counter
from collections.abc import Iterator, Sequence
from pathlib import Path

from .games import PROGRAM, ROOT

DATA = ROOT / "data"
ADDRESS = (
    "https://data.17landscapes.com/analysis_data/game_data/game_data_public.{}.PremierDraft.csv.gz"
)


def digest(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(name: str) -> Path:
    """The file with the games of a set. It is read-only, and checked each time against what it was."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError(f"{name!r} is no set")
    folder = DATA / "17lands"
    folder.mkdir(parents=True, exist_ok=True)
    path, sums = folder / f"games-{name}.csv.gz", DATA / "checksums.json"
    known: dict[str, str] = json.loads(sums.read_text()) if sums.exists() else {}
    if not path.exists():
        new = path.with_suffix(".new")
        ask = urllib.request.Request(ADDRESS.format(name), headers={"User-Agent": "python"})
        with urllib.request.urlopen(ask, timeout=60) as answer, open(new, "wb") as f:
            shutil.copyfileobj(answer, f, 1 << 20)
            size = int(answer.headers.get("Content-Length", -1))
        if size not in (-1, new.stat().st_size):
            raise OSError(f"{name} was cut off")
        os.chmod(new, 0o444)
        os.replace(new, path)
        known[path.name] = digest(path)
        sums.write_text(json.dumps(known, indent=1, sort_keys=True) + "\n")
    elif known.get(path.name) != digest(path):
        raise ValueError(f"{path} isn't what it was when it was fetched")
    return path


def decks(path: Path) -> Iterator[tuple[str, dict[str, int]]]:
    """The draft, and the first deck that was played in it."""
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        rows = csv.reader(f)
        head = next(rows)
        at = head.index("draft_id")
        cards = [(i, h.removeprefix("deck_")) for i, h in enumerate(head) if h.startswith("deck_")]
        first, last = cards[0][0], cards[-1][0] + 1
        before = set()
        for row in rows:
            if row[at] in before:
                continue
            before.add(row[at])
            # Most are "0": looking at them all at once is quicker.
            if set(row[first:last]) != {"0"}:
                yield (
                    row[at],
                    {name: int(float(row[i])) for i, name in cards if row[i] not in ("0", "")},
                )


def take(name: str, count: int, seed: int = 1) -> Path:
    """Writes so many decks of a set, half of them in `train` and half in `exam`: those are never trained with."""
    folder = DATA / "decks" / name
    if folder.exists():
        return folder
    rng = random.Random(f"{seed} {name}")
    chosen: list[dict[str, int]] = []
    # Each deck has the same chance, however many there are.
    for n, (_, deck) in enumerate(decks(fetch(name))):
        if not 40 <= sum(deck.values()) <= 45:
            continue
        if len(chosen) < count:
            chosen.append(deck)
        elif (i := rng.randrange(n + 1)) < count:
            chosen[i] = deck
    rng.shuffle(chosen)
    new = folder.with_name(f"{name}.new")
    # What is left of a try that was broken off.
    shutil.rmtree(new, ignore_errors=True)
    for i, deck in enumerate(chosen):
        part = new / ("train" if i % 2 else "exam")
        part.mkdir(parents=True, exist_ok=True)
        # The engine calls a split card by its left half.
        lines = "".join(f"{n} {card.split(' // ')[0]}\n" for card, n in sorted(deck.items()))
        (part / f"{name}-{i:04}.txt").write_text(lines, encoding="utf-8")
    # Those with a card that the engine doesn't have yet are left out, and that is said.
    said = subprocess.run(
        [PROGRAM, "unread", f"{new}/train,{new}/exam"], capture_output=True, text=True
    )
    if said.returncode:
        raise RuntimeError(said.stderr)
    unread: dict[str, str] = json.loads(said.stdout)
    for file in unread:
        Path(file).unlink()
    if unread:
        why = Counter(unread.values()).most_common(3)
        print(f"{name}: {len(unread)} of {len(chosen)} decks can't be played, for example {why}")
    new.rename(folder)
    return folder


def main(args: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("sets", nargs="+")
    ap.add_argument("--decks", type=int, default=1000)
    given = ap.parse_args(args)
    for name in given.sets:
        print(take(name, given.decks), flush=True)


if __name__ == "__main__":
    main()
