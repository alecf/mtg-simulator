"""Adding mana: how much of what, who gets it, what it can be spent on, and what follows from that.

"[Player] adds [mana] [for each ...]. Spend this mana only to [...]. Until end of turn, you don't lose
this mana as steps and phases end. When you spend this mana to cast [...], [...]."
"""

import re
from collections.abc import Callable

from ..parse import (
    COLORS,
    MANA,
    NUM,
    PLAIN,
    SYMBOLS,
    WITH_COST,
    Refused,
    Text,
    listing,
    more,
    one_of,
    rule,
    words,
)

ONE = r"\{[WUBRGC]\}"
#: How long mana stays, if it doesn't go away between steps.
KEPT = {
    r"[Uu]ntil end of turn, (?:you|they|that player) don't lose this mana as steps and phases end": "EndOfTurn",
    r"[Uu]ntil end of turn, (?:that player|they) doesn't lose this mana as steps and phases end": "EndOfTurn",
    r"[Uu]ntil end of combat, (?:you|they) don't lose this mana as steps(?: and phases)? end": "EndOfCombat",
}


def symbols(text: str) -> list[str]:
    found = [SYMBOLS.get(s) for s in re.findall(r"\{([^}]+)\}", text)]
    if None in found or not found:
        raise Refused(f"mana {text!r}")
    return [str(f) for f in found]


def these(kinds: list[str]) -> str:
    return f"choices: These({listing(kinds)})"


def times(n: int, value: str) -> str:
    return value if n == 1 else f"Times({n}, {value})"


def with_count(what: str, value: str, same: bool = False) -> str:
    n = "" if value == "N(1)" else f", count: {value}"
    return f"{what}{n}{', same: true' if same and n else ''}"


#: Said of mana that was just made, also after something else.
STAYS = r"([Uu]ntil end of turn|[Uu]ntil end of combat), you don't lose this mana as steps(?: and phases)? end"


@rule(rf"(add [^.]+?)( and [^.]+)\. ({STAYS})")
def stays(t: Text, m: re.Match[str]) -> list[str]:
    """What is between them changes nothing about the mana."""
    if "mana" in m[2]:
        raise Refused(m[0])
    return [*t.effects(f"{m[1]}. {m[3]}."), *t.effects(m[2].removeprefix(" and ") + ".")]


def how_much(t: Text, p: str) -> list[str]:
    """The fields of one `AddManaOf` after another."""
    if m := re.fullmatch(r"(.+), where X is (.+)", p):
        if t.has_x:
            raise Refused("which X")
        value = t.value(m[2])
        t.has_x = True
        found = how_much(t, m[1])
        t.has_x = t.used_x = False
        return [re.sub(r'(?<![\w"{])X(?![\w"}])', lambda _: value, f) for f in found]
    if re.fullmatch(MANA, p):
        kinds = symbols(p)
        return [with_count(these([k]), f"N({kinds.count(k)})") for k in dict.fromkeys(kinds)]
    if m := re.fullmatch(rf"({MANA}) for each (.+)", p):
        kinds = symbols(m[1])
        each = t.each(m[2])
        return [f"{these([k])}, count: {times(kinds.count(k), each)}" for k in dict.fromkeys(kinds)]
    if m := re.fullmatch(rf"({NUM}) ({ONE})", p):
        return [with_count(these(symbols(m[2])), t.amount(m[1]))]
    if m := re.fullmatch(rf"an amount of ({ONE}) equal to (.+)", p):
        return [f"{these(symbols(m[1]))}, count: {t.value(m[2])}"]
    if m := re.fullmatch(rf"({ONE}) or ({ONE}) for each (.+)", p):
        # Each of them can be either. [CR 106.4]
        kinds = [symbols(m[1])[0], symbols(m[2])[0]]
        return [f"{these(kinds)}, count: {t.each(m[3])}"]
    # "{G} or {W}", "X {G} or X {W}", "{B}{B} or {G}{G}": all of it is of one kind.
    parts = words(p.replace(", or ", " or ")) if " or " in p else [p]
    if len(parts) > 1:
        if all(re.fullmatch(rf"{NUM} {ONE}", x) for x in parts):
            amounts = {x.split(" ")[0] for x in parts}
            if len(amounts) != 1:
                raise Refused(p)
            kinds = [symbols(x)[0] for x in parts]
            return [with_count(these(kinds), t.amount(amounts.pop()), same=True)]
        if all(re.fullmatch(MANA, x) for x in parts):
            each_of = [symbols(x) for x in parts]
            if len({len(x) for x in each_of}) != 1:
                raise Refused(p)
            size = len(each_of[0])
            if all(len(set(x)) == 1 for x in each_of):
                return [with_count(these([x[0] for x in each_of]), f"N({size})", same=True)]
            # "{R}{R}, {R}{W}, or {W}{W}": every combination of two.
            two = list(dict.fromkeys(k for x in each_of for k in x))
            if len(two) == 2 and size == 2 and len(parts) == 3:
                combinations = {tuple(sorted(x)) for x in each_of}
                if len(combinations) == 3:
                    return [with_count(these(two), "N(2)")]
        raise Refused(p)
    if m := re.fullmatch(rf"({NUM}|that much) mana in any combination of (.+)", p):
        n = t.amount(m[1])
        if m[2] == "colors":
            return [with_count("choices: AnyColor", n)]
        kinds = [symbols(x)[0] for x in words(m[2].replace("and/or", "and"))]
        if any(not re.fullmatch(ONE, x) for x in words(m[2].replace("and/or", "and"))):
            raise Refused(p)
        return [with_count(these(kinds), n)]
    if m := re.fullmatch(r"one mana of (that color|the chosen color|[A-Z{].*) for each (.+)", p):
        n = t.each(m[2])
        return [with_count(f"choices: {palette(t, m[1], n)}", n, same=True)]
    if m := re.fullmatch(rf"({NUM}) mana of (.+)", p):
        n = t.amount(m[1])
        return [with_count(f"choices: {palette(t, m[2], n)}", n, same=True)]
    raise Refused(f"mana {p!r}")


def palette(t: Text, p: str, n: str) -> str:
    """ "Any color among permanents you control"."""
    if p in ("any one color", "any color") or (p == "any color they choose"):
        # "Two mana of any color" isn't said, since it could be two colors.
        if p != "any one color" and n != "N(1)":
            raise Refused(p)
        return "AnyColor"
    p = p.replace("any one ", "any ")
    if p == "any color in your commander's color identity":
        return "CommanderIdentity"
    if p in ("the chosen color", "that color"):
        return f'Chosen("{t.chosen("color", that=p == "that color")}")'
    if p == "any of the exiled card's colors":
        return f"ColorsOf({t.thing('the exiled card')})"
    if p == "any of ~'s colors":
        return "ColorsOf(This)"
    if m := re.fullmatch(r"any color among (.+)", p):
        return f"ColorsOf(All({listing(t.filters(m[1]))}))"
    if m := re.fullmatch(r"any type (the sacrificed land) could produce", p):
        return f"CouldProduce(what: {t.thing(m[1])})"
    if m := re.fullmatch(r"any (color|type) that (?:an? )?(.+) could produce", p):
        what = m[2]
        whose = re.fullmatch(r"(.+) (you control|an opponent controls)", what)
        if not whose:
            raise Refused(p)
        colors = ", colors_only: true" if m[1] == "color" else ""
        return f"CouldProduce(what: All({listing(t.filters(what))}){colors})"
    raise Refused(f"mana of {p!r}")


# ---- What it can be spent on ----


def one_spell(t: Text, p: str) -> str:
    """ "An artifact spell", "spells with mana value 5 or greater"."""
    p = re.sub(r"^an? ", "", p)
    if p == "your commander":
        return "Commander; OwnedBy(You)"
    m = re.fullmatch(r"(?:(.+?) )?spells?(?: (.+))?", p)
    if not m:
        raise Refused(f"spells {p!r}")
    what, rest = [], m[2] or ""
    if m[1]:
        said = re.sub(r"^face-down\b ?", "", m[1])
        if said != m[1]:
            what.append("FaceDown")
        if said == "monocolored":
            what.append("ColorCount(Eq, N(1))")
            said = ""
        if said == "outlaw":
            what.append("Outlaw")
            said = ""
        if m2 := re.fullmatch(rf"({'|'.join(COLORS)}) ([a-z]+ or [a-z]+)", said):
            what.append(f"Color({COLORS[m2[1]]})")  # "Red instant or sorcery": both are red.
            said = m2[2]
        if said:
            if said.startswith("kicked"):
                # Also with multikicker, or with one of two kicker costs. [CR 702.33c, 702.33d]
                what.append('PaidFor("Kicker")')
                said = said.removeprefix("kicked").strip()
            if said.startswith("monocolored"):
                what += ["Not(Colorless)", "Not(Multicolored)"]
                said = said.removeprefix("monocolored").strip()
            if re.search(r"\bkicked\b", said):
                raise Refused("kicked spells")
            what += kind_of(t, said) if said else []
    if m2 := re.fullmatch(r"(.*?) ?of the chosen (type|color)", rest):
        if m2[1]:
            raise Refused(rest)
        what.append(f'Chosen("{t.chosen(m2[2])}")')
    elif m2 := re.fullmatch(r"with mana value (\d+)(?: or (less|greater))?", rest):
        how = {"less": "Le", "greater": "Ge", None: "Eq"}[m2[2]]
        what.append(f"ManaValue({how}, N({m2[1]}))")
    elif re.fullmatch(r"with \{X\} in (?:its|their) mana costs?", rest):
        what.append("HasX")
    elif rest == "with no abilities":
        what.append("NoAbilities")
    elif rest == "of that color":
        what.append(f'Chosen("{t.chosen("color")}")')
    elif rest == "from anywhere other than your hand":
        what.append("Not(CastFrom(Hand))")
    elif rest == "that shares a creature type with your commander":
        what.append("SharesCreatureType(Commanders)")
    elif rest == "with no abilities":
        what.append("NoAbilities")
    elif rest == "that's one or more colors without {X} in its mana cost":
        what += ["Not(Colorless)", "Not(HasX)"]
    elif rest == "with exactly three colors":
        what.append("ColorCount(Eq, N(3))")
    elif rest == "you don't own":
        what.append("Not(OwnedBy(You))")
    elif m2 := re.fullmatch(r"from (your graveyard|exile|your hand)", rest):
        zone = {"your graveyard": "Graveyard", "exile": "Exile", "your hand": "Hand"}[m2[1]]
        what.append(f"CastFrom({zone})")
        if m2[1] == "your graveyard":
            what.append("OwnedBy(You)")
    elif m2 := re.fullmatch(r"(?:with|that has|that have) ([a-z ]+)", rest):
        what.append(has(m2[1]))
    elif rest:
        raise Refused(f"spells {p!r}")
    return "; ".join(what)


def kind_of(t: Text, p: str) -> list[str]:
    """Of cards, wherever they are."""
    return ["Outlaw"] if p == "outlaw" else t.noun(p, card=True)


def has(word: str) -> str:
    if name := PLAIN.get(word) or WITH_COST.get(word):
        return f"Has({name})"
    raise Refused(f"keyword {word!r}")


def spells(t: Text, p: str) -> list[str]:
    """What is said of the spells, each kind as filters in one string."""
    p = p.replace(" and/or ", " or ")
    parts = re.split(r",? (?:or|and) (?!greater|less)(?=(?:an? )?[^,]*?\bspells?\b)", p)
    if len(parts) > 1:
        try:
            return [one_spell(t, x) for x in parts]
        except Refused:
            pass
    return [one_spell(t, p)]


def cast_filters(t: Text, p: str) -> list[str]:
    """One `Cast` for each kind. While it is worked out whether the spell can be paid for, its card is
    still where it would be cast from. [CR 601.2a, 601.2g]"""
    found = [f"Cast({listing(x for x in s.split('; ') if x)})" for s in spells(t, p)]
    return [re.sub(r"CastFrom\((\w+)\)", r"OneOf([CastFrom(\1), In(\1)])", f) for f in found]


def chosen_type(t: Text) -> str:
    return f'Chosen("{t.chosen("type")}")'


def activating(t: Text, p: str) -> str:
    """ "Abilities of artifacts", "an ability of an Elf source"."""
    if p in ("abilities", "an ability"):
        return "Activate([])"
    if (m := re.fullmatch(r"an ([a-z-]+) ability|([a-z-]+) abilities", p)) and (
        word := WITH_COST.get(m[1] or m[2])
    ):
        return f"Word({word})"
    m = re.fullmatch(
        r"(?:abilities|an ability) of (?:an? )?(.+?)( sources?)?( of the chosen type)?", p
    )
    if m and m[3] and not m[2] and m[1] not in ("source", "sources"):
        raise Refused(f"abilities {p!r}")
    if m and m[3]:
        # A source can be a card anywhere.
        kinds = [] if m[1] in ("source", "sources") else t.noun(m[1], card=bool(m[2]))
        return f"Activate({listing([*kinds, chosen_type(t)])})"
    if not m:
        raise Refused(f"abilities {p!r}")
    if m[1] == "outlaw" and m[2]:
        return "Activate([Outlaw])"
    if m[2] and (sort := kind_of(t, m[1])):
        return f"Activate({listing(sort)})"
    # "Of artifacts" is of permanents, unlike "of artifact sources". [CR 109.2, 109.2c]
    return f"Activate({listing(['In(Battlefield)', *t.filters(m[1])])})"


def spending(t: Text, p: str) -> list[str]:
    """ "To cast artifact spells or activate abilities of artifacts"."""
    if re.fullmatch(r"(?:to pay|on) costs that (?:contain|include) \{X\}", p):
        return ["ForX"]
    out = []
    verbs = "cast|activate|turn|foretell|unlock|gain"
    for part in re.split(rf",? (?:or|and) (?:to )?(?=(?:{verbs}) )", p.removeprefix("to ")):
        verb, _, what = part.partition(" ")
        if part in ACTIONS:
            out.append(ACTIONS[part])
        elif verb == "cast":
            out += cast_filters(t, what)
        elif verb == "activate":
            out.append(activating(t, what))
        elif part == "unlock doors":
            out.append("Special(of: Unlock)")
        else:
            raise Refused(f"spend it to {part!r}")
    return out


#: What isn't casting, or is an ability of a keyword.
ACTIONS = {
    "turn permanents face up": "Special(of: TurnFaceUp)",
    "turn creatures face up": "Special(of: TurnFaceUp, what: [Type(Creature)])",
    "foretell cards": "Special(of: Foretell)",
    "foretell a card from your hand": "Special(of: Foretell)",
    "unlock doors": "Special(of: Unlock)",
    "activate an equip ability": "Word(Equip)",
    "activate equip abilities": "Word(Equip)",
    "gain a Class level": "Word(ClassLevel)",
}

HARD = "Rules(rules: [Cant(what: BeCountered([Among(Triggering)]))], until: Forever)"
#: What is done "if that mana is spent on" something, rather than when it is.
AT_ONCE: list[tuple[str, Callable[[re.Match[str]], str]]] = [
    (r"(?:it|that spell) can't be countered", lambda m: HARD),
    (
        r"it gains (haste|riot|trample|hexproof|[a-z]+ strike)( until end of turn)?",
        lambda m: (
            f"Lasting(what: Triggering, does: [Gain([Keyword({m[1].title().replace(' ', '')})])]"
            f"{'' if m[2] else ', until: Forever'})"
        ),
    ),
]


def spent(t: Text, how: str, on: str, then: str) -> str:
    """The `when_spent` of mana."""
    kinds = cast_filters(t, on)
    if len(kinds) != 1:
        raise Refused(f"spent on {on!r}")
    if how == "If":
        for pattern, does in AT_ONCE:
            if m := re.fullmatch(pattern, then):
                return f"when_spent: (at_once: true, on: {kinds[0]}, body: (effects: [{does(m)}]))"
        does_it = Text(t.cards, it="Triggering", when="Casts(who: You)").clause(then)
        if not re.match(r"(?:it|that creature) enters with", then):
            raise Refused(f"what is done with it: {then!r}")
        return f"when_spent: (at_once: true, on: {kinds[0]}, body: (effects: {listing(does_it)}))"
    body = Text(t.cards, it="Triggering", when="Casts(who: You)").body(then + ".")
    return f"when_spent: (on: {kinds[0]}, body: {body})"


SPENT = (
    r"(If|When) (?:(?:any of )?(?:this|that) mana is spent (?:to cast|on)|"
    r"you spend this mana to cast) (.+?(?: spells?(?: with [^,]+| that shares a creature type with your commander)?| your commander|^your commander)), (.+)"
)


def riders(t: Text, text: str) -> list[str]:
    """The other sentences about this mana."""
    out: dict[str, str] = {}

    def add(name: str, value: str) -> None:
        if name in out:
            raise Refused(f"twice: {text!r}")
        out[name] = value

    rest = text
    while rest:
        # When something is done, that can take several sentences.
        if m := re.fullmatch(SPENT, rest):
            add("when", spent(t, m[1], m[2], m[3]))
            break
        s, _, rest = rest.partition(". ")
        for pattern, until in KEPT.items():
            if re.fullmatch(pattern, s):
                add("keep", f"keep: {until}")
                break
        else:
            if m := re.fullmatch(
                r"Spend this mana only ((?:to|on) .+?)(, and that spell can't be countered)?", s
            ):
                only = spending(t, m[1])
                add("only", f"only: {listing(only)}")
                if m[2]:
                    if len(only) != 1 or not only[0].startswith("Cast("):
                        raise Refused(s)
                    add(
                        "when",
                        f"when_spent: (at_once: true, on: Cast([]), body: (effects: [{HARD}]))",
                    )
            elif m := re.fullmatch(r"This mana can't be spent to (cast .+)", s):
                [no] = spending(t, m[1])
                add("only", f"only: [Except({no})]")
            else:
                raise Refused(f"about mana: {s!r}")
    return [out[k] for k in ("only", "when", "keep") if k in out]


@rule(r"(?:(.+?) )?adds? (.+)")
def add_any(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1]) if m[1] else "You"
    first, _, rest = m[2].partition(". ")
    amounts = how_much(t, first)
    more_said = riders(t, rest)
    if any(x.startswith("when_spent") for x in more_said) and len(amounts) > 1:
        raise Refused("which mana")
    whose = "" if who == "You" else f"who: {who}, "
    return [f"AddManaOf({whose}{', '.join([a, *more_said])})" for a in amounts]


@rule(r"for each color among (.+), add one mana of that color")
def one_of_each(t: Text, m: re.Match[str]) -> list[str]:
    what = t.filters(m[1])
    return [
        f"If(cond: Exists({listing([*what, f'Color({c})'])}), then: [AddMana([{c}])])"
        for c in COLORS.values()
    ]


@rule(r"copy that spell and you may choose new targets for the copy")
def copy_and_choose(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(") or t.targets:
        raise Refused(m[0])
    return ["Copy(what: Triggering, new_targets: true)"]


# ---- Words that are said of what makes mana ----


@more("filters", r"legendary (creature|permanent)s? (?:and|or) (planeswalker)s?( .+)?")
def both_legendary(t: Text, m: re.Match[str]) -> list[str]:
    """ "Legendary creatures and planeswalkers" are all legendary."""
    kinds = one_of([f"Type({m[1].title()})", "Type(Planeswalker)"])
    rest = t.copy().filters("permanents" + (m[3] or ""))
    return [kinds, "Supertype(Legendary)", *rest]
