"""Cards between zones: more of what is said on a single card, or on two."""

from __future__ import annotations

import re

from ..parse import TOGETHER, Parser, Refused, Text, listing, more, number, rule
from .library import (
    ANY_NUMBER,
    EXILED,
    Cards,
    Place,
    chooses,
    first_rule,
    kind_of,
    put,
    remember,
    seen,
)

MINE = ["In(Hand)", "OwnedBy(You)"]
BURIED = ["In(Graveyard)", "OwnedBy(You)"]
SPELLS = "OneOf([Type(Instant), Type(Sorcery)])"


def forget(t: Text) -> None:
    remember(t, pile=None, taken=(), one=None)


# ---- Your library ----


@first_rule(
    r"you may search your library for any number of ([a-z ]+ cards), exile them, then shuffle\. If you do, ~ has base power and base "
    r"toughness each equal to the number of cards exiled this way"
)
def as_big_as_exiled(t: Text, m: re.Match[str]) -> list[str]:
    slot, n = t.new_slot(), t.new_slot()
    kind = listing(kind_of(t, m[1]))
    forget(t)
    # It isn't only until the end of the turn, as nothing says so. [CR 611.2a]
    size = f'Base(power: Stored("{n}"), toughness: Stored("{n}"))'
    return [
        f'May(then: [Search(what: {kind}, max: {ANY_NUMBER}, slot: "{slot}"), Remember(slot: "{n}", value: Count(Slot("{slot}"))), '
        f'Move(what: Slot("{slot}"), to: Exile), Shuffle(), Lasting(what: This, does: [{size}], until: Forever)])'
    ]


@first_rule(
    r"reveal the top (\w+) cards of your library\. An opponent exiles a nonland card from among them, then you put the rest into your hand\. "
    r"That opponent may cast the exiled card without paying its mana cost"
)
def one_for_an_opponent(t: Text, m: re.Match[str]) -> list[str]:
    pile, who, one = t.new_slot(), t.new_slot(), t.new_slot()
    forget(t)
    f = ["In(Library)", f'Among(Slot("{pile}"))', "Not(Type(Land))"]
    return [
        f'Note(what: Top(count: {t.amount(m[1])}), slot: "{pile}")',
        f'Reveal(what: Slot("{pile}"))',
        f'Choose(from: [Opponent], slot: "{who}")',
        chooses(f'Slot("{who}")', f, "N(1)", "N(1)", one, False, False),
        f'Move(what: Slot("{one}"), to: Exile, slot: "{one}")',
        f'Move(what: Those(Slot("{pile}"), [In(Library)]), to: Hand)',
        f'CastFree(who: Slot("{who}"), what: Slot("{one}"))',
    ]


@first_rule(
    r"exile the top X cards of your library\. You may cast an instant or sorcery spell with mana value X or less from among them without paying its "
    r"mana cost\. Then put the exiled instant and sorcery cards that weren't cast this way into your hand and the rest on the bottom of your library "
    r"in a random order"
)
def spells_to_hand(t: Text, m: re.Match[str]) -> list[str]:
    slot, x = t.new_slot(), t.amount("X")
    forget(t)
    cards = f'Slot("{slot}")'
    return [
        f'Move(what: Top(count: {x}), to: Exile, slot: "{slot}")',
        f"CastFree(what: {cards}, only: [{SPELLS}, ManaValue(Le, {x})])",
        # What was cast isn't in exile now.
        f"Move(what: Those({cards}, [In(Exile), {SPELLS}]), to: Hand)",
        f"Move(what: Those({cards}, [In(Exile), Not({SPELLS})]), to: Library, bottom: true, random: true)",
    ]


@first_rule(
    r"look at the top X cards of your library, where X is ~'s power\. You may exile an instant or sorcery card with mana value X or less from among them\. "
    r"Put the rest on the bottom of your library in a random order\. You may cast the exiled card without paying its mana cost"
)
def exile_then_cast(t: Text, m: re.Match[str]) -> list[str]:
    n, pile, one = t.new_slot(), t.new_slot(), t.new_slot()
    forget(t)
    f = ["In(Library)", f'Among(Slot("{pile}"))', SPELLS, f'ManaValue(Le, Stored("{n}"))']
    return [
        f'Remember(slot: "{n}", value: Power(This))',
        f'Note(what: Top(count: Stored("{n}")), slot: "{pile}")',
        f'Reveal(what: Slot("{pile}"), to: You)',
        chooses("You", f, "N(0)", "N(1)", one, False, False),
        f'Move(what: Slot("{one}"), to: Exile, slot: "{one}")',
        f'Move(what: Those(Slot("{pile}"), [In(Library)]), to: Library, bottom: true, random: true)',
        f'CastFree(what: Slot("{one}"))',
    ]


@first_rule(
    r"look at the top (\w+) cards of your library, then exile any number of them and put the rest back on top of your library in any order"
)
def some_forgotten(t: Text, m: re.Match[str]) -> list[str]:
    pile, gone, order = t.new_slot(), t.new_slot(), t.new_slot()
    forget(t)
    f = ["In(Library)", f'Among(Slot("{pile}"))']
    left = f'Those(Slot("{pile}"), [In(Library)])'
    n = f"Count({left})"
    return [
        f'Note(what: Top(count: {t.amount(m[1])}), slot: "{pile}")',
        f'Reveal(what: Slot("{pile}"), to: You)',
        chooses("You", f, "N(0)", ANY_NUMBER, gone, False, False),
        f'Move(what: Slot("{gone}"), to: Exile)',
        chooses("You", [f[0], f"Among({left})"], n, n, order, False, True),
        f'Arrange(Slot("{order}"))',
    ]


@first_rule(
    r"If it's a creature card, you draw cards equal to its power and you gain life equal to its toughness"
)
def by_its_size(t: Text, m: re.Match[str]) -> list[str]:
    s = seen(t)
    if not s.one or s.one.many or s.one.zone != "Library":
        raise Refused(m[0])
    ref, n, life = s.one.ref, t.new_slot(), t.new_slot()
    forget(t)
    # Drawing it doesn't change what is gained: both are read off while it is revealed.
    return [
        f"If(cond: Is({ref}, [Type(Creature)]), then: ["
        f'Remember(slot: "{n}", value: Power({ref})), Remember(slot: "{life}", value: Toughness({ref})), '
        f'Draw(who: You, count: Stored("{n}")), GainLife(who: You, amount: Stored("{life}"))])'
    ]


@first_rule(
    r"reveal the top card of your library\. If it's a creature card, put it onto the battlefield tapped and attacking defending player or a planeswalker "
    r"they control\. Otherwise, put that card into your hand\. When you put a creature card onto the battlefield this way, it fights ~"
)
def comes_to_fight(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Attacks("):
        raise Refused(m[0])
    top, new = t.new_slot(), t.new_slot()
    forget(t)
    where = "combat: Some(Attacking(whom: Some(Each([Defender, All([Type(Planeswalker), ControlledBy(Defender)])]))))"
    return [
        f'Note(what: Top(), slot: "{top}")',
        f'Reveal(what: Slot("{top}"))',
        f'If(cond: Is(Slot("{top}"), [Type(Creature)]), then: ['
        f'Move(what: Slot("{top}"), to: Battlefield, tapped: true, {where}, slot: "{new}"), '
        f'If(cond: Exists([Among(Slot("{new}"))]), then: [Reflexive(body: (effects: [Fight(Slot("{new}"), This)]))])], '
        f'or_else: [Move(what: Slot("{top}"), to: Hand)])',
    ]


# ---- Hands ----


@first_rule(r"You choose a (nonland) card from it or a card from their graveyard\. Exile that card")
def hand_or_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    s = seen(t)
    if not s.pile or s.pile.zone != "Hand" or not s.pile.ref.startswith("All("):
        raise Refused(m[0])
    slot = t.new_slot()
    f = [
        "OneOf([In(Hand), In(Graveyard)])",
        f"OwnedBy({s.pile.of})",
        "OneOf([In(Graveyard), Not(Type(Land))])",
    ]
    forget(t)
    return [f'Choose(from: {listing(f)}, slot: "{slot}")', f'Move(what: Slot("{slot}"), to: Exile)']


@first_rule(
    r"~ deals (\d+) damage to each opponent\. Those players each discard (\w+) cards at random"
)
def hurt_and_robbed(t: Text, m: re.Match[str]) -> list[str]:
    forget(t)
    return [
        f"Damage(to: Opponents, amount: N({m[1]}))",
        f"Discard(who: Opponents, count: {t.amount(m[2])}, random: true)",
    ]


@first_rule(
    r"each player may discard up to (\w+) cards\. ~ deals damage to each player equal to (\d+) minus the number of cards they discarded this way"
)
def or_be_hurt(t: Text, m: re.Match[str]) -> list[str]:
    slot, gone = t.new_slot(), t.new_slot()
    forget(t)
    f = ["In(Hand)", "OwnedBy(Players)"]
    count = f'Count(Those(Slot("{gone}"), [OwnedBy(Slot("them"))]))'
    return [
        chooses("Players", f, "N(0)", t.amount(m[1]), slot, False, False),
        f'Discard(who: Players, these: Some(Slot("{slot}")), slot: "{gone}")',
        f"Damage(to: Players, amount: Sum([N({m[2]}), Times(-1, {count})]))",
    ]


@more("condition", r"a card with the chosen name is revealed this way")
def named_in_hand(t: Text, m: re.Match[str]) -> str:
    s = seen(t)
    if not s.pile or s.pile.zone != "Hand" or "hoose a card name" not in t.cards.about:
        raise Refused(m[0])
    return f'Exists([In(Hand), OwnedBy({s.pile.of}), Chosen("name")])'


@first_rule(
    r"target player mills a card\. If a card with the chosen name was milled this way, you draw (\w+) cards\. Otherwise, you draw a card"
)
def named_and_milled(t: Text, m: re.Match[str]) -> list[str]:
    if "hoose a card name" not in t.cards.about:
        raise Refused(m[0])
    who, slot = t.player("target player"), t.new_slot()
    forget(t)
    milled = f'Compare(Count(Those(Slot("{slot}"), [Chosen("name")])), Ge, N(1))'
    return [
        f'Mill(who: {who}, slot: "{slot}")',
        f"If(cond: {milled}, then: [Draw(who: You, count: {t.amount(m[1])})], or_else: [Draw(who: You)])",
    ]


@first_rule(
    r"each (other player|player|opponent) may draw up to (\w+) cards(?:\. For each card less than \2 a player draws this way, that player gains (\d+) life)?"
)
def cards_or_life(t: Text, m: re.Match[str]) -> list[str]:
    """All of them choose, then all draw, and then all gain life. [CR 101.4, 121.2c, 608.2c]"""
    n, one, drawn = t.new_slot(), t.new_slot(), t.new_slot()
    many = int(number(m[2])[2:-1])
    forget(t)
    whom = {"player": "Players", "opponent": "Opponents"}.get(
        m[1], "All([Player, Not(Among(You))])"
    )
    if m[3] and whom != "Players":
        raise Refused(m[0])
    who, them = f'Slot("{one}")', 'Slot("them")'
    # Who draws at least one, at least two and so on.
    steps = [(i, t.new_slot()) for i in range(1, many + 1)]
    notes = [
        f'If(cond: Compare(Stored("{n}"), Ge, N({i})), then: [Note(what: Each([Slot("{s}"), {who}]), slot: "{s}")])'
        for i, s in steps
    ]
    each = [f'If(Is({them}, [Among(Slot("{s}"))]), N(1), N(0))' for _, s in steps]
    theirs = f'Count(Those(Slot("{drawn}"), [OwnedBy({them})]))'
    left = f"Sum([N({many}), Times(-1, {theirs})])"
    choose = f'ChooseNumber(who: {who}, max: N({many}), slot: "{n}")'
    out = [
        f'ForEach(what: {whom}, slot: "{one}", do: {listing([choose, *notes])})',
        f'Draw(who: {whom}, count: Sum({listing(each)}), slot: "{drawn}")',
    ]
    if not m[3]:
        return [out[0], f"Draw(who: {whom}, count: Sum({listing(each)}))"]
    return [*out, f"GainLife(who: Players, amount: Times({m[3]}, {left}))"]


@first_rule(
    r"reveal any number of ([a-z]+ cards) in your hand\. Return an? ([a-z]+ card) from your graveyard to your hand for each card revealed this way"
)
def shown_for_others(t: Text, m: re.Match[str]) -> list[str]:
    shown, back = t.new_slot(), t.new_slot()
    forget(t)
    n = f'Count(Slot("{shown}"))'
    kind = [*BURIED, *kind_of(t, m[2])]
    return [
        chooses("You", [*MINE, *kind_of(t, m[1])], "N(0)", ANY_NUMBER, shown, False, False),
        f'Reveal(what: Slot("{shown}"))',
        chooses("You", kind, n, n, back, False, False),
        f'Move(what: Slot("{back}"), to: Hand)',
    ]


@first_rule(r"draw a card for each (.+? you control), then discard that many cards")
def draw_and_discard_as_many(t: Text, m: re.Match[str]) -> list[str]:
    n = t.new_slot()
    count = f"Count(All({listing(t.filters(m[1]))}))"
    forget(t)
    return [
        f'Remember(slot: "{n}", value: {count})',
        f'Draw(who: You, count: Stored("{n}"))',
        f'Discard(who: You, count: Stored("{n}"))',
    ]


# ---- Graveyards ----


@first_rule(r"you may cast target card with the same name as that spell from your graveyard")
def namesake(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(") or t.targets:
        raise Refused(m[0])
    ref = f"Target({len(t.targets)})"
    t.targets.append(f"(what: [{', '.join(BURIED)}, NameOf(Triggering)])")
    t.players.append(False)
    forget(t)
    return [f"CastPaying(what: {ref})"]


@first_rule(
    r"you may exile it and collect evidence (\d+)\. If you do, return (?:~|this card) to the battlefield tapped"
)
def evidence_of_itself(t: Text, m: re.Match[str]) -> list[str]:
    if not re.match(r"Moves\(what: \[This\], from: Battlefield, to: Graveyard", t.when):
        raise Refused(m[0])
    slot = t.new_slot()
    forget(t)
    # It can't be both exiled by itself and part of the evidence. [CR 118.3]
    return [
        f'MayPay(cost: [Exile(what: [In(Graveyard), Among(Now(This))], slot: "{slot}"), CollectEvidence(N({m[1]}))], '
        f'then: [Move(what: Now(Slot("{slot}")), to: Battlefield, tapped: true)])'
    ]


@first_rule(
    r"target opponent puts a creature card of their choice from their graveyard onto the battlefield under your control"
)
def theirs_for_you(t: Text, m: re.Match[str]) -> list[str]:
    who, slot = t.player("target opponent"), t.new_slot()
    forget(t)
    return [
        f'Choose(who: {who}, from: [In(Graveyard), OwnedBy({who}), Type(Creature)], slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Battlefield)',
    ]


STRONGER = re.compile(
    r"Put target creature card from a graveyard onto the battlefield under your control\.\nSpell mastery — If (there are two or more instant and/or sorcery cards "
    r"in your graveyard), that creature enters with (two) additional (\+1/\+1) counters on it\."
)


@first_rule(
    r"If there are two or more instant and/or sorcery cards in your graveyard, that creature enters with two additional \+1/\+1 counters on it"
)
def read_with_the_line_before(t: Text, m: re.Match[str]) -> list[str]:
    """`stronger_from_the_grave` does it: it changes how the creature enters."""
    if not STRONGER.search(t.cards.about):
        raise Refused(m[0])
    return []


def stronger_from_the_grave(p: Parser, abilities: list[str]) -> list[str]:
    if not (m := STRONGER.search(p.about)):
        return abilities
    many = f"Compare(Count(All([{SPELLS}, {', '.join(BURIED)}])), Ge, N(2))"
    move = "Move(what: Target(0), to: Battlefield, under: You"
    if sum(a.count(f"{move})") for a in abilities) != 1:
        raise Refused(m[0])
    both = (
        f'If(cond: {many}, then: [{move}, counters: [("{m[3]}", {number(m[2])})])], '
        f"or_else: [{move})])"
    )
    return [a.replace(f"{move})", both) for a in abilities]


TOGETHER.append(stronger_from_the_grave)


@first_rule(
    r"put up to (\w+) target cards from an opponent's graveyard on top of their library in any order"
)
def on_top_of_theirs(t: Text, m: re.Match[str]) -> list[str]:
    ref = f"Target({len(t.targets)})"
    t.targets.append(
        f"(what: [In(Graveyard), OwnedBy(Opponents)], min: N(0), max: {t.amount(m[1])}, together: [SamePlayer])"
    )
    t.players.append(False)
    forget(t)
    return put(t, Cards(ref, True, "Graveyard", ""), Place("Library", order="any"))


@first_rule(
    r"choose up to (\w+) target permanent cards in graveyards that were put there from the battlefield this turn\. Return them to the battlefield tapped under "
    r"their owners' control\. You draw a card for each opponent who controls one or more of those permanents"
)
def saved(t: Text, m: re.Match[str]) -> list[str]:
    ref, slot = f"Target({len(t.targets)})", t.new_slot()
    lasting = ", ".join(kind_of(t, "permanent cards"))
    t.targets.append(
        f"(what: [{lasting}, In(Graveyard), Happened(when: Moves(from: Battlefield, to: Graveyard))], min: N(0), max: {t.amount(m[1])})"
    )
    t.players.append(False)
    forget(t)
    back = f'[Among(Slot("{slot}"))]'
    return [
        f'Move(what: {ref}, to: Battlefield, tapped: true, under: Owner, slot: "{slot}")',
        f"Draw(who: You, count: Count(Those(Opponents, [Player, Controls({back}, Ge, N(1))])))",
    ]


@first_rule(r"you may cast (?:this card|~) from your graveyard")
def itself_again(t: Text, m: re.Match[str]) -> list[str]:
    """While the ability resolves, whatever turn it is. It can only do so from there. [CR 113.6k]"""
    if (
        not t.when
        or t.when.startswith("Step(")
        or t.targets
        or t.works_in not in (None, "", "Graveyard")
    ):
        raise Refused(m[0])
    t.works_in = "Graveyard"
    forget(t)
    return ["CastPaying(what: This)"]


@more("condition", r"an? ([a-z ]+ card) left your graveyard this turn")
def something_left(t: Text, m: re.Match[str]) -> str:
    f = listing([*kind_of(t, m[1]), "OwnedBy(You)", "Not(Token)"])
    return f"Happened(when: Moves(what: {f}, from: Graveyard))"


@first_rule(
    r"you may search your library for an? ([^.]+? card), reveal that card, put it into your hand, then shuffle\. If you do, you skip your draw step this turn"
)
def instead_of_drawing(t: Text, m: re.Match[str]) -> list[str]:
    slot, kind = t.new_slot(), listing(kind_of(t, m[1]))
    forget(t)
    does = [
        f'Search(what: {kind}, reveal: true, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Hand)',
        "Shuffle()",
        *no_draw_step(t, m),
    ]
    return [f"May(then: {listing(does)})"]


@first_rule(r"put a (\+1/\+1) counter on that creature for each card you've discarded this turn")
def for_each_discarded(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Attacks(") or t.targets or t.together:
        raise Refused(m[0])
    n = t.value("the number of cards you've discarded this turn")
    return [f'PutCounters(kind: "{m[1]}", count: {n}, on: Triggering)']


@more("value", r"the number of basic land types among lands you control")
def domain(t: Text, m: re.Match[str]) -> str:
    return "BasicLandTypes(All([Type(Land), ControlledBy(You)]))"


@first_rule(
    r"for each (.+? cards?) in target opponent's graveyard, add \{C\} and you gain (\d+) life"
)
def spoils(t: Text, m: re.Match[str]) -> list[str]:
    who, n = t.player("target opponent"), t.new_slot()
    f = listing(["In(Graveyard)", f"OwnedBy({who})", *kind_of(t, m[1])])
    forget(t)
    return [
        f'Remember(slot: "{n}", value: Count(All({f})))',
        f'AddManaOf(choices: These([Colorless]), count: Stored("{n}"))',
        f'GainLife(who: You, amount: Times({m[2]}, Stored("{n}")))',
    ]


# ---- Exile ----


@first_rule(
    r"you may cast a spell with mana value X from among cards exiled with ~ without paying its mana cost"
)
def as_dear_as_x(t: Text, m: re.Match[str]) -> list[str]:
    forget(t)
    return [f"CastFree(what: Those({EXILED}, [In(Exile)]), only: [ManaValue(Eq, {t.amount('X')})])"]


@first_rule(r"exile a card from the top of your library face down for each opponent you have")
def one_for_each_opponent(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    return [f'Move(what: Top(count: Count(Opponents)), to: Exile, face_down: (), slot: "{slot}")']


# ---- Sacrifice ----


@first_rule(
    r"sacrifice any number of other creatures, then exile the top X cards of your library, where X is their total power"
)
def strength_into_cards(t: Text, m: re.Match[str]) -> list[str]:
    these, gone, slot = t.new_slot(), t.new_slot(), t.new_slot()
    f = ["Type(Creature)", "ControlledBy(You)", "Other"]
    out = [
        chooses("You", f, "N(0)", ANY_NUMBER, these, False, False),
        f'Sacrifice(who: You, what: [Among(Slot("{these}"))], count: Count(Slot("{these}")), slot: "{gone}")',
        f'Move(what: Top(count: Power(Slot("{gone}"))), to: Exile, slot: "{slot}")',
    ]
    cards = Cards(f'Slot("{slot}")', True, "Exile", "You", "exiled")
    remember(t, pile=cards, taken=(), one=cards, fresh=True)
    return out


# ---- The end of the game ----


@first_rule(
    r"If there are no (\w+) counters on ~, the player with the highest life total wins the game\. If two or more players are tied for highest life total, the game is a draw"
)
def the_healthiest_wins(t: Text, m: re.Match[str]) -> list[str]:
    n, best = t.new_slot(), t.new_slot()
    ends = [
        f'Remember(slot: "{n}", value: Most(of: Players, each: Life(Slot("it"))))',
        f'Note(what: Those(Players, [Life(Ge, Stored("{n}"))]), slot: "{best}")',
        f'If(cond: Compare(Count(Slot("{best}")), Ge, N(2)), then: [DrawGame], or_else: [WinGame(Slot("{best}"))])',
    ]
    return [f'If(cond: Compare(Counters("{m[1]}", This), Eq, N(0)), then: {listing(ends)})']


# ---- Drawing something else instead ----


@more(
    "static",
    r"If you would draw a card, look at the top three cards of your library instead\. Put one of those cards into your hand and the rest on the bottom of your "
    r"library in any order\.",
)
def best_of_three(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        'Replace(would: Draw(who: You), does: [Do([Note(what: Top(count: N(3)), slot: "it"), Reveal(what: Slot("it"), to: You), '
        'Choose(from: [In(Library), Among(Slot("it"))], slot: "it 2"), Move(what: Slot("it 2"), to: Hand), '
        'Move(what: Those(Slot("it"), [Not(Among(Slot("it 2")))]), to: Library, bottom: true)])])'
    ]


@more(
    "static",
    r"If you would draw a card, reveal the top card of your library instead\. If it's a creature card, put it into your graveyard\. Otherwise, draw a card\.",
)
def creatures_are_buried(p: Parser, m: re.Match[str]) -> list[str]:
    # It is the same draw, which this doesn't replace again. [CR 614.5]
    return [
        'Replace(would: Draw(who: You), does: [Do([Note(what: Top(), slot: "it"), Reveal(what: Slot("it")), '
        'If(cond: Is(Slot("it"), [Type(Creature)]), then: [Move(what: Slot("it"), to: Graveyard)], or_else: [Draw(who: You)])])])'
    ]


@rule(r"you skip your draw step this turn")
def no_draw_step(t: Text, m: re.Match[str]) -> list[str]:
    """If that is over, nothing happens. [CR 614.10]"""
    return ["Rules(rules: [Replace(would: Step(step: Draw, whose: You), does: [Do([])])])"]
