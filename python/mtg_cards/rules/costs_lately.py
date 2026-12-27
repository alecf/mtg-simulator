"""Costs that ask for something seldom seen, what is said of the next spell, copies of abilities, and
what is cast from a graveyard for something more. Most of these are whole lines."""

from __future__ import annotations

import re

from ..parse import (
    COUNTERS,
    Parser,
    Refused,
    Text,
    line_rule,
    listing,
    more,
    rule,
)
from .costs import HERE, Costs

COLORS = {"white": "White", "blue": "Blue", "black": "Black", "red": "Red", "green": "Green"}

# ---- Instead of the mana cost ----


@line_rule(
    r"You may exile a (white|blue|black|red|green) card with mana value X from your hand rather "
    r"than pay this spell's mana cost\."
)
def shoal(p: Parser, m: re.Match[str]) -> list[str]:
    if not p.card_x:
        raise Refused(m[0])
    what = f"[Color({COLORS[m[1]]}), In(Hand), OwnedBy(You), Other, ManaValue(Eq, X)]"
    return [f"AlternativeCost(cost: [Exile(what: {what})])"]


@more("cost", r"Have an opponent gain (\d+) life")
def opponent_gains(t: Text, m: re.Match[str]) -> Costs:
    return ['ChooseOpponent("opponent")', f'GainLife(who: Slot("opponent"), amount: N({m[1]}))'], (
        HERE
    )


@more("cost", r"An opponent gains (\d+) life")
def of_upkeep(t: Text, m: re.Match[str]) -> Costs:
    costs: Costs = opponent_gains(t, m)
    return costs


# ---- Beholding ----


@more("cost", r"Behold an? ([A-Z]\w+) and exile it")
def behold_and_exile(t: Text, m: re.Match[str]) -> Costs:
    """One you control, or one from your hand. [CR 701.4a, 701.4c]"""
    kind = listing(t.filters(m[1]))[1:-1]
    ways = [
        f'[Exile(what: [{kind}, {where}], slot: "exiled")]'
        for where in ("In(Battlefield), ControlledBy(You)", "In(Hand), OwnedBy(You), Other")
    ]
    return [f"OneOf([{', '.join(ways)}])"], HERE


@line_rule(
    r"When ~ leaves the battlefield, return the exiled card to its owner's hand\.",
)
def back_to_hand(p: Parser, m: re.Match[str]) -> list[str]:
    """What the cost exiled. [CR 607.2a]"""
    if "and exile it" not in p.about or "As an additional cost" not in p.about:
        raise Refused(m[0])
    return [
        "Triggered(when: Moves(what: [This], from: Battlefield), body: (effects: "
        '[Move(what: Now(PaidWith("exiled")), to: Hand)]))'
    ]


# ---- What X is paid with ----


@line_rule(r"(\{X\}[^:\n]*: .+\.) Spend only (white|blue|black|red|green) mana on X\.")
def ability_with_x(p: Parser, m: re.Match[str]) -> list[str]:
    return [*p.activated(m[1]), f"XOnly({COLORS[m[2]]})"]


# ---- From the graveyard, for something more ----


@line_rule(
    r"Once during each of your turns, you may cast an? ([a-z ]+?) spell from your graveyard by "
    r"([^.]+?) in addition to paying its other costs\."
)
def once_from_graveyard(p: Parser, m: re.Match[str]) -> list[str]:
    from .costs_change import spell_kind
    from .statics_spells import gerunds

    what = listing(spell_kind(Text(p), m[1]))
    plus = listing(gerunds(p, m[2]))
    return [f"MayPlayFrom(from: Graveyard, what: {what}, once: true, plus: {plus})"]


# ---- Copying abilities ----


@line_rule(
    r"Whenever an ability of (equipped|enchanted) creature is activated, if it isn't a mana ability, "
    r"(you may pay (\{\d+\})\. If you do, )?copy that ability\. You may choose new targets for the copy\."
)
def copies_of_host(p: Parser, m: re.Match[str]) -> list[str]:
    """Whoever activated it."""
    copy = "Copy(what: TriggeringOther, new_targets: true)"
    if m[3]:
        copy = f'MayPay(cost: [Mana("{m[3]}")], then: [{copy}])'
    return [f"Triggered(when: Activates(what: [Among(Host(This))]), body: (effects: [{copy}]))"]


# ---- What is activated or paid ----


@line_rule(rf"Whenever you pay life, put that many ({COUNTERS}) counters on ~\.")
def life_paid(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        "Triggered(when: LosesLife(who: You, paid: true), body: (effects: "
        f'[PutCounters(kind: "{m[1]}", count: TriggeringAmount, on: This)]))'
    ]


@more("event", r"you play a land from exile or cast a spell from exile")
def from_exile(t: Text, m: re.Match[str]) -> str:
    return "AnyOf([PlaysLand(who: You, from: [Exile]), Casts(who: You, what: [CastFrom(Exile)])])"


@line_rule(
    r"Your commander costs (\{\d+\}) less to cast for each time it's been cast from the command zone this game\."
)
def less_each_time(p: Parser, m: re.Match[str]) -> list[str]:
    """Each commander for itself."""
    return [
        "CostChange(of: Spells(cast_by: You, what: [Commander, OwnedBy(You)]), "
        f'by: Less(mana: "{m[1]}"), times: TimesLed(Triggering))'
    ]


@line_rule(
    r"During your turn, you may activate equip abilities any time you could cast an instant\."
)
def equip_as_instant(p: Parser, m: re.Match[str]) -> list[str]:
    return ["AsThoughFlash(of: Abilities(activated_by: You, word: Equip), only_if: TurnOf(You))"]


# ---- What something is without what changes it ----


@more("value", r"(its|~'s) base (power|toughness)")
def base_stat(t: Text, m: re.Match[str]) -> str:
    which = t.the("it") if m[1] == "its" else "This"
    return f"Base{m[2].title()}({which})"


@more("condition", r"its power was different from its base power")
def was_different(t: Text, m: re.Match[str]) -> str:
    it = t.the("it")
    return f"Not(Compare(Power({it}), Eq, BasePower({it})))"


@more("filters", r"(.+?) with abilities")
def with_abilities(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1], zone), "Not(NoAbilities)"]


# ---- Counting ----


@more(
    "each",
    r"card you own in exile and in your graveyard that's an instant card, a sorcery card, or a card that has an Adventure",
)
def spells_away(t: Text, m: re.Match[str]) -> str:
    kind = "OneOf([Type(Instant), Type(Sorcery), HasAdventure]), OwnedBy(You)"
    return f"Count(Each([All([In(Exile), {kind}]), All([In(Graveyard), {kind}])]))"


@more("filters", r"(.+?) with base power and toughness (\d+)/(\d+)")
def of_base(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1], zone), f"BasePower(Eq, N({m[2]}))", f"BaseToughness(Eq, N({m[3]}))"]


# ---- One of several kinds ----


@more(
    "cost",
    r"(?:(.+), )?Remove a counter from an artifact, creature, land, or planeswalker you control",
)
def counter_from_any(t: Text, m: re.Match[str]) -> Costs:
    first = t.cost(m[1]) if m[1] else ([], HERE)
    kinds = "OneOf([Type(Artifact), Type(Creature), Type(Land), Type(Planeswalker)])"
    return [*first[0], f"RemoveCounters(from: [{kinds}, ControlledBy(You)])"], first[1]


@more("cost", rf"(Remove X ({COUNTERS}) counters from ~) and exile it")
def removed_and_exiled(t: Text, m: re.Match[str]) -> Costs:
    return [*t.cost(m[1])[0], "Exile(what: [This])"], HERE


@rule(r"return each (.+?) card (with .+ from your graveyard to the battlefield)")
def return_each(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"return all {m[1]} cards {m[2]}")


# ---- What was shown or chosen as it was cast ----


@more("cost", r"Choose an? (.+?) you control or reveal an? (.+?) card from your hand")
@more("cost", r"Reveal an? (.+?) card from your hand or choose an? (.+?) you control")
def is_beholding(t: Text, m: re.Match[str]) -> Costs:
    """That is what beholding is, said in the long way. [CR 701.4a]"""
    if m[1] != m[2]:
        raise Refused(m[0])
    kind = t.filters(m[1])
    return [f'Behold(what: {listing(kind)}, slot: "beheld")'], HERE


@rule(
    r"~ deals damage equal to the power of the creature you chose or the card you revealed "
    r"to (target creature)"
)
def as_beheld(t: Text, m: re.Match[str]) -> list[str]:
    if "choose a creature you control or reveal a creature card" not in t.cards.about:
        raise Refused(m[0])
    return [f'Damage(to: {t.thing(m[1])}, amount: Power(PaidWith("beheld")))']


@rule(
    r"~ deals (\d+) damage to (target creature or planeswalker)\. If you revealed a Dragon card or "
    r"chose a Dragon as you cast this spell, ~ deals damage equal to the power of that card or "
    r"creature instead"
)
def or_as_beheld(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[2])
    strong = f'Damage(to: {what}, amount: Power(PaidWith("beheld")))'
    usual = f"Damage(to: {what}, amount: N({m[1]}))"
    return [f'If(cond: Paid("extra"), then: [{strong}], or_else: [{usual}])']


# ---- What a cost exiled ----


@line_rule(
    r"Whenever ~ attacks or dies, choose a card at random exiled with ~ and put that card into its "
    r"owner's hand\."
)
def one_at_random(p: Parser, m: re.Match[str]) -> list[str]:
    """Those that its cost exiled. [CR 607.2a]"""
    if "exiled this way" not in p.about:
        raise Refused(m[0])
    return [
        "Triggered(when: AnyOf([Attacks(what: [This]), Moves(what: [This], from: Battlefield, to: "
        'Graveyard)]), body: (effects: [Choose(from: [In(Exile), Among(Now(PaidWith("exiled")))], '
        'random: true, slot: "it"), Move(what: Slot("it"), to: Hand)]))'
    ]


# ---- As many as there are ----


@line_rule(
    r"Remove all \+1/\+1 counters from ~: For each five counters removed this way, take an extra "
    r"turn after this one\."
)
def turns_for_counters(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        'Activated(cost: [RemoveCounters(kinds: ["+1/+1"], count: Counters("+1/+1", This))], '
        'x: Counters("+1/+1", This), x_as_paid: true, '
        "body: (effects: [ExtraTurn(count: Share(of: X, parts: 5))]))"
    ]


@line_rule(
    r"At the beginning of your upkeep, sacrifice ~ unless you pay \{(\d+)\}\. "
    r"This cost is reduced by \{(\d+)\} for each (.+)\."
)
def reduced_upkeep(p: Parser, m: re.Match[str]) -> list[str]:
    each = Text(p).each(m[3])
    cost = f"Max([Sum([N({m[1]}), Times(-{m[2]}, {each})]), N(0)])"
    return [
        "Triggered(when: Step(step: Upkeep, whose: You), body: (effects: "
        f"[MayPay(cost: [Generic({cost})], or_else: [Sacrifice(who: You, what: [This])])]))"
    ]


BOBBLEHEADS = 'Count(All([Subtype("Bobblehead"), ControlledBy(You)]))'


@line_rule(
    r"(\{\d+\}), \{T\}: Up to X target creatures you control get \+1/\+0 and gain (\w+) until end of "
    r"turn, where X is the number of Bobbleheads you control as you activate this ability\."
    r"( Activate only as a sorcery\.)?"
)
def bobblehead(p: Parser, m: re.Match[str]) -> list[str]:
    has = listing([f"Keyword({m[2].title()})"])
    late = "sorcery_speed: true, " if m[3] else ""
    return [
        f'Activated(cost: [Mana("{m[1]}"), Tap], x: {BOBBLEHEADS}, {late}body: (targets: [(what: '
        "[Type(Creature), ControlledBy(You)], min: N(0), max: X)], effects: "
        f"[Lasting(what: Target(0), does: [Boost(power: N(1)), Gain({has})])]))"
    ]


@line_rule(
    r"(\{\d+\}), \{T\}: Up to X target creatures you control each gain haste until end of turn and "
    r"can't be blocked this turn except by creatures with haste, where X is the number of "
    r"Bobbleheads you control as you activate this ability\."
)
def agile(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        f'Activated(cost: [Mana("{m[1]}"), Tap], x: {BOBBLEHEADS}, body: (targets: [(what: '
        "[Type(Creature), ControlledBy(You)], min: N(0), max: X)], effects: "
        "[Lasting(what: Target(0), does: [Gain([Keyword(Haste)])]), "
        "Rules(rules: [Cant(what: Block(what: [Not(Has(Haste))], whom: [Among(Target(0))]))])]))"
    ]


@line_rule(
    r"(\{\d+\}), \{T\}: Roll X six-sided dice, where X is the number of Bobbleheads you control\. "
    r"Create a tapped Treasure token for each even result\. If you rolled 6 exactly seven times, "
    r"you win the game\."
)
def lucky(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        f'Activated(cost: [Mana("{m[1]}"), Tap], body: (effects: '
        f'[RollDice(sides: 6, count: {BOBBLEHEADS}, slot: "roll"), '
        'Create(count: Rolled("roll", Even), token: Named(Treasure), tapped: true), '
        'If(cond: Compare(Rolled("roll", Is(Eq, 6)), Eq, N(7)), then: [WinGame(You)])]))'
    ]


# ---- From everywhere ----


@rule(
    r"exile all artifacts, creatures, and lands from the battlefield, all cards from all "
    r"graveyards, and all cards from all hands"
)
def annihilation(t: Text, m: re.Match[str]) -> list[str]:
    there = "All([OneOf([Type(Artifact), Type(Creature), Type(Land)])])"
    return [f"Move(what: Each([{there}, All([In(Graveyard)]), All([In(Hand)])]), to: Exile)"]


@line_rule(
    r"\{T\}: Until end of turn, you may play cards exiled with ~\. Spells you cast this way cost "
    r"(\{\d+\}) less to cast\."
)
def play_those_for_less(p: Parser, m: re.Match[str]) -> list[str]:
    those = 'All([In(Exile), Among(Linked("exiled"))])'
    return [
        f'Activated(cost: [Tap], body: (effects: [Note(what: {those}, slot: "it"), '
        'Rules(rules: [MayPlay(what: Slot("it")), CostChange(of: Spells(cast_by: You, what: '
        f'[Among(Now(Slot("it")))]), by: Less(mana: "{m[1]}"))])]))'
    ]


@line_rule(r"\{T\}: Look at the top card of your library\. You may exile it face down\.")
def put_aside(p: Parser, m: re.Match[str]) -> list[str]:
    if "cards exiled with ~" not in p.about:
        raise Refused(m[0])
    return [
        "Activated(cost: [Tap], body: (effects: [Reveal(what: Top(), to: You), May(then: "
        '[Move(what: Top(), to: Exile, face_down: (), slot: "exiled"), Link("exiled")])]))'
    ]
