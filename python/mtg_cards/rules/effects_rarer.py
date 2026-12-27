"""Copies of each of several things, numbers of what was there before it died, tokens as large as a
number that follows, and other sentences that a few cards have.
"""

from __future__ import annotations

import re

from ..parse import MADE, Refused, Text, about_it, exceptions, listing, more, rule
from .effects_values import STATS, one

# ---- Copies of each ----


@rule(
    r"for each ([^,.\"]+), create (a|X) (tapped and attacking |tapped )?tokens? (?:that's a copy|that are copies) of "
    r"(?:it|that \w+)(?:, except ([^\".]+?))?"
    r"(?:\. At the beginning of the next end step, (sacrifice|exile) (?:those tokens|them))?"
)
def copy_of_each(t: Text, m: re.Match[str]) -> list[str]:
    """All at once. [CR 707.2]"""
    if n := re.fullmatch(r"of (X target [^,.\"]+)", m[1]):
        what = t.target(n[1])
        if t.players != [False]:
            raise Refused(m[0])
    elif m[1] == "of them":
        if t.targets or t.unclear or t.group != "Triggering":
            raise Refused(m[0])
        what = "Triggering"
    elif m[1].startswith("of ") or "target" in m[1]:
        raise Refused(m[0])
    else:
        what = t.all_these(m[1])
    count = f"count: {t.x()}, " if m[2] == "X" else ""
    but = f", except: {exceptions(t, m[4])}" if m[4] else ""
    how = ", tapped: true" if m[3] else ""
    if m[3] and "attacking" in m[3]:
        how += ", combat: Attacking()"
    t.unclear = True
    t.known_as = {**t.known_as, "those tokens": MADE}
    out = [f'Create({count}token: CopyOf(of: {what}{but}){how}, slot: "made")']
    if m[5]:
        out.append(
            about_it(t, f"{m[5]} those tokens at the beginning of the next end step", "made")
        )
    return out


# ---- As large as that ----


@rule(
    r"(create (?:a|a tapped|two|three)) ([^\".]+? tokens?)( with [a-z, ]+?)? (?:with|and) base power and toughness "
    r"(?:each )?equal to ([^\".]+)"
)
def as_large(t: Text, m: re.Match[str]) -> list[str]:
    """ "A green Fungus Dinosaur creature token with base power and toughness each equal to ..."."""
    if re.search(r"\d/\d|\bX\b", m[2]):
        raise Refused(m[0])
    return t.clause(f"{re.sub(' a$', ' an', m[1])} X/X {m[2]}{m[3] or ''}, where X is {m[4]}")


@rule(
    r"((?:target [^,.\"]+?|it|~) becomes? [^,.\"]+?) (?:and has|with) base power and (?:base )?toughness (?:each )?"
    r"equal to its mana value"
)
def as_large_as_its_cost(t: Text, m: re.Match[str]) -> list[str]:
    """Settled as this resolves. [CR 611.2d]"""
    [said] = t.clause(m[1])
    who = re.match(r"Lasting\(what: (This|Target\(\d+\)|Triggering), does: \[", said)
    if not who or "Base(" in said:
        raise Refused(m[0])
    n = f"ManaValue({who[1]})"
    return [f"{who[0]}Base(power: {n}, toughness: {n}), {said[who.end() :]}"]


# ---- What it had ----


@more("value", r"the number of (?:([^ ]+) )?counters (?:it|that creature|that permanent) had on it")
def counters_it_had(t: Text, m: re.Match[str]) -> str:
    """As it last was on the battlefield. [CR 608.2h]"""
    if (
        t.targets
        or t.unclear
        or t.it not in ("This", "Triggering")
        or "from: Battlefield" not in t.when
    ):
        raise Refused(m[0])
    return f'Counters("{m[1]}", {t.it})' if m[1] else f"AllCounters({t.it})"


@more("value", r"the (total )?(power|toughness|mana value) of (?:those|the) creatures")
def total_of_those(t: Text, m: re.Match[str]) -> str:
    if t.targets or t.unclear or not t.together or not t.when.startswith("Moves("):
        raise Refused(m[0])
    return f"{STATS[m[2]]}(Triggering)"


# ---- While this is there ----


@rule(
    r"exile any number of (other )?((?!target)[^.\"]+?) until ~ leaves(?: the battlefield)?"
    r"(?:\. (Create [^.\"]+?) for each (?:permanent|creature|card) exiled this way)?"
)
def exile_some_until(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    what = [*t.filters(m[2]), *(["Other"] if m[1] else [])]
    if m[1] and not t.other_is_this():
        raise Refused("other than which")
    from_ = listing(what)
    out = [
        f'Choose(from: {from_}, min: N(0), max: Count(All({from_})), slot: "{slot}")',
        f'ExileUntilLeaves(what: Slot("{slot}"))',
    ]
    if m[3]:
        made = t.clause(m[3])
        if len(made) != 1 or not made[0].startswith("Create(token: "):
            raise Refused(m[0])
        out.append(made[0].replace("Create(", f'Create(count: Count(Slot("{slot}")), ', 1))
    t.unclear = True
    return out


# ---- And no more than that ----


@rule(
    r"((?:return|put) target [^.\"]+? (?:to|onto) the battlefield[^.\"]*\. It's [^\".]+?) and has no abilities"
)
def and_nothing_else(t: Text, m: re.Match[str]) -> list[str]:
    *before, said = t.clause(m[1])
    if not said.startswith("Lasting(") or said.count("does: [") != 1:
        raise Refused(m[0])
    return [*before, said.replace("does: [", "does: [LoseAbilities, ", 1)]


# ---- Tokens that block ----


@rule(
    r"(create an? [^\"]+? token(?: with [a-z, ]+?)?) that's blocking (that creature|that attacker|it)"
)
def blocking_token(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 509.4]"""
    if (
        t.targets
        or t.unclear
        or not re.match(r"Blocks\(what: \[This\], whom: \[[^\]]+\], each: true", t.when)
    ):
        raise Refused(m[0])
    [made] = t.clause(m[1])
    if not made.startswith("Create(token: "):
        raise Refused(m[0])
    return [f"{made[:-1]}, combat: Blocking(what: TriggeringOther))"]


# ---- Several at once ----


@rule(
    r"([^\".]+? gains? )([^\".]+? until end of turn) and (can't be blocked [^\".]*?this turn[^\".]*)"
)
def and_unblocked(t: Text, m: re.Match[str]) -> list[str]:
    who = m[1].rsplit(" ", 2)[0]
    if "target" in who.lower() or who.lower() in ("it", "they"):
        raise Refused(m[0])
    return [*t.clause(m[1] + m[2]), *t.clause(f"{who} {m[3]}")]


# ---- What was sacrificed ----


@more("thing", r"the sacrificed creature")
def if_a_creature(t: Text, m: re.Match[str]) -> str:
    """ "Sacrifice another Zombie", which needn't be a creature. [CR 308.2]"""
    cost = t.paid_for.get("sacrificed", "")
    if "Subtype(" not in cost or "count: " in cost or "OneOf(" in cost or "Type(Creature)" in cost:
        raise Refused(m[0])
    return 'Those(Slot("sacrificed"), [Type(Creature)])'


# ---- Destroyed for good ----


@rule(
    r"([^\"]*\bdestroy [^\"]+?)(?:\. (?:(?:An? )?(\w+?)s? destroyed this way|(?:The|Those) (\w+?)s?) can't be "
    r"regenerated|,? and (?:it|they) can't be regenerated)"
)
def not_regenerated(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.19c]"""
    if "regenerated" in m[1]:
        raise Refused(m[0])
    kind = (m[2] or m[3] or "permanent").lower()
    found = t.clause(m[1])
    parts = re.findall(r"\bDestroy\((?!what: )", str(found))
    if not parts:
        raise Refused(m[0])
    if len(parts) == 1 or kind == "permanent":
        return [re.sub(r"\bDestroy\(", "DestroyForGood(", f) for f in found]
    # "All lands or all creatures": only creatures were mentioned.
    word = f"All([Type({kind.title()})])"
    if str(found).count(f"Destroy({word})") != 1:
        raise Refused(m[0])
    return [f.replace(f"Destroy({word})", f"DestroyForGood({word})") for f in found]


# ---- As many of yours as you like ----


@rule(
    r"(exile|return|transform) any number of ([^.\"]+? you control)( to their owners?'s? hands?)?"
    r"(?:(?:\. Return those cards|, then return them) to the battlefield under their owner's control"
    r"( at the beginning of (?:your next upkeep|the next end step))?)?"
)
def some_of_yours(t: Text, m: re.Match[str]) -> list[str]:
    if "target" in m[2] or (m[1] == "return") != bool(m[3]):
        raise Refused(m[0])
    back = "to the battlefield" in m[0]
    if back and m[1] != "exile":
        raise Refused(m[0])
    slot = t.new_slot()
    what = listing(t.filters(m[2]))
    out = [f'Choose(from: {what}, min: N(0), max: Count(All({what})), slot: "{slot}")']
    if m[1] == "transform":
        out.append(f'Transform(Slot("{slot}"))')
    else:
        zone = "Hand" if m[3] else "Exile"
        out.append(f'Move(what: Slot("{slot}"), to: {zone}, slot: "{slot}")')
        if not back:
            t.notes["returned this way" if m[3] else "exiled this way"] = f'Slot("{slot}")'
    if back:
        again = f'Move(what: Slot("{slot}"), to: Battlefield, under: Owner)'
        if m[4]:
            when = (
                "Step(step: Upkeep, whose: You)"
                if "your" in m[4]
                else "Step(step: End, whose: Players)"
            )
            again = f"Delayed(ability: (when: {when}, body: (effects: [{again}])))"
        out.append(again)
    t.unclear = True
    return out


@more("value", r"the number of ([A-Z]\w+|\w+) (returned) this way")
@more("each", r"([A-Z]\w+|\w+) (returned) this way")
def returned_so(t: Text, m: re.Match[str]) -> str:
    """What can have been returned is only that."""
    if "returned this way" not in t.notes:
        raise Refused(m[0])
    return f"Count({t.notes['returned this way']})"


@more("filters", r"([a-z]+)s, ([a-z]+)s,? and/or ([a-z]+)s((?: you control)?)")
def three_kinds(t: Text, m: re.Match[str]) -> list[str]:
    """ "Artifacts, enchantments, and/or tokens"."""
    kinds = []
    for w in m.group(1, 2, 3):
        found = ["Token"] if w == "token" else t.filters(w)
        if len(found) != 1:
            raise Refused(m[0])
        kinds += found
    return [f"OneOf({listing(kinds)})", *(["ControlledBy(You)"] if m[4] else [])]


@more(
    "filters",
    r"((?:un)?tapped )?(Blood|Powerstone|Shard|Map|Junk|Gold|Incubator|Lander|Mutagen)(?:s|( tokens?)|)( you control)?",
)
def predefined_tokens(t: Text, m: re.Match[str]) -> list[str]:
    """No card has these subtypes. [CR 111.10]"""
    how = {"tapped ": ["Tapped"], "untapped ": ["Untapped"]}.get(m[1] or "", [])
    token = ["Token"] if m[3] else []
    return [f'Subtype("{m[2]}")', *token, *how, *(["ControlledBy(You)"] if m[4] else [])]


# ---- By how much ----


@more("condition", r"(.+? (?:less|greater|more|fewer) than .+)")
def and_by_how_much(t: Text, m: re.Match[str]) -> str:
    """Remembered for "the difference"."""
    if t.notes.get("asking"):
        raise Refused(m[0])
    t.notes["asking"] = "yes"
    try:
        found = t.condition(m[1])
    finally:
        del t.notes["asking"]
    if n := re.fullmatch(r"Compare\((.+), (L|G)t, (.+)\)", found):
        for i in (k.start() for k in re.finditer(", [LG]t, ", found)):
            a, b = found[len("Compare(") : i], found[i + 6 : -1]
            if a.count("(") == a.count(")") and b.count("(") == b.count(")"):
                t.notes["difference"] = (
                    f"Sum([{b}, Times(-1, {a})])" if n[2] == "L" else f"Sum([{a}, Times(-1, {b})])"
                )
    return found


@more("value", r"the difference")
def the_difference(t: Text, m: re.Match[str]) -> str:
    if "difference" not in t.notes:
        raise Refused(m[0])
    return t.notes["difference"]


@more("condition", r"it had (power|toughness) (greater|less) than ~'s (?:power|toughness)")
@more("condition", r"that creature has (greater|less) (power) than ~")
def beside_this(t: Text, m: re.Match[str]) -> str:
    stat, how = (m[1], m[2]) if m[1] in STATS else (m[2], m[1])
    who = one(t, "it" if m[0].startswith("it") else "that creature")
    if who == "This" or m[0].count(stat) != (2 if m[0].startswith("it") else 1):
        raise Refused(m[0])
    n = STATS[stat]
    a, b = f"{n}({who})", f"{n}(This)"
    more_, less = (a, b) if how == "greater" else (b, a)
    t.notes["difference"] = f"Sum([{more_}, Times(-1, {less})])"
    return f"Compare({a}, {'Gt' if how == 'greater' else 'Lt'}, {b})"


# ---- Whose it is ----


@more("condition", r"you (don't )?control (it|that (?:creature|permanent|artifact|land))")
def is_yours(t: Text, m: re.Match[str]) -> str:
    found = f"Is({one(t, m[2])}, [ControlledBy(You)])"
    return f"Not({found})" if m[1] else found


@more("condition", r"you control neither (creature|permanent)")
def neither_is_yours(t: Text, m: re.Match[str]) -> str:
    if len(t.targets) != 1 or t.players != [False] or "max: N(2)" not in t.targets[0]:
        raise Refused(m[0])
    return "Not(Exists([Among(Target(0)), ControlledBy(You)]))"


@rule(
    r"((?:target opponent|that player|target player) gains control of ([^.\"]+?))\. (?:If|When) they do, "
    r"([^\"]+)"
)
def if_they_gain_it(t: Text, m: re.Match[str]) -> list[str]:
    if " until " in m[1]:
        raise Refused(m[0])
    n = len(t.targets)
    *before, gain = t.clause(m[1])
    what = re.fullmatch(
        r"Lasting\(what: (This|Target\(\d+\)), does: \[Control\((.+)\)\], until: Forever\)", gain
    )
    if before or not what:
        raise Refused(gain)
    state = t.copy()
    state.known_as = {"they": what[2], "it": what[1]} if what[1] != "This" else {"they": what[2]}
    then = state.effects(m[3].removesuffix(".") + ".")
    if "When they do" in m[0] and len(state.targets) > max(n, len(t.targets)):
        raise Refused(m[0])  # Targets of a reflexive ability are chosen later.
    t.targets, t.players, t.slots, t.unclear = state.targets, state.players, state.slots, True
    return [gain, f"If(cond: Is({what[1]}, [ControlledBy({what[2]})]), then: {listing(then)})"]


# ---- Several targets among others ----


@more("thing", r"(?:each of )?those (creatures|permanents|lands|artifacts)")
def those_targets(t: Text, m: re.Match[str]) -> str:
    """The only targets that are several, and nothing else was mentioned."""
    if t.unclear or t.gone or t.group or t.they or t.made or t.moved:
        raise Refused(m[0])
    found = [i for i, p in enumerate(t.players) if not p]
    if len(found) != 1 or "max: " not in t.targets[found[0]] or "max: N(1)" in t.targets[found[0]]:
        raise Refused(m[0])
    if m[1] == "creatures" and "Type(Creature)" not in t.targets[found[0]]:
        raise Refused(m[0])
    return f"Target({found[0]})"


@rule(r"each of those creatures deals damage equal to its power to (~|you|that creature)")
def and_they_strike_back(t: Text, m: re.Match[str]) -> list[str]:
    those = t.thing("those creatures")
    to = {"~": "This", "you": "You"}.get(m[1])
    if not to:
        raise Refused(m[0])
    slot = t.new_slot()
    each = f'Slot("{slot}")'
    hit = f"Damage(source: {each}, to: {to}, amount: Power({each}))"
    return [f'ForEach(what: {those}, slot: "{slot}", do: [{hit}])']


@rule(
    r"choose target creature you control and target creature (you don't control|an opponent controls)\. "
    r"([^\"]+?)\. Then those creatures fight each other"
)
def and_they_fight(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.14]"""
    if t.targets:
        raise Refused(m[0])
    a, b = t.target("target creature you control"), t.target(f"target creature {m[1]}")
    state = t.copy()
    state.known_as = {"the creature you control": a, "it": a, "that creature": a}
    middle = state.clause(m[2])
    if len(state.targets) != 2 or b in str(middle) or a not in str(middle):
        raise Refused(m[0])
    t.slots, t.unclear = state.slots, True
    return [*middle, f"Fight({a}, {b})"]


# ---- What may become a creature ----


@rule(
    r"you may have (target [^\".]+?|it|~) become ([^\".]+? until end of turn)\. It's still a land"
)
def may_become(t: Text, m: re.Match[str]) -> list[str]:
    return [f"May(then: {listing(t.clause(f"{m[1]} becomes {m[2]}. It's still a land"))})"]
