"""Static abilities, sentence by sentence: "[as long as this is so,] [this is so]".

Each kind of clause has its rule, made with `clause`: in this module, and in the others whose names
begin like this one's. What limits a clause (a condition, or "during your turn") is read here for all
of them.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from mtg_cards.parse import (
    LINES,
    MARK,
    MORE,
    Parser,
    Refused,
    Text,
    hide,
    listing,
    more,
    show,
    static_subject,
)

#: Reads a clause without its full stop, and gives abilities.
Clause = Callable[[Parser, "re.Match[str]"], "list[str]"]
CLAUSES: list[tuple[re.Pattern[str], Clause]] = []


def clause(pattern: str) -> Callable[[Clause], Clause]:
    """For a clause that is like this, beginning with a small letter unless with a name."""

    def add(f: Clause) -> Clause:
        CLAUSES.append((re.compile(pattern, re.S), f))
        return f

    return add


# ---- Conditions ----

#: Abilities that can say themselves when they apply.
CONDITIONAL = (
    "Static(", "Cant(", "CostChange(", "Replace(", "Must(", "PlayersHave(", "AttackCost(",
    "BlockCost(", "AsThoughFlash(", "ControlPlayers(",
)  # fmt: skip


def top_level(ability: str, name: str) -> bool:
    """Whether the ability itself has this part, and not something within it."""
    depth = 0
    for m in re.finditer(r'"[^"]*"|[(\[]|[)\]]|\b[a-z_]+: ', ability):
        if m[0] in "([":
            depth += 1
        elif m[0] in ")]":
            depth -= 1
        elif depth == 1 and m[0] == f"{name}: ":
            return True
    return False


def when_so(found: list[str], cond: str) -> list[str]:
    """These abilities, as long as this is so."""
    out: list[str] = []
    wrapped: list[str] = []
    for ability in found:
        if ability.startswith(CONDITIONAL) and not top_level(ability, "only_if"):
            out.append(f"{ability[:-1]}, only_if: {cond})")
        elif ability.startswith(
            (
                "Defines(",
                "MayCastFrom(",
                "CastOnlyIf(",
                "AlternativeCost(",
                "Replace(would: Enter()",
            )
        ):
            # These work where the card is cast from, too.
            raise Refused(f"as long as: {ability}")
        else:
            wrapped.append(ability)
    if wrapped:
        out.append(f"Static(what: [This], only_if: {cond}, does: [Gain({listing(wrapped)})])")
    return out


def condition(p: Parser, text: str, rest: str = "") -> str:
    """What has to be so. "It" is what the rest of the sentence begins with, if it has to be."""
    times = {
        "during your turn": "TurnOf(You)",
        "during turns other than yours": "Not(TurnOf(You))",
        "on turns other than yours": "Not(TurnOf(You))",
        "during each opponent's turn": "TurnOf(Opponents)",
        "during each of your turns": "TurnOf(You)",
        "during combat": "Combat(during: true)",
        "during each opponent's end step": "AllOf([TurnOf(Opponents), During(End)])",
        "during your end step": "AllOf([TurnOf(You), During(End)])",
        "during your main phase": "AllOf([TurnOf(You), AnyOf([During(PrecombatMain), During(PostcombatMain)])])",
    }  # fmt: skip
    if found := times.get(text[:1].lower() + text[1:]):
        return found
    t = Text(p)
    t.it = static_subject(rest)
    return t.condition(text)


#: A clause and when it applies, however that is put.
FRAMES = [
    (re.compile(r"(?:As long as|If) (?P<if>.+?), (?P<rest>.+)", re.S), ""),
    (re.compile(r"(?P<if>(?:During|On) [^,]+), (?P<rest>.+)", re.S), ""),
    (re.compile(r"(?P<rest>.+?) (?:as long as|if) (?P<if>.+)", re.S), ""),
    (re.compile(r"(?P<rest>.+?) unless (?P<if>.+)", re.S), "Not"),
    (re.compile(r"(?P<rest>.+?) (?P<if>(?:during|on) .+)", re.S), ""),
]


def framed(p: Parser, s: str) -> list[str]:
    """A clause with a condition. The comma after that can be any of them."""
    shown, quotes = hide(s)
    for pattern, negate in FRAMES:
        m = pattern.fullmatch(shown)
        if not m or MARK in m["if"]:
            continue
        ways = [(m["if"], m["rest"])]
        if m.start("rest") > m.start("if"):
            start = m.start("if")
            ways = [
                (shown[start : c.start()], shown[c.end() :])
                for c in re.finditer(", ", shown)
                if c.start() > start
            ]
        else:
            joint = shown[m.end("rest") : m.start("if")]
            ways = [
                (shown[c.end() :], shown[: c.start()])
                if joint.strip()
                else (shown[c.start() + 1 :], shown[: c.start()])
                for c in re.finditer(
                    re.escape(joint) if joint.strip() else r" (?=(?:during|on) )", shown
                )
            ]
        for cond, rest in ways:
            try:
                found = condition(p, cond, rest)
                # Said first, it is about all that follows. "A and B as long as" may be about B only.
                read = under if m.start("rest") > m.start("if") else one
                said = show(rest, list(quotes))
                try:
                    so = read(p, said)
                except Refused:
                    so = read(p, named_again(said, cond))
                if not negate:
                    return when_so(so, found)
                # "Gets +2/+2 and can't be blocked unless": only what it can't do is about that.
                kept = [x for x in so if x.startswith("Static(")]
                cant = [x for x in so if x not in kept] or so
                return [*(x for x in kept if x not in cant), *when_so(cant, f"Not({found})")]
            except Refused:
                continue
    raise Refused(f"condition of {s!r}")


def named_again(rest: str, cond: str) -> str:
    """ "As long as ~ is tapped, it has flying": "it" is what the condition is about."""
    about = re.match(
        r"(?:~|(?:enchanted|equipped) (?:creature|permanent|land|artifact))(?='s |s' | )", cond
    )
    if not about or '"' in rest.partition(" it")[2]:
        raise Refused(f"what is it: {rest!r}")
    who = about[0]
    again = re.sub(r"^it's\b|(?<=and )it's\b", f"{who} is", rest)
    again = re.sub(r"^it\b|(?<=and )it\b|(?<=damage )it(?= would\b)", who, again)
    # "As though it had haste" is about whoever that is said of.
    if again == rest or re.search(r"(?<!as though )\bit(?:'s)?\b", again):
        raise Refused(f"what is it: {rest!r}")
    return again


# ---- Clauses ----


def one(p: Parser, s: str) -> list[str]:
    """What a clause without conditions means."""
    small = s[:1].lower() + s[1:]
    failed = Refused(f"clause {s!r}")
    for pattern, f in CLAUSES:
        if m := pattern.fullmatch(small):
            try:
                return f(p, m)
            except Refused as e:
                failed = e
    try:
        return usual(p, s)
    except Refused:
        raise failed from None


def usual(p: Parser, s: str) -> list[str]:
    """What the parser itself makes of it, or a rule for whole lines."""
    try:
        return Parser.static.__wrapped__(p, s + ".")  # type: ignore[attr-defined,no-any-return]
    except Refused as e:
        line = s[:1].upper() + s[1:] + "."
        lines = [x for x in LINES if x[1].__module__.startswith(__name__)]
        for pattern, f in [*MORE["static"], *lines]:
            if f is not statics and (m := pattern.fullmatch(line)):
                try:
                    return f(p, m)
                except Refused:
                    continue
        raise e


#: What a second clause can be about without saying so again.
SUBJECT = re.compile(
    r"(~|you|your opponents|players|each player|each opponent|(?:enchanted|equipped) \w+|"
    r"(?:other )?creatures you control|creatures your opponents control) (?=can't|have|has|get|gets|may|don't|loses|lose)"
)


#: How a clause says when it applies.
LIMITED = re.compile(r"\b(?:as long as|if|unless|during)\b", re.I)


OPENING = re.compile(r"(?:As long as|If|During|On)\b")


def whole(p: Parser, s: str) -> list[str]:
    """One clause or more, which the same condition is about."""
    try:
        return one(p, s)
    except Refused:
        return several(p, s)


def under(p: Parser, s: str) -> list[str]:
    """What another condition may still be part of: "as long as A, you can't do that during your turn"."""
    try:
        return whole(p, s)
    except Refused:
        return framed(p, s)


def several(p: Parser, s: str) -> list[str]:
    """Two clauses: "your opponents can't gain life and you have no maximum hand size"."""
    shown, quotes = hide(s)
    about = SUBJECT.match(shown[:1].lower() + shown[1:])
    for m in re.finditer(r"(?:, and|,| and) ", shown):
        left, right = shown[: m.start()], shown[m.end() :]
        # Is "A and B as long as this is so" about A as well?
        if bool(LIMITED.search(left)) != bool(LIMITED.search(right)) or OPENING.match(left):
            continue
        marks = left.count(MARK)
        for after in (right, f"{about[1]} {right}" if about else None):
            if after is None:
                continue
            try:
                return [
                    *sentence(p, show(left, quotes[:marks])),
                    *sentence(p, show(after, quotes[marks:])),
                ]
            except Refused:
                continue
    raise Refused(f"clauses {s!r}")


def sentence(p: Parser, s: str) -> list[str]:
    failed = None
    for way in (one, framed, several):
        try:
            return way(p, s)
        except Refused as e:
            failed = failed or e
    assert failed
    raise failed


#: Sentences that belong to the one before them.
GOES_ON = re.compile(
    r"(?:This effect|The same is true|If you do,|If you don't,|If you cast a(?: creature)? spell this way,|If a spell cast this way|If it|If it's|As long as it's|Those|That|"
    r"It|It's|They|They're|This ability|Otherwise,|Then|Any player|You may spend|When you do,|Its) "
)


@more("static", r"(?s:.+)")
def statics(p: Parser, m: re.Match[str]) -> list[str]:
    """Every sentence by itself, unless it goes on about the one before it."""
    line = m[0]
    if "\n" in line:
        raise Refused(line)
    shown, quotes = hide(line)
    # A quotation at the end of a sentence has its full stop within it.
    shown = shown.replace(MARK + " ", MARK + "\0 ")
    parts: list[str] = []
    for part in re.split(r"(?<=[.\0]) (?=[A-Z~])", shown):
        if parts and GOES_ON.match(part):
            parts[-1] += " " + part
        else:
            parts.append(part)
    out: list[str] = []
    for part in parts:
        n = part.count(MARK)
        said = show(part.replace("\0", ""), quotes[:n])
        del quotes[:n]
        out += sentence(p, said.removesuffix("."))
    return out
