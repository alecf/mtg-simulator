"""Actions done several times over, what a target was before it left, cards manifested from elsewhere,
and what is chosen for each player."""

from __future__ import annotations

import re

from ..parse import AFTER, NUM, Refused, Text, listing, more, number, rule
from .choices_chance import reflexive

# ---- Several times ----

DEEDS = r"proliferate|investigate|populate|manifest dread"


def repeated(t: Text, does: list[str], times: str) -> list[str]:
    """One time after the other, so that each can be what something triggers from."""
    slot = t.new_slot()
    left = f'Stored("{slot}")'
    again = f"Compare({left}, Ge, N(1))"
    less = f'Remember(slot: "{slot}", value: Sum([{left}, N(-1)]))'
    return [
        f'Remember(slot: "{slot}", value: {times})',
        f"If(cond: {again}, then: [Process(does: {listing([*does, less])}, again: {again})])",
    ]


@rule(rf"({DEEDS}) (X|that many) times")
def so_many_times(t: Text, m: re.Match[str]) -> list[str]:
    return repeated(t, t.clause(m[1]), t.amount(m[2]))


@rule(rf"({DEEDS}) (?:once )?for each (.+)")
def for_each_of(t: Text, m: re.Match[str]) -> list[str]:
    return repeated(t, t.clause(m[1]), t.each(m[2]))


@rule(r"for each ([^.,]+? vote), ([^.]+)")
def votes_for_it(t: Text, m: re.Match[str]) -> list[str]:
    """What can't be done with a number is done once for each."""
    before = len(t.targets)
    found = t.clause(m[2])
    if len(t.targets) != before or re.search(r"Triggering|Target\(|Search\(", str(found)):
        # Whatever is found each time would be moved only once.
        raise Refused(m[0])
    t.unclear = True
    return repeated(t, found, t.each(m[1]))


@rule(r"(proliferate|populate|investigate), then \1 again")
def and_again(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(m[1]) * 2


@rule(
    r"(it|~|that creature|target creature(?: you control)?) explores(?:, then|\. Then) it explores again"
)
def explores_twice(t: Text, m: re.Match[str]) -> list[str]:
    """It does so even if it has left. [CR 701.44c]"""
    return t.clause(f"{m[1]} explores") * 2


@rule(r"(it|~) explores X times")
def explores_often(t: Text, m: re.Match[str]) -> list[str]:
    return repeated(t, t.clause(f"{m[1]} explores"), t.amount("X"))


# ---- What a target was before it left ----

LEAVES = re.compile(r"^(?:Destroy|DestroyForGood|Counter|Move)\((?:what: )?Target\((\d+)\)")


def has_left(t: Text, clause: str, found: list[str]) -> None:
    if len(found) == 1 and (m := LEAVES.match(found[0])):
        t.notes["left"] = "" if "left" in t.notes else f"Target({m[1]})"
    elif t.notes.get("left") and re.search(r"\banother (?!target)", clause):
        # Another than that one, which may still be there.
        found[:] = [
            re.sub(r"\bOther\b", f"Not(Among({t.notes['left']}))", f) if "Casts(" not in f else f
            for f in found
        ]  # Another spell is other than this one.


AFTER.append(has_left)

THAT_ONE = r"it|that (?:spell|creature|permanent|artifact|enchantment|land|planeswalker)"


def the_one_that_left(t: Text, said: str) -> str:
    """The only target, which has just been destroyed, countered, or moved."""
    if t.notes.get("left") != "Target(0)" or len(t.targets) != 1:
        raise Refused(f"which one was {said!r}")
    if re.search(r"max: |each: |min: N\(0\)", t.targets[0]):
        raise Refused(f"there may be no {said!r}")
    if ("In(Stack)" in t.targets[0]) != (
        said in ("that spell", "it") and "In(Stack)" in t.targets[0]
    ):
        raise Refused(f"which one was {said!r}")
    if said == "that spell" and "In(Stack)" not in t.targets[0]:
        raise Refused(f"which one was {said!r}")
    return "Target(0)"


@more("condition", rf"({THAT_ONE}) (was|wasn't|had) ([^.]+)")
def it_was(t: Text, m: re.Match[str]) -> str:
    """As it last was there. [CR 608.2h]"""
    it = the_one_that_left(t, m[1])
    if m[2] == "had":
        n = re.fullmatch(r"(mana value|power|toughness) (\d+) or (less|greater)", m[3])
        if not n:
            raise Refused(m[0])
        return f"Is({it}, [{n[1].title().replace(' ', '')}({'Le' if n[3] == 'less' else 'Ge'}, N({n[2]}))])"
    # What was done to it isn't something that it was.
    if re.search(
        r"\b(?:this way|this turn|cast|dealt|put|kicked|tapped|attacking|blocking)\b", m[3]
    ):
        raise Refused(m[0])
    found = f"Is({it}, {listing(t.is_like(m[3], m[1]))})"
    return f"Not({found})" if m[2] == "wasn't" else found


@more(
    "condition",
    r"(?:its|(that [a-z]+)'s) (mana value|power|toughness) was (\d+) or (less|greater)",
)
def its_number_was(t: Text, m: re.Match[str]) -> str:
    it = the_one_that_left(t, m[1] or "it")
    return f"Is({it}, [{m[2].title().replace(' ', '')}({'Le' if m[4] == 'less' else 'Ge'}, N({m[3]}))])"


# ---- Manifesting and cloaking what is somewhere else ----


@rule(r"(manifest|cloak) (a|two) cards? from your hand")
def from_the_hand(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.40a, 701.58a]"""
    slot, n = t.new_slot(), 1 if m[2] == "a" else 2
    many = "" if n == 1 else f", min: N({n}), max: N({n})"
    t.it, t.made = f'Slot("{slot}")', "one" if n == 1 else "many"
    return [
        f'Choose(from: [In(Hand), OwnedBy(You)]{many}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Battlefield, face_down: ({m[1]}: true), slot: "{slot}")',
    ]


@rule(
    r"(?:you )?(manifest|cloak) the top card of (that player's|target opponent's|defending player's) library"
)
def of_their_library(t: Text, m: re.Match[str]) -> list[str]:
    """Under your control: you manifest it."""
    who, slot = t.player(m[2].removesuffix("'s")), t.new_slot()
    t.it, t.made = f'Slot("{slot}")', "one"
    return [f'Move(what: Top(of: {who}), to: Battlefield, under: You, face_down: ({m[1]}: true), slot: "{slot}")']  # fmt: skip


# ---- Paying several times ----


@rule(
    rf"you may pay ((?:\{{[^}}]+\}})+) up to ({NUM}) times\. When (?:you pay this cost one or more times|you do), (.+)"
)
def pays_often(t: Text, m: re.Match[str]) -> list[str]:
    """X is how often it was paid then. [CR 603.12a]"""
    if not re.search(r"\b(?:that many|X)\b", m[3]):
        body = reflexive(t, m[3].rstrip("."))
        return [f'MayPay(cost: [Mana("{m[1]}")], any_number: true, max_x: {number(m[2])}, then: [Reflexive(body: {body})])']  # fmt: skip
    raise Refused(m[0])


# ---- For each player ----


@rule(
    r"for each player, choose (an? (?:[^.]+? )?card) in that player's graveyard\. Put those cards onto the battlefield under your control"
)
def one_of_each_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    [kind] = [re.sub(r"^an? | card$", "", m[1])]
    f = t.noun(kind, card=True)
    t.group, t.made = 'Slot("chosen")', "many"
    return [
        'ForEach(what: Players, slot: "p", do: ['
        f'Choose(from: {listing(["In(Graveyard)", *f, 'OwnedBy(Slot("p"))'])}, slot: "theirs"), '
        'Note(what: Each([Slot("chosen"), Slot("theirs")]), slot: "chosen")])',
        'Move(what: Slot("chosen"), to: Battlefield, under: You, slot: "chosen")',
    ]


@rule(
    r"each (player|opponent) chooses a creature card in their graveyard\. Put those cards onto the battlefield under your control"
)
def one_of_their_own(t: Text, m: re.Match[str]) -> list[str]:
    who = "Players" if m[1] == "player" else "Opponents"
    t.group, t.made = 'Slot("chosen")', "many"
    return [
        f'ForEach(what: {who}, slot: "p", do: ['
        'Choose(who: Slot("p"), from: [In(Graveyard), Type(Creature), OwnedBy(Slot("p"))], slot: "theirs"), '
        'Note(what: Each([Slot("chosen"), Slot("theirs")]), slot: "chosen")])',
        'Move(what: Slot("chosen"), to: Battlefield, under: You, slot: "chosen")',
    ]


def theirs(who: str, *more: str) -> str:
    """One of their own creatures, which each of them chooses."""
    what = ", ".join(["Type(Creature)", *more, 'ControlledBy(Slot("each"))'])
    return f'Choose(who: Slot("each"), from: [{what}], slot: "{who}\'s")'


KEPT = 'Note(what: Each([Slot("kept"), Slot("foe\'s")]), slot: "kept")'
#: What friends or foes do that isn't said of all players anywhere.
SIDES = {
    "Each friend discards all cards from their hand, then draws that many cards plus one": [
        # All discard before anybody draws. [CR 101.4]
        'Discard(who: Slot("friends"), these: All([In(Hand), OwnedBy(Slot("friends"))]), slot: "gone")',
        'ForEach(what: Slot("friends"), slot: "each", do: ['
        'Draw(who: Slot("each"), count: Sum([Count(Those(Slot("gone"), [OwnedBy(Slot("each"))])), N(1)]))])',
    ],
    "~ deals damage to each foe equal to the number of cards in their hand": [
        'Damage(to: Slot("foes"), amount: HandSize(Slot("them")))'
    ],
    "Each foe chooses one untapped creature they control, then taps the rest": [
        f'ForEach(what: Slot("foes"), slot: "each", do: [{theirs("foe", "Untapped")}, {KEPT}])',
        'Tap(All([Type(Creature), ControlledBy(Slot("foes")), Not(Among(Slot("kept")))]))',
    ],
    "Each friend creates a token that's a copy of a creature they control": [
        f'ForEach(what: Slot("friends"), slot: "each", do: [{theirs("friend")}, '
        'Create(who: Slot("each"), token: CopyOf(of: Slot("friend\'s")))])'
    ],
    "Each foe returns a creature they control to its owner's hand": [
        f'ForEach(what: Slot("foes"), slot: "each", do: [{theirs("foe")}, {KEPT}])',
        'Move(what: Slot("kept"), to: Hand)',
    ],
}


@rule(
    r"for each player, choose friend or foe\. (Each friend [^.]+)\. "
    r"(Each foe [^.]+|[^.]+ to each foe\b[^.]*)"
)
def friends_and_foes(t: Text, m: re.Match[str]) -> list[str]:
    out = [
        'ForEach(what: Players, slot: "p", do: ['
        'ChooseWord(from: Named(["friend", "foe"]), slot: "side"), '
        'If(cond: Chose("side", "friend"), then: [Note(what: Each([Slot("friends"), Slot("p")]), slot: "friends")], '
        'or_else: [Note(what: Each([Slot("foes"), Slot("p")]), slot: "foes")])])'
    ]
    for said, who in ((m[1], "friend"), (m[2], "foe")):
        if said in SIDES:
            out += SIDES[said]
            continue
        # What each opponent does, for these players only.
        found = t.effects(re.sub(rf"\b([Ee])ach {who}\b", r"\1ach opponent", said) + ".")
        if t.targets:
            raise Refused(said)
        new = [
            re.sub(r"\b(who: |what: |to: |ControlledBy\()Opponents\b", rf'\1Slot("{who}s")', f)
            for f in found
        ]
        if any("Opponents" in f for f in new) or not any(f'Slot("{who}s")' in f for f in new):
            raise Refused(said)
        out += new
    return out
