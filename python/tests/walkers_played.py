"""Planeswalkers played by the lines of a table, with three players, through the playtester's session.

After every line all that has changed must have been said: whatever isn't, is a mistake. The language:

  # Name                      the planeswalker, which p0 has. `# Name (transformed)`, `(loyalty 7)`.
  p1 hand: Shock; Opt         for all abilities of this card, instead of what is in `USUAL`
  +1 -> Hill Giant; yes       activate it: its cost as printed, and the answers as in `script.GUIDE`, players being p0, p1, p2
  : p1 life -3; X dies        then what has changed, apart from its own loyalty (paid for its cost)
  -3 | p0 hand: Opt           another ability, in a new game; what follows `|` is only for this one
  to p1 upkeep; cast X -> Y   go on with that game: also `activate`, `play`, `attack X at p1 / Wall blocks X`, `resolve`, `p1 cast X`
                              or use the ability of an `emblem -> picks`
  = Hill Giant 3/3            as in `script.GUIDE`, about what matters only
  ~ why                       nothing to see at once
  ?                           what has changed at once is random: only what follows is looked at
"""

from __future__ import annotations

import copy
import json
import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from several_players import Several

import mtg_sim
from mtg_playtest import script
from mtg_playtest.decks import Imported
from mtg_playtest.oracle import Texts
from mtg_playtest.script import Wrong
from mtg_playtest.session import Session, variant

TEXTS = Texts()
BASICS = script.BASICS
USUAL = {
    "p0 board": "Runeclaw Bear; Memnite; Greed",
    "p1 board": "Hill Giant; Wind Drake; Sol Ring",
    "p2 board": "Craw Wurm; Ornithopter",
    "p0 hand": "Shock; Elvish Mystic",
    "p1 hand": "Cancel; Grizzly Bears",
    "p2 hand": "Divination",
    "p0 library": "Serra Angel; Mind Stone; Opt; Mountain; Centaur Courser; Naturalize; Glorious Anthem",
    "p1 library": "Air Elemental; Swamp; Negate",
    "p2 library": "Murder; Gray Ogre",
    "p0 graveyard": "Savannah Lions; Lightning Strike; Bonesplitter",
    "p1 graveyard": "Scathe Zombies; Counterspell",
    "p2 graveyard": "Goblin Piker",
    "p0 lands": "4 Plains; 4 Island; 4 Swamp; 4 Mountain; 4 Forest",
    "p1 lands": "Plains; Island; Swamp; Mountain; Forest",
    "p2 lands": "Plains; Island; Swamp; Mountain; Forest",
}
COST = re.compile(r"(start|[+-]?(?:\d+|X))(?: #(\d+))?(?: X=(\d+))?(?: -> (.*))?")
WORDS = {"white", "blue", "black", "red", "green"}


@dataclass
class Row:
    """One loyalty ability, activated in a game of its own."""

    card: str
    setup: dict[str, str]
    cost: str
    lines: list[str] = field(default_factory=list)

    @property
    def title(self) -> str:
        return f"{self.card}: {self.cost}"


def rows(table: str) -> Iterator[Row]:
    card, common = "", dict[str, str]()
    row: Row | None = None
    for line in map(str.strip, table.splitlines()):
        if not line or line.startswith("//"):
            continue
        setup = re.fullmatch(r"(p\d \w+|step): (.*)", line)
        if line.startswith("# "):
            if row:
                yield row
            row, card, common = None, line[2:], {}
        elif setup and not row:
            common[setup[1]] = setup[2]
        elif COST.fullmatch(line.split(" | ")[0]):
            if row:
                yield row
            cost, *own = line.split(" | ")
            row = Row(card, common | dict(o.split(": ", 1) for o in own), cost)
        else:
            assert row, line
            row.lines.append(line)
    if row:
        yield row


# ---- What there is, as data that can be compared ----


def loyalties(name: str) -> list[str]:
    """The loyalty abilities that are printed on this face, without reminders."""
    card = next(c for n, c in TEXTS.cards.items() if name in (n, *n.split(" // ")))
    face = next((f for f in card.get("card_faces", []) if f["name"] == name), card)
    lines = (plain(line) for line in (face.get("oracle_text") or "").split("\n"))
    return [line for line in lines if re.match(r"[+−]?[\dX]+:", line)]


def plain(text: str) -> str:
    return re.sub(r" ?\([^()]*\)", "", text)


def extra(ability: Any) -> bool:
    """Not a keyword, nor what the engine keeps beside indestructible and hexproof."""
    kind, v = variant(ability)
    if kind == "Cant" and isinstance(v["what"], dict):
        what, whom = variant(v["what"])
        if whom == ["This"] and what == "BeDestroyed":
            return False
        if what == "BeTargeted" and whom["what"] == ["This"] and whom["of"] == "Opponents":
            return False
    return kind != "Keyword"


def look(o: Any) -> dict[str, Any]:
    c = o["chars"]
    words = [variant(a)[1] for a in c["abilities"] if variant(a)[0] == "Keyword"]
    return {
        "name": script.name_of(o),
        "whose": o["controller"],
        "owner": o["owner"],
        "size": None if c["power"] is None else (c["power"], c["toughness"]),
        "tapped": o["tapped"],
        "damage": o["damage"],
        "counters": dict(o["counters"]),
        "keywords": {spaced(w if isinstance(w, str) else variant(w)[0]) for w in words},
        "others": sum(map(extra, c["abilities"])),
        "kinds": {str(w).lower() for k in ("supertypes", "types", "subtypes") for w in c[k]},
        "colors": {w.lower() for w in c["colors"]},
        "token": o["token"],
    }


def spaced(word: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", " ", word).lower()


class State:
    """All that a table can speak of."""

    def __init__(self, t: Played) -> None:
        v = t.view()
        kept = json.loads(t.game.save())
        names = {o["id"]: o for o in kept["objects"]}
        self.players: list[dict[str, Any]] = []
        for p in t.players:
            order = [names[i] for i in reversed(kept["players"][p]["library"])]
            library = [kept["cards"][script.card_index(o)]["def"]["name"] for o in order]
            seen = v["players"][p]
            exile = [o for o in v["exile"] if o["owner"] == p]
            self.players.append(
                {
                    "life": seen["life"],
                    "counters": dict(seen["counters"]),
                    "mana": Counter(m if isinstance(m, str) else str(m) for m in seen["mana"]),
                    "hand": Counter(map(script.name_of, t.view(p)["players"][p]["hand"])),
                    "library": [n.split(" // ")[0] for n in library],
                    "graveyard": Counter(map(script.name_of, seen["graveyard"])),
                    "exile": Counter(map(script.name_of, exile)),
                    "emblems": sum(o["controller"] == p for o in v["command"]),
                }
            )
        self.there = {o["id"]: look(o) for o in v["battlefield"]}
        self.new: list[dict[str, Any]] = []
        self.about = t.name

    # ---- What a table says has changed ----

    def find(self, words: str) -> tuple[Any, str]:
        """The permanent that this begins with, and the rest."""
        whose, rest = None, words.removeprefix("token ")
        token = rest != words
        if m := re.match(r"p(\d) (.+)", words):
            whose, rest = int(m[1]), m[2]
        best: tuple[Any, str] | None = None
        for key, o in [*self.there.items(), *((-1 - i, o) for i, o in enumerate(self.new))]:
            fits = whose in (None, o["whose"]) and f"{rest} ".startswith(o["name"] + " ")
            if (
                fits
                and (o["token"] or not token)
                and (best is None or len(o["name"]) > len(rest) - len(best[1]) - 1)
            ):
                best = key, rest[len(o["name"]) + 1 :]
        if best is None:
            raise Wrong(f"no such permanent: {words}")
        return best

    def leaves(self, key: Any) -> dict[str, Any]:
        o: dict[str, Any] = self.there.pop(key) if key >= 0 else self.new.pop(-1 - key)
        return o

    def put(self, name: str, p: int, where: str) -> None:
        zones = self.players[p]
        if where in ("hand", "graveyard", "exile"):
            zones[where][name] += 1
        elif where == "top":
            zones["library"].insert(0, name)
        elif where == "third":
            zones["library"].insert(2, name)
        elif where == "bottom":
            zones["library"].append(name)
        else:
            raise Wrong(f"unknown zone {where}")

    def take(self, name: str, p: int, where: str) -> None:
        zones = self.players[p]
        if zones[where].count(name) if where == "library" else zones[where][name]:
            if where == "library":
                zones["library"].remove(name)
            else:
                zones[where][name] -= 1
        else:
            raise Wrong(f"{name} isn't in p{p}'s {where}")

    def change(self, said: str) -> None:
        if m := re.fullmatch(r"p(\d) draws (\d+)", said):
            self.top(int(m[1]), int(m[2]), "hand")
        elif m := re.fullmatch(r"p(\d) mills (\d+)", said):
            self.top(int(m[1]), int(m[2]), "graveyard")
        elif m := re.fullmatch(r"p(\d) exiles top (\d+)", said):
            self.top(int(m[1]), int(m[2]), "exile")
        elif m := re.fullmatch(r"p(\d) bottoms (\d+)( any)?", said):
            cards = self.players[int(m[1])]["library"]
            n = int(m[2])
            cards[:] = cards[n:] + cards[:n]
            if m[3]:
                self.players[int(m[1])]["loose"] = n
        elif m := re.fullmatch(r"p(\d) pays (\d+)", said):
            self.players[int(m[1])]["pays"] = int(m[2])
        elif m := re.fullmatch(r"p(\d) (hand|graveyard|library) (exiled|discarded)", said):
            zones = self.players[int(m[1])]
            zones["exile" if m[3] == "exiled" else "graveyard"].update(zones[m[2]])
            zones[m[2]] = [] if m[2] == "library" else Counter()
        elif said.startswith("each "):
            name = said[5:].removeprefix("token ")
            there = [*self.there.items(), *((-1 - i, o) for i, o in enumerate(self.new))]
            for k, o in reversed(there):
                if f"{name} ".startswith(o["name"] + " ") and (o["token"] or name == said[5:]):
                    self.permanent(k, name[len(o["name"]) + 1 :])
        elif m := re.fullmatch(r"p(\d) life ([+-]\d+)", said):
            self.players[int(m[1])]["life"] += int(m[2])
        elif m := re.fullmatch(r"p(\d) mana (\w+)", said):
            self.players[int(m[1])]["mana"].update(LETTER[x] for x in m[2])
        elif m := re.fullmatch(r"p(\d) emblem", said):
            self.players[int(m[1])]["emblems"] += 1
        elif m := re.fullmatch(r"p(\d) shuffles", said):
            self.players[int(m[1])]["any order"] = True
        elif m := re.fullmatch(r"p(\d) discards (.+)", said):
            self.take(m[2], int(m[1]), "hand")
            self.put(m[2], int(m[1]), "graveyard")
        elif m := re.fullmatch(r"p(\d) counter (\w+) ([+-]\d+)", said):
            c = self.players[int(m[1])]["counters"]
            c[m[2]] = c.get(m[2], 0) + int(m[3])
        elif m := re.fullmatch(
            r"p(\d) (hand|library|graveyard|exile) (.+) to (?:p(\d) )?(\w+)", said
        ):
            p = int(m[1])
            self.take(m[3], p, m[2])
            if m[5] == "board":
                self.new.append({"name": m[3], "whose": int(m[4] or p), "owner": p, "any": True})
                self.new[-1] |= {"counters": {}, "tapped": False, "damage": 0, "token": False}
            else:
                self.put(m[3], p, m[5])
        elif m := re.fullmatch(r"p(\d) gets (?:(\d+) )?(.+?) (?:(-?\d+/-?\d+) )?\[(.*)\]", said):
            self.new += [self.token(int(m[1]), m[3], m[4], m[5]) for _ in range(int(m[2] or 1))]
        elif m := re.fullmatch(r"(p\d|all) (land|creature|artifact|permanent|other)s (.+)", said):
            whose = None if m[1] == "all" else int(m[1][1])
            there = [*self.there.items(), *((-1 - i, o) for i, o in enumerate(self.new))]
            for k, o in reversed(there):
                kinds = {"permanent", *o.get("kinds", ())}
                if o["name"] != self.about:
                    kinds.add("other")
                if whose in (None, o["whose"]) and m[2] in kinds:
                    self.permanent(k, m[3])
        else:
            self.permanent(*self.find(said))

    def top(self, p: int, n: int, where: str) -> None:
        for _ in range(n):
            self.put(self.players[p]["library"].pop(0), p, where)

    @staticmethod
    def token(p: int, name: str, size: str | None, words: str) -> dict[str, Any]:
        """[white, flying, tapped, others 1, artifact, Cat Soldier]: its subtypes are its name
        unless some begin with a capital. A creature if it has a size."""
        all_words = [w.strip() for w in words.split(",") if w.strip()]
        o: dict[str, Any] = {
            "name": name,
            "whose": p,
            "owner": p,
            "size": size and tuple(map(int, size.split("/"))),
            "tapped": False,
            "damage": 0,
            "counters": {},
            "keywords": set(),
            "others": 0,
            "kinds": set() if size is None else {"creature"},
            "colors": set(),
            "token": True,
        }
        named = False
        for w in all_words:
            if w in WORDS:
                o["colors"].add(w)
            elif w in ("artifact", "enchantment", "legendary", "creature", "land"):
                o["kinds"].add(w)
            elif w == "noncreature":
                o["kinds"].discard("creature")
            elif w == "tapped":
                o["tapped"] = True
            elif m := re.fullmatch(r"damage (\d+)", w):
                o["damage"] = int(m[1])
            elif m := re.fullmatch(r"others (\d+)", w):
                o["others"] = int(m[1])
            elif w[0].isupper():
                named = True
                o["kinds"] |= {x.lower() for x in w.split()}
            else:
                o["keywords"].add(w)
        if not named:
            o["kinds"] |= {x.lower() for x in name.split()}
        return o

    def permanent(self, key: Any, what: str) -> None:
        o = self.there[key] if key >= 0 else self.new[-1 - key]
        if what in ("dies", "exiled", "to hand", "to top", "to third", "to bottom", "gone"):
            self.leaves(key)
            where = {"dies": "graveyard", "exiled": "exile"}.get(what, what[3:])
            if not o["token"] and what != "gone":
                self.put(o["name"], o["owner"], where)
        elif m := re.fullmatch(r"(-?\d+)/(-?\d+)", what):
            o["size"] = int(m[1]), int(m[2])
        elif m := re.fullmatch(r"([+-]\d+)/([+-]\d+)", what):
            o["size"] = o["size"][0] + int(m[1]), o["size"][1] + int(m[2])
        elif what in ("tapped", "untapped"):
            o["tapped"] = what == "tapped"
        elif m := re.fullmatch(r"damage (\d+)", what):
            o["damage"] += int(m[1])
        elif m := re.fullmatch(r"counter (.+) ([+-]?\d+)", what):
            n = int(m[2])
            o["counters"][m[1]] = o["counters"].get(m[1], 0) + n
            if not o["counters"][m[1]]:
                del o["counters"][m[1]]
            if (k := re.fullmatch(r"([+-]\d+)/([+-]\d+)", m[1])) and o.get("size"):
                o["size"] = o["size"][0] + int(k[1]) * n, o["size"][1] + int(k[2]) * n
        elif m := re.fullmatch(r"(has|lacks) (.+)", what):
            for w in m[2].split(", "):
                (o["keywords"].add if m[1] == "has" else o["keywords"].discard)(w)
        elif m := re.fullmatch(r"(is|isnt) (.+)", what):
            for w in m[2].lower().split(", "):
                group = o["colors"] if w in WORDS else o["kinds"]
                (group.add if m[1] == "is" else group.discard)(w)
        elif m := re.fullmatch(r"others ([+-]\d+)", what):
            o["others"] += int(m[1])
        elif m := re.fullmatch(r"to p(\d)", what):
            o["whose"] = int(m[1])
        elif m := re.fullmatch(r"turns into (.+)", what):
            fresh = {k: o[k] for k in ("whose", "owner", "counters", "tapped", "damage", "token")}
            self.there[key] = {**fresh, "name": m[1], "any": True}
        elif what == "again":
            # It has left and come back: another object, as it is printed.
            self.leaves(key)
            kept = {k: o[k] for k in ("name", "owner", "token")}
            fresh = {"whose": o["owner"], "counters": {}, "tapped": False, "damage": 0}
            self.new.append({**kept, **fresh, "any": True})
        else:
            raise Wrong(f"unknown: {o['name']} {what}")

    # ---- Whether that is what has happened ----

    def against(self, now: State) -> list[str]:
        """The differences between what was said and what there is now."""
        out = []
        for p, (said, got) in enumerate(zip(self.players, now.players, strict=True)):
            shuffled, loose = said.pop("any order", False), said.pop("loose", 0)
            pays = said.pop("pays", None)
            if pays is not None:
                # Whichever lands it was.
                lands = [
                    k for k, o in self.there.items() if o["whose"] == p and "land" in o["kinds"]
                ]
                there = [k for k in lands if k in now.there]
                tapped = [sum(x[k]["tapped"] for k in there) for x in (self.there, now.there)]
                if tapped[1] - tapped[0] != pays:
                    out.append(f"p{p} has paid {tapped[1] - tapped[0]}, not {pays}")
                for k in there:
                    self.there[k]["tapped"] = now.there[k]["tapped"]
            for k in got:
                a, b = said[k], got[k]
                if k == "library" and shuffled:
                    a, b = Counter(a), Counter(b)
                elif k == "library" and loose:
                    a, b = ([*x[:-loose], *sorted(x[-loose:])] for x in (a, b))
                if isinstance(a, Counter):
                    more, less = b - a, a - b
                    if more or less:
                        out.append(
                            f"p{p} {k}: also {list(more.elements())}, not {list(less.elements())}"
                        )
                elif a != b:
                    same = isinstance(a, list) and len(a) == len(b)
                    a, b = (a[:8], b[:8]) if isinstance(a, list) else (a, b)
                    out.append(f"p{p} {k}: said {a}, is {b}{' (order)' if same else ''}")
        for key, a in self.there.items():
            if key not in now.there:
                out.append(f"{a['name']} (p{a['whose']}) has left")
            else:
                out += different(a, now.there[key])
        fresh = [o for k, o in now.there.items() if k not in self.there]
        for a in self.new:
            like = [o for o in fresh if (o["name"], o["whose"]) == (a["name"], a["whose"])]
            found = next((o for o in like if not different(a, o)), like[0] if like else None)
            if found is None:
                out.append(f"no new {a['name']} for p{a['whose']}")
            else:
                fresh.remove(found)
                out += different(a, found)
        out += [f"also new: {o}" for o in fresh]
        return out


LETTER = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green", "C": "Colorless"}


def different(a: dict[str, Any], b: dict[str, Any]) -> list[str]:
    keys = [k for k in a if k != "any"]
    return [f"{a['name']} {k}: said {a[k]}, is {b[k]}" for k in keys if a[k] != b[k]]


# ---- The game ----


class Played(Several):
    def __init__(self, row: Row) -> None:
        setup = USUAL | row.setup
        self.name = row.card
        how: dict[str, Any] = {}
        notes = []
        while m := re.fullmatch(r"(.+) \(([^()]+)\)", self.name):
            self.name = m[1]
            notes.append(m[2])
        m = COST.fullmatch(row.cost)
        assert m
        self.cost, self.nth, self.x = m[1], int(m[2] or 1) - 1, int(m[3] or 0)
        self.picks = [p.strip() for p in (m[4] or "").split(";") if p.strip()]
        idle = self.cost == "start"
        paid = self.x if self.cost[-1] == "X" else 0 if idle else abs(int(self.cost))
        loyalty, seed, in_hand = 20 if paid > 9 else 10, 1, False
        for n in notes:
            if k := re.fullmatch(r"loyalty (\d+)", n):
                loyalty = int(k[1])
            elif k := re.fullmatch(r"seed (\d+)", n):
                seed = int(k[1])
            elif n == "hand":
                in_hand = True
            else:
                how[n] = True
        self.loyalty = loyalty
        self.change = -self.x if self.cost == "-X" else 0 if idle else int(self.cost)
        # Its name on the table may be that of its back.
        front = TEXTS.cards.get(self.name) or next(
            c for n, c in TEXTS.cards.items() if self.name in n.split(" // ")
        )
        faces = [f["name"] for f in front.get("card_faces") or [front]]
        if self.name != front["name"] and self.name != faces[0]:
            how["transformed"] = True
        self.text = TEXTS.of(self.name) or ""
        known: dict[str, Any] = {}
        sides = []
        self.players = range(3)
        for p in self.players:
            board = [
                *script.permanents(setup[f"p{p} lands"], known),
                *script.permanents(setup[f"p{p} board"], known),
            ]
            hand = script.listed(setup[f"p{p} hand"])
            library = setup[f"p{p} library"]
            rest = [] if library.startswith("only ") else ["Wastes"] * 20
            if p == 0 and in_hand:
                hand.append(faces[0])
            elif p == 0:
                creature = idle and self.name == faces[0] and "Creature" in front["type_line"]
                counters = {} if creature else {"loyalty": loyalty}
                board.append(mtg_sim.Permanent(faces[0], counters=counters, **how))
            sides.append(
                mtg_sim.Side(
                    board,
                    library=script._Ordered([*script.listed(library.removeprefix("only ")), *rest]),
                    life=int(setup.get(f"p{p} life", 20)),
                    exile=script.listed(setup.get(f"p{p} exile", "")),
                    hand=hand,
                    graveyard=script.listed(setup[f"p{p} graveyard"]),
                )
            )
        step: Any = script.STEPS[setup.get("step", "main")]
        position = mtg_sim.Position(sides, step=step, turn=7, ordered=True)
        self.session = Session(
            Imported(), ("human",) * 3, seed=seed, texts=TEXTS, position=position,
            stop_always=True, ask_all=True,
        )  # fmt: skip
        self.asked, self.lines = [], []
        #: The loyalty abilities that were activated, as the page says them.
        self.said: list[str] = []
        #: What each player sees now.
        self.seen: dict[int, Any] = {}

    def view(self, player: int = 0) -> Any:
        if player not in self.seen:
            self.seen[player] = super().view(player)
        return self.seen[player]

    def submit(self, answer: Any) -> None:
        self.seen = {}
        super().submit(answer)

    def copy(self) -> Any:
        t: Any = object.__new__(Played)
        t.__dict__.update(self.__dict__)
        t.seen = {}
        t.asked = []
        t.session = object.__new__(Session)
        t.session.__dict__.update(self.session.__dict__)
        t.session._game = self.game.copy()
        return t

    def turn_to(self, player: int) -> None:
        for _ in self.players:
            d = self.decision()
            if d is None or d["reason"] != "Priority" or d["decider"] == player:
                return
            self.passes()

    def offered(self, player: int = 0) -> list[str]:
        """The loyalty abilities that the page offers."""
        q = self.session.view(player)["question"]
        starts = f"{self.name} — "
        found = [o["text"] for o in (q or {}).get("options", [])]
        return [t[len(starts) :] for t in found if re.match(re.escape(starts) + r"[+−]?[\dX]+:", t)]

    def loyal(self) -> None:
        """Click on the ability."""
        self.turn_to(0)
        q = self.session.view(0)["question"]
        if q is None:
            raise Wrong(f"p0 is asked nothing: {self.decision()}"[:300])
        starts = f"{self.name} — {self.cost.replace('-', '−')}:"
        found = [i for i, o in enumerate(q["options"]) if o["text"].startswith(starts)]
        if len(found) <= self.nth:
            raise Wrong(f"not offered: {starts} among {self.offered()}")
        self.said.append(plain(q["options"][found[self.nth]]["text"][len(self.name) + 3 :]))
        self.seen = {}
        self.session.pick(0, found[self.nth])
        if self.session._picks:
            raise Wrong("more than a click")
        picks = [str(self.x), *self.picks] if self.x else list(self.picks)
        self.settle(picks)
        if picks:
            raise Wrong(f"never asked for: {picks}")

    def do(self, line: str) -> None:
        line, _, given = line.partition(" -> ")
        hold = given.endswith(" ...") or line.endswith(" ...")
        given, line = given.removesuffix(" ..."), line.removesuffix(" ...")
        picks = [p.strip() for p in given.split(";") if p.strip()]
        who = 0
        if m := re.fullmatch(r"p(\d) (.+)", line):
            who, line = int(m[1]), m[2]
        verb, _, rest = line.partition(" ")
        if verb == "to":
            m = re.fullmatch(r"(?:p(\d) )?(\w+)", rest)
            assert m, line
            self.until(m[2], *picks, active=None if m[1] is None else int(m[1]))
        elif verb == "attack":
            rest, _, blocks = rest.partition(" / ")
            pairs = dict(x.split(" at ") for x in script.listed(rest))
            blocked = dict(x.split(" blocks ") for x in script.listed(blocks))
            self.attacks(pairs, *picks, blocks=blocked)
        elif verb == "resolve":
            self.resolve(*picks)
        elif verb == "loyalty":
            m = re.fullmatch(r"(\S+)(?: #(\d+))?", rest)
            assert m
            self.cost, self.nth, self.x, self.picks = m[1], int(m[2] or 1) - 1, 0, picks
            self.loyal()
        elif verb == "emblem":
            self.turn_to(0)
            d = self.decision()
            options = [variant(o) for o in d["kind"]["Choose"]["options"]]
            own = {o["id"] for o in self.view()["command"]}
            [i] = [i for i, (k, v) in enumerate(options) if k == "Activate" and v["obj"] in own]
            self.submit({"Choose": i})
            self.settle(picks)
            if picks:
                raise Wrong(f"never asked for: {picks}")
        elif verb in ("cast", "activate", "play"):
            nth = 0
            if m := re.fullmatch(r"(.+) #(\d+)", rest):
                rest, nth = m[1], int(m[2]) - 1
            self.act(who, verb, rest, picks, nth, hold)
        else:
            raise Wrong(f"unknown: {line}")

    def check(self, line: str) -> None:
        if m := re.fullmatch(r"p(\d) (can|cant) (cast|activate|play|attack) (.+)", line):
            self.can(int(m[1]), m[2] == "can", m[3], m[4])
        elif m := re.fullmatch(r"p(\d) (hand|graveyard|exile|library) size (\d+)", line):
            script.expect(self.sizes(m[2])[int(m[1])], int(m[3]))
        elif m := re.fullmatch(r"turn (\d+)", line):
            script.expect(self.view()["turn"], int(m[1]))
        elif line == "loyalty spent":
            script.expect(self.offered(), [])
        elif m := re.fullmatch(r"p(\d) decides for p(\d)", line):
            self.turn_to(int(m[1]))
            d = self.decision()
            script.expect((d["decider"], d["player"]), (int(m[1]), int(m[2])))
        elif m := re.fullmatch(r"p(\d) won", line):
            script.expect(json.loads(self.game.outcome() or "{}").get("result"), {"Win": int(m[1])})
        elif m := re.fullmatch(r"p(\d) lost", line):
            if not self.view()["players"][int(m[1])]["lost"]:
                raise Wrong("they are still there")
        elif m := re.fullmatch(r"p(\d) cant aim (.+) at (.+)", line):
            try:
                self.copy().cast(m[2], m[3], by=int(m[1]), hold=True)
            except (Wrong, AssertionError):
                return
            raise Wrong("it can")
        elif m := re.fullmatch(r"p(\d) (\w+)(?: (.+))?", line):
            self.player(int(m[1]), m[2], m[3] or "")
        elif m := re.fullmatch(r"no (.+)", line):
            if self.named(m[1]):
                raise Wrong("it is there")
        else:
            self.permanent(line)


LASTING = ("size", "keywords", "kinds", "colors", "whose", "others")


def lasts(t: Played, begun: State, done: State) -> list[str]:
    """What became of permanents that were there lasts as long as the text says."""

    def what(s: State, key: int) -> dict[str, Any]:
        o = s.there[key]
        n = {c: v for c, v in o["counters"].items() if re.fullmatch(r"[+-]\d+/[+-]\d+", c)}
        more = [sum(int(c.split("/")[i]) * v for c, v in n.items()) for i in (0, 1)]
        size = o["size"] and (o["size"][0] - more[0], o["size"][1] - more[1])
        keywords = o["keywords"] - set(o["counters"])
        return {k: o[k] for k in LASTING} | {"size": size, "keywords": keywords}

    changed = [k for k in begun.there if k in done.there and what(begun, k) != what(done, k)]
    if not changed:
        return []
    said = t.said[0].lower()
    out = []
    ends = "until end of turn" in said, "until your next turn" in said
    for at, over in ((1, ends[0]), (0, any(ends))):
        t.until("upkeep", active=at)
        now = State(t)
        for k in changed:
            if k in now.there:
                want = what(begun if over else done, k)
                if want != (got := what(now, k)):
                    out.append(f"in p{at}'s upkeep: {now.there[k]['name']}: {want}, but is {got}")
    return out


def play(row: Row) -> tuple[list[str], list[str]]:
    """The texts of the abilities on the page, and what is wrong."""
    at, wrong = "the start", []
    t: Played | None = None
    try:
        t = Played(row)
        begun = done = before = State(t)
        at = row.cost
        first, i = row.cost != "start", 0
        if first:
            t.loyal()
        while first or i < len(row.lines):
            if not first:
                at = row.lines[i]
                if at.startswith("= "):
                    t.check(at[2:])
                    i += 1
                    continue
                if at.startswith("~"):
                    i += 1
                    continue
                before = State(t)
                t.asked = []
                t.do(at)
                i += 1
            if first and row.lines and row.lines[0].startswith("?"):
                first, i = False, 1
                continue
            exact = i < len(row.lines) and row.lines[i].startswith(":")
            if first or exact:
                want = copy.deepcopy(before)
                said = [x.strip() for x in row.lines[i][1:].split(";")] if exact else []
                if first and not any(
                    s.startswith(t.name + " ") and s.split(" ")[-1] in ("gone", "again", "exiled")
                    for s in said
                ):
                    key, _ = want.find(f"p0 {t.name}")
                    if t.loyalty + t.change > 0:
                        want.permanent(key, f"counter loyalty {t.change:+}") if t.change else None
                    else:
                        want.permanent(key, "dies")
                for s in filter(None, said):
                    want.change(s)
                now = State(t)
                done = now if first else done
                wrong += [f"{at}: {x}" for x in want.against(now)]
                i += exact
            first = False
        if row.cost != "start" and len(row.lines) == 1 and row.lines[0].startswith(":"):
            wrong += lasts(t, begun, done)
        t.game.check_invariants()
        for p in t.players:
            t.session.view(p)
        if not row.lines:
            wrong.append("nothing is said to have changed")
    except (Wrong, AssertionError, ValueError, KeyError, IndexError, StopIteration) as e:
        wrong.append(f"{at}: {type(e).__name__} {e}")
    if wrong and t:
        wrong += [f"asked {a}" for a in t.asked[-6:]]
    return t.said if t else [], wrong
