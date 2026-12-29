"""Games that the program of `crates/bot` played, and what was seen and chosen in them."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
PROGRAM = ROOT / "target/bot/mtg-bot"


def build() -> None:
    """Makes sure that the program is that of the code as it is now."""
    subprocess.run(
        ["cargo", "build", "-q", "--profile", "bot", "-p", "mtg-bot"], cwd=ROOT, check=True
    )


def words() -> list[str]:
    """Those of the definitions of all cards, for a new network."""
    done = subprocess.run([PROGRAM, "words"], capture_output=True, text=True, check=True)
    out: list[str] = json.loads(done.stdout)
    return out


def play(
    program: Path = PROGRAM, seconds: float | None = None, **options: object
) -> dict[str, Any]:
    """Games between two pilots. See the top of `crates/bot/src/main.rs`.

    After so many `seconds` it is an error: one game that never ends would hold up all that follows.
    """
    args = [f"{k}={v}" for k, v in options.items()]
    done = subprocess.run([program, "play", *args], capture_output=True, text=True, timeout=seconds)
    if done.returncode:
        raise RuntimeError(f"mtg-bot play {' '.join(args)}: {done.stderr.strip()}")
    result: dict[str, Any] = json.loads(done.stdout)
    # Errors of the engine, with the numbers that repeat them.
    for line in done.stderr.splitlines():
        if line.startswith("BROKEN"):
            print(line, flush=True)
    return result


@dataclass
class Games:
    """Steps, one after the other: each is one pick of a player. Those of one player in one game follow each other.

    What a step has several of, objects and options, is in one long list for all of them, with the number
    of the step that each belongs to.
    """

    globals: torch.Tensor
    chance: torch.Tensor
    value: torch.Tensor
    result: torch.Tensor
    #: Among the options of its step.
    chosen: torch.Tensor
    trajectory: torch.Tensor
    object_step: torch.Tensor
    #: Which of the distinct objects it is.
    object_row: torch.Tensor
    object_group: torch.Tensor
    object_count: torch.Tensor
    option_step: torch.Tensor
    option_about: torch.Tensor
    #: Among all objects; the one after the last stands for "nothing".
    option_from: torch.Tensor
    option_to: torch.Tensor
    taken_step: torch.Tensor
    taken: torch.Tensor
    #: The distinct objects.
    row_card: torch.Tensor
    row_about: torch.Tensor
    #: The same for all steps.
    card_identity: torch.Tensor
    card_features: torch.Tensor
    #: The words of their definitions (`crates/bot/src/cards.rs`): for each the card, the ability, and which of the
    #: distinct kinds it is.
    node_card: torch.Tensor
    node_ability: torch.Tensor
    node_kind: torch.Tensor
    kinds: torch.Tensor
    #: What has to do with what, among all objects. After "nothing" come the player and the opponent.
    link_step: torch.Tensor
    link_bond: torch.Tensor
    link_from: torch.Tensor
    link_to: torch.Tensor

    def __len__(self) -> int:
        return len(self.chosen)

    def first_option(self) -> torch.Tensor:
        """Where the options of each step begin."""
        counts = torch.bincount(self.option_step, minlength=len(self))
        return counts.cumsum(0) - counts

    def pick(self, steps: torch.Tensor) -> Games:
        """Only these steps, in this order."""
        objects, object_step, object_shift = part(self.object_step, steps, len(self))
        options, option_step, _ = part(self.option_step, steps, len(self))
        takens, taken_step, _ = part(self.taken_step, steps, len(self))
        links, link_step, _ = part(self.link_step, steps, len(self))
        none = len(self.object_step)
        rows, object_row = self.object_row[objects].unique(return_inverse=True)

        def moved(old: torch.Tensor, step: torch.Tensor) -> torch.Tensor:
            return torch.where(old >= none, old - none + len(objects), old + object_shift[step])

        kept = {
            "object_step": object_step,
            "option_step": option_step,
            "taken_step": taken_step,
            "option_from": moved(self.option_from[options], option_step),
            "option_to": moved(self.option_to[options], option_step),
            "taken": moved(self.taken[takens], taken_step),
            "object_row": object_row,
            "row_card": self.row_card[rows],
            "row_about": self.row_about[rows],
            "card_identity": self.card_identity,
            "card_features": self.card_features,
            "node_card": self.node_card,
            "node_ability": self.node_ability,
            "node_kind": self.node_kind,
            "kinds": self.kinds,
            "link_step": link_step,
            "link_bond": self.link_bond[links],
            "link_from": moved(self.link_from[links], link_step),
            "link_to": moved(self.link_to[links], link_step),
        }
        for f in fields(self):
            if f.name not in kept:
                which = {"object": objects, "option": options}.get(f.name.split("_")[0], steps)
                kept[f.name] = getattr(self, f.name)[which]
        return Games(**kept)


def part(
    of: torch.Tensor, steps: torch.Tensor, count: int
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """The places of what belongs to these steps, the new step of each, and how far each step's have moved."""
    counts = torch.bincount(of, minlength=count)
    first = counts.cumsum(0) - counts
    n = counts[steps]
    step = torch.repeat_interleave(torch.arange(len(steps)), n)
    now = n.cumsum(0) - n
    shift = now - first[steps]
    return torch.arange(int(n.sum())) - shift[step], step, shift


def read(path: Path) -> tuple[Games, list[list[Any]]]:
    """The steps, and for each game: the decks, the result, the turns, and whether it was given up."""
    with open(path, "rb") as f:
        head = json.loads(f.readline())
        a = {}
        for name, kind, shape in head["lists"]:
            flat = np.fromfile(f, dtype=kind, count=int(np.prod(shape)))
            if flat.size != np.prod(shape):
                raise ValueError(f"{path} is cut off in {name}")
            t = torch.from_numpy(flat.reshape(shape))
            a[name] = t.float() if kind != "<i4" else t.long()
        if f.read(1):
            raise ValueError(f"{path} has more than its first line says")

    def step(counts: torch.Tensor) -> torch.Tensor:
        return torch.repeat_interleave(torch.arange(len(counts)), counts)

    counts = a.pop("objects")
    first, none = counts.cumsum(0) - counts, len(a["object_row"])
    option_step, taken_step = step(a.pop("options")), step(a.pop("takens"))
    for name in ("option_from", "option_to"):
        a[name] = torch.where(a[name] < 0, none, a[name] + first[option_step])
    a["taken"] = a["taken"] + first[taken_step]
    a["link_step"] = step(a.pop("links"))
    for name in ("link_from", "link_to"):
        # Behind the objects of its step come the two players.
        player = a[name] - counts[a["link_step"]]
        a[name] = torch.where(player >= 0, none + 1 + player, a[name] + first[a["link_step"]])
    a["node_card"] = step(a.pop("card_nodes"))
    # Most words are on many cards.
    a["kinds"], a["node_kind"] = a["node_kind"].view(-1, 6).unique(dim=0, return_inverse=True)
    a["object_count"] = a["object_count"].float()
    games = Games(object_step=step(counts), option_step=option_step, taken_step=taken_step, **a)
    return games, head["games"]
