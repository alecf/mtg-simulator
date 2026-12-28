"""`mtg-cards soak`: really plays cards, and says what broke, what got stuck, and what did nothing.

mtg-cards soak --since REV      every card that is new or different since then, a minute at a time
mtg-cards soak NAME...          these cards
mtg-cards soak --report         what has been found so far, and nothing else
  --minutes N                   go on for so long (1). The next run goes on where this one stopped
  --stage bare|page|promises    only one of the three ways to play (see below)
  --again                       once more those that had a problem
  --seed N                      other games than before
  --one NAME [SCENE]            one game of the first kind, step by step

Each card gets company that it needs, and random choices that prefer what involves it. Three ways:
`bare` asks the engine alone, with its own checks, until each ability has been used or time is up;
`page` clicks through the playtester; `promises` plays the engine's own random games, which check
that saved games, replays, and what a player sees are right. What is found is kept in `target/soak`.
"""

from __future__ import annotations

import contextlib
import functools
import hashlib
import json
import multiprocessing
import os
import random
import re
import subprocess
import sys
import time
import traceback
from collections import Counter, defaultdict
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import mtg_sim
from mtg_sim import Permanent, Position, Side, _native, library

from .decks import Imported
from .oracle import Texts
from .session import Session
from .wording import only_makes_mana, variant

Json = Any
ROOT = Path(__file__).resolve().parents[2]
KEPT = ROOT / "target/soak"
STAGES = ("bare", "page", "promises")
#: One core and up to `FAT` megabytes each, on a computer that others use too.
WORKERS = 1
#: Seconds of processor time for one answer, and in all for one job, after which something is wrong.
SLOW, HANGS = 2.0, 240.0
#: Megabytes that one program may hold. They need 750, and up to 1800 for a while if a card's name is
#: chosen, or if a large game is saved and loaded.
FAT = 2400
#: How many cards are in one game, and how many different games there are for one card at most.
TOGETHER = {"bare": 1, "page": 3, "promises": 3}
SCENES = 15
PERMANENT = {"Artifact", "Creature", "Enchantment", "Land", "Planeswalker", "Battle"}

BASICS = ["Plains", "Island", "Swamp", "Mountain", "Forest"]
#: Much mana from few permanents, because each of them is an option in every question.
LANDS = [*BASICS, *(f"Snow-Covered {b}" for b in BASICS), *["Gilded Lotus"] * 3]
#: Something of each kind, for both players.
COMPANY = ("Hill Giant", "Serra Angel", "Llanowar Elves", "Ornithopter", "Mind Stone", "Bonesplitter")  # fmt: skip
OTHERS = ("Typhoid Rats", "Wind Drake", "Runeclaw Bear", "Darksteel Citadel", "Glorious Anthem", "Reliquary Tower")  # fmt: skip
SPELLS = ("Shock", "Divination", "Giant Growth")
#: What makes things happen: something gains life, dies, is sacrificed, discarded, targeted, copied.
CAUSES = (
    "Viscera Seer", "Merfolk Looter", "Zuran Orb", "Fountain of Youth", "Watchwolf", "Jedit Ojanen",
    "Smuggler's Copter", "Triskelion", "Walking Ballista", "Icy Manipulator", "Millstone", "Rod of Ruin",
    "Royal Assassin", "Mogg Fanatic", "Vampire Nighthawk", "Wall of Omens", "Clone", "Trading Post",
    "Contagion Clasp", "Phyrexian Arena", "Jace Beleren", "Carnage Altar", "Seal of Fire", "Bottle Gnomes",
)  # fmt: skip
DEEDS = (
    "Doom Blade", "Unsummon", "Raise the Alarm", "Healing Salve", "Cloudshift", "Mind Rot", "Tome Scour",
    "Travel Preparations", "Ephemerate", "Holy Strength", "Village Rites", "Rancor", "Pacifism",
    "Control Magic", "Act of Treason", "Dragon Fodder", "Fling", "Naturalize", "Boros Charm", "Flicker",
    "Negate", "Bone Splinters", "Evolving Wilds", "Turn Aside",
)  # fmt: skip
#: What a card waits for that says this in its definition. These are in the hand and in the library.
NEEDS = {
    '"GainsLife"': ("Healing Salve", "Fountain of Youth"),
    '"Token"|"CreateToken': ("Raise the Alarm", "Dragon Fodder"),
    '"CountersPut"|"Modified"|1/.1"': ("Travel Preparations", "Holy Strength"),
    '"Targets"|"Targeted"|"Aura"': ("Holy Strength", "Rancor", "Giant Growth"),
    '"Multicolored"|"ColorCount"|"ColorsAmong"': ("Watchwolf", "Mortify"),
    '"HasAdventure"': ("Beluna's Gatekeeper", "Curious Pair"),
    '"FaceDown"|"TurnedFaceUp"|"Megamorph"|"Morph"': ("Sandstorm Charger", "Marsh Hulk"),
    '"CastFrom"|"Flashback"': ("Think Twice", "Chill of Foreboding"),
    '"Flips"': ("Krark's Thumb", "Goblin Bomb"),
    '"Surveil"': ("Contingency Plan", "Fuss"),
    '"Transforms"|"Transformed"': ("Kessig Prowler", "Bonded Herdbeast"),
    '"energy"': ("Tune the Narrative", "Sage of Shaila's Claim"),
    '"Exhaust"': ("Prowcatcher Specialist", "Skystreak Engineer"),
    '"Planeswalker"|"loyalty": true': ("Jace Beleren", "Ajani Goldmane"),
    '"Legendary"': ("Jedit Ojanen", "Isamaru, Hound of Konda"),
    '"ManaValue"|"Power"|"Ge"': ("Boulderfall", "Rime Chill", "Siege Wurm"),
    '"Discard': ("Merfolk Looter", "Mind Rot"),
    '"Sacrific': ("Viscera Seer", "Village Rites"),
    '"Copy"|"Stack"': ("Shock", "Giant Growth", "Merfolk Looter"),
    '"HasX"|"X"': ("Blaze", "Rolling Thunder"),
}
GRAVE = ("Runeclaw Bear", "Shock", "Divination", "Mind Stone", "Wastes", "Hill Giant", "Glorious Anthem")  # fmt: skip


# ---- Which cards, and what they need ----


@functools.cache
def known() -> dict[str, Json]:
    return {c["name"]: c for c in json.loads(_native.definitions())}


def sides(name: str) -> list[Json]:
    """The card and what else it can be."""
    c = known()[name]
    return [c, *(s for s in (c.get("other") or {}).values() if "abilities" in s)]


def mark(name: str) -> str:
    """Changes with the definition, so that a card that was read differently is played again."""
    return hashlib.blake2b(json.dumps(known()[name]).encode(), digest_size=6).hexdigest()


def since(rev: str) -> list[str]:
    """The cards that are new or different since then."""

    def git(*what: str) -> str:
        how = {"cwd": ROOT, "capture_output": True, "text": True, "check": True}
        return subprocess.run(["git", *what], **how).stdout  # type: ignore[call-overload, no-any-return]

    def rows(text: str) -> dict[str, str]:
        found = {}
        for line in text.splitlines():
            if m := re.match(r'\(name: "((?:[^"\\]|\\.)*)"', line):
                found[json.loads(f'"{m[1]}"')] = line
        return found

    before = rows(git("show", f"{rev}:python/mtg_sim/library.ron"))
    now = rows((ROOT / "python/mtg_sim/library.ron").read_text(encoding="utf-8"))
    differ = {Path(f).name for f in git("diff", "--name-only", rev, "--", "python/mtg_sim/cards").splitlines()}  # fmt: skip
    changed = [n for n, line in now.items() if before.get(n) != line]
    written = [
        library.parse_card(p.read_text(encoding="utf-8")).name
        for p in library.files()
        if p.name in differ
    ]
    can_play = set(mtg_sim.card_names())
    return [n for n in dict.fromkeys([*changed, *written]) if n in can_play]


def find(j: Json, key: str) -> Iterator[Json]:
    """What is under this key, anywhere in it."""
    if isinstance(j, list):
        for x in j:
            yield from find(x, key)
    elif isinstance(j, dict):
        for k, x in j.items():
            if k == key:
                yield x
            yield from find(x, key)


@functools.cache
def of_subtype() -> dict[str, str]:
    """The plainest card of each subtype."""
    found: dict[str, tuple[int, str]] = {}
    can_play = set(mtg_sim.card_names())
    for name, c in known().items():
        kinds = c.get("subtypes", [])
        if name not in can_play:
            continue
        size = len(json.dumps(c.get("abilities", []))) + 1000 * ("other" in c)
        for s in kinds:
            if s not in found or size < found[s][0]:
                found[s] = (size, name)
    return {s: name for s, (_, name) in found.items()}


def helpers(names: Sequence[str]) -> list[str]:
    """Cards of the kinds that these cards talk about, and of their own."""
    wanted = {s for n in names for s in find(known()[n], "Subtype") if isinstance(s, str)}
    for n in names:
        wanted |= {s for c in sides(n) if "Creature" in c["types"] for s in c.get("subtypes", [])}
    kinds = {of_subtype()[s] for s in wanted if s in of_subtype()}
    # Those that are named come first.
    can_play = set(mtg_sim.card_names())
    named = {s for n in names for s in find(known()[n], "Named") if isinstance(s, str)}
    return [*sorted(named & can_play - set(names)), *sorted(kinds - named - set(names))][:6]


def needed(names: Sequence[str]) -> list[str]:
    """What makes the abilities of these cards trigger, or can be paid with, or copied."""
    text = json.dumps([known()[n] for n in names])
    every = [n for what, some in NEEDS.items() if re.search(what, text) for n in some]
    return [n for n in every if n in known()]


def stays(name: str) -> bool:
    """Whether it can begin on the battlefield."""
    c = known()[name]
    return bool(PERMANENT & set(c["types"])) and "Aura" not in c.get("subtypes", [])


def turned(name: str) -> list[Permanent]:
    """The same with its back up, if that can begin on the battlefield: few games get that far."""
    back = (known()[name].get("other") or {}).get("Back")
    if (
        not back
        or not stays(name)
        or not PERMANENT & set(back["types"])
        or "Aura" in back.get("subtypes", [])
    ):
        return []
    counters = {"loyalty": 20} if "Planeswalker" in back["types"] else {}
    return [Permanent(name, transformed=True, counters=counters)]


def used_for_long(name: str) -> Permanent:
    """The same after many turns: a planeswalker that can do anything, and counters of the kinds that
    the card talks about."""
    c = known()[name]
    kinds = {k for k in find(c, "kind") if isinstance(k, str)} - {"loyalty", "defense"}
    if "Planeswalker" in c["types"]:
        return Permanent(name, counters={"loyalty": 20})
    # Its own counters could kill it, or be too many for what it waits for.
    fine = sorted(k for k in kinds if not k.startswith("-") and re.fullmatch(r"[+\w/]+", k))
    return Permanent(name, counters=dict.fromkeys(fine, 3))


def position(names: Sequence[str], scene: int, players: int = 2) -> Position:
    """The middle of a game with these cards in many places. The scenes differ in life totals, whose
    turn it is, who has the cards, and how much else there is."""
    rng = random.Random(f"{names} {scene}")
    there = [n for n in names if stays(n)]
    more = helpers(names)
    lie = [n for n in more if stays(n)]
    causes, deeds = rng.sample(CAUSES, 5), rng.sample(DEEDS, 5)
    needs = needed(names) if scene >= 2 else []
    rng.shuffle(needs)
    leader: list[str] = []
    mine: list[Permanent | str] = [*LANDS, *COMPANY, *lie[:4]]
    yours: list[Permanent | str] = [*LANDS[8:], *BASICS, *OTHERS, *lie[:2]]
    if scene:
        mine += causes[:3]
        yours += causes[3:]
        mine += [n for n in needs if stays(n)][:3]
    if scene >= 3 and '"Commander' in json.dumps([known()[n] for n in names]):
        mine.append(Permanent("Jedit Ojanen", commander=True))
        leader = ["Isamaru, Hound of Konda"]
    if scene % 3 != 1:  # In the others everything has to be cast.
        mine += map(used_for_long, there) if scene >= 3 else there
        mine += [p for n in names if scene for p in turned(n)]
    if scene % 3 == 2:
        yours += there
    stock = [
        *names,
        *names,
        *COMPANY,
        *OTHERS,
        *SPELLS,
        *more,
        *causes,
        *deeds,
        "Forest",
        "Island",
        "Wastes",
    ]
    piles = Counter(x for _ in range(3) for x in stock)
    life = [
        (60, 60),
        (60, 60),
        (60, 60),
        (4, 60),
        (60, 4),
        (10, 10),
        (200, 60),
        (20, 20),
        (20, 20),
    ][scene % 9]
    poor = scene % 9 == 7
    # Few cards need these, and they make games slower to save.
    text = json.dumps([known()[n] for n in names])
    fun = (
        dict.fromkeys(mtg_sim.attraction_names(), 1) if re.search("Attraction|Visit", text) else {}
    )
    sheets = mtg_sim.sticker_sheet_names()[:3] if re.search("[Ss]ticker|ticket", text) else []
    hand = (
        [] if poor else [*SPELLS, *(deeds[:3] if scene else []), *needs[:4], *more[-3:], "Forest"]
    )
    return Position(
        [
            Side(mine, hand=[*names, *names, *hand], life=life[0],
                 library=mtg_sim.DeckWithSideboard(piles, "", fun, sheets, leader),
                 graveyard=[] if poor else [*GRAVE, *names, *more[:2]],
                 counters={} if poor else {"energy": 6}),
            Side(yours, hand=[*names, *SPELLS, *deeds[3:]], library=piles, graveyard=[*GRAVE, *names], life=life[1]),
            *(Side([*LANDS[8:], *BASICS, *OTHERS], hand=[*names, *SPELLS], library=piles, graveyard=GRAVE, life=life[1])
              for _ in range(players - 2)),
        ],
        active=int(scene % 9 == 5),
        step=("PrecombatMain", "Upkeep")[scene % 2],
    )  # fmt: skip


def how_many(scene: int) -> int:
    """Three players in half of the scenes: only then are all opponents more than one."""
    return 3 if scene % 4 in (0, 3) else 2


def rules(at: Position) -> dict[str, Any]:
    """What a game from there needs: only some games know what a commander is."""
    there = [p for s in at.sides for p in s.battlefield]
    if any(isinstance(p, Permanent) and p.commander for p in there):
        return {"commander": "Commander", "starting_life": 20}
    return {}


# ---- One card in the engine alone ----


def abilities(name: str) -> dict[tuple[str, int], str]:
    """The abilities that go on the stack, by the face that has them and their place there."""
    out = {}
    for c in sides(name):
        for i, a in enumerate(c.get("abilities", [])):
            kind, _ = variant(a)
            if kind == "Triggered" or (kind == "Activated" and not only_makes_mana(a)):
                out[c["name"], i] = kind
    return out


def about(option: Json) -> int | None:
    """The object that an option of the engine is about."""
    _, v = variant(option)
    if isinstance(v, dict):
        v = next((v[k] for k in ("obj", "card", "source") if k in v), None)
    return v if isinstance(v, int) else None


#: What is different after anything has been done.
ALWAYS = ("log", "decisions", "history", "stack", "frames", "next_obj", "clock", "quiet", "stir", "committed",
          "answer", "pending", "turn", "paid", "chosen", "resolving", "rng", "unseen", "triggered")  # fmt: skip


def state(saved: str, without: int) -> str:
    """The game, except for what is always different after an ability has resolved."""
    j = json.loads(saved)
    for k in ALWAYS:
        j.pop(k, None)
    objects = j["objects"]
    rows = objects.items() if isinstance(objects, dict) else enumerate(objects)
    kept = [o for _, o in rows if not (isinstance(o, dict) and o.get("id") == without)]
    return json.dumps([kept, {k: v for k, v in j.items() if k != "objects"}], sort_keys=True)


class Play:
    """A game about one card, with what has been seen of it."""

    def __init__(self, name: str, scene: int, seed: int) -> None:
        self.name, self.scene = name, scene
        self.faces = {c["name"] for c in sides(name)}
        self.rng = random.Random(f"{name} {scene} {seed}")
        at = position([name], scene, how_many(scene))
        #: What a player says who has to choose a word.
        self.words = {
            s for z in (at.sides[0].battlefield, at.sides[0].hand) for c in z
            for s in known()[c if isinstance(c, str) else c.card].get("subtypes", [])
        }  # fmt: skip
        self.game = mtg_sim.Game(
            at,
            **rules(at),
            seed=self.rng.getrandbits(60),
            check_invariants=True,
            ask_graveyard_order=False,
        )._game
        #: How far the spell and each ability of the card have got.
        self.seen: dict[str, set[str]] = defaultdict(set)
        #: The ability on top of the stack, and the game before it resolves.
        self.watched: tuple[str, int, str] | None = None
        self.spells: set[int] = set()
        self.last: list[str] = []
        self.steps = 0
        self.names: dict[int, str] = {}

    def subject(self, obj: int | None) -> bool:
        return obj is not None and self.names.get(obj) in self.faces

    def note(self, view: Json) -> None:
        # An object that has left is still the source of its abilities, and ids are never used again.
        zones = [view[z] for z in ("battlefield", "stack", "exile", "command")]
        zones += [p[z] for p in view["players"] for z in ("hand", "graveyard")]
        self.names |= {o["id"]: o["chars"]["name"] for zone in zones for o in zone}

    def key(self, ability: Json) -> str | None:
        """Which ability of the card this one on the stack is."""
        kind = ability.get("kind")
        made = kind.get("Ability") if isinstance(kind, dict) else None
        if not made or not self.subject(made["source"]):
            return None
        name = self.names[made["source"]]
        face = next(f for f in sides(self.name) if f["name"] == name)
        # One that a keyword stands for, or that another card gave it, isn't among them.
        there = [i for i, a in enumerate(face.get("abilities", [])) if a == made["whole"]]
        return f"{name}#{there[0]}" if there else None

    def choose(self, d: Json, options: Sequence[Json]) -> int:
        """A random option, rather one that has to do with the card."""
        rng = self.rng
        if d["reason"] == "Priority":
            mine = [i for i, o in enumerate(options) if self.subject(about(o))]
            useful = [i for i in mine if not self.is_mana(options[i])]
            if useful and rng.random() < 0.75:
                fresh = [i for i in useful if self.is_new(options[i])]
                return rng.choice(fresh if fresh and rng.random() < 0.7 else useful)
            if mine and rng.random() < 0.1:
                return rng.choice(mine)
            rest = [i for i, o in enumerate(options) if variant(o)[0] not in ("Pass", "Activate")]
            if rest and rng.random() < (0.4 if self.scene else 0.15):
                return rng.choice(rest)
            others = [i for i, o in enumerate(options) if not self.is_mana(o)]
            return options.index("Pass") if rng.random() < 0.85 else rng.choice(others)
        # A creature type that is there, most of the time.
        here = [i for i, o in enumerate(options) if self.words & set(find(o, "Subtype"))]
        if here and d["reason"] == "ChooseWord" and rng.random() < 0.8:
            return rng.choice(here)
        return rng.randrange(len(options))

    def is_new(self, option: Json) -> bool:
        """Whether it is an ability that hasn't been seen yet, or a card that wasn't cast."""
        kind, v = variant(option)
        if kind in ("Cast", "CastAs"):
            card = about(option)
            return card is not None and "cast" not in self.seen[self.names[card]]
        return kind == "Activate" and not self.seen.get(f"{self.names[v['obj']]}#{v['ability']}")

    def is_mana(self, option: Json) -> bool:
        kind, v = variant(option)
        if kind != "Activate":
            return False
        name = self.names.get(v["obj"], "")
        there = known().get(name, {}).get("abilities", [])
        return v["ability"] >= len(there) or only_makes_mana(there[v["ability"]])

    def answer(self, d: Json, text: str) -> str:
        """An answer to any kind of question, built from small choices."""
        if d["reason"] in ("ManaAbilities", "SpendMana") and self.rng.random() < 0.97:
            advice = self.game.payment_advice()
            if advice is not None:
                options = d["kind"]["Choose"]["options"]
                return json.dumps({"Choose": options.index(json.loads(advice))})
        kind = variant(d["kind"])[0]
        if kind == "Choose":
            options = d["kind"]["Choose"]["options"]
            if not options:
                raise AssertionError(f"no options: {text[:300]}")
            return json.dumps({"Choose": self.choose(d, options)})
        if kind == "YesNo":
            return json.dumps({"YesNo": self.rng.random() < 0.8})
        picks: list[int] = []
        while "Done" not in (step := json.loads(_native.next_picks(text, picks))):
            options = step["Pick"]
            if not options:
                raise AssertionError(f"no options after {picks}: {text[:300]}")
            wish = [i for i, o in enumerate(options) if variant(o)[0] == "Attack"]
            # Creatures attack, most of the time.
            picks.append(
                self.rng.choice(wish) if wish and self.rng.random() < 0.6
                else self.rng.randrange(len(options))
            )  # fmt: skip
        return json.dumps(step["Done"])

    def step(self) -> bool:
        """Answer one question. False when the game is over."""
        text = self.game.decision()
        if text is None:
            return False
        d = json.loads(text)
        if d["reason"] == "Priority":
            self.look(json.loads(self.game.observe(d["decider"])))
        answer = self.answer(d, text)
        said = json.loads(answer)
        if "Choose" in said:
            chosen = next(iter(d["kind"].values()))
            said = chosen.get("options", chosen.get("names"))[said["Choose"]]
            self.taken(said)
            if (obj := about(said)) in self.names:
                said = f"{self.names[obj or 0]}: {json.dumps(said)}"
        self.last = [*self.last[-11:], f"{d['reason']} ({d['decider']}): {str(said)[:200]}"]
        start = time.process_time()
        self.game.submit(answer)
        if (took := time.process_time() - start) > SLOW:
            raise TimeoutError(f"{took:.1f}s for one answer")
        self.steps += 1
        return True

    def taken(self, option: Json) -> None:
        """Note the use of an ability that doesn't go on the stack."""
        kind, v = variant(option)
        if kind != "Activate" or not self.subject(v["obj"]):
            return
        name = self.names[v["obj"]]
        abilities = next(f for f in sides(self.name) if f["name"] == name).get("abilities", [])
        body = "" if v["ability"] >= len(abilities) else json.dumps(abilities[v["ability"]])
        if "AddMana" in body and '"targets"' not in body:
            self.seen[f"{name}#{v['ability']}"] |= {"used", "resolved", "did"}

    def look(self, view: Json) -> None:
        """See what of the card is on the stack, and whether the ability that was on top of it before
        has done anything."""
        self.note(view)
        there = {o["id"] for o in view["stack"]}
        if self.watched and self.watched[1] not in there:
            key, obj, before = self.watched
            self.watched = None
            self.seen[key].add("resolved")
            if state(self.game.save(), obj) != before:
                self.seen[key].add("did")
        for o in view["stack"]:
            if o["chars"]["name"] in self.faces:
                self.seen[o["chars"]["name"]].add("cast")
                self.spells.add(o["id"])
        gone = self.spells - there
        self.spells -= gone
        if gone:
            self.seen[self.name].add("resolved")
        top = view["stack"][-1] if view["stack"] else {}
        if not self.subject((top.get("announced") or {}).get("source")):
            return
        saved = self.game.save()
        o = next(o for o in json.loads(saved)["objects"] if o["id"] == top["id"])
        if this := self.key(o):
            self.seen[this].add("used")
            did = "did" in self.seen[this]
            self.watched = None if did else (this, top["id"], state(saved, top["id"]))

    def missing(self) -> set[str]:
        return missing(self.name, self.seen)


def missing(name: str, seen: Json) -> set[str]:
    """What hasn't been seen of this card."""
    out = {f"{f}#{i} {kind}: {'never used' if 'used' not in how else 'never resolved' if 'resolved' not in how else 'did nothing'}"
           for (f, i), kind in abilities(name).items() if "did" not in (how := seen.get(f"{f}#{i}", ()))}  # fmt: skip
    if "Land" not in known()[name]["types"] and not any("cast" in v for v in seen.values()):
        out.add("never cast")
    return out


def play_bare(
    names: Sequence[str], scene: int, seed: int
) -> tuple[dict[str, list[str]], str | None]:
    """What was seen, and what went wrong."""
    game: Play | None = None
    try:
        game = Play(names[0], scene, seed)
        while game.steps < (300 if game.missing() else 120) and game.step():
            if game.steps == 150:
                loaded = _native.Game.load(game.game.save())
                assert loaded.state_hash() == game.game.state_hash(), "loading it changes it"
        why = None
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        why = blame(e, game.steps if game else 0, game.last if game else [])
    return {k: sorted(v) for k, v in game.seen.items()} if game else {}, why


def blame(e: BaseException, steps: int, last: Sequence[str]) -> str:
    at = traceback.extract_tb(e.__traceback__)[-1]
    text = re.sub(r"\s+", " ", f"{e} (in {at.name}, line {at.lineno})")[:700]
    return "\n    ".join([f"{type(e).__name__} at step {steps}: {text}", *last])


# ---- The playtester, and the engine's own games ----


#: What a text says that is made of the engine's data because there were no words for it.
ODD = re.compile(
    r'[{\[]"|\bNone\b|\bnull\b|\b[a-z]+[A-Z][a-z]|^\s*$|^(?:Mode|Option|Pile|Ability) \d+$|^Ability$'
)


@functools.cache
def texts() -> Texts:
    return Texts()


def play_page(
    names: Sequence[str], scene: int, seed: int
) -> tuple[dict[str, list[str]], str | None]:
    """Clicks on anything, and rather on these cards. Also looks at what the options say."""
    rng = random.Random(f"{names} {scene} {seed}")
    odd: dict[str, list[str]] = {}
    last: list[str] = []
    step = 0
    faces = {f["name"]: n for n in names for f in sides(n)}
    try:
        s = Session(Imported(), ("human", "human"), seed=rng.getrandbits(60), texts=texts(),
                    position=position(names, scene), stop_always=rng.random() < 0.7)  # fmt: skip
        s.configure(autotap=rng.random() < 0.9, attack_all=rng.random() < 0.3)
        for step in range(60 + 60 * len(names)):
            d = s._decision()
            if d is None:
                break
            me = d["decider"]
            start = time.process_time()
            view = s.view(me)
            called = {
                c["id"]: c["name"]
                for z in ("battlefield", "stack", "exile", "command")
                for c in view[z]
            }
            called |= {
                c["id"]: c["name"]
                for p in view["players"]
                for z in ("hand", "graveyard")
                for c in p[z]
            }
            options = view["question"]["options"]
            assert options, f"no options: {json.dumps(d)[:300]}"
            for o in options:
                if ODD.search(o["text"]):
                    subject = faces.get(called.get(o["card"], ""), names[0])
                    odd.setdefault(subject, []).append(f"{d['reason']}: {o['text'][:200]}")
            mine = [i for i, o in enumerate(options) if called.get(o["card"]) in faces]
            idle = next((i for i, o in enumerate(options) if o["text"] == "Pass"), None)
            i = rng.randrange(len(options))
            if mine and rng.random() < 0.6:
                i = rng.choice(mine)
            elif idle is not None and rng.random() < 0.7:
                i = idle
            last = [*last[-11:], f"{view['question']['text']} ({me}): {options[i]['text'][:160]}"]
            s.pick(me, i)
            if step % 25 == 0:
                other = s.view(1 - me)
                asked = s._decision()
                if asked is not None and asked["decider"] == me:
                    assert other["question"] is None, "the other player sees the question"
            if step % 40 == 20:
                s.undo()
            if (took := time.process_time() - start) > SLOW:
                raise TimeoutError(f"{took:.1f}s for one step")
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        return odd, blame(e, step, last)
    return odd, None


def play_promises(
    names: Sequence[str], scene: int, seed: int
) -> tuple[dict[str, list[str]], str | None]:
    try:
        at = position(names, scene, how_many(scene))
        out = mtg_sim.simulate(at, games=2, seed=seed, agents="Random", check=40, decision_limit=700,
                               threads=1, **rules(at))  # fmt: skip
        aborted = [o.aborted for o in out.outcomes if o.aborted not in (None, "DecisionLimit")]
        return {}, f"aborted: {aborted[0]}" if aborted else None
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        return {}, blame(e, 0, [])


# ---- Many of them ----


def work(pipe: Any, errors: str) -> None:
    """A program that plays what it is told to. What a panic prints is kept, as it says where."""
    os.dup2(os.open(errors, os.O_WRONLY | os.O_CREAT | os.O_TRUNC), 2)
    known(), of_subtype()
    pipe.send(None)
    while (job := pipe.recv()) is not None:
        stage, names, scene, seed = job
        os.truncate(errors, 0)
        seen, why = {"bare": play_bare, "page": play_page, "promises": play_promises}[stage](names, scene, seed)  # fmt: skip
        if why:
            panics = re.findall(r"panicked at ([^\n]*)", Path(errors).read_text(errors="replace"))
            why = "".join(f"{p} " for p in panics[:1]) + why
        pipe.send((seen, why))


def megabytes(pid: int | None) -> int:
    said = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True)
    return int(said.stdout.strip() or 0) // 1024


class Worker:
    def __init__(self, n: int) -> None:
        self.errors = str(KEPT / f"errors.{os.getpid()}.{n}")
        # Left behind if all of this is killed, so that it is known what was being played.
        self.playing = KEPT / f"playing.{os.getpid()}.{n}"
        self.looked = 0.0
        self.job: Any = None
        self.start()

    def start(self) -> None:
        context = multiprocessing.get_context("spawn")
        self.pipe, theirs = context.Pipe()
        self.process = context.Process(target=work, args=(theirs, self.errors), daemon=True)
        self.process.start()
        self.pipe.recv()

    def give(self, job: Any) -> None:
        # What the games before it have left behind isn't this one's.
        if megabytes(self.process.pid) > FAT // 2:
            self.stop()
            self.start()
        self.job, self.since = job, time.monotonic()
        self.playing.write_text(json.dumps(job))
        self.pipe.send(job)

    def result(self) -> Any:
        """What came out, or None if it isn't ready."""
        try:
            if self.pipe.poll():
                return self.pipe.recv()
        except EOFError:
            self.process.join()
            why = f"the program died ({self.process.exitcode})"
            self.start()
            return {}, why
        now, why = time.monotonic(), ""
        if now - self.since > HANGS:
            why = f"not done after {HANGS:.0f}s"
        elif now - self.looked > 0.25:
            self.looked = now
            if (held := megabytes(self.process.pid)) > FAT:
                why = f"held more than {FAT} MB ({held} after {now - self.since:.1f}s)"
        if not why:
            return None
        self.process.kill()
        self.process.join()
        self.start()
        return {}, why

    def stop(self) -> None:
        with contextlib.suppress(OSError):
            self.pipe.send(None)
        self.process.join(5)
        self.process.kill()
        Path(self.errors).unlink(missing_ok=True)
        self.playing.unlink(missing_ok=True)


Row = dict[str, Any]


def rows() -> dict[tuple[str, str], list[Row]]:
    """What has been played of the cards as they are now, by stage and name."""
    out: dict[tuple[str, str], list[Row]] = defaultdict(list)
    path = KEPT / "results.jsonl"
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        r = json.loads(line)
        if r["name"] in known() and r["mark"] == mark(r["name"]):
            out[r["stage"], r["name"]].append(r)
    return out


def merged(found: Sequence[Row]) -> dict[str, set[str]]:
    out: dict[str, set[str]] = defaultdict(set)
    for r in found:
        for k, v in r["seen"].items():
            out[k] |= set(v)
    return out


def next_job(name: str, stage: str, found: Sequence[Row], again: bool) -> int | None:
    """The scene to play now, or None if there has been enough."""
    if not again and any(r["why"] for r in found):
        return None
    done = {r["scene"] for r in found if not (again and r["why"])}
    enough = SCENES if stage == "bare" and missing(name, merged(found)) else 2
    # The second one has the card played from the hand, and the other player has it in the third.
    return next((s for s in range(enough) if s not in done), None)


def soak(
    names: Sequence[str], stages: Sequence[str], minutes: float, seed: int, again: bool
) -> int:
    """Play for so long, and return how many cards are left."""
    KEPT.mkdir(parents=True, exist_ok=True)
    found = rows()
    end = time.monotonic() + 60 * minutes
    waiting = [(stage, list(names)) for stage in stages]
    busy: set[str] = set()
    redone: set[tuple[str, str, int]] = set()

    def jobs() -> Iterator[Any]:
        for stage, left in waiting:
            while left:
                some, at = list[str](), 0
                for n in list(left):
                    scene = next_job(
                        n,
                        stage,
                        [r for r in found[stage, n] if (stage, n, r["scene"]) not in redone],
                        again,
                    )
                    if scene is None:
                        left.remove(n)
                    elif n not in busy and (not some or scene == at):
                        some.append(n)
                        at = scene
                    if len(some) == TOGETHER[stage]:
                        break
                if some:
                    for n in some:
                        redone.discard((stage, n, at))
                    yield stage, some, at, seed
                elif left:
                    yield None  # Each is being played.

    with (KEPT / "results.jsonl").open("a", encoding="utf-8") as out:
        workers = [Worker(n) for n in range(WORKERS)]
        todo = jobs()
        try:
            over = False
            while True:
                over = over or time.monotonic() > end
                for w in workers:
                    if w.job and (r := w.result()) is not None:
                        stage, some, scene, s = w.job
                        for n in some:
                            seen = r[0] if stage == "bare" else {}
                            row = {"stage": stage, "name": n, "mark": mark(n), "scene": scene, "seed": s, "with": some,
                                   "seen": seen, "odd": r[0].get(n, []) if stage == "page" else [], "why": r[1]}  # fmt: skip
                            found[stage, n] = [
                                x for x in found[stage, n] if x["scene"] != scene
                            ] + [row]
                            out.write(json.dumps(row) + "\n")
                        out.flush()
                        busy -= set(some)
                        w.job = None
                    if not w.job and not over and (job := next(todo, None)):
                        busy |= set(job[1])
                        w.give(job)
                if not any(w.job for w in workers) and (
                    over or not any(left for _, left in waiting)
                ):
                    break
                time.sleep(0.005)
        finally:
            for w in workers:
                w.stop()
    return sum(
        next_job(n, stage, found[stage, n], False) is not None for stage in stages for n in names
    )


def latest(names: Sequence[str]) -> dict[tuple[str, str], list[Row]]:
    """The last result of each scene."""
    wanted = set(names)
    return {
        (stage, n): list({r["scene"]: r for r in found}.values())
        for (stage, n), found in rows().items()
        if n in wanted
    }


def report(names: Sequence[str]) -> bool:
    """Print what is wrong, by kind. True if nothing broke."""
    found = latest(names)
    broken: dict[str, list[str]] = defaultdict(list)
    dull: dict[str, list[str]] = defaultdict(list)
    odd: dict[str, set[str]] = defaultdict(set)
    for (stage, n), some in found.items():
        for r in some:
            if r["why"]:
                first = r["why"].split("\n")[0]
                kind = re.sub(r"\d+", "N", re.sub(r"at step \d+", "", first))[:90]
                broken[kind].append(f"[{stage} scene {r['scene']} seed {r['seed']}] {' + '.join(r['with'])}: {r['why']}")  # fmt: skip
            for text in r["odd"]:
                odd[text].add(n)
        if stage == "bare" and next_job(n, stage, some, False) is None:
            for what in missing(n, merged(some)):
                dull[
                    what.split(": ")[-1] + (f" ({what.split()[-3][:-1]})" if ":" in what else "")
                ].append(f"{n} [{what}]")
    lines = [f"\n## {len(v)} times: {k}\n" + "\n".join(v) for k, v in sorted(broken.items(), key=lambda x: -len(x[1]))]  # fmt: skip
    (KEPT / "broken.txt").write_text("\n".join(lines), encoding="utf-8")
    lines = [f"\n## {len(v)}: {k}\n" + "\n".join(sorted(v)) for k, v in dull.items()]
    (KEPT / "nothing.txt").write_text("\n".join(lines), encoding="utf-8")
    lines = [
        f"{len(v)} {k} -- {', '.join(sorted(v)[:3])}"
        for k, v in sorted(odd.items(), key=lambda x: -len(x[1]))
    ]
    (KEPT / "odd.txt").write_text("\n".join(lines), encoding="utf-8")
    counted = Counter(stage for stage, _ in found)
    print(f"{len(names)} cards; played: {dict(counted)}")
    for k, v in sorted(broken.items(), key=lambda x: -len(x[1])):
        print(f"  {len(v):4} broke: {k}")
    for k, v in dull.items():
        print(f"  {len(v):4} {k}")
    print(f"  {len(odd):4} odd texts\nDetails are in {KEPT}")
    return not broken


def main(args: list[str]) -> None:
    def option(name: str, default: str | None = None) -> str | None:
        if name not in args:
            return default
        i = args.index(name)
        value = args[i + 1]
        del args[i : i + 2]
        return value

    minutes, seed = float(option("--minutes", "1") or 1), int(option("--seed", "1") or 1)
    rev, stage, one = option("--since"), option("--stage"), option("--one")
    if one is not None:
        play = Play(one, int(args[0]) if args else 0, seed)
        while play.steps < 300 and play.step():
            print(play.last[-1])
        print({k: sorted(v) for k, v in play.seen.items()}, missing(one, play.seen))
        return
    again, only = "--again" in args, "--report" in args
    names = [a for a in args if not a.startswith("--")] or (since(rev) if rev else [])
    if unknown := set(names) - set(mtg_sim.card_names()):
        sys.exit(f"unknown: {', '.join(sorted(unknown))}")
    if not names:
        sys.exit(__doc__)
    if not only:
        left = soak(names, [stage] if stage else STAGES, minutes, seed, again)
        print(f"{left} cards are left to play" if left else "That was all")
    sys.exit(not report(names))


if __name__ == "__main__":
    main(sys.argv[1:])
