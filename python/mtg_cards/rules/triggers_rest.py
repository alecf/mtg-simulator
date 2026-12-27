"""The last of what is left for later: "until your next upkeep", "the next time you would lose the game
this turn", "for each creature that died this way", "sacrifice it. If you do, ..." at some time."""

from __future__ import annotations

import re

from ..parse import Refused, Text, count_at_once, listing, rule
from .library import first_rule
from .triggers_delayed import TIME, done, kept, time
from .triggers_waiting import waits

STEP = {"upkeep": "Upkeep", "end step": "End"}
UNTIL = r"until (?:the beginning of )?your next (upkeep|end step)"


def until_step(t: Text, text: str, step: str) -> list[str]:
    """What would last until your next turn lasts until that step instead. [CR 500.4]"""
    if "until your next turn" in text.lower().replace("until your next turn", "", 1):
        raise Refused(text)
    found = t.effects(text + ".")
    now = [e.replace("NextTurn(You)", f"NextStepOf({STEP[step]}, You)") for e in found]
    if now == found:
        raise Refused(f"what lasts: {text!r}")
    return now


@rule(rf"{UNTIL}, ([^.\"]+)")
def until_then(t: Text, m: re.Match[str]) -> list[str]:
    return until_step(t, f"until your next turn, {m[2]}", m[1])


@rule(rf"([^.,\"]+) {UNTIL}")
def so_until_then(t: Text, m: re.Match[str]) -> list[str]:
    return until_step(t, f"{m[1]} until your next turn", m[2])


@rule(
    r"the next time you would lose the game this turn, instead (draw .+? cards?) and your life total becomes (\d+)"
)
def not_lost(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 614.1a]"""
    does = [*t.effects(m[1] + "."), f"SetLife(who: You, to: N({m[2]}))"]
    done(t)
    return [
        f"Rules(rules: [Replace(would: LoseGame(who: You), next: Time, does: [Do({listing(does)})])])"
    ]


@first_rule(
    r"(destroy all [^.\"]+)\. For each creature that died this way, (that player creates [^.\"]+)"
)
def for_each_that_died(t: Text, m: re.Match[str]) -> list[str]:
    """Not for one that went somewhere else than to a graveyard. [CR 700.4]"""
    found = t.effects(f"{m[1]}. For each creature destroyed this way, {m[2]}.")
    gone = re.compile(
        r'Those\((Slot\("[^"]+"\)), \[Type\(Creature\), Not\(Among\(All\(\[Among\(\1\)\]\)\)\)\]\)'
    )
    each = re.compile(r'Not\(Exists\(\[In\(Battlefield\), Among\((Slot\("[^"]+"\))\)\]\)\)')
    if len(gone.findall(listing(found))) + len(each.findall(listing(found))) != 1:
        raise Refused(m[0])
    there = r"Those(Now(\1), [In(Graveyard)])"
    return [each.sub(f"Is({there}, [])", gone.sub(there, e)) for e in found]


@first_rule(r"whenever you attack this turn, ([^.\"]+ to) that creature")
def at_the_target(t: Text, m: re.Match[str]) -> list[str]:
    """That creature is the one chosen before: attacking isn't about a single one."""
    one = t.thing("that creature")
    u = Text(t.cards, slots=t.slots)
    when = u.event("you attack")
    u.when = when
    count_at_once(u, when)
    if u.provided or u.works_in or u.per_turn:
        raise Refused(m[0])
    slot = u.new_slot()
    body = u.body(f"{m[1]} any target.")
    aim = "targets: [(what: [AnyTarget])], "
    if aim not in body or body.count("Target(0)") != 1:
        raise Refused(f"what it does: {body}")
    body = body.replace(aim, "").replace("Target(0)", f'Slot("{slot}")')
    t.slots = u.slots
    done(t)
    how = "together: true, " if u.together else ""
    return [
        f'Note(what: {one}, slot: "{slot}")',
        f"Delayed(this_turn: true, ability: (when: {when}, {how}body: {body}))",
    ]


@first_rule(rf"at ({TIME}), sacrifice it\. If you do, you gain life equal to its (toughness|power)")
def sacrificed_for_life(t: Text, m: re.Match[str]) -> list[str]:
    """As it last existed on the battlefield. [CR 608.2h]"""
    notes, (when, one) = kept(t, time(t, m[1]), t.thing("it"))
    if not one.startswith("Slot("):
        raise Refused(m[0])
    done(t)
    does = (
        f"MayPay(must: true, cost: [Sacrifice(what: [Among({one})])], "
        f"then: [GainLife(who: You, amount: {m[2].title()}({one}))])"
    )
    return [*notes, waits(when, [does])]


@first_rule(
    r"choose an opponent\. At the beginning of that player's next end step, (.+?) if they didn't attack you that turn\. "
    r"Otherwise, ([^.\"]+)"
)
def spared_or_not(t: Text, m: re.Match[str]) -> list[str]:
    """Attacking a planeswalker of yours isn't attacking you. [CR 508.6]"""
    u = Text(t.cards, slots=t.slots)
    slot = u.new_slot()
    who = f'Slot("{slot}")'
    spared, attacked = (listing(u.effects(e + ".")) for e in (m[1], m[2]))
    if u.targets:
        raise Refused(m[0])
    t.slots = u.slots
    done(t)
    asked = f"Not(Happened(when: AttacksWith(who: {who}, whom: [Among(You)])))"
    return [
        f'Choose(from: [Opponent], slot: "{slot}")',
        waits(
            f"Step(step: End, whose: {who})",
            [f"If(cond: {asked}, then: {spared}, or_else: {attacked})"],
        ),
    ]
