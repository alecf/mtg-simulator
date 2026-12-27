"""Abilities that an effect sets up for later: "exile it at the beginning of the next end step",
"when that creature dies this turn, draw a card", "when you next cast a creature spell this turn".

What the text was about before is remembered as it is set up. [CR 603.7c]"""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import MANA, NUM, Parser, Refused, Text, both, line_rule, listing, rule
from .library import first_rule

# ---- When ----

STEPS = {
    "upkeep": "Upkeep", "end step": "End", "draw step": "Draw", "cleanup step": "Cleanup",
    "end of combat step": "EndCombat",
}  # fmt: skip
STEP = "|".join(STEPS)
TIME = (
    rf"(?:the beginning of (?:(?:the|your|that player's|their|its controller's|its owner's) next (?:{STEP})|"
    r"the next turn's upkeep|your next (?:(?:first |precombat |postcombat )?main phase|turn))|end of combat)"
)


def time(t: Text, p: str) -> str:
    """The step or phase that it waits for."""
    if p == "end of combat":
        return "Step(step: EndCombat, whose: Players)"
    p = p.removeprefix("the beginning of ")
    if p == "the next turn's upkeep":
        return "Step(step: Upkeep, whose: Players)"
    if m := re.fullmatch(r"your next (first |precombat |postcombat )?main phase", p):
        if not m[1]:
            each = [f"Step(step: {s}, whose: You)" for s in ("PrecombatMain", "PostcombatMain")]
            return f"AnyOf({listing(each)})"
        step = "PostcombatMain" if m[1] == "postcombat " else "PrecombatMain"
        return f"Step(step: {step}, whose: You)"
    m = re.fullmatch(rf"(.+) next ({STEP})", p)
    if not m or m[2] == "cleanup step":
        raise Refused(p)
    whose = "Players" if m[1] == "the" else "You" if m[1] == "your" else ""
    if not whose:
        whose = t.player(
            "that player" if m[1] in ("their", "that player's") else m[1].removesuffix("'s")
        )
    return f"Step(step: {STEPS[m[2]]}, whose: {whose})"


# ---- What it is about ----

THINGS = re.compile(
    r"Now\((?:Triggering|This|Target\(\d+\))\)|Target\(\d+\)|\bTriggering(?:Player|Other)?\b|"
    r"\bDefender\b|Host\(This\)"
)
#: What is lost by then.
FLEETING = re.compile(
    r"TriggeringAmount|Stored\(|Noted\(|PaidWith\(|Divided|Chosen|ManaSpent|SpentOn|Receipt|"
    r"AttackingPlayer|TopOf\("
)


def kept(t: Text, *parts: str) -> tuple[list[str], list[str]]:
    """Remembers what these are about: first how, and then the parts with what is remembered."""
    if any(FLEETING.search(p) for p in parts):
        raise Refused("what isn't known any more by then")
    slots: dict[str, str] = {}
    for p in parts:
        for m in THINGS.finditer(p):
            if m[0] not in slots:
                slots[m[0]] = t.new_slot()
    notes = [f'Note(what: {what}, slot: "{slot}")' for what, slot in slots.items()]
    return notes, [THINGS.sub(lambda m: f'Slot("{slots[m[0]]}")', p) for p in parts]


def of_this(found: str) -> str:
    """Only a card can be put onto the battlefield, so that isn't this permanent but what it became."""
    return found.replace(
        "Move(what: This, to: Battlefield", "Move(what: Now(This), to: Battlefield"
    )


def done(t: Text) -> None:
    """What comes after isn't about what is only going to happen."""
    t.unclear = True


REFERS = r"\b(?:it|its|that|them|they|their|those|the (?:cop(?:y|ies)|tokens?)|this way)\b|^(?:Then|Otherwise|If you)\b"


def one_whole(effect: str) -> None:
    """Of several sentences, does the last still belong to it? Only if it refers to it."""
    for s in re.split(r"(?<=\.) ", effect)[1:]:
        if not re.search(REFERS, s, re.I):
            raise Refused(f"when to do this: {s!r}")


# ---- At some time ----


@first_rule(rf"((?:you|they|that player|its owner|its controller) may [^.]+?) at ({TIME})")
@rule(rf"([^.]+?),? at ({TIME})")
@rule(rf"(return [^.]+?) at ({TIME})(\. (?:It|They|Those [a-z]+|That [a-z]+) gains? [a-z, ]+)")
def do_it_then(t: Text, m: re.Match[str]) -> list[str]:
    """ "Return it to its owner's hand at the beginning of the next end step"."""
    # Only the last of several things would be done later.
    if (
        ", then " in m[1]
        or t.much
        or re.search(r"\b(?:if|when|whenever|until|unless)\b", m[1], re.I)
    ):
        raise Refused(m[0])
    when = time(t, m[2])
    found = t.effects(f"{m[1]}{m[3]}.") if (m.lastindex or 0) > 2 else t.clause(m[1])
    if len(found) != 1 and " and " in m[1]:
        raise Refused("which of these is for later")
    notes, (when, body) = kept(t, when, of_this(listing(found)))
    done(t)
    return [*notes, f"Delayed(ability: (when: {when}, body: (effects: {body})))"]


@rule(rf"if you do, (return [^.]+? at {TIME}\. (?:It|They) gains? [a-z, ]+)")
def if_done_then(t: Text, m: re.Match[str]) -> list[str]:
    cond = t.condition("you do")
    return [f"If(cond: {cond}, then: {listing(t.clause(m[1]))})"]


@rule(rf"at ({TIME}), (.+)")
def then_do_it(t: Text, m: re.Match[str]) -> list[str]:
    """ "At the beginning of your next upkeep, draw a card"."""
    if t.much:
        raise Refused(m[0])
    effect = m[2].rstrip(".")
    one_whole(effect)
    when, only_if = time(t, m[1]), ""
    u = deepcopy(t)
    u.begun = False
    if effect.startswith("if "):
        for c in re.finditer(", ", effect):
            v = deepcopy(u)
            try:
                only_if = v.condition(effect[3 : c.start()])
            except Refused:
                continue
            u, effect = v, effect[c.end() :]
            break
        else:
            raise Refused(m[0])
    found = of_this(listing(u.effects(effect + ".")))
    new = u.targets[len(t.targets) :]
    if new:
        # They are chosen then, not now.
        if t.targets:
            raise Refused("targets of two abilities")
        found, own = re.sub(r"\bTarget\((\d+)\)", r"Chosen now \1", found), found
        notes, (when, only_if, found) = kept(u, when, only_if, found.replace("Chosen now", "Aim"))
        found = re.sub(r"\bAim (\d+)", r"Target(\1)", found)
        if "Target(" not in own or "Target(" in str(notes):
            raise Refused(m[0])
    else:
        notes, (when, only_if, found) = kept(u, when, only_if, found)
    t.slots, t.used_x = u.slots, u.used_x
    done(t)
    only_if = f", only_if: {only_if}" if only_if else ""
    targets = f"targets: {listing(new)}, " if new else ""
    return [*notes, f"Delayed(ability: (when: {when}{only_if}, body: ({targets}effects: {found})))"]


@rule(rf"at the beginning of your next upkeep, pay ({MANA})\. If you don't, you lose the game")
def pact(t: Text, m: re.Match[str]) -> list[str]:
    pay = f'MayPay(cost: [Mana("{m[1]}")], or_else: [LoseGame(You)])'
    done(t)
    return [f"Delayed(ability: (when: Step(step: Upkeep, whose: You), body: (effects: [{pay}])))"]


# ---- When something happens this turn ----

IT = (
    r"(?:that (?:creature|permanent|land|artifact|token)|the (?:targeted )?(?:creature|token|artifact)|it|"
    r"(?:up to one )?target .+?)"
)
VERB = (
    r"(?:dies|deals|is dealt|is put|leaves|becomes|attacks|blocks|enters|is tapped|is turned|"
    r"is destroyed|is sacrificed)\b"
)


def later(t: Text, word: str, event: str, effect: str, how: str) -> list[str]:
    """An ability that triggers when that happens, and what has to be remembered for it."""
    one_whole(effect)
    notes: list[str] = []
    u = Text(t.cards, slots=t.slots, has_x=t.has_x)
    about = re.fullmatch(rf"({IT}) ({VERB}.*)", event)
    if about and (one := t.thing(about[1])) != "This":
        slot = t.new_slot()
        u.slots = t.slots
        notes = [f'Note(what: {one}, slot: "{slot}")']
        when = u.event(f"~ {about[2]}")
        if u.it not in ("This", None) or re.search(r"\bOther\b|Now\(|Host\(", when):
            raise Refused(event)
        ref = f'Slot("{slot}")'
        when = when.replace("[This]", f"[Among({ref})]")
        if re.search(r"\bThis\b", when) or ref not in when:
            raise Refused(event)
        if u.provided:
            u.provided = [re.sub(r"\bThis\b", ref, p) for p in u.provided]
        u.it = ref
    else:
        if re.search(r"\b(?:that|those|this way|it|the chosen)\b", event):
            raise Refused(event)
        if t.targets and re.search(r"\bthat (?:creature|permanent|player)\b", effect):
            raise Refused("which of them")
        when = u.event("~ " + about[2] if about else event)
    u.when = when
    if u.per_turn or u.works_in or re.search(r"State\(|Triggers\(", when):
        raise Refused(event)
    only_if = ""
    if effect.startswith("if "):
        for c in re.finditer(", ", effect):
            v = deepcopy(u)
            try:
                only_if = f"only_if: {v.condition(effect[3 : c.start()])}, "
            except Refused:
                continue
            u, effect = v, effect[c.end() :]
            break
        else:
            raise Refused(effect)
    body = u.body(effect.rstrip(".") + ".")
    extra = f"provided: {both(u.provided)}, " if u.provided else ""
    extra += "together: true, " if u.together else ""
    t.slots, t.used_x = u.slots, t.used_x or u.used_x
    done(t)
    return [*notes, f"Delayed({how}, ability: (when: {when}, {only_if}{extra}body: {body}))"]


@rule(
    r"(?:until end of turn, |this turn, )?when (?!you next|you do\b|this ability)([^.]+?) this turn, (.+)"
)
@rule(r"this turn, when ([^.]+?), (.+)")
def once_this_turn(t: Text, m: re.Match[str]) -> list[str]:
    return later(t, "When", m[1], m[2], "this_turn: true, next: true")


@rule(r"whenever ([^.]+?) this turn, (.+)")
@rule(r"(?:until end of turn|this turn), whenever ([^.]+?), (.+)")
def every_time_this_turn(t: Text, m: re.Match[str]) -> list[str]:
    return later(t, "Whenever", m[1], m[2], "this_turn: true")


@rule(r"when you next ([^.]+?) this turn, (.+)")
def next_time(t: Text, m: re.Match[str]) -> list[str]:
    return later(t, "When", f"you {m[1]}", m[2], "this_turn: true, next: true")


@rule(r"when you cast your next (.+?) this turn, (.+)")
def next_spell(t: Text, m: re.Match[str]) -> list[str]:
    how = "this_turn: true, next: true"
    a = "an" if m[1][0] in "aeio" else "a"
    return later(t, "When", f"you cast {a} {m[1]}", m[2], how)


TIMES = {"twice": "N(2)", "three times": "N(3)", "": "N(1)"}
NEW_TARGETS = (
    r"(?:(?:\. You| and(?: you)?) may choose new targets for (?:the cop(?:y|ies)|that copy))"
)


@rule(
    rf"(that player )?cop(?:y|ies) (?:it|that spell)(?: (twice|three times|{NUM} times))?({NEW_TARGETS})?"
)
def copy_it(t: Text, m: re.Match[str]) -> list[str]:
    """What was just cast."""
    if not t.when.startswith("Casts(") or t.targets or t.it not in ("Triggering", None):
        raise Refused(m[0])
    if t.unclear or t.gone:
        raise Refused(m[0])
    who = f"who: {t.player('that player')}, " if m[1] else ""
    n = TIMES.get(m[2] or "") or t.amount(m[2].removesuffix(" times"))
    c = "" if n == "N(1)" else f", count: {n}"
    return [f"Copy({who}what: Triggering{c}{', new_targets: true' if m[3] else ''})"]


# ---- Abilities that work in two places ----


def also(found: str, what: str) -> str:
    """The same triggered ability with something more that has to be so."""
    head = found.partition("body: ")[0]
    if not found.startswith("Triggered(") or re.search(r"\b(?:only_if|zone): ", head):
        raise Refused(found)
    return found.replace("Triggered(", f"Triggered({what}, ", 1)


@line_rule(
    r"(?:Eminence — )?((?:At|When|Whenever) .+?), if ~ is (?:in the command zone or )?on the battlefield"
    r"(?: or in the command zone)?, (.+)"
)
def eminence(p: Parser, m: re.Match[str]) -> list[str]:
    found = Text(p).trigger(f"{m[1]}, {m[2]}")
    if "command zone" not in m[0].partition(m[2])[0]:
        return [also(found, "only_if: Exists([This])")]
    return [
        also(found, "only_if: Exists([This])"),
        also(found, "only_if: Is(This, [In(Command)]), zone: Command"),
    ]


@line_rule(
    r"Whenever you cycle this card or cycle another card while ~ is on the battlefield, (.+)"
)
def cycled_or_there(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        Text(p).trigger(f"When you cycle this card, {m[1]}"),
        Text(p).trigger(f"Whenever you cycle another card, {m[1]}"),
    ]
