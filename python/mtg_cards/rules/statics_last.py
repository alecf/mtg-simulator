"""Static abilities of one card or a few: how they enter, what becomes something else, what has an
ability for a while, and what is cast from elsewhere and gets something by it."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    Parser,
    Refused,
    Text,
    line_rule,
    listing,
    more,
    number,
    rule,
)

from .effects_copies import Exceptions
from .library import EXILED, exiled_before
from .statics import clause
from .statics_combat import creatures
from .statics_entering import ENTERS, first
from .statics_more import noted
from .statics_spells import Spells, no_lands
from .statics_types import ELSEWHERE

THESE = f"Those({EXILED}, [In(Exile)])"


def subtype(p: Parser, word: str) -> str:
    """In quotes, as `Subtypes` has it."""
    return Text(p).subtype(word).removeprefix("Subtype(").removesuffix(")")


# ---- How it enters ----


@line_rule(r"(~ escapes with [^.\"]+\.) When it enters this way, ([^\"]+)")
def escapes_and_then(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.138c]"""
    found = p.static(m[1])
    [then] = p.inner(f"When ~ enters, {m[2]}")
    start = "Triggered(when: Moves(what: [This], to: Battlefield), "
    if not then.startswith(start) or "only_if" in then:
        raise Refused(m[0])
    return [*found, then.replace(start, f'{start}only_if: Paid("Escape"), ', 1)]


@line_rule(r"As ~ enters, turn all other (nontoken creatures|creatures) face down\.")
def turns_the_others(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 708.2a]"""
    what = listing([*Text(p).filters(m[1]), "Other"])
    return [ENTERS.format("", listing([first(f"TurnFaceDown(All({what}))")]))]


@line_rule(r"As ~ is turned face up, you may attach it to (an? [^.]+)\.")
def attached_as_it_turns(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 708.8]"""
    t = Text(p, it="This")
    what = listing(["HostFor(This)", *t.filters(re.sub(r"^an? ", "", m[1]))])
    chosen = f'Choose(from: {what}, min: N(0), slot: "it")'
    then = (
        'If(cond: Compare(Count(Slot("it")), Ge, N(1)), then: [Attach(what: This, to: Slot("it"))])'
    )
    return [f"Replace(would: TurnFaceUp(), does: [Also([{chosen}, {then}])])"]


@line_rule(r"As an? ([^,.]+?) enters, it becomes an? (\d+)/(\d+) ([A-Z]\w+) creature in addition to its other types\.")  # fmt: skip
def others_become(p: Parser, m: re.Match[str]) -> list[str]:
    what = listing(Text(p).filters(m[1]))
    kind = subtype(p, m[4])
    is_now = (
        f"CardTypes(types: [Creature], keep: true), Subtypes(types: [{kind}], keep: true), "
        f"Base(power: N({m[2]}), toughness: N({m[3]}))"
    )
    return [f"Replace(would: Enter(what: {what}), does: [Gains([{is_now}])])"]


# ---- As a copy ----

COPY = r"[Yy]ou may have ~ enter as a copy of (any|an?|another) ([^.\",]+?)(?: on the battlefield)?, except "


def copied(p: Parser, what: str, change: str) -> list[str]:
    chosen = f'Choose(from: {what}, min: N(0), slot: "it")'
    return [ENTERS.format("", listing([first(chosen, change)]))]


def whom(p: Parser, m: re.Match[str]) -> str:
    said = f"another {m[2]}" if m[1] == "another" else m[2]
    return listing(Text(p, it="This").filters(said))


def but(p: Parser, said: str) -> list[str]:
    """What is said after "except", without the brackets."""
    found = Exceptions(Text(p, it="This", has_x=True), enters=True)
    found.read(said)
    return [found.all()[1:-1]]


@line_rule(COPY + r"it has ([a-z]+) (\d+) if that creature doesn't have ([a-z]+)\.")
def copy_that_has_it(p: Parser, m: re.Match[str]) -> list[str]:
    """What the copy has is what that creature has, as far as that is copied. [CR 707.2]"""
    if m[3] != m[5]:
        raise Refused(m[0])
    word = m[3].title()
    lacks = f'If(cond: Is(Slot("it"), [Not(Has({word}))])'
    has = f'CopyOf(of: Slot("it"), except: [{but(p, f"it has {m[3]} {m[4]}")[0]}])'
    return copied(p, whom(p, m), f'{lacks}, then: [Change([{has}])], or_else: [Change([CopyOf(of: Slot("it"))])])')  # fmt: skip


@line_rule(COPY + r"it (enters with an? [a-z]+ counter on it) if you control that creature\.")
def copy_of_your_own(p: Parser, m: re.Match[str]) -> list[str]:
    kind = m[3].removeprefix("enters with a ").removesuffix(" counter on it")
    mine = 'If(cond: Is(Slot("it"), [ControlledBy(You)])'
    copy = 'CopyOf(of: Slot("it")'
    return copied(
        p,
        whom(p, m),
        f'{mine}, then: [Change([{copy}, except: [Counters(kind: "{kind}")])])], or_else: [Change([{copy})])])',
    )


@line_rule(
    COPY
    + r"([^\".]+?)(?:,? and,?) if it's a creature, it (enters with [^.\"]+? on it) and has ([a-z]+)\."
)
def copy_if_it_is(p: Parser, m: re.Match[str]) -> list[str]:
    more_if = f"{but(p, f'it {m[4]}')[0]}, {but(p, f'it has {m[5]}')[0]}"
    than = f"{but(p, m[3])[0]}, IfIs(what: [Type(Creature)], then: [{more_if}])"
    return copied(p, whom(p, m), f'Change([CopyOf(of: Slot("it"), except: [{than}])])')


# ---- What they are ----


@line_rule(
    r"All ([A-Z][a-z]+s) and all ([A-Z][a-z]+s) are (\d+)/(\d+) (white|blue|black|red|green) "
    r"([A-Z][a-z]+) creatures and ([A-Z][a-z]+) lands in addition to their other types\."
)
def both_are_both(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p)
    these = (
        f"OneOf({listing(t.filters(x)[0] if len(t.filters(x)) == 1 else '' for x in (m[1], m[2]))})"
    )
    if "(, " in these or these.endswith(", ])"):
        raise Refused(m[0])
    return [
        f"Static(what: [{these}], does: [CardTypes(types: [Creature, Land], keep: true), "
        f"Subtypes(types: [{subtype(p, m[6])}, {subtype(p, m[7])}], keep: true), "
        f"Colors(colors: [{m[5].title()}]), Base(power: N({m[3]}), toughness: N({m[4]}))])"
    ]


@clause(r"~ gets \+X/\+Y, where X is the exiled creature card's power and Y is its toughness")
def as_much_as_exiled(p: Parser, m: re.Match[str]) -> list[str]:
    if not exiled_before(Text(p), "the exiled card"):
        raise Refused(m[0])
    card = f"Those({EXILED}, [In(Exile), Type(Creature)])"
    return [
        f"Static(what: [This], does: [Boost(power: Power({card}), toughness: Toughness({card}))])"
    ]


@clause(
    r"(.+? you control and .+? you control) are the chosen type in addition to their other creature types\. The same "
    r"is true for creature spells you control and creature cards you own that aren't on the battlefield"
)
def chosen_everywhere(p: Parser, m: re.Match[str]) -> list[str]:
    does = 'ChosenType(slot: "type", keep: true)'
    if "choose a creature type" not in p.about:
        raise Refused(m[0])
    whats = [listing(creatures(p, x)) for x in m[1].split(" and ")]
    whats.append("[In(Stack), Spell, Type(Creature), ControlledBy(You)]")
    whats += [f"[In({z}), Type(Creature), OwnedBy(You)]" for z in ELSEWHERE]
    return [f"Static(what: {what}, does: [{does}])" for what in whats]


# ---- What has an ability ----


@more("filters", r"non-([A-Z]\w+) instant (?:and|or) sorcery cards?((?: .+)?)")
def spells_but_not(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    these = t.filters(f"instant or sorcery card{m[2]}", zone) if zone else t.filters(f"instant or sorcery card{m[2]}")  # fmt: skip
    return [*these, f"Not({t.subtype(m[1])})"]


@clause(r"spells you cast from your (hand) with mana value X or less have cascade, where X is (.+)")
def cascade_up_to(p: Parser, m: re.Match[str]) -> list[str]:
    x = Text(p, it="This").value(m[2])
    what = f"[In(Stack), Spell, ControlledBy(You), CastFrom(Hand), ManaValue(Le, {x})]"
    return [f"Static(what: {what}, does: [Gain([Keyword(Cascade)])])"]


@more("value", r"the total amount of life your opponents have lost this turn")
def lost_by_opponents(t: Text, m: re.Match[str]) -> str:
    return "LifeLost(Opponents)"


@line_rule(
    r"As long as ~ is equipped, if a triggered ability of ~ or an Equipment attached to it "
    r"triggers, that ability triggers an additional time\."
)
def twice_while_equipped(p: Parser, m: re.Match[str]) -> list[str]:
    worn = 'AllOf([Subtype("Equipment"), AttachedTo([Among(This)])])'
    twice = f"TriggersAgain(of: [OneOf([Among(This), {worn}])])"
    cond = 'Exists([Subtype("Equipment"), AttachedTo([Among(This)])])'
    return [f"Static(what: [This], only_if: {cond}, does: [Gain([{twice}])])"]


@clause(
    r"each opponent's maximum hand size is equal to ([a-z]+) minus the number of those card types"
)
def fewer_for_types(p: Parser, m: re.Match[str]) -> list[str]:
    if not re.search(r"card types among cards in your graveyard, each opponent's", p.about):
        raise Refused(m[0])
    types = "TypesAmong(All([In(Graveyard), OwnedBy(You)]))"
    return [
        f"HandSize(who: Opponents, to: Is(Max([N(0), Sum([{number(m[1])}, Times(-1, {types})])])))"
    ]


# ---- From elsewhere ----


@line_rule(
    r"Once each turn, you may cast a spell from the top of your library if it shares a card type "
    r"with a card exiled with ~\."
)
def of_a_type_with_exiled(p: Parser, m: re.Match[str]) -> list[str]:
    shares = f"SharesCardType({THESE})"
    return [
        f"MayPlayFrom(from: Library, what: [{shares}, Not(Type(Land))], once: true, any_turn: true)"
    ]


@line_rule(
    r"You may cast ([^.\"]*?)([A-Z]\w+) spells from the top of your library\. When you cast an? \2 "
    r"spell this way, it gains (\"[^\"]+\")"
)
def gains_from_top(p: Parser, m: re.Match[str]) -> list[str]:
    """What the spell gains, the permanent that it becomes has as well. [CR 400.7b]"""
    all_of_them = no_lands(Spells(p, f"{m[1]}{m[2]} spells"))
    kind = no_lands(Spells(p, f"{m[2]} spells"))
    has = p.inner(m[3][1:-1])
    gain = f"Gain([Static(what: [This], only_if: Is(This, {listing(kind)}), does: [Gain({listing(has)})])])"
    return [f"MayPlayFrom(from: Library, what: {listing(all_of_them)}, gains: [{gain}])"]


@more("condition", r"you've cast another (white|blue|black|red|green) spell this turn")
def another_of_the_color(t: Text, m: re.Match[str]) -> str:
    """As it enters. The spell that it was isn't another one, if that had the color and you cast it."""
    if not re.search(
        r"^(?:When ~ enters, |~ enters with )[^\n]*\banother \w+ spell this turn",
        t.cards.about,
        re.M,
    ):
        raise Refused(m[0])
    color = f"Color({m[1].title()})"
    own = f"AllOf([{noted(t, f'was {m[1]}', f'Is(This, [{color}])')}, WasCast(You)])"
    cast = f"HowOften(when: Casts(who: You, what: [{color}]))"
    return f"Compare({cast}, Gt, If({own}, N(1), N(0)))"


@rule(r"~ has base power and toughness X/X")
def base_of_x(t: Text, m: re.Match[str]) -> list[str]:
    x = t.x()
    return [f"Lasting(what: This, does: [Base(power: {x}, toughness: {x})], until: Forever)"]
