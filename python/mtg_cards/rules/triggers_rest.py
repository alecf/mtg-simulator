"""The last of what is left for later: "until your next upkeep", "the next time you would lose the game
this turn", "for each creature that died this way", "sacrifice it. If you do, ..." at some time."""

from __future__ import annotations

import re

from ..parse import Refused, Text, listing, rule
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
