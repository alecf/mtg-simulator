"""Static abilities that hardly any other card has: what was done this turn, what things are named, and
what a color or a type decides."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    COLORS,
    COUNTERS,
    GIVER,
    MANA,
    NUM,
    NUMBERS,
    Parser,
    Refused,
    Text,
    abilities_in,
    line_rule,
    listing,
    more,
    predicates,
    rule,
)

from .statics import clause, when_so
from .statics_combat import creatures
from .statics_entering import ENTERS, choice, first
from .statics_spells import WHO, player

HOST = "[Among(Host(This))]"
WORN = r"(?:enchanted|equipped) (?:creature|permanent|land|artifact)"
BASICS = ("Plains", "Island", "Swamp", "Mountain", "Forest")

# ---- What was done this turn ----

ACTS = {"scried": "Scry", "surveilled": "Surveil"}


@more("condition", r"you've (scried|surveilled)(?: or (scried|surveilled))? this turn")
def looked(t: Text, m: re.Match[str]) -> str:
    found = [f"Happened(when: Does(act: {ACTS[w]}, who: You))" for w in m.groups() if w]
    return found[0] if len(found) == 1 else f"AnyOf({listing(found)})"


@more("condition", rf"you've rolled ({NUM}) or more dice this turn")
def rolled(t: Text, m: re.Match[str]) -> str:
    return f"Compare(HowOften(when: Rolls(who: You)), Ge, N({NUMBERS[m[1]]}))"


@more("condition", rf"you've put one or more ({COUNTERS}) counters on (~|an? [^,.]+?) this turn")
def has_put(t: Text, m: re.Match[str]) -> str:
    what = ["This"] if m[2] == "~" else t.filters(m[2].partition(" ")[2])
    return f'Happened(when: CountersPut(kind: "{m[1]}", what: {listing(what)}, by: You))'


@more("value", r"the total (?:life lost by your opponents|amount of life your opponents have lost) this turn")  # fmt: skip
def all_they_lost(t: Text, m: re.Match[str]) -> str:
    return "LifeLost(Opponents)"


@more("value", r"the greatest number of cards an opponent has drawn this turn")
def most_drawn(t: Text, m: re.Match[str]) -> str:
    return 'Most(of: Opponents, each: HowOften(when: Draws(who: Slot("it"))))'


@more("each", r"creature you attacked with this turn")
def went_out(t: Text, m: re.Match[str]) -> str:
    return "AttackedWith(You)"


@more("condition", r"your life total is greater than or equal to your starting life total")
def unhurt(t: Text, m: re.Match[str]) -> str:
    return "Compare(Life(You), Ge, StartingLife)"


@more("condition", rf"there are ({NUM}) or more mana values among (.+)")
def many_values(t: Text, m: re.Match[str]) -> str:
    return f"Compare({t.value(f'the number of different mana values among {m[2]}')}, Ge, N({NUMBERS[m[1]]}))"


@clause(
    r"as long as you haven't activated an exhaust ability this turn, you may activate exhaust abilities as though they"
    r" haven't been activated"
)
def once_more(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.177b]"""
    return ["AsThoughUnused(word: Exhaust, only_if: Not(HasActivated(You, Exhaust)))"]


# ---- Descriptions ----


@more("filters", r"(.+?) without flying or (plains|island|swamp|mountain|forest)walk")
def neither(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    walk = f'Landwalk([Subtype("{m[2].title()}")])'
    return [*t.filters(m[1], zone), "Not(Has(Flying))", f"Not(HasExactly({walk}))"]


@more("filters", r"(.+?) the monarch controls")
def of_monarch(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1], zone), "ControlledBy(All([Player, Holds(Monarch)]))"]


@more("filters", r"cards your opponents own in exile")
def exiled_theirs(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return ["In(Exile)", "OwnedBy(Opponents)"]


@more("each", r"card your opponents own in exile")
def each_exiled(t: Text, m: re.Match[str]) -> str:
    return "Count(All([In(Exile), OwnedBy(Opponents)]))"


@more("each", r"card with cycling in your graveyard")
def each_cycler(t: Text, m: re.Match[str]) -> str:
    """Typecycling is a kind of cycling. [CR 702.29f]"""
    return "Count(All([In(Graveyard), OwnedBy(You), OneOf([Has(Cycling), Has(Typecycling)])]))"


@more("quality", rf"permanents with ({COUNTERS}) counters on them")
def marked(p: Parser, m: re.Match[str]) -> list[str]:
    return [f'HasCounter("{m[1]}")']


# ---- Symbols and types ----


@clause(
    r"(each .+?) gets \+1/\+1 for each (white|blue|black|red|green) mana symbol in its mana cost"
)
def by_symbols(p: Parser, m: re.Match[str]) -> list[str]:
    n = f'ManaSymbols([{COLORS[m[2]]}], Slot("it"))'
    what = listing(creatures(p, m[1]))
    return [f"Static(what: {what}, does: [Boost(power: {n}, toughness: {n})])"]


@clause(r"for each basic land type among lands you control, ~ has landwalk of that type")
def walks_like_them(p: Parser, m: re.Match[str]) -> list[str]:
    out = []
    for kind in BASICS:
        so = f'Exists([Type(Land), Subtype("{kind}"), ControlledBy(You)])'
        walk = f'Landwalk([Subtype("{kind}")])'
        out.append(f"Static(what: [This], only_if: {so}, does: [Gain([{walk}])])")
    return out


@clause(r"each (creature|permanent) with the greatest mana value has (protection from [^.]+)")
def favored(p: Parser, m: re.Match[str]) -> list[str]:
    kind = Text(p).filters(m[1])
    most = f"ManaValue(Ge, Highest(ManaValue, All({listing(kind)})))"
    have = listing(abilities_in(Text(p), m[2]))
    return [f"Static(what: {listing([*kind, most])}, does: [Gain({have})])"]


# ---- What is paid ----

PAID = "Buyback|Blitz|Dash|Escape|Evoke|Bestow|Spectacle|Mutate|Overload|Kicker"


@clause(
    rf"((?i:{PAID})) costs (you pay |your opponents pay |)cost ({MANA}) (less|more)"
    r"( for each time you've cast your commander from the command zone this game)?"
)
def named_costs(p: Parser, m: re.Match[str]) -> list[str]:
    """Of the spells that are cast for that. [CR 118.7]"""
    if m[4] == "less" and m[1].title() in ("Buyback", "Kicker"):
        # The engine would take it off all that the spell costs, not only off what is paid for that.
        raise Refused(m[0])
    who = {"you pay ": "cast_by: You, ", "your opponents pay ": "cast_by: Opponents, "}.get(
        m[2], ""
    )
    by = f'Less(mana: "{m[3]}")' if m[4] == "less" else f'More([Mana("{m[3]}")])'
    times = ", times: CommanderCasts" if m[5] else ""
    return [f'CostChange(of: Spells({who}paid: "{m[1].title()}"), by: {by}{times})']


@line_rule(
    r"As long as you've discarded a card this turn, you may pay ((?:\{[^}]+\})+) to cast this spell\."
)
def after_discarding(p: Parser, m: re.Match[str]) -> list[str]:
    """It has no mana cost to pay otherwise. [CR 118.6]"""
    return [f'AlternativeCost(cost: [Mana("{m[1]}")], only_if: Discarded(You))']


@clause(r"each spell a player casts costs \{1\} more to cast for each other spell that player has cast this turn")  # fmt: skip
def damped(p: Parser, m: re.Match[str]) -> list[str]:
    """The one that is being cast doesn't count yet. [CR 601.2i]"""
    n = "HowOften(when: Casts(who: TriggeringPlayer))"
    return [f'CostChange(of: Spells(), by: More([Mana("{{1}}")]), times: {n})']


@clause(rf"~'s equip ability costs ({MANA}) less to activate if it targets an? ([^,.]+)")
def easy_to_wear(p: Parser, m: re.Match[str]) -> list[str]:
    at = listing(["In(Battlefield)", *Text(p).filters(m[2])])
    of = f"Abilities(of: [This], word: Equip, targets: {at})"
    return [f'CostChange(of: {of}, by: Less(mana: "{m[1]}"))']


# ---- What can't be ----


@clause(rf"({WHO}) can't cast spells or activate abilities that aren't mana abilities")
def silent(p: Parser, m: re.Match[str]) -> list[str]:
    who = player(p, m[1])
    return [
        f"Cant(what: Use(Spells({f'cast_by: {who}' if who else ''})))",
        f"Cant(what: Use(Abilities({f'activated_by: {who}, ' if who else ''}mana: false)))",
    ]


@clause(r"(~|planeswalkers you control) can't be attacked")
def not_attacked(p: Parser, m: re.Match[str]) -> list[str]:
    whom = "This" if m[1] == "~" else "All([Type(Planeswalker), ControlledBy(You)])"
    return [f"Cant(what: Attack(whom: {whom}))"]


@clause(rf"(~|{WORN}) can block creatures with shadow as though they didn't have shadow")
def sees_shadow(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 609.4, 702.28b]"""
    who = "[This]" if m[1] == "~" else HOST
    return [f"BlockAsThough(what: {who}, whom: [], attackers: true, keyword: Shadow, has: false)"]


@clause(r"(~|creatures you control) can block ([A-Z]\w+s) as though (?:it|they) had reach")
def reaches(p: Parser, m: re.Match[str]) -> list[str]:
    who, whom = creatures(p, m[1]), listing(Text(p).filters(m[2]))
    return [f"BlockAsThough(what: {listing(who)}, whom: {whom}, keyword: Reach, has: true)"]


@clause(r"prevent all combat damage (~|it) would deal")
def harmless(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Replace(would: Damage(by: [This], combat: true), does: [Prevent(None)])"]


@clause(
    r"you may have ~ assign (?:his|her|their) combat damage as though (?:~|he|she|they) weren't blocked"
)
def through_them(p: Parser, m: re.Match[str]) -> list[str]:
    return ["AssignsAsUnblocked([This])"]


@line_rule(r"You may cast this card from your graveyard, but not from anywhere else\.")
def only_from_there(p: Parser, m: re.Match[str]) -> list[str]:
    there = "AnyOf([Is(This, [In(Graveyard)]), WasCastFrom(Graveyard)])"
    return ["MayCastFrom(zones: [Graveyard])", f"CastOnlyIf({there})"]


# ---- Other creatures than the enchanted one ----


@line_rule(r"Other creatures you control get (\+\d+/\+\d+|-\d+/-\d+)\.")
def others_than_the_host(p: Parser, m: re.Match[str]) -> list[str]:
    """An Aura speaks of the creature that it enchants, and is none itself."""
    if not re.search(r"^Enchant creature\b", p.about, re.M):
        raise Refused(m[0])
    what = "[Type(Creature), Not(Among(Host(This))), ControlledBy(You)]"
    return [f"Static(what: {what}, does: {listing(predicates(p, f'gets {m[1]}'))})"]


# ---- As something enters ----


@line_rule(r"As ~ enters, look at an opponent's hand, then choose (an?y? [^.]+)\.")
def after_a_look(p: Parser, m: re.Match[str]) -> list[str]:
    what = re.sub("^any ", "a ", m[1])
    who = 'Choose(from: [Opponent], slot: "whose")'
    look = 'Reveal(what: All([In(Hand), OwnedBy(Slot("whose"))]), to: You)'
    return [ENTERS.format("", listing([first(who, look, *choice(p, what))]))]


@line_rule(r"You may have ~ enter tapped\. If you do, you get two rad counters\.")
def for_radiation(p: Parser, m: re.Match[str]) -> list[str]:
    rad = 'PutCounters(kind: "rad", count: N(2), on: You)'
    return [f"Replace(would: Enter(), may: true, does: [Tapped, Also([{rad}])])"]


# ---- A number chosen as it enters ----


@more("value", r"the chosen number")
def chosen_number(t: Text, m: re.Match[str]) -> str:
    """The one choice that the card asks for. [CR 607.2d]"""
    if len(re.findall(r"\bchooses?\b", t.cards.about)) != 1 or not re.search(
        r"^(?:[^.\n]+ — )?As ~ enters, choose a number between \d+ and \d+\.$", t.cards.about, re.M
    ):
        raise Refused(m[0])
    return 'Stored("number")'


@more("filters", r"(.+?) with mana value, power, or toughness equal to (.+)")
def any_of_three(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    n = t.value(m[2])
    ways = [f"{w}(Eq, {n})" for w in ("ManaValue", "Power", "Toughness")]
    return [*t.filters(m[1], zone), f"OneOf({listing(ways)})"]


@more(
    "event",
    r"(you|a player|an opponent) casts? an? (?:([a-z]+) )?spell (with [^.]+ equal to the chosen number)",
)
def of_the_number(t: Text, m: re.Match[str]) -> str:
    who = {"you": "You", "a player": "Players", "an opponent": "Opponents"}[m[1]]
    # Anything can be so, which the word "permanent" would narrow.
    kinds = t.noun(m[2], card=True) if m[2] else []
    with_ = t.filters(f"creature {m[3]}")
    if with_[0] != "Type(Creature)":
        raise Refused(m[0])
    if who != "You":
        t.that_player = "TriggeringPlayer"
    return f"Casts(who: {who}, what: {listing([*kinds, *with_[1:]])})"


# ---- Whose, and how often ----


@more("filters", r"(.+?) you don't own")
def of_others(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1], zone), "Not(OwnedBy(You))"]


@clause(r"each (creature .+?) gets \+(\d+)/\+(\d+) for each time it has attacked this turn")
def each_attack(p: Parser, m: re.Match[str]) -> list[str]:
    often = 'HowOften(when: Attacks(what: [Among(Slot("it"))]))'
    size = ", ".join(
        f"{w}: {often if n == '1' else f'Times({n}, {often})' if n != '0' else 'N(0)'}"
        for w, n in (("power", m[2]), ("toughness", m[3]))
    )
    return [f"Static(what: {listing(creatures(p, m[1]))}, does: [Boost({size})])"]


#: Less than half of it, which needn't be a whole number.
LOW = "Life(Lt, Half(of: StartingLife, up: true))"


@more("each", r"opponent whose life total is less than half their starting life total")
def each_low(t: Text, m: re.Match[str]) -> str:
    return f"Count(All([Opponent, {LOW}]))"


@more("condition", r"an opponent's life total is less than half their starting life total")
def one_low(t: Text, m: re.Match[str]) -> str:
    return f"Exists([Opponent, {LOW}])"


@more("condition", r"no opponent has more life than that player")
def most_life(t: Text, m: re.Match[str]) -> str:
    return f"Not(Exists([Opponent, Life(Gt, Life({t.player('that player')}))]))"


@more("each", r"((?:(?! and each ).)+) and each ((?:(?! and each ).)+)")
def both_counted(t: Text, m: re.Match[str]) -> str:
    """Something that is both counts twice."""
    return f"Sum([{t.each(m[1])}, {t.each(m[2])}])"


@clause(r"~ has ward \{X\}, where X is (.+)")
def ward_of(p: Parser, m: re.Match[str]) -> list[str]:
    cost = f"[Generic({Text(p).value(m[1])})]"
    return [f"Static(what: [This], does: [Gain([Named(word: Ward, cost: {cost})])])"]


@line_rule(
    r"As long as another (Aura|Equipment) is attached to enchanted creature, it ((?:has|gets) .+)"
)
def one_more_on_it(p: Parser, m: re.Match[str]) -> list[str]:
    there = f'Exists([Subtype("{m[1]}"), Other, AttachedTo({HOST})])'
    return when_so(p.static(f"Enchanted creature {m[2]}"), there)


@line_rule(
    r"(Creatures you control[^.,]*) (get [^.,]+)\. As long as ([^.,]+), they also (have [^.]+)\."
)
def they_also(p: Parser, m: re.Match[str]) -> list[str]:
    also = f"As long as {m[3]}, {m[1][0].lower()}{m[1][1:]} {m[4]}."
    return [*p.static(f"{m[1]} {m[2]}."), *p.static(also)]


# ---- Colors ----


@more(
    "condition",
    rf"({'|'.join(COLORS)}) is the most common color among all permanents or is tied for most common",
)
def most_common(t: Text, m: re.Match[str]) -> str:
    def count(name: str) -> str:
        return f"Count(All({listing(t.filters(f'{name} permanent'))}))"

    others = (name for name in COLORS if name != m[1])
    each = [f"Compare({count(m[1])}, Ge, {count(name)})" for name in others]
    return f"AllOf({listing(each)})"


@clause(r"~ has protection from each color among permanents you control")
def from_your_colors(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        f"Static(what: [This], only_if: Exists([Color({c}), ControlledBy(You)]), "
        f"does: [Gain([Named(word: Protection, what: [Color({c})])])])"
        for c in COLORS.values()
    ]


# ---- Others ----


@rule(r"sacrifice ~ unless you pay its mana cost")
def or_its_cost(t: Text, m: re.Match[str]) -> list[str]:
    return ["MayPay(cost: [ManaCostOf(of: This)], or_else: [Sacrifice(who: You, what: [This])])"]


@rule(r"sacrifice ~ unless it attacked this turn")
def or_it_attacked(t: Text, m: re.Match[str]) -> list[str]:
    return ["If(cond: Not(Is(This, [Attacked])), then: [Sacrifice(who: You, what: [This])])"]


@more("each", r"card you've cycled or discarded this turn")
def thrown_away(t: Text, m: re.Match[str]) -> str:
    """What is cycled is discarded. [CR 702.29a]"""
    return "HowOften(when: Discards(who: You))"


@more("condition", r"(~|it) attacked a battle this turn")
def went_for_a_battle(t: Text, m: re.Match[str]) -> str:
    if m[1] == "it" and t.it not in (None, "This"):
        raise Refused(m[0])
    return "Happened(when: Attacks(what: [Among(This)], whom: [Type(Battle)]))"


@more("condition", r"you control no (suspected [A-Z]\w+)s")
def none_of_them(t: Text, m: re.Match[str]) -> str:
    return f"Not(Exists({listing([*t.filters(m[1]), 'ControlledBy(You)'])}))"


@more("condition", r"you control a permanent named ([^.]+) or a permanent named ([^.]+)")
def either_name(t: Text, m: re.Match[str]) -> str:
    each = (f'Exists([Named("{n}"), ControlledBy(You)])' for n in m.groups())
    return f"AnyOf({listing(each)})"


@clause(r"~ can't be blocked by (enchanted creatures) or (enchantment creatures)")
def not_by_either(p: Parser, m: re.Match[str]) -> list[str]:
    each = (f"AllOf({listing(Text(p).filters(k))})" for k in m.groups())
    return [f"Cant(what: Block(what: [OneOf({listing(each)})], whom: [This]))"]


@clause(
    r"([a-z]+s|blood tokens) you control are Equipment in addition to their other types and have (.+)"
)
def worn(p: Parser, m: re.Match[str]) -> list[str]:
    # No card is a Blood, so it isn't known as a subtype from them.
    blood = m[1] == "blood tokens"
    what = ['Subtype("Blood")', "Token"] if blood else Text(p).filters(m[1][:1].upper() + m[1][1:])
    what = [*what, "ControlledBy(You)"]
    if GIVER in m[2]:
        raise Refused(m[0])
    # As Equipment, each of them can say what it is attached to.
    have = abilities_in(Text(p), m[2], own=True)
    return [
        f'Static(what: {listing(what)}, does: [Subtypes(types: ["Equipment"], keep: true), Gain({listing(have)})])'
    ]


@more(
    "condition",
    rf"(?:enchanted|equipped) (?:creature|permanent) is ({'|'.join(COLORS)}) or ({'|'.join(COLORS)})",
)
def either_color(t: Text, m: re.Match[str]) -> str:
    each = listing(f"Color({COLORS[c]})" for c in m.groups())
    return f"Is(Host(This), [OneOf({each})])"


@more("filters", r"suspected (.+)")
def suspected(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1], zone), "Designated(Suspected)"]


def only_choice(t: Text, said: str) -> None:
    """The card asks for this as it enters, and for nothing else. [CR 607.2d]"""
    about = t.cards.about
    if len(re.findall(r"\bchooses?\b", about)) != 1 or not re.search(
        rf"^As ~ enters, choose {said}\.", about, re.M
    ):
        raise Refused(f"what was chosen: {said}")


@clause(r"~ has protection from each mana value of the chosen quality")
def from_every_other_number(p: Parser, m: re.Match[str]) -> list[str]:
    only_choice(Text(p), "odd or even")
    return [
        f'Static(what: [This], only_if: Chose("parity", "{word}"), '
        f"does: [Gain([Named(word: Protection, what: [{what}])])])"
        for word, what in (("odd", "Not(EvenManaValue)"), ("even", "EvenManaValue"))
    ]


@more("thing", r"the chosen creature")
def chosen_creature(t: Text, m: re.Match[str]) -> str:
    only_choice(t, "another creature you control")
    return 'Linked("creature")'


@line_rule(
    r"Each creature (with|without) mana value of the chosen quality (has [a-z ]+|enters tapped)\."
)
def by_parity(p: Parser, m: re.Match[str]) -> list[str]:
    only_choice(Text(p), "odd or even")
    out = []
    for word, other in (("odd", "even"), ("even", "odd")):
        kind = word if m[1] == "with" else other
        so = p.static(
            f"Creatures with an {kind} mana value {'have' if 'has' in m[2] else 'enter'}{m[2][m[2].index(' ') :]}."
        )
        out += when_so(so, f'Chose("parity", "{word}")')
    return out


@clause(r"~ has protection from each mana value other than the chosen number")
def from_all_but_one(p: Parser, m: re.Match[str]) -> list[str]:
    only_choice(Text(p), r"\d+, \d+, or \d+ at random")
    return ['Named(word: Protection, what: [Not(ManaValue(Eq, Stored("number")))])']


@more("condition", rf"there (?:is|are) exactly ({NUM}) ({COUNTERS}) counters? on (?:~|it)")
def just_so_many(t: Text, m: re.Match[str]) -> str:
    if "on it" in m[0] and t.it not in (None, "This"):
        raise Refused(m[0])
    return f'Compare(Counters("{m[2]}", This), Eq, N({NUMBERS[m[1]]}))'


@clause(r"players can't play nonbasic lands with the same name as an? ([a-z ]+)")
def no_land_like_these(p: Parser, m: re.Match[str]) -> list[str]:
    same = f"NameOf(All({listing(Text(p).filters(m[1]))}))"
    return [f"Cant(what: PlayLandsLike([Not(Supertype(Basic)), {same}]))"]


@line_rule(r"You can't cast ~ if you've played a land this turn\.")
def before_a_land(p: Parser, m: re.Match[str]) -> list[str]:
    return ["CastOnlyIf(Not(Happened(when: PlaysLand(who: You))))"]


@clause(r"you can't play lands if ~ was cast this turn")
def instead_of_a_land(p: Parser, m: re.Match[str]) -> list[str]:
    # The permanent isn't the spell, but one that has entered this turn was cast in it. [CR 400.7]
    return [
        "Cant(what: PlayLands(You), only_if: AllOf([Is(This, [EnteredNow]), WasCast(Players)]))"
    ]


# ---- Who may not, and what there is in all ----


@more("condition", r"you control a permanent of each color")
def every_color(t: Text, m: re.Match[str]) -> str:
    each = (f"Exists([Color({c}), ControlledBy(You)])" for c in COLORS.values())
    return f"AllOf({listing(each)})"


@more("condition", rf"there are ({NUM}) or more counters among (.+)")
def counters_in_all(t: Text, m: re.Match[str]) -> str:
    return f"Compare(AllCounters(All({listing(t.filters(m[2]))})), Ge, N({NUMBERS[m[1]]}))"


@more(
    "condition", rf"({NUM}) or more creature cards were put into graveyards from anywhere this turn"
)
def many_died(t: Text, m: re.Match[str]) -> str:
    """A token isn't a card. [CR 111.6]"""
    moved = "Moves(what: [Type(Creature), Not(Token), Not(SpellCopy)], to: Graveyard)"
    return f"Compare(HowOften(when: {moved}), Ge, N({NUMBERS[m[1].lower()]}))"


@more("each", rf"graveyard with ({NUM}) or more cards in it")
def full_graves(t: Text, m: re.Match[str]) -> str:
    return f"Count(All([Player, HasCards(Graveyard, Ge, N({NUMBERS[m[1]]}))]))"


@clause(r"each opponent who attacked with a creature this turn can't cast spells")
def fight_or_cast(p: Parser, m: re.Match[str]) -> list[str]:
    who = "All([Opponent, Happened(when: AttacksWith(who: Players), to: Player)])"
    return [f"Cant(what: Use(Spells(cast_by: {who})))"]


@line_rule(
    r"Each opponent who controls more ([a-z]+)s than you can't (play lands|cast \1 spells)\."
    r"(?: The same is true for ([a-z]+)s and ([a-z]+)s\.)?"
)
def not_with_more(p: Parser, m: re.Match[str]) -> list[str]:
    out = []
    for word in filter(None, (m[1], m[3], m[4])):
        kind = listing(Text(p).filters(word))
        yours = f"Count(All({listing([*Text(p).filters(word), 'ControlledBy(You)'])}))"
        who = f"All([Opponent, Controls({kind}, Gt, {yours})])"
        if (word == "land") != (m[2] == "play lands"):
            raise Refused(m[0])
        out.append(
            f"Cant(what: PlayLands({who}))"
            if word == "land"
            else f"Cant(what: Use(Spells(cast_by: {who}, what: {kind})))"
        )
    return out


@line_rule(r"(~ is all colors\.) This ability doesn't affect its color identity\.")
def not_its_identity(p: Parser, m: re.Match[str]) -> list[str]:
    """Which comes from what is printed, in any case. [CR 903.4a]"""
    return p.static(m[1])


@line_rule(
    r"(As long as enchanted creature is [a-z]+), it (gets \+\d/\+\d) and all creatures able to block it do so\."
)
def lures_too(p: Parser, m: re.Match[str]) -> list[str]:
    cond = Text(p).condition(m[1][len("As long as ") :])
    must = "Must(what: Block(whom: [Among(Host(This))]))"
    return [*p.static(f"{m[1]}, it {m[2]}."), *when_so([must], cond)]


@line_rule(r"~ has ((?:[^,]+ as long as [^,]+, )+)and ([^,]+ as long as [^,.]+)\.")
def one_for_each(p: Parser, m: re.Match[str]) -> list[str]:
    parts = [*m[1].removesuffix(", ").split(", "), m[2]]
    return [a for part in parts for a in p.static(f"~ has {part}.")]


@clause(r"~ can block an additional ninety-nine creatures each combat")
def nearly_all(p: Parser, m: re.Match[str]) -> list[str]:
    return ["MoreBlocks(what: [This], n: 99)"]
