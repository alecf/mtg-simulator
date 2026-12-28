"""Which card on the page is the one that was somewhere else before.

An object that changes zones becomes a new object with a new id [CR 400.7]. The log of the engine
says which became which, so that nothing is guessed. A player is told only what everybody at the
table could follow with their eyes: the trail of a card ends where it was hidden from them, and says
only from which zone it came."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from .wording import variant

Json = Any

#: Nobody can follow a card through these. What is in a hand is seen by its owner.
HIDDEN = {"library", "attractions", "schemes", "planes", "outside"}
#: More than happens to one card between two questions.
LONGEST = 8
#: How many of those that went to a hidden zone are remembered.
LAST = 40


@dataclass(frozen=True)
class Step:
    """An object that a card was. Without an id if nobody can tell which of several it was."""

    id: int | None
    zone: str
    owner: int | None

    def seen_by(self, player: int, owner: int | None) -> bool:
        return self.id is not None and (
            self.zone not in HIDDEN and (self.zone != "hand" or player == owner)
        )


@dataclass(frozen=True)
class Trail:
    """Never changed, only replaced, so that going back to an earlier one is easy."""

    #: For what is there now: what it is, and before that what it was, the last first.
    steps: dict[int, tuple[Step, ...]] = field(default_factory=dict)
    #: What went to a hand or a library, and where.
    gone: tuple[tuple[tuple[Step, ...], str], ...] = ()

    @staticmethod
    def start(observed: Iterable[Json]) -> Trail:
        """At the start of a game, from what each player sees."""
        steps: dict[int, tuple[Step, ...]] = {}
        for player, o in enumerate(observed):
            zones = {z: o[z] for z in ("battlefield", "stack", "exile", "command")}
            zones |= {z: o["players"][player][z] for z in ("hand", "graveyard")}
            zones["outside"] = o["players"][player]["sideboard"]
            for zone, there in zones.items():
                steps |= {c["id"]: (Step(c["id"], zone, c["owner"]),) for c in there}
        return Trail(steps)

    def after(self, entries: Iterable[Json]) -> Trail:
        """With what these entries of the log say."""
        steps, gone, drawer = dict(self.steps), [*self.gone], None
        for entry in entries:
            for event in entry.get("Events", []):
                name, move = variant(event)
                if name == "Draw":
                    drawer = move["player"]
                if name != "Move" or move["became"] is None:
                    continue
                # What the log hasn't mentioned was in a library: it got its id when that was shuffled.
                # What it was stays known: casting it can be undone, and then it is that again. [CR 734.1]
                old = steps.get(move["obj"], (Step(move["obj"], "library", None),))
                owner = old[0].owner
                if owner is None and move["cause"] == "Draw":
                    owner = drawer
                to = move["to"].lower()
                if to in HIDDEN or to == "hand":
                    gone.append((old, to))
                if to in HIDDEN:
                    continue
                if move["random"]:
                    old = (Step(None, old[0].zone, owner),)
                for new in (move["became"], *move.get("also", [])):
                    steps[new] = (Step(new, to, owner), *old)[:LONGEST]
        return Trail(steps, tuple(gone[-LAST:]))

    def of(self, cards: Iterable[Json], player: int) -> dict[int, Json]:
        """For each of these cards that this player sees: what it was before, the last first, and
        then the zone where it couldn't be seen."""
        out = {}
        for c in cards:
            was: list[int] = []
            hidden = None
            for step in self.steps.get(c["id"], ())[1:]:
                if step.id is None or not step.seen_by(player, c["owner"]):
                    hidden = step.zone
                    break
                was.append(step.id)
            if was or hidden:
                out[c["id"]] = {"was": was, "from": hidden}
        return out

    def left(self, player: int) -> dict[int, str]:
        """Where those went that this player saw before, and can't see any more."""
        out = {}
        for steps, to in self.gone:
            for step in steps:
                if step.id is None or not step.seen_by(player, step.owner):
                    break
                out[step.id] = to
        return out
