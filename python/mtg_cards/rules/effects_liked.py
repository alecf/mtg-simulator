"""More sentences of cards that are played a lot: what happens only if somebody is ahead of all others, what is
returned later, and what is attached, copied, or moved in ways that few others share."""

from __future__ import annotations

import re

from ..parse import Refused, Text, listing, more, rule
from .effects_popular import THEY, sentence

END = "when: Step(step: End, whose: {})"


# ---- More than each other player ----


@more(
    "condition",
    r"(?:that player|they) (?:has|have|controls?) more (cards in hand|life|[a-z ]+?) than each other player",
)
def ahead_of_all(t: Text, m: re.Match[str]) -> str:
    who = t.that_player
    if not who or who.startswith("Target("):
        raise Refused(m[0])
    each = 'Slot("it")'
    if m[1] == "cards in hand":
        number = "HandSize({})"
    elif m[1] == "life":
        number = "Life({})"
    elif "controls" in m[0] or "control " in m[0]:
        what = t.filters(m[1])
        number = f"Count(All({listing([*what, 'ControlledBy({})'])}))"
    else:
        raise Refused(m[0])
    others = f"Those(Players, [Player, Not(Among({who}))])"
    return f"Compare({number.replace('{}', who)}, Gt, Most(of: {others}, each: {number.replace('{}', each)}))"


@more("condition", r"you're the defending player")
def attacks_you(t: Text, m: re.Match[str]) -> str:
    """Also if it attacks a planeswalker you control, or a battle you protect. [CR 508.5]"""
    if not t.when.startswith("Attacks(") or t.together:
        raise Refused(m[0])
    ways = [
        "You",
        "All([Type(Planeswalker), ControlledBy(You)])",
        "All([Type(Battle), ProtectedBy(You)])",
    ]
    return f"Is(Triggering, [OneOf({listing(f'AttackingWhom({w})' for w in ways)})])"


@rule(r"(create [^.\"]+?) unless that creature's controller pays ((?:\{\w\})+)")
def make_unless(t: Text, m: re.Match[str]) -> list[str]:
    """ "That creature" is what attacks, not what would be made."""
    if t.it != "Triggering" or t.together or t.targets:
        raise Refused(m[0])
    return [
        f'MayPay(who: Controller(Triggering), cost: [Mana("{m[2]}")], or_else: {listing(t.clause(m[1]))})'
    ]


# ---- Returned later ----


@rule(
    r"exile ((?:up to one )?(?:other )?target [^.\"]+?)\. (?:At the beginning of the next end step, return that card to the "
    r"battlefield under its owner's control\. If it entered under your control, ([^.\"]+)"
    r"|Return that card to the battlefield under its owner's control at the beginning of that player's next end step)"
)
def back_later(t: Text, m: re.Match[str]) -> list[str]:
    does = t.clause(f"exile {m[1]}")
    if (
        len(does) != 1
        or not re.fullmatch(r"Move\(what: Target\(0\), to: Exile\)", does[0])
        or len(t.targets) != 1
    ):
        raise Refused(m[0])
    exiled = 'Move(what: Target(0), to: Exile, slot: "gone")'
    if not m[2]:
        back = 'Move(what: Slot("gone"), to: Battlefield, under: Owner)'
        when = END.format('Owner(Slot("gone"))')
        return [exiled, f"Delayed(ability: ({when}, body: (effects: [{back}])))"]
    state = t.copy()
    then = state.clause(m[2])
    if len(state.targets) != 1 or "Target(" in str(then) or "Slot(" in str(then):
        raise Refused(m[2])
    back = 'Move(what: Slot("gone"), to: Battlefield, under: Owner, slot: "back")'
    cond = 'Is(Slot("back"), [ControlledBy(You)])'
    return [
        exiled,
        f"Delayed(ability: ({END.format('Players')}, body: (effects: [{back}, "
        f"If(cond: {cond}, then: {listing(then)})])))",
    ]


@rule(
    r"you may put a commander you own from the command zone onto the battlefield\. It gains haste\. "
    r"Return it to the command zone at the beginning of the next end step"
)
def commander_visits(t: Text, m: re.Match[str]) -> list[str]:
    return [
        'Choose(from: [Commander, OwnedBy(You), In(Command)], min: N(0), slot: "chief")',
        'Move(what: Slot("chief"), to: Battlefield, slot: "there")',
        'Lasting(what: Slot("there"), does: [Gain([Keyword(Haste)])], until: Forever)',
        f"Delayed(ability: ({END.format('Players')}, body: (effects: "
        '[Move(what: Slot("there"), to: Command)])))',
    ]


@rule(
    r"return it to the battlefield with one fewer (\w+) counter on it at the beginning of the next end step"
)
def one_life_less(t: Text, m: re.Match[str]) -> list[str]:
    """How many it had is counted as it was when it died. [CR 603.10a]"""
    if t.when != "Moves(what: [This], from: Battlefield, to: Graveyard)":
        raise Refused(m[0])
    n = f'Sum([Counters("{m[1]}", Slot("dead")), N(-1)])'
    back = f'Move(what: Now(Slot("dead")), to: Battlefield, counters: [("{m[1]}", {n})])'
    return [
        'Note(what: Triggering, slot: "dead")',
        f"Delayed(ability: ({END.format('Players')}, body: (effects: [{back}])))",
    ]


# ---- Attached and copied ----


@rule(
    r"you may attach any number of Auras and Equipment you control to (target permanent or player)"
)
def attach_many(t: Text, m: re.Match[str]) -> list[str]:
    """Whatever can't be attached to that stays where it is. [CR 701.3b]"""
    t.targets.append("(what: [OneOf([Player, In(Battlefield)])])")
    t.players.append(False)
    to = f"Target({len(t.targets) - 1})"
    return [
        'Choose(from: [OneOf([Subtype("Aura"), Subtype("Equipment")]), ControlledBy(You)], min: N(0), '
        'max: N(1000), slot: "gear")',
        f'ForEach(what: Slot("gear"), slot: "one", do: [Attach(what: Slot("one"), to: {to})])',
    ]


@rule(
    r"you may unattach an Equipment from a creature you control\. If you do, tap that creature and it gains ([a-z ]+) until end of turn"
)
def laid_down(t: Text, m: re.Match[str]) -> list[str]:
    gains = t.copy().clause(f"~ gains {m[1]} until end of turn")
    if len(gains) != 1 or gains[0].count("This") > 1 or not gains[0].startswith("Lasting("):
        raise Refused(m[0])
    gain = (
        gains[0]
        .replace("what: This, ", "")
        .replace("Lasting(", 'Lasting(what: Slot("bearer"), ', 1)
    )
    from_ = '[Subtype("Equipment"), AttachedTo([Type(Creature), ControlledBy(You)])]'
    return [
        f'Choose(from: {from_}, min: N(0), slot: "gear")',
        'Note(what: Host(Slot("gear")), slot: "bearer")',
        'Unattach(Slot("gear"))',
        'Tap(Slot("bearer"))',
        gain,
    ]


@rule(
    r"you may choose a token you control\. If you do, each other token you control becomes a copy of that token"
)
def all_like_it(t: Text, m: re.Match[str]) -> list[str]:
    return [
        'Choose(from: [Token, ControlledBy(You)], min: N(0), slot: "model")',
        'If(cond: Compare(Count(Slot("model")), Ge, N(1)), then: [BecomeCopy(what: '
        'All([Token, ControlledBy(You), Not(Among(Slot("model")))]), of: Slot("model"))])',
    ]


# ---- How many players ----


@rule(
    r"draw a card for each opponent who drew two or more cards this turn, then create a Treasure token for each opponent who "
    r"had two or more lands enter the battlefield under their control this turn"
)
def share_of_it(t: Text, m: re.Match[str]) -> list[str]:
    drew = f"HowOften(when: Draws(who: {THEY}))"
    lands = f"HowOften(when: Moves(what: [Type(Land), ControlledBy({THEY})], to: Battlefield))"
    note = 'Note(what: Each([Slot("{0}"), {1}]), slot: "{0}")'
    ifs = [
        f"If(cond: Compare({n}, Ge, N(2)), then: [{note.format(slot, THEY)}])"
        for n, slot in ((drew, "drew"), (lands, "landed"))
    ]
    return [
        f'ForEach(what: Opponents, slot: "they", do: {listing(ifs)})',
        'Draw(who: You, count: Count(Slot("drew")))',
        'Create(count: Count(Slot("landed")), token: Named(Treasure))',
    ]


@rule(
    r"each opponent chooses fame or fortune\. For each player who chose fame, gain control of a creature that player controls "
    r"until end of turn\. Untap those creatures and they gain haste until end of turn\. For each player who chose fortune, "
    r"(you draw a card and create a Treasure token)"
)
def fame_or_fortune(t: Text, m: re.Match[str]) -> list[str]:
    chosen = t.clause("each opponent chooses fame or fortune")
    stars = 'Slot("stars")'
    return [
        *chosen,
        'ForEach(what: Slot("fame"), slot: "they", do: [Choose(from: [Type(Creature), ControlledBy(Slot("they"))], '
        'slot: "star"), Note(what: Each([Slot("stars"), Slot("star")]), slot: "stars")])',
        f"Lasting(what: {stars}, does: [Control(You)])",
        f"Untap({stars})",
        f"Lasting(what: {stars}, does: [Gain([Keyword(Haste)])])",
        'ForEach(what: Slot("fortune"), slot: "they", do: [Draw(who: You), Create(token: Named(Treasure))])',
    ]


# ---- Halves of libraries ----


@rule(
    r"(target opponent|target player|any number of target players) (?:(exiles) the top half of their library|"
    r"each (mill) half their library), rounded (up|down)"
)
def half_a_library(t: Text, m: re.Match[str]) -> list[str]:
    if m[1].startswith("any"):
        t.targets.append("(what: [Player], min: N(0), max: Count(Players))")
        t.players.append(True)
        who = f"Target({len(t.targets) - 1})"
    else:
        who = t.target(m[1])
    half = f"Half(of: CardsIn(Library, {THEY}){', up: true' if m[4] == 'up' else ''})"
    does = f"Mill(who: {THEY}, count: {half})"
    if m[2]:
        does = f"Move(what: Top(of: {THEY}, count: {half}), to: Exile)"
    return [f'ForEach(what: {who}, slot: "they", do: [{does}])']


# ---- What was sacrificed or discarded by them ----


@rule(r"you may put that card from a graveyard onto the battlefield under your control")
def from_their_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    """Not a commander that went elsewhere, nor a card that has left the graveyard since. [CR 400.7]"""
    if not re.search(r"\b(?:Sacrifices|Discards)\(", t.when) or t.together:
        raise Refused(m[0])
    return ["May(then: [Move(what: Those(Now(Triggering), [In(Graveyard)]), to: Battlefield)])"]


# ---- Phases and steps ----


@rule(
    r"if it's your main phase, there(?: is|'s) an additional combat phase after this phase, followed by an additional main phase"
)
def fight_on(t: Text, m: re.Match[str]) -> list[str]:
    main = "AnyOf([During(PrecombatMain), During(PostcombatMain)])"
    return [f"If(cond: AllOf([TurnOf(You), {main}]), then: [Extra(what: [Combat, Main])])"]


@rule(
    r"if it's the first end step of the turn, there(?: is|'s) an additional end step after this step"
)
def second_end(t: Text, m: re.Match[str]) -> list[str]:
    return ["If(cond: Not(After(End)), then: [Extra(what: [Step(End)], after: ThisStep)])"]


# ---- A land of that kind ----


@rule(
    r"you may return (target nonland permanent card from your graveyard) to your hand\. If that land is an? (Plains|Island|Swamp|"
    r"Mountain|Forest), you may return that nonland permanent card to the battlefield instead"
)
def better_with(t: Text, m: re.Match[str]) -> list[str]:
    """With such a land there is a choice between the two, and neither. [CR 608.2d]"""
    if t.it != "Triggering" or t.together:
        raise Refused(m[0])
    card = t.target(m[1])
    hand = f"May(then: [Move(what: {card}, to: Hand)])"
    field = f"May(then: [Move(what: {card}, to: Battlefield)], or_else: [{hand}])"
    return [f'If(cond: Is(Triggering, [Subtype("{m[2]}")]), then: [{field}], or_else: [{hand}])']


@rule(
    r"return a land you control to its owner's hand\. If another (\w+) was returned this way, ([^.\"]+)"
)
def another_went(t: Text, m: re.Match[str]) -> list[str]:
    kind = t.filters(m[1])
    state = t.copy()
    then = state.effects(sentence(m[2]), new=False)
    if len(state.targets) != len(t.targets):
        raise Refused(m[0])
    was = f'Is(Slot("land"), {listing([*kind, "Other"])})'
    return [
        'Choose(from: [Type(Land), ControlledBy(You)], slot: "land")',
        'Move(what: Slot("land"), to: Hand)',
        f"If(cond: {was}, then: {listing(then)})",
    ]
