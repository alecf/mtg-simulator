"""Still more sentences of cards that are played a lot: what is asked before something is copied or returned, what is
controlled in exchange, what everybody loses or draws, and what becomes something else for good."""

from __future__ import annotations

import re

from ..parse import COUNTERS, Refused, Text, abilities_in, listing, more, number, rule
from .effects_popular import THEY

ONE = 'Slot("one")'
EVERY = "count: N(1000)"
THERE = "Compare(Count({}), Ge, N(1))"


# ---- For any of them ----


@rule(
    r"for any number of opponents, ((?:destroy|exile|tap|goad) target [^.\"]+? that player controls)"
)
def any_opponents(t: Text, m: re.Match[str]) -> list[str]:
    """One for each opponent whom you choose. [CR 601.2c]"""
    found = t.clause(f"for each opponent, {m[1].replace(' target ', ' up to one target ')}")
    if len(t.targets) != 1 or not re.search(
        r"min: N\(0\), max: N\(1\), each: Opponents", t.targets[0]
    ):
        raise Refused(m[0])
    return found


@rule(r"for each Aura and Equipment you control, you may attach it to a creature you control")
def rearranged(t: Text, m: re.Match[str]) -> list[str]:
    """An Aura can't be put on what it can't enchant, and stays then. [CR 701.3b]"""
    gear = 'All([OneOf([Subtype("Aura"), Subtype("Equipment")]), ControlledBy(You)])'
    to = 'Choose(from: [Type(Creature), ControlledBy(You)], min: N(0), slot: "to")'
    return [f'ForEach(what: {gear}, slot: "one", do: [{to}, Attach(what: {ONE}, to: Slot("to"))])']


# ---- Colors of something ----


@rule(r"([^.\",]+?) gains? protection from each of that creature's colors until end of turn")
def against_its_colors(t: Text, m: re.Match[str]) -> list[str]:
    """Those that it has now, or had last. [CR 608.2h]"""
    if t.targets and len(t.targets) == 1 and t.players == [False] and "max" not in t.targets[0]:
        it = "Target(0)"
    else:
        raise Refused("whose colors")
    who = t.thing(m[1][0].lower() + m[1][1:])
    if "Target(" in who:
        raise Refused(m[0])
    out = []
    for color in ("White", "Blue", "Black", "Red", "Green"):
        gain = t.copy().clause(f"~ gains protection from {color.lower()} until end of turn")
        if len(gain) != 1 or not re.match(
            r"Lasting\((?!what)", gain[0].replace("what: This, ", "")
        ):
            raise Refused(m[0])
        does = gain[0].replace("what: This, ", "").replace("Lasting(", f"Lasting(what: {who}, ", 1)
        out.append(f"If(cond: Is({it}, [Color({color})]), then: [{does}])")
    return out


# ---- Revealed and compared ----


@rule(
    r"you may reveal the top card of your library\. If you do, counter that spell if it has the same mana value as the revealed card"
)
def counterbalance(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts("):
        raise Refused(m[0])
    same = f"Compare(ManaValue(Triggering), Eq, ManaValue({ONE}))"
    both = f"AllOf([{THERE.format(ONE)}, {same}])"
    return [
        f'May(then: [Note(what: Top(of: You), slot: "one"), Reveal(what: {ONE}), '
        f"If(cond: {both}, then: [Counter(Triggering)])])"
    ]


# ---- Copies ----


@rule(
    r"choose (up to one other target enchantment or artifact)\. If you're the monarch, you may create a token that's a copy of it\. "
    r"If you're not the monarch, you may have ~ become a copy of it, except it has this ability"
)
def court_copies(t: Text, m: re.Match[str]) -> list[str]:
    it = t.target(m[1])
    cond = t.condition("you're the monarch")
    there = THERE.format(it)
    return [
        f"If(cond: {there}, then: [If(cond: {cond}, then: [May(then: [Create(token: CopyOf(of: {it}))])], "
        f"or_else: [May(then: [BecomeCopy(of: {it}, except: [ThisAbility])])])])"
    ]


@rule(
    r"you may pay (\{\w\})\. If you do, create a token that's a copy of it\. If the token isn't a creature, it becomes an? "
    r"(\d+)/(\d+) ([A-Z]\w+(?: [A-Z]\w+)*) creature in addition to its other types"
)
def built_again(t: Text, m: re.Match[str]) -> list[str]:
    """It is still what it was copied from. [CR 205.1b]"""
    if t.it != "Triggering" or t.together:
        raise Refused(m[0])
    kinds = listing(
        f'"{t.subtype(k)}"' if "(" not in t.subtype(k) else t.subtype(k)[8:-1] for k in m[4].split()
    )
    does = (
        f"[CardTypes(types: [Creature], keep: true), Subtypes(types: {kinds}, keep: true), "
        f"Base(power: N({m[2]}), toughness: N({m[3]}))]"
    )
    made = f"Those({ONE}, [Not(Type(Creature))])"
    return [
        f'MayPay(cost: [Mana("{m[1]}")], then: [Create(token: CopyOf(of: Triggering), slot: "one"), '
        f"Lasting(what: {made}, does: {does}, until: Forever)])"
    ]


@rule(
    r"for each (other )?opponent, create a (tapped )?token that's a copy of (the exiled card|~) (?:tapped and )?attacking that (?:opponent|player)"
    r"(, except it isn't legendary)?\. (?:At the beginning of (your next end step), sacrifice those tokens|Sacrifice those tokens at end of combat)"
)
def one_at_each(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 508.4]"""
    if not t.when.startswith("Attacks(") or bool(m[1]) != ("[Player]" in t.when):
        raise Refused(m[0])
    made = t.copy().clause(f"create a token that's a copy of {m[3]}{m[4] or ''}")
    if len(made) != 1 or not made[0].startswith("Create(token: "):
        raise Refused(m[0])
    whom = "Opponents"
    if m[1]:
        whom = "Those(Opponents, [Opponent, Not(Among(Defender))])"
    when = (
        "when: Step(step: End, whose: You)"
        if m[5]
        else "when: Step(step: EndCombat, whose: Players)"
    )
    gone = f'Sacrifice(who: You, what: [Among(Slot("sent"))], {EVERY})'
    # Not a planeswalker of theirs, as `AttackingEach` would allow.
    one = f'{made[0][:-1]}, tapped: true, combat: Attacking(whom: {THEY}), slot: "one")'
    note = f'Note(what: Each([Slot("sent"), {ONE}]), slot: "sent")'
    return [
        f'ForEach(what: {whom}, slot: "they", do: [{one}, {note}])',
        f"Delayed(ability: ({when}, body: (effects: [{gone}])))",
    ]


# ---- Destroyed, and then ----


@rule(
    r"destroy target creature\. If a creature card is put into a graveyard this way, return it to the battlefield under your "
    r"control\. Sacrifice it at the beginning of your next end step"
)
def back_wrong(t: Text, m: re.Match[str]) -> list[str]:
    """A token isn't a card, and what was a creature needn't be a creature card. [CR 111.6]"""
    does = t.clause("destroy target creature")
    dead = 'Now(Slot("dead"))'
    gone = 'Sacrifice(who: You, what: [Among(Slot("back"))])'
    return [
        'Note(what: Target(0), slot: "dead")',
        *does,
        f'Move(what: Those({dead}, [In(Graveyard), Type(Creature), Not(Token)]), to: Battlefield, slot: "back")',
        f"Delayed(ability: (when: Step(step: End, whose: You), body: (effects: [{gone}])))",
    ]


# ---- What becomes something ----


@rule(
    rf"(target noncreature artifact you control) becomes a 0/0 artifact creature\. Put (\w+) ({COUNTERS}) counters on each artifact "
    r"that became a creature this way"
)
def shining(t: Text, m: re.Match[str]) -> list[str]:
    it = t.target(m[1])
    return [
        f'Note(what: {it}, slot: "risen")',
        'Lasting(what: Slot("risen"), does: [CardTypes(types: [Artifact, Creature], keep: true), '
        "Base(power: N(0), toughness: N(0))], until: Forever)",
        f'PutCounters(kind: "{m[3]}", count: {number(m[2])}, on: Slot("risen"))',
    ]


@rule(
    r"you may have ~ become a legendary Equipment artifact named ([A-Z][^.\"]+?)\. If you do, it gains (equip \{\d+\}) and "
    r"(\"[^\"]+\") and loses all other abilities"
)
def forged(t: Text, m: re.Match[str]) -> list[str]:
    has = abilities_in(t, f"{m[2]} and {m[3]}", own=True)
    does = [
        "LoseAbilities",
        f'Name("{m[1]}")',
        "Supertypes(add: [Legendary])",
        "CardTypes(types: [Artifact])",
        'Subtypes(types: ["Equipment"])',
        f"Gain({listing(has)})",
    ]
    return [f"May(then: [Lasting(what: This, does: {listing(does)}, until: Forever)])"]


# ---- Everybody ----


@rule(
    r"each player mills (X|\w+) cards\. For each creature card put into a graveyard this way, you (create an? [^.\"]+? token)"
)
def risen(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[1])
    made = t.clause(m[2])
    if len(made) != 1 or not made[0].startswith("Create(token: New("):
        raise Refused(m[0])
    dead = 'Count(Those(Slot("milled"), [In(Graveyard), Type(Creature)]))'
    return [
        f'Mill(who: Players, count: {n}, slot: "milled")',
        made[0].replace("Create(", f"Create(count: {dead}, ", 1),
    ]


@rule(
    r"each player shuffles the cards from their hand into their library, then draws that many cards"
)
def winds_of_change(t: Text, m: re.Match[str]) -> list[str]:
    """How many each of them had is counted before anybody draws."""
    held = f"HandSize({THEY})"
    return [
        f'ForEach(what: Players, slot: "they", do: [Remember(slot: "held", value: {held}), '
        f"Move(what: All([In(Hand), OwnedBy({THEY})]), to: Library), Shuffle(who: {THEY}), "
        f'Draw(who: {THEY}, count: Stored("held"))])'
    ]


@rule(
    r"untap all creatures you control and all creatures target opponent controls\. You and that opponent each gain control of "
    r"all creatures the other controls until end of turn\. Those creatures gain haste until end of turn"
)
def reins(t: Text, m: re.Match[str]) -> list[str]:
    they = t.target("target opponent")
    return [
        'Note(what: All([Type(Creature), ControlledBy(You)]), slot: "yours")',
        f'Note(what: All([Type(Creature), ControlledBy({they})]), slot: "theirs")',
        'Untap(Each([Slot("yours"), Slot("theirs")]))',
        'Lasting(what: Slot("theirs"), does: [Control(You)])',
        f'Lasting(what: Slot("yours"), does: [Control({they})])',
        'Lasting(what: Each([Slot("yours"), Slot("theirs")]), does: [Gain([Keyword(Haste)])])',
    ]


@rule(
    r"each opponent sacrifices a creature of their choice\. If you have the city's blessing, instead each opponent sacrifices half "
    r"the creatures they control of their choice, rounded up"
)
def hunger(t: Text, m: re.Match[str]) -> list[str]:
    """All choose before anything is sacrificed. [CR 101.4]"""
    theirs = f"[Type(Creature), ControlledBy({THEY})]"
    half = f"Half(of: Count(All({theirs})), up: true)"
    pick = f'Choose(who: {THEY}, from: {theirs}, min: {half}, max: {half}, slot: "one")'
    note = f'Note(what: Each([Slot("those"), {ONE}]), slot: "those")'
    usual = t.clause("each opponent sacrifices a creature of their choice")
    more_ = [
        f'ForEach(what: Opponents, slot: "they", do: [{pick}, {note}])',
        f'Sacrifice(who: Opponents, what: [Among(Slot("those"))], {EVERY})',
    ]
    cond = t.condition("you have the city's blessing")
    return [f"If(cond: {cond}, then: {listing(more_)}, or_else: {listing(usual)})"]


@rule(
    r"each opponent who lost life this turn sacrifices a creature with the greatest power among creatures they control"
)
def strongest_of_theirs(t: Text, m: re.Match[str]) -> list[str]:
    (plain,) = t.clause(
        "each opponent who lost life this turn sacrifices a creature of their choice"
    )
    n = re.fullmatch(r"Sacrifice\(who: (.+), what: \[Type\(Creature\)\]\)", plain)
    if not n:
        raise Refused(m[0])
    theirs = f"Type(Creature), ControlledBy({THEY})"
    pick = f'Choose(who: {THEY}, from: [{theirs}, Power(Ge, Highest(Power, All([{theirs}])))], slot: "one")'
    note = f'Note(what: Each([Slot("those"), {ONE}]), slot: "those")'
    return [
        f'ForEach(what: {n[1]}, slot: "they", do: [{pick}, {note}])',
        f'Sacrifice(who: Opponents, what: [Among(Slot("those"))], {EVERY})',
    ]


@rule(
    r"target opponent chooses a permanent they control and returns it to its owner's hand\. Then they shuffle each nonland "
    r"permanent they control into its owner's library"
)
def all_but_one(t: Text, m: re.Match[str]) -> list[str]:
    who = t.target("target opponent")
    return [
        f'Choose(who: {who}, from: [ControlledBy({who})], slot: "one")',
        f"Move(what: {ONE}, to: Hand)",
        f'Note(what: All([Not(Type(Land)), ControlledBy({who})]), slot: "all")',
        'Note(what: Owner(Slot("all")), slot: "whose")',
        'Move(what: Slot("all"), to: Library)',
        f'Shuffle(who: Each([{who}, Slot("whose")]))',
    ]


@rule(
    rf"(any number of target opponents each draw a card)\. Put an? ({COUNTERS}) counter on ~, then put an? \2 counter on it for each "
    r"card drawn this way"
)
def brewed(t: Text, m: re.Match[str]) -> list[str]:
    (draw,) = t.clause(m[1])
    if draw == 'ForEach(what: Target(0), slot: "it", do: [Draw(who: Slot("it"))])':
        draw = "Draw(who: Target(0))"
    if not draw.startswith("Draw(") or "slot" in draw:
        raise Refused(m[0])
    return [
        f'{draw[:-1]}, slot: "drawn")',
        f'PutCounters(kind: "{m[2]}", on: This)',
        f'PutCounters(kind: "{m[2]}", count: Count(Slot("drawn")), on: This)',
    ]


# ---- Numbers ----


@rule(
    r"target opponent loses life equal to the difference between that creature's power and its toughness"
)
def lopsided(t: Text, m: re.Match[str]) -> list[str]:
    """The greater less the smaller. [CR 107.1b]"""
    if t.it != "Triggering" or t.together or t.targets:
        raise Refused(m[0])
    who = t.target("target opponent")
    p, n = "Power(Triggering)", "Toughness(Triggering)"

    def loses(a: str, b: str) -> str:
        return f"LoseLife(who: {who}, amount: Sum([{a}, Times(-1, {b})]))"

    return [f"If(cond: Compare({p}, Gt, {n}), then: [{loses(p, n)}], or_else: [{loses(n, p)}])"]


@rule(r"up to one hundred (target creatures each get [^.\"]+)")
def a_hundred(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(f"up to ten {m[1]}")
    if len(t.targets) != 1 or t.targets[0].count("max: N(10)") != 1:
        raise Refused(m[0])
    t.targets[0] = t.targets[0].replace("max: N(10)", "max: N(100)")
    return found


@rule(r"sacrifice (X|\w+) lands\. For each land sacrificed this way, draw a card")
def lands_for_cards(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[1])
    return [
        f'Sacrifice(who: You, what: [Type(Land)], count: {n}, slot: "given")',
        'Draw(who: You, count: Count(Slot("given")))',
    ]


@more("condition", r"at least (\w+) colorless mana was spent to cast (?:this spell|it|~)")
def colorless_spent(t: Text, m: re.Match[str]) -> str:
    if not t.spell:
        raise Refused(m[0])
    return f"Compare(ManaSpent(Colorless), Ge, {number(m[1])})"


# ---- What can't be a target ----


@rule(
    r"(target creature|~|it) can't be the target of spells or abilities your opponents control this turn"
)
def not_theirs_to_target(t: Text, m: re.Match[str]) -> list[str]:
    """Like hexproof, but nothing that it has, so it can't lose it. [CR 113.11]"""
    who = t.thing(m[1])
    return [f"Rules(rules: [Cant(what: BeTargeted(what: [Among({who})], of: Opponents))])"]
