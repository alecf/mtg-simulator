"""What cards with several faces, Sagas, Classes, and battles say that few others do."""

from __future__ import annotations

import re
from copy import deepcopy
from itertools import combinations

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
    line_rule,
    listing,
    more,
    number,
    own_cost,
    paid,
    rule,
)

GRAVEYARD = "from: Battlefield, to: Graveyard"
WHILE_YOURS = "While(Exists([This, ControlledBy(You)]))"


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


@rule(r"return (an?) (.+?) card from your graveyard to your hand\. If you can't, (.+)")
def return_or_else(t: Text, m: re.Match[str]) -> list[str]:
    what = [*t.filters(f"{m[2]} card", "card"), "In(Graveyard)", "OwnedBy(You)"]
    slot = t.new_slot()
    then = [
        f'Choose(from: {listing(what)}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Hand)',
    ]
    other = t.effects(m[3] + ".")
    if t.targets:
        raise Refused(m[0])
    return [f"If(cond: Exists({listing(what)}), then: {listing(then)}, or_else: {listing(other)})"]


@rule(r"when (~ .+?) this turn, (.+)")
def when_this_turn(t: Text, m: re.Match[str]) -> list[str]:
    if t.it not in (None, "This"):
        raise Refused(m[0])
    found = Text(t.cards).trigger(f"When {m[1]}, {m[2].rstrip('.')}.")
    return [f"Delayed(this_turn: true, next: true, ability: {found.removeprefix('Triggered')})"]


# ---- What is so ----


@more("condition", rf"(~|it) has no ({COUNTERS}) counters on it")
def without_counters(t: Text, m: re.Match[str]) -> str:
    # In "activate only if", nothing else has been spoken of.
    alone = t.it is None and not t.targets and not t.begun
    ref = "This" if m[1] == "~" or alone else t.thing("it")
    return f'Compare(Counters("{m[2]}", {ref}), Eq, N(0))'


@more("condition", rf"(~|it) has ({NUM}) or fewer ({COUNTERS}) counters on it")
def few_counters(t: Text, m: re.Match[str]) -> str:
    ref = t.thing(m[1])
    if ref == "This" and t.it is None and not t.targets:
        t.it = "This"
    return f'Compare(Counters("{m[3]}", {ref}), Le, {number(m[2])})'


@more("condition", r"(that creature|it) has (power|toughness) (\d+) or (greater|less)")
def of_that_size(t: Text, m: re.Match[str]) -> str:
    how = "Ge" if m[4] == "greater" else "Le"
    return f"Compare({m[2].title()}({t.thing(m[1])}), {how}, N({m[3]}))"


@more("condition", rf"each player has ({NUM}) or (less|more) life")
def life_of_all(t: Text, m: re.Match[str]) -> str:
    return f"Not(Exists([Player, Life({'Gt' if m[2] == 'less' else 'Lt'}, {number(m[1])})]))"


@more("condition", rf"there are ({NUM}) or more cards in your graveyard")
def many_in_graveyard(t: Text, m: re.Match[str]) -> str:
    return f"Compare(CardsIn(Graveyard, You), Ge, {number(m[1])})"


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


@more("condition", r"a creature died under an opponent's control this turn")
def theirs_died(t: Text, m: re.Match[str]) -> str:
    what = "[Type(Creature), ControlledBy(Opponents)]"
    return f"Happened(when: Moves(what: {what}, {GRAVEYARD}))"


@more("condition", r"a permanent was put into a graveyard from the battlefield this turn")
def permanent_went(t: Text, m: re.Match[str]) -> str:
    return f"Happened(when: Moves(what: [], {GRAVEYARD}))"


@more(
    "condition",
    rf"({NUM}) or more (.+?) cards were put into graveyards from anywhere this turn",
)
def cards_went(t: Text, m: re.Match[str]) -> str:
    what = listing([*t.noun(m[2], card=True), "Not(Token)", "Not(SpellCopy)"])
    return f"Compare(HowOften(when: Moves(what: {what}, to: Graveyard)), Ge, {number(m[1])})"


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


@more("condition", r"this spell was cast from a graveyard")
def from_graveyard(t: Text, m: re.Match[str]) -> str:
    return "WasCastFrom(Graveyard)"


@more("condition", rf"~ is enchanted by ({NUM}) or more Auras")
def auras_on_this(t: Text, m: re.Match[str]) -> str:
    what = '[Subtype("Aura"), AttachedTo([This])]'
    return f"Compare(Count(All({what})), Ge, {number(m[1])})"


@more("condition", r"you control no (.+)")
def none_of_those(t: Text, m: re.Match[str]) -> str:
    return f"Not(Exists({listing([*Text(t.cards).filters(m[1]), 'ControlledBy(You)'])}))"


@more("condition", r"((?:\{[WUBRGC]\})+) was spent to cast (~|it|this spell)")
def mana_was_spent(t: Text, m: re.Match[str]) -> str:
    symbols = re.findall(r"[WUBRGC]", m[1])
    names = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green", "C": "Colorless"}
    if len(set(symbols)) != 1 or (
        m[2] == "it" and not t.when.startswith("Casts(who: You, what: [This")
    ):
        raise Refused(m[0])
    return f"Compare(ManaSpent({names[symbols[0]]}), Ge, N({len(symbols)}))"


NONCOMBAT = "Damage(source: {s}, to: {t}{c})"


@more("condition", r"an opponent was dealt noncombat damage this turn")
def noncombat_damage(t: Text, m: re.Match[str]) -> str:
    """All damage is more than the combat damage."""
    every, combat = (
        f"HowMuch(when: Damage(source: [], to: [Opponent]{c}))" for c in ("", ", combat_only: true")
    )
    return f"Compare({every}, Gt, {combat})"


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


@more("condition", r"it was an? ([a-z]+) card")
def was_a_card(t: Text, m: re.Match[str]) -> str:
    if t.players != [False] or "max" in t.targets[0] or "In(Graveyard)" not in t.targets[0]:
        raise Refused(m[0])
    return f"Is(Target(0), {listing(Text(t.cards).noun(m[1], card=True))})"


@more("condition", r"no cards are in that graveyard")
def none_left(t: Text, m: re.Match[str]) -> str:
    if t.players != [False] or "In(Graveyard)" not in t.targets[0]:
        raise Refused(m[0])
    return "Not(Exists([In(Graveyard), OwnedBy(Owner(Target(0)))]))"


# ---- What happens ----


@more("event", r"the beginning of each of your postcombat main phases")
def second_main(t: Text, m: re.Match[str]) -> str:
    return "Step(step: PostcombatMain, whose: You)"


@more("event", r"the end of combat on your turn")
def end_of_combat(t: Text, m: re.Match[str]) -> str:
    return "Step(step: EndCombat, whose: You)"


@more(
    "event",
    r"a (?:source )?(source) an opponent controls deals damage to you or a permanent you control",
)
def hurt_you_or_yours(t: Text, m: re.Match[str]) -> str:
    t.it = "Triggering"
    t.much = "TriggeringAmount"
    to = "OneOf([AllOf([Player, Among(You)]), AllOf([Not(Player), ControlledBy(You)])])"
    return f"Damage(source: [ControlledBy(Opponents)], to: [{to}])"


@more("event", r"one or more of your opponents are attacked")
def opponents_attacked(t: Text, m: re.Match[str]) -> str:
    t.together = True
    return "AttacksWith(who: Players, whom: [Opponent])"


@more("event", r"an opponent attacks one or more planeswalkers you control")
def your_walkers_attacked(t: Text, m: re.Match[str]) -> str:
    t.together = True
    return "AttacksWith(who: Opponents, whom: [Type(Planeswalker), ControlledBy(You)])"


@more("event", r"an opponent casts a spell during their turn")
def cast_in_their_turn(t: Text, m: re.Match[str]) -> str:
    t.it, t.that_player = "Triggering", "TriggeringPlayer"
    t.provided.append("TurnOf(TriggeringPlayer)")
    return "Casts(who: Opponents)"


@more("event", r"one or more (.+) cards are put into graveyards from anywhere")
def cards_go(t: Text, m: re.Match[str]) -> str:
    t.together = True
    what = listing([*t.noun(m[1], card=True), "Not(Token)", "Not(SpellCopy)"])
    return f"Moves(what: {what}, to: Graveyard)"


@more("event", r"you create an? (\w+) token")
def token_made(t: Text, m: re.Match[str]) -> str:
    """Tokens enter the battlefield in no other way."""
    t.it = "Triggering"
    return f"Moves(what: {listing([*t.filters(m[1] + ' token'), 'ControlledBy(You)'])}, to: Battlefield)"


@line_rule(r"When (~ enters) and (whenever [^,]+), (.+)")
def two_events(p: Parser, m: re.Match[str]) -> list[str]:
    each = [f"When {m[1]}, {m[3]}", f"{m[2][:1].upper()}{m[2][1:]}, {m[3]}"]
    if re.search(r"\b(?:it|that|those|them|once|time)\b", m[3]):
        raise Refused(m[0])
    if not re.search(r"\bone or more\b|\beach turn\b", m[2]):
        raise Refused(m[0])  # It is one ability with two events.
    return [a for line in each for a in p.inner(line)]


# ---- What things are ----


SAID_OF = {
    "transformed": "Transformed", "suspected": "Designated(Suspected)",
    "saddled": "Designated(Saddled)", "monstrous": "Designated(Monstrous)",
    "renowned": "Designated(Renowned)",
}  # fmt: skip


@more("filters", rf"(other )?({'|'.join(SAID_OF)}) (.+)")
def that_are(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters((m[1] or "") + m[3]), SAID_OF[m[2]]]


@more("filters", r"(.+?) that (?:isn't|aren't) an? ([A-Z]\w+)( .+)?")
def that_isnt(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1] + (m[3] or "")), f"Not({t.subtype(m[2])})"]


@more("filters", r"(.+?) that entered the battlefield under your control this turn")
def yours_entered(t: Text, m: re.Match[str]) -> list[str]:
    """Whoever controls it now."""
    when = "Moves(what: [ControlledBy(You)], to: Battlefield)"
    return [*t.filters(m[1]), f"Happened(when: {when}, to: It)"]


@more("filters", r"(.+) with an? (odd|even) mana value")
def odd_or_even(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "EvenManaValue" if m[2] == "even" else "Not(EvenManaValue)"]


@more("filters", r"foretold cards? you own in exile")
def foretold(t: Text, m: re.Match[str]) -> list[str]:
    return ["Designated(Foretold)", "In(Exile)", "OwnedBy(You)"]


def exactly_two() -> list[str]:
    """Of several colors, and not of any three."""
    three = (
        f"AllOf({listing(f'Color({c})' for c in cs)})" for cs in combinations(COLORS.values(), 3)
    )
    return ["Multicolored", f"Not(OneOf({listing(three)}))"]


@more("filters", r"(.+) that(?:'s| is| are|'re) exactly two colors")
def two_colors(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), *exactly_two()]


@more("filters", r"(.+) that isn't exactly two colors")
def not_two_colors(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), f"Not(AllOf({listing(exactly_two())}))"]


@more("thing", r"all (.+) target (player|opponent) controls")
def all_of_target(t: Text, m: re.Match[str]) -> str:
    what = t.filters(m[1])
    who = t.target(f"target {m[2]}")
    return f"All({listing([*what, f'ControlledBy({who})'])})"


@more(
    "target",
    r"target (?:spell or nonland permanent|nonland permanent or spell) an opponent controls",
)
def spell_or_permanent(t: Text, m: re.Match[str]) -> str:
    theirs = "ControlledBy(Opponents)"
    either = [
        f"AllOf([In(Stack), Spell, {theirs}])",
        f"AllOf([In(Battlefield), Not(Type(Land)), {theirs}])",
    ]
    t.targets.append(f"(what: [OneOf({listing(either)})])")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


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


@more("value", r"the amount of mana spent to cast that spell")
def spent_on_that(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Casts("):
        raise Refused(m[0])
    return "SpentOn(Triggering)"


@more("each", r"(.+?) and each (.+)")
def each_and_each(t: Text, m: re.Match[str]) -> str:
    return f"Sum([{t.each(m[1])}, {t.each(m[2])}])"


@more("each", rf"opponent who has ({NUM}) or (fewer|more) cards in hand")
def opponents_with_cards(t: Text, m: re.Match[str]) -> str:
    how = "Le" if m[2] == "fewer" else "Ge"
    return f"Count(All([Opponent, HasCards(Hand, {how}, {number(m[1])})]))"


@more("each", rf"card fewer than ({NUM}) in their hand")
def fewer_than(t: Text, m: re.Match[str]) -> str:
    return f"Sum([{number(m[1])}, Times(-1, HandSize({t.player('that player')}))])"


# ---- What is done ----


@rule(rf"put a number of ({COUNTERS}) counters on (.+?) equal to (.+)")
def as_many_counters(t: Text, m: re.Match[str]) -> list[str]:
    before = deepcopy(t)
    on = t.thing(m[2])
    try:
        n = before.value(m[3])
    except Refused:
        n = t.value(m[3])
    return [f'PutCounters(kind: "{m[1]}", count: {n}, on: {on})']


@rule(r"double the number of each kind of counter on (.+)")
def double_counters(t: Text, m: re.Match[str]) -> list[str]:
    return [f"DoubleCounters(on: {t.thing(m[1])})"]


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


@rule(r"each opponent (loses|gains) life equal to the life they (lost|gained) this turn")
def life_again(t: Text, m: re.Match[str]) -> list[str]:
    does = "LoseLife" if m[1] == "loses" else "GainLife"
    who = 'Slot("they")'
    n = f"LifeLost({who})" if m[2] == "lost" else ""
    if not n:
        raise Refused(m[0])
    return [f'ForEach(what: Opponents, slot: "they", do: [{does}(who: {who}, amount: {n})])']


@rule(r"for each opponent, (?:you )?(create an? [^.]+)")
def one_for_each_opponent(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(m[1])
    if (
        len(found) != 1
        or not found[0].startswith("Create(token:")
        or re.search(r"\bthat (?:player|opponent)\b", m[1])
    ):
        raise Refused(m[0])
    return [found[0].replace("Create(", "Create(count: Count(Opponents), ", 1)]


@rule(r"you have no maximum hand size for as long as you control ~")
def any_hand_size(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Rules(rules: [HandSize(who: You, to: Unlimited)], until: {WHILE_YOURS})"]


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


@rule(r"(?:~|it) deals (\d+) damage to each opponent and each planeswalker they control")
def each_opponent_and_theirs(t: Text, m: re.Match[str]) -> list[str]:
    if m[0].startswith("it") and t.thing("it") != "This":
        raise Refused(m[0])
    to = "Each([Opponents, All([Type(Planeswalker), ControlledBy(Opponents)])])"
    return [f"Damage(to: {to}, amount: N({m[1]}))"]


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


@rule(r"attach target Aura attached to a creature to another creature")
def move_aura(t: Text, m: re.Match[str]) -> list[str]:
    t.targets.append('(what: [Subtype("Aura"), AttachedTo([Type(Creature)])])')
    t.players.append(False)
    aura = f"Target({len(t.targets) - 1})"
    slot = t.new_slot()
    to = f"[Type(Creature), Not(Among(Host({aura}))), HostFor({aura})]"
    return [
        f'Choose(from: {to}, slot: "{slot}")',
        f'Attach(what: {aura}, to: Slot("{slot}"))',
    ]


@rule(
    r"(you may )?attach target Aura or Equipment attached to a creature you control to target "
    r"creature you control"
)
def move_attached(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    yours = "[Type(Creature), ControlledBy(You)]"
    t.targets += [
        f'(what: [OneOf([Subtype("Aura"), Subtype("Equipment")]), AttachedTo({yours})])',
        f"(what: {yours})",
    ]
    t.players += [False, False]
    found = "Attach(what: Target(0), to: Target(1))"
    return [f"May(then: [{found}])" if m[1] else found]


@rule(r"they may pay (" + MANA + r")\. If they don't, (.+)")
def they_may_pay(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that player")
    if "X" in m[1]:
        raise Refused(m[0])
    return [
        f'MayPay(who: {who}, cost: [Mana("{m[1]}")], or_else: {listing(t.effects(m[2] + "."))})'
    ]


@rule(
    r"you may copy (?:that spell|(it))"
    r"(\. You may choose new targets for the copy| and may choose new targets for the copy)?"
)
def may_copy(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(") or t.targets or m[1] and t.it not in (None, "Triggering"):
        raise Refused(m[0])
    return [f"May(then: [Copy(what: Triggering{', new_targets: true' if m[2] else ''})])"]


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


@rule(r"you may pay \{X\}\. When you do, ([^.]+)")
def pay_x(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 107.3f, 603.12]"""
    if t.targets or not re.search(r"\bX\b", m[1]):
        raise Refused(m[0])
    inner = Text(
        t.cards,
        has_x=True,
        it=t.it,
        that_player=t.that_player,
        that_other=t.that_other,
        moved=t.moved,
    )
    body = inner.body(m[1] + ".")
    return [f'MayPay(cost: [Mana("{{X}}")], choose_x: true, then: [Reflexive(x: X, body: {body})])']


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


@rule(
    r"return it to the battlefield under your control, then return this card to the battlefield "
    r"transformed under your control"
)
def return_both(t: Text, m: re.Match[str]) -> list[str]:
    what = t.moving("it")
    if not what.startswith("Now("):
        raise Refused(m[0])
    return [
        f"Move(what: {what}, to: Battlefield, under: You)",
        "Move(what: Now(This), to: Battlefield, under: You, transformed: true)",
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


@more("static", r"((?:During your turn|As long as [^,]+), )?~ and (other .+?) (have|get|are) (.+)")
def this_and_others(p: Parser, m: re.Match[str]) -> list[str]:
    """What is true of this and of others is said of each."""
    one = {"have": "has", "get": "gets", "are": "is"}[m[3]]
    before = m[1] or ""
    others = (m[2] if before else m[2][:1].upper() + m[2][1:]) + f" {m[3]} {m[4]}"
    this = f"~ {one} {re.sub(r'^have ', 'has ', m[4])}"
    return [*p.static(before + this), *p.static(before + others)]


@more(
    "static",
    r"If one or more (creature )?tokens would be created under your control, (twice|three times) that "
    r"many of those tokens are created instead\.",
)
def many_tokens(p: Parser, m: re.Match[str]) -> list[str]:
    kind = ", types: [Creature]" if m[1] else ""
    n = 2 if m[2] == "twice" else 3
    return [
        f"Replace(would: CreateTokens(who: You{kind}), does: [Amount(Times({n}, TriggeringAmount))])"
    ]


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
    r"If a card or token would be put into your graveyard from anywhere, exile it instead\.",
)
def nothing_in_your_graveyard(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Replace(would: Move(what: [OwnedBy(You)], to: Graveyard), does: [To(zone: Exile)])"]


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
    r"If a nontoken creature an opponent controls would die, exile it instead\. When you do, (.+)",
)
def exile_and_then(p: Parser, m: re.Match[str]) -> list[str]:
    body = Text(p).body(m[1])
    what = "[Type(Creature), Not(Token), ControlledBy(Opponents)]"
    return [
        f"Replace(would: Move(what: {what}, {GRAVEYARD}), "
        f"does: [To(zone: Exile), Also([Reflexive(body: {body})])])"
    ]


@more(
    "static",
    r"As long as ~ is on the battlefield, it's an? (land|artifact|creature|enchantment) in addition to its other types\.",
)
def also_of_type(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Static(does: [CardTypes(types: [{m[1].title()}], keep: true)])"]


@more(
    "static",
    r"For each (.+), you may have that creature assign its combat damage as though it weren't blocked\.",
)
def each_as_unblocked(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"AssignsAsUnblocked({listing(Text(p).filters(m[1]))})"]


@more("static", r"Cards in graveyards can't be the targets of spells or abilities\.")
def graveyards_untouchable(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Cant(what: BeTargeted(what: [In(Graveyard)]))"]


@more("static", r"(?:~|This token|This creature) can't block or be blocked by (.+)\.")
def neither_by(p: Parser, m: re.Match[str]) -> list[str]:
    what = listing(Text(p).filters(m[1]))
    return [
        f"Cant(what: Block(what: [This], whom: {what}))",
        f"Cant(what: Block(what: {what}, whom: [This]))",
    ]


@more("static", r"As (?:~|it) transforms into ~, (you get an emblem with .+|choose an opponent\.)")
def as_it_turns(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 701.27i]"""
    if m[1].startswith("choose"):
        does = ['Choose(from: [Opponent], slot: "player")', 'Link("player")']
    else:
        t = Text(p)
        does = t.effects(m[1])
    return [f"Replace(would: Transform(what: [This]), does: [First({listing(does)})])"]


#: These change what may be done, rather than what something is.
MAY = ("MayPlayFrom(", "AsThoughFlash(", "MoreLands(", "HandSize(", "CostChange(")


@more("static", r"(As long as [^,]+), (you .+)")
def may_as_long_as(p: Parser, m: re.Match[str]) -> list[str]:
    cond = Text(p).condition(m[1][len("As long as ") :])
    found = p.static(m[2][:1].upper() + m[2][1:])
    if len(found) != 1 or not found[0].startswith(MAY):
        raise Refused(m[0])
    return [f"Static(what: [This], only_if: {cond}, does: [Gain({listing(found)})])"]
