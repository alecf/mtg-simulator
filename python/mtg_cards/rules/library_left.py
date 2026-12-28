"""Cards between zones: single cards again, now that the engine has words for them."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, listing, more, rule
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
HAND = "All([In(Hand), OwnedBy({0})])"


def forget(t: Text) -> None:
    remember(t, pile=None, taken=(), one=None)


def slots(t: Text, n: int) -> list[str]:
    return [t.new_slot() for _ in range(n)]


# ---- What is exiled or revealed, and how big it is ----


@first_rule(
    r"exile the top card of your library\. If it's a creature card, ~ gets \+X/\+Y until end of turn, where X is the exiled creature card's power "
    r"and Y is its toughness"
)
def as_big_as_it(t: Text, m: re.Match[str]) -> list[str]:
    forget(t)
    size = 'Boost(power: Power(Slot("gone")), toughness: Toughness(Slot("gone")))'
    return [
        'Move(what: Top(), to: Exile, slot: "gone")',
        f'If(cond: Is(Slot("gone"), [Type(Creature)]), then: [Lasting(what: This, does: [{size}])])',
    ]


@rule(
    r"(target creature)'s controller reveals a card at random from their hand\. ~ deals damage to that creature and that player equal to the revealed card's "
    r"mana value"
)
def friendly_fire(t: Text, m: re.Match[str]) -> list[str]:
    ref, one = t.target(m[1]), t.new_slot()
    forget(t)
    who = f"Controller({ref})"
    return [
        f'Choose(from: [In(Hand), OwnedBy({who})], random: true, slot: "{one}")',
        f'Reveal(what: Slot("{one}"))',
        f'Damage(to: Each([{ref}, {who}]), amount: ManaValue(Slot("{one}")))',
    ]


@rule(
    r"(target player) reveals a card at random from their hand\. If it's a land card, that player discards it unless they pay 1 life\. If it isn't a land card, "
    r"the player discards it unless they pay life equal to its mana value"
)
def or_pay_for_it(t: Text, m: re.Match[str]) -> list[str]:
    ref, one = t.target(m[1]), t.new_slot()
    forget(t)
    card = f'Slot("{one}")'
    lost = f"or_else: [Discard(who: {ref}, these: {card})]"

    def unless(life: str) -> str:
        return f"[MayPay(who: {ref}, cost: [Life({life})], {lost})]"

    # With an empty hand there is nothing to pay for.
    asked = f"If(cond: Is({card}, [Type(Land)]), then: {unless('N(1)')}, or_else: {unless(f'ManaValue({card})')})"
    return [
        f'Choose(from: [In(Hand), OwnedBy({ref})], random: true, slot: "{one}")',
        f"Reveal(what: {card})",
        f"If(cond: Is({card}, []), then: [{asked}])",
    ]


@more("value", r"the number of (white|blue|black|red|green) cards in (?:their|that player's) hand")
def so_many_of_that_color(t: Text, m: re.Match[str]) -> str:
    who = t.player("that player")
    return f"Count(All([In(Hand), OwnedBy({who}), {', '.join(kind_of(t, f'{m[1]} cards'))}]))"


# ---- Discarding ----


@rule(r"(counter target [^.]*?spell[^.]*? unless its controller pays [^.]+)\. That player ([^.]+)")
def that_player_too(t: Text, m: re.Match[str]) -> list[str]:
    """Whether they pay or not, and also if it can't be countered. [CR 608.2h]"""
    first = t.clause(m[1])
    if len(t.targets) != 1 or re.search(r"\b(?:you|your|~|it|its|this way)\b", m[2]):
        raise Refused(m[0])
    forget(t)
    t.that_player, t.subject, t.it = "Controller(Target(0))", None, None
    return [*first, *t.effects(f"That player {m[2]}.")]


@first_rule(
    r"(target player) discards (\w+) cards, then draws as many cards as they discarded this way"
)
def as_many_as_discarded(t: Text, m: re.Match[str]) -> list[str]:
    ref, slot = t.target(m[1]), t.new_slot()
    forget(t)
    return [
        f'Discard(who: {ref}, count: {t.amount(m[2])}, slot: "{slot}")',
        f'Draw(who: {ref}, count: Count(Slot("{slot}")))',
    ]


@first_rule(
    r"discard any number of cards\. Target player reveals their hand, then you choose a nonland card from it for each card discarded this way\. "
    r"That player discards those cards"
)
def one_for_each_discarded(t: Text, m: re.Match[str]) -> list[str]:
    """What is discarded is only what is there: all of them, if you discard more."""
    ref = t.target("target player")
    mine, theirs = slots(t, 2)
    forget(t)
    n = f'Count(Slot("{mine}"))'
    f = ["In(Hand)", f"OwnedBy({ref})", "Not(Type(Land))"]
    return [
        chooses("You", ["In(Hand)", "OwnedBy(You)"], "N(0)", ANY_NUMBER, mine, False, False),
        f'Discard(who: You, these: Slot("{mine}"))',
        f"Reveal(what: {HAND.format(ref)})",
        chooses("You", f, n, n, theirs, False, False),
        f'Discard(who: {ref}, these: Slot("{theirs}"))',
    ]


@first_rule(
    r"reveal your hand and discard a card of (target opponent)'s choice\. Then that player reveals their hand and discards a card of your choice"
)
def one_of_each_others(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target(m[1])
    mine, theirs = slots(t, 2)
    forget(t)
    return [
        f"Reveal(what: {HAND.format('You')})",
        f'Choose(who: {ref}, from: [In(Hand), OwnedBy(You)], slot: "{mine}")',
        f'Discard(who: You, these: Slot("{mine}"))',
        f"Reveal(what: {HAND.format(ref)})",
        f'Choose(from: [In(Hand), OwnedBy({ref})], slot: "{theirs}")',
        f'Discard(who: {ref}, these: Slot("{theirs}"))',
    ]


@first_rule(
    r"(target player) reveals their hand and discards all cards of each of the sacrificed creature's colors"
)
def all_of_its_colors(t: Text, m: re.Match[str]) -> list[str]:
    ref, gone = t.target(m[1]), t.thing("the sacrificed creature")
    forget(t)
    return [
        f"Reveal(what: {HAND.format(ref)})",
        f"Discard(who: {ref}, these: All([In(Hand), OwnedBy({ref}), SharesColor({gone})]))",
    ]


@first_rule(
    r"(target player) reveals their hand\. That player discards all nonland cards with the same name as another card in their hand"
)
def all_but_the_single_ones(t: Text, m: re.Match[str]) -> list[str]:
    """All are found before any is discarded."""
    ref = t.target(m[1])
    those, one = slots(t, 2)
    forget(t)
    here = f"In(Hand), OwnedBy({ref})"
    twin = f'Exists([{here}, NameOf(Slot("{one}")), Not(Among(Slot("{one}")))])'
    note = f'Note(what: Each([Slot("{those}"), Slot("{one}")]), slot: "{those}")'
    return [
        f"Reveal(what: {HAND.format(ref)})",
        f'Note(what: Each([]), slot: "{those}")',
        f'ForEach(what: All([{here}, Not(Type(Land))]), slot: "{one}", do: [If(cond: {twin}, then: [{note}])])',
        f'Discard(who: {ref}, these: Slot("{those}"))',
    ]


@first_rule(
    r"(target player) discards a card at random\. Then that player discards another card at random unless they pay (\{\d+\})"
)
def and_another_unless(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target(m[1])
    forget(t)
    once = f"Discard(who: {ref}, random: true)"
    return [once, f'MayPay(who: {ref}, cost: [Mana("{m[2]}")], or_else: [{once}])']


@first_rule(
    r"you may put a card that has an Adventure that player owns from exile into that player's graveyard"
)
def out_of_exile(t: Text, m: re.Match[str]) -> list[str]:
    who, slot = t.player("that player"), t.new_slot()
    forget(t)
    one = f'Choose(from: [In(Exile), OwnedBy({who}), HasAdventure], slot: "{slot}")'
    return [f'May(then: [{one}, Move(what: Slot("{slot}"), to: Graveyard)])']


@more(
    "static",
    r"If an effect causes you to discard a card, discard it, but you may put it on top of your library instead of into your graveyard\.",
)
def on_top_instead(p: Parser, m: re.Match[str]) -> list[str]:
    """Not if it is discarded to pay for something or in the cleanup step."""
    return [
        "Replace(would: Move(what: [OwnedBy(You)], to: Graveyard, discard: true, caused_by: Some(Players)), may: true, does: [To(zone: Library)])"
    ]


# ---- Both a hand and a graveyard, and all with a name ----


@rule(r"exile all cards from (target player|target opponent)'s hand and graveyard")
def hand_and_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target(m[1])
    forget(t)
    both = ", ".join(f"All([In({z}), OwnedBy({ref})])" for z in ("Hand", "Graveyard"))
    return [f"Move(what: Each([{both}]), to: Exile)"]


@first_rule(
    r"exile all cards from (target player)'s graveyard other than basic land cards\. For each card exiled this way, search that player's library for all cards "
    r"with the same name as that card and exile them\. Then that player shuffles"
)
def their_likes_as_well(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target(m[1])
    gone, found = slots(t, 2)
    forget(t)
    basic = "AllOf([Type(Land), Supertype(Basic)])"
    return [
        f'Move(what: All([In(Graveyard), OwnedBy({ref}), Not({basic})]), to: Exile, slot: "{gone}")',
        f'Search(of: {ref}, what: [NameOf(Slot("{gone}"))], max: {ANY_NUMBER}, slot: "{found}")',
        f'Move(what: Slot("{found}"), to: Exile)',
        f"Shuffle(who: {ref})",
    ]


@first_rule(
    r"exile target nonland card from a graveyard, all other cards from graveyards with the same name as that card, and all permanents with that name"
)
def that_name_everywhere(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target("target nonland card from a graveyard")
    forget(t)
    return [
        f"Move(what: Each([{ref}, All([In(Graveyard), NameOf({ref})]), All([NameOf({ref})])]), to: Exile)"
    ]


@first_rule(
    r"(exile target enchantment)\. If the exiled card is a God card, (search its controller's graveyard, hand, and library for any number of cards with the "
    r"same name as that card and exile them\. Then that player shuffles)"
)
def only_for_a_god(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target("target enchantment")
    gone, found = slots(t, 2)
    forget(t)
    who = f"Controller({ref})"
    search = (
        f'Search(of: {who}, zones: [Graveyard, Hand, Library], what: [NameOf(Slot("{gone}"))], '
        f'max: {ANY_NUMBER}, up_to: true, slot: "{found}")'
    )
    does = [search, f'Move(what: Slot("{found}"), to: Exile)', f"Shuffle(who: {who})"]
    return [
        f'Move(what: {ref}, to: Exile, slot: "{gone}")',
        f'If(cond: Is(Slot("{gone}"), [Subtype("God")]), then: {listing(does)})',
    ]


@first_rule(
    r"search your library for a nonland card and reveal it\. Each opponent who cast a spell this turn with the same name as that card loses (\d+) life\. "
    r"Then shuffle"
)
def who_cast_the_same(t: Text, m: re.Match[str]) -> list[str]:
    """They lose it at the same time."""
    found, one, those = slots(t, 3)
    forget(t)
    cast = f'Happened(when: Casts(who: Slot("{one}"), what: [NameOf(Slot("{found}"))]))'
    note = f'Note(what: Each([Slot("{those}"), Slot("{one}")]), slot: "{those}")'
    return [
        f'Search(what: [Not(Type(Land))], reveal: true, slot: "{found}")',
        f'If(cond: Is(Slot("{found}"), []), then: [Note(what: Each([]), slot: "{those}"), '
        f'ForEach(what: Opponents, slot: "{one}", do: [If(cond: {cast}, then: [{note}])]), '
        f'LoseLife(who: Slot("{those}"), amount: N({m[1]}))])',
        "Shuffle()",
    ]


@first_rule(
    r"counter it if a card with the same name is in a graveyard or a nontoken permanent with the same name is on the battlefield"
)
def if_there_is_one_already(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(") or t.targets:
        raise Refused(m[0])
    there = "Exists([In(Graveyard), NameOf(Triggering)]), Exists([Not(Token), NameOf(Triggering)])"
    return [f"If(cond: AnyOf([{there}]), then: [Counter(Triggering)])"]


@first_rule(r"counter target spell with the same name as a card exiled with ~")
def of_an_exiled_name(t: Text, m: re.Match[str]) -> list[str]:
    those = t.thing("cards exiled with ~")
    t.targets.append(f"(what: [In(Stack), Spell, NameOf({those})])")
    t.players.append(False)
    return [f"Counter(Target({len(t.targets) - 1}))"]


@rule(
    r"choose (target permanent an opponent controls)\. Search that player's library for a card with the same name and put it onto the battlefield under your "
    r"control\. Then that player shuffles"
)
def the_like_from_theirs(t: Text, m: re.Match[str]) -> list[str]:
    ref, slot = t.target(m[1]), t.new_slot()
    forget(t)
    who = f"Controller({ref})"
    return [
        f'Search(of: {who}, what: [NameOf({ref})], slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Battlefield, under: You)',
        f"Shuffle(who: {who})",
    ]


# ---- Libraries ----


@first_rule(
    r"look at the top (\w+) cards of (target player)'s library\. Put any number of them on the bottom of that library in any order and the rest on top of the "
    r"library in any order"
)
def as_if_they_scried(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target(m[2])
    pile, down, up = slots(t, 3)
    forget(t)
    rest = f'Those(Slot("{pile}"), [Not(Among(Slot("{down}")))])'
    n = f"Count({rest})"
    return [
        f'Note(what: Top(of: {ref}, count: {t.amount(m[1])}), slot: "{pile}")',
        f'Reveal(what: Slot("{pile}"), to: You)',
        f'Choose(from: [In(Library), Among(Slot("{pile}"))], min: N(0), max: {ANY_NUMBER}, ordered: true, slot: "{down}")',
        f'Choose(from: [In(Library), Among({rest})], min: {n}, max: {n}, ordered: true, slot: "{up}")',
        f'Move(what: Slot("{down}"), to: Library, bottom: true)',
        f'Arrange(Slot("{up}"))',
    ]


@rule(r"you may then have that player shuffle that library")
def have_them_shuffle(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that player")
    forget(t)
    return [f"May(then: [Shuffle(who: {who})])"]


@first_rule(
    r"each player reveals the top card of their library\. If all cards revealed this way are creature cards, put those cards onto the battlefield under their "
    r"owners' control"
)
def if_all_are_creatures(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    others = f'Is(Those(Slot("{slot}"), [Not(Type(Creature))]), [])'
    return [
        f'Note(what: Top(of: Players), slot: "{slot}")',
        f'Reveal(what: Slot("{slot}"))',
        f'If(cond: Not({others}), then: [Move(what: Slot("{slot}"), to: Battlefield, under: Owner)])',
    ]


@first_rule(
    r"search your library for a land card of each basic land type, put those cards onto the battlefield, then shuffle"
)
def one_of_each_land(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    each = ", ".join(
        f'[Subtype("{x}")]' for x in ("Plains", "Island", "Swamp", "Mountain", "Forest")
    )
    return [
        f'Search(what: [Type(Land)], max: N(5), together: [OneEach([{each}])], slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Battlefield)',
        "Shuffle()",
    ]


@first_rule(
    r"search your library for a basic land card\. If this spell was kicked, instead search your library for a basic land card and an? ([A-Z]\w+) card\. "
    r"Reveal those cards, put them into your hand, then shuffle"
)
def two_if_kicked(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    basic, other = "Type(Land), Supertype(Basic)", t.subtype(m[1])
    both = (
        f"Search(what: [OneOf([AllOf([{basic}]), {other}])], max: N(2), "
        f'together: [OneEach([[{basic}], [{other}]])], reveal: true, slot: "{slot}")'
    )
    return [
        f'If(cond: Paid("Kicker"), then: [{both}], or_else: [Search(what: [{basic}], reveal: true, slot: "{slot}")])',
        f'Move(what: Slot("{slot}"), to: Hand)',
        "Shuffle()",
    ]


@rule(r"when you search your library this way, ([^\"]+)")
def having_searched(t: Text, m: re.Match[str]) -> list[str]:
    """Whatever was found. [CR 603.12]"""
    if "earch your library" not in t.cards.about.partition("When you search")[0]:
        raise Refused(m[0])
    forget(t)
    return [f"Reflexive(body: {Text(t.cards).body(m[1] + '.')})"]


@first_rule(
    r"you may search your library for an Aura card with mana value less than or equal to that Aura and with a different name than each Aura you control, put that "
    r"card onto the battlefield attached to ~, then shuffle"
)
def another_aura(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Moves("):
        raise Refused(m[0])
    slot = t.new_slot()
    forget(t)
    aura = 'Subtype("Aura")'
    f = f"{aura}, ManaValue(Le, ManaValue(Triggering)), OtherNameThan(All([{aura}, ControlledBy(You)]))"
    return [
        f'May(then: [Search(what: [{f}], slot: "{slot}"), '
        f'Move(what: Slot("{slot}"), to: Battlefield, attached: Some(This)), Shuffle()])'
    ]


@more("static", r"If you would draw a card, instead ([^\"]+\.)")
def drawn_otherwise(p: Parser, m: re.Match[str]) -> list[str]:
    """A card that this draws is the same draw, which this doesn't replace again. [CR 614.5]"""
    t = Text(p, it="This")
    does = t.effects(m[1])
    if t.targets:
        raise Refused(m[0])
    return [f"Replace(would: Draw(who: You), does: [Do({listing(does)})])"]


@first_rule(
    r"the next time they would draw a card this turn, instead they exile the top card of their library\. They may play it this turn"
)
def exiled_instead(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that player")
    slot = t.new_slot()
    forget(t)
    if who != "TriggeringPlayer":
        raise Refused(m[0])
    # In what replaces the draw, this is whoever would draw.
    does = [
        f'Move(what: Top(of: TriggeringPlayer), to: Exile, slot: "{slot}")',
        f'Rules(who: TriggeringPlayer, rules: [MayPlay(what: Slot("{slot}"))])',
    ]
    return [
        f"Rules(rules: [Replace(would: Draw(who: Now(TriggeringPlayer)), next: Time, does: [Do({listing(does)})])])"
    ]


# ---- Graveyards ----


@rule(
    r"if the top card of (target player)'s graveyard is a creature card, put that card on top of that player's library"
)
def top_to_top(t: Text, m: re.Match[str]) -> list[str]:
    ref, slot = t.target(m[1]), t.new_slot()
    forget(t)
    top = f"All([In(Graveyard), OwnedBy({ref}), Topmost([])])"
    return [
        f'Note(what: {top}, slot: "{slot}")',
        f'If(cond: Is(Slot("{slot}"), [Type(Creature)]), then: [Move(what: Slot("{slot}"), to: Library)])',
    ]


@rule(
    r"(target opponent) chooses one of the top two cards of your graveyard\. Exile that card and put the other one into your hand"
)
def one_of_two(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target(m[1])
    first, both, one = slots(t, 3)
    forget(t)
    mine = "In(Graveyard), OwnedBy(You)"
    second = f'All([{mine}, Topmost([Not(Among(Slot("{first}")))])])'
    return [
        f'Note(what: All([{mine}, Topmost([])]), slot: "{first}")',
        f'Note(what: Each([Slot("{first}"), {second}]), slot: "{both}")',
        f'Choose(who: {ref}, from: [In(Graveyard), Among(Slot("{both}"))], slot: "{one}")',
        f'Move(what: Slot("{one}"), to: Exile)',
        f'Move(what: Those(Slot("{both}"), [Not(Among(Slot("{one}")))]), to: Hand)',
    ]


@first_rule(
    r"return to your hand the creature card in your graveyard with the greatest power\. If two or more cards are tied for greatest power, you choose one of them"
)
def the_strongest(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    f = "In(Graveyard), OwnedBy(You), Type(Creature)"
    return [
        f'Choose(from: [{f}, Power(Eq, Highest(Power, All([{f}])))], slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Hand)',
    ]


@first_rule(
    r"sacrifice ~ unless you put (\w+) cards from your graveyard on the bottom of your library"
)
def feed_it(t: Text, m: re.Match[str]) -> list[str]:
    cost = f"OnBottom(what: [In(Graveyard), OwnedBy(You)], count: {t.amount(m[1])})"
    return [f"MayPay(cost: [{cost}], or_else: [Sacrifice(who: You, what: [This])])"]


@first_rule(
    r"you may sacrifice ~\. If you do, return the discarded card from your graveyard to your hand"
)
def back_for_this(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Discards(who: You"):
        raise Refused(m[0])
    back = "Move(what: Those(Triggering, [In(Graveyard)]), to: Hand)"
    return [f"MayPay(cost: [Sacrifice(what: [This])], then: [{back}])"]


@first_rule(
    r"return that card to its owner's hand\. If that card is returned to its owner's hand this way, you may pay ((?:\{\w\})+)\. If you do, return this card to "
    r"its owner's hand"
)
def and_this_as_well(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Moves(what: [Among(Host(This))"):
        raise Refused(m[0])
    slot = t.new_slot()
    pay = f'MayPay(cost: [Mana("{m[1]}")], then: [Move(what: Now(This), to: Hand)])'
    return [
        f'Move(what: Now(Triggering), to: Hand, slot: "{slot}")',
        f'If(cond: Is(Slot("{slot}"), []), then: [{pay}])',
    ]


@rule(r"put enchanted creature into its owner's library (second|third) from the top")
def deep_down(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Move(what: Host(This), to: Library, nth: {2 if m[1] == 'second' else 3})"]


# ---- Exile ----


@rule(r"choose a card exiled with ~")
def one_exiled_here(t: Text, m: re.Match[str]) -> list[str]:
    those, slot = t.thing("cards exiled with ~"), t.new_slot()
    one = Cards(f'Slot("{slot}")', False, "Exile", "", "chosen")
    remember(t, pile=None, taken=(), one=one)
    return [f'Choose(from: [In(Exile), Among({those})], slot: "{slot}")']


@first_rule(
    r"you may put a creature card from your hand onto the battlefield\. If you do, that creature gains haste until end of turn\. At the beginning of the next end "
    r"step, sacrifice that creature\. If you do, return (?:this card|~) to the battlefield"
)
def in_its_place(t: Text, m: re.Match[str]) -> list[str]:
    """Only if it is sacrificed: not if it has left, or if another player controls it by then."""
    one, there, gone = slots(t, 3)
    forget(t)
    back = "Move(what: Now(This), to: Battlefield)"
    end = (
        f'Sacrifice(who: You, what: [Among(Slot("{there}"))], slot: "{gone}"), '
        f'If(cond: Is(Slot("{gone}"), []), then: [{back}])'
    )
    later = f"Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [{end}])))"
    enter = [
        f'Choose(from: [In(Hand), OwnedBy(You), Type(Creature)], slot: "{one}")',
        f'Move(what: Slot("{one}"), to: Battlefield, slot: "{there}")',
        f'Lasting(what: Slot("{there}"), does: [Gain([Keyword(Haste)])])',
        later,
    ]
    return [f"May(then: {listing(enter)})"]


@first_rule(
    r"(target player) reveals their hand\. You choose an instant or sorcery card from it and exile that card\. You may cast that card for as long as it remains "
    r"exiled\. At the beginning of the next end step, if you haven't cast the card, return it to its owner's hand"
)
def borrowed(t: Text, m: re.Match[str]) -> list[str]:
    """Once it was cast, it isn't that card in exile any more, wherever it went. [CR 400.7]"""
    ref = t.target(m[1])
    one, gone = slots(t, 2)
    forget(t)
    there = f'Those(Slot("{gone}"), [In(Exile)])'
    back = f"Move(what: {there}, to: Hand)"
    f = f"In(Hand), OwnedBy({ref}), OneOf([Type(Instant), Type(Sorcery)])"
    cast = f'Those(Slot("{gone}"), [Not(Type(Land))])'
    return [
        f"Reveal(what: {HAND.format(ref)})",
        f'Choose(from: [{f}], slot: "{one}")',
        f'Move(what: Slot("{one}"), to: Exile, slot: "{gone}")',
        f"Rules(rules: [MayPlay(what: {cast})], until: Forever)",
        f"Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [{back}])))",
    ]


@first_rule(
    r"its controller looks at the top card of that opponent's library and exiles it face down\. They may play that card for as long as it remains exiled\. Mana of "
    r"any type can be spent to cast a spell this way"
)
def for_its_controller(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Damage(") or t.targets:
        raise Refused(m[0])
    top, gone = slots(t, 2)
    forget(t)
    who = "Controller(Triggering)"
    return [
        f'Note(what: Top(of: TriggeringOther), slot: "{top}")',
        f'Reveal(what: Slot("{top}"), to: {who})',
        f'Move(what: Slot("{top}"), to: Exile, face_down: (), slot: "{gone}")',
        f'Rules(who: {who}, rules: [MayPlay(what: Slot("{gone}"), any_mana: true)], until: Forever)',
    ]


@first_rule(
    r"(target opponent) looks at the top card of your library, then exiles it face down\. You look at the top two cards of their library, then exile them face "
    r"down\. For each card exiled this way, the player who exiled it may play it for as long as it remains exiled\. Mana of any type can be spent to cast spells "
    r"this way"
)
def mind_meld(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target(m[1])
    out: list[str] = []
    forget(t)
    ways = []
    for who, of, n in ((ref, "You", "N(1)"), ("You", ref, "N(2)")):
        top, gone = slots(t, 2)
        out += [
            f'Note(what: Top(of: {of}, count: {n}), slot: "{top}")',
            f'Reveal(what: Slot("{top}"), to: {who})',
            f'Move(what: Slot("{top}"), to: Exile, face_down: (), slot: "{gone}")',
        ]
        ways.append(
            f'Rules(who: {who}, rules: [MayPlay(what: Slot("{gone}"), any_mana: true)], until: Forever)'
        )
    return [*out, *ways]


@first_rule(
    r"you may play that card for as long as it remains exiled, and mana of any type can be spent to cast it"
)
def with_any_mana(t: Text, m: re.Match[str]) -> list[str]:
    s = seen(t)
    if not s.one or s.one.many or s.one.zone != "Exile":
        raise Refused(m[0])
    ref = s.did or s.one.ref
    forget(t)
    return [f"Rules(rules: [MayPlay(what: {ref}, any_mana: true)], until: Forever)"]


@first_rule(
    r"until end of turn, you may cast a spell from among cards exiled with ~ without paying its mana cost"
)
def one_of_those_here(t: Text, m: re.Match[str]) -> list[str]:
    those = f"Those({t.thing('cards exiled with ~')}, [In(Exile), Not(Type(Land))])"
    forget(t)
    return [f"Rules(rules: [MayPlay(what: {those}, once: true, paying: Some([]))])"]


@first_rule(
    r"each player mills a card\. If a land card was milled this way, ([^.]+)\. Until end of turn, you may cast a spell from among those cards"
)
def one_of_the_milled(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    u = Text(t.cards)
    then = u.effects(m[1][:1].upper() + m[1][1:] + ".")
    if u.targets or 'Slot("' in str(then):
        raise Refused(m[1])
    # They are in graveyards, or all of them in exile if something puts them there instead. [CR 701.17c]
    # For some of each, only the first: together, both rules would let two spells be cast.
    buried, gone = (
        f'Rules(rules: [MayPlay(what: Those(Slot("{slot}"), [Not(Type(Land))]), from: {zone}, once: true)])'
        for zone in ("Graveyard", "Exile")
    )
    there = f'Is(Those(Slot("{slot}"), [In(Graveyard), Not(Type(Land))]), [])'
    return [
        f'Mill(who: Players, slot: "{slot}")',
        f'If(cond: Is(Those(Slot("{slot}"), [Type(Land)]), []), then: {listing(then)})',
        f"If(cond: {there}, then: [{buried}], or_else: [{gone}])",
    ]


@first_rule(
    r"you may cast up to (\w+) instant and/or sorcery spells with total mana value (\d+) or less from your graveyard and/or hand without paying their mana costs\. "
    r"If those spells would be put into your graveyard, exile them instead"
)
def up_to_two_spells(t: Text, m: re.Match[str]) -> list[str]:
    some, cast = slots(t, 2)
    forget(t)
    kind = "OneOf([Type(Instant), Type(Sorcery)])"
    f = f"OneOf([In(Graveyard), In(Hand)]), OwnedBy(You), {kind}"
    return [
        f'Choose(from: [{f}], min: N(0), max: {t.amount(m[1])}, together: [Total(ManaValue, Le, N({m[2]}))], slot: "{some}")',
        f'CastFree(what: Slot("{some}"), any_number: true, only: [{kind}], slot: "{cast}")',
        f'Rules(rules: [Replace(would: Move(what: [Among(Now(Slot("{cast}")))], from: Stack, to: Graveyard), does: [To(zone: Exile)])], until: Forever)',
    ]


@first_rule(r"you may cast a (creature) spell from your graveyard this turn")
def one_from_there(t: Text, m: re.Match[str]) -> list[str]:
    return [
        f"Rules(rules: [MayPlayFrom(from: Graveyard, what: {listing(t.filters(m[1]))}, once: true, any_turn: true)])"
    ]


@first_rule(r"you may cast your commander from the command zone without paying its mana cost")
def lead_for_free(t: Text, m: re.Match[str]) -> list[str]:
    """What it costs for having been cast before has to be paid. [CR 118.9d, 903.8]"""
    return ["CastFree(what: Those(Commanders, [In(Command)]))"]


# ---- Several players ----


@rule(
    r"each opponent faces a villainous choice — They exile cards from the top of their library until they exile a nonland card, then you may cast that card without "
    r"paying its mana cost, or that player exiles the top (\w+) cards of their library and ~ deals damage equal to the total mana value of those exiled cards to "
    r"that player"
)
def ensnared(t: Text, m: re.Match[str]) -> list[str]:
    who, one, all_, gone = slots(t, 4)
    forget(t)
    they = f'Slot("{who}")'
    first = [
        f'ExileUntil(who: {they}, until: [Not(Type(Land))], slot: "{one}", all: "{all_}")',
        f'CastFree(what: Slot("{one}"))',
    ]
    second = [
        f'Move(what: Top(of: {they}, count: {t.amount(m[1])}), to: Exile, slot: "{gone}")',
        f'Damage(to: {they}, amount: ManaValue(Slot("{gone}")))',
    ]
    return [
        f'VillainousChoice(who: Opponents, slot: "{who}", options: [{listing(first)}, {listing(second)}])'
    ]


@first_rule(
    r"~ deals damage to each opponent equal to the number of cards that player has drawn this turn"
)
def for_what_they_drew(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    n = f'HowOften(when: Draws(who: Slot("{slot}")))'
    return [
        f'ForEach(what: Opponents, slot: "{slot}", do: [Damage(to: Slot("{slot}"), amount: {n})])'
    ]


@first_rule(
    r"(each (?:other )?player|each opponent) may put (an? [^.]*?card) onto the battlefield from their hand"
)
def in_the_usual_order(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[1]} may put {m[2]} from their hand onto the battlefield")


@first_rule(
    r"return all permanents to their owners' hands\. Each player chooses up to (\w+) cards in their hand, then shuffles the rest into their library\. Each player "
    r"loses all unspent mana"
)
def start_again(t: Text, m: re.Match[str]) -> list[str]:
    kept = t.new_slot()
    forget(t)
    f = ["In(Hand)", "OwnedBy(Players)"]
    return [
        "Move(what: All([]), to: Hand)",
        chooses("Players", f, "N(0)", t.amount(m[1]), kept, False, False),
        f'Move(what: All([In(Hand), Not(Among(Slot("{kept}")))]), to: Library)',
        "Shuffle(who: Players)",
        "TakeMana(from: Players)",
    ]


@more("condition", r"a player has more cards in hand than each other player")
def one_has_the_most(t: Text, m: re.Match[str]) -> str:
    return f"Compare(Count({MOST_CARDS}), Eq, N(1))"


MOST_CARDS = 'All([Player, HasCards(Hand, Ge, Most(of: Players, each: HandSize(Slot("it"))))])'


@rule(r"the player who has the most cards in hand gains control of ~")
def theirs_then(t: Text, m: re.Match[str]) -> list[str]:
    if "a player has more cards in hand than each other player" not in t.cards.about:
        raise Refused(m[0])  # It could be more than one.
    return [f"Lasting(what: This, does: [Control({MOST_CARDS})], until: Forever)"]


# ---- Others ----


@first_rule(r"(create an? [^.\"]* token)\. It has (\".+\")")
def token_that_has(t: Text, m: re.Match[str]) -> list[str]:
    if " with " in m[1] or " that's " in m[1]:
        raise Refused(m[0])
    return t.clause(f"{m[1]} with {m[2]}")


@first_rule(
    r"at the beginning of your upkeep, you may reveal your hand\. If you do, you win the game if you own a card named ~ in exile, in your hand, in your graveyard, "
    r"and on the battlefield|"
    r"you may reveal your hand\. If you do, you win the game if you own a card named ~ in exile, in your hand, in your graveyard, and on the battlefield"
)
def aligned(t: Text, m: re.Match[str]) -> list[str]:
    zones = ("Exile", "Hand", "Graveyard", "Battlefield")
    # A token isn't a card.
    each = [f"Exists([In({z}), OwnedBy(You), NameOf(This), Not(Token)])" for z in zones]
    win = f"If(cond: AllOf({listing(each)}), then: [WinGame(You)])"
    return [f"May(then: [Reveal(what: {HAND.format('You')}), {win}])"]


@more("condition", r"you (didn't play|played) a card from exile this turn")
def played_from_exile(t: Text, m: re.Match[str]) -> str:
    ways = "Casts(who: You, what: [CastFrom(Exile)]), PlaysLand(who: You, from: [Exile])"
    did = f"Happened(when: AnyOf([{ways}]))"
    return f"Not({did})" if "didn't" in m[1] else did


@more(
    "static",
    r"Rather than pay the mana cost for a spell, its controller may discard a card that shares a color with that spell\.",
)
def dream_halls(p: Parser, m: re.Match[str]) -> list[str]:
    cost = "Discard(what: [SharesColor(This)])"
    return [f"MayPayFor(who: Players, from: [], cost: [{cost}])"]


@rule(r"remove an? (\+1/\+1|-1/-1) counter from ~ for each card in (target opponent)'s hand")
def fewer_for_theirs(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target(m[2])
    return [f'RemoveCounters(kind: "{m[1]}", count: HandSize({ref}), from: This)']


@first_rule(
    r"destroy (X target artifacts)\. ~ deals damage to each player equal to the number of artifacts they controlled that were put into a graveyard this way"
)
def for_what_was_theirs(t: Text, m: re.Match[str]) -> list[str]:
    """As they were on the battlefield, and only those that are in a graveyard now. [CR 608.2h]"""
    ref = t.target(m[1])
    gone, fell, one = slots(t, 3)
    forget(t)
    there = f'Is(Now(Slot("{one}")), [In(Graveyard)])'
    more_ = f'Note(what: Each([Slot("{fell}"), Slot("{one}")]), slot: "{fell}")'
    mine = f'Those(Slot("{fell}"), [ControlledBy(Slot("them"))])'
    return [
        f"Destroy({ref})",
        f'ThisWay("{gone}")',
        f'ForEach(what: Slot("{gone}"), slot: "{one}", do: [If(cond: {there}, then: [{more_}])])',
        f"Damage(to: Players, amount: Count({mine}))",
    ]


@first_rule(
    r"(that player reveals cards from the top of their library until they reveal \w+ [a-z]+ cards, then puts) those cards into their graveyard"
)
def all_of_them(t: Text, m: re.Match[str]) -> list[str]:
    """Those that weren't counted as well: there is no rest."""
    return t.effects(f"{m[1]} all cards revealed this way into their graveyard.")


@more("event", r"you activate an? (eternalize|embalm) or (eternalize|embalm) ability")
def activates_one_of(t: Text, m: re.Match[str]) -> str:
    each = (f"Activates(who: You, word: {w.title()})" for w in (m[1], m[2]))
    return f"AnyOf([{', '.join(each)}])"


@first_rule(
    r"(tap (?:that|target) creature) and it (doesn't untap during its controller's next untap step)"
)
def and_stays_so(t: Text, m: re.Match[str]) -> list[str]:
    return t.effects(f"{m[1][:1].upper()}{m[1][1:]}. It {m[2]}.")


@first_rule(
    r"put the ([a-z]+) cards revealed this way into your hand, then (put the rest of the revealed cards on the bottom of your library in any order)"
)
def found_until(t: Text, m: re.Match[str]) -> list[str]:
    if t.notes.get("revealed until") != f"{m[1]} cards":
        raise Refused(m[0])
    return t.effects(f"Put those cards into your hand, then {m[2]}.")


@first_rule(r"sacrifice (~|it) unless you return (an? [a-z]+) to its owner's hand")
def or_send_one_back(t: Text, m: re.Match[str]) -> list[str]:
    """Anybody's, so it is no cost that names what you control."""
    this, slot = t.thing(m[1]), t.new_slot()
    f = t.filters(re.sub(r"^an? ", "", m[2]))
    return [
        f'Choose(from: {listing(f)}, min: N(0), slot: "{slot}")',
        f'If(cond: Is(Slot("{slot}"), []), then: [Move(what: Slot("{slot}"), to: Hand)], '
        f"or_else: [Sacrifice(who: You, what: [Among({this})])])",
    ]


@more("condition", r"it has the same name as a card in your graveyard")
def named_like_one_there(t: Text, m: re.Match[str]) -> str:
    s = seen(t)
    if not s.one or s.one.many:
        raise Refused(m[0])
    return f"Is({s.one.ref}, [NameOf(All([In(Graveyard), OwnedBy(You)]))])"


@rule(r"you may have ~ assign its combat damage this turn as though it weren't blocked")
def past_blockers_now(t: Text, m: re.Match[str]) -> list[str]:
    return ["Lasting(what: This, does: [Gain([AssignsAsUnblocked([This])])])"]


@first_rule(
    r"counter (target [^.]*?spell)\. If that spell is countered this way, (its controller may [^.]+)"
)
def once_countered(t: Text, m: re.Match[str]) -> list[str]:
    """One that can't be countered is still on the stack. A copy is nowhere."""
    ref = t.target(m[1])
    forget(t)
    t.subject = None
    who = f"Controller({ref})"
    t.that_player = who
    then = t.effects("That player " + m[2].removeprefix("its controller ") + ".")
    return [
        f"Counter({ref})",
        f"If(cond: Not(Is(Now({ref}), [In(Stack)])), then: {listing(then)})",
    ]


@more("cost", r"Put this card from your graveyard on the bottom of your library")
def under_from_there(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    return ["OnBottom(what: [This, In(Graveyard)])"], "Graveyard"


@more(
    "static",
    r"If a player would draw a card, they reveal it instead\. Then any other player may pay (\d+) life\. If a player does, put that card into its owner's "
    r"graveyard\. Otherwise, that player draws a card\.",
)
def unless_another_pays(p: Parser, m: re.Match[str]) -> list[str]:
    who, slot, other = "TriggeringPlayer", "drawn", "other"
    pay = (
        f'MayPay(who: Slot("{other}"), cost: [Life(N({m[1]}))], then: [Remember(slot: "paid", value: N(1)), '
        f'Move(what: Slot("{slot}"), to: Graveyard)])'
    )
    does = [
        f'Note(what: Top(of: {who}), slot: "{slot}")',
        f'Reveal(what: Slot("{slot}"))',
        'Remember(slot: "paid", value: N(0))',
        f'ForEach(what: All([Player, Not(Among({who}))]), slot: "{other}", '
        f'do: [If(cond: Compare(Stored("paid"), Eq, N(0)), then: [{pay}])])',
        f'If(cond: Compare(Stored("paid"), Eq, N(0)), then: [Draw(who: {who})])',
    ]
    return [f"Replace(would: Draw(who: Players), does: [Do({listing(does)})])"]


@first_rule(
    r"~ deals (\d+) damage to target creature\. Exile up to one target Equipment attached to that creature\. If that creature would die this turn, exile it instead"
)
def fiery(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target("target creature")
    out = [f"Damage(to: {ref}, amount: N({m[1]}))"]
    if ref != "Target(0)":
        raise Refused(m[0])
    t.targets.append('(what: [Subtype("Equipment"), AttachedTo([Among(Target(0))])], min: N(0))')
    t.players.append(False)
    die = f"Move(what: [Among({ref})], from: Battlefield, to: Graveyard)"
    return [
        *out,
        "Move(what: Target(1), to: Exile)",
        f"Rules(rules: [Replace(would: {die}, does: [To(zone: Exile)])])",
    ]


@more(
    "condition",
    r"one or more of them entered from a graveyard or was cast from a graveyard",
)
def any_from_a_grave(t: Text, m: re.Match[str]) -> str:
    if not re.match(r"Moves\(.*to: Battlefield", t.when) or not t.together:
        raise Refused(m[0])
    came = "Happened(when: Moves(from: Graveyard, to: Battlefield), during: Turn)"
    return f"Is(Those(Triggering, [OneOf([{came}, WasCastFrom(Graveyard)])]), [])"


@first_rule(
    r"search your library for (an? [^.]+? card), (an? [^.]+? card), or (an? [^.]+? card), (reveal it, [^.]+)"
)
def one_of_three_kinds(t: Text, m: re.Match[str]) -> list[str]:
    kinds = [kind_of(t, re.sub(r"^an? ", "", x)) for x in (m[1], m[2], m[3])]
    either = f"OneOf([{', '.join(f'AllOf({listing(k)})' if len(k) > 1 else k[0] for k in kinds)}])"
    return found_of(t, either, m[4])


def found_of(t: Text, kind: str, then: str) -> list[str]:
    found = t.effects(f"Search your library for a card, {then}.")
    if not found[0].startswith("Search(reveal: true, "):
        raise Refused(then)
    return [found[0].replace("Search(", f"Search(what: [{kind}], ", 1), *found[1:]]


@more("value", r"the number of \{S\} spent to cast this spell")
def snow_spent(t: Text, m: re.Match[str]) -> str:
    """Mana from a source that is snow. [CR 107.4h]"""
    return "SpentFrom(of: This, from: [Supertype(Snow)])"


@rule(r"you gain (\d+) life for each \{S\} spent to cast this spell")
def life_for_snow(t: Text, m: re.Match[str]) -> list[str]:
    n = "SpentFrom(of: This, from: [Supertype(Snow)])"
    return [f"GainLife(who: You, amount: {n if m[1] == '1' else f'Times({m[1]}, {n})'})"]


@more("event", r"a player mills one or more creature cards")
def mills_some(t: Text, m: re.Match[str]) -> str:
    t.together = True
    t.by_player = True
    return "Mills(who: Players, what: [Type(Creature)])"


@first_rule(
    r"reveal a card from your hand or the top card of your library\. If you reveal a creature card this way, put it onto the battlefield"
)
def from_hand_or_top(t: Text, m: re.Match[str]) -> list[str]:
    if "You may look at the top card of your library any time." not in t.cards.about:
        raise Refused(m[0])  # Otherwise it isn't to be known before it is chosen.
    slot = t.new_slot()
    forget(t)
    f = "OneOf([AllOf([In(Hand), OwnedBy(You)]), AllOf([In(Library), Among(Top())])])"
    return [
        f'Choose(from: [{f}], slot: "{slot}")',
        f'Reveal(what: Slot("{slot}"))',
        f'If(cond: Is(Slot("{slot}"), [Type(Creature)]), then: [Move(what: Slot("{slot}"), to: Battlefield)])',
    ]


@first_rule(
    r"if a permanent you control would be put into a graveyard from the battlefield this turn, exile it instead\. Return it to the battlefield under its owner's "
    r"control at the beginning of the next end step"
)
def back_at_the_end(t: Text, m: re.Match[str]) -> list[str]:
    back = 'Move(what: Those(Slot("later"), [In(Exile)]), to: Battlefield, under: Owner)'
    later = f"Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [{back}])))"
    move = 'Move(what: Triggering, to: Exile, slot: "later")'
    would = "Move(what: [ControlledBy(You)], from: Battlefield, to: Graveyard)"
    return [f"Rules(rules: [Replace(would: {would}, does: [Do([{move}, {later}])])])"]


@first_rule(
    r"(exile the top card of each opponent's library\. You may play those cards for as long as they remain exiled)\. If you cast a spell this way, you may spend "
    r"mana as though it were mana of any color to cast it"
)
def in_any_color(t: Text, m: re.Match[str]) -> list[str]:
    [*first, last] = t.effects(m[1][:1].upper() + m[1][1:] + ".")
    if "MayPlay(what: " not in last or last.count("Rules(") != 1:
        raise Refused(m[0])
    return [*first, re.sub(r"(MayPlay\(what: Slot\(\"[^\"]+\"\))", r"\1, any_mana: true", last)]


@more("condition", r"you didn't cast it from your hand")
def not_from_hand(t: Text, m: re.Match[str]) -> str:
    if "[This]" in t.when or not re.match(r"Moves\(.*to: Battlefield", t.when) or t.together:
        raise Refused(m[0])
    return "Not(Is(Triggering, [WasCast(You), WasCastFrom(Hand)]))"


@rule(r"if any player pays ((?:\{\w+\})+), ([^.]+)")
def if_somebody_pays(t: Text, m: re.Match[str]) -> list[str]:
    """In turn order, and nobody is asked once one has paid."""
    slot = t.new_slot()
    does = Text(t.cards).effects(m[2][:1].upper() + m[2][1:] + ".")
    pay = f'MayPay(who: Slot("{slot}"), cost: [Mana("{m[1]}")], then: [Remember(slot: "paid", value: N(1))])'
    return [
        'Remember(slot: "paid", value: N(0))',
        f'ForEach(what: Players, slot: "{slot}", do: [If(cond: Compare(Stored("paid"), Eq, N(0)), then: [{pay}])])',
        f'If(cond: Compare(Stored("paid"), Eq, N(1)), then: {listing(does)})',
    ]


@more("each", r"card named ([^.,\"]+) in each graveyard")
def with_that_name(t: Text, m: re.Match[str]) -> str:
    name = m[1].replace("~", t.cards.name)
    return f'Count(All([In(Graveyard), Named("{name}")]))'


@first_rule(
    r"search your library for (an? [a-z]+ card with a mana ability) or (an? [^.,]+? card), (reveal it, [^.]+)"
)
def one_or_the_other(t: Text, m: re.Match[str]) -> list[str]:
    kinds = [kind_of(t, re.sub(r"^an? ", "", x)) for x in (m[1], m[2])]
    either = f"OneOf([{', '.join(f'AllOf({listing(k)})' for k in kinds)}])"
    return found_of(t, either, m[3])


@more(
    "event", r"a nonland permanent an opponent owns enters(?: the battlefield)? under your control"
)
def theirs_for_you(t: Text, m: re.Match[str]) -> str:
    t.that_player, t.it = "Owner(Triggering)", "Triggering"
    return "Moves(what: [Not(Type(Land)), OwnedBy(Opponents), ControlledBy(You)], to: Battlefield)"
