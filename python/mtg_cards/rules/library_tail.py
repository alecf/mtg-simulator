"""Cards between zones: wordings that only a few cards have."""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, listing, more, rule
from .library import (
    WHO,
    Cards,
    by_whom,
    first_rule,
    kind_of,
    known,
    name_chosen,
    remember,
    seen,
    several,
)

# ---- What is asked about cards ----


@more("condition", rf"there are ({NUM}) or more (?:different )?mana values among (cards .+)")
def mana_values(t: Text, m: re.Match[str]) -> str:
    return f"Compare(Different(ManaValue, All({listing(t.filters(m[2], 'card'))})), Ge, {t.amount(m[1])})"


@more("condition", r"(?:this card|~) is suspended")
def suspended(t: Text, m: re.Match[str]) -> str:
    """[CR 702.62b]"""
    return 'Is(This, [In(Exile), HasCounter(Some("time"))])'


@more("condition", r"(that card|it) has (?:the chosen|that) name")
def has_that_name(t: Text, m: re.Match[str]) -> str:
    cards = known(t, m[1])
    if not cards or cards.many:
        raise Refused(m[0])
    return f"Is({cards.ref}, [{name_chosen(t, True)}])"


@more("condition", r"(it|that card|that spell) shares a card type with (the exiled card)")
def shares_type(t: Text, m: re.Match[str]) -> str:
    return f"Is({t.thing(m[1])}, [SharesCardType({t.thing(m[2])})])"


# ---- What was discarded ----


@first_rule(r"(you may )?exile (?:that card|it) from your graveyard")
def exile_discarded(t: Text, m: re.Match[str]) -> list[str]:
    """ "Whenever you discard a card, exile that card from your graveyard": if it got there."""
    if not t.when.startswith("Discards(who: You") or t.targets or seen(t).one:
        raise Refused(m[0])
    slot = t.new_slot()
    card = Cards(f'Slot("{slot}")', False, "Exile", "You", "exiled")
    move = f'Move(what: Those(Triggering, [In(Graveyard)]), to: Exile, slot: "{slot}")'
    remember(t, one=card, pile=card, taken=(), chosen=bool(m[1]))
    return [f"May(then: [{move}])"] if m[1] else [move]


# ---- Casting one card ----


# ---- Whole zones ----


@rule(rf"(?:({WHO}) )?exchanges? (?:your|their) hand and (graveyard|library)")
def exchange_zones(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    if several(who):
        raise Refused(m[0])
    zone = m[2].title()
    hand, other = t.new_slot(), t.new_slot()
    remember(t, pile=None, one=None, taken=())
    return [
        f'Note(what: All([In(Hand), OwnedBy({who})]), slot: "{hand}")',
        f'Note(what: All([In({zone}), OwnedBy({who})]), slot: "{other}")',
        f'Move(what: Slot("{hand}"), to: {zone})',
        f'Move(what: Slot("{other}"), to: Hand)',
    ]


@rule(r"exile any number of target players' graveyards")
def exile_graveyards(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target("any number of target players")
    return [f"Move(what: All([In(Graveyard), OwnedBy({ref})]), to: Exile)"]


@rule(r"each player returns to the battlefield all cards they own (exiled with (?:it|~))")
def all_come_back(t: Text, m: re.Match[str]) -> list[str]:
    cards = t.thing("cards exiled with ~")
    return [f"Move(what: {cards}, to: Battlefield, under: Owner)"]


@rule(
    r"each player shuffles their hand, graveyard, and all permanents they own into their library, then draws (\w+) cards"
)
def everything_shuffled(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[1])
    if n == "X":
        raise Refused(m[0])
    remember(t, pile=None, one=None, taken=())
    return [
        "Move(what: All([OneOf([In(Hand), In(Graveyard), In(Battlefield)])]), to: Library)",
        "Shuffle(who: Players)",
        f"Draw(who: Players, count: {n})",
    ]


@rule(
    r"each player may shuffle their hand and graveyard into their library(?:\. Each|, then each) player who does draws (\w+) cards"
)
def some_shuffle(t: Text, m: re.Match[str]) -> list[str]:
    """Everybody says whether they do before anybody draws. [CR 101.4]"""
    n = t.amount(m[1])
    who = 'Slot("each")'
    remember(t, pile=None, one=None, taken=())
    return [
        f'ForEach(what: Players, slot: "each", do: [May(who: {who}, then: ['
        'Note(what: Each([Slot("those who do"), Slot("each")]), slot: "those who do")])])',
        'Move(what: All([OneOf([In(Hand), In(Graveyard)]), OwnedBy(Slot("those who do"))]), to: Library)',
        'Shuffle(who: Slot("those who do"))',
        f'Draw(who: Slot("those who do"), count: {n})',
    ]


# ---- Into a library ----


@rule(r"shuffle (enchanted (?:creature|permanent)|~) into its owner's library")
def shuffle_host(t: Text, m: re.Match[str]) -> list[str]:
    ref = "Host(This)" if m[1] != "~" else "This"
    if m[1] == "~" and t.spell:
        raise Refused(m[0])
    slot = t.new_slot()
    return [
        f'Note(what: Owner({ref}), slot: "{slot}")',
        f"Move(what: {ref}, to: Library)",
        f'Shuffle(who: Slot("{slot}"))',
    ]


@rule(
    r"the owner of (target [^.]+?) puts it into their library (second|third) from the top or on the bottom"
)
def near_top_or_bottom(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target(m[1])
    nth = {"second": 2, "third": 3}[m[2]]
    t.subject = f"Owner({ref})"
    return [
        f"May(who: Owner({ref}), then: [Move(what: {ref}, to: Library, nth: {nth})], "
        f"or_else: [Move(what: {ref}, to: Library, bottom: true)])"
    ]


@first_rule(r"(shuffle your library, then (?:reveal|exile|look at) the top (?:\w+ )?cards?)(.*)")
def of_that_library(t: Text, m: re.Match[str]) -> list[str]:
    if re.match(r"(?! of )", m[2]) is None or "library" in m[2] or ". " in m[2]:
        raise Refused(m[0])
    return t.effects(f"{m[1]} of your library{m[2]}.")


# ---- Sweep ----


@more("each", r"([A-Z]\w+) returned this way")
@more("value", r"(?:twice )?the number of ([A-Z]\w+?) returned this way")
def swept(t: Text, m: re.Match[str]) -> str:
    """ "Return any number of Swamps you control to their owner's hand": it is only about them."""
    s = seen(t)
    kind = f'Subtype("{m[1]}' if m[1] == "Plains" else f'Subtype("{m[1].removesuffix("s")}'
    if not s.one or s.one.zone != "Hand" or not s.one.many or kind not in t.notes.get("swept", ""):
        raise Refused(m[0])
    return f"Times(2, Count({s.one.ref}))" if "twice" in m[0] else f"Count({s.one.ref})"


# ---- Would die ----


@rule(
    r"if (a creature|a creature you control|a creature an opponent controls|another creature) would die this turn, exile it instead"
)
def all_exiled(t: Text, m: re.Match[str]) -> list[str]:
    f = t.filters(re.sub(r"^an? ", "", m[1]))
    return [
        f"Rules(rules: [Replace(would: Move(what: {listing(f)}, from: Battlefield, to: Graveyard), "
        "does: [To(zone: Exile)])])"
    ]


# ---- Several of a kind from a graveyard ----


@rule(
    r"return ((?:up to one target [^,]+?cards?(?: with [a-z ]+)?, )+)and (up to one target [^,]+? cards?(?: with [a-z ]+)?) from your graveyard to your hand"
)
def one_of_each(t: Text, m: re.Match[str]) -> list[str]:
    each = [x for x in m[1].split(", ") if x] + [m[2]]
    refs = [t.target(f"{x} from your graveyard") for x in each]
    return [f"Move(what: Each({listing(refs)}), to: Hand)"]


@rule(rf"return ({NUM}) target cards from an opponent's graveyard to their hand")
def to_their_hand(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[1])
    t.targets.append(
        f"(what: [In(Graveyard), OwnedBy(Opponents)], min: {n}, max: {n}, together: [SamePlayer])"
    )
    t.players.append(False)
    return [f"Move(what: Target({len(t.targets) - 1}), to: Hand)"]


@rule(
    r"return the top (creature|artifact|enchantment|land) card of your graveyard to (the battlefield|your hand)"
)
def top_of_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 404.2]"""
    what = f"All([In(Graveyard), OwnedBy(You), Topmost([Type({m[1].title()})])])"
    slot = t.new_slot()
    zone = "Battlefield" if "battle" in m[2] else "Hand"
    card = Cards(f'Slot("{slot}")', False, zone, "You", "moved")
    remember(t, one=card, pile=card, taken=())
    return [f'Move(what: {what}, to: {zone}, slot: "{slot}")']


# ---- What was put somewhere ----


@more(
    "thing",
    r"(.+? cards?) (?:that (?:was|were) )?put (into your graveyard|into your hand|onto the battlefield) this way",
)
def put_there(t: Text, m: re.Match[str]) -> str:
    zone = {"into your graveyard": "Graveyard", "into your hand": "Hand"}.get(m[2], "Battlefield")
    ref = t.notes.get(f"put into {zone}")
    if not ref:
        raise Refused(m[0])
    f = kind_of(t, m[1])
    return f"Those({ref}, {listing(f)})" if f else ref


@more("player", r"that player")
def whose_hand(t: Text, m: re.Match[str]) -> str:
    """ "Return target permanent to its owner's hand. Then that player discards a card"."""
    one = seen(t).one
    if t.that_player or any(t.players) or len(t.targets) != 1 or not one:
        raise Refused(m[0])
    if one.many or one.zone != "Hand" or one.how != "moved":
        raise Refused(m[0])
    t.subject = f"Owner({one.ref})"
    return t.subject


# ---- What stays exiled can be played ----


@rule(
    r"(exile (?:another )?target [^.]+? until ~ leaves the battlefield)\. You may (cast|play) that card "
    r"for as long as it remains exiled(, and mana of any type can be spent to cast that spell)?"
)
def held_and_cast(t: Text, m: re.Match[str]) -> list[str]:
    before = len(t.targets)
    found = t.effects(m[1] + ".")
    if len(t.targets) != before + 1 or "max:" in t.targets[-1]:
        raise Refused(m[0])
    slot = t.new_slot()
    card = f'Slot("{slot}")'
    what = card if m[2] == "play" else f"Those({card}, [Not(Type(Land))])"
    rules = [f"MayPlay(what: {what})"]
    if m[3]:
        rules.append(f"AnyMana(of: Some(Spells(cast_by: Some(You), what: [Among(Now({card}))])))")
    return [
        *found,
        # Nothing if it never got there.
        f'Note(what: Those(Now(Target({before})), [In(Exile)]), slot: "{slot}")',
        f"Rules(rules: {listing(rules)}, until: Forever)",
    ]


@rule(r"you may play (that card|those cards) for as long as you control ~")
def while_yours(t: Text, m: re.Match[str]) -> list[str]:
    cards = known(t, m[1])
    if not cards or cards.zone != "Exile":
        raise Refused(m[0])
    remember(t)
    # Losing control of it once ends this for good. [CR 611.2b]
    return [
        f"Rules(rules: [MayPlay(what: {cards.ref})], until: While(Exists([This, ControlledBy(You)])))"
    ]


@rule(
    r"for as long as (?:that card|it) remains exiled, its owner may (play|cast) it( without paying its mana cost)?"
)
def owner_may_play(t: Text, m: re.Match[str]) -> list[str]:
    cards = known(t, "that card")
    if not cards or cards.many or cards.zone != "Exile":
        raise Refused(m[0])
    free = ", paying: Some([])" if m[2] else ""
    what = cards.ref if m[1] == "play" else f"Those({cards.ref}, [Not(Type(Land))])"
    remember(t)
    return [f"Rules(who: Owner({cards.ref}), rules: [MayPlay(what: {what}{free})], until: Forever)"]


@rule(r"a spell cast (by an opponent )?this way costs (\{\d+\}) more to cast")
def dearer(t: Text, m: re.Match[str]) -> list[str]:
    """Whoever casts it from there."""
    cards = known(t, "that card")
    if not cards or cards.many or cards.zone != "Exile":
        raise Refused(m[0])
    by = "Opponents" if m[1] else "Players"
    return [
        f"Rules(rules: [CostChange(of: Spells(cast_by: {by}, what: [Among(Now({cards.ref}))]), "
        f'by: More([Mana("{m[2]}")]))], until: Forever)'
    ]


# ---- Lands that stay tapped ----


@rule(
    r"(lands|creatures|permanents|nonland permanents) you control don't untap during your next untap step"
)
def stay_tapped(t: Text, m: re.Match[str]) -> list[str]:
    """Those that are yours by then. [CR 611.2c]"""
    f = t.filters(f"{m[1]} you control")
    return [f"Rules(rules: [Cant(what: UntapInStep({listing(f)}))], until: AfterUntap(You))"]


# ---- Discards and other costs ----


@more("cost", r"Discard an? (.*?card with mana value (?:X|\d+))")
def discards_like(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    return [f"Discard(what: {listing(kind_of(t, m[1]))})"], "Battlefield"


@more(
    "event",
    r"(an opponent|a player) draws a card except the first one they draw in each of their draw steps",
)
def draws_more(t: Text, m: re.Match[str]) -> str:
    t.that_player = "TriggeringPlayer"
    return f"Draws(who: {'Opponents' if 'opponent' in m[1] else 'Players'}, but_first: true)"
