"""Static abilities: what is said of two groups at once, of a team, or in a second sentence, and
kinds of landwalk and protection."""

from __future__ import annotations

import re
from collections.abc import Callable

from mtg_cards.parse import (
    MANA,
    Parser,
    Refused,
    Text,
    abilities_in,
    all_of,
    keyword_rule,
    line_rule,
    listing,
    more,
    number,
)

from .statics import clause, one, top_level, when_so
from .statics_combat import creatures
from .statics_spells import CAST_WORDS, NTH, WHO, Spells, have_as_cast, player
from .statics_types import EACH, chosen_slot
from .statics_values import chosen_player

Number = Callable[[str], str]

# ---- Kinds of landwalk, protection, and banding ----

LANDS = {
    "nonbasic": "Not(Supertype(Basic))",
    "legendary": "Supertype(Legendary)",
    "snow": "Supertype(Snow)",
    "artifact": "Type(Artifact)",
}


@keyword_rule(r"(?i)(nonbasic|legendary|snow|artifact) landwalk")
def landwalk(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.14a]"""
    return [f"Landwalk([{LANDS[m[1].lower()]}])"]


@keyword_rule(r"(?i)snow (plains|island|swamp|mountain|forest)walk")
def snow_walk(p: Parser, m: re.Match[str]) -> list[str]:
    return [f'Landwalk([Supertype(Snow), Subtype("{m[1].title()}")])']


@keyword_rule(r"landwalk of the chosen type")
def chosen_walk(p: Parser, m: re.Match[str]) -> list[str]:
    return [f'Landwalk([Chosen("{chosen_slot(Text(p), "type")}")])']


@keyword_rule(r'"?[Bb]ands with other legendary creatures\.?"?')
def bands_with_legends(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.22b]"""
    return ["Named(word: BandsWithOther, what: [Supertype(Legendary), Type(Creature)])"]


@more("quality", r"each of its colors")
def from_its_colors(p: Parser, m: re.Match[str]) -> list[str]:
    return ["SharesColor(This)"]


@more("quality", r"Ring-bearers")
def from_bearers(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Designated(RingBearer)"]


@more("quality", r"creatures of the chosen type")
def from_chosen_type(p: Parser, m: re.Match[str]) -> list[str]:
    return [f'Type(Creature), Chosen("{chosen_slot(Text(p), "type")}")']


@more("quality", r"the chosen player")
def from_chosen_player(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"BelongsTo({chosen_player(p)})"]


# ---- Who they are ----

TEAM = "ControlledBy(Each([You, All([Teammate])]))"


@more("filters", r"(.+?) your team controls")
def of_the_team(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    if zone == "card":
        raise Refused(m[0])
    return [*t.filters(m[1], zone), TEAM]


@more("filters", r"((?:other )?)outlaws?((?: .+)?)")
def outlaws(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """[CR 700.12a]"""
    if zone == "card":
        raise Refused(m[0])
    return ["Outlaw", *t.filters(f"{m[1]}permanents{m[2]}", zone)]


@more("filters", r"(.+?) with no abilities")
def plain(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1], zone), "NoAbilities"]


@more("filters", r"(.+?) that you've put one or more \+1/\+1 counters on this turn")
def grown_now(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    if zone == "card":
        raise Refused(m[0])
    put = 'CountersPut(kind: "+1/+1", what: [], by: You)'
    return [*t.filters(m[1], zone), f"Happened(when: {put}, to: It)"]


@more("filters", r"(.*?)Eldrazi Spawn (creatures?.*)")
def spawn(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1] + m[2], zone), 'Subtype("Eldrazi")', 'Subtype("Spawn")']


@clause(
    r"(?:each|all) (.+?) (?:is a creature|are creatures) in addition to (?:its|their) other types and"
    r" (?:has|have) base power and (?:base )?toughness each equal to (?:its|their) mana values?"
)
def alive(p: Parser, m: re.Match[str]) -> list[str]:
    value = f"ManaValue({EACH})"
    return [
        f"Static(what: {listing(Text(p).filters(m[1]))}, does: [CardTypes(types: [Creature], keep: true), "
        f"Base(power: {value}, toughness: {value})])"
    ]


#: What can be said of two groups by itself, also if something is in both: it isn't added up.
BOTH = re.compile(r"(?:can't|have|enter tapped|lose|are) .*|enter tapped")


@clause(
    r"((?:[a-z-]+ )?creatures?|artifacts|[a-z]+ lands|[a-z-]+ permanents)((?: [^.]*?)?),? and "
    r"((?:other )?[A-Za-z-]+(?: [a-z]+)?(?: spells)?)((?: (?:you control|your opponents control))?)"
    r" ((?:can't|have|enter tapped|are) ?[^.]*)"
)
def two_groups(p: Parser, m: re.Match[str]) -> list[str]:
    """ "White creatures and blue creatures can't block". Whose they are may be said once."""
    whose = m[2] or m[4]
    if m[2].strip() not in ("", "you control", "your opponents control"):
        raise Refused(m[0])
    if not m[4] and m[2]:
        # "Lands you control and artifacts have": whose are those?
        raise Refused(m[0])
    if re.search(r"\b(?:it|its|their|they|each|gets?|additional)\b|[+-]\d", m[5]):
        raise Refused(m[0])
    second = m[3][:1].upper() + m[3][1:]
    return [
        *one(p, f"{m[1][:1].upper()}{m[1][1:]}{whose} {m[5]}"),
        *one(p, f"{second}{m[4]} {m[5]}"),
    ]


@clause(r"(.+?) and other (.+? creatures(?: you control)?) (gets? [+-]\d+/[+-]\d+)")
def these_and_others(p: Parser, m: re.Match[str]) -> list[str]:
    """ "Saproling creatures and other Treefolk creatures get +1/+1": once each."""
    if m[1] == "~":
        raise Refused(m[0])
    found = p.static(f"Creatures {m[3]}.")
    first, second = creatures(p, m[1]), [*creatures(p, m[2]), "Other"]
    if len(found) != 1 or "what: [Type(Creature)], " not in found[0]:
        raise Refused(m[0])
    which = f"OneOf([{all_of(first)}, {all_of(second)}])"
    return [found[0].replace("what: [Type(Creature)], ", f"what: [{which}], ")]


@clause(r"you and ~ have (.+)")
def you_and_this(p: Parser, m: re.Match[str]) -> list[str]:
    have = listing(abilities_in(Text(p), m[1]))
    return [f"PlayersHave(have: {have})", f"Static(what: [This], does: [Gain({have})])"]


# ---- A creature that is the only one ----


@line_rule(r"As long as you control exactly one creature, that creature (.+)\.")
def the_only_one(p: Parser, m: re.Match[str]) -> list[str]:
    said = re.sub(r"\b(gets|has)\b", lambda w: {"gets": "get", "has": "have"}[w[1]], m[1])
    found = one(p, f"creatures you control {said}")
    return when_so(found, "Is(You, [Controls([Type(Creature)], Eq, N(1))])")


# ---- More than one sentence ----


@clause(
    r"((?:enchanted|equipped) creature|~) has (.+?) during your turn\. Otherwise, it has ([^.]+)"
)
def by_turns(p: Parser, m: re.Match[str]) -> list[str]:
    what = listing(creatures(p, m[1]))
    yours, others = (listing(abilities_in(Text(p), x)) for x in (m[2], m[3]))
    return [
        f"Static(what: {what}, does: [Gain({yours})], only_if: TurnOf(You))",
        f"Static(what: {what}, does: [Gain({others})], only_if: Not(TurnOf(You)))",
    ]


@clause(
    r"((?:enchanted|equipped) creature) has protection from the chosen color\. This effect doesn't remove (~|.+)"
)
def spared(p: Parser, m: re.Match[str]) -> list[str]:
    slot = chosen_slot(Text(p), "color")
    spares = {
        "~": "Among(Giver)",
        "Auras and Equipment you control that are already attached to it": None,
    }.get(m[2], "")
    if spares is None:
        raise Refused(m[0])
    if not spares:
        raise Refused(m[0])
    return [
        f'Static(what: {listing(creatures(p, m[1]))}, does: [Gain([Named(word: Protection, what: [Chosen("{slot}")], '
        f"spares: [{spares}])])])"
    ]


@clause(r"enchanted land is an? (\w+(?:, \w+)*,? and \w+)")
def several_basics(p: Parser, m: re.Match[str]) -> list[str]:
    """It loses its other land types and its abilities. [CR 305.7]"""
    from mtg_cards.parse import words

    kinds = [Text(p).subtype(w)[8:-1] for w in words(m[1])]
    if not all(k.strip('"') in ("Plains", "Island", "Swamp", "Mountain", "Forest") for k in kinds):
        raise Refused(m[0])
    return [f"Static(what: [Among(Host(This))], does: [Subtypes(types: {listing(kinds)})])"]


NAMED = r"(?: named ([A-Z][\w' -]+))?"


@clause(
    r"enchanted (?:permanent|creature|land|artifact) is an? ((?:colorless )?)(?:(Food|Treasure|Clue) )?"
    r"(land|artifact|enchantment)(?: with (.+?))? and loses all other card types( and abilities)?"
)
def only_this(p: Parser, m: re.Match[str]) -> list[str]:
    does = [f"CardTypes(types: [{m[3].title()}])"]
    if m[2]:
        does.append(f'Subtypes(types: ["{m[2]}"])')
    if m[1]:
        does.append("Colors(colors: [])")
    if m[5]:
        does.append("LoseAbilities")
    if m[4]:
        if not m[5]:
            raise Refused(m[0])
        does.append(f"Gain({listing(abilities_in(Text(p), m[4]))})")
    return [f"Static(what: [Among(Host(This))], does: {listing(does)})"]


# ---- Attacking and blocking ----


@clause(
    r"(enchanted (?:creature|permanent)) can't attack, block, or (transform|crew Vehicles)"
    r"(?:(?:, and i|\. I)ts activated abilities can't be activated( unless they're mana abilities)?)?"
)
def cant_do_much(p: Parser, m: re.Match[str]) -> list[str]:
    host = "[Among(Host(This))]"
    last = f"Transform({host})" if m[2] == "transform" else f"BeUsedFor(what: {host}, act: Crew)"
    out = [f"Cant(what: Attack(what: {host}))", f"Cant(what: Block(what: {host}))"]
    out.append(f"Cant(what: {last})")
    if "activated abilities" in m[0]:
        out.append(f"Cant(what: Use(Abilities(of: {host}{', mana: false' if m[3] else ''})))")
    return out


@clause(r"(.+?) attacks? or blocks? each combat if able")
def fights(p: Parser, m: re.Match[str]) -> list[str]:
    what = listing(creatures(p, m[1]))
    return [f"Must(what: Attack(what: {what}))", f"Must(what: Block(what: {what}))"]


@clause(r"all creatures attack enchanted creature's controller each combat if able")
def attack_them(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Must(what: Attack(what: [Type(Creature)], whom: Controller(Host(This))))"]


@clause(r"((?:enchanted|equipped) creature) (.+), and all creatures able to block it do so")
def and_lures(p: Parser, m: re.Match[str]) -> list[str]:
    first = one(p, f"{m[1][:1].upper()}{m[1][1:]} {m[2]}")
    return [*first, "Must(what: Block(whom: [Among(Host(This))]))"]


@clause(r"~ can't attack a player it has already attacked this turn")
def not_again(p: Parser, m: re.Match[str]) -> list[str]:
    before = "Happened(when: Attacks(what: [This]), to: Other)"
    return [f"Cant(what: Attack(what: [This], whom: All([Player, {before}])))"]


@clause(
    r"(.+? creatures) can't attack unless their controller sacrifices a land of their choice for each"
    r" (.+? creature) they control that's attacking"
)
def land_to_attack(p: Parser, m: re.Match[str]) -> list[str]:
    if m[1].lower() != m[2].lower() + "s":
        raise Refused(m[0])
    what = listing(creatures(p, m[1]))
    return [f"AttackCost(what: {what}, cost: [Sacrifice(what: [Type(Land)])])"]


@clause(
    r"(.*?creatures) can't block (creatures you control )?unless their controller pays "
    rf"({MANA}|\d+ life) for each (?:blocking creature they control|of those creatures)"
)
def cost_to_block(p: Parser, m: re.Match[str]) -> list[str]:
    whom = "whom: [Type(Creature), ControlledBy(You)], " if m[2] else ""
    cost = f'Mana("{m[3]}")' if m[3].startswith("{") else f"Life({number(m[3].split()[0])})"
    return [f"BlockCost(what: {listing(creatures(p, m[1]))}, {whom}cost: [{cost}])"]


@clause(r"except for creatures named ~ and (.+?), (creatures you control) can't attack")
def all_but_these(p: Parser, m: re.Match[str]) -> list[str]:
    spared_ = f"OneOf([NameOf(This), {all_of(creatures(p, m[1]))}])"
    what = [*creatures(p, m[2]), f"Not({spared_})"]
    return [f"Cant(what: Attack(what: {listing(what)}))"]


# ---- Spells ----


def words_for_casting(p: Parser, text: str) -> list[str]:
    have = abilities_in(Text(p), text)
    pattern = rf"(?:Keyword\(|Named\(word: )(?:{'|'.join(CAST_WORDS)})\b"
    if not all(re.match(pattern, h) for h in have):
        raise Refused(text)
    return have


@clause(
    r"the (first|second|third) (.*?spell(?: .+?)?) you cast (?:(from .+?) )?"
    r"(each turn|during each of your turns) has (.+)"
)
def nth_spell_has(p: Parser, m: re.Match[str]) -> list[str]:
    spells = Spells(p, m[2] + (f" {m[3]}" if m[3] else ""))
    if spells.by is not None:
        raise Refused(m[0])
    spells.by = "You"
    have = words_for_casting(p, m[5])
    found = have_as_cast(spells, have, NTH[m[1]])
    if found.startswith("Static("):
        return [found] if m[4] == "each turn" else when_so([found], "TurnOf(You)")
    # The one that is being cast doesn't count yet. [CR 601.2i]
    cond = f"Compare(HowOften(when: {spells.cast('You')}), Eq, N({NTH[m[1]]}))"
    if m[4] != "each turn":
        cond = f"AllOf([TurnOf(You), {cond}])"
    return when_so([found], cond)


@clause(
    r"each (player|opponent) who has cast an? (.+? spell) this turn can't cast additional (.+? spell)s"
)
def only_one_such(p: Parser, m: re.Match[str]) -> list[str]:
    if m[2] != m[3]:
        raise Refused(m[0])
    spells = Spells(p, m[2])
    who = f"[{m[1].title()}, Happened(when: {spells.cast('Players')}, to: Player)]"
    spells.by = f"All({who})"
    return [f"Cant(what: Use({spells.affected()}))"]


@clause(r"players can cast spells( and activate abilities)? only during their own turns")
def own_turns(p: Parser, m: re.Match[str]) -> list[str]:
    others = "All([Player, Not(ActivePlayer)])"
    out = [f"Cant(what: Use(Spells(cast_by: {others})))"]
    if m[1]:
        out.append(f"Cant(what: Use(Abilities(activated_by: {others})))")
    return out


@clause(
    r"you may (cast (.*?spells(?: .+?)?) without paying their mana costs?|"
    r"(pay [^.]+?|collect evidence \d+) rather than pay the mana cost for (.*?spells(?: .+)?))"
)
def free_or_else(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 118.9]"""
    spells = Spells(p, m[2] or m[4])
    cost: list[str]
    if m[2]:
        if spells.by is not None:
            raise Refused(m[0])
        spells.by, cost = "You", []
    else:
        cost, zone = Text(p).cost(m[3][:1].upper() + m[3][1:])
        if zone != "Battlefield" or re.search(r"\bX\b", str(cost)):
            raise Refused(m[0])
    if spells.by != "You":
        raise Refused(m[0])
    return [
        f"AsCast(of: {spells.affected()}, gain: [Gain([AlternativeCost(cost: {listing(cost)})])])"
    ]


@clause(r"you (?:can|may) spend mana of any type to cast (.*?spells(?: .+)?)")
def any_type(p: Parser, m: re.Match[str]) -> list[str]:
    spells = Spells(p, m[1])
    if spells.by is not None:
        raise Refused(m[0])
    spells.by = "You"
    return [f"AnyMana(of: {spells.affected()})"]


@clause(r"(.*?spells(?: .+?)?) cost an additional (\d+) life to cast")
def life_to_cast(p: Parser, m: re.Match[str]) -> list[str]:
    of = Spells(p, m[1]).affected()
    return [f"CostChange(of: {of}, by: More([Life(N({m[2]}))]))"]


@line_rule(r"You can't cast (?:this spell|~) unless ([^.]+)\.")
def only_if_so(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"CastOnlyIf({Text(p, it='This').condition(m[1])})"]


@clause(
    rf"({WHO}) can't cast spells from (graveyards|exile) or activate abilities of cards in graveyards"
)
def graves_are_closed(p: Parser, m: re.Match[str]) -> list[str]:
    who = player(p, m[1])
    if m[2] != "graveyards":
        raise Refused(m[0])
    cast, use = (f"cast_by: {who}, ", f"activated_by: {who}, ") if who else ("", "")
    return [
        f"Cant(what: Use(Spells({cast}from: [Graveyard])))",
        f"Cant(what: Use(Abilities({use}of: [In(Graveyard)])))",
    ]


# ---- What becomes of what was played like that ----

RIDERS = {
    r"that (?:creature|artifact|artifact creature|permanent) enters with a finality counter on it":
        'Gain([Replace(would: Enter(), does: [Counters(kind: "finality", count: N(1))])])',
    r"that (?:creature|artifact|artifact creature|permanent) enters tapped":
        "Gain([Replace(would: Enter(), does: [Tapped])])",
}  # fmt: skip


@clause(
    r"((?:once during each of your turns, )?you may (?:cast|play) [^.]+)\. "
    r"If you (?:do|cast a(?: creature)? spell this way), (?:(that .+)|it gains (\".+\"))"
)
def played_so(p: Parser, m: re.Match[str]) -> list[str]:
    found = one(p, m[1][:1].upper() + m[1][1:])
    if len(found) != 1 or not found[0].startswith("MayPlayFrom(") or top_level(found[0], "gains"):
        raise Refused(m[0])
    if m[3]:
        gains = f"Gain({listing(abilities_in(Text(p), m[3]))})"
    else:
        gains = next((g for r, g in RIDERS.items() if re.fullmatch(r, m[2])), "")
    if not gains:
        raise Refused(m[0])
    return [f"{found[0][:-1]}, gains: [{gains}])"]


# ---- Cards that are drawn ----


@line_rule(
    r"Reveal the first card you draw (each turn|on each of your turns)\. "
    r"Whenever you reveal an? (.+?) card this way, ([^.]+)\."
    r"(?: Whenever you reveal an? (.+?) card this way, ([^.]+)\.)?"
)
def first_drawn(p: Parser, m: re.Match[str]) -> list[str]:
    out = []
    for what, does in ((m[2], m[3]), (m[4], m[5])):
        if what:
            kind = listing(Text(p).noun(what, card=True))
            body = Text(p).body(does[:1].upper() + does[1:] + ".")
            out.append(f"RevealsFirstDrawn(what: {kind}, body: {body})")
    return out if m[1] == "each turn" else when_so(out, "TurnOf(You)")


# ---- Seeing cards ----


@clause(
    r"you may look at (the top card of your library and at )?face-down creatures"
    r" (you don't control|your opponents control) any time"
)
def see_face_down(p: Parser, m: re.Match[str]) -> list[str]:
    whose = "Not(ControlledBy(You))" if "don't" in m[2] else "ControlledBy(Opponents)"
    out = ["Shows(what: Top(), to: You)"] if m[1] else []
    return [*out, f"Shows(what: All([Type(Creature), FaceDown, {whose}]), to: You)"]


# ---- Turning face up ----


@line_rule(r"As ~ (enters or )?is turned face up, put ([^.]+?) counters? on it\.")
def face_up_with(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 614.1e, 708.8]"""
    found = one(p, f"~ enters with {m[2]} counters on it")
    if len(found) != 1 or not (n := re.fullmatch(r"Replace\(would: Enter\(\), (.+)\)", found[0])):
        raise Refused(m[0])
    out = [found[0]] if m[1] else []
    return [*out, f"Replace(would: TurnFaceUp(), {n[1]})"]


# ---- Flagbearers ----


@line_rule(
    r"While an opponent is choosing targets as part of casting a spell they control or activating an ability they"
    r" control, that player must choose at least one Flagbearer on the battlefield if able\."
)
def flagbearer(p: Parser, m: re.Match[str]) -> list[str]:
    return ['Must(what: Target(who: Opponents, what: [Subtype("Flagbearer")]))']


# ---- Lands that need others ----


@line_rule(
    r"If ~ would enter, (sacrifice|you may discard) (.+?) instead\. If you do, put ~ onto the battlefield\. "
    r"If you don't, put it into its owner's graveyard\."
)
def for_others(p: Parser, m: re.Match[str]) -> list[str]:
    dies = "Change([To(zone: Graveyard)])"
    if m[1] != "sacrifice":
        cost, _ = Text(p).cost(f"Discard {m[2]}")
        does = f"MayPay(cost: {listing(cost)}, or_else: [{dies}])"
    else:
        n = re.fullmatch(r"(an?|two) (untapped )?([A-Z]?\w+?)s?", m[2])
        if not n:
            raise Refused(m[0])
        kind = m[2].partition(" ")[2]
        what = [*Text(p).filters(kind), "ControlledBy(You)"]
        count = 2 if n[1] == "two" else 1
        take = f"Sacrifice(who: You, what: {listing(what[:-1])}, count: N({count}))"
        # As many as there are go even if they are too few. [CR 609.3]
        does = (
            f"If(cond: Compare(Count(All({listing(what)})), Ge, N({count})), then: [{take}], "
            f"or_else: [{take + ', ' if count > 1 else ''}{dies}])"
        )
    return [f"Replace(would: Enter(), does: [First([{does}])])"]
