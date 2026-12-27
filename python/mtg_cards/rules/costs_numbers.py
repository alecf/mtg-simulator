"""Conditions about numbers and about what is where: "~'s power is even", "all lands are Islands"."""

import re

from ..parse import NUM, Refused, Text, listing, more, number

STAT = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}


@more("condition", r"(?!you |the number)(?:(.+?)'s|its) (power|toughness|mana value) is (even|odd)")
def even_stat(t: Text, m: re.Match[str]) -> str:
    return even(f"{STAT[m[2]]}({t.thing(m[1] or 'it')})", m[3])


@more("condition", r"(it|~) has an (even|odd) number of counters on it")
def even_counters(t: Text, m: re.Match[str]) -> str:
    return even(f"AllCounters({t.thing(m[1])})", m[2])


def even(value: str, which: str) -> str:
    """Half of it, rounded down, is half of it exactly. Zero is even. [CR 107.1]"""
    is_even = f"Compare(Times(2, Half(of: {value})), Eq, {value})"
    return is_even if which == "even" else f"Not({is_even})"


@more(
    "condition",
    r"(there are )(.+ or more|.+ or fewer|exactly .+) (.+ cards) total in all graveyards",
)
def in_all_graveyards(t: Text, m: re.Match[str]) -> str:
    cmp, n = t.how_many(m[2])
    return f"Compare(Count(All({listing(t.filters(m[3] + ' in all graveyards'))})), {cmp}, {n})"


@more("condition", r"the top card of your library is (?:an? )?(.+)")
def top_card_is(t: Text, m: re.Match[str]) -> str:
    return f"Is(Top(), {listing(t.is_like(m[1], 'it'))})"


@more("condition", r"all (.+?)(?: on the battlefield)? are ([a-z]+|[A-Z][a-z]+)")
def all_are(t: Text, m: re.Match[str]) -> str:
    """There can be none, too. [CR 107.1]"""
    if t.targets or t.it not in (None, "This"):
        raise Refused(m[0])
    what = t.filters(m[1])
    like = [t.subtype(m[2])] if m[2][0].isupper() else t.is_like(m[2], "it")
    if len(like) != 1:
        raise Refused(m[0])
    return f"Not(Exists({listing([*what, f'Not({like[0]})'])}))"


@more("condition", rf"(.+?) more than ({NUM}) (.+?)s?( this turn)?")
def more_than_so_many(t: Text, m: re.Match[str]) -> str:
    """ "You've drawn more than one card this turn"."""
    n = re.fullmatch(r"N\((\d+)\)", number(m[2]))
    if not n or not re.match(r"you(?:'ve)?\b", m[1]):
        raise Refused(m[0])
    words = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
    if int(n[1]) + 1 not in words:
        raise Refused(m[0])
    return t.condition(f"{m[1]} {words[int(n[1]) + 1]} or more {m[3]}s{m[4] or ''}")


@more("condition", r"(the number of .+?) is (greater than|less than|equal to) (the number of .+)")
def two_numbers(t: Text, m: re.Match[str]) -> str:
    cmp = {"greater than": "Gt", "less than": "Lt", "equal to": "Eq"}[m[2]]
    return f"Compare({t.value(m[1])}, {cmp}, {t.value(m[3])})"


@more("condition", r"no opponent has more life than you")
def nobody_has_more(t: Text, m: re.Match[str]) -> str:
    return "Not(Compare(Highest(Life, Opponents), Gt, Life(You)))"


@more("condition", r"you control (an? [^,]+), (an? [^,]+), or (an? [^,]+)")
def one_of_three(t: Text, m: re.Match[str]) -> str:
    return f"AnyOf([{', '.join(t.condition(f'you control {x}') for x in m.groups())}])"
