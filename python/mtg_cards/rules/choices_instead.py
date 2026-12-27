"""One of two things, depending on what is so: "[Usual]. If [condition], instead [other]" and
"[Usual]. [Other] instead if [condition]", where the other says only what is different."""

import re
from copy import deepcopy

from ..parse import (
    LEAVES,
    NUM,
    Refused,
    Text,
    listing,
    more,
    only_when,
    paid,
    refers,
    rule,
    spell_does,
)

#: What is said in one sentence.
SAID = r'(?:[^."\n]|"[^"\n]*")+'
AMOUNT = rf"(?:{NUM}|X|X plus {NUM}|twice X|twice that much|double that|that much)"
#: Things that something was done to in the usual case.
THAT = (
    r"(?:to|among) (?:it|them|that|those|each of those) ?"
    r"(?:(?:creatures?|permanents?|planeswalkers?|players?|targets?|battles?|one)"
    r"(?: (?:or|and/or) (?:creatures?|permanents?|planeswalkers?|players?|targets?))?)?"
)
THAT_ONE = "that|the|those"
ONE = r"that [a-z]+"
#: Whether what comes after is being read once for each of the two.
TWICE = [False]


def in_full(usual: str, other: str) -> str:
    """The other thing, with what it leaves out because it is as usual."""
    other = re.sub(r"^(search your library for) any card\b", r"\1 a card", other)
    m = re.fullmatch(rf"(~|it) deals ({AMOUNT}) damage(?: ({SAID}))?", other)
    n = re.fullmatch(rf"((?:~|it|[^,]+?)) deals? ({AMOUNT}) damage ({SAID})", usual)
    if m and n and n[1].lower() in ("~", "it"):
        if " damage" in n[3]:
            raise Refused(f"which damage: {other!r}")
        if "divided" in n[3]:
            # How it is divided was announced for the usual number. [CR 601.2d]
            if not m[3] or "divided" in m[3]:
                raise Refused(f"how it is divided: {other!r}")
        elif not m[3] or m[3] == n[3] or re.fullmatch(THAT, m[3]):
            return f"{n[1]} deals {m[2]} damage {n[3]}"
    if m := re.fullmatch(
        rf"(.*?\bcreates?) ({NUM}|X|that many|twice that many) of those tokens(.*)", other
    ):
        n = re.search(
            rf'\bcreates? ({NUM}|X) ((?:tapped )?[^".]+?) (tokens?)((?: with (?:[^."]|"[^"]*")+)?)(?: and |$)',
            usual,
        )
        if not n or re.search(r"\btokens?\b", usual.replace(n[0], "", 1)):
            raise Refused(f"which tokens: {other!r}")
        return f"{m[1]} {m[2]} {n[2]} tokens{n[4].rstrip()}{m[3]}"
    if m := re.fullmatch(
        r"(?:return|put) (?:that (?:[a-z]+ )*?card|it) (?:from your graveyard )?((?:on)?to the battlefield|to (?:your|its owner's) hand)( .+)?",
        other,
    ):
        n = re.fullmatch(
            r"(?:you may )?return ((?:up to one )?target [^,.]+? cards?(?: with [^,.]+?)? from your graveyard) to .+",
            usual,
            re.I,
        )
        if n:
            return f"return {n[1]} {m[1].replace('onto', 'to')}{m[2] or ''}"
    if m := re.fullmatch(
        rf"(?:put|return) (?:{ONE}|it) ((?:on (?:the bottom|top) of|into) its owner's library)",
        other,
    ):
        n = re.fullmatch(r"return ((?:up to one )?target [^,.]+?) to its owner's hand", usual, re.I)
        if n:
            return f"put {n[1]} {m[1]}"
    return other


def verb(said: str) -> str:
    """What somebody does, whoever that is."""
    said = re.sub(r"^(?:you may |you |they |it |~ )", "", said.lower())
    said = re.sub(rf"^(?:target|each|{THAT_ONE}) [a-z]+ ", "", said)
    return re.sub(r"(?<=[a-z])s$", "", said.split()[0])


def much_of(usual: list[str]) -> str | None:
    """What "that many" is: how many it would usually be."""
    if len(usual) != 1:
        return None
    if usual[0].count("count: ") + usual[0].count("amount: ") != 1:
        return None
    m = re.search(r"(?:count|amount): (N\(\d+\)|X\b)", usual[0])
    return m[1] if m else None


def either(t: Text, usual: str, cond: str, other: str, rest: str) -> list[str]:
    """`If`, with the other thing first."""
    if re.search(r"\bwould\b|\binstead\b", f"{usual} {cond} {other}"):
        raise Refused("what is replaced")
    if re.match(r"(?:if|when|whenever|at|then|until) ", usual, re.I):
        raise Refused(f"what is usual: {usual!r}")
    after = f" {rest}" if rest else ""
    before = len(t.targets)
    first = deepcopy(t)
    done = first.effects(f"{usual}.{after}")
    if t.begun and "Arrange(" in str(done):
        # The card isn't kept apart from the library, which was shuffled already.
        raise Refused(f"where the card was: {usual!r}")
    alone = deepcopy(t)
    just = alone.effects(usual + ".")
    middle = len(alone.targets)

    # What it says of "that creature" is about what was chosen, to which nothing has been done.
    then = deepcopy(t)
    then.targets, then.players = deepcopy(alone.targets), deepcopy(alone.players)
    new = [i for i in range(before, middle) if not alone.players[i]]
    if new:
        then.last = {f"Target({new[0]})"} if len(new) == 1 else None
        then.unclear, then.gone = False, False
    asked = deepcopy(then)
    is_so = asked.condition(cond)
    if asked.targets != then.targets:
        raise Refused(f"condition {cond!r}")
    other = spell_does(t, cond, other)
    said = in_full(usual, other[:1].lower() + other[1:])
    may = re.fullmatch(r"you may (.+)", said)
    if may:
        said = may[1]
    again = said != other[:1].lower() + other[1:] and "target" in said
    if again:
        # It is said once more in full, and is about the same targets.
        then.targets, then.players = deepcopy(t.targets), deepcopy(t.players)
        then.last, then.unclear, then.gone = t.last, t.unclear, t.gone
    then.much = much_of(just) or then.much
    if re.search(r"\bthat many\b", said) and not much_of(just):
        raise Refused(f"how much: {said!r}")
    then.begun = t.begun
    if re.fullmatch(
        rf"(?:~|it|{ONE}|the [a-z ]+?) deals (?:twice|double) that (?:much )?damage(?: to itself)?",
        said,
    ):
        n = re.fullmatch(r"(Damage\(.+, amount: )([^:]+)\)", just[0])
        if len(just) != 1 or not n or rest or " itself" in said != " itself" in usual:
            raise Refused(f"how much: {said!r}")
        does = [f"{n[1]}Times(2, {n[2]}))"]
    else:
        does = then.effects(f"{said}.{after}")
    if again and then.targets != alone.targets:
        raise Refused(f"targets of {said!r}")
    if not done or not does:
        raise Refused("nothing is done")
    verbs = [re.match(r"\w+", e[0]) for e in (done, does)]
    alike = str(verbs[0] and verbs[0][0]) == str(verbs[1] and verbs[1][0])
    if t.begun and not alike and verb(usual) != verb(may[1] if may else other):
        # It may be more of what was said before that doesn't happen.
        raise Refused(f"instead of what: {said!r}")
    targets = first.targets
    if then.targets[:middle] != alone.targets or (rest and targets[middle:] != then.targets[len(alone.targets):]):  # fmt: skip
        raise Refused("other targets")
    about = [i for i in range(before, middle) if f"Target({i})" in str(does)]
    if len(then.targets) > len(targets) or (len(about) < middle - before and paid(cond)):
        # What isn't done has no targets. [CR 702.33g, 702.174m, 702.194c]
        yes = paid(cond)
        if not yes or not t.spell:
            raise Refused("instead of which target")
        targets = then.targets
        for i in range(before, len(targets)):
            if i not in about:
                targets[i] = only_when(targets[i], yes[0], (i >= middle) == yes[1])
    t.targets, t.players = (
        targets,
        then.players if len(then.players) >= len(first.players) else first.players,
    )
    t.slots, t.used_x = max(first.slots, then.slots), first.used_x or then.used_x
    t.has_x |= first.has_x
    t.gone |= any(f.startswith(LEAVES) for f in [*done, *does])
    t.unclear |= refers(str(done)) != refers(str(does)) or "Create(" in str([done, does])
    t.made = None
    if may:
        does = [f"May(then: {listing(does)}, or_else: {listing(done)})"]
    return [f"If(cond: {is_so}, then: {listing(does)}, or_else: {listing(done)})"]


def goes_without(t: Text, whole: str) -> None:
    """Refuses to say twice what comes after both if it can be read on its own."""
    if TWICE[0]:
        raise Refused("within what is said twice")
    TWICE[0] = True
    try:
        deepcopy(t).effects(whole)
    except Refused:
        return
    finally:
        TWICE[0] = False
    raise Refused("what comes after is said once")


@rule(rf"({SAID})\. If ([^.\"\n]+?), (?:instead ({SAID})|({SAID}?) instead)(?:\. (.+))?")
def if_so_instead(t: Text, m: re.Match[str]) -> list[str]:
    if m[5]:
        goes_without(t, m[0] + ".")
    return either(t, m[1], m[2], m[3] or m[4], m[5] and m[5].rstrip(".") + "." or "")


@rule(rf"({SAID})\. ({SAID}?) instead if ([^.\"\n]+)(?:\. (.+))?")
def instead_if_so(t: Text, m: re.Match[str]) -> list[str]:
    if m[4]:
        goes_without(t, m[0] + ".")
    return either(t, m[1], m[3], m[2], m[4] and m[4].rstrip(".") + "." or "")


@more("condition", r"you cast this spell during your main phase")
def in_main_phase(t: Text, m: re.Match[str]) -> str:
    # It resolves in the phase in which it was cast. A copy wasn't cast.
    return f"AllOf([WasCast(You), {t.condition('it is your main phase')}])"


@more(
    "condition",
    r"you control (artifacts|creatures) named ([A-Z][A-Za-z' ]+?) and ([A-Z][A-Za-z' ]+)",
)
def both_named(t: Text, m: re.Match[str]) -> str:
    one = m[1].removesuffix("s")
    each = [
        t.condition(f"you control {'an' if one[0] == 'a' else 'a'} {one} named {x}")
        for x in (m[2], m[3])
    ]
    return f"AllOf([{', '.join(each)}])"


@more("condition", r"there is (an? [a-z]+ card) and (an? [a-z]+ card) in your graveyard")
def both_in_graveyard(t: Text, m: re.Match[str]) -> str:
    each = [t.condition(f"there is {x} in your graveyard") for x in m.groups()]
    return f"AllOf([{', '.join(each)}])"
