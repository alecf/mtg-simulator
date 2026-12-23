"""Python types for what the engine tells you and what you tell it.

Players are numbered from 0. Objects (cards, spells, permanents) are identified by
an integer that changes whenever a card moves to another zone.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

Json = Any

# ---- Choices offered in a list ----


@dataclass(frozen=True, slots=True)
class Pass:
    """Pass priority."""


@dataclass(frozen=True, slots=True)
class PlayLand:
    card: int


@dataclass(frozen=True, slots=True)
class Cast:
    card: int


@dataclass(frozen=True, slots=True)
class Activate:
    """Activate an ability of `source`; `ability` is its position on it."""

    source: int
    ability: int


@dataclass(frozen=True, slots=True)
class Pay:
    """Stop activating mana abilities and pay the cost."""


@dataclass(frozen=True, slots=True)
class Spend:
    """Spend one mana of this type, made by `source`."""

    mana: str
    source: int


@dataclass(frozen=True, slots=True)
class ChoosePlayer:
    player: int


Choice = Pass | PlayLand | Cast | Activate | Pay | Spend | ChoosePlayer


def _choice(j: Json) -> Choice:
    match j:
        case "Pass":
            return Pass()
        case "Pay":
            return Pay()
        case {"PlayLand": o}:
            return PlayLand(o)
        case {"Cast": o}:
            return Cast(o)
        case {"Activate": {"obj": o, "ability": a}}:
            return Activate(o, a)
        case {"Spend": {"kind": k, "source": s}}:
            return Spend(k, s)
        case {"Player": p}:
            return ChoosePlayer(p)
    raise ValueError(f"unknown choice {j!r}")


# ---- Decisions ----


@dataclass(frozen=True, slots=True)
class ChooseOne:
    """Pick one of `options`. Answer with `Choose(index)`.

    `reverses` is the index of an option, if any, that is allowed but makes the
    action under way illegal, so that it is undone.
    """

    options: tuple[Choice, ...]
    reverses: int | None


@dataclass(frozen=True, slots=True)
class AskYesNo:
    """Answer with `YesNo(bool)`."""


@dataclass(frozen=True, slots=True)
class SelectObjects:
    """Pick from `min` to `max` of these. Answer with `Select(ids)`."""

    candidates: tuple[int, ...]
    min: int
    max: int
    ordered: bool


@dataclass(frozen=True, slots=True)
class DeclareAttackers:
    """Answer with `Attack({attacker: defending player})`, leaving out the rest."""

    attackers: tuple[int, ...]
    defenders: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class DeclareBlockers:
    """Possible blockers, each with what it may block. Answer with `Block({blocker: attacker})`."""

    blockers: dict[int, tuple[int, ...]]


@dataclass(frozen=True, slots=True)
class DivideAmount:
    """Split `total` among these. Answer with `Divide(amounts)`, in the same order."""

    total: int
    among: tuple[int, ...]


Kind = ChooseOne | AskYesNo | SelectObjects | DeclareAttackers | DeclareBlockers | DivideAmount

Reason = Literal[
    "StartingPlayer",
    "Mulligan",
    "MulliganBottom",
    "Priority",
    "ManaAbilities",
    "SpendMana",
    "Attackers",
    "Blockers",
    "CombatDamage",
    "HandSize",
    "GraveyardOrder",
]


@dataclass(frozen=True, slots=True)
class Decision:
    """A question for a player."""

    #: Whose choice it is under the rules.
    player: int
    #: Who actually makes it; differs if the player is being controlled.
    decider: int
    reason: Reason
    kind: Kind


def _kind(j: Json) -> Kind:
    match j:
        case "YesNo":
            return AskYesNo()
        case {"Choose": {"options": options, "reverses": reverses}}:
            return ChooseOne(tuple(map(_choice, options)), reverses)
        case {"Select": k}:
            return SelectObjects(tuple(k["from"]), k["min"], k["max"], k["ordered"])
        case {"Attack": k}:
            return DeclareAttackers(tuple(k["attackers"]), tuple(k["defenders"]))
        case {"Block": k}:
            return DeclareBlockers({b: tuple(can) for b, can in k["blockers"]})
        case {"Divide": k}:
            return DivideAmount(k["total"], tuple(k["among"]))
    raise ValueError(f"unknown decision {j!r}")


def decision_from_json(j: Json) -> Decision:
    return Decision(j["player"], j["decider"], j["reason"], _kind(j["kind"]))


# ---- Answers ----


@dataclass(frozen=True, slots=True)
class Choose:
    index: int


@dataclass(frozen=True, slots=True)
class YesNo:
    yes: bool


@dataclass(frozen=True, slots=True)
class Select:
    objects: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Attack:
    attackers: dict[int, int]


@dataclass(frozen=True, slots=True)
class Block:
    blocks: dict[int, int]


@dataclass(frozen=True, slots=True)
class Divide:
    amounts: tuple[int, ...]


Answer = Choose | YesNo | Select | Attack | Block | Divide


def answer_to_json(a: Answer) -> str:
    match a:
        case Choose(x) | YesNo(x):
            value: Json = x
        case Select(v) | Divide(v):
            value = list(v)
        case Attack(d) | Block(d):
            value = list(d.items())
    return json.dumps({type(a).__name__: value})


def answer_from_json(j: Json) -> Answer:
    match j:
        case {"Choose": i}:
            return Choose(i)
        case {"YesNo": b}:
            return YesNo(b)
        case {"Select": v}:
            return Select(tuple(v))
        case {"Attack": v}:
            return Attack(dict(v))
        case {"Block": v}:
            return Block(dict(v))
        case {"Divide": v}:
            return Divide(tuple(v))
    raise ValueError(f"unknown answer {j!r}")


# ---- Observations ----


@dataclass(frozen=True, slots=True)
class Card:
    """An object the viewer can see, with its current characteristics."""

    id: int
    name: str
    owner: int
    controller: int | None
    mana_cost: str | None
    colors: frozenset[str]
    supertypes: frozenset[str]
    types: frozenset[str]
    subtypes: tuple[str, ...]
    power: int | None
    toughness: int | None
    tapped: bool
    damage: int
    summoning_sick: bool


@dataclass(frozen=True, slots=True)
class PlayerView:
    life: int
    hand_size: int
    library_size: int
    #: Cards in hand that the viewer knows: all of them, for their own hand.
    hand: tuple[Card, ...]
    #: Known cards in the library by distance from the top.
    library: dict[int, Card]
    #: Oldest first.
    graveyard: tuple[Card, ...]
    mana: tuple[str, ...]
    lands_played: int
    mulligans: int
    lost: str | None


@dataclass(frozen=True, slots=True)
class Attacker:
    id: int
    defender: int
    #: `None` until blockers are declared.
    blocked: bool | None
    blockers: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Observation:
    """Everything one player is allowed to know."""

    viewer: int
    turn: int
    active: int
    step: str
    players: tuple[PlayerView, ...]
    battlefield: tuple[Card, ...]
    #: Bottom first; the last resolves next.
    stack: tuple[Card, ...]
    exile: tuple[Card, ...]
    combat: tuple[Attacker, ...]
    #: The pending decision, if it is the viewer's.
    decision: Decision | None


def _card(j: Json) -> Card:
    c = j["chars"]
    return Card(
        id=j["id"],
        name=c["name"],
        owner=j["owner"],
        controller=j["controller"],
        mana_cost=c["mana_cost"],
        colors=frozenset(c["colors"]),
        supertypes=frozenset(c["supertypes"]),
        types=frozenset(c["types"]),
        subtypes=tuple(c["subtypes"]),
        power=c["power"],
        toughness=c["toughness"],
        tapped=j["tapped"],
        damage=j["damage"],
        summoning_sick=j["summoning_sick"],
    )


def _cards(j: Json) -> tuple[Card, ...]:
    return tuple(map(_card, j))


def _player(j: Json) -> PlayerView:
    return PlayerView(
        life=j["life"],
        hand_size=j["hand_size"],
        library_size=j["library_size"],
        hand=_cards(j["hand"]),
        library={depth: _card(c) for depth, c in j["library"]},
        graveyard=_cards(j["graveyard"]),
        mana=tuple(j["mana"]),
        lands_played=j["lands_played"],
        mulligans=j["mulligans"],
        lost=j["lost"],
    )


def observation_from_json(j: Json) -> Observation:
    return Observation(
        viewer=j["viewer"],
        turn=j["turn"],
        active=j["active"],
        step=j["step"],
        players=tuple(map(_player, j["players"])),
        battlefield=_cards(j["battlefield"]),
        stack=_cards(j["stack"]),
        exile=_cards(j["exile"]),
        combat=tuple(
            Attacker(a["obj"], a["defender"], a["blocked"], tuple(a["blockers"]))
            for a in j["combat"]
        ),
        decision=j["decision"] and decision_from_json(j["decision"]),
    )


# ---- Results ----


@dataclass(frozen=True, slots=True)
class Outcome:
    """How a game ended."""

    index: int
    seed: int
    #: Who took the first turn.
    first: int
    #: `None` for a draw or an aborted game.
    winner: int | None
    #: The simulation was cut short, for this reason. Not a draw.
    aborted: str | None
    #: Why each player lost, if they did.
    lost: tuple[str | None, ...]
    life: tuple[int, ...]
    mulligans: tuple[int, ...]
    turns: int
    decisions: int

    @property
    def draw(self) -> bool:
        return self.winner is None and self.aborted is None


def outcome_from_json(j: Json) -> Outcome:
    result = j["result"]
    won = isinstance(result, dict)
    return Outcome(
        index=j["index"],
        seed=j["seed"],
        first=j["first"],
        winner=result.get("Win") if won else None,
        aborted=result.get("Aborted") if won else None,
        lost=tuple(j["lost"]),
        life=tuple(j["life"]),
        mulligans=tuple(j["mulligans"]),
        turns=j["turns"],
        decisions=j["decisions"],
    )
