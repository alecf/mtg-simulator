"""The small language for the tests of a card, which are data: a pull request with cards has no code.

They are played through the playtester's own `Session`, so a card that passes also works there.
`GUIDE` is all that somebody who writes tests needs to know.
"""

from __future__ import annotations

import difflib
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

import mtg_sim
from mtg_sim import _native

from .decks import Imported
from .session import Session, departed, halves_of, label, variant

Json = Any

GUIDE = """\
A test is `- title`, then lines. Lists use `;`. `me` is the player with the card, `opp` the other one.
Set up, before anything else (zones: board hand graveyard exile library outside):
  me: Hill Giant; Shock Aura (on Hill Giant); Elf (tapped)   the battlefield; also (sick) (damage 2) (+1/+1 3) (transformed) (commander)
  opp hand: Shock; 2 Island      me library: Shock; Island   top card first, then 30 Wastes
  me life: 5      me lands: 2 Island   instead of 4 of each basic, untapped      start: opp upkeep   instead of my main phase
Do. All of it resolves, unless the line ends with ` ...`; then `resolve` does:
  cast X    cast X -> A; opp; 3; yes    activate X    activate X #2 -> A (its second one)    cast Ice   (of Fire // Ice; so with a back or an Adventure)    play X    opp cast Shock -> Hill Giant
  pay    opp pay   (what a player can pay at any time to end an effect or to ignore one)
  attack X; Y    attack X | Wall blocks X   (or Wall cant block X)    attack X at Jace    to end   (also: my/opp upkeep draw main combat blocks main2 end)
After `->` come the answers to all questions, in order: a name, me, opp, yes, no, a number (X), mode 2, kicked, alt
(another cost), red, or words of the option. Not given: yes to "may", the least of anything else, no kicker.
Check:
  = opp life 17    = me hand Shock; 2 Wastes    = opp graveyard none    = me board A; Treasure   (all but basic lands)
  = me board has A   = me board lacks A   = me count Zombie 2    = me top Shock    = me library 28    = me poison 1
  = me untapped 18   (lands left after paying, of 20)    = opp saw Shock    = opp unseen Shock   (in a hand or library, once revealed)
  = X 3/3    = X has flying    = X lacks haste    = X tapped    = X +1/+1 2    = X loyalty 4    = X damage 2    = X is Goblin   (type, color, token, goaded; or isnt)
  = me can cast X    = me cant activate X #2    = me cant attack X   (or X at Jace)    = cast X targets A; opp   (all legal first targets; `(0 to 3)` after them: how many are chosen)
"""

BASICS = ("Plains", "Island", "Swamp", "Mountain", "Forest")
ZONES = ("board", "hand", "graveyard", "exile", "library", "outside")
STEPS = {
    "upkeep": "Upkeep",
    "draw": "Draw",
    "main": "PrecombatMain",
    "combat": "BeginCombat",
    "blocks": "DeclareBlockers",
    "main2": "PostcombatMain",
    "end": "End",
}
COLORS = {"white": "White", "blue": "Blue", "black": "Black", "red": "Red", "green": "Green"}
#: No test needs more, and a card that never ends shouldn't hold up the others.
LIMIT = 1500


class Wrong(Exception):
    """A test fails, or can't be read."""


@dataclass
class Test:
    title: str
    lines: list[str] = field(default_factory=list)


def tests_in(text: str) -> list[Test]:
    out: list[Test] = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("- "):
            out.append(Test(line[2:]))
        elif line and not line.startswith("//"):
            if not out:
                raise Wrong(f"before the first `- title`: {line}")
            out[-1].lines.append(line)
    return out


def listed(text: str) -> list[str]:
    """ "2 Island; Shock" as three names."""
    out: list[str] = []
    for part in filter(None, (p.strip() for p in text.split(";"))):
        m = re.fullmatch(r"(\d+) (.+)", part)
        out += [m[2]] * int(m[1]) if m else [part]
    return [] if out == ["none"] else out


def permanents(text: str, known: dict[str, mtg_sim.Permanent]) -> list[mtg_sim.Permanent]:
    out = []
    for item in listed(text):
        how: dict[str, Any] = {"counters": {}}
        while m := re.fullmatch(r"(.+?) \(([^()]*)\)", item):
            item, note = m[1], m[2]
            if note in ("tapped", "sick", "transformed", "commander"):
                how[note] = True
            elif note.startswith("on "):
                on = note[3:]
                if on not in ("me", "opp") and on not in known:
                    raise Wrong(f"{on} has to be listed before what is on it")
                how["on"] = ("me", "opp").index(on) if on in ("me", "opp") else known[on]
            elif n := re.fullmatch(r"(.+) (\d+)", note):
                if n[1] == "damage":
                    how["damage"] = int(n[2])
                else:
                    how["counters"][n[1]] = int(n[2])
            else:
                # A name with parentheses of its own.
                item = f"{item} ({note})"
                break
        known[item] = mtg_sim.Permanent(item, **how)
        out.append(known[item])
    return out


class Table:
    """A game that follows the lines of a test."""

    def __init__(self, test: Test) -> None:
        self.asked: list[str] = []
        lines = list(test.lines)
        setup: dict[tuple[int, str], str] = {}
        active, step = 0, "main"
        while lines:
            if m := re.fullmatch(r"start: (?:(my|opp) )?(\w+)", lines[0]):
                active, step = int(m[1] == "opp"), m[2]
            elif m := re.fullmatch(r"(me|opp)(?: (\w+))?:(.*)", lines[0]):
                key = (("me", "opp").index(m[1]), m[2] or "board")
                if key[1] not in (*ZONES, "life", "lands") or key in setup:
                    raise Wrong(f"unknown, or there twice: {lines[0]}")
                setup[key] = m[3].strip()
            else:
                break
            lines.pop(0)
        if step not in STEPS:
            raise Wrong(f"start: one of {', '.join(STEPS)}")
        self.lines = lines
        known: dict[str, mtg_sim.Permanent] = {}
        sides = []
        for p in (0, 1):
            lands = listed(setup.get((p, "lands"), "; ".join(f"4 {b}" for b in BASICS)))
            board = permanents(setup.get((p, "board"), ""), known)
            zones: dict[str, Any] = {
                z: listed(setup.get((p, z), "")) for z in ("hand", "graveyard", "exile")
            }
            life = setup.get((p, "life"))
            top = listed(setup.get((p, "library"), ""))
            # What is on top can't be told by a mapping if a card is there twice, apart.
            cards = _Ordered([*top, *["Wastes"] * 30])
            library: mtg_sim.Deck = cards
            if outside := listed(setup.get((p, "outside"), "")):
                library = mtg_sim.DeckWithSideboard(cards, sideboard=Counter(outside))
            sides.append(
                mtg_sim.Side(
                    [*lands, *board], library=library, life=int(life) if life else None, **zones
                )
            )
        at: Any = STEPS[step]
        position = mtg_sim.Position(sides, active=active, step=at, ordered=True)
        try:
            self.session = Session(
                Imported(),
                ("human", "human"),
                seed=1,
                position=position,
                stop_always=True,
                ask_all=True,
            )
        except ValueError as e:
            why = str(e)
            if m := re.fullmatch(r'unknown card "?(.+?)"?', why):
                near = difflib.get_close_matches(m[1], mtg_sim.card_names(), n=4, cutoff=0.6)
                why += f"; there are {', '.join(near)}" if near else ""
            raise Wrong(why) from None

    # ---- What there is ----

    @property
    def game(self) -> _native.Game:
        return self.session._game

    def decision(self) -> Json:
        return self.session._decision()

    def view(self, player: int = 0) -> Json:
        return json.loads(self.game.observe(player))

    def zone(self, player: int, zone: str) -> list[Json]:
        v = self.view(player)
        if zone in ("hand", "graveyard"):
            found: list[Json] = v["players"][player][zone]
            return found
        who = "owner" if zone == "exile" else "controller"
        return [o for o in v["exile" if zone == "exile" else "battlefield"] if o[who] == player]

    def named(self, name: str) -> list[Json]:
        """Permanents with this name; "my X" and "opp's X" if both have one."""
        players: tuple[int, ...] = (0, 1)
        if m := re.fullmatch(r"(my|opp's) (.+)", name):
            players, name = ((0,) if m[1] == "my" else (1,)), m[2]
        found = [o for p in players for o in self.zone(p, "board") if same(name_of(o), name)]
        return found

    def the(self, name: str) -> Json:
        found = self.named(name)
        if not found:
            raise Wrong(f"{name} isn't on the battlefield")
        return found[0]

    # ---- Questions ----

    def step(self) -> None:
        self.steps = getattr(self, "steps", 0) + 1
        if self.steps > LIMIT:
            raise Wrong("this never ends")

    def submit(self, answer: Json) -> None:
        self.step()
        self.game.submit(json.dumps(answer))
        self.session._advance()
        if self.decision() is None and (why := self.session.stopped()):
            raise Wrong(why)

    def cards(self, player: int) -> dict[int, Json]:
        there = self.session._cards(self.view(player))
        behind = json.loads(self.session._game.abilities_behind(player))
        return {**departed(behind), **there}

    def fits(self, wanted: str, pick: Json, cards: dict[int, Json], me: int) -> bool:
        """Whether an option is what a test asks for."""
        kind, v = variant(pick)
        if kind == "Choose":
            kind, v = variant(v)
        if wanted in ("yes", "no"):
            return kind == wanted.capitalize()
        if kind == "Assign" and (m := re.fullmatch(r"(\d+)(?: to (.+))?", wanted)):
            name = label(pick, cards, me)["text"].partition(" to ")[2]
            to = {"me": "you", "opp": "the opponent"}.get(m[2], m[2])
            return bool(v[1] == int(m[1])) and (to is None or same(name, to))
        about = v[0] if kind in ("Attack", "Assign") else v
        if isinstance(about, dict) and kind in ("Take", "Skip", "Assign"):
            entity, about = variant(about)
            if entity == "Player":
                return wanted == ("me", "opp")[about]
        if kind == "Player":
            return wanted == ("me", "opp")[v]
        if wanted.isdigit():
            return (
                bool(v == int(wanted))
                if kind in ("Number", "Assign")
                else label(pick, cards, me)["text"].endswith(f" {wanted}")
            )
        if m := re.fullmatch(r"mode (\d+)", wanted):
            return kind == "Mode" and v == int(m[1]) - 1
        if m := re.fullmatch(r"kicked(?: (\d+))?", wanted):
            return kind == "OptionalCost" and v == int(m[1] or 1) - 1
        if m := re.fullmatch(r"alt(?: (\d+))?", wanted):
            return kind in ("AlternativeCost", "CastWith") and (
                # What something else lets one pay is numbered from 100 on.
                kind == "CastWith" or v == int(m[1] or 1) - 1 or (v >= 100 and not m[1])
            )
        if wanted in COLORS:
            return bool(v == COLORS[wanted]) or f'"{COLORS[wanted]}"' in json.dumps(pick)
        whose = None
        if m := re.fullmatch(r"(my|opp's) (.+)", wanted):
            whose, wanted = int(m[1] != "my"), m[2]
        if isinstance(about, dict):
            about = next((about[k] for k in ("obj", "source", "card", "on") if k in about), None)
        if isinstance(about, int) and about in cards and kind not in ("Number", "Mode"):
            o = cards[about]
            who = o["owner"] if o["controller"] is None else o["controller"]
            return same(name_of(o), wanted) and whose in (None, who)
        return wanted.lower() in label(pick, cards, me)["text"].lower()

    def answer(self, picks: list[str]) -> None:
        """Answer a question that comes up on the way, with the next picks if they fit."""
        d = self.decision()
        kind, v = variant(d["kind"])
        me = d["decider"]
        cards = self.cards(me)
        # Nobody attacks or blocks unless they have to.
        nobody: Json = {kind: []}
        if kind in ("Attack", "Block") and _native.allows(json.dumps(d), json.dumps(nobody)):
            self.submit(nobody)
            return
        if kind in ("Select", "Gather"):
            chosen: list[Json] = []
            most = v.get("max", len(v["from"]))
            while picks and len(chosen) < most:
                fit = next(
                    (
                        e
                        for e in v["from"]
                        if e not in chosen and self.fits(picks[0], {"Take": e}, cards, me)
                    ),
                    None,
                )
                if fit is None:
                    break
                chosen.append(fit)
                picks.pop(0)
            if picks and picks[0] == "none":
                picks.pop(0)
            self.note(d, [label({"Take": e}, cards, me)["text"][7:] for e in v["from"]])
            if kind == "Select":
                chosen += [e for e in v["from"] if e not in chosen][
                    : max(0, v["min"] - len(chosen))
                ]
            else:
                worth = dict(zip(map(json.dumps, v["from"]), v["worth"], strict=True))
                for e in v["from"]:
                    if sum(worth[json.dumps(c)] for c in chosen) >= v["total"]:
                        break
                    if e not in chosen:
                        chosen.append(e)
            self.submit({"Select": chosen})
            return
        done: list[int] = []
        while True:
            step = json.loads(_native.next_picks(json.dumps(d), done))
            if "Done" in step:
                self.submit(step["Done"])
                return
            options = step["Pick"]
            if kind == "Name":
                texts = [str(n) for n in v["names"]]
                fits = [
                    bool(picks) and (same(t, picks[0]) or picks[0].lower() == f"mode {i}")
                    for i, t in enumerate(texts, 1)
                ]
            else:
                texts = [label(p, cards, me)["text"] for p in options]
                fits = [bool(picks) and self.fits(picks[0], p, cards, me) for p in options]
            if d["reason"] not in ("ManaAbilities", "SpendMana"):
                self.note(d, texts)
            if any(fits):
                picks.pop(0)
                done.append(fits.index(True))
            else:
                done.append(self.usual(options))

    @staticmethod
    def usual(options: list[Json]) -> int:
        """What is chosen if a test doesn't say."""
        for wish in ("Yes", {"Choose": "NormalCost"}, {"Choose": "Done"}):
            if wish in options:
                return options.index(wish)
        return next((i for i, o in enumerate(options) if variant(o)[0] == "Skip"), 0)

    def note(self, d: Json, options: list[str]) -> None:
        seen = list(dict.fromkeys(options))
        more = f" and {len(seen) - 8} more" if len(seen) > 8 else ""
        self.asked.append(
            f"{('me', 'opp')[d['decider']]} {d['reason']}: {'; '.join(seen[:8])}{more}"
        )

    def passes(self) -> None:
        self.submit({"Choose": self.decision()["kind"]["Choose"]["options"].index("Pass")})

    def settle(self, picks: list[str]) -> None:
        """Until nothing is left on the stack."""
        while (d := self.decision()) is not None:
            if d["reason"] != "Priority":
                self.answer(picks)
            elif not self.view()["stack"]:
                break
            else:
                self.passes()

    def announce(self, picks: list[str]) -> None:
        """Only until it is on the stack."""
        while (d := self.decision()) is not None and d["reason"] != "Priority":
            self.answer(picks)

    # ---- What is done ----

    def options(self, player: int, verb: str, name: str) -> list[int]:
        d = self.decision()
        if d is None or d["reason"] != "Priority" or d["decider"] != player:
            return []
        cards = self.cards(player)
        kinds = {
            "cast": ("Cast", "CastAs"),
            "play": ("PlayLand", "PlayBack"),
            "activate": ("Activate", "Special", "TurnFaceUp", "Door"),
        }[verb]
        out = []
        for i, o in enumerate(d["kind"]["Choose"]["options"]):
            kind, v = variant(o)
            obj: Any = v if isinstance(v, int) else (v or {}).get("obj", (v or {}).get("card"))
            if kind in kinds and obj in cards:
                other = self.side(cards[obj], v)
                if same(self.half(cards[obj], v), name) or other and same(other, name):
                    out.append(i)
        return out

    @staticmethod
    def side(o: Json, option: Any) -> str | None:
        """The name of the back or the Adventure, if that is what is cast."""
        form = option.get("form") if isinstance(option, dict) else None
        sides = halves_of(o)
        n = form.get("Side", 0) if isinstance(form, dict) else 0
        name: str | None = sides[n - 1]["name"] if 0 < n <= len(sides) else None
        return name

    @staticmethod
    def half(o: Json, option: Any) -> str:
        """The name of what is cast, which for "Fire // Ice" is one of the two."""
        halves: list[str] = (o["face"] or o["chars"])["name"].split(" // ")
        form = option.get("form") if isinstance(option, dict) else None
        side = form.get("Side", 1) if isinstance(form, dict) else 1
        if o["token"]:
            return name_of(o)
        return halves[side - 1] if side <= len(halves) else halves[0]

    def turn_to(self, player: int) -> None:
        """Let this player do something."""
        d = self.decision()
        if d is not None and d["reason"] == "Priority" and d["decider"] != player:
            before = self.view()
            self.passes()
            after = self.view()
            if (before["turn"], before["step"]) != (after["turn"], after["step"]):
                raise Wrong(f"{('me', 'opp')[player]} gets no chance to do that then")

    def do(self, line: str) -> None:
        hold = line.endswith(" ...")
        line = line.removesuffix(" ...")
        what, _, given = line.partition(" -> ")
        picks = [p.strip() for p in given.split(";") if p.strip()]
        player = 0
        if m := re.fullmatch(r"(me|opp) (.+)", what):
            player, what = ("me", "opp").index(m[1]), m[2]
        verb, _, rest = what.partition(" ")
        if verb in ("cast", "activate", "play"):
            nth = 0
            if m := re.fullmatch(r"(.+) #(\d+)", rest):
                rest, nth = m[1], int(m[2]) - 1
            self.turn_to(player)
            found = self.options(player, verb, rest)
            if nth >= len(found):
                raise Wrong(f"can't {verb} {rest} now" + (f" #{nth + 1}" if nth else ""))
            self.submit({"Choose": found[nth]})
            (self.announce if hold else self.settle)(picks)
        elif verb == "resolve":
            self.settle(picks)
        elif what == "pay":
            self.turn_to(player)
            options = self.decision()["kind"]["Choose"]["options"]
            pays = ("EndEffect", "Ignore", "Offer")
            ways = [i for i, o in enumerate(options) if variant(o)[0] in pays]
            if not ways:
                raise Wrong("there is nothing to pay for")
            self.submit({"Choose": ways[0]})
            self.settle(picks)
        elif verb == "to":
            self.go(rest, picks)
        elif verb == "attack":
            self.attack(player, rest, picks, hold)
        else:
            raise Wrong(f"unknown: {line}")
        if picks:
            raise Wrong(f"never asked for: {'; '.join(picks)}")

    def go(self, where: str, picks: list[str]) -> None:
        m = re.fullmatch(r"(?:(my|opp) )?(\w+)", where)
        if not m or m[2] not in STEPS:
            raise Wrong(f"to: my or opp, and one of {', '.join(STEPS)}")
        first = self.view()
        start = first["turn"], first["step"]
        while (d := self.decision()) is not None:
            v = self.view()
            there = v["step"] == STEPS[m[2]] and (v["turn"], v["step"]) != start
            if m[1]:
                there = there and v["active"] == int(m[1] == "opp")
            if d["reason"] != "Priority":
                self.answer(picks)
            elif there and not v["stack"]:
                return
            else:
                self.passes()
        if not any(re.fullmatch(r"= (?:me|opp) lost", line) for line in self.lines):
            raise Wrong("the game is over")

    def attack(self, player: int, line: str, picks: list[str], hold: bool) -> None:
        """Up to the second main phase, or with ` ...` until attackers are declared."""
        who, _, blocks = line.partition(" | ")
        attack: list[Any] = []
        while (d := self.decision()) is not None and d["reason"] != "Attackers":
            if d["reason"] != "Priority":
                self.answer(picks)
            elif self.view()["step"] in ("PostcombatMain", "End"):
                raise Wrong("nothing can attack")
            else:
                self.passes()
        if d is None or d["decider"] != player:
            raise Wrong("it is not their turn to attack")
        for name in listed(who):
            name, _, at = name.partition(" at ")
            target = {"Object": self.the(at)["id"]} if at else {"Player": 1 - player}
            attack.append([self.free(name, [a for a, _ in attack])["id"], target])
        self.answer_exactly({"Attack": attack}, "attack like that")
        if hold:
            self.settle(picks)
            return
        never = [b.split(" cant block ") for b in listed(blocks) if " cant block " in b]
        wanted = [b.partition(" blocks ")[::2] for b in listed(blocks) if " blocks " in b]
        while (d := self.decision()) is not None:
            v = self.view()
            if d["reason"] == "Blockers":
                for b, a in never:
                    pair = [self.the(b)["id"], self.the(a)["id"]]
                    if _native.allows(json.dumps(d), json.dumps({"Block": [pair]})):
                        raise Wrong(f"{b} can block {a}")
            if d["reason"] in ("Blockers", "BlockPiles") and wanted:
                block: list[list[int]] = []
                for b, a in wanted:
                    block.append([self.free(b, [x for x, _ in block])["id"], self.the(a)["id"]])
                self.answer_exactly({"Block": block}, "block like that")
                wanted = []
            elif d["reason"] != "Priority":
                self.answer(picks)
            elif v["step"] == "PostcombatMain" and not v["stack"]:
                break
            else:
                self.passes()
        if wanted:
            raise Wrong("nothing could block")

    def free(self, name: str, used: list[int]) -> Json:
        found = [o for o in self.named(name) if o["id"] not in used]
        if not found:
            raise Wrong(f"{name} isn't on the battlefield")
        return found[0]

    def answer_exactly(self, answer: Json, what: str) -> None:
        if not _native.allows(json.dumps(self.decision()), json.dumps(answer)):
            raise Wrong(f"can't {what}")
        self.submit(answer)

    # ---- What is checked ----

    def check(self, line: str) -> None:
        if m := re.fullmatch(r"(?:(me|opp) )?(cast|activate) (.+?)(?: #(\d+))? targets (.+)", line):
            self.targets(int(m[1] == "opp"), m[2], m[3], int(m[4] or 1) - 1, m[5])
        elif m := re.fullmatch(r"(me|opp) (can|cant) (cast|activate|play|attack) (.+)", line):
            self.can(("me", "opp").index(m[1]), m[2] == "can", m[3], m[4])
        elif m := re.fullmatch(r"(me|opp) (\w+)(?: (.+))?", line):
            self.player(("me", "opp").index(m[1]), m[2], m[3] or "")
        else:
            self.permanent(line)

    def targets(self, player: int, verb: str, name: str, nth: int, wanted: str) -> None:
        t = self.copy()
        t.turn_to(player)
        found = t.options(player, verb, name)
        if nth >= len(found):
            raise Wrong(f"can't {verb} {name} now")
        t.submit({"Choose": found[nth]})
        while (d := t.decision()) is not None and d["reason"] != "Targets":
            if d["reason"] == "Priority":
                raise Wrong("it asks for no targets")
            t.answer([])
        cards = t.cards(player)
        if m := re.fullmatch(r"(.+) \((\d+) to (\d+)\)", wanted):
            expect([d["kind"]["Select"][k] for k in ("min", "max")], [int(m[2]), int(m[3])])
            wanted = m[1]
        options = [variant(e) for e in d["kind"]["Select"]["from"]]
        got = [("me", "opp")[v] if k == "Player" else name_of(cards[v]) for k, v in options]
        compare([n for n in got if n not in BASICS], listed(wanted))

    def can(self, player: int, yes: bool, verb: str, name: str) -> None:
        t = self.copy()
        if verb == "attack":
            name, _, at = name.partition(" at ")
            thing = t.the(name)["id"]
            whom = {"Object": t.the(at)["id"]} if at else None
            while (d := t.decision()) is not None and d["reason"] != "Attackers":
                if d["reason"] == "Priority" and t.view()["step"] in ("PostcombatMain", "End"):
                    d = None
                    break
                t.passes() if d["reason"] == "Priority" else t.answer([])
            can = d is not None and any(
                a == thing and whom in (None, b) for a, b in d["kind"]["Attack"]["pairs"]
            )
        else:
            t.turn_to(player)
            d = t.decision()
            if d is None or d["reason"] != "Priority" or d["decider"] != player:
                raise Wrong(f"nobody asks {('me', 'opp')[player]} that now: {d and d['reason']}")
            nth = 1
            if m := re.fullmatch(r"(.+) #(\d+)", name):
                name, nth = m[1], int(m[2])
            can = len(t.options(player, verb, name)) >= nth
        if can != yes:
            raise Wrong(f"it {'can' if can else 'cannot'}")

    def copy(self) -> Table:
        t = object.__new__(Table)
        t.asked, t.lines, t.steps = [], [], getattr(self, "steps", 0)
        t.session = object.__new__(Session)
        t.session.__dict__.update(self.session.__dict__)
        t.session._game = self.game.copy()
        return t

    def player(self, p: int, what: str, rest: str) -> None:
        v = self.view(p)["players"][p]
        if what == "life":
            expect(v["life"], int(rest))
        elif what == "library" and rest.isdigit():
            expect(v["library_size"], int(rest))
        elif what == "top":
            state = json.loads(self.game.save())
            order: list[int] = state["players"][p]["library"]
            objects = {o["id"]: o for o in state["objects"] if o["id"] in order}
            defs = [state["cards"][card_index(objects[i])]["def"]["name"] for i in reversed(order)]
            expect(defs[: len(listed(rest))], listed(rest))
        elif what in ("saw", "unseen"):
            seen = self.view(p)["players"]
            found = [c for q in seen for c in [*q["hand"], *(c for _, c in q["library"])]]
            if any(same(name_of(c), rest) for c in found) != (what == "saw"):
                raise Wrong(
                    f"they know {'; '.join(sorted({name_of(c) for c in found})) or 'nothing'}"
                )
        elif what == "untapped" and rest.isdigit():
            lands = [o for o in self.zone(p, "board") if is_a(o, "land") and not o["tapped"]]
            expect(len(lands), int(rest))
        elif what == "count":
            name, _, n = rest.rpartition(" ")
            expect(
                len([o for o in self.zone(p, "board") if same(name_of(o), name) or is_a(o, name)]),
                int(n),
            )
        elif what in ("board", "hand", "graveyard", "exile"):
            names = [name_of(o) for o in self.zone(p, what)]
            if m := re.fullmatch(r"(has|lacks) (.+)", rest):
                left = Counter(n.lower() for n in names)
                missing = [n for n in listed(m[2]) if not left[n.lower()]]
                if missing if m[1] == "has" else len(missing) < len(listed(m[2])):
                    raise Wrong(f"there is {'; '.join(sorted(names)) or 'nothing'}")
                return
            if what == "board":
                names = [n for n in names if n not in BASICS]
            compare(names, listed(rest))
        elif what == "lost":
            result = self.game.outcome()
            if result is None or p in json.loads(result).get("winners", []):
                raise Wrong("they haven't lost")
        elif rest.isdigit():
            expect(v["counters"].get(what, 0), int(rest))
        else:
            raise Wrong(f"unknown: {what}")

    def permanent(self, line: str) -> None:
        for pattern in (
            r"(.+) (-?\d+/-?\d+)",
            r"(.+) (has|lacks|is|isnt) (.+)",
            r"(.+) (tapped|untapped)",
            r"(.+) (\S+) (\d+)",
        ):
            m = re.fullmatch(pattern, line)
            if m and self.named(m[1]):
                break
        else:
            raise Wrong("unknown, or that isn't on the battlefield")
        o = self.the(m[1])
        c = o["chars"]  # Of one that is face down, that is what all see.
        what = m[2]
        if "/" in what and m.re.groups == 2:
            expect(f"{c['power']}/{c['toughness']}", what)
        elif what in ("tapped", "untapped"):
            expect("tapped" if o["tapped"] else "untapped", what)
        elif what in ("has", "lacks"):
            # Not a word in what one of its abilities gives.
            own = [a for a in c["abilities"] if variant(a)[0] in ("Keyword", "Named")]
            abilities = json.dumps(own).lower()
            word = re.sub(r"[ -]", "", m[3]).lower()
            if (f'"{word}"' in abilities) != (what == "has"):
                raise Wrong(f"it {'lacks' if what == 'has' else 'has'} that")
        elif what in ("is", "isnt"):
            if is_a(o, m[3]) != (what == "is"):
                raise Wrong(f"it is {c['colors']} {c['supertypes']} {c['types']} {c['subtypes']}")
        elif what == "damage":
            expect(o["damage"], int(m[3]))
        else:
            expect(o["counters"].get(what, 0), int(m[3]))


class _Ordered(dict[str, int]):
    """A deck in this order, although a name can be there twice."""

    def __init__(self, names: list[str]) -> None:
        super().__init__(Counter(names))
        self.names = names

    def items(self) -> Any:
        return [(n, 1) for n in self.names]


def card_index(o: Json) -> int:
    index: int = o["kind"]["Card"]
    return index


def name_of(o: Json) -> str:
    # A card with two halves is called by the first, as in its definition.
    name: str = (o["face"] or o["chars"])["name"].split(" // ")[0]
    if o["token"]:
        name = name.removesuffix(" Token")
    return name or ("face-down" if o["face_down"] else "ability")


def same(a: str, b: str) -> bool:
    return a.lower() == b.lower()


def is_a(o: Json, word: str) -> bool:
    c = o["chars"]
    found = [*c["types"], *c["subtypes"], *c["supertypes"], *c["colors"]]
    found += ["token"] if o["token"] else []
    found += ["goaded"] if c["goaded_by"] else []
    found += [] if c["colors"] else ["colorless"]
    return word.lower() in (str(w).lower() for w in found)


def expect(got: Any, wanted: Any) -> None:
    if got != wanted:
        raise Wrong(f"it is {got}")


def compare(got: list[str], wanted: list[str]) -> None:
    if Counter(n.lower() for n in got) != Counter(n.lower() for n in wanted):
        raise Wrong(f"it is {'; '.join(sorted(got)) or 'none'}")


def run(test: Test) -> str | None:
    """What goes wrong, or None."""
    table: Table | None = None
    line = "the first lines"
    try:
        table = Table(test)
        for line in table.lines:
            if line.startswith("= "):
                table.check(line[2:])
            else:
                table.asked = []
                table.do(line)
        table.game.check_invariants()
        # What the page shows for each player.
        for p in (0, 1):
            table.session.view(p)
        if not any(x.startswith("= ") for x in table.lines):
            return f"{test.title}: it checks nothing"
    except (Wrong, ValueError, KeyError, IndexError, StopIteration) as e:
        why = str(e) if isinstance(e, Wrong) else f"{type(e).__name__} {e}"
        asked = table.asked[-6:] if table else []
        return "\n    ".join([f"{test.title}: `{line}`: {why}", *(f"asked {a}" for a in asked)])
    return None
