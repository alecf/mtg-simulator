"""Abilities that trigger on what the same spell or ability has just done: "when you do" after what
isn't up to anybody, "when a creature card is exiled this way". [CR 603.12]

What they are about is kept in a slot. Their targets are chosen only then."""

from __future__ import annotations

import re

from ..parse import NUM, Parser, Refused, Text, after_you, line_rule, listing, more, number, rule
from .triggers_delayed import later
from .triggers_last import about_spell
from .triggers_waiting import in_slot

OUTER = r"\bTriggering(?:Player|Other|Amount)?\b|\bDefender\b"


def afterwards(t: Text, text: str, it: str | None = None, x: str = "", many: str = "") -> str:
    """The other ability. "That many" is `x`, and "that player" or "those" is `many`."""
    u = Text(t.cards, slots=t.slots)
    u.it = it
    if many:
        u.group = many
    if x:
        u.much = "X"
    body = u.body(text[:1].lower() + text[1:].rstrip(".") + ".")
    if re.search(OUTER, body) or u.used_x:
        raise Refused(f"what it is about: {text!r}")
    t.slots = u.slots
    t.unclear = True
    return f"Reflexive(body: {body}{f', x: {x}' if x else ''})"


def the_only(t: Text, text: str, *kinds: str) -> str:
    """What does this, if it is a single effect of one of these kinds."""
    found = t.effects(text + ".")
    if len(found) != 1 or not found[0].startswith(kinds):
        raise Refused(f"whether it was done: {text!r}")
    return found[0]


def when_any(slot: str, then: str, what: str = "") -> str:
    those = f'Those(Slot("{slot}"), [{what}])' if what else f'Slot("{slot}")'
    return f"If(cond: Compare(Count({those}), Ge, N(1)), then: [{then}])"


# ---- When you do ----


@rule(r"(put (?:an?|\w+) [^ .]+ counters? on (?:~|it))\. When you do, (.+)")
def counters_were_put(t: Text, m: re.Match[str]) -> list[str]:
    """None at all, if that is gone or can't have any."""
    it = t.it
    put = the_only(t, m[1], "PutCounters(")
    if not re.search(r", on: This\)$", put):
        raise Refused(m[0])
    slot = t.new_slot()
    then = afterwards(t, m[2], "This" if it in ("This", None, "Triggering") else None)
    return [
        f'{put[:-1]}, slot: "{slot}")',
        f'If(cond: Compare(Stored("{slot}"), Ge, N(1)), then: [{then}])',
    ]


@rule(r"((?:earthbend|Earthbend) \d+)\. When you do, (.+)")
def earth_was_bent(t: Text, m: re.Match[str]) -> list[str]:
    return [the_only(t, m[1].lower(), "Act(act: Earthbend"), afterwards(t, m[2])]


@rule(
    r"([Rr]eturn target creature card from your graveyard to the battlefield)\. When you do, (it .+)"
)
def was_returned(t: Text, m: re.Match[str]) -> list[str]:
    move, slot = in_slot(t, the_only(t, m[1], "Move("), "it")
    return [move, when_any(slot, afterwards(t, m[2], f'Slot("{slot}")'))]


@rule(r"attach (?:it|~) to (target creature you control)\. When you do, (equipped creature .+)")
def was_attached(t: Text, m: re.Match[str]) -> list[str]:
    """Nothing happens if it is gone, or already attached to that. [CR 701.3b]"""
    if t.it not in ("This", "Triggering", None) or not t.when.startswith("Moves(what: [This], to:"):
        raise Refused(m[0])
    what = t.target(m[1])
    now = f"Compare(Count(Those(Host(This), [Among({what})])), Ge, N(1))"
    return [
        f"Attach(what: This, to: {what})",
        f"If(cond: {now}, then: [{afterwards(t, m[2])}])",
    ]


@rule(
    r"you may discard any number of cards\. When you do, "
    r"up to that many target creatures each get (-\d+/-\d+ until end of turn)"
)
def discarded_some(t: Text, m: re.Match[str]) -> list[str]:
    slot, gone = t.new_slot(), t.new_slot()
    u = Text(t.cards)
    body = u.body(f"target creature gets {m[1]}.")
    if not re.fullmatch(r"\(targets: \[\(what: \[Type\(Creature\)\]\)\], .+\)", body):
        raise Refused(m[0])
    body = body.replace("[Type(Creature)])", "[Type(Creature)], min: N(0), max: X)", 1)
    count = f'Count(Slot("{gone}"))'
    mine = "[In(Hand), OwnedBy(You)]"
    t.unclear = True
    return [
        f'Choose(from: {mine}, min: N(0), max: Count(All({mine})), slot: "{slot}")',
        f'Discard(who: You, these: Slot("{slot}"), slot: "{gone}")',
        f"If(cond: Compare({count}, Ge, N(1)), then: [Reflexive(body: {body}, x: {count})])",
    ]


@rule(r"(choose a player at random)\. When you do, (~ fights .+? that player controls)")
def player_at_random(t: Text, m: re.Match[str]) -> list[str]:
    found = the_only(t, m[1], "Choose(from: [Player]")
    found, slot = in_slot(t, found, "player")
    u = Text(t.cards, slots=t.slots)
    u.that_player = f'Slot("{slot}")'
    body = u.body(m[2] + ".")
    t.slots, t.unclear = u.slots, True
    return [found, f"Reflexive(body: {body})"]


@rule(r"(target opponent) gains control of ~\. When they do, (you .+)")
def was_given_away(t: Text, m: re.Match[str]) -> list[str]:
    gives = the_only(t, f"{m[1]} gains control of ~", "Lasting(what: This, does: [Control(Target(")
    who = re.search(r"Target\(\d+\)", gives)
    assert who
    then = afterwards(t, after_you(m[2]), "This")
    return [gives, f"If(cond: Is(This, [ControlledBy({who[0]})]), then: [{then}])"]


@rule(r"sacrifice (?:it|~)\. When you do, (.+)")
def was_sacrificed(t: Text, m: re.Match[str]) -> list[str]:
    if t.it not in ("This", "Triggering", None) or "[This]" not in t.when or t.targets:
        raise Refused(m[0])
    slot = t.new_slot()
    return [
        f'Sacrifice(who: You, what: [This], slot: "{slot}")',
        when_any(slot, afterwards(t, m[1])),
    ]


@rule(r"[Yy]ou control target opponent during their next turn")
def controls_next_turn(t: Text, m: re.Match[str]) -> list[str]:
    return [f"ControlNextTurn(who: {t.target('target opponent')})"]


@rule(
    r"you may discard a card\. When you do, (~ deals X damage to any target), where X is the number of card types "
    r"the discarded card has"
)
def types_discarded(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    then = f'Reflexive(body: (targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: X)]), x: TypesAmong(Slot("{slot}")))'
    t.unclear = True
    return [
        f'Choose(from: [In(Hand), OwnedBy(You)], min: N(0), slot: "{slot} chosen")',
        f'Discard(who: You, these: Slot("{slot} chosen"), slot: "{slot}")',
        when_any(slot, then),
    ]


@rule(
    r"~ deals damage equal to (.+?) to (up to one target creature) unless that creature's controller has ~ deal "
    r"that much damage to them"
)
def or_to_you(t: Text, m: re.Match[str]) -> list[str]:
    amount, what = t.value(m[1]), t.target(m[2])
    whose = f"Controller({what})"
    return [
        f"If(cond: Compare(Count({what}), Ge, N(1)), then: [May(who: {whose}, then: [Damage(to: {whose}, "
        f"amount: {amount})], or_else: [Damage(to: {what}, amount: {amount})])])"
    ]


@rule(r"~ and (up to one other target creature you control) (can't be blocked this turn)")
def both_unblocked(t: Text, m: re.Match[str]) -> list[str]:
    what = t.target(m[1])
    return [f"Rules(rules: [Cant(what: Block(whom: [Among(Each([This, {what}]))]))])"]


@rule(
    r"[Ss]acrifice (a creature)\. When you do, ~ deals X damage to any target, where X is that creature's power\. "
    r"If the sacrificed creature was a ([A-Z]\w+), draw X cards"
)
def sacrificed_one(t: Text, m: re.Match[str]) -> list[str]:
    """Drawing the cards belongs to what triggers. It looks at what the creature was."""
    kind, slot = t.subtype(m[2]), t.new_slot()
    those = f'Slot("{slot}")'
    body = (
        "(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: X), "
        f"If(cond: Is({those}, [{kind}]), then: [Draw(who: You, count: X)])])"
    )
    return [
        f'Sacrifice(who: You, what: [Type(Creature)], slot: "{slot}")',
        when_any(slot, f"Reflexive(body: {body}, x: Power({those}))"),
    ]


# ---- This way ----


@rule(r"([Ee]xile target card from a graveyard)\. When an? (\w+) card is exiled this way, (.+)")
def was_exiled(t: Text, m: re.Match[str]) -> list[str]:
    move, slot = in_slot(t, the_only(t, m[1], "Move("), "it")
    [what] = Text(t.cards).noun(m[2], card=True)
    return [move, when_any(slot, afterwards(t, m[3], f'Slot("{slot}")'), what)]


@rule(
    r"(each player exiles a card from their graveyard)\. When one or more nonland cards are exiled this way, "
    r"(put that many .+)"
)
def some_exiled(t: Text, m: re.Match[str]) -> list[str]:
    *before, move = t.effects(m[1] + ".")
    if not move.startswith("Move("):
        raise Refused(m[0])
    move, slot = in_slot(t, move, "gone")
    count = f'Count(Those(Slot("{slot}"), [Not(Type(Land))]))'
    then = afterwards(t, m[2], x=count)
    return [*before, move, f"If(cond: Compare({count}, Ge, N(1)), then: [{then}])"]


@rule(
    r"(look at the top \w+ cards of your library\. You may put (?:an?|up to \w+) (?:.+?) cards? from among them "
    r"onto the battlefield\. Put the rest on the bottom of your library in a random order)\. "
    r"When (?:an? (creature) is put|you put one or more (?:.+?)) onto the battlefield this way, (.+)"
)
def was_put_there(t: Text, m: re.Match[str]) -> list[str]:
    found = t.effects(m[1][:1].upper() + m[1][1:] + ".")
    [n] = [i for i, f in enumerate(found) if re.search(r"^Move\(.*to: Battlefield", f)]
    if 'what: Slot("it")' not in found[n] or "slot: " in found[n]:
        raise Refused(m[0])
    found[n], slot = in_slot(t, found[n], "put")
    ref = f'Slot("{slot}")'
    text = m[3]
    if some := re.fullmatch(r"you may attach one of them to (an? .+ you control)", text):
        to = listing(t.filters(re.sub(r"^an? ", "", some[1])))
        then = (
            f'Reflexive(body: (effects: [May(then: [Choose(from: [Among({ref})], slot: "one"), '
            f'Choose(from: {to}, slot: "whom"), Attach(what: Slot("one"), to: Slot("whom"))])]))'
        )
    elif m[2]:
        then = afterwards(t, text, ref)
    else:
        raise Refused(m[0])
    return [*found, when_any(slot, then)]


@rule(
    r"[Rr]eveal cards from the top of your library until you reveal (a nonland card)\. Put the revealed cards on "
    r"the bottom of your library in a random order\. When you reveal a nonland card this way, "
    r"~ deals damage equal to that card's mana value to any target"
)
def was_revealed(t: Text, m: re.Match[str]) -> list[str]:
    found = t.effects(
        f"Reveal cards from the top of your library until you reveal {m[1]}. Put the revealed cards on the bottom "
        "of your library in a random order."
    )
    named = [re.fullmatch(r'Note\(what: Those\(.+, \[Not\(Type\(Land\)\)\]\), slot: "([^"]+)"\)', f) for f in found]  # fmt: skip
    [one] = [n[1] for n in named if n]
    then = 'Reflexive(body: (targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: X)]), x: Stored("worth"))'
    [n] = [i for i, f in enumerate(found) if f.startswith("Move(")]
    found.insert(n, f'Remember(slot: "worth", value: ManaValue(Slot("{one}")))')
    return [*found, when_any(one, then)]


@rule(
    r"(~ deals \d+ damage to target creature or planeswalker)\. When it deals excess damage this way, "
    r"destroy (target artifact or enchantment an opponent controls) with mana value less than or equal to that "
    r"amount of excess damage"
)
def was_excess(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    hit = the_only(t, m[1], "Damage(")
    u = Text(t.cards)
    body = u.body(f"destroy {m[2]}.")
    body = body.replace("ControlledBy(Opponents)]", "ControlledBy(Opponents), ManaValue(Le, X)]", 1)
    if "ManaValue(Le, X)" not in body:
        raise Refused(m[0])
    now = f'Stored("{slot}")'
    return [
        f'{hit[:-1]}, excess: "{slot}")',
        f"If(cond: Compare({now}, Ge, N(1)), then: [Reflexive(body: {body}, x: {now})])",
    ]


@rule(
    r"(.+ until end of turn\. It fights target creature an opponent controls)\. When excess damage is dealt to the "
    r"creature an opponent controls this way, (.+)"
)
def fought_too_well(t: Text, m: re.Match[str]) -> list[str]:
    """Whether that has happened more often after the fight than before."""
    *before, fight = t.effects(m[1] + ".")
    who = re.fullmatch(r"Fight\(Target\(0\), (Target\(1\))\)", fight)
    if not who:
        raise Refused(m[0])
    slot = t.new_slot()
    often = f"HowOften(when: Excess(what: [Among({who[1]})]))"
    return [
        *before,
        f'Remember(slot: "{slot}", value: {often})',
        fight,
        f'If(cond: Compare({often}, Gt, Stored("{slot}")), then: [{afterwards(t, m[2])}])',
    ]


@rule(r"(~ gets \+1/\+0 until end of turn)\. When its power becomes (\d+) this way, it (deals .+)")
def power_becomes(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    boost = the_only(t, m[1], "Lasting(what: This")
    n = f"N({m[2]})"
    return [
        f'Remember(slot: "{slot}", value: Power(This))',
        boost,
        f'If(cond: AllOf([Compare(Power(This), Eq, {n}), Not(Compare(Stored("{slot}"), Eq, {n}))]), '
        f"then: [{afterwards(t, '~ ' + m[3], 'This')}])",
    ]


@rule(r"when this ability resolves for the (\w+) time this turn, (.+)")
def resolves_again(t: Text, m: re.Match[str]) -> list[str]:
    cond = t.condition(f"this is the {m[1]} time this ability has resolved this turn")
    return [f"If(cond: {cond}, then: [{afterwards(t, m[2], 'This')}])"]


# ---- When that creature dies ----


@rule(r"[Ww]hen (that creature) dies this turn, ([^.]+)\. (Target creature you control) fights \1")
def dies_after_a_fight(t: Text, m: re.Match[str]) -> list[str]:
    """What comes last isn't for later."""
    that = t.thing(m[1])
    if not that.startswith("Target("):
        raise Refused(m[0])
    waits = later(t, "When", f"{m[1]} dies", m[2], "this_turn: true, next: true")
    mine = t.target(m[3].lower())
    return [*waits, f"Fight({mine}, {that})"]


@rule(r"[Ww]hen (that creature dies|that creature leaves the battlefield), (.+)")
def some_day_it_dies(t: Text, m: re.Match[str]) -> list[str]:
    """However long that takes."""
    if not t.targets and not t.it:
        raise Refused(m[0])
    return later(t, "When", m[1], m[2], "next: true")


@more("thing", r"the (creature|permanent) (?:an opponent controls|you don't control)")
def theirs_of_two(t: Text, m: re.Match[str]) -> str:
    """If one of two targets has to be somebody else's, and the other one yours."""
    theirs = [bool(re.search(r"ControlledBy\(Opponents\)|Not\(ControlledBy\(You\)\)", x)) for x in t.targets]  # fmt: skip
    yours = [bool(re.search(r"(?<!Not\()ControlledBy\(You\)", x)) for x in t.targets]
    if len(theirs) != 2 or sum(theirs) != 1 or sum(yours) != 1 or theirs == yours:
        raise Refused(m[0])
    return f"Target({theirs.index(True)})"


@rule(r"[Ww]hen (the (?:creature|permanent) (?:an opponent controls|you don't control)) dies this turn, (.+)")  # fmt: skip
def theirs_dies(t: Text, m: re.Match[str]) -> list[str]:
    those = t.thing(m[1])
    u = Text(t.cards, slots=t.slots)
    slot = u.new_slot()
    u.it = f'Slot("{slot}")'
    effect, only_if = m[2], ""
    if c := re.match(r"if ([^,]+), ", effect):
        only_if = f"only_if: {u.condition(c[1])}, "
        effect = effect[c.end() :]
    body = u.body(effect.rstrip(".") + ".")
    t.slots, t.unclear = u.slots, True
    when = f'Moves(what: [Among(Slot("{slot}"))], from: Battlefield, to: Graveyard)'
    return [
        f'Note(what: {those}, slot: "{slot}")',
        f"Delayed(this_turn: true, next: true, ability: (when: {when}, {only_if}body: {body}))",
    ]


@more("event", r"~ dies under your control")
def dies_as_yours(t: Text, m: re.Match[str]) -> str:
    when = t.event("~ dies")
    return when.replace("[This]", "[This, ControlledBy(You)]", 1)


@rule(
    r"return a creature card from its owner's graveyard to the battlefield under the control of that creature's owner"
)
def another_of_theirs(t: Text, m: re.Match[str]) -> list[str]:
    if not t.it:
        raise Refused(m[0])
    whose = f"Owner({t.it})"
    return [
        f'Choose(from: [In(Graveyard), OwnedBy({whose}), Type(Creature)], slot: "back")',
        f'Move(what: Slot("back"), to: Battlefield, under: Player({whose}))',
    ]


@more("filters", r"(.+ card) with lesser mana value")
def worth_less(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    it = t.it or ("Triggering" if about_spell(t) else None)
    if it in (None, "This") or t.unclear:
        raise Refused(m[0])
    return [*t.filters(m[1], zone), f"ManaValue(Lt, ManaValue({it}))"]


@rule(
    r"[Ww]hen ~ leaves the battlefield this turn, destroy (that creature)\. A creature destroyed this way can't be "
    r"regenerated"
)
def takes_it_along(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Note(what: {t.thing(m[1])}, slot: "{slot}")',
        "Delayed(this_turn: true, next: true, ability: (when: Moves(what: [This], from: Battlefield), "
        f'body: (effects: [DestroyForGood(Slot("{slot}"))])))',
    ]


# ---- As this is cast ----


@line_rule(
    r"When you cast this spell from your hand, copy it if ([^,]+), then copy it if ([^,.]+)\. You may choose new "
    r"targets for the copies\."
)
def copies_twice(p: Parser, m: re.Match[str]) -> list[str]:
    each = [
        f"If(cond: {Text(p).condition(c)}, then: [Copy(what: This, new_targets: true)])"
        for c in m.group(1, 2)
    ]
    return [
        "Triggered(when: Casts(who: You, what: [This, CastFrom(Hand)]), zone: Stack, "
        f"body: (effects: {listing(each)}))"
    ]


@line_rule(r"When you discard this card, (.+)")
def as_it_is_discarded(p: Parser, m: re.Match[str]) -> list[str]:
    """Also of an instant or sorcery. [CR 113.6k]"""
    return [Text(p).trigger(m[0])]


# ---- Two events, the second of which isn't about this ----


@line_rule(
    r"When ~ enters and whenever (you [^,]+), ((?:put an? \w+ counter on it|look at the top) .+|put an? \w+ counter "
    r"on it\.)"
)
def enters_and_whenever(p: Parser, m: re.Match[str]) -> list[str]:
    effect = re.sub(r"\bon it\b", "on ~", m[2])
    return [
        Text(p).trigger(f"When ~ enters, {effect}"),
        Text(p).trigger(f"Whenever {m[1]}, {effect}"),
    ]


# ---- With this ability ----


@line_rule(
    r"Whenever another permanent you control enters, if it wasn't put onto the battlefield with this ability, you "
    r"may put a permanent card with equal or lesser mana value from your hand onto the battlefield\."
)
def not_by_itself(p: Parser, m: re.Match[str]) -> list[str]:
    """The card is remembered as it is put there, so that it is known when it triggers. [CR 603.4]"""
    mine = "[In(Hand), OwnedBy(You), Not(Type(Instant)), Not(Type(Sorcery)), ManaValue(Le, ManaValue(Triggering))]"
    return [
        "Triggered(when: Moves(what: [Other, ControlledBy(You)], to: Battlefield), "
        'only_if: Not(Is(Triggering, [Among(Now(Linked("put")))])), body: (effects: ['
        f'Choose(from: {mine}, min: N(0), slot: "put"), Link("put"), '
        'Move(what: Slot("put"), to: Battlefield)]))'
    ]


# ---- What has a part in it ----


@rule(r"(you may )?remove a counter from (up to one |another )?target permanent or opponent")
def one_counter_from(t: Text, m: re.Match[str]) -> list[str]:
    """Of whichever kind the player who does it chooses. [CR 608.2d]"""
    if t.targets or t.it not in (None, "This"):
        raise Refused(m[0])
    other = "Not(Player), Other" if m[2] == "another " else "Not(Player)"
    few = ", min: N(0)" if m[2] == "up to one " else ""
    t.targets.append(f"(what: [OneOf([Opponent, AllOf([{other}])])]{few})")
    t.players.append(True)
    does = "RemoveCounters(count: N(1), from: Target(0))"
    return [f"May(then: [{does}])" if m[1] else does]


@rule(
    r"when you next cast an instant spell, cast a sorcery spell, or activate a loyalty ability this turn, "
    r"copy that spell or ability twice\. You may choose new targets for the copies"
)
def copy_the_next_of_these(t: Text, m: re.Match[str]) -> list[str]:
    copied = "Each([Those(Triggering, [Spell]), TriggeringOther])"
    when = (
        "AnyOf([Casts(who: You, what: [OneOf([Type(Instant), Type(Sorcery)])]), "
        "Activates(who: You, loyalty: true)])"
    )
    return [
        f"Delayed(this_turn: true, next: true, ability: (when: {when}, body: (effects: "
        f"[Copy(what: {copied}, count: N(2), new_targets: true)])))"
    ]


@more(
    "filters", r"(another )?(creature|permanent) dealt damage this turn by (an? .+) you controlled"
)
def hurt_by_yours(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """The source as it was when it dealt the damage. [CR 608.2i]"""
    by = [*t.filters(re.sub(r"^an? ", "", m[3])), "ControlledBy(You)"]
    other = ["Other"] if m[1] else []
    return [
        *t.filters(m[2]),
        *other,
        f"Happened(when: Damage(source: {listing(by)}), to: Other)",
    ]


@more(
    "event",
    r"a creature an opponent controls with the greatest power among creatures that player controls dies",
)
def their_greatest_dies(t: Text, m: re.Match[str]) -> str:
    """As they were right before, those that die together too. [CR 603.10a]"""
    when = t.event("a creature an opponent controls dies")
    all_theirs = "All([Type(Creature), ControlledBy(Controller(Triggering))])"
    t.provided.append(f"Compare(Power(Triggering), Ge, Highest(Power, {all_theirs}))")
    return when


@more("event", r"a Vehicle crewed by ~ this turn attacks")
def crewed_by_this(t: Text, m: re.Match[str]) -> str:
    when = t.event("a Vehicle attacks")
    t.provided.append("Is(This, [TappedFor(Crew, Triggering)])")
    return when


@more("condition", rf"you attacked with ({NUM}) or more ([A-Z]\w+) this turn")
def attacked_with_so_many(t: Text, m: re.Match[str]) -> str:
    """At once, as an ability would trigger on it. [CR 508.1, 608.2i]"""
    n = re.fullmatch(r"N\((\d+)\)", number(m[1]))
    if not n:
        raise Refused(m[0])
    who = f"AttacksWith(who: You, what: {listing(t.filters(m[2]))}, least: {n[1]})"
    return f"Happened(when: {who})"


PRIMES = [n for n in range(2, 200) if all(n % d for d in range(2, n))]


@more("condition", r"(.+) and you control a prime number of lands")
def prime_lands(t: Text, m: re.Match[str]) -> str:
    """[CR 107.1]"""
    before = t.condition(m[1])
    lands = "Count(All([Type(Land), ControlledBy(You)]))"
    primes = ", ".join(f"Compare({lands}, Eq, N({n}))" for n in PRIMES)
    return f"AllOf([{before}, AnyOf([{primes}])])"


@rule(
    r"create (Primo, the Indivisible, a legendary .+? token), then put that many \+1/\+1 counters on it"
)
def primo(t: Text, m: re.Match[str]) -> list[str]:
    if "prime number of lands" not in t.cards.about:
        raise Refused(m[0])
    [made] = t.effects(f"create {m[1]}.")
    made, slot = in_slot(t, made, "made")
    lands = "Count(All([Type(Land), ControlledBy(You)]))"
    return [made, f'PutCounters(kind: "+1/+1", count: {lands}, on: Slot("{slot}"))']


def all_of_them(t: Text) -> bool:
    """Whether "they" are what has entered at once."""
    return t.together and bool(re.match(r"Moves\(.*to: Battlefield\)$", t.when or ""))


@more("condition", r"none of them were cast or no mana was spent to cast them")
def for_nothing(t: Text, m: re.Match[str]) -> str:
    """What wasn't cast had no mana spent on it either."""
    if not all_of_them(t):
        raise Refused(m[0])
    return "Compare(SpentOn(Triggering), Eq, N(0))"


@more("condition", r"they entered or were cast from a graveyard")
def all_from_a_graveyard(t: Text, m: re.Match[str]) -> str:
    if not all_of_them(t):
        raise Refused(m[0])
    came = "Happened(when: Moves(what: [], from: Graveyard, to: Battlefield))"
    return f"Compare(Count(Those(Triggering, [Not(OneOf([{came}, WasCastFrom(Graveyard)]))])), Eq, N(0))"


@rule(r"create a token that's a copy of one of them")
def copy_of_one(t: Text, m: re.Match[str]) -> list[str]:
    if not all_of_them(t) or t.targets:
        raise Refused(m[0])
    slot = t.new_slot()
    return [
        f'Choose(from: [Among(Triggering)], slot: "{slot}")',
        f'Create(token: CopyOf(of: Slot("{slot}")))',
    ]


@rule(r"up to one target creature you control fights (target creature an opponent controls)")
def maybe_one_fights(t: Text, m: re.Match[str]) -> list[str]:
    """Nothing happens unless there are two of them. [CR 701.14b]"""
    if t.targets:
        raise Refused(m[0])
    mine, theirs = t.target("up to one target creature you control"), t.target(m[1])
    return [f"Fight({mine}, {theirs})"]


@rule(r"put each other card exiled this way (on the bottom of your library in a random order)")
def every_other_card(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"put the rest {m[1]}")


@line_rule(
    r"(Whenever ~ enters or attacks, look at the top )(six)( cards of your library\. You may put )any number of "
    r"(Equipment cards from among them onto the battlefield\. .+)"
)
def as_many_as_there_are(p: Parser, m: re.Match[str]) -> list[str]:
    """Any number of six cards is up to six of them."""
    return [Text(p).trigger(f"{m[1]}{m[2]}{m[3]}up to {m[2]} {m[4]}")]


# ---- Seldom ----


@rule(r"(?:(choose target opponent)\. )?[Rr]egenerate ~\. When it regenerates this way, (.+)")
def regenerates(t: Text, m: re.Match[str]) -> list[str]:
    """The shield says what else is so once it has been used. [CR 701.19a, 603.12]"""
    out = []
    u = Text(t.cards, slots=t.slots)
    u.it = "This"
    if m[1]:
        slot = u.new_slot()
        out = [f'Note(what: {t.target("target opponent")}, slot: "{slot}")']
        u.that_player = f'Slot("{slot}")'
    body = u.body(m[2].rstrip(".") + ".")
    if u.targets or u.used_x or re.search(OUTER, body):
        raise Refused(m[0])
    t.slots, t.unclear = u.slots, True
    shield = (
        "Replace(would: Destroy(what: [This]), next: Some(Time), "
        f"does: [Regenerate, Also([Reflexive(body: {body})])])"
    )
    return [*out, f"Rules(rules: [{shield}], until: EndOfTurn)"]


@line_rule(r"Whenever you place a sticker, ([^.]+)\. If it's an art sticker, instead ([^.]+)\.")
def an_art_sticker(p: Parser, m: re.Match[str]) -> list[str]:
    """Only one of the two abilities triggers on any sticker. [CR 123.1]"""
    kinds = ", ".join(
        f"PutsSticker(who: You, kind: {k})" for k in ("Name", "Ability", "PowerToughness")
    )
    out = []
    for when, effect in ((f"AnyOf([{kinds}])", m[1]), ("PutsSticker(who: You, kind: Art)", m[2])):
        body = Text(p, it="This").body(effect + ".")
        out.append(f"Triggered(when: {when}, body: {body})")
    return out


@rule(
    r"([Ee]xile the top card of your library\. You may play that card this turn)\. "
    r"When you play a card this way, (.+)"
)
def played_this_way(t: Text, m: re.Match[str]) -> list[str]:
    found = t.effects(m[1] + ".")
    if not re.search(r"^Move\(.*to: Exile, slot: \"it\"\)$", found[0]):
        raise Refused(m[0])
    slot = t.new_slot()
    card = f'[Among(Now(Slot("{slot}")))]'
    u = Text(t.cards, slots=t.slots, it="This")
    body = u.body(m[2].rstrip(".") + ".")
    if u.targets or re.search(OUTER, body):
        raise Refused(m[0])
    t.slots, t.unclear = u.slots, True
    when = f"AnyOf([Casts(who: You, what: {card}), PlaysLand(who: You, what: {card})])"
    return [
        *found,
        f'Note(what: Slot("it"), slot: "{slot}")',
        f"Delayed(this_turn: true, next: true, ability: (when: {when}, body: {body}))",
    ]


@more("thing", r"that Equipment")
def that_equipment(t: Text, m: re.Match[str]) -> str:
    those = [i for i, x in enumerate(t.targets) if 'Subtype("Equipment")' in x]
    if len(those) != 1 or t.gone or "max" in t.targets[those[0]]:
        raise Refused(m[0])
    return f"Target({those[0]})"


@more("event", r"~ enters from anywhere other than a graveyard or exile")
def from_elsewhere(t: Text, m: re.Match[str]) -> str:
    t.it = "This"
    zones = ("Stack", "Hand", "Library", "Command")
    return (
        f"AnyOf([{', '.join(f'Moves(what: [This], from: {z}, to: Battlefield)' for z in zones)}])"
    )
