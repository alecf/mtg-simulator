"""Records many games for `lab.py`, and keeps only some steps of each: those of one game all have the same winner.

python -m mtg_bot.thin NAME --decks FOLDER,... --parts 6 --pairs 2500 --keep 0.1667 --seed 100
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np

from . import games
from .lab import LAB

Lists = dict[str, Any]
#: What there are several of in a step, and the lists that have one for each.
SEVERAL = {
    "objects": ("object_row", "object_group", "object_count"),
    "options": ("option_about", "option_from", "option_to"),
    "takens": ("taken",),
    "links": ("link_bond", "link_from", "link_to"),
}


def read(path: Path) -> tuple[Lists, dict[str, Any]]:
    a: Lists = {}
    with open(path, "rb") as f:
        head = json.loads(f.readline())
        for name, kind, shape in head["lists"]:
            a[name] = np.fromfile(f, dtype=kind, count=int(np.prod(shape))).reshape(shape)
    return a, head


def thin(a: Lists, share: float, rng: np.random.Generator) -> Lists:
    keep = rng.random(len(a["result"])) < share
    out: Lists = {}
    for count, lists in SEVERAL.items():
        mask: Any = np.repeat(keep, a[count])
        for name in lists:
            out[name] = a[name][mask]
    done = {n for lists in SEVERAL.values() for n in lists} | {"row_card", "row_about"}
    for name, x in a.items():
        # `lab.py` reads the definitions of the cards itself.
        if name not in done and not name.startswith(("card_", "node_", "kinds")):
            out[name] = x[keep]
    rows, out["object_row"] = np.unique(out["object_row"], return_inverse=True)
    out["row_card"], out["row_about"] = a["row_card"][rows], a["row_about"][rows]
    return out


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("name")
    p.add_argument("--decks", required=True)
    p.add_argument("--parts", type=int, default=6)
    p.add_argument("--pairs", type=int, default=2500)
    p.add_argument("--keep", type=float, default=1 / 6)
    p.add_argument("--seed", type=int, default=100)
    p.add_argument("--copy", default="heuristic", help="who plays: a pilot, or a library of rules")
    p.add_argument("--program", type=Path, default=LAB / "mtg-bot")
    s = p.parse_args()
    if (LAB / f"{s.name}.bin").exists():
        raise SystemExit("There is one of that name already.")
    net, whole, cards = LAB / "recorder.bin", LAB / f"{s.name}.part", LAB / f"{s.name}.part.json"
    places: dict[str, int] = {}
    names: list[str] = []
    definitions: list[Any] = []
    features: list[Any] = []
    parts: list[Lists] = []
    rows = games_before = 0
    for i in range(s.parts):
        options = {"a": net, "b": net, "copy": s.copy, "decks": s.decks, "pairs": s.pairs}
        r = games.play(s.program, **options, seed=s.seed + i, out=whole, cards=cards)
        full, head = read(whole)
        a = thin(full, s.keep, np.random.default_rng(s.seed + i))
        # The table of cards is another one in each part.
        moved = []
        for name, d, x in zip(
            head["names"], json.loads(cards.read_text()), full["card_features"], strict=True
        ):
            key = f"{name} {json.dumps(d, sort_keys=True)} {x[:24].tobytes().hex()}"
            if key not in places:
                places[key] = len(names)
                names.append(name)
                definitions.append(d)
                features.append(x)
            moved.append(places[key])
        a["row_card"] = np.array(moved)[a["row_card"]]
        a["object_row"] = a["object_row"] + rows
        a["trajectory"] = a["trajectory"] + games_before
        rows += len(a["row_card"])
        # Two trajectories are one game: an even number keeps them together.
        games_before = (int(a["trajectory"].max()) // 2 + 1) * 2
        parts.append(a)
        print(
            f"part {i}: {r['seconds']:.0f} s, {len(a['result'])} steps kept, {r['broken']} broken",
            flush=True,
        )
    a = {k: np.concatenate([x[k] for x in parts]) for k in parts[0]}
    a["card_features"] = np.stack(features)
    a["card_identity"] = np.zeros(len(names), dtype=np.int64)
    head = {"lists": [[k, x.dtype.str, list(x.shape)] for k, x in a.items()], "names": names}
    with open(LAB / f"{s.name}.bin", "wb") as f:
        f.write((json.dumps(head) + "\n").encode())
        for x in a.values():
            x.tofile(f)
    (LAB / f"{s.name}.cards.json").write_text(json.dumps(definitions))
    whole.unlink()
    cards.unlink()
    print(f"{s.name}: {len(a['result'])} steps, {len(names)} cards")


if __name__ == "__main__":
    main()
