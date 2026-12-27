"""Kicked spells, cards that are discarded because of an opponent, what can be cast from another
player's graveyard or by a given ability, and targets that matter only as they are chosen."""

from __future__ import annotations

import re

from ..parse import COLORS, NUM, Parser, Refused, Text, line_rule, listing, more, rule
from .library import EXILED, kind_of
from .library_single import its_word

#: Also with multikicker, or with one of two kicker costs. [CR 702.33c, 702.33d]
KICKED = 'PaidFor("Kicker")'
#: A land can't be cast, though it is a creature card as well. [CR 305.9]
NO_LAND = "Not(Type(Land))"
INSTANT = "OneOf([Type(Instant), Type(Sorcery)])"
OPPONENT = "(what: [Opponent])"
UPKEEP = "Step(step: Upkeep, whose: You)"


def triggered(when: str, *does: str, targets: str = "", more: str = "") -> str:
    aims = f"targets: [{targets}], " if targets else ""
    return f"Triggered(when: {when}, {more}body: ({aims}effects: [{', '.join(does)}]))"


# ---- Kicked spells ----


@more("event", r"you cast a kicked spell")
def cast_kicked(t: Text, m: re.Match[str]) -> str:
    t.it = "Triggering"
    return f"Casts(who: You, what: [{KICKED}])"


@more("condition", r"that spell was kicked")
def was_kicked(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Casts(") or t.targets:
        raise Refused(m[0])
    return f"Is(Triggering, [{KICKED}])"


@more("static", r"The first kicked spell you cast each turn costs (\{\d+\}) less to cast\.")
def first_kicked(p: Parser, m: re.Match[str]) -> list[str]:
    before = f"HowOften(when: Casts(who: You, what: [{KICKED}]))"
    return [
        f'CostChange(of: Spells(cast_by: You, what: [{KICKED}]), by: Less(mana: "{m[1]}"), '
        f"only_if: Compare({before}, Eq, N(0)))"
    ]


# ---- Discarded because of an opponent ----


@line_rule(
    r"(When a spell or ability an opponent controls causes you to discard this card, )([^\"]+)"
)
def forced_out_of_a_spell(p: Parser, m: re.Match[str]) -> list[str]:
    """Of an instant or sorcery too: it isn't what the spell does as it resolves. [CR 113.6k]"""
    if "that player" in m[2]:
        raise Refused("the engine doesn't say yet who made them discard it")
    return [Text(p).trigger(m[1] + m[2])]


# ---- Targets that matter only as they are chosen ----


def ahead(t: Text, p: str) -> str:
    """ "Has more life than you do", of an opponent."""
    if p == "has more life than you do":
        return "Life(Gt, Life(You))"
    if m := re.fullmatch(rf"has at least ({NUM}) more cards in hand than you do", p):
        return f"HasCards(Hand, Ge, Sum([HandSize(You), {t.amount(m[1])}]))"
    if m := re.fullmatch(r"controls more (\w+) than you do", p):
        f = t.filters(m[1])
        mine = listing([*f, "ControlledBy(You)"])
        return f"Controls({listing(f)}, Gt, Count(All({mine})))"
    raise Refused(p)


@rule(r"Choose target opponent who ([^.]+) as you activate this ability")
def as_it_is_activated(t: Text, m: re.Match[str]) -> list[str]:
    """It doesn't matter any more as the ability resolves. [CR 601.2c, 608.2b]"""
    if t.targets or t.when:
        raise Refused(m[0])
    t.targets.append(f"(what: [Opponent], as_chosen: [{ahead(t, m[1])}])")
    t.players.append(True)
    return []


# ---- Cast from elsewhere ----


@rule(
    r"you may cast a ([a-z ]+ )?spell from that player's graveyard this turn, and you may spend mana as though it were mana of any (color|type) to cast that spell"
)
def out_of_their_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    """At the usual times and for its costs, and only one of them. [CR 601.3]"""
    if not t.that_player or m[2] != "color":
        raise Refused(m[0])
    what = listing([*kind_of(t, f"{m[1] or ''}card"), NO_LAND])
    # In what is said of spells, `TriggeringPlayer` is whoever casts them.
    return [
        f'Note(what: {t.that_player}, slot: "whose")',
        f'Rules(rules: [MayPlayFrom(from: Graveyard, whose: Slot("whose"), what: {what}, once: true, any_turn: true), '
        'AnyMana(of: Some(Spells(cast_by: Some(You), what: [OwnedBy(Slot("whose"))], from: [Graveyard])), '
        "colors_only: true)])",
    ]


@more(
    "static",
    r"You may cast spells from among cards exiled with ~\. You can't cast more than one spell this way each turn\.",
)
def one_of_the_exiled(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        f"MayPlayFrom(from: Exile, what: [Among({EXILED}), {NO_LAND}], once: true, any_turn: true)"
    ]


@more(
    "static",
    r"You may cast ([^.]*?)spells from your graveyard using their ([a-z-]+) abilities\.",
)
def by_their_word(p: Parser, m: re.Match[str]) -> list[str]:
    """Only for that cost, which the cards may only have been given."""
    f = kind_of(Text(p, it="This"), f"{m[1]}card")
    return [f"MayPlayFrom(from: Graveyard, what: {listing([*f, NO_LAND])}, word: {its_word(m[2])})"]


@more(
    "static",
    r"If a nontoken creature would enter and it wasn't cast, exile it instead\.",
)
def only_what_was_cast(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        "Replace(would: Enter(what: [Type(Creature), Not(Token)], cast: Some(false)), "
        "does: [To(zone: Exile)])"
    ]


# ---- What was spent, and what a spell is like ----


@more("condition", r"\{S\} was spent to cast (it|~|this spell)")
def snow_spent(t: Text, m: re.Match[str]) -> str:
    """Mana from a snow source. [CR 107.4h]"""
    if t.the(m[1]) != "This":
        raise Refused(m[0])
    return "Compare(SpentFrom(of: This, from: [Supertype(Snow)]), Ge, N(1))"


@more("condition", r"no colored mana was spent to cast (it|that spell)")
def nothing_colored(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Casts(") or (m[1] == "it" and t.it not in (None, "Triggering")):
        raise Refused(m[0])
    return "Compare(ColorsSpentOn(Triggering), Eq, N(0))"


@more("each", r"color of mana spent to cast that spell")
def colors_of_that_spell(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Casts("):
        raise Refused(m[0])
    return "ColorsSpentOn(Triggering)"


@more("event", r"(you|an opponent|a player) casts? a (\w+) or (\w+) instant or sorcery spell")
def of_two_colors(t: Text, m: re.Match[str]) -> str:
    """Either color with either type."""
    if not {m[2], m[3]} <= {*COLORS}:
        raise Refused(m[0])
    who = {"you": "You", "an opponent": "Opponents", "a player": "Players"}[m[1]]
    t.it = "Triggering"
    if who != "You":
        t.that_player = "TriggeringPlayer"
    colors = f"OneOf([Color({COLORS[m[2]]}), Color({COLORS[m[3]]})])"
    return f"Casts(who: {who}, what: [{colors}, {INSTANT}])"


@more("event", r"you cast a spell using teamwork")
def with_a_team(t: Text, m: re.Match[str]) -> str:
    t.it = "Triggering"
    return 'Casts(who: You, what: [PaidFor("Teamwork")])'


@more("value", r"the number of creature types among ([a-zA-Z -]*creatures you control)")
def kinds_among(t: Text, m: re.Match[str]) -> str:
    return f"CreatureTypesAmong(All({listing(t.filters(m[1]))}))"


@more("condition", r"you haven't been dealt combat damage since your last turn")
def unharmed(t: Text, m: re.Match[str]) -> str:
    hit = "Damage(source: [], to: [Among(You)], combat_only: true)"
    return f"Not(Happened(when: {hit}, during: SinceYourLastTurn))"


@line_rule(r"Cast this spell only if you control fewer (\w+) than each opponent\.")
def only_if_behind(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 601.3]"""
    f = Text(p).filters(m[1])
    mine = f"Count(All({listing([*f, 'ControlledBy(You)'])}))"
    return [f"CastOnlyIf(Not(Exists([Opponent, Controls({listing(f)}, Le, {mine})])))"]


# ---- Whole lines, word for word ----

GONE = 'Slot("gone")'
MINE = "All([Type(Creature), ControlledBy(You)])"
STAY = ", until: Forever"
#: A spell that had this many mana spent on it, or a permanent that it became.
FREE = "Compare(SpentOn(This), Eq, N(0))"
TO_EXILE = "does: [To(zone: Exile)]"

#: What another opponent controls, for a spell that has one target.
ELSEWHERE = (
    f"{NO_LAND}, ControlledBy(All([Opponent, Not(Among(Controller(TargetsOf(Triggering))))])), "
    "CouldTarget(Triggering)"
)
ONE_MORE = 'ManaValue(Eq, Sum([N(1), ManaValue(Slot("paid"))]))'

LINES: dict[str, list[str]] = {
    # Sen Triplets
    "At the beginning of your upkeep, choose target opponent. This turn, that player can't cast spells or activate abilities and "
    "plays with their hand revealed. You may play lands and cast spells from that player's hand this turn.": [
        triggered(
            UPKEEP,
            "Rules(rules: [Cant(what: Use(Spells(cast_by: Target(0)))), "
            "Cant(what: Use(Abilities(activated_by: Target(0)))), "
            "Shows(what: All([In(Hand), OwnedBy(Target(0))]), to: Players), "
            "MayPlayFrom(from: Hand, whose: Target(0), what: [])])",
            targets=OPPONENT,
        )
    ],
    # Xanathar, Guild Kingpin
    "At the beginning of your upkeep, choose target opponent. Until end of turn, that player can't cast spells, you may look at the "
    "top card of their library any time, you may play the top card of their library, and you may spend mana as though it were mana "
    "of any color to cast spells this way.": [
        triggered(
            UPKEEP,
            "Rules(rules: [Cant(what: Use(Spells(cast_by: Target(0)))), "
            "Shows(what: Top(of: Target(0)), to: You), "
            "MayPlayFrom(from: Library, whose: Target(0), what: []), "
            "AnyMana(of: Some(Spells(cast_by: Some(You), what: [OwnedBy(Target(0))], from: [Library])), colors_only: true)])",
            targets=OPPONENT,
        )
    ],
    # Lightning Coils
    "At the beginning of your upkeep, if ~ has five or more charge counters on it, remove all of them from it and create that many "
    "3/1 red Elemental creature tokens with haste. Exile them at the beginning of the next end step.": [
        triggered(
            UPKEEP,
            'Remember(slot: "n", value: Counters("charge", This))',
            'RemoveCounters(kind: "charge", from: This)',
            'Create(count: Stored("n"), token: New(colors: [Red], types: [Creature], subtypes: ["Elemental"], power: N(3), '
            'toughness: N(1), abilities: [Keyword(Haste)]), slot: "made")',
            'Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [Move(what: Slot("made"), to: Exile)])))',
            more='only_if: Compare(Counters("charge", This), Ge, N(5)), ',
        )
    ],
    # Jötun Grunt
    "Cumulative upkeep—Put two cards from a single graveyard on the bottom of their owner's library.": [
        "Named(word: CumulativeUpkeep, cost: [OnBottom(what: [In(Graveyard)], count: N(2), together: [SamePlayer])])"
    ],
    # Notion Thief
    "If an opponent would draw a card except the first one they draw in each of their draw steps, instead that player skips that "
    "draw and you draw a card.": [
        "Replace(would: Draw(who: Opponents, but_first: true), does: [Do([Draw(who: You)])])"
    ],
    # Aven Mindcensor
    "If an opponent would search a library, that player searches the top four cards of that library instead.": [
        "Replace(would: Search(who: Opponents), does: [TopOnly(4)])"
    ],
    # Fasting
    "If you would begin your draw step, you may skip that step instead. If you do, you gain 2 life.": [
        "Replace(would: Step(step: Draw, whose: You), may: true, does: [Do([GainLife(who: You, amount: N(2))])])"
    ],
    # Primeval Spawn
    "If ~ would enter and it wasn't cast or no mana was spent to cast it, exile it instead.": [
        f"Replace(would: Enter(cast: Some(false)), {TO_EXILE})",
        f"Replace(would: Enter(cast: Some(true)), only_if: {FREE}, {TO_EXILE})",
    ],
    "When ~ leaves the battlefield, exile the top ten cards of your library. You may cast any number of spells with total mana value "
    "10 or less from among them without paying their mana costs.": [
        triggered(
            "Moves(what: [This], from: Battlefield)",
            'Move(what: Top(count: N(10)), to: Exile, slot: "gone")',
            f"Choose(from: [In(Exile), Among({GONE}), {NO_LAND}], min: N(0), max: N(1000), "
            'together: [Total(ManaValue, Le, N(10))], slot: "some")',
            'CastFree(what: Slot("some"), any_number: true)',
        )
    ],
    # Valiant Changeling
    "This spell costs {1} less to cast for each creature type among creatures you control. This effect can't reduce the amount of "
    "mana this spell costs by more than {5}.": [
        f'CostChange(of: This, by: Less(mana: "{{1}}"), times: Min([N(5), CreatureTypesAmong({MINE})]))'
    ],
    # Sarek, Federation Ambassador
    "At the beginning of combat on your turn, draw a card for every five creature types among non-Borg creatures you control. If you "
    "draw three or more cards this way, put two +1/+1 counters on each creature you control.": [
        triggered(
            "Step(step: BeginCombat, whose: You)",
            'Draw(who: You, count: Share(of: CreatureTypesAmong(All([Type(Creature), Not(Subtype("Borg")), ControlledBy(You)])), '
            'parts: 5), slot: "drawn")',
            'If(cond: Compare(Count(Slot("drawn")), Ge, N(3)), then: '
            f'[PutCounters(kind: "+1/+1", count: N(2), on: {MINE})])',
        )
    ],
    # Veiled Sentry
    "When an opponent casts a spell, if ~ is an enchantment, ~ becomes an Illusion creature with power and toughness each equal to "
    "that spell's mana value.": [
        triggered(
            "Casts(who: Opponents)",
            'Remember(slot: "n", value: ManaValue(Triggering))',
            'Lasting(what: This, does: [CardTypes(types: [Creature]), Subtypes(types: ["Illusion"]), '
            f'Base(power: Stored("n"), toughness: Stored("n"))]{STAY})',
            more="only_if: Is(This, [Type(Enchantment)]), ",
        )
    ],
    # Stangg
    "When ~ enters, create ~ Twin, a legendary 3/4 red and green Human Warrior creature token. Exile that token when ~ leaves the "
    "battlefield. Sacrifice ~ when that token leaves the battlefield.": [
        triggered(
            "Moves(what: [This], to: Battlefield)",
            'Create(token: New(name: Some("Stangg Twin"), colors: [Red, Green], supertypes: [Legendary], types: [Creature], '
            'subtypes: ["Human", "Warrior"], power: N(3), toughness: N(4)), slot: "twin")',
            'Delayed(ability: (when: Moves(what: [This], from: Battlefield), body: (effects: [Move(what: Slot("twin"), to: Exile)])))',
            'Delayed(ability: (when: Moves(what: [Among(Slot("twin"))], from: Battlefield), '
            "body: (effects: [Sacrifice(who: You, what: [This])])))",
        )
    ],
    # Wight
    "Whenever a creature dealt damage by ~ this turn dies, create a tapped 2/2 black Zombie creature token and exile that card.": [
        triggered(
            "Moves(what: [Type(Creature), Happened(when: Damage(source: [This]), to: Other)], from: Battlefield, to: Graveyard)",
            'Create(token: New(colors: [Black], types: [Creature], subtypes: ["Zombie"], power: N(2), toughness: N(2)), tapped: true)',
            "Move(what: Now(Triggering), to: Exile)",
        )
    ],
    # Kai Winn, Faithless Leader
    "Whenever an opponent casts a spell with the chosen name or activates an ability of a source with the chosen name, that player "
    "loses 3 life.": [
        triggered(
            'AnyOf([Casts(who: Opponents, what: [Chosen("name")]), '
            'Activates(who: Opponents, what: [Chosen("name")], mana: true)])',
            "LoseLife(who: TriggeringPlayer, amount: N(3))",
        )
    ],
    # Captured by the Consulate
    "Whenever an opponent casts a spell, if it has a single target, change the target to enchanted creature if able.": [
        triggered(
            "Casts(who: Opponents)",
            "ChangeTargets(what: Triggering, how: All, to: Host(This))",
            more="only_if: Is(Triggering, [TargetCount(Eq, 1)]), ",
        )
    ],
    # Joyful Stormsculptor
    "Whenever you cast a spell that has convoke, ~ deals 1 damage to each opponent and each battle they protect.": [
        triggered(
            "Casts(who: You, what: [Has(Convoke)])",
            "Damage(to: Each([Opponents, All([Type(Battle), ProtectedBy(Opponents)])]), amount: N(1))",
        )
    ],
    # Saw
    "Whenever equipped creature attacks, you may sacrifice a permanent other than that creature or ~. If you do, draw a card.": [
        triggered(
            "Attacks(what: [Among(Host(This))])",
            "MayPay(cost: [Sacrifice(what: [Other, Not(Among(Triggering))])], then: [Draw(who: You)])",
        )
    ],
    # Skyfire Kirin
    "Whenever you cast a Spirit or Arcane spell, you may gain control of target creature with that spell's mana value until end of "
    "turn.": [
        triggered(
            'Casts(who: You, what: [OneOf([Subtype("Spirit"), Subtype("Arcane")])])',
            "May(then: [Lasting(what: Target(0), does: [Control(You)])])",
            targets="(what: [Type(Creature), ManaValue(Eq, ManaValue(Triggering))])",
        )
    ],
    # Wildgrowth Archaic
    "Whenever you cast a creature spell, that creature enters with X additional +1/+1 counters on it, where X is the number of "
    "colors of mana spent to cast it.": [
        triggered(
            "Casts(who: You, what: [Type(Creature)])",
            'Remember(slot: "more", value: ColorsSpentOn(Triggering))',
            "Rules(rules: [Replace(would: Enter(what: [Among(Now(Triggering))]), "
            f'does: [Counters(kind: "+1/+1", count: Stored("more"))])]{STAY})',
        )
    ],
    # Loki, God of Lies
    "Whenever you cast a spell that targets only a single creature, gain control of that creature until end of turn. If it's your "
    "turn, untap that creature and it gains haste until end of turn.": [
        triggered(
            "Casts(who: You, what: [TargetsOnly([In(Battlefield), Type(Creature)])])",
            'Note(what: TargetsOf(Triggering), slot: "one")',
            'Lasting(what: Slot("one"), does: [Control(You)])',
            'If(cond: TurnOf(You), then: [Untap(Slot("one")), Lasting(what: Slot("one"), does: [Gain([Keyword(Haste)])])])',
        )
    ],
    # Codie, Ravenous Codex
    "Whenever you cast a prepared spell, copy it. You may choose new targets for the copy.": [
        triggered(
            "Casts(who: You, what: [PrepareSpell])",
            "Copy(what: Triggering, new_targets: true)",
        )
    ],
    # Petra Sphinx
    "{T}: Target player chooses a card name, then reveals the top card of their library. If that card has the chosen name, that "
    "player puts it into their hand. If it doesn't, the player puts it into their graveyard.": [
        "Activated(cost: [Tap], body: (targets: [(what: [Player])], effects: ["
        'ChooseWord(who: Target(0), from: CardNames([]), slot: "name"), '
        'Note(what: Top(of: Target(0)), slot: "top"), Reveal(what: Slot("top")), '
        'If(cond: Is(Slot("top"), [Chosen("name")]), then: [Move(what: Slot("top"), to: Hand)], '
        'or_else: [Move(what: Slot("top"), to: Graveyard)])]))'
    ],
    # Superior Spider-Man
    "You may have ~ enter as a copy of any creature card in a graveyard, except his name is ~ and ~ is a 4/4 Spider Human Hero in "
    "addition to its other types. When you do, exile that card.": [
        'Replace(would: Enter(), does: [First([Choose(from: [In(Graveyard), Type(Creature)], min: N(0), slot: "it"), '
        'Change([CopyOf(of: Slot("it"), except: [Is([Name("Superior Spider-Man"), '
        'Subtypes(types: ["Spider", "Human", "Hero"], keep: true), Base(power: N(4), toughness: N(4))])], '
        'then: [Reflexive(body: (effects: [Move(what: Slot("it"), to: Exile)]))])])])])'
    ],
    # Kentaro, the Smiling Cat
    "You may pay {X} rather than pay the mana cost for Samurai spells you cast, where X is that spell's mana value.": [
        'MayPayFor(who: You, what: [Subtype("Samurai")], cost: [Generic(ManaValue(This))])'
    ],
    # Lightning Storm
    "Discard a land card: Put two charge counters on ~. You may choose a new target for it. Any player may activate this ability but "
    "only if ~ is on the stack.": [
        "Activated(cost: [Discard(what: [Type(Land)])], zone: Stack, anybody: true, body: (effects: ["
        'PutCounters(kind: "charge", count: N(2), on: This), ChangeTargets(what: This, how: New)]))'
    ],
    # Murktide Regent
    "~ enters with a +1/+1 counter on it for each instant and sorcery card exiled with it.": [
        'Replace(would: Enter(), does: [Counters(kind: "+1/+1", '
        f'count: Count(Those(Now(PaidWith("Delve")), [In(Exile), {INSTANT}])))])'
    ],
    # Oft-Nabbed Goat: the controller of the Goat is an opponent of whoever activates this.
    "{1}: Draw a card. Gain control of ~ and put a -1/-1 counter on it. Only your opponents may activate this ability and only as a "
    "sorcery.": [
        'Activated(cost: [Mana("{1}")], sorcery_speed: true, anybody: true, only_if: Exists([This, ControlledBy(Opponents)]), '
        f"body: (effects: [Draw(who: You), Lasting(what: This, does: [Control(You)]{STAY}), "
        'PutCounters(kind: "-1/-1", on: This)]))'
    ],
    "When ~ dies, if it had one or more -1/-1 counters on it, its owner draws that many cards and each other player loses that much "
    "life.": [
        triggered(
            "Moves(what: [This], from: Battlefield, to: Graveyard)",
            'Remember(slot: "n", value: Counters("-1/-1", This))',
            'Draw(who: Owner(This), count: Stored("n"))',
            'LoseLife(who: All([Player, Not(Among(Owner(This)))]), amount: Stored("n"))',
            more='only_if: Compare(Counters("-1/-1", This), Ge, N(1)), ',
        )
    ],
    # Soul Separator
    "{5}, {T}, Sacrifice ~: Exile target creature card from your graveyard. Create a token that's a copy of that card, except it's "
    "1/1, it's a Spirit in addition to its other types, and it has flying. Create a black Zombie creature token with power equal to "
    "that card's power and toughness equal to that card's toughness.": [
        'Activated(cost: [Mana("{5}"), Tap, Sacrifice(what: [This])], body: ('
        "targets: [(what: [Type(Creature), In(Graveyard), OwnedBy(You)])], effects: ["
        'Move(what: Target(0), to: Exile, slot: "gone"), '
        f"Create(token: CopyOf(of: {GONE}, except: [Is([Base(power: N(1), toughness: N(1)), "
        'Subtypes(types: ["Spirit"], keep: true), Gain([Keyword(Flying)])])])), '
        f"If(cond: Compare(Count({GONE}), Ge, N(1)), then: [Create(token: New(colors: [Black], types: [Creature], "
        f'subtypes: ["Zombie"], power: Power({GONE}), toughness: Toughness({GONE})))])]))'
    ],
    # Bargaining Table
    "{X}, {T}: Draw a card. X is the number of cards in an opponent's hand.": [
        'Activated(cost: [ChooseOpponent("they"), XIs(Eq, HandSize(Slot("they"))), Mana("{X}"), Tap], '
        "body: (effects: [Draw(who: You)]))"
    ],
    # Storm Entity, which on the battlefield is another object than the spell it was
    "~ enters with a +1/+1 counter on it for each other spell cast this turn.": [
        'Replace(would: Enter(), does: [Counters(kind: "+1/+1", count: Sum(['
        "HowOften(when: Casts(who: Players)), Times(-1, If(WasCast(Players), N(1), N(0)))]))])"
    ],
    # Divine Intervention
    "When you remove the last intervention counter from ~, the game is a draw.": [
        triggered(
            'LastCounterRemoved(kind: "intervention", what: [This], by: Some(You))', "DrawGame"
        )
    ],
    # Rohirrim Chargers
    "Whenever you exert a creature, reveal cards from the top of your library until you reveal an Equipment card. Put that card onto "
    "the battlefield attached to that creature, then put the rest on the bottom of your library in a random order.": [
        triggered(
            "Does(act: Exert, who: You, what: [Type(Creature)])",
            'Note(what: TopUntil(what: [Subtype("Equipment")]), slot: "all")',
            'Reveal(what: Slot("all"))',
            'Note(what: Those(Slot("all"), [Subtype("Equipment")]), slot: "one")',
            'Move(what: Slot("one"), to: Battlefield, attached: Triggering)',
            'Move(what: Those(Slot("all"), [Not(Among(Slot("one")))]), to: Library, bottom: true, random: true)',
        )
    ],
    # Mohiam, Imperial Truthsayer
    "At the beginning of your end step, you may pay {2}. When you do, exile the top card of two target players' libraries. For each "
    "nonland card exiled this way, its owner loses life equal to its mana value and it becomes plotted.": [
        triggered(
            "Step(step: End, whose: You)",
            'MayPay(cost: [Mana("{2}")], then: [Reflexive(body: (targets: [(what: [Player], min: N(2), max: N(2))], effects: ['
            'Move(what: Top(of: Target(0)), to: Exile, slot: "gone"), '
            f'Note(what: Those({GONE}, [{NO_LAND}]), slot: "plots"), '
            'ForEach(what: Owner(Slot("plots")), slot: "they", do: ['
            'LoseLife(who: Slot("they"), amount: ManaValue(Those(Slot("plots"), [OwnedBy(Slot("they"))])))]), '
            'Act(act: BecomePlotted, what: Slot("plots"))]))])',
        )
    ],
    # Yavimaya Dryad
    "When ~ enters, you may search your library for a Forest card, put it onto the battlefield tapped under target player's control, "
    "then shuffle.": [
        triggered(
            "Moves(what: [This], to: Battlefield)",
            'May(then: [Search(what: [Subtype("Forest")], slot: "it"), '
            'Move(what: Slot("it"), to: Battlefield, tapped: true, under: Player(Target(0))), Shuffle()])',
            targets="(what: [Player])",
        )
    ],
    # Dermoplasm
    "When ~ is turned face up, you may put a creature card with a morph ability from your hand onto the battlefield face up. If you "
    "do, return ~ to its owner's hand.": [
        triggered(
            "TurnedFaceUp(what: [This])",
            'Choose(from: [In(Hand), OwnedBy(You), Type(Creature), HasMorph], min: N(0), slot: "one")',
            'If(cond: Compare(Count(Slot("one")), Ge, N(1)), then: [Move(what: Slot("one"), to: Battlefield), '
            "Move(what: This, to: Hand)])",
        )
    ],
    # Silver Surfer, Cosmic Voyager
    "When ~ enters, exile any number of other target permanents you control. Return those cards to the battlefield under their "
    "owner's control at the beginning of the next end step. If a land enters this way, it enters tapped.": [
        triggered(
            "Moves(what: [This], to: Battlefield)",
            'Move(what: Target(0), to: Exile, slot: "gone")',
            "Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: ["
            f"Rules(rules: [Replace(would: Enter(what: [Among({GONE}), Type(Land)]), does: [Tapped])]), "
            f"Move(what: {GONE}, to: Battlefield, under: Owner)])))",
            targets="(what: [ControlledBy(You), Other], min: N(0), max: N(1000))",
        )
    ],
    # Exterminator Magmarch
    "Whenever you cast an instant or sorcery spell that targets only a single nonland permanent an opponent controls, if another "
    "opponent controls one or more nonland permanents that spell could target, choose one of those permanents. Copy that spell. The "
    "copy targets the chosen permanent.": [
        triggered(
            f"Casts(who: You, what: [{INSTANT}, TargetsOnly([In(Battlefield), {NO_LAND}, ControlledBy(Opponents)])])",
            f'Choose(from: [{ELSEWHERE}], slot: "one")',
            'Copy(what: Triggering, at: Slot("one"))',
            more=f"only_if: Exists([{ELSEWHERE}]), ",
        )
    ],
    # Sidisi, Regent of the Mire
    "{T}, Sacrifice a creature you control with mana value X other than ~: Return target creature card with mana value X plus 1 from "
    "your graveyard to the battlefield. Activate only as a sorcery.": [
        "Activated(cost: [Tap, Sacrifice(what: [Type(Creature), Other, ManaValue(Eq, X)])], sorcery_speed: true, "
        "body: (targets: [(what: [Type(Creature), In(Graveyard), OwnedBy(You), ManaValue(Eq, Sum([X, N(1)]))])], "
        "effects: [Move(what: Target(0), to: Battlefield)]))"
    ],
    # Synthesis Pod
    "{1}{U/P}, {T}, Exile a spell you control: Target opponent reveals cards from the top of their library until they reveal a card "
    "with mana value equal to 1 plus the exiled spell's mana value. Exile that card, then that player shuffles. You may cast that "
    "exiled card without paying its mana cost.": [
        'Activated(cost: [Mana("{1}{U/P}"), Tap, Exile(what: [In(Stack), Spell, ControlledBy(You)], slot: "paid")], '
        f"body: (targets: [{OPPONENT}], effects: ["
        f'Note(what: TopUntil(of: Target(0), what: [{ONE_MORE}]), slot: "all"), Reveal(what: Slot("all")), '
        f'Move(what: Those(Slot("all"), [{ONE_MORE}]), to: Exile, slot: "gone"), '
        f"Shuffle(who: Target(0)), CastFree(what: {GONE})]))"
    ],
    # Sliver Gravemother
    "Each Sliver creature card in your graveyard has encore {X}, where X is its mana value.": [
        'Static(what: [Type(Creature), Subtype("Sliver"), In(Graveyard), OwnedBy(You)], '
        "does: [Gain([Named(word: Encore, cost: [Generic(ManaValue(This))])])])"
    ],
    # Desdemona, Freedom's Edge
    "Whenever ~ attacks, target creature card in your graveyard that's an artifact or that has mana value 3 or less gains escape = "
    "plus exile two other cards from your graveyard until end of turn.": [
        triggered(
            "Attacks(what: [This])",
            "Lasting(what: Target(0), does: [Gain([Named(word: Escape, cost: [ManaCostOf(of: This), "
            "Exile(what: [In(Graveyard), OwnedBy(You), Other], count: N(2))])])])",
            targets="(what: [Type(Creature), In(Graveyard), OwnedBy(You), OneOf([Type(Artifact), ManaValue(Le, N(3))])])",
        )
    ],
    # Dawnhand Dissident
    "During your turn, you may cast creature spells from among cards you own exiled with ~ by removing three counters from among "
    "creatures you control in addition to paying their other costs.": [
        "Static(what: [This], only_if: TurnOf(You), does: [Gain([MayPlayFrom(from: Exile, "
        f"what: [Among({EXILED}), Type(Creature), {NO_LAND}, OwnedBy(You)], "
        "plus: [RemoveCounters(count: N(3), from: [Type(Creature), ControlledBy(You)], among: true)])])])"
    ],
    # Mysterious Stranger
    "When ~ enters, for each graveyard with an instant or sorcery card in it, exile target instant or sorcery card from that "
    "graveyard. If two or more cards are exiled this way, choose one of them at random and copy it. You may cast the copy without "
    "paying its mana cost.": [
        triggered(
            "Moves(what: [This], to: Battlefield)",
            'Move(what: Target(0), to: Exile, slot: "gone")',
            f"If(cond: Compare(Count({GONE}), Ge, N(2)), then: ["
            f'Choose(from: [In(Exile), Among({GONE})], random: true, slot: "one"), '
            'CopyCard(what: Slot("one"), slot: "copy"), CastFree(what: Slot("copy"))])',
            targets=f"(what: [{INSTANT}, In(Graveyard)], each: Players)",
        )
    ],
    # Fblthp, Lost on the Range
    "The top card of your library has plot =.": [
        "Static(what: [Among(Top())], does: [Gain([Named(word: Plot, cost: [ManaCostOf(of: This)])])])"
    ],
    "You may plot nonland cards from the top of your library.": [
        f"SpecialFrom(word: Plot, zone: Library, what: [{NO_LAND}])"
    ],
}


@line_rule(r"(.+)")
def word_for_word(p: Parser, m: re.Match[str]) -> list[str]:
    if m[0] not in LINES:
        raise Refused(m[0])
    return LINES[m[0]]


# ---- One instruction of a spell ----


@rule(
    r"If you cast this spell during your main phase, tap that creature and it doesn't untap during its controller's next untap step"
)
def addendum_tap(t: Text, m: re.Match[str]) -> list[str]:
    """Code of Constraint, whose creature is its only target."""
    cond = t.condition("you cast this spell during your main phase")
    if len(t.targets) != 1:
        raise Refused(m[0])
    stays = "Rules(rules: [Cant(what: UntapInStep([Among(Target(0))]))], until: AfterUntap(Controller(Target(0))))"
    return [f"If(cond: {cond}, then: [Tap(Target(0)), {stays}])"]


@rule(
    r'If \{W\} was spent to cast this spell, the creature gains "Whenever ~ deals combat damage, you gain that much life" until end of turn'
)
def white_for_life(t: Text, m: re.Match[str]) -> list[str]:
    """Flash Conscription. Damage dealt to several at once is one event."""
    if len(t.targets) != 1:
        raise Refused(m[0])
    heals = triggered(
        "Damage(source: [This], combat_only: true)",
        "GainLife(who: You, amount: TriggeringAmount)",
        more="together: true, ",
    )
    return [
        "If(cond: Compare(ManaSpent(White), Ge, N(1)), then: "
        f"[Lasting(what: Target(0), does: [Gain([{heals}])])])"
    ]


@rule(
    r"Add \{C\} for each \{S\} spent to cast this spell\. Until end of turn, you don't lose this mana as steps and phases end"
)
def as_much_snow(t: Text, m: re.Match[str]) -> list[str]:
    return [
        "AddManaOf(choices: These([Colorless]), "
        "count: SpentFrom(of: This, from: [Supertype(Snow)]), keep: EndOfTurn)"
    ]


@rule(
    r"(Target (?:player|opponent)) can't play lands this turn if \{R\} was spent to cast this spell and can't cast creature spells this turn if "
    r"\{W\} was spent to cast this spell"
)
def dark_moon(t: Text, m: re.Match[str]) -> list[str]:
    """Moonhold."""
    who = t.player(m[1])
    no_spells = f"Use(Spells(cast_by: {who}, what: [Type(Creature)]))"
    return [
        f"If(cond: Compare(ManaSpent({color}), Ge, N(1)), then: [Rules(rules: [Cant(what: {what})])])"
        for color, what in (("Red", f"PlayLands({who})"), ("White", no_spells))
    ]


@rule(r"Return X target creatures of the creature type of your choice to their owner's hand")
def of_one_kind(t: Text, m: re.Match[str]) -> list[str]:
    """They share a type then. One alone has to have one: it shares that with itself."""
    if t.targets:
        raise Refused(m[0])
    x = t.x()
    has_one = "SharesCreatureType(All([Type(Creature)]))"
    t.targets.append(
        f"(what: [Type(Creature), {has_one}], min: {x}, max: {x}, together: [ShareCreatureType])"
    )
    t.players.append(False)
    return ["Move(what: Target(0), to: Hand)"]
