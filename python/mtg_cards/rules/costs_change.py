"""What costs more or less: "[These spells] cost {1} less to cast for each [...]".

`which_spells` understands the ways to say which spells: "the red creature spells with power 4 or greater
that you cast from exile".
"""

import re
from dataclasses import dataclass, field

from ..parse import (
    COLORS,
    MANA,
    Parser,
    Refused,
    Text,
    all_of,
    line_rule,
    listing,
    more,
    one_of,
    rule,
    words,
)

ZONES = {
    "your graveyard": ["Graveyard"], "graveyards": ["Graveyard"], "a graveyard": ["Graveyard"],
    "exile": ["Exile"], "your hand": ["Hand"],
    "your graveyard or from exile": ["Graveyard", "Exile"],
    "graveyards or from exile": ["Graveyard", "Exile"],
    "exile or from your graveyard": ["Graveyard", "Exile"],
    "anywhere other than your hand": ["Graveyard", "Exile", "Library", "Command"],
    "anywhere other than their hands": ["Graveyard", "Exile", "Library", "Command"],
}  # fmt: skip
CASTERS = {
    "you cast": "You", "your opponents cast": "Opponents", "an opponent casts": "Opponents",
    "enchanted player casts": "Host(This)",
}  # fmt: skip


@dataclass
class Spells:
    """Which spells they are."""

    by: str = ""
    what: list[str] = field(default_factory=list)
    zones: list[str] = field(default_factory=list)
    #: "This turn", for what a spell or ability says.
    this_turn: bool = False
    your_turn: bool = False

    def __str__(self) -> str:
        parts = [f"cast_by: {self.by}"] if self.by else []
        parts += [f"what: {listing(self.what)}"] if self.what else []
        parts += [f"from: {listing(self.zones)}"] if self.zones else []
        return f"Spells({', '.join(parts)})"


def decapitalized(cards: Parser, p: str) -> str:
    """ "Creature", at the start of a sentence, is no name of a subtype."""
    first = re.split(r"[ ,]", p)[0]
    return p if first.removesuffix("s") in cards.subtypes else p[:1].lower() + p[1:]


def spell_kind(t: Text, p: str) -> list[str]:
    """What stands before "spells"."""
    p = decapitalized(t.cards, p)
    if p.startswith("face-down"):
        rest = p.removeprefix("face-down").strip()
        return ["FaceDown", *(t.noun(rest, card=True) if rest else [])]
    if p.startswith("legendary creature and"):
        raise Refused(p)
    return t.noun(p, card=True)


def which_spells(t: Text, p: str) -> Spells:
    """ "Creature spells you cast with power 4 or greater", "each spell you cast that's red or green"."""
    out = Spells()
    p = re.sub(r"^(?:[Ee]ach|[Aa]n?|[Aa]ll) ", "", p)
    # "Blue spells and red spells", with whatever is said of both.
    kinds = []
    while m := re.match(r"((?:(?!\bspells?\b).)*?) ?\b[Ss]pells? and (?=[^ ].*?\bspells\b)", p):
        kinds.append(m[1])
        p = p[m.end() :]
    m = re.fullmatch(r"(?:(.+?) )?[Ss]pells?((?: .+)?)", p)
    if not m or (kinds and not m[1]):
        raise Refused(f"spells {p!r}")
    if kinds:
        out.what.append(one_of([all_of(spell_kind(t, k)) for k in [*kinds, m[1]]]))
    elif m[1]:
        out.what += spell_kind(t, m[1])
    rest = m[2]
    while rest:
        rest = said_of_spells(t, out, rest[1:])
    return out


def said_of_spells(t: Text, out: Spells, p: str) -> str:
    """Take one of the things that are said of them, and return what is left."""
    for said, who in CASTERS.items():
        if re.match(rf"{said}(?= |$)", p) and not out.by:
            out.by = who
            return p.removeprefix(said)
    if m := re.match(r"this turn(?= |$)", p):
        out.this_turn = True
        return p[m.end() :]
    if m := re.match(r"during your turn$", p):
        out.your_turn = True
        return ""
    if m := re.match(r"of the chosen (type|color)(?= |$)", p):
        kind = "a creature type" if m[1] == "type" else "a color"
        if f"choose {kind}" not in t.cards.about.lower():
            raise Refused(p)
        out.what.append(f'Chosen("{m[1]}")')
        return p[m.end() :]
    if m := re.match(r"that shares? a card type with (the exiled card|~|enchanted \w+)(?= |$)", p):
        out.what.append(f"SharesCardType({t.thing(m[1])})")
        return p[m.end() :]
    if m := re.match(r"with the chosen name(?= |$)", p):
        out.what.append(chosen_name(t))
        return p[m.end() :]
    if m := re.match(r"but don't own(?= |$)", p):
        out.what.append("Not(OwnedBy(You))")
        return p[m.end() :]
    if m := re.match(r"with \{X\} in (?:its|their) mana costs?(?= |$)", p):
        out.what.append("HasX")
        return p[m.end() :]
    if m := re.match(r"with toughness greater than (?:its|their) power(?= |$)", p):
        out.what.append("TougherThanStrong")
        return p[m.end() :]
    if m := re.match(
        r"with (?:(?:mana value|power|toughness) \d+(?: or (?:less|greater))?|"
        r"[a-z]+(?: strike)?)(?= |$)",
        p,
    ):
        out.what += t.filters("permanents " + m[0])
        return p[m.end() :]
    for zone in sorted(ZONES, key=len, reverse=True):
        if re.match(rf"from {zone}(?= |$)", p) and not out.zones:
            out.zones = ZONES[zone]
            return p.removeprefix(f"from {zone}")
    if m := re.match(
        r"(?:that's|that are) ((?:(?!you cast|your opp|from |with |that ).)+)(?= |$)", p
    ):
        kinds = [
            spell_kind(t, re.sub(r"^an? ", "", x)) for x in words(m[1].replace("and/or", "or"))
        ]
        out.what.append(one_of([all_of(k) for k in kinds]))
        return p[m.end() :]
    if m := re.fullmatch(r"that targets? (.+)", p):
        out.what.append(f"Targets({listing(targeted(t, m[1]))})")
        return ""
    raise Refused(f"spells {p!r}")


def chosen_name(t: Text) -> str:
    """ "The chosen name": the only one, chosen as this entered."""
    if not re.search(
        r"\bchooses? an? (?:[a-z]+ )*(?:card )?name\b|\bhidden agenda\b", t.cards.about.lower()
    ):
        raise Refused("which name")
    return 'Chosen("name")'


def targeted(t: Text, p: str) -> list[str]:
    """What is targeted: permanents, unless it says otherwise."""
    p = re.sub(r"^(?:an?|one or more) ", "", p)
    if p == "~":
        return ["This"]
    if p == "you":
        return ["Among(You)"]
    if p == "enchanted player" or re.fullmatch(r"(?:enchanted|equipped) (?:creature|permanent)", p):
        return ["Among(Host(This))"]
    if m := re.fullmatch(r"you or (an? .+)", p):
        return [one_of(["Among(You)", all_of(targeted(t, m[1]))])]
    if m := re.fullmatch(r"(?:(.+) )?spells?", p):
        return ["In(Stack)", "Spell", *(t.noun(m[1], card=True) if m[1] else [])]
    if m := re.fullmatch(r"(attacking|tapped|untapped) or (attacking|tapped|blocking) creature", p):
        return [
            "In(Battlefield)",
            "Type(Creature)",
            f"OneOf([{m[1].title()}, {m[2].title()}])",
        ]
    if re.search(r"\b(?:player|opponent|spell|ability)\b", p):
        raise Refused(f"targeting {p!r}")
    if re.search(r"\bcards?\b", p) and "graveyard" not in p:
        # It can only be where the spell can have targets.
        if "graveyard" not in t.cards.about:
            raise Refused(f"where: {p!r}")
        p += " in a graveyard"
    f = t.filters(p)
    return f if any("In(" in x for x in f) else ["In(Battlefield)", *f]


# ---- Abilities ----

WORDS = {"Equip": "Equip", "Cycling": "Cycling", "Boast": "Boast", "Ninjutsu": "Ninjutsu"}
WORDS |= {"Power-up": "PowerUp"}


def which_abilities(t: Text, p: str) -> str:
    """ "Activated abilities of artifacts you control", "abilities you activate"."""
    out, targets = [], ""
    if m := re.fullmatch(r"(.+?) that targets? ((?:an? )?[^,]+)", p):
        p, targets = m[1], listing(targeted(t, m[2]))
    if m := re.fullmatch(
        r"(?:(Equip|Cycling|Boast|Ninjutsu|equip|cycling) )?[Aa]bilities (you|your opponents) activate"
        r"(?: of (.+?))?( that aren't mana abilities)?",
        p,
    ):
        out.append(f"activated_by: {'You' if m[2] == 'you' else 'Opponents'}")
        word, of, not_mana = m[1], m[3], bool(m[4])
    elif m := re.fullmatch(r"(?:[Aa]ctivated|(Power-up|Equip)) abilities of (.+)", p):
        word, of, not_mana = m[1], m[2], False
    elif m := re.fullmatch(r"([Ee]nchanted|[Ee]quipped) (\w+)'s activated abilities", p):
        word, of, not_mana = None, f"{m[1].lower()} {m[2]}", False
    else:
        raise Refused(f"abilities {p!r}")
    if of:
        if re.fullmatch(r"(?:enchanted|equipped) \w+", of):
            what = ["Among(Host(This))"]
        elif of == "sources with the chosen name":
            what = [chosen_name(t)]
        else:
            what = t.filters(decapitalized(t.cards, of))
        out.append(f"of: {listing(what)}")
    if not_mana:
        out.append("mana: false")
    if word:
        out.append(f"word: {WORDS[word[:1].upper() + word[1:]]}")
    if targets:
        out.append(f"targets: {targets}")
    return f"Abilities({', '.join(out)})"


# ---- How much ----


@dataclass
class Change:
    """What is said after the subject."""

    by: str = ""
    times: str = ""
    conditions: list[str] = field(default_factory=list)
    unless_mana: bool = False
    hard: bool = False
    flash: bool = False
    #: Only for players whose turn it isn't.
    others: bool = False

    def of(self, of: str) -> str:
        times = f", times: {self.times}" if self.times else ""
        only = f", only_if: {if_all(self.conditions)}" if self.conditions else ""
        return f"CostChange(of: {of}, by: {self.by}{times}{only})"


def if_all(conditions: list[str]) -> str:
    return conditions[0] if len(conditions) == 1 else f"AllOf({listing(conditions)})"


LIMITS = {
    "This effect reduces only the amount of colored mana you pay": "colored_only: true",
    "This effect can't reduce the mana in that cost to less than one mana": "leaves_one: true",
    "This effect can't reduce the mana in that ability's activation cost to less than one mana": (
        "leaves_one: true"
    ),
}


def when_cast(t: Text, p: str) -> str:
    """A condition about this spell while its cost is found out, so that it isn't cast yet."""
    if m := re.fullmatch(r"you control (an? .+) and (an? .+)", p):
        return (
            f"AllOf([{t.condition('you control ' + m[1])}, {t.condition('you control ' + m[2])}])"
        )
    if p == "you've cast another spell this turn":
        return "Compare(HowOften(when: Casts(who: You)), Ge, N(1))"
    if m := re.fullmatch(r"you've cast another (instant or sorcery) spell this turn", p):
        # It isn't cast yet while its cost is found out. [CR 601.2i]
        return f"Compare(HowOften(when: Casts(who: You, what: {listing(t.filters(m[1] + ' card', 'card'))})), Ge, N(1))"
    if m := re.fullmatch(r"(?:it|this spell) targets (an? .+)", p):
        return f"Is(This, [Targets({listing(targeted(t, m[1]))})])"
    return t.condition(p)


def how_much(t: Text, p: str, limit: str = "", own: bool = False) -> Change:
    """ "{1} less to cast for each creature you control"."""
    out = Change()
    m = re.match(rf"({MANA}|\{{X\}}) (less|more)(?: to (?:cast|activate))?(?= |,|$)", p)
    if not m:
        raise Refused(f"costs {p!r}")
    mana, rest = m[1], p[m.end() :]
    if rest.endswith(" and can't be countered"):
        out.hard, rest = True, rest.removesuffix(" and can't be countered")
    if n := re.fullmatch(r"(.*) and can be cast as though (?:it|they) had flash", rest):
        out.flash, rest = True, n[1]
    if rest.endswith(" unless they're mana abilities"):
        out.unless_mana, rest = True, rest.removesuffix(" unless they're mana abilities")
    if n := re.fullmatch(r"(.*), where X is (.+)", rest):
        if mana != "{X}":
            raise Refused(p)
        mana, rest, out.times = "{1}", n[1], t.value(n[2])
    if "X" in mana:
        raise Refused(p)
    if n := re.fullmatch(r"(.*) except during its controller's turn", rest):
        # Whoever casts it, it isn't their turn.
        out.others, rest = True, n[1]
    if n := re.fullmatch(r"(.*) during your turn", rest):
        out.conditions.append("TurnOf(You)")
        rest = n[1]
    if n := re.fullmatch(r"(.*?) (?:if|as long as) (.+)", rest):
        out.conditions.append(when_cast(t, n[2]) if own else t.condition(n[2]))
        rest = n[1]
    if n := re.fullmatch(r" for each (.+)", rest):
        if out.times or "target" in n[1]:
            raise Refused(p)
        # While the cost of this is found out, it isn't cast yet.
        t.cast_later = own
        out.times, rest = t.each(n[1]), ""
    if rest:
        raise Refused(f"costs {p!r}")
    if m[2] == "more":
        if limit:
            raise Refused(limit)
        out.by = f'More([Mana("{mana}")])'
        return out
    only = LIMITS.get(limit, "")
    if n := re.fullmatch(r"This effect reduces only the amount of (\w+) mana you pay", limit):
        kinds = {SYMBOL_COLORS.get(x) for x in re.findall(r"\{(.)\}", mana)}
        if n[1] != "colored" and {COLORS.get(n[1])} != kinds:
            raise Refused(limit)
        only = "colored_only: true"
    if bool(limit) != bool(only):
        raise Refused(limit)
    out.by = f'Less(mana: "{mana}"{", " + only if only else ""})'
    return out


SYMBOL_COLORS = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green"}
NTH = {"first": 0, "second": 1, "third": 2}


def spells_change(t: Text, subject: str, change: Change) -> list[str]:
    """The abilities for "[these spells] cost less, can't be countered, ..."."""
    nth = re.fullmatch(
        r"[Tt]he (first|second|third) (.+?) (each turn|during each of your turns)", subject
    )
    which = which_spells(t, nth[2] if nth else subject)
    if which.this_turn:
        raise Refused("for how long")
    if which.your_turn:
        change.conditions.append("TurnOf(You)")
    if nth:
        if which.by != "You" or "Targets" in str(which) or which.zones:
            raise Refused(subject)
        what = f", what: {listing(which.what)}" if which.what else ""
        times = f"HowOften(when: Casts(who: You{what}))"
        if nth[3] != "each turn":
            change.conditions.append("TurnOf(You)")
        change.conditions.append(f"Compare({times}, Eq, N({NTH[nth[1]]}))")
    if change.others:
        if which.by:
            raise Refused(subject)
        which.by = "All([Player, Not(ActivePlayer)])"
    out = [change.of(str(which))]
    if change.hard:
        if nth or which.by != "You" or which.zones or change.conditions:
            raise Refused(subject)
        f = listing(["In(Stack)", "Spell", *which.what, "ControlledBy(You)"])
        out.append(f"Cant(what: BeCountered({f}))")
    if change.flash:
        out.append(f"AsThoughFlash(of: {which}, only_if: {if_all(change.conditions)})")
        if not change.conditions:
            raise Refused(subject)
    return out


EMINENCE = (
    "~ is in the command zone or on the battlefield",
    "~ is on the battlefield or in the command zone",
)


def only_changes(found: list[str]) -> list[str]:
    if any(not x.startswith("CostChange(") for x in found):
        raise Refused("more than what it costs")
    return found


def sentence(p: Parser, s: str, limit: str = "") -> list[str]:
    before, t = [], Text(p, has_x=False)
    if m := re.fullmatch(r"[Dd]uring your turn, (.+)", s):
        before, s = ["TurnOf(You)"], m[1]
    elif m := re.fullmatch(r"[Dd]uring turns other than yours, (.+)", s):
        before, s = ["Not(TurnOf(You))"], m[1]
    elif m := re.fullmatch(r"(?:If|As long as|as long as) (.+?), ((?:(?!, ).)+ costs? \{.+)", s):
        own = Text(p, it="This")
        if m[1] in EMINENCE:  # [CR 113.6b]
            return [f"{x[:-1]}, in_command_zone: true)" for x in only_changes(sentence(p, m[2]))]
        if re.search(r"\bcommand zone\b", m[1]):
            raise Refused(s)
        before, s = [when_cast(own, m[1])], m[2]
    m = re.fullmatch(r"(.+?) costs? (\{.+)", s)
    if not m:
        raise Refused(s)
    subject = m[1]
    if subject in ("This spell", "this spell", "It also", "it also"):
        own = Text(p, it="This")
        out = []
        for part in re.split(rf" and (?={MANA} less to cast )", m[2]):
            change = how_much(own, part, limit, own=True)
            if change.hard or change.flash or change.unless_mana:
                raise Refused(s)
            change.conditions = before + change.conditions
            out.append(change.of("This"))
        return out
    change = how_much(t, m[2], limit)
    change.conditions = before + change.conditions
    if re.search(r"\b[Aa]bilities\b", subject):
        of = which_abilities(t, subject)
        if change.hard or change.flash:
            raise Refused(s)
        if change.unless_mana:
            of = of.removesuffix(")") + ("mana: false)" if of.endswith("(") else ", mana: false)")
        return [change.of(of)]
    if subject == "Activated abilities":
        return []
    if change.unless_mana:
        raise Refused(s)
    return spells_change(t, subject, change)


@line_rule(
    r"((?:.+?,? )?(?:[Ss]pells?|[Aa]bilit(?:y|ies)|sources?|graveyard|name|turns?|hand|exile)\b.* costs? \{.+ (?:less|more)\b.*)\."
)
def costs(p: Parser, m: re.Match[str]) -> list[str]:
    """Each sentence is an ability, except for one that limits the one before."""
    if "\n" in m[1] or '"' in m[1]:
        raise Refused(m[1])
    out: list[str] = []
    said = m[1].split(". ")
    while said:
        s = said.pop(0)
        limit = said.pop(0) if said and said[0].startswith("This effect ") else ""
        if s == "Activated abilities cost {2} more to activate unless they're mana abilities":
            out.append('CostChange(of: Abilities(mana: false), by: More([Mana("{2}")]))')
        else:
            out += sentence(p, s, limit)
    return out


@line_rule(
    r"As an additional cost to cast (\w+) permanent spells, you may pay 2 life\. "
    r"Those spells cost (\{.\}) less to cast if you paid life this way\. "
    r"This effect reduces only the amount of (\w+) mana you pay\."
)
def defiler(p: Parser, m: re.Match[str]) -> list[str]:
    color = COLORS.get(m[1])
    if m[1] != m[3] or SYMBOL_COLORS[m[2][1]] != color:
        raise Refused(m[0])
    kind = listing(Text(p).noun(f"{m[1]} permanent", card=True))
    less = f'Less(mana: "{m[2]}", colored_only: true)'
    return [
        f"AsCast(of: Spells(cast_by: You, what: {kind}), gain: [Gain(["
        f'OptionalCost(name: "life", cost: [Life(N(2))]), '
        f'CostChange(of: This, by: {less}, only_if: Paid("life"))])])'
    ]


@line_rule(
    r"As an additional cost to cast this spell, (?:you may )?(exile|sacrifice|tap) any number of "
    r"([^.]+?)( from your hand| from your graveyard| you control)?\. "
    r"This spell costs (\{\d+\}) less to cast for each ([a-z]+) (exiled|sacrificed|tapped) this way\."
)
def any_number_for_less(p: Parser, m: re.Match[str]) -> list[str]:
    """Which ones is announced before the total cost is found out. [CR 601.2b, 601.2f]"""
    hand = ["In(Hand)", "OwnedBy(You)", "Other"]
    how = {
        "exile": ("Exile", "exiled", " from your hand", r"(.+) cards", hand),
        "sacrifice": ("Sacrifice", "sacrificed", None, r"(.+)", []),
        "tap": ("TapUntapped", "tapped", " you control", r"untapped (.+)", ["ControlledBy(You)"]),
    }
    if m[1] == "exile" and m[3] == " from your graveyard":
        there = ["In(Graveyard)", *hand[1:]]
        how["exile"] = ("Exile", "exiled", m[3], r"(.+) cards", there)
    cost, done, where, pattern, more_of_it = how[m[1]]
    kind = re.fullmatch(pattern, m[2])
    if not kind or where != m[3] or done != m[6]:
        raise Refused(m[0])
    what = Text(p).noun(kind[1], card=cost == "Exile")
    said = words(kind[1].replace("and/or", "or"))
    kinds = {"card"} if cost == "Exile" else {re.sub(r"s$", "", w) for w in said}
    if m[5] not in kinds | {"permanent"}:
        raise Refused(m[5])
    pick = (
        f'what: {listing([*what, *more_of_it])}, count: OrMore(N(0)), early: true, slot: "{done}"'
    )
    less = f'by: Less(mana: "{m[4]}"), times: Count(PaidWith("{done}"))'
    return [f"AdditionalCost([{cost}({pick})])", f"CostChange(of: This, {less})"]


@line_rule(r"For each \{([WUBRG])\} in a cost, you may pay 2 life rather than pay that mana\.")
def life_for_mana(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"LifeFor([{SYMBOL_COLORS[m[1]]}])"]


# ---- For a time ----


def once(t: Text, mana: str, value: str | None) -> tuple[list[str], str, str]:
    """An amount that is worked out as this resolves: what to do first, the mana, and how often."""
    if (mana == "{X}") != bool(value) or ("X" in mana and mana != "{X}"):
        raise Refused(f"which X: {mana}")
    if not value:
        return [], mana, ""
    n = t.value(value.removesuffix(" as this ability resolves"))
    return [f'Remember(slot: "x", value: {n})'], "{1}", ', times: Stored("x")'


@rule(
    r"the next (.+?spell|spell) you cast this turn costs "
    rf"({MANA}) less to cast(?:, where X is (.+)| for each (.+))?"
)
def next_spell(t: Text, m: re.Match[str]) -> list[str]:
    which = which_spells(Text(t.cards), m[1])
    if m[4]:
        first, mana, times = (
            [f'Remember(slot: "x", value: {t.each(m[4])})'],
            m[2],
            ', times: Stored("x")',
        )
        if "X" in mana:
            raise Refused(m[0])
    else:
        first, mana, times = once(t, m[2], m[3])
    what = f"what: {listing(which.what)}, " if which.what else ""
    change = f'CostChange(of: Next(), by: Less(mana: "{mana}"){times})'
    return [*first, f"NextSpell({what}rules: [{change}])"]


@rule(
    rf"(until your next turn, )?(.*?spells? .+?) costs? ({MANA}) (less|more) to cast"
    r"(?: (until your next turn|until end of turn|this turn))?(?:, where X is (.+))?"
)
def for_a_time(t: Text, m: re.Match[str]) -> list[str]:
    which = which_spells(Text(t.cards), m[2])
    said = sum(map(bool, (m[1], m[5], which.this_turn)))
    if said != 1 or which.your_turn or "This" in str(which):
        raise Refused("for how long")
    first, mana, times = once(t, m[3], m[6])
    until = ", until: NextTurn(You)" if m[1] or m[5] == "until your next turn" else ""
    by = f'Less(mana: "{mana}")' if m[4] == "less" else f'More([Mana("{mana}")])'
    return [*first, f"Rules(rules: [CostChange(of: {which}, by: {by}{times})]{until})"]


# ---- Numbers that are used for this ----


@more(
    "each", r"(other )?((?:.+ )?spell) (you've|an opponent has|your opponents have) cast this turn"
)
@more("each", r"(other )((?:.+ )?spell)( )cast this turn")
def spells_this_turn(t: Text, m: re.Match[str]) -> str:
    who = {"you've": "You", " ": "Players"}.get(m[3], "Opponents")
    if m[1] and (t.it != "This" or not t.cast_later):
        # A permanent isn't the spell that it was, so it would count itself.
        raise Refused("other than which")
    which = which_spells(Text(t.cards), m[2])
    what = f", what: {listing(which.what)}" if which.what else ""
    return f"HowOften(when: Casts(who: {who}{what}))"


@more("each", r"(.+) sacrificed this turn")
def sacrificed_this_turn(t: Text, m: re.Match[str]) -> str:
    return f"HowOften(when: Sacrifices(who: Players, what: {listing(t.filters(m[1]))}))"


@more("each", r"(.+) you've sacrificed this turn")
def you_sacrificed(t: Text, m: re.Match[str]) -> str:
    if m[1].startswith("other"):
        raise Refused(m[0])
    return f"HowOften(when: Sacrifices(who: You, what: {listing(t.filters(m[1]))}))"


@more("each", r"1 life (you gained|you lost|your opponents have lost) this turn")
def life_this_turn(t: Text, m: re.Match[str]) -> str:
    if m[1] == "you gained":
        return "HowMuch(when: GainsLife(who: You))"
    return f"LifeLost({'You' if m[1] == 'you lost' else 'Opponents'})"


@more("each", r"card (you've|your opponents have) drawn this turn")
def drawn_this_turn(t: Text, m: re.Match[str]) -> str:
    return f"HowOften(when: Draws(who: {'You' if m[1].startswith('you') and m[1][3] != 'r' else 'Opponents'}))"


@more("each", r"opponent who was dealt damage this turn")
def damaged_opponents(t: Text, m: re.Match[str]) -> str:
    return "Count(All([Opponent, Happened(when: Damage(source: []), to: Other)]))"
