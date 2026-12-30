"""How fast the learning step is, always with the same games and the same network (`docs/BOT.md`, 23).

    python -m mtg_bot.bench NOTE

The number that counts is steps learned in a second, for a whole round as `train` does it: reading the games,
working out what went better than expected, and all batches. Each line goes to `runs/bench.jsonl`.
"""

from __future__ import annotations

import argparse
import copy
import json
import statistics
import time
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

import torch

from . import games
from .net import load
from .runs import RUNS, code
from .train import Settings, learn, wrong_weights

FOLDER = RUNS / "bench"


def main(args: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("note")
    ap.add_argument("--net", type=Path, default=FOLDER / "net.bin")
    ap.add_argument("--games", type=Path, default=FOLDER / "games.bin")
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--threads", type=int, default=2)
    given = ap.parse_args(args)
    torch.set_num_threads(given.threads)
    s = Settings("", epochs=given.epochs, trace=0.9, magnet=0.1)
    read: list[float] = []
    learned: list[float] = []
    told: dict[str, float] = {}
    net, _ = load(given.net)
    begin = copy.deepcopy(net.state_dict())
    for _ in range(given.rounds + 1):
        net.load_state_dict(begin)
        how = torch.optim.Adam(net.parameters(), lr=3e-4, eps=1e-5)
        torch.manual_seed(1)
        a = time.perf_counter()
        g, _ = games.read(given.games)
        wrong_weights(net, g)
        b = time.perf_counter()
        told = learn(net, how, g, s, copy.deepcopy(net))
        read.append(b - a)
        learned.append(time.perf_counter() - b)
    # The first round warms up.
    r, m = statistics.median(read[1:]), statistics.median(learned[1:])
    out = {
        "when": f"{datetime.now():%Y-%m-%d %H:%M}", "code": code(), "note": given.note,
        "net": str(given.net), "steps": len(g), "epochs": s.epochs, "threads": given.threads,
        "read": round(r, 3), "learn": round(m, 3),
        "ms_per_batch": round(1000 * m / (s.epochs * len(g) / s.batch), 1),
        "steps_per_second": round(len(g) / (r + m)),
        "spread": round((max(learned[1:]) - min(learned[1:])) / m, 2),
        **{k: round(v, 5) for k, v in told.items()},
    }  # fmt: skip
    print(json.dumps(out))
    with open(RUNS / "bench.jsonl", "a") as f:
        f.write(json.dumps(out) + "\n")


if __name__ == "__main__":
    main()
