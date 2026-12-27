"""Which creatures and permanents: lists in which each has its own words ("artifact or tapped
creature"), what they did this turn, and the strongest among some."""

import re

from ..parse import COLORS, Refused, Text, all_of, listing, more, one_of, words

CONTROL = (
    r"you control|you don't control|an opponent controls|your opponents control|"
    r"that player controls|defending player controls|target player controls"
)

# ---- Lists ----

#: What is said once at the front and is about each of them: "nontoken artifact or creature".
FOR_ALL = ("nontoken", "untapped", "attacking", "blocking")


def described(t: Text, item: str) -> bool:
    first, _, rest = item.partition(" ")
    return bool(rest) and t.adjective(first.lower()) is not None


@more("filters", rf"([^.\"]+?(?:,| and| or) [^.\"]+?)( (?:{CONTROL}))?")
def each_in_its_words(t: Text, m: re.Match[str]) -> list[str]:
    """ "Artifact, enchantment, or nonbasic land": what is said of the last is about that one alone,
    and what is said of the first is about the others too, unless each has words of its own."""
    text = m[1].replace(" and/or ", " or ")
    if re.search(
        r"\b(?:with|without|that|than|other|another|card|cards|spell|spells|named)\b", text
    ):
        raise Refused(m[0])
    items = words(text)
    own = [described(t, i) for i in items]
    front: list[str] = []
    if own[0] and not any(own[1:]):
        word, _, items[0] = items[0].partition(" ")
        kinds = all(i[:1].isupper() for i in items)
        if described(t, items[0]) or not (kinds or word in FOR_ALL):
            raise Refused(f"what goes with what: {m[0]!r}")
        front = [str(t.adjective(word))]
    elif own != sorted(own) or not own[-1]:
        raise Refused(f"what goes with what: {m[0]!r}")
    # "Merfolk or Kithkin creature": there are Merfolk that aren't creatures.
    if n := re.fullmatch(r"[A-Z][\w'-]+ (creatures?|permanents?)", items[-1]):
        items = [f"{i} {n[1]}" if re.fullmatch(r"[A-Z][\w'-]+", i) else i for i in items]
    # Whose they are comes last, and is said of all of them.
    whose = t.filters("creature" + m[2])[1:] if m[2] else []
    return [one_of([all_of(t.filters(i)) for i in items]), *front, *whose]


@more("filters", r"([a-z]+)(?:, ([a-z]+),)? or ([a-z]+) ([a-z]+)(?P<rest> .+)?")
def one_of_these_words(t: Text, m: re.Match[str]) -> list[str]:
    """ "Attacking, blocking, or tapped creature"."""
    said = [t.adjective(w) for w in (m[1], m[2], m[3]) if w]
    if None in said or "Other" in said:
        raise Refused(m[0])
    return [*t.filters(m[4] + (m["rest"] or "")), one_of([str(f) for f in said])]


@more("filters", rf"({'|'.join(COLORS)}) or ({'|'.join(COLORS)}) creature or planeswalker")
def two_colors(t: Text, m: re.Match[str]) -> list[str]:
    colors = [f"Color({COLORS[m[i]]})" for i in (1, 2)]
    return [*t.filters("creature or planeswalker"), one_of(colors)]


@more("filters", r"creature with (power|toughness) (\d+) or (greater|less), ([a-z]+), or ([a-z]+)")
def creature_first(t: Text, m: re.Match[str]) -> list[str]:
    creature = all_of(t.filters(f"creature with {m[1]} {m[2]} or {m[3]}"))
    return [one_of([creature, *(all_of(t.filters(m[i])) for i in (4, 5))])]


@more("filters", rf"(.+?) that's either (.+?)( (?:{CONTROL}))?")
def either(t: Text, m: re.Match[str]) -> list[str]:
    return t.filters(f"{m[1]}{m[3] or ''} that's {m[2]}")


# ---- What they did ----

BLOCKED = "Happened(when: Blocks(what: []))"
WAS_BLOCKED = "Happened(when: BecomesBlocked(what: []))"
DID = {
    "dealt damage": "Happened(when: Damage(source: []))",
    "dealt combat damage": "Happened(when: Damage(source: [], combat_only: true))",
    "blocked": BLOCKED,
    "attacked or blocked": f"OneOf([Attacked, {BLOCKED}])",
    "blocked or was blocked": f"OneOf([{BLOCKED}, {WAS_BLOCKED}])",
    "blocked or were blocked": f"OneOf([{BLOCKED}, {WAS_BLOCKED}])",
    "was blocked": WAS_BLOCKED,
    "were blocked": WAS_BLOCKED,
    "were dealt damage": "Happened(when: Damage(source: []), to: Other)",
}


@more("filters", rf"(.+?) that ({'|'.join(DID)}) this turn(?P<rest> with .+)?")
def did_this_turn(t: Text, m: re.Match[str]) -> list[str]:
    found = t.filters(m[1] + (m["rest"] or ""))
    if "In(" in str(found):
        raise Refused("what a card did when it was a creature")
    return [*found, DID[m[2]]]


@more("filters", r"(.+?) (?:that (?:wasn't|weren't) )?dealt damage this turn")
def was_hurt(t: Text, m: re.Match[str]) -> list[str]:
    if m[1].endswith((" that", " was", " were")):
        raise Refused(m[0])
    hurt = DID["were dealt damage"]
    return [*t.filters(m[1]), f"Not({hurt})" if "n't dealt" in m[0] else hurt]


# ---- The strongest and the weakest ----

SIZE = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}
MOST = {"greatest": ("Ge", "Highest"), "highest": ("Ge", "Highest"),
        "least": ("Le", "Lowest"), "lowest": ("Le", "Lowest")}  # fmt: skip


@more(
    "filters",
    r"(.+?) with the (greatest|highest|least|lowest) (power|toughness|mana value)"
    r"(?: (?:among|of) ([^.,]+))?",
)
def most(t: Text, m: re.Match[str]) -> list[str]:
    """Those that nothing among them exceeds, which can be several."""
    what = t.filters(m[1])
    among = t.filters(m[4]) if m[4] else what
    if "Other" in str(among) + str(what) or "In(" in str(what):
        raise Refused(m[0])
    if not m[4] and "ControlledBy(Opponents)" in what:
        raise Refused(f"among whose: {m[0]!r}")
    how, which = MOST[m[2]]
    size = SIZE[m[3]]
    # It is one of those that it is compared with.
    what += [f for f in among if f not in what]
    return [*what, f"{size}({how}, {which}({size}, All({listing(among)})))"]
