"""Destruction that something follows from, combat, and life in the words of single cards, with what
the engine can tell of what an instruction has really done."""

from __future__ import annotations

import re

from ..parse import (
    FINISH,
    Parser,
    Refused,
    Text,
    found_for_each,
    last_rule,
    line_rule,
    listing,
    more,
    rule,
)
from ..tucking import tuck
from .damage import aim
from .single_damage_and_destruction import only_target

GONE = 'Slot("destroyed")'
THEIRS = f"Controller({GONE})"


# ---- That much ----

SOME = r"you sacrificed one or more [a-z]+ this turn|one or more creatures died this turn"


def kind(t: Text, p: str) -> str:
    """What a card in a library has to be."""
    return listing(t.noun(re.sub(r"^an? | card$", "", p), card=True))


@rule(r"([^\"]*\bthat (?:much|many)\b[^\"]*)")
def as_many_as_removed(t: Text, m: re.Match[str]) -> list[str]:
    """As counters were removed to pay for the ability, or as were counted before. [CR 608.2h]"""
    if t.much is not None:
        raise Refused(m[0])
    if t.removed:
        t.much = "X"
        return t.clause(m[0])
    so = re.search(rf", if ({SOME}), {re.escape(m[0])}", t.cards.about)
    if not so or not t.when.startswith("Step("):
        raise Refused(m[0])
    # "If one or more creatures died this turn, you gain that much life."
    found = t.copy().condition(re.sub(r"\bone or more ([a-z]+)s\b", r"a \1", so[1]))
    if not found.startswith("Happened(when: "):
        raise Refused(m[0])
    t.much = "HowOften" + found.removeprefix("Happened")
    return t.clause(m[0])


# ---- What was destroyed ----


def destroyed(t: Text, text: str) -> list[str]:
    """This instruction, and a slot with what it really destroyed."""
    [does] = t.clause(text)
    if not does.startswith("Destroy("):
        raise Refused(text)
    return [does, 'ThisWay("destroyed")']


@rule(
    r"(destroy all [^.,\"]+)\. For each land destroyed this way, its controller may search their library for (an? [^.,\"]+? card) "
    r"and put it onto the battlefield( tapped)?\. Then each player who searched their library this way shuffles"
)
def new_land(t: Text, m: re.Match[str]) -> list[str]:
    first = destroyed(t, m[1])
    return [*first, *found_for_each(GONE, kind(t, m[2]), may=True, tapped=bool(m[3]))]


@rule(
    r"(destroy any number of target [^.,\"]+)\. Choose a planeswalker you control\. Put (one|two|three) loyalty counters on it "
    r"for each planeswalker destroyed this way"
)
def feeds_on_them(t: Text, m: re.Match[str]) -> list[str]:
    n = {"one": 1, "two": 2, "three": 3}[m[2]]
    return [
        *destroyed(t, m[1]),
        'Choose(from: [Type(Planeswalker), ControlledBy(You)], slot: "one")',
        f'PutCounters(kind: "loyalty", count: Times({n}, Count({GONE})), on: Slot("one"))',
    ]


# ---- Damage ----


@rule(r"~ deals damage equal to the excess to any target other than that permanent")
def spills_over(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Excess(") or t.targets:
        raise Refused(m[0])
    ref = aim(t, "any target")
    t.targets[-1] = "(what: [AnyTarget, Not(Among(Triggering))])"
    return [f"Damage(to: {ref}, amount: TriggeringAmount)"]


@rule(
    r"it deals that much damage to target planeswalker that player controls or battle that player protects"
)
def theirs_as_well(t: Text, m: re.Match[str]) -> list[str]:
    if not re.match(r"Damage\(source: \[This\], to: \[(?:Player|Opponent)\]", t.when) or t.targets:
        raise Refused(m[0])
    who = "TriggeringPlayer"
    t.targets.append(
        f"(what: [OneOf([AllOf([Type(Planeswalker), ControlledBy({who})]), AllOf([Type(Battle), ProtectedBy({who})])])])"
    )
    t.players.append(False)
    return ["Damage(to: Target(0), amount: TriggeringAmount)"]


@more(
    "event",
    r"an opponent is dealt damage by a (red) instant or sorcery spell you control or by a \1 planeswalker you control",
)
def by_red_ones(t: Text, m: re.Match[str]) -> str:
    kinds = "OneOf([AllOf([Spell, OneOf([Type(Instant), Type(Sorcery)])]), AllOf([In(Battlefield), Type(Planeswalker)])])"
    return f"Damage(source: [Color({m[1].title()}), ControlledBy(You), {kinds}], to: [Opponent])"


# ---- Life ----


@rule(
    r"for each 1 life you lost, exile a permanent you control or a card from your hand or graveyard"
)
def pays_with_anything(t: Text, m: re.Match[str]) -> list[str]:
    if t.when != "LosesLife(who: You)":
        raise Refused(m[0])
    there = [
        "AllOf([In(Battlefield), ControlledBy(You)])",
        "AllOf([In(Hand), OwnedBy(You)])",
        "AllOf([In(Graveyard), OwnedBy(You)])",
    ]
    n = "TriggeringAmount"
    return [
        f'Choose(from: [OneOf({listing(there)})], min: {n}, max: {n}, slot: "gone")',
        'Move(what: Slot("gone"), to: Exile)',
    ]


@rule(
    r"that player mills a card for each 1 damage dealt to them\. If the player mills ([^,\"]+) this way, you ([^.\"]+)"
)
def by_the_wound(t: Text, m: re.Match[str]) -> list[str]:
    one = re.fullmatch(r"at least one ([a-z]+ card)", m[1])
    if not one or not t.when.startswith("Damage(") or "to: [Player]" not in t.when:
        raise Refused(m[0])
    return t.effects(
        f"That player mills that many cards. If at least one {one[1]} was milled this way, you {m[2]}."
    )


@last_rule(
    r"(target opponent loses life equal to [^.\"]+)\. If no life is lost this way, ([^.\"]+)"
)
def if_none_is_lost(t: Text, m: re.Match[str]) -> list[str]:
    [lose] = t.clause(m[1])
    if not lose.startswith("LoseLife(") or "slot: " in lose:
        raise Refused(m[0])
    then = t.clause(m[2])
    return [
        f'{lose[:-1]}, slot: "lost")',
        f'If(cond: Compare(Stored("lost"), Eq, N(0)), then: {listing(then)})',
    ]


# ---- Spells and fights ----


@rule(
    r"put a \+1/\+1 counter on (target creature you control) if its power is (\d+) or greater\. Then that creature gets "
    r"\+(\d)/\+(\d) until end of turn and fights (target creature you don't control)"
)
def roused(t: Text, m: re.Match[str]) -> list[str]:
    mine, theirs = aim(t, m[1]), aim(t, m[5])
    put = f'PutCounters(kind: "+1/+1", on: {mine})'
    grows = f"Boost(power: N({m[3]}), toughness: N({m[4]}))"
    return [
        f"If(cond: Is({mine}, [Power(Ge, N({m[2]}))]), then: [{put}])",
        f"Lasting(what: {mine}, does: [{grows}])",
        f"Fight({mine}, {theirs})",
    ]


# ---- Combat ----


@rule(
    r"each creature you control attacking a player gets \+1/\+0 until end of turn for each creature that player controls"
)
def by_their_numbers(t: Text, m: re.Match[str]) -> list[str]:
    who = 'Slot("who")'
    those = f"All([Type(Creature), ControlledBy(You), AttackingWhom({who})])"
    n = f"Count(All([Type(Creature), ControlledBy({who})]))"
    return [
        f'ForEach(what: Players, slot: "who", do: [Lasting(what: {those}, does: [Boost(power: {n})])])'
    ]


@rule(r"destroy (target [^.,\"]+?) of that player's choice that one of your opponents controls")
def they_pick(t: Text, m: re.Match[str]) -> list[str]:
    if not re.match(r"Damage\(source: \[This\], to: \[Player\]", t.when) or t.targets:
        raise Refused(m[0])
    ref = aim(t, f"{m[1]} an opponent controls")
    t.targets[0] = t.targets[0][:-1] + ", by: TriggeringPlayer)"
    return [f"Destroy({ref})"]


@rule(r"they can't attack you or planeswalkers you control this turn")
def kept_away(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(who: Opponents"):
        raise Refused(m[0])
    whom = "Each([You, All([Type(Planeswalker), ControlledBy(You)])])"
    what = "[Type(Creature), ControlledBy(TriggeringPlayer)]"
    return [f"Rules(rules: [Cant(what: Attack(what: {what}, whom: Some({whom})))])"]


#: Stands before what is done before the fight, until all of the text is read.
BEFORE = "BeforeItFights"


@rule(
    r"the creature you control gets \+(\d)/\+(\d) until end of turn before it fights if ([^.\"]+)"
)
def stronger_first(t: Text, m: re.Match[str]) -> list[str]:
    """Said after the fight, but done before."""
    if t.players != [False, False] or "ControlledBy(You)" not in t.targets[0] or t.when:
        raise Refused(m[0])
    grows = f"Lasting(what: Target(0), does: [Boost(power: N({m[1]}), toughness: N({m[2]}))])"
    return [BEFORE, f"If(cond: {t.condition(m[3])}, then: [{grows}])"]


def before_it_fights(t: Text, found: list[str]) -> list[str]:
    if BEFORE not in found:
        return found
    if len(found) != 3 or found[0] != "Fight(Target(0), Target(1))":
        raise Refused("what comes before the fight")
    return [found[2], found[0]]


FINISH.append(before_it_fights)


# ---- More of the kind ----


@last_rule(r"at end of combat, destroy it and all creatures it blocked this turn")
def takes_them_along(t: Text, m: re.Match[str]) -> list[str]:
    if t.when != "Blocks(what: [This])":
        raise Refused(m[0])
    met = "Happened(when: BecomesBlocked(what: [], by: [This]))"
    those = f"Destroy(Each([This, All([Type(Creature), {met}])]))"
    end = "Step(step: EndCombat, whose: Players)"
    return [f"Delayed(ability: (when: {end}, body: (effects: [{those}])))"]


@rule(
    r"choose another attacking creature with lesser power\. That creature gains ([a-z ]+) until end of turn"
)
def the_lesser(t: Text, m: re.Match[str]) -> list[str]:
    ref = only_target(t, "Attacking")
    [gains] = t.clause(f"~ gains {m[1]} until end of turn")
    if not gains.startswith("Lasting(what: This, "):
        raise Refused(m[0])
    those = f"[Type(Creature), Attacking, Not(Among({ref})), Power(Lt, Power({ref}))]"
    return [
        f'Choose(from: {those}, slot: "lesser")',
        gains.replace("what: This", 'what: Slot("lesser")', 1),
    ]


@last_rule(
    r"(~ deals \d+ damage to you unless you [^.\"]+)\. If (?:~|it) deals damage to you this way, tap (?:~|it)"
)
def tapped_if_unpaid(t: Text, m: re.Match[str]) -> list[str]:
    does = t.clause(m[1])
    hit = re.findall(r"Damage\(to: You, amount: N\(\d+\)\)", str(does))
    if len(does) != 1 or len(hit) != 1:
        raise Refused(m[0])
    then = 'If(cond: Compare(Count(Slot("hurt")), Ge, N(1)), then: [Tap(This)])'
    return [does[0].replace(hit[0], f'{hit[0][:-1]}, dealt: Some("hurt")), {then}')]


@last_rule(
    r"(~ deals (\d+) damage divided as you choose among [^.\"]+)\. If at least seven (red) mana was spent to cast this spell, "
    r"instead ~ deals \2 damage to each of those permanents and/or players"
)
def all_of_it_to_each(t: Text, m: re.Match[str]) -> list[str]:
    [hit] = t.clause(m[1])
    if t.when or len(t.targets) != 1:
        raise Refused(m[0])
    cond = f"Compare(ManaSpent({m[3].title()}), Ge, N(7))"
    return [f"If(cond: {cond}, then: [Damage(to: Target(0), amount: N({m[2]}))], or_else: [{hit}])"]


@last_rule(
    r"(those creatures gain first strike until end of turn, then draw a card)\. Whenever either of those creatures deals "
    r"combat damage to a player this combat, put a \+1/\+1 counter on it"
)
def the_two_of_them(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("AttacksWith(who: You") or t.targets:
        raise Refused(m[0])
    does = t.effects(f"{m[1][:1].upper()}{m[1][1:]}.")
    hit = 'Damage(source: [Among(Slot("two"))], to: [Player], combat_only: true)'
    grows = 'PutCounters(kind: "+1/+1", on: Triggering)'
    return [
        'Note(what: Triggering, slot: "two")',
        *does,
        f"Delayed(until: Some(EndOfCombat), ability: (when: {hit}, body: (effects: [{grows}])))",
    ]


@last_rule(
    r"(look at the top [^\"]+ onto the battlefield tapped and attacking\. Put the rest [^.\"]+)\. "
    r"Return that creature to its owner's hand at end of combat"
)
def back_to_hand(t: Text, m: re.Match[str]) -> list[str]:
    does = t.effects(f"{m[1][:1].upper()}{m[1][1:]}.")
    end = "combat: Some(Attacking()))"
    there = [i for i, d in enumerate(does) if d.startswith("Move(") and d.endswith(end)]
    if len(there) != 1:
        raise Refused(m[0])
    [i] = there
    does[i] = f'{does[i][:-1]}, slot: "joined")'
    ends = "when: Step(step: EndCombat, whose: Players)"
    gone = 'Move(what: Slot("joined"), to: Hand)'
    return [*does, f"Delayed(ability: ({ends}, body: (effects: [{gone}])))"]


@line_rule(r"([^\":]+: [^\"]+)\. You can't activate this ability during combat\.")
def but_in_combat(p: Parser, m: re.Match[str]) -> list[str]:
    [does] = p.activated(f"{m[1]}.")
    if "only_if: " in does:
        raise Refused(m[0])
    return [does.replace("body: ", "only_if: Not(Combat(during: true)), body: ", 1)]


@last_rule(
    r"(~ deals \d+ damage to target creature, planeswalker, or battle)\. (Look at the top) X (cards of your library), where X is "
    r"the excess damage dealt this way\. You may exile one of those cards\. (Put the rest on the bottom of your library in a "
    r"random order)\. You may play the exiled card this turn"
)
def finds_in_the_rubble(t: Text, m: re.Match[str]) -> list[str]:
    [hit] = t.clause(m[1])
    if "excess: " in hit or t.when:
        raise Refused(m[0])
    some = 'Slot("top")'
    return [
        f'{hit[:-1]}, excess: Some("excess"))',
        'Note(what: Top(count: Stored("excess")), slot: "top")',
        f"Reveal(what: {some}, to: You)",
        f'Choose(from: [In(Library), Among({some})], min: N(0), slot: "one")',
        'Move(what: Slot("one"), to: Exile, slot: "exiled")',
        tuck(
            f'Those({some}, [Not(Among(Slot("one")))])',
            "on the bottom of your library in a random order",
        ),
        'Rules(rules: [MayPlay(what: Slot("exiled"))])',
    ]
