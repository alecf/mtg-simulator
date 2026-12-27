"""More static abilities of a few cards each: what is added up from two descriptions, what is said
of this and of what it is attached to, and what happens as something enters."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    NUM,
    NUMBERS,
    Parser,
    Refused,
    Text,
    abilities_in,
    all_of,
    line_rule,
    listing,
    more,
    quoted,
)

from .statics import clause, one, when_so
from .statics_spells import Spells

HOST = "[Among(Host(This))]"
WORN = r"(?:enchanted|equipped) (?:creature|permanent|land|artifact)"


def big(s: str) -> str:
    return s[:1].upper() + s[1:]


# ---- Descriptions ----


@more("filters", r"(.*?)\b(stickered|transformed) (.+)")
def in_a_state(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    state = {"stickered": "Stickered(None)", "transformed": "Transformed"}[m[2]]
    return [*t.filters(m[1] + m[3], zone), state]


@more("filters", r"(.+?) with another Aura attached to it")
def with_another(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1], zone), 'Among(Host(All([Subtype("Aura"), Other])))']


@more("filters", r"((?:other |another )?)Eldrazi (Spawn|Scion)s?((?: (?:you|your|an) .+)?)")
def eldrazi_kind(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """Two creature types, and not a list of them."""
    return [*t.filters(f"{m[1]}Eldrazi{m[3]}", zone), f'Subtype("{m[2]}")']


@more("quality", r"snow")
def from_snow(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Supertype(Snow)"]


# ---- Conditions ----


@more(
    "condition",
    r"(you control|an opponent controls) (an?|another) ([^,]+?) or (an?|another) ([^,]+)",
)
def one_or_the_other(t: Text, m: re.Match[str]) -> str:
    """Each with its own article, so they are two descriptions."""
    either = [t.condition(f"{m[1]} {m[2]} {m[3]}"), t.condition(f"{m[1]} {m[4]} {m[5]}")]
    return f"AnyOf({listing(either)})"


@more("condition", r"the top card of your (library|graveyard) is (an? )?([^,]+)")
def on_top(t: Text, m: re.Match[str]) -> str:
    top = "Top()" if m[1] == "library" else "TopOf(Graveyard, You)"
    if m[2]:
        if not m[3].endswith(" card"):
            raise Refused(m[0])
        return f"Is({top}, {listing(t.filters(m[3], 'card'))})"
    kind = t.adjective(m[3])
    if not kind or kind == "Other":
        raise Refused(m[0])
    return f"Is({top}, [{kind}])"


@more("condition", rf"there are ({NUM}) or more cards in a single graveyard")
def one_full_grave(t: Text, m: re.Match[str]) -> str:
    return f"Exists([Player, HasCards(Graveyard, Ge, N({NUMBERS[m[1]]}))])"


@more("condition", r"there are no cards in your (library|graveyard|hand)")
def none_left(t: Text, m: re.Match[str]) -> str:
    return f"Compare(CardsIn({m[1].title()}, You), Eq, N(0))"


@more("condition", r"(you|an opponent) owns? an? (.*?)card in exile((?: that has .+)?)")
def owned_in_exile(t: Text, m: re.Match[str]) -> str:
    whose = "You" if m[1] == "you" else "Opponents"
    what = t.filters(f"{m[2]}card{m[3]}", "card")
    return f"Exists({listing([*what, 'In(Exile)', f'OwnedBy({whose})'])})"


ATTACHED = {
    "Equipment": 'Subtype("Equipment")',
    "Auras": 'Subtype("Aura")',
    "Aura": 'Subtype("Aura")',
}


@more("condition", rf"({NUM}) or more (Equipment|Auras) are attached to (it|~|{WORN})")
def wears(t: Text, m: re.Match[str]) -> str:
    if m[3] == "it" and t.it != "This":
        raise Refused(m[0])
    to = "Among(Host(This))" if m[3] not in ("it", "~") else "This"
    what = f"[{ATTACHED[m[2]]}, AttachedTo([{to}])]"
    return f"Compare(Count(All({what})), Ge, N({NUMBERS[m[1]]}))"


@more("condition", rf"another (Aura|Equipment) is attached to ({WORN})")
def wears_another(t: Text, m: re.Match[str]) -> str:
    return f"Exists([{ATTACHED[m[1]]}, Other, AttachedTo([Among(Host(This))])])"


@more("condition", r"defending player has an? (\w+) counter")
def defender_counter(t: Text, m: re.Match[str]) -> str:
    return f'Is(Defender, [CounterCount("{m[1]}", Ge, N(1))])'


# ---- Amounts from two descriptions ----


@clause(
    r"(~|enchanted creature|equipped creature) (gets? [+-]\d+/[+-]\d+) for each ([^.,]+?) and (?:\2 )?(?:[+-]\d+/[+-]\d+ )?(?:for )?each ([^.,]+)"
)
def for_each_of_both(p: Parser, m: re.Match[str]) -> list[str]:
    """ "For each A and each B": added up, as is "+1/+1 for each A and +1/+1 for each B"."""
    second = re.search(r" and ([+-]\d+/[+-]\d+) for each ", m[0])
    much = f"gets {second[1]}" if second else m[2]
    if not second and " for each " in m[0][m.end(3) :]:
        raise Refused(m[0])
    return [
        *one(p, f"{big(m[1])} {m[2]} for each {m[3]}"),
        *one(p, f"{big(m[1])} {much} for each {m[4]}"),
    ]


@clause(r"~ enters with (an?|two) (\S+) counters? on it for each ([^.,]+?) and each ([^.,]+)")
def counters_for_both(p: Parser, m: re.Match[str]) -> list[str]:
    s = f"~ enters with {m[1]} {m[2]} counter{'' if m[1] != 'two' else 's'} on it for each "
    return [*one(p, s + m[3]), *one(p, s + m[4])]


@clause(r"this spell costs (\{\d+\}) less to cast for each ([^.,]+?) and each ([^.,]+)")
def less_for_both(p: Parser, m: re.Match[str]) -> list[str]:
    s = f"This spell costs {m[1]} less to cast for each "
    return [*one(p, s + m[2]), *one(p, s + m[3])]


@clause(
    r"this spell costs (\{\d+\}) less to cast for each (.*?card) you own in exile and in your graveyard"
)
def less_for_gone(p: Parser, m: re.Match[str]) -> list[str]:
    s = f"This spell costs {m[1]} less to cast for each {m[2]} "
    return [*one(p, s + "you own in exile"), *one(p, s + "in your graveyard")]


@clause(rf"~ and ({WORN}) each (get .+)")
def each_gets(p: Parser, m: re.Match[str]) -> list[str]:
    said = re.sub(r"^get ", "gets ", m[2])
    if re.search(r"\b(?:it|its|have|gain)\b", said):
        raise Refused(m[0])
    return [*one(p, f"~ {said}"), *one(p, f"{big(m[1])} {said}")]


@clause(rf"(~|{WORN}) gets \+X/\+Y, where X is ([^.]+?),? and Y is ([^.]+)")
def two_amounts(p: Parser, m: re.Match[str]) -> list[str]:
    what = "[This]" if m[1] == "~" else HOST
    if re.search(r"\b(?:its|it|their)\b", m[2] + " " + m[3]):
        raise Refused(m[0])  # Whose toughness that is depends on what was said of X.
    x, y = Text(p).value(m[2]), Text(p).value(m[3])
    return [f"Static(what: {what}, does: [Boost(power: {x}, toughness: {y})])"]


@more("value", r"half (the number of .+), rounded (up|down)")
def half_of(t: Text, m: re.Match[str]) -> str:
    return f"Half(of: {t.value(m[1])}, up: {'true' if m[2] == 'up' else 'false'})"


# ---- Attached ----


@clause(r'as long as enchanted permanent is an Equipment, it has "([^"]+)"')
def on_equipment(p: Parser, m: re.Match[str]) -> list[str]:
    """What it says of the equipped creature is about the one that this Equipment is attached to."""
    have = listing(quoted(Text(p), m[1], own=True))
    return [
        f'Static(what: {HOST}, only_if: Is(Host(This), [Subtype("Equipment")]), does: [Gain({have})])'
    ]


@clause(
    r'(.+?) are Equipment in addition to their other types and have "([^"]+?),?",? ((?:and )?equip .+)'
)
def made_equipment(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 301.5]"""
    what = Text(p).filters(m[1])
    said = m[2] if m[2].endswith(".") else m[2] + "."
    have = quoted(Text(p), said, own=True)
    for word in re.split(r",? and |, ", m[3].removeprefix("and ")):
        have += p.keyword(word)
    does = f'[Subtypes(types: ["Equipment"], keep: true), Gain({listing(have)})]'
    return [f"Static(what: {listing(what)}, does: {does})"]


@clause(r"~ can be attached only to an? ([^.]+)")
def only_fits(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 301.5b]"""
    return [f"Cant(what: BeAttached(what: [This], to: [Not({all_of(Text(p).filters(m[1]))})]))"]


@clause(rf"(~|{WORN}) can't be equipped")
def no_equipment(p: Parser, m: re.Match[str]) -> list[str]:
    to = "[This]" if m[1] == "~" else HOST
    return [f'Cant(what: BeAttached(what: [Subtype("Equipment")], to: {to}))']


@clause(rf"({WORN})'s controller may have it assign its combat damage as though it weren't blocked")
def through(p: Parser, m: re.Match[str]) -> list[str]:
    """Whoever controls the creature assigns its damage. [CR 510.1c]"""
    return [f"AssignsAsUnblocked({HOST})"]


@clause(
    r"for each (.*?creature you control(?: with no abilities)?), you may have that creature assign its combat damage as though it weren't blocked"
)
def all_through(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"AssignsAsUnblocked({listing(Text(p).filters(m[1]))})"]


@clause(r"(.+?) loses? all land types and abilities(?:,? and (?:has|have|they gain) (.+))?")
def blank_land(p: Parser, m: re.Match[str]) -> list[str]:
    does = ["LoseSubtypes(Land)", "LoseAbilities"]
    if m[2]:
        does.append(f"Gain({listing(abilities_in(Text(p), m[2]))})")
    return [f"Static(what: {listing(land_like(p, m[1]))}, does: {listing(does)})"]


def land_like(p: Parser, phrase: str) -> list[str]:
    if phrase == "enchanted land":
        return [HOST[1:-1]]
    if n := re.fullmatch(r"(.+?) with the chosen name", phrase):
        from .statics_spells import chosen_name

        return [*Text(p).filters(n[1]), f'Chosen("{chosen_name(p)}")']
    return Text(p).filters(phrase)


# ---- Fighting ----


@clause(rf"(~|{WORN}) can't attack unless you ((?:sacrifice|return|discard|exile|tap) [^.]+)")
def attack_price(p: Parser, m: re.Match[str]) -> list[str]:
    """A cost to attack, paid as attackers are declared. [CR 508.1h]"""
    if m[1] != "~":
        raise Refused(m[0])  # Whoever controls it can be another player.
    return [f"AttackCost(what: [This], cost: {listing(p.words_cost(big(m[2])))})"]


@clause(r"~ can't block or be blocked by (creatures [^.]+)")
def apart(p: Parser, m: re.Match[str]) -> list[str]:
    them = listing(Text(p).filters(m[1]))
    return [
        f"Cant(what: Block(what: [This], whom: {them}))",
        f"Cant(what: Block(what: {them}, whom: [This]))",
    ]


@clause(r"all damage is dealt as though its source had (wither|infect)")
def all_withers(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"DamageAsThough(by: [], has: {m[1].title()})"]


@clause(r"double all damage that sources you control of the chosen type would deal")
def chosen_doubles(p: Parser, m: re.Match[str]) -> list[str]:
    from .statics_types import chosen_slot

    by = f'ControlledBy(You), Chosen("{chosen_slot(Text(p), "type")}")'
    return [f"Replace(would: Damage(by: [{by}]), does: [Amount(Times(2, TriggeringAmount))])"]


# ---- What can't be done ----


@clause(
    r"players can't search libraries\. Any player may pay (\{\d+\}) for that player to ignore this effect until end of turn"
)
def pay_to_search(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 116.2d]"""
    return [f'Cant(what: Search(Players), unless_paid: Some([Mana("{m[1]}")]))']


@clause(r"your opponents can't play land cards from graveyards")
def no_grave_lands(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Cant(what: PlayLandsFrom(Opponents, Graveyard))"]


@clause(r"~ isn't legendary if it's a token")
def copies_stay(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Static(what: [This, Token], does: [Supertypes(lose: [Legendary])])"]


@clause(r"cards in graveyards lose all abilities")
def silent_graves(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Static(what: [In(Graveyard)], does: [LoseAbilities])"]


@clause(
    r"((?:.*?)spells (?:your opponents|opponents|players) cast) cost (\{\d+\}) more to cast and abilities (your opponents|opponents|players) activate cost (\{\d+\}) more to activate unless they're mana abilities"
)
def tax_all(p: Parser, m: re.Match[str]) -> list[str]:
    who = "Players" if m[3] == "players" else "Opponents"
    of = Spells(p, m[1]).affected()
    return [
        f'CostChange(of: {of}, by: More([Mana("{m[2]}")]))',
        f'CostChange(of: Abilities(activated_by: {who}, mana: false), by: More([Mana("{m[4]}")]))',
    ]


# ---- Casting ----


@clause(r"this spell has flash(?: as long as| if) ([^.]+)")
def sometimes_flash(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"AsThoughFlash(of: This, only_if: {Text(p).condition(m[1])})"]


@clause(
    r"(you may cast (.*?)spells from the top of your library)\. If you cast a(?: creature)? spell this way, you may cast it as though it had flash"
)
def flash_from_top(p: Parser, m: re.Match[str]) -> list[str]:
    spells = Spells(p, f"{m[2]}spells you cast from your library")
    return [*one(p, big(m[1])), f"AsThoughFlash(of: {spells.affected()})"]


# ---- As it enters ----


@line_rule(r"As ~ enters, ((?!you may|choose|roll|if)[^.]+)\.")
def as_it_enters(p: Parser, m: re.Match[str]) -> list[str]:
    """What is done before it is on the battlefield. [CR 614.12]"""
    t = Text(p, it="This")
    body = t.body(big(m[1]) + ".")
    found = re.fullmatch(r"\(effects: \[(.+)\]\)", body, re.S)
    if not found or t.targets or "This" in re.findall(r"\bThis\b", body):
        raise Refused(m[0])
    # A word or a number that is chosen then is asked for later. [CR 607.2d]
    words = re.findall(
        r'\bChoose(?:Word|Number)\(.*?slot: "([^"]+)"\)', body.partition("ForEach(")[0]
    )
    kept = "".join(f', Link("{w}")' for w in words if f'Link("{w}")' not in body)
    return [f"Replace(would: Enter(), does: [First([{found[1]}{kept}])])"]


# ---- Before the game ----


@line_rule(
    r"You may reveal this card from your opening hand\. If you do, "
    r"(?:at the beginning of (the first upkeep|your first upkeep|your first main phase)(?: of the game)?, ([^.]+)|"
    r"([^.]+) at the beginning of your first upkeep)\."
)
def shown_at_first(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 103.6b]"""
    when = {
        "the first upkeep": "Step(step: Upkeep, whose: Players)",
        "your first main phase": "Step(step: PrecombatMain, whose: You)",
    }.get(m[1], "Step(step: Upkeep, whose: You)")
    body = Text(p, it="This").body(big(m[2] or m[3]) + ".")
    return [
        "OpeningHand(effects: [Reveal(what: This), "
        f"Delayed(ability: (when: {when}, body: {body}))])"
    ]


# ---- More conditions ----


@more("condition", rf"({WORN})'s (power|toughness) is (greater|less) than its (power|toughness)")
def lopsided(t: Text, m: re.Match[str]) -> str:
    cmp = "Gt" if m[3] == "greater" else "Lt"
    return f"Compare({m[2].title()}(Host(This)), {cmp}, {m[4].title()}(Host(This)))"


@more("condition", rf"(you|another player|an opponent) controls? ({WORN})")
def whose_host(t: Text, m: re.Match[str]) -> str:
    whose = f"Is(Host(This), [ControlledBy({'Opponents' if m[1] == 'an opponent' else 'You'})])"
    return f"Not({whose})" if m[1] == "another player" else whose


@more("condition", r"(an?|another) ([^,]+?) has an? (\S+) counter on it")
def some_marked(t: Text, m: re.Match[str]) -> str:
    return f"Exists({listing([*t.filters(f'{m[1]} {m[2]}' if m[1] == 'another' else m[2]), marked(m[3])])})"


def marked(kind: str) -> str:
    return f'HasCounter("{kind}")'


@more("condition", rf"there (?:is|are) exactly ({NUM}) (\S+) counters? on ~")
def exactly_so_many(t: Text, m: re.Match[str]) -> str:
    return f'Compare(Counters("{m[2]}", This), Eq, N({NUMBERS[m[1]]}))'


@more("condition", rf"({NUM}) or more creatures are blocking (it|~)")
def ganged_up(t: Text, m: re.Match[str]) -> str:
    if m[2] == "it" and t.it != "This":
        raise Refused(m[0])
    return f"Compare(Count(All([Type(Creature), BlockingWhat(This)])), Ge, N({NUMBERS[m[1]]}))"


@more("condition", r"(?:there's )?(an?|another) ([^,]+?)(?: is)? on the battlefield")
def one_is_there(t: Text, m: re.Match[str]) -> str:
    return f"Exists({listing(t.filters(f'another {m[2]}' if m[1] == 'another' else m[2]))})"


# ---- One thing, or else the other ----


@clause(r"as long as ([^.]+?), (it [^.]+)\. Otherwise, ([^.]+)")
@clause(r"(?P<so>[^.]+?) as long as (?P<if>[^.]+)\. Otherwise, (?P<else>prevent [^.]+)")
def or_else(p: Parser, m: re.Match[str]) -> list[str]:
    from .statics import condition, named_again

    if "so" in m.groupdict():
        cond = condition(p, m["if"], m["so"] + " ")
        return [
            *when_so(one(p, big(m["so"])), cond),
            *when_so(one(p, big(m["else"])), f"Not({cond})"),
        ]
    cond = condition(p, m[1], m[2] + " ")
    other = m[3] if m[3].startswith("~") else named_again(m[3], who_is_it(m[1]))
    return [
        *when_so(one(p, named_again(m[2], who_is_it(m[1]))), cond),
        *when_so(one(p, other), f"Not({cond})"),
    ]


def who_is_it(cond: str) -> str:
    """The one thing that the condition names: "you control enchanted creature"."""
    found = set(re.findall(rf"~|{WORN}", cond))
    if len(found) != 1:
        raise Refused(cond)
    return f"{found.pop()} "


# ---- Costs to fight ----


@clause(r"~ can't block (creatures [^.]+?) unless you pay (\{[^ ]+\})")
def block_price(p: Parser, m: re.Match[str]) -> list[str]:
    whom = listing(Text(p).filters(m[1]))
    return [f'BlockCost(what: [This], whom: {whom}, cost: [Mana("{m[2]}")])']


@clause(
    rf"(~|{WORN}) can't be blocked unless defending player pays (\{{[^ ]+\}}) for each creature they control that's blocking it"
)
def price_of_blocking(p: Parser, m: re.Match[str]) -> list[str]:
    whom = "[This]" if m[1] == "~" else HOST
    return [f'BlockCost(what: [Type(Creature)], whom: {whom}, cost: [Mana("{m[2]}")])']


# ---- Limits ----


@clause(rf"you can cast no more than ({NUM}) spells each turn")
def so_many_spells(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Cant(what: CastMoreThan(who: You, each_turn: {NUMBERS[m[1]]}))"]


@clause(
    r"you can cast spells only during your turn(?: and (you can cast no more than \w+ spells each turn))?"
)
def in_your_turn(p: Parser, m: re.Match[str]) -> list[str]:
    more_ = one(p, big(m[1])) if m[1] else []
    return ["Cant(what: Use(Spells(cast_by: You)), only_if: Not(TurnOf(You)))", *more_]


@clause(r"you may play the top card of your library")
def play_top(p: Parser, m: re.Match[str]) -> list[str]:
    return ["MayPlayFrom(from: Library, what: [])"]


@clause(r"you may discard this card any time you could cast an instant")
def throw_away(p: Parser, m: re.Match[str]) -> list[str]:
    """A special action. [CR 116.2e]"""
    return ["Special(when: AnyTime, cost: [Discard(what: [This])])"]


@line_rule(r"As ~ enters or is turned face up, (put .+? counters? on it(?:, where X is [^.]+)?)\.")
def either_way(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 614.1c, 614.1e]"""
    said = re.fullmatch(r"put (.+? counters? on it(?:, where X is .+)?)", m[1])
    if not said:
        raise Refused(m[0])
    found = one(p, f"~ enters with {said[1]}")
    start = "Replace(would: Enter(), "
    if len(found) != 1 or not found[0].startswith(start):
        raise Refused(m[0])
    return [*found, found[0].replace(start, "Replace(would: TurnFaceUp(), ", 1)]


# ---- The same abilities as others ----


@clause(
    r"as long as (an? .+? cards?) with (flying) is in a graveyard, ~ has flying\. The same is true for ([^.]+)"
)
def like_the_dead(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.1c]"""
    words_ = []
    for word in re.split(r", and |, | and ", m[3]):
        if not (k := LIKE.get(word)):
            raise Refused(word)
        words_.append(k)
    dead = listing([*Text(p).filters(m[1].partition(" ")[2], "card"), "In(Graveyard)"])
    return [
        f"Static(what: [This], does: [GainLike(words: [Flying, {', '.join(words_)}], from: All({dead}))])"
    ]


LIKE = {
    **{k: "".join(w.title() for w in k.split()) for k in (
        "fear", "first strike", "double strike", "deathtouch", "haste", "lifelink", "reach", "trample",
        "shroud", "vigilance", "menace", "hexproof", "indestructible", "landwalk", "protection",
    )},
}  # fmt: skip


# ---- Spells that are exiled afterwards ----


@clause(
    r"((?:once during each of your turns, )?you may cast [^.]+)\. "
    r"If a spell cast this way would be put into your graveyard, exile it instead"
)
def then_gone(p: Parser, m: re.Match[str]) -> list[str]:
    found = one(p, big(m[1]))
    if (
        len(found) != 1
        or not found[0].startswith("MayPlayFrom(")
        or "gains: " in found[0]
        or "OneOf([Type(Instant), Type(Sorcery)])" not in found[0]
    ):
        raise Refused(m[0])
    away = (
        "Replace(would: Move(what: [This], from: Stack, to: Graveyard), zone: Stack, "
        "does: [To(zone: Exile)])"
    )
    return [f"{found[0][:-1]}, gains: [Gain([{away}])])"]


# ---- Mana that isn't spent yet ----


def unspent(kind: str | None) -> str:
    if kind:
        return f"Unspent({kind.title()}, You)"
    kinds = ("White", "Blue", "Black", "Red", "Green", "Colorless")
    return f"Sum([{', '.join(f'Unspent({k}, You)' for k in kinds)}])"


@clause(
    r"~ gets \+(\d+)/\+(\d+) for each unspent (?:(white|blue|black|red|green|colorless) )?mana you have"
)
def by_unspent(p: Parser, m: re.Match[str]) -> list[str]:
    much = [
        unspent(m[3]) if n == "1" else f"Times({n}, {unspent(m[3])})" if n != "0" else "N(0)"
        for n in (m[1], m[2])
    ]
    return [f"Static(what: [This], does: [Boost(power: {much[0]}, toughness: {much[1]})])"]


@more("condition", rf"you have ({NUM}) or more unspent mana")
def much_unspent(t: Text, m: re.Match[str]) -> str:
    return f"Compare({unspent(None)}, Ge, N({NUMBERS[m[1]]}))"


@more("condition", rf"there are ({NUM}) or more cards in exile")
def many_exiled(t: Text, m: re.Match[str]) -> str:
    return f"Compare(CardsIn(Exile, Players), Ge, N({NUMBERS[m[1]]}))"


@more("value", r"the greatest mana value among cards in exile")
def dearest_exiled(t: Text, m: re.Match[str]) -> str:
    return "Highest(ManaValue, All([In(Exile)]))"


# ---- More descriptions ----


@more("filters", r"(.+?) with base (power|toughness) (\d+)(?: or (less|greater))?")
def of_base(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    cmp = {None: "Eq", "less": "Le", "greater": "Ge"}[m[4]]
    return [*t.filters(m[1], zone), f"Base{m[2].title()}({cmp}, N({m[3]}))"]


# ---- What each one has, by its color ----


@clause(r"(each creature you control) has ((?:[a-z ]+ if it's \w+,? ?(?:and )?){2,})")
def by_color(p: Parser, m: re.Match[str]) -> list[str]:
    what = Text(p).filters(m[1].removeprefix("each "))
    out = []
    for part in re.split(r", and |, | and ", m[2].strip()):
        said = re.fullmatch(r"([a-z ]+) if it's (\w+)", part)
        now = said and Text(p).adjective(said[2])
        if not said or not now or now == "Other":
            raise Refused(m[0])
        have = listing(abilities_in(Text(p), said[1]))
        out.append(f"Static(what: {listing([*what, now])}, does: [Gain({have})])")
    return out


# ---- What can't be attacked, and who can't ----


@clause(r"~ can't attack its owner( or planeswalkers its owner controls)?")
def loyal(p: Parser, m: re.Match[str]) -> list[str]:
    whom = "Owner(This)"
    if m[1]:
        whom = f"Each([{whom}, All([Type(Planeswalker), ControlledBy({whom})])])"
    return [f"Cant(what: Attack(what: [This], whom: {whom}))"]


@clause(
    r"~ attacks each combat if able(?:, (can't be sacrificed),)? and (can't attack its owner(?: or .+)?)"
)
def sent_away(p: Parser, m: re.Match[str]) -> list[str]:
    if m[1]:
        raise Refused(m[0])
    return [*one(p, "~ attacks each combat if able"), *one(p, f"~ {m[2]}")]


@clause(r"each opponent who cast a spell this turn can't attack with creatures")
def no_attack_after(p: Parser, m: re.Match[str]) -> list[str]:
    who = "All([Opponent, Happened(when: Casts(who: Players), to: Player)])"
    return [f"Cant(what: Attack(what: [Type(Creature), ControlledBy({who})]))"]


@clause(r"your opponents can't cast spells with (even|odd) mana values")
def no_even_spells(p: Parser, m: re.Match[str]) -> list[str]:
    what = "EvenManaValue" if m[1] == "even" else "Not(EvenManaValue)"
    return [f"Cant(what: Use(Spells(cast_by: Opponents, what: [{what}])))"]


@clause(r"your opponents can't block with creatures with (even|odd) mana values")
def no_even_blocks(p: Parser, m: re.Match[str]) -> list[str]:
    what = "EvenManaValue" if m[1] == "even" else "Not(EvenManaValue)"
    return [f"Cant(what: Block(what: [Type(Creature), ControlledBy(Opponents), {what}]))"]


# ---- Cards and spells that have more ----


@clause(r"your devotion to each color and each combination of colors is increased by one")
def more_devotion(p: Parser, m: re.Match[str]) -> list[str]:
    return ["MoreDevotion"]


@clause(r"(.*?spells you cast(?: from your hand)?) gain ([a-z -]+(?: \{[^ ]+\})?) as you cast them")
def gain_as_cast(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        f"AsCast(of: {Spells(p, m[1]).affected()}, gain: [Gain({listing(abilities_in(Text(p), m[2]))})])"
    ]


@clause(r"(.+? cards?) you own that aren't on the battlefield have flash")
def flash_anywhere(p: Parser, m: re.Match[str]) -> list[str]:
    from .statics_types import ELSEWHERE

    what = Text(p).filters(m[1], "card")
    return [
        f"Static(what: {listing([f'In({z})', *what, 'OwnedBy(You)'])}, does: [Gain([Keyword(Flash)])])"
        for z in ("Stack", *ELSEWHERE)
    ]


@clause(
    r"each (.+? card) in your graveyard has (encore|scavenge|embalm|eternalize|unearth) \{X\}, where X is its (mana value|power)"
)
def graves_for_x(p: Parser, m: re.Match[str]) -> list[str]:
    what = [*Text(p).filters(m[1], "card"), "In(Graveyard)", "OwnedBy(You)"]
    value = "ManaValue(This)" if m[3] == "mana value" else "Power(This)"
    have = f"Named(word: {m[2].title()}, cost: [Generic({value})])"
    return [f"Static(what: {listing(what)}, does: [Gain([{have}])])"]


@clause(r"you may plot nonland cards from the top of your library")
def plot_top(p: Parser, m: re.Match[str]) -> list[str]:
    return ["SpecialFrom(word: Plot, zone: Library, what: [Not(Type(Land))])"]
