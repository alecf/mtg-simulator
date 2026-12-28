"""A game of any number of players, in which each does what a test says."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any, Literal

from mtg_playtest import script
from mtg_playtest.session import Session, variant
from mtg_sim import Game, Position, Side
from mtg_sim import _native as native

BASICS = script.BASICS
LANDS = [name for name in BASICS for _ in range(4)]


class Asks:
    """What `script.Table` needs of a `Session`, for more than two."""

    def __init__(self, game: Game) -> None:
        self._game = game._game

    def _decision(self) -> Any:
        raw = self._game.decision()
        return None if raw is None else json.loads(raw)

    _cards = staticmethod(Session._cards)

    def _advance(self) -> None: ...

    def stopped(self) -> None: ...


def side(
    board: str = "", *, hand: str = "", graveyard: str = "", library: str = "", **more: Any
) -> dict[str, Any]:
    return {
        "board": board,
        "hand": hand,
        "graveyard": graveyard,
        "library": library,
        "lands": LANDS,
        **more,
    }


class Several(script.Table):
    """Picks are as in `script.GUIDE`, with `p0`, `p1`, ... for players. `2:yes` is only for the
    player with that number."""

    def __init__(
        self,
        *sides: Mapping[str, Any],
        active: int = 0,
        step: str = "main",
        commander: Literal["Commander"] | None = None,
    ) -> None:
        known: dict[str, Any] = {}
        there = [
            Side(
                [*s["lands"], *script.permanents(s["board"], known)],
                hand=script.listed(s["hand"]),
                graveyard=script.listed(s["graveyard"]),
                library=script._Ordered([*script.listed(s["library"]), *["Wastes"] * 20]),
                life=s.get("life"),
                exile=script.listed(s.get("exile", "")),
                counters=s.get("counters") or {},
            )
            for s in sides
        ]
        at: Any = script.STEPS[step]
        position = Position(there, active=active, step=at, turn=len(sides) * 2 + 1, ordered=True)
        self.whole = Game(position, auto_forced=False, check_invariants=True, commander=commander)
        self.session = Asks(self.whole)  # type: ignore[assignment]
        self.players = range(len(sides))
        self.asked, self.lines = [], []

    # ---- Questions ----

    def fits(self, wanted: str, pick: Any, cards: dict[int, Any], me: int) -> bool:
        if m := re.fullmatch(r"(\d):(.+)", wanted):
            return int(m[1]) == me and self.fits(m[2], pick, cards, me)
        if m := re.fullmatch(r"p(\d)", wanted):
            return f'"Player": {m[1]}}}' in json.dumps(pick)
        # Players have only these names here.
        return '"Player":' not in json.dumps(pick) and super().fits(wanted, pick, cards, me)

    def answer(self, picks: list[str]) -> None:
        # What a test asks for isn't what pays for it.
        d = self.decision()
        paying = d["reason"] in ("ManaAbilities", "SpendMana")
        # Words are compared as they are, not with `fits`.
        if "Name" in d["kind"] and picks and picks[0].startswith(f"{d['decider']}:"):
            picks[0] = picks[0][2:]
        super().answer([] if paying else picks)

    def note(self, d: Any, options: list[str]) -> None:
        seen = list(dict.fromkeys(options))
        self.asked.append(f"p{d['decider']} {d['reason']}: {'; '.join(seen[:10])}")

    def named(self, name: str) -> list[Any]:
        whose = self.players
        if m := re.fullmatch(r"p(\d) (.+)", name):
            whose, name = range(int(m[1]), int(m[1]) + 1), m[2]
        return [
            o for p in whose for o in self.zone(p, "board") if script.same(script.name_of(o), name)
        ]

    # ---- What is done ----

    def act(
        self, who: int, verb: str, name: str, picks: Sequence[str], nth: int, hold: bool
    ) -> None:
        for _ in self.players:
            d = self.decision()
            if d is None or d["reason"] != "Priority" or d["decider"] == who:
                break
            self.passes()
        found = self.options(who, verb, name)
        assert len(found) > nth, f"p{who} can't {verb} {name} now"
        left = list(picks)
        self.submit({"Choose": found[nth]})
        (self.announce if hold else self.settle)(left)
        assert not left, f"never asked for: {left}; {self.asked}"

    def cast(self, name: str, *picks: str, by: int = 0, nth: int = 0, hold: bool = False) -> None:
        self.act(by, "cast", name, picks, nth, hold)

    def activate(
        self, name: str, *picks: str, by: int = 0, nth: int = 0, hold: bool = False
    ) -> None:
        self.act(by, "activate", name, picks, nth, hold)

    def land(self, name: str, *picks: str, by: int = 0) -> None:
        self.act(by, "play", name, picks, 0, False)

    def resolve(self, *picks: str) -> None:
        left = list(picks)
        self.settle(left)
        assert not left, f"never asked for: {left}; {self.asked}"

    def until(self, step: str, *picks: str, active: int | None = None) -> None:
        """Pass until this step begins, and let happen what does so then."""
        left, first = list(picks), self.view()
        while (d := self.decision()) is not None:
            v = self.view()
            there = v["step"] == script.STEPS[step] and active in (None, v["active"])
            there = there and (v["turn"], v["step"]) != (first["turn"], first["step"])
            if d["reason"] != "Priority":
                self.answer(left)
            elif there and not v["stack"]:
                break
            else:
                self.passes()
        assert not left, f"never asked for: {left}; {self.asked}"

    def attacks(self, whom: Mapping[str, str], *picks: str, blocks: Mapping[str, str] = {}) -> None:
        """Until combat is over. "p1" is a player, and all others are permanents."""
        left = list(picks)
        while (d := self.decision()) is not None:
            v = self.view()
            if d["reason"] == "Attackers":
                used: list[int] = []
                pairs = []
                for name, at in whom.items():
                    thing = self.free(name, used)["id"]
                    used.append(thing)
                    to = {"Player": int(at[1])} if re.fullmatch(r"p\d", at) else None
                    pairs.append([thing, to or {"Object": self.the(at)["id"]}])
                self.answer_exactly({"Attack": pairs}, "attack like that")
            elif d["reason"] == "Blockers" and blocks:
                block = [[self.the(b)["id"], self.the(a)["id"]] for b, a in blocks.items()]
                if native.allows(json.dumps(d), json.dumps({"Block": block})):
                    self.submit({"Block": block})
                else:
                    self.answer(left)
            elif d["reason"] != "Priority":
                self.answer(left)
            elif v["step"] == "PostcombatMain" and not v["stack"]:
                break
            else:
                self.passes()
        assert not left, f"never asked for: {left}; {self.asked}"

    # ---- What there is ----

    def life(self) -> list[int]:
        return [p["life"] for p in self.view()["players"]]

    def sizes(self, zone: str) -> list[int]:
        if zone == "library":
            return [p["library_size"] for p in self.view()["players"]]
        return [len(self.zone(p, zone)) for p in self.players]

    def names(self, zone: str = "board", player: int = 0) -> list[str]:
        v = self.view(player)
        found = v["players"][player]["hand"] if zone == "hand" else self.zone(player, zone)
        return sorted(n for n in map(script.name_of, found) if n not in BASICS)

    def size(self, name: str) -> tuple[int, int]:
        c = self.the(name)["chars"]
        return c["power"], c["toughness"]


__all__ = ["LANDS", "Several", "side", "variant"]
