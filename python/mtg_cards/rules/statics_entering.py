"""How something enters: what is chosen or paid as it does, tapped, with counters, or as a copy.
[CR 614.1c, 614.1d, 614.12]"""

from __future__ import annotations

import re

from mtg_cards.parse import (
    COLORS,
    COUNTERS,
    NUM,
    Parser,
    Refused,
    Text,
    abilities_in,
    being,
    hide,
    line_rule,
    listing,
    more,
    number,
    show,
    those,
    words,
)

from .statics_values import CARD_TYPE, CARD_TYPES

ENTERS = "Replace(would: Enter(), {}does: {})"


def first(*effects: str) -> str:
    """What is done before it enters. [CR 614.12a]"""
    return f"First({listing(effects)})"


# ---- What is chosen ----

COLORED = "|".join(COLORS)
#: What a card name can be the name of.
NAMES = {
    "card name": "",
    "nonland card name": "Not(Type(Land))",
    "noncreature, nonland card name": "Not(Type(Creature)), Not(Type(Land))",
    "creature card name": "Type(Creature)",
    "artifact card name": "Type(Artifact)",
    "nonbasic land card name": "Type(Land), Not(Supertype(Basic))",
    "card name other than a basic land card name": "Not(AllOf([Type(Land), Supertype(Basic)]))",
}
KINDS = {
    "a creature type": "CreatureType",
    "a land type": "LandType",
    "a basic land type": "BasicLandType",
}


def choice(p: Parser, what: str) -> list[str]:
    """Makes it, and remembers it for the other abilities. [CR 607.2d]"""

    def word(slot: str, words_: str) -> list[str]:
        return [f'ChooseWord(from: {words_}, slot: "{slot}")', f'Link("{slot}")']

    if what == "a color":
        return word("color", "Any(Color)")
    if m := re.fullmatch(rf"a color other than ({COLORED})", what):
        rest = [f"Color({c})" for name, c in COLORS.items() if name != m[1]]
        return word("color", f"These({listing(rest)})")
    if m := re.fullmatch(rf"({COLORED}) or ({COLORED})", what):
        return word("color", f"These([Color({COLORS[m[1]]}), Color({COLORS[m[2]]})])")
    if what in KINDS:
        return word("type", f"Any({KINDS[what]})")
    if re.fullmatch(CARD_TYPES, what):
        if what == "a card type":
            return word("type", "Any(CardType)")
        named = {w.title() for w in re.findall(rf"\b{CARD_TYPE}\b", what)}
        every = ("Artifact", "Battle", "Creature", "Enchantment", "Instant", "Kindred", "Land", "Planeswalker", "Sorcery")  # fmt: skip
        kept_ = [k for k in every if (k in named) != ("other than" in what)]
        return word("type", f"These({listing(f'CardType({k})' for k in kept_)})")
    name = re.sub(r"^an? ", "", what)
    if name in NAMES and name != what:
        return word("name", f"CardNames({listing([NAMES[name]] if NAMES[name] else [])})")
    if what in ("an opponent", "a player"):
        who = "Opponent" if "opponent" in what else "Player"
        return [f'Choose(from: [{who}], slot: "player")', 'Link("player")']
    if re.fullmatch(r"[A-Z]\w+(?:, [A-Z]\w+)*,? or [A-Z]\w+", what):
        kinds = [Text(p).subtype(w) for w in words(what)]
        return word("type", f"These({listing(kinds)})")
    if m := re.fullmatch(r"(\d+), (\d+), or (\d+) at random", what):
        low, middle, high = map(int, m.groups())
        if middle != low + 1 or high != low + 2:
            raise Refused(what)
        return [
            f'ChooseNumber(min: {low}, max: N({high}), random: true, slot: "number")',
            'Link("number")',
        ]
    if what == "odd or even":
        return word("parity", 'Named(["odd", "even"])')
    if what == "another creature you control":
        these = "[Type(Creature), Other, ControlledBy(You)]"
        return [f'Choose(from: {these}, slot: "creature")', 'Link("creature")']
    if m := re.fullmatch(r"a number between (\d+) and (\d+)", what):
        return [f'ChooseNumber(min: {m[1]}, max: N({m[2]}), slot: "number")', 'Link("number")']
    raise Refused(f"choice {what!r}")


AS_ENTERS = r"(~ enters tapped\. )?As (?:~|it) enters, "


@line_rule(AS_ENTERS + r"(you may )?choose ([^.•]+)\.(?: ([^•]+))?")
def chooses(p: Parser, m: re.Match[str]) -> list[str]:
    if m[2]:
        raise Refused(m[0])
    effects: list[str] = []
    try:
        effects += choice(p, m[3])
    except Refused:
        one, both, other = m[3].partition(" and ")
        if not both:
            raise
        effects += choice(p, one) + choice(p, other)
    out = []
    if m[4]:
        rest = re.sub(r"^Then ", "", m[4])
        if n := re.fullmatch(PAYS_LIFE, rest):
            effects += life_or_tapped(n[1])
        else:
            out = p.static(rest)
    tapped = ["Tapped"] if m[1] else []
    return [ENTERS.format("", listing([*tapped, first(*effects)])), *out]


@line_rule(r"As ~ enters, choose ([A-Z][\w-]*) or ([A-Z][\w-]*)\.((?:\n• [^\n]+)+)")
def anchors(p: Parser, m: re.Match[str]) -> list[str]:
    """Each word stands for the ability after it. [CR 614.12c]"""
    options = [o.partition(" — ") for o in m[3].strip().removeprefix("• ").split("\n• ")]
    if [o[0] for o in options] != [m[1], m[2]]:
        raise Refused(m[0])
    out = [
        ENTERS.format(
            "",
            listing(
                [
                    first(
                        f'ChooseWord(from: Named(["{m[1]}", "{m[2]}"]), slot: "word")',
                        'Link("word")',
                    )
                ]
            ),  # fmt: skip
        )
    ]
    for word, _, text in options:
        has = p.inner(text)
        if not has or any(h.startswith("Replace(would: Enter()") for h in has):
            raise Refused(m[0])
        out.append(f'Static(what: [This], only_if: Chose("word", "{word}"), does: [Gain({listing(has)})])')  # fmt: skip
    return out


@line_rule(r"As ~ enters( or is turned face up)?, it becomes your choice of (.+)\.")
def one_of_forms(p: Parser, m: re.Match[str]) -> list[str]:
    """One of several sizes, with an ability perhaps. [CR 208.2b]"""
    text = m[2]
    more_types = " in addition to its other types"
    kept = text.endswith(more_types)
    forms = re.split(r",? or (?=an? |\d)|, (?=an? )", text.removesuffix(more_types))
    names = [re.sub(r"^an? ", "", f) for f in forms]
    if len(forms) < 2:
        raise Refused(m[0])
    effects = [f'ChooseWord(from: Named({listing(f'"{n}"' for n in names)}), slot: "form")']
    for name in names:
        if n := re.fullmatch(r"(\d+)/(\d+)", name):
            does = [f"Base(power: N({n[1]}), toughness: N({n[2]}))"]
        else:
            t = Text(p)
            does = being(t, f"a {name}{more_types if kept else ''}", False, t.amount)
            # It is a creature as it is, and it has the types that it has.
            does = [d for d in does if not d.startswith("CardTypes(")]
        if not any(d.startswith("Base(") for d in does):
            raise Refused(m[0])
        effects.append(
            f'If(cond: Chose("form", "{name}"), then: [Change([Being({listing(does)})])])'
        )
    ways = ["Enter", *(["TurnFaceUp"] if m[1] else [])]
    return [f"Replace(would: {w}(), does: [{first(*effects)}])" for w in ways]


# ---- What is done, or it is tapped ----

PAYS_LIFE = r"you may pay (\d+) life\. If you don't, it enters tapped"


def life_or_tapped(n: str) -> list[str]:
    return [f"MayPay(cost: [Life(N({n}))], or_else: [Change([Tapped])])"]


@line_rule(rf"As ~ enters, {PAYS_LIFE}\.")
def pays_life(p: Parser, m: re.Match[str]) -> list[str]:
    return [ENTERS.format("", listing([first(*life_or_tapped(m[1]))]))]


@line_rule(
    r"As ~ enters, you may (reveal|behold) an? (.+?)( card from your hand)?\. "
    r"(?:If you don't, ~ enters tapped"
    r"|~ enters tapped unless you revealed an? (.+) card this way or you control an? (.+))\."
)
def shows_or_tapped(p: Parser, m: re.Match[str]) -> list[str]:
    if (m[1] == "reveal") != bool(m[3]) or m[4] and not m[4] == m[5] == m[2]:
        raise Refused(m[0])
    t = Text(p)
    what = t.noun(m[2], card=m[1] == "reveal")
    where = ["In(Hand)", "OwnedBy(You)"] if m[1] == "reveal" else []
    tapped = "Change([Tapped])"
    if m[4]:
        there = listing([*t.noun(m[5]), "ControlledBy(You)"])
        tapped = f"If(cond: Not(Exists({there})), then: [{tapped}])"
    pay = f"{m[1].title()}(what: {listing([*what, *where])})"
    return [ENTERS.format("", listing([first(f"MayPay(cost: [{pay}], or_else: [{tapped}])")]))]


@line_rule(r"~ enters under the control of an opponent of your choice\.")
def under_an_opponent(p: Parser, m: re.Match[str]) -> list[str]:
    chosen = 'Choose(from: [Opponent], slot: "opponent")'
    return [ENTERS.format("", listing([first(chosen, 'Change([Under(Slot("opponent"))])')]))]


# ---- With counters ----

ON = r" on (?:it|them|~)"
KIND = rf"(?:{COUNTERS}|first strike|double strike)"


def with_counters(t: Text, text: str) -> list[str]:
    """What "two +1/+1 counters and a lifelink counter on it" is."""
    if m := re.fullmatch(rf"your choice of (.+?)(?: counter)?{ON}(?: from among (.+))?", text):
        return [some_counter(m[1], m[2])]
    if m := re.fullmatch(r"(.+?), where X is (.+)", text):
        return each_counter(t, m[1], t.value(m[2]))
    return each_counter(t, text, None)


def some_counter(text: str, among: str | None) -> str:
    """ "Your choice of a flying counter or a first strike counter"."""
    if among:
        if text != "two different counters":
            raise Refused(text)
        kinds = words(among)
        picks = [f"{a} and {b}" for i, a in enumerate(kinds) for b in kinds[i + 1 :]]
    else:
        kinds = [re.sub(r"^an? | counter$", "", re.sub(r"^an? ", "", w)) for w in words(text)]
        picks = kinds
    if len(kinds) < 2 or not all(re.fullmatch(KIND, k) for k in kinds):
        raise Refused(f"counters {text!r}")
    named = listing(f'"{x}"' for x in picks)
    out = [f'ChooseWord(from: Named({named}), slot: "counter")']
    for x in picks:
        each = listing(f'Counters(kind: "{k}")' for k in x.split(" and "))
        out.append(f'If(cond: Chose("counter", "{x}"), then: [Change({each})])')
    return first(*out)


def each_counter(t: Text, text: str, x: str | None) -> list[str]:
    m = re.fullmatch(rf"(.+?){ON}((?: for each | equal to | plus ).+)?", text)
    if not m:
        raise Refused(f"counters {text!r}")
    parts, tail = re.split(r", and | and |, ", m[1]), m[2] or ""
    if n := re.fullmatch(rf" plus (an additional {KIND} counter{ON} for each .+)", tail):
        return [*each_counter(t, m[1] + " on it", x), *each_counter(t, n[1], x)]
    if " and an " in tail or " and a " in tail:
        one, _, other = tail.partition(" and a")
        return [*each_counter(t, m[1] + " on it" + one, x), *each_counter(t, "a" + other, x)]
    if tail and len(parts) > 1:
        raise Refused(f"counters {text!r}")
    out = []
    for part in parts:
        n = re.fullmatch(
            rf"(?:(a number of)|(an additional)|(?:(an additional|twice) )?({NUM}))"
            rf"(?: additional)? ({KIND}) counters?",
            part,
        )
        if not n:
            raise Refused(f"counters {part!r}")
        if n[1]:
            if not tail.startswith(" equal to "):
                raise Refused(f"counters {text!r}")
            many = t.value(tail.removeprefix(" equal to "))
        else:
            many = "N(1)" if n[2] else number(n[4])
            if many == "X":
                many = x or t.x()
            if n[3] == "twice":
                many = f"Times(2, {many})"
            if tail.startswith(" for each "):
                each = t.each(tail.removeprefix(" for each "))
                many = each if many == "N(1)" else f"Times({constant(many)}, {each})"
            elif tail:
                raise Refused(f"counters {text!r}")
        c = "" if many == "N(1)" else f", count: {many}"
        out.append(f'Counters(kind: "{n[5]}"{c})')
    return out


def constant(n: str) -> str:
    m = re.fullmatch(r"N\((\d+)\)", n)
    if not m:
        raise Refused("so many for each")
    return m[1]


@more("each", r"color of mana spent to cast (?:it|~|this spell)")
def colors_spent(t: Text, m: re.Match[str]) -> str:
    return "ColorsSpent"


@more("each", r"mana spent to cast (?:it|~)")
@more("value", r"the amount of mana spent to cast (?:it|~)")
def mana_spent(t: Text, m: re.Match[str]) -> str:
    return "SpentOn(This)"


@more("each", r"creature that convoked it")
def convoked(t: Text, m: re.Match[str]) -> str:
    return 'Count(PaidWith("Convoke"))'


@more("each", r"time you've cast (?:a|your) commander from the command zone this game")
def commander_casts(t: Text, m: re.Match[str]) -> str:
    return "CommanderCasts"


@more("each", r"(\+1/\+1) counter among (.+)")
def counters_among(t: Text, m: re.Match[str]) -> str:
    return f'Counters("{m[1]}", All({listing(t.filters(m[2]))}))'


@more("condition", r"you cast it(?: from your (hand|graveyard))?")
def cast_from(t: Text, m: re.Match[str]) -> str:
    if t.it != "This" and "~" not in t.cards.about:
        raise Refused(m[0])
    cast = f"WasCast({t.thing('it')})"
    return f"AllOf([{cast}, WasCastFrom({m[1].title()})])" if m[1] else cast


@more("condition", r"you didn't cast it(?: from your (hand))?")
def not_cast_from(t: Text, m: re.Match[str]) -> str:
    return f"Not({t.condition(m[0].replace("didn't cast", 'cast'))})"


#: What enters how, with an "if" before or after it.
ENTERING = (
    r"(?!When)(?:If ([^,]+), )?([^\".]+?) (?:enters?|enter the battlefield)"
    r"( tapped| untapped)?(?: and)?(?: with ([^\".]+?))?(?: (if|unless) ([^\"]+?))?\."
)


@line_rule(ENTERING)
def enters(p: Parser, m: re.Match[str]) -> list[str]:
    who = m[2][:1].lower() + m[2][1:] if m[2][0] != "~" else m[2]
    itself = who == "~" or bool(m[1]) and who in ("it", "~")
    if m[3] == " untapped" or not (m[3] or m[4]) or m[1] and m[5]:
        raise Refused(m[0])
    does = ["Tapped"] if m[3] else []
    if itself:
        t = Text(p, it="This", has_x=p.card_x)
        would = "Enter()"
        if re.search(r"\bplay|\bcast\b", m[2]):
            raise Refused(m[0])
    else:
        # "It" would be what enters.
        t = Text(p)
        would = f"Enter(what: {those(p, m[2], '', None)})"
        if m[1] or m[5] or re.search(r"\bfor each .*\b(?:it|them)\b", m[4] or ""):
            raise Refused(m[0])
    if m[4]:
        does += with_counters(t, m[4])
    if t.used_x:
        if not itself:
            raise Refused("X")
        p.x_said = True
    cond = m[1] or m[6]
    only = ""
    if cond:
        found = t.condition(cond.replace("this spell", "~") if "cast" not in cond else cond)
        only = f"only_if: {f'Not({found})' if m[5] == 'unless' else found}, "
    return [f"Replace(would: {would}, {only}does: {listing(does)})"]


@line_rule(r"~ enters tapped and (doesn't untap during your untap step)\.")
def tapped_for_long(p: Parser, m: re.Match[str]) -> list[str]:
    return [*p.static("~ enters tapped."), *p.static(f"~ {m[1]}.")]


# ---- As a copy ----


def excepted(t: Text, text: str) -> str:
    """What comes after "except": how the copy differs. [CR 707.9]"""
    shown, quotes = hide(text)
    shown = re.sub(r"\b(?:he|she|it|they)('s|'re)", "it's", shown)
    shown = re.sub(r"\b(?:his|her|~|~'s) name is", "its name is", shown)
    out: list[str] = []
    is_: list[str] = []
    subject = r"(?:it|its|~|they)(?:'s| | is )"
    parts = re.split(
        rf",? and (?={subject})|, (?={subject})|, (?=is |has )|,? and (?=has |is |isn't )"
        r"|, and,? (?=if it's)|, (?=if it's)", shown,
    )  # fmt: skip
    for part in parts:
        p = re.sub(r"^(?:~|they) (?=\w)", "it ", part)
        p = re.sub(r"^(?=is |has |isn't )", "it ", p)
        p = re.sub(r"^it is ", "it's ", p)
        cond = None
        if m := re.fullmatch(r"if it's an? (\w+), (.+)", p) or re.fullmatch(
            r"(it .+) if it's an? (\w+)", p
        ):
            cond, p = (m[1], m[2]) if p.startswith("if") else (m[2], m[1])
            p = p.replace(", ", " ")
        if p == "its name is ~":
            is_.append(f'Name("{t.cards.name}")')
        elif p == "it isn't legendary":
            is_.append("Supertypes(lose: [Legendary])")
        elif re.fullmatch(r"it's legendary(?: in addition to its other types)?", p):
            is_.append("Supertypes(add: [Legendary])")
        elif m := re.fullmatch(r"it's (\d+)/(\d+)", p):
            is_.append(f"Base(power: N({m[1]}), toughness: N({m[2]}))")
        elif m := re.fullmatch(r"it's (.+)", p):
            if "in addition" not in m[1]:
                raise Refused(f"except {p!r}")
            is_ += being(t, show(m[1], quotes), True, t.amount)
        elif p == "it doesn't copy that creature's color":
            out.append("KeepsColor")
        elif m := re.fullmatch(r"it enters with (.+)", p):
            counters = with_counters(t, m[1])
            if cond:
                kind = t.adjective(cond) or t.noun(cond)[0]
                out.append(f"IfIs(what: [{kind}], then: {listing(counters)})")
                cond = None
            else:
                out += counters
        elif (m := re.fullmatch(r"it has (.+)", p)) and "other abilities" not in p:
            is_.append(f"Gain({listing(abilities_in(t, show(m[1], quotes), own=True))})")
        else:
            raise Refused(f"except {p!r}")
        if cond:
            raise Refused(f"except {p!r}")
    return listing([*([f"Is({listing(is_)})"] if is_ else []), *out])


@line_rule(
    r"(?:If ([^\",]+), )?[Yy]ou may have ~ enter( tapped)? as a copy of (?:any|an?) ([^\",]+?)"
    r"(?:, except (.+?))?(\.|(?<=\"))"
)
def as_a_copy(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p, it="This", has_x=p.card_x)
    only = f"only_if: {t.condition(m[1])}, " if m[1] else ""
    if m[4] and re.search(r"\. (?=[A-Z])", hide(m[4])[0]):
        raise Refused(m[0])
    what = Text(p).filters(m[3])
    extra = f", except: {excepted(t, m[4])}" if m[4] else ""
    p.x_said |= t.used_x
    change = [*(["Tapped"] if m[2] else []), f'CopyOf(of: Slot("it"){extra})']
    chosen = f'Choose(from: {listing(what)}, min: N(0), slot: "it")'
    if m[2]:
        # Without a copy it doesn't enter tapped, either.
        effects = [chosen, f'If(cond: Exists([Among(Slot("it"))]), then: [Change({listing(change)})])']  # fmt: skip
        if "In(" in str(what):
            effects[1] = f'If(cond: Compare(Count(Slot("it")), Ge, N(1)), then: [Change({listing(change)})])'  # fmt: skip
    else:
        effects = [chosen, f"Change({listing(change)})"]
    return [ENTERS.format(only, listing([first(*effects)]))]


@line_rule(
    rf"~ enters with ({NUM}) ({COUNTERS}) counters on it\. It escapes with ({NUM}) \2 counters on it instead\."
)
def more_as_it_escapes(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        ENTERS.format(
            f"only_if: {cond}, ", listing([f'Counters(kind: "{m[2]}", count: {number(n)})'])
        )
        for cond, n in (('Not(Paid("Escape"))', m[1]), ('Paid("Escape")', m[3]))
    ]


@line_rule(
    rf"As ~ enters, choose an opponent\. ~ enters with an? ({COUNTERS}) counter on it for each (.+?) that player controls\."
)
def for_what_they_have(p: Parser, m: re.Match[str]) -> list[str]:
    what = listing([*Text(p).filters(m[2]), 'ControlledBy(Slot("player"))'])
    put = f'Change([Counters(kind: "{m[1]}", count: Count(All({what})))])'
    return [ENTERS.format("", listing([first('Choose(from: [Opponent], slot: "player")', put)]))]


@line_rule(
    rf"As ~ enters, (if it was kicked, )?mill ({NUM}) cards( for each time it was kicked)?\."
)
def mills_first(p: Parser, m: re.Match[str]) -> list[str]:
    if bool(m[1]) == bool(m[3]):
        raise Refused(m[0])
    n = number(m[2])
    if m[1]:
        return [
            ENTERS.format(
                'only_if: Paid("Kicker"), ', listing([first(f"Mill(who: You, count: {n})")])
            )
        ]
    n = f'Times({n[2:-1]}, TimesPaid("Kicker"))'
    return [ENTERS.format("", listing([first(f"Mill(who: You, count: {n})")]))]


@line_rule(
    rf"As ~ enters, you may reveal an? ([A-Z]\w+) card from your hand\. If you do or if you control an? \1, "
    rf"~ enters with an? ({COUNTERS}) counter on it\."
)
def shows_or_has(p: Parser, m: re.Match[str]) -> list[str]:
    kind = Text(p).subtype(m[1])
    put = f'Change([Counters(kind: "{m[2]}")])'
    has = f"If(cond: Exists([{kind}, ControlledBy(You)]), then: [{put}])"
    pay = f"Reveal(what: [{kind}, In(Hand), OwnedBy(You)])"
    return [
        ENTERS.format(
            "", listing([first(f"MayPay(cost: [{pay}], then: [{put}], or_else: [{has}])")])
        )
    ]
