"""A game as somebody plays it: what they see, what they are asked, and what is done for them.

Rules are the engine's business. This only shows its observations and decisions, and answers those
that a setting says not to ask about.
"""

from __future__ import annotations

import functools
import hashlib
import json
import random
import re
from dataclasses import dataclass, field
from typing import Any, Literal

import mtg_sim
from mtg_sim import _native
from mtg_sim.types import outcome_from_json

from .decks import Imported
from .images import Images
from .oracle import Texts
from .wording import (
    LETTERS,
    Told,
    emblem_text,
    emblems,
    given,
    is_just_mana,
    keyword_of,
    modes,
    named_options,
    ways_to_pay,
    words,
)
from .wording import variant as variant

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
    "WhichCost": "Which cost do you pay?",
    "CastNow": "Cast this now?",
    "RevealDrawn": "Reveal the card you drew?",
    "ChooseWord": "Choose a word",
    "Replacement": "Which effect applies first?",
    "Permission": "How do you play this?",
    "MergeOver": "Put this on top? No puts it underneath.",
}
TARGETS = ("Object", "Player")
#: What is asked about the spell or ability that is being put on the stack: the top one.
ANNOUNCING = ("Mode", "WhichCost", "OptionalCosts", "X")


def whole(o: Json) -> Json:
    """What a card is called and costs, all of it. A Room says so also while its doors are locked."""
    c = o["face"] or o["chars"]
    other = o.get("whole") or {}
    return other if (other.get("other") or {}).get("layout") == "Room" else c


def costs(c: Json) -> str:
    """ "{1}{R} // {1}{U}" for a card with halves, each of which has its own cost."""
    other = c.get("other") or {}
    if other.get("layout") not in ("Split", "Room"):
        return c["mana_cost"] or ""
    return " // ".join(h["mana_cost"] or "" for h in other["each"])


def level(c: Json) -> int:
    """The level of a Class: the highest of those whose abilities it has."""
    has, reached = [json.dumps(a) for a in c["abilities"]], 1
    for a in c["abilities"]:
        match a:
            case {
                "Static": {
                    "only_if": {"Compare": [{"Level": "This"}, "Ge", {"N": n}]},
                    "does": [{"Gain": given}],
                }
            } if all(json.dumps(g) in has for g in given):
                reached = max(reached, n)
    return reached


def state(o: Json) -> list[str]:
    """What has become of it that no counter shows and its picture can't."""
    c, notes = o["chars"], []
    if "Class" in c["subtypes"]:
        notes.append(f"level {level(c)}")
    if o.get("whole") and "Room" in c["subtypes"]:
        halves = o["whole"]["other"]["each"]
        open_ones = [h["name"] for i, h in enumerate(halves) if o["doors"] >> i & 1]
        notes.append(f"unlocked: {' and '.join(open_ones)}" if open_ones else "both doors locked")
    notes += ["prepared"] if o["prepared"] else []
    notes += [words(d).lower() for d in c.get("designations", [])]
    notes += [f"{o['sector'].lower()} sector"] if o.get("sector") else []
    notes += [f"named {n}" for n in o.get("names", [])]
    return notes + [f"rolled {result}" for _, result in o.get("dice", [])]


def card(o: Json, texts: Texts | None = None, images: Images | None = None) -> Json:
    """What the page needs to draw something."""
    c, all_of_it = o["face"] or o["chars"], whole(o)
    title = all_of_it["name"]
    # What has lost all abilities doesn't do what it says.
    says = texts.of(title) if texts and title and all_of_it["abilities"] else None
    told = told_of(o, texts)
    own = [(i, c["abilities"][i]) for i in told.own()]
    line = " ".join(c["supertypes"] + c["types"])
    if c["subtypes"]:
        # A changeling has hundreds.
        many = len(c["subtypes"]) > 50
        line += " — " + ("every creature type" if many else " ".join(c["subtypes"]))
    image, stand_in = None, False
    if images and o["token"] and not o["face_down"]:
        image, stand_in = images.token(o)
    elif images and title:
        image = images.path(title)
    size = None if c["power"] is None else f"{c['power']}/{c['toughness']}"
    return {
        "id": o["id"],
        "like": likeness(o),
        "owner": o["owner"],
        "name": title or ("Face-down card" if o["face_down"] else "Ability"),
        "text": says or "",
        "image": image,
        # The picture is of another token, because this one was never printed.
        "stand_in": stand_in,
        # It does more than the keywords and activated abilities below, and there is no text.
        "unknown": says is None
        and any(keyword_of(a) is None and variant(a)[0] != "Activated" for _, a in own),
        "cost": costs(all_of_it),
        "type": line,
        "types": c["types"],
        "colors": c["colors"],
        "size": size,
        "keywords": [words(k) for _, a in own if (k := keyword_of(a))],
        # Those that its text doesn't have.
        "given": given([a for _, a in own], says) if says else [],
        # With their costs, for when there is no text.
        "abilities": [told.say(i) for i, a in own if keyword_of(a) or variant(a)[0] == "Activated"],
        "controller": o["controller"],
        "tapped": o["tapped"],
        "damage": o["damage"],
        "counters": o["counters"],
        "state": state(o),
        # Of a battle: who protects it.
        "protector": o["protector"],
        # Its picture has what it is now upside down.
        "flipped": o["flipped"],
        "token": o["token"],
        "sick": o["summoning_sick"],
        "attached": o["attached"],
        "targets": [t for group in (o["announced"] or {}).get("targets", []) for t in group],
        "source": (o["announced"] or {}).get("source"),
    }


def likeness(o: Json) -> str:
    """The same for two objects if nothing that this player can see tells them apart."""
    rest = json.dumps({k: v for k, v in o.items() if k != "id"}, sort_keys=True)
    return hashlib.blake2b(rest.encode(), digest_size=8).hexdigest()


#: What the page says about a game that the engine has stopped by itself.
STOPPED = {
    "DecisionLimit": "The game was stopped: it goes on and on",
    "StepLimit": "The game was stopped: what happens now never ends",
    "ObjectLimit": "The game was stopped: there is far too much of something",
}


class Session:
    def __init__(
        self,
        deck: Imported,
        seats: tuple[Seat, ...] = ("human", "idle"),
        seed: int | None = None,
        texts: Texts | None = None,
        images: Images | None = None,
        position: mtg_sim.Position | None = None,
        stop_always: bool = False,
        ask_all: bool = False,
    ) -> None:
        self.position, self.ask_all = position, ask_all
        self.deck, self.seats, self.texts, self.images = deck, seats, texts, images
        self.stop_always = stop_always
        self.auto_pay = True
        self.random_triggers = not ask_all
        self.restart(seed)

    def restart(self, seed: int | None = None, *, same_shuffle: bool = False) -> None:
        if not same_shuffle:
            self.seed = random.getrandbits(63) if seed is None else seed
        cards = mtg_sim.DeckWithSideboard(self.deck.main, commanders=self.deck.commanders)
        self._undo: list[tuple[_native.Game, dict[int, bool]]] = []
        self._picks: list[int] = []
        #: The last decision as the engine gave it, and what it says.
        self._last: tuple[str | None, Json] = (None, None)
        self._random = random.Random(self.seed)
        #: Who has said before the engine asks whether they take another mulligan.
        self._declared: dict[int, bool] = {}
        if self.position is not None:
            # Only games with commanders know what one is. Life stays that of other games.
            there = [p for s in self.position.sides for p in s.battlefield]
            leads = any(isinstance(p, mtg_sim.Permanent) and p.commander for p in there)
            fixed: Json = {"commander": "Commander", "starting_life": 20} if leads else {}
            self._game = mtg_sim.Game(
                self.position,
                seed=self.seed,
                ask_graveyard_order=False,
                auto_forced=not self.ask_all,
                **fixed,
            )._game
            self._advance()
            return
        # An idle player only needs something to draw from.
        idle = mtg_sim.DeckWithSideboard({"Wastes": 100})
        decks = [cards if s == "human" else idle for s in self.seats]
        options = {"commander": "Commander"} if self.deck.commanders else {}
        self._game = mtg_sim.Game(
            decks, seed=self.seed, first=0, ask_graveyard_order=False, **options
        )._game
        self._advance()

    # ---- Decisions ----

    def _decision(self) -> Json:
        """Not to be changed: it is the same object as long as the question stays."""
        raw = self._game.decision()
        if raw != self._last[0]:
            self._last = raw, None if raw is None else json.loads(raw)
        return self._last[1]

    def stopped(self) -> str | None:
        """Why the engine cut the game short, if it did, and what was resolving. Nobody has won, and
        it isn't a draw."""
        result = self._game.outcome()
        why = None if result is None else outcome_from_json(json.loads(result)).aborted
        if why is None:
            return None
        stack = json.loads(self._game.observe(0))["stack"]
        name = (stack[-1]["face"] or stack[-1]["chars"])["name"] if stack else ""
        return STOPPED.get(why, why) + (f", with {name} on the stack" if name else "")

    def _early(self, d: Json) -> bool:
        """Whether to ask about another mulligan before cards are put back for the last one. By
        [CR 103.5] they are put back first, but a hand that isn't kept is shuffled away anyway."""
        me = d["decider"]
        if d["reason"] != "MulliganBottom" or me in self._declared or self.seats[me] == "idle":
            return False
        _, select = variant(d["kind"])
        if select["min"] >= len(select["from"]):
            return False  # There can't be another one.
        # Serum Powder is used after cards are put back, and counts what is left.
        hand = json.loads(self._game.observe(me))["players"][me]["hand"]
        kinds = (variant(a)[0] for o in hand for a in o["chars"]["abilities"])
        return "CouldMulligan" not in kinds

    def _asked(self) -> Json:
        """What a person is asked now: what the engine asks, or something that comes before it."""
        d = self._decision()
        if d is not None and self._early(d):
            return {**d, "reason": "Mulligan", "kind": "YesNo"}
        return d

    @staticmethod
    def _first(d: Json, *picks: int) -> str:
        """The answer that begins with these picks and goes on with the first of each."""
        chosen = list(picks)
        while "Done" not in (step := json.loads(_native.next_picks(json.dumps(d), chosen))):
            chosen.append(0)
        return json.dumps(step["Done"])

    def _remember(self) -> None:
        self._undo.append((self._game.copy(), dict(self._declared)))

    def _advance(self) -> None:
        """Go on to the next question that a person has to answer."""
        self._picks = []
        while (d := self._decision()) is not None:
            me = d["decider"]
            if d["reason"] not in ("Mulligan", "MulliganBottom", "CouldMulligan"):
                self._declared = {}
            if self.seats[me] == "idle":
                answer = self._game.suggest('"Idle"', 0)
            elif d["reason"] == "Mulligan" and me in self._declared:
                answer = self._first(d, 0 if self._declared.pop(me) else 1)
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
        if self.random_triggers and d["reason"] == "TriggerOrder":
            return self._random.randrange(len(options))
        if d["reason"] == "Priority" and not self.stop_always and not self._stops(d, options):
            return options.index("Pass")
        return None

    def _stops(self, d: Json, options: list[Json]) -> bool:
        """Whether to ask what to do with priority: if there is something to do besides making mana,
        in a main phase, in combat, or about what others do. The engine offers only what can be paid."""
        me = d["decider"]
        view = json.loads(self._game.observe(me))
        cards = self._cards(view)

        def useful(option: Json) -> bool:
            kind, value = variant(option)
            if kind == "Activate" and value["obj"] in cards:
                c = cards[value["obj"]]["chars"]
                return not is_just_mana(c["abilities"][value["ability"]])
            return kind != "Pass"

        if view["stack"]:
            others = any(o["controller"] != me for o in view["stack"])
            return others and any(map(useful, options))
        if view["active"] != me:
            return False
        steps = ("PrecombatMain", "DeclareAttackers", "DeclareBlockers", "PostcombatMain")
        return view["step"] in steps and any(map(useful, options))

    def _step(self, d: Json) -> Json:
        """What comes after the picks so far."""
        if d is self._last[1]:
            return json.loads(self._game.next_picks(self._picks))
        return json.loads(_native.next_picks(json.dumps(d), self._picks))

    def _next(self, d: Json) -> list[Json]:
        step = self._step(d)
        options: list[Json] = step.get("Pick", [])
        return options

    def pick(self, player: int, index: int) -> None:
        """Take one step towards an answer. Every kind of decision can be answered like this."""
        d = self._asked()
        if d is None or d["decider"] != player:
            raise ValueError("nothing is being asked of this player")
        if not 0 <= index < len(self._next(d)):
            raise ValueError("there is no such option")
        self._picks.append(index)
        step = self._step(d)
        if "Done" in step:
            self._remember()
            real = self._decision()
            if d["reason"] != real["reason"]:  # Asked early.
                self._declared[player] = again = index == 0
                if again:  # Whatever is put back is shuffled in with the rest.
                    self._game.submit(self._first(real))
            else:
                self._game.submit(json.dumps(step["Done"]))
            self._advance()

    def order_randomly(self, player: int) -> None:
        """Put all abilities that wait for this player to order them on the stack in any order."""
        d = self._decision()
        if d is None or d["decider"] != player or d["reason"] != "TriggerOrder":
            raise ValueError("this player isn't ordering abilities")
        self._remember()
        while d is not None and (d["decider"], d["reason"]) == (player, "TriggerOrder"):
            options = variant(d["kind"])[1]["options"]
            self._game.submit(json.dumps({"Choose": self._random.randrange(len(options))}))
            d = self._decision()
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

    @staticmethod
    def _attacks(d: Json, wish: list[Json]) -> list[Json]:
        """What comes nearest to these attacks and no others: some may be impossible, or needed."""
        picks: list[int] = []
        while "Done" not in (step := json.loads(_native.next_picks(json.dumps(d), picks))):
            options = [variant(p) for p in step["Pick"]]
            wanted = (i for i, (kind, v) in enumerate(options) if kind == "Attack" and v in wish)
            left_out = (i for i, (kind, _) in enumerate(options) if kind == "Skip")
            picks.append(next(wanted, next(left_out, 0)))
        attacks: list[Json] = step["Done"]["Attack"]
        return attacks

    def declare(self, player: int, pairs: list[Json]) -> None:
        """Attack with exactly these: pairs of a creature and what it attacks."""
        d = self._decision()
        if d is None or d["decider"] != player or variant(d["kind"])[0] != "Attack":
            raise ValueError("this player isn't choosing attackers")
        attacks = self._attacks(d, pairs)
        cards = self._cards(json.loads(self._game.observe(player)))
        for verb, these, others in (("can't", pairs, attacks), ("has to", attacks, pairs)):
            wrong = [p for p in these if p not in others]
            if wrong:
                name = card(cards[wrong[0][0]])["name"] if wrong[0][0] in cards else "That"
                raise ValueError(f"{name} {verb} attack like this")
        self._picks = []
        self._remember()
        self._game.submit(json.dumps({"Attack": attacks}))
        self._advance()

    def _picked(self, d: Json) -> list[Json]:
        """What has been picked so far for the answer to this question, except what is left out."""
        out = []
        for n, i in enumerate(self._picks):
            step = json.loads(_native.next_picks(json.dumps(d), self._picks[:n]))
            kind, v = variant(step["Pick"][i])
            if kind in ("Take", "Attack"):
                e = v if kind == "Take" else {"Object": v[0]}
                out.append({"kind": "attack" if kind == "Attack" else "take", "what": e})
            elif kind == "Block":
                out.append({"kind": "block", "what": {"Object": v["blocker"]}})
            elif kind == "Choose" and d["reason"] == "Targets" and variant(v)[0] in TARGETS:
                out.append({"kind": "take", "what": v})
        return out

    def undo(self) -> None:
        """Back to the start of this answer, or else to the question before."""
        if self._picks:
            self._picks = []
        elif self._undo:
            self._game, self._declared = self._undo.pop()

    def configure(self, *, stop_always: bool, auto_pay: bool, random_triggers: bool = True) -> None:
        self.stop_always, self.auto_pay = stop_always, auto_pay
        self.random_triggers = random_triggers

    # ---- What a player sees ----

    @staticmethod
    def _cards(view: Json) -> dict[int, Json]:
        zones = [view[z] for z in ("battlefield", "stack", "exile", "command", "phased_out")]
        for p in view["players"]:
            zones += [p["hand"], p["graveyard"], p["sideboard"], [c for _, c in p["library"]]]
        return {o["id"]: o for zone in zones for o in zone}

    def _makers(self, emblem: Json) -> list[str]:
        """The cards that an emblem can come from: of those of the deck, if it is one of them."""
        if emblem.get("maker"):
            return [emblem["maker"]]
        every = makers_of(emblem["chars"]["abilities"])
        mine = {*self.deck.main, *self.deck.commanders}
        if self.images:
            mine = {f for name in mine for f in self.images.faces(name)}
        return [n for n in every if n in mine] or every

    def _emblem(self, emblem: Json, makers: list[str]) -> Json:
        """What it is called, and what it says according to the card that made it."""
        abilities = emblem["chars"]["abilities"]
        said = {
            emblem_text(abilities, printed(n) or [], self.texts.of(n) if self.texts else None)
            for n in makers
        }
        text = said.pop() if len(said) == 1 else emblem_text(abilities, [], None)
        name = f"Emblem ({makers[0]})" if len(makers) == 1 else "Emblem"
        return {"name": name, "text": text, "unknown": False}

    def _markers(self, o: Json) -> list[Json]:
        """What players have that is neither a card nor a counter, with whose it is and a picture."""
        found: list[tuple[str, int | None, int | None]] = [
            (name, o[key], None)
            for name, key in (("The Monarch", "monarch"), ("The Initiative", "initiative"))
            if o[key] is not None
        ]
        for i, p in enumerate(o["players"]):
            if "CitysBlessing" in p["designations"]:
                found.append(("City's Blessing", i, None))
            if p["tempted"]:
                found.append(("The Ring", i, p["tempted"]))
            if p["speed"]:
                name = "Max Speed" if p["speed"] == 4 else "Start Your Engines!"
                found.append((name, i, p["speed"]))
        if o["time"]:
            found.append((o["time"], None, None))
        # `count` is how fast they are, or how often the Ring has tempted them.
        return [
            {
                "name": n,
                "player": p,
                "count": count,
                "image": self.images.helper(n) if self.images else None,
            }
            for n, p, count in found
        ]

    def view(self, player: int) -> Json:
        """Everything the page of this player gets. It is made only from their observation."""
        o = json.loads(self._game.observe(player))
        cards = self._cards(o)
        behind = json.loads(self._game.abilities_behind(player))
        on_stack = {int(k): a for k, a in behind["stack"].items()}

        def draw(zone: list[Json]) -> list[Json]:
            return [card(c, self.texts, self.images) for c in zone]

        zones = ("battlefield", "stack", "exile", "command", "phased_out")
        drawn = {z: draw(o[z]) for z in zones}
        for c, seen in zip(drawn["command"], o["command"], strict=True):
            if c["name"] == "Ability":
                makers = self._makers(seen)
                c |= self._emblem(seen, makers)
                if self.images:
                    c["image"] = self.images.emblem(makers)
            elif self.images and "Dungeon" in c["types"]:
                c["image"] = self.images.helper(c["name"])
        for c in drawn["stack"]:
            # What an ability says, next to the name of its source.
            if c["id"] in on_stack:
                source = cards.get(c["source"])
                c["ability"] = ability_of(source, on_stack[c["id"]], self.texts)
        d = o["decision"] and self._asked()
        question = None
        if d is not None:
            about = cards.get(d["about"])
            top = (
                o["stack"][-1] if o["stack"] and d["reason"] in (*ANNOUNCING, "HowToPay") else None
            )
            if d["about"] is not None and about is None and o["stack"]:
                # What is about to enter can't be seen yet, but the spell that it was can.
                top = o["stack"][-1]
            ask = Asked(
                d,
                top,
                self.texts,
                on_stack,
                {int(k): a for k, a in behind["waiting"].items()},
                o["piles"],
            )
            if about is None and top is not None and d["reason"] in ANNOUNCING:
                about = cards.get((top["announced"] or {}).get("source") or top["id"])
            text = QUESTIONS.get(d["reason"], words(d["reason"]))
            if d["reason"] == "Mulligan" and (real := self._decision())["reason"] != "Mulligan":
                n = variant(real["kind"])[1]["min"]
                text = f"Take another mulligan? If you keep, you put {n} card{'s' * (n > 1)} back"
            question = {
                "text": f"{card(about)['name']}: {text}" if about else text,
                "priority": d["reason"] == "Priority",
                "mulligan": d["reason"] == "Mulligan",
                "options": [label(p, cards, player, ask) for p in self._next(d)],
                "started": bool(self._picks),
                "attack": variant(d["kind"])[0] == "Attack",
                "order": d["reason"] == "TriggerOrder",
                "targets": d["reason"] == "Targets",
                "picked": self._picked(d),
            }
            if question["attack"]:
                # All attacks there could be, to be chosen in any order, and those that must be.
                pairs = variant(d["kind"])[1]["pairs"]
                question["pairs"] = [
                    {"pair": p, "text": label({"Attack": p}, cards, player)["text"]} for p in pairs
                ]
                question["must"] = self._attacks(d, [])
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
            "markers": self._markers(o),
            "texts": self.texts.state if self.texts else "missing",
            "images": self.images.state if self.images else "off",
            "without_image": self.images.missing if self.images else [],
            "attacking": [a["obj"] for a in o["combat"]],
            "combat": [
                {"card": a["obj"], "target": a["target"], "blockers": a["blockers"]}
                for a in o["combat"]
            ],
            "question": question,
            "over": winners is not None,
            "winners": winners,
            "stopped": self.stopped(),
            "can_undo": bool(self._undo or self._picks),
            "stop_always": self.stop_always,
            "auto_pay": self.auto_pay,
            "random_triggers": self.random_triggers,
        }


def ability_of(source: Json | None, ability: Json, texts: Texts | None) -> str:
    """What the source of an ability says about it, or what the engine knows if it has changed."""
    told = told_of(source, texts) if source is not None else None
    i = None if told is None else told.find(ability)
    return Told([ability]).say(0) if told is None or i is None else told.say(i)


#: By name of a card or a face, and how many cards there were when this was read.
_printed: dict[str, list[Json]] = {}
_read = [0]
#: Names that no card had then, such as those of most tokens.
_lacking: set[str] = set()


def printed(name: str) -> list[Json] | None:
    """The abilities that the card or face with this name has. Cards can be added at any time."""

    def add(j: Json) -> None:
        if isinstance(j, list):
            for x in j:
                add(x)
        elif isinstance(j, dict) and "name" in j:
            _printed.setdefault(j["name"], j.get("abilities", []))
            add(list((j.get("other") or {}).values()))

    if name not in _printed:
        if _read[0] != (n := _native.how_many()):
            _lacking.clear()
            _read[0] = n
        if name not in _lacking:
            found = _native.definition_with(name)
            add(json.loads(found or "null"))
            if name not in _printed:
                _lacking.add(name)
    return _printed.get(name)


#: The cards and faces that create an emblem with these abilities, and how many cards were read.
_makers: dict[str, list[str]] = {}
_made = [0]


def makers_of(emblem: list[Json]) -> list[str]:
    if _made[0] != (n := len(_native.names_of_all())):
        printed("")  # Reads them all.
        _makers.clear()
        for name, abilities in _printed.items():
            for e in emblems(abilities):
                _makers.setdefault(json.dumps(e), []).append(name)
        _made[0] = n
    # What the card calls the giver is the very object that made it by now.
    known = re.sub(r'\{"Maker": \d+\}', '"Giver"', json.dumps(emblem))
    return _makers.get(known, [])


@functools.lru_cache(maxsize=4096)
def _told(abilities: str, name: str, text: str | None) -> Told:
    on_card = printed(name) if text else None
    return Told(json.loads(abilities), text if on_card is not None else None, on_card)


def told_of(o: Json, texts: Texts | None) -> Told:
    c = o["face"] or o["chars"]
    text = texts.of(c["name"]) if texts and c["name"] else None
    return _told(json.dumps(c["abilities"]), c["name"] or "", text)


def is_kind(o: Json, i: int, *kinds: str) -> bool:
    abilities = (o["face"] or o["chars"])["abilities"]
    return i < len(abilities) and bool(
        {variant(abilities[i])[0], keyword_of(abilities[i])} & set(kinds)
    )


@dataclass
class Asked:
    """What a question is about, beyond its options."""

    decision: Json
    #: The spell or ability that is being put on the stack.
    top: Json | None = None
    texts: Texts | None = None
    #: The abilities on the stack, by object, and those that wait to be put there.
    on_stack: dict[int, Json] = field(default_factory=dict)
    waiting: dict[int, Json] = field(default_factory=dict)
    #: What is in the piles that one is chosen from.
    piles: list[list[int]] = field(default_factory=list)

    def cost(self, i: int) -> str | None:
        """An ability of the spell that is being cast, such as its kicker."""
        return None if self.top is None else told_of(self.top, self.texts).say(i)

    def ways(self) -> list[str]:
        return [] if self.top is None else ways_to_pay(self.top["chars"]["abilities"])

    def mode(self, i: int, cards: dict[int, Json]) -> str | None:
        kind, v = variant(self.decision["kind"])
        if kind == "Name":
            return str(v["names"][i])
        top = self.top or cards.get(self.decision["about"])
        if top is None:
            return None
        ability = self.on_stack.get(top["id"])
        o: Json = top if ability is None else (cards.get(top["announced"]["source"]) or top)
        c = o["face"] or o["chars"]
        text = self.texts.of(c["name"]) if self.texts and c["name"] else None
        these = c["abilities"] if ability is None else [ability]
        if self.decision["reason"] == "Mode":
            found = modes(these, text)
        elif self.decision["reason"] == "VillainousChoice":
            says = r"faces? a villainous choice — ([^\n]*?), or ([^\n]*?)\.?(?:\n|$)"
            m = re.search(says, text or "")
            found = list(m.groups()) if m else []
        else:
            found = named_options(these)
        return found[i] if i < len(found) else None


def halves_of(o: Json) -> list[Json]:
    """The halves of a Room, wherever it is."""
    c = o.get("whole") or o["face"] or o["chars"]
    return list((c.get("other") or {}).get("each", []))


def other_face(o: Json) -> str | None:
    """The name of the back of a card, if what is up is its front."""
    faces = halves_of(o)
    return faces[-1]["name"] if faces else None


def cast_as(form: Json, o: Json | None, texts: Texts | None) -> str:
    kind, side = variant(form)
    if o is None:
        return "a card"
    c = o["face"] or o["chars"]
    if kind == "Side" and side is not None:
        sides = (c.get("other") or {}).get("each", [])
        # Of a split card, what it could be are its halves.
        side = sides[side - 1] if side <= len(sides) else c
        return f"{side['name']} {side['mana_cost'] or ''}".strip()
    told = told_of(o, texts)
    if kind == "FaceDown":
        how = next(iter(told.own_words("Morph", "Megamorph", "Disguise")), None)
        return f"{c['name']} face down for {{3}}" + (f" ({how})" if how else "")
    how = next(iter(told.own_words("Bestow")), None)
    return f"{c['name']} — {how or words(kind)}"


def label(pick: Json, cards: dict[int, Json], me: int, ask: Asked | None = None) -> Json:
    """An option in words, and the objects it is about, so that they can be clicked."""

    def name(e: Json) -> str:
        if isinstance(e, dict):
            kind, value = variant(e)
            if kind == "Player":
                return "you" if value == me else "the opponent"
            e = value
        return card(cards[e])["name"] if e in cards else "a card"

    texts = ask.texts if ask else None

    def ability(e: int, i: int) -> str:
        return told_of(cards[e], texts).say(i) if e in cards else "ability"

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
        case "PlayBack" if v in cards and (back := other_face(cards[v])):
            return result(f"Play {back}", v)
        case "Door" if v["obj"] in cards and (halves := halves_of(cards[v["obj"]])):
            o, half = cards[v["obj"]], halves[v["half"]]
            if o["doors"] >> v["half"] & 1:
                return result(f"Lock {half['name']}", v["obj"])
            return result(f"Unlock {half['name']} {half['mana_cost'] or ''}".strip(), v["obj"])
        case "Counter" if v["on"] in cards and v["kind"] < len(cards[v["on"]]["counters"]):
            which = sorted(cards[v["on"]]["counters"])[v["kind"]]
            return result(f"{which} counter from {name(v['on'])}", v["on"])
        case "PlayLand" | "PlayBack" | "Cast":
            return result(f"{'Cast' if kind == 'Cast' else 'Play'} {name(v)}", v)
        case "CastAs":
            return result(f"Cast {cast_as(v['form'], cards.get(v['card']), texts)}", v["card"])
        # What the rules let its owner do isn't what the card says about these.
        case "Special" if v["obj"] in cards and is_kind(
            cards[v["obj"]], v["ability"], "SetsAside", "Companion"
        ):
            return result(f"{name(v['obj'])} — {{3}}: Put this into your hand", v["obj"])
        case "Activate" | "Special" | "OpeningHand":
            return result(f"{name(v['obj'])} — {ability(v['obj'], v['ability'])}", v["obj"])
        case "Because" | "Reduce":
            # After its abilities, or instead of them, come the effects that it has made.
            by = v["obj"] if kind == "Because" else v["source"]
            what = "MayPlayFrom" if kind == "Because" else "CostChange"
            known = by in cards and is_kind(cards[by], v["ability"], what)
            text = f": {ability(by, v['ability'])}" if known else ""
            return result(f"Because of {name(by)}{text}", by)
        case "Counter":
            # By its place among the kinds that are on it.
            kinds = sorted(cards[v["on"]]["counters"]) if v["on"] in cards else []
            which = f"{kinds[v['kind']]} " if v["kind"] < len(kinds) else ""
            return result(f"{which}counter from {name(v['on'])}", v["on"])
        case "PayWith" if ask and v < len(ways := ask.ways()):
            return result(ways[v])
        case "Counter":
            # One of the kinds on it, by the alphabet.
            kinds = sorted((cards.get(v["on"]) or {}).get("counters") or {})
            which = f"{kinds[v['kind']]} counter" if v["kind"] < len(kinds) else "counter"
            article = "An" if which[0] in "aeiou" else "A"
            return result(f"{article} {which} from {name(v['on'])}", v["on"])
        case "Sector":
            return result(f"{v} sector")
        case "Ignore":
            return result(
                f"Pay to ignore {name(v['obj'])}: {ability(v['obj'], v['ability'])}", v["obj"]
            )
        case "TurnFaceUp":
            o = cards.get(v["obj"])
            costs = (
                [a for a in told_of(o, texts).own_words("Morph", "Megamorph", "Disguise")]
                if o
                else []
            )
            how = costs[v["way"]] if v["way"] < len(costs) else "for its mana cost"
            return result(f"Turn {name(v['obj'])} face up — {how}", v["obj"])
        case "Trigger":
            text = (
                ability_of(cards.get(v["source"]), ask.waiting[v["waiting"]], texts)
                if ask and v["waiting"] in ask.waiting
                else "triggered ability"
            )
            return result(f"{name(v['source'])} — {text}", v["source"])
        case "Replace":
            nth = f" ({v['nth'] + 1})"
            return result(f"Effect of {name(v['source'])}{nth}", v["source"])
        case "Word":
            return result(str(variant(v)[1] or v))
        case "NormalCost":
            cost = ask.top["chars"]["mana_cost"] if ask and ask.top else None
            return result(f"Normal cost {cost}" if cost else "Normal cost")
        case "AlternativeCost" | "OptionalCost" if ask and (said := ask.cost(v)):
            return result(said)
        case "CastWith" if ask and ask.top:
            return result(f"{ask.cost(v['by'])}, {ask.cost(v['cost'])}")
        case "Mode" if ask and (said := ask.mode(v, cards)):
            return result(said)
        case "Counter":
            kinds = sorted((cards.get(v["on"]) or {}).get("counters") or {})
            which = f"{kinds[v['kind']]} counter" if v["kind"] < len(kinds) else "Counter"
            return result(f"{which} on {name(v['on'])}", v["on"])
        case "AllModes":
            return result("All of them")
        case "Player":
            return result(name({"Player": v}), {"Player": v})
        case "Object" | "Instead" | "Splice" | "Undo" | "Keep":
            verb = "" if kind == "Object" else words(kind) + " "
            return result(verb + name(v), v)
        case "Counter" if v["on"] in cards:
            # What to remove as a cost. The kind is a number, in the order that they are shown in.
            kinds = [*cards[v["on"]]["counters"]]
            which = f"{kinds[v['kind']]} " if v["kind"] < len(kinds) else ""
            return result(f"{which}counter on {name(v['on'])}", v["on"])
        case "Mana" | "PayMana":
            return result(f"{{{LETTERS[v]}}}")
        case "Spend":
            return result(f"{{{LETTERS[v['kind']]}}} from {name(v['source'])}")
        case "Pile" if ask and v < len(ask.piles):
            pile = ", ".join(name(c) for c in ask.piles[v]) or "nothing"
            return result(f"Pile {v + 1}: {pile}")
        case "PayGeneric":
            return result(f"{{{v}}}")
        case "PayPart":
            return result("Pay the mana" if v == 0 else f"Pay the other cost, part {v}")
        case "ToZone":
            return result(f"To the {words(str(v)).lower()}")
        case "Reroll":
            return result(f"Reroll the {v['result']}")
        case "AfterRoll":
            to = f"{v['result']} into {v['result'] + v['change']}"
            what = f"turn {to}" if v["change"] else f"reroll the {v['result']}"
            return result(f"{name(v['obj'])} — {what}", v["obj"])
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
