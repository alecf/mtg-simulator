"""What has happened in a game, told to one player in words.

It reads the log of the engine, which knows everything, so names come only from what this player has
observed. What they haven't seen is "a card". It also says which of these things are worth a moment of
their own while an opponent plays: a beat."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from .wording import variant

Json = Any
#: Text, or `{"card": name}`.
Parts = list[Json]

#: The later ones are what a moment is about if several things happen in it.
BEATS = ("resolve", "damage", "land", "ability", "spell", "block", "attack", "turn")


@dataclass(frozen=True)
class Seen:
    """An object as this player saw it last."""

    name: str
    zone: str
    owner: int
    controller: int | None
    creature: bool
    token: bool


@dataclass(frozen=True)
class Line:
    kind: str
    who: int | None
    parts: Parts


@dataclass(frozen=True)
class Beat:
    kind: str
    parts: Parts


@dataclass(frozen=True)
class Chronicle:
    """Never changed, only replaced, so that going back to an earlier one is easy."""

    me: int = 0
    seen: dict[int, Seen] = field(default_factory=dict)
    lines: tuple[Line, ...] = ()
    #: What is on the stack, and which of it has been told.
    stack: tuple[int, ...] = ()
    told: frozenset[int] = frozenset()
    #: Whether it began with opening hands, and not in the middle of a game.
    opening: bool = True
    #: What the last step was about, if it was worth a moment.
    beat: Beat | None = None

    @staticmethod
    def start(me: int, observed: Json) -> Chronicle:
        return Chronicle(me, look(observed), opening=not observed["turn"])

    def after(self, entries: Iterable[Json], observed: Json, settled: bool) -> Chronicle:
        """With what these entries of the log say. `settled` is whether nothing is being put on the
        stack just now, so that what is there has its targets."""
        there = look(observed, self.seen)
        teller = _Teller(self.me, self.seen, there, {o["id"]: o for o in observed["stack"]})
        teller.begun = any(x.kind == "turn" for x in self.lines) or not self.opening
        told = set(self.told)
        for entry in entries:
            kind, value = variant(entry)
            if kind == "Decision" and value["reason"] == "Mulligan":
                teller.mulligan(value)
            for event in value if kind == "Events" else []:
                teller.event(*variant(event), told)
        stack = tuple(o["id"] for o in observed["stack"])
        if settled:
            for o in observed["stack"]:
                if o["id"] not in told:
                    told.add(o["id"])
                    teller.arrives(o)
        teller.tokens()
        if gone := [i for i in self.stack if i not in stack and i in self.told]:
            teller.beat("resolve", [*teller.source(gone[-1]), " resolved"])
        return Chronicle(
            self.me,
            {**self.seen, **there},
            (*self.lines, *teller.lines),
            stack,
            frozenset(told & {*stack}),
            self.opening,
            teller.best,
        )


def look(o: Json, before: dict[int, Seen] | None = None) -> dict[int, Seen]:
    """Every object in this observation whose face this player sees. The source of an ability can be
    one that was only there `before`."""
    zones = [(z, o[z]) for z in ("battlefield", "stack", "exile", "command")]
    for p in o["players"]:
        zones += [("hand", p["hand"]), ("graveyard", p["graveyard"])]
        zones.append(("library", [c for _, c in p["library"]]))
    out: dict[int, Seen] = {}
    for zone, cards in zones:
        for c in cards:
            chars = c["face"] or c["chars"]
            of = (c["announced"] or {}).get("source")
            source = None if of is None else out.get(of) or (before or {}).get(of)
            name = chars["name"] or (source.name if source else "")
            out[c["id"]] = Seen(
                name, zone, c["owner"], c["controller"], "Creature" in c["chars"]["types"], c["token"]
            )  # fmt: skip
    return out


class _Teller:
    """Makes the lines for one step."""

    def __init__(
        self, me: int, before: dict[int, Seen], after: dict[int, Seen], stack: dict[int, Json]
    ) -> None:
        self.me, self.before, self.now, self.stack = me, before, after, stack
        self.lines: list[Line] = []
        self.best: Beat | None = None
        #: Whether somebody has had a turn.
        self.begun = False

    # ---- Words ----

    def who(self, player: int | None) -> str:
        return "You" if player == self.me else "Opponent"

    def find(self, i: int | None) -> Seen | None:
        return None if i is None else self.now.get(i) or self.before.get(i)

    def name(self, *ids: int | None) -> Parts:
        for i in ids:
            if s := self.find(i):
                return [{"card": s.name}] if s.name else ["a face-down card"]
        return ["a card"]

    def source(self, i: int) -> Parts:
        s = self.find(i)
        return [{"card": s.name}] if s and s.name else ["An ability"]

    def entity(self, e: Json) -> Parts:
        kind, v = variant(e)
        if kind == "Player":
            return ["you" if v == self.me else "the opponent"]
        return self.name(v)

    def list(self, each: Sequence[Parts]) -> Parts:
        """ "2 × Bear, Elf"."""
        count: Counter[str] = Counter()
        first: dict[str, Parts] = {}
        for parts in each:
            key = repr(parts)
            count[key] += 1
            first.setdefault(key, parts)
        out: Parts = []
        for key, n in count.items():
            out += [", "] * bool(out) + [f"{n} × "] * (n > 1) + first[key]
        return out

    def tell(self, kind: str, who: int | None, *parts: Json, beat: str | None = None) -> None:
        said = list(parts)
        self.lines.append(Line(kind, who, said))
        if beat:
            self.beat(beat, said)

    def beat(self, kind: str, parts: Parts) -> None:
        if self.best is None or BEATS.index(kind) >= BEATS.index(self.best.kind):
            self.best = Beat(kind, parts)

    # ---- What happens ----

    def mulligan(self, d: Json) -> None:
        again = d["answer"]["YesNo"]
        did = "took a mulligan" if again else "kept a hand"
        self.tell("quiet", d["player"], f"{self.who(d['player'])} {did}")

    def arrives(self, o: Json) -> None:
        """Something is on the stack that was neither cast nor activated."""
        copied = (o["announced"] or {}).get("source") is None
        verb = " was copied" if copied else " triggered"
        parts = [*self.source(o["id"]), verb, *self.targets(o["id"])]
        self.tell("ability", o["controller"], *parts, beat="ability")

    def targets(self, i: int) -> Parts:
        groups = ((self.stack.get(i) or {}).get("announced") or {}).get("targets", [])
        at = [self.entity(t) for group in groups for t in group]
        return [" → ", *self.list(at)] if at else []

    def tokens(self) -> None:
        new = [
            s
            for i, s in self.now.items()
            if s.token and s.zone == "battlefield" and i not in self.before
        ]
        for player in {s.controller for s in new}:
            made = [[{"card": s.name}] for s in new if s.controller == player]
            self.tell("move", player, f"{self.who(player)} created ", *self.list(made))

    def event(self, name: str, v: Json, told: set[int]) -> None:
        match name:
            case "TurnBegins":
                self.begun = True
                whose = "Your turn" if v["player"] == self.me else "Opponent's turn"
                self.tell(
                    "turn", v["player"], whose + (" (extra)" if v["extra"] else ""), beat="turn"
                )
            case "SpellCast":
                told.add(v["spell"])
                s = self.find(v["spell"])
                who = s.controller if s else None
                self.tell(
                    "spell", who, f"{self.who(who)} cast ", *self.name(v["spell"]),
                    *self.targets(v["spell"]), beat="spell",
                )  # fmt: skip
            case "Activated" if v.get("on_stack") is not None:
                told.add(v["on_stack"])
                self.tell(
                    "ability", v["player"], f"{self.who(v['player'])} activated ",
                    *self.name(v["source"]), *self.targets(v["on_stack"]), beat="ability",
                )  # fmt: skip
            case "Attack" if v["attackers"]:
                each = [self.name(a) for a, _ in v["attackers"]]
                s = self.find(v["attackers"][0][0])
                who = s.controller if s else None
                self.tell(
                    "attack",
                    who,
                    f"{self.who(who)} attacked with ",
                    *self.list(each),
                    beat="attack",
                )
            case "Block" if v["blocks"]:
                for by, attacker in map(_pair, v["blocks"]):
                    self.tell(
                        "attack",
                        v["by"],
                        *self.name(by),
                        " blocked ",
                        *self.name(attacker),
                        beat="block",
                    )
            case "Damage" if v["amount"]:
                s = self.find(v["source"])
                parts = [
                    *self.name(v["source"]),
                    f" dealt {v['amount']} to ",
                    *self.entity(v["target"]),
                ]
                self.tell(
                    "damage",
                    s.controller if s else None,
                    *parts,
                    beat="damage" if v["combat"] else None,
                )
            case "LoseLife" if not v["damage"] and v["amount"]:
                verb = "paid" if v["paid"] else "lost"
                self.tell(
                    "damage", v["player"], f"{self.who(v['player'])} {verb} {v['amount']} life"
                )
            case "GainLife" if v["amount"]:
                self.tell(
                    "damage", v["player"], f"{self.who(v['player'])} gained {v['amount']} life"
                )
            case "LoseGame":
                self.tell("end", v["player"], f"{self.who(v['player'])} lost the game")
            case "Move" if v["became"] is not None:
                self.move(v)

    def move(self, v: Json) -> None:
        old, new = self.before.get(v["obj"]), self.now.get(v["became"])
        it = self.name(v["became"], v["obj"])
        zone = old.zone if old else None
        some = new or old
        owner = some.owner if some else None
        # What was there goes by who had it.
        had = old.controller if old and old.zone == "battlefield" else owner
        match v["cause"], v["to"]:
            case "Draw", _ if not self.begun:
                pass  # An opening hand.
            case "Draw", _:
                # Only its owner sees which card it is, and nobody else is told.
                mine = new is not None and new.owner == self.me and new.zone == "hand"
                who = self.me if mine else 1 - self.me
                self.tell("quiet", who, f"{self.who(who)} drew ", *(it if mine else ["a card"]))
            case "PlayLand", _:
                by = v["controller"] if v["controller"] is not None else owner
                self.tell("land", by, f"{self.who(by)} played ", *it, beat="land")
            case "Discard", _:
                self.tell("move", owner, f"{self.who(owner)} discarded ", *it)
            case "Mill", _:
                self.tell("move", owner, f"{self.who(owner)} milled ", *it)
            case "Sacrifice", _:
                self.tell("move", had, f"{self.who(had)} sacrificed ", *it)
            case "Countered", _:
                self.tell("move", owner, *it, " was countered")
            case "NoTargets", _:
                self.tell("move", owner, *it, " had no legal target")
            case _, "Graveyard" if zone == "battlefield":
                died = old is not None and old.creature
                self.tell("move", had, *it, " died" if died else " went to the graveyard")
            case _, "Exile":
                self.tell("move", had, *it, " was exiled")
            case _, "Hand" if zone in ("battlefield", "graveyard", "exile", "stack"):
                self.tell("move", owner, *it, " returned to hand")
            case _, "Command":
                self.tell("move", owner, *it, " went to the command zone")
            case "Effect", "Battlefield":
                self.tell("move", owner, *it, " entered the battlefield")


def _pair(block: Json) -> tuple[int, int]:
    """Who blocks what, as a pair or with names."""
    if isinstance(block, dict):
        return block["blocker"], block["attacker"]
    return block[0], block[1]
