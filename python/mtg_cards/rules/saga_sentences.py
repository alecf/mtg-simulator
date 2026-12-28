"""Wordings of one or two cards each, most of them Sagas and cards with two faces."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    NUM,
    OF_FACE,
    Parser,
    Refused,
    Text,
    line_rule,
    listing,
    more,
    number,
    one_of,
    quoted,
    rule,
)

from ..tucking import tuck
from ..words import COLOR_NAMES
from .attached_to import is_giver
from .greatest_and_outside import only_target
from .if_done import reflexive
from .library import EXILED, first_rule, kind_of, known
from .may_play import THESE, exiled, may_play

#: Only on its way from the stack: a creature that it becomes can die as usual.
FROM_THE_STACK = (
    "Replace(would: Move(what: [Among({})], from: Stack, to: Graveyard), does: [To(zone: Exile)])"
)

YOURS = "In(Graveyard), OwnedBy(You)"
#: What this has exiled, and is in exile still.
WITH_THIS = f"Those({EXILED}, [In(Exile)])"
NOT_LAND = "Not(Type(Land))"


def alone(t: Text) -> None:
    """Only for texts in which nothing has been brought up before."""
    if t.targets or t.players or t.it:
        raise Refused("what was said before")


# ---- Until there are so many ----


@rule(
    rf"exile cards from the top of your library until you exile (X|{NUM}) ([a-z ]+cards)( with mana value \d+ or less)?(, where X is [^.]+)?"
)
def until_so_many(t: Text, m: re.Match[str]) -> list[str]:
    n = t.value(m[4].removeprefix(", where X is ")) if m[4] else number(m[1])
    if (m[1] == "X") != bool(m[4]):
        raise Refused(m[0])
    like = listing(kind_of(t, m[2] + (m[3] or "")))
    one, all_ = t.new_slot(), t.new_slot()
    t.notes["until"] = f"{all_} | {like}"
    return [
        f'Process(does: [Move(what: Top(), to: Exile, slot: "{one}"), '
        f'Note(what: Each([Slot("{all_}"), Slot("{one}")]), slot: "{all_}")], again: AllOf(['
        f'Compare(Count(Those(Slot("{all_}"), {like})), Lt, {n}), Exists([In(Library), OwnedBy(You)])]))'
    ]


def found_so(t: Text) -> tuple[str, str]:
    all_, _, like = t.notes.get("until", "").partition(" | ")
    if not all_:
        raise Refused("which cards were exiled")
    return f'Slot("{all_}")', f'Those(Slot("{all_}"), {like})'


@rule(r"put those permanent cards onto the battlefield")
def all_of_those(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Move(what: {found_so(t)[1]}, to: Battlefield)"]


# ---- Everybody ----


@rule(
    r"starting with you, each player chooses up to one (permanent.*?) from among permanents your opponents "
    r"control\. Exile those permanents"
)
def each_picks_theirs(t: Text, m: re.Match[str]) -> list[str]:
    like = listing([*t.filters(m[1]), "ControlledBy(Opponents)"])
    each, one, all_ = t.new_slot(), t.new_slot(), t.new_slot()
    return [
        f'ForEach(what: Each([You, Opponents]), slot: "{each}", do: [Choose(who: Slot("{each}"), from: {like}, '
        f'min: N(0), slot: "{one}"), Note(what: Each([Slot("{all_}"), Slot("{one}")]), slot: "{all_}")])',
        f'Move(what: Slot("{all_}"), to: Exile)',
    ]


@rule(
    r"each player sacrifices an artifact, a creature, an enchantment, a land, and a planeswalker of their choice"
)
def one_of_every_kind(t: Text, m: re.Match[str]) -> list[str]:
    """Different ones, chosen one after the other, and sacrificed at the same time. [CR 101.4]"""
    each, one, all_ = t.new_slot(), t.new_slot(), t.new_slot()
    who = f'Slot("{each}")'
    picks = ", ".join(
        f"Choose(who: {who}, from: [Type({kind}), ControlledBy({who})"
        + (f', Not(Among(Slot("{all_}")))' if kind != "Artifact" else "")
        + f'], slot: "{one}"), '
        f'Note(what: Each([Slot("{all_}"), Slot("{one}")]), slot: "{all_}")'
        for kind in ("Artifact", "Creature", "Enchantment", "Land", "Planeswalker")
    )
    return [
        f'ForEach(what: Players, slot: "{each}", do: [{picks}])',
        f'Sacrifice(who: Players, what: [Among(Slot("{all_}"))], count: Count(Slot("{all_}")))',
    ]


@rule(
    r"each opponent reveals their hand\. For each opponent, exile a (.+? card) they revealed this way "
    r"until ~ leaves the battlefield"
)
def one_from_each_hand(t: Text, m: re.Match[str]) -> list[str]:
    each, one = t.new_slot(), "exiled"
    like = listing([*kind_of(t, m[1]), "In(Hand)", f'OwnedBy(Slot("{each}"))'])
    return [
        "Reveal(what: All([In(Hand), OwnedBy(Opponents)]))",
        f'ForEach(what: Opponents, slot: "{each}", do: [Choose(from: {like}, slot: "{one}"), '
        f'ExileUntilLeaves(what: Slot("{one}"), host: This)])',
    ]


# ---- What is so ----


@more("condition", r"you've done all four this turn")
def all_four(t: Text, m: re.Match[str]) -> str:
    if not re.search("waterbend, earthbend, firebend, or airbend", t.cards.about):
        raise Refused(m[0])
    return "HasDone(You, [Waterbend, Earthbend, Firebend, Airbend])"


@more("condition", r"all cards exiled with ~ share a card type")
def share_a_type(t: Text, m: re.Match[str]) -> str:
    types = (
        "Artifact",
        "Battle",
        "Creature",
        "Enchantment",
        "Instant",
        "Kindred",
        "Land",
        "Planeswalker",
        "Sorcery",
    )
    each = [f"Not(Exists([In(Exile), Among({WITH_THIS}), Not(Type({k}))]))" for k in types]
    return f"AllOf([Exists([In(Exile), Among({WITH_THIS})]), AnyOf({listing(each)})])"


@more(
    "filters",
    r"cards in your graveyard that are instant cards, sorcery cards, and/or have an Adventure",
)
def spells_or_adventures(t: Text, m: re.Match[str]) -> list[str]:
    return ["OneOf([Type(Instant), Type(Sorcery), HasAdventure])", "In(Graveyard)", "OwnedBy(You)"]


@more("filters", r"([a-z]+) or (Lander|Food|Treasure|Clue)")
def or_one_of_those(t: Text, m: re.Match[str]) -> list[str]:
    [kind] = t.filters(m[1])
    return [one_of([kind, f'Subtype("{m[2]}")'])]


# ---- What is taken, copied, and chosen ----


@rule(
    r"look at the top (\w+) cards of your library\. You may put any number of them into your hand and the rest into your graveyard\. You lose (\d+) life for each card you put into your hand this way"
)
def pay_for_each(t: Text, m: re.Match[str]) -> list[str]:
    top, slot = t.new_slot(), t.new_slot()
    return [
        f'Note(what: Top(count: {number(m[1])}), slot: "{top}")',
        f'Reveal(what: Slot("{top}"), to: You)',
        f'Choose(from: [In(Library), Among(Slot("{top}"))], min: N(0), max: N(99), slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Hand)',
        f'Move(what: Those(Slot("{top}"), [In(Library)]), to: Graveyard)',
        f'LoseLife(who: You, amount: Times({m[2]}, Count(Slot("{slot}"))))',
    ]


@rule(
    r"look at the top card of your library\. You may reveal it if it's an? (.+? card)\. (Create [^.]+) if you "
    r"revealed it this way\. Then (draw a card)"
)
def shown_if_it_is(t: Text, m: re.Match[str]) -> list[str]:
    top = t.new_slot()
    then = listing(['Reveal(what: Slot("' + top + '"))', *t.effects(f"{m[2]}.")])
    return [
        f'Note(what: Top(), slot: "{top}")',
        f'Reveal(what: Slot("{top}"), to: You)',
        f'If(cond: Is(Slot("{top}"), {listing(kind_of(t, m[1]))}), then: [May(then: {then})])',
        *t.effects(f"{m[3]}."),
    ]


@rule(
    r"look at the top card of your library\. If it's an? (.+? card), you may reveal it and put it into your "
    r"hand\. If you put a card into your hand this way, (.+)"
)
def taken_if_it_is(t: Text, m: re.Match[str]) -> list[str]:
    top = t.new_slot()
    show = f'Reveal(what: Slot("{top}")), Move(what: Slot("{top}"), to: Hand)'
    return [
        f'Note(what: Top(), slot: "{top}")',
        f'Reveal(what: Slot("{top}"), to: You)',
        f'If(cond: Is(Slot("{top}"), {listing(kind_of(t, m[1]))}), then: [May(then: '
        f"[{show}, {', '.join(t.effects(m[2] + '.'))}])])",
    ]


@rule(
    rf"return ({NUM}) cards exiled with ~ to the battlefield under their owners' control and put the rest on the bottom of their owners' libraries"
)
def some_back(t: Text, m: re.Match[str]) -> list[str]:
    slot, n = t.new_slot(), number(m[1])
    return [
        f'Choose(from: [Among({WITH_THIS}), In(Exile)], min: {n}, max: {n}, slot: "{slot}")',
        f'Note(what: Those({WITH_THIS}, [Not(Among(Slot("{slot}")))]), slot: "{slot} rest")',
        f'Move(what: Slot("{slot}"), to: Battlefield, under: Owner)',
        tuck(f'Slot("{slot} rest")', "on the bottom of their owners' libraries"),
    ]


@rule(
    r"sacrifice a creature\. Return up to X cards from your graveyard to your hand, where X is the number of colors that creature was"
)
def for_its_colors(t: Text, m: re.Match[str]) -> list[str]:
    gone, slot = t.new_slot(), t.new_slot()
    return [
        f'Sacrifice(who: You, what: [Type(Creature)], slot: "{gone}")',
        f'Choose(from: [{YOURS}], min: N(0), max: ColorCount(Slot("{gone}")), slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Hand)',
    ]


@rule(r"choose a creature card exiled with ~ with mana value X\. ~ becomes a copy of that card")
def becomes_one_of_them(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Choose(from: [Among({WITH_THIS}), In(Exile), Type(Creature), ManaValue(Eq, X)], slot: "{slot}")',
        f'BecomeCopy(what: This, of: Slot("{slot}"), until: Forever)',
    ]


# ---- What is done only if something else is ----


@rule(
    r"(target opponent) may sacrifice an? ([^.]+? of their choice)\. If they don't, they lose (\d+) life and you draw a card"
)
def they_may_give_up(t: Text, m: re.Match[str]) -> list[str]:
    who = t.target(m[1])
    like = listing(t.filters(m[2].removesuffix(" of their choice").replace(",", "")))
    return [
        f"MayPay(who: {who}, cost: [Sacrifice(what: {like})], "
        f"or_else: [LoseLife(who: {who}, amount: N({m[3]})), Draw(who: You)])"
    ]


@rule(
    r"you may blight (\d)\. If you do, create a tapped and attacking token that's a copy of the blighted creature, except it has \"([^\"]+)\""
)
def copy_of_the_blighted(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    has = listing(quoted(t, m[2]))
    return [
        f'MayPay(cost: [Blight(count: N({m[1]}), slot: "{slot}")], then: [Create(token: CopyOf(of: Slot("{slot}"), '
        f"except: [Is([Gain({has})])]), tapped: true, combat: Some(Attacking()))])"
    ]


@rule(
    r"~ deals (damage equal to [^.]+? to target creature)\. If excess damage would be dealt to that creature "
    r"this way, instead that damage is dealt to that creature's controller and you convert ~"
)
def excess_and_convert(t: Text, m: re.Match[str]) -> list[str]:
    [hit] = t.effects(f"~ deals {m[1]}.")
    slot = t.new_slot()
    if not hit.startswith("Damage(to: Target(0)"):
        raise Refused(m[0])
    return [
        f'{hit[:-1]}, excess_to: Some(Controller(Target(0))), dealt: Some("{slot}"))',
        f'If(cond: Compare(Count(Those(Slot("{slot}"), [Player])), Ge, N(1)), then: [Transform(This)])',
    ]


# ---- For a time ----


@rule(
    r"exile the top card of your library\. For as long as it remains exiled, it has \"You may cast this card "
    r"from exile as long as you've cast another spell this turn\.\""
)
def castable_as_second(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Move(what: Top(), to: Exile, slot: "{slot}")',
        f'Lasting(what: Slot("{slot}"), does: [Gain([MayCastFrom(zones: [Exile], only_if: '
        "Some(Is(You, [SpellsCast(Ge, 1)])))])], until: Forever)",
    ]


@rule(
    r"look at the top (\w+) cards of your library and exile them face down\. For as long as they remain exiled, you may play them if you control an? (\w+)"
)
def hidden_while_you_have(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    need = listing([*t.filters(m[2]), "ControlledBy(You)"])
    return [
        f'Note(what: Top(count: {number(m[1])}), slot: "{slot}")',
        f'Reveal(what: Slot("{slot}"), to: You)',
        f'Move(what: Slot("{slot}"), to: Exile, face_down: (), slot: "{slot}")',
        f'Rules(rules: [Shows(what: Slot("{slot}"), to: You), MayPlay(what: Slot("{slot}"), only_if: '
        f"Some(Exists({need})))], until: Forever)",
    ]


@rule(
    r"bolster (\d)\. The chosen creature gains ([a-z ]+) until end of turn\. When that creature deals combat damage to a player this turn, (.+)"
)
def bolstered(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    [gain] = t.effects(f"~ gains {m[2]} until end of turn.")
    body = Text(t.cards).body(f"{m[3]}.")
    return [
        f'Act(act: Bolster, count: N({m[1]}), slot: "{slot}")',
        gain.replace("what: This", f'what: Slot("{slot}")', 1),
        f'Delayed(ability: (when: Damage(source: [Among(Slot("{slot}"))], to: [Player], combat_only: true), body: {body}), this_turn: true)',
    ]


@rule(
    r"put the top (\w+) cards of that player's library onto the battlefield face down under your control\. They're (\d)/(\d) (\w+) artifact creatures"
)
def theirs_hidden(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that player")
    return [
        f"Move(what: Top(of: {who}, count: {number(m[1])}), to: Battlefield, under: You, face_down: (being: ["
        f'CardTypes(types: [Artifact, Creature]), Subtypes(types: ["{m[4]}"]), '
        f"Base(power: Some(N({m[2]})), toughness: Some(N({m[3]})))]))"
    ]


# ---- What becomes of a permanent ----


@rule(
    r"target (nontoken creature) becomes a (\d)/(\d) legendary (\w+) creature named (\w+) and loses all abilities"
)
def becomes_named(t: Text, m: re.Match[str]) -> list[str]:
    it = t.target(f"target {m[1]}")
    return [
        f'Lasting(what: {it}, does: [Name("{m[5]}"), Supertypes(add: [Legendary]), CardTypes(types: [Creature]), '
        f'Subtypes(types: ["{m[4]}"]), LoseAbilities, Base(power: Some(N({m[2]})), toughness: Some(N({m[3]})))], until: Forever)'
    ]


@rule(
    r"target creature can't block this turn and becomes a ~ in addition to its other types until end of turn"
)
def coward(t: Text, m: re.Match[str]) -> list[str]:
    """The type is written like the name of the card."""
    name = t.cards.name.split(" // ")[0]
    if name != "Coward":
        raise Refused(m[0])
    it = t.target("target creature")
    return [
        f"Rules(rules: [Cant(what: Block(what: [Among({it})]))])",
        f'Lasting(what: {it}, does: [Subtypes(types: ["{name}"], keep: true)])',
    ]


@rule(
    r"add an additional one mana of any type that land produced for each other land you control with the same name as it"
)
def more_of_the_same(t: Text, m: re.Match[str]) -> list[str]:
    others = "All([Type(Land), ControlledBy(You), NameOf(Triggering), Not(Among(Triggering))])"
    return [f"AddManaOf(choices: Triggering, count: Count({others}))"]


# ---- Replacements ----


@more(
    "static",
    r"If you would create an? (\w+) token, create an? (\d+)/(\d+) (\w+) (\w+) creature token instead\.",
)
def another_token(p: object, m: re.Match[str]) -> list[str]:
    if m[4].title() not in COLOR_NAMES:
        raise Refused(m[4])
    return [
        f'Replace(would: CreateTokens(who: You, subtypes: ["{m[1]}"]), does: [Tokens(colors: [{m[4].title()}], '
        f'types: [Creature], subtypes: ["{m[5]}"], power: N({m[2]}), toughness: N({m[3]}))])'
    ]


# ---- Of one card each, but played a lot ----

IT_CHANGED = 'Compare(Count(Those(This, [Transformed])), Eq, Sum([N(1), Times(-1, Stored("{}"))]))'


@first_rule(r"(you may )?convert (~|it)\. (If|When) you do, ([^.]+(?:\. [^.]+)*)")
def converted_then(t: Text, m: re.Match[str]) -> list[str]:
    """It may not have been able to, or have been converted by another ability before. [CR 701.28f]"""
    if t.thing(m[2]) != "This" or t.targets or "If you don't" in m[4]:
        raise Refused(m[0])
    n = t.new_slot()
    then = reflexive(t, m[4]) if m[3] == "When" else t.effects(f"{m[4]}.")
    does = [
        f'Remember(slot: "{n}", value: Count(Those(This, [Transformed])))',
        "Transform(This)",
        f"If(cond: {IT_CHANGED.format(n)}, then: {listing(then)})",
    ]
    return [f"May(then: {listing(does)})"] if m[1] else does


@rule(r"there is an additional beginning phase after this phase")
def beginning_again(t: Text, m: re.Match[str]) -> list[str]:
    """Its untap, upkeep, and draw steps. [CR 501.1]"""
    return ["Extra(what: [Step(Untap), Step(Upkeep), Step(Draw)], after: ThisPhase)"]


@first_rule(
    r"(target opponent loses life equal to [^.]+)\. If no life is lost this way, (convert ~)"
)
def lost_nothing(t: Text, m: re.Match[str]) -> list[str]:
    [lose] = t.effects(f"{m[1]}.")
    if not lose.startswith("LoseLife(") or "slot:" in lose:
        raise Refused(m[0])
    n = t.new_slot()
    then = listing(t.effects(f"{m[2]}."))
    return [
        f'{lose[:-1]}, slot: "{n}")',
        f'If(cond: Compare(Stored("{n}"), Eq, N(0)), then: {then})',
    ]


@first_rule(
    r"choose a creature an opponent controls\. Until end of turn, creatures other than ~ and the chosen "
    r"creature get -(\d)/-(\d)"
)
def all_but_the_two(t: Text, m: re.Match[str]) -> list[str]:
    slot = "chosen creature"
    return [
        f'Choose(from: [Type(Creature), ControlledBy(Opponents)], slot: "{slot}")',
        f'Link("{slot}")',
        f'Lasting(what: All([Type(Creature), Other, Not(Among(Slot("{slot}")))]), '
        f"does: [Boost(power: N(-{m[1]}), toughness: N(-{m[2]}))])",
    ]


@more("event", r"the chosen creature leaves the battlefield")
def chosen_one_leaves(t: Text, m: re.Match[str]) -> str:
    if not re.search("creatures other than ~ and the chosen creature", t.cards.about):
        raise Refused(m[0])
    return 'Moves(what: [Among(Linked("chosen creature"))], from: Battlefield)'


@more("event", r"the chosen player loses the game")
def chosen_one_loses(t: Text, m: re.Match[str]) -> str:
    if not re.search("choose an? (?:opponent|player)", t.cards.about):
        raise Refused(m[0])
    return 'Loses(who: [Among(Linked("player"))])'


@more(
    "static",
    r"Each opponent who attacked you or a planeswalker you control this turn can't cast spells\.",
)
def none_for_attackers(p: object, m: re.Match[str]) -> list[str]:
    whom = "OneOf([Among(You), AllOf([Type(Planeswalker), ControlledBy(You)])])"
    did = f"Happened(when: AttacksWith(who: Opponents, whom: [{whom}]), during: Turn, to: Player)"
    return [f"Cant(what: Use(Spells(cast_by: Those(Opponents, [{did}]))))"]


@first_rule(r"you may cast (the exiled card) without paying its mana cost\. If you do, ([^.]+)")
def cast_that_then(t: Text, m: re.Match[str]) -> list[str]:
    cards = known(t, m[1])
    if not cards or cards.zone != "Exile":
        raise Refused(m[0])
    slot = t.new_slot()
    still = f'All([Among(Slot("{slot}")), In(Exile)])'
    return [
        f'Note(what: {cards.ref}, slot: "{slot}")',
        f'CastFree(what: Slot("{slot}"))',
        f'If(cond: Compare(Count(Those(Slot("{slot}"), [Not(Among({still}))])), Ge, N(1)), '
        f"then: {listing(t.effects(m[2] + '.'))})",
    ]


@more("target", r"(up to one )?other target tapped creature or Vehicle")
def tapped_one(t: Text, m: re.Match[str]) -> str:
    t.targets.append(
        '(what: [OneOf([Type(Creature), Subtype("Vehicle")]), Tapped, Other]'
        + (", min: N(0))" if m[1] else ")")
    )
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


OWNER_MAY = r"[Ff]or as long as that card remains exiled, its owner may play it"


@first_rule(r"exile (up to one other target tapped creature or Vehicle)\. " + OWNER_MAY)
def owner_may_play(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Move(what: {t.target(m[1])}, to: Exile, slot: "{slot}")',
        f'Rules(rules: [MayPlay(what: Slot("{slot}"), by_owner: true)], until: Forever)',
    ]


@first_rule(
    r"look at target opponent's hand\. You may exile a (.+? card) from it\. "
    + OWNER_MAY
    + r"\. A spell cast this way costs (\{\d\}) more to cast"
)
def taxed(t: Text, m: re.Match[str]) -> list[str]:
    who, slot = t.target("target opponent"), t.new_slot()
    like = listing([*kind_of(t, m[1]), "In(Hand)", f"OwnedBy({who})"])
    return [
        f"Reveal(what: All([In(Hand), OwnedBy({who})]), to: You)",
        f'Choose(from: {like}, min: N(0), slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Exile, slot: "{slot}")',
        f'Rules(rules: [MayPlay(what: Slot("{slot}"), by_owner: true, name: "taxed"), CostChange(of: Spells('
        f'what: [Among(Now(Slot("{slot}")))], paid: "taxed"), by: More([Mana("{m[2]}")]))], until: Forever)',
    ]


@more("event", r"(you|a player) plays? a card exiled with ~")
def plays_one_of_them(t: Text, m: re.Match[str]) -> str:
    """Once it is played, it is another object. [CR 607.2a]"""
    who = "You" if m[1] == "you" else "Players"
    like = f"what: [Among(Now({EXILED}))]"
    return f"AnyOf([Casts(who: {who}, {like}), PlaysLand(who: {who}, {like})])"


@first_rule(
    r"exile the top X cards of your library and put an? (\w+) counter on each of them\. Then you may put a "
    r"card you own in exile with an? \1 counter on it into your hand"
)
def exile_and_mark(t: Text, m: re.Match[str]) -> list[str]:
    slot, one = t.new_slot(), t.new_slot()
    return [
        f'Move(what: Top(count: {t.x()}), to: Exile, slot: "{slot}")',
        f'PutCounters(kind: "{m[1]}", on: Slot("{slot}"))',
        f'Choose(from: [In(Exile), OwnedBy(You), HasCounter("{m[1]}")], min: N(0), slot: "{one}")',
        f'Move(what: Slot("{one}"), to: Hand)',
    ]


@first_rule(
    r"put all creature cards exiled with ~ onto the battlefield face down under your control\. They're "
    r"(\d)/(\d) (\w+) artifact creatures"
)
def hidden_army(t: Text, m: re.Match[str]) -> list[str]:
    return [
        f"Move(what: Those({EXILED}, [In(Exile), Type(Creature)]), to: Battlefield, under: You, face_down: (being: ["
        f'CardTypes(types: [Artifact, Creature]), Subtypes(types: ["{m[3]}"]), '
        f"Base(power: Some(N({m[1]})), toughness: Some(N({m[2]})))]))"
    ]


@more("condition", r"no opponent has more life than that player")
def none_has_more(t: Text, m: re.Match[str]) -> str:
    who = t.player("that player")
    return f"Not(Exists([Opponent, Life(Gt, Life({who}))]))"


@first_rule(rf"you may (play|cast) ({THESE}) for as long as ~ remains on the battlefield")
def while_this_is_there(t: Text, m: re.Match[str]) -> list[str]:
    if t.this_left:
        raise Refused(m[0])
    [rules] = may_play(t, exiled(t, m[2]), m[1] == "play", "this turn", None, False, [])
    return [rules.removesuffix(")") + ", until: While(Exists([This])))"]


@first_rule(
    r"exile the top card of your library\. During any turn you put a lore counter on ~, you may play that card"
)
def on_turns_with_lore(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    did = 'Happened(when: CountersPut(kind: "lore", what: [This], by: Some(You)), during: Turn)'
    return [
        f'Move(what: Top(), to: Exile, slot: "{slot}")',
        f'Rules(rules: [MayPlay(what: Slot("{slot}"), only_if: Some({did}))], until: Forever)',
    ]


@first_rule(
    r"(until end of turn, target .+? creature gets \+1/\+1) for each other attacking creature and gains ([a-z ]+)"
)
def with_the_others(t: Text, m: re.Match[str]) -> list[str]:
    it = t.target(m[1].removeprefix("until end of turn, ").removesuffix(" gets +1/+1"))
    n = f"Count(All([Type(Creature), Attacking, Not(Among({it}))]))"
    gain = f"Keyword({m[2].title().replace(' ', '')})"
    return [f"Lasting(what: {it}, does: [Boost(power: {n}, toughness: {n}), Gain([{gain}])])"]


# ---- Costs, crews, and what is played ----


@line_rule(r"Remove two counters from ~: ([^\"]+)")
def two_of_any_kind(p: Parser, m: re.Match[str]) -> list[str]:
    """They needn't be of one kind, and there have to be two."""
    [found] = p.activated(f"Remove a counter from ~: {m[1]}")
    cost = "cost: [RemoveCounters()]"
    if cost not in found or "only_if" in found:
        raise Refused(m[0])
    twice = (
        "cost: [RemoveCounters(), RemoveCounters()], only_if: Compare(AllCounters(This), Ge, N(2))"
    )
    return [found.replace(cost, twice, 1)]


@first_rule(
    r"until end of turn, ~ becomes a copy of target (nonlegendary creature) that crewed it this turn, except "
    r"it's (\d)/(\d), it's a Vehicle artifact in addition to its other types, and it has flying"
)
def like_its_crew(t: Text, m: re.Match[str]) -> list[str]:
    t.targets.append(f"(what: {listing([*t.filters(m[1]), 'TappedFor(Crew, This)'])})")
    t.players.append(False)
    return [
        f"BecomeCopy(what: This, of: Target(0), except: [Is([Base(power: Some(N({m[2]})), toughness: Some(N({m[3]}))), "
        'CardTypes(types: [Artifact], keep: true), Subtypes(types: ["Vehicle"], keep: true), '
        "Gain([Keyword(Flying)])])], until: EndOfTurn)"
    ]


@more(
    "static",
    r"Once during each of your turns, you may play a land or cast a spell from among the cards exiled with ~ "
    r"without paying its mana cost\.",
)
def one_of_them_free(p: object, m: re.Match[str]) -> list[str]:
    return [f"MayPlayFrom(from: Exile, what: [Among({EXILED})], once: true, paying: Some([]))"]


@first_rule(
    r"you may cast a creature spell from your graveyard this turn\. If you do, it enters with a (\w+) counter on "
    r"it and is a (\w+) in addition to its other types"
)
def once_from_there(t: Text, m: re.Match[str]) -> list[str]:
    enters = f'Gain([Replace(would: Enter(), does: [Counters(kind: "{m[1]}", count: N(1))])])'
    return [
        "Rules(rules: [MayPlayFrom(from: Graveyard, what: [Type(Creature), Not(Type(Land))], once: true, "
        f'gains: [{enters}, Subtypes(types: ["{m[2]}"], keep: true)])])'
    ]


@first_rule(
    r"(defending player) faces a villainous choice — That player sacrifices a creature of their choice, or you gain "
    r"control of a creature of your choice that player controls until end of turn\. If you gain control of a "
    r"creature this way, tap it, and it's attacking that player"
)
def given_up_or_turned(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    who = 'Slot("they")'
    return [
        f'VillainousChoice(who: {t.player(m[1])}, slot: "they", options: [[Sacrifice(who: {who}, what: [Type(Creature)])], '
        f'[Choose(from: [Type(Creature), ControlledBy({who})], slot: "{slot}"), Lasting(what: Slot("{slot}"), does: [Control(You)]), '
        f'Tap(Slot("{slot}")), Join(what: Slot("{slot}"), combat: Attacking(whom: {who}))]])'
    ]


@first_rule(
    r"create a tapped and attacking token that's a copy of (it|~)\. Put a (\+1/\+1) counter on that token for each "
    r"\+1/\+1 counter on ~\. Sacrifice that token at the beginning of the next end step"
)
def twin_with_counters(t: Text, m: re.Match[str]) -> list[str]:
    if t.thing(m[1]) != "This":
        raise Refused(m[0])
    slot = t.new_slot()
    return [
        f'Create(token: CopyOf(of: This), tapped: true, combat: Attacking(), slot: "{slot}")',
        f'PutCounters(kind: "{m[2]}", count: Counters("{m[2]}", This), on: Slot("{slot}"))',
        "Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [Sacrifice(who: You, "
        f'what: [Among(Slot("{slot}"))], count: N(1000))])))',
    ]


@first_rule(
    r"it and other creatures you control that share a creature type with it each get \+(\d)/\+(\d) and gain "
    r"([a-z ]+) until end of turn"
)
def it_and_its_kind(t: Text, m: re.Match[str]) -> list[str]:
    it = t.thing("it")
    others = f"All([Type(Creature), ControlledBy(You), Not(Among({it})), SharesCreatureType({it})])"
    word = m[3].title().replace(" ", "")
    return [
        f"Lasting(what: Each([{it}, {others}]), does: [Boost(power: N({m[1]}), toughness: N({m[2]})), Gain([Keyword({word})])])"
    ]


@more("static", r"As ~ transforms into ~, attach it to a player\.")
def sent_to_a_player(p: object, m: re.Match[str]) -> list[str]:
    """[CR 701.27i, 702.145f]"""
    return [
        "Replace(would: Transform(what: [This]), does: [Also([Choose(from: [Player, HostFor(This)], "
        'slot: "player"), Attach(what: This, to: Slot("player"))])])'
    ]


@more("filters", r"(artifact|creature) other than ([A-Z][^,.]+)")
def but_the_giver(t: Text, m: re.Match[str]) -> list[str]:
    if not is_giver(t, m[2]):
        raise Refused(m[0])
    return [*t.filters(m[1]), "Not(Among(Giver))"]


@line_rule(
    r"Craft with (two|three|four|five) or more ([a-z]+) instant and/or sorcery cards ((?:\{[^}]+\})+)"
)
def crafted_with_spells(p: Parser, m: re.Match[str]) -> list[str]:
    if m[2].title() not in COLOR_NAMES:
        raise Refused(m[2])
    what = f"Color({m[2].title()}), OneOf([Type(Instant), Type(Sorcery)])"
    return [
        f'Named(word: Craft, what: [{what}], n: OrMore({number(m[1])}), cost: [Mana("{m[3]}")])'
    ]


@first_rule(
    r"exile target instant or sorcery card with mana value equal to the damage dealt from their graveyard\. Copy it\. "
    r"You may cast the copy without paying its mana cost\. If you do, (convert ~)"
)
def copy_for_the_damage(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Damage(") or t.targets:
        raise Refused(m[0])
    t.targets.append(
        "(what: [OneOf([Type(Instant), Type(Sorcery)]), In(Graveyard), OwnedBy(TriggeringOther), "
        "ManaValue(Eq, TriggeringAmount)])"
    )
    t.players.append(False)
    gone, copy = t.new_slot(), t.new_slot()
    still = f'All([Among(Slot("{copy}")), In(Exile)])'
    return [
        f'Move(what: Target(0), to: Exile, slot: "{gone}")',
        f'CopyCard(what: Slot("{gone}"), slot: "{copy}")',
        f'CastFree(what: Slot("{copy}"))',
        f'If(cond: Compare(Count(Those(Slot("{copy}"), [Not(Among({still}))])), Ge, N(1)), then: [Transform(This)])',
    ]


@first_rule(
    r"you may cast a spell from each opponent's graveyard without paying its mana cost\. If a spell cast this way "
    r"would be put into a graveyard, exile it instead"
)
def one_from_each_grave(t: Text, m: re.Match[str]) -> list[str]:
    each, cards = t.new_slot(), t.new_slot()
    those = f'Slot("{cards}")'
    return [
        f'ForEach(what: Opponents, slot: "{each}", do: [Note(what: All([In(Graveyard), OwnedBy(Slot("{each}")), {NOT_LAND}]), '
        f'slot: "{cards}"), CastFree(what: {those}), Note(what: Now({those}), slot: "{cards} now"), '
        f"Rules(rules: [{FROM_THE_STACK.format(f'{those[:-2]} now{those[-2:]}')}], until: Forever)])"
    ]


@first_rule(
    r"exile one of them face down with an? (\w+) counter on it, then put the rest on the bottom of your library in any order"
)
def one_hidden(t: Text, m: re.Match[str]) -> list[str]:
    cards = known(t, "them")
    if not cards or not cards.many:
        raise Refused(m[0])
    slot = t.new_slot()
    return [
        f'Choose(from: [In(Library), Among({cards.ref})], slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Exile, face_down: (), slot: "{slot}")',
        f'PutCounters(kind: "{m[1]}", on: Slot("{slot}"))',
        tuck(f"Those({cards.ref}, [In(Library)])", "on the bottom of your library"),
    ]


@first_rule(
    r"at the beginning of the next end step, put it on the bottom of your library\. When you do, (draw a card)"
)
def bottom_then(t: Text, m: re.Match[str]) -> list[str]:
    [out] = t.effects(
        "At the beginning of the next end step, put it on the bottom of your library."
    )
    below = "on the bottom of your library"
    moved = re.search(r"Move\(what: ([^()]*\([^()]*\)), ", out)
    if not moved or tuck(moved[1], below) not in out:
        raise Refused(m[0])
    then = f"Reflexive(body: (effects: {listing(t.effects(m[1] + '.'))}))"
    done = f'If(cond: Compare(Count(Slot("put")), Ge, N(1)), then: [{then}])'
    return [out.replace(tuck(moved[1], below), f"{tuck(moved[1], below, slot='put')}, {done}")]


@first_rule(
    r"at the beginning of the next combat this turn, (gain control of that creature until end of turn\. Untap it\. "
    r"It gains haste until end of turn)"
)
def in_the_next_combat(t: Text, m: re.Match[str]) -> list[str]:
    it, slot = only_target(t), t.new_slot()
    now = f'Slot("{slot}")'
    return [
        f'Note(what: {it}, slot: "{slot}")',
        "Delayed(ability: (when: Step(step: BeginCombat, whose: Players), body: (effects: ["
        f"Lasting(what: {now}, does: [Control(You)]), Untap({now}), Lasting(what: {now}, does: [Gain([Keyword(Haste)])])])), this_turn: true, next: true)",
    ]


@first_rule(
    r"each player chooses two (nontoken, non-Vehicle creatures) they control\. Exile them until ~ leaves the battlefield"
)
def two_of_each_player(t: Text, m: re.Match[str]) -> list[str]:
    each, some, all_ = t.new_slot(), t.new_slot(), t.new_slot()
    who = f'Slot("{each}")'
    like = f'Type(Creature), Not(Token), Not(Subtype("Vehicle")), ControlledBy({who})'
    return [
        f'ForEach(what: Players, slot: "{each}", do: [Choose(who: {who}, from: [{like}], min: N(2), max: N(2), slot: "{some}"), '
        f'Note(what: Each([Slot("{all_}"), Slot("{some}")]), slot: "{all_}")])',
        f'ExileUntilLeaves(what: Slot("{all_}"), host: This)',
    ]


@first_rule(
    r"if cards with five or more different mana values are exiled with ~, (you gain \d+ life), untap ~, and transform it"
)
def five_values(t: Text, m: re.Match[str]) -> list[str]:
    then = listing([*t.effects(f"{m[1]}."), "Untap(This)", "Transform(This)"])
    return [f"If(cond: Compare(Different(ManaValue, {WITH_THIS}), Ge, N(5)), then: {then})"]


@rule(r"(?:P|p)ut the rest of those exiled cards on the bottom of your library in a random order")
def the_others_back(t: Text, m: re.Match[str]) -> list[str]:
    return t.effects("Put the rest on the bottom of your library in a random order.")


@more(
    "static",
    r"[Yy]ou may activate the loyalty abilities of ~ twice each turn rather than only once\.",
)
def twice_itself(p: object, m: re.Match[str]) -> list[str]:
    return ["LoyaltyTwice([This])"]


@first_rule(
    r"exile (up to one other target creature) until ~ leaves the battlefield\. If a creature is put into exile this "
    r"way, return each other card exiled with ~ to the battlefield under its owner's control"
)
def one_for_another(t: Text, m: re.Match[str]) -> list[str]:
    """Those that were there before."""
    it, old = t.target(m[1]), t.new_slot()
    return [
        f'Note(what: {WITH_THIS}, slot: "{old}")',
        f"ExileUntilLeaves(what: {it}, host: This)",
        f"If(cond: Compare(Count(Those(Now({it}), [In(Exile)])), Ge, N(1)), then: "
        f'[Move(what: Slot("{old}"), to: Battlefield, under: Owner)])',
    ]


@rule(r"transform any number of Human Werewolves you control")
def all_the_wolves(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        'Choose(from: [Subtype("Human"), Subtype("Werewolf"), ControlledBy(You)], min: N(0), max: N(99), '
        f'slot: "{slot}")',
        f'Transform(Slot("{slot}"))',
    ]


PUT_THERE = 'Linked("put there")'


@more("event", r"the creature put onto the battlefield with ~ leaves the battlefield")
def that_one_leaves(t: Text, m: re.Match[str]) -> str:
    """[CR 607.2a]"""
    return f"Moves(what: [Among({PUT_THERE})], from: Battlefield)"


def link_what_was_put(parser: Parser, abilities: list[str]) -> list[str]:
    if not any(PUT_THERE in a for a in abilities) or 'Link("put there")' in "".join(abilities):
        return abilities
    move = "Move(what: Target(0), to: Battlefield)"
    if sum(a.count("to: Battlefield)") for a in abilities if "Linked" not in a) != 1:
        raise Refused("what put it there")
    out = [
        a.replace(move, f'{move[:-1]}, slot: "put there"), Link("put there")') for a in abilities
    ]
    if out == abilities:
        raise Refused("what put it there")
    return out


OF_FACE.append(link_what_was_put)
