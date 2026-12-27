"""What a target or each of several is like, said in words that few cards have, and what is done if so.
[CR 608.2b, 608.2c]"""

from __future__ import annotations

import re

from ..parse import AFTER_EVENT, Refused, Text, listing, more, rule


def the_target(t: Text, kind: str = "") -> str:
    """The one target there is so far."""
    if len(t.targets) != 1 or t.players[0] or "max" in t.targets[0] or kind not in t.targets[0]:
        raise Refused("which one")
    return "Target(0)"


# ---- What they are like ----


@more("filters", r"(.+?) with the same name as ~")
def named_as_this(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "NameOf(This)"]


@more("filters", r"(.+?) that isn't all colors")
def not_all_colors(t: Text, m: re.Match[str]) -> list[str]:
    every = "AllOf([Color(White), Color(Blue), Color(Black), Color(Red), Color(Green)])"
    return [*t.filters(m[1]), f"Not({every})"]


@more("filters", r"(.+?) with the same (mana value|power|toughness) as (the [^.,\"]+)")
def as_worthy(t: Text, m: re.Match[str]) -> list[str]:
    n = t.value(f"{m[3]}'s {m[2]}")
    if 'Slot("it")' in n:
        raise Refused(m[0])
    return [*t.filters(m[1]), f"{m[2].title().replace(' ', '')}(Eq, {n})"]


@more("filters", r"(.+?) that didn't attack or (enter|come under your control) this turn")
def quiet(t: Text, m: re.Match[str]) -> list[str]:
    if m[2] != "enter":
        raise Refused(m[0])
    return [*t.filters(m[1]), "Not(Attacked)", "Not(EnteredNow)"]


@more("filters", r"(.+?) except for ~")
def but_this(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "Not(This)"]


# ---- What is so of the target ----


@more("condition", r"(?:its|that spell's) controller is poisoned")
def poisoned(t: Text, m: re.Match[str]) -> str:
    """[CR 122.1f]"""
    ref = the_target(t)
    return f'Is(Controller({ref}), [CounterCount("poison", Ge, N(1))])'


@more("condition", r"no other creature has greater (power|toughness)")
def the_greatest(t: Text, m: re.Match[str]) -> str:
    ref = the_target(t, "Type(Creature)")
    stat = m[1].title()
    return f"Not(Exists([Type(Creature), {stat}(Gt, {stat}({ref}))]))"


@more("condition", r"another permanent with the same name is on the battlefield")
def not_alone(t: Text, m: re.Match[str]) -> str:
    ref = the_target(t)
    return f"Exists([In(Battlefield), NameOf({ref}), Not(Among({ref}))])"


@more(
    "condition",
    r"you control more (creatures|artifacts|lands|permanents) than (?:that spell's|its) controller",
)
def more_than_they(t: Text, m: re.Match[str]) -> str:
    who = f"Controller({the_target(t, 'Spell')})"
    kind = [str(f) for f in t.filters(m[1])]
    mine, theirs = (f"Count(All({listing([*kind, f'ControlledBy({w})'])}))" for w in ("You", who))
    return f"Compare({mine}, Gt, {theirs})"


# ---- How many ----


@more("value", r"the number of ([^.,\"]+?) attached to them")
def on_them(t: Text, m: re.Match[str]) -> str:
    who = t.player("that player")
    return f"Count(All({listing([*t.filters(m[1]), f'AttachedTo([Among({who})])'])}))"


@more("each", r"(?:of your )?opponents? who lost life this turn")
def who_lost(t: Text, m: re.Match[str]) -> str:
    return "Count(All([Opponent, Happened(when: LosesLife(who: Players), to: Player)]))"


@more("each", r"(?:of your )?opponents? who has (less|more) life than you")
def who_has(t: Text, m: re.Match[str]) -> str:
    return f"Count(All([Opponent, Life({'Lt' if m[1] == 'less' else 'Gt'}, Life(You))]))"


@rule(r"each opponent loses life equal to the number of creatures attacking them")
def for_their_attackers(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 508.6]"""
    n = 'Count(All([Type(Creature), AttackingWhom(Slot("each"))]))'
    return [
        f'ForEach(what: Opponents, slot: "each", do: [LoseLife(who: Slot("each"), amount: {n})])'
    ]


# ---- Whose "its" ----


@rule(
    r"((?:[Dd]estroy|[Ee]xile) (target [^.,\"]+))\. (?:You|you) (lose|gain) life equal to its mana value"
)
def worth_of_it(t: Text, m: re.Match[str]) -> list[str]:
    """The mana value is that of what was destroyed, even if this is a permanent."""
    if t.targets:
        raise Refused(m[0])
    first = t.clause(m[1][0].lower() + m[1][1:])
    ref = the_target(t)
    if len(first) != 1 or ref not in first[0]:
        raise Refused(m[0])
    return [*first, f"{m[3].title()}Life(who: You, amount: ManaValue({ref}))"]


@rule(
    r"(you (?:lose|gain) life|draw cards|you draw cards) equal to its (mana value|power|toughness)"
)
def worth_of_the_spell(t: Text, m: re.Match[str]) -> list[str]:
    """ "Whenever you cast a spell, you lose life equal to its mana value"."""
    if t.it is not None or t.targets or t.done or not t.when.startswith("Casts("):
        raise Refused(m[0])
    return t.clause(f"{m[1]} equal to that spell's {m[2]}")


# ---- Who has the most life ----


@more("condition", r"a player has more life than each other player")
def one_has_most(t: Text, m: re.Match[str]) -> str:
    t.notes["most life"] = "one"
    return "Compare(Count(All([Player, Life(Eq, Highest(Life, Players))])), Eq, N(1))"


@rule(r"the player with the most life gains control of ~")
def goes_to_them(t: Text, m: re.Match[str]) -> list[str]:
    """That there is one such player was said before."""
    if "most life" not in t.notes:
        raise Refused(m[0])
    return [
        'Choose(from: [Player, Life(Eq, Highest(Life, Players))], slot: "player")',
        'Lasting(what: This, does: [Control(Slot("player"))], until: Forever)',
    ]


# ---- One kind or another ----


@rule(r"destroy all ([^.,\"]+?) or all ([^.,\"]+?)(\. They can't be regenerated)?")
def one_kind(t: Text, m: re.Match[str]) -> list[str]:
    """You choose as it resolves. [CR 608.2d]"""
    if "destroyed this way can't be regenerated" in t.cards.about:
        raise Refused(m[0])  # That is about only one of the kinds.
    kinds = [listing(t.filters(k)) for k in (m[1], m[2])]
    destroy = "DestroyForGood" if m[3] else "Destroy"
    first, second = (f"[{destroy}(All({k}))]" for k in kinds)
    return [f"May(then: {first}, or_else: {second})"]


@rule(r"destroy all ([^.,\"]+?) of the (color|creature type) of your choice")
def of_your_choice(t: Text, m: re.Match[str]) -> list[str]:
    kind, slot = ("Color", "color") if m[2] == "color" else ("CreatureType", "type")
    what = listing([*t.filters(m[1]), f'Chosen("{slot}")'])
    return [f'ChooseWord(from: Any({kind}), slot: "{slot}")', f"Destroy(All({what}))"]


# ---- For each of them ----


@more("each", r"(card named ~) in each graveyard")
def in_any_graveyard(t: Text, m: re.Match[str]) -> str:
    return t.each(f"{m[1]} in all graveyards")


@rule(r"investigate for each ([^.,\"]+)")
def clues(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.16a]"""
    return [f"Act(act: Investigate, count: {t.each(m[1])})"]


@rule(r"for each (attacking [^.,\"]+), (create an? [^.\"]+)")
def as_many_tokens(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:that|those|it|its|copy|copies)\b", m[2]):
        raise Refused(m[0])  # Each of them is another.
    return t.clause(f"{m[2]} for each {m[1]}")


@rule(r"([^.\"]*creatures get) \+1/\+(1|0) (until end of turn) for each ([^.,\"]+)")
def stronger_for_each(t: Text, m: re.Match[str]) -> list[str]:
    n = t.each(m[4])
    does = t.clause(f"{m[1]} +1/+{m[2]} {m[3]}")
    if len(does) != 1 or does[0].count("Boost(") != 1:
        raise Refused(m[0])
    stats = ", toughness: N(1)" if m[2] == "1" else ""
    was = f"Boost(power: N(1){stats})"
    if was not in does[0]:
        raise Refused(m[0])
    return [does[0].replace(was, f"Boost(power: {n}{stats.replace('N(1)', n)})")]


# ---- Those who attack, and what is enchanted ----


@more("event", r"an opponent attacks another one of your opponents")
def not_you(t: Text, m: re.Match[str]) -> str:
    t.that_player = "TriggeringPlayer"
    return "AttacksWith(who: Opponents, whom: [Opponent])"


@more("player", r"(?:the|that) attacking player")
def who_attacks(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("AttacksWith("):
        raise Refused(m[0])
    return "TriggeringPlayer"


@rule(r"that attacking player ([^\"]+)")
def the_attacker_does(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that attacking player")
    if re.search(r"\bthat player\b", m[1]):
        raise Refused(m[0])
    was, t.that_player = t.that_player, who
    does = t.clause(f"that player {m[1]}")
    t.that_player = was
    return does


def its_host(t: Text, event: str, effect: str) -> None:
    """ "At the beginning of the upkeep of enchanted creature's controller, tap that creature"."""
    if re.search(r"\bof enchanted creature's controller$", event):
        t.known_as.setdefault("that creature", "Host(This)")


AFTER_EVENT.append(its_host)
