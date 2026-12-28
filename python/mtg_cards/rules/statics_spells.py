"""Static abilities about casting spells and activating abilities: what they cost, who can't, from
where they may be cast, and what they have."""

from __future__ import annotations

import re
from copy import copy

from mtg_cards.parse import (
    COLORS,
    COUNTERS,
    MANA,
    NUM,
    NUMBERS,
    PLAIN,
    Parser,
    Refused,
    Text,
    abilities_in,
    all_of,
    line_rule,
    listing,
    number,
    one_of,
)

from .library import EXILED, exiled_before
from .statics import clause, when_so
from .statics_values import chosen_as_entered, chosen_kind, chosen_player

# ---- Which spells, and whose ----

WHO = (
    r"(?:you|your opponents|opponents|each opponent|an opponent|players|each player|a player|any player|"
    r"enchanted player|enchanted creature's controller|the chosen player|defending player|~'s controller)"
)


def player(p: Parser, word: str) -> str | None:
    """These players, or none if it's anybody."""
    fixed = {
        "you": "You", "your opponents": "Opponents", "opponents": "Opponents",
        "each opponent": "Opponents", "an opponent": "Opponents",
        "enchanted player": "Host(This)", "defending player": "Defender",
        "enchanted creature's controller": "Controller(Host(This))",
    }  # fmt: skip
    if word in fixed:
        return fixed[word]
    if word in ("players", "each player", "a player", "any player"):
        return None
    if word == "the chosen player":
        return chosen_player(p)
    raise Refused(f"player {word!r}")


ZONES = {
    "graveyard": ["Graveyard"], "graveyards": ["Graveyard"], "exile": ["Exile"], "hand": ["Hand"],
    "hands": ["Hand"], "library": ["Library"], "libraries": ["Library"],
}  # fmt: skip
#: Everywhere but in a hand.
ELSEWHERE = ["Library", "Graveyard", "Exile", "Command", "Outside"]
FROM = (
    r"(?:graveyards or libraries|(?:(?:your|their) )?graveyards? or (?:from )?exile|"
    r"(?:your|their|a) (?:graveyards?|hands?|library|libraries)|graveyards|libraries|exile|"
    r"anywhere other than (?:your|their) hands?)"
)


def zones(text: str) -> list[str]:
    if text.startswith("anywhere other than"):
        return ELSEWHERE
    out = []
    for part in re.split(r" or (?:from )?", text):
        out += ZONES[part.rsplit(" ", 1)[-1]]
    return out


class Spells:
    """ "Creature spells with flying you cast from your graveyard"."""

    def __init__(self, p: Parser, phrase: str) -> None:
        self.p = p
        self.by: str | None = None
        #: Whether it says who controls them rather than who casts them.
        self.controlled = False
        self.what: list[str] = []
        self.zones: list[str] = []
        phrase = re.sub(r"^(?:each|all|every) ", "", phrase)
        m = re.fullmatch(r"(?:(.+?) )?[Ss]pells?((?: .+)?)", phrase)
        if not m:
            raise Refused(f"spells {phrase!r}")
        kinds, tail = [m[1]] if m[1] else [], m[2]
        while more := re.match(r",? and ([^ ]+(?: [^ ]+)?) spells?\b", tail):
            kinds.append(more[1])
            tail = tail[more.end() :]
        if kinds:
            groups = [all_of(self.kind(k)) for k in kinds]
            self.what += [one_of(groups)] if len(groups) > 1 else self.kind(kinds[0])
        self.tail(tail)

    def kind(self, k: str) -> list[str]:
        word = k.partition(" ")[0]
        if word[:1].islower() and word.capitalize() in self.p.subtypes:
            k = k[:1].upper() + k[1:]
        down = k.startswith(("face-down ", "Face-down "))
        k = k[len("face-down ") :] if down else k
        if k == "historic":
            return ["Historic"]
        two = re.fullmatch(r"(\w+) or (\w+) (instant or sorcery|\w+)", k)
        if two and two[1] in COLORS and two[2] in COLORS:
            colors = ", ".join(f"Color({COLORS[c]})" for c in (two[1], two[2]))
            return [f"OneOf([{colors}])", *self.kind(two[3])]
        either = re.fullmatch(r"(non[a-z]+|[a-z]+) or ([A-Z][a-z]+)", k)
        if either and either[2] in self.p.subtypes:
            kinds = [Text(self.p).noun(x, card=True) for x in (either[1], either[2])]
            return [one_of([all_of(x) for x in kinds])]
        return [*(["FaceDown"] if down else []), *Text(self.p).noun(k, card=True)]

    def tail(self, tail: str) -> None:
        while tail:
            if m := re.match(rf" ({WHO}) (?:each )?(casts?|controls?)\b", tail):
                if self.by is not None:
                    raise Refused(tail)
                self.by = player(self.p, m[1])
                self.controlled = m[2].startswith("control")
                if self.controlled and self.by is None:
                    raise Refused(tail)
            elif m := re.match(rf" from ({FROM})\b", tail):
                if self.zones:
                    raise Refused(tail)
                self.zones = zones(m[1])
            elif m := re.match(r" with the chosen name\b", tail):
                self.what.append(f'Chosen("{chosen_name(self.p)}")')
            elif m := re.match(r" with the same name as (?:the exiled card|a card exiled with ~)$", tail):  # fmt: skip
                one_ = m[0].endswith("the exiled card")
                if one_ and not exiled_before(Text(self.p), "the exiled card"):
                    raise Refused(tail)
                self.what.append(f"NameOf(Those({EXILED}, [In(Exile)]))")
            elif m := re.match(r" with the same name as an? ([a-z ]+)$", tail):
                self.what.append(f"NameOf(All({listing(Text(self.p).filters(m[1]))}))")
            elif m := re.match(r" of the chosen (color|type)\b", tail):
                slot = (
                    chosen_as_entered(self.p, "a color") if m[1] == "color" else chosen_kind(self.p)
                )
                self.what.append(f'Chosen("{slot}")')
            elif m := re.match(r" with \{X\} in (?:its|their) mana costs?\b", tail):
                self.what.append("HasX")
            elif m := re.match(r" that targets? (.+)$", tail):
                self.what.append(f"Targets({listing(self.targeted(m[1]))})")
            elif m := re.match(r" that(?:'s| is| are|'re) (.+?)(?= you cast\b|$)", tail):
                self.what += self.being(m[1])
            elif m := re.match(r" that shares? a (creature type|color) with ~", tail):
                shares = "SharesCreatureType" if "type" in m[1] else "SharesColor"
                self.what.append(f"{shares}(This)")
            elif m := re.match(r" with ([a-z]+) or ([a-z]+)$", tail):
                if m[1] not in PLAIN or m[2] not in PLAIN:
                    raise Refused(tail)
                self.what.append(f"OneOf([Has({PLAIN[m[1]]}), Has({PLAIN[m[2]]})])")
            elif m := re.match(r" with power or toughness (\d+) or (less|greater)\b", tail):
                how = "Le" if m[2] == "less" else "Ge"
                self.what.append(f"OneOf([Power({how}, N({m[1]})), Toughness({how}, N({m[1]}))])")
            elif m := re.match(
                r" with mana value (less than or equal to|equal to|less than|greater than) "
                r"(the number of .+?)(?= from (?:your|exile)|$)",
                tail,
            ):
                how = {"less than or equal to": "Le", "equal to": "Eq", "less than": "Lt"}.get(
                    m[1], "Gt"
                )
                self.what.append(f"ManaValue({how}, {Text(self.p).value(m[2])})")
            elif m := re.match(r" that (?:has|have) an Adventure\b", tail):
                self.what.append("HasAdventure")
            elif m := re.match(rf" (?:with|without) .+?(?= {WHO} (?:casts?|controls?)\b| from |$)", tail):  # fmt: skip
                found = Text(self.p).filters("card" + m[0], "card")
                self.what += [f for f in found if not f.startswith("In(")]
            else:
                raise Refused(f"spells {tail!r}")
            tail = tail[m.end() :]

    def targeted(self, text: str) -> list[str]:
        """What they target: "~", "you or a creature you control"."""
        if text == "~":
            return ["This"]
        if text in ("enchanted creature", "equipped creature"):
            return ["Among(Host(This))"]
        if text == "you":
            return ["Among(You)"]
        if m := re.fullmatch(r"you or (.+)", text):
            return [f"OneOf([Among(You), {all_of(self.targeted(m[1]))}])"]
        if m := re.fullmatch(r"(?:an?|one or more) (.+)", text):
            found = Text(self.p).filters(m[1])
            return found if any(f.startswith("In(") for f in found) else ["In(Battlefield)", *found]
        raise Refused(f"targets {text!r}")

    def being(self, text: str) -> list[str]:
        if m := re.fullmatch(rf"(?:exactly )?({NUM}) (or more )?colors", text):
            how = "Ge" if m[2] else "Eq"
            if text.startswith("exactly") == bool(m[2]):
                raise Refused(text)
            n = NUMBERS[m[1]]
            if (n, how) == (1, "Ge"):
                return ["Not(Colorless)"]
            if (n, how) == (2, "Ge"):
                return ["Multicolored"]
            return [f"ColorCount({how}, N({n}))"]
        return Text(self.p).noun(text, card=True)

    def affected(self) -> str:
        if self.controlled:
            raise Refused("control rather than cast")
        parts = [f"cast_by: {self.by}"] if self.by else []
        parts += [f"what: {listing(self.what)}"] if self.what else []
        parts += [f"from: {listing(self.zones)}"] if self.zones else []
        return f"Spells({', '.join(parts)})"

    def on_the_stack(self) -> list[str]:
        """Filters for those that have been cast."""
        if self.by and not self.controlled:
            raise Refused("cast rather than control")
        out = ["Spell", *self.what, *([f"ControlledBy({self.by})"] if self.by else [])]
        if self.zones == ELSEWHERE:
            out.append("Not(CastFrom(Hand))")
        elif self.zones:
            out.append(one_of([f"CastFrom({z})" for z in self.zones]))
        return out

    def cast(self, who: str) -> str:
        """The event that somebody casts one of these."""
        what = list(self.what)
        if any(w.startswith("Targets(") for w in what):
            raise Refused("targets")
        if self.zones == ELSEWHERE:
            what.append("Not(CastFrom(Hand))")
        elif self.zones:
            what.append(one_of([f"CastFrom({z})" for z in self.zones]))
        return f"Casts(who: {who}{f', what: {listing(what)}' if what else ''})"


def chosen_name(p: Parser) -> str:
    """The slot of the one name that is chosen as this enters."""
    found = re.findall(r"\bchooses? (?:an? |any )?[a-z, ]*?(?:card )?names?\b", p.about, re.I)
    if re.search(r"^Hidden agenda", p.about, re.M) and not found:
        return "name"  # [CR 702.106a]
    if len(found) != 1 or not re.search(
        r"^As ~ enters, (?:[^.]*, (?:then )?)?choose (?:an? |any )[a-z, ]*?name\b", p.about, re.M
    ):
        raise Refused("which name was chosen")
    return "name"


# ---- Which abilities ----

WORDS = {
    "equip": "Equip", "cycling": "Cycling", "ninjutsu": "Ninjutsu", "boast": "Boast",
    "unearth": "Unearth", "power-up": "PowerUp", "exhaust": "Exhaust", "channel": "Channel",
}  # fmt: skip


def some_abilities(p: Parser, phrase: str) -> str:
    """ "Activated abilities of creatures you control", "equip abilities you activate"."""
    m = re.fullmatch(
        rf"(?:(activated|loyalty|{'|'.join(WORDS)}) )?abilities((?: of .+?)?)"
        rf"(?: ({WHO}) activates?)?",
        phrase,
    )
    if not m:
        raise Refused(f"abilities {phrase!r}")
    parts = []
    if m[3] and (who := player(p, m[3])):
        parts.append(f"activated_by: {who}")
    if m[2]:
        of = m[2].removeprefix(" of ")
        if of == "sources with the chosen name":
            parts.append(f'of: [Chosen("{chosen_name(p)}")]')
        elif of == "~":
            parts.append("of: [This]")
        elif re.fullmatch(r"(?:enchanted|equipped) \w+", of):
            parts.append("of: [Among(Host(This))]")
        else:
            parts.append(f"of: {listing(Text(p).filters(of))}")
    if m[1] == "loyalty":
        parts.append("loyalty: true")
    elif m[1] in WORDS:
        parts.append(f"word: {WORDS[m[1]]}")
    elif not m[1] and not m[3]:
        raise Refused(f"abilities {phrase!r}")
    return f"Abilities({', '.join(parts)})"


def but_mana(of: str) -> str:
    """ "Unless they're mana abilities"."""
    inner = of[len("Abilities(") : -1]
    return f"Abilities({inner}{', ' if inner else ''}mana: false)"


# ---- What they cost ----

ONLY_COLORED = (
    r"This effect reduces only the amount of (?:colored|white|blue|black|red|green) mana you pay"
)
LEAVES_ONE = r"This effect can't reduce the mana in that cost to less than one mana"
COST = re.compile(
    rf"costs? ((?:{MANA})+|\{{X\}}) (less|more) to (?:cast|activate)(?: for each (.+?))?"
    rf"(?:, where X is ([^.]+?))?(?:\. ({ONLY_COLORED}|{LEAVES_ONE}))?"
)


def change(t: Text, of: str, cost: str) -> str:
    """ "Costs {1} less to cast for each artifact you control", of these."""
    m = COST.fullmatch(cost)
    if not m:
        raise Refused(f"cost {cost!r}")
    mana, times = m[1], None
    if (mana == "{X}") != bool(m[4]) or m[3] and m[4]:
        raise Refused(cost)
    if m[4]:
        mana, times = "{1}", t.value(m[4])
    elif m[3]:
        times = t.each(m[3])
    how = ""
    if m[5]:
        if m[2] == "more":
            raise Refused(cost)
        how = ", colored_only: true" if "only the amount" in m[5] else ", leaves_one: true"
    by = f'Less(mana: "{mana}"{how})' if m[2] == "less" else f'More([Mana("{mana}")])'
    return f"CostChange(of: {of}, by: {by}{f', times: {times}' if times else ''})"


def about_others(p: Parser, text: str) -> Text:
    """For what is about this permanent and changes the costs of something else."""
    if re.search(r"\bit\b|\bits\b", text):
        raise Refused(f"what 'it' is in {text!r}")
    return Text(p)


@clause(r"(.*?\bspells?(?: .+?)?) (costs? .+? to cast.*)")
def spells_cost(p: Parser, m: re.Match[str]) -> list[str]:
    if m[1] == "this spell":
        raise Refused("this spell")
    if turn := re.fullmatch(r"(.+) except during its controller's turn", m[2]):
        found = change(Text(p), Spells(p, m[1]).affected(), turn[1])
        return when_so([found], "Not(TurnOf(TriggeringPlayer))")
    return [change(about_others(p, m[2]), Spells(p, m[1]).affected(), m[2])]


NTH = {"first": 0, "second": 1, "third": 2}


@clause(
    r"the (first|second|third) (.*?spell(?: .+?)?) (you|each opponent|each player) casts? "
    r"(?:(from .+?) )?(each turn|during each of your turns|during each opponent's turn) (costs? .+)"
)
def nth_spell_costs(p: Parser, m: re.Match[str]) -> list[str]:
    spells = Spells(p, m[2] + (f" {m[4]}" if m[4] else ""))
    who = player(p, m[3])
    spells.by = who
    # The one that is being cast doesn't count yet. [CR 601.2i]
    before = spells.cast("TriggeringPlayer" if m[3] != "you" else "You")
    cond = f"Compare(HowOften(when: {before}), Eq, N({NTH[m[1]]}))"
    if m[5] != "each turn":
        cond = f"AllOf([TurnOf({'You' if 'your' in m[5] else 'Opponents'}), {cond}])"
    return when_so([change(about_others(p, m[6]), spells.affected(), m[6])], cond)


@clause(
    r"((?:.+ )?abilities(?: .+?)?) (costs? .+? to activate.*?)( unless they're mana abilities)?"
)
def abilities_cost(p: Parser, m: re.Match[str]) -> list[str]:
    of = some_abilities(p, m[1])
    return [change(about_others(p, m[2]), but_mana(of) if m[3] else of, m[2])]


@clause(rf"(equip|cycling|unearth|ninjutsu) costs you pay cost ({MANA}) (less|more)")
def word_costs(p: Parser, m: re.Match[str]) -> list[str]:
    of = f"Abilities(activated_by: You, word: {WORDS[m[1]]})"
    return [change(Text(p), of, f"cost {m[2]} {m[3]} to activate")]


# ---- This spell itself ----


def own(p: Parser) -> Text:
    return Text(p, it="This", has_x=p.card_x)


def when_cast(p: Parser, text: str) -> str:
    """What has to be so for this spell as it is cast."""
    times = {
        "during your turn": "TurnOf(You)",
        "during your end step": "AllOf([TurnOf(You), During(End)])",
        "during an opponent's turn": "TurnOf(Opponents)",
    }
    if text in times:
        return times[text]
    if m := re.fullmatch(r"(?:if|as long as) it targets (.+)", text):
        spells = Spells(p, "spells")
        return f"Is(This, [Targets({listing(spells.targeted(m[1]))})])"
    if m := re.fullmatch(r"(?:if|as long as) (.+)", text):
        return own(p).condition(m[1])
    raise Refused(f"when {text!r}")


WHEN = r"(?:if|as long as|during) .+"


@line_rule(rf"This spell (costs [^.]+? to cast)(?: ({WHEN}))?((?:\. This effect [^.]+)?)\.")
@line_rule(r"(If) ([^,]+(?:, [^,]+)*), this spell (costs [^.]+ to cast)\.")
def this_costs(p: Parser, m: re.Match[str]) -> list[str]:
    if m[1] == "If":
        cost, when, after = m[3], f"if {m[2]}", ""
    else:
        cost, when, after = m[1], m[2], m[3]
    # What belongs to a number ("for each creature that died this turn") was read with it.
    found = [change(own(p), "This", cost + after)]
    return when_so(found, when_cast(p, when)) if when else found


@line_rule(r"This spell (costs [^.]+? to cast (?:for each|, where X is) [^.]+)\.")
@line_rule(r"This spell (costs \{X\} less to cast, where X is [^.]+)\.")
def this_costs_for_each(p: Parser, m: re.Match[str]) -> list[str]:
    return [change(own(p), "This", m[1])]


@line_rule(
    rf"This spell (costs {MANA} less to cast) (if [^.]+?)(?: and|\. It also costs) ({MANA}) less to cast"
    rf" (if [^.]+)\."
)
def this_costs_twice(p: Parser, m: re.Match[str]) -> list[str]:
    out = []
    for cost, when in ((m[1], m[2]), (f"costs {m[3]} less to cast", m[4])):
        out += when_so([change(own(p), "This", cost)], when_cast(p, when))
    return out


@line_rule(rf"This spell costs ({NUM}|\d+) life more to cast for each target\.")
def life_for_targets(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"CostChange(of: This, by: More([Life({number(m[1])})]), times: Targets)"]


# ---- What can't be cast or activated ----


@clause(rf"({WHO}) can't cast (.*?spells(?: .+)?)")
def cant_cast(p: Parser, m: re.Match[str]) -> list[str]:
    spells = Spells(p, m[2])
    if spells.by is not None:
        raise Refused(m[0])
    spells.by = player(p, m[1])
    return [f"Cant(what: Use({spells.affected()}))"]


@clause(r"(.*?spells(?: .+?)?) can't be cast")
def cant_be_cast(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Cant(what: Use({Spells(p, m[1]).affected()}))"]


@clause(rf"({WHO}) can't cast more than (one|two) (.*?)spells? each turn")
def cast_limit(p: Parser, m: re.Match[str]) -> list[str]:
    who = player(p, m[1]) or "Players"
    n = NUMBERS[m[2]]
    if not m[3]:
        return [f"Cant(what: CastMoreThan(who: {who}, each_turn: {n}))"]
    spells = Spells(p, m[3] + "spells")
    if who == "You":
        spells.by = "You"
        cond = f"Compare(HowOften(when: {spells.cast('You')}), Ge, N({n}))"
        return [f"Cant(what: Use({spells.affected()}), only_if: {cond})"]
    if n != 1:
        raise Refused(m[0])
    # Those who have cast one already.
    these = {"Players": "Player", "Opponents": "Opponent"}.get(who)
    if not these:
        raise Refused(m[0])
    spells.by = f"All([{these}, Happened(when: {spells.cast('Players')}, to: Player)])"
    return [f"Cant(what: Use({spells.affected()}))"]


@clause(r"((?:.+ )?abilities(?: .+?)?) can't be activated( unless they're mana abilities)?")
def cant_activate(p: Parser, m: re.Match[str]) -> list[str]:
    of = some_abilities(p, m[1])
    return [f"Cant(what: Use({but_mana(of) if m[2] else of}))"]


@clause(
    rf"({WHO}) can't (cast (?:.+ )?spells or )?activate ((?:.+ )?abilities(?: of [^,]+(?:, [^,]+)*)?)"
    r"( (?:unless they're|that aren't) mana abilities)?"
)
def cant_use(p: Parser, m: re.Match[str]) -> list[str]:
    who = player(p, m[1])
    out = []
    if m[2]:
        out += cant_cast_these(p, who, m[2].removeprefix("cast ").removesuffix(" or "))
    said = re.fullmatch(r"(activated |loyalty )?abilities(?: of (.+))?", m[3])
    if not said:
        raise Refused(m[0])
    parts = [f"activated_by: {who}"] if who else []
    if said[2]:
        parts.append(f"of: {listing(Text(p).filters(said[2]))}")
    if said[1] == "loyalty ":
        parts.append("loyalty: true")
    of = f"Abilities({', '.join(parts)})"
    return [*out, f"Cant(what: Use({but_mana(of) if m[4] else of}))"]


def cant_cast_these(p: Parser, who: str | None, phrase: str) -> list[str]:
    spells = Spells(p, phrase)
    if spells.by is not None:
        raise Refused(phrase)
    spells.by = who
    return [f"Cant(what: Use({spells.affected()}))"]


@clause(
    r"((?:enchanted|equipped) \w+)'s activated abilities can't be activated( unless they're mana abilities)?"
)
def its_abilities(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Cant(what: Use(Abilities(of: [Among(Host(This))]{', mana: false' if m[2] else ''})))"]


@clause(
    r"(enchanted (?:creature|permanent|artifact|land)) (.+?),? and its activated abilities can't be activated"
    r"( unless they're mana abilities)?"
)
def and_its_abilities(p: Parser, m: re.Match[str]) -> list[str]:
    said = m[2].removesuffix(",")
    first = p.static(
        f"{m[1].replace('permanent', 'creature') if 'attack' in said else m[1]} {said}."
    )
    return [
        *first,
        f"Cant(what: Use(Abilities(of: [Among(Host(This))]{', mana: false' if m[3] else ''})))",
    ]


# ---- Countering ----


@clause(r"(.*?spells(?: .+?)?) can't be countered")
def cant_be_countered(p: Parser, m: re.Match[str]) -> list[str]:
    if both := re.fullmatch(r"spells and abilities (.+) controls?", m[1]):
        who = player(p, both[1])
        if not who:
            raise Refused(m[0])
        return [f"Cant(what: BeCountered([ControlledBy({who})]))"]
    return [f"Cant(what: BeCountered({listing(Spells(p, m[1]).on_the_stack())}))"]


# ---- From where, and as though ----

#: The names of the zones in what is said of the player's own.
OWN = {"your graveyard": "Graveyard", "the top of your library": "Library"}


def no_lands(spells: Spells) -> list[str]:
    """What can be cast. A card that is like this can be a land as well."""
    if any("Type(Instant), Type(Sorcery)" in f and "Not(" not in f for f in spells.what):
        return spells.what
    return [*spells.what, "Not(Type(Land))"]


@clause(
    r"(once during each of your turns, )?you may (?:play ((?:[A-Za-z]+ )?lands|Plains|Islands|Swamps|Mountains|Forests)"
    r"(?: and cast (.*?)spells([^.]*?))?|cast (.*?)spells(.*?)|(play) cards)"
    r" from (your graveyard|the top of your library)"
)
def play_from(p: Parser, m: re.Match[str]) -> list[str]:
    where, once = OWN[m[8]], ", once: true" if m[1] else ""
    kinds, every = [], bool(m[7])
    if m[2]:
        kinds.append(all_of(Text(p).filters(m[2])))
    kind, more = (m[5], m[6]) if m[5] is not None else (m[3], m[4])
    if kind is not None:
        spells = Spells(p, f"{kind}spells{more or ''}")
        if spells.by or spells.zones:
            raise Refused(m[0])
        every = not spells.what and m[2] == "lands"
        # Something has to say that lands can't be cast: an artifact land is an artifact card.
        kinds.append(all_of(spells.what if m[2] == "lands" and spells.what else no_lands(spells)))
    what = [] if every else [one_of(kinds)] if len(kinds) > 1 or m[2] else no_lands(spells)
    return [f"MayPlayFrom(from: {where}, what: {listing(what)}{once})"]


@clause(
    r"(once during each of your turns, )?you may (play|cast) an? (.+?) from (your graveyard|the top of your library)"
)
def play_one_from(p: Parser, m: re.Match[str]) -> list[str]:
    if not m[1]:
        raise Refused(m[0])
    if m[2] == "play":
        if m[3] != "land":
            raise Refused(m[0])
        what = ["Type(Land)"]
    else:
        spells = Spells(p, m[3])
        if spells.by or spells.zones:
            raise Refused(m[0])
        what = no_lands(spells)
    return [f"MayPlayFrom(from: {OWN[m[4]]}, what: {listing(what)}, once: true)"]


@clause(r"you may look at the top card of your library any time(, and you may .+)?")
def look_at_top(p: Parser, m: re.Match[str]) -> list[str]:
    from .statics import sentence

    more = sentence(p, m[1].removeprefix(", and ")) if m[1] else []
    return ["Shows(what: Top(), to: You)", *more]


@clause(r"play with the top card of your library revealed")
def revealed_top(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Shows(what: Top())"]


@clause(r"players play with the top card of their libraries revealed")
def revealed_tops(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Shows(what: Top(of: Players))"]


@clause(r"(players|your opponents) play with their hands revealed")
def revealed_hands(p: Parser, m: re.Match[str]) -> list[str]:
    whose = ", OwnedBy(Opponents)" if m[1] != "players" else ""
    return [f"Shows(what: All([In(Hand){whose}]))"]


@clause(r"enchanted player plays with their hand revealed")
def revealed_hand(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Shows(what: All([In(Hand), OwnedBy(Host(This))]))"]


@clause(r"you may look at face-down creatures you don't control any time")
def look_at_face_down(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Shows(what: All([Type(Creature), FaceDown, Not(ControlledBy(You))]), to: You)"]


@clause(rf"({WHO}) may cast (.*?spells(?: .+?)?) as though they had flash")
def with_flash(p: Parser, m: re.Match[str]) -> list[str]:
    spells = Spells(p, m[2])
    if spells.by is not None:
        raise Refused(m[0])
    spells.by = player(p, m[1])
    return [f"AsThoughFlash(of: {spells.affected()})"]


@clause(rf"you may pay ({MANA}|\{{0\}}) rather than pay the mana cost for (.*?spells(?: .+)?)")
def other_cost(p: Parser, m: re.Match[str]) -> list[str]:
    spells = Spells(p, m[2])
    if spells.by != "You":
        raise Refused(m[0])
    cost = f'AlternativeCost(cost: [Mana("{m[1]}")])'
    return [f"AsCast(of: {spells.affected()}, gain: [Gain([{cost}])])"]


#: Keywords that matter while something is cast, or when it was.
CAST_WORDS = (
    "Affinity", "Convoke", "Delve", "Improvise", "Cascade", "Storm", "Replicate", "Casualty", "Conspire",
    "Demonstrate", "Buyback", "Rebound", "Kicker", "Splice", "Flash", "Gravestorm", "Evoke", "Emerge",
    "Bargain", "Offering", "Assist", "Offspring", "Waterbend",
    "Prowl", "Freerunning", "Ripple", "Blitz", "WebSlinging",
)  # fmt: skip


#: Keywords with an ability that triggers as the spell becomes cast. If what gave them has left by then,
#: perhaps to pay for that very spell, they are gone too, whatever was paid. [CR 611.3a, 601.2i]
AT_LAST = (
    "Cascade", "Storm", "Gravestorm", "Ripple", "Demonstrate", "Conspire", "Casualty", "Replicate",
)  # fmt: skip


def have_as_cast(spells: Spells, have: list[str], first: int | None = None) -> str:
    """Spells that you cast have this, or only the first, the second .. of them each turn."""
    if not all(re.match(rf"(?:Keyword\(|Named\(word: )(?:{'|'.join(AT_LAST)})\b", h) for h in have):
        return f"AsCast(of: {spells.affected()}, gain: [Gain({listing(have)})])"
    if spells.by != "You":
        raise Refused("whose spells have that")
    if any("word: Replicate" in h and "ManaCostOf(" in h for h in have):
        raise Refused("a replicate cost that is its mana cost: the engine never offers that")
    controlled = copy(spells)
    controlled.controlled = True
    what = ["In(Stack)", *controlled.on_the_stack()]
    if first is not None:
        # Before it is cast, how many were cast already, and then how many of those came before it.
        before = f"Compare(HowOften(when: {spells.cast('You')}), Eq, N({first}))"
        like = listing(f for f in what[2:] if f != "ControlledBy(You)")
        earlier = (
            f'Compare(EarlierCasts(of: Slot("candidate"), who: You, what: {like}), Eq, N({first}))'
        )
        what.append(
            f"OneOf([AllOf([Not(WasCast(You)), Where({before})]), AllOf([WasCast(You), Where({earlier})])])"
        )
    return f"Static(what: {listing(what)}, does: [Gain({listing(have)})])"


@clause(r"(.*?spells?(?: .+?)?) (?:have|has) (.+)")
def spells_have(p: Parser, m: re.Match[str]) -> list[str]:
    """Those that you cast have it as you cast them, and those that you control as long as this is so."""
    spells = Spells(p, m[1])
    have = abilities_in(Text(p), m[2])
    if spells.controlled:
        # Rebound matters only as the spell resolves. [CR 702.88a]
        early = "|".join(w for w in CAST_WORDS if w != "Rebound")
        if any(re.match(rf"(?:Keyword\(|Named\(word: )(?:{early})\b", h) for h in have):
            raise Refused("too late to have that")
        return [
            f"Static(what: {listing(['In(Stack)', *spells.on_the_stack()])}, does: [Gain({listing(have)})])"
        ]
    if spells.by != "You" or not all(
        re.match(rf"(?:Keyword\(|Named\(word: )(?:{'|'.join(CAST_WORDS)})\b", h) for h in have
    ):
        raise Refused(m[0])
    return [have_as_cast(spells, have)]


# ---- This card from somewhere else ----

COUNTED = rf"(?:(?:{NUM}) )?(?:additional )?(?:{COUNTERS}) counters? on it"


@line_rule(
    r"You may cast (?:this card|~) from (your graveyard|exile|your graveyard or from exile)"
    r"(?: (?P<when>(?:as long as|if) (?!you pay)[^.]+?))?"
    r"(?: by (?P<cost>[^.]+?) (?P<how>in addition to paying its other costs|rather than paying its mana cost))?"
    rf"(?:\. If you do, (?:it|~) enters with (?P<with>{COUNTED}))?\."
)
def cast_again(p: Parser, m: re.Match[str]) -> list[str]:
    where = {"your graveyard": "[Graveyard]", "exile": "[Exile]"}.get(m[1], "[Graveyard, Exile]")
    parts = [f"zones: {where}"]
    if m["when"]:
        parts.append(f"only_if: {when_cast(p, m['when'])}")
    if m["cost"]:
        cost = gerunds(p, m["cost"])
        parts.append(f"{'plus' if 'addition' in m['how'] else 'paying'}: {listing(cost)}")
    if not m["with"]:
        return [f"MayCastFrom({', '.join(parts)})"]
    counters = re.fullmatch(
        rf"(?:({NUM}) )?(?:additional )?({COUNTERS}) counters? on it", m["with"]
    )
    assert counters
    n = number(counters[1]) if counters[1] else "N(1)"
    count = "" if n == "N(1)" else f", count: {n}"
    return [
        f'MayCastFrom({", ".join(parts)}, name: "again")',
        f'Replace(would: Enter(), only_if: Paid("again"), does: [Counters(kind: "{counters[2]}"{count})])',
    ]


VERBS = {
    "paying": "Pay", "discarding": "Discard", "sacrificing": "Sacrifice", "exiling": "Exile",
    "removing": "Remove", "tapping": "Tap", "returning": "Return",
}  # fmt: skip


def gerunds(p: Parser, text: str) -> list[str]:
    """A cost: "paying {3}{R} and exiling four other cards from your graveyard"."""
    parts = re.split(rf",? and (?={'|'.join(VERBS)})|, (?={'|'.join(VERBS)})", text)
    out: list[str] = []
    for part in parts:
        word, _, rest = part.partition(" ")
        if word not in VERBS:
            raise Refused(f"cost {text!r}")
        said = rest if word == "paying" and rest.startswith("{") else f"{VERBS[word]} {rest}"
        found, zone = Text(p).cost(said)
        if zone != "Battlefield" or re.search(r"\bX\b", str(found)):
            raise Refused(f"cost {text!r}")
        out += found
    return out


@line_rule(
    r"If this card is in your opening hand, you may begin the game with it on the battlefield\."
)
def leyline(p: Parser, m: re.Match[str]) -> list[str]:
    return ["OpeningHand(effects: [Move(what: This, to: Battlefield)])"]


@line_rule(r"A deck can have any number of cards named ~\.")
def any_number(p: Parser, m: re.Match[str]) -> list[str]:
    return ["DeckRule(Copies(None))"]


@line_rule(rf"A deck can have up to ({NUM}) cards named ~\.")
def up_to_so_many(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"DeckRule(Copies(Some({NUMBERS[m[1]]})))"]


@line_rule(r"~ can be your commander\.")
def can_lead(p: Parser, m: re.Match[str]) -> list[str]:
    return ["DeckRule(CanBeCommander)"]


# ---- When this spell can be cast ----

SEASONS = {
    "during combat": "Combat(during: true)",
    "during combat before blockers are declared": "Combat(during: true, before: Some(DeclareBlockers))",
    "during combat after blockers are declared": "Combat(during: true, after: Some(DeclareBlockers))",
    "before combat or during combat before blockers are declared": "Combat(before: Some(DeclareBlockers))",
    "before attackers are declared": "Combat(before: Some(DeclareAttackers))",
    "before blockers are declared": "Combat(before: Some(DeclareBlockers))",
    "before the combat damage step": "Combat(before: Some(CombatDamage))",
    "after combat": "Combat(after: Some(PostcombatMain))",
    "during the declare attackers step": "During(DeclareAttackers)",
    "during the declare blockers step": "During(DeclareBlockers)",
    "during your declare attackers step": "AllOf([TurnOf(You), During(DeclareAttackers)])",
    "during your turn": "TurnOf(You)",
    "during an opponent's turn": "TurnOf(Opponents)",
    "during an opponent's turn, before attackers are declared":
        "AllOf([TurnOf(Opponents), Combat(before: Some(DeclareAttackers))])",
    "during an opponent's upkeep": "AllOf([TurnOf(Opponents), During(Upkeep)])",
    "during an opponent's turn after their upkeep step": "AllOf([TurnOf(Opponents), After(Upkeep)])",
    "during your end step": "AllOf([TurnOf(You), During(End)])",
    "during your upkeep": "AllOf([TurnOf(You), During(Upkeep)])",
    "if you've been attacked this step":
        "Happened(when: Attacks(what: [], whom: [Among(You)]), during: Combat)",
}  # fmt: skip


@line_rule(r"Cast this spell only ([^.]+)\.")
def only_then(p: Parser, m: re.Match[str]) -> list[str]:
    out = []
    for part in re.split(r" and only ", m[1]):
        if part in SEASONS:
            out.append(SEASONS[part])
        elif turn := re.fullmatch(r"(.+?) on (your|an opponent's) turn(| .+)", part):
            found = SEASONS.get(turn[1] + turn[3])
            if not found:
                raise Refused(part)
            out.append(f"AllOf([TurnOf({'You' if turn[2] == 'your' else 'Opponents'}), {found}])")
        else:
            out.append(when_cast(p, part))
    # "After combat" and the like are said of the turn, and not of one's own.
    return [f"CastOnlyIf({out[0] if len(out) == 1 else f'AllOf({listing(out)})'})"]
