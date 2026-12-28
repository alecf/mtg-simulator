"""Single cards that are seldom played, each from the whole of its line: votes and piles, what is chosen at
random or by somebody else, and choices that several abilities share."""

from __future__ import annotations

import re
from itertools import combinations

from ..parse import Parser, Refused, line_rule
from ..tucking import tuck
from ..words import COLOR_NAMES, DIES, HITS
from .lines_counters_and_attached import (
    CARDS,
    CREATURE,
    ENTERS,
    HAND,
    IT,
    MINE,
    YARD,
    activated,
    one_more,
    rules,
    some,
    triggered,
)
from .single_returned_and_counters import token
from .single_revealed_and_exiled import when

THEIRS = "ControlledBy(Opponents)"
LAND, BASIC = "Type(Land)", "Type(Land), Supertype(Basic)"
STEP = "Step(step: {0}, whose: {1})"
MY_UPKEEP, MY_END, MY_COMBAT = (STEP.format(s, "You") for s in ("Upkeep", "End", "BeginCombat"))
UPKEEP, ANY_END = STEP.format("Upkeep", "Players"), STEP.format("End", "Players")
ATTACKS = "Attacks(what: [This])"
STAY = ", until: Forever"
ANY_NUMBER = "min: N(0), max: N(1000)"
ONE, KEPT, THEM, HERS = 'Slot("one")', 'Slot("kept")', 'Slot("them")', "TriggeringPlayer"
NONE_KEPT, KEEP = 'Note(what: Each([]), slot: "kept")', one_more("kept", ONE)
THINGS = f"OneOf([Type(Artifact), {CREATURE}])"
WHILE_MINE = "until: While(Exists([This, ControlledBy(You)]))"
WHILE_TAPPED = "until: While(Exists([This, Tapped]))"
TAKE = f"Lasting(what: Target(0), does: [Control(You)], {WHILE_TAPPED})"
ON_AN_ISLAND = 'ControlledBy(All([Player, Controls([Subtype("Island")], Ge, N(1))]))'
EXILED = 'Linked("exiled")'
SEVEN = 'ChooseNumber(min: 0, max: N(7), slot: "number")'


def spell(*does: str, targets: str = "") -> str:
    return f"Spell(targets: [{targets}], effects: [{', '.join(does)}])"


def chose(slot: str, *does: tuple[str, str]) -> str:
    """What is done for each word that can have been chosen."""
    return ", ".join(when(f'Chose("{slot}", "{word}")', [then]) for word, then in does)


def modes(*options: str, more: str = "") -> str:
    return f"modes: ({more}options: [{', '.join(options)}])"


def one_of(event: str, *options: str, more: str = "") -> str:
    """A triggered ability with modes."""
    return f"Triggered(when: {event}, body: ({modes(*options, more=more)}))"


def as_enters(*does: str) -> str:
    return f"Replace(would: Enter(), does: [First([{', '.join(does)}])])"


def by_color(size: str) -> str:
    """A token of the chosen color and type."""
    return ", ".join(
        when(
            f'Chose("color", "{c}")',
            [
                f'Create(token: New(colors: [{c}], types: [Creature], chosen_type: "type", '
                f"power: {size}, toughness: {size}))"
            ],
        )
        for c in COLOR_NAMES
    )


def may(does: list[str]) -> str:
    return f"May(then: [{', '.join(does)}])"


def searched(
    zones: tuple[str, ...], what: str, *then: str, more: str = "", who: str = "You"
) -> list[str]:
    """ "Search your library and/or graveyard ... If you search your library this way, shuffle": they
    say first where they search. [CR 701.23a]"""
    out = [some for n in range(1, len(zones) + 1) for some in combinations(zones, n)]
    words = [" and ".join(z).lower() for z in out]
    they = "" if who == "You" else f"who: {who}, "
    names = ", ".join(f'"{w}"' for w in words)
    does = [f'ChooseWord({they}from: Named([{names}]), slot: "where")']
    for word, these in zip(words, out, strict=True):
        look = f"Search({they}zones: [{', '.join(these)}], "
        parts = [f"{look}{w})" for w in (what, more) if w]
        shuffled = [f"Shuffle(who: {who})"] if "Library" in these else []
        does.append(when(f'Chose("where", "{word}")', [*parts, *then, *shuffled]))
    if "Library" in zones:
        # Nobody chooses what they can't do. [CR 608.2d]
        rest = ", ".join(f'"{w}"' for w in words if "library" not in w)
        rest = f'ChooseWord({they}from: Named([{rest}]), slot: "where")'
        can = "CanSearchLibrary" if who == "You" else f"CanSearchTheirs({who})"
        does[0] = f"If(cond: {can}, then: [{does[0]}], or_else: [{rest}])"
    return does


def in_excess(what: str) -> str:
    """So many of theirs as they have more than you."""
    more = (
        f"Max([Sum([Count(All([{what}, ControlledBy(Target(0))])), "
        f"Times(-1, Count(All([{what}, {MINE}])))]), N(0)])"
    )
    return (
        f'Choose(from: [{what}, ControlledBy(Target(0))], min: {more}, max: {more}, slot: "it"), '
        f"Phase(out: {IT})"
    )


def named_token(name: str, plain: str) -> str:
    return plain.replace("New(", f'New(name: "{name}", ', 1)


MOLOID = named_token(
    "Moloid",
    token(
        1,
        1,
        "Green",
        "Minion",
        triggered(ATTACKS, "May(then: [Mill(who: You)])"),
    ),
)
SARPADIAN = {
    "white Citizen": "White",
    "blue Camarid": "Blue",
    "black Thrull": "Black",
    "red Goblin": "Red",
    "green Saproling": "Green",
}
#: The orders of three types, with the first letters of those.
ORDERS = {
    "artifacts, creatures, lands": "ACL",
    "artifacts, lands, creatures": "ALC",
    "creatures, artifacts, lands": "CAL",
    "creatures, lands, artifacts": "CLA",
    "lands, artifacts, creatures": "LAC",
    "lands, creatures, artifacts": "LCA",
}
TYPES = {"A": "Type(Artifact)", "C": CREATURE, "L": LAND}
CRASH = triggered(
    "Damage(source: [This])",
    'RollDice(sides: 6, slot: "roll")',
    when(
        'Compare(Stored("roll"), Eq, ManaValue(This))',
        ["Sacrifice(who: You, what: [This])", 'Damage(to: Target(0), amount: Stored("roll"))'],
    ),
    targets="(what: [AnyTarget])",
)


LINES: dict[str, list[str]] = {
    # Arcum's Sleigh. Without an attacking creature that it is about, "defending player" is any one of them. [CR 508.5a]
    "{2}, {T}: Target creature gains vigilance until end of turn. Activate only during combat and only if defending player controls a snow "
    "land.": [
        'Activated(cost: [Mana("{2}"), Tap], only_if: AllOf([Combat(during: true), '
        "Exists([Type(Land), Supertype(Snow), ControlledBy(All([Defending]))])]), body: (targets: [(what: [Type(Creature)])], "
        "effects: [Lasting(what: Target(0), does: [Gain([Keyword(Vigilance)])])]))"
    ],
    # Kjeldoran Guard
    "{T}: Target creature gets +1/+1 until end of turn. When that creature leaves the battlefield this turn, sacrifice ~. Activate only "
    "during combat and only if defending player controls no snow lands.": [
        "Activated(cost: [Tap], only_if: AllOf([Combat(during: true), "
        "Exists([Defending, Controls([Type(Land), Supertype(Snow)], Eq, N(0))])]), body: (targets: [(what: [Type(Creature)])], "
        "effects: [Lasting(what: Target(0), does: [Boost(power: N(1), toughness: N(1))]), "
        'Note(what: Target(0), slot: "watched"), Delayed(this_turn: true, ability: ('
        'when: Moves(what: [Among(Slot("watched"))], from: Battlefield), '
        "body: (effects: [Sacrifice(who: You, what: [This])])))]))"
    ],
    # Yare
    "Target creature defending player controls gets +3/+0 until end of turn. That creature can block up to two additional creatures this "
    "turn.": [
        "Spell(targets: [(what: [Type(Creature), ControlledBy(All([Defending]))])], effects: ["
        "Lasting(what: Target(0), does: [Boost(power: N(3))]), "
        "Rules(rules: [MoreBlocks(what: [Among(Target(0))], n: 2)])])"
    ],
    # Stensia Uprising
    "At the beginning of your end step, create a 1/1 red Human creature token. Then if you control exactly thirteen permanents, you may "
    "sacrifice ~. When you do, it deals 7 damage to any target.": [
        triggered(
            "Step(step: End, whose: You)",
            'Create(token: New(colors: [Red], types: [Creature], subtypes: ["Human"], power: N(1), toughness: N(1)))',
            when(
                "Compare(Count(All([ControlledBy(You)])), Eq, N(13))",
                [
                    "MayPay(cost: [Sacrifice(what: [This])], then: [Reflexive(body: ("
                    "targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(7))]))])"
                ],
            ),
        )
    ],
    # Wick, the Whorled Mind
    "{U}{B}{R}, Sacrifice a Snail: ~ deals damage equal to the sacrificed creature's power to each opponent. Then draw cards equal to the "
    "sacrificed creature's power.": [
        'Activated(cost: [Mana("{U}{B}{R}"), Sacrifice(what: [Subtype("Snail")], slot: "sacrificed")], body: (effects: ['
        'Damage(to: Opponents, amount: Power(PaidWith("sacrificed"))), '
        'Draw(who: You, count: Power(PaidWith("sacrificed")))]))'
    ],
    # Messenger Jays
    "When ~ enters, starting with you, each player votes for feather or quill. Put a +1/+1 counter on ~ for each feather vote and draw a "
    "card for each quill vote. For each card drawn this way, discard a card.": [
        triggered(
            ENTERS,
            'Vote(Words(["feather", "quill"]))',
            'PutCounters(kind: "+1/+1", count: Stored("feather"), on: This)',
            'Draw(who: You, count: Stored("quill"), slot: "drawn")',
            'Discard(who: You, count: Count(Slot("drawn")))',
        )
    ],
    # Myra the Magnificent
    "{X}, {T}: Exile target instant or sorcery card with mana value X from your graveyard and choose an Attraction you control that doesn't "
    "have a midway counter on it. Put a midway counter on it. For as long as that Attraction is on the battlefield, whenever you visit it, "
    "copy the exiled card. You may cast the copy without paying its mana cost.": [
        activated(
            'Mana("{X}"), Tap',
            'Move(what: Target(0), to: Exile, slot: "it")',
            f'Choose(from: [Subtype("Attraction"), {MINE}, Not(HasCounter("midway"))], slot: "fun")',
            'PutCounters(kind: "midway", on: Slot("fun"))',
            when(some('Slot("fun")'), [
                'Delayed(until: While(Exists([Among(Slot("fun"))])), ability: (when: Does(act: Visit, who: You, what: [Among(Slot("fun"))]), body: (effects: ['
                f'CopyCard(what: Those({IT}, [In(Exile)]), slot: "copy"), CastFree(what: Slot("copy"))])))']),
            targets=f"(what: [{YARD}, {CARDS}, ManaValue(Eq, X)])",
        )
    ],
    # Glorfindel, Dauntless Rescuer
    "Whenever you scry, choose one and ~ gets +1/+1 until end of turn.\n• ~ must be blocked this turn if able.\n• ~ can't be blocked by more "
    "than one creature each combat this turn.": [
        one_of(
            "Does(act: Scry, who: You)",
            *(
                f"(effects: [Lasting(what: This, does: [Boost(power: N(1), toughness: N(1))]), {rules(what)}])"
                for what in ("Must(what: BeBlocked(what: [This]))", "Cant(what: BeBlockedByMoreThan(n: 1, what: [This]))")
            ),
        )
    ],
    # The Fourteenth Doctor
    "You may have ~ enter as a copy of a Doctor card in your graveyard that was put there from your library this turn. If you do, it gains "
    "haste until end of turn.": [
        "Replace(would: Enter(), may: true, does: [First([Choose(from: ["
        f'{YARD}, Subtype("Doctor"), Happened(when: Moves(from: Library, to: Graveyard))], slot: "it"), '
        f"Change([CopyOf(of: {IT}, then: [Lasting(what: This, does: [Gain([Keyword(Haste)])])])])])])"
    ],
    # Return of the Mole Man
    "{5}{G}, Sacrifice ~: Create X 1/1 green Minion creature tokens named Moloid, where X is the number of permanent cards in your "
    'graveyard. The tokens have "Whenever this token attacks, you may mill a card." Activate only as a sorcery.': [
        activated(
            'Mana("{5}{G}"), Sacrifice(what: [This])',
            f"Create(count: Count(All([{YARD}, Not({CARDS})])), token: {MOLOID})",
            more="sorcery_speed: true, ",
        )
    ],
    # Tahngarth, First Mate
    "Whenever an opponent attacks with one or more creatures, if ~ is tapped, you may have that opponent gain control of ~ until end of "
    "combat. If you do, choose a player or planeswalker that opponent is attacking. ~ is attacking that player or planeswalker.": [
        triggered(
            "AttacksWith(who: Opponents)",
            f"May(then: [Lasting(what: This, does: [Control({HERS})], until: EndOfCombat), "
            f"Choose(from: [Among(WhomAttacked(All([Attacking, ControlledBy({HERS})]))), OneOf([Player, Type(Planeswalker)])], slot: \"it\"), "
            f"Join(what: This, combat: Attacking(whom: {IT}))])",
            more="only_if: Is(This, [Tapped]), ",
        )
    ],
    # Journey to the Lost City
    "At the beginning of your upkeep, exile the top four cards of your library, then roll a d20.\n1—9 | You may put a land card from among "
    "those cards onto the battlefield.\n10—19 | Create a 2/2 green Wolf creature token, then put a +1/+1 counter on it for each creature "
    "card among those cards.\n20 | Put all permanent cards exiled with ~ onto the battlefield, then sacrifice it.": [
        triggered(
            MY_UPKEEP,
            'Move(what: Top(count: N(4)), to: Exile, slot: "exiled")',
            'Link("exiled")',
            'RollDice(sides: 20, slot: "roll")',
            f'Table(of: Stored("roll"), rows: [(from: 1, to: 9, does: [Choose(from: [In(Exile), Among(Slot("exiled")), {LAND}], min: N(0), slot: "it"), '
            f"Move(what: {IT}, to: Battlefield)]), (from: 10, to: 19, does: [Create(token: {token(2, 2, 'Green', 'Wolf')}, slot: \"made\"), "
            f'PutCounters(kind: "+1/+1", count: Count(Those(Slot("exiled"), [In(Exile), {CREATURE}])), on: Slot("made"))]), '
            f"(from: 20, to: 20, does: [Move(what: Those({EXILED}, [In(Exile), Not({CARDS})]), to: Battlefield), Sacrifice(who: You, what: [This])])])",
        )
    ],
    # Lucius the Eternal
    "When ~ dies, exile it and choose target creature an opponent controls. When that creature leaves the battlefield, return this card from "
    "exile to the battlefield under its owner's control.": [
        triggered(
            DIES,
            'Move(what: Now(This), to: Exile, slot: "own")',
            'Note(what: Target(0), slot: "that")',
            'Delayed(next: true, ability: (when: Moves(what: [Among(Slot("that"))], from: Battlefield), body: (effects: ['
            'Move(what: Those(Slot("own"), [In(Exile)]), to: Battlefield, under: Owner)])))',
            targets=f"(what: [{CREATURE}, {THEIRS}])",
        )
    ],
    # Squall, Gunblade Duelist
    "Whenever one or more creatures attack one of your opponents, if any of those creatures have power or toughness equal to the chosen "
    "number, ~ deals damage equal to its power to defending player.": [
        triggered(
            "AttacksWith(who: Players, whom: [Opponent])",
            "Damage(to: TriggeringOther, amount: Power(This))",
            more="only_if: "
            + some('Those(Triggering, [OneOf([Power(Eq, Stored("number")), Toughness(Eq, Stored("number"))])])')
            + ", ",
        )
    ],
    # Command the Stage
    "At the beginning of each upkeep, if an opponent was dealt noncombat damage last turn, return this card from your graveyard to your "
    "hand.": [
        triggered(
            UPKEEP,
            "Move(what: This, to: Hand)",
            more="zone: Graveyard, only_if: Happened(when: Damage(source: [], to: [Opponent], combat: false), during: LastTurn), ",
        )
    ],
    # Song of Inspiration
    "Choose up to two target permanent cards in your graveyard. Roll a d20 and add the total mana value of those cards.\n1—14 | Return those "
    "cards to your hand.\n15+ | Return those cards to your hand. You gain life equal to their total mana value.": [
        spell(
            'Remember(slot: "total", value: ManaValue(Target(0)))',
            'RollDice(sides: 20, plus: Stored("total"), slot: "roll")',
            'Table(of: Stored("roll"), rows: [(from: 1, to: 14, does: [Move(what: Target(0), to: Hand)]), '
            '(from: 15, does: [Move(what: Target(0), to: Hand), GainLife(who: You, amount: Stored("total"))])])',
            targets=f"(what: [{YARD}, Not({CARDS})], min: N(0), max: N(2))",
        )
    ],
    # Secret Invasion
    "When ~ enters, exile up to one target creature other than enchanted creature until ~ leaves the battlefield. Enchanted creature becomes a "
    "copy of that creature until ~ leaves the battlefield.": [
        triggered(
            ENTERS,
            "BecomeCopy(what: Host(This), of: Target(0), until: While(Exists([This])))",
            "ExileUntilLeaves(what: Target(0), host: This)",
            targets=f"(what: [{CREATURE}, Not(Among(Host(This)))], min: N(0))",
        )
    ],
    # Melira, the Living Cure
    "If you would get one or more poison counters, instead you get one poison counter and you can't get additional poison counters this "
    "turn.": [
        'Replace(would: PutCounters(on: [Player, Among(You)], kind: "poison"), does: [Amount(N(1)), Also(['
        + rules('Cant(what: PutCountersOf(kind: "poison", on: [Player, Among(You)]))')
        + "])])"
    ],
    "Exile ~: Choose another target creature or artifact. When it's put into a graveyard this turn, return that card to the battlefield under "
    "its owner's control.": [
        activated(
            "Exile(what: [This])",
            'Note(what: Target(0), slot: "that")',
            'Delayed(this_turn: true, next: true, ability: (when: Moves(what: [Among(Slot("that"))], from: Battlefield, to: Graveyard), '
            "body: (effects: [Move(what: Now(Triggering), to: Battlefield, under: Owner)])))",
            targets=f"(what: [{THINGS}, Other])",
        )
    ],
    # The Fantastic Four
    "When ~ enter and whenever you cast a spell with power, toughness, or mana value 4, choose one that hasn't been chosen this turn.\n• "
    "Create a 0/4 colorless Wall creature token with defender.\n• ~ deal 3 damage to each opponent.\n• Put two +1/+1 counters on target "
    "creature.\n• Draw a card.": [
        one_of(
            f"AnyOf([{ENTERS}, Casts(who: You, what: [OneOf([Power(Eq, N(4)), Toughness(Eq, N(4)), ManaValue(Eq, N(4))])])])",
            f"(effects: [Create(token: {token(0, 4, '', 'Wall', 'Keyword(Defender)')})])",
            "(effects: [Damage(to: Opponents, amount: N(3))])",
            f'(targets: [(what: [{CREATURE}])], effects: [PutCounters(kind: "+1/+1", count: N(2), on: Target(0))])',
            "(effects: [Draw(who: You)])",
            more="fresh: Turn, ",
        )
    ],
    # Spider-Woman, Secret Agent
    "When ~ enters, tap target creature an opponent controls. That creature can't become untapped for as long as you control ~.": [
        triggered(
            ENTERS,
            "Tap(Target(0))",
            f"Rules(rules: [Replace(would: Untap(what: [Among(Target(0))]), does: [Do([])])], {WHILE_MINE})",
            targets=f"(what: [{CREATURE}, {THEIRS}])",
        )
    ],
    # Sphinx of the Chimes
    "Discard two nonland cards with the same name: Draw four cards.": [
        activated(
            f"Discard(what: [Not({LAND})], count: N(2), together: [SameName])", "Draw(who: You, count: N(4))"
        )
    ],
    # Cemetery Desecrator
    "When ~ enters or dies, exile another card from a graveyard. When you do, choose one —\n• Remove X counters from target permanent, where X "
    "is the mana value of the exiled card.\n• Target creature an opponent controls gets -X/-X until end of turn, where X is the mana value of "
    "the exiled card.": [
        triggered(
            f"AnyOf([{ENTERS}, {DIES}])",
            'Choose(from: [In(Graveyard), Not(Among(Now(This)))], slot: "it")',
            f'Move(what: {IT}, to: Exile, slot: "gone")',
            when(some('Slot("gone")'), [
                'Reflexive(x: ManaValue(Slot("gone")), body: ('
                + modes(
                    "(targets: [(what: [])], effects: [RemoveCounters(count: X, from: Target(0))])",
                    f"(targets: [(what: [{CREATURE}, {THEIRS}])], effects: [Lasting(what: Target(0), does: [Boost(power: Times(-1, X), toughness: Times(-1, X))])])",
                )
                + "))"]),
        )
    ],
    # Expert-Level Safe
    "{1}, {T}: You and target opponent each secretly choose 1, 2, or 3. Then those choices are revealed. If they match, sacrifice ~ and put "
    "all cards exiled with it into their owners' hands. Otherwise, exile the top card of your library face down.": [
        activated(
            'Mana("{1}"), Tap',
            'ChooseNumber(secret: true, who: Each([You, Target(0)]), min: 1, max: N(3), slot: "n")',
            when(
                'Compare(NumberOf("n", You), Eq, NumberOf("n", Target(0)))',
                [
                    f'Note(what: Those({EXILED}, [In(Exile)]), slot: "all")',
                    "Sacrifice(who: You, what: [This])",
                    'Move(what: Slot("all"), to: Hand)',
                ],
                ['Move(what: Top(), to: Exile, face_down: (), slot: "it")'],
            ),
            targets="(what: [Opponent])",
        )
    ],
    # Alhammarret, High Arbiter
    "As ~ enters, each opponent reveals their hand. You choose the name of a nonland card revealed this way.": [
        as_enters(
            "Reveal(what: All([In(Hand), OwnedBy(Opponents)]))",
            f'Choose(from: [In(Hand), OwnedBy(Opponents), Not({LAND})], slot: "card")',
            # The name stays, wherever the card goes.
            'ChooseWord(from: CardNames([NameOf(Slot("card"))]), slot: "name")',
            'Link("card"), Link("name")',
        )
    ],
    # Necrotic Plague
    "When enchanted creature dies, its controller chooses target creature one of their opponents controls. Return this card from its owner's "
    "graveyard to the battlefield attached to that creature.": [
        triggered(
            "Moves(what: [Among(Host(This))], from: Battlefield, to: Graveyard)",
            "Move(what: Now(This), to: Battlefield, attached: Target(0))",
            targets=f"(what: [{CREATURE}, ControlledBy(OpponentsOf(Controller(Triggering)))], by: Controller(Triggering))",
        )
    ],
    # Infectious Rage
    "When enchanted creature dies, choose a creature at random ~ can enchant. Return this card to the battlefield attached to that "
    "creature.": [
        triggered(
            "Moves(what: [Among(Host(This))], from: Battlefield, to: Graveyard)",
            f'Choose(from: [{CREATURE}, HostFor(Now(This))], random: true, slot: "it")',
            f"Move(what: Now(This), to: Battlefield, attached: {IT})",
        )
    ],
    # Kurkesh, Onakke Ancient
    "Whenever you activate an ability of an artifact, if it isn't a mana ability, you may pay {R}. If you do, copy that ability. You may "
    "choose new targets for the copy.": [
        triggered(
            "Activates(who: You, what: [In(Battlefield), Type(Artifact)])",
            'MayPay(cost: [Mana("{R}")], then: [Copy(what: TriggeringOther, new_targets: true)])',
        )
    ],
    # Captain Rex Nebula
    "At the beginning of combat on your turn, choose target nonland permanent you control. Until end of turn, it becomes a Vehicle artifact "
    'with base power and toughness each equal to its mana value, and it gains crew 2 and "Crash Land — Whenever ~ deals damage, roll a '
    "six-sided die. If the result is equal to ~'s mana value, sacrifice ~, then it deals that much damage to any target.\"": [
        triggered(
            MY_COMBAT,
            'Lasting(what: Target(0), does: [CardTypes(types: [Artifact]), Subtypes(types: ["Vehicle"]), '
            f"Base(power: ManaValue(Target(0)), toughness: ManaValue(Target(0))), Gain([Named(word: Crew, n: N(2)), {CRASH}])])",
            targets=f"(what: [Not({LAND}), {MINE}])",
        )
    ],
    # Archangel of Strife
    "Creatures controlled by players who chose war get +3/+0.": [
        f'Static(what: [{CREATURE}, ControlledBy(Linked("war"))], does: [Boost(power: N(3))])'
    ],
    "Creatures controlled by players who chose peace get +0/+3.": [
        f'Static(what: [{CREATURE}, ControlledBy(Linked("peace"))], does: [Boost(toughness: N(3))])'
    ],
    # Cmdr. Troi, Outgoing Empath
    "{T}: Target opponent whose turn it is may cast a spell from their hand without paying its mana cost. If they do, you copy that spell. "
    "You may choose new targets for the copy. If they don't, you draw a card.": [
        activated(
            "Tap",
            'CastFree(who: Target(0), what: All([In(Hand), OwnedBy(Target(0))]), slot: "cast")',
            when(some('Slot("cast")'), ['Copy(what: Slot("cast"), new_targets: true)'], ["Draw(who: You)"]),
            targets="(what: [Opponent, ActivePlayer])",
        )
    ],
    # Immard, the Stormcleaver
    "Whenever ~ enters or attacks, put a charge counter on it or remove one from it. When you remove a counter this way, choose one —\n• ~ "
    "deals 4 damage to any target.\n• ~ gains lifelink and indestructible until end of turn.": [
        triggered(
            f"AnyOf([{ENTERS}, {ATTACKS}])",
            when(
                'Is(This, [HasCounter("charge")])',
                ['ChooseWord(from: Named(["put", "remove"]), slot: "way")'],
            ),
            when(
                'Chose("way", "remove")',
                [
                    'RemoveCounters(kind: "charge", count: N(1), from: This)',
                    "Reflexive(body: ("
                    + modes(
                        "(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(4))])",
                        "(effects: [Lasting(what: This, does: [Gain([Keyword(Lifelink), Keyword(Indestructible)])])])",
                    )
                    + "))",
                ],
                ['PutCounters(kind: "charge", on: This)'],
            ),
        )
    ],
    # Kotose, the Silent Spider
    "When ~ enters, exile target card other than a basic land card from an opponent's graveyard. Search that player's graveyard, hand, and "
    "library for any number of cards with the same name as that card and exile them. Then that player shuffles. For as long as you control "
    "~, you may play one of the exiled cards, and you may spend mana as though it were mana of any color to cast it.": [
        triggered(
            ENTERS,
            'Note(what: Owner(Target(0)), slot: "they")',
            'Move(what: Target(0), to: Exile, slot: "first")',
            'Search(of: Slot("they"), zones: [Library, Graveyard, Hand], what: [NameOf(Target(0))], max: N(999), up_to: true, slot: "more")',
            'Move(what: Slot("more"), to: Exile, slot: "rest")',
            'Shuffle(who: Slot("they"))',
            'Note(what: Each([Slot("first"), Slot("rest")]), slot: "all")',
            'Rules(rules: [MayPlay(what: Slot("all"), most: 1), AnyMana(of: Some(Spells(cast_by: Some(You), what: [Among(Now(Slot("all")))])), '
            f"colors_only: true)], {WHILE_MINE})",
            targets=f"(what: [In(Graveyard), OwnedBy(Opponents), Not(AllOf([{BASIC}]))])",
        )
    ],
    # Sungold Sentinel
    "{1}{W}: Choose a color. ~ gains hexproof from that color until end of turn and can't be blocked by creatures of that color this turn. "
    "Activate only if you control three or more creatures with different powers.": [
        activated(
            'Mana("{1}{W}")',
            'ChooseWord(from: Any(Color), slot: "color")',
            'Lasting(what: This, does: [Gain([Named(word: HexproofFrom, what: [Chosen("color")])])])',
            rules(f'Cant(what: Block(what: [{CREATURE}, Chosen("color")], whom: [This]))'),
            more=f"only_if: Compare(Different(Power, All([{CREATURE}, {MINE}])), Ge, N(3)), ",
        )
    ],
    # Sea Gate Stormcaller
    "When ~ enters, copy the next instant or sorcery spell with mana value 2 or less you cast this turn when you cast it. If ~ was kicked, copy "
    "that spell twice instead. You may choose new targets for the copies.": [
        triggered(
            ENTERS,
            'Remember(slot: "n", value: If(Paid("Kicker"), N(2), N(1)))',
            f"Delayed(this_turn: true, next: true, ability: (when: Casts(who: You, what: [{CARDS}, ManaValue(Le, N(2))]), body: (effects: ["
            'Copy(what: Triggering, count: Stored("n"), new_targets: true)])))',
        )
    ],
    # Tenth District Hero
    "{2}{W}, Collect evidence 4: If ~ is a Detective, it becomes a legendary creature named Mileva, the Stalwart, it has base power and "
    'toughness 5/5, and it gains "Other creatures you control have indestructible."': [
        activated(
            'Mana("{2}{W}"), CollectEvidence(N(4))',
            when('Is(This, [Subtype("Detective")])', [
                'Lasting(what: This, does: [Supertypes(add: [Legendary]), Name("Mileva, the Stalwart"), Base(power: N(5), toughness: N(5)), '
                f"Gain([Static(what: [{CREATURE}, Other, {MINE}], does: [Gain([Keyword(Indestructible)])])])]{STAY})"]),
        )
    ],
    # Dathon, His Heart Open
    "Whenever you cast an enchantment spell, draw a card. If it's a Saga spell, ~ deals 2 damage to each opponent.": [
        triggered(
            "Casts(who: You, what: [Type(Enchantment)])",
            "Draw(who: You)",
            when('Is(Triggering, [Subtype("Saga")])', ["Damage(to: Opponents, amount: N(2))"]),
        )
    ],
    # Pavel Chekov, First Posting
    "If you would draw a card, you may instead choose land or nonland and reveal cards from the top of your library until you reveal a card of "
    "the chosen kind. Put that card into your hand and put all other cards revealed this way on the bottom of your library in a random "
    "order.": [
        'Replace(would: Draw(who: You), may: true, does: [Do([ChooseWord(from: Named(["land", "nonland"]), slot: "kind"), '
        + chose(
            "kind",
            *(
                (word, f'Note(what: TopUntil(what: [{what}]), slot: "all"), Note(what: Those(Slot("all"), [{what}]), slot: "it")')
                for word, what in (("land", LAND), ("nonland", f"Not({LAND})"))
            ),
        )
        + (f', Reveal(what: Slot("all")), Move(what: {IT}, to: Hand), ' + tuck(f'Those(Slot("all"), [Not(Among({IT}))])', "on the bottom of your library in a random order") + '])])')
    ],
    # Verazol, the Split Current
    "Whenever you cast a kicked spell, you may remove two +1/+1 counters from ~. If you do, copy that spell. You may choose new targets for "
    "the copy.": [
        triggered(
            'Casts(who: You, what: [PaidFor("Kicker")])',
            'MayPay(cost: [RemoveCounters(kinds: ["+1/+1"], count: N(2))], then: [Copy(what: Triggering, new_targets: true)])',
        )
    ],
    # Coralhelm Chronicler
    "Whenever you cast a kicked spell, draw a card, then discard a card.": [
        triggered('Casts(who: You, what: [PaidFor("Kicker")])', "Draw(who: You)", "Discard(who: You)")
    ],
    # Bloodbraid Marauder
    "This spell has cascade as long as there are four or more card types among cards in your graveyard.": [
        f"Static(what: [This, In(Stack)], zone: Stack, only_if: Compare(TypesAmong(All([{YARD}])), Ge, N(4)), does: [Gain([Keyword(Cascade)])])"
    ],
    # Chief Montgomery Scott
    "{6}, {T}: You may put a creature or Spacecraft card from your hand onto the battlefield. It enters with X additional +1/+1 counters on it "
    "if it's a creature and X additional charge counters on it if it's a Spacecraft, where X is the number of differently named lands you "
    "control.": [
        activated(
            'Mana("{6}"), Tap',
            f'Choose(from: [{HAND}, OneOf([{CREATURE}, Subtype("Spacecraft")])], min: N(0), slot: "it")',
            f'Remember(slot: "x", value: DifferentNames(All([{LAND}, {MINE}])))',
            f'Rules(rules: [Replace(would: Enter(what: [Among({IT}), {CREATURE}]), does: [Counters(kind: "+1/+1", count: Stored("x"))]), '
            f'Replace(would: Enter(what: [Among({IT}), Subtype("Spacecraft")]), does: [Counters(kind: "charge", count: Stored("x"))])])',
            f"Move(what: {IT}, to: Battlefield)",
        )
    ],
    # Suncleanser
    "When ~ enters, choose one —\n• Remove all counters from target creature. It can't have counters put on it for as long as ~ remains on the "
    "battlefield.\n• Target opponent loses all counters. That player can't get counters for as long as ~ remains on the battlefield.": [
        one_of(
            ENTERS,
            *(
                f"(targets: [(what: [{what}])], effects: [RemoveCounters(from: Target(0)), "
                f"Rules(rules: [Cant(what: PutCounters([{who}Among(Target(0))]))], until: While(Exists([This])))])"
                for what, who in ((CREATURE, ""), ("Opponent", "Player, "))
            ),
        )
    ],
    # Mikey & Mona, Mutant Sitters
    "When ~ enter, choose one or both. Each mode must target a different player.\n• Target player chooses a creature they control and puts two "
    "+1/+1 counters on it.\n• Target player returns a creature or land card from their graveyard to their hand.": [
        one_of(
            ENTERS,
            f'(targets: [(what: [Player])], effects: [Choose(who: Target(0), from: [{CREATURE}, ControlledBy(Target(0))], slot: "it"), '
            f'PutCounters(kind: "+1/+1", count: N(2), on: {IT})])',
            f'(targets: [(what: [Player])], effects: [Choose(who: Target(0), from: [In(Graveyard), OwnedBy(Target(0)), OneOf([{CREATURE}, {LAND}])], slot: "it"), '
            f"Move(what: {IT}, to: Hand)])",
            more="min: 1, max: 2, other_players: true, ",
        )
    ],
    # Casey & Raph, Hotheads
    "When ~ enter, choose one or both. Each mode must target a different player.\n• Target player exiles the top card of their library. Until "
    "that player's next end step, they may play that card without paying its mana cost.\n• Target player creates two Treasure tokens.": [
        one_of(
            ENTERS,
            '(targets: [(what: [Player])], effects: [Move(what: Top(of: Target(0)), to: Exile, slot: "it"), '
            f"Rules(who: Target(0), rules: [MayPlay(what: {IT}, paying: Some([]))], until: NextStepOf(End, Target(0)))])",
            "(targets: [(what: [Player])], effects: [Create(who: Target(0), count: N(2), token: Named(Treasure))])",
            more="min: 1, max: 2, other_players: true, ",
        )
    ],
    # Mangara's Tome
    "When ~ enters, search your library for five cards, exile them in a face-down pile, and shuffle that pile. Then shuffle your library.": [
        triggered(
            ENTERS,
            'Search(max: N(5), slot: "it")',
            'Did(act: Pile, who: You)',
            f'Move(what: {IT}, to: Exile, random: true, face_down: (), slot: "pile")',
            'Link("pile")',
            "Shuffle()",
        )
    ],
    # Nobody knows the order of a shuffled pile: the top card is any of them.
    "{2}: The next time you would draw a card this turn, instead put the top card of the exiled pile into its owner's hand.": [
        activated(
            'Mana("{2}")',
            rules(
                'Replace(would: Draw(who: You), next: Time, does: [Do([Choose(from: [In(Exile), Among(Linked("pile"))], random: true, slot: "it"), '
                f"Move(what: {IT}, to: Hand)])])"
            ),
        )
    ],
    # Tyrannical Pitlord
    "The chosen creature gets +3/+3 and has flying.": [
        'Static(what: [Among(Linked("creature"))], does: [Boost(power: N(3), toughness: N(3)), Gain([Keyword(Flying)])])'
    ],
    "When ~ leaves the battlefield, sacrifice the chosen creature.": [
        triggered("Moves(what: [This], from: Battlefield)", 'Sacrifice(who: You, what: [Among(Linked("creature"))])')
    ],
    # World Queller
    "At the beginning of your upkeep, you may choose a card type. If you do, each player sacrifices a permanent of their choice of that "
    "type.": [
        triggered(
            MY_UPKEEP,
            'May(then: [ChooseWord(from: Any(CardType), slot: "type"), Sacrifice(who: Players, what: [Chosen("type")])])',
        )
    ],
    # Seasinger
    "{T}: Gain control of target creature whose controller controls an Island for as long as you control ~ and ~ remains tapped.": [
        activated(
            "Tap",
            "Lasting(what: Target(0), does: [Control(You)], until: While(Exists([This, Tapped, ControlledBy(You)])))",
            targets=f"(what: [{CREATURE}, {ON_AN_ISLAND}])",
        )
    ],
    # Callous Oppressor
    "{T}: Gain control of target creature that isn't of the chosen type for as long as ~ remains tapped.": [
        activated("Tap", TAKE, targets=f'(what: [{CREATURE}, Not(Chosen("type"))])')
    ],
    # Old Man of the Sea
    "{T}: Gain control of target creature with power less than or equal to ~'s power for as long as ~ remains tapped and that creature's power "
    "remains less than or equal to ~'s power.": [
        activated(
            "Tap",
            "Lasting(what: Target(0), does: [Control(You)], until: While(AllOf([Exists([This, Tapped]), "
            'Compare(Power(Slot("#those")), Le, Power(This))])))',
            targets=f"(what: [{CREATURE}, Power(Le, Power(This))])",
        )
    ],
    # Disciple of Caelus Nin
    "When ~ enters, starting with you, each player chooses up to five permanents they control. All permanents other than ~ that weren't chosen "
    "this way phase out.": [
        triggered(
            ENTERS,
            f'Choose(from: [{MINE}], min: N(0), max: N(5), slot: "kept")',
            f'ForEach(what: Opponents, after_you: true, slot: "them", do: [Choose(who: {THEM}, from: [ControlledBy({THEM})], '
            f'min: N(0), max: N(5), slot: "one"), {KEEP}])',
            f"Phase(out: All([Other, Not(Among({KEPT}))]))",
        )
    ],
    "Permanents can't phase in.": ["Cant(what: PhaseIn([]))"],
    # Elkin Lair
    "At the beginning of each player's upkeep, that player exiles a card at random from their hand. The player may play that card this turn. At "
    "the beginning of the next end step, if the player hasn't played the card, they put it into their graveyard.": [
        triggered(
            UPKEEP,
            f'Choose(from: [In(Hand), OwnedBy({HERS})], random: true, slot: "card")',
            'Move(what: Slot("card"), to: Exile, slot: "it")',
            f"Rules(who: {HERS}, rules: [MayPlay(what: {IT})])",
            f"Delayed(next: true, ability: (when: {ANY_END}, body: (effects: [Move(what: Those({IT}, [In(Exile)]), to: Graveyard)])))",
        )
    ],
    # Sarpadian Empires, Vol. VII
    "As ~ enters, choose white Citizen, blue Camarid, black Thrull, red Goblin, or green Saproling.": [
        as_enters(
            f"ChooseWord(from: Named([{', '.join(f'"{w}"' for w in SARPADIAN)}]), slot: \"kind\")", 'Link("kind")'
        )
    ],
    "{3}, {T}: Create a 1/1 creature token of the chosen color and type.": [
        activated(
            'Mana("{3}"), Tap',
            chose("kind", *((w, f"Create(token: {token(1, 1, c, w.split()[1])})") for w, c in SARPADIAN.items())),
        )
    ],
    # Jester's Scepter
    "{2}, {T}, Put a card exiled with ~ into its owner's graveyard: Counter target spell if it has the same name as that card.": [
        activated(
            f'Mana("{{2}}"), Tap, PutInGraveyard(what: [In(Exile), Among({EXILED})], slot: "paid")',
            when('Is(Target(0), [NameOf(Now(PaidWith("paid")))])', ["Counter(Target(0))"]),
            targets="(what: [In(Stack), Spell])",
        )
    ],
    # Meletis Charlatan
    "{2}{U}, {T}: The controller of target instant or sorcery spell copies it. That player may choose new targets for the copy.": [
        activated(
            'Mana("{2}{U}"), Tap',
            "Copy(who: Controller(Target(0)), what: Target(0), new_targets: true)",
            targets=f"(what: [In(Stack), Spell, {CARDS}])",
        )
    ],
    # Capricious Efreet
    "At the beginning of your upkeep, choose target nonland permanent you control and up to two target nonland permanents you don't control. "
    "Destroy one of them at random.": [
        triggered(
            MY_UPKEEP,
            'Choose(from: [Among(Each([Target(0), Target(1)]))], random: true, slot: "it")',
            f"Destroy({IT})",
            targets=f"(what: [Not({LAND}), {MINE}]), (what: [Not({LAND}), Not({MINE})], min: N(0), max: N(2))",
        )
    ],
    # Festering Newt
    "When ~ dies, target creature an opponent controls gets -1/-1 until end of turn. That creature gets -4/-4 instead if you control a creature "
    "named Bogbrew Witch.": [
        triggered(
            DIES,
            when(
                f'Exists([{CREATURE}, Named("Bogbrew Witch"), {MINE}])',
                *(
                    [f"Lasting(what: Target(0), does: [Boost(power: N({n}), toughness: N({n}))])"]
                    for n in (-4, -1)
                ),
            ),
            targets=f"(what: [{CREATURE}, {THEIRS}])",
        )
    ],
    # Fight with Fire
    "~ deals 5 damage to target creature. If this spell was kicked, it deals 10 damage divided as you choose among any number of targets "
    "instead.": [
        spell(
            when(
                'Paid("Kicker")',
                ["Damage(to: Target(1), amount: Divided)"],
                ["Damage(to: Target(0), amount: N(5))"],
            ),
            targets=f'(what: [{CREATURE}], min: If(Paid("Kicker"), N(0), N(1)), max: If(Paid("Kicker"), N(0), N(1))), '
            '(what: [AnyTarget], min: N(0), max: If(Paid("Kicker"), N(10), N(0)), divide: N(10))',
        )
    ],
    # Speedball, New Warrior
    "Whenever a player casts a spell that targets ~, ~ gets +2/+2 until end of turn. You may choose new targets for that spell.": [
        triggered(
            "Casts(who: Players, what: [Targets([This])])",
            "Lasting(what: This, does: [Boost(power: N(2), toughness: N(2))])",
            "ChangeTargets(what: Triggering, how: New)",
        )
    ],
    # Pollen Remedy
    "Prevent the next 3 damage that would be dealt this turn to any number of targets, divided as you choose. If this spell was kicked, prevent "
    "the next 6 damage this way instead.": [
        spell(
            f"Rules(each: Target(0), rules: [Replace(would: Damage(to: [Among({IT})]), next: Damage(Divided), does: [Prevent(None)])])",
            targets='(what: [AnyTarget], min: N(0), max: If(Paid("Kicker"), N(6), N(3)), divide: If(Paid("Kicker"), N(6), N(3)))',
        )
    ],
    # Celestial Regulator
    "When ~ enters, choose target creature you don't control and tap it. If you control a creature with a counter on it, the chosen creature "
    "doesn't untap during its controller's next untap step.": [
        triggered(
            ENTERS,
            "Tap(Target(0))",
            when(
                f"Exists([{CREATURE}, {MINE}, HasCounter(None)])",
                ["Rules(rules: [Cant(what: UntapInStep([Among(Target(0))]))], until: AfterUntap(Controller(Target(0))))"],
            ),
            targets=f"(what: [{CREATURE}, Not({MINE})])",
        )
    ],
    # Loathsome Troll
    "{3}{G}: Roll a d20. Activate only if this card is in your graveyard.\n1—9 | Put this card on top of your library.\n10—19 | Return this card "
    "to your hand.\n20 | Return this card to the battlefield tapped.": [
        activated(
            'Mana("{3}{G}")',
            'RollDice(sides: 20, slot: "roll")',
            'Table(of: Stored("roll"), rows: [(from: 1, to: 9, does: [' + tuck('This', "on top of your library") + ']), '
            "(from: 10, to: 19, does: [Move(what: This, to: Hand)]), (from: 20, to: 20, does: [Move(what: This, to: Battlefield, tapped: true)])])",
            more="zone: Graveyard, ",
        )
    ],
    # Darigaaz, the Igniter
    "Whenever ~ deals combat damage to a player, you may pay {2}{R}. If you do, choose a color, then that player reveals their hand and ~ deals "
    "damage to the player equal to the number of cards of that color revealed this way.": [
        triggered(
            HITS,
            'MayPay(cost: [Mana("{2}{R}")], then: [ChooseWord(from: Any(Color), slot: "color"), '
            "Reveal(what: All([In(Hand), OwnedBy(TriggeringOther)])), "
            'Damage(to: TriggeringOther, amount: Count(All([In(Hand), OwnedBy(TriggeringOther), Chosen("color")])))])',
        )
    ],
    # Molten Sentry
    "As ~ enters, flip a coin. If the coin comes up heads, ~ enters as a 5/2 creature with haste. If it comes up tails, ~ enters as a 2/5 creature "
    "with defender.": [
        as_enters(
            'FlipCoin(uncalled: true, slot: "heads")',
            when(
                'Compare(Stored("heads"), Ge, N(1))',
                *(
                    [f"Change([Being([Base(power: N({p}), toughness: N({t})), Gain([Keyword({k})])])])"]
                    for p, t, k in ((5, 2, "Haste"), (2, 5, "Defender"))
                ),
            ),
        )
    ],
    # Riptide Replicator
    "{4}, {T}: Create an X/X creature token of the chosen color and type, where X is the number of charge counters on ~.": [
        activated('Mana("{4}"), Tap', by_color('Counters("charge", This)'))
    ],
    # Volrath's Laboratory
    "{5}, {T}: Create a 2/2 creature token of the chosen color and type.": [
        activated('Mana("{5}"), Tap', by_color("N(2)"))
    ],
    # Aladdin's Lamp
    "{X}, {T}: The next time you would draw a card this turn, instead look at the top X cards of your library, put all but one of them on the "
    "bottom of your library in a random order, then draw a card. X can't be 0.": [
        activated(
            'Mana("{X}"), XIs(Ge, N(1)), Tap',
            'Remember(slot: "x", value: X)',
            rules(
                'Replace(would: Draw(who: You), next: Time, does: [Do([Note(what: Top(count: Stored("x")), slot: "all"), Reveal(what: Slot("all"), to: You), '
                'Choose(from: [In(Library), Among(Slot("all"))], slot: "it"), '
                + tuck(f'Those(Slot("all"), [Not(Among({IT}))])', "on the bottom of your library in a random order") + ', Draw(who: You)])])'
            ),
        )
    ],
    # Phyrexian Splicer
    "{2}, {T}, Choose flying, first strike, trample, or shadow: Until end of turn, target creature with the chosen ability loses it and another "
    "target creature gains it.": [
        # What is chosen as it is activated is like a mode.
        'Activated(cost: [Mana("{2}"), Tap], body: ('
        + modes(
            *(
                f"(targets: [(what: [{CREATURE}, Has({k})]), (what: [{CREATURE}, Not(Among(Target(0)))])], effects: ["
                f"Lasting(what: Target(0), does: [Lose([{k}])]), Lasting(what: Target(1), does: [Gain([Keyword({k})])])])"
                for k in ("Flying", "FirstStrike", "Trample", "Shadow")
            )
        )
        + "))"
    ],
    # Equipoise
    "At the beginning of your upkeep, for each land target player controls in excess of the number you control, choose a land that player "
    "controls, then the chosen permanents phase out. Repeat this process for artifacts and creatures.": [
        triggered(
            MY_UPKEEP,
            *(in_excess(what) for what in (LAND, "Type(Artifact)", CREATURE)),
            targets="(what: [Player])",
        )
    ],
    # Clay Champion
    "~ enters with three +1/+1 counters on it for each {G}{G} spent to cast it.": [
        'Replace(would: Enter(), does: [Counters(kind: "+1/+1", count: Times(3, Half(of: ManaSpent(Green))))])'
    ],
    "When ~ enters, choose up to two other target creatures you control. For each {W}{W} spent to cast ~, put a +1/+1 counter on each of "
    "them.": [
        triggered(
            ENTERS,
            'PutCounters(kind: "+1/+1", count: Half(of: ManaSpent(White)), on: Target(0))',
            targets=f"(what: [{CREATURE}, Other, {MINE}], min: N(0), max: N(2))",
        )
    ],
    # Grimoire Thief
    "{U}, Sacrifice ~: Turn all cards exiled with ~ face up. Counter all spells with those names.": [
        activated(
            'Mana("{U}"), Sacrifice(what: [This])',
            f'Move(what: Those({EXILED}, [In(Exile)]), to: Exile, slot: "open")',
            'Counter(All([In(Stack), Spell, NameOf(Slot("open"))]))',
        )
    ],
    # Teferi's Realm
    "At the beginning of each player's upkeep, that player chooses artifact, creature, land, or non-Aura enchantment. All nontoken permanents "
    "of that type phase out.": [
        triggered(
            UPKEEP,
            f'ChooseWord(who: {HERS}, from: Named(["artifact", "creature", "land", "non-Aura enchantment"]), slot: "type")',
            chose(
                "type",
                *(
                    (w, f"Phase(out: All([{what}, Not(Token)]))")
                    for w, what in (
                        ("artifact", "Type(Artifact)"),
                        ("creature", CREATURE),
                        ("land", LAND),
                        ("non-Aura enchantment", 'Type(Enchantment), Not(Subtype("Aura"))'),
                    )
                ),
            ),
        )
    ],
    # Tuvok, Chief Tactical Officer
    "When ~ enters during the declare attackers step, choose up to two target attacking creatures. For each of them, you may reselect which "
    "player or permanent that creature is attacking.": [
        triggered(
            ENTERS,
            f'ForEach(what: Target(0), slot: "one", do: [May(then: [Reselect(what: {ONE})])])',
            targets=f"(what: [{CREATURE}, Attacking], min: N(0), max: N(2))",
            more="provided: During(DeclareAttackers), ",
        )
    ],
    # Gnostro, Voice of the Crags
    "{T}: Choose one. X is the number of spells you've cast this turn.\n• Scry X.\n• ~ deals X damage to target creature.\n• You gain X life.": [
        "Activated(cost: [Tap], body: ("
        + modes(
            "(effects: [Act(act: Scry, count: HowOften(when: Casts(who: You)))])",
            f"(targets: [(what: [{CREATURE}])], effects: [Damage(to: Target(0), amount: HowOften(when: Casts(who: You)))])",
            "(effects: [GainLife(who: You, amount: HowOften(when: Casts(who: You)))])",
        )
        + "))"
    ],
    # Thought Prison
    "When ~ enters, you may have target player reveal their hand. If you do, choose a nonland card from it and exile that card.": [
        triggered(
            ENTERS,
            "May(then: [Reveal(what: All([In(Hand), OwnedBy(Target(0))])), "
            f'Choose(from: [In(Hand), OwnedBy(Target(0)), Not({LAND})], slot: "it"), Move(what: {IT}, to: Exile, slot: "exiled"), Link("exiled")])',
            targets="(what: [Player])",
        )
    ],
    "Whenever a player casts a spell that shares a color or mana value with the exiled card, ~ deals 2 damage to that player.": [
        triggered(
            f"Casts(who: Players, what: [OneOf([SharesColor({EXILED}), ManaValue(Eq, ManaValue({EXILED}))])])",
            f"Damage(to: {HERS}, amount: N(2))",
            more=f"provided: {some(EXILED)}, ",
        )
    ],
    # Giant Oyster
    "{T}: For as long as ~ remains tapped, target tapped creature doesn't untap during its controller's untap step, and at the beginning of "
    "each of your draw steps, put a -1/-1 counter on that creature. When ~ leaves the battlefield or becomes untapped, remove all -1/-1 "
    "counters from the creature.": [
        activated(
            "Tap",
            'Note(what: Target(0), slot: "that")',
            # It has stopped before it began, if it is untapped by then. [CR 611.2b]
            when(
                "Exists([This, Tapped])",
                [
                    f'Rules(rules: [Cant(what: UntapInStep([Among(Slot("that"))]))], {WHILE_TAPPED})',
                    f"Delayed({WHILE_TAPPED}, ability: (when: {STEP.format('Draw', 'You')}, body: (effects: ["
                    'PutCounters(kind: "-1/-1", on: Slot("that"))])))',
                    "Delayed(next: true, ability: (when: AnyOf([Moves(what: [This], from: Battlefield), Untapped(what: [This])]), body: (effects: ["
                    'RemoveCounters(kind: "-1/-1", from: Slot("that"))])))',
                ],
            ),
            targets=f"(what: [{CREATURE}, Tapped])",
        )
    ],
    # Enormous Energy Blade
    "Whenever ~ becomes attached to a creature, tap that creature.": [
        triggered(f"Attached(what: [This], to: [{CREATURE}])", "Tap(TriggeringOther)")
    ],
    # Brothers Yamazaki
    'If there are exactly two permanents named ~ on the battlefield, the "legend rule" doesn\'t apply to them.': [
        'Cant(what: LegendRule([Named("Brothers Yamazaki")]), only_if: Compare(Count(All([Named("Brothers Yamazaki")])), Eq, N(2)))'
    ],
    # Agency Outfitter
    "When ~ enters, you may search your graveyard, hand and/or library for a card named Magnifying Glass and/or a card named Thinking Cap and "
    "put them onto the battlefield. If you search your library this way, shuffle.": [
        triggered(
            ENTERS,
            may(
                searched(
                    ("Graveyard", "Hand", "Library"),
                    'what: [Named("Magnifying Glass")], slot: "one"',
                    'Move(what: Each([Slot("one"), Slot("two")]), to: Battlefield)',
                    more='again: true, what: [Named("Thinking Cap")], slot: "two"',
                )
            ),
        )
    ],
    # Ajani's Aid
    "When ~ enters, you may search your library and/or graveyard for a card named Ajani, Valiant Protector, reveal it, and put it into your hand. "
    "If you search your library this way, shuffle.": [
        triggered(
            ENTERS,
            may(
                searched(
                    ("Library", "Graveyard"),
                    'what: [Named("Ajani, Valiant Protector")], reveal: true, slot: "it"',
                    f"Move(what: {IT}, to: Hand)",
                )
            ),
        )
    ],
    "Sacrifice ~: Prevent all combat damage a creature of your choice would deal this turn.": [
        activated(
            "Sacrifice(what: [This])",
            f'Choose(from: [{CREATURE}], slot: "it")',
            rules(f"Replace(would: Damage(by: [Among({IT})], combat: true), does: [Prevent(None)])"),
        )
    ],
    # Samite Elder
    "{T}: Choose target permanent you control. Creatures you control gain protection from each of that permanent's colors until end of turn.": [
        activated(
            "Tap",
            f'Note(what: All([{CREATURE}, {MINE}]), slot: "all")',
            *(
                when(
                    f"Is(Target(0), [Color({c})])",
                    [f'Lasting(what: Slot("all"), does: [Gain([Named(word: Protection, what: [Color({c})])])])'],
                )
                for c in COLOR_NAMES
            ),
            targets=f"(what: [{MINE}])",
        )
    ],
    # Stadium Vendors
    "When ~ enters, choose a player. That player adds two mana of any one color they choose.": [
        triggered(
            ENTERS,
            'Choose(from: [Player], slot: "they")',
            'AddManaOf(who: Slot("they"), choices: AnyColor, count: N(2), same: true)',
        )
    ],
    # Atalya, Samite Master
    "{X}, {T}: Choose one —\n• Prevent the next X damage that would be dealt to target creature this turn. Spend only white mana on X.\n• You gain "
    "X life. Spend only white mana on X.": [
        "XOnly(White)",
        'Activated(cost: [Mana("{X}"), Tap], body: ('
        + modes(
            f"(targets: [(what: [{CREATURE}])], effects: [{rules('Replace(would: Damage(to: [Among(Target(0))]), next: Damage(X), does: [Prevent(None)])')}])",
            "(effects: [GainLife(who: You, amount: X)])",
        )
        + "))",
    ],
    # Canal Courier
    "Whenever ~ and another creature attack different players, ~ can't be blocked this combat.": [
        triggered(
            ATTACKS,
            rules("Cant(what: Block(whom: [This]))", more=", until: EndOfCombat"),
            more="provided: AllOf([Is(WhomAttacked(This), [Player]), "
            + some("Those(WhomAttacked(All([Attacking, Other])), [Player, Not(Among(WhomAttacked(This)))])")
            + "]), ",
        )
    ],
    # Amplifire
    "At the beginning of your upkeep, reveal cards from the top of your library until you reveal a creature card. Until your next turn, ~'s base "
    "power becomes twice that card's power and its base toughness becomes twice that card's toughness. Put the revealed cards on the bottom "
    "of your library in a random order.": [
        triggered(
            MY_UPKEEP,
            f'Note(what: TopUntil(what: [{CREATURE}]), slot: "all")',
            'Reveal(what: Slot("all"))',
            f'Note(what: Those(Slot("all"), [{CREATURE}]), slot: "it")',
            when(some(IT), [
                
                    # Within what lasts, "it" would be the Elemental.
                    f'Remember(slot: "power", value: Times(2, Power({IT})))',
                    f'Remember(slot: "toughness", value: Times(2, Toughness({IT})))',
                    'Lasting(what: This, does: [Base(power: Stored("power"), toughness: Stored("toughness"))], until: NextTurn(You))',
                ]),
            tuck('Slot("all")', "on the bottom of your library in a random order"),
        )
    ],
    # Eelectrocute
    "You may cast this card from your graveyard as long as you've rolled a 6 this turn. If you cast it this way and it would be put into your "
    "graveyard, exile it instead.": [
        'MayCastFrom(zones: [Graveyard], only_if: Happened(when: Rolls(who: You, result: 6)), name: "again")',
        'Replace(would: Move(what: [This], from: Stack, to: Graveyard), only_if: Paid("again"), zone: Stack, does: [To(zone: Exile)])',
    ],
    # Soul Echo
    "You don't lose the game for having 0 or less life.": ["Cant(what: LoseForLife(You))"],
    "At the beginning of your upkeep, sacrifice ~ if there are no echo counters on it. Otherwise, target opponent may choose that for each 1 "
    "damage that would be dealt to you until your next upkeep, you remove an echo counter from ~ instead.": [
        triggered(
            MY_UPKEEP,
            when(
                'Is(This, [HasCounter("echo")])',
                [
                    "May(who: Target(0), then: [Rules(rules: [Replace(would: Damage(to: [Player, Among(You)]), does: [Do(["
                    'RemoveCounters(kind: "echo", count: TriggeringAmount, from: This)])])], until: NextStepOf(Upkeep, You))])'
                ],
                ["Sacrifice(who: You, what: [This])"],
            ),
            targets="(what: [Opponent])",
        )
    ],
    # Haphazard Bombardment
    "When ~ enters, choose four nonenchantment permanents you don't control and put an aim counter on each of them.": [
        triggered(
            ENTERS,
            f'Choose(from: [Not(Type(Enchantment)), Not({MINE})], min: N(4), max: N(4), slot: "it")',
            f'PutCounters(kind: "aim", on: {IT})',
        )
    ],
    "At the beginning of your end step, if two or more permanents you don't control have an aim counter on them, destroy one of those permanents "
    "at random.": [
        triggered(
            MY_END,
            f'Choose(from: [HasCounter("aim"), Not({MINE})], random: true, slot: "it")',
            f"Destroy({IT})",
            more=f"only_if: {some(f'All([HasCounter("aim"), Not({MINE})])', 'N(2)')}, ",
        )
    ],
    # Orcish Librarian
    "{R}, {T}: Look at the top eight cards of your library. Exile four of them at random, then put the rest on top of your library in any "
    "order.": [
        activated(
            'Mana("{R}"), Tap',
            'Note(what: Top(count: N(8)), slot: "all")',
            'Reveal(what: Slot("all"), to: You)',
            'Choose(from: [In(Library), Among(Slot("all"))], min: N(4), max: N(4), random: true, slot: "it")',
            f"Move(what: {IT}, to: Exile)",
            'Arrange(Those(Slot("all"), [In(Library)]))',
        )
    ],
    # T'Pring, Never Parted
    "When ~ enters, choose another target creature you control and target creature an opponent controls. You may have the chosen creatures fight "
    "each other. Whenever a creature that fought this way dies this turn, you draw a card.": [
        triggered(
            ENTERS,
            when(
                some("Each([Target(0), Target(1)])", "N(2)"),
                [
                    'May(then: [Note(what: Each([Target(0), Target(1)]), slot: "both"), Fight(Target(0), Target(1)), '
                    'Delayed(this_turn: true, ability: (when: Moves(what: [Among(Slot("both"))], from: Battlefield, to: Graveyard), body: (effects: [Draw(who: You)])))])'
                ],
            ),
            targets=f"(what: [{CREATURE}, Other, {MINE}]), (what: [{CREATURE}, {THEIRS}])",
        )
    ],
    # Stand or Fall
    "At the beginning of combat on your turn, for each defending player, separate all creatures that player controls into two piles and that "
    "player chooses one. Only creatures in the chosen piles can block this turn.": [
        triggered(
            MY_COMBAT,
            NONE_KEPT,
            'ForEach(what: All([Defending]), slot: "them", do: ['
            f'Piles(what: All([{CREATURE}, ControlledBy({THEM})]), by: You, chooser: {THEM}, slot: "one", other: "rest"), {KEEP}])',
            rules(f"Cant(what: Block(what: [{CREATURE}, Not(Among({KEPT}))]))"),
        )
    ],
    # Illusionary Terrain
    "As ~ enters, choose two basic land types.": [
        as_enters(
            'ChooseWord(from: Any(BasicLandType), slot: "first")',
            'ChooseWord(from: Any(BasicLandType), other_than: ["first"], slot: "second")',
            'Link("first")',
            'Link("second")',
        )
    ],
    "Basic lands of the first chosen type are the second chosen type.": [
        f'Static(what: [{BASIC}, Chosen("first")], does: [ChosenType(slot: "second")])'
    ],
    # Recursive Recruitment
    "Create two 2/2 colorless Wizard Soldier creature tokens named Cadet. If this spell was cast from a graveyard, put a +1/+1 counter on each of "
    "them for every three cards in your graveyard.": [
        spell(
            f"Create(count: N(2), token: {named_token('Cadet', token(2, 2, '', 'Wizard Soldier'))}, slot: \"made\")",
            when(
                "WasCastFrom(Graveyard)",
                ['PutCounters(kind: "+1/+1", count: Share(of: CardsIn(Graveyard, You), parts: 3), on: Slot("made"))'],
            ),
        )
    ],
    # Eye of Singularity
    "When ~ enters, destroy each permanent with the same name as another permanent, except for basic lands. They can't be regenerated.": [
        triggered(
            ENTERS,
            NONE_KEPT,
            f'ForEach(what: All([Not(AllOf([{BASIC}]))]), slot: "one", do: [{when(f"Exists([NameOf({ONE}), Not(Among({ONE}))])", [KEEP])}])',
            f"DestroyForGood({KEPT})",
        )
    ],
    "Whenever a permanent other than a basic land enters, destroy all other permanents with that name. They can't be regenerated.": [
        triggered(
            f"Moves(what: [Not(AllOf([{BASIC}]))], to: Battlefield)",
            "DestroyForGood(All([NameOf(Triggering), Not(Among(Triggering))]))",
        )
    ],
    # Dementia Sliver
    'All Slivers have "{T}: Choose a card name. Target opponent reveals a card at random from their hand. If that card has the chosen name, that '
    'player discards it. Activate only during your turn."': [
        'Static(what: [Subtype("Sliver")], does: [Gain(['
        + activated(
            "Tap",
            'ChooseWord(from: CardNames([]), slot: "name")',
            'Choose(from: [In(Hand), OwnedBy(Target(0))], random: true, slot: "it")',
            f"Reveal(what: {IT})",
            when(some(f'Those({IT}, [Chosen("name")])'), [f"Discard(who: Target(0), these: {IT})"]),
            targets="(what: [Opponent])",
            more="only_if: TurnOf(You), ",
        )
        + "])])"
    ],
    # Legion Angel
    "When ~ enters, you may reveal a card you own named ~ from outside the game and put it into your hand.": [
        triggered(
            ENTERS,
            'Choose(from: [In(Outside), OwnedBy(You), Named("Legion Angel")], min: N(0), slot: "it")',
            f"Reveal(what: {IT})",
            f"Move(what: {IT}, to: Hand)",
        )
    ],
    # Null Chamber
    "As ~ enters, you and an opponent each choose a card name other than a basic land card name.": [
        as_enters(
            'Choose(from: [Opponent], slot: "they")',
            f'ChooseWord(from: CardNames([Not(AllOf([{BASIC}]))]), slot: "name")',
            f'ChooseWord(who: Slot("they"), from: CardNames([Not(AllOf([{BASIC}]))]), slot: "other name")',
            'Link("name")',
            'Link("other name")',
        )
    ],
    "Spells with the chosen names can't be cast and lands with the chosen names can't be played.": [
        'Cant(what: Use(Spells(what: [OneOf([Chosen("name"), Chosen("other name")])])))',
        f'Cant(what: PlayLandsLike([{LAND}, OneOf([Chosen("name"), Chosen("other name")])]))',
    ],
    # Rite of Ruin
    "Choose an order for artifacts, creatures, and lands. Each player sacrifices one permanent of their choice of the first type, sacrifices two of "
    "their choice of the second type, then sacrifices three of their choice of the third type.": [
        spell(
            f"ChooseWord(from: Named([{', '.join(f'"{w}"' for w in ORDERS)}]), slot: \"order\")",
            chose(
                "order",
                *(
                    (w, ", ".join(f"Sacrifice(who: Players, what: [{TYPES[k]}], count: N({n}))" for n, k in enumerate(o, 1)))
                    for w, o in ORDERS.items()
                ),
            ),
        )
    ],
    # Gabriel Angelfire
    "At the beginning of your upkeep, choose flying, first strike, trample, or rampage 3. ~ gains that ability until your next upkeep.": [
        triggered(
            MY_UPKEEP,
            'ChooseWord(from: Named(["flying", "first strike", "trample", "rampage 3"]), slot: "which")',
            chose(
                "which",
                *(
                    (w, f"Lasting(what: This, does: [Gain([{k}])], until: NextStepOf(Upkeep, You))")
                    for w, k in (
                        ("flying", "Keyword(Flying)"),
                        ("first strike", "Keyword(FirstStrike)"),
                        ("trample", "Keyword(Trample)"),
                        ("rampage 3", "Named(word: Rampage, n: N(3))"),
                    )
                ),
            ),
        )
    ],
    # Menacing Ogre
    "When ~ enters, each player secretly chooses a number. Then those numbers are revealed. Each player with the highest number loses that much "
    "life. If you are one of those players, put two +1/+1 counters on ~.": [
        triggered(
            ENTERS,
            'ChooseNumber(secret: true, who: Players, max: N(9999), slot: "n")',
            f'Remember(slot: "most", value: Most(of: Players, each: NumberOf("n", {IT})))',
            'Note(what: All([Player, ChoseNumber("n", Eq, Stored("most"))]), slot: "they")',
            'LoseLife(who: Slot("they"), amount: Stored("most"))',
            when('Is(You, [Player, Among(Slot("they"))])', ['PutCounters(kind: "+1/+1", count: N(2), on: This)']),
        )
    ],
    # Sheltered Valley
    "If ~ would enter, instead sacrifice each other permanent named ~ you control, then put ~ onto the battlefield.": [
        as_enters(f'Sacrifice(who: You, what: [Named("Sheltered Valley"), Other, {MINE}], count: N(1000))')
    ],
    # Linessa, Zephyr Mage
    "Discard another card named ~: Target player returns a creature they control to its owner's hand, then repeats this process for an artifact, an "
    "enchantment, and a land.": [
        activated(
            'Discard(what: [Named("Linessa, Zephyr Mage")])',
            *(
                f'Choose(who: Target(0), from: [{what}, ControlledBy(Target(0))], slot: "it"), Move(what: {IT}, to: Hand)'
                for what in (CREATURE, "Type(Artifact)", "Type(Enchantment)", LAND)
            ),
            targets="(what: [Player])",
        )
    ],
    # Chromatic Armor
    "{X}: Put a sleight counter on ~ and choose a color. X is the number of sleight counters on ~.": [
        activated(
            'Mana("{X}")',
            'PutCounters(kind: "sleight", on: This)',
            'ChooseWord(from: Any(Color), slot: "color")',
            'Link("color")',
            more='x: Counters("sleight", This), ',
        )
    ],
    # Sengir Nosferatu
    '{1}{B}, Exile ~: Create a 1/2 black Bat creature token with flying. It has "{1}{B}, Sacrifice this token: Return an exiled card named Sengir '
    "Nosferatu to the battlefield under its owner's control.\"": [
        activated(
            'Mana("{1}{B}"), Exile(what: [This])',
            "Create(token: "
            + token(
                1, 2, "Black", "Bat", "Keyword(Flying)",
                activated(
                    'Mana("{1}{B}"), Sacrifice(what: [This])',
                    'Choose(from: [In(Exile), Named("Sengir Nosferatu")], slot: "it")',
                    f"Move(what: {IT}, to: Battlefield, under: Owner)",
                ),
            )
            + ")",
        )
    ],
    # Cloak of Confusion
    "Whenever enchanted creature attacks and isn't blocked, you may have it assign no combat damage this turn. If you do, defending player "
    "discards a card at random.": [
        triggered(
            "Unblocked(what: [Among(Host(This))])",
            f"May(then: [{rules('Cant(what: AssignCombatDamage([Among(Triggering)]))')}, Discard(who: Defender, random: true)])",
        )
    ],
    # Scalpelexis
    "Whenever ~ deals combat damage to a player, that player exiles the top four cards of their library. If two or more of those cards have the "
    "same name, repeat this process.": [
        triggered(
            HITS,
            'Process(does: [Move(what: Top(of: TriggeringOther, count: N(4)), to: Exile, slot: "it")], again: '
            f"Compare(MostOfOneName({IT}), Ge, N(2)))",
        )
    ],
    # Guard Dogs
    "{2}{W}, {T}: Choose a permanent you control. Prevent all combat damage target creature would deal this turn if it shares a color with that "
    "permanent.": [
        activated(
            'Mana("{2}{W}"), Tap',
            f'Choose(from: [{MINE}], slot: "it")',
            when(
                f"Is(Target(0), [SharesColor({IT})])",
                [rules("Replace(would: Damage(by: [Among(Target(0))], combat: true), does: [Prevent(None)])")],
            ),
            targets=f"(what: [{CREATURE}])",
        )
    ],
    # Scrying Glass
    "{3}, {T}: Choose a number greater than 0 and a color. Target opponent reveals their hand. If that opponent reveals exactly the chosen number "
    "of cards of the chosen color, you draw a card.": [
        activated(
            'Mana("{3}"), Tap',
            'ChooseNumber(min: 1, max: N(9999), slot: "n")',
            'ChooseWord(from: Any(Color), slot: "color")',
            "Reveal(what: All([In(Hand), OwnedBy(Target(0))]))",
            when(
                'Compare(Count(All([In(Hand), OwnedBy(Target(0)), Chosen("color")])), Eq, Stored("n"))',
                ["Draw(who: You)"],
            ),
            targets="(what: [Opponent])",
        )
    ],
    # Shapeshifter
    "At the beginning of your upkeep, you may choose a number between 0 and 7.": [
        triggered(MY_UPKEEP, f'May(then: [{SEVEN}, Link("number")])')
    ],
    "~'s power is equal to the last chosen number and its toughness is equal to 7 minus that number.": [
        'Defines([Base(power: Stored("number"), toughness: Sum([N(7), Times(-1, Stored("number"))]))])'
    ],
    # Zombie Boa
    "{1}{B}: Choose a color. Whenever ~ becomes blocked by a creature of that color this turn, destroy that creature. Activate only as a "
    "sorcery.": [
        activated(
            'Mana("{1}{B}")',
            'ChooseWord(from: Any(Color), slot: "color")',
            f'Delayed(this_turn: true, ability: (when: BecomesBlocked(what: [This], by: [{CREATURE}, Chosen("color")], each: true), '
            "body: (effects: [Destroy(TriggeringOther)])))",
            more="sorcery_speed: true, ",
        )
    ],
    # Giant Slug
    "{5}: At the beginning of your next upkeep, choose a basic land type. ~ gains landwalk of the chosen type until the end of that turn.": [
        activated(
            'Mana("{5}")',
            f"Delayed(next: true, ability: (when: {MY_UPKEEP}, body: (effects: [ChooseWord(from: Any(BasicLandType), slot: \"type\"), "
            'Lasting(what: This, does: [Gain([Landwalk([Chosen("type")])])])])))',
        )
    ],
    # Illusionary Presence
    "At the beginning of your upkeep, choose a land type. ~ gains landwalk of the chosen type until end of turn.": [
        triggered(
            MY_UPKEEP,
            'ChooseWord(from: Any(LandType), slot: "type")',
            'Lasting(what: This, does: [Gain([Landwalk([Chosen("type")])])])',
        )
    ],
    # Barbarian Guides
    "{2}{R}, {T}: Choose a land type. Target creature you control gains snow landwalk of the chosen type until end of turn. Return that creature to "
    "its owner's hand at the beginning of the next end step.": [
        activated(
            'Mana("{2}{R}"), Tap',
            'ChooseWord(from: Any(LandType), slot: "type")',
            'Lasting(what: Target(0), does: [Gain([Landwalk([Supertype(Snow), Chosen("type")])])])',
            'Note(what: Target(0), slot: "it")',
            f"Delayed(next: true, ability: (when: {ANY_END}, body: (effects: [Move(what: {IT}, to: Hand)])))",
            targets=f"(what: [{CREATURE}, {MINE}])",
        )
    ],
    # Dwarven Sea Clan
    "{T}: Choose target attacking or blocking creature whose controller controls an Island. ~ deals 2 damage to that creature at end of combat. "
    "Activate only before the end of combat step.": [
        activated(
            "Tap",
            'Note(what: Target(0), slot: "it")',
            f"Delayed(next: true, ability: (when: Step(step: EndCombat, whose: Players), body: (effects: [Damage(to: {IT}, amount: N(2))])))",
            targets=f"(what: [{CREATURE}, OneOf([Attacking, Blocking]), {ON_AN_ISLAND}])",
            more="only_if: Combat(before: EndCombat), ",
        )
    ],
    # Pick the Brain
    "If there are four or more card types among cards in your graveyard, search that player's graveyard, hand, and library for any number of "
    "cards with the same name as the exiled card, exile those cards, then that player shuffles.": [
        spell(
            "Reveal(what: All([In(Hand), OwnedBy(Target(0))]))",
            f'Choose(from: [In(Hand), OwnedBy(Target(0)), Not({LAND})], slot: "one")',
            'Move(what: Slot("one"), to: Exile, slot: "it")',
            when(
                f"Compare(TypesAmong(All([{YARD}])), Ge, N(4))",
                [
                    f"Search(of: Target(0), zones: [Library, Graveyard, Hand], what: [NameOf({IT})], max: N(999), up_to: true, slot: \"more\")",
                    'Move(what: Slot("more"), to: Exile)',
                    "Shuffle(who: Target(0))",
                ],
            ),
            targets="(what: [Opponent])",
        )
    ],
    # Pyramids
    "{2}: Choose one —\n• Destroy target Aura attached to a land.\n• The next time target land would be destroyed this turn, remove all damage marked "
    "on it instead.": [
        'Activated(cost: [Mana("{2}")], body: ('
        + modes(
            f'(targets: [(what: [Subtype("Aura"), AttachedTo([{LAND}])])], effects: [Destroy(Target(0))])',
            f"(targets: [(what: [{LAND}])], effects: [{rules('Replace(would: Destroy(what: [Among(Target(0))]), next: Time, does: [Do([Heal(Target(0))])])')}])",
        )
        + "))"
    ],
    # Kookus
    "At the beginning of your upkeep, if you don't control a creature named Keeper of ~, ~ deals 3 damage to you and attacks this turn if able.": [
        triggered(
            MY_UPKEEP,
            "Damage(to: You, amount: N(3))",
            rules("Must(what: Attack(what: [This]))"),
            more=f'only_if: Not(Exists([{CREATURE}, Named("Keeper of Kookus"), {MINE}])), ',
        )
    ],
    # Cephalid Shrine
    "Whenever a player casts a spell, counter that spell unless that player pays {X}, where X is the number of cards in all graveyards with the "
    "same name as the spell.": [
        triggered(
            "Casts(who: Players)",
            f"MayPay(who: {HERS}, cost: [Generic(Count(All([In(Graveyard), NameOf(Triggering)])))], or_else: [Counter(Triggering)])",
        )
    ],
    # Blazing Effigy
    "When ~ dies, it deals X damage to target creature, where X is 3 plus the amount of damage dealt to ~ this turn by other sources named ~.": [
        triggered(
            DIES,
            'Damage(to: Target(0), amount: Sum([N(3), HowMuch(when: Damage(source: [Named("Blazing Effigy"), Other], to: [This]))]))',
            targets=f"(what: [{CREATURE}])",
        )
    ],
    # Search the City
    "Whenever you play a card with the same name as one of the exiled cards, you may put one of those cards with that name into its owner's hand. "
    "Then if there are no cards exiled with ~, sacrifice it. If you do, take an extra turn after this one.": [
        triggered(
            f"AnyOf([Casts(who: You, what: [NameOf(Those({EXILED}, [In(Exile)]))]), "
            f"PlaysLand(who: You, what: [NameOf(Those({EXILED}, [In(Exile)]))])])",
            f'Choose(from: [In(Exile), Among({EXILED}), NameOf(Triggering)], min: N(0), slot: "it")',
            f"Move(what: {IT}, to: Hand)",
            when(
                f"Not(Exists([In(Exile), Among({EXILED})]))",
                ["MayPay(must: true, cost: [Sacrifice(what: [This])], then: [ExtraTurn()])"],
            ),
        )
    ],
    # Raiding Party
    "Sacrifice an Orc: Each player may tap any number of untapped white creatures they control. For each creature tapped this way, that player "
    "chooses up to two Plains. Then destroy all Plains that weren't chosen this way by any player.": [
        activated(
            'Sacrifice(what: [Subtype("Orc")])',
            NONE_KEPT,
            'Note(what: Each([]), slot: "all")',
            'ForEach(what: Players, slot: "them", do: ['
            f'Choose(who: {THEM}, from: [{CREATURE}, Color(White), Untapped, ControlledBy({THEM})], {ANY_NUMBER}, slot: "one"), '
            f"{one_more('all', ONE)}])",
            'Tap(Slot("all"))',
            'ThisWay("tapped")',
            'ForEach(what: Players, slot: "them", do: ['
            f'Remember(slot: "n", value: Times(2, Count(Those(Slot("tapped"), [ControlledBy({THEM})])))), '
            f'Choose(who: {THEM}, from: [Subtype("Plains")], min: N(0), max: Stored("n"), slot: "one"), {KEEP}])',
            f'Destroy(All([Subtype("Plains"), Not(Among({KEPT}))]))',
        )
    ],
    # Nameless Race
    "As ~ enters, pay any amount of life. The amount you pay can't be more than the total number of white nontoken permanents your opponents control "
    "plus the total number of white cards in their graveyards.": [
        as_enters(
            f"ChooseNumber(max: Max([Min([Life(You), Sum([Count(All([Color(White), Not(Token), {THEIRS}])), "
            'Count(All([In(Graveyard), Color(White), OwnedBy(Opponents)]))])]), N(0)]), slot: "paid")',
            'MayPay(must: true, cost: [Life(Stored("paid"))], or_else: [Remember(slot: "paid", value: N(0))])',
            'Link("paid")',
        )
    ],
    "~'s power and toughness are each equal to the life paid as it entered.": [
        'Defines([Base(power: Stored("paid"), toughness: Stored("paid"))])'
    ],
    # Cylian Sunsinger
    "{R}{G}{W}: ~ and each other creature with the same name as it get +3/+3 until end of turn.": [
        activated(
            'Mana("{R}{G}{W}")',
            f"Lasting(what: Each([This, All([{CREATURE}, NameOf(This)])]), does: [Boost(power: N(3), toughness: N(3))])",
        )
    ],
    # "Name Sticker" Goblin
    'When ~ enters from anywhere other than a graveyard or exile, if it\'s on the battlefield and you control 9 or fewer creatures named "Name '
    'Sticker" Goblin, roll a 20-sided die.\n1-6 | Add {R}{R}{R}{R}.\n7-14 | Add {R}{R}{R}{R}{R}.\n15-20 | Add {R}{R}{R}{R}{R}{R}.': [
        triggered(
            f"AnyOf([{', '.join(f'Moves(what: [This], from: {z}, to: Battlefield)' for z in ('Stack', 'Hand', 'Library', 'Command', 'Outside'))}])",
            'RollDice(sides: 20, slot: "roll")',
            'Table(of: Stored("roll"), rows: ['
            + ", ".join(
                f"(from: {a}, to: {b}, does: [AddMana([{', '.join(['Red'] * n)}])])"
                for a, b, n in ((1, 6, 4), (7, 14, 5), (15, 20, 6))
            )
            + "])",
            more="only_if: AllOf([Is(This, [In(Battlefield)]), "
            f'Compare(Count(All([{CREATURE}, Named("\\"Name Sticker\\" Goblin"), {MINE}])), Le, N(9))]), ',
        )
    ],
    # Limited Resources
    "When ~ enters, each player chooses five lands they control and sacrifices the rest.": [
        triggered(
            ENTERS,
            NONE_KEPT,
            f'ForEach(what: Players, slot: "them", do: [Choose(who: {THEM}, from: [{LAND}, ControlledBy({THEM})], min: N(5), max: N(5), slot: "one"), {KEEP}])',
            f"Sacrifice(who: Players, what: [{LAND}, Not(Among({KEPT}))], count: N(1000))",
        )
    ],
    "Players can't play lands as long as ten or more lands are on the battlefield.": [
        f"Cant(what: PlayLands(Players), only_if: {some(f'All([{LAND}])', 'N(10)')})"
    ],
    # Sundering Titan
    "When ~ enters or leaves the battlefield, choose a land of each basic land type, then destroy those lands.": [
        triggered(
            f"AnyOf([{ENTERS}, Moves(what: [This], from: Battlefield)])",
            NONE_KEPT,
            *(
                f'Choose(from: [Subtype("{b}")], slot: "one"), {KEEP}'
                for b in ("Plains", "Island", "Swamp", "Mountain", "Forest")
            ),
            f"Destroy({KEPT})",
        )
    ],
}  # fmt: skip


@line_rule(
    r"Target opponent reveals their hand\. You choose a nonland card from it and exile that card\."
)
def picked(p: Parser, m: re.Match[str]) -> list[str]:
    """Pick the Brain, whose second line does this too: it is about the card that was exiled."""
    if "with the same name as the exiled card" not in p.about:
        raise Refused(m[0])
    return []


@line_rule(r"Your opponents can't cast spells with the chosen name\.")
def name_seen(p: Parser, m: re.Match[str]) -> list[str]:
    """Alhammarret: the name is that of a card in somebody's hand."""
    if "You choose the name of a nonland card revealed this way" not in p.about:
        raise Refused(m[0])
    what = 'OneOf([Chosen("name"), NameOf(Linked("card"))])'
    return [f"Cant(what: Use(Spells(cast_by: Opponents, what: [{what}])))"]


@line_rule(r"((?:.|\n)+)")
def whole_line(p: Parser, m: re.Match[str]) -> list[str]:
    if not (does := LINES.get(m[1])):
        raise Refused(m[1])
    # What was spent to cast it is more with a greater X.
    p.x_said |= bool(re.search(r"\bX\b| spent to cast ", m[1]))
    return does
