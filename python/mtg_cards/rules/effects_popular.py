"""Sentences of cards that are played a lot, and of the few others that say the same: what an opponent may let
you do, half of a creature, creatures that fight one of those each, and what somebody has the most of."""

from __future__ import annotations

import re

from ..parse import Refused, Text, listing, rule

THEY = 'Slot("they")'


def sentence(text: str) -> str:
    """What came after "If they don't, ", as sentences of its own."""
    return f"{text[0].upper()}{text[1:].removesuffix('.')}."


# ---- What they may let you do ----


@rule(
    r"(target opponent|that player|an opponent|any opponent) may have you ((?:draw|create|put|gain|search|return)\b[^.\"]*)"
    r"\. If (?:that player|the player|they|no one) (?:doesn't|does), ((?s:.+))"
)
def they_may_let_you(t: Text, m: re.Match[str]) -> list[str]:
    """What isn't let to happen decides about everything after it."""
    if (
        m[1] in ("an opponent", "any opponent")
        or "If no one" in m[0]
        or " does, " in m[0][len(m[2]) : m.start(3)]
    ):
        raise Refused(m[0])
    who = t.player(m[1])
    out = []
    if who.startswith("Target("):
        out.append(f'Note(what: {who}, slot: "they")')
        who = THEY
    state = t.copy()
    state.subject = None  # It is you who does it, and not that opponent.
    then = state.clause(m[2])
    other = t.copy()
    other.that_player = who
    or_else = other.effects(sentence(m[3]), new=False)
    if len(state.targets) != len(t.targets) or len(other.targets) != len(t.targets):
        raise Refused("a target that depends on what they choose")
    t.unclear = True
    return [*out, f"May(who: {who}, then: {listing(then)}, or_else: {listing(or_else)})"]


@rule(r"they may (tap that permanent|sacrifice it|pay (?:\{\w\})+)\. If they don't, ([^\"]+)")
def they_may_or(t: Text, m: re.Match[str]) -> list[str]:
    """ "Whenever an artifact an opponent controls enters, they may tap that permanent"."""
    who = t.that_player
    if m[1] != "tap that permanent" or t.it != "Triggering" or t.together or t.targets:
        raise Refused(m[0])
    who = who or "Controller(Triggering)"
    state = t.copy()
    or_else = state.effects(sentence(m[2]), new=False)
    if state.targets:
        raise Refused(m[0])
    # Whoever can't tap it, because it is tapped or gone, doesn't.
    can = "Is(Triggering, [In(Battlefield), Untapped])"
    return [
        f"If(cond: {can}, then: [May(who: {who}, then: [Tap(Triggering)], or_else: {listing(or_else)})], "
        f"or_else: {listing(or_else)})"
    ]


@rule(r"its controller may draw a card if its power is greater than each other creature's power")
def the_strongest(t: Text, m: re.Match[str]) -> list[str]:
    it = t.thing("it")
    if it != "Triggering":
        raise Refused(m[0])
    others = "[Type(Creature), Not(Among(Triggering))]"
    cond = f"AnyOf([Not(Exists({others})), Compare(Power(Triggering), Gt, Highest(Power, All({others})))])"
    who = "Controller(Triggering)"
    return [f"If(cond: {cond}, then: [May(who: {who}, then: [Draw(who: {who})])])"]


@rule(
    r"(?:you )?mill (?:(X|\w+) cards)(?:, then |, where X is ([^,.]+), and )(~ deals damage to that player|that player loses life) "
    r"equal to the total mana value of those cards"
)
def milled_hurts(t: Text, m: re.Match[str]) -> list[str]:
    if not t.that_player or (m[1] == "X") != bool(m[2]):
        raise Refused(m[0])
    n = t.value(m[2]) if m[2] else t.amount(m[1])
    slot = t.new_slot()
    much = f'ManaValue(Slot("{slot}"))'
    hurt = f"Damage(to: {t.that_player}, amount: {much})"
    if "loses" in m[3]:
        hurt = f"LoseLife(who: {t.that_player}, amount: {much})"
    return [f'Mill(who: You, count: {n}, slot: "{slot}")', hurt]


# ---- If you don't cast it ----


@rule(
    r"exile the top card of your library\. You may (cast|play) (?:that card|it)\. If you don't, ([^.\"]+)"
)
def cast_it_or(t: Text, m: re.Match[str]) -> list[str]:
    """You cast it now, for what it costs, or not at all. [CR 608.2g]"""
    slot = t.new_slot()
    it = f'Slot("{slot}")'
    state = t.copy()
    or_else = state.clause(m[2])
    if len(state.targets) != len(t.targets):
        raise Refused(m[0])
    t.unclear = True
    play = ", play: true" if m[1] == "play" else ""
    # Without a card there, nothing is cast either.
    return [
        f'Move(what: Top(of: You), to: Exile, slot: "{slot}")',
        f"CastPaying(what: {it}{play})",
        f"If(cond: Compare(Count(Those({it}, [In(Exile)])), Ge, Count({it})), then: {listing(or_else)})",
    ]


# ---- Halves ----


@rule(
    r"destroy target creature\. If that creature dies this way, its controller creates two tokens that are copies of that "
    r"creature, except their power is half that creature's power and their toughness is half that creature's toughness\. "
    r"Round up each time"
)
def in_half(t: Text, m: re.Match[str]) -> list[str]:
    """It is copied as it was, and so are its power and toughness. [CR 608.2h, 707.2]"""
    dead = 'Slot("dead")'
    half = "Half(of: {}, up: true)"
    size = f"Base(power: {half.format(f'Power({dead})')}, toughness: {half.format(f'Toughness({dead})')})"
    does = t.clause("destroy target creature")
    return [
        'Note(what: Target(0), slot: "dead")',
        *does,
        f"If(cond: Is(Now({dead}), [In(Graveyard)]), then: [Create(who: Controller({dead}), count: N(2), "
        f"token: CopyOf(of: {dead}, except: [Is([{size}])]))])",
    ]


@rule(
    r"target player draws cards equal to half the number of cards in their library and loses half their life\. Round up each time"
)
def into_the_abyss(t: Text, m: re.Match[str]) -> list[str]:
    who = t.target("target player")
    return [
        f"Draw(who: {who}, count: Half(of: CardsIn(Library, {who}), up: true))",
        f"LoseLife(who: {who}, amount: Half(of: Life({who}), up: true))",
    ]


# ---- One of those each ----


@rule(
    r"for each creature (your opponents control|target player controls), (create a [^.\"]+? token)\. "
    r"Each of those tokens fights a different one of those creatures"
)
def each_fights_one(t: Text, m: re.Match[str]) -> list[str]:
    """If there are more tokens than those, some don't fight. [CR 701.14]"""
    if "target" in m[1]:
        raise Refused(m[0])
    foes = "[Type(Creature), ControlledBy(Opponents)]"
    (made,) = t.clause(m[2])
    if not made.startswith("Create(token: ") or not made.endswith(")"):
        raise Refused(m[2])
    made = made.replace("Create(", 'Create(count: Count(Slot("foes")), slot: "fighters", ', 1)
    note = 'Note(what: Each([Slot("fought"), Slot("fighter")]), slot: "fought")'
    return [
        f'Note(what: All({foes}), slot: "foes")',
        made,
        'ForEach(what: Slot("foes"), slot: "foe", do: [Choose(from: [Among(Slot("fighters")), '
        f'Not(Among(Slot("fought")))], slot: "fighter"), Fight(Slot("fighter"), Slot("foe")), {note}])',
    ]


# ---- Who has the most ----


@rule(r"choose a player with the (most|least) life or tied for \1 life")
def most_life(t: Text, m: re.Match[str]) -> list[str]:
    n = 'Most(of: Players, each: Life(Slot("it")))'
    if m[1] == "least":
        n = 'Times(-1, Most(of: Players, each: Times(-1, Life(Slot("it")))))'
    t.that_player = THEY
    return [f'Choose(from: [Player, Life(Eq, {n})], slot: "they")']


@rule(
    r"([Tt]arget creature(?: you control)?|[Ii]t) can't be blocked by creatures (of that color|that player controls) this turn"
)
def not_by_those(t: Text, m: re.Match[str]) -> list[str]:
    """What was chosen before: a color, or a player."""
    if m[2] == "of that color":
        if "color" not in t.chose:
            raise Refused(m[0])
        by = 'Chosen("color")'
    else:
        if not t.that_player or t.that_player.startswith("Target("):
            raise Refused(m[0])
        by = f"ControlledBy({t.that_player})"
    who = t.thing(m[1][0].lower() + m[1][1:])
    return [
        f"Rules(rules: [Cant(what: Block(what: [Type(Creature), {by}], whom: [Among({who})]))])"
    ]


@rule(r"that player (draws (?:a card|\w+ cards)) and gains control of ~\. Untap it")
def goes_to_attacker(t: Text, m: re.Match[str]) -> list[str]:
    """Whoever attacked you: all of those creatures are the active player's. [CR 506.2]"""
    if not re.match(r"Unblocked\(what: \[.*ControlledBy\(Opponents\)", t.when):
        raise Refused(m[0])
    who = "Controller(Triggering)"
    state = t.copy()
    state.that_player = who
    draws = state.clause(f"that player {m[1]}")
    return [*draws, f"Lasting(what: This, does: [Control({who})], until: Forever)", "Untap(This)"]


# ---- Said in another order ----


@rule(
    r"((?:.+ )?target [^.\"]+? becomes an? [^.\"]*\"[^\"]+\") and loses all other card types and abilities"
)
def only_that(t: Text, m: re.Match[str]) -> list[str]:
    """What becomes an artifact is nothing else, unless that is said. [CR 205.1a]"""
    if "in addition" in m[1] or "still" in m[1]:
        raise Refused(m[0])
    return t.clause(f"{m[1]} and loses all other abilities")


@rule(
    r"copy (target [^.\"]+? spell), then return it to its owner's hand\. You may choose new targets for the copy"
)
def copy_and_return(t: Text, m: re.Match[str]) -> list[str]:
    """The copy is made with its new targets at once. [CR 707.10c]"""
    return [
        *t.clause(f"copy {m[1]}. You may choose new targets for the copy"),
        "Move(what: Target(0), to: Hand)",
    ]


@rule(r"return to your hand (target [^.\"]+? cards?) in your graveyard with lesser mana value")
def lesser_one(t: Text, m: re.Match[str]) -> list[str]:
    either = t.it is None and re.match(r"AnyOf\(\[Moves\(.*Moves\(", t.when)
    if not (t.it == "Triggering" or either) or t.together:
        raise Refused(m[0])
    out = t.clause(f"return {m[1]} from your graveyard to your hand")
    if len(t.targets) != 1 or not t.targets[0].startswith("(what: ["):
        raise Refused(m[0])
    t.targets[0] = t.targets[0].replace(
        "(what: [", "(what: [ManaValue(Lt, ManaValue(Triggering)), ", 1
    )
    return out


@rule(
    r"shuffle your library, then exile the top card\. (Until end of turn, you may (?:play|cast) that card[^.\"]*)"
)
def shuffle_and_play(t: Text, m: re.Match[str]) -> list[str]:
    return ["Shuffle()", *t.effects(f"exile the top card of your library. {m[1]}.", new=False)]


@rule(r"after this main phase, there are two additional combat phases")
def two_more_combats(t: Text, m: re.Match[str]) -> list[str]:
    """One directly after the other, without a main phase between them. [CR 500.8]"""
    return ["Extra(what: [Combat], count: N(2))"]
