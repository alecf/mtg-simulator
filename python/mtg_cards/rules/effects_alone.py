"""What few cards say, or one alone: every player who copies, half of everything, what each opponent may do to
be spared, and other sentences of cards that are played a lot."""

from __future__ import annotations

import re

from ..parse import COUNTERS, Parser, Refused, Text, line_rule, listing, more, rule
from ..ron import read, write
from ..several import everybody
from .effects_values import one

EVERY = "count: N(1000)"


# ---- Of you and yours ----


@rule(r"sacrifice (?:each|all) other ([^.,\"]+?)s? you control")
def all_others(t: Text, m: re.Match[str]) -> list[str]:
    if not t.other_is_this() or t.targets:
        raise Refused("other than which")
    return [
        f"Sacrifice(who: You, what: {listing([*t.filters(m[1] + ' you control'), 'Other'])}, {EVERY})"
    ]


@rule(r"~ and up to one other target creature can't be blocked this turn")
def both_get_through(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    t.targets.append("(what: [Type(Creature), Other], min: N(0))")
    t.players.append(False)
    t.unclear = True
    return ["Rules(rules: [Cant(what: Block(whom: [Among(Each([This, Target(0)]))]))])"]


@rule(rf"put ({COUNTERS}) counters on ([^.\"]+?) equal to ([^.\"]+)")
def as_many_counters(t: Text, m: re.Match[str]) -> list[str]:
    """The same as "put a number of" them."""
    return t.clause(f"put a number of {m[1]} counters on {m[2]} equal to {m[3]}")


@rule(r"put the same number of each kind of counter on (that creature|that permanent)")
def the_same_counters(t: Text, m: re.Match[str]) -> list[str]:
    """As many as this has. [CR 122.1]"""
    who = one(t, m[1])
    if (
        who == "This"
        or "~ has counters on it" not in t.cards.about
        and "has counters on it" not in t.cards.about
    ):
        raise Refused(m[0])
    return [f"SameCounters(of: This, on: {who})"]


@rule(r"create (two|three|four) tokens that are copies of them, except the tokens aren't legendary")
def more_of_them(t: Text, m: re.Match[str]) -> list[str]:
    """Of this one, whose name is a plural."""
    if "what: [This]" not in t.when or t.targets or t.made:
        raise Refused(m[0])
    return t.clause(
        f"create {m[1]} tokens that are copies of ~, except the tokens aren't legendary"
    )


# ---- Everybody ----


@rule(
    r"each other player copies that spell\. Each of those players may choose new targets for their copy"
)
def all_the_others_copy(t: Text, m: re.Match[str]) -> list[str]:
    """In turn order, so that the copy of the last one resolves first. [CR 101.4, 707.10]"""
    if not t.when.startswith("Casts(who: Players"):
        raise Refused(m[0])
    copies = 'Copy(who: Slot("they"), what: Triggering, new_targets: true)'
    return [
        'ForEach(what: Those(Players, [Player, Not(Among(TriggeringPlayer))]), slot: "they", do: ['
        + copies
        + "])"
    ]


@rule(
    r"each player returns all (white|blue|black|red|green) and all (white|blue|black|red|green) creature cards from their graveyard to the battlefield"
)
def both_colors(t: Text, m: re.Match[str]) -> list[str]:
    colors = f"OneOf([Color({m[1].title()}), Color({m[2].title()})])"
    return [
        f"Move(what: All([{colors}, Type(Creature), In(Graveyard)]), to: Battlefield, under: Owner)"
    ]


SPARED = r"~ deals (?P<n>\d+) damage to each opponent who didn't"
WAY = {
    "discard a card": "Discard(what: [])",
    "sacrifice a permanent of their choice": "Sacrifice(what: [])",
    "sacrifice a nonland permanent of their choice": "Sacrifice(what: [Not(Type(Land))])",
}
EITHER = "|".join(WAY)


@rule(
    rf"each opponent may ({EITHER}) or ({EITHER})\. (?:Then )?~ deals (\d+ )?damage (equal to its power )?to each opponent who "
    r"didn't(?: sacrifice a permanent or discard a card this way)?"
)
def or_be_hit(t: Text, m: re.Match[str]) -> list[str]:
    """All of them choose, then they discard and sacrifice at the same time, and then the damage is dealt to all
    at once. [CR 101.4]"""
    if bool(m[3]) == bool(m[4]) or m[1] == m[2]:
        raise Refused(m[0])
    n = f"N({int(m[3])})" if m[3] else "Power(This)"
    cost = f"OneOf([[{WAY[m[1]]}], [{WAY[m[2]]}]])"
    hit = f'Damage(to: Slot("they"), amount: {n})'
    does = everybody(
        t, "Opponents", [read(f'MayPay(who: Slot("they"), cost: [{cost}], or_else: [{hit}])')]
    )
    return [write(e) for e in does]


@rule(
    r"(create [^\".]+?|untap all [^\".]+? you control)\. Each opponent attacking that player untaps all ([^\".]+?) they control"
)
def they_untap_as_well(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("AttacksWith(whom: [Among(Host(This))]"):
        raise Refused(m[0])
    who = "Those(Opponents, [Opponent, Controls([Type(Creature), AttackingWhom(Host(This))], Ge, N(1))])"
    theirs = listing([*t.filters(m[2]), f"ControlledBy({who})"])
    return [*t.clause(m[1]), f"Untap(All({theirs}))"]


# ---- Half of it ----


@rule(
    r"each player loses half their life, then discards half the cards in their hand, then sacrifices half the "
    r"(creatures|permanents) they control of their choice\. Round (up|down) each time"
)
def half_of_everything(t: Text, m: re.Match[str]) -> list[str]:
    """One after the other, each for all players at once. [CR 101.4, 107.1a]"""
    up = ", up: true" if m[2] == "up" else ""
    who = 'Slot("they")'
    n = f"Half(of: Count(All([In(Hand), OwnedBy({who})])){up})"
    return [
        f'ForEach(what: Players, slot: "they", do: [LoseLife(who: {who}, amount: Half(of: Life({who}){up}))])',
        f'ForEach(what: Players, slot: "they", do: [Discard(who: {who}, count: {n})])',
        *t.clause(
            f"each player sacrifices half the {m[1]} they control of their choice, rounded {m[2]}"
        ),
    ]


# ---- Until then ----


@rule(
    r"choose (target opponent)\. [Rr]eturn ~ to the battlefield under that player's control at the beginning of their next upkeep"
)
def goes_over(t: Text, m: re.Match[str]) -> list[str]:
    """It has been sacrificed: the card is found where it went. [CR 400.7j]"""
    who = t.player(m[1])
    back = 'Move(what: Now(This), to: Battlefield, under: Player(Slot("whose")))'
    return [
        f'Note(what: {who}, slot: "whose")',  # "it" would be the card.
        f'Delayed(ability: (when: Step(step: Upkeep, whose: Slot("whose")), body: (effects: [{back}])))',
    ]


@rule(
    r"choose (another target [^.\"]+?) you control\. When (that creature) dies this turn, ([^\"]+)"
)
def another_one(t: Text, m: re.Match[str]) -> list[str]:
    if not t.other_is_this() or t.targets:
        raise Refused(m[0])
    before = t.copy()
    out = t.effects(
        f"Choose {m[1].removeprefix('another ')} you control. When {m[2]} dies this turn, {m[3]}."
    )
    if len(t.targets) != 1 or before.targets:
        raise Refused(m[0])
    t.targets[0] = t.targets[0].replace("(what: [", "(what: [Other, ", 1)
    return out


@rule(
    r"[Rr]eturn (X target [^.\"]+? cards from your graveyard) to the battlefield\. Sacrifice (?:those creatures|them) at the beginning of the next end step"
)
def wake(t: Text, m: re.Match[str]) -> list[str]:
    [moved] = t.clause(f"return {m[1]} to the battlefield")
    if not moved.startswith("Move(what: Target(0)") or 'slot: "' in moved:
        raise Refused(m[0])
    t.unclear = True
    gone = f'Sacrifice(who: You, what: [Among(Slot("it"))], {EVERY})'
    return [
        f'{moved[:-1]}, slot: "it")',
        f"Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [{gone}])))",
    ]


# ---- Or something worse ----


@rule(
    r"sacrifice it unless you sacrifice any number of creatures with total power (\d+) or greater"
)
def unless_as_strong(t: Text, m: re.Match[str]) -> list[str]:
    """Nothing is sacrificed if there aren't enough of them. [CR 118.12]"""
    if one(t, "it") != "This":
        raise Refused(m[0])
    fed = f"Sacrifice(what: [Type(Creature)], total: (Power, N({m[1]})))"
    return [f"MayPay(cost: [{fed}], or_else: [Sacrifice(who: You, what: [This])])"]


# ---- Damage that was divided ----


@rule(
    r"(~ deals [^.\"]+ damage divided as you choose among any number of targets)\. Tap each creature dealt damage this way\. "
    r"Players dealt damage this way can't cast noncreature spells this turn"
)
def fury(t: Text, m: re.Match[str]) -> list[str]:
    [hit] = t.clause(m[1])
    if not hit.startswith("Damage(") or "dealt:" in hit:
        raise Refused(m[0])
    who = 'Those(Players, [Player, Among(Slot("hit"))])'
    return [
        f'{hit[:-1]}, dealt: "hit")',
        'Tap(All([Type(Creature), Among(Slot("hit"))]))',
        f"Rules(rules: [Cant(what: Use(Spells(cast_by: {who}, what: [Not(Type(Creature))])))])",
    ]


@more("value", r"the damage dealt|the amount of damage those creatures dealt to that player")
def dealt_together(t: Text, m: re.Match[str]) -> str:
    """By all that the trigger is about, to one player: what is dealt to others at once triggers by itself."""
    if (
        not t.when.startswith("Damage(")
        or "to: [Player]" not in t.when
        and "to: [Opponent]" not in t.when
    ):
        raise Refused(m[0])
    return "TriggeringAmount"


# ---- Counters from several, or onto several ----


@rule(
    rf"(you may )?move any number of ({COUNTERS}) counters from ~ onto (other creatures|other permanents you control)"
)
def spread(t: Text, m: re.Match[str]) -> list[str]:
    """How many go to each, one after the other: together that is any way to share them out. [CR 122.5]"""
    what = "Type(Creature), Other" if m[3] == "other creatures" else "Other, ControlledBy(You)"
    if not t.other_is_this():
        raise Refused("other than which")
    each = 'Slot("each")'
    does = [
        f'ChooseNumber(max: Counters("{m[2]}", This), slot: "counters")',
        f'MoveCounters(kind: "{m[2]}", count: Stored("counters"), from: This, onto: {each})',
    ]
    return [f'ForEach(what: All([{what}]), slot: "each", do: {listing(does)})']


@rule(
    rf"(you may )?move any number of ({COUNTERS}) counters from other (creatures|permanents) you control onto ~"
)
def gather(t: Text, m: re.Match[str]) -> list[str]:
    if not t.other_is_this():
        raise Refused("other than which")
    what = "Type(Creature), Other" if m[3] == "creatures" else "Other"
    each = 'Slot("each")'
    does = [
        f'ChooseNumber(max: Counters("{m[2]}", {each}), slot: "counters")',
        f'MoveCounters(kind: "{m[2]}", count: Stored("counters"), from: {each}, onto: This)',
    ]
    had = f'All([{what}, ControlledBy(You), HasCounter("{m[2]}")])'
    return [f'ForEach(what: {had}, slot: "each", do: {listing(does)})']


@rule(
    rf"you may remove any number of ({COUNTERS}) counters from among (creatures|permanents) you control\. If you do, put twice "
    rf"that many ({COUNTERS}) counters on ~"
)
def twice_over(t: Text, m: re.Match[str]) -> list[str]:
    kind = "Type(Creature), " if m[2] == "creatures" else ""
    each = 'Slot("each")'
    does = [
        f'ChooseNumber(max: Counters("{m[1]}", {each}), slot: "counters")',
        f'RemoveCounters(kind: "{m[1]}", count: Stored("counters"), from: {each})',
        'Remember(slot: "removed", value: Sum([Stored("removed"), Stored("counters")]))',
    ]
    had = f'All([{kind}ControlledBy(You), HasCounter("{m[1]}")])'
    return [
        'Remember(slot: "removed", value: N(0))',
        f'ForEach(what: {had}, slot: "each", do: {listing(does)})',
        f'PutCounters(kind: "{m[3]}", count: Times(2, Stored("removed")), on: This)',
    ]


@line_rule(
    rf"([^\"\n:]*\b[Rr]emove )any number of( ({COUNTERS}) counters from (?:~|this \w+)): ([^\"\n]*\bthat (?:many|much)\b[^\"\n]*)"
)
def as_many_as_removed(p: Parser, m: re.Match[str]) -> list[str]:
    """How many is announced, as X is. [CR 107.3a, 602.2b]"""
    if len(re.findall(r"\bthat (?:many|much)\b", m[4])) != 1 or re.search(r"\bX\b", m[0]):
        raise Refused(m[0])
    return p.activated(f"{m[1]}X{m[2]}: {re.sub(r'that (?:many|much)', 'X', m[4])}")


# ---- What is done to the same ones ----


@rule(rf"put an? ({COUNTERS}) counter on each ([^,.\"]+), then (untap|tap) them")
def those_same(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    those = f"All({listing(t.filters(m[2]))})"
    t.unclear = True
    return [
        f'Note(what: {those}, slot: "{slot}")',
        f'PutCounters(kind: "{m[1]}", on: Slot("{slot}"))',
        f'{m[3].title()}(Slot("{slot}"))',
    ]


@rule(rf"put (an?|two|three) ({COUNTERS}) counters? on them")
def on_this_pair(t: Text, m: re.Match[str]) -> list[str]:
    """ "Whenever Tui and La become untapped": one creature with a name for two."""
    if " and " not in t.cards.name or "[This]" not in t.when or t.targets or t.made or t.group:
        raise Refused(m[0])
    return t.clause(f"put {m[1]} {m[2]} counter{'' if m[1] in ('a', 'an') else 's'} on ~")


@rule(rf"put an? ({COUNTERS}) counter on it")
def on_this_if(t: Text, m: re.Match[str]) -> list[str]:
    """What the condition before has compared with: "greater than the number of quest counters on ED-E"."""
    short = re.escape(re.split(r"[,\"]", t.cards.name)[0])
    said = rf"number of {re.escape(m[1])} counters on (?:~|this \w+|{short}), put an? {re.escape(m[1])} counter on it"
    if (
        not t.when.startswith("AttacksWith(")
        or t.targets
        or t.made
        or not re.search(said, t.cards.about)
    ):
        raise Refused(m[0])
    return [f'PutCounters(kind: "{m[1]}", on: This)']


@rule(r"[Cc]hoose another (target (?:creature|permanent|artifact)(?: you control)?)\. ([^\"]+)")
def another_then(t: Text, m: re.Match[str]) -> list[str]:
    if (
        not t.other_is_this()
        or t.targets
        or re.search(r"\b(?:other|another|target|[Dd]o the same)\b", m[2])
    ):
        raise Refused(m[0])
    out = t.effects(f"Choose {m[1]}. {m[2].removesuffix('.')}.")
    if len(t.targets) != 1:
        raise Refused(m[0])
    t.targets[0] = t.targets[0].replace("(what: [", "(what: [Other, ", 1)
    return out


@rule(r"sacrifice it and (create a number of [^.\"]+? tokens) equal to its (power|toughness)")
def makes_as_many(t: Text, m: re.Match[str]) -> list[str]:
    """As it last was. [CR 608.2h]"""
    if one(t, "it") != "This":
        raise Refused(m[0])
    return ["Sacrifice(who: You, what: [This])", *t.clause(f"{m[1]} equal to ~'s {m[2]}")]


@rule(
    r"each player returns to (the battlefield|their hand) all cards they own exiled with (?:it|~)"
)
def all_home(t: Text, m: re.Match[str]) -> list[str]:
    where = "Battlefield, under: Owner" if "battlefield" in m[1] else "Hand"
    return [f"Move(what: All({listing(t.filters('cards exiled with ~'))}), to: {where})"]


# ---- Numbers ----


@more("value", r"the number of ([^.\"]+? you control) plus the number of ([^.\"]+? you control)")
def both_numbers(t: Text, m: re.Match[str]) -> str:
    return f"Sum([{t.value('the number of ' + m[1])}, {t.value('the number of ' + m[2])}])"


@rule(
    r"each player loses life and discards cards equal to the number of permanents they control but don't own"
)
def for_what_isnt_theirs(t: Text, m: re.Match[str]) -> list[str]:
    who = 'Slot("they")'
    n = f"Count(All([ControlledBy({who}), Not(OwnedBy({who}))]))"
    return [
        f'ForEach(what: Players, slot: "they", do: [LoseLife(who: {who}, amount: {n})])',
        f'ForEach(what: Players, slot: "they", do: [Discard(who: {who}, count: {n})])',
    ]
