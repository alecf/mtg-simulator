"""What was left of the planeswalkers: the first ability of a turn, drawing and untapping in the steps of
opponents, an emblem that knows what is exiled later, and "the chosen permanents".
"""

import re

from ..parse import Parser, Refused, Text, line_rule, listing, more, quoted, rule
from .library import kind_of
from .statics_newer import those


@line_rule(
    r"The first activated ability of an? ([^.]+?) you activate each turn costs (\{\d+\}) less to activate\."
)
def first_ability(p: Parser, m: re.Match[str]) -> list[str]:
    """Mana abilities count. It is asked before the cost is paid. [CR 601.2f, 602.2b, 605.3]"""
    of = listing(Text(p).filters(m[1]))
    return [
        f'CostChange(of: Abilities(activated_by: Some(You), of: {of}), by: Less(mana: "{m[2]}"), '
        f"only_if: Compare(Activations(what: {of}), Eq, N(0)))"
    ]


@more("static", r"[Uu]ntap ((?:all|each) .+) during each opponent's untap step\.")
def untaps_with_opponents(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 502.3]"""
    what = listing(those(p, m[1]))
    return [f"PlayersHave(who: You, have: [AlsoUntaps({what})], only_if: TurnOf(Opponents))"]


@more("static", r"[Yy]ou draw a card during each opponent's draw step\.")
def draws_with_opponents(p: Parser, m: re.Match[str]) -> list[str]:
    """Nothing triggers. [CR 504.1]"""
    return ["AlsoDraws(in_step_of: Opponents)"]


@line_rule(r"As ~ enters, you get an emblem with \"([^\"]+)\"")
def emblem_as_it_enters(p: Parser, m: re.Match[str]) -> list[str]:
    """Of the source, the emblem only knows what is exiled with it, then and later. [CR 607.2b]"""
    says = m[1].replace(f"exiled with {p.name},", "exiled with ~,")
    if "cards exiled with ~," not in says:
        raise Refused(m[0])
    has = quoted(Text(p), says, own=True)
    if re.search(r"\bThis\b", str(has)):
        raise Refused("what an emblem says of its source")
    return [f"Replace(would: Enter(), does: [Also([Emblem(abilities: {listing(has)})])])"]


ONE = r"up to one target [a-z ]+?"


@rule(
    rf"choose ((?:{ONE}, )+and {ONE})\. Untap the chosen permanents you control\. "
    r"Tap the chosen permanents you don't control"
)
def chosen_turn(t: Text, m: re.Match[str]) -> list[str]:
    """Each is a target of its own, so that one permanent can be several of them. [CR 115.3]"""
    chosen = [t.target(x) for x in re.split(r", (?:and )?", m[1])]
    each = f"Each({listing(chosen)})"
    return [
        f"Untap(Those({each}, [ControlledBy(You)]))",
        f"Tap(Those({each}, [Not(ControlledBy(You))]))",
    ]


# ---- What an object has exiled from hands, and turns into ----


@rule(
    r"each opponent reveals their hand\. For each opponent, exile (an? [^.]+? card) they revealed this way "
    r"until ~ leaves the battlefield"
)
def one_of_each_hand(t: Text, m: re.Match[str]) -> list[str]:
    """All of them at once, and those that got there are linked. [CR 607.2a, 610.3]"""
    like = ["In(Hand)", 'OwnedBy(Slot("each"))', *kind_of(t, m[1].split(" ", 1)[1])]
    choose = [
        f'Choose(from: {listing(like)}, slot: "theirs")',
        'Note(what: Each([Slot("taken"), Slot("theirs")]), slot: "taken")',
    ]
    return [
        "Reveal(what: All([In(Hand), OwnedBy(Opponents)]))",
        f'ForEach(what: Opponents, slot: "each", do: {listing(choose)})',
        'ExileUntilLeaves(what: Slot("taken"))',
        'Note(what: Those(Now(Slot("taken")), [In(Exile)]), slot: "exiled")',
        'Link("exiled")',
    ]


@rule(
    r"choose (an? [^.]+? card exiled with ~ with mana value X)\. ~ becomes a copy of that card"
)
def copy_of_exiled(t: Text, m: re.Match[str]) -> list[str]:
    what = t.filters(m[1].split(" ", 1)[1])
    return [f'Choose(from: {listing(what)}, slot: "model")', 'BecomeCopy(of: Slot("model"))']
