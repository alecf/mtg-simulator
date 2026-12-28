"""Sentences that few cards have: about what was just sacrificed or destroyed, life that is paid by the
amount, and spells that are paid for with life."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, is_name, last_rule, line_rule, listing, more, rule
from ..tucking import tuck
from .combat import aim

STAT = r"(power|toughness|mana value)"
KIND = r"(creature|artifact|permanent|enchantment|land|planeswalker)"
COLORS = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green"}


# ---- What was sacrificed ----


@last_rule(
    r"sacrifice (?:an?|another) ([^.,\"]*?)\b" + KIND + r"\. ((?:You|you|Draw|draw)\b[^\"]+)"
)
def then_about_it(t: Text, m: re.Match[str]) -> list[str]:
    """ "Sacrifice another creature. You draw cards equal to that creature's power": as it last was.
    [CR 608.2h]"""
    noun = m[2]
    asked = rf"(?:the sacrificed {noun}'s|that {noun}'s|its) (?={STAT}\b)"
    rest, n = re.subn(asked, f"the sacrificed {noun}'s ", m[3])
    if not n or "sacrificed" in t.paid_for or re.search(r"\btarget\b|\b(?:it|that|those)\b", rest):
        raise Refused(m[0])
    first = t.clause(m[0][: m.start(3) - m.start() - 2])
    if len(first) != 1 or not (
        done := re.fullmatch(r"Sacrifice\(who: You, what: (\[.+\])(?:, count: N\(1\))?\)", first[0])
    ):
        raise Refused(m[0])
    state = t.copy()
    state.paid_for = {**t.paid_for, "sacrificed": f"Sacrifice(what: {done[1]})"}
    then = state.effects(rest.rstrip(".") + ".")
    if 'Slot("sacrificed")' not in str(then):
        raise Refused(m[0])
    paid = t.paid_for
    t.__dict__.update(state.__dict__)
    t.paid_for = paid
    return [f'{first[0][:-1]}, slot: "sacrificed")', *then]


@more("value", rf"its {STAT}")
def still_its(t: Text, m: re.Match[str]) -> str:
    """ "Equal to the sacrificed creature's power, then you gain life equal to its toughness"."""
    said = re.search(rf"the sacrificed ({KIND})'s [a-z ]+, then [^.]+ equal to its ", t.cards.about)
    if not said or t.it is not None or t.targets or t.when:
        raise Refused(m[0])
    return t.value(f"the sacrificed {said[1]}'s {m[1]}")


@rule(r"each opponent who lost life this turn (sacrifices an? [^.\"]+)")
def those_who_lost(t: Text, m: re.Match[str]) -> list[str]:
    who = "All([Opponent, Happened(when: LosesLife(who: Players), to: Player)])"
    does = t.clause(f"each opponent {m[1]}")
    if any("Opponents" not in d for d in does):
        raise Refused(m[0])
    return [re.sub(r"\bOpponents\b", who, d) for d in does]


# ---- Life ----


@rule(r"(?:you )?gain life and draw cards equal to ([^.\"]+)")
def life_and_cards(t: Text, m: re.Match[str]) -> list[str]:
    n = t.value(m[1])
    return [f"GainLife(who: You, amount: {n})", f"Draw(who: You, count: {n})"]


@last_rule(
    r"(you may exchange life totals with [^.\"]+)\. If you lost life this way, draw that many cards"
)
def for_what_was_lost(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 119.7]"""
    return [
        'Remember(slot: "before", value: Life(You))',
        *t.clause(m[1]),
        'If(cond: Compare(Life(You), Lt, Stored("before")), then: '
        '[Draw(who: You, count: Sum([Stored("before"), Times(-1, Life(You))]))])',
    ]


@more("value", r"the total (?:amount of )?life lost by all players this turn")
def lost_by_all(t: Text, m: re.Match[str]) -> str:
    return "LifeLost(Players)"


@more("value", r"the (highest|lowest) life total among all players")
def of_all_totals(t: Text, m: re.Match[str]) -> str:
    return f"{m[1].title()}(Life, Players)"


@more("value", r"the (?:amount of )?damage dealt to (target opponent|target player) this turn")
def taken_so_far(t: Text, m: re.Match[str]) -> str:
    return f"DamageTaken({t.player(m[1])})"


@more("condition", r"that opponent has (more|less) life than another of your opponents")
def not_the_least(t: Text, m: re.Match[str]) -> str:
    if not re.fullmatch(r"AttacksWith\(who: [^\[]+, whom: \[Opponent\]\)", t.when):
        raise Refused(m[0])
    return f"Exists([Opponent, Life({'Lt' if m[1] == 'more' else 'Gt'}, Life(TriggeringOther))])"


# ---- How many there are ----


@more("filters", r"(.+?) you own that (your opponents|an opponent) controls?")
def lent(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "OwnedBy(You)", "ControlledBy(Opponents)"]


# ---- Combat ----


@more("condition", r"it isn't being declared as an attacker")
def tapped_otherwise(t: Text, m: re.Match[str]) -> str:
    """[CR 508.1f]"""
    if not t.when.startswith("Tapped("):
        raise Refused(m[0])
    return "Not(Is(Triggering, [ChosenToAttack]))"


@more("condition", r"none of those creatures attacked you")
def left_alone(t: Text, m: re.Match[str]) -> str:
    """Whatever has become of them. A planeswalker of yours isn't you. [CR 508.6]"""
    if not t.when.startswith("AttacksWith("):
        raise Refused(m[0])
    past = "Attacks(what: [Type(Creature)], whom: [Among(You)])"
    return f"Compare(HowOften(when: {past}, during: Combat), Eq, N(0))"


@rule(
    r"attach ((?:up to one )?target Equipment) to (?:her|him)(\. (?:Then|then) up to one other (target attacking creature gets [^\"]+))?"
)
def to_the_hero(t: Text, m: re.Match[str]) -> list[str]:
    """Only a card is called "her", and only by itself."""
    if t.it != "This" or t.targets:
        raise Refused(m[0])
    does = t.clause(f"attach {m[1]} to ~")
    if m[2]:
        # Other than this, as the target before isn't a creature.
        state = Text(t.cards, it="This")
        state.when = t.when
        then = state.clause(f"up to one other {m[3]}")
        if len(state.targets) != 1 or "Other]" not in state.targets[0]:
            raise Refused(m[0])
        t.targets += state.targets
        t.players += state.players
        does += [d.replace("Target(0)", "Target(1)") for d in then]
    return does


@rule(
    r"(attach it to (?:up to one )?target creature you control)\. Destroy (up to one )?other target creature"
)
def and_destroy_another(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or t.it != "This":
        raise Refused(m[0])
    does = t.clause(m[1])
    if len(t.targets) != 1:
        raise Refused(m[0])
    t.it = None
    return [*does, f"Destroy({aim(t, f'{m[2] or ""}other target creature')})"]


@more("event", r"~ attacks, blocks, or becomes the target of ([^,\"]+)")
def any_of_three(t: Text, m: re.Match[str]) -> str:
    return t.event(f"~ attacks or blocks or becomes the target of {m[1]}")


@rule(r"whenever (it|that creature) deals combat damage to a player this combat, ([^.\"]+)")
def in_this_combat(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 603.7b]"""
    [*first, later] = t.clause(f"whenever {m[1]} deals combat damage to a player this turn, {m[2]}")
    if later.count("this_turn: true") != 1:
        raise Refused(m[0])
    return [*first, later.replace("this_turn: true", "until: EndOfCombat")]


@last_rule(
    r"([^\"]+?\. You may put an? [^.\"]+ onto the battlefield tapped and attacking) that player(\. [^\"]+)"
)
def joins_against(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 508.4]"""
    if not re.match(r"Attacks\(what: \[This\](?:, whom: \[Player\b.*\])?\)", t.when):
        raise Refused(m[0])
    does = t.effects(m[1] + m[2] + ".")
    if str(does).count("Some(Attacking())") != 1:
        raise Refused(m[0])
    return [d.replace("Some(Attacking())", "Some(Attacking(whom: TriggeringPlayer))") for d in does]


# ---- Damage ----


@rule(
    r"((?:~|it) deals) (\d+ damage|X damage|damage equal to [^.\"]+?) to (target [^.,\"]+?) and that much damage to ((?:up to one )?target [^.,\"]+)"
)
def as_much_again(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:its|that|their)\b", m[2]):
        raise Refused(m[0])
    first = t.clause(f"{m[1]} {m[2]} to {m[3]}")
    second = t.clause(f"~ deals {m[2]} to {m[4]}")
    if len(first) != 1 or len(second) != 1 or len(t.targets) != 2:
        raise Refused(m[0])
    return [*first, *second]


@rule(
    r"((?:~|it) deals (?:\d+|X) damage to target creature) and (\d+) damage to each other creature with the same controller"
)
def and_its_friends(t: Text, m: re.Match[str]) -> list[str]:
    [first] = t.clause(m[1])
    if len(t.targets) != 1:
        raise Refused(m[0])
    others = "All([Type(Creature), ControlledBy(Controller(Target(0))), Not(Among(Target(0)))])"
    return [
        f'Note(what: {others}, slot: "others")',
        first,
        f'Damage(to: Slot("others"), amount: N({m[2]}))',
    ]


@more("value", r"the (?:amount of )?damage dealt to (?:it|~) this turn")
def dealt_to_this(t: Text, m: re.Match[str]) -> str:
    if t.it not in (None, "This") or t.targets:
        raise Refused(m[0])
    return "HowMuch(when: Damage(source: [], to: [This]))"


@more("value", r"that permanent's mana value")
def of_that_permanent(t: Text, m: re.Match[str]) -> str:
    """Of the card that was put onto the battlefield."""
    if not all(t.players):
        raise Refused(m[0])  # A target is another permanent.
    return t.value("that card's mana value")


@rule(r"((?:you may )?attach any number of Equipment you control to) it")
def all_to_it(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.thing("it")
    if ref != "Target(0)":
        raise Refused(m[0])
    may = m[1].startswith("you may ")
    aimed = Text(t.cards)
    does = aimed.clause(f"{m[1].removeprefix('you may ')} target creature")
    if str(does).count("Target(") != 1:
        raise Refused(m[0])
    return [f"May(then: {listing(does)})"] if may else does


@rule(r"shuffle this card into your library from your graveyard")
def back_from_there(t: Text, m: re.Match[str]) -> list[str]:
    """After "Discard this card" was the cost. If it isn't there, the library is still shuffled.
    [CR 701.24c]"""
    if not t.moved or t.when or t.it is not None:
        raise Refused(m[0])
    return [tuck("Those(Now(This), [In(Graveyard)])", "into your library"), "Shuffle(who: You)"]


# ---- Names that say nothing ----


@rule(r"([A-Z][^.—\"\n]*) — ([A-Z].+)")
def only_named(t: Text, m: re.Match[str]) -> list[str]:
    """A flavor word before the result of a die. [CR 207.2d]"""
    if not is_name(m[1]) or t.targets or t.when:
        raise Refused(m[0])
    return t.clause(m[2][0].lower() + m[2][1:])


@last_rule(
    r"choose an opponent at random\. ~ deals damage equal to that spell's mana value to that player or a planeswalker that player controls"
)
def one_of_them_or_a_walker(t: Text, m: re.Match[str]) -> list[str]:
    """Which of these is chosen as it resolves. [CR 608.2d]"""
    if t.targets or not t.when.startswith("Casts("):
        raise Refused(m[0])
    either = (
        'OneOf([Among(Slot("player")), AllOf([Type(Planeswalker), ControlledBy(Slot("player"))])])'
    )
    return [
        'Choose(from: [Opponent], random: true, slot: "player")',
        f'Choose(from: [{either}], slot: "hit")',
        'Damage(to: Slot("hit"), amount: ManaValue(Triggering))',
    ]


# ---- Paid for with life ----


@line_rule(
    r"(You may [^.\"]+)\. If you cast a spell this way, (?:you )?pay life equal to its mana value rather than "
    r"pay(?:ing)? its mana cost\."
)
def costs_life(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 118.9]"""
    found = p.static(m[1] + ".")
    if len(found) != 1 or not found[0].startswith("MayPlayFrom(") or "paying:" in found[0]:
        raise Refused(m[0])
    return [f"{found[0].rstrip()[:-1].rstrip(', ')}, paying: [Life(ManaValue(This))])"]


@line_rule(r"For each (\{[WUBRG]\}) in a cost, you may pay 2 life rather than pay that mana\.")
def life_for(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 118.9]"""
    return [f"LifeFor([{COLORS[m[1][1]]}])"]


@line_rule(r"Chaos — (Whenever ~ .+)")
def chaos_word(p: Parser, m: re.Match[str]) -> list[str]:
    """A flavor word here, as nothing is rolled for."""
    return p.inner(m[1])
