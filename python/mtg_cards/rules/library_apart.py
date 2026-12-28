"""Cards between zones: another round of what only one or two cards say."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, line_rule, listing, more
from .library import (
    ANY_NUMBER,
    Cards,
    chooses,
    first_rule,
    kind_of,
    remember,
    seen,
)

BOTTOM = "to: Library, bottom: true, random: true"


def forget(t: Text) -> None:
    remember(t, pile=None, taken=(), one=None)


# ---- Hands ----


@first_rule(
    r"(target (?:player|opponent)) reveals a number of cards from their hand equal to ([^.]+)\. You choose one of (?:them|those cards)\. That player discards that "
    r"card"
)
def one_of_so_many(t: Text, m: re.Match[str]) -> list[str]:
    who, n = t.player(m[1]), t.value(m[2])
    shown, one = t.new_slot(), t.new_slot()
    forget(t)
    hand = ["In(Hand)", f"OwnedBy({who})"]
    return [
        chooses(who, hand, n, n, shown, False, False),
        f'Reveal(what: Slot("{shown}"))',
        chooses("You", [*hand, f'Among(Slot("{shown}"))'], "N(1)", "N(1)", one, False, False),
        f'Discard(who: {who}, these: Some(Slot("{one}")))',
    ]


@first_rule(r"any number of target players each discard a number of cards equal to ([^.]+)")
def all_of_them_discard(t: Text, m: re.Match[str]) -> list[str]:
    n, ref = t.value(m[1]), f"Target({len(t.targets)})"
    t.targets.append("(what: [Player], min: N(0), max: N(99))")
    t.players.append(True)
    forget(t)
    return [f"Discard(who: {ref}, count: {n})"]


@first_rule(
    r"target player draws cards equal to the number of cards in their hand, then discards that many cards"
)
def twice_the_hand(t: Text, m: re.Match[str]) -> list[str]:
    who, n = t.player("target player"), t.new_slot()
    forget(t)
    return [
        f'Remember(slot: "{n}", value: HandSize({who}))',
        f'Draw(who: {who}, count: Stored("{n}"))',
        f'Discard(who: {who}, count: Stored("{n}"))',
    ]


@more("value", r"the number of cards in the hand of the opponent with the most cards in hand")
def fullest_hand(t: Text, m: re.Match[str]) -> str:
    return 'Most(of: Opponents, each: HandSize(Slot("it")))'


@first_rule(
    r"draw a card for each (.+?) target player controls, then draw a card for each \1 another target player controls"
)
def one_and_another(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    f = t.filters(m[1])
    t.targets += ["(what: [Player])", "(what: [Player, Not(Among(Target(0)))])"]
    t.players += [True, True]
    forget(t)
    return [
        f"Draw(who: You, count: Count(All({listing([*f, f'ControlledBy(Target({i}))'])})))"
        for i in (0, 1)
    ]


@first_rule(r"draw a card, then discard a card unless (?:~|his|her) additional cost was paid")
def unless_it_was_paid(t: Text, m: re.Match[str]) -> list[str]:
    if "As an additional cost to cast this spell, you may " not in t.cards.about:
        raise Refused(m[0])
    forget(t)
    return ["Draw(who: You)", 'If(cond: Not(Paid("extra")), then: [Discard(who: You)])']


@first_rule(
    r"you may draw X cards, where X is ([^.]+)\. If you draw one or more cards this way, discard (\w+) cards"
)
def for_a_price(t: Text, m: re.Match[str]) -> list[str]:
    n, slot = t.value(m[1]), t.new_slot()
    forget(t)
    drawn = f'Compare(Count(Slot("{slot}")), Ge, N(1))'
    return [
        f'May(then: [Draw(who: You, count: {n}, slot: "{slot}"), '
        f"If(cond: {drawn}, then: [Discard(who: You, count: {t.amount(m[2])})])])"
    ]


@more("value", r"the number of colors of mana spent to cast this spell")
def colors_paid(t: Text, m: re.Match[str]) -> str:
    return "ColorsSpent"


# ---- Your library ----


@first_rule(
    r"reveal cards from the top of your library until you reveal a nonland card\. Put the revealed cards on the bottom of your library in a random order\. "
    r"When you reveal a nonland card this way, ~ deals damage equal to that card's mana value to (any target)"
)
def calibrated(t: Text, m: re.Match[str]) -> list[str]:
    pile, one, n = t.new_slot(), t.new_slot(), t.new_slot()
    forget(t)
    found = f'Those(Slot("{pile}"), [Not(Type(Land))])'
    hit = "(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: X)])"
    return [
        f'Note(what: TopUntil(what: [Not(Type(Land))]), slot: "{pile}")',
        f'Reveal(what: Slot("{pile}"))',
        f'Note(what: {found}, slot: "{one}")',
        f'Remember(slot: "{n}", value: ManaValue(Slot("{one}")))',
        f'If(cond: Is(Slot("{one}"), []), then: [Reflexive(x: Stored("{n}"), body: {hit})])',
        f'Move(what: Slot("{pile}"), {BOTTOM})',
    ]


@first_rule(
    r"look at the top (\w+) cards of your library\. You may reveal a creature card from among them\. If that card has mana value (\d+) or less, you may put it "
    r"onto the battlefield and it gains haste until end of turn\. If you didn't put the revealed card onto the battlefield this way, put it into your hand\. "
    r"Put the rest on the bottom of your library in a random order"
)
def out_or_to_the_hand(t: Text, m: re.Match[str]) -> list[str]:
    pile, one, new = t.new_slot(), t.new_slot(), t.new_slot()
    forget(t)
    f = ["In(Library)", f'Among(Slot("{pile}"))', "Type(Creature)"]
    card = f'Slot("{one}")'
    enter = (
        f'May(then: [Move(what: {card}, to: Battlefield, slot: "{new}"), '
        f'Lasting(what: Slot("{new}"), does: [Gain([Keyword(Haste)])])])'
    )
    return [
        f'Note(what: Top(count: {t.amount(m[1])}), slot: "{pile}")',
        f'Reveal(what: Slot("{pile}"), to: You)',
        chooses("You", f, "N(0)", "N(1)", one, False, False),
        f"Reveal(what: {card})",
        f"If(cond: Is({card}, [ManaValue(Le, N({m[2]}))]), then: [{enter}])",
        f"Move(what: Those({card}, [In(Library)]), to: Hand)",
        f'Move(what: Those(Slot("{pile}"), [In(Library)]), {BOTTOM})',
    ]


@first_rule(
    r"reveal the top (\w+) cards of your library\. Target opponent may choose to put those cards into your hand\. If they don't, put those cards into your "
    r"graveyard and draw (\w+) cards"
)
def as_they_like(t: Text, m: re.Match[str]) -> list[str]:
    pile, who = t.new_slot(), t.player("target opponent")
    forget(t)
    cards = f'Slot("{pile}")'
    return [
        f'Note(what: Top(count: {t.amount(m[1])}), slot: "{pile}")',
        f"Reveal(what: {cards})",
        f"May(who: {who}, then: [Move(what: {cards}, to: Hand)], or_else: "
        f"[Move(what: {cards}, to: Graveyard), Draw(who: You, count: {t.amount(m[2])})])",
    ]


@first_rule(
    r"reveal the top card of your library\. If it's an? ([A-Z][a-z]+) card, remove that creature from combat\. Then put the revealed card on the bottom of your "
    r"library"
)
def lost(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Attacks(") or t.together or t.targets:
        raise Refused(m[0])
    slot = t.new_slot()
    forget(t)
    return [
        f'Note(what: Top(), slot: "{slot}")',
        f'Reveal(what: Slot("{slot}"))',
        f'If(cond: Is(Slot("{slot}"), [{t.subtype(m[1])}]), then: [RemoveFromCombat(Triggering)])',
        f'Move(what: Slot("{slot}"), to: Library, bottom: true)',
    ]


@first_rule(
    r"choose a creature type\. Reveal cards from the top of your library until you reveal a creature card of that type\. Put that card onto the battlefield and "
    r"shuffle the rest into your library"
)
def shifted(t: Text, m: re.Match[str]) -> list[str]:
    pile = t.new_slot()
    forget(t)
    f = '[Type(Creature), Chosen("type")]'
    return [
        'ChooseWord(from: Any(CreatureType), slot: "type")',
        f'Note(what: TopUntil(what: {f}), slot: "{pile}")',
        f'Reveal(what: Slot("{pile}"))',
        f'Move(what: Those(Slot("{pile}"), {f}), to: Battlefield)',
        "Shuffle()",
    ]


@first_rule(
    r"choose a creature type\. Reveal the top card of your library\. If that card is a creature card of the chosen type, put it into your hand\. Otherwise, put "
    r"it into your graveyard"
)
def kin_or_not(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    move = f'Move(what: Slot("{slot}"), to: '
    return [
        'ChooseWord(from: Any(CreatureType), slot: "type")',
        f'Note(what: Top(), slot: "{slot}")',
        f'Reveal(what: Slot("{slot}"))',
        f'If(cond: Is(Slot("{slot}"), [Type(Creature), Chosen("type")]), then: [{move}Hand)], or_else: [{move}Graveyard)])',
    ]


# ---- Others' libraries ----


@first_rule(
    r"exile (target .+?)\. That player reveals cards from the top of their library until a creature card is revealed\. The player puts that card onto the "
    r"battlefield, then shuffles the rest into their library"
)
def born_again(t: Text, m: re.Match[str]) -> list[str]:
    if not m[1].endswith("an opponent controls"):
        raise Refused(m[0])
    ref, who, pile = t.target(m[1]), t.new_slot(), t.new_slot()
    forget(t)
    player = f'Slot("{who}")'
    return [
        f'Note(what: Controller({ref}), slot: "{who}")',
        f"Move(what: {ref}, to: Exile)",
        f'Note(what: TopUntil(of: {player}, what: [Type(Creature)]), slot: "{pile}")',
        f'Reveal(what: Slot("{pile}"))',
        f'Move(what: Those(Slot("{pile}"), [Type(Creature)]), to: Battlefield, under: Owner)',
        f"Shuffle(who: {player})",
    ]


@first_rule(
    r"target opponent reveals the top (\w+) cards of their library, may put a creature card from among them onto the battlefield, then puts the rest into their "
    r"graveyard\. You do the same with the top \1 cards of your library\. If two creatures are put onto the battlefield this way, those creatures fight each other"
)
def feud(t: Text, m: re.Match[str]) -> list[str]:
    who, n = t.player("target opponent"), t.amount(m[1])
    forget(t)
    out: list[str] = []
    new: list[str] = []
    for p, of in ((who, f"of: {who}, "), ("You", "")):
        pile, one, there = t.new_slot(), t.new_slot(), t.new_slot()
        f = ["In(Library)", f'Among(Slot("{pile}"))', "Type(Creature)"]
        out += [
            f'Note(what: Top({of}count: {n}), slot: "{pile}")',
            f'Reveal(what: Slot("{pile}"))',
            chooses(p, f, "N(0)", "N(1)", one, False, False),
            f'Move(what: Slot("{one}"), to: Battlefield, under: Owner, slot: "{there}")',
            f'Move(what: Those(Slot("{pile}"), [In(Library)]), to: Graveyard)',
        ]
        new.append(f'Slot("{there}")')
    both = " , ".join(f"Exists([Type(Creature), Among({x})])" for x in new).replace(" ,", ",")
    return [*out, f"If(cond: AllOf([{both}]), then: [Fight({new[0]}, {new[1]})])"]


# ---- Graveyards ----


@first_rule(
    r"shuffle all ([a-z ]+ cards) from target player's graveyard into that player's library"
)
def buried_no_more(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("target player")
    f = listing(["In(Graveyard)", f"OwnedBy({who})", *kind_of(t, m[1])])
    forget(t)
    # It is shuffled even if there is no such card. [CR 701.24d]
    return [f"Move(what: All({f}), to: Library)", f"Shuffle(who: {who})"]


@first_rule(
    r"choose a creature type\. Shuffle all creature cards of that type from your graveyard into your library"
)
def kin_in_the_library(t: Text, m: re.Match[str]) -> list[str]:
    forget(t)
    return [
        'ChooseWord(from: Any(CreatureType), slot: "type")',
        'Move(what: All([In(Graveyard), OwnedBy(You), Type(Creature), Chosen("type")]), to: Library)',
        "Shuffle()",
    ]


@first_rule(r"exile all creatures and graveyards")
def nothing_left(t: Text, m: re.Match[str]) -> list[str]:
    forget(t)
    return ["Move(what: Each([All([Type(Creature)]), All([In(Graveyard)])]), to: Exile)"]


@first_rule(r"each opponent chooses (\w+) cards in their graveyard and exiles the rest")
def all_but_some(t: Text, m: re.Match[str]) -> list[str]:
    kept, n = t.new_slot(), t.amount(m[1])
    forget(t)
    f = ["In(Graveyard)", "OwnedBy(Opponents)"]
    return [
        chooses("Opponents", f, n, n, kept, False, False),
        f"Move(what: All({listing([*f, f'Not(Among(Slot({chr(34)}{kept}{chr(34)})))'])}), to: Exile)",
    ]


@first_rule(
    r"exile it\. If you do, exile the top card of your library\. (Until the end of your next turn|Until end of turn), you may play one of those cards"
)
def one_of_the_two(t: Text, m: re.Match[str]) -> list[str]:
    if not re.match(r"Moves\(what: \[This\], from: Battlefield, to: Graveyard", t.when):
        raise Refused(m[0])
    this, top = t.new_slot(), t.new_slot()
    forget(t)
    until = ", until: EndOfNextTurn(You)" if "next" in m[1] else ""
    both = f'Each([Slot("{this}"), Slot("{top}")])'
    return [
        f'Move(what: Now(This), to: Exile, slot: "{this}")',
        f'If(cond: Exists([In(Exile), Among(Slot("{this}"))]), then: [Move(what: Top(), to: Exile, slot: "{top}"), '
        f"Rules(rules: [MayPlay(what: {both}, once: true)]{until})])",
    ]


# ---- Permanents ----


@first_rule(
    r"choose target player\. Return half the creatures they control to their owner's hand, rounded up"
)
def half_of_them(t: Text, m: re.Match[str]) -> list[str]:
    who, slot = t.player("target player"), t.new_slot()
    f = ["Type(Creature)", f"ControlledBy({who})"]
    forget(t)
    n = f"Half(of: Count(All({listing(f)})), up: true)"
    return [
        chooses("You", f, n, n, slot, False, False),
        f'Move(what: Slot("{slot}"), to: Hand)',
    ]


@first_rule(
    r"you may return any number of creatures that (saddled|crewed) it this turn to their owner's hand"
)
def riders_home(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Attacks(what: [This") or t.targets:
        raise Refused(m[0])
    slot = t.new_slot()
    act = "Saddle" if m[1] == "saddled" else "Crew"
    forget(t)
    f = ["Type(Creature)", f"TappedFor({act}, This)"]
    return [
        chooses("You", f, "N(0)", ANY_NUMBER, slot, False, False),
        f'Move(what: Slot("{slot}"), to: Hand)',
    ]


@first_rule(r"mill a card for each ([a-z]+) counter on ~")
def one_for_each_counter(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    cards = Cards(f'Slot("{slot}")', True, "Graveyard", "You", "milled")
    remember(t, pile=cards, taken=(), one=cards)
    return [f'Mill(who: You, count: Counters("{m[1]}", This), slot: "{slot}")']


@first_rule(
    r"put target face-up card they own in exile on the bottom of their library\. If you do, (.+)"
)
def out_of_time(t: Text, m: re.Match[str]) -> list[str]:
    if not re.match(r"Damage\(.*to: \[Player\]", t.when) or t.targets or ". " in m[1]:
        raise Refused(m[0])
    t.targets.append("(what: [In(Exile), OwnedBy(TriggeringOther), Not(FaceDown)])")
    t.players.append(False)
    forget(t)
    t.subject = None
    # Without a target the ability isn't there any more, and nothing keeps it from being put there.
    return ["Move(what: Target(0), to: Library, bottom: true)", *t.effects(m[1] + ".")]


@first_rule(r"If the creature an opponent controls would die this turn, exile it instead")
def theirs_is_exiled(t: Text, m: re.Match[str]) -> list[str]:
    theirs = [
        i
        for i, x in enumerate(t.targets)
        if "Not(ControlledBy(You))" in x or "ControlledBy(Opponents)" in x
    ]
    if len(theirs) != 1:
        raise Refused(m[0])
    what = f"[Among(Target({theirs[0]}))]"
    return [
        f"Rules(rules: [Replace(would: Move(what: {what}, from: Battlefield, to: Graveyard), does: [To(zone: Exile)])])"
    ]


# ---- What depends on graveyards, exile and hands ----


@more("condition", r"a card is put into exile this way")
def something_exiled(t: Text, m: re.Match[str]) -> str:
    s = seen(t)
    if not s.pile or s.pile.how != "exiled":
        if len(t.targets) != 1 or "In(Graveyard)" not in t.targets[0]:
            raise Refused(m[0])
        return "Exists([In(Exile), Among(Now(Target(0)))])"
    return f"Exists([In(Exile), Among({s.pile.ref})])"


@more("condition", r"there are five or more mana values among cards in your graveyard")
def five_values(t: Text, m: re.Match[str]) -> str:
    return "Compare(Different(ManaValue, All([In(Graveyard), OwnedBy(You)])), Ge, N(5))"


@line_rule(r"This spell has flash as long as (.+)\.")
def flash_if(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"AsThoughFlash(of: This, only_if: {Text(p).condition(m[1])})"]


@line_rule(r"(?:Spell mastery — )?If (.+), this spell can't be countered\.")
def safe_if(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Cant(what: BeCountered([This]), only_if: {Text(p).condition(m[1])})"]


KINDS = r"[A-Z][a-z]+(?:, [A-Z][a-z]+)+, or [A-Z][a-z]+"


@first_rule(rf"If you control an? ({KINDS}), (.+)")
def one_of_these(t: Text, m: re.Match[str]) -> list[str]:
    if ". " in m[2]:
        raise Refused(m[0])
    kinds = [t.subtype(x) for x in re.split(r", (?:or )?", m[1])]
    cond = f"Exists([OneOf({listing(kinds)}), ControlledBy(You)])"
    t.subject = None
    return [f"If(cond: {cond}, then: {listing(t.effects(m[2] + '.'))})"]


@more("condition", r"there are five basic land types among lands you control")
def every_type(t: Text, m: re.Match[str]) -> str:
    return "Compare(BasicLandTypes(All([Type(Land), ControlledBy(You)])), Ge, N(5))"


@first_rule(
    r"If (\{[WUBRG]\}) was spent to cast this spell, that spell's controller mills X cards, where X is the spell's mana value"
)
def forgotten_too(t: Text, m: re.Match[str]) -> list[str]:
    if len(t.targets) != 1 or "In(Stack)" not in t.targets[0] or "max" in t.targets[0]:
        raise Refused(m[0])
    cond = t.condition(f"{m[1]} was spent to cast this spell")
    mill = "Mill(who: Controller(Target(0)), count: ManaValue(Target(0)))"
    return [f"If(cond: {cond}, then: [{mill}])"]
