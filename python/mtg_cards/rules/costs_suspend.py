"""Suspended cards, time counters, and cards that gain suspend. [CR 702.62]"""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, count, listing, more, rule
from .costs import HERE, Costs

#: [CR 702.62b]
SUSPENDED = ["In(Exile)", "Has(Suspend)", 'HasCounter("time")']
GAINS = r"(?:\. If (?:it|the exiled card) doesn't have suspend, it gains suspend|\. It gains suspend| and it gains suspend)"


@more("filters", r"suspended cards?( you own)?")
def suspended(t: Text, m: re.Match[str]) -> list[str]:
    return [*SUSPENDED, *(["OwnedBy(You)"] if m[1] else [])]


@more("filters", r"((?:nonland )?permanent(?: .+?)?) or (suspended card(?: you own)?)")
def permanent_or_suspended(t: Text, m: re.Match[str]) -> list[str]:
    one, other = t.copy().filters(m[1]), t.copy().filters(m[2])
    if any("In(" in f for f in one):
        raise Refused(m[0])
    return [f"OneOf([AllOf({listing(['In(Battlefield)', *one])}), AllOf({listing(other)})])"]


@more("thing", r"each (permanent.*?) and each (suspended card.*)")
def each_of_both(t: Text, m: re.Match[str]) -> str:
    return f"All({listing(t.filters(f'{m[1]} or {m[2]}'))})"


@more("each", r"([^,.]+?) and each ((?:other )?[^,.]+)")
def of_both(t: Text, m: re.Match[str]) -> str:
    return f"Sum([{t.copy().each(m[1])}, {t.copy().each(m[2])}])"


@more("cost", rf"Remove ({NUM}) time counters from ~ and exile it")
def remove_and_exile(t: Text, m: re.Match[str]) -> Costs:
    return [f'RemoveCounters(kinds: ["time"]{count(m[1])})', "Exile(what: [This])"], HERE


@rule(rf"(you may )?exile (.+?) and put ({NUM} time counters) on (?:it|that card)({GAINS})")
@rule(rf"(you may )?exile (~|it) with ({NUM} time counters) on it({GAINS})")
def exile_and_suspend(t: Text, m: re.Match[str]) -> list[str]:
    gains = ". If it doesn't have suspend, it gains suspend"
    return t.clause(f"{m[1] or ''}exile {m[2]} with {m[3]} on it{gains}")


@rule(
    rf"(put (?:{NUM}|a number of) time counters on (?:it|that card|the exiled card)"
    rf"(?: equal to its mana value)?)(?:{GAINS})"
)
def put_and_suspend(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(m[1])
    on = re.fullmatch(r"PutCounters\(kind: \"time\", (?:count: .+, )?on: (.+)\)", found[-1])
    if not on or re.match(r"This|Host|All", on[1]):
        raise Refused(m[0])
    return [
        *found,
        f"Lasting(what: Those({on[1]}, [Not(Has(Suspend))]), until: Forever, "
        "does: [Gain([Keyword(SuspendOnly)])])",
    ]
