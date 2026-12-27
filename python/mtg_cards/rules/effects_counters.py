"""Counters: put on, moved, removed and doubled, of several kinds, on several things, in any number."""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import COUNTERS, NUM, PLAYER, Refused, Text, listing, more, rule

HOW_MANY = rf"twice that many|twice X|that many|a number of|another|{NUM}"
ONE = rf"(?:{HOW_MANY}) (?:additional )?(?:{COUNTERS}) counters?"
SEVERAL = rf"{ONE}(?:(?:, | and |, and ){ONE})*"
#: Words before "counter" that aren't a kind of counter.
NO_KIND = {"additional", "more", "different", "such", "those", "all", "other", "single", "kind"}


def kind_of(word: str) -> str:
    if word in NO_KIND:
        raise Refused(f"{word} counter")
    return word


def held(t: Text, text: str) -> list[tuple[str, str]]:
    """The kinds in "two +1/+1 counters and a flying counter", and how many of each. How many "a
    number of" are is said later."""
    out = []
    for part in re.split(r", and | and |, ", text):
        m = re.fullmatch(rf"({HOW_MANY}) (?:additional )?({COUNTERS}) counters?", part)
        if not m:
            raise Refused(part)
        if m[1] == "a number of":
            n = "?"
        elif m[1] == "another":
            n = "N(1)"
        elif m[1] == "twice that many":
            n = f"Times(2, {t.amount('that many')})"
        elif m[1] == "twice X":
            n = f"Times(2, {t.x()})"
        else:
            n = t.amount(m[1])
        out.append((kind_of(m[2]), n))
    return out


def times(n: str, value: str) -> str:
    """As many, for each of so many things."""
    if m := re.fullmatch(r"N\((\d+)\)", n):
        return value if m[1] == "1" else f"Times({m[1]}, {value})"
    return f"Product([{n}, {value}])"


def put(kinds: list[tuple[str, str]], on: str) -> list[str]:
    return [
        f'PutCounters(kind: "{k}"{"" if n == "N(1)" else f", count: {n}"}, on: {on})'
        for k, n in kinds
    ]


CHOSEN = re.compile(
    r"(?P<each>each of )?(?P<many>up to (?:one|two|three|four|five)|any number of|"
    r"an?|another|one|two|three|four|five) (?P<other>other )?(?P<what>[^.]+)"
)
UP_TO = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}


def on_what(t: Text, p: str) -> tuple[list[str], str]:
    """What this is, after perhaps choosing it: "a creature you control"."""
    p = re.sub(r"^each of (?=(?:them|those|the) ?)", "", p)
    if m := re.fullmatch(r"((?:each|all) .+?) (target (?:player|opponent)) controls(.*)", p):
        who = t.target(m[2])
        ref = t.all_these(re.sub(r"^(?:each|all) ", "", m[1]) + m[3])
        return [], f"{ref[:-2]}, ControlledBy({who})])"
    try:
        state = deepcopy(t)
        ref = state.thing(p)
        t.__dict__.update(state.__dict__)
        return [], ref
    except Refused:
        if re.search(r"\btarget\b", p) and "that target" not in p:
            raise
    if m := re.fullmatch(r"one of (them|those creatures|those permanents)", p):
        them, slot = t.thing(m[1]), t.new_slot()
        return [f'Choose(from: [Among({them})], slot: "{slot}")'], f'Slot("{slot}")'
    m = CHOSEN.fullmatch(p)
    if not m or not re.search(r"\bcontrols?\b|on the battlefield", m["what"]):
        raise Refused(f"on what: {p!r}")
    # Nobody but you chooses, and it has to be said that there are several.
    word = m["many"].removeprefix("up to ")
    what = m["what"].removesuffix(" on the battlefield")
    if m["many"] == "another" or m["other"]:
        what = "other " + what
    limits = ""
    if m["many"] == "any number of":
        limits = f", min: N(0), max: Count(All({listing(t.filters(what))}))"
    elif word in UP_TO:
        n = UP_TO[word]
        limits = ", min: N(0)" if word != m["many"] else f", min: N({n})" if n > 1 else ""
        limits += f", max: N({n})" if n > 1 else ""
    chosen = listing(t.filters(what))
    if limits == "" and not t.made:
        # "It" is the one that was chosen, from here on.
        slot, t.made = "made", "one"
    else:
        slot = t.new_slot()
        t.unclear = True
    found = f'Choose(from: {chosen}{limits}, slot: "{slot}")'
    t.group = None
    return [found], f'Slot("{slot}")'


def fills(t: Text, kinds: list[tuple[str, str]], value: str) -> list[tuple[str, str]]:
    if len(kinds) != 1 or kinds[0][1] != "?":
        raise Refused("how many")
    return [(kinds[0][0], value)]


@rule(rf"put ({SEVERAL}) on ([^.]+)")
def put_several(t: Text, m: re.Match[str]) -> list[str]:
    kinds, where, per = held(t, m[1]), m[2], None
    if n := re.fullmatch(r"(.+?) equal to (.+)", where):
        if kinds[0][1] != "?":
            raise Refused(m[0])
        first, on = on_what(t, n[1])
        if not_one(on) and re.search(r"\b(?:its|their|that creature's)\b", n[2]):
            raise Refused(m[0])  # That of each of them.
        return [*first, *put(fills(t, kinds, t.value(n[2])), on)]
    if n := re.fullmatch(r"(.+?) for each (.+)", where):
        where, per = n[1], n[2]
    if any(n == "?" for _, n in kinds):
        raise Refused("how many")
    first, on = on_what(t, where)
    if per:
        if re.search(r"\bother\b", per) and on != "This":
            raise Refused("other than which")
        kinds = [(k, times(n, t.each(per))) for k, n in kinds]
    return [*first, *put(kinds, on)]


def not_one(on: str) -> bool:
    return on.startswith(("All(", "Each("))


@rule(rf"put (a number of (?:{COUNTERS}) counters) equal to (.+?) on ([^.]+)")
def put_equal(t: Text, m: re.Match[str]) -> list[str]:
    value = t.value(m[2])
    first, on = on_what(t, m[3])
    return [*first, *put(fills(t, held(t, m[1]), value), on)]


@rule(rf"for each ([^,.]+), put ({SEVERAL}) on ([^.]+)")
def for_each_put(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:that|it|its|them)\b", m[2] + m[3]) or re.match(r"(?:an?|up)\b", m[3]):
        raise Refused(m[0])  # It is about each of them.
    per = t.each(m[1])
    first, on = on_what(t, m[3])
    if re.search(r"\bother\b", m[1]) and on != "This":
        raise Refused("other than which")
    return [*first, *put([(k, times(n, per)) for k, n in held(t, m[2])], on)]


@rule(rf"put ({SEVERAL}) on ([^.,]+?)(?:,? and|,) (?=(?:{HOW_MANY}) )([^.]+)")
def put_here_and_there(t: Text, m: re.Match[str]) -> list[str]:
    """ "A +1/+1 counter on each creature you control and a loyalty counter on each ..."."""
    first, on = on_what(t, m[2])
    second = re.sub(r"\b(?:a second|a third|a fourth|another) target\b", "another target", m[3])
    before = len(t.targets)
    kinds = held(t, m[1])
    if "another target" in second:
        # Other than all those before.
        second = second.replace("another target", "target")
        rest = t.clause("put " + second)
        for i in range(before, len(t.targets)):
            for j in range(i):
                t.targets[i] = other_than(t.targets[i], j)
    else:
        rest = t.clause("put " + second)
    return [*first, *put(kinds, on), *rest]


def other_than(target: str, n: int) -> str:
    if f"Not(Among(Target({n})))" in target:
        return target
    return re.sub(r"^\(what: \[(.*?)\]((?:, (?:min|max|divide|each): .*)?)\)$",
                  rf"(what: [\1, Not(Among(Target({n})))]\2)", target)  # fmt: skip


@rule(
    rf"put (?:(~|that creature|that permanent)'s|its|those|all) (?:({COUNTERS}) )?counters "
    r"(?:from (~|it) )?on (.*target [^.]+)"
)
def put_its_counters(t: Text, m: re.Match[str]) -> list[str]:
    """Those that it had as it left. [CR 122.8]"""
    if not re.search(r"from: Battlefield|Dies|Leaves", t.when) or "to: Battlefield" in t.when:
        raise Refused("where it is")
    of = "This" if (m[1] or m[3]) == "~" else t.it
    if not of or (m[1] and m[1] != "~" and of == "This"):
        raise Refused(m[0])
    kind = f'kind: "{kind_of(m[2])}", ' if m[2] else ""
    return [f"SameCounters({kind}of: {of}, on: {t.thing(m[4])})"]


# ---- Players ----

#: What players get.
THEIRS = r"poison|rad|experience|energy|ticket"


@rule(
    rf"(?:({PLAYER}|they) )?gets? ({HOW_MANY}) (?:additional )?({THEIRS}) counters?(?: (equal to|for each) (.+))?"
)
def player_gets(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1]) if m[1] else t.subject
    if who is None:
        raise Refused(m[0])
    ((kind, n),) = held(t, f"{m[2]} {m[3]} counters")
    if m[4] == "equal to":
        if n != "?":
            raise Refused(m[0])
        n = t.value(m[5])
    elif n == "?":
        raise Refused(m[0])
    elif m[4]:
        n = times(n, t.each(m[5]))
    return put([(kind, n)], who)


@rule(
    r"(?:you )?get ((?:\{E\})+|that many \{E\}|twice that many \{E\}|X \{E\}|an amount of \{E\})(?: (equal to|for each) (.+))?"
)
def energy(t: Text, m: re.Match[str]) -> list[str]:
    if m[1].startswith("{"):
        n = f"N({m[1].count('E')})"
    elif m[1].startswith("an amount"):
        n = "?"
    else:
        n = held(t, m[1].replace("{E}", "energy counters"))[0][1]
    if m[2] == "equal to" and n == "?":
        n = t.value(m[3])
    elif n == "?" or m[2] == "equal to":
        raise Refused(m[0])
    elif m[2]:
        n = times(n, t.each(m[3]))
    return put([("energy", n)], "You")


# ---- Twice as many ----


@rule(
    rf"double the number of (?:({COUNTERS}) counters|each kind of counter) (?:on (.+)|(you have))"
)
def double(t: Text, m: re.Match[str]) -> list[str]:
    first, on = ([], "You") if m[3] else on_what(t, m[2])
    kind = f', kind: "{kind_of(m[1])}"' if m[1] else ""
    return [*first, f"DoubleCounters(on: {on}{kind})"]


@rule(rf"triple the number of ({COUNTERS}) counters on (.+)")
def triple(t: Text, m: re.Match[str]) -> list[str]:
    first, on = on_what(t, m[2])
    if not_one(on) or "max" in str(t.targets):
        raise Refused(m[0])
    return [*first, *put([(kind_of(m[1]), f'Times(2, Counters("{m[1]}", {on}))')], on)]


# ---- Moved and removed ----


def so_many(t: Text, word: str, kind: str, there: str) -> tuple[list[str], str]:
    """How many of those there are taken, after perhaps choosing the number."""
    if word == "all":
        return [], ""
    if word == "that many":
        return [], f", count: {t.amount(word)}"
    if word == "any number of" or word.startswith("up to "):
        if not_one(there) or "max" in str(t.targets):
            raise Refused(f"{word} from each")
        n = f'Counters("{kind}", {there})' if kind else f"AllCounters({there})"
        if word != "any number of":
            n = t.amount(word.removeprefix("up to "))
        slot = "counters"
        return [f'ChooseNumber(max: {n}, slot: "{slot}")'], f', count: Stored("{slot}")'
    return [], f", count: {t.amount(word)}"


TAKEN = rf"all|any number of|up to (?:{NUM})|that many|{NUM}"


@rule(rf"move ({TAKEN}) (?:({COUNTERS}) )?counters? from (.+?) (?:onto|to) (.+)")
def move_counters(t: Text, m: re.Match[str]) -> list[str]:
    if not m[2] and m[1] != "all":
        raise Refused("of which kind")
    first, there = on_what(t, m[3])
    where = m[4]
    if n := re.fullmatch(r"Target\((\d+)\)", there):
        where = re.sub(r"\b(?:a second|another) target\b", "target", where)
    more_, here = on_what(t, where)
    if n and where != m[4]:
        t.targets[-1] = other_than(t.targets[-1], int(n[1]))
    if not_one(here) or not_one(there) or here == there:
        raise Refused(m[0])
    kind = kind_of(m[2]) if m[2] else ""
    ask, count = so_many(t, m[1], kind, there)
    k = f'kind: "{kind}", ' if kind else ""
    count = f"{count[2:]}, " if count else ""
    return [*first, *more_, *ask, f"MoveCounters({k}{count}from: {there}, onto: {here})"]


@rule(rf"remove ({TAKEN}) (?:({COUNTERS}) )?counters? from (.+)")
def remove(t: Text, m: re.Match[str]) -> list[str]:
    if not m[2] and m[1] != "all":
        raise Refused("of which kind")
    first, there = on_what(t, m[3])
    kind = kind_of(m[2]) if m[2] else ""
    ask, count = so_many(t, m[1], kind, there)
    k = f'kind: "{kind}", ' if kind else ""
    count = f"{count[2:]}, " if count else ""
    found = [*ask, f"RemoveCounters({k}{count}from: {there})"]
    if t.taken is None:
        return [*first, *found]
    # How many are "removed this way" is how many fewer there are.
    now = f'Counters("{kind}", {there})' if kind else f"AllCounters({there})"
    t.taken = kind or "any"
    return [
        *first,
        f'Remember(slot: "before", value: {now})',
        *found,
        f'Remember(slot: "removed", value: Sum([Stored("before"), Times(-1, {now})]))',
    ]


@rule(
    r"(remove [^.]+?)(?:\. |, then )([^.]*(?:counters? removed this way|that many|that much)\b.*)"
)
def then_as_many(t: Text, m: re.Match[str]) -> list[str]:
    t.taken = ""
    first = t.clause(m[1])
    t.much = 'Stored("removed")'
    more_ = t.effects(re.sub(r"^Then ", "", m[2].rstrip(".") + "."))
    t.taken = t.much = None
    return [*first, *more_]


@more("value", rf"the (?:number of )?(?:({COUNTERS}) )?counters? removed this way")
@more("each", rf"(?:({COUNTERS}) )?counters? removed this way")
def removed_so(t: Text, m: re.Match[str]) -> str:
    if not t.taken or (m[1] and m[1] != t.taken):
        raise Refused(m[0])
    return 'Stored("removed")'


@rule(
    rf"if ([^.,]*\b({COUNTERS}) counters? on (~|it|that creature|that permanent)), "
    r"(remove) (?:those counters|them all|all of them)(?: from (?:~|it))?(.*)"
)
def remove_those(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"if {m[1]}, remove all {kind_of(m[2])} counters from {m[3]}{m[5]}")
