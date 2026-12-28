"""What is done to permanents: tapped, untapped, attached, phased out, exchanged, taken, sacrificed,
and what is done to them later."""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import (
    DURATIONS,
    LASTS,
    NUM,
    PLAYER,
    Refused,
    Text,
    listing,
    more,
    rule,
)
from .effects_counters import on_what

# ---- Tapping and untapping ----


@rule(rf"(untap|tap) (up to {NUM}|{NUM}|any number of) (?!target)([^.]+?)(?: on the battlefield)?")
def tap_some(t: Text, m: re.Match[str]) -> list[str]:
    """ "Untap up to three lands": whichever you choose, now."""
    if re.search(r"\btarget\b", m[3]):
        raise Refused(m[0])
    if m[2] in ("a", "an", "one") or not m[2].startswith(("up to", "any")):
        raise Refused(m[0])  # As many as are asked for, if there are that many?
    what = t.filters(m[3])
    most = (
        f"Count(All({listing(what)}))"
        if m[2].startswith("any")
        else t.amount(m[2].removeprefix("up to "))
    )
    slot = t.new_slot()
    verb = m[1].title()
    t.unclear = True
    return [
        f'Choose(from: {listing(what)}, min: N(0), max: {most}, slot: "{slot}")',
        f'{verb}(Slot("{slot}"))',
    ]


@rule(r"(you may )?tap or untap ([^.]+)")
def either_way(t: Text, m: re.Match[str]) -> list[str]:
    first, what = on_what(t, m[2])
    if first:
        raise Refused(m[0])
    found = [
        'ChooseWord(from: Named(["tap", "untap"]), slot: "way")',
        f'If(cond: Chose("way", "tap"), then: [Tap({what})], or_else: [Untap({what})])',
    ]
    return [f"May(then: {listing(found)})"] if m[1] else found


# ---- More phases ----


@rule(rf"({PLAYER}) gets? an additional (upkeep|end) step after this step")
def more_steps(t: Text, m: re.Match[str]) -> list[str]:
    # [CR 500.9, 500.10a]
    who = t.player(m[1])
    return [f"Extra(what: [Step({m[2].title()})], after: ThisStep, who: {who})"]


# ---- Phasing ----


@rule(
    r"(.+?) phases? out( until ~ leaves the battlefield)?(\. Tap that creature as it phases in this way)?"
)
def phases_out(t: Text, m: re.Match[str]) -> list[str]:
    first, what = on_what(t, "~" if m[1] == "~" else m[1])
    if m[2]:
        return [*first, f"PhaseOutUntilLeaves(what: {what}{', tapped: true' if m[3] else ''})"]
    if m[3]:
        raise Refused(m[0])
    return [*first, f"Phase(out: {what})"]


# ---- Attaching ----


@rule(r"attach (up to .+?|.+?) to (.+)")
def attach_to(t: Text, m: re.Match[str]) -> list[str]:
    if "attached" in m[0]:
        raise Refused(m[0])
    # "When ~ enters, attach up to one target Equipment you control to it": the target isn't "it".
    # Nor is it the Equipment in "attach an Equipment you control to it".
    chosen = re.match(r"an? ", m[1]) or "target" in m[1] and not t.targets
    known = t.thing(m[2]) if m[2] == "it" and chosen else None
    first, what = on_what(t, m[1])
    if known:
        return [*first, f"Attach(what: {what}, to: {known})"]
    where = re.sub(r"\banother target\b", "target", m[2])
    if where != m[2]:
        raise Refused(m[0])
    more_, to = on_what(t, where)
    if to.startswith("All(") or what == to:
        raise Refused(m[0])
    w = "" if what == "This" else f"what: {what}, "
    return [*first, *more_, f"Attach({w}to: {to})"]


@rule(r"unattach (.+)")
def unattach(t: Text, m: re.Match[str]) -> list[str]:
    first, what = on_what(t, m[1])
    return [*first, f"Unattach({what})"]


# ---- Control ----


@rule(r"exchange control of (two target .+|up to two target .+)")
def exchange_two(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r" that share| controlled by ", m[1]) or m[1].startswith("up"):
        raise Refused(m[0])
    return [f"ExchangeControl(what: {t.thing(m[1])})"]


@rule(r"exchange control of (.+?) and (.+)")
def exchange(t: Text, m: re.Match[str]) -> list[str]:
    first, a = on_what(t, m[1])
    more_, b = on_what(t, m[2])
    if a.startswith("All(") or b.startswith("All(") or a == b:
        raise Refused(m[0])
    return [*first, *more_, f"ExchangeControl(what: Each([{a}, {b}]))"]


@rule(
    rf"(an opponent|that player|they|target player|target opponent|you)?(?: gains?|gains?) control of (.+?)(?: ({LASTS}))?"
)
@rule(rf"({LASTS}), (?:you )?gain control of (.+)()")
def takes(t: Text, m: re.Match[str]) -> list[str]:
    last = m[3]
    who, first = "You", []
    if m[1] in DURATIONS:
        last = m[1]
    elif m[1] == "an opponent":
        slot = "opponent"
        first, who = [f'Choose(from: [Opponent], slot: "{slot}")'], f'Slot("{slot}")'
    elif m[1]:
        who = t.player(m[1])
    if re.search(r" (?:for as long|until|each) ", m[2]):
        raise Refused(m[2])
    choice, what = on_what(t, m[2])
    until = DURATIONS[last] if last else "Forever"
    end = "" if until == "EndOfTurn" else f", until: {until}"
    return [*first, *choice, f"Lasting(what: {what}, does: [Control({who})]{end})"]


@rule(r"each player gains control of all ([a-z ]+) they own")
def back_home(t: Text, m: re.Match[str]) -> list[str]:
    """All at the same time: what they are can depend on who controls them. [CR 608.2f]"""
    return [
        f'Note(what: All({listing(t.filters(m[1]))}), slot: "all of them")',
        'ForEach(what: Players, slot: "owner", do: [Lasting(what: Those(Slot("all of them"), '
        '[OwnedBy(Slot("owner"))]), does: [Control(Slot("owner"))], until: Forever)])',
    ]


# ---- Sacrifices ----


@rule(r"(.+?) sacrifices? all (.+?) (?:they control|you control)")
@rule(r"()sacrifice all (.+?) you control")
def sacrifice_all(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    return [f"Sacrifice(who: {who}, what: {listing(t.filters(m[2]))}, count: N(1000))"]


@rule(rf"sacrifice (?:any number of|up to ({NUM})) ((?:other )?[^.]+)")
def sacrifice_some(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:each|with total)\b", m[2]):
        raise Refused(m[0])
    what = listing([*t.filters(m[2]), "ControlledBy(You)"])
    most = t.amount(m[1]) if m[1] else f"Count(All({what}))"
    slot = t.new_slot()
    return [
        f'Choose(from: {what}, min: N(0), max: {most}, slot: "{slot}")',
        f'Sacrifice(who: You, what: [Among(Slot("{slot}"))], count: N(1000))',
    ]


# ---- What was done this way ----

DONE = r"destroyed|sacrificed|tapped|untapped|exiled"
DOES = {
    "Destroy": "destroyed", "DestroyForGood": "destroyed", "Tap": "tapped", "Untap": "untapped",
    "Move": "exiled", "Sacrifice": "sacrificed",
}  # fmt: skip


@rule(
    rf"(.+?)(?:\. |, then )(?!\w+(?: \w+)? can't be regenerated)((?:Then )?[^\"]*\b(?:{DONE}) this way\b.*|[^.\"]*\bthat (?:much|many)\b.*)"
)
def and_as_many(t: Text, m: re.Match[str]) -> list[str]:
    """ "Destroy all enchantments. You gain 2 life for each enchantment destroyed this way"."""
    theirs = r"each (?:player|other player|opponent) sacrifices\b"
    if not re.match(rf"(?:for each [^,]+, )?(?:(?:destroy|sacrifice|tap|untap|exile|you may)\b|{theirs})", m[1]):  # fmt: skip
        raise Refused(m[0])
    if t.much and re.search(r"\bthat (?:much|many)\b", m[2]):
        raise Refused("as much as the event was, or as was done")
    first = t.clause(m[1])
    # If they don't want to, nothing is noted.
    may = re.fullmatch(r"May\(then: \[(Destroy(?:ForGood)?\([^,]+\))\]\)", first[-1])
    e = re.fullmatch(r"(Destroy|DestroyForGood|Tap|Untap)\((.+)\)", may[1] if may else first[-1])
    s = re.fullmatch(
        r"Sacrifice\(who: (?:You|Players|Opponents|All\(\[Player, Not\(Among\(You\)\)\]\)), .+\)",
        first[-1],
    )
    x = re.fullmatch(r"Move\(what: (All\(.+\)|Target\(\d+\)), to: Exile\)", first[-1])
    if e:
        what = e[2]
        noted = f'Note(what: {what}, slot: "done")'
        if e[1].startswith("Destroy"):
            # Those that are still there weren't destroyed.
            count, gone = 'Count(Slot("done"))', True
        else:
            # Only those that weren't yet: a tapped one can't be tapped.
            state = "Untapped" if e[1] == "Tap" else "Tapped"
            noted = f'Note(what: Those({what}, [{state}]), slot: "done")'
            count, gone = 'Count(Slot("done"))', False
        done = [noted, f"{e[1]}({what})"]
        first = [*first[:-1], *([f"May(then: {listing(done)})"] if may else done)]
        word = DOES[e[1]]
    elif x and "In(" not in x[1]:
        if x[1].startswith("Target(") and "In(" in t.targets[int(x[1][7:-1])]:
            raise Refused(m[0])
        what = x[1]
        first = [*first[:-1], f'Note(what: {what}, slot: "done")', first[-1]]
        count, gone, word = 'Count(Slot("done"))', True, "exiled"
    elif s and "slot:" not in first[-1]:
        first = [*first[:-1], first[-1][:-1] + ', slot: "done")']
        what = 'Slot("done")'
        count, gone, word = 'Count(Slot("done"))', False, "sacrificed"
    else:
        raise Refused(m[0])
    if gone:
        count = f"Count({gone_of([])})"
    state_ = deepcopy(t)
    state_.done = (word, gone, what)
    state_.much = count
    state_.subject = None  # It is you who did it, whosever they were.
    rest = state_.effects(re.sub(r"^Then ", "", m[2].rstrip(".")) + ".")
    if 'Slot("done")' not in str(rest):
        raise Refused(m[0])
    t.__dict__.update(state_.__dict__)
    t.done = t.much = None
    return [*first, *rest]


@more("value", rf"the number of (.+?) (?:you )?({DONE}) this way")
@more("each", rf"(.+?) (?:you )?({DONE}) this way")
def so_many_done(t: Text, m: re.Match[str]) -> str:
    if not t.done or t.done[0] != m[2]:
        raise Refused(m[0])
    # Whose they were is known from when they were last there.
    whose = re.fullmatch(r"(.+?) (you|they|your opponents) controlled(?: that (?:was|were))?", m[1])
    noun = whose[1] if whose else m[1]
    kind = [] if noun in ("permanent", "permanents") else Text(t.cards).filters(noun)
    if any("Controlled" in f or "Other" in f or f.startswith("In(") for f in kind):
        raise Refused(m[0])
    if whose:
        who = t.player("they") if whose[2] == "they" else t.player(whose[2])
        kind.append(f"ControlledBy({who})")
    if t.done[1]:
        return f"Count({gone_of(kind)})"
    return f'Count(Those(Slot("done"), {listing(kind)}))' if kind else 'Count(Slot("done"))'


def gone_of(kind: list[str]) -> str:
    """Those of them that aren't there any more. After "destroy", `ThisWay` would find what is tapped
    as it regenerates, too. [CR 701.19a]"""
    still = 'Not(Among(All([Among(Slot("done"))])))'
    return f'Those(Slot("done"), {listing([*kind, still])})'


# ---- Later ----

LATER = {
    "the next end step": "Step(step: End, whose: Players)",
    "your next end step": "Step(step: End, whose: You)",
    "the next turn's upkeep": "Step(step: Upkeep, whose: Players)",
    "your next upkeep": "Step(step: Upkeep, whose: You)",
}


@rule(rf"([^\"]+?) at the beginning of ({'|'.join(LATER)})")
def done_later(t: Text, m: re.Match[str]) -> list[str]:
    if n := re.fullmatch(r"[Ii]f ([^,]+), (.+)", m[1]):
        # Whether it is so is asked now. What can be known only then says so before the time.
        cond = t.condition(n[1])
        return [f"If(cond: {cond}, then: {listing(later(t, n[2], LATER[m[2]], new=True))})"]
    if n := re.fullmatch(r"([^,]+), and (you [^,]+)", m[1]):
        # "You gain 2 life, and you return this card ... at that time": only the second is for later.
        return [*t.clause(n[1]), *later(t, n[2], LATER[m[2]], new=True)]
    return later(t, m[1], LATER[m[2]], new=True)


@rule(rf"at the beginning of ({'|'.join(LATER)}), ([^.\"]+)")
def then_done(t: Text, m: re.Match[str]) -> list[str]:
    return later(t, m[2], LATER[m[1]])


def later(t: Text, text: str, when: str, new: bool = False) -> list[str]:
    """An ability that triggers once, about what is known now. [CR 603.7c]"""
    if ". " in text or re.search(r"\b(?:X|that much|that many|this turn|next)\b", text):
        raise Refused(text)
    state = deepcopy(t)
    # Nothing that is said later is about what has been said now, and nobody else begins it.
    found = state.effects(text + ".")
    if len(state.targets) > len(t.targets) and not new:
        raise Refused("targets that are chosen later")
    t.targets, t.players = state.targets, state.players
    notes: list[str] = []
    said = listing(found)
    if "Triggering" in said and re.search(r"TriggeringAmount", said):
        raise Refused(text)
    said = said.replace('Slot("made")', "\x00")
    for ref in sorted(
        set(
            re.findall(
                r"Now\((?:This|Triggering|Target\(\d+\))\)|Host\(This\)|TriggeringPlayer|TriggeringOther|Triggering|Target\(\d+\)",
                said,
            )
        ),
        key=len,
        reverse=True,
    ):
        slot = f"later{'' if not notes else ' ' + str(len(notes) + 1)}"
        said = said.replace(ref, f'Slot("{slot}")')
        notes.append(f'Note(what: {ref}, slot: "{slot}")')
    said = said.replace("\x00", 'Slot("made")')
    t.used_x = state.used_x
    t.slots = state.slots
    return [*notes, f"Delayed(ability: (when: {when}, body: (effects: {said})))"]


# ---- Staying tapped ----


@rule(
    r"(.+?) (doesn't|don't) untap during (its controller's|their controller'?s'?|that player's|your)"
    r" next untap steps?"
)
def stays_so(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 502.3]"""
    first, what = on_what(t, m[1])
    yours = re.fullmatch(r"Target\((\d+)\)", what)
    if m[3] == "your" and not (
        what == "This" or yours and "ControlledBy(You)" in t.targets[int(yours[1])]
    ):
        raise Refused(m[0])

    def stay(ref: str, who: str) -> str:
        return f"Rules(rules: [Cant(what: UntapInStep([Among({ref})]))], until: AfterUntap({who}))"

    if m[3] == "that player's":
        return [*first, stay(what, t.player("that player"))]
    if m[2] == "doesn't" and not re.match(r"each ", m[1]):
        return [*first, stay(what, f"Controller({what})")]
    # Each stays tapped through the step of its own controller.
    one = stay('Slot("one")', 'Controller(Slot("one"))')
    return [*first, f'ForEach(what: {what}, slot: "one", do: [{one}])']
