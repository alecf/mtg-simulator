"""Cards between zones: what is said on one or two cards each, further down the list."""

from __future__ import annotations

import re

from ..parse import TOGETHER, Parser, Refused, Text, line_rule, listing, more, rule
from .library import (
    ANY_NUMBER,
    Cards,
    Place,
    chooses,
    first_rule,
    free_plays,
    kind_of,
    known,
    put,
    remember,
    seen,
)

MINE = ["In(Hand)", "OwnedBy(You)"]
BURIED = ["In(Graveyard)", "OwnedBy(You)"]


def forget(t: Text) -> None:
    remember(t, pile=None, taken=(), one=None)


# ---- Somebody who isn't named ----


@rule(r"an opponent ((?!of\b|who\b|may\b|chooses?\b|you\b|controls\b)[a-z]+s [^.]+)")
def one_opponent(t: Text, m: re.Match[str]) -> list[str]:
    """You choose which one, as it isn't a target. [CR 608.2d]"""
    if any(t.players) or t.that_player:
        raise Refused(m[0])
    slot = t.new_slot()
    t.that_player = f'Slot("{slot}")'
    does = t.clause(f"that player {m[1]}")
    t.subject = t.that_player
    return [f'Choose(from: [Opponent], slot: "{slot}")', *does]


@first_rule(
    r"any number of target opponents each discard a card\. For each of those opponents who didn't discard (a card with [^.,]+), draw a card"
)
def those_who_did_not(t: Text, m: re.Match[str]) -> list[str]:
    ref, slot, one = f"Target({len(t.targets)})", t.new_slot(), t.new_slot()
    t.targets.append("(what: [Opponent], min: N(0), max: N(99))")
    t.players.append(True)
    f = listing([f'OwnedBy(Slot("{one}"))', *kind_of(t, m[1].removeprefix("a "))])
    forget(t)
    none = f'Compare(Count(Those(Slot("{slot}"), {f})), Eq, N(0))'
    return [
        f'Discard(who: {ref}, slot: "{slot}")',
        f'ForEach(what: {ref}, slot: "{one}", do: [If(cond: {none}, then: [Draw(who: You)])])',
    ]


@first_rule(
    r"for each opponent who didn't discard two nonland cards this way, (?:you )?draw a card"
)
def who_did_not(t: Text, m: re.Match[str]) -> list[str]:
    s = seen(t)
    if not s.pile or s.pile.how != "discarded":
        raise Refused(m[0])
    one = t.new_slot()
    f = f'[OwnedBy(Slot("{one}")), Not(Type(Land))]'
    few = f"Compare(Count(Those({s.pile.ref}, {f})), Lt, N(2))"
    forget(t)
    return [
        f'ForEach(what: Opponents, slot: "{one}", do: [If(cond: {few}, then: [Draw(who: You)])])'
    ]


@rule(r"up to one target player mills cards equal to ~'s power")
def perhaps_somebody(t: Text, m: re.Match[str]) -> list[str]:
    t.targets.append("(what: [Player], min: N(0))")
    t.players.append(True)
    return [f"Mill(who: Target({len(t.targets) - 1}), count: Power(This))"]


# ---- From graveyards ----


@first_rule(r"(return|exile) (an? [^.]+?) from your graveyard at random((?: to [^.]+)?)")
def at_random_from_there(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[1]} {m[2]} at random from your graveyard{m[3]}")


@first_rule(r"return (one or two target [^.]*?cards) each (with [^.]+? from your graveyard) (.+)")
def each_with(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"return {m[1]} {m[2]} {m[3]}")


@more(
    "target",
    r"target ([^.]*?card) in your graveyard that (was|wasn't) put there (from anywhere this turn|this combat)",
)
def when_it_came(t: Text, m: re.Match[str]) -> str:
    during = "Combat" if m[3] == "this combat" else "Turn"
    came = f"Happened(when: Moves(to: Graveyard), during: {during})"
    if m[2] == "wasn't":
        came = f"Not({came})"
    t.targets.append(f"(what: {listing([*kind_of(t, m[1]), *BURIED, came])})")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


@first_rule(r"return to your hand (target [^.]+)")
def to_hand_first(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target(m[1])
    forget(t)
    return [f"Move(what: {ref}, to: Hand)"]


@first_rule(
    r"(?:Cast|You may cast) any number of ([^.]+? cards) from your graveyard without paying their mana costs"
)
def all_of_these_free(t: Text, m: re.Match[str]) -> list[str]:
    f = listing([*BURIED, *kind_of(t, m[1].replace("and/or", "or"))])
    forget(t)
    return [f"CastFree(what: All({f}), any_number: true)"]


@first_rule(r"you may cast it from your graveyard this turn")
def this_one(t: Text, m: re.Match[str]) -> list[str]:
    if "this card is in your graveyard" not in t.cards.about or t.spell or not t.when:
        raise Refused(m[0])
    forget(t)
    return ["Rules(rules: [MayPlay(what: This)], until: EndOfTurn)"]


@first_rule(
    r"discard X cards, then return a card from your graveyard to your hand for each card discarded this way"
)
def as_many_again(t: Text, m: re.Match[str]) -> list[str]:
    done, back = t.new_slot(), t.new_slot()
    n = f'Count(Slot("{done}"))'
    x = t.amount("X")
    forget(t)
    return [
        f'Discard(who: You, count: {x}, slot: "{done}")',
        chooses("You", BURIED, n, n, back, False, False),
        f'Move(what: Slot("{back}"), to: Hand)',
    ]


@first_rule(
    r"choose up to four target cards in your graveyard\. If ([^.,]+), return those cards to your hand\. Otherwise, an opponent chooses two of "
    r"them\. Leave the chosen cards in your graveyard and put the rest into your hand"
)
def which_two(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target("up to four target cards in your graveyard")
    cond = t.condition(m[1])
    who, slot = t.new_slot(), t.new_slot()
    forget(t)
    left = chooses(
        f'Slot("{who}")', ["In(Graveyard)", f"Among({ref})"], "N(2)", "N(2)", slot, False, False
    )
    return [
        f"If(cond: {cond}, then: [Move(what: {ref}, to: Hand)], or_else: ["
        f'Choose(from: [Opponent], slot: "{who}"), {left}, '
        f'Move(what: Those({ref}, [Not(Among(Slot("{slot}")))]), to: Hand)])'
    ]


@first_rule(
    r"destroy all enchantments, then return all cards in your graveyard destroyed this way to the battlefield"
)
def and_mine_back(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    f = listing([*BURIED, "Not(Token)"])
    return [
        "Destroy(All([Type(Enchantment)]))",
        f'ThisWay("{slot}")',
        f'Move(what: Those(Now(Slot("{slot}")), {f}), to: Battlefield)',
    ]


@first_rule(
    r"put (target [^.]*?card) from a graveyard onto the battlefield under your control attached to a creature you control"
)
def attached_there(t: Text, m: re.Match[str]) -> list[str]:
    """Which creature is chosen as it is put there, one that it can enchant. [CR 303.4i]"""
    ref = t.target(f"{m[1]} from a graveyard")
    slot = t.new_slot()
    forget(t)
    host = f'Slot("{slot}")'
    return [
        f'Choose(from: [Type(Creature), ControlledBy(You), HostFor({ref})], slot: "{slot}")',
        f"If(cond: Is({host}, []), then: [Move(what: {ref}, to: Battlefield, under: You, attached: Some({host}))])",
    ]


# ---- From hands ----


@first_rule(r"shuffle (a|two) cards? from your hand into your library")
def shuffled_away(t: Text, m: re.Match[str]) -> list[str]:
    slot, n = t.new_slot(), t.amount(m[1])
    forget(t)
    return [
        chooses("You", MINE, n, n, slot, False, False),
        f'Move(what: Slot("{slot}"), to: Library)',
        "Shuffle()",
    ]


@first_rule(
    r"you may reveal X ([a-z]+) cards in your hand\. If you do, target creature gets -X/-X until end of turn"
)
def as_many_shown(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target("target creature")
    slot, n = t.new_slot(), t.new_slot()
    forget(t)
    less = f'Times(-1, Stored("{n}"))'
    return [
        chooses(
            "You", [*MINE, *kind_of(t, f"{m[1]} card")], "N(0)", ANY_NUMBER, slot, False, False
        ),
        f'Reveal(what: Slot("{slot}"))',
        f'Remember(slot: "{n}", value: Count(Slot("{slot}")))',
        f"Lasting(what: {ref}, does: [Boost(power: {less}, toughness: {less})])",
    ]


@line_rule(
    r"If you have no land cards in hand, you may reveal your hand rather than pay this spell's mana cost\."
)
def no_lands(p: Parser, m: re.Match[str]) -> list[str]:
    none = "Not(Exists([In(Hand), OwnedBy(You), Type(Land), Not(Among(This))]))"
    return [
        "AlternativeCost(cost: [Reveal(what: [In(Hand), OwnedBy(You)], count: Count(All([In(Hand), OwnedBy(You), Not(Among(This))])))], "
        f"only_if: {none})"
    ]


# ---- From libraries ----


@first_rule(
    r"look at the top card of your library\. You may play a land from the top of your library or cast a spell with mana value less than or equal "
    r"to the damage dealt from the top of your library without paying its mana cost\. If you don't, put that card into your hand"
)
def played_or_kept(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Damage(source: [This]") or t.together:
        raise Refused(m[0])
    slot, done = t.new_slot(), t.new_slot()
    card = f'Slot("{slot}")'
    forget(t)
    return [
        f'Note(what: Top(), slot: "{slot}")',
        f"Reveal(what: {card}, to: You)",
        f"CastFree(what: {card}, play: true, only: [OneOf([Type(Land), ManaValue(Le, TriggeringAmount)])], "
        f'slot: "{done}")',
        f'If(cond: Not(Is(Slot("{done}"), [])), then: [Move(what: {card}, to: Hand)])',
    ]


@first_rule(
    r"search your library and graveyard for up to four creature cards with different names that each have mana value X or less and reveal them\. An "
    r"opponent chooses two of those cards\. Shuffle the chosen cards into your library and put the rest onto the battlefield"
)
def two_and_two(t: Text, m: re.Match[str]) -> list[str]:
    found, who, two = t.new_slot(), t.new_slot(), t.new_slot()
    x = t.amount("X")
    forget(t)
    zones = "OneOf([In(Library), In(Graveyard)])"
    chosen = chooses(
        f'Slot("{who}")', [zones, f'Among(Slot("{found}"))'], "N(2)", "N(2)", two, False, False
    )
    return [
        f"Search(zones: [Library, Graveyard], what: [Type(Creature), ManaValue(Le, {x})], max: N(4), "
        f'together: [DifferentNames], reveal: true, slot: "{found}")',
        f'Choose(from: [Opponent], slot: "{who}")',
        chosen,
        f'Move(what: Those(Slot("{two}"), [In(Graveyard)]), to: Library)',
        # Shuffling loses sight of what is still in the library.
        f'Move(what: Those(Slot("{found}"), [Not(Among(Slot("{two}")))]), to: Battlefield)',
        "Shuffle()",
    ]


@first_rule(
    r"each player who controls fewer lands than the player who controls the most lands searches their library for a number of basic land cards less "
    r"than or equal to the difference, puts those cards onto the battlefield tapped, then shuffles"
)
def up_to_the_most_lands(t: Text, m: re.Match[str]) -> list[str]:
    most, who, found = t.new_slot(), t.new_slot(), t.new_slot()
    lands = "Count(All([Type(Land), ControlledBy({})]))"
    fewer = lands.format('Slot("them")')
    least = f'Sum([Stored("{most}"), Times(-1, {fewer})])'
    forget(t)
    each = lands.format('Slot("it")')
    return [
        f'Remember(slot: "{most}", value: Most(of: Players, each: {each}))',
        f'Note(what: Those(Players, [Player, Controls([Type(Land)], Lt, Stored("{most}"))]), slot: "{who}")',
        f'Search(who: Slot("{who}"), what: [Type(Land), Supertype(Basic)], max: {least}, slot: "{found}")',
        f'Move(what: Slot("{found}"), to: Battlefield, tapped: true, under: Owner)',
        f'Shuffle(who: Slot("{who}"))',
    ]


@first_rule(
    r"you may look at the top two cards of that library\. You may exile one of those cards\. Then put the rest on top of that library in any order"
)
def theirs_looked_at(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Shuffles("):
        raise Refused(m[0])
    pile, out = t.new_slot(), t.new_slot()
    cards = f'Slot("{pile}")'
    left = Cards(f'Those({cards}, [Not(Among(Slot("{out}")))])', True, "Library")
    forget(t)
    return [
        f'May(then: [Note(what: Top(of: TriggeringPlayer, count: N(2)), slot: "{pile}"), '
        f"Reveal(what: {cards}, to: You), "
        f"{chooses('You', ['In(Library)', f'Among({cards})'], 'N(0)', 'N(1)', out, False, False)}, "
        f'Move(what: Slot("{out}"), to: Exile), {listing(put(t, left, Place("Library", order="any")))[1:]})'
    ]


@first_rule(
    r"exile it and the top six cards of your library in a face-down pile\. If you do, shuffle that pile and put it back on top of your library"
)
def hidden_among_them(t: Text, m: re.Match[str]) -> list[str]:
    if "what: [This" not in t.when or "to: Graveyard" not in t.when:
        raise Refused(m[0])
    slot = t.new_slot()
    pile = f'Slot("{slot}")'
    forget(t)
    # Only what comes from the library, if it isn't there any more, doesn't do it.
    return [
        f"If(cond: Is(Now(This), [In(Graveyard)]), then: [Did(act: Pile, who: You), Move(what: Each([Now(This), Top(count: N(6))]), to: Exile, "
        f'face_down: (), slot: "{slot}"), Move(what: Those({pile}, [In(Exile)]), to: Library, random: true)])'
    ]


@first_rule(
    r"target player reveals cards from the top of their library until a card with that name is revealed\. If it is, that player puts the rest of the revealed "
    r"cards into their graveyard and puts the card with the chosen name on top of their library\. Otherwise, the player shuffles"
)
def down_to_the_name(t: Text, m: re.Match[str]) -> list[str]:
    who, slot = t.player("target player"), t.new_slot()
    forget(t)
    pile = f'Slot("{slot}")'
    one = f'Those({pile}, [Chosen("name")])'
    return [
        f'Note(what: TopUntil(of: {who}, what: [Chosen("name")]), slot: "{slot}")',
        f"Reveal(what: {pile})",
        f"If(cond: Compare(Count({one}), Ge, N(1)), then: "
        f'[Move(what: Those({pile}, [Not(Chosen("name"))]), to: Graveyard)], or_else: [Shuffle(who: {who})])',
    ]


@first_rule(
    r"~'s owner shuffles it into their library\. If that player does, they reveal cards from the top of that library until a card named ~ is revealed\. The player "
    r"puts that card onto the battlefield and all other cards revealed this way into their graveyard"
)
def another_of_it(t: Text, m: re.Match[str]) -> list[str]:
    who, slot = t.new_slot(), t.new_slot()
    forget(t)
    pile, name = f'Slot("{slot}")', f'Named("{t.cards.name}")'
    owner = f'Slot("{who}")'
    return [
        f'If(cond: Exists([This]), then: [Note(what: Owner(This), slot: "{who}"), Move(what: This, to: Library), '
        f'Shuffle(who: {owner}), Note(what: TopUntil(of: {owner}, what: [{name}]), slot: "{slot}"), '
        f"Reveal(what: {pile}), Move(what: Those({pile}, [{name}]), to: Battlefield, under: Owner), "
        f"Move(what: Those({pile}, [Not({name})]), to: Graveyard)])"
    ]


@first_rule(
    r"look at the top card of each player's library, then exile those cards face down\. You may play them without paying their mana costs for as long as they "
    r"remain exiled"
)
def everyones_top(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    cards = f'Slot("{slot}")'
    return [
        f'Note(what: Top(of: Players), slot: "{slot}")',
        f"Reveal(what: {cards}, to: You)",
        f'Move(what: {cards}, to: Exile, face_down: (), slot: "{slot}")',
        f"Rules(rules: {listing([f'Shows(what: {cards}, to: You)', *free_plays(cards)])}, until: Forever)",
    ]


@first_rule(
    r"look at the top card of your library\. If it's an? ([A-Z][a-z]+) card, you may reveal it and put it into your hand\. If you don't put it into your hand, you "
    r"may put it on the bottom of your library"
)
def hand_or_bottom(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    card = f'Slot("{slot}")'
    under = f"May(then: [Move(what: {card}, to: Library, bottom: true)])"
    return [
        f'Note(what: Top(), slot: "{slot}")',
        f"Reveal(what: {card}, to: You)",
        f"If(cond: Is({card}, [{t.subtype(m[1])}]), then: [May(then: [Reveal(what: {card}), Move(what: {card}, to: Hand)], "
        f"or_else: [{under}])], or_else: [{under}])",
    ]


@first_rule(
    r"look at (target player)'s hand, the top card of that player's library, and any face-down creatures they control"
)
def all_that_is_hidden(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    t.subject = "You"
    forget(t)
    return [
        f"Reveal(what: Each([All([In(Hand), OwnedBy({who})]), Top(of: {who}), "
        f"All([Type(Creature), FaceDown, ControlledBy({who})])]), to: You)"
    ]


def swapped(t: Text, m: re.Match[str]) -> list[str]:
    ref, who, slot = t.target(m[1]), t.new_slot(), t.new_slot()
    forget(t)
    owner, card = f'Slot("{who}")', f'Slot("{slot}")'
    return [
        f'Note(what: Owner({ref}), slot: "{who}")',
        f"Move(what: {ref}, to: Library)",
        f"Shuffle(who: {owner})",
        f'Move(what: Top(of: {owner}), to: Exile, slot: "{slot}")',
        f"If(cond: Is({card}, [Type(Land)]), then: [Move(what: {card}, to: Battlefield, under: Owner)], "
        f'or_else: [ForEach(what: {owner}, slot: "caster", do: [CastFree(who: Slot("caster"), what: {card})])])',
    ]


# ---- Searching and what then ----


@first_rule(
    r"search your library for (a basic land card), reveal it, put it into your hand, then shuffle\. (?:You may put that card onto the battlefield instead of putting it "
    r"into your hand if ([^.]+)|If (this spell was kicked), search your library for two basic land cards instead of one)"
)
def more_than_usual(t: Text, m: re.Match[str]) -> list[str]:
    cond = t.condition(m[2] or m[3])
    slot = t.new_slot()
    card = f'Slot("{slot}")'
    search = "Search(what: [Type(Land), Supertype(Basic)], {}reveal: true, " + f'slot: "{slot}")'
    forget(t)
    hand = f"Move(what: {card}, to: Hand)"
    if m[3]:
        return [search.format(f"max: If({cond}, N(2), N(1)), "), hand, "Shuffle()"]
    there = f"May(then: [Move(what: {card}, to: Battlefield)], or_else: [{hand}])"
    return [
        search.format(""),
        f"If(cond: AllOf([Is({card}, []), {cond}]), then: [{there}], or_else: [{hand}])",
        "Shuffle()",
    ]


# ---- What another cost did ----


@first_rule(r"you draw three cards, then an opponent creates two Treasure tokens and they scry 2")
def treasures_for_somebody(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    who = f'Slot("{slot}")'
    forget(t)
    return [
        "Draw(who: You, count: N(3))",
        f'Choose(from: [Opponent], slot: "{slot}")',
        f"Create(token: Named(Treasure), count: N(2), who: {who})",
        f"Act(act: Scry, count: N(2), who: {who})",
    ]


@first_rule(r"If (the \{\S+\} cost was) paid, ([^.]+)\. If that cost wasn't paid, ([^.]+)")
def paid_or_not(t: Text, m: re.Match[str]) -> list[str]:
    cond = t.condition(f"{m[1]} paid")
    one, other = t.copy(), t.copy()
    first, second = one.clause(m[2]), other.clause(m[3])
    if one.targets != t.targets or other.targets != t.targets:
        raise Refused("targets of one of them")
    t.slots, t.used_x = max(one.slots, other.slots), one.used_x or other.used_x
    forget(t)
    return [f"If(cond: {cond}, then: {listing(first)}, or_else: {listing(second)})"]


@first_rule(
    r"an opponent chooses up to two nonland permanents they control and returns them to their owner's hand"
)
def spared(t: Text, m: re.Match[str]) -> list[str]:
    slot, two = t.new_slot(), t.new_slot()
    who = f'Slot("{slot}")'
    forget(t)
    return [
        f'Choose(from: [Opponent], slot: "{slot}")',
        chooses(
            who, ["Not(Type(Land))", f"ControlledBy({who})"], "N(0)", "N(2)", two, False, False
        ),
        f'Move(what: Slot("{two}"), to: Hand)',
    ]


# ---- In exile ----


@first_rule(r"you may cast a spell from among (?:those cards|the exiled cards)")
def one_of_those(t: Text, m: re.Match[str]) -> list[str]:
    """Now, for what it costs. [CR 608.2g]"""
    s = seen(t)
    if not s.pile or s.pile.zone != "Exile" or not s.pile.many:
        raise Refused(m[0])
    slot = t.new_slot()
    f = ["In(Exile)", f"Among({s.pile.ref})", "Not(Type(Land))"]
    forget(t)
    return [
        chooses("You", f, "N(0)", "N(1)", slot, False, False),
        f'CastPaying(what: Slot("{slot}"))',
    ]


@first_rule(
    r"you may (put an? \S+ counter on ~)\. If you don't, you may cast the exiled nonland card (.+)"
)
def or_cast_it(t: Text, m: re.Match[str]) -> list[str]:
    card = known(t, "that card")
    if not card or card.zone != "Exile" or card.many:
        raise Refused(m[0])
    first, second = t.copy(), t.copy()
    counter = first.clause(m[1])
    cast = second.effects(f"You may cast that card {m[2]}.")
    t.slots = max(first.slots, second.slots)
    forget(t)
    return [f"May(then: {listing(counter)}, or_else: {listing(cast)})"]


@first_rule(
    r"counter (target spell)\. If a permanent spell is countered this way, exile it instead of putting it into its owner's graveyard\. You may cast that card without paying "
    r"its mana cost for as long as it remains exiled"
)
def only_what_stays(t: Text, m: re.Match[str]) -> list[str]:
    ref, slot = t.target(m[1]), t.new_slot()
    lasting = listing(kind_of(t, "permanent card"))
    forget(t)
    return [
        f"If(cond: Is({ref}, {lasting}), then: [CounterTo(what: {ref}, to: Exile), "
        f'Note(what: Those(Now({ref}), [In(Exile)]), slot: "{slot}"), '
        f'Rules(rules: [MayPlay(what: Those(Slot("{slot}"), [Not(Type(Land))]), paying: Some([]))], until: Forever)], '
        f"or_else: [Counter({ref})])"
    ]


@first_rule(
    r"return target permanent you control to its owner's hand\. If it has unearth, instead exile it, then return that card to its owner's hand"
)
def by_way_of_exile(t: Text, m: re.Match[str]) -> list[str]:
    ref, slot = t.target("target permanent you control"), t.new_slot()
    forget(t)
    return [
        f'If(cond: Is({ref}, [Has(Unearth)]), then: [Move(what: {ref}, to: Exile, slot: "{slot}"), '
        f'Move(what: Slot("{slot}"), to: Hand)], or_else: [Move(what: {ref}, to: Hand)])'
    ]


@first_rule(
    r"put a (flying) counter on any creature you control if a creature card in your graveyard has flying\. Repeat this process for ([a-z ,]+)\. Then put a \+1/\+1 counter on ~ "
    r"for each counter put on a creature this way"
)
def one_after_another(t: Text, m: re.Match[str]) -> list[str]:
    n, slot = t.new_slot(), t.new_slot()
    forget(t)
    out = [f'Remember(slot: "{n}", value: N(0))']
    one = f'Slot("{slot}")'
    for word in [m[1], *re.split(r", and |, ", m[2])]:
        has = f"Has({word.title().replace(' ', '')})"
        out.append(
            f"If(cond: Exists([In(Graveyard), OwnedBy(You), Type(Creature), {has}]), then: ["
            f'Choose(from: [Type(Creature), ControlledBy(You), CanGetCounters], slot: "{slot}"), '
            f'If(cond: Is({one}, []), then: [PutCounters(kind: "{word}", on: {one}), '
            f'Remember(slot: "{n}", value: Sum([Stored("{n}"), N(1)]))])])'
        )
    return [*out, f'PutCounters(kind: "+1/+1", count: Stored("{n}"), on: This)']


@first_rule(
    r"for each card type among noncreature spells you've cast this turn, you may put a card of that type from among the revealed cards into your hand\. Put the rest on the bottom "
    r"of your library in a random order"
)
def one_of_each_type(t: Text, m: re.Match[str]) -> list[str]:
    s = seen(t)
    if not s.pile or s.pile.zone != "Library" or s.taken:
        raise Refused(m[0])
    out: list[str] = []
    chosen: list[str] = []
    for kind in (
        "Artifact",
        "Battle",
        "Enchantment",
        "Instant",
        "Kindred",
        "Planeswalker",
        "Sorcery",
    ):
        slot = t.new_slot()
        apart = [f'Not(Among(Slot("{x}")))' for x in chosen]
        f = ["In(Library)", f"Among({s.pile.ref})", f"Type({kind})", *apart]
        cast = f"Happened(when: Casts(who: You, what: [Not(Type(Creature)), Type({kind})]))"
        pick = chooses("You", f, "N(0)", "N(1)", slot, False, False)
        out += [f'Note(what: Each([]), slot: "{slot}")', f"If(cond: {cast}, then: [{pick}])"]
        chosen.append(slot)
    all_ = "Each([" + ", ".join(f'Slot("{x}")' for x in chosen) + "])"
    ref = s.pile.ref
    forget(t)
    return [
        *out,
        f"Move(what: {all_}, to: Hand)",
        f"Move(what: Those({ref}, [In(Library)]), to: Library, bottom: true, random: true)",
    ]


# ---- What is so ----


ALL_OF_IT = re.compile(r"If X is (\d+) or more, do all of the above\.")


@rule(ALL_OF_IT.pattern.removesuffix(r"\."))
def all_of_that(t: Text, m: re.Match[str]) -> list[str]:
    """`or_all` has the conditions of the others say so."""
    return []


def or_all(p: Parser, abilities: list[str]) -> list[str]:
    if not (m := ALL_OF_IT.search(p.about)):
        return abilities
    one = r"Compare\(X, Eq, N\(\d+\)\)"
    return [re.sub(one, rf"AnyOf([\g<0>, Compare(X, Ge, N({m[1]}))])", a) for a in abilities]


TOGETHER.append(or_all)


@rule(
    r"If X is 2, you may choose a player\. They return a creature they control to its owner's hand"
)
def somebody_returns(t: Text, m: re.Match[str]) -> list[str]:
    who, slot = t.new_slot(), t.new_slot()
    theirs = f'[Type(Creature), ControlledBy(Slot("{who}"))]'
    return [
        f"If(cond: {t.condition('X is 2')}, then: ["
        f'Choose(from: [Player], min: N(0), slot: "{who}"), If(cond: Is(Slot("{who}"), [Player]), then: ['
        f'Choose(who: Slot("{who}"), from: {theirs}, slot: "{slot}"), Move(what: Slot("{slot}"), to: Hand)])])'
    ]


@more(
    "condition",
    r"(there are five colors [^,]+), (there are six or more card types [^,]+), and (your life total [^,]+)",
)
def all_three(t: Text, m: re.Match[str]) -> str:
    return f"AllOf([{', '.join(t.condition(x) for x in m.groups())}])"


@more(
    "condition",
    r"you've cast a spell from a graveyard or activated an ability of a card in a graveyard this turn",
)
def from_a_graveyard(t: Text, m: re.Match[str]) -> str:
    return (
        "AnyOf([Happened(when: Casts(who: You, what: [CastFrom(Graveyard)])), "
        "Happened(when: Activates(who: You, what: [In(Graveyard)]))])"
    )


@more(
    "condition",
    r"there are six or more card types among permanents you control and/or cards in your graveyard",
)
def six_types(t: Text, m: re.Match[str]) -> str:
    return "Compare(TypesAmong(Each([All([ControlledBy(You)]), All([In(Graveyard), OwnedBy(You)])])), Ge, N(6))"


SPECIAL_LANDS = 'Type(Land), OneOf([Supertype(Basic), Subtype("Sphere"), Subtype("Locus")])'


@first_rule(r"search your library for a basic, Sphere, or Locus land card, (.+)")
def special_land(t: Text, m: re.Match[str]) -> list[str]:
    found = t.effects(f"Search your library for a basic land card, {m[1]}.")
    return [x.replace("Type(Land), Supertype(Basic)", SPECIAL_LANDS) for x in found]


@more(
    "condition",
    r"there are nine or more lands with different names among the basic, Sphere, and Locus lands you control",
)
def nine_names(t: Text, m: re.Match[str]) -> str:
    return f"Compare(DifferentNames(All([{SPECIAL_LANDS}, ControlledBy(You)])), Ge, N(9))"


# ---- Always ----


@line_rule(
    r"You may spend mana as though it were mana of any color to cast spells you don't own or to activate abilities of permanents you control but don't own\."
)
def for_what_is_theirs(p: Parser, m: re.Match[str]) -> list[str]:
    theirs = "Not(OwnedBy(You))"
    return [
        f"AnyMana(of: Some(Spells(cast_by: Some(You), what: [{theirs}])), colors_only: true)",
        f"AnyMana(of: Some(Abilities(activated_by: Some(You), of: [ControlledBy(You), {theirs}])), colors_only: true)",
    ]


# ---- Clash and dice ----


@first_rule(
    r"clash with an opponent\. If you win, target player discards two cards\. Otherwise, that player discards a card"
)
def teeth(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("target player")
    clash = t.clause("clash with an opponent")
    n = f"If({t.condition('you win')}, N(2), N(1))"
    forget(t)
    return [*clash, f"Discard(who: {who}, count: {n})"]


# ---- Counters that were there ----


@first_rule(
    r"remove all ([a-z]+) counters from ~\. If no counters were removed this way, (put an? \1 counter on ~ and draw a card)\. Otherwise, (add [^.]+)"
)
def ebb_and_flood(t: Text, m: re.Match[str]) -> list[str]:
    n = t.new_slot()
    none, some = t.copy(), t.copy()
    first, second = none.effects(f"{m[2]}."), some.effects(f"{m[3]}.")
    return [
        f'Remember(slot: "{n}", value: Counters("{m[1]}", This))',
        f'RemoveCounters(kind: Some("{m[1]}"), from: This)',
        f'If(cond: Compare(Stored("{n}"), Eq, N(0)), then: {listing(first)}, or_else: {listing(second)})',
    ]


@more("cost", r"Remove an? ([a-z]+) counter from ~ and return it to its owner's hand")
def off_and_back(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    return [f'RemoveCounters(kinds: ["{m[1]}"])', "Return(what: [This])"], "Battlefield"
