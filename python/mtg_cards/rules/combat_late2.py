"""Damage, combat and life in the words of single cards that are left."""

from __future__ import annotations

import re

from ..parse import Refused, Text, last_rule, listing, more, rule
from .combat import aim
from .combat_singles import only_target

# ---- What was destroyed or discarded ----


@rule(
    r"(destroy X target artifacts)\. ~ deals damage to each player equal to the number of artifacts they controlled that "
    r"were put into a graveyard this way"
)
def for_what_they_had(t: Text, m: re.Match[str]) -> list[str]:
    """What was exiled instead isn't counted, and neither is a token's lack of a card: it was put there."""
    [does] = t.clause(m[1])
    if not does.startswith("Destroy(") or "slot: " in does:
        raise Refused(m[0])
    who = 'Slot("who")'
    died = "Happened(when: Moves(what: [], from: Battlefield, to: Graveyard))"
    theirs = f'Count(Those(Slot("destroyed"), [ControlledBy({who}), {died}]))'
    return [
        does,
        'ThisWay("destroyed")',
        f'ForEach(what: Players, slot: "who", do: [Damage(to: {who}, amount: {theirs})])',
    ]


@last_rule(
    r"(each opponent discards a card)\. Each player who discarded a card with the greatest mana value among cards discarded this "
    r"way loses life equal to that mana value"
)
def for_the_dearest(t: Text, m: re.Match[str]) -> list[str]:
    all_ = 'Slot("discarded")'
    most = f'Most(of: {all_}, each: ManaValue(Slot("it")))'
    dearest = f'Those({all_}, [OwnedBy(Slot("who")), ManaValue(Eq, Stored("most"))])'
    lose = 'LoseLife(who: Slot("who"), amount: Stored("most"))'
    return [
        'Discard(who: Opponents, slot: "discarded")',
        f'Remember(slot: "most", value: {most})',
        f'ForEach(what: Players, slot: "who", do: [If(cond: Compare(Count({dearest}), Ge, N(1)), then: [{lose}])])',
    ]


@last_rule(
    r"each player discards a card\. Each opponent who discarded a card that shares a card type with the card you discarded loses "
    r"(\d+) life"
)
def for_the_same_kind(t: Text, m: re.Match[str]) -> list[str]:
    all_ = 'Slot("discarded")'
    mine = f"Those({all_}, [OwnedBy(You)])"
    like = f'Those({all_}, [OwnedBy(Slot("who")), SharesCardType({mine})])'
    lose = f'LoseLife(who: Slot("who"), amount: N({m[1]}))'
    return [
        'Discard(who: Players, slot: "discarded")',
        f'ForEach(what: Opponents, slot: "who", do: [If(cond: Compare(Count({like}), Ge, N(1)), then: [{lose}])])',
    ]


# ---- Combat ----


@rule(r"you may end the combat phase")
def no_more_of_this(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 725.2]"""
    return ["May(then: [EndCombatPhase])"]


@last_rule(
    r"(each player may draw a card)\. Each opponent who does can't attack you or permanents you control during their next turn"
)
def politely(t: Text, m: re.Match[str]) -> list[str]:
    does = t.clause(m[1])
    if not re.match(r"Step\(step: End, whose: You\)", t.when) or does[-1:] != [
        'Draw(who: Slot("did"))'
    ]:
        raise Refused(m[0])
    # From now on: nobody can attack before that turn.
    who = 'Slot("who")'
    whom = "Each([You, All([In(Battlefield), ControlledBy(You)])])"
    stop = f"Cant(what: Attack(what: [Type(Creature), ControlledBy({who})], whom: Some({whom})))"
    one = f"Rules(until: EndOfNextTurn({who}), rules: [{stop}])"
    return [*does, f'ForEach(what: Those(Slot("did"), [Opponent]), slot: "who", do: [{one}])']


@rule(
    r"at end of combat, exile it and up to one creature that saddled it this turn, then return those cards to the battlefield "
    r"under their owner's control"
)
def with_its_rider(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 702.171c]"""
    if t.when != "Attacks(what: [This, Designated(Saddled)])":
        raise Refused(m[0])
    rode = "Happened(when: Does(act: Saddle, what: [], to: [This]))"
    does = [
        f'Choose(from: [Type(Creature), {rode}], min: N(0), slot: "rider")',
        'Move(what: Each([This, Slot("rider")]), to: Exile, slot: "both")',
        'Move(what: Slot("both"), to: Battlefield, under: Owner)',
    ]
    end = "Step(step: EndCombat, whose: Players)"
    return [f"Delayed(ability: (when: {end}, body: (effects: {listing(does)})))"]


@more("each", r"opponent you're attacking")
def who_is_attacked(t: Text, m: re.Match[str]) -> str:
    """By what is attacking still. [CR 508.1k]"""
    mine = "All([Type(Creature), Attacking, ControlledBy(You)])"
    return f"Count(All([Opponent, Among(WhomAttacked({mine}))]))"


@more("value", r"the number of players being attacked")
def all_attacked(t: Text, m: re.Match[str]) -> str:
    return "Count(All([Player, Among(WhomAttacked(All([Type(Creature), Attacking])))]))"


@rule(
    r"((?:up to one )?target creature an opponent controls) attacks( ~)? during its controller's next turn if able"
)
def on_its_next_turn(t: Text, m: re.Match[str]) -> list[str]:
    """Only once, if there are several combats."""
    ref = aim(t, m[1])
    whom = ", whom: Some(This)" if m[2] else ""
    must = f"Must(what: Attack(what: [Among({ref}), Not(Attacked)]{whom}))"
    return [f"Rules(until: EndOfNextTurn(Controller({ref})), rules: [{must}])"]


@rule(
    r"(target creature you control fights target creature) the opponent to your left controls\. Then that player may copy this "
    r"spell and may choose new targets for the copy"
)
def the_next_in_line(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 103.1]"""
    does = t.clause(f"{m[1]} an opponent controls")
    if "ControlledBy(Opponents)" not in t.targets[-1]:
        raise Refused(m[0])
    left = "LeftOf(You)"
    t.targets[-1] = t.targets[-1].replace("ControlledBy(Opponents)", f"ControlledBy({left})")
    return [*does, f"May(who: {left}, then: [Copy(who: {left}, what: This, new_targets: true)])"]


# ---- Whenever that much is dealt ----


@more("event", r"one or more creatures you control deal combat damage to one or more players")
def any_of_them(t: Text, m: re.Match[str]) -> str:
    """Once, however many of them and whoever is hit. [CR 603.2c]"""
    t.together = True
    never = "Casts(who: You, what: [Spell, Not(Spell)])"  # Any of several is one event for all.
    mine = "source: [Type(Creature), ControlledBy(You)]"
    return f"AnyOf([Damage({mine}, to: [Player], combat_only: true), {never}])"


@last_rule(r"draw a card, then discard a card\. If you have a full party, instead draw three cards")
def a_full_party(t: Text, m: re.Match[str]) -> list[str]:
    few = t.effects("Draw a card, then discard a card.")
    return [
        f"If(cond: {t.condition('you have a full party')}, then: {listing(t.clause('draw three cards'))}, or_else: {listing(few)})"
    ]


@last_rule(
    r"if that creature was dealt excess damage this turn, you get X (\{E\}), where X is that excess damage"
)
def with_what_is_left_over(t: Text, m: re.Match[str]) -> list[str]:
    """All of what was dealt to it this turn. [CR 120.10]"""
    if t.when != "Damage(source: [This], to: [Type(Creature)], combat_only: true)" or t.together:
        raise Refused(m[0])
    n = "HowMuch(when: Excess(what: [Among(TriggeringOther)]))"
    return [
        f'If(cond: Compare({n}, Ge, N(1)), then: [PutCounters(kind: "energy", count: {n}, on: You)])'
    ]


# ---- Abilities ----


@rule(
    r"(prevent the next \d+ damage that would be dealt to )target player, planeswalker, or ([A-Z]\w+) creature( this turn)"
)
def any_such_target(t: Text, m: re.Match[str]) -> list[str]:
    n = len(t.targets)
    does = t.clause(f"{m[1]}target player or planeswalker{m[3]}")
    kind = Text(t.cards).filters(f"{m[2]} creature")
    old = "OneOf([Player, Type(Planeswalker)])"
    if len(t.targets) != n + 1 or old not in t.targets[n]:
        raise Refused(m[0])
    t.targets[n] = t.targets[n].replace(
        old, f"OneOf([Player, Type(Planeswalker), AllOf({listing(kind)})])"
    )
    return does


@last_rule(
    r"spells you cast from exile this turn cost \{X\} less to cast, where X is (the number of players being attacked)\. Exile the "
    r"top X cards of your library\. (Until end of turn, you may cast spells from among those exiled cards)"
)
def the_more_the_merrier(t: Text, m: re.Match[str]) -> list[str]:
    """X is counted once, for both. [CR 608.2i]"""
    n = t.value(m[1])
    exiles, *play = t.effects(f"Exile the top two cards of your library. {m[2]}.")
    if exiles.count("count: N(2)") != 1:
        raise Refused(m[0])
    less = 'by: Less(mana: "{1}"), times: Stored("x")'
    return [
        f'Remember(slot: "x", value: {n})',
        f"Rules(rules: [CostChange(of: Spells(cast_by: You, from: [Exile]), {less})])",
        exiles.replace("count: N(2)", 'count: Stored("x")'),
        *play,
    ]


# ---- Whom one attacks ----


@more("event", r"you attack with ~ and/or your commander")
def with_either(t: Text, m: re.Match[str]) -> str:
    """Once, if both attack."""
    return "AttacksWith(who: You, what: [OneOf([Among(This), AllOf([Commander, OwnedBy(You)])])])"


@more("event", r"one or more (.+?) you control attack one or more players")
def at_some_players(t: Text, m: re.Match[str]) -> str:
    """Once, however many players are attacked. [CR 508.3d]"""
    like = [*t.filters(m[1]), "AttackingWhom(Players)"]
    t.notes["attacked players"] = "Those(WhomAttacked(Triggering), [Player])"
    return f"AttacksWith(who: You, what: {listing(like)})"


@rule(r"you and those players each draw a card, then discard a card at random")
def all_of_these_draw(t: Text, m: re.Match[str]) -> list[str]:
    if "attacked players" not in t.notes:
        raise Refused(m[0])
    who = f"Each([You, {t.notes['attacked players']}])"
    return [f"Draw(who: {who})", f"Discard(who: {who}, random: true)"]


@rule(
    r"choose a player with the most life or tied for most life\. Target creature can't be blocked by creatures that player "
    r"controls this turn"
)
def the_healthiest(t: Text, m: re.Match[str]) -> list[str]:
    most = 'Most(of: Players, each: Life(Slot("it")))'
    ref = aim(t, "target creature")
    theirs = 'ControlledBy(Slot("rich"))'
    return [
        f'Remember(slot: "most", value: {most})',
        'Choose(from: [Player, Life(Ge, Stored("most"))], slot: "rich")',
        f"Rules(rules: [Cant(what: Block(what: [Type(Creature), {theirs}], whom: [Among({ref})]))])",
    ]


@rule(r"each opponent attacking that player untaps all nonland permanents they control")
def the_others_as_well(t: Text, m: re.Match[str]) -> list[str]:
    if "whom: [Among(Host(This))]" not in t.when:
        raise Refused(m[0])
    attackers = "All([Type(Creature), AttackingWhom(Host(This))])"
    those = f"Those(Controller({attackers}), [Opponent])"
    one = 'Untap(All([Not(Type(Land)), In(Battlefield), ControlledBy(Slot("who"))]))'
    return [f'ForEach(what: {those}, slot: "who", do: [{one}])']


# ---- Who was hit ----


@more(
    "event",
    r"one or more ([^,\"]+?) (you|an opponent) controls? deal combat damage to one or more of your opponents",
)
def hits_some(t: Text, m: re.Match[str]) -> str:
    t.together = True
    by = "You" if m[2] == "you" else "Opponents"
    never = "Casts(who: You, what: [Spell, Not(Spell)])"  # Any of several is one event for all.
    mine = f"source: {listing([*t.filters(m[1]), f'ControlledBy({by})'])}"
    return f"AnyOf([Damage({mine}, to: [Opponent], combat_only: true), {never}])"


@rule(r"you and the controller of those creatures each draw a card")
def each_of_the_two(t: Text, m: re.Match[str]) -> list[str]:
    """Only the active player's creatures deal it to those who defend."""
    if not t.together or "ControlledBy(Opponents)], to: [Opponent], combat_only" not in t.when:
        raise Refused(m[0])
    return ["Draw(who: Each([You, Controller(Triggering)]))"]


@more("event", r"one or more of your opponents are dealt combat damage during your turn")
def in_your_turn(t: Text, m: re.Match[str]) -> str:
    t.together = True
    t.provided.append("TurnOf(You)")
    never = "Casts(who: You, what: [Spell, Not(Spell)])"
    return f"AnyOf([Damage(source: [], to: [Opponent], combat_only: true), {never}])"


@rule(
    r"you may draw cards equal to the number of opponents dealt damage this way\. If you do, discard that many cards"
)
def one_for_each_hit(t: Text, m: re.Match[str]) -> list[str]:
    """In one combat, each of them deals combat damage to only one player."""
    if not t.together or "to: [Opponent], combat_only: true" not in t.when:
        raise Refused(m[0])
    hit = "Damage(source: [Among(Triggering)], to: [Opponent], combat_only: true)"
    n = f"Count(All([Opponent, Happened(when: {hit}, during: Combat, to: Player)]))"
    return [
        f'Remember(slot: "n", value: {n})',
        'May(then: [Draw(who: You, count: Stored("n")), Discard(who: You, count: Stored("n"))])',
    ]


@rule(r"~'s owner shuffles (?:~|it|him|her|them) into their library( and draws (?:a|\w+) cards?)?")
def back_into_the_library(t: Text, m: re.Match[str]) -> list[str]:
    does = ["Move(what: This, to: Library)", "Shuffle(who: Owner(This))"]
    if not m[1]:
        return does
    # It's the owner who draws.
    drawn = t.clause(m[1].removeprefix(" and ").replace("draws", "draw", 1))
    if len(drawn) != 1 or drawn[0].count("who: You") != 1:
        raise Refused(m[0])
    return [*does, drawn[0].replace("who: You", "who: Owner(This)")]


# ---- What is counted ----


@more("filters", r"equipped attacking (creatures? you control)")
def armed_attackers(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(f"equipped {m[1]}"), "Attacking"]


@more("condition", r"~ has power (\d+) or greater")
def is_strong(t: Text, m: re.Match[str]) -> str:
    return f"Is(This, [Power(Ge, N({m[1]}))])"


@more(
    "condition",
    r"you control a (white|blue|black|red|green) permanent other than that creature or ~",
)
def another_such(t: Text, m: re.Match[str]) -> str:
    ref = only_target(t, "Type(Creature)")
    return f"Exists([Color({m[1].title()}), ControlledBy(You), Not(Among({ref})), Other])"


@more("event", r"an opponent is dealt combat damage by one or more creatures you control")
def an_opponent_is_hit(t: Text, m: re.Match[str]) -> str:
    """Once for each of them. [CR 603.2c]"""
    return t.event("one or more creatures you control deal combat damage to an opponent")


@rule(r"if that player lost less than (\d+) life this turn, they lose life equal to the difference")
def up_to_so_much(t: Text, m: re.Match[str]) -> list[str]:
    if not re.search(r"to: \[Opponent\]", t.when):
        raise Refused(m[0])
    who = "TriggeringPlayer"
    left = f"Sum([N({m[1]}), Times(-1, LifeLost({who}))])"
    return [
        f"If(cond: Compare(LifeLost({who}), Lt, N({m[1]})), then: [LoseLife(who: {who}, amount: {left})])"
    ]


@more(
    "event",
    r"you attack enchanted opponent or a planeswalker they control or when they attack you or a planeswalker you control",
)
def no_more_peace(t: Text, m: re.Match[str]) -> str:
    theirs = t.copy().event("enchanted opponent attacks you or a planeswalker you control")
    if not theirs.startswith("AttacksWith(who: Host(This), ") or theirs.count("You") != 2:
        raise Refused(m[0])
    yours = theirs.replace("You", "Host(This)").replace("who: Host(This)", "who: You", 1)
    return f"AnyOf([{yours}, {theirs}])"
