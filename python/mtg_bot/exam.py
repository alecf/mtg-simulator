"""How strong a network is, with decks that it never trained with (`docs/BOT.md`, 11).

    uv run --group bot python -m mtg_bot.exam runs/SOME-RUN/net.bin
    uv run --group bot python -m mtg_bot.exam runs/A/net.bin --against runs/B/net.bin

The sets in `NEVER` are for exams only: no run may train with them. What comes out is kept in `runs/exams.jsonl`.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from . import games
from .data import DATA
from .net import load
from .runs import RUNS, code

#: The newest sets when the first network was trained.
NEVER = ("FRA", "HOB", "MSH")
#: Always the same games, so that two networks have the same luck.
SEED = 9


def folders(sets: Sequence[str]) -> str:
    return ",".join(str(DATA / "decks" / s / "exam") for s in sets)


def main(args: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("net", type=Path)
    ap.add_argument(
        "--against", default="heuristic", help="`heuristic`, `montecarlo:40`, or another network"
    )
    ap.add_argument("--pairs", type=int, default=2000, help="of games, for each line")
    ap.add_argument("--known", default="FDN", help="the sets it was trained with, with commas")
    ap.add_argument("--best", action="store_true", help="always take what seems best")
    given = ap.parse_args(args)
    games.build()
    known = given.known.split(",")
    if wrong := set(known) & set(NEVER):
        raise SystemExit(f"{wrong} may not be trained with")
    rows = {"new decks of known sets": folders(known)} | {
        f"{s}, never seen": folders([s]) for s in NEVER
    }
    out = {}
    for what, decks in rows.items():
        r = games.play(
            a=given.net,
            b=given.against,
            decks=decks,
            pairs=given.pairs,
            seed=SEED,
            best=int(given.best),
        )
        if r["games"] != 2 * given.pairs:
            raise RuntimeError(f"{r['games']} games were played")
        out[what] = [round(r["wins"], 4), round(r["margin"], 4)]
        print(f"{r['wins']:6.1%} ± {r['margin']:.1%}  {what}", flush=True)
    RUNS.mkdir(exist_ok=True)
    line = {
        "when": f"{datetime.now():%Y-%m-%d %H:%M}", "code": code(), "net": str(given.net),
        "about": load(given.net)[1], "against": given.against, "best": given.best, "wins": out,
    }  # fmt: skip
    with open(RUNS / "exams.jsonl", "a") as f:
        f.write(json.dumps(line) + "\n")


if __name__ == "__main__":
    main()
