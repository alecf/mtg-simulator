"""Creating tokens: of any description, number and controller, predefined ones, and copies."""

from __future__ import annotations

import re

from ..parse import (
    COLOR_WORDS,
    COLORS,
    COUNTERS,
    GIVER,
    NUM,
    PLAYER,
    PREDEFINED,
    Refused,
    Text,
    abilities_in,
    exceptions,
    hide,
    listing,
    rule,
    show,
    subject,
    subtypes,
    words,
)
from .effects_values import one

#: Those that the core doesn't read.
ALSO_PREDEFINED = {"Powerstone", "Mutagen", "Vibranium", "Heartwood", "Walker"}
#: "Create a Mutavault token": tokens with the name of a card. [CR 111.11]
CARDS = {"Mutavault", "Tarmogoyf", "Gingerbrute", "Lightning Bolt", "Ragavan"}

HOW_MANY = rf"twice that many|twice X|that many|half X|a number of|{NUM}"
KIND = re.compile(
    r"(?P<how>tapped and attacking |tapped |attacking )?(?P<legend>legendary )?(?P<snow>snow )?"
    rf"(?:(?P<p>\d+|X)/(?P<t>\d+|X) )?(?:(?P<colors>{COLOR_WORDS}(?:(?:, |,? and ){COLOR_WORDS})*|"
    r"colorless) )?(?P<legend2>legendary )?(?P<snow2>snow )?(?P<names>(?:[A-Z][\w'-]* )*)"
    r"(?P<types>(?:(?:artifact|enchantment|creature|land|snow) )*)tokens?"
    r"(?: named (?P<name>(?:~'s |[A-Z])(?:(?!, then | for each | that's )[\w' ,-])*?))?(?P<all> that's all colors)?"
    r"(?P<rest>(?: (?:with|that's|that are|for each|equal to|under|attached) .+)?)"
)
#: What can follow the description of a token, from the last to the first.
WHERE = (
    r"(?:that's|that are) (?P<state>tapped and attacking|tapped|attacking)"
    r"(?P<whom> that player| that opponent)?"
)


def times(n: int, value: str) -> str:
    return value if n == 1 else f"Times({n}, {value})"


class Order:
    """How many tokens somebody creates, and how they enter."""

    def __init__(self, t: Text, who: str, many: str, rest: str) -> None:
        self.t, self.who, self.held = t, who, ""
        self.tapped = self.attacks = False
        self.whom, self.counters = "", list[str]()
        per = None
        while rest:
            if m := re.fullmatch(rf"(.*?) {WHERE}", rest):
                self.enters(m["state"], m["whom"])
            elif m := re.fullmatch(r"(.*?) under your control", rest):
                if who != "You":
                    raise Refused(rest)
            elif m := re.fullmatch(r'(.*?) for each ([^"]+)', rest):
                per = t.each(m[2])
            elif many == "a number of" and (m := re.fullmatch(r'(.*?) equal to ([^"]+)', rest)):
                per, many = t.value(m[2]), "one"
            elif m := re.fullmatch(
                rf"(.*?) with ({NUM}) (?:additional )?({COUNTERS}) counters? on (?:it|them)", rest
            ):
                self.counters.append(f'("{m[3]}", {t.amount(m[2])})')
            elif m := re.fullmatch(r"() with (.+)", rest):
                self.held = m[2]
            else:
                raise Refused(f"tokens {rest!r}")
            rest = m[1]
        self.count = self.number(many, per)

    def number(self, many: str, per: str | None) -> str:
        t = self.t
        if many == "a number of":
            raise Refused("how many")
        if many in ("twice that many", "that many"):
            n = times(2 if many.startswith("twice") else 1, t.amount("that many"))
        elif many == "twice X":
            n = f"Times(2, {t.x()})"
        elif many == "half X":
            raise Refused("how it is rounded")
        else:
            n = t.amount(many)
        if per is None:
            return n
        if m := re.fullmatch(r"N\((\d+)\)", n):
            return times(int(m[1]), per)
        return f"Product([{n}, {per}])"

    def enters(self, state: str, whom: str | None = None) -> None:
        self.tapped |= "tapped" in state
        self.attacks |= "attacking" in state
        if whom:
            # Attacking whom is their controller's choice otherwise. [CR 508.4]
            self.whom = attacked(self.t, whom.strip())

    def create(self, token: str) -> str:
        return (
            f"Create({'' if self.who == 'You' else f'who: {self.who}, '}"
            f"{'' if self.count == 'N(1)' else f'count: {self.count}, '}token: {token}"
            f"{', tapped: true' if self.tapped else ''}"
            f"{f', combat: Attacking({self.whom})' if self.attacks else ''}"
            f"{f', counters: {listing(self.counters)}' if self.counters else ''})"
        )


def attacked(t: Text, who: str) -> str:
    """Whom the token attacks, if that is said."""
    if who == "that opponent":
        if not re.match(r"AttacksWith\(who: (?:Players|Opponents), .*whom: \[Opponent\]", t.when):
            raise Refused(f"attacking {who}")
        return "whom: TriggeringOther"
    if not re.match(r"Attacks\(|AttacksWith\(who: You|Damage\(", t.when):
        raise Refused(f"attacking {who}")
    return f"whom: {t.player(who)}"


def own_name(t: Text, name: str) -> str:
    """ "Koma's Coil", where the text calls the card itself by its name."""
    if "~" in name:
        first = t.cards.name.split(",")[0]
        if "," not in t.cards.name:
            raise Refused(f"which name {name!r}")
        name = name.replace("~", first)
    return name


def definition(t: Text, m: re.Match[str], name: str | None, held: str, more: str | None) -> str:
    """The token that is described, as `Named(..)`, `OfCard(..)` or `New(..)`."""
    names, types = m["names"].strip(), [w.title() for w in m["types"].split()]
    snow = m["snow"] or m["snow2"] or "Snow" in types
    legend = m["legend"] or m["legend2"]
    types = [w for w in types if w != "Snow"]
    if not types:
        if any((name, held, more, m["p"], m["colors"], snow, legend, m["all"])):
            raise Refused(f"token {m[0]!r}")
        if names in PREDEFINED | ALSO_PREDEFINED:
            return f"Named({names})"
        if names in CARDS:
            return f'OfCard("{names}")'
        raise Refused(f"token {names!r}")
    if not names and not name:
        raise Refused(f"token {m[0]!r}")
    kinds = [t.subtype(w)[8:-1] for w in subtypes(t, names)] if names else []
    if name:
        held = re.sub(rf"\b{re.escape(name)}\b", "~", held)
        more = more and re.sub(rf"\b{re.escape(name)}\b", "~", more)
    has: list[str] = []
    attaches = '"Equipment"' in kinds or '"Aura"' in kinds
    for said in (held, more):
        if said:
            if GIVER in said:
                raise Refused("the source")
            has += abilities_in(t, said.removesuffix("."), own=attaches)
    parts = [f'name: "{name}"'] if name else []
    if m["all"]:
        if m["colors"]:
            raise Refused(f"token {m[0]!r}")
        parts.append(f"colors: {listing(COLORS.values())}")
    elif m["colors"] and m["colors"] != "colorless":
        parts.append(f"colors: {listing(COLORS[w] for w in words(m['colors']))}")
    if snow or legend:
        above = ["Legendary"] * bool(legend) + ["Snow"] * bool(snow)
        parts.append(f"supertypes: {listing(above)}")
    parts.append(f"types: {listing(types)}")
    if kinds:
        parts.append(f"subtypes: {listing(kinds)}")
    # A Vehicle has a size, too, if it isn't a creature. [CR 301.7a]
    if ("Creature" in types) != bool(m["p"]) and not (m["p"] and '"Vehicle"' in kinds):
        # Its own ability says how big it is.
        given = [
            d
            for a in has
            if (d := re.match(r"Defines\(.*?Base\((power: .+, toughness: .+)\)\][,)]", a))
        ]
        if "Creature" not in types or not given:
            raise Refused(f"token {m[0]!r}")
        parts.append("power: N(0), toughness: N(0)")
    elif m["p"]:
        parts.append(f"power: {t.amount(m['p'])}, toughness: {t.amount(m['t'])}")
    if has:
        parts.append(f"abilities: {listing(has)}")
    return f"New({', '.join(parts)})"


def ordered(t: Text, who: str, text: str, quotes: list[str], name: str | None, more: str | None) -> str:  # fmt: skip
    """One "create" of one kind of token."""
    n = re.match(rf"({HOW_MANY}) ", text)
    if not n:
        raise Refused(f"tokens {text!r}")
    many, text = n[1], text[n.end() :]
    m = KIND.fullmatch(text)
    if not m:
        raise Refused(f"token {text!r}")
    order = Order(t, who, many, m["rest"])
    if m["how"]:
        order.enters(m["how"])
    held = show(order.held, quotes) if order.held else ""
    called = name or (own_name(t, m["name"]) if m["name"] else None)
    return order.create(definition(t, m, called, held, more))


@rule(
    rf"(?:({PLAYER}) )?(creates? (?s:.+?))"
    r"(?:\. (?:It has|They have|(?:That|The) token has|Those tokens have) (.+))?"
)
def tokens(t: Text, m: re.Match[str]) -> list[str]:
    who = subject(t, m) if m[1] else subject(t, re.match(r"()(\w+)", m[2]) or m)
    text = re.sub(r"^creates? ", "", m[2])
    name = None
    if n := re.fullmatch(r"([A-Z][\w' -]+), (an? legendary (?s:.+))", text):
        name, text = n[1], n[2]
    shown, quotes = hide(text)
    several = [shown]
    if not name and not m[3]:
        several = re.split(rf",? and (?=(?:{HOW_MANY}) [^\"]*\btokens?\b)|, (?=(?:{HOW_MANY}) [^\"]*\btokens?\b)", shown)  # fmt: skip
        # "White, blue, and black" has no number, so nothing else was taken apart.
    return [ordered(t, who, part, quotes, name, m[3]) for part in several]


@rule(
    rf"(?:({PLAYER}) )?(creates?) ({HOW_MANY}) (tapped and attacking |tapped )?tokens? (?:that's a copy|that're copies|"
    r"that are copies|that's copies) of (.+?)(?:,? except ((?s:.+)))?"
)
def copies(t: Text, m: re.Match[str]) -> list[str]:
    who, rest, text = subject(t, m), "", m[5]
    if n := re.fullmatch(rf'(.+?)((?:,? {WHERE}| for each [^"]+| under your control)+)', text):
        text, rest = n[1], n[2].replace(",", "")
    order = Order(t, who, m[3], rest)
    if m[4]:
        order.enters(m[4])
    what = copied(t, text)
    but = f", except: {exceptions(t, m[6])}" if m[6] else ""
    return [order.create(f"CopyOf(of: {what}{but})")]


def copied(t: Text, p: str) -> str:
    """What a token is to be a copy of: a permanent, a card, or something that was sacrificed."""
    if m := re.fullmatch(r"(?:the|that) sacrificed (?:creature|artifact|permanent)", p):
        return t.thing(m[0])
    if p in ("enchanted creature", "enchanted artifact", "enchanted permanent", "enchanted land",
             "equipped creature"):  # fmt: skip
        return "Host(This)"
    if m := re.fullmatch(r"each (.+)", p):
        return t.all_these(m[1])
    if p == "that card" and re.match(r"Discards\(", t.when) and not t.together:
        return one(t, p)
    found = t.thing(p)
    if found.startswith("All("):
        raise Refused(p)
    return found


@rule(rf"for each ([^,]+), ((?:{PLAYER} )?(?:create|draw|gain|lose|scry|mill)s? .+)")
def for_each_create(t: Text, m: re.Match[str]) -> list[str]:
    """ "For each creature you control, create a token that's a copy of it", or a Treasure token."""
    n = re.fullmatch(
        r"create (?:a|one) token that's a copy of (?:it|that \w+)(?:, except (.+))?", m[2]
    )
    if n:
        what = t.all_these(m[1])
        but = f", except: {exceptions(t, n[1])}" if n[1] else ""
        return [f"Create(token: CopyOf(of: {what}{but}))"]
    # Each of them could be meant, or its controller. "That token" could be, too.
    if re.search(
        r"\b(?:it|its|that|them|their|they|those|this way|for each|X|then|and|target)\b", m[2]
    ):
        raise Refused(m[0])
    does = re.sub(r"^you (?=create)", "", m[2])
    return t.clause(f"{does} for each {m[1]}")


@rule(r"you may (create [^\"]+\. (?:It has|They have) \".+\"\.?)")
def may_create(t: Text, m: re.Match[str]) -> list[str]:
    return [f"May(then: {listing(t.clause(m[1]))})"]


@rule(r"(create .+? token) or (an? .+? token)")
def one_or_other(t: Text, m: re.Match[str]) -> list[str]:
    """ "Create a Food token or a Treasure token", which you choose as it happens. [CR 608.2d]"""
    options = [m[1].removeprefix("create "), m[2]]
    made = [t.clause(f"create {o}") for o in options]
    if t.targets or any(len(e) != 1 for e in made):
        raise Refused(m[0])
    slot, names = t.new_slot(), [re.sub(r"^an? | token$", "", o) for o in options]
    return [
        f'ChooseWord(from: Named({listing(f"\"{n}\"" for n in names)}), slot: "{slot}")',
        *(f'If(cond: Chose("{slot}", "{n}"), then: [{e}])' for n, [e] in zip(names, made, strict=True)),
    ]  # fmt: skip
