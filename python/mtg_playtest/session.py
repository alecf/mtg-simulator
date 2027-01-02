"""A game as somebody plays it: what they see, what they are asked, and what is done for them.

Rules are the engine's business. This only shows its observations and decisions, and answers those
that a setting says not to ask about.
"""

from __future__ import annotations

import contextlib
import copy
import functools
import hashlib
import itertools
import json
import random
import re
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Literal

import mtg_sim
from mtg_sim import _native
from mtg_sim.types import Player, outcome_from_json

from .chronicle import Chronicle
from .decks import OPPONENT, Imported
from .images import Images
from .oracle import Texts
from .trail import Trail
from .wording import (
    LETTERS,
    Told,
    cost_text,
    emblem_text,
    emblem_told,
    emblems,
    gained,
    given,
    how_many_modes,
    is_about,
    is_just_mana,
    keyword_of,
    makes_mana,
    modes,
    named_options,
    paragraphs,
    plain,
    targets_said,
    wanted_text,
    ways_to_pay,
    words,
)
from .wording import variant as variant

Json = Any
#: Who answers for a player. For two people, both seats are "human": what is missing is a way to
#: tell which browser belongs to which seat. "random" makes random moves, and
#: "bot" those of the `Skill` that it is given: see docs/TWO_PLAYER.md.
Seat = Literal["human", "idle", "random", "bot"]
#: Those that have a deck and play it.
RIVALS = ("random", "bot")
#: Who begins.
First = Literal["me", "opponent", "random"]
#: A step of somebody's turn: whether of one's own, and which.
Stop = tuple[bool, str]
#: Where a game against a bot stops at first, also if there is nothing to do: nowhere.
STOPS: frozenset[Stop] = frozenset()
#: What an opponent who plays at random does in one turn before only passing.
MOST_ACTS = 20
#: The same for a bot, which stops by itself, but for the one time that it doesn't.
MOST_BOT_ACTS = 200

QUESTIONS = {
    "StartingPlayer": "Who goes first?",
    "Mulligan": "Take a mulligan?",
    "KeepHand": "Which opening hand do you keep?",
    "IgnoreRoll": "Which roll do you ignore?",
    "MulliganBottom": "Choose cards to put on the bottom of your library",
    "Priority": "Your move",
    "ManaAbilities": "Make mana to pay for this",
    "SpendMana": "Which mana do you spend?",
    "ManaColor": "Which mana do you add?",
    "Attackers": "Choose attackers",
    "Blockers": "Choose blockers",
    "BlockPiles": "Camouflage: Put blockers into piles, one for each attacker. Chance decides which of them each pile blocks",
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
    "OpeningHand": "Begin the game with something from your opening hand?",
    "CouldMulligan": "Use this before you decide whether to keep your hand?",
    "HowOften": "How many times do you pay?",
    "AsUnblocked": "Assign its combat damage as though it weren't blocked?",
    "Elsewhere": "Assign its combat damage to creatures that the defending player controls?",
    "AttackWhat": "Choose what it attacks",
    "Band": "Which creature attacks in a band with it?",
    "BlockWhat": "Choose what it blocks",
    "Splice": "Splice a card onto this spell?",
    "WhoAssists": "Who helps to pay for this?",
    "AssistMana": "Make mana to help pay for this spell?",
    "Assist": "Which mana do you give to help pay for this spell?",
    "Vote": "What do you vote for?",
    "VillainousChoice": "Choose what happens to you",
    "DivideAmongTargets": "Divide this among the targets",
    "WhichEvent": "Which of these does this ability trigger for?",
    "Enchant": "What does it enchant?",
    "StayTapped": "Which of these stay tapped?",
    "Untap": "Which one do you untap?",
    "TimestampOrder": "In which order do these enter? What enters last prevails",
    "Protector": "Who protects this battle?",
    "StandIn": "Who chooses for the player who has left?",
    "Amount": "Choose a number",
    "PickCounter": "Choose a counter",
    "ReduceBy": "Which part of this symbol does it cost less?",
    "ReductionOrder": "Which cost reduction applies next?",
    "PaymentOrder": "What do you pay next?",
    "Dungeon": "Which dungeon do you enter?",
    "Room": "Which room do you go to?",
    "OldWord": "Which word do you replace?",
    "NewWord": "Which word takes its place?",
    "AfterRoll": "Change the result of this roll?",
    "Reroll": "Which dice do you roll again?",
    "KeepCoin": "Which flip counts? Yes for one that was won or came up heads, No for the other",
    "StickerOn": "What do you put the sticker on?",
    "WhichSticker": "Which sticker do you put there?",
    "WhereInName": "After how many words of its name does the sticker go?",
    "KeepStickers": "Which card keeps the stickers?",
    "WhoChooses": "Who chooses the modes?",
    "Opponent": "Choose an opponent",
    "LifeTotal": "Who gets whose life total?",
    "OneOfTeam": "Which player of the team does this happen to?",
    "TeamOrder": "Which player of your team is first?",
    "DefendingPlayer": "Which opponent do you attack this turn?",
    "Separate": "Choose what goes into the first pile. The rest is the second",
    "ChoosePile": "Choose a pile",
    "WhereTo": "Where does it go?",
    "AssignSector": "Choose a sector for this creature",
    "Discard": "Choose what to discard",
    "Sacrifice": "Choose what to sacrifice",
    "CastAs": "What do you cast it as?",
    "WhichDoor": "Choose a door",
    "NewTargets": "Choose new targets",
    "WhichTarget": "Which target do you change?",
    "CopyOrder": "In which order do the copies go on the stack?",
    "Companion": "Do you reveal a companion?",
    "Conspiracies": "Which conspiracies do you use?",
    "RevealFromDeck": "Reveal this card from your deck, to set aside others for it?",
    "SetAside": "Which cards from your sideboard do you set aside for it?",
    "CommandZone": "Put your commander into the command zone?",
    "GraveyardOrder": "In which order do these go into the graveyard? The first is at the bottom",
    "PartsOrder": "In which order do these go there?",
    "WhichDamage": "How much of this damage does it prevent?",
    "DamageSource": "Choose a source of damage",
}
#: What a word is that is chosen. Some cards have words of their own.
WORDS = {"Color": "Choose a color", "Subtype": "Choose a type", "CardType": "Choose a card type"}
#: Questions that only come up while something resolves, which is what is on top of the stack.
RESOLVING = {
    "Amount", "CastAs", "CastNow", "ChooseObjects", "ChoosePile", "ChooseWord", "DamageSource",
    "AfterRoll", "Discard", "DivideAmongTargets", "HowOften", "IgnoreRoll", "KeepCoin", "LifeTotal",
    "May", "MayPay", "NewTargets", "NewWord", "OldWord", "PickCounter", "Reroll", "Sacrifice", "Search",
    "Separate", "StickerOn", "Vote", "WhichSticker", "WhichTarget",
}  # fmt: skip
#: Questions that aren't about what is on top of the stack, whatever is there.
APART = {
    "AttackWhat", "Attackers", "Band", "BlockPiles", "BlockWhat", "Blockers", "CombatDamage", "CommandZone",
    "Companion", "Conspiracies", "CouldMulligan", "HandSize", "KeepHand", "LegendRule", "Mulligan",
    "MulliganBottom", "OpeningHand", "Priority", "StartingPlayer", "StayTapped", "TriggerOrder", "Untap",
}  # fmt: skip
#: How many of what has just resolved is shown on its way off the stack.
MOST_PASSED = 6
#: What putting cards away means for these, and what becomes of the others. [CR 701.22a, 701.25a]
PUT_AWAY = {
    "surveil": ("Surveil: Which cards go into your graveyard?", "Graveyard", "Keep on top"),
    "scry": ("Scry: Which cards go to the bottom?", "Bottom", "Keep on top"),
}
#: How many names are shown at once, when any card can be named.
MOST_NAMES = 60
#: Where passing leads to, as somebody would say it.
PLACES = {
    "Untap": "untap",
    "Upkeep": "upkeep",
    "Draw": "draw",
    "PrecombatMain": "main phase",
    "BeginCombat": "combat",
    "DeclareAttackers": "attacks",
    "DeclareBlockers": "blockers",
    "CombatDamage": "damage",
    "EndCombat": "end of combat",
    "PostcombatMain": "second main phase",
    "End": "end step",
    "Cleanup": "end of turn",
}
#: The questions about paying mana that the engine's `autotap` can answer.
PAYING = ("ManaAbilities", "SpendMana", "ManaColor", "HowToPay")
#: What can turn out in several ways that nobody knows before.
CHANCE = {"Shuffle", "Reveal", "Mill", "FlipCoin", "Coin", "RollDice", "Die", "PlanarDie"}
#: So many answers are given without asking before somebody is asked again, whatever the settings say.
AT_ONCE = 5000


@dataclass(frozen=True)
class Automations:
    """What is done without asking."""

    #: Pay mana costs, by the engine's `autotap`.
    autotap: bool = True
    #: Attack with everything that can.
    attack_all: bool = False
    #: Put triggered abilities on the stack in a random order.
    random_triggers: bool = True
    #: Not to pass where there usually is nothing to do.
    stop_always: bool = False
    #: Not to leave out of the list what only makes mana.
    show_mana: bool = False

    def but(self, changes: Json) -> Automations:
        """With those of these that are settings."""
        known = asdict(self).keys() & changes.keys()
        return replace(self, **{k: bool(changes[k]) for k in known})


TARGETS = ("Object", "Player")
#: What is asked about the spell or ability that is being put on the stack: the top one.
ANNOUNCING = ("Mode", "WhichCost", "OptionalCosts", "X")

#: What is asked about its targets.
AIMING = ("Targets", "DivideAmongTargets")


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
    # Whoever knows what it is sees its name and picture all the same.
    notes += ["face down"] if o.get("face") else []
    notes += ["prepared"] if o["prepared"] else []
    notes += [words(d).lower() for d in c.get("designations", [])]
    notes += [f"{o['sector'].lower()} sector"] if o.get("sector") else []
    notes += [f"named {n}" for n in o.get("names", [])]
    return notes + [f"rolled {result}" for _, result in o.get("dice", [])]


def card(o: Json, texts: Texts | None = None, images: Images | None = None) -> Json:
    """What the page needs to draw something."""
    c, all_of_it = o["face"] or o["chars"], whole(o)
    # What it is now, if that isn't what its owner knows it to be: a 2/2 creature without a color.
    hidden = bool(o["face"] and o["chars"]["types"])
    now = o["chars"] if hidden else c
    title = all_of_it["name"]
    # What has lost all abilities doesn't do what it says.
    says = texts.of(title) if texts and title and all_of_it["abilities"] else None
    told = told_of(o, texts)
    own = [(i, c["abilities"][i]) for i in told.own()]
    has = now["abilities"] if hidden else [a for _, a in own]
    line = " ".join(now["supertypes"] + now["types"])
    if now["subtypes"]:
        # A changeling has hundreds.
        many = len(now["subtypes"]) > 50
        line += " — " + ("every creature type" if many else " ".join(now["subtypes"]))
    image, stand_in = None, False
    if images and o["token"] and not o["face_down"]:
        image, stand_in = images.token(o)
    elif images and title:
        image = images.path(title)
        if image is None and title.endswith(" Token"):
            image, stand_in = images.token(o)  # A card that has become a copy of one.
    size = None if now["power"] is None else f"{now['power']}/{now['toughness']}"
    return {
        "id": o["id"],
        "like": likeness(o, image, stand_in),
        "owner": o["owner"],
        "name": title
        or ("Face-down card" if o["face_down"] else o.get("emblem", {}).get("name", "Ability")),
        "text": says or "",
        "image": image,
        # The picture is of another token, because this one was never printed.
        "stand_in": stand_in,
        # It does more than the keywords and activated abilities below, and there is no text.
        "unknown": says is None
        and any(keyword_of(a) is None and variant(a)[0] != "Activated" for _, a in own),
        "cost": costs(all_of_it),
        "type": line,
        "types": now["types"],
        "colors": now["colors"],
        "size": size,
        "keywords": [words(k) for a in has if (k := keyword_of(a))],
        # Those that its text doesn't have.
        "given": given(has, "" if hidden else says or "") if says or hidden else [],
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
        # Which of its faces is up. It is turned over when that changes.
        "face": -1 if o["face_down"] else o["side"],
        "token": o["token"],
        "sick": o["summoning_sick"],
        "attached": o["attached"],
        "targets": [t for group in (o["announced"] or {}).get("targets", []) for t in group],
        "source": (o["announced"] or {}).get("source"),
    }


def likeness(o: Json, *picture: Json) -> str:
    """The same for two objects if nothing that this player can see tells them apart. What made a
    token, and what it was then, only shows in its picture."""
    origin = ("id", "maker", "made")
    return digest([{k: v for k, v in o.items() if k not in origin}, *picture])


def digest(j: Json) -> str:
    return hashlib.blake2b(json.dumps(j, sort_keys=True).encode(), digest_size=8).hexdigest()


def bound(ties: Json) -> dict[int, list[Json]]:
    """What holds for single permanents and can't be seen on them: that one can't block this turn, or
    is sacrificed at the end of it, has used an ability, or what was chosen for it.

    All of this is public, and only says which of them are not the same."""
    out: dict[int, list[Json]] = {}
    for e in [*ties["lasting"], *ties["delayed"]]:
        kinds = ("does", "rules", "next", "becomes", "lasts", "ability", "this_turn", "controller")
        what = json.dumps([e.get(k) for k in kinds], sort_keys=True)
        scope = e.get("scope", e)
        groups = {"on": [{"Object": i} for i in e.get("on", [])]}
        groups |= {f'"Slot": "{k}"': v for k, v in scope["slots"].items()}
        groups |= {f'"Target": {i}': v for i, v in enumerate(scope.get("targets", []))}
        for role, things in groups.items():
            # The others only had to do with it on the way.
            if role == "on" or role in what:
                for i in {t["Object"] for t in things if "Object" in t}:
                    told = [role, what, scope.get("words"), scope.get("numbers"), scope.get("x")]
                    out.setdefault(i, []).append(told)
    for o in ties["objects"]:
        used = [[bool(a["at"]), a["n"], n] for a, n in o["used"]]
        chosen = [[k["words"], k.get("older"), k["numbers"]] for k in o["linked"].values()]
        more = [used, o["spent"], o["paired"], o["level"], o.get("stickers"), chosen]
        if any(more):
            out.setdefault(o["id"], []).append(more)
    return out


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
        automations: Automations | None = None,
        opposing: Imported | None = None,
        first: First = "me",
        stops: frozenset[Stop] = STOPS,
        names: tuple[str, str] = ("", ""),
        skill: _native.Skill | None = None,
    ) -> None:
        if (skill is None) == ("bot" in seats):
            raise ValueError("a bot needs a skill, and nobody else has one")
        self.skill = skill
        #: What the others play, if not the same, who begins, and what the decks are called.
        self.opposing, self.first, self.names = opposing or deck, first, names
        #: Only used against a bot.
        self.stops = stops
        self.position, self.ask_all = position, ask_all
        self.deck, self.seats, self.texts, self.images = deck, seats, texts, images
        usual = Automations(stop_always=stop_always, random_triggers=not ask_all)
        self.automations = automations or usual
        #: This is a copy in which the opponent only passes, to find out where passing leads.
        self._imagined = False
        self.restart(seed)

    @property
    def duel(self) -> bool:
        """Whether this is a game with two sides, against somebody who plays."""
        return any(s in RIVALS for s in self.seats)

    @property
    def two_sided(self) -> bool:
        """The same, or a copy of such a game in which the opponent only passes."""
        return self.duel or self._imagined

    def restart(self, seed: int | None = None, *, same_shuffle: bool = False) -> None:
        if not same_shuffle:
            self.seed = random.getrandbits(63) if seed is None else seed
        cards = [
            mtg_sim.DeckWithSideboard(
                deck.main,
                sideboard=deck.side,
                commanders=deck.commanders,
                notes={
                    card: [Player(1 - seat) if n == OPPONENT else n for n in noted]
                    for card, noted in deck.notes.items()
                },
            )
            for seat, deck in enumerate((self.deck, self.opposing))
        ]
        self._undo: list[
            tuple[
                _native.Game,
                dict[int, bool],
                bool,
                Trail,
                list[Json],
                list[str],
                Chronicle,
                _native.Bot | None,
            ]
        ] = []
        #: It remembers what has happened, and forgets what is undone.
        self._bot = (
            _native.Bot(
                self.skill,
                list(self.opposing.main.items()),
                list(self.deck.main.items()),
                self.seed,
            )
            if self.skill
            else None
        )
        #: What has happened, for the log of a game with two sides.
        self._chronicle = Chronicle()
        #: An object for each name that the log can mention.
        self._faces: dict[str, Json] = {}
        #: Something has just happened that is to be seen before the game goes on. See `go`.
        self._waiting = False
        #: The answer that it goes on with, if that is known already.
        self._ready: str | None = None
        #: The turn in which this player passes until something happens.
        self._ending: int | None = None
        #: The turn, and how much the opponent has done in it.
        self._acts = (0, 0)
        self._picks: list[int] = []
        #: The last decision as the engine gave it, and what it says.
        self._last: tuple[str | None, Json] = (None, None)
        self._random = random.Random(self.seed)
        #: Who has said before the engine asks whether they take another mulligan.
        self._declared: dict[int, bool] = {}
        #: Attackers were declared without asking, and nobody could do anything since.
        self._attacked = False
        #: Somebody has just made mana, and gets to use it.
        self._holding = False
        #: The last answer led to something that couldn't be done, so that it has been undone.
        self._failed = False
        #: What the first player saw on the stack since the last answer, each time that something
        #: else was on top of it: the observation, and the abilities behind it.
        self._passed: list[Json] = []
        #: What is lost if this player passes now, though it could still be used.
        self._doomed: list[str] = []
        #: What passing leads to, once that has been worked out.
        self._passing: str | None = None
        if self.position is not None:
            # Only games with commanders know what one is. Life stays that of other games.
            there = [p for s in self.position.sides for p in s.battlefield]
            leads = any(isinstance(p, mtg_sim.Permanent) and p.commander for p in there)
            fixed: Json = {"commander": "Commander", "starting_life": 20} if leads else {}
            self._game = mtg_sim.Game(
                self.position,
                seed=self.seed,
                ask_graveyard_order=False,
                auto_forced=not (self.ask_all or self.duel),
                record_log=True,
                **fixed,
            )._game
            self._begin()
            return
        # An idle player only needs something to draw from: as many cards as the others have.
        cards_each = self.deck.main.total() + len(self.deck.commanders)
        idle = mtg_sim.DeckWithSideboard({"Wastes": cards_each})
        decks = [idle if s == "idle" else c for c, s in zip(cards, self.seats, strict=True)]
        # With two sides, what nobody has a choice about is also done one by one, to be seen.
        options: Json = {"auto_forced": not self.duel}
        if self.deck.commanders:  # They start at 40 life.
            options |= {"commander": "Commander", "multiplayer_start": self._as_multiplayer()}
        self._game = mtg_sim.Game(
            decks,
            seed=self.seed,
            first=self._who_begins(),
            ask_graveyard_order=False,
            record_log=True,
            **options,
        )._game
        self._begin()

    def _who_begins(self) -> int:
        me = self._watcher()
        if self.first == "random":
            return random.Random(f"first {self.seed}").randrange(2)
        return me if self.first == "me" else 1 - me

    def _begin(self) -> None:
        seen = [json.loads(self._game.observe(p)) for p in range(len(self.seats))]
        if self.duel:
            self._chronicle = Chronicle.start(self._watcher(), seen[self._watcher()])
            self._meet(seen[self._watcher()])
        #: Which card is which after it has moved, up to where the log has been read.
        self._trail, self._followed = Trail.start(seen), self._game
        self._advance()

    def _follow(self) -> Trail:
        """Read what the log says since the last time, and empty it: no state to go back to keeps it."""
        if self._followed is not self._game:  # Somebody has put another game here.
            self._trail, self._followed = Trail(), self._game
        entries = json.loads(self._game.take_log())
        self._trail = self._trail.after(entries)
        if self.duel and entries:
            d, seen = self._decision(), json.loads(self._game.observe(self._watcher()))
            settled = d is None or d["reason"] == "Priority"
            self._meet(seen)
            self._chronicle = self._chronicle.after(entries, seen, settled)
        return self._trail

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
        if d["reason"] != "MulliganBottom" or me in self._declared or self.seats[me] != "human":
            return False
        _, select = variant(d["kind"])
        if select["min"] >= len(select["from"]):
            return False  # There can't be another one.
        # Serum Powder is used after cards are put back, and counts what is left.
        hand = json.loads(self._game.observe(me))["players"][me]["hand"]
        kinds = (variant(a)[0] for o in hand for a in o["chars"]["abilities"])
        return "CouldMulligan" not in kinds

    def _as_multiplayer(self) -> bool:
        """Whether the game starts as one with more players: somebody tries out a Commander deck alone,
        which is for such games. Two people play by the rules for two."""
        return bool(self.deck.commanders) and self.position is None and "idle" in self.seats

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
        self._follow()
        before = (self._game.copy(), dict(self._declared), self._holding, self._trail)
        bot = self._bot.copy() if self._bot else None
        self._undo.append((*before, self._passed, self._doomed, self._chronicle, bot))
        self._passed = []

    @contextlib.contextmanager
    def _answering(self) -> Iterator[None]:
        """What is done in here can be undone, and hasn't happened if anything goes wrong."""
        self._remember()
        before = self._game.undone()
        self._waiting, self._ready, self._ending = False, None, None
        try:
            yield
            self._advance()
            self._failed = self._game.undone() > before
        except BaseException:
            self._picks = []
            self.undo()
            raise

    def _submit(self, answer: str) -> None:
        self._passed += json.loads(self._game.submit_watching(answer, self._watcher()))
        if self.duel:
            self._follow()

    def _watcher(self) -> int:
        return self.seats.index("human")

    def _advance(self, rush: bool | None = None) -> None:
        """Go on to the next question that a person has to answer. In a game with two sides, and without
        `rush`, only until something has happened that they should see: then `go` goes on."""
        rush = not self.duel if rush is None else rush
        self._picks, self._passing, self._doomed = [], None, []
        self._waiting, ready, self._ready = False, self._ready, None
        for n in itertools.count():
            if (d := self._decision()) is None:
                return
            me = d["decider"]
            if n >= AT_ONCE and self.seats[me] == "human":
                return
            if d["reason"] not in ("Mulligan", "MulliganBottom", "CouldMulligan"):
                self._declared = {}
            answer: str | None
            if ready is not None:
                answer, ready = ready, None
            elif self.seats[me] == "random":
                answer = self._at_random(d)
            elif self.seats[me] == "bot":
                answer = self._by_bot(d)
            elif self.seats[me] == "idle":
                answer = self._game.suggest('"Idle"', 0)
            elif (forced := self._forced(d)) and d["reason"] != "Priority":
                answer = forced
            elif d["reason"] == "Mulligan" and me in self._declared:
                answer = self._first(d, 0 if self._declared.pop(me) else 1)
            else:
                answer = self._automatic(d)
            if answer is None:
                return
            if not rush and self._chronicle.beat:
                self._waiting, self._ready = True, answer
                return
            self._submit(answer)

    def _forced(self, d: Json) -> str | None:
        """The answer, if there is only one, which the engine only gives by itself without two sides."""
        if not self.two_sided or self._picks:
            return None
        step = self._step(d)
        return json.dumps(step["Done"]) if "Done" in step else None

    def go(self, *, rush: bool = False) -> None:
        """After something was shown: on to the next thing to be seen, or with `rush` to the next
        question. It isn't an answer, so undoing goes back to before it."""
        if self._waiting:
            self._chronicle = replace(self._chronicle, beat=None)
            self._advance(rush)

    def _by_bot(self, d: Json) -> str:
        """What the bot does. It could go on forever with something that is free, and then it passes."""
        assert self._bot
        if d["reason"] == "Priority":
            turn = json.loads(self._game.observe(d["decider"]))["turn"]
            acts = self._acts[1] if self._acts[0] == turn else 0
            options = variant(d["kind"])[1]["options"]
            if acts >= MOST_BOT_ACTS and "Pass" in options:
                return json.dumps({"Choose": options.index("Pass")})
            answer = self._bot.decide(self._game)
            self._acts = turn, acts + (options[json.loads(answer)["Choose"]] != "Pass")
            return answer
        return self._bot.decide(self._game)

    def _at_random(self, d: Json) -> str:
        """Any legal answer, but not all of them make a game that is fun to watch: hands are kept, mana
        is paid sensibly and not made for nothing, and a turn ends at some time."""
        if d["reason"] == "Mulligan":
            return json.dumps({"YesNo": False})
        if d["reason"] in PAYING and (answer := self._game.autotap()) is not None:
            return answer
        kind, value = variant(d["kind"])
        if d["reason"] == "Priority" and kind == "Choose" and "Pass" in value["options"]:
            view = json.loads(self._game.observe(d["decider"]))
            cards, options = self._cards(view), value["options"]
            turn, acts = self._acts if self._acts[0] == view["turn"] else (view["turn"], 0)
            some = [
                i
                for i, o in enumerate(options)
                if o == "Pass"
                or (acts < MOST_ACTS and not ((a := self._activated(o, cards)) and is_just_mana(a)))
            ]
            choice = self._random.choice(some)
            self._acts = turn, acts + (options[choice] != "Pass")
            return json.dumps({"Choose": choice})
        return self._game.suggest('"Random"', self._random.getrandbits(63))

    def end_turn(self, player: int) -> None:
        """Pass until this turn is over, or the opponent does something that can be responded to."""
        if not self._can_end(player):
            raise ValueError("this player can't end the turn now")
        d = self._decision()
        with self._answering():
            self._ending = json.loads(self._game.observe(player))["turn"]
            options = variant(d["kind"])[1]["options"]
            self._submit(json.dumps({"Choose": options.index("Pass")}))

    def _can_end(self, player: int) -> bool:
        d = self._decision()
        return (
            self.duel
            and not self._waiting
            and d is not None
            and d["decider"] == player
            and d["reason"] == "Priority"
            and "Pass" in variant(d["kind"])[1]["options"]
            and not json.loads(self._game.observe(player))["stack"]
        )

    def _is_ending(self, player: int) -> bool:
        if self._ending is None:
            return False
        view = json.loads(self._game.observe(player))
        if view["turn"] != self._ending:
            self._ending = None
        return self._ending is not None

    def set_stop(self, mine: bool, step: str, on: bool) -> None:
        """Whether to stop at this step of one's own turn, or of the opponent's, whatever there is to do."""
        if step not in PLACES:
            raise ValueError(f"no step {step}")
        self.stops = self.stops | {(mine, step)} if on else self.stops - {(mine, step)}
        self._passing = None

    def _automatic(self, d: Json) -> str | None:
        """The answer to give without asking, if the settings say so."""
        kind, value = variant(d["kind"])
        does, reason = self.automations, d["reason"]
        if reason == "Priority":
            self._attacked = False
        if kind == "Attack" and does.attack_all and not self._attacked:
            # If it is asked again, something was in the way, such as a cost that wasn't paid.
            self._attacked = True
            return self._everything(d, [])
        if kind == "Attack" and self._is_ending(d["decider"]):
            return json.dumps({"Attack": self._attacks(d, [])})
        if kind != "Choose":
            return None
        if does.autotap and reason in PAYING:
            return self._pay_as_written(d) if self.ask_all else self._game.autotap()
        options: list[Json] = value["options"]
        if does.random_triggers and reason == "TriggerOrder":
            return json.dumps({"Choose": self._random.randrange(len(options))})
        if reason == "Priority" and "Pass" in options:
            # If there is nothing left to do with it, the game goes on, and it is gone. For one player,
            # the engine has done that already.
            holding = self._holding and len(options) > 1 and self._has_mana(d["decider"])
            self._holding = False
            # Who ends the turn doesn't want to stop at every step of it.
            always = does.stop_always and not self._is_ending(d["decider"])
            if not (holding or always or self._stops(d, options)):
                return json.dumps({"Choose": options.index("Pass")})
        return None

    def _has_mana(self, player: int) -> bool:
        return bool(json.loads(self._game.observe(player))["players"][player]["mana"])

    def _pay_as_written(self, d: Json) -> str | None:
        """For the tests of cards: which mana to make and how to pay is theirs to say."""
        if d["reason"] == "ManaAbilities":
            advice = self._game.payment_advice()
            options = variant(d["kind"])[1]["options"]
            return advice and json.dumps({"Choose": options.index(json.loads(advice))})
        return json.dumps({"Choose": 0}) if d["reason"] == "SpendMana" else None

    def _stops(self, d: Json, options: list[Json]) -> bool:
        """Whether to ask what to do with priority: if there is something to do besides making mana,
        in a main phase, once creatures attack, or about what others do. The engine offers only what
        can be paid."""
        me = d["decider"]
        view = json.loads(self._game.observe(me))
        cards = self._cards(view)
        abilities = [self._activated(o, cards) for o in options]
        two_sided = self.two_sided
        ending = self._is_ending(me)
        here = (view["active"] == me, view["step"])
        if two_sided and not view["stack"] and not ending and here in self.stops:
            return True
        if view["stack"]:
            # Something can still be done with what will be gone, such as tapping it for mana.
            self._doomed = [name_of(cards[i]) for i in self._game.lost_by_passing()]
            if self._doomed and len(options) > 1:
                return True
            # "Activate only as an instant" is for mana while something is on the stack.
            if any(a is not None and variant(a)[1]["as_instant"] for a in abilities):
                return True
            if all(o["controller"] == me for o in view["stack"]):
                return False
        elif ending:
            return False
        elif view["active"] != me:
            attacked = view["step"] == "DeclareAttackers" and view["combat"]
            if not (two_sided and (attacked or view["step"] == "End")):
                return False
        elif view["step"] in ("DeclareAttackers", "DeclareBlockers"):
            if not view["combat"]:
                return False
        elif view["step"] not in ("PrecombatMain", "PostcombatMain"):
            return False
        able = any(
            o != "Pass" and (a is None or not is_just_mana(a))
            for o, a in zip(options, abilities, strict=True)
        )
        if able:
            self._ending = None
        return able

    @staticmethod
    def _activated(option: Json, cards: dict[int, Json]) -> Json:
        """The activated ability that this option is about, if it is about one."""
        kind, value = variant(option)
        if kind != "Activate" or value["obj"] not in cards:
            return None
        return cards[value["obj"]]["chars"]["abilities"][value["ability"]]

    def _where_passing_leads(self, me: int) -> str:
        """What the button for passing says. It is found out in a game that looks the same to this
        player, so it can't tell anything about hidden cards; and where that depends on what nobody
        knows yet, such as the next card, it says only what is certain."""
        view = json.loads(self._game.observe(me))
        if view["stack"]:
            top = view["stack"][-1]
            name = card(top)["name"]
            if (top["announced"] or {}).get("source") is not None:
                gone = departed(json.loads(self._game.abilities_behind(me)))
                source = source_of(top, self._cards(view), gone)
                name = f"{source}'s ability" if source else name
            mine = top["controller"] == me and "human" not in self._others(me)
            return f"Resolve {name}" if mine else f"Let {name} resolve"
        if self.duel and view["active"] != me:
            return "Pass"  # What the opponent does then is up to them.
        trial = copy.copy(self)
        # An opponent who does nothing: what they will do isn't known either.
        trial._imagined, trial._ending = self.duel, None
        trial.seats = tuple("idle" if s in RIVALS else s for s in self.seats)
        trial._random, trial._undo, trial._declared = random.Random(0), [], {}
        trial._game = self._game.imagine(me, 0)
        d = trial._decision()
        trial._game.submit(json.dumps({"Choose": variant(d["kind"])[1]["options"].index("Pass")}))
        trial._advance()
        there = json.loads(trial._game.observe(me))
        turns, attacks, seen = 0, False, set(self._cards(view))
        over = "End turn" if self.duel else "Pass to next turn"
        for entry in json.loads(trial._game.log()):
            kind, events = variant(entry)
            for event in events if kind == "Events" else []:
                name, value = variant(event)
                turns += name == "TurnBegins"
                attacks = attacks or (name == "Attack" and not turns and view["active"] == me)
                if name == "Move":
                    # A card that nobody has seen comes from a hidden zone.
                    unseen = value["obj"] not in seen and value["cause"] != "Draw"
                    seen.add(value["became"])
                else:
                    unseen = name in CHANCE or (name == "Draw" and value["player"] == me)
                if unseen:
                    return over if turns else "Pass"
        d = trial._decision()
        if d is None:
            return over if turns else "Pass"
        if d["decider"] != me:
            return "Pass"
        first = "Attack with everything, then pass" if attacks else "Pass"
        if d["reason"] == "HandSize":
            return f"{first} to discard"
        place = "combat" if variant(d["kind"])[0] == "Attack" else PLACES[there["step"]]
        if attacks and there["step"] == "DeclareAttackers" and there["turn"] == view["turn"]:
            return "Attack with everything"
        if there["turn"] == view["turn"]:
            return first if there["step"] == view["step"] else f"{first} to {place}"
        if self.duel:
            return "Attack with everything, then end turn" if attacks else "End turn"
        whose = "your" if there["active"] == me else "opponent's"
        return f"{first} to {whose} {place}"

    def _others(self, me: int) -> list[Seat]:
        return [s for p, s in enumerate(self.seats) if p != me]

    def _step(self, d: Json) -> Json:
        """What comes after the picks so far."""
        if (menu := _native.menu(json.dumps(d), self._picks)) is not None:
            return json.loads(menu)[1]
        if d is self._last[1]:
            return json.loads(self._game.next_picks(self._picks))
        return json.loads(_native.next_picks(json.dumps(d), self._picks))

    def _next(self, d: Json) -> list[Json]:
        step = self._step(d)
        options: list[Json] = step.get("Pick", [])
        if not options and self._forced(d):
            return [{"Choose": "Pass"}]  # At a stop where nothing else can be done.
        return options

    def pick(self, player: int, index: int) -> None:
        """Take one step towards an answer. Every kind of decision can be answered like this."""
        d = self._asked()
        if d is None or d["decider"] != player or self._waiting:
            raise ValueError("nothing is being asked of this player")
        if not 0 <= index < len(self._next(d)):
            raise ValueError("there is no such option")
        forced = self._forced(d)
        self._picks.append(index)
        step = {"Done": json.loads(forced)} if forced else self._step(d)
        if "Done" in step:
            with self._answering():
                # Which color it is, for example, can be asked in between.
                if d["reason"] == "Priority":
                    self._holding = self._makes_mana(d, step["Done"])
                real = self._decision()
                if d["reason"] != real["reason"]:  # Asked early.
                    self._declared[player] = again = index == 0
                    if again:  # Whatever is put back is shuffled in with the rest.
                        self._submit(self._first(real))
                else:
                    self._submit(json.dumps(step["Done"]))

    def _makes_mana(self, d: Json, answer: Json) -> bool:
        option = variant(d["kind"])[1]["options"][answer["Choose"]]
        cards = self._cards(json.loads(self._game.observe(d["decider"])))
        ability = self._activated(option, cards)
        return ability is not None and makes_mana(ability)

    def order_randomly(self, player: int) -> None:
        """Put all abilities that wait for this player to order them on the stack in any order."""
        d = self._decision()
        if d is None or d["decider"] != player or d["reason"] != "TriggerOrder":
            raise ValueError("this player isn't ordering abilities")
        with self._answering():
            while d is not None and (d["decider"], d["reason"]) == (player, "TriggerOrder"):
                options = variant(d["kind"])[1]["options"]
                self._submit(json.dumps({"Choose": self._random.randrange(len(options))}))
                d = self._decision()

    def attack_all(self, player: int) -> None:
        """Attack with everything that can and hasn't been asked about yet, players rather than
        what they control. The engine only offers what is legal together with the rest."""
        d = self._decision()
        if d is None or d["decider"] != player or variant(d["kind"])[0] != "Attack":
            raise ValueError("this player isn't choosing attackers")

        answer = self._everything(d, self._picks)
        with self._answering():
            self._submit(answer)

    @staticmethod
    def _everything(d: Json, picks: list[int]) -> str:
        return json.dumps(json.loads(_native.attacks(json.dumps(d), picks))["Done"])

    @staticmethod
    def _attacks(d: Json, wish: list[Json]) -> list[Json]:
        """What comes nearest to these attacks and no others: some may be impossible, or needed."""
        step = json.loads(_native.attacks(json.dumps(d), [], json.dumps(wish)))
        attacks: list[Json] = step["Done"]["Attack"]
        return attacks

    @staticmethod
    def _blocks(d: Json, wish: list[Json]) -> list[Json]:
        """The same for blocks: a creature and what it blocks."""
        asked, picks = json.dumps(d), list[int]()
        while "Done" not in (step := json.loads(_native.next_picks(asked, picks))):
            options = [variant(o) for o in step["Pick"]]
            wanted = [k == "Block" and [v["blocker"], v["attacker"]] in wish for k, v in options]
            skips = [k == "Skip" for k, _ in options]
            picks.append(
                wanted.index(True) if any(wanted) else skips.index(True) if any(skips) else 0
            )
        blocks: list[Json] = step["Done"]["Block"]
        return blocks

    def declare(self, player: int, pairs: list[Json]) -> None:
        """Attack or block with exactly these: pairs of a creature and what it attacks or blocks."""
        d = self._decision()
        what = None if d is None or self._waiting else variant(d["kind"])[0]
        if what not in ("Attack", "Block") or d["decider"] != player:
            raise ValueError("this player isn't choosing attackers or blockers")
        attacks = (self._attacks if what == "Attack" else self._blocks)(d, pairs)
        cards = self._cards(json.loads(self._game.observe(player)))
        for verb, these, others in (("can't", pairs, attacks), ("has to", attacks, pairs)):
            wrong = [p for p in these if p not in others]
            if wrong:
                name = card(cards[wrong[0][0]])["name"] if wrong[0][0] in cards else "That"
                raise ValueError(f"{name} {verb} {what.lower()} like this")
        self._picks = []
        with self._answering():
            self._submit(json.dumps({what: attacks}))

    def _picked(self, d: Json) -> list[Json]:
        """What has been picked so far for the answer to this question, except what is left out."""
        out: list[Json] = []
        if not self._picks:
            return out
        menu = _native.menu(json.dumps(d), self._picks)
        picked = json.loads(menu)[0] if menu else None
        if picked is None:
            picked = json.loads(_native.picked(json.dumps(d), self._picks))
        for kind, v in map(variant, picked):
            if kind in ("Take", "Attack"):
                e = v if kind == "Take" else {"Object": v[0]}
                out.append({"kind": "attack" if kind == "Attack" else "take", "what": e})
            elif kind == "Block":
                what = {"Object": v["blocker"]}
                out.append({"kind": "block", "what": what, "attacker": v["attacker"]})
            elif kind == "Choose" and d["reason"] == "Targets" and variant(v)[0] in TARGETS:
                out.append({"kind": "take", "what": v})
        return out

    def undo(self) -> None:
        """Back to the start of this answer, or else to the question before. What was done without
        asking since then is taken back with it."""
        if self._picks:
            self._picks = []
        elif self._undo:
            self._game, self._declared, self._holding, self._trail, *_ = last = self._undo.pop()
            self._passed, self._doomed, self._chronicle, self._bot = last[4:]
            self._waiting, self._ready, self._ending = False, None, None
            self._followed = self._game
            self._attacked = self._failed = False
            self._passing = None

    def configure(self, **changes: bool) -> None:
        """Change some of the `Automations`. The question that is being asked stays."""
        if odd := changes.keys() - asdict(self.automations).keys():
            raise ValueError(f"no setting {', '.join(odd)}")
        self.automations = self.automations.but(changes)
        self._passing = None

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
        mine = {n for d in (self.deck, self.opposing) for n in (*d.main, *d.commanders, *d.side)}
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

    def _stack(self, player: int, o: Json, behind: Json | None = None) -> list[Json]:
        """The spells and abilities on the stack, with what abilities say and what all of them target."""
        cards = self._cards(o)
        behind = behind or json.loads(self._game.abilities_behind(player))
        on_stack, gone = {int(k): a for k, a in behind["stack"].items()}, departed(behind)
        out = []
        for seen in o["stack"]:
            c = card(seen, self.texts, self.images)
            # What an ability says, next to the name of its source.
            source = cards.get(c["source"]) or gone.get(c["source"])
            if c["id"] in on_stack:
                c["ability"] = ability_of(source, on_stack[c["id"]], self.texts, cards)
            if c["source"] is not None and self.images and source:
                c["image"] = self.images.path(name_of(source))
            # Also if that isn't there anymore, or what it targets.
            c["from"] = source_of(seen, cards, gone) if c["source"] is not None else None
            c["at"] = [
                ("you" if t["Player"] == player else "opponent")
                if "Player" in t
                else name_of(there)
                if (there := cards.get(t["Object"]) or gone.get(t["Object"]))
                else "a card"
                for t in c["targets"]
            ]
            out.append(c)
        return out

    def _resolved(self, player: int, there: set[int]) -> list[Json]:
        """What was on top of the stack since the last answer and isn't on it any more."""
        if player != self._watcher():
            return []
        tops = {o["stack"][-1]["id"]: (o, behind) for o, behind in self._passed if o["stack"]}
        last = [seen for i, seen in tops.items() if i not in there][-MOST_PASSED:]
        return [self._stack(player, o, behind)[-1] for o, behind in last]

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

    def view(self, player: int, sought: str | None = None) -> Json:
        """Everything the page of this player gets. It is made only from their observation.

        Of all the names there are, only the first with `sought` in them, if that is given."""
        trail = self._follow()
        o = json.loads(self._game.observe(player))
        cards = self._cards(o)
        behind = json.loads(self._game.abilities_behind(player))
        on_stack = {int(k): a for k, a in behind["stack"].items()}
        gone = departed(behind)

        def draw(zone: list[Json]) -> list[Json]:
            return [card(c, self.texts, self.images) for c in zone]

        makers = {}
        for seen in o["command"]:
            if not seen["chars"]["name"] and not seen["face_down"]:
                makers[seen["id"]] = self._makers(seen)
                seen["emblem"] = self._emblem(seen, makers[seen["id"]])
        drawn = {z: draw(o[z]) for z in ("battlefield", "exile", "command", "phased_out")}
        drawn["stack"] = self._stack(player, o, behind)
        in_force = json.loads(self._game.ties())
        ties = bound(in_force)
        for c in drawn["battlefield"]:
            if c["id"] in ties:
                c["like"] = digest([c["like"], sorted(map(json.dumps, ties[c["id"]]))])
        for c, seen in zip(drawn["command"], o["command"], strict=True):
            if c["id"] in makers:
                c |= seen["emblem"]
                if self.images:
                    c["image"], c["stand_in"] = self.images.emblem(makers[c["id"]])
            elif self.images and ("Dungeon" in c["types"] or c["name"] == "The Ring"):
                c["image"] = self.images.helper(c["name"])
        d = o["decision"] and not self._waiting and self._asked()
        question = None
        if d:
            about = cards.get(d["about"]) or gone.get(d["about"])
            top = (
                o["stack"][-1]
                if o["stack"] and d["reason"] in (*ANNOUNCING, *AIMING, "HowToPay")
                else None
            )
            if d["about"] is not None and d["about"] not in cards:
                # What is about to enter can't be seen yet.
                top = {"id": d["about"], **about} if about else (o["stack"] or [None])[-1]
            ask = Asked(
                d,
                top,
                self.texts,
                on_stack,
                {int(k): a for k, a in behind["waiting"].items()},
                o["piles"],
                gone,
                [a["obj"] for a in o["combat"]],
                [c["id"] for c in o["players"][player]["hand"]],
                behind["targets"],
                in_force["lasting"],
                behind["announcing"],
            )
            if about is None and top is not None and d["reason"] in ANNOUNCING:
                about = cards.get((top["announced"] or {}).get("source") or top["id"])
            asks = name_of(about) if about else None
            if d["about"] is None and d["reason"] in RESOLVING and o["stack"]:
                asks = source_of(o["stack"][-1], cards, gone)
            text = QUESTIONS.get(d["reason"], words(d["reason"]))
            if d["reason"] == "ChooseWord":
                text = what_word(d["kind"])
            elif d["reason"] == "ChooseObjects":
                text = how_many(d["kind"])
            elif d["reason"] == "Vote" and d["kind"] == "YesNo":
                text = "Vote once more?"
            elif d["reason"] == "Vote" and behind["voter"] not in (None, player):
                text = "What does the opponent vote for? You choose it"
            if d["reason"] == "Mulligan" and (real := self._decision())["reason"] != "Mulligan":
                n = variant(real["kind"])[1]["min"]
                text = f"Take another mulligan? If you keep, you put {n} card{'s' * (n > 1)} back"
            elif (
                d["reason"] == "Mulligan"
                and self._as_multiplayer()
                and not o["players"][d["player"]]["mulligans"]
            ):
                text = "Take a mulligan? The first one is free"
            subject = None if d["reason"] in APART else self._subject(d, o, drawn["stack"], gone)
            away = None
            if subject and d["reason"] == "ChooseObjects" and variant(d["kind"])[0] == "Select":
                select = variant(d["kind"])[1]
                top = o["stack"][-1] if o["stack"] else {}
                doing = on_stack.get(subject["id"], (top.get("chars") or {}).get("abilities"))
                says = re.findall(r'"act": "(surveil|scry)"', json.dumps(doing).lower())
                if select["ordered"] and len(set(says)) == 1:
                    if select["min"] == 0:
                        text, *away = PUT_AWAY[says[0]]
                    else:
                        text = "In which order do these go on top? The first one is drawn last"
            picked = self._picked(d)
            if d["reason"] == "Mode":
                text, chosen = mode_question(ask, cards)
                if subject and chosen:
                    subject["chosen"] = chosen
            elif d["reason"] in AIMING and ask.announcing and ask.announcing["at"]:
                text, more = target_question(ask, cards, len(picked), player)
                if subject:
                    subject |= more
            every = self._next(d)
            some: Sequence[int] = range(len(every))
            found = len(every)
            named = variant(d["kind"])[0] == "Name" and found > MOST_NAMES
            if sought is not None and named:
                some, found = with_names(variant(d["kind"])[1]["names"], sought)
            options = [
                {**label(every[i], cards, player, ask), "mana": self._just_mana(d, every[i], cards)}
                for i in some
            ]
            for option, pick in zip(options, [every[i] for i in some], strict=True):
                if away and "Take" in pick:
                    option["text"] = option["text"].replace("Choose ", f"{away[0]}: ", 1)
                elif (
                    pick == {"Choose": "Done"}
                    and not self._picks
                    and variant(d["kind"])[0] in ("Select", "Gather")
                ):
                    option["text"] = away[1] if away else "Choose none"
            details = Details(o, cards, gone, player)
            for option, pick in zip(options, [every[i] for i in some], strict=True):
                option["detail"] = details.of(pick)
            blocked = Counter(p.get("attacker") for p in picked)
            for option in options:
                if n := blocked[option.get("attacker", -1)]:
                    there = f"{n} there" if d["reason"] == "BlockPiles" else f"blocked by {n}"
                    option["text"] += f" ({there})"
            priority = d["reason"] == "Priority"
            if priority and self._passing is None:
                self._passing = self._where_passing_leads(player)
            first = primary(d["reason"], options)
            question = {
                "text": f"{asks}: {text}" if asks else text,
                # The spell or ability that this is for, and what it says.
                "subject": subject,
                "doomed": self._doomed if priority else [],
                "priority": priority,
                "mulligan": d["reason"] == "Mulligan",
                "options": options,
                # The option that goes on, which space takes, and what it is called if it passes.
                "primary": None if first is None else some[first],
                "passing": self._passing if priority else None,
                "started": bool(self._picks),
                "attack": variant(d["kind"])[0] == "Attack",
                "order": d["reason"] == "TriggerOrder",
                "targets": d["reason"] == "Targets",
                "search": d["reason"] == "Search",
                "picked": picked,
            }
            if sought is not None and named:
                # Where each is among all, which is how it is picked, and how many there are.
                question |= {"places": list(some), "found": found, "sought": sought}
            if question["attack"]:
                # All attacks there could be, to be chosen in any order, and those that must be.
                pairs = variant(d["kind"])[1]["pairs"]
                question["pairs"] = [
                    {"pair": p, "text": label({"Attack": p}, cards, player)["text"]} for p in pairs
                ]
                question["must"] = self._attacks(d, [])
            if self.duel and d["reason"] == "Blockers":
                pairs = variant(d["kind"])[1]["pairs"]
                question["blocks"] = [
                    {"pair": [b, a["Object"] if isinstance(a, dict) else a], "text": ""}
                    for b, a in pairs
                ]
                for x in question["blocks"]:
                    blocker, attacker = x["pair"]
                    x["text"] = label(
                        {"Block": {"blocker": blocker, "attacker": attacker}}, cards, player
                    )["text"]
                question["must"] = self._blocks(d, [])
        result = self._game.outcome()
        winners = None if result is None else list(outcome_from_json(json.loads(result)).winners)
        return {
            "me": player,
            # As players count: it goes up once everybody has had a turn.
            "turn": o["round"],
            "extra_turn": o["extra_turn"],
            # As the rules count.
            "turns": o["turn"],
            "active": o["active"],
            "step": words(o["step"]),
            "players": [
                {
                    **{k: p[k] for k in ("life", "hand_size", "library_size", "counters")},
                    "mana": [LETTERS[m] for m in p["mana"]],
                    "hand": draw(p["hand"]),
                    "graveyard": draw(p["graveyard"]),
                    # Those that this player knows, the top one last, as in other piles.
                    "library": draw([c for _, c in sorted(p["library"], key=lambda x: -x[0])]),
                    # Whether the last of these is on top, and not somewhere below it.
                    "top_known": any(place == 0 for place, _ in p["library"]),
                    "sideboard": draw(p["sideboard"]),
                }
                for p in o["players"]
            ],
            **drawn,
            # What has resolved since the last answer.
            "passed": self._resolved(player, {c["id"] for c in drawn["stack"]}),
            # Where cards come from, and where those went that can't be seen any more.
            "trail": trail.of(cards.values(), player),
            "gone": trail.left(player),
            "markers": self._markers(o),
            "texts": self.texts.state if self.texts else "missing",
            "images": self.images.state if self.images else "off",
            "images_here": self.images.progress if self.images else (0, 0),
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
            "failed": self._failed,
            "can_undo": bool(self._undo or self._picks),
            "automations": asdict(self.automations),
            "duel": self._sides(o, player) if self.duel else None,
        }

    def _sides(self, o: Json, player: int) -> Json:
        """What only a game with two sides shows: see docs/TWO_PLAYER.md."""
        told = self._chronicle
        beat = told.beat
        named = {p["card"] for x in told.lines for p in x.parts if isinstance(p, dict)}
        return {
            "decks": self.names,
            "step": o["step"],
            "stops": sorted(self.stops),
            "waiting": self._waiting,
            "beat": beat and {"kind": beat.kind, "parts": beat.parts},
            "can_end": self._can_end(player),
            "log": [
                {"n": n, "kind": x.kind, "who": x.who, "parts": x.parts}
                for n, x in enumerate(told.lines)
            ],
            "cards": self._named(named),
        }

    def _meet(self, o: Json) -> None:
        """Remember what the cards look like that this player sees: the log can name them later."""
        fresh = {"id": 0, "counters": {}, "damage": 0, "tapped": False, "summoning_sick": False}
        for c in self._cards(o).values():
            name = (c["face"] or c["chars"])["name"]
            if name and name not in self._faces:
                self._faces[name] = {**c, **fresh, "announced": None}

    def _named(self, names: set[str]) -> dict[str, Json]:
        """What the page needs to show these."""
        return {
            n: card(self._faces[n], self.texts, self.images)
            for n in sorted(names)
            if n in self._faces
        }

    def _subject(self, d: Json, o: Json, stack: list[Json], gone: dict[int, Json]) -> Json | None:
        """The spell or ability that a question is for: what is being put on the stack or resolves,
        or what waits to be put there."""
        if stack:
            top = stack[-1]
            return {
                "id": top["id"],
                "name": top.get("from") or top["name"],
                "text": top.get("ability") or top["text"] or "\n".join(top["abilities"]),
            }
        about = self._cards(o).get(d["about"]) or gone.get(d["about"])
        if about is None or "id" not in about:
            return None
        c = card(about, self.texts)
        return {"id": c["id"], "name": c["name"], "text": c["text"] or "\n".join(c["abilities"])}

    def _just_mana(self, d: Json, pick: Json, cards: dict[int, Json]) -> bool:
        """Whether this is only good for paying, while nothing is being paid for."""
        kind, option = variant(pick)
        if d["reason"] != "Priority" or kind != "Choose":
            return False
        ability = self._activated(option, cards)
        return ability is not None and is_just_mana(ability)


def mode_question(ask: Asked, cards: dict[int, Json]) -> tuple[str, list[str]]:
    """What is asked when a mode is chosen, and the modes that have been chosen before it."""
    count, chosen = ask.modes_so_far(cards)
    if count is None and not chosen:
        return QUESTIONS["Mode"], []
    first = f"Choose {count}" if count else "Choose modes"
    return f"{first}. Which mode {'next' if chosen else 'first'}?", chosen


def target_question(ask: Asked, cards: dict[int, Json], picked: int, me: int) -> tuple[str, Json]:
    """Which target is asked for, and what the box about the spell or ability shows: only the mode
    that it is a target of, with the words that are about it, and the targets chosen before."""
    now = ask.announcing
    part, target = now["at"]
    aim = ask.aim(part, target, cards)
    chosen = [
        f"{it[:1].upper()}{it[1:]}: {', '.join(entity(e, cards, ask.gone, me) for e in these)}"
        for p, targets in enumerate(now["chosen"])
        for t, these in enumerate(targets)
        if these and (p, t) < (part, target)
        for it in [ask.aim(p, t, cards).what]
    ]
    more: Json = {"chosen": chosen} if chosen else {}
    if aim.at:
        more |= {"text": aim.text, "mark": aim.at}
    elif now["modes"] and aim.text:
        more |= {"text": aim.text}
    if ask.decision["reason"] == "DivideAmongTargets":
        return QUESTIONS["DivideAmongTargets"], more
    before = sum(map(len, now["wanted"][:part])) + target + 1
    every = sum(map(len, now["wanted"]))
    text = f"Choose {aim.what}" + (f" ({before} of {every})" if every > 1 else "")
    picked += len(now["first"])
    return text + (f". {picked} chosen so far" if picked else ""), more


def entity(e: Json, cards: dict[int, Json], gone: dict[int, Json], me: int) -> str:
    kind, v = variant(e)
    if kind == "Player":
        return "you" if v == me else "the opponent"
    return name_of(o) if (o := cards.get(v) or gone.get(v)) else "a card"


class Details:
    """What tells an option apart from others with the same name: whose it is, and where."""

    def __init__(self, o: Json, cards: dict[int, Json], gone: dict[int, Json], me: int) -> None:
        self.players, self.cards, self.gone, self.me = o["players"], cards, gone, me
        self.field = {c["id"] for c in o["battlefield"]}
        self.stack = {c["id"] for c in o["stack"]}
        self.exile = {c["id"] for c in o["exile"]}
        self.graveyards = {c["id"]: i for i, p in enumerate(o["players"]) for c in p["graveyard"]}

    def of(self, pick: Json) -> str | None:
        kind, e = variant(pick)
        if kind == "Choose":
            kind, e = variant(e)
            if kind not in TARGETS:
                return None
            e = {kind: e}
        elif kind != "Take":
            return None
        kind, v = variant(e)
        if kind == "Player":
            return f"{self.players[v]['life']} life"
        o = self.cards.get(v)
        if o is None:
            return None
        if v in self.graveyards:
            whose = "your" if self.graveyards[v] == self.me else "the opponent's"
            return f"in {whose} graveyard"
        if v in self.exile:
            return "in exile"
        yours = "yours" if o["controller"] == self.me else "the opponent's"
        if v in self.stack:
            ability = (o["announced"] or {}).get("source") is not None
            return f"{'ability' if ability else 'spell'} on the stack, {yours}"
        if v not in self.field:
            return None
        c = o["chars"]
        said = [yours]
        if c["power"] is not None:
            said.append(f"{c['power']}/{c['toughness']}")
        said += [f"{n} {k} counter{'s' * (n != 1)}" for k, n in sorted(o["counters"].items())]
        if o["damage"]:
            said.append(f"{o['damage']} damage")
        if o["tapped"]:
            said.append("tapped")
        if o["attached"]:
            said.append(f"on {entity(o['attached'], self.cards, self.gone, self.me)}")
        return ", ".join(said)


def with_names(names: list[str], sought: str) -> tuple[list[int], int]:
    """Where the first names like this are, those that begin with it before others, and how many
    there are."""
    sought = sought.strip().lower()
    found = [i for i, name in enumerate(names) if sought in name.lower()]
    if sought:
        found.sort(key=lambda i: not names[i].lower().startswith(sought))
    return found[:MOST_NAMES], len(found)


def primary(reason: str, options: list[Json]) -> int | None:
    """What somebody wants who doesn't want anything special: to say yes, pass, or finish choosing.
    A hand is kept rather than taking a mulligan."""
    texts = [o["text"] for o in options]
    wanted = ["No"] if reason == "Mulligan" else ["Yes", "Pass", "Done", "Pay"]
    return next((texts.index(w) for w in wanted if w in texts), None)


def name_of(o: Json) -> str:
    """What a player sees that it is called, also if it isn't there anymore."""
    if "id" in o:
        return str(card(o)["name"])
    return (o["face"] or o["chars"])["name"] or "Face-down card"


def source_of(top: Json, cards: dict[int, Json], gone: dict[int, Json]) -> str | None:
    """What a spell on the stack is called, or the source of an ability, if that is known."""
    source = (top["announced"] or {}).get("source")
    if source is None:
        return name_of(top)
    found = cards.get(source) or gone.get(source)
    return name_of(found) if found else None


def how_many(kind: Json) -> str:
    """Of what can be chosen, which the options show."""
    name, v = variant(kind)
    if name != "Select":
        return "Choose one"
    least, most = v["min"], v["max"]
    count = dict(enumerate(("none", "one", "two", "three", "four", "five")))
    if least == most:
        return f"Choose {count.get(most, most)}"
    if least == 0:
        every = most > 1 and most >= len(v["from"])
        return "Choose any number" if every else f"Choose up to {count.get(most, most)}"
    return f"Choose {count.get(least, least)} to {count.get(most, most)}"


def what_word(kind: Json) -> str:
    """What sort of word is chosen."""
    name, v = variant(kind)
    if name == "Name":
        of_a_card = v["names"] and _native.definition_with(v["names"][0])
        return "Choose a card name" if of_a_card else "Choose a word"
    options = v.get("options", [])
    sorts = {variant(o["Word"])[0] for o in options if isinstance(o, dict) and "Word" in o}
    return WORDS.get(sorts.pop(), "Choose a word") if len(sorts) == 1 else "Choose a word"


def ability_of(
    source: Json | None, ability: Json, texts: Texts | None, cards: dict[int, Json]
) -> str:
    """What the source of an ability says about it, or what the engine knows if it has changed."""
    told = told_of(source, texts) if source is not None else None
    i = None if told is None else told.find(ability)
    if told is not None and i is None:
        i = told.within(ability)
    if told is None or i is None:
        told, i = Told([ability]), 0
    return say(told, i, cards, texts)


@functools.lru_cache(maxsize=4096)
def gifts(name: str, known: int) -> list[list[Json]]:
    """The abilities that this card gives to something, with so many cards `known`."""
    return gained(printed(name) or [])


def say(told: Told, i: int, cards: dict[int, Json], texts: Texts | None) -> str:
    """This ability in words. What an effect gives is in the text of what gives it."""
    if not 0 <= i < len(told.abilities) or told.parents[i] is not None or told.lines[i]:
        return told.say(i)
    ability = told.abilities[i]
    if keyword_of(ability) or variant(ability)[0] not in ("Activated", "Triggered"):
        return told.say(i)
    for name in dict.fromkeys((o["face"] or o["chars"])["name"] for o in cards.values()):
        for those in gifts(name, _native.how_many()) if name else []:
            if ability not in those:
                continue
            quoted = re.findall(r'"([^"]+)"', (texts.of(name) if texts else None) or "")
            its = Told(those, "\n".join(quoted))
            line = its.lines[those.index(ability)]
            return line.split("\n")[0] if line else f"{told.say(i)} (from {name})"
    return told.say(i)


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
    if "emblem" in o:
        return emblem_told(c["abilities"], o["emblem"]["text"])
    text = texts.of(c["name"]) if texts and c["name"] else None
    return _told(json.dumps(c["abilities"]), c["name"] or "", text)


def is_kind(o: Json, i: int, *kinds: str) -> bool:
    abilities = (o["face"] or o["chars"])["abilities"]
    return i < len(abilities) and bool(
        {variant(abilities[i])[0], keyword_of(abilities[i])} & set(kinds)
    )


@dataclass
class Aim:
    """What one instance of the word "target" is about."""

    #: "target creature you control"
    what: str
    #: What the spell, ability, or mode says that it is in, if that is known, and where.
    text: str
    at: tuple[int, int] | None = None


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
    #: The sources of abilities that aren't there anymore, as they last were.
    gone: dict[int, Json] = field(default_factory=dict)
    #: All creatures that attack.
    attackers: list[int] = field(default_factory=list)
    #: The hand of the player who is asked.
    hand: list[int] = field(default_factory=list)
    #: What each target is now that can be changed.
    targets: list[Json] = field(default_factory=list)
    #: The continuous effects in force, some of which can be ended or have an offer.
    lasting: list[Json] = field(default_factory=list)
    #: What has been chosen so far for what is being put on the stack.
    announcing: Json = None

    def cost(self, i: int) -> str | None:
        """An ability of the spell that is being cast, such as its kicker."""
        return None if self.top is None else told_of(self.top, self.texts).say(i)

    def ways(self) -> list[str]:
        return [] if self.top is None else ways_to_pay(self.top["chars"]["abilities"])

    def _source(self, top: Json, cards: dict[int, Json]) -> tuple[Json, list[Json], str | None]:
        """What the spell or ability on top comes from, the abilities that it can be about, and
        what the card says."""
        ability = self.on_stack.get(top["id"])
        source = -1 if ability is None else top["announced"]["source"]
        o: Json = cards.get(source) or self.gone.get(source) or top
        c = o["face"] or o["chars"]
        text = self.texts.of(c["name"]) if self.texts and c["name"] else None
        return o, c["abilities"] if ability is None else [ability], text

    def _says(self, cards: dict[int, Json]) -> str:
        """What the card says about the spell or ability on top, all of it, if that is known."""
        if self.top is None:
            return ""
        o, these, _ = self._source(self.top, cards)
        told = told_of(o, self.texts)
        if self.top["id"] in self.on_stack:
            i = told.find(these[0])
            i = told.within(these[0]) if i is None else i
            return "" if i is None else told.lines[i] or ""
        others = {
            line
            for a, line in zip(told.abilities, told.lines, strict=True)
            if variant(a)[0] != "Spell"
        }
        text = plain(told.text or "")
        return "\n".join(p for p in paragraphs(text) if p not in others) if text else ""

    def modes_so_far(self, cards: dict[int, Json]) -> tuple[str | None, list[str]]:
        """How many modes the card says to choose, unless it is one, and those chosen already."""
        if self.top is None or self.announcing is None:
            return None, []
        _, these, text = self._source(self.top, cards)
        every = modes(these, text)
        chosen = [every[i] for i in self.announcing["modes"] if i < len(every)]
        return how_many_modes(these, text), chosen

    def _part(self, part: int, cards: dict[int, Json]) -> str:
        """What the card says that this part does: a chosen mode, or else all of it."""
        if self.top is None or self.announcing is None:
            return ""
        chosen = self.announcing["modes"]
        if not chosen:
            return "" if part else self._says(cards)
        if part >= len(chosen):
            return ""  # Another card has been spliced onto it.
        _, these, text = self._source(self.top, cards)
        every = modes(these, text) if text else []
        return every[chosen[part]] if chosen[part] < len(every) else ""

    def aim(self, part: int, target: int, cards: dict[int, Json]) -> Aim:
        """What is targeted by this instance of the word "target" of this part. In the words of the
        card only if it is certain which of them are about it."""
        wanted = self.announcing["wanted"][part] if self.announcing else []
        text = self._part(part, cards)
        said = targets_said(text)
        if len(said) == len(wanted):
            start, end = said[target]
            if is_about(text[start:end], wanted[target]):
                words_of_it = text[start:end]
                return Aim(words_of_it[:1].lower() + words_of_it[1:], text, (start, end))
        return Aim(wanted_text(wanted[target]), text)

    def mode(self, i: int, cards: dict[int, Json]) -> str | None:
        kind, v = variant(self.decision["kind"])
        if kind == "Name":
            return str(v["names"][i])
        top = self.top or cards.get(self.decision["about"])
        if top is None:
            return None
        _, these, text = self._source(top, cards)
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
    if kind == "Masked":
        return f"{c['name']} face down"
    how = next(iter(told.own_words("Bestow")), None)
    return f"{c['name']} — {how or words(kind)}"


def departed(behind: Json) -> dict[int, Json]:
    """What isn't there anymore but matters to abilities on the stack or can be chosen, as it last was."""
    known = {"face": None, "token": False, "face_down": None, "controller": None, "owner": None}
    return {int(k): {**known, "chars": c} for k, c in behind["gone"].items()}


def label(pick: Json, cards: dict[int, Json], me: int, ask: Asked | None = None) -> Json:
    """An option in words, and the objects it is about, so that they can be clicked."""

    def name(e: Json) -> str:
        if isinstance(e, dict):
            kind, value = variant(e)
            if kind == "Player":
                return "you" if value == me else "the opponent"
            e = value
        if o := (ask.gone.get(e) if ask else None) or cards.get(e):
            return name_of(o)
        return "a card"

    texts = ask.texts if ask else None

    def ability(e: int, i: int) -> str:
        if e not in cards:
            return "ability"
        o = cards[e]
        # What is face down has only the abilities that something gives it, whatever its owner sees.
        now = {**o, "face": None} if i < len(o["chars"]["abilities"]) else o
        return say(told_of(now, texts), i, cards, texts)

    def source(effect: Json) -> str:
        return name(effect["scope"]["source"])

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
            text = f"{name(v['blocker'])} blocks {name(v['attacker'])}"
            if ask and ask.decision["reason"] == "BlockPiles":
                # An attacker only stands for the pile. It isn't known which of them that will block.
                text = (
                    f"Put {name(v['blocker'])} into pile {ask.attackers.index(v['attacker']) + 1}"
                )
            # Two attackers can be the same but for how many block them already.
            return {**result(text, v["blocker"]), "attacker": v["attacker"]}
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
            kinds_of = ("MayPlayFrom", "MayPayToActivate") if kind == "Because" else ("CostChange",)
            known = by in cards and is_kind(cards[by], v["ability"], *kinds_of)
            text = f": {ability(by, v['ability'])}" if known else ""
            return result(f"Because of {name(by)}{text}", by)
        case "Counter":
            # By its place among the kinds that are on it.
            kinds = sorted(cards[v["on"]]["counters"]) if v["on"] in cards else []
            which = f"{kinds[v['kind']]} " if v["kind"] < len(kinds) else ""
            return result(f"{which}counter from {name(v['on'])}", v["on"])
        case "PayWith" if ask and v < len(ways := ask.ways()):
            return result(ways[v])
        case "Sector":
            return result(f"{v} sector")
        case "Ignore":
            return result(
                f"Pay to ignore {name(v['obj'])}: {ability(v['obj'], v['ability'])}", v["obj"]
            )
        case "TurnFaceUp":
            o = cards.get(v["obj"])
            if o and "Conspiracy" in whole(o)["types"]:
                return result(f"Turn {name(v['obj'])} face up", v["obj"])
            costs = (
                [a for a in told_of(o, texts).own_words("Morph", "Megamorph", "Disguise")]
                if o
                else []
            )
            how = costs[v["way"]] if v["way"] < len(costs) else "for its mana cost"
            return result(f"Turn {name(v['obj'])} face up — {how}", v["obj"])
        case "Trigger":
            text = (
                ability_of(
                    cards.get(v["source"]) or ask.gone.get(v["source"]),
                    ask.waiting[v["waiting"]],
                    texts,
                    cards,
                )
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
        case "AllModes":
            return result("All of them")
        case "Player":
            return result(name({"Player": v}), {"Player": v})
        case "Instead":
            return result(f"Use {name(v)} to help pay", v)
        case "Object" | "Splice" | "Undo" | "Keep":
            verb = "" if kind == "Object" else words(kind) + " "
            return result(verb + name(v), v)
        case "Mana" | "PayMana":
            return result(f"{{{LETTERS[v]}}}")
        case "Spend":
            return result(f"{{{LETTERS[v['kind']]}}} from {name(v['source'])}")
        case "Pile" if ask and v < len(ask.piles):
            pile = ", ".join(name(c) for c in ask.piles[v]) or "nothing"
            return result(f"Pile {v + 1}: {pile}")
        case "Hand" if ask:
            return result("Keep " + ", ".join(name(c) for c in ask.hand[v["from"] : v["to"]]))
        case "PayGeneric":
            return result(f"{{{v}}}")
        case "PayPart":
            return result("Pay the mana" if v == 0 else f"Pay the other cost, part {v}")
        case "ToZone":
            return result(f"To the {words(str(v)).lower()}")
        case "Reroll":
            return result(f"Reroll the {v['result']}")
        case "ExchangeRoll":
            to = f"{v['result']} for its base {'power' if v['power'] else 'toughness'}"
            return result(f"{name(v['obj'])} — exchange the {to} of {v['number']}", v["obj"])
        case "IgnoreRoll" | "IgnoreFace":
            return result(
                f"Ignore the {v['result'] if 'result' in v else words(v['face']).lower()}"
            )
        case "RollPlanarDie":
            return result("Roll the planar die" + (f" for {{{v['cost']}}}" if v["cost"] else ""))
        case "EndEffect" if ask and v < len(ask.lasting):
            e = ask.lasting[v]
            return result(f"Pay {cost_text(e['end'])} to end the effect of {source(e)}")
        case "EndEffect":
            return result(f"Pay to end an effect ({v + 1})")
        case "Offer" if ask and v["effect"] < len(ask.lasting):
            e = ask.lasting[v["effect"]]
            cost = cost_text(e["rules"][v["rule"]]["Special"]["cost"])
            return result(f"Pay {cost} for {source(e)}")
        case "Offer":
            return result(f"Pay for what an effect offers ({v['effect'] + 1})")
        case "ChangeTarget":
            at = variant(ask.decision["kind"])[1]["options"].index(pick["Choose"]) if ask else -1
            if ask and 0 <= at < len(ask.targets):
                now = ask.targets[at]
                return result(f"Change the target that is now {name(now)}", now)
            return result(f"Change target {v['target'] + v['nth'] + 1}")
        case "LifeTotal":
            whose = "your" if v["of"] == me else "the opponent's"
            gets = "you get" if v["player"] == me else "the opponent gets"
            return result(f"{gets} {whose} life total")
        case "AfterRoll":
            to = f"{v['result']} into {v['result'] + v['change']}"
            what = f"turn {to}" if v["change"] else f"reroll the {v['result']}"
            return result(f"{name(v['obj'])} — {what}", v["obj"])
        case "CastWith":
            return result(f"Alternative cost {v['cost'] + 1}")
        case "Hand":
            return result(f"Keep cards {v['from'] + 1} to {v['to']}")
        case "Mode" | "OptionalCost" | "AlternativeCost" | "PayWith" | "Pile" | "Sticker":
            return result(f"{words(kind)} {v + 1}")
    if v is None:
        return result(words(kind))
    return result(words(kind))
