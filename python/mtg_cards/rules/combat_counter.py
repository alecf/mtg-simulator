"""Countering spells and abilities, and what can't be countered. [CR 701.6]

`on_stack` reads what is said of something on the stack: "noncreature spell with mana value 3 or
less that targets a creature you control", "activated ability, triggered ability, or legendary
spell".
"""

from __future__ import annotations

import re

from ..parse import MANA, Parser, Refused, Text, all_of, listing, more, one_of, rule
from .combat import either_quality

ANY_OF_THEM = "spell, activated ability, or triggered ability"
WHOSE = {
    "you control": ["ControlledBy(You)"], "you don't control": ["Not(ControlledBy(You))"],
    "an opponent controls": ["ControlledBy(Opponents)"],
    "your opponents control": ["ControlledBy(Opponents)"],
}  # fmt: skip


def singular(p: str) -> str:
    return re.sub(r"\bspells\b", "spell", re.sub(r"\babilities\b", "ability", p))


def what_kind(t: Text, p: str) -> list[str]:
    """ "Creature spell", "spell or ability", "activated or triggered ability", in one filter."""
    p = singular(p)
    if p in ("spell or ability", "spell and ability", ANY_OF_THEM):
        return []
    if p == "ability" or p == "activated or triggered ability":
        return ["OneOf([ActivatedAbility, TriggeredAbility])"]
    if p == "activated ability":
        return ["ActivatedAbility"]
    if p == "triggered ability":
        return ["TriggeredAbility"]
    if p == "spell":
        return ["Spell"]
    parts = re.split(r", or |, | or ", p)
    if len(parts) > 1 and all(re.search(r"\b(?:spell|ability)$", x) for x in parts):
        return [one_of([all_of(what_kind(t, x)) for x in parts])]
    if m := re.fullmatch(r"([^.]+) spell", p):
        if re.search(r"\b(?:spell|ability|another|other|that|tapped|untapped|attacking)\b", m[1]):
            raise Refused(f"spell {p!r}")
        words_ = re.sub(r",? and ", " or ", m[1])
        try:
            return ["Spell", *t.noun(words_, card=True)]
        except Refused:
            return ["Spell", *either_quality(t, words_)]
    raise Refused(f"on the stack: {p!r}")


def aimed_at(t: Text, p: str) -> str:
    """What a spell targets, as filters for that."""
    out = []
    for part in re.split(r" or (?=an? |you\b|~)|(?<=you) or (?=~)", p):
        if part == "you":
            out.append("Among(You)")
        elif part == "~":
            out.append("This")
        elif part == "a player":
            out.append("Player")
        elif m := re.fullmatch(r"(?:an?|one or more) (.+)", part):
            f = t.filters(m[1])
            out.append(all_of(f if any("In(" in x for x in f) else ["In(Battlefield)", *f]))
        else:
            raise Refused(f"targets {p!r}")
    return listing([one_of(out)]) if len(out) > 1 else f"[{out[0]}]"


def on_stack(t: Text, p: str) -> list[str]:
    """What a spell or ability is, with all that is said about it."""
    ends: list[str] = []
    if m := re.fullmatch(r"(.+?) that targets? (only )?(.+)", p):
        p = m[1]
        ends.append(f"Targets{'Only' if m[2] else ''}({aimed_at(t, m[3])})")
    while True:
        if m := re.fullmatch(rf"(.+?) ({'|'.join(WHOSE)})", p):
            ends += WHOSE[m[2]]
        elif m := re.fullmatch(r"(.+?) with mana value (\d+|X)(?: or (less|greater))?", p):
            n = t.x() if m[2] == "X" else f"N({m[2]})"
            ends.append(f"ManaValue({ {'less': 'Le', 'greater': 'Ge', None: 'Eq'}[m[3]] }, {n})")
        elif m := re.fullmatch(
            r"(.+?) with mana value (less than or equal to|greater than|equal to|less than) (.+)", p
        ):
            signs = {"less than or equal to": "Le", "greater than": "Gt", "equal to": "Eq"}
            ends.append(f"ManaValue({signs.get(m[2], 'Lt')}, {t.value(m[3])})")
        elif m := re.fullmatch(r"(.+?) with power or toughness (\d+) or (less|greater)", p):
            how = "Le" if m[3] == "less" else "Ge"
            ends.append(f"OneOf([Power({how}, N({m[2]})), Toughness({how}, N({m[2]}))])")
        elif m := re.fullmatch(r"(.+?) with (power|toughness) (\d+) or (less|greater)", p):
            how = "Le" if m[4] == "less" else "Ge"
            ends.append(f"{m[2].title()}({how}, N({m[3]}))")
        elif m := re.fullmatch(r"(.+? abilit(?:y|ies)) from an? (.+?) source", p):
            source = (
                t.filters(m[2]) if m[2] in ("artifact", "creature") else t.noun(m[2], card=True)
            )
            ends.append(f"SourceIs({listing(source)})")
        elif m := re.fullmatch(r"(.+?) with \{X\} in its mana cost", p):
            ends.append("HasX")
        elif m := re.fullmatch(r"(.+?) with a single target", p):
            ends.append("TargetCount(Eq, 1)")
        elif m := re.fullmatch(r"(.+?) that wasn't cast from its owner's hand", p):
            ends.append("Not(CastFrom(Hand))")
        elif m := re.fullmatch(r"(.+?) cast from a graveyard", p):
            ends.append("CastFrom(Graveyard)")
        elif m := re.fullmatch(r"(.+?) with the chosen name", p):
            ends.append(t.filters("creature with the chosen name")[-1])
        else:
            break
        p = m[1]
    kind = what_kind(t, p)
    if "spell" not in p and re.search(r"ManaValue|Power|Toughness|HasX|CastFrom", str(ends)):
        raise Refused(f"no ability has that: {p!r}")
    return ["In(Stack)", *kind, *ends]


@more("target", r"(up to one )?target (.*\b(?:spell|ability)\b.*)")
def one_on_stack(t: Text, m: re.Match[str]) -> str:
    what = on_stack(t, m[2])
    t.targets.append(f"(what: {listing(what)}{', min: N(0)' if m[1] else ''})")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


# ---- Countering ----


def that_one(t: Text, p: str) -> str:
    """ "That spell", "it", "that spell or ability", of what is on the stack."""
    here = [i for i, x in enumerate(t.targets) if "In(Stack)" in x]
    if here:
        if len(here) > 1 or "max" in t.targets[here[0]] or p == "it" and len(t.targets) > 1:
            raise Refused(f"which one is {p!r}")
        return f"Target({here[0]})"
    if t.when.startswith("Targeted(") and p != "it" and p != "that spell":
        return "TriggeringOther"
    if t.when.startswith("Targeted(") and p == "that spell" and "Spell" in t.when:
        return "TriggeringOther"
    if t.when.startswith("Casts(") and p in ("it", "that spell") and not t.targets:
        return "Triggering"
    raise Refused(f"which one is {p!r}")


THAT = r"it|that (?:spell or ability|spell|ability)|the spell"


@rule(rf"counter ((?:up to one )?target [^.]+|{THAT})")
def counter(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:unless|if|where|instead|for each)\b", m[1]):
        raise Refused(m[0])
    if "target " in m[1]:
        what = t.target(m[1])
        if "In(Stack)" not in t.targets[-1]:
            raise Refused(m[0])
        return [f"Counter({what})"]
    return [f"Counter({that_one(t, m[1])})"]


@rule(r"counter all (?:(other) )?(spells|abilities|spells and abilities)( your opponents control)?")
def counter_all(t: Text, m: re.Match[str]) -> list[str]:
    what = on_stack(t, m[2] + (m[3] or ""))
    if m[1]:
        what.append("Other")
    elif t.spell and "spells" in m[2] and not m[3]:
        raise Refused("itself?")
    return [f"Counter(All({listing(what)}))"]


def price(t: Text, p: str) -> list[str]:
    """What somebody has to pay: "pays {1} for each creature you control", "discards a card"."""
    if paid := re.fullmatch(r"pays (.+)", p):
        c: str = paid[1]
        if m := re.fullmatch(r"twice \{X\}", c):
            return [f"Generic(Times(2, {t.x()}))"]
        if m := re.fullmatch(r"\{(\d+)\} plus an additional \{(\d+)\} for each (.+)", c):
            each = t.each(m[3])
            each = each if m[2] == "1" else f"Times({m[2]}, {each})"
            return [f"Generic(Sum([N({m[1]}), {each}]))"]
        if m := re.fullmatch(r"\{(\d+)\} for each (.+)", c):
            each = t.each(m[2])
            return [f"Generic({each})" if m[1] == "1" else f"Generic(Times({m[1]}, {each}))"]
        if m := re.fullmatch(r"\{X\}, where X is ([^.]+)", c):
            return [f"Generic({t.value(m[1])})"]
        if re.fullmatch(MANA, c):
            if "{X}" in c:
                t.x()
            return [f'Mana("{c}")']
        if m := re.fullmatch(r"(\d+|X) life", c):
            return [f"Life({t.amount(m[1])})"]
        raise Refused(f"price {p!r}")
    if p == "discards a card":
        return ["Discard(what: [])"]
    if m := re.fullmatch(r"discards (two|three) cards", p):
        return [f"Discard(what: [], count: {t.amount(m[1])})"]
    raise Refused(f"price {p!r}")


@rule(
    rf"counter (target [^.]+?|{THAT}) unless (?:its controller|that player|that (?:spell|ability)'s controller) ([^.]+?)"
    r"(?:\. If they do, ([^.]+))?"
)
def counter_unless(t: Text, m: re.Match[str]) -> list[str]:
    if " instead" in m[2]:
        raise Refused(m[0])
    what = t.target(m[1]) if m[1].startswith("target ") else that_one(t, m[1])
    if m[1].startswith("target ") and "In(Stack)" not in t.targets[-1]:
        raise Refused(m[0])
    cost = price(t, m[2])
    then = f"then: {listing(t.clause(m[3]))}, " if m[3] else ""
    return [
        f"MayPay(who: Controller({what}), cost: {listing(cost)}, {then}or_else: [Counter({what})])"
    ]


@rule(r"(?:for|For) each (spell and ability|spell|ability) your opponents control, counter it unless "
      r"its controller ([^.]+)")  # fmt: skip
def counter_each(t: Text, m: re.Match[str]) -> list[str]:
    what = listing(on_stack(t, m[1] + " your opponents control"))
    slot, who, not_paid = t.new_slot(), t.new_slot(), t.new_slot()
    cost = listing(price(t, m[2]))
    one, all_ = f'Slot("{slot}")', f'Slot("{not_paid}")'
    # The next opponent in turn order pays for what they choose, then the others do, and then
    # all that wasn't paid for is countered at the same time. [CR 101.4, 608.2f]
    return [
        f'ForEach(what: Opponents, slot: "{who}", do: [ForEach(what: Those(All({what}), [ControlledBy(Slot("{who}"))]), '
        f'slot: "{slot}", do: [MayPay(who: Slot("{who}"), cost: {cost}, '
        f'or_else: [Note(what: Each([{all_}, {one}]), slot: "{not_paid}")])])])',
        f"Counter({all_})",
    ]


@rule(r"counter (target [^.]+?|that spell|it) if (it's|it is|its|it has|it was) ([^.]+)")
def counter_if(t: Text, m: re.Match[str]) -> list[str]:
    what = t.target(m[1]) if m[1].startswith("target ") else that_one(t, m[1])
    if m[2] in ("it's", "it is"):
        colors = t.noun(m[3], card=True)
        if not re.fullmatch(r"Color\(\w+\)|Colorless|Multicolored", colors[0]):
            raise Refused(m[0])
        cond = f"Is({what}, {listing(colors)})"
    elif m[2] == "its" and (v := re.fullmatch(r"mana value is (X|\d+)", m[3])):
        cond = f"Is({what}, [ManaValue(Eq, {t.x() if v[1] == 'X' else f'N({v[1]})'})])"
    else:
        raise Refused(m[0])
    return [f"If(cond: {cond}, then: [Counter({what})])"]


WHERE = {
    "exile it": "to: Exile", "exile that card": "to: Exile",
    "put it on top of its owner's library": "to: Library",
    "put it on the bottom of its owner's library": "to: Library, bottom: true",
    "put it into its owner's hand": "to: Hand",
    "put that card onto the battlefield under your control": "to: Battlefield, under: You",
    "put it onto the battlefield under your control": "to: Battlefield, under: You",
}  # fmt: skip


@rule(
    r"((?s:.+))\. If (that spell|the spell|an? [^.,]+ spell) is countered this way, "
    rf"({'|'.join(WHERE)}) instead of (?:putting (?:it|that card) )?into (?:its owner's|that player's) graveyard"
)
def countered_to(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(m[1])
    text = listing(found)
    [*all_] = re.finditer(r"\bCounter\((Target\(\d+\)|Triggering|TriggeringOther)\)", text)
    if len(all_) != 1:
        raise Refused(m[0])
    what = all_[0][1]
    new = f"CounterTo(what: {what}, {WHERE[m[3]]})"
    if m[2] not in ("that spell", "the spell"):
        kind = [x for x in on_stack(t, m[2].partition(" ")[2]) if x not in ("In(Stack)", "Spell")]
        new = f"If(cond: Is({what}, {listing(kind)}), then: [{new}], or_else: [Counter({what})])"
    return [f.replace(all_[0][0], new) for f in found]


# ---- What can't be ----


def safe(what: list[str]) -> str:
    return f"Cant(what: BeCountered({listing(what)}))"


@more("static", r"([^.\"]+?(?:[Ss]pells?|abilities)\b[^.\"]*?) can't be countered\.")
def never_countered(p: Parser, m: re.Match[str]) -> list[str]:
    s = m[1]
    if re.search(r"\b(?:cast|activate|next|that|this|target|turn|if|and can't)\b", s):
        raise Refused(m[0])
    t = Text(p, it="This")
    # Names of types begin with a small letter within a sentence.
    for form in (s, s[:1].lower() + s[1:]):
        try:
            return [safe(on_stack(t, form))]
        except Refused as e:
            failed = e
    raise failed


@rule(r"([^.\"]*\bspells?|[^.\"]*\babilities)( you control| you cast)?( this turn)? can't be countered"
      r"(?: by ([^.\"]+ spells))?( this turn)?")  # fmt: skip
def not_countered_now(t: Text, m: re.Match[str]) -> list[str]:
    if not (m[3] or m[5]) or m[4] or m[3] and m[2] != " you cast":
        raise Refused(m[0])
    if re.search(r"\b(?:next|that|this|target)\b", m[1]):
        raise Refused(m[0])
    what = on_stack(t, m[1] + (" you control" if m[2] else ""))
    if m[2] == " you cast":
        # A copy wasn't cast.
        what.append("Not(SpellCopy)")
    return [f"Rules(rules: [{safe(what)}])"]


@rule(r"the next (?:(.+) )?spell you cast this turn can't be countered")
def next_is_safe(t: Text, m: re.Match[str]) -> list[str]:
    what = [f for f in what_kind(t, f"{m[1]} spell") if f != "Spell"] if m[1] else []
    kind = f"what: {listing(what)}, " if what else ""
    return [f'NextSpell({kind}rules: [Cant(what: BeCountered([Among(Slot("it"))]))])']


@rule(r"(target spell|that spell|it) can't be countered")
def that_is_safe(t: Text, m: re.Match[str]) -> list[str]:
    what = t.target(m[1]) if m[1].startswith("target") else that_one(t, m[1])
    return [f"Rules(rules: [{safe([f'Among({what})'])}], until: Forever)"]
