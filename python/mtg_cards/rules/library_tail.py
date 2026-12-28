"""Cards between zones: wordings that only a few cards have."""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, listing, more, rule
from .library import Cards, first_rule, free_plays, kind_of, known, name_chosen, remember, seen

# ---- What is asked about cards ----


@more("condition", r"(that card|it) has (?:the chosen|that) name")
def has_that_name(t: Text, m: re.Match[str]) -> str:
    cards = known(t, m[1])
    if not cards or cards.many:
        raise Refused(m[0])
    return f"Is({cards.ref}, [{name_chosen(t, True)}])"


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


# ---- Whole zones ----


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


@first_rule(r"(shuffle your library, then (?:reveal|exile|look at) the top (?:\w+ )?cards?)(.*)")
def of_that_library(t: Text, m: re.Match[str]) -> list[str]:
    if re.match(r"(?! of )", m[2]) is None or "library" in m[2] or ". " in m[2]:
        raise Refused(m[0])
    return t.effects(f"{m[1]} of your library{m[2]}.")


# ---- Several of a kind from a graveyard ----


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


@rule(
    r"for as long as (?:that card|it) remains exiled, its owner may (play|cast) it( without paying its mana cost)?"
)
def owner_may_play(t: Text, m: re.Match[str]) -> list[str]:
    cards = known(t, "that card")
    if not cards or cards.many or cards.zone != "Exile":
        raise Refused(m[0])
    if m[1] == "play":
        rules = free_plays(cards.ref) if m[2] else [f"MayPlay(what: {cards.ref})"]
    else:
        free = ", paying: Some([])" if m[2] else ""
        rules = [f"MayPlay(what: Those({cards.ref}, [Not(Type(Land))]){free})"]
    remember(t)
    return [f"Rules(who: Owner({cards.ref}), rules: {listing(rules)}, until: Forever)"]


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


# ---- Discards and other costs ----


@more("cost", r"Discard an? (.*?card with mana value (?:X|\d+))")
def discards_like(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    return [f"Discard(what: {listing(kind_of(t, m[1]))})"], "Battlefield"
