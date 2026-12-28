"""More wordings that few cards share: the greatest of theirs, what else happens to a target, cards from
outside the game, and what can be done only for a time."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    Refused,
    Text,
    listing,
    more,
    number,
    one_of,
    rule,
)

from .library import kind_of, known, remember

STATS = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}


def only_target(t: Text) -> str:
    """ "It", where only one thing has been targeted and nothing else could be meant."""
    if len(t.targets) != 1 or t.players[0] or "max" in t.targets[0]:
        raise Refused("which one is 'it'")
    return "Target(0)"


# ---- The greatest of theirs ----


def greatest(t: Text, what: str, stat: str, among: str, whose: str) -> list[str]:
    like = t.filters(what)
    all_ = listing([*t.filters(among), f"ControlledBy({whose})"])
    return [
        *like,
        f"ControlledBy({whose})",
        f"{STATS[stat]}(Eq, Highest({STATS[stat]}, All({all_})))",
    ]


@rule(
    r"(exile|destroy|return) an? ([a-z ]+?) with the greatest (power|toughness|mana value) among ([a-z ]+?) "
    r"(target (?:opponent|player)) controls( to its owner's hand)?"
)
def greatest_of_target(t: Text, m: re.Match[str]) -> list[str]:
    """Which of those with as much is chosen as this resolves. [CR 608.2d]"""
    if (m[1] == "return") != bool(m[6]):
        raise Refused(m[0])
    who, slot = t.target(m[5]), t.new_slot()
    like = greatest(t, m[2], m[3], m[4], who)
    done = {"exile": "Move(what: {}, to: Exile)", "destroy": "Destroy({})"}
    does = done.get(m[1], "Move(what: {}, to: Hand)").format(f'Slot("{slot}")')
    return [f'Choose(from: {listing(like)}, slot: "{slot}")', does]


@rule(
    r"(target player|target opponent) sacrifices an? ([a-z ]+?) with the greatest (power|toughness|mana "
    r"value) among ([a-z ]+?) they control\. You gain life equal to its (power|toughness|mana value)"
)
def greatest_given_up(t: Text, m: re.Match[str]) -> list[str]:
    who, slot = t.target(m[1]), t.new_slot()
    like = greatest(t, m[2], m[3], m[4], who)
    return [
        f'Sacrifice(who: {who}, what: {listing(like)}, slot: "{slot}")',
        f'GainLife(who: You, amount: {STATS[m[5]]}(Slot("{slot}")))',
    ]


# ---- What else happens to a target ----


@rule(
    r"((?:mill a card\. )?(?:P|p)ut [^.]* counters? on target [^.]+)\. It gains ([a-z ]+) until end of turn"
)
def grows_and_gains(t: Text, m: re.Match[str]) -> list[str]:
    """ "It" is what was targeted, not a card that was milled."""
    if t.when.startswith("Moves(what: [This]") and "•" not in t.cards.about:
        raise Refused("which one is 'it'")
    out = t.effects(m[1] + ".")
    t.seen, t.unclear = None, False
    it = only_target(t)
    gain = t.effects(f"That creature gains {m[2]} until end of turn.")
    if any(f"what: {it}" not in g for g in gain if g.startswith("Lasting(")):
        raise Refused(m[0])
    return [*out, *gain]


@rule(
    r"(put [^.]*? counters? on target [^.]+)\. (?:Then )?if (?:that creature|it) is (an? [^.]+?), double the "
    r"number of ([+-]\d/[+-]\d|[a-z]+) counters on it"
)
def grows_and_doubles(t: Text, m: re.Match[str]) -> list[str]:
    out = t.effects(m[1] + ".")
    like, it = t.filters(re.sub("^an? ", "", m[2])), only_target(t)
    return [
        *out,
        f'If(cond: Is({it}, {listing(like)}), then: [DoubleCounters(on: {it}, kind: Some("{m[3]}"))])',
    ]


@rule(r"its activated abilities can't be activated for as long as it remains tapped")
def unused_while_tapped(t: Text, m: re.Match[str]) -> list[str]:
    it = only_target(t)
    return [
        f"Rules(rules: [Cant(what: Use(Abilities(of: [Among({it})], mana: true)))], "
        f"until: While(Is({it}, [Tapped])))"
    ]


@rule(
    r"prevent all damage that would be dealt by ((?:up to one )?target [^.]+?) for as long as ~ remains on "
    r"the battlefield"
)
def harmless(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    what = t.target(m[1])
    return [
        f"Rules(rules: [Replace(would: Damage(by: [Among({what})]), does: [Prevent(None)])], "
        "until: While(Exists([This])))"
    ]


@rule(r"((?:any number of|up to \w+) target [^.]+?) have base power and toughness (\d+)/(\d+)")
def have_base(t: Text, m: re.Match[str]) -> list[str]:
    """Without a duration it is for good. [CR 611.2a]"""
    what = t.target(m[1])
    does = f"Base(power: N({m[2]}), toughness: N({m[3]}))"
    return [f"Lasting(what: {what}, does: [{does}], until: Forever)"]


@rule(r"(it|~) and ((?:up to one )?(?:other |another )?target [^.]+?) phase out")
def both_phase_out(t: Text, m: re.Match[str]) -> list[str]:
    if m[1] == "it" and t.it != "This" or t.targets:
        raise Refused(m[0])
    return [f"Phase(out: Each([This, {t.target(m[2])}]))"]


@rule(r"all ((?!other)[a-z ]+) phase out")
def all_phase_out(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Phase(out: All({listing(t.filters(m[1]))}))"]


@rule(
    r"~ and ((?:up to one )?(?:other|another) target [^.]+?) each (gets? [^.]+?|gains? [^.]+?) until end of turn"
)
def this_and_target(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or re.search(r"\bX\b|\bfor each\b|\bequal\b", m[2]):
        raise Refused(m[0])
    out = t.effects(f"{m[1][:1].upper()}{m[1][1:]} {m[2]} until end of turn.")
    if len(out) != 1 or not out[0].startswith("Lasting(what: Target(0), "):
        raise Refused(m[0])
    return [out[0].replace("what: Target(0)", "what: Each([This, Target(0)])", 1)]


@rule(
    r"(?:~|it) deals (\d+) damage to (another target [^.]+?|target [^.]+?) and (\d+) damage to "
    r"((?:up to one )?target creature)"
)
def two_hits(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or m[0].startswith("it ") and t.it != "This":
        raise Refused(m[0])
    refs = []
    for said in (m[2], m[4]):
        if said == "another target battle or opponent":
            t.targets.append("(what: [OneOf([AllOf([Type(Battle), Other]), Opponent])])")
            t.players.append(True)
        else:
            t.target(said)
        refs.append(f"Target({len(t.targets) - 1})")
    return [f"Damage(to: {to}, amount: N({n}))" for to, n in zip(refs, (m[1], m[3]), strict=True)]


@rule(
    r"(?:~|it) deals (\d+) damage to each of up to one target creature, up to one target player, and/or up to "
    r"one target planeswalker"
)
def one_of_each_kind(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or m[0].startswith("it ") and t.it != "This":
        raise Refused(m[0])
    for what in ("Type(Creature)", "Player", "Type(Planeswalker)"):
        t.targets.append(f"(what: [{what}], min: N(0))")
        t.players.append(what == "Player")
    return [f"Damage(to: Each([Target(0), Target(1), Target(2)]), amount: N({m[1]}))"]


@rule(
    r"(~ deals \d+ damage to any target|~ deals \d+ damage to target creature[^.]*)\. (?:A creature|If a creature "
    r"is) dealt damage this way(?:,? it)? can't block this turn"
)
def hit_cant_block(t: Text, m: re.Match[str]) -> list[str]:
    """Only if it was dealt damage, which may have been prevented."""
    out = t.effects(m[1] + ".")
    slot = t.new_slot()
    if len(out) != 1 or not out[0].startswith("Damage(") or "dealt:" in out[0]:
        raise Refused(m[0])
    return [
        out[0][:-1] + f', dealt: Some("{slot}"))',
        f'Rules(rules: [Cant(what: Block(what: [Among(Slot("{slot}")), Type(Creature)]))])',
    ]


@rule(
    r"you may destroy (target [^.]+)\. If that (?:artifact|creature|land|enchantment|permanent) is put into a "
    r"graveyard this way, ~ deals (\d+) damage to that \w+'s controller"
)
def broken_and_hurt(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    what = t.target(m[1])
    hurt = f"Damage(to: Controller({what}), amount: N({m[2]}))"
    there = f"Is(Now({what}), [In(Graveyard)])"
    return [f"May(then: [Destroy({what}), If(cond: {there}, then: [{hurt}])])"]


@rule(r"(target creature[^.]*?) attacks or blocks this turn if able")
def attacks_or_blocks(t: Text, m: re.Match[str]) -> list[str]:
    what = t.target(m[1])
    return [
        f"Rules(rules: [Must(what: Attack(what: [Among({what})])), Must(what: Block(what: [Among({what})]))])"
    ]


@rule(
    r"attacking creatures you control get \+(\d+)/\+0 until end of turn for each other attacking creature"
)
def for_each_beside(t: Text, m: re.Match[str]) -> list[str]:
    """Each of them attacks too, so that all but one are others."""
    others = "Sum([Count(All([Type(Creature), Attacking])), N(-1)])"
    power = others if m[1] == "1" else f"Times({m[1]}, {others})"
    return [
        "Lasting(what: All([Type(Creature), Attacking, ControlledBy(You)]), "
        f"does: [Boost(power: {power}, toughness: N(0))])"
    ]


@rule(
    r"for each player, destroy up to one target creature that player controls\. If a creature you controlled was "
    r"destroyed this way, (.+)"
)
def one_of_each_player(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    slot = t.new_slot()
    t.targets.append("(what: [Type(Creature)], min: N(0), each: Players)")
    t.players.append(False)
    here = f'Those(Slot("{slot}"), [Not(Among(All([Among(Slot("{slot}"))])))])'
    u = Text(t.cards, it="This", slots=t.slots)
    then = listing(u.effects(m[1][:1].upper() + m[1][1:] + "."))
    if u.targets:
        raise Refused(m[1])
    t.slots = u.slots
    return [
        f'Note(what: Those(Target(0), [ControlledBy(You)]), slot: "{slot}")',
        "Destroy(Target(0))",
        f"If(cond: Compare(Count({here}), Ge, N(1)), then: {then})",
    ]


# ---- This and what it does ----


@rule(
    r"if (~'s (?:power|toughness) is [^.]+?|~ has [^.]+? counters? on it|~ has no [^.]+? counters on it), (convert|transform) it"
)
def converts_if(t: Text, m: re.Match[str]) -> list[str]:
    if t.moved and t.it == "This" or t.this_left:
        raise Refused(m[0])
    return [f"If(cond: {t.condition(m[1])}, then: [Transform(This)])"]


@rule(r"put (an?|\w+) (\+1/\+1|[a-z]+) counters? on ~ and (?:convert|transform) it")
def grows_and_converts(t: Text, m: re.Match[str]) -> list[str]:
    if t.this_left:
        raise Refused(m[0])
    n = t.amount(m[1])
    return [f'PutCounters(kind: "{m[2]}", count: {n}, on: This)', "Transform(This)"]


@rule(
    r"(attacking creatures you control gain [a-z ]+ until end of turn)\. If those creatures have total power "
    r"(\d+) or greater, (?:convert|transform) ~"
)
def strong_enough(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    out = t.effects(m[1] + ".")
    return [
        f'Note(what: All([Type(Creature), Attacking, ControlledBy(You)]), slot: "{slot}")',
        *out,
        f'If(cond: Compare(Power(Slot("{slot}")), Ge, N({m[2]})), then: [Transform(This)])',
    ]


@rule(r"create a (tapped and attacking )?token that's a copy of it")
def copy_of_this(t: Text, m: re.Match[str]) -> list[str]:
    if t.it != "This" or t.targets or t.unclear or t.seen or t.made or t.moved or t.this_left:
        raise Refused(m[0])
    how = ", tapped: true, combat: Some(Attacking())" if m[1] else ""
    t.made = "one"
    return [f'Create(token: CopyOf(of: This){how}, slot: "made")']


@rule(r"add ((?:\{[WUBRGC]\})+) at the beginning of your next main phase this turn")
def mana_later(t: Text, m: re.Match[str]) -> list[str]:
    """A combat phase can come before the first main phase, which is a precombat one. [CR 505.1a]"""
    if not t.when.startswith("Attacks("):
        raise Refused(m[0])
    [add] = t.effects(f"Add {m[1]}.")
    when = ", ".join(f"Step(step: {x}, whose: You)" for x in ("PrecombatMain", "PostcombatMain"))
    return [
        f"Delayed(this_turn: true, next: true, ability: (when: AnyOf([{when}]), body: (effects: [{add}])))"
    ]


@rule(
    r"the next (instant) spell and the next (sorcery) spell you cast this turn each have ([a-z]+)"
)
def next_two(t: Text, m: re.Match[str]) -> list[str]:
    return [
        f"NextSpell(what: [Type({k.title()})], does: [Gain([Keyword({m[3].title()})])])"
        for k in (m[1], m[2])
    ]


@rule(r"other spells you control can't be countered this turn")
def others_stay(t: Text, m: re.Match[str]) -> list[str]:
    return ["Rules(rules: [Cant(what: BeCountered([Spell, Other, ControlledBy(You)]))])"]


@rule(
    r"you may activate the loyalty abilities of (planeswalkers you control) twice this turn rather than only once"
)
def loyal_twice(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Rules(rules: [LoyaltyTwice({listing(t.filters(m[1]))})])"]


# ---- Cards ----


@rule(
    r"search your library for an? (.+? card) and/or an? (.+? card), reveal them, put them into your hand, then shuffle"
)
def one_and_or_other(t: Text, m: re.Match[str]) -> list[str]:
    kinds = ", ".join(listing(kind_of(t, k)) for k in (m[1], m[2]))
    slot = t.new_slot()
    either = one_of([_all(kind_of(t, k)) for k in (m[1], m[2])])
    return [
        f"Search(what: [{either}], max: N(2), reveal: true, together: [OneEach([{kinds}])], "
        f'slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Hand)',
        "Shuffle()",
    ]


def _all(filters: list[str]) -> str:
    return filters[0] if len(filters) == 1 else f"AllOf({listing(filters)})"


@rule(
    r"if it's (an? .+?) card(?: with mana value (\d+) or less)?, put it into your hand\. Otherwise, you may put "
    r"it into your graveyard"
)
def hand_or_grave(t: Text, m: re.Match[str]) -> list[str]:
    cards = known(t, "that card")
    if not cards or cards.many or cards.zone != "Library":
        raise Refused(m[0])
    like = kind_of(t, re.sub("^an? ", "", m[1]) + " card")
    if m[2]:
        like.append(f"ManaValue(Le, N({m[2]}))")
    move = f"Move(what: {cards.ref}, to: "
    remember(t, pile=None, one=None, chosen=False)
    return [
        f"If(cond: Is({cards.ref}, {listing(like)}), then: [{move}Hand)], "
        f"or_else: [May(then: [{move}Graveyard)])])"
    ]


@rule(r"you may put (an?|up to \w+) (cards?) you own from outside the game on top of your library")
@rule(r"shuffle (an?|up to \w+) (cards?) you own from outside the game into your library")
def from_outside(t: Text, m: re.Match[str]) -> list[str]:
    n = "N(1)" if m[1] in ("a", "an") else number(m[1].removeprefix("up to "))
    if "shuffle" not in m[0] and n != "N(1)":
        raise Refused(m[0])
    least = "min: N(0), " if "may" in m[0] or "up to" in m[1] else ""
    slot = t.new_slot()
    return [
        f'Choose(from: [In(Outside), OwnedBy(You)], {least}max: {n}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Library)',
        *(["Shuffle()"] if "shuffle" in m[0] else []),
    ]


@rule(
    r"choose (\w+) cards in each graveyard\. Their owners shuffle those cards into their libraries"
)
def some_of_each(t: Text, m: re.Match[str]) -> list[str]:
    each, one, all_, n = t.new_slot(), t.new_slot(), t.new_slot(), number(m[1])
    return [
        f'ForEach(what: Players, slot: "{each}", do: [Choose(from: [In(Graveyard), '
        f'OwnedBy(Slot("{each}"))], min: {n}, max: {n}, slot: "{one}"), '
        f'Note(what: Each([Slot("{all_}"), Slot("{one}")]), slot: "{all_}")])',
        f'Move(what: Slot("{all_}"), to: Library)',
        f'Shuffle(who: Owner(Slot("{all_}")))',
    ]


@rule(
    r"(target player|target opponent) reveals (\w+) cards at random from their hand, then discards each "
    r"(nonland|creature|land|noncreature) card revealed this way"
)
def random_discard(t: Text, m: re.Match[str]) -> list[str]:
    who, slot, n = t.target(m[1]), t.new_slot(), number(m[2])
    like = listing(kind_of(t, m[3] + " card"))
    return [
        f"Choose(from: [In(Hand), OwnedBy({who})], min: {n}, max: {n}, random: true, "
        f'slot: "{slot}")',
        f'Reveal(what: Slot("{slot}"))',
        f'Discard(who: {who}, these: Those(Slot("{slot}"), {like}))',
    ]


@rule(r"put all exiled cards you own with ([a-z]+) counters on them into your hand")
def marked_cards(t: Text, m: re.Match[str]) -> list[str]:
    return [f'Move(what: All([In(Exile), OwnedBy(You), HasCounter("{m[1]}")]), to: Hand)']


@rule(r"discard any number of cards, then investigate twice for each card discarded this way")
def twice_for_each(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Choose(from: [In(Hand), OwnedBy(You)], min: N(0), max: N(999), slot: "{slot}")',
        f'Discard(who: You, these: Slot("{slot}"), slot: "{slot} gone")',
        f'Act(act: Investigate, count: Times(2, Count(Slot("{slot} gone"))))',
    ]


@rule(r"you may put that card from a graveyard onto the battlefield under your control")
def their_loss(t: Text, m: re.Match[str]) -> list[str]:
    """What was sacrificed or discarded, wherever it went from there, if that was a graveyard."""
    if not re.search(r"\b(?:Sacrifices|Discards)\(", t.when) or t.together or t.targets:
        raise Refused(m[0])
    there = "Those(Now(Triggering), [In(Graveyard)])"
    return [f"May(then: [Move(what: {there}, to: Battlefield, under: You)])"]


@rule(
    r"(put [^.]*? counters? on it) if you control (an? [^.]+?) other than (?:that creature|it) or ~"
)
def if_you_have_another(t: Text, m: re.Match[str]) -> list[str]:
    it, like = only_target(t), t.filters(re.sub("^an? ", "", m[2]))
    out = t.effects(m[1].replace(" on it", " on that creature") + ".")
    cond = f"Exists({listing([*like, 'ControlledBy(You)', 'Other', f'Not(Among({it}))'])})"
    return [f"If(cond: {cond}, then: {listing(out)})"]


# ---- What else is there ----


@more(
    "static",
    r"If one or more tokens would be created under your control, those tokens plus an? (\w+) token are created instead\.",
)
def one_more_token(p: object, m: re.Match[str]) -> list[str]:
    if m[1] not in ("Clue", "Food", "Treasure", "Blood", "Map"):
        raise Refused(m[1])
    return [
        "Replace(would: CreateTokens(who: You), "
        f"does: [AndTokens(count: N(1), token: Named({m[1]}))])"
    ]


@more("value", r"(?:the )?mana value of the exiled card used to craft (?:it|~)")
def of_the_material(t: Text, m: re.Match[str]) -> str:
    return "ManaValue(CraftedWith)"


@more("filters", r"((?:[a-z]+, )*[a-z]+),? or token")
def or_a_token(t: Text, m: re.Match[str]) -> list[str]:
    kinds = [f for k in m[1].split(", ") for f in t.filters(k)]
    if len(kinds) != len(m[1].split(", ")):
        raise Refused(m[0])
    return [one_of([*kinds, "Token"])]


@more("condition", r"(you control [^.]+?) and haven't begun an extra turn this game")
def no_extra_yet(t: Text, m: re.Match[str]) -> str:
    return f"AllOf([{t.condition(m[1])}, Compare(SoFar(You, ExtraTurns), Eq, N(0))])"


@more("event", r"a spell you control deals damage")
def spell_hits(t: Text, m: re.Match[str]) -> str:
    """Once for all that it is dealt to at the same time. [CR 603.2c]"""
    t.together = True
    return "Damage(source: [Spell, ControlledBy(You)])"


# ---- Conspiracies ----


def of_agenda(t: Text, which: str = "name") -> str:
    """The name that was chosen in secret. [CR 702.106]"""
    if not re.search(r"[Hh]idden agenda|[Dd]ouble agenda", t.cards.about):
        raise Refused("which name")
    return f'Chosen("{which}")'


@more("event", r"you cast an? ([a-z ]+ spell) with (the chosen name|one of the chosen names)")
def cast_of_that_name(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"you cast a {m[1]}")
    name = of_agenda(t)
    if "one of" in m[2]:
        name = f"OneOf([{name}, {of_agenda(t, 'other name')}])"
    if not when.endswith("])"):
        raise Refused(m[0])
    return when[:-2] + f", {name}])"
