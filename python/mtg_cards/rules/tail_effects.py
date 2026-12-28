"""Instructions that one card or a few have, in the words of those cards."""

from __future__ import annotations

import re

from mtg_cards.parse import NUM, Parser, Refused, Text, line_rule, listing, more, number, rule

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


@rule(r"search your library for a card, then shuffle and put that card third from the top")
def third_from_top(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Search(slot: "{slot}")',
        f'Shuffle(except: Slot("{slot}"))',
        f'Move(what: Slot("{slot}"), to: Library, nth: 3)',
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


# ---- All or most of them ----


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


@rule(r"exile all cards from all hands and graveyards")
def nothing_left(t: Text, m: re.Match[str]) -> list[str]:
    return ["Move(what: All([OneOf([In(Hand), In(Graveyard)])]), to: Exile)"]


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


@rule(
    r"until end of turn, (target creature) gains (\w+) and gets \+1/\+0 for each card you've drawn this turn"
)
def fists(t: Text, m: re.Match[str]) -> list[str]:
    n = "HowOften(when: Draws(who: You))"
    gains = listing(t.cards.keyword(m[2]))
    return [f"Lasting(what: {t.thing(m[1])}, does: [Gain({gains}), Boost(power: {n})])"]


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


@line_rule(r"~ has flash as long as ([^.\"]+)\.")
def flash_as_long(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"AsThoughFlash(of: This, only_if: {Text(p, it='This').condition(m[1])})"]


@line_rule(r"If ([^.\"]+), this spell can't be countered( and the damage can't be prevented)?\.")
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


@more("filters", r"(.+?) you own or control")
def own_or_control(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "OneOf([OwnedBy(You), ControlledBy(You)])"]


# ---- Colors and protection ----


@rule(r"(target creature) loses protection from (white|blue|black|red|green) until end of turn")
def unprotected(t: Text, m: re.Match[str]) -> list[str]:
    lost = f"Named(word: Protection, what: [Color({m[2].title()})])"
    return [f"Lasting(what: {t.thing(m[1])}, does: [LoseThese([{lost}])])"]
