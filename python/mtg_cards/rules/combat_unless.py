"""What happens unless somebody pays, sacrifices, or discards something."""

import re

from ..parse import MANA, Refused, Text, listing, more, rule
from .combat_counter import price

THEM = (
    r"they|that player|that opponent|(?:its|their|that [a-z]+'s) controller|"
    r"that permanent's controller or that player|target (?:player|opponent)"
)
PAYS = r"(?:pay|sacrifice|discard|exile|mill)s?"
CLAUSE = r"[^.\"]+?"


def what_it_costs(t: Text, p: str, who: str = "") -> list[str]:
    """ "Sacrifices a creature of their choice or pays 3 life"."""
    p = re.sub(r"\b(pay|sacrifice|discard|exile|mill)\b", r"\1s", p)
    ways = re.split(rf",? or (?={PAYS} )", p)
    if len(ways) > 1:
        return [f"OneOf([{', '.join(listing(what_it_costs(t, w)) for w in ways)}])"]
    if m := re.fullmatch(r"pays life equal to ([^,]+)", p):
        return [f"Life({t.value(m[1])})"]
    if m := re.fullmatch(rf"pays ({MANA}) or (\d+) life", p):
        return [f'OneOf([[Mana("{m[1]}")], [Life(N({m[2]}))]])']
    if who and re.fullmatch("discards? their hand", p):
        return [f"Discard(what: [], count: HandSize({who}))"]
    if p.startswith("pays "):
        return price(t, p)
    # "Your" in a cost is always about who pays it.
    p = re.sub(r" of their choice$", "", p)
    if re.search(r"\b(?:it|its|that|those|this|they|their|you|~|another|other)\b", p):
        raise Refused(f"cost {p!r}")
    verb, _, rest = p.partition(" ")
    cost, zone = Text(t.cards).cost(f"{verb.removesuffix('s').title()} {rest}")
    if zone != "Battlefield" or re.search(r"\b(?:X|This|You|Other)\b", str(cost)):
        raise Refused(f"cost {p!r}")
    return cost


def is_single(t: Text, does: str) -> None:
    if "asked" in t.notes:
        raise Refused("those who paid before")
    t.notes["asked"] = "yes"
    if re.search(r"\b(?:and|then|instead|unless|if|when|whenever)\b", does):
        raise Refused(f"all of it? {does!r}")


@rule(rf"({CLAUSE}) unless ({THEM}) ({PAYS} [^.\"]+)")
def unless_they(t: Text, m: re.Match[str]) -> list[str]:
    """Whoever has to pay decides first, and pays only if they can. [CR 118.12a]"""
    is_single(t, m[1])
    t.subject = None
    does = t.clause(m[1])
    everybody = t.subject in ("Players", "Opponents") and re.match(
        r"(?:LoseLife|Sacrifice|Discard)\(who: (?:Players|Opponents), ", does[0]
    )
    if everybody and m[2] in ("they", "that player") and len(does) == 1:
        return each_unless(t, does[0], what_it_costs(t, m[3]))
    if m[2] == "they":
        who = t.subject or ""
        if who in ("", "You", "Players", "Opponents"):
            raise Refused("who pays")
    elif m[2].endswith(" or that player"):
        # The controller of a player is that player.
        if len(t.targets) != 1 or "AnyTarget" not in t.targets[0] or "max" in t.targets[0]:
            raise Refused("who pays")
        who = "Controller(Target(0))"
    else:
        who = t.player(m[2])
    if who in ("Players", "Opponents"):
        raise Refused("who pays")
    cost = what_it_costs(t, m[3], who)
    return [f"MayPay(who: {who}, cost: {listing(cost)}, or_else: {listing(does)})"]


def each_unless(t: Text, does: str, cost: list[str]) -> list[str]:
    """They decide in turn, and then it happens to all of those who didn't. [CR 101.4]"""
    verb, who, rest = re.fullmatch(r"(\w+)\(who: (Players|Opponents), (.+)", does, re.S).groups()  # type: ignore[union-attr]
    if re.search(r"\b(?:Players|Opponents|slot|Slot)\b", rest + str(cost)):
        raise Refused("another number for each")
    note = 'Note(what: Each([Slot("those"), Slot("p")]), slot: "those")'
    return [
        f'ForEach(what: {who}, slot: "p", do: [MayPay(who: Slot("p"), cost: {listing(cost)}, '
        f"or_else: [{note}])])",
        f'{verb}(who: Slot("those"), {rest}',
    ]


@rule(rf"({CLAUSE}) unless (?:any|a) (player|opponent) (pays [^.\"]+)")
def unless_any(t: Text, m: re.Match[str]) -> list[str]:
    """In turn, as long as nobody has."""
    is_single(t, m[1])
    does, cost = t.clause(m[1]), what_it_costs(t, m[3])
    who = "Players" if m[2] == "player" else "Opponents"
    nobody = 'Compare(Count(Slot("paid")), Eq, N(0))'
    return [
        f'ForEach(what: {who}, slot: "p", do: [If(cond: {nobody}, then: [MayPay(who: Slot("p"), '
        f'cost: {listing(cost)}, then: [Note(what: Slot("p"), slot: "paid")])])])',
        f"If(cond: {nobody}, then: {listing(does)})",
    ]


@rule(
    rf"({CLAUSE}) unless you (return|exile|tap|sacrifice) (?:another ([^.\",]+)|(an? [^.\",]+) other than ~)"
)
def unless_you(t: Text, m: re.Match[str]) -> list[str]:
    """What is paid has to be another object than the one that asks for it."""
    is_single(t, m[1])
    does = t.clause(m[1])
    cost, zone = Text(t.cards).cost(f"{m[2].title()} {m[4] or f'a {m[3]}'}")
    if zone != "Battlefield" or len(cost) != 1 or cost[0].count("what: [") != 1:
        raise Refused(m[0])
    other = cost[0].replace("what: [", "what: [Other, ", 1)
    return [f"MayPay(cost: [{other}], or_else: {listing(does)})"]


@more("player", r"that source's controller")
def whose_source(t: Text, m: re.Match[str]) -> str:
    """What dealt the damage is what the event is about."""
    if not t.when.startswith("Damage("):
        raise Refused(m[0])
    return "Controller(Triggering)"
