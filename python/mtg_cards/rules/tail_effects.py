"""Instructions that one card or a few have, in the words of those cards."""

from __future__ import annotations

import re

from mtg_cards.parse import MADE, NUM, Parser, Refused, Text, line_rule, listing, more, number, rule

from .statics_more import noted

ALL = "N(1000)"
PERMANENT = ("Artifact", "Battle", "Creature", "Enchantment", "Land", "Planeswalker")


def alone(t: Text, m: re.Match[str]) -> None:
    """Nothing has been targeted before, so that what is targeted now is the first."""
    if t.targets:
        raise Refused(m[0])


def repeated(t: Text, count: str, does: list[str]) -> list[str]:
    """This process so many times, one after the other."""
    slot = f"times {t.new_slot()}"
    left = f'Compare(Stored("{slot}"), Ge, N(1))'
    once = [f'Remember(slot: "{slot}", value: Sum([Stored("{slot}"), N(-1)]))', *does]
    return [
        f'Remember(slot: "{slot}", value: {count})',
        f"If(cond: {left}, then: [Process(does: {listing(once)}, again: {left})])",
    ]


@rule(rf"repeat the following process ({NUM}) times\. (.+)")
def process(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[1])
    does = t.effects(m[2] + ".")
    if t.targets:
        raise Refused(m[0])
    return repeated(t, n, does)


@rule(r"until end of turn, double (target creature)'s power X times")
def doubled_often(t: Text, m: re.Match[str]) -> list[str]:
    n, what = t.x(), t.thing(m[1])
    return repeated(t, n, [f"Lasting(what: {what}, does: [Multiply(power: 2)])"])


@rule(r"(target player) draws 2ˣ cards")
def two_to_the(t: Text, m: re.Match[str]) -> list[str]:
    who, x = t.player(m[1]), t.x()
    twice = 'Remember(slot: "power", value: Times(2, Stored("power")))'
    return [
        'Remember(slot: "power", value: N(1))',
        *repeated(t, x, [twice]),
        f'Draw(who: {who}, count: Stored("power"))',
    ]


def nobody(slot: str) -> str:
    return f'Note(what: Each([]), slot: "{slot}")'


def one_more(slot: str, what: str) -> str:
    return f'Note(what: Each([Slot("{slot}"), {what}]), slot: "{slot}")'


@rule(
    rf"each opponent loses ({NUM}) life unless that player sacrifices an? (nonland permanent|creature|permanent|artifact)"
    r" of their choice or discards a card"
)
def gives_or_loses(t: Text, m: re.Match[str]) -> list[str]:
    """One after the other they choose, and then all of it happens at the same time. [CR 101.4]"""
    who = 'Slot("p")'
    there = ", ".join(["In(Battlefield)", *t.filters(m[2]), f"ControlledBy({who})"])
    either = f"OneOf([AllOf([{there}]), AllOf([In(Hand), OwnedBy({who})])])"
    some = 'Compare(Count(Slot("given")), Ge, N(1))'
    each = [
        f'Choose(who: {who}, from: [{either}], min: N(0), slot: "given")',
        f"If(cond: {some}, then: {listing([one_more('gave', who), one_more('gifts', 'Slot(' + chr(34) + 'given' + chr(34) + ')')])})",
    ]
    others = 'Those(Opponents, [Player, Not(Among(Slot("gave")))])'
    return [
        nobody("gave"),
        nobody("gifts"),
        f'ForEach(what: Opponents, slot: "p", do: {listing(each)})',
        f'Sacrifice(who: Opponents, what: [Among(Slot("gifts"))], count: {ALL})',
        'Discard(who: Opponents, these: Those(Slot("gifts"), [In(Hand)]))',
        f"LoseLife(who: {others}, amount: {number(m[1])})",
    ]


@rule(r"for each creature, its controller sacrifices it unless they pay (X|\d+) life")
def killing_wave(t: Text, m: re.Match[str]) -> list[str]:
    """What isn't paid for is sacrificed at the same time. [CR 101.4]"""
    n = t.amount(m[1])
    unpaid = one_more("unpaid", 'Slot("c")')
    each = f'MayPay(who: Slot("p"), cost: [Life({n})], or_else: [{unpaid}])'
    whose = 'All([Type(Creature), ControlledBy(Slot("p"))])'
    return [
        nobody("unpaid"),
        f'ForEach(what: Players, slot: "p", do: [ForEach(what: {whose}, slot: "c", do: [{each}])])',
        f'Sacrifice(who: Players, what: [Among(Slot("unpaid"))], count: {ALL})',
    ]


# ---- Into libraries ----


@rule(
    r"the owner of (target permanent) shuffles it into their library, then reveals the top card of their library\."
    r" If it's a permanent card, they put it onto the battlefield"
)
def warped(t: Text, m: re.Match[str]) -> list[str]:
    alone(t, m)
    what = t.thing(m[1])
    slot = t.new_slot()
    kinds = ", ".join(f"Type({k})" for k in PERMANENT)
    return [
        f"Move(what: {what}, to: Library)",
        f"Shuffle(who: Owner({what}))",
        f'Note(what: Top(of: Owner({what})), slot: "{slot}")',
        f'Reveal(what: Slot("{slot}"))',
        f'If(cond: Is(Slot("{slot}"), [OneOf([{kinds}])]), '
        f'then: [Move(what: Slot("{slot}"), to: Battlefield, under: Owner)])',
    ]


@rule(
    r"the owner of (target [^.]+?) shuffles it into their library\. "
    r"Then that player discovers X, where X is its mana value"
)
def shuffled_for_discovery(t: Text, m: re.Match[str]) -> list[str]:
    alone(t, m)
    what = t.thing(m[1])
    return [
        f"Move(what: {what}, to: Library)",
        f"Shuffle(who: Owner({what}))",
        f"Act(act: Discover, who: Owner({what}), count: ManaValue({what}))",
    ]


@rule(r"search your library for a card, then shuffle and put that card third from the top")
def third_from_top(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Search(slot: "{slot}")',
        f'Shuffle(except: Slot("{slot}"))',
        f'Move(what: Slot("{slot}"), to: Library, nth: 3)',
    ]


@rule(r"search your library for up to X cards, put those cards into your hand, then shuffle")
def up_to_x_cards(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Search(max: {t.x()}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Hand)',
        "Shuffle()",
    ]


@rule(
    r"search your library and graveyard for five cards and exile the rest\. "
    r"Put the chosen cards on top of your library in any order"
)
def the_last_five(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    rest = f'OwnedBy(You), Not(Among(Slot("{slot}")))'
    return [
        f'Search(zones: [Library, Graveyard], max: N(5), slot: "{slot}")',
        f"Move(what: All([OneOf([In(Library), In(Graveyard)]), {rest}]), to: Exile)",
        f'Move(what: Slot("{slot}"), to: Library, slot: "{slot}")',
        f'Arrange(Slot("{slot}"))',
    ]


@rule(
    r"shuffle all cards from your graveyard into your library\. (Target player) mills that many cards"
)
def spiral(t: Text, m: re.Match[str]) -> list[str]:
    alone(t, m)
    slot = t.new_slot()
    # What is in a library isn't found again, so they are counted before.
    mine = "All([In(Graveyard), OwnedBy(You)])"
    return [
        f'Remember(slot: "{slot}", value: Count({mine}))',
        f"Move(what: {mine}, to: Library)",
        "Shuffle()",
        f'Mill(who: {t.player(m[1].lower())}, count: Stored("{slot}"))',
    ]


# ---- From graveyards ----


@rule(
    r"each player exiles all (artifact|creature|enchantment) cards from their graveyard, then sacrifices all "
    r"(artifact|creature|enchantment)s they control, then puts all cards they exiled this way onto the battlefield"
)
def traded_places(t: Text, m: re.Match[str]) -> list[str]:
    kind = f"Type({m[1].title()})"
    slot = t.new_slot()
    return [
        f'Move(what: All([{kind}, In(Graveyard)]), to: Exile, slot: "{slot}")',
        f"Sacrifice(who: Players, what: [Type({m[2].title()})], count: {ALL})",
        f'Move(what: Slot("{slot}"), to: Battlefield, under: Owner)',
    ]


@rule(r"put up to X (.+?) cards from your hand and/or graveyard onto the battlefield( tapped)?")
def from_both(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    what = [*t.noun(m[1], card=True), "OneOf([In(Hand), In(Graveyard)])", "OwnedBy(You)"]
    tapped = ", tapped: true" if m[2] else ""
    return [
        f'Choose(from: {listing(what)}, min: N(0), max: {t.x()}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Battlefield{tapped})',
    ]


@rule(
    r"sacrifice any number of (artifacts, enchantments, and/or tokens)\. "
    r"Return that many creature cards from your graveyard to the battlefield"
)
def conquest(t: Text, m: re.Match[str]) -> list[str]:
    a, b, c = (t.new_slot() for _ in range(3))
    what = "[OneOf([Type(Artifact), Type(Enchantment), Token]), ControlledBy(You)]"
    n = f'Count(Slot("{b}"))'
    return [
        f'Choose(from: {what}, min: N(0), max: {ALL}, slot: "{a}")',
        f'Sacrifice(who: You, what: [Among(Slot("{a}"))], count: {ALL}, slot: "{b}")',
        f'Choose(from: [Type(Creature), In(Graveyard), OwnedBy(You)], min: {n}, max: {n}, slot: "{c}")',
        f'Move(what: Slot("{c}"), to: Battlefield)',
    ]


@rule(
    r"return all (creature) cards from your graveyard to the battlefield\. "
    r"Each of them is a 1/1 Spirit with flying in addition to its other types"
)
def storm(t: Text, m: re.Match[str]) -> list[str]:
    being = (
        'Subtypes(types: ["Spirit"], keep: true), Gain([Keyword(Flying)]), '
        "Base(power: N(1), toughness: N(1))"
    )
    return [
        f"Move(what: All([Type({m[1].title()}), In(Graveyard), OwnedBy(You)]), to: Battlefield, being: [{being}])"
    ]


@rule(
    r"put one, two, or three target (creature) cards from graveyards onto the battlefield under your control\. "
    r"Each of them enters with an additional -1/-1 counter on it"
)
def aberrant(t: Text, m: re.Match[str]) -> list[str]:
    alone(t, m)
    t.targets.append(f"(what: [Type({m[1].title()}), In(Graveyard)], max: N(3))")
    t.players.append(False)
    return ['Move(what: Target(0), to: Battlefield, under: You, counters: [("-1/-1", N(1))])']


@rule(
    r"return (target [^.]+? card from your graveyard) to the battlefield with an? (\w+) counter and an? (\w+) counter on it"
)
def with_two_counters(t: Text, m: re.Match[str]) -> list[str]:
    alone(t, m)
    [found] = t.clause(f"return {m[1]} to the battlefield")
    kinds = f'counters: [("{m[2]}", N(1)), ("{m[3]}", N(1))]'
    if not found.startswith("Move(") or "counters" in found:
        raise Refused(m[0])
    return [f"{found[:-1]}, {kinds})"]


@rule(
    r"put onto the battlefield under your control (all creature cards in all graveyards that were put there from the battlefield this turn)"
)
def encore(t: Text, m: re.Match[str]) -> list[str]:
    died = "Happened(when: Moves(from: Battlefield, to: Graveyard))"
    return [
        f"Move(what: All([Type(Creature), In(Graveyard), {died}]), to: Battlefield, under: You)"
    ]


@rule(
    r"each player returns to the battlefield all artifact, creature, enchantment, and land cards in their graveyard "
    r"that were put there from the battlefield this turn"
)
def sunrise(t: Text, m: re.Match[str]) -> list[str]:
    died = "Happened(when: Moves(from: Battlefield, to: Graveyard))"
    kinds = "OneOf([Type(Artifact), Type(Creature), Type(Enchantment), Type(Land)])"
    return [f"Move(what: All([{kinds}, In(Graveyard), {died}]), to: Battlefield, under: Owner)"]


@rule(r"put (target) face-up exiled card into its owner's graveyard")
def pulled(t: Text, m: re.Match[str]) -> list[str]:
    alone(t, m)
    t.targets.append("(what: [In(Exile), Not(FaceDown)])")
    t.players.append(False)
    return ["Move(what: Target(0), to: Graveyard)"]


# ---- Extra turns ----


@rule(
    r"take an extra turn after this one\. At the beginning of that turn's end step, you lose the game"
)
def last_chance(t: Text, m: re.Match[str]) -> list[str]:
    end = "(when: Step(step: End, whose: You), body: (effects: [LoseGame(You)]))"
    return [f"ExtraTurn(with: [{end}])"]


# ---- All or most of them ----


@rule(
    r"each opponent chooses a permanent they control of each permanent type and sacrifices the rest"
)
def one_of_each(t: Text, m: re.Match[str]) -> list[str]:
    who = 'ControlledBy(Slot("p"))'
    kept = [f"kept {i}" for i in range(len(PERMANENT))]
    each = [
        f'Choose(who: Slot("p"), from: [Type({k}), {who}], slot: "{s}")'
        for k, s in zip(PERMANENT, kept, strict=True)
    ]
    slots = ", ".join(f'Slot("{s}")' for s in ("chosen", *kept))
    each.append(f'Note(what: Each([{slots}]), slot: "chosen")')
    return [
        f'ForEach(what: Opponents, slot: "p", do: {listing(each)})',
        f'Sacrifice(who: Opponents, what: [Not(Among(Slot("chosen")))], count: {ALL})',
    ]


@rule(r"(create X [^.]+? creature tokens)\. If X is (\d+) or more, destroy all other creatures")
def coup(t: Text, m: re.Match[str]) -> list[str]:
    [made] = t.clause(m[1])
    if not made.startswith("Create(") or "slot:" in made:
        raise Refused(m[0])
    others = 'Destroy(All([Type(Creature), Not(Among(Slot("made")))]))'
    return [
        f'{made[:-1]}, slot: "made")',
        f"If(cond: Compare({t.x()}, Ge, N({m[2]})), then: [{others}])",
    ]


@rule(
    r"exile all creatures\. (Incubate|Empower Jace) X, where X is the number of creatures exiled this way"
)
def fallen(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    act = m[1].title().replace(" ", "")
    return [
        f'Move(what: All([Type(Creature)]), to: Exile, slot: "{slot}")',
        f'Act(act: {act}, count: Count(Slot("{slot}")))',
    ]


@rule(
    r"exile all creatures except those that share a creature type with a creature that convoked this spell, "
    r"all artifacts, and all enchantments"
)
def dusted(t: Text, m: re.Match[str]) -> list[str]:
    spared = 'Not(SharesCreatureType(PaidWith("Convoke")))'
    what = f"OneOf([Type(Artifact), Type(Enchantment), AllOf([Type(Creature), {spared}])])"
    return [f"Move(what: All([{what}]), to: Exile)"]


@rule(r"exile all graveyards")
def no_graveyards(t: Text, m: re.Match[str]) -> list[str]:
    return ["Move(what: All([In(Graveyard)]), to: Exile)"]


@rule(
    rf"each player shuffles their hand and graveyard into their library, then draws ({NUM}) cards"
)
def all_anew(t: Text, m: re.Match[str]) -> list[str]:
    return [
        "Move(what: All([OneOf([In(Hand), In(Graveyard)])]), to: Library)",
        "Shuffle(who: Players)",
        f"Draw(who: Players, count: {number(m[1])})",
    ]


@rule(r"exile all cards from all hands and graveyards")
def nothing_left(t: Text, m: re.Match[str]) -> list[str]:
    return ["Move(what: All([OneOf([In(Hand), In(Graveyard)])]), to: Exile)"]


@rule(r"exile all other spells and counter all abilities")
def dismissed(t: Text, m: re.Match[str]) -> list[str]:
    if not t.spell:
        raise Refused(m[0])
    return [
        "Move(what: All([In(Stack), Spell, Other]), to: Exile)",
        "Counter(All([In(Stack), OneOf([ActivatedAbility, TriggeredAbility])]))",
    ]


@rule(
    r"return to their owners' hands all creatures with toughness less than or equal to the number of (.+? you control)"
)
def engulfed(t: Text, m: re.Match[str]) -> list[str]:
    n = t.value(f"the number of {m[1]}")
    return [f"Move(what: All([Type(Creature), Toughness(Le, {n})]), to: Hand)"]


@rule(r"return all permanents of the color of your choice to their owners' hands")
def washed(t: Text, m: re.Match[str]) -> list[str]:
    return [
        'ChooseWord(from: Any(Color), slot: "color")',
        'Move(what: All([Chosen("color")]), to: Hand)',
    ]


@rule(
    r"return (target nonland permanent) and each other nonland permanent with the same mana value as that permanent "
    r"to their owners' hands"
)
def misty(t: Text, m: re.Match[str]) -> list[str]:
    alone(t, m)
    what = t.thing(m[1])
    alike = f"All([Not(Type(Land)), ManaValue(Eq, ManaValue({what}))])"
    return [f"If(cond: Is({what}, []), then: [Move(what: Each([{what}, {alike}]), to: Hand)])"]


@rule(r"return all (artifacts|creatures|enchantments) (target player) owns to their hand")
def recalled(t: Text, m: re.Match[str]) -> list[str]:
    alone(t, m)
    who = t.player(m[2])
    return [f"Move(what: All([Type({m[1][:-1].title()}), OwnedBy({who})]), to: Hand)"]


@rule(
    r"(target player) returns each commander they control from the battlefield to the command zone"
)
def vacuum(t: Text, m: re.Match[str]) -> list[str]:
    alone(t, m)
    who = t.player(m[1])
    return [f"Move(what: All([Commander, ControlledBy({who})]), to: Command)"]


@rule(r"(target opponent) exiles a creature they control and their graveyard")
def betrayed(t: Text, m: re.Match[str]) -> list[str]:
    alone(t, m)
    who, slot = t.player(m[1]), t.new_slot()
    return [
        f'Choose(who: {who}, from: [Type(Creature), ControlledBy({who})], slot: "{slot}")',
        f'Move(what: Each([Slot("{slot}"), All([In(Graveyard), OwnedBy({who})])]), to: Exile)',
    ]


@rule(r"each opponent loses all counters")
def no_counters(t: Text, m: re.Match[str]) -> list[str]:
    return ["RemoveCounters(from: Opponents)"]


@rule(
    r"(return any number of target .+? to their owners' hands)\. Draw a card for each card returned to your hand this way"
)
def paradoxical(t: Text, m: re.Match[str]) -> list[str]:
    alone(t, m)
    [found] = t.clause(m[1])
    if not found.startswith("Move(") or "slot:" in found:
        raise Refused(m[0])
    slot = t.new_slot()
    back = f'Count(Those(Slot("{slot}"), [In(Hand), OwnedBy(You)]))'
    return [f'{found[:-1]}, slot: "{slot}")', f"Draw(who: You, count: {back})"]


# ---- Numbers ----


@rule(r"(draw) cards equal to the (power|toughness|mana value) of (target .+? you control)")
def as_many_as(t: Text, m: re.Match[str]) -> list[str]:
    alone(t, m)
    stat = m[2].title().replace(" ", "")
    return [f"Draw(who: You, count: {stat}({t.thing(m[3])}))"]


@rule(
    r"you draw X cards and you lose X life, where X is the mana value of a commander you own "
    r"on the battlefield or in the command zone"
)
def studied(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    where = "OneOf([In(Battlefield), In(Command)])"
    n = f'ManaValue(Slot("{slot}"))'
    return [
        f'Choose(from: [Commander, OwnedBy(You), {where}], slot: "{slot}")',
        f"Draw(who: You, count: {n})",
        f"LoseLife(who: You, amount: {n})",
    ]


@rule(r"~ deals X damage to each opponent, where X is (the number of [^.]+)\. You gain X life")
def drained(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Remember(slot: "{slot}", value: {t.value(m[1])})',
        f'Damage(to: Opponents, amount: Stored("{slot}"))',
        f'GainLife(who: You, amount: Stored("{slot}"))',
    ]


@rule(
    r"until end of turn, (target creature) gains (\w+) and gets \+1/\+0 for each card you've drawn this turn"
)
def fists(t: Text, m: re.Match[str]) -> list[str]:
    n = "HowOften(when: Draws(who: You))"
    gains = listing(t.cards.keyword(m[2]))
    return [f"Lasting(what: {t.thing(m[1])}, does: [Gain({gains}), Boost(power: {n})])"]


@rule(
    r"each creature your opponents control gets -1/-1 until end of turn for each poison counter its controller has"
)
def outbreak(t: Text, m: re.Match[str]) -> list[str]:
    n = 'Times(-1, Counters("poison", Slot("p")))'
    what = 'All([Type(Creature), ControlledBy(Slot("p"))])'
    does = f"Lasting(what: {what}, does: [Boost(power: {n}, toughness: {n})])"
    return [f'ForEach(what: Opponents, slot: "p", do: [{does}])']


@rule(
    r"two target players exchange life totals\. You create an X/X (colorless Horror artifact creature token), "
    r"where X is the difference between those players' life totals"
)
def transfused(t: Text, m: re.Match[str]) -> list[str]:
    alone(t, m)
    t.targets += ["(what: [Player])", "(what: [Player, Not(Among(Target(0)))])"]
    t.players += [True, True]
    a, b = "Life(Target(0))", "Life(Target(1))"
    n = f"Max([Sum([{a}, Times(-1, {b})]), Sum([{b}, Times(-1, {a})])])"
    [made] = t.clause("create a 1/1 " + m[1])
    return [
        "ExchangeLife(Each([Target(0), Target(1)]))",
        made.replace("power: N(1), toughness: N(1)", f"power: {n}, toughness: {n}"),
    ]


# ---- For a while ----


@rule(
    r"goad all creatures your opponents control\. Until your next turn, those creatures can't block"
)
def taunted(t: Text, m: re.Match[str]) -> list[str]:
    what = "All([Type(Creature), ControlledBy(Opponents)])"
    return [
        f'Note(what: {what}, slot: "goaded")',
        'Lasting(what: Slot("goaded"), does: [Goaded], until: NextTurn(You))',
        'Rules(rules: [Cant(what: Block(what: [Among(Slot("goaded"))]))], until: NextTurn(You))',
    ]


@rule(
    r"(target creature) can't be the target of spells or abilities your opponents control this turn"
)
def out_of_reach(t: Text, m: re.Match[str]) -> list[str]:
    what = f"Among({t.thing(m[1])})"
    return [f"Rules(rules: [Cant(what: BeTargeted(what: [{what}], of: Opponents))])"]


@rule(r"each player other than its controller creates a token that's a copy of it")
def fractured(t: Text, m: re.Match[str]) -> list[str]:
    if len(t.targets) != 1 or t.players != [False]:
        raise Refused(m[0])
    who = "All([Player, Not(Among(Controller(Target(0))))])"
    return [f"Create(who: {who}, token: CopyOf(of: Target(0)))"]


@rule(r"for each of X target permanents, create X tokens that are copies of that permanent")
def doubles(t: Text, m: re.Match[str]) -> list[str]:
    alone(t, m)
    x = t.x()
    t.targets.append(f"(what: [], min: {x}, max: {x})")
    t.players.append(False)
    return [f"Create(count: {x}, token: CopyOf(of: Target(0)))"]


@rule(r"for any number of opponents, (destroy target .+? that player controls)")
def any_number_of_them(t: Text, m: re.Match[str]) -> list[str]:
    """One or none for each of them. [CR 608.2f]"""
    said = m[1].replace("destroy target", "destroy up to one target")
    return t.clause(f"for each opponent, {said}")


@rule(
    r"each other player sacrifices a creature of their choice\. (You create a [^.]+?) for each creature sacrificed this way"
)
def syphoned(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    [made] = t.clause(m[1].removeprefix("You "))
    if not made.startswith("Create(token:"):
        raise Refused(m[0])
    others = "All([Player, Not(Among(You))])"
    return [
        f'Sacrifice(who: {others}, what: [Type(Creature)], slot: "{slot}")',
        made.replace("Create(", f'Create(count: Count(Slot("{slot}")), ', 1),
    ]


@rule(r"draw four cards, then choose X cards in your hand and discard the rest")
def breakthrough(t: Text, m: re.Match[str]) -> list[str]:
    slot, x = t.new_slot(), t.x()
    hand = "In(Hand), OwnedBy(You)"
    return [
        "Draw(who: You, count: N(4))",
        f'Choose(from: [{hand}], min: {x}, max: {x}, slot: "{slot}")',
        f'Discard(who: You, these: All([{hand}, Not(Among(Slot("{slot}")))]))',
    ]


@rule(
    r"exile the top five cards of your library\. Until the end of your next turn, you may cast an instant or sorcery spell "
    r"from among those exiled cards"
)
def one_of_five(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    those = f'Those(Slot("{slot}"), [OneOf([Type(Instant), Type(Sorcery)])])'
    return [
        f'Move(what: Top(count: N(5)), to: Exile, slot: "{slot}")',
        f"Rules(rules: [MayPlay(what: {those}, once: true)], until: EndOfNextTurn(You))",
    ]


@rule(r"you (untap up to [^.]+)")
def you_untap(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(m[1])


@more("filters", r"(.+?) with total power and toughness (\d+) or less")
def both_together(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), f"PowerAndToughness(Le, N({m[2]}))"]


@rule(r"an opponent gains control of that permanent")
def given_away(t: Text, m: re.Match[str]) -> list[str]:
    if len(t.targets) != 1 or t.players != [False] or "max" in t.targets[0] or t.gone:
        raise Refused(m[0])
    return [
        'Choose(from: [Opponent], slot: "opponent")',
        'Lasting(what: Target(0), does: [Control(Slot("opponent"))], until: Forever)',
    ]


# ---- Lines of an instant or sorcery that aren't what it does ----


@line_rule(r"((?:\{|Tap |Sacrifice |Discard |Exile |Pay |Remove )[^\".:]*): ([^\"]+\.)")
def used_from_elsewhere(p: Parser, m: re.Match[str]) -> list[str]:
    """An ability that works in a hand or a graveyard, which any card can have. [CR 113.6m]"""
    found = p.activated(m[0])
    if not any(f"zone: {z}, " in found[0] for z in ("Graveyard", "Hand", "Exile")):
        raise Refused(m[0])
    return found


@line_rule(r"This spell has flash as long as ([^.\"]+)\.")
@line_rule(r"~ has flash as long as ([^.\"]+)\.")
def flash_as_long(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"AsThoughFlash(of: This, only_if: {Text(p, it='This').condition(m[1])})"]


@line_rule(r"If ([^.\"]+), this spell can't be countered( and the damage can't be prevented)?\.")
@line_rule(r"This spell can't be countered if ([^.\"]+)()\.")
def not_countered_if(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p, it="This", spell=True, has_x=p.card_x)
    if n := re.fullmatch(r"X is (\d+) or more", m[1]):
        if t.x() != "X":
            raise Refused(m[0])
        cond = f"Compare(XOf(This), Ge, N({n[1]}))"
        p.x_said = True
    else:
        cond = t.condition(m[1])
    out = [f"Cant(what: BeCountered([This]), only_if: {cond})"]
    if m[2]:
        out.append(f"Cant(what: PreventDamage(by: [This]), only_if: {cond})")
    return out


@line_rule(r"Equip—(Pay \d+ life|Sacrifice [^.]+)\. Activate only once each turn\.")
def equip_once(p: Parser, m: re.Match[str]) -> list[str]:
    [found] = p.keyword(f"equip—{m[1]}")
    return [f"{found[:-1]}, per_turn: 1)"]


@line_rule(r"Equip (\{[^ ]+\}) or (\{[^ ]+\})")
def equip_either(p: Parser, m: re.Match[str]) -> list[str]:
    return [f'Named(word: Equip, cost: [OneOf([[Mana("{m[1]}")], [Mana("{m[2]}")]])])']


# ---- What was so as it was cast ----


@more("condition", r"you revealed an? (\w+) card or controlled an? (\w+) as you cast this spell")
def showed_or_had(t: Text, m: re.Match[str]) -> str:
    if m[1] != m[2] or f"you may reveal a {m[1]} card from your hand" not in t.cards.about:
        raise Refused(m[0])
    had = noted(t, f"had {m[1]}", f"Exists([{t.subtype(m[1])}, ControlledBy(You)])")
    return f'AnyOf([Paid("extra"), {had}])'


# ---- Others than the target ----


def one_target(t: Text, said: str) -> None:
    if len(t.targets) != 1 or t.players != [False] or "max" in t.targets[0]:
        raise Refused(said)


@more(
    "thing",
    r"(?:each|all) other (creatures?)( you control| that player controls|)|other (creatures)( you control)",
)
def the_others(t: Text, m: re.Match[str]) -> str:
    """Of a spell, those that it doesn't target."""
    if not t.spell:
        raise Refused(m[0])
    one_target(t, m[0])
    one = MADE if t.made == "one" else "Target(0)"
    whose = {
        " you control": ["ControlledBy(You)"],
        " that player controls": ["ControlledBy(Controller(Target(0)))"],
    }.get(m[2] or m[4] or "", [])
    return f"All({listing(['Type(Creature)', *whose, f'Not(Among({one}))'])})"


@rule(
    r"((?:each )?other creatures? (?:you control|that player controls)) gets? ([+-]\d+)/([+-]\d+) until end of turn"
)
def the_others_get(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    by = ", ".join(
        f"{stat}: N({int(n)})" for stat, n in (("power", m[2]), ("toughness", m[3])) if int(n)
    )
    return [f"Lasting(what: {what}, does: [Boost({by})])"]


@rule(r"if the creature an opponent controls would die this turn, exile it instead")
def loser_exiled(t: Text, m: re.Match[str]) -> list[str]:
    if len(t.targets) != 2 or "Opponents" not in t.targets[1] or "Opponents" in t.targets[0]:
        raise Refused(m[0])
    move = "Move(what: [Among(Target(1))], from: Battlefield, to: Graveyard)"
    return [f"Rules(rules: [Replace(would: {move}, does: [To(zone: Exile)])])"]


@more("filters", r"(.+?) you own or control")
def own_or_control(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "OneOf([OwnedBy(You), ControlledBy(You)])"]


# ---- Colors and protection ----


@rule(r"~ gets \+(\d)/\+(\d) and becomes the color of your choice until end of turn")
def recolored(t: Text, m: re.Match[str]) -> list[str]:
    boost = f"Boost(power: N({m[1]}), toughness: N({m[2]}))"
    return [
        'ChooseWord(from: Any(Color), slot: "color")',
        f'Lasting(what: This, does: [ChosenColor(slot: "color"), {boost}])',
    ]


@rule(r"(target creature) loses protection from (white|blue|black|red|green) until end of turn")
def unprotected(t: Text, m: re.Match[str]) -> list[str]:
    lost = f"Named(word: Protection, what: [Color({m[2].title()})])"
    return [f"Lasting(what: {t.thing(m[1])}, does: [LoseThese([{lost}])])"]


@rule(r"support (\d+)")
def support(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.41a]"""
    if t.targets:
        raise Refused(m[0])
    other = "" if t.spell else ", Other"
    t.targets.append(f"(what: [Type(Creature){other}], min: N(0), max: N({m[1]}))")
    t.players.append(False)
    return ['PutCounters(kind: "+1/+1", on: Target(0))']
