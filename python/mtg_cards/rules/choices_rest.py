"""What modes and other choices are made of, a few cards each: counters of any kind, "twice X", spells
or permanents, suspended cards, changes of words, and what enters with more counters.
"""

import re

from ..parse import (
    COUNTERS,
    NUM,
    Refused,
    Text,
    listing,
    more,
    number,
    rule,
)
from .choices_again import repeated

# ---- "Twice X" ----

SO_MANY = {"twice": 2, "three times": 3, "four times": 4, "five times": 5}


@rule(r"([^.]*?)\b(twice|three times|four times|five times|half) X ([^.,]+?)(, rounded (up|down))?")
def so_many_x(t: Text, m: re.Match[str]) -> list[str]:
    """The same as for X, but with another number where it says so."""
    if bool(m[4]) != (m[2] == "half") or re.search(r"\bX\b|half|twice|times", m[1]):
        raise Refused(m[0])
    before = len(t.targets)
    if re.search(r"\bX\b", str(t.targets)):
        raise Refused("another X")
    found = t.clause(f"{m[1]}X {m[3]}")
    up = ", up: true" if m[5] == "up" else ""
    value = f"Half(of: X{up})" if m[2] == "half" else f"Times({SO_MANY[m[2]]}, X)"
    if re.search(r"\bX\b", m[3]):
        # "Deals five times X damage to each of up to X targets": only the damage.
        said = str(found)
        if not m[3].startswith("damage ") or said.count("amount: X") != 1:
            raise Refused(m[0])
        return [f.replace("amount: X", f"amount: {value}") for f in found]
    said = listing(found) + listing(t.targets[before:])
    if len(re.findall(r"\bX\b", said)) != 1:
        raise Refused(m[0])
    t.targets[before:] = [re.sub(r"\bX\b", value, x) for x in t.targets[before:]]
    return [re.sub(r"\bX\b", value, f) for f in found]


@rule(r"(.+) mills? X cards")
@rule(r"()mill X cards")
def mills_x(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1]) if m[1] else "You"
    return [f"Mill(who: {who}, count: {t.x()})"]


# ---- Counters of any kind ----


def of_any_kind(what: str, must: bool) -> str:
    """Of which kind it is, is chosen for each of them, as for a cost. [CR 122.1]"""
    how = "must: true, " if must else ""
    return f"MayPay({how}cost: [RemoveCounters(from: [Among({what})])])"


@rule(
    rf"(you may )?remove (a|up to {NUM}|{NUM}|up to X|any number of) counters? from (.*\btarget .+)"
)
def counters_of_any_kind(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:player|opponent)\b(?! controls)", m[3]) or m[1] and m[2] != "a":
        raise Refused(m[0])
    what = t.target(m[3])
    may = bool(m[1]) or m[2].startswith(("up to", "any"))
    one = of_any_kind(what, not may)
    n = re.sub(r"^up to ", "", m[2])
    if n == "a":
        return [one]
    if n == "any number of":
        slot = t.new_slot()
        again = one[:-1] + f', then: [Remember(slot: "{slot}", value: N(1))])'
        does = listing([f'Remember(slot: "{slot}", value: N(0))', again])
        return [f'Process(does: {does}, again: Compare(Stored("{slot}"), Eq, N(1)))']
    if n == "X":
        return repeated(t, [one], t.x())
    size = re.fullmatch(r"N\((\d+)\)", number(n))
    if not size:
        raise Refused(m[0])
    return [one] * int(size[1])


@rule(
    r"remove (up to X|X|any number of) counters from ([^.]*\btarget [^.]+)\. (~ gets \+1/\+0 until end of turn) "
    r"for each counter removed this way"
)
@rule(
    r"remove (up to X|X|any number of) counters from ([^.]*\btarget [^.]+)\. For each counter removed this "
    r"way, (~ gets \+1/\+0 until end of turn)"
)
def for_those_removed(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(f"Remove {m[1]} counters from {m[2]}")
    what = f"Target({len(t.targets) - 1})"
    return [
        f'Remember(slot: "before", value: AllCounters({what}))',
        *found,
        "Lasting(what: This, does: [Boost(power: "
        f'Sum([Stored("before"), Times(-1, AllCounters({what}))]))])',
    ]


@rule(r"(target (?:player|opponent)|each (?:player|opponent)) loses all (\w+ )?counters")
def loses_counters(t: Text, m: re.Match[str]) -> list[str]:
    kind = f'kind: "{m[2].strip()}", ' if m[2] else ""
    if kind and not re.fullmatch(COUNTERS, m[2].strip()):
        raise Refused(m[0])
    return [f"RemoveCounters({kind}from: {t.player(m[1])})"]


# ---- A spell or a permanent ----


@more(
    "target", r"target spell or ((?:nonland )?permanent|[a-z]*creature|artifact|enchantment)\b(.*)"
)
def spell_or_permanent(t: Text, m: re.Match[str]) -> str:
    """What comes after "spell or permanent" is said of both."""
    both = []
    for one, zone in ((f"spell{m[2]}", None), (f"{m[1]}{m[2]}", "In(Battlefield)")):
        u = t.copy()
        u.target(f"target {one}")
        w = re.fullmatch(r"\(what: \[(.*)\]\)", u.targets[-1])
        if not w or len(u.targets) != len(t.targets) + 1 or zone and "In(" in w[1]:
            raise Refused(m[0])
        both.append(f"AllOf([{', '.join(x for x in (zone, w[1]) if x)}])")
    t.targets.append(f"(what: [OneOf({listing(both)})])")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


# ---- Suspended cards ----

SUSPENDED = 'In(Exile), Has(Suspend), HasCounter("time")'


@more(
    "target",
    r"target (?:(permanent|permanent with a time counter on it) or )?suspended card( you own)?",
)
def suspended(t: Text, m: re.Match[str]) -> str:
    """In exile, with suspend and a time counter on it. [CR 702.62b]"""
    card = f"AllOf([{SUSPENDED}{', OwnedBy(You)' if m[2] else ''}])"
    if m[1]:
        if m[2]:
            raise Refused(m[0])
        there = ', HasCounter("time")' if "with" in m[1] else ""
        card = f"OneOf([{card}, AllOf([In(Battlefield){there}])])"
    t.targets.append(f"(what: [{card}])")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


# ---- Other words ----

KINDS = {"color word": "Color", "basic land type": "BasicLandType", "creature type": "CreatureType"}


@rule(
    rf"change the text of (target .+?) by replacing all instances of one ({'|'.join(KINDS)}) with "
    rf"another(?: or one ({'|'.join(KINDS)}) with another)?( until end of turn)?"
    r"(\. The new creature type can't be Wall)?"
)
def change_words(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 612.1, 612.2]"""
    kinds = listing(KINDS[k] for k in (m[2], m[3]) if k)
    if m[5] and m[2] != "creature type":
        raise Refused(m[0])
    no = ', not: [Subtype("Wall")]' if m[5] else ""
    until = "" if m[4] else ", until: Forever"
    return [f"ChangeText(what: {t.target(m[1])}, kinds: {kinds}{no}{until})"]


# ---- What it can't do then ----


@rule(r"(its|that permanent's|that creature's) activated abilities can't be activated( this turn)?")
def not_activated(t: Text, m: re.Match[str]) -> list[str]:
    what = t.pronoun("it" if m[1] == "its" else m[1][:-2])
    if not re.fullmatch(r"Target\(\d+\)", what):
        raise Refused(m[0])
    until = "" if m[2] else ", until: Forever"
    return [f"Rules(rules: [Cant(what: Use(Abilities(of: [Among({what})])))]{until})"]


@rule(rf"you may play (up to )?({NUM}) additional lands this turn")
def more_lands(t: Text, m: re.Match[str]) -> list[str]:
    n = re.fullmatch(r"N\((\d+)\)", number(m[2]))
    if not n:
        raise Refused(m[0])
    return [f"Rules(rules: [MoreLands({n[1]})])"]


# ---- Damage by many ----


@rule(r"each (creature|creature you control) deals (\d+) damage to its controller")
def to_its_controller(t: Text, m: re.Match[str]) -> list[str]:
    f = t.filters(m[1])
    return [f'Damage(source: All({listing(f)}), to: Controller(Slot("source")), amount: N({m[2]}))']


# ---- More counters on what enters ----


def balanced(s: str, at: int) -> int:
    """Where what begins at this place ends."""
    depth, quoted = 0, False
    for i in range(at, len(s)):
        c = s[i]
        if c == '"':
            quoted = not quoted
        elif not quoted and c in "([":
            depth += 1
        elif not quoted and c in ")]":
            depth -= 1
            if not depth:
                return i + 1
    raise Refused("where it ends")


@rule(
    r"([^.]+ (?:to|onto) the battlefield(?: [^.]*)?)\. (?:If ([^.,]+), (it|that creature)|(It|That creature|"
    rf"That permanent|Each of them)) enters with (an|{NUM}) additional ({COUNTERS}) counters? on it"
    r"(?: if it's (an? \w+))?"
)
def enters_with_more(t: Text, m: re.Match[str]) -> list[str]:
    """They are put on it as it enters, so it is all one effect. [CR 122.6]"""
    found = t.clause(m[1][0].lower() + m[1][1:])
    said = listing(found)
    at = [x.start() for x in re.finditer(r"\bMove\(", said)]
    if not at or "battlefield" in m[1].split("the battlefield", 1)[1]:
        raise Refused(m[0])
    begin, end = at[-1], balanced(said, at[-1])
    move = said[begin:end]
    what = re.match(r'Move\(what: ((?:Target\(\d+\)|Slot\("[^"]+"\))), to: Battlefield', move)
    if not what or "counters:" in move or said.count("to: Battlefield") != 1:
        raise Refused(m[0])
    n = "N(1)" if m[5] == "an" else t.amount(m[5])
    with_them = f'{move[:-1]}, counters: [("{m[6]}", {n})])'
    one = m[4] != "Each of them"
    cond = None
    if m[7]:
        # What it is as it enters can be something else than what its card is. [CR 614.12]
        raise Refused(m[0])
    if m[2]:
        if re.search(r"\benters\b", m[2]):
            raise Refused(m[0])
        if k := re.fullmatch(r"that card has mana value (\d+) or less", m[2]):
            cond = f"Is({what[1]}, [ManaValue(Le, N({k[1]}))])"
        else:
            if re.search(r"\b(?:it|its|that|this way)\b", m[2]):
                raise Refused(m[2])
            cond = t.condition(m[2])
    if cond and not one:
        raise Refused(m[0])
    does = f"If(cond: {cond}, then: [{with_them}], or_else: [{move}])" if cond else with_them
    new = said[:begin] + does + said[end:]
    return [new[1:-1]]
