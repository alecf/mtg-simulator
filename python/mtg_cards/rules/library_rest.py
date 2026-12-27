"""Cards between zones: what is left over, each said by one or two cards."""

from __future__ import annotations

import re

from ..parse import Refused, Text, listing, more
from .library import (
    ANY_NUMBER,
    chooses,
    first_rule,
    remember,
    seen,
)

BOTTOM = "to: Library, bottom: true, random: true"


def forget(t: Text) -> None:
    remember(t, pile=None, taken=(), one=None)


def hand_of(who: str, *like: str) -> str:
    return f"All({listing(['In(Hand)', f'OwnedBy({who})', *like])})"


# ---- Hands ----


@first_rule(
    r"(target (?:player|opponent)) discards (\w+) cards\. If fewer than \2 cards were discarded this way, you draw cards equal to the difference"
)
def the_difference(t: Text, m: re.Match[str]) -> list[str]:
    who, n, slot = t.player(m[1]), t.amount(m[2]), t.new_slot()
    forget(t)
    return [
        f'Discard(who: {who}, count: {n}, slot: "{slot}")',
        f'Draw(who: You, count: Sum([{n}, Times(-1, Count(Slot("{slot}")))]))',
    ]


@first_rule(r"(target player) chooses a card in their hand and discards the rest")
def all_but_one(t: Text, m: re.Match[str]) -> list[str]:
    who, slot = t.player(m[1]), t.new_slot()
    forget(t)
    rest = hand_of(who, f'Not(Among(Slot("{slot}")))')
    return [
        chooses(who, ["In(Hand)", f"OwnedBy({who})"], "N(1)", "N(1)", slot, False, False),
        f"Discard(who: {who}, these: Some({rest}))",
    ]


@first_rule(
    r"choose a (color|creature type)\. (Target player) reveals their hand and discards all ((?:creature )?)cards of that (color|type)"
    r"(\. Then destroy all creatures of that type that player controls\. They can't be regenerated)?"
)
def all_of_a_kind(t: Text, m: re.Match[str]) -> list[str]:
    word = "color" if m[1] == "color" else "type"
    if m[4] != word or (word == "type") != bool(m[3]) or (word == "color" and m[5]):
        raise Refused(m[0])
    who = t.player("target player")
    forget(t)
    kind = ["Type(Creature)"] if m[3] else []
    any_ = "Color" if word == "color" else "CreatureType"
    out = [
        f'ChooseWord(from: Any({any_}), slot: "{word}")',
        f"Reveal(what: {hand_of(who)})",
        f"Discard(who: {who}, these: Some({hand_of(who, *kind, f'Chosen({chr(34)}{word}{chr(34)})')}))",
    ]
    if m[5]:
        what = listing(["Type(Creature)", 'Chosen("type")', f"ControlledBy({who})"])
        out.append(f"DestroyForGood(All({what}))")
    return out


@first_rule(
    r"choose a card name\. Target opponent reveals X cards at random from their hand\. Then that player discards all cards with that name revealed this way"
)
def named_by_chance(t: Text, m: re.Match[str]) -> list[str]:
    who, slot = t.player("target opponent"), t.new_slot()
    forget(t)
    shown = f'Slot("{slot}")'
    return [
        'ChooseWord(from: CardNames([]), slot: "name")',
        chooses(who, ["In(Hand)", f"OwnedBy({who})"], "X", "X", slot, True, False),
        f"Reveal(what: {shown})",
        f'Discard(who: {who}, these: Some(Those({shown}, [Chosen("name")])))',
    ]


@first_rule(
    r"If an instant card or a card with flash is exiled this way, they lose (\d+) life\. Otherwise, you lose (\d+) life"
)
def trap_or_not(t: Text, m: re.Match[str]) -> list[str]:
    s = seen(t)
    if not s.one or s.one.many or s.one.zone != "Exile" or len(t.targets) != 1:
        raise Refused(m[0])
    quick = f"Exists([In(Exile), Among({s.one.ref}), OneOf([Type(Instant), Has(Flash)])])"
    return [
        f"If(cond: {quick}, then: [LoseLife(who: Target(0), amount: N({m[1]}))], "
        f"or_else: [LoseLife(who: You, amount: N({m[2]}))])"
    ]


@first_rule(
    r"each player chooses a card in their hand\. Then each player reveals their chosen card\. The owner of each creature card revealed this way with the lowest "
    r"mana value puts it onto the battlefield"
)
def smallest_first(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    shown = f'Slot("{slot}")'
    creatures = f"Those({shown}, [Type(Creature)])"
    least = f"ManaValue(Eq, Lowest(ManaValue, {creatures}))"
    return [
        chooses("Players", ["In(Hand)", "OwnedBy(Players)"], "N(1)", "N(1)", slot, False, False),
        f"Reveal(what: {shown})",
        f"Move(what: Those({shown}, [Type(Creature), {least}]), to: Battlefield, under: Owner)",
    ]


@first_rule(
    r"put an? ([a-z]+) counter on ~, then each player exiles X permanents they control and/or cards from their hand, where X is the number of \1 counters on ~"
)
def into_madness(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    n, all_ = f'Counters("{m[1]}", This)', f'Slot("{slot}")'
    one, who = f"one of {slot}", 'Slot("chooser")'
    there = (
        f"OneOf([AllOf([In(Battlefield), ControlledBy({who})]), AllOf([In(Hand), OwnedBy({who})])])"
    )
    return [
        f'PutCounters(kind: "{m[1]}", on: This)',
        f'ForEach(what: Players, slot: "chooser", do: [Choose(who: {who}, from: [{there}], min: {n}, max: {n}, slot: "{one}"), '
        f'Note(what: Each([{all_}, Slot("{one}")]), slot: "{slot}")])',
        f"Move(what: {all_}, to: Exile)",
    ]


@more("value", r"the damage")
def that_damage(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Damage(") or t.together:
        raise Refused(m[0])
    return "TriggeringAmount"


@first_rule(
    r"target opponent reveals a card at random from their hand\. If it's an instant or sorcery card, exile it\. You may cast it without paying its mana cost for "
    r"as long as it remains exiled\. At the beginning of the next end step, if you haven't cast it, return it to its owner's hand"
)
def borrowed(t: Text, m: re.Match[str]) -> list[str]:
    who, one, out = t.player("target opponent"), t.new_slot(), t.new_slot()
    forget(t)
    # It is another object as soon as it is anywhere else. [CR 400.7]
    there = f'Those(Slot("{out}"), [In(Exile)])'
    back = (
        f"(when: Step(step: End, whose: Players), body: (effects: [Move(what: {there}, to: Hand)]))"
    )
    return [
        chooses(who, ["In(Hand)", f"OwnedBy({who})"], "N(1)", "N(1)", one, True, False),
        f'Reveal(what: Slot("{one}"))',
        f'If(cond: Is(Slot("{one}"), [OneOf([Type(Instant), Type(Sorcery)])]), then: ['
        f'Move(what: Slot("{one}"), to: Exile, slot: "{out}"), '
        f"Rules(rules: [MayPlay(what: {there}, paying: Some([]))], until: Forever), "
        f"Delayed(ability: {back})])",
    ]


# ---- Libraries ----


@first_rule(
    r"choose a card name\. Reveal cards from the top of your library until you reveal a card with that name, then put that card into your hand\. Exile all other "
    r"cards revealed this way, and you lose (\d+) life for each of the exiled cards"
)
def from_the_vault(t: Text, m: re.Match[str]) -> list[str]:
    pile, out = t.new_slot(), t.new_slot()
    forget(t)
    lost = f'Count(Those(Slot("{out}"), [In(Exile)]))'
    each = lost if m[1] == "1" else f"Times({m[1]}, {lost})"
    return [
        'ChooseWord(from: CardNames([]), slot: "name")',
        f'Note(what: TopUntil(what: [Chosen("name")]), slot: "{pile}")',
        f'Reveal(what: Slot("{pile}"))',
        f'Move(what: Those(Slot("{pile}"), [Chosen("name")]), to: Hand)',
        f'Move(what: Those(Slot("{pile}"), [Not(Chosen("name"))]), to: Exile, slot: "{out}")',
        f"LoseLife(who: You, amount: {each})",
    ]


@first_rule(
    r"look at the top (\w+) cards of your library\. If you control more creatures than each other player, put two of those cards into your hand\. Otherwise, put "
    r"one of them into your hand\. Then put the rest on the bottom of your library in any order"
)
def advice(t: Text, m: re.Match[str]) -> list[str]:
    pile, taken, low = t.new_slot(), t.new_slot(), t.new_slot()
    forget(t)
    f = ["In(Library)", f'Among(Slot("{pile}"))']
    most = t.condition("you control more creatures than each other player")
    two = chooses("You", f, "N(2)", "N(2)", taken, False, False)
    one = chooses("You", f, "N(1)", "N(1)", taken, False, False)
    return [
        f'Note(what: Top(count: {t.amount(m[1])}), slot: "{pile}")',
        f'Reveal(what: Slot("{pile}"), to: You)',
        f"If(cond: {most}, then: [{two}], or_else: [{one}])",
        f'Move(what: Slot("{taken}"), to: Hand)',
        chooses("You", f, ANY_NUMBER, ANY_NUMBER, low, False, True),
        f'Move(what: Slot("{low}"), to: Library, bottom: true)',
    ]


@first_rule(
    r"you may reveal the top card of your library\. If an? (artifact|creature|land|enchantment) card is revealed this way, draw a card\. If you don't draw a card "
    r"this way, put (\w+) \+1/\+1 counters on ~"
)
def scrapped(t: Text, m: re.Match[str]) -> list[str]:
    top, drawn = t.new_slot(), t.new_slot()
    forget(t)
    draw = f'If(cond: Is(Slot("{top}"), [Type({m[1].title()})]), then: [Draw(who: You, slot: "{drawn}")])'
    return [
        f'May(then: [Note(what: Top(), slot: "{top}"), Reveal(what: Slot("{top}")), {draw}])',
        f'If(cond: Compare(Count(Slot("{drawn}")), Eq, N(0)), '
        f'then: [PutCounters(kind: "+1/+1", count: {t.amount(m[2])}, on: This)])',
    ]


@first_rule(
    r"you may reveal the top card of your library\. If it shares a card type with that spell, counter that spell and that opponent may cast the revealed card "
    r"without paying its mana cost"
)
def swindled(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(who: Opponents") or t.together or t.targets:
        raise Refused(m[0])
    top = t.new_slot()
    forget(t)
    card = f'Slot("{top}")'
    return [
        f'May(then: [Note(what: Top(), slot: "{top}"), Reveal(what: {card}), '
        f"If(cond: Is({card}, [SharesCardType(Triggering)]), "
        f"then: [Counter(Triggering), CastFree(who: TriggeringPlayer, what: {card})])])"
    ]


@first_rule(
    r"reveal the top (\w+) cards of your library\. For each (white|blue|black|red|green) mana symbol in the mana costs of the revealed cards, (target opponent) "
    r"mills a card\. Then put the cards you revealed this way on the bottom of your library in any order"
)
def ground(t: Text, m: re.Match[str]) -> list[str]:
    who, pile, low = t.player(m[3]), t.new_slot(), t.new_slot()
    forget(t)
    all_ = f'Slot("{pile}")'
    return [
        f'Note(what: Top(count: {t.amount(m[1])}), slot: "{pile}")',
        f"Reveal(what: {all_})",
        f"Mill(who: {who}, count: ManaSymbols([{m[2].title()}], {all_}))",
        chooses("You", ["In(Library)", f"Among({all_})"], ANY_NUMBER, ANY_NUMBER, low, False, True),
        f'Move(what: Slot("{low}"), to: Library, bottom: true)',
    ]


@first_rule(
    r"any number of target players may each (search their library for [^.]+), put it onto the battlefield under their control, then shuffle"
)
def each_that_is_chosen(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or "shuffle" in m[1]:
        raise Refused(m[0])
    found = t.clause(f"each player may {m[1]}, put it onto the battlefield, then shuffle")
    said = " ".join(found)
    if "Players" not in said or "Opponents" in said:
        raise Refused(m[0])
    t.targets.append("(what: [Player], min: N(0), max: N(99))")
    t.players.append(True)
    forget(t)
    return [x.replace("Players", "Target(0)") for x in found]


@first_rule(
    r"If (there are four or more card types among cards in your graveyard), search the graveyard, hand, and library of that spell's controller for any number of "
    r"cards with the same name as that spell, exile those cards, then that player shuffles"
)
def every_copy(t: Text, m: re.Match[str]) -> list[str]:
    if len(t.targets) != 1 or "In(Stack)" not in t.targets[0]:
        raise Refused(m[0])
    cond = t.condition(m[1])
    found = t.effects(
        "Search its controller's graveyard, hand, and library for any number of cards with the same name as that spell and exile them. Then that player shuffles."
    )
    return [f"If(cond: {cond}, then: {listing(found)})"]


# ---- Graveyards ----


@first_rule(r"put the top card of your graveyard on the bottom of your library")
def dug_up(t: Text, m: re.Match[str]) -> list[str]:
    forget(t)
    return [
        "Move(what: All([In(Graveyard), OwnedBy(You), Topmost([])]), to: Library, bottom: true)"
    ]


@first_rule(
    r"exile up to one card of each card type from defending player's graveyard\. Put a \+1/\+1 counter on ~ for each card exiled this way"
)
def gorged(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Attacks(what: [This]"):
        raise Refused(m[0])
    one, out = t.new_slot(), t.new_slot()
    forget(t)
    # Those that a card can have outside of the command zone. [CR 205.2a]
    types = ("Artifact", "Battle", "Creature", "Enchantment", "Instant", "Kindred", "Land",
             "Planeswalker", "Sorcery")  # fmt: skip
    each = f"OneEach({listing(f'[Type({x})]' for x in types)})"
    return [
        chooses(
            "You",
            ["In(Graveyard)", "OwnedBy(Defender)"],
            "N(0)",
            f"N({len(types)})",
            one,
            False,
            False,
            [each],
        ),
        f'Move(what: Slot("{one}"), to: Exile, slot: "{out}")',
        f'PutCounters(kind: "+1/+1", count: Count(Those(Slot("{out}"), [In(Exile)])), on: This)',
    ]


@first_rule(
    r"you may put the top creature card of defending player's graveyard onto the battlefield under your control\. If you do, ~ assigns no combat damage this turn"
)
def danced(t: Text, m: re.Match[str]) -> list[str]:
    if "This" not in t.when or t.together:
        raise Refused(m[0])
    new = t.new_slot()
    forget(t)
    top = "All([In(Graveyard), OwnedBy(Defender), Topmost([Type(Creature)])])"
    none = "Rules(rules: [Replace(would: Damage(by: [This], combat: true), does: [Do([])])])"
    return [
        f'May(then: [Move(what: {top}, to: Battlefield, slot: "{new}"), '
        f'If(cond: Is(Slot("{new}"), []), then: [{none}])])'
    ]


@first_rule(
    r"you may sacrifice an? ([A-Z][a-z]+) or ([A-Z][a-z]+)\. If you do, return all other \1 and \2 creature cards from your graveyard to the battlefield"
)
def promised(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    kin = f"OneOf([{t.subtype(m[1])}, {t.subtype(m[2])}])"
    others = (
        f'[In(Graveyard), OwnedBy(You), Type(Creature), {kin}, Not(Among(Now(Slot("{slot}"))))]'
    )
    return [
        f'MayPay(cost: [Sacrifice(what: [{kin}], slot: "{slot}")], '
        f"then: [Move(what: All({others}), to: Battlefield)])"
    ]


@first_rule(
    r"return (target card from your graveyard) to your hand if it shares a card type with the card exiled this way"
)
def wise(t: Text, m: re.Match[str]) -> list[str]:
    paid = t.thing("the exiled card")
    ref = t.target(m[1])
    forget(t)
    return [f"If(cond: Is({ref}, [SharesCardType({paid})]), then: [Move(what: {ref}, to: Hand)])"]


@first_rule(r"that creature's controller returns ~ from its owner's graveyard to the battlefield")
def travels(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Moves(what: [Among(Host(This))]") or t.together:
        raise Refused(m[0])
    forget(t)
    # Under their control, and so they choose what it enchants. [CR 303.4f]
    return [
        "Move(what: Now(This), to: Battlefield, under: Player(Controller(Triggering)))",
    ]


@first_rule(
    r"that player chooses a permanent for each card in their graveyard, then untaps those permanents"
)
def unstuck(t: Text, m: re.Match[str]) -> list[str]:
    who, slot = t.player("that player"), t.new_slot()
    forget(t)
    n = f"CardsIn(Graveyard, {who})"
    return [
        chooses(who, ["In(Battlefield)"], n, n, slot, False, False),
        f'Untap(Slot("{slot}"))',
    ]


@more("target", r"(up to one )?target card from defending player's graveyard")
def of_the_defender(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Attacks("):
        raise Refused(m[0])
    least = ", min: N(0)" if m[1] else ""
    t.targets.append(f"(what: [In(Graveyard), OwnedBy(Defender)]{least})")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


# ---- Exile ----


@first_rule(
    r"exile all creatures\. (Each player may put any number of creature cards from their hand onto the battlefield)\. Then put all cards exiled this way into "
    r"their owners' hands"
)
def worlds(t: Text, m: re.Match[str]) -> list[str]:
    out = t.new_slot()
    forget(t)
    between = t.effects(m[1] + ".")
    forget(t)
    return [
        f'Move(what: All([Type(Creature)]), to: Exile, slot: "{out}")',
        *between,
        f'Move(what: Those(Slot("{out}"), [In(Exile)]), to: Hand)',
    ]


@first_rule(r"put target exiled card with warp on the bottom of its owner's library")
def warped_away(t: Text, m: re.Match[str]) -> list[str]:
    ref = f"Target({len(t.targets)})"
    t.targets.append("(what: [In(Exile), Has(Warp)])")
    t.players.append(False)
    forget(t)
    return [f"Move(what: {ref}, to: Library, bottom: true)"]


@first_rule(
    r"you may exile all cards from your hand face down\. If you do, put all other cards you own exiled with ~ into your hand"
)
def mirrored(t: Text, m: re.Match[str]) -> list[str]:
    old, new = t.new_slot(), t.new_slot()
    forget(t)
    return [
        f'Note(what: Those(Linked("exiled"), [In(Exile), OwnedBy(You)]), slot: "{old}")',
        f'May(then: [Move(what: {hand_of("You")}, to: Exile, face_down: (), slot: "{new}"), '
        f'Move(what: Slot("{old}"), to: Hand)])',
    ]


# ---- Permanents ----


@first_rule(
    r"return target creature to its owner's hand\. Then return another target creature to its owner's hand unless its controller pays (\{\d+\})"
)
def one_for_sure(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    t.targets += ["(what: [Type(Creature)])", "(what: [Type(Creature), Not(Among(Target(0)))])"]
    t.players += [False, False]
    forget(t)
    return [
        "Move(what: Target(0), to: Hand)",
        f'MayPay(who: Controller(Target(1)), cost: [Mana("{m[1]}")], or_else: [Move(what: Target(1), to: Hand)])',
    ]


@first_rule(
    r"choose (target nonland permanent)\. Its owner may put it on top of their library\. If they do, ~ deals (\d+) damage to them\. If they didn't put the card "
    r"on top of their library, they put it on the bottom"
)
def clash_of_elements(t: Text, m: re.Match[str]) -> list[str]:
    ref, who = t.target(m[1]), t.new_slot()
    forget(t)
    owner = f'Slot("{who}")'
    return [
        f'Note(what: Owner({ref}), slot: "{who}")',
        f"May(who: {owner}, then: [Move(what: {ref}, to: Library), Damage(to: {owner}, amount: N({m[2]}))], "
        f"or_else: [Move(what: {ref}, to: Library, bottom: true)])",
    ]


@first_rule(r"((?:target|that) player) sacrifices a creature and a planeswalker of their choice")
def one_of_both(t: Text, m: re.Match[str]) -> list[str]:
    who, a, b = t.player(m[1]), t.new_slot(), t.new_slot()
    both = f'Each([Slot("{a}"), Slot("{b}")])'
    return [
        chooses(who, ["Type(Creature)", f"ControlledBy({who})"], "N(1)", "N(1)", a, False, False),
        chooses(
            who,
            ["Type(Planeswalker)", f"ControlledBy({who})", f'Not(Among(Slot("{a}")))'],
            "N(1)",
            "N(1)",
            b,
            False,
            False,
        ),
        f"Sacrifice(who: {who}, what: [Among({both})], count: Count({both}))",
    ]


@more("condition", r"you've cast another (white|blue|black|red|green) spell this turn")
def another_cast(t: Text, m: re.Match[str]) -> str:
    """Said by a permanent of that color as it enters. It isn't the spell that it was, which has to be left out. [CR 400.7]"""
    if t.spell or t.it not in (None, "This"):
        raise Refused(m[0])
    color = f"Color({m[1].title()})"
    many = f"HowOften(when: Casts(who: You, what: [{color}]))"
    counted = f"AllOf([WasCast(You), Is(This, [{color}])])"
    return f"AnyOf([Compare({many}, Ge, N(2)), AllOf([Not({counted}), Compare({many}, Ge, N(1))])])"
