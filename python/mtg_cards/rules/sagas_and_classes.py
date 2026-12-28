"""What cards with several faces, Sagas, Classes, and battles say that few others do."""

from __future__ import annotations

import re
from copy import deepcopy

from mtg_cards.parse import (
    COLORS,
    COUNTERS,
    EXILED,
    GONE,
    MANA,
    NUM,
    Parser,
    Refused,
    Text,
    listing,
    more,
    number,
    own_cost,
    paid,
    rule,
)

GRAVEYARD = "from: Battlefield, to: Graveyard"


# ---- When something is done ----


#: What comes before the instructions of a sentence: "Whenever this creature attacks, ".
HEAD = re.compile(
    r"(?:(?:[^.:\"\n]+ — )?(?:When|Whenever|At) [^,.\"\n]+, |[^.\"\n]+: |[^.,:\"\n]+ — |• )?(?:[Tt]hen )?"
)


def all_of_it(t: Text, said: str) -> bool:
    """Whether this is all that a sentence says to do. "Gain 2 life and draw a card if ...": who knows
    whether that is about both."""
    found = [*re.finditer(re.escape(said), t.cards.about, re.I)]
    for one in found:
        before = re.split(r"(?<=\.) |\n|\"", t.cards.about[: one.start()])[-1]
        after = t.cards.about[one.end() :]
        if not HEAD.fullmatch(before) or re.match(r",| and\b", after):
            return False
    return bool(found)


@rule(r"([^.\"]+?) if ((?!able\b)[^.\"]+)")
def if_so(t: Text, m: re.Match[str]) -> list[str]:
    """ "Draw a card if you control a Wizard"."""
    if re.search(r"\b(?:only|even|as|instead|unless|whether|except|may|then)\b|,", m[1]):
        raise Refused(m[0])
    if re.search(r"\bat (?:the beginning|the end|end) of\b", m[1]):
        raise Refused(
            m[0]
        )  # "Sacrifice it at the next end step if it's red" is asked at that time.
    if re.search(r"\b(?:instead|this way|unless)\b", m[2]) or (paid(m[2]) and "target" in m[1]):
        raise Refused(m[0])
    if not all_of_it(t, m[0]):
        raise Refused(m[0])
    before = deepcopy(t)
    found = t.clause(m[1])
    try:
        cond = before.condition(m[2])
    except Refused:
        # It is about what has just been targeted.
        cond = t.condition(m[2])
        if 'Slot("' in cond:
            raise
    if len(before.targets) != len(t.targets) and before.targets != t.targets[: len(before.targets)]:
        raise Refused(m[0])
    if any(x.startswith("Delayed(") for x in found):
        raise Refused(m[0])  # "Sacrifice it at end of turn if ...": it is asked about then.
    return [f"If(cond: {cond}, then: {listing(found)})"]


@rule(r"(sacrifice|discard|exile) ([^.]+)\. If you can't, (.+)")
def if_you_cant(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 118.12]"""
    if "target" in m[2] or t.targets or re.search(r"\b(?:it|that|them|those)\b", m[2]):
        raise Refused(m[0])
    cost = own_cost(t, f"{m[1]} {m[2]}")
    otherwise = t.effects(re.sub(r"\b(tap ~ and) it\b", r"\1 ~", m[3]) + ".")
    if few := re.search(r", count: N\(\d+\)\)$", cost[0]):
        # As much as possible is done anyway. [CR 609.3]
        what = re.fullmatch(r"Exile\(what: (.*)", cost[0][: few.start()])
        if not what or "In(Graveyard)" not in what[1]:
            raise Refused(m[0])
        otherwise.insert(0, f"Move(what: All({what[1]}), to: Exile)")
    return [f"MayPay(must: true, cost: {listing(cost)}, or_else: {listing(otherwise)})"]


@rule(
    r"if it (was an? [^.]+? card), ([^.]+)\. If it (was an? [^.]+? card), ([^.]+)\. Otherwise, ([^.]+)"
)
def neither(t: Text, m: re.Match[str]) -> list[str]:
    """ "Otherwise" is if it was neither of them."""
    first, second = (t.condition(f"it {m[n]}") for n in (1, 3))
    then = [listing(t.effects(m[n] + ".")) for n in (2, 4, 5)]
    if t.players != [False]:
        raise Refused(m[0])
    return [
        f"If(cond: {first}, then: {then[0]})",
        f"If(cond: {second}, then: {then[1]})",
        f"If(cond: Not(AnyOf([{first}, {second}])), then: {then[2]})",
    ]


# ---- What is so ----


@more("condition", rf"(~|it) has no ({COUNTERS}) counters on it")
def without_counters(t: Text, m: re.Match[str]) -> str:
    # In "activate only if", nothing else has been spoken of.
    alone = t.it is None and not t.targets and not t.begun
    ref = "This" if m[1] == "~" or alone else t.thing("it")
    return f'Compare(Counters("{m[2]}", {ref}), Eq, N(0))'


@more("condition", rf"each player has ({NUM}) or (less|more) life")
def life_of_all(t: Text, m: re.Match[str]) -> str:
    return f"Not(Exists([Player, Life({'Gt' if m[2] == 'less' else 'Lt'}, {number(m[1])})]))"


@more("condition", rf"you have ({NUM}) or more (\w+) cards in your hand")
def many_in_hand(t: Text, m: re.Match[str]) -> str:
    what = listing([*t.noun(m[2], card=True), "In(Hand)", "OwnedBy(You)"])
    return f"Compare(Count(All({what})), Ge, {number(m[1])})"


@more(
    "condition",
    rf"you control ({NUM}) or more creatures that each have toughness greater than their power",
)
def tougher_than_strong(t: Text, m: re.Match[str]) -> str:
    what = "[Type(Creature), ControlledBy(You), TougherThanStrong]"
    return f"Compare(Count(All({what})), Ge, {number(m[1])})"


@more(
    "condition",
    r"~ or another (artifact|creature|land|enchantment) entered the battlefield under your control "
    r"this turn",
)
def this_or_another_entered(t: Text, m: re.Match[str]) -> str:
    what = f"[OneOf([This, Type({m[1].title()})]), ControlledBy(You)]"
    return f"Happened(when: Moves(what: {what}, to: Battlefield))"


@more(
    "condition",
    rf"~ and at least ({NUM}) other creatures attacked this combat",
)
def attacked_together(t: Text, m: re.Match[str]) -> str:
    others = "Attacks(what: [Type(Creature), Other])"
    return (
        "AllOf([Happened(when: Attacks(what: [This]), during: Combat), "
        f"Compare(HowOften(when: {others}, during: Combat), Ge, {number(m[1])})])"
    )


def from_graveyard(t: Text, m: re.Match[str]) -> str:
    return "WasCastFrom(Graveyard)"


NONCOMBAT = "Damage(source: {s}, to: {t}{c})"


@more(
    "condition",
    rf"(\w+) sources you controlled dealt ({NUM}) or more noncombat damage this turn",
)
def noncombat_from(t: Text, m: re.Match[str]) -> str:
    by = f"[Color({COLORS[m[1]]}), ControlledBy(You)]" if m[1] in COLORS else ""
    if not by:
        raise Refused(m[0])
    every, combat = (
        f"HowMuch(when: Damage(source: {by}, to: []{c}))" for c in ("", ", combat_only: true")
    )
    return f"Compare({every}, Ge, Sum([{number(m[2])}, {combat}]))"


@more("condition", rf"it has dealt ({NUM}) or more damage to that player this turn")
def dealt_to_them(t: Text, m: re.Match[str]) -> str:
    who = t.player("that player")
    if t.it not in ("This", "Triggering") or not t.when.startswith("Damage(source: [This]"):
        raise Refused(m[0])
    dealt = f"HowMuch(when: Damage(source: [This], to: [Among({who})]))"
    return f"Compare({dealt}, Ge, {number(m[1])})"


@more("condition", r"no cards are in that graveyard")
def none_left(t: Text, m: re.Match[str]) -> str:
    if t.players != [False] or "In(Graveyard)" not in t.targets[0]:
        raise Refused(m[0])
    return "Not(Exists([In(Graveyard), OwnedBy(Owner(Target(0)))]))"


# ---- What happens ----


@more("event", r"one or more of your opponents are attacked")
def opponents_attacked(t: Text, m: re.Match[str]) -> str:
    t.together = True
    return "AttacksWith(who: Players, whom: [Opponent])"


@more("event", r"an opponent attacks one or more planeswalkers you control")
def your_walkers_attacked(t: Text, m: re.Match[str]) -> str:
    t.together = True
    return "AttacksWith(who: Opponents, whom: [Type(Planeswalker), ControlledBy(You)])"


@more("event", r"one or more (.+) cards are put into graveyards from anywhere")
def cards_go(t: Text, m: re.Match[str]) -> str:
    t.together = True
    what = listing([*t.noun(m[1], card=True), "Not(Token)", "Not(SpellCopy)"])
    return f"Moves(what: {what}, to: Graveyard)"


# ---- What things are ----


@more("filters", r"(.+?) that (?:isn't|aren't) an? ([A-Z]\w+)( .+)?")
def that_isnt(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1] + (m[3] or "")), f"Not({t.subtype(m[2])})"]


@more("filters", r"foretold cards? you own in exile")
def foretold(t: Text, m: re.Match[str]) -> list[str]:
    return ["Designated(Foretold)", "In(Exile)", "OwnedBy(You)"]


# ---- Numbers ----


@more("value", r"the total (power|toughness) of the exiled cards used to craft (?:it|~)")
def of_materials(t: Text, m: re.Match[str]) -> str:
    """[CR 702.167c]"""
    if "Craft with" not in str(t.cards.about) and not t.cards.about:
        raise Refused(m[0])
    return f"{m[1].title()}(CraftedWith)"


@more("value", r"the number of colors among the exiled cards used to craft (?:it|~)")
def colors_of_materials(t: Text, m: re.Match[str]) -> str:
    return "ColorsAmong(CraftedWith)"


@more("each", rf"card fewer than ({NUM}) in their hand")
def fewer_than(t: Text, m: re.Match[str]) -> str:
    return f"Sum([{number(m[1])}, Times(-1, HandSize({t.player('that player')}))])"


# ---- What is done ----


@rule(r"draw an additional card for each (.+)")
def draw_more_for_each(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Draw(who: You, count: {t.each(m[1])})"]


@rule(r"each opponent discards a card\. For each opponent who can't, (?:you )?draw a card")
def draw_for_empty_hands(t: Text, m: re.Match[str]) -> list[str]:
    empty = "Count(All([Opponent, HasCards(Hand, Eq, N(0))]))"
    return [
        f'Remember(slot: "empty", value: {empty})',
        "Discard(who: Opponents)",
        'Draw(who: You, count: Stored("empty"))',
    ]


@rule(r"destroy all other permanents except for ([^.]+)")
def destroy_all_but(t: Text, m: re.Match[str]) -> list[str]:
    kinds = re.split(r", and |, | and ", m[1])
    spared = [t.noun(k) for k in kinds]
    if any(len(k) != 1 for k in spared):
        raise Refused(m[0])
    return [f"Destroy(All([Other, Not(OneOf({listing(k[0] for k in spared)}))]))"]


@rule(r"incubate (\d+) (\w+) times")
def incubate_often(t: Text, m: re.Match[str]) -> list[str]:
    n = re.fullmatch(r"N\((\d+)\)", number(m[2]))
    if not n:
        raise Refused(m[0])
    return [f"Act(act: Incubate, count: N({m[1]}))"] * int(n[1])


@rule(r"exile all but the bottom card of target player's library")
def all_but_the_last(t: Text, m: re.Match[str]) -> list[str]:
    who = t.target("target player")
    n = f"Sum([CardsIn(Library, {who}), N(-1)])"
    return [f"Move(what: Top(of: {who}, count: {n}), to: Exile)"]


@rule(r"choose an? (creature|artifact|creature or planeswalker), then destroy all other (.+)")
def destroy_the_others(t: Text, m: re.Match[str]) -> list[str]:
    kinds = {
        "creature": ("creatures", ["Type(Creature)"]),
        "artifact": ("artifacts", ["Type(Artifact)"]),
        "creature or planeswalker": (
            "creatures and planeswalkers", ["OneOf([Type(Creature), Type(Planeswalker)])"],
        ),
    }  # fmt: skip
    plural, what = kinds[m[1]]
    if m[2] != plural:
        raise Refused(m[0])
    slot = t.new_slot()
    return [
        f'Choose(from: {listing(what)}, slot: "{slot}")',
        f"Destroy(All({listing([*what, f'Not(Among(Slot(~{slot}~)))'.replace('~', chr(34))])}))",
    ]


@rule(r"your opponents can't cast spells or activate planeswalkers' loyalty abilities this turn")
def silence(t: Text, m: re.Match[str]) -> list[str]:
    cast = "Cant(what: Use(Spells(cast_by: Opponents)))"
    use = "Cant(what: Use(Abilities(activated_by: Opponents, of: [Type(Planeswalker)], loyalty: true)))"
    return [f"Rules(rules: [{cast}, {use}])"]


@rule(r"they may pay (" + MANA + r")\. If they don't, (.+)")
def they_may_pay(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that player")
    if "X" in m[1]:
        raise Refused(m[0])
    return [
        f'MayPay(who: {who}, cost: [Mana("{m[1]}")], or_else: {listing(t.effects(m[2] + "."))})'
    ]


@rule(r"tap any number of untapped ([^.]+)\. When you do, ([^.]+)")
def tap_any_number(t: Text, m: re.Match[str]) -> list[str]:
    """Whoever taps none has done that, too: X is 0 (a ruling about Teferi Akosa of Zhalfir)."""
    what = listing([*t.filters(m[1]), "Untapped"])
    if "ControlledBy(You)" not in what or t.targets:
        raise Refused(m[0])
    does = re.sub(r", where X is the number of [\w ]+ tapped this way$", "", m[2])
    if does == m[2]:
        does = re.sub(r"\bthat (?:much|many)\b", "X", m[2])
    if not re.search(r"\bX\b", does) or re.search(r"\b(?:them|those|this way|that)\b", does):
        raise Refused(m[0])
    slot = t.new_slot()
    then = Text(t.cards, has_x=True).body(does + ".")
    return [
        f'Choose(from: {what}, min: N(0), max: N(99), slot: "{slot}")',
        f'Tap(Slot("{slot}"))',
        f'Reflexive(x: Count(Slot("{slot}")), body: {then})',
    ]


# ---- Cards with two faces ----


@rule(
    r"if this spell was cast from a graveyard, exile it, then put it onto the battlefield "
    rf"transformed under its owner's control(?: with an? ({COUNTERS}) counter on it)?"
)
def spell_turns_over(t: Text, m: re.Match[str]) -> list[str]:
    with_ = f', counters: [("{m[1]}", N(1))]' if m[1] else ""
    then = [
        EXILED,
        f"Move(what: {GONE}, to: Battlefield, under: Owner, transformed: true{with_})",
    ]
    return [f"If(cond: WasCastFrom(Graveyard), then: {listing(then)})"]


@rule(
    r"return (it|~|this card) to the battlefield transformed under your control "
    r"attached to (target .+)"
)
def return_attached(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or m[1] != "this card" and t.moving(m[1]) not in ("Now(This)", "Now(Triggering)"):
        raise Refused(m[0])
    if m[1] == "it" and "Moves(what: [This]" not in t.when:
        raise Refused(m[0])
    to = t.target(m[2])
    return [
        f"Move(what: Now(This), to: Battlefield, under: You, transformed: true, attached: {to})"
    ]


@rule(r"unattach ~")
def unattach(t: Text, m: re.Match[str]) -> list[str]:
    return ["Unattach(This)"]


@rule(r"unattach ~, then transform it")
def unattach_and_turn(t: Text, m: re.Match[str]) -> list[str]:
    return ["Unattach(This)", "Transform(This)"]


@rule(r"transform ~, then attach it to an? (.+)")
def turn_and_attach(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        "Transform(This)",
        f'Choose(from: {listing(t.filters(m[1]))}, slot: "{slot}")',
        f'Attach(to: Slot("{slot}"))',
    ]


@rule(
    rf"if there are ({NUM}) or more ({COUNTERS}) counters on it, you may remove "
    r"(?:those counters|all of them) and transform it"
)
def may_use_counters(t: Text, m: re.Match[str]) -> list[str]:
    if (
        t.targets
        or t.moved
        or f"{m[2]} counter on ~" not in t.cards.about
        or t.thing("it") != "This"
    ):
        raise Refused(m[0])
    enough = f'Compare(Counters("{m[2]}", This), Ge, {number(m[1])})'
    gone = f'RemoveCounters(kind: "{m[2]}", from: This)'
    return [f"If(cond: {enough}, then: [May(then: [{gone}, Transform(This)])])"]


@rule(rf"if ~ has ({NUM}) or more ({COUNTERS}) counters on it, remove them and transform ~")
def use_counters(t: Text, m: re.Match[str]) -> list[str]:
    enough = f'Compare(Counters("{m[2]}", This), Ge, {number(m[1])})'
    gone = f'RemoveCounters(kind: "{m[2]}", from: This)'
    return [f"If(cond: {enough}, then: [{gone}, Transform(This)])"]


# ---- Static abilities ----


@more(
    "static",
    r"If a (\w+) source you control would deal an amount of noncombat damage less than ~'s power to an "
    r"opponent, that source deals damage equal to ~'s power instead\.",
)
def at_least_its_power(p: Parser, m: re.Match[str]) -> list[str]:
    if m[1] not in COLORS:
        raise Refused(m[0])
    by = f"[Color({COLORS[m[1]]}), ControlledBy(You)]"
    return [
        f"Replace(would: Damage(by: {by}, to: [Opponent], combat: false), "
        "only_if: Compare(TriggeringAmount, Lt, Power(This)), does: [Amount(Power(This))])"
    ]


@more(
    "static",
    r"If a noncreature source you control would deal damage to a creature, battle, or opponent, it deals "
    r"that much damage plus (\d) instead\.",
)
def two_more(p: Parser, m: re.Match[str]) -> list[str]:
    to = "[OneOf([Type(Creature), Type(Battle), Opponent])]"
    return [
        f"Replace(would: Damage(by: [Not(Type(Creature)), ControlledBy(You)], to: {to}), "
        f"does: [Amount(Sum([TriggeringAmount, N({m[1]})]))])"
    ]


@more(
    "static",
    r"If a creature dealt damage this turn by a source you controlled would die, exile it instead\.",
)
def exile_the_hurt(p: Parser, m: re.Match[str]) -> list[str]:
    hurt = "Happened(when: Damage(source: [ControlledBy(You)]), to: Other)"
    return [
        f"Replace(would: Move(what: [Type(Creature), {hurt}], {GRAVEYARD}), does: [To(zone: Exile)])"
    ]


@more(
    "static",
    r"As long as ~ is on the battlefield, it's an? (land|artifact|creature|enchantment) in addition to its other types\.",
)
def also_of_type(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Static(does: [CardTypes(types: [{m[1].title()}], keep: true)])"]


@more("static", r"As (?:~|it) transforms into ~, (you get an emblem with .+|choose an opponent\.)")
def as_it_turns(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 701.27i]"""
    if m[1].startswith("choose"):
        does = ['Choose(from: [Opponent], slot: "player")', 'Link("player")']
    else:
        t = Text(p)
        does = t.effects(m[1])
    return [f"Replace(would: Transform(what: [This]), does: [First({listing(does)})])"]
