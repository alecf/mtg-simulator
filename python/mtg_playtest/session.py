"""A game as somebody plays it: what they see, what they are asked, and what is done for them.

Rules are the engine's business. This only shows its observations and decisions, and answers those
that a setting says not to ask about.
"""

from __future__ import annotations

import json
import random
import re
from typing import Any, Literal

import mtg_sim
from mtg_sim import _native
from mtg_sim.types import outcome_from_json

from .decks import Imported
from .images import Images
from .oracle import Texts

Json = Any
#: Who answers for a player. For two people, both seats are "human": what is missing is a way to
#: tell which browser belongs to which seat.
Seat = Literal["human", "idle"]

QUESTIONS = {
    "StartingPlayer": "Who goes first?",
    "Mulligan": "Take a mulligan?",
    "MulliganBottom": "Choose cards to put on the bottom of your library",
    "Priority": "Your move",
    "ManaAbilities": "Make mana to pay for this",
    "SpendMana": "Which mana do you spend?",
    "ManaColor": "Which mana do you add?",
    "Attackers": "Choose attackers",
    "Blockers": "Choose blockers",
    "CombatDamage": "Divide the combat damage",
    "HandSize": "Discard down to your maximum hand size",
    "Mode": "Choose a mode",
    "X": "Choose X",
    "HowToPay": "How do you pay for this symbol?",
    "Targets": "Choose targets",
    "May": "Do you want to do this?",
    "MayPay": "Do you want to pay?",
    "OptionalCosts": "Pay an additional cost?",
    "PayCost": "Choose what to pay with",
    "TriggerOrder": "Which ability goes on the stack next?",
    "Search": "Choose what to find",
    "LegendRule": "Which one do you keep?",
    "UndoMana": "Take back this mana ability as well?",
}
LETTERS = {"White": "W", "Blue": "U", "Black": "B", "Red": "R", "Green": "G", "Colorless": "C"}


def words(name: str) -> str:
    """ "FirstStrike" as "First strike"."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).capitalize()


def variant(j: Json) -> tuple[str, Json]:
    """An enum as serde writes it: its name, and what is in it."""
    if isinstance(j, str):
        return j, None
    [(name, value)] = j.items()
    return name, value


def only_makes_mana(ability: Json) -> bool:
    kind, a = variant(ability)
    if kind != "Activated" or a["cost"] != ["Tap"] or a["body"].get("targets"):
        return False
    effects = a["body"].get("effects", [])
    return bool(effects) and all(variant(e)[0].startswith("AddMana") for e in effects)


def ability_text(ability: Json) -> str:
    """The cost of an activated ability, and the mana it makes if that is all it does."""
    kind, a = variant(ability)
    if kind != "Activated":
        return words(kind)
    costs = [(k, v if isinstance(v, str) else "") for k, v in map(variant, a["cost"])]
    cost = ", ".join(v if k == "Mana" else words(k) for k, v in costs)
    does = []
    for effect in a["body"].get("effects", []):
        name, value = variant(effect)
        made = isinstance(value, list) and name == "AddMana"
        does.append("add " + "".join(f"{{{LETTERS[m]}}}" for m in value) if made else words(name))
    return f"{cost or 'Free'}: {', '.join(does).lower() if not only_makes_mana(ability) else ', '.join(does)}"


def card(o: Json, texts: Texts | None = None, images: Images | None = None) -> Json:
    """What the page needs to draw something."""
    c = o["face"] or o["chars"]
    # What has lost all abilities doesn't do what it says.
    says = texts.of(c["name"]) if texts and c["name"] and c["abilities"] else None
    keywords = []
    for kind, value in map(variant, c["abilities"]):
        if kind == "Keyword":
            keywords.append(words(value))
        elif kind == "Named":
            keywords.append(words(value["word"]))
    line = " ".join(c["supertypes"] + c["types"])
    if c["subtypes"]:
        line += " — " + " ".join(c["subtypes"])
    size = None if c["power"] is None else f"{c['power']}/{c['toughness']}"
    told = ("Keyword", "Named", "Activated")
    return {
        "id": o["id"],
        "owner": o["owner"],
        "name": c["name"] or ("Face-down card" if o["face_down"] else "Ability"),
        "text": says or "",
        "image": images.path(c["name"]) if images and c["name"] else None,
        # It does more than the keywords and activated abilities below, and there is no text.
        "unknown": says is None and any(variant(a)[0] not in told for a in c["abilities"]),
        "cost": c["mana_cost"] or "",
        "type": line,
        "types": c["types"],
        "colors": c["colors"],
        "size": size,
        "keywords": keywords,
        "abilities": [ability_text(a) for a in c["abilities"] if variant(a)[0] == "Activated"],
        "controller": o["controller"],
        "tapped": o["tapped"],
        "damage": o["damage"],
        "counters": o["counters"],
        "token": o["token"],
        "sick": o["summoning_sick"],
        "attached": o["attached"],
        "targets": [t for group in (o["announced"] or {}).get("targets", []) for t in group],
        "source": (o["announced"] or {}).get("source"),
    }


class Session:
    def __init__(
        self,
        deck: Imported,
        seats: tuple[Seat, ...] = ("human", "idle"),
        seed: int | None = None,
        texts: Texts | None = None,
        images: Images | None = None,
    ) -> None:
        self.deck, self.seats, self.texts, self.images = deck, seats, texts, images
        self.stop_always = False
        self.auto_pay = True
        self.restart(seed)

    def restart(self, seed: int | None = None, *, same_shuffle: bool = False) -> None:
        if not same_shuffle:
            self.seed = random.getrandbits(63) if seed is None else seed
        cards = mtg_sim.DeckWithSideboard(self.deck.main, commanders=self.deck.commanders)
        # An idle player only needs something to draw from.
        idle = mtg_sim.DeckWithSideboard({"Wastes": 100})
        decks = [cards if s == "human" else idle for s in self.seats]
        options = {"commander": "Commander"} if self.deck.commanders else {}
        self._game = mtg_sim.Game(
            decks, seed=self.seed, first=0, ask_graveyard_order=False, **options
        )._game
        self._undo: list[_native.Game] = []
        self._picks: list[int] = []
        self._advance()

    # ---- Decisions ----

    def _decision(self) -> Json:
        raw = self._game.decision()
        return None if raw is None else json.loads(raw)

    def _advance(self) -> None:
        """Go on to the next question that a person has to answer."""
        self._picks = []
        while (d := self._decision()) is not None:
            if self.seats[d["decider"]] == "idle":
                answer = self._game.suggest('"Idle"', 0)
            elif (index := self._automatic(d)) is not None:
                answer = json.dumps({"Choose": index})
            else:
                return
            self._game.submit(answer)

    def _automatic(self, d: Json) -> int | None:
        """The option to take without asking, if the settings say so."""
        kind, value = variant(d["kind"])
        if kind != "Choose":
            return None
        options: list[Json] = value["options"]
        if self.auto_pay and d["reason"] == "ManaAbilities":
            advice = self._game.payment_advice()
            return None if advice is None else options.index(json.loads(advice))
        if self.auto_pay and d["reason"] == "SpendMana":
            return 0
        if d["reason"] == "Priority" and not self.stop_always and not self._stops(d, options):
            return options.index("Pass")
        return None

    def _stops(self, d: Json, options: list[Json]) -> bool:
        """Whether to ask what to do with priority: in the first main phase, and otherwise if there
        is something to do, in the other main phase, in combat, or about what others do."""
        me = d["decider"]
        view = json.loads(self._game.observe(me))
        cards = self._cards(view)

        def useful(option: Json) -> bool:
            kind, value = variant(option)
            if kind == "Activate" and value["obj"] in cards:
                c = cards[value["obj"]]["chars"]
                return not only_makes_mana(c["abilities"][value["ability"]])
            return kind != "Pass"

        if view["stack"]:
            others = any(o["controller"] != me for o in view["stack"])
            return others and any(map(useful, options))
        if view["active"] != me:
            return False
        if view["step"] == "PrecombatMain":
            return True
        steps = ("DeclareAttackers", "DeclareBlockers", "PostcombatMain")
        return view["step"] in steps and any(map(useful, options))

    def _next(self, d: Json) -> list[Json]:
        step = json.loads(_native.next_picks(json.dumps(d), self._picks))
        options: list[Json] = step.get("Pick", [])
        return options

    def pick(self, player: int, index: int) -> None:
        """Take one step towards an answer. Every kind of decision can be answered like this."""
        d = self._decision()
        if d is None or d["decider"] != player:
            raise ValueError("nothing is being asked of this player")
        if not 0 <= index < len(self._next(d)):
            raise ValueError("there is no such option")
        self._picks.append(index)
        step = json.loads(_native.next_picks(json.dumps(d), self._picks))
        if "Done" in step:
            self._undo.append(self._game.copy())
            self._game.submit(json.dumps(step["Done"]))
            self._advance()

    def attack_all(self, player: int) -> None:
        """Attack with everything that can and hasn't been asked about yet, players rather than
        what they control. The engine only offers what is legal together with the rest."""
        d = self._decision()
        if d is None or d["decider"] != player or variant(d["kind"])[0] != "Attack":
            raise ValueError("this player isn't choosing attackers")

        def wish(pick: Json) -> int:
            kind, value = variant(pick)
            return 0 if kind != "Attack" else 2 if "Player" in value[1] else 1

        answered = len(self._undo)
        while len(self._undo) == answered:
            wishes = [wish(p) for p in self._next(d)]
            self.pick(player, wishes.index(max(wishes)))

    def undo(self) -> None:
        """Back to the start of this answer, or else to the question before."""
        if self._picks:
            self._picks = []
        elif self._undo:
            self._game = self._undo.pop()

    def configure(self, *, stop_always: bool, auto_pay: bool) -> None:
        self.stop_always, self.auto_pay = stop_always, auto_pay

    # ---- What a player sees ----

    @staticmethod
    def _cards(view: Json) -> dict[int, Json]:
        zones = [view[z] for z in ("battlefield", "stack", "exile", "command", "phased_out")]
        for p in view["players"]:
            zones += [p["hand"], p["graveyard"], p["sideboard"], [c for _, c in p["library"]]]
        return {o["id"]: o for zone in zones for o in zone}

    def view(self, player: int) -> Json:
        """Everything the page of this player gets. It is made only from their observation."""
        o = json.loads(self._game.observe(player))
        cards = self._cards(o)

        def draw(zone: list[Json]) -> list[Json]:
            return [card(c, self.texts, self.images) for c in zone]

        zones = ("battlefield", "stack", "exile", "command", "phased_out")
        drawn = {z: draw(o[z]) for z in zones}
        for c in drawn["command"]:
            if c["name"] == "Ability":
                c["name"] = "Emblem"
        d = o["decision"]
        question = None
        if d is not None:
            about = cards.get(d["about"])
            text = QUESTIONS.get(d["reason"], words(d["reason"]))
            question = {
                "text": f"{card(about)['name']}: {text}" if about else text,
                "priority": d["reason"] == "Priority",
                "options": [label(p, cards, player) for p in self._next(d)],
                "started": bool(self._picks),
                "attack": variant(d["kind"])[0] == "Attack",
            }
        result = self._game.outcome()
        winners = None if result is None else list(outcome_from_json(json.loads(result)).winners)
        return {
            "me": player,
            "turn": o["turn"],
            "active": o["active"],
            "step": words(o["step"]),
            "players": [
                {
                    **{k: p[k] for k in ("life", "hand_size", "library_size", "counters")},
                    "mana": [LETTERS[m] for m in p["mana"]],
                    "hand": draw(p["hand"]),
                    "graveyard": draw(p["graveyard"]),
                }
                for p in o["players"]
            ],
            **drawn,
            "texts": self.texts.state if self.texts else "missing",
            "images": self.images.state if self.images else "off",
            "without_image": self.images.missing if self.images else [],
            "attacking": [a["obj"] for a in o["combat"]],
            "question": question,
            "over": winners is not None,
            "winners": winners,
            "can_undo": bool(self._undo or self._picks),
            "stop_always": self.stop_always,
            "auto_pay": self.auto_pay,
        }


def label(pick: Json, cards: dict[int, Json], me: int) -> Json:
    """An option in words, and the objects it is about, so that they can be clicked."""

    def name(e: Json) -> str:
        if isinstance(e, dict):
            kind, value = variant(e)
            if kind == "Player":
                return "you" if value == me else "the opponent"
            e = value
        return card(cards[e])["name"] if e in cards else "a card"

    def result(text: str, *about: Json) -> Json:
        ids = [variant(a)[1] if isinstance(a, dict) else a for a in about if a is not None]
        players = [variant(a)[1] for a in about if isinstance(a, dict) and "Player" in a]
        text = text[:1].upper() + text[1:]
        return {"text": text, "card": None if players or not ids else ids[0], "players": players}

    kind, v = variant(pick)
    match kind:
        case "Yes" | "No":
            return result(kind)
        case "Number":
            return result(str(v))
        case "Take":
            return result(f"Choose {name(v)}", v)
        case "Skip":
            return result(f"Leave out {name(v)}")
        case "Attack":
            return result(f"{name(v[0])} attacks {name(v[1])}", v[0])
        case "Block":
            return result(f"{name(v['blocker'])} blocks {name(v['attacker'])}", v["blocker"])
        case "Assign":
            return result(f"{v[1]} to {name(v[0])}", v[0])
    # Pick::Choose, with one of the engine's choices.
    kind, v = variant(v)
    match kind:
        case "PlayLand" | "PlayBack" | "Cast":
            return result(f"{'Cast' if kind == 'Cast' else 'Play'} {name(v)}", v)
        case "CastAs":
            return result(f"Cast {name(v['card'])} ({json.dumps(v['form'])})", v["card"])
        case "Activate":
            c = cards.get(v["obj"])
            text = "ability"
            if c is not None:
                text = ability_text(c["chars"]["abilities"][v["ability"]])
            return result(f"{name(v['obj'])} — {text}", v["obj"])
        case "Player":
            return result(name({"Player": v}), {"Player": v})
        case "Object" | "Instead" | "Splice" | "Undo" | "Keep":
            verb = "" if kind == "Object" else words(kind) + " "
            return result(verb + name(v), v)
        case "Mana" | "PayMana":
            return result(f"{{{LETTERS[v]}}}")
        case "Spend":
            return result(f"{{{LETTERS[v['kind']]}}} from {name(v['source'])}")
        case "Mode" | "OptionalCost" | "AlternativeCost" | "PayWith" | "Pile":
            return result(f"{words(kind)} {v + 1}")
    if v is None:
        return result(words(kind))
    about = next(
        (v[k] for k in ("obj", "source", "card", "on") if isinstance(v, dict) and k in v), None
    )
    if about is not None:
        rest = {k: x for k, x in v.items() if x != about}
        return result(f"{words(kind)}: {name(about)} {json.dumps(rest)}", about)
    return result(f"{words(kind)} {json.dumps(v)}")
