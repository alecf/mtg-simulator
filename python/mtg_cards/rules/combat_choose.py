"""Who chooses how others fight, thirds, attacking alone, what somebody hasn't controlled for long, and
what is found out only as the turn ends."""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, listing, more, number, rule

END_STEP = "Step(step: End, whose: Players)"
ACTIVE = "All([Player, ActivePlayer])"

# ---- Somebody else chooses attackers and blockers ----


@rule(r"you choose which creatures attack this turn")
def chosen_attackers(t: Text, m: re.Match[str]) -> list[str]:
    return ["Rules(rules: [ChoosesCombat(attacks: true)])"]


@rule(r"you choose which creatures block this (turn|combat) and how those creatures block")
def chosen_blockers(t: Text, m: re.Match[str]) -> list[str]:
    until = ", until: EndOfCombat" if m[1] == "combat" else ""
    return [f"Rules(rules: [ChoosesCombat(blocks: true)]{until})"]


@rule(
    r"(creatures your opponents control block this turn if able), and you choose how those creatures block"
)
def they_block_as_you_like(t: Text, m: re.Match[str]) -> list[str]:
    """Which ones block is no choice: all of them do if they can."""
    return [*t.clause(m[1]), "Rules(rules: [ChoosesCombat(blocks: true)])"]


@rule(r"choose any number of creatures\. They block this turn if able")
def several_have_to_block(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Choose(from: [Type(Creature)], min: N(0), max: N(1000), slot: "{slot}")',
        f'Rules(rules: [Must(what: Block(what: [Among(Slot("{slot}"))]))])',
    ]


@rule(r"roll two d20 and ignore the lower roll")
def better_of_two(t: Text, m: re.Match[str]) -> list[str]:
    if "roll" in t.notes:
        raise Refused("another roll")
    t.notes["roll"] = "one"
    return [
        'RollDice(sides: 20, count: N(2), slot: "roll")',
        'Remember(slot: "roll", value: Max([Stored("roll 1"), Stored("roll 2")]))',
    ]


@rule(
    r"whenever a creature attacks and isn't blocked this combat, untap it and remove it from combat"
)
def let_go(t: Text, m: re.Match[str]) -> list[str]:
    does = "Untap(Triggering), RemoveFromCombat(Triggering)"
    when = "when: Unblocked(what: [Type(Creature)])"
    return [
        f"Delayed(ability: ({when}, body: (effects: [{does}])), until: EndOfCombat)",
    ]


# ---- A third ----


def third(of: str, way: str) -> str:
    return f"Share(of: {of}, parts: 3{', up: true' if way == 'up' else ''})"


@rule(r"each (player|opponent) loses a third of their life, rounded (up|down)")
def third_of_life(t: Text, m: re.Match[str]) -> list[str]:
    much = third('Life(Slot("them"))', m[2])
    return [f"LoseLife(who: {m[1].title()}s, amount: {much})"]


KINDS = "creatures|lands|artifacts|enchantments|permanents"


@rule(
    r"each player loses a third of their life, then discards a third of the cards in their hand"
    rf"((?:, then sacrifices a third of the (?:{KINDS}) they control of their choice)+)\. "
    r"Round (up|down) each time"
)
def thirds(t: Text, m: re.Match[str]) -> list[str]:
    """One after the other, each for all players in turn order. [CR 101.4]"""
    parts = [
        f'Discard(who: Slot("p"), count: {third('HandSize(Slot("p"))', m[2])})',
        *(
            f'Sacrifice(who: Slot("p"), what: {listing(t.filters(kind))}, count: '
            + third(f"Count(All({listing([*t.filters(kind), 'ControlledBy(Slot("p"))'])}))", m[2])
            + ")"
            for kind in re.findall(rf"third of the ({KINDS})", m[1])
        ),
    ]
    return [
        f"LoseLife(who: Players, amount: {third('Life(Slot("them"))', m[2])})",
        *(f'ForEach(what: Players, slot: "p", do: [{part}])' for part in parts),
    ]


# ---- What things are like ----

WHOSE = r"(?: (?:you|they|your opponents|an opponent|that player) controls?)?"


@more("filters", rf"([^,.\"]+?)({WHOSE}) with(out)? (?:a mana ability|mana abilities)({WHOSE})")
def with_mana(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:or|and|with|without)\b", m[1]) or m[2] and m[4]:
        raise Refused(m[0])
    has = "Not(HasManaAbility)" if m[3] else "HasManaAbility"
    return [*t.filters(f"{m[1]}{m[2] or m[4]}"), has]


@more("filters", r"([^,.\"]+?) that's attacking alone")
def all_alone(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "AttackingAlone"]


@more(
    "filters",
    r"([^,.\"]+?) the active player has controlled continuously since the beginning of the turn",
)
def there_for_long(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), f"ControlledBy({ACTIVE})", "Not(NewlyControlled)"]


@more("value", r"the total mana value of other spells you've cast this turn")
def others_cast(t: Text, m: re.Match[str]) -> str:
    return "HowMuch(when: Casts(who: You, what: [Other]))"


@more("event", rf"~ is dealt ({NUM}) or more damage")
def hurt_so_much(t: Text, m: re.Match[str]) -> str:
    """All that it is dealt at the same time counts together."""
    n = re.fullmatch(r"N\((\d+)\)", number(m[1]))
    if not n:
        raise Refused(m[0])
    t.it = "This"
    t.notes = {**t.notes, "least": n[1]}
    return "Damage(source: [], to: [This])"


# ---- Those that didn't attack ----

IDLE = 'Type(Creature), Not(Subtype("Wall")), Not(Attacked), Not(NewlyControlled)'


@rule(
    r"destroy all untapped non-Wall creatures that player controls that didn't attack, except for "
    r"creatures the player hasn't controlled continuously since the beginning of the turn"
)
def total_war(t: Text, m: re.Match[str]) -> list[str]:
    whose = t.player("that player")
    return [f"Destroy(All([{IDLE}, Not(Tapped), ControlledBy({whose})]))"]


@rule(
    r"at the beginning of the next end step, destroy all non-Wall creatures that player controls that "
    r"didn't attack this turn\. Ignore this effect for each creature the player didn't control "
    r"continuously since the beginning of the turn"
)
def sirens(t: Text, m: re.Match[str]) -> list[str]:
    """ "That player" is the active one, whose turn it is then as well."""
    gone = f"Destroy(All([{IDLE}, ControlledBy({ACTIVE})]))"
    return [f"Delayed(ability: (when: {END_STEP}, body: (effects: [{gone}])))"]


NOT_ATTACKED = r"it didn't attack this turn"


@rule(
    rf"destroy it at the beginning of the next end step if {NOT_ATTACKED}|"
    rf"at the beginning of the next end step, destroy it if {NOT_ATTACKED}"
)
def destroyed_if_idle(t: Text, m: re.Match[str]) -> list[str]:
    """That is asked as the turn ends."""
    ref, slot = t.thing("it"), t.new_slot()
    does = f'If(cond: Is(Slot("{slot}"), [Not(Attacked)]), then: [Destroy(Slot("{slot}"))])'
    return [
        f'Note(what: {ref}, slot: "{slot}")',
        f"Delayed(ability: (when: {END_STEP}, body: (effects: [{does}])))",
    ]


@rule(
    r"(sacrifice|exile|destroy) it at the beginning of the next end step if (it (?:has|is) [^,.\"]+)"
)
def then_if_so(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"at the beginning of the next end step, if {m[2]}, {m[1]} it")


@rule(
    r"that player may pay \{X\}, where X is that creature's mana value\. If they don't pay, the "
    rf"creature (attacks this turn if able), and (at the beginning of the next end step, destroy it if {NOT_ATTACKED})"
)
def pay_or_attack(t: Text, m: re.Match[str]) -> list[str]:
    """Whoever has to pay is the active player, who controls it."""
    if len(t.targets) != 1 or ACTIVE not in t.targets[0]:
        raise Refused(m[0])
    does = [*t.clause(f"that creature {m[1]}"), *t.clause(m[2])]
    cost = "Generic(ManaValue(Target(0)))"
    return [
        f"MayPay(who: Controller(Target(0)), cost: [{cost}], or_else: {listing(does)})",
    ]
