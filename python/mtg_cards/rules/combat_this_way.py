"""What was dealt damage or destroyed "this way", and damage that somebody may take instead."""

import re

from ..parse import AFTER, NAMED_LATER, Refused, Text, listing, more, number, rule
from .combat import either_player
from .effects_permanents import gone_of

# ---- Dealt damage this way ----

HURT = 'Slot("hurt")'
#: Damage that something does, not that something waits for.
DAMAGE = r"(?:^|(?<=[\[ ]))(?<!would: )(?<!when: )Damage\((?:source: .+?, )?to: (?!\[)"


def is_hurt(t: Text, clause: str, found: list[str]) -> None:
    for f in found:
        if m := re.search(DAMAGE + r"([^,()]+(?:\(\d+\))?)", f):
            t.notes["hurt"] = m[1]


AFTER.append(is_hurt)


def closes(text: str, start: int) -> int:
    """Where the parenthesis that is open there is closed."""
    depth = 1
    for i in range(start, len(text)):
        depth += {"(": 1, ")": -1}.get(text[i], 0)
        if not depth:
            return i
    raise Refused(text)


def with_hurt(found: list[str], more_: list[str]) -> list[str]:
    """Remembers what was dealt damage, if anything after it asks."""
    later = str(more_)
    if HURT not in later:
        return found
    at = [(i, m) for i, f in enumerate(found) for m in re.finditer(DAMAGE, f)]
    if not at:
        return found
    if (
        len(at) > 1
        or 'dealt: "hurt"' in later
        or "dealt: " in found[at[0][0]]
        or "ForEach(" in found[at[0][0]]
    ):
        raise Refused("which damage")
    i, m = at[0]
    end = closes(found[i], found[i].index("(", m.start()) + 1)
    return [*found[:i], f'{found[i][:end]}, dealt: "hurt"{found[i][end:]}', *found[i + 1 :]]


NAMED_LATER.append(with_hurt)


def now_it_is(t: Text, those: str, what: str) -> None:
    """What "it" is in "if a creature is dealt damage this way, it gets +5/+0"."""
    objects = [i for i, player in enumerate(t.players) if not player]
    t.unclear, t.gone, t.that_other = False, False, None
    if not objects:
        t.it = those
    elif what in [f"Target({i})" for i in objects]:
        t.it = None  # The target, which it was done to.
    else:
        t.unclear = True


def those_hurt(t: Text, noun: str) -> str:
    if "hurt" not in t.notes:
        raise Refused("dealt damage which way")
    kind = {"player": ["Player"], "opponent": ["Opponent"]}.get(noun.removesuffix("s"))
    kind = kind or Text(t.cards).filters(noun)
    return f"Those({HURT}, {listing(kind)})" if kind else HURT


@more("condition", r"an? (.+?) (?:is|was) dealt damage this way")
def was_hurt(t: Text, m: re.Match[str]) -> str:
    if m[1] == "permanent":
        raise Refused(m[0])  # Not a player, which `HURT` can be.
    those = those_hurt(t, m[1])
    if m[1] in ("player", "opponent"):
        t.notes["hurt player"] = those
    else:
        now_it_is(t, those, t.notes["hurt"])
    return f"Compare(Count({those}), Ge, N(1))"


@more("player", r"that player|they")
def that_hurt_one(t: Text, m: re.Match[str]) -> str:
    if "hurt player" not in t.notes:
        raise Refused(m[0])
    return t.notes["hurt player"]


@more("filters", r"hurt-this-way (.+)")
def once_hurt(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), f"Among({HURT})"]


@rule(r"(?:when|whenever) an? ([^.,\"]+) dealt damage this way dies this turn, (.+)")
def when_hurt_dies(t: Text, m: re.Match[str]) -> list[str]:
    those_hurt(t, m[1])
    if re.search(r"\. ", m[2]):
        raise Refused(m[0])  # Is the rest for each of them?
    ability = Text(t.cards).trigger(f"Whenever a hurt-this-way {m[1]} dies, {m[2].rstrip('.')}.")
    if "per_turn" in ability or "do_once" in ability:
        raise Refused(m[0])
    return [f"Delayed(this_turn: true, ability: {ability.removeprefix('Triggered')})"]


@more("filters", r"(.+?) dealt damage this way")
def of_those_hurt(t: Text, m: re.Match[str]) -> list[str]:
    those_hurt(t, m[1])
    return [*t.filters(m[1]), f"Among({HURT})"]


@more("player", r"(players?|opponents?) dealt damage this way")
def players_hurt(t: Text, m: re.Match[str]) -> str:
    return those_hurt(t, m[1])


@rule(
    r"(?:an?|each) ((?:.+ )?(creature|permanent)) dealt damage this way ((?:can't|attacks|gets|gains) .+)"
)
def each_hurt(t: Text, m: re.Match[str]) -> list[str]:
    does = re.sub(r"^(attack|get|gain)s\b", r"\1", m[3])
    return t.clause(f"{m[1]}s dealt damage this way {does}")


# ---- Destroyed this way ----


@more(
    "condition",
    r"(?:an? (.+?)|that (?:creature|permanent|artifact|land|planeswalker)) (?:is|was) destroyed this way",
)
def was_destroyed(t: Text, m: re.Match[str]) -> str:
    """That it is still there says that it wasn't. [CR 701.8b]"""
    if not t.done:
        raise Refused(m[0])
    many = t.each(f"{m[1] or 'permanent'} destroyed this way")
    now_it_is(t, 'Slot("done")', t.done[2])
    return f"Compare({many}, Ge, N(1))"


# ---- Whoever a planeswalker belongs to ----


@more("filters", r"(.+?) that player or that planeswalker's controller controls")
def with_either(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), f"ControlledBy({either_player(t, m)})"]


# ---- Once for each counter ----


@rule(
    r"put an? (?P<kind>\w+) counter on it\. Then for each (?P=kind) counter on it, "
    r"(?P<does>each opponent loses \d+ life unless that player .+)"
)
def for_each_counter(t: Text, m: re.Match[str]) -> list[str]:
    """Rottenmouth Viper: everybody decides anew each time."""
    if t.it != "This":
        raise Refused("whose counters")
    does = t.effects(m["does"].rstrip(".") + ".")
    if t.targets:
        raise Refused(m[0])
    more = 'Compare(Stored("left"), Ge, N(1))'
    less = 'Remember(slot: "left", value: Sum([Stored("left"), N(-1)]))'
    return [
        f'PutCounters(kind: "{m["kind"]}", on: This)',
        f'Remember(slot: "left", value: Counters("{m["kind"]}", This))',
        f"If(cond: {more}, then: [Process(does: {listing([*does, less])}, again: {more})])",
    ]


# ---- Damage that somebody may take instead ----


def taken(t: Text, m: re.Match[str], whom: str) -> str:
    if t.thing(m["what"]) != "This":
        raise Refused("what deals it")
    return f"Damage(to: {whom}, amount: {number(m['n'])})"


@rule(
    r"any (?P<who>player|opponent) may have (?P<what>~|it) deal (?P<n>\d+) damage to them\. "
    r"If (?P<any>no one|a player) does, (?P<then>.+)"
)
def anybody(t: Text, m: re.Match[str]) -> list[str]:
    """Each decides in turn, and then all who took it are dealt damage at once. [CR 101.4]"""
    if "asked" in t.notes:
        raise Refused("those who took it before")
    t.notes["asked"] = "yes"
    who = "Players" if m["who"] == "player" else "Opponents"
    hit = taken(t, m, 'Slot("took")')
    offer = (
        f'ForEach(what: {who}, slot: "p", do: [May(who: Slot("p"), then: ['
        'Note(what: Each([Slot("took"), Slot("p")]), slot: "took")])])'
    )
    then = t.effects(m["then"].rstrip(".") + ".")
    many = "Eq, N(0)" if m["any"] == "no one" else "Ge, N(1)"
    return [offer, hit, f'If(cond: Compare(Count(Slot("took")), {many}), then: {listing(then)})']


@rule(
    r"(?P<who>target opponent|target player) may have (?P<what>~|it) deal (?P<n>\d+) damage to them\. "
    r"If (?:that player|they) (?:doesn't|don't), (?P<then>.+)"
)
def one_may(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m["who"])
    hit = taken(t, m, who)
    or_else = t.effects(m["then"].rstrip(".") + ".")
    return [f"May(who: {who}, then: [{hit}], or_else: {listing(or_else)})"]


@rule(
    r"(?P<does>[^.\"]*\btarget [^.\"]+?) unless (?:that \w+'s|its) controller has (?P<what>~|it) "
    r"deal (?P<n>\d+) damage to them"
)
def unless_taken(t: Text, m: re.Match[str]) -> list[str]:
    before = len(t.targets)
    does = t.clause(m["does"])
    if len(t.targets) != before + 1 or t.players[-1] or "max" in t.targets[-1]:
        raise Refused(m[0])
    who = f"Controller(Target({before}))"
    if m["what"] != "~":
        raise Refused("what deals it")
    hit = f"Damage(to: {who}, amount: {number(m['n'])})"
    return [f"May(who: {who}, then: [{hit}], or_else: {listing(does)})"]


# ---- Whoever attacks the enchanted player ----


@rule(r"((?:you|create|draw|gain) [^.]+)\. Each opponent attacking that player does the same")
def the_same(t: Text, m: re.Match[str]) -> list[str]:
    if "Among(Host(This))" not in t.when or "AttacksWith(" not in t.when:
        raise Refused("which player")
    [mine] = t.clause(m[1])
    those = "Those(Opponents, [Controls([Type(Creature), AttackingWhom(Host(This))], Ge, N(1))])"
    if mine.startswith("Create(") and "who: " not in mine:
        theirs = mine.replace("Create(", f"Create(who: {those}, ", 1)
    elif re.match(r"(?:Draw|GainLife)\(who: You\b", mine):
        theirs = mine.replace("who: You", f"who: {those}", 1)
    else:
        raise Refused(m[0])
    if "You" in theirs:
        raise Refused(m[0])
    return [mine, theirs]


@more("condition", r"a permanent you controlled or a token was destroyed this way")
def yours_or_token(t: Text, m: re.Match[str]) -> str:
    if not t.done or t.done[0] != "destroyed":
        raise Refused(m[0])
    like = "OneOf([ControlledBy(You), Token])"
    return f"Compare(Count({gone_of([like])}), Ge, N(1))"
