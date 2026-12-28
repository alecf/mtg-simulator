"""Sentences of well-known cards that share a form with a few others: several targets that deal damage,
what may not be cast for a time, copies that have a target of their own, tokens that are Auras, and
numbers put together from others."""

from __future__ import annotations

import re

from ..parse import COUNTERS, NUM, Refused, Text, listing, more, number, rule
from .effects_compare import number_of
from .effects_values import STATS, one

NEXT = "until: NextTurn(You)"


# ---- One of each kind ----


@rule(
    r"(destroy|exile|tap|untap) (up to one target [^,.\"]+?)(?:, (up to one target [^,.\"]+?))?(?:, (up to one "
    r"target [^,.\"]+?))?(?:, (up to one target [^,.\"]+?))?,? and(?:/or)? (up to one target [^,.\"]+)"
)
def one_of_each_kind(t: Text, m: re.Match[str]) -> list[str]:
    """Each is a target of its own, and it happens to all of them at once. [CR 115.1, 608.2d]"""
    parts = [p for p in m.groups()[1:] if p]
    first = len(t.targets)
    refs = [t.target(p) for p in parts]
    if refs != [f"Target({first + i})" for i in range(len(parts))] or any(t.players[first:]):
        raise Refused(m[0])
    t.unclear = True
    each = f"Each([{', '.join(refs)}])"
    if m[1] == "exile":
        t.gone = True
        return [f"Move(what: {each}, to: Exile)"]
    if m[1] == "destroy":
        t.gone = True
    return [f"{m[1].title()}({each})"]


# ---- Several that deal damage ----


@rule(
    r"((?:up to (?:two|three|four)|one or two|two|three|any number of) target (?:[^,.\"]+? )?creatures (?:you control|your team controls)(?: with [a-z ]+)?) "
    r"each deals? damage equal to their power to ((?:another |up to one (?:other )?)?target [^,.\"]+|any target)"
)
def each_hits(t: Text, m: re.Match[str]) -> list[str]:
    """Each of them is the source of its own damage, and all of it is dealt at once. [CR 120.1, 608.2]"""
    if t.targets:
        raise Refused(m[0])
    who = t.target(m[1])
    other = re.match(r"another |up to one other ", m[2])
    to = t.target(re.sub(r"\b(?:another |other )", "", m[2]))
    if (who, to) != ("Target(0)", "Target(1)") or any(t.players[:1]):
        raise Refused(m[0])
    if other:
        t.targets[1] = t.targets[1].replace("(what: [", "(what: [Not(Among(Target(0))), ", 1)
    t.unclear = True
    return ['Damage(source: Target(0), to: Target(1), amount: Power(Slot("source")))']


# ---- For a time ----


@rule(
    r"(that creature's|that permanent's|its) (owner|controller) can't cast (?:creature )?spells with the same name as "
    r"(?:that creature|that permanent|it) (until your next turn|this turn)"
)
def not_again(t: Text, m: re.Match[str]) -> list[str]:
    """What has gone back is compared as it last was. [CR 608.2h]"""
    if len(t.targets) != 1 or t.players != [False] or t.unclear or "max" in t.targets[0]:
        raise Refused(m[0])
    who = f"{m[2].title()}(Target(0))"
    end = f", {NEXT}" if "next" in m[3] else ""
    return [
        f"Rules(rules: [Cant(what: Use(Spells(cast_by: {who}, what: [NameOf(Target(0))])))]{end})"
    ]


@rule(
    r"until your next turn, ((?:creatures your opponents control|each creature|all creatures)) attacks? each combat if "
    r"able and attacks? a player other than you if able"
)
def drawn_away(t: Text, m: re.Match[str]) -> list[str]:
    """It isn't about certain creatures, so it goes for those that come later as well. [CR 611.2c]"""
    what = "[Type(Creature)" + (", ControlledBy(Opponents)]" if "opponents" in m[1] else "]")
    away = "Those(Players, [Player, Not(Among(You))])"
    return [
        f"Rules(rules: [Must(what: Attack(what: {what})), Must(what: Attack(what: {what}, whom: {away}))], {NEXT})"
    ]


@rule(r"goad (all [^,.\"]+)\. [Uu]ntil your next turn, those creatures can't block")
def goaded_and_idle(t: Text, m: re.Match[str]) -> list[str]:
    them = t.all_these(m[1].removeprefix("all "))
    those = 'Slot("goaded")'
    t.unclear = True
    return [
        f'Note(what: {them}, slot: "goaded")',
        f"Lasting(what: {those}, does: [Goaded], {NEXT})",
        f"Rules(rules: [Cant(what: Block(what: [Among({those})]))], {NEXT})",
    ]


@rule(
    rf"(?:you )?gain control of (that creature|that permanent|target [^.\"]+?) for as long as it has an? ({COUNTERS}) "
    r"counter on it"
)
def while_it_has_that(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 611.2b]"""
    who = one(t, m[1]) if m[1].startswith("that") else t.target(m[1])
    if who == "This":
        raise Refused(m[0])
    still = f'While(Is({who}, [HasCounter("{m[2]}")]))'
    return [f"Lasting(what: {who}, does: [Control(You)], until: {still})"]


@rule(r"at the beginning of the next end step, destroy (it|that creature) if it attacked this turn")
def if_it_attacked(t: Text, m: re.Match[str]) -> list[str]:
    who = one(t, m[1])
    if who == "This":
        raise Refused(m[0])
    then = 'If(cond: Is(Slot("later"), [Attacked]), then: [Destroy(Slot("later"))])'
    return [
        f'Note(what: {who}, slot: "later")',
        f"Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [{then}])))",
    ]


def settled(t: Text, said: str) -> tuple[str, str]:
    """A number that is worked out once, though what was counted changes meanwhile. [CR 608.2h]"""
    value = t.copy().value(said)
    t.notes["difference"] = 'Stored("settled")'
    return f'Remember(slot: "settled", value: {value})', "the difference"


@rule(rf"([^\"]+?, where X is ([^.\"]+))\. If X is ({NUM}) or (more|less), ([^\"]+)")
def if_x_is(t: Text, m: re.Match[str]) -> list[str]:
    """It is the same number for both."""
    if (
        m[3] == "X"
        or m[3].startswith("that")
        or "X" in re.findall(r"\w+", m[5])
        or re.search(r"\btarget\b", m[2])
    ):
        raise Refused(m[0])
    first, x = settled(t, m[2])
    n = t.notes[x.removeprefix("the ")]
    out = t.clause(f"{m[1].removesuffix(f', where X is {m[2]}')}, where X is {x}")
    if "Delayed(" in str(out):
        raise Refused(m[0])  # That number would be gone by then.
    then = t.effects(m[5].removesuffix(".") + ".")
    return [
        first,
        *out,
        f"If(cond: Compare({n}, {'Ge' if m[4] == 'more' else 'Le'}, {number(m[3])}), then: {listing(then)})",
    ]


@more("thing", r"the creature")
def the_creature(t: Text, m: re.Match[str]) -> str:
    """The one that the event was about, if no other creature has been mentioned."""
    if (
        not re.match(r"Attacks\(what: \[Among\(Host\(This\)\)\]", t.when)
        or t.targets
        or t.made
        or t.that_other
    ):
        raise Refused(m[0])
    return "Triggering"


@rule(
    r"target attacking creature gets \+(\d+)/\+(\d+) until end of turn for each other attacking creature"
)
def for_the_others(t: Text, m: re.Match[str]) -> list[str]:
    """Other than the target."""
    who = t.target("target attacking creature")
    many = f"Count(All([Type(Creature), Attacking, Not(Among({who}))]))"
    size = [
        f"{name}: {many if n == '1' else f'Times({n}, {many})'}"
        for name, n in (("power", m[1]), ("toughness", m[2]))
        if n != "0"
    ]
    return [f"Lasting(what: {who}, does: [Boost({', '.join(size)})])"]


# ---- Copies ----


@rule(r"(you may )?copy that spell\. [Tt]he copy targets (~|that token)")
def copy_at(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 707.10e]"""
    if not t.when.startswith("Casts(") or t.targets:
        raise Refused(m[0])
    at = "This" if m[2] == "~" else 'Slot("made")' if t.made else None
    if not at:
        raise Refused(m[0])
    said = f"Copy(what: Triggering, at: {at})"
    return [f"May(then: [{said}])"] if m[1] else [said]


@rule(
    r"that player copies that spell for each other (creature they control) that (?:the|that) spell "
    r"could target\. [Ee]ach copy targets a different one of those creatures"
)
def they_copy_for_each(t: Text, m: re.Match[str]) -> list[str]:
    """ "Other" is than the one that the spell targets. [CR 707.10d]"""
    if not t.when.startswith("Casts(") or t.targets:
        raise Refused(m[0])
    if "TargetsOnly([This])" not in t.when:
        raise Refused("other than which")
    those = ["Type(Creature)", "ControlledBy(TriggeringPlayer)", "Other"]
    return [f"Copy(who: TriggeringPlayer, what: Triggering, each: All({listing(those)}))"]


@rule(
    r"(you may have )?([A-Z][a-z]+s you control|(?:creatures|artifacts|lands) you control) become copies of "
    r"(target [^.,\"]+|that creature|it) until (end of turn|the next end step|your next turn)"
)
def become_copies(t: Text, m: re.Match[str]) -> list[str]:
    """What was copied is settled as this resolves, also if it has just left. [CR 707.2, 608.2h]"""
    known = one(t, m[3]) if not m[3].startswith("target") else None
    if known == "This":
        raise Refused(m[0])
    whose = f"All({listing(t.filters(m[2]))})"
    of = known or t.target(m[3])
    end = {
        "end of turn": "EndOfTurn",
        "the next end step": "NextStep(End)",
        "your next turn": "NextTurn(You)",
    }[m[4]]
    does = f"BecomeCopy(what: {whose}, of: {of}, until: {end})"
    return [f"May(then: [{does}])"] if m[1] else [does]


# ---- Auras ----


@rule(
    r"(create an? (?:white|blue|black|red|green|colorless) Aura enchantment token named [A-Z][\w' ]*?) attached to "
    r"((?:another |up to one (?:other )?)?target [^.\"]+)\. (?:The|That) token has enchant ([a-z ]+?) and ([^\n]+)"
)
def aura_token(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 303.4f]"""
    if t.targets:
        raise Refused(m[0])
    [made] = t.clause(f"{m[1]} with {m[4]}")
    if not made.startswith("Create(token: New(") or t.targets or made.count("abilities: [") < 1:
        raise Refused(m[0])
    made = made.replace("abilities: [", f"abilities: [Enchant({listing(t.filters(m[3]))}), ", 1)
    return [f"{made[:-1]}, attached: {t.target(m[2])})"]


# ---- Later ----


@rule(
    r"(?:(you may )?(create a token that's a copy of [^.\"]+))\. ([Ee]xile|[Ss]acrifice) (?:that token|it|the token) at end of combat"
)
def until_combat_ends(t: Text, m: re.Match[str]) -> list[str]:
    [made] = t.clause(m[2])
    if not made.startswith("Create("):
        raise Refused(m[0])
    if ', slot: "made")' not in made:
        made = made[:-1] + ', slot: "made")'
    does = 'Move(what: Slot("made"), to: Exile)'
    if m[3].lower() == "sacrifice":
        does = 'Sacrifice(who: You, what: [Among(Slot("made"))], count: N(1000))'
    later = f"Delayed(ability: (when: Step(step: EndCombat, whose: Players), body: (effects: [{does}])))"
    t.made = None
    return [f"May(then: [{made}, {later}])"] if m[1] else [made, later]


# ---- Numbers ----


@rule(r"([^.\"]*\bX\b[^.\"]*), where X is the difference between ([^.\"]+?) and ([^.\"]+)")
def whichever_is_more(t: Text, m: re.Match[str]) -> list[str]:
    """The less from the greater one."""
    if "target" in m[0]:
        raise Refused(m[0])
    who = re.match(r"(.+?'s|its) ", m[2])
    second = m[3] if m[3] not in STATS or not who else f"{who[1]} {m[3]}"
    a, b = number_of(t, m[2]), number_of(t, second)
    ways = []
    for more_, less in ((a, b), (b, a)):
        state = t.copy()
        state.notes["difference"] = f"Sum([{more_}, Times(-1, {less})])"
        ways.append(state.clause(f"{m[1]}, where X is the difference"))
    t.__dict__.update(state.__dict__)
    return [
        f"If(cond: Compare({a}, Ge, {b}), then: {listing(ways[0])}, or_else: {listing(ways[1])})"
    ]


@rule(r"you gain half X life and draw half X cards\. Round down each time")
def half_of_each(t: Text, m: re.Match[str]) -> list[str]:
    n = f"Half(of: {t.x()})"
    return [f"GainLife(who: You, amount: {n})", f"Draw(who: You, count: {n})"]


@rule(r"each opponent creates X minus one ([^\"]+)")
def one_less_for_them(t: Text, m: re.Match[str]) -> list[str]:
    [made] = t.clause(f"create X {m[1]}")
    if not made.startswith("Create(count: X, "):
        raise Refused(m[0])
    return [made.replace("Create(count: X, ", "Create(who: Opponents, count: Sum([X, N(-1)]), ", 1)]


@more("each", r"(player|opponent) (being attacked|you attacked(?: this combat)?)")
def for_each_attacked(t: Text, m: re.Match[str]) -> str:
    who = "Players" if m[1] == "player" else "Opponents"
    word = "Player" if m[1] == "player" else "Opponent"
    if m[2] == "being attacked" and not t.when.startswith("AttacksWith(who: You"):
        raise Refused(m[0])
    if (
        m[2] != "being attacked"
        and "EndCombat" not in t.when
        and "AttacksWith(who: You" not in t.when
    ):
        raise Refused(m[0])
    if "EndCombat" in t.when and m[2] == "you attacked":
        # It follows "if you attacked this turn", and there may have been another combat before.
        by_you = f"AttacksWith(who: You, whom: [{word}])"
        return f"Count(All([{word}, Happened(when: {by_you}, to: Other)]))"
    return f"Count(Those({who}, [{word}, AttackedBy(You)]))"


# ---- Names that are types ----


@rule(
    r"([^\"]*\b(?:becomes a|create (?:X|an?|two|three))(?: [a-z]+)*?) ~( (?:creature|tokens?|in addition)\b[^\"]*)"
)
def short_name_is_type(t: Text, m: re.Match[str]) -> list[str]:
    """ "Create X Mutagen tokens", of Mutagen Man."""
    word = re.split(r"[ ,]", t.cards.name)[0]
    if word not in t.cards.subtypes and word != "Mutagen" or "named" in m[0]:
        raise Refused(m[0])
    return t.clause(f"{m[1]} {word}{m[2]}")
