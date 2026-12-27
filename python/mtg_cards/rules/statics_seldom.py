"""Static abilities that only a few cards have, in the words that they have them in."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    COUNTERS,
    PLAIN,
    WITH_COST,
    Parser,
    Refused,
    Text,
    abilities_in,
    all_of,
    line_rule,
    listing,
    more,
    one_of,
)

from .statics import clause, one, when_so
from .statics_combat import creatures
from .statics_spells import Spells, chosen_name, no_lands
from .statics_types import ELSEWHERE, chosen_slot

HOST = "[Among(Host(This))]"
WORN = r"(?:enchanted|equipped) (?:creature|permanent|land|artifact)"

# ---- Descriptions ----


@more("filters", r"((?:other )?)([a-z]+) and ([A-Z]\w+) creatures((?: .+)?)")
def either_kind(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """ "Other snow and Zombie creatures you control": those that are one or the other."""
    first = t.adjective(m[2])
    if not first or first == "Other":
        raise Refused(m[0])
    return [
        *t.filters(f"{m[1]}creatures{m[4]}", zone),
        f"OneOf([{first}, {t.subtype(m[3])}])",
    ]


@more("filters", r"(.+? (?:you|your opponents) control) without ([a-z ]+?) or ([a-z ]+)")
def without_either(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    if m[2] not in PLAIN or m[3] not in PLAIN:
        raise Refused(m[0])
    return [*t.filters(m[1], zone), *(f"Not(Has({PLAIN[k]}))" for k in (m[2], m[3]))]


@more("filters", r"(.+?) that (?:has|have) an Adventure")
def adventurous(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """[CR 716.2a]"""
    return [*t.filters(m[1], zone), "HasAdventure"]


@more("filters", r"([A-Z]\w+) or another ([A-Z]\w+)( you control)")
def one_or_another(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    found = t.filters("another permanent" + m[3], zone)
    if "Other" not in found:
        raise Refused(m[0])
    rest = [f for f in found if f != "Other"]
    return [f"OneOf([{t.subtype(m[1])}, AllOf([{t.subtype(m[2])}, Other])])", *rest]


@more("quality", r"the chosen card name")
def from_chosen_name(p: Parser, m: re.Match[str]) -> list[str]:
    return [f'Chosen("{chosen_name(p)}")']


@clause(r"you have (protection from [^.]+)")
def you_are_safe(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"PlayersHave(have: {listing(abilities_in(Text(p), m[1]))})"]


# ---- As long as each of them is something ----


@clause(r"each (.+?) (gets? [+-]\d+/[+-]\d+) as long as it's (not )?(an? \w+|attacking|blocking)")
def those_that_are(p: Parser, m: re.Match[str]) -> list[str]:
    """What has to be so is asked of each of them, so it belongs to the description."""
    word = m[4].partition(" ")[2] or m[4]
    now = Text(p).filters(word) if m[4].startswith("a ") else [Text(p).adjective(word) or ""]
    if len(now) != 1 or not now[0]:
        raise Refused(m[0])
    what = [*Text(p).filters(m[1]), f"Not({now[0]})" if m[3] else now[0]]
    found = p.static(f"Creatures {re.sub('^gets', 'get', m[2])}.")
    if len(found) != 1 or "what: [Type(Creature)], " not in found[0]:
        raise Refused(m[0])
    return [found[0].replace("what: [Type(Creature)], ", f"what: {listing(what)}, ")]


@clause(rf"({WORN}|~) ([^.]+?)((?:\. As long as it's [^.]+)+)")
def and_as_long(p: Parser, m: re.Match[str]) -> list[str]:
    """ "Equipped creature gets +1/+1. As long as it's legendary, it gets an additional +2/+2"."""
    from .statics import sentence

    about = m[1][:1].upper() + m[1][1:]
    out = sentence(p, f"{about} {m[2]}")
    for part in m[3].split(". ")[1:]:
        said = re.fullmatch(r"As long as it's ([^,]+), it (.+)", part)
        if not said:
            raise Refused(m[0])
        out += sentence(p, f"As long as {m[1]} is {said[1]}, {m[1]} {said[2]}")
    return out


@clause(r"(.+?) (gets? [^.]+)\. As long as ([^,]+), they also have ([^.]+)")
def they_also(p: Parser, m: re.Match[str]) -> list[str]:
    what = creatures(p, m[1])
    have = listing(abilities_in(Text(p), m[4]))
    found = f"Static(what: {listing(what)}, does: [Gain({have})])"
    first = one(p, f"{m[1][:1].upper()}{m[1][1:]} {m[2]}")
    return [*first, *when_so([found], Text(p).condition(m[3]))]


# ---- What is worn ----


@clause(rf"({WORN}|~) can't become untapped")
def stays_tapped(p: Parser, m: re.Match[str]) -> list[str]:
    what = "[This]" if m[1] == "~" else HOST
    return [f"Replace(would: Untap(what: {what}), does: [Do([])])"]


@clause(rf"({WORN}) can't have counters put on it")
def no_counters(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Cant(what: PutCounters({HOST}))"]


@clause(rf"({WORN}) can't be enchanted by other Auras")
def the_only_aura(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 303.4c, 704.5m]"""
    return [f'Cant(what: BeAttached(what: [Subtype("Aura"), Other], to: {HOST}))']


@clause(
    r"(enchanted creature) can't block creatures with power (equal to or )?greater than (?:the )?enchanted"
    r" creature's (toughness|power)"
)
def cant_block_big(p: Parser, m: re.Match[str]) -> list[str]:
    cmp = "Ge" if m[2] else "Gt"
    power = f"Power({cmp}, {m[3].title()}(Host(This)))"
    return [f"Cant(what: Block(what: {HOST}, whom: [Type(Creature), {power}]))"]


@clause(r"((?:enchanted|equipped) creature) gets \+X/\+X, where X is (its [^.]+)")
def by_its_own(p: Parser, m: re.Match[str]) -> list[str]:
    value = Text(p, it="Host(This)").value(m[2])
    return [f"Static(what: {HOST}, does: [Boost(power: {value}, toughness: {value})])"]


@clause(
    rf"((?:enchanted|equipped) creature) gets \+1/\+1 for each ({COUNTERS}) counter on other (.+)"
)
def for_their_counters(p: Parser, m: re.Match[str]) -> list[str]:
    on = [*Text(p).filters(m[3]), "Not(Among(Host(This)))"]
    n = f'Counters("{m[2]}", All({listing(on)}))'
    return [f"Static(what: {HOST}, does: [Boost(power: {n}, toughness: {n})])"]


@clause(r"the monarch controls enchanted creature")
def royal(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Static(what: {HOST}, does: [Control(All([Player, Holds(Monarch)]))])"]


@clause(
    r"enchanted creature loses all abilities and is an? (.+? with base power and toughness \d+/\d+)"
    r"(?: and (\".+\"))? named ([A-Z][\w' -]+)"
)
def another_person(p: Parser, m: re.Match[str]) -> list[str]:
    """It has only that name. [CR 612.8]"""
    article = "an" if m[1][0] in "AEIOUaeiou" else "a"
    found = one(p, f"Enchanted creature loses all abilities and is {article} {m[1]}")
    if len(found) != 1 or not found[0].endswith("])"):
        raise Refused(m[0])
    more_ = [f'Name("{m[3]}")']
    if m[2]:
        more_.append(f"Gain({listing(abilities_in(Text(p), m[2]))})")
    return [f"{found[0][:-2]}, {', '.join(more_)}])"]


@clause(
    r"((?:enchanted|equipped) creature) (.+?\.\") It's (an? [^.]+ in addition to its other types)"
)
def and_it_is(p: Parser, m: re.Match[str]) -> list[str]:
    from .statics import sentence

    about = m[1][:1].upper() + m[1][1:]
    return [*sentence(p, f"{about} {m[2]}"), *sentence(p, f"{about} is {m[3]}")]


@clause(
    r"if enchanted land would be destroyed, instead sacrifice ~ and that land gains indestructible until end of turn"
)
def for_the_land(p: Parser, m: re.Match[str]) -> list[str]:
    safe = "Lasting(what: Triggering, does: [Gain([Keyword(Indestructible)])])"
    return [
        f"Replace(would: Destroy(what: {HOST}), does: [Do([Sacrifice(who: You, what: [This]), {safe}])])"
    ]


# ---- What things are ----


@clause(
    r"(.+?) (?:has|have) base power and (?:base )?toughness each equal to (the number of [^.]+)"
)
def all_as_big(p: Parser, m: re.Match[str]) -> list[str]:
    value = Text(p).value(m[2])
    does = f"[Base(power: {value}, toughness: {value})]"
    return [f"Static(what: {listing(creatures(p, m[1]))}, does: {does})"]


@clause(
    r"(lands you control) are (\d+/\d+) creatures((?: with [^.]+)?)(?:\. They're| that are) still lands"
)
def living_lands(p: Parser, m: re.Match[str]) -> list[str]:
    found = one(p, f"Enchanted land is a {m[2]} creature{m[3]}. It's still a land")
    if len(found) != 1 or f"what: {HOST}, " not in found[0]:
        raise Refused(m[0])
    what = listing(Text(p).filters(m[1]))
    return [found[0].replace(f"what: {HOST}, ", f"what: {what}, ")]


@clause(
    r"(nonland permanents you control) and permanent spells you control are (artifacts|enchantments)"
    r" in addition to their other types"
)
@clause(
    r"(nonland permanents you control) are (artifacts|enchantments) in addition to their other types\. The same is"
    r" true for permanent spells you control and nonland permanent cards you own that aren't on the battlefield"
)
def of_that_type_too(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 205.1b]"""
    does = f"[CardTypes(types: [{m[2].title().removesuffix('s')}], keep: true)]"
    lasting = "Not(OneOf([Type(Instant), Type(Sorcery)]))"
    whats = [
        "[Not(Type(Land)), ControlledBy(You)]",
        f"[In(Stack), Spell, {lasting}, ControlledBy(You)]",
    ]
    if "The same" in m[0]:
        whats += [f"[In({z}), Not(Type(Land)), {lasting}, OwnedBy(You)]" for z in ELSEWHERE]
    return [f"Static(what: {what}, does: {does})" for what in whats]


@clause(
    r"other creatures you control are (.+? in addition to their other (?:creature )?types)\. The same is true for"
    r" creature spells you control and creature cards you own that aren't on the battlefield"
)
def others_everywhere(p: Parser, m: re.Match[str]) -> list[str]:
    mine = "Static(what: [Type(Creature), Other, ControlledBy(You)], "
    found = one(p, f"Other creatures you control are {m[1]}")
    if len(found) != 1 or not found[0].startswith(mine):
        raise Refused(m[0])
    does = found[0].removeprefix(mine)
    # "Other" is about this wherever it is: its own card isn't one of the others.
    whats = ["[In(Stack), Type(Creature), Other, ControlledBy(You)]"]
    whats += [f"[In({z}), Type(Creature), Other, OwnedBy(You)]" for z in ELSEWHERE]
    return [*found, *(f"Static(what: {what}, {does}" for what in whats)]


@clause(r"lands you control and land cards in your library are basic")
def all_basic(p: Parser, m: re.Match[str]) -> list[str]:
    does = "does: [Supertypes(add: [Basic])]"
    return [
        f"Static(what: [Type(Land), ControlledBy(You)], {does})",
        f"Static(what: [In(Library), Type(Land), OwnedBy(You)], {does})",
    ]


@clause(
    r"all cards that aren't on the battlefield, spells, and permanents are "
    r"(colorless|the chosen color in addition to their other colors)"
)
def everything_is(p: Parser, m: re.Match[str]) -> list[str]:
    does = "Colors(colors: [])"
    if m[1] != "colorless":
        does = f'ChosenColor(slot: "{chosen_slot(Text(p), "color")}", keep: true)'
    whats = ["[]", "[In(Stack), Spell]", *(f"[In({z})]" for z in ELSEWHERE)]
    return [f"Static(what: {what}, does: [{does}])" for what in whats]


@clause(
    r"each (.+? cards?) in your graveyard has the chosen creature type in addition to its other types"
)
def typed_graves(p: Parser, m: re.Match[str]) -> list[str]:
    what = [*Text(p).filters(m[1], "card"), "In(Graveyard)", "OwnedBy(You)"]
    slot = chosen_slot(Text(p), "type")
    return [f'Static(what: {listing(what)}, does: [ChosenType(slot: "{slot}", keep: true)])']


@clause(r"creatures you control enter as a copy of ~")
def all_alike(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 707.5]"""
    return [
        "Replace(would: Enter(what: [Type(Creature), ControlledBy(You)]), does: [CopyOf(of: This)])"
    ]


@clause(r"equipment named ([A-Z][\w' ]+), ~, and ([A-Z][\w' ]+) have indestructible")
def set_of_three(p: Parser, m: re.Match[str]) -> list[str]:
    names = f'OneOf([NameOf(This), Named("{m[1]}"), Named("{m[2]}")])'
    return [
        f'Static(what: [Subtype("Equipment"), {names}], does: [Gain([Keyword(Indestructible)])])'
    ]


@clause(r"(.+?) can't transform")
def stuck(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 701.28g]"""
    return [f"Cant(what: Transform({listing(creatures(p, m[1]))}))"]


# ---- What cards have that aren't on the battlefield ----


@clause(
    r"each (.+? cards?) in your graveyard(?: that's (exactly two colors))? has ([a-z -]+?)( =)?"
    r"(?:\. Its ([a-z]+) cost is equal to its mana cost)?"
)
def graves_have(p: Parser, m: re.Match[str]) -> list[str]:
    what = [*Text(p).filters(m[1], "card"), "In(Graveyard)", "OwnedBy(You)"]
    if m[2]:
        raise Refused(m[0])
    if m[4] or m[5]:
        word = m[3]
        if m[5] not in (None, word) or word not in WITH_COST:
            raise Refused(m[0])
        have = f"Named(word: {WITH_COST[word]}, cost: [ManaCostOf(of: This)])"
    elif m[3] in PLAIN:
        have = f"Keyword({PLAIN[m[3]]})"
    else:
        raise Refused(m[0])
    return [f"Static(what: {listing(what)}, does: [Gain([{have}])])"]


@clause(r"each (.+? cards?) you own that (?:isn't|aren't) on the battlefield has ([a-z-]+) =")
def own_cards_have(p: Parser, m: re.Match[str]) -> list[str]:
    what = Text(p).filters(m[1], "card")
    if m[2] not in WITH_COST:
        raise Refused(m[0])
    have = f"Named(word: {WITH_COST[m[2]]}, cost: [ManaCostOf(of: This)])"
    return [
        f"Static(what: {listing([f'In({z})', *what, 'OwnedBy(You)'])}, does: [Gain([{have}])])"
        for z in ("Stack", *ELSEWHERE)
    ]


# ---- Damage ----


@clause(r"each (creature .*with defender) assigns combat damage equal to its toughness rather than its power"
        r" and can attack as though it didn't have defender")  # fmt: skip
def walls_fight(p: Parser, m: re.Match[str]) -> list[str]:
    what = listing(Text(p).filters(m[1]))
    return [
        f"UsesToughness(what: {what}, to: [AssignDamage])",
        f"AttackAsThough(what: {what}, lacks: Defender)",
    ]


@clause(
    r"prevent all damage that would be dealt to you and permanents you control by sources with the chosen name"
)
def safe_from_name(p: Parser, m: re.Match[str]) -> list[str]:
    by, to = f'Chosen("{chosen_name(p)}")', "OneOf([Among(You), ControlledBy(You)])"
    return [f"Replace(would: Damage(by: [{by}], to: [{to}]), does: [Prevent(None)])"]


@clause(
    r"prevent all damage that would be dealt to a creature by another creature if they share a color"
)
def same_colors(p: Parser, m: re.Match[str]) -> list[str]:
    both = "Is(Triggering, [Not(Among(TriggeringOther)), SharesColor(TriggeringOther)])"
    return [
        "Replace(would: Damage(by: [Type(Creature)], to: [Type(Creature)]), "
        f"only_if: {both}, does: [Prevent(None)])"
    ]


# ---- Casting ----


@clause(r"you may cast the first (.*?spell) you cast each turn as though it had flash")
def first_with_flash(p: Parser, m: re.Match[str]) -> list[str]:
    spells = Spells(p, m[1])
    if spells.by is not None:
        raise Refused(m[0])
    spells.by = "You"
    cond = f"Compare(HowOften(when: {spells.cast('You')}), Eq, N(0))"
    return [f"AsThoughFlash(of: {spells.affected()}, only_if: {cond})"]


@clause(
    r"once during each of your turns, you may play an? ((?:[a-z]+ )?land)(?: from your graveyard)? or"
    r" cast an? (.*?spell(?: .+?)?) from your graveyard"
)
def land_or_spell(p: Parser, m: re.Match[str]) -> list[str]:
    spells = Spells(p, m[2])
    if spells.by or spells.zones:
        raise Refused(m[0])
    kinds = [all_of(Text(p).noun(m[1], card=True)), all_of(no_lands(spells))]
    return [f"MayPlayFrom(from: Graveyard, what: [{one_of(kinds)}], once: true)"]


@clause(r"you can't play lands or cast spells from your hand")
def empty_handed(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        "Cant(what: PlayLandsFrom(You, Hand))",
        "Cant(what: Use(Spells(cast_by: You, from: [Hand])))",
    ]


@clause(r"each (\w+) spell costs \{1\} more to cast for each (\w+) its controller controls")
def tax_on_own(p: Parser, m: re.Match[str]) -> list[str]:
    of = Spells(p, f"{m[1]} spells").affected()
    what = listing([*Text(p).filters(m[2]), "ControlledBy(TriggeringPlayer)"])
    return [f'CostChange(of: {of}, by: More([Mana("{{1}}")]), times: Count(All({what})))']


@line_rule(
    r"If ~ is in your opening hand, you may begin the game with (?:~|it) on the battlefield\."
)
def opens(p: Parser, m: re.Match[str]) -> list[str]:
    return ["OpeningHand(effects: [Move(what: This, to: Battlefield)])"]
