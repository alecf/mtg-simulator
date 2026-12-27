"""What single cards do that hangs on what was done, dealt, cast, or spent before, line by line."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, line_rule, rule
from .choices_lines import (
    ALL,
    AT_END,
    CARDS,
    CREATURE,
    ENTERS,
    HERS,
    IT,
    LAND,
    MINE,
    YARD,
    activated,
    one_more,
    rules,
    some,
    triggered,
)  # fmt: skip
from .choices_lone import Table, any_of, as_said, when
from .choices_single import look
from .choices_solo import token

EACH, GONE = "Players", 'Slot("gone")'
ATTACKED = "AttacksWith(who: You)"
FREELY = "paying: Some([])"
MAGECRAFT = f"AnyOf([Casts(who: You, what: [{CARDS}]), Copies(who: You, what: [{CARDS}])])"
UPKEEP = "Step(step: Upkeep, whose: You)"
#: A card that can be on the battlefield.
LASTS = f"Not({CARDS})"


LINES: dict[str, list[str]] = {
    # Curse of Shaken Faith
    "Whenever enchanted player casts a spell other than the first spell they cast each turn or copies a spell, ~ deals 2 damage to "
    "them.": [
        triggered(
            "Casts(who: Host(This))",
            f"Damage(to: {HERS}, amount: N(2))",
            more=f"provided: Compare(EarlierCasts(of: Triggering, who: {HERS}), Ge, N(1)), ",
        ),
        triggered("Copies(who: Host(This))", f"Damage(to: {HERS}, amount: N(2))"),
    ],
    # Soul Diviner
    "{T}, Remove a counter from an artifact, creature, land, or planeswalker you control: Draw a card.": [
        activated(
            f"Tap, RemoveCounters(from: [OneOf([Type(Artifact), {CREATURE}, {LAND}, Type(Planeswalker)]), {MINE}])",
            "Draw(who: You)",
        )
    ],
    # Taii Wakeen, Perfect Shot, in two lines
    "Whenever a source you control deals noncombat damage to a creature equal to that creature's toughness, draw a card.": [
        triggered(
            f"Damage(source: [{MINE}], to: [{CREATURE}], combat: false)",
            "Draw(who: You)",
            more="provided: Compare(TriggeringAmount, Eq, Toughness(TriggeringOther)), ",
        )
    ],
    "{X}, {T}: If a source you control would deal noncombat damage to a permanent or player this turn, it deals that much damage plus "
    "X instead.": [
        activated(
            'Mana("{X}"), Tap',
            'Remember(slot: "x", value: X)',
            rules(
                f'Replace(would: Damage(by: [{MINE}], combat: false), does: [Amount(Sum([TriggeringAmount, Stored("x")]))])'
            ),
        )
    ],
    # Curie, Emergent Intelligence, in two lines
    "Whenever ~ deals combat damage to a player, draw cards equal to its base power.": [
        triggered(
            "Damage(source: [This], to: [Player], combat_only: true)",
            "Draw(who: You, count: BasePower(This))",
        )
    ],
    '{1}{U}, Exile another nontoken artifact creature you control: ~ becomes a copy of the exiled creature, except it has "Whenever ~ '
    'deals combat damage to a player, draw cards equal to its base power."': [
        activated(
            f'Mana("{{1}}{{U}}"), Exile(what: [Type(Artifact), {CREATURE}, Not(Token), Other, {MINE}], slot: "gone")',
            f"BecomeCopy(what: This, of: {GONE}, except: [Is([Gain([Triggered(when: Damage(source: [This], to: [Player], "
            "combat_only: true), body: (effects: [Draw(who: You, count: BasePower(This))]))])])], until: Forever)",
        )
    ],
    # Pollywog Symbiote, in two lines
    "Each creature spell you cast costs {1} less to cast if it has mutate.": [
        f'CostChange(of: Spells(cast_by: You, what: [{CREATURE}, Has(Mutate)]), by: Less(mana: "{{1}}"))'
    ],
    "Whenever you cast a creature spell, if it has mutate, draw a card, then discard a card.": [
        triggered(
            f"Casts(who: You, what: [{CREATURE}])",
            "Draw(who: You)",
            "Discard(who: You)",
            more="only_if: Is(Triggering, [Has(Mutate)]), ",
        )
    ],
    # Quakebringer
    "At the beginning of your upkeep, ~ deals 2 damage to each opponent. This ability triggers only if ~ is on the battlefield or if ~ "
    "is in your graveyard and you control a Giant.": [
        triggered(UPKEEP, "Damage(to: Opponents, amount: N(2))"),
        triggered(
            UPKEEP,
            "Damage(to: Opponents, amount: N(2))",
            more=f'zone: Graveyard, provided: Exists([Subtype("Giant"), {MINE}]), ',
        ),
    ],
    # Spinneret and Spiderling
    "Whenever ~ deals 4 or more damage, exile the top card of your library. Until the end of your next turn, you may play that card.": [
        triggered(
            "Damage(source: [This])",
            'Move(what: Top(), to: Exile, slot: "it")',
            rules(f"MayPlay(what: {IT})", more=", until: EndOfNextTurn(You)"),
            more="together: true, to_all: true, least: 4, ",
        )
    ],
    # Jason Bright, Glowing Prophet
    "Whenever a Zombie or Mutant you control dies, if its power was different from its base power, draw a card.": [
        triggered(
            f'Moves(what: [OneOf([Subtype("Zombie"), Subtype("Mutant")]), {MINE}], from: Battlefield, to: Graveyard)',
            "Draw(who: You)",
            more="only_if: Not(Compare(Power(Triggering), Eq, BasePower(Triggering))), ",
        )
    ],
    # Visions of Phyrexia
    "At the beginning of your end step, if you didn't play a card from exile this turn, create a tapped Powerstone token.": [
        triggered(
            "Step(step: End, whose: You)",
            "Create(token: Named(Powerstone), tapped: true)",
            more="only_if: Not(Happened(when: AnyOf([PlaysLand(who: You, from: [Exile]), Casts(who: You, what: "
            "[CastFrom(Exile)])]))), ",
        )
    ],
    # Standstill
    "When a player casts a spell, sacrifice ~. If you do, each of that player's opponents draws three cards.": [
        triggered(
            "Casts(who: Players)",
            'Sacrifice(who: You, what: [This], slot: "gone")',
            when(some(GONE), [f"Draw(who: OpponentsOf({HERS}), count: N(3))"]),
        )
    ],
    # Siona, Captain of the Pyleas
    "Whenever an Aura you control becomes attached to a creature you control, create a 1/1 white Human Soldier creature token.": [
        triggered(
            f'Attached(what: [Subtype("Aura"), {MINE}], to: [{CREATURE}, {MINE}])',
            f"Create(token: {token(1, 1, 'White', 'Human Soldier')})",
        )
    ],
    # Fblthp, Impossibly Lost
    "When one or more of your opponents are dealt combat damage during your turn, draw two cards. If your library has no cards in it, "
    "you win the game. ~'s owner shuffles ~ into their library.": [
        triggered(
            "Damage(source: [], to: [Opponent], combat_only: true)",
            "Draw(who: You, count: N(2))",
            when("Compare(CardsIn(Library, You), Eq, N(0))", ["WinGame(You)"]),
            "Move(what: This, to: Library)",
            "Shuffle(who: Owner(This))",
            more="together: true, to_all: true, provided: TurnOf(You), ",
        )
    ],
    # Boxing Ring, in two lines
    "Whenever a creature you control enters, it fights up to one target creature you don't control with the same mana value.": [
        triggered(
            f"Moves(what: [{CREATURE}, {MINE}], to: Battlefield)",
            "Fight(Triggering, Target(0))",
            targets=f"(what: [{CREATURE}, Not({MINE}), ManaValue(Eq, ManaValue(Triggering))], min: N(0))",
        )
    ],
    "{T}: Create a Treasure token. Activate only if you control a creature that fought this turn.": [
        activated(
            "Tap",
            "Create(token: Named(Treasure))",
            more=f"only_if: Exists([{CREATURE}, {MINE}, Happened(when: Does(act: Fight))]), ",
        )
    ],
    # Anowon, the Ruin Thief
    "Whenever one or more Rogues you control deal combat damage to a player, that player mills a card for each 1 damage dealt to them. "
    "If the player mills at least one creature card this way, you draw a card.": [
        triggered(
            f'Damage(source: [Subtype("Rogue"), {MINE}], to: [Player], combat_only: true)',
            'Mill(who: TriggeringOther, count: TriggeringAmount, slot: "milled")',
            when(some(f'Those(Slot("milled"), [{CREATURE}])'), ["Draw(who: You)"]),
            more="together: true, ",
        )
    ],
    # Nephalia Academy
    "If a spell or ability an opponent controls causes you to discard a card, you may reveal that card and put it on top of your "
    "library instead of putting it anywhere else.": [
        "Replace(would: Move(what: [OwnedBy(You)], discard: true, caused_by: Some(Opponents)), may: true, "
        "does: [To(zone: Library, reveal: true)])"
    ],
    # Penance
    "Put a card from your hand on top of your library: The next time a black or red source of your choice would deal damage this turn, "
    "prevent that damage.": [
        activated(
            "OnTop(what: [In(Hand), OwnedBy(You)])",
            'ChooseSource(what: [OneOf([Color(Black), Color(Red)])], slot: "it")',
            rules(
                f"Replace(would: Damage(by: [Among({IT}), OneOf([Color(Black), Color(Red)])]), next: Time, does: [Prevent(None)])"
            ),
        )
    ],
    # Sentinel Tower
    "Whenever an instant or sorcery spell is cast during your turn, ~ deals damage to any target equal to 1 plus the number of instant "
    "and sorcery spells cast before that spell this turn.": [
        triggered(
            f"Casts(who: Players, what: [{CARDS}])",
            f"Damage(to: Target(0), amount: Sum([N(1), EarlierCasts(of: Triggering, who: Players, what: [{CARDS}])]))",
            targets="(what: [AnyTarget])",
            more="provided: TurnOf(You), ",
        )
    ],
    # Scrap Welder
    "{T}, Sacrifice an artifact with mana value X: Return target artifact card with mana value less than X from your graveyard to the "
    "battlefield. It gains haste until end of turn.": [
        activated(
            f"Tap, Sacrifice(what: [Type(Artifact), {MINE}, ManaValue(Eq, X)])",
            'Move(what: Target(0), to: Battlefield, slot: "it")',
            f"Lasting(what: {IT}, does: [Gain([Keyword(Haste)])])",
            targets=f"(what: [{YARD}, Type(Artifact), ManaValue(Lt, X)])",
        )
    ],
    # Living Breakthrough
    "Whenever you cast a spell, your opponents can't cast spells with the same mana value as that spell until your next turn.": [
        triggered(
            "Casts(who: You)",
            'Remember(slot: "n", value: ManaValue(Triggering))',
            rules(
                'Cant(what: Use(Spells(cast_by: Opponents, what: [ManaValue(Eq, Stored("n"))])))',
                more=", until: NextTurn(You)",
            ),
        )
    ],
    # Archnemesis, in two lines
    "Whenever you attack enchanted player, that player loses 2 life. You draw a card and gain 2 life.": [
        triggered(
            "AttacksWith(who: You, whom: [Player, Among(Host(This))])",
            "LoseLife(who: Host(This), amount: N(2))",
            "Draw(who: You)",
            "GainLife(who: You, amount: N(2))",
        )
    ],
    "Whenever a player attacks you, you may attach ~ to that player.": [
        triggered(
            "AttacksWith(who: Players, whom: [Player, Among(You)])",
            f"May(then: [Attach(what: This, to: {HERS})])",
        )
    ],
    # Animal Friend
    'Enchanted creature has "Whenever ~ attacks, create a 1/1 green Squirrel creature token. Put a +1/+1 counter on that token for each '
    'Aura and Equipment attached to ~ other than Animal Friend."': [
        "Static(what: [Among(Host(This))], does: [Gain(["
        + triggered(
            "Attacks(what: [This])",
            f'Create(token: {token(1, 1, "Green", "Squirrel")}, slot: "made")',
            'PutCounters(kind: "+1/+1", count: Count(All([OneOf([Subtype("Aura"), Subtype("Equipment")]), AttachedTo([This]), '
            'Not(Among(Giver))])), on: Slot("made"))',
        )
        + "])])"
    ],
    # Draco
    "At the beginning of your upkeep, sacrifice ~ unless you pay {10}. This cost is reduced by {2} for each basic land type among "
    "lands you control.": [
        triggered(
            UPKEEP,
            f"MayPay(cost: [Generic(Max([N(0), Sum([N(10), Times(-2, BasicLandTypes(All([{LAND}, {MINE}])))])]))], "
            "or_else: [Sacrifice(who: You, what: [This])])",
        )
    ],
    # Kalamax, the Stormsire
    "Whenever you copy an instant spell, put a +1/+1 counter on ~.": [
        triggered(
            "Copies(who: You, what: [Type(Instant)])", 'PutCounters(kind: "+1/+1", on: This)'
        )
    ],
    # Graywater's Fixer
    "Each outlaw creature card in your graveyard has encore {X}, where X is its mana value.": [
        f"Static(what: [{YARD}, Outlaw, {CREATURE}], does: [Gain([Named(word: Encore, cost: [Generic(ManaValue(This))])])])"
    ],
    # Rowan's Talent
    "Whenever you activate a loyalty ability of enchanted planeswalker, copy that ability. You may choose new targets for the copy.": [
        triggered(
            "Activates(who: You, what: [Among(Host(This))], loyalty: true)",
            "Copy(what: TriggeringOther, new_targets: true)",
        )
    ],
    # Chandra's Regulator
    "Whenever you activate a loyalty ability of a Chandra planeswalker, you may pay {1}. If you do, copy that ability. You may choose "
    "new targets for the copy.": [
        triggered(
            'Activates(who: You, what: [Subtype("Chandra"), Type(Planeswalker)], loyalty: true)',
            'MayPay(cost: [Mana("{1}")], then: [Copy(what: TriggeringOther, new_targets: true)])',
        )
    ],
    "{1}, {T}, Discard a Mountain card or a red card: Draw a card.": [
        activated('Mana("{1}"), Tap, Discard(what: [OneOf([Subtype("Mountain"), Color(Red)])])', "Draw(who: You)")
    ],
    # Wild Evocation
    "At the beginning of each player's upkeep, that player reveals a card at random from their hand. If it's a land card, the player "
    "puts it onto the battlefield. Otherwise, the player casts it without paying its mana cost if able.": [
        triggered(
            "Step(step: Upkeep, whose: Players)",
            f'Choose(who: {HERS}, from: [In(Hand), OwnedBy({HERS})], random: true, slot: "it")',
            f"Reveal(what: {IT})",
            when(
                f"Is({IT}, [{LAND}])",
                [f"Move(what: {IT}, to: Battlefield, under: Player({HERS}))"],
                [f"CastFree(who: {HERS}, what: {IT}, must: true)"],
            ),
        )
    ],
    # Night Soil
    "{1}, Exile two creature cards from a single graveyard: Create a 1/1 green Saproling creature token.": [
        activated(
            f'Mana("{{1}}"), Exile(what: [In(Graveyard), {CREATURE}], count: N(2), together: [SamePlayer])',
            f"Create(token: {token(1, 1, 'Green', 'Saproling')})",
        )
    ],
    # Fearless Swashbuckler
    "Whenever you attack, if a Pirate and a Vehicle attacked this combat, draw three cards, then discard two cards.": [
        triggered(
            ATTACKED,
            "Draw(who: You, count: N(3))",
            "Discard(who: You, count: N(2))",
            more="only_if: AllOf(["
            + ", ".join(
                f'Happened(when: Attacks(what: [Subtype("{k}")]), during: Combat)'
                for k in ("Pirate", "Vehicle")
            )
            + "]), ",
        )
    ],
    # Oskar, Rubbish Reclaimer, in two lines
    "This spell costs {1} less to cast for each different mana value among cards in your graveyard.": [
        f'CostChange(by: Less(mana: "{{1}}"), times: Different(ManaValue, All([{YARD}])))'
    ],
    "Whenever you discard a nonland card, you may cast it from your graveyard.": [
        triggered(
            f"Discards(who: You, what: [Not({LAND})])",
            "CastPaying(what: Those(Now(Triggering), [In(Graveyard)]))",
        )
    ],
    # Boltbender
    "When ~ is turned face up, you may choose new targets for any number of other spells and/or abilities.": [
        triggered(
            "TurnedFaceUp(what: [This])",
            'Choose(from: [In(Stack), TargetCount(Ge, 1), Not(Among(This))], min: N(0), max: N(1000), slot: "all")',
            f'ForEach(what: {ALL}, slot: "one", do: [ChangeTargets(what: Slot("one"), how: New)])',
        )
    ],
    # Kusari-Gama
    "Whenever equipped creature deals damage to a blocking creature, ~ deals that much damage to each other creature defending player "
    "controls.": [
        triggered(
            f"Damage(source: [Among(Host(This))], to: [{CREATURE}, Blocking])",
            f"Damage(to: All([{CREATURE}, ControlledBy(Controller(TriggeringOther)), Not(Among(TriggeringOther))]), "
            "amount: TriggeringAmount)",
        )
    ],
    # Jadzi, Oracle of Arcavios
    "Whenever you cast or copy an instant or sorcery spell, reveal the top card of your library. If it's a nonland card, you may cast "
    "it by paying {1} rather than paying its mana cost. If it's a land card, put it onto the battlefield.": [
        triggered(
            MAGECRAFT,
            'Note(what: Top(), slot: "it")',
            f"Reveal(what: {IT})",
            when(
                f"Is({IT}, [{LAND}])",
                [f"Move(what: {IT}, to: Battlefield)"],
                [f'CastFor(what: {IT}, cost: [Mana("{{1}}")])'],
            ),
        )
    ],
    # Leaf-Crowned Elder
    "At the beginning of your upkeep, you may look at the top card of your library. If it shares a creature type with ~, you may "
    "reveal it. If you do, you may play that card without paying its mana cost.": [
        triggered(
            UPKEEP,
            'May(then: [Note(what: Top(), slot: "it"), '
            f"Reveal(what: {IT}, to: You), "
            + when(
                f"Is({IT}, [SharesCreatureType(This)])",
                [f"May(then: [Reveal(what: {IT}), CastFree(what: {IT}, play: true)])"],
            )
            + "])",
        )
    ],
    # Extraordinary Journey, in two lines
    "Whenever one or more nontoken creatures enter, if one or more of them entered from exile or was cast from exile, you draw a card. "
    "This ability triggers only once each turn.": [
        triggered(
            f"AnyOf([Moves(what: [{CREATURE}, Not(Token)], from: Exile, to: Battlefield), "
            f"Moves(what: [{CREATURE}, Not(Token), WasCastFrom(Exile)], to: Battlefield)])",
            "Draw(who: You)",
            more="together: true, per_turn: 1, ",
        )
    ],
    "When ~ enters, exile up to X target creatures. For each of those cards, its owner may play it for as long as it remains exiled.": [
        triggered(
            ENTERS,
            'Move(what: Target(0), to: Exile, slot: "it")',
            f"Rules(rules: [MayPlay(what: {IT}, by_owner: true)], until: Forever)",
            targets=f"(what: [{CREATURE}], min: N(0), max: X)",
        )
    ],
    # Breathless Knight
    "Whenever ~ or another creature you control enters, if that creature entered from a graveyard or you cast it from a graveyard, put "
    "a +1/+1 counter on ~.": [
        triggered(
            f"AnyOf([Moves(what: [{(NEW := f'OneOf([This, AllOf([{CREATURE}, {MINE}])])')}], from: Graveyard, to: Battlefield), "
            f"Moves(what: [{NEW}, WasCast(You), WasCastFrom(Graveyard)], to: Battlefield)])",
            'PutCounters(kind: "+1/+1", on: This)',
        )
    ],
    # Leyline of Combustion
    "Whenever you and/or at least one permanent you control becomes the target of a spell or ability an opponent controls, ~ deals 2 "
    "damage to that player.": [
        triggered(
            f"Targeted(what: [OneOf([AllOf([Player, Among(You)]), {MINE}])], by: [ControlledBy(Opponents)])",
            "Damage(to: Controller(TriggeringOther), amount: N(2))",
            more="together: true, ",
        )
    ],
    # Mizzix, Replica Rider
    "Whenever you cast a spell from anywhere other than your hand, you may pay {1}{U/R}. If you do, copy that spell and you may choose "
    'new targets for the copy. If the copy is a permanent spell, it gains haste and "At the beginning of your end step, sacrifice ~."': [
        triggered(
            "Casts(who: You, what: [Not(CastFrom(Hand))])",
            'MayPay(cost: [Mana("{1}{U/R}")], then: [Copy(what: Triggering, new_targets: true, slot: "copies"), '
            f'Lasting(what: Those(Slot("copies"), [Not({CARDS})]), does: [Gain([Keyword(Haste), '
            "Triggered(when: Step(step: End, whose: You), body: (effects: [Sacrifice(who: You, what: [This])]))])], "
            "until: Forever)])",
        )
    ],
    # Precursor Golem
    "Whenever a player casts an instant or sorcery spell that targets only a single Golem, that player copies that spell for each other "
    "Golem that spell could target. Each copy targets a different one of those Golems.": [
        triggered(
            f'Casts(who: Players, what: [{CARDS}, TargetsOnly([In(Battlefield), Subtype("Golem")])])',
            f"Copy(who: {HERS}, what: Triggering, each: Some(All([Subtype(\"Golem\"), Not(Among(TargetsOf(Triggering)))])))",
        )
    ],
    # Wonderscape Sage
    "{T}, Return a land you control to its owner's hand: Draw a card. Then discard a card unless that land had a nonbasic land type.": [
        activated(
            f'Tap, Return(what: [{LAND}, {MINE}], slot: "gone")',
            "Draw(who: You)",
            when(
                f"Not(Is({GONE}, [OneOf(["
                + ", ".join(
                    f'Subtype("{k}")'
                    for k in ["Cave", "Desert", "Gate", "Lair", "Locus", "Mine", "Planet", "Power-Plant", "Sphere", "Tower", "Town", "Urza's"]
                )
                + "])]))",
                ["Discard(who: You)"],
            ),
        )
    ],
    # Volcanic Offering is in PARTS; Legate Lanius, Caesar's Ace
    "When ~ enters, each opponent sacrifices a tenth of the creatures they control of their choice, rounded up.": [
        triggered(
            ENTERS,
            'ForEach(what: Opponents, slot: "p", do: [Remember(slot: "n", value: Share(of: Count(All([Type(Creature), '
            'ControlledBy(Slot("p"))])), parts: 10, up: true)), Choose(who: Slot("p"), from: [Type(Creature), '
            'ControlledBy(Slot("p"))], min: Stored("n"), max: Stored("n"), slot: "theirs"), '
            f"{one_more('chosen', 'Slot(\"theirs\")')}])",
            'Sacrifice(who: Opponents, what: [Among(Slot("chosen"))], count: N(1000))',
        )
    ],
    # Pit Automaton
    "{2}, {T}: When you next activate an exhaust ability that isn't a mana ability this turn, copy it. You may choose new targets for "
    "the copy.": [
        activated(
            'Mana("{2}"), Tap',
            "Delayed(this_turn: true, next: true, ability: (when: Activates(who: You, word: Exhaust), body: (effects: ["
            "Copy(what: TriggeringOther, new_targets: true)])))",
        )
    ],
    # Wild Pair
    "Whenever a creature enters, if you cast it from your hand, you may search your library for a creature card with the same total "
    "power and toughness, put it onto the battlefield, then shuffle.": [
        triggered(
            f"Moves(what: [{CREATURE}], to: Battlefield)",
            f"May(then: [Search(what: [{CREATURE}, PowerAndToughness(Eq, Sum([Power(Triggering), Toughness(Triggering)]))], "
            f'slot: "it"), Move(what: {IT}, to: Battlefield), Shuffle()])',
            more="only_if: Is(Triggering, [WasCast(You), WasCastFrom(Hand)]), ",
        )
    ],
    # Grenzo, Dungeon Warden
    "{2}: Put the bottom card of your library into your graveyard. If it's a creature card with power less than or equal to ~'s power, "
    "put it onto the battlefield.": [
        activated(
            'Mana("{2}")',
            'Move(what: Bottom(), to: Graveyard, slot: "it")',
            when(
                f"Is({IT}, [{CREATURE}, Power(Le, Power(This))])",
                [f"Move(what: {IT}, to: Battlefield)"],
            ),
        )
    ],
    # Fated Clash
    "You may cast this spell as though it had flash if a creature is attacking and a creature is blocking.": [
        f"AsThoughFlash(of: This, only_if: AllOf([Exists([{CREATURE}, Attacking]), Exists([{CREATURE}, Blocking])]))"
    ],
    # Expedited Inheritance
    "Whenever a creature is dealt damage, its controller may exile that many cards from the top of their library. They may play those "
    "cards until the end of their next turn.": [
        triggered(
            f"Damage(source: [], to: [{CREATURE}])",
            'Note(what: Controller(TriggeringOther), slot: "p")',
            'May(who: Slot("p"), then: [Move(what: Top(of: Slot("p"), count: TriggeringAmount), to: Exile, slot: "it"), '
            f'Rules(who: Some(Slot("p")), rules: [MayPlay(what: {IT})], until: EndOfNextTurn(Slot("p")))])',
            more="together: true, ",
        )
    ],
    # Melira, Sylvok Outcast, in two lines
    "You can't get poison counters.": ['Cant(what: PutCountersOf(kind: "poison", on: [Player, Among(You)]))'],
    "Creatures you control can't have -1/-1 counters put on them.": [
        f'Cant(what: PutCountersOf(kind: "-1/-1", on: [{CREATURE}, {MINE}]))'
    ],
    # Zaffai, Thunder Conductor
    "Whenever you cast or copy an instant or sorcery spell, scry 1. If that spell's mana value is 5 or greater, create a 4/4 blue and "
    "red Elemental creature token. If that spell's mana value is 10 or greater, ~ deals 10 damage to an opponent chosen at random.": [
        triggered(
            MAGECRAFT,
            "Act(act: Scry, count: N(1))",
            when(
                "Compare(ManaValue(Triggering), Ge, N(5))",
                [f"Create(token: {token(4, 4, 'Blue, Red', 'Elemental')})"],
            ),
            when(
                "Compare(ManaValue(Triggering), Ge, N(10))",
                [
                    'Choose(from: [Opponent], random: true, slot: "p")',
                    'Damage(to: Slot("p"), amount: N(10))',
                ],
            ),
        )
    ],
    # Extus, Oriq Overlord
    "Whenever you cast or copy an instant or sorcery spell, return target nonlegendary creature card from your graveyard to your hand.": [
        triggered(
            MAGECRAFT,
            "Move(what: Target(0), to: Hand)",
            targets=f"(what: [{YARD}, {CREATURE}, Not(Supertype(Legendary))])",
        )
    ],
    # Lumbering Megasloth
    "This spell costs {1} less to cast for each counter among players and permanents.": [
        'CostChange(by: Less(mana: "{1}"), times: Sum([AllCounters(Players), AllCounters(All([]))]))'
    ],
    # Zimone, All-Questioning
    "At the beginning of your end step, if a land entered the battlefield under your control this turn and you control a prime number "
    "of lands, create Primo, the Indivisible, a legendary 0/0 green and blue Fractal creature token, then put that many +1/+1 counters "
    "on it.": [
        triggered(
            "Step(step: End, whose: You)",
            'Create(token: New(name: Some("Primo, the Indivisible"), colors: [Green, Blue], supertypes: [Legendary], '
            'types: [Creature], subtypes: ["Fractal"], power: N(0), toughness: N(0)), slot: "made")',
            f'PutCounters(kind: "+1/+1", count: Count(All([{LAND}, {MINE}])), on: Slot("made"))',
            more=f"only_if: AllOf([Happened(when: Moves(what: [{LAND}, {MINE}], to: Battlefield)), AnyOf(["
            + ", ".join(
                f"Compare(Count(All([{LAND}, {MINE}])), Eq, N({n}))"
                for n in range(2, 200)
                if all(n % d for d in range(2, n))
            )
            + "])]), ",
        )
    ],
    # Rift Elemental
    "{1}{R}, Remove a time counter from a permanent you control or suspended card you own: ~ gets +2/+0 until end of turn.": [
        activated(
            f'Mana("{{1}}{{R}}"), RemoveCounters(kinds: ["time"], from: [OneOf([AllOf([In(Battlefield), {MINE}]), '
            "AllOf([In(Exile), OwnedBy(You), Has(Suspend)])])])",
            "Lasting(what: This, does: [Boost(power: N(2))])",
        )
    ],
    # Codie, Vociferous Codex
    "{4}, {T}: Add {W}{U}{B}{R}{G}. When you next cast a spell this turn, exile cards from the top of your library until you exile an "
    "instant or sorcery card with lesser mana value. Until end of turn, you may cast that card without paying its mana cost. Put each "
    "other card exiled this way on the bottom of your library in a random order.": [
        activated(
            'Mana("{4}"), Tap',
            "AddMana([White, Blue, Black, Red, Green])",
            "Delayed(this_turn: true, next: true, ability: (when: Casts(who: You), body: (effects: ["
            f'ExileUntil(until: [{CARDS}, ManaValue(Lt, ManaValue(Triggering))], slot: "it", all: "all"), '
            + rules(f"MayPlay(what: Those({IT}, [Not(Type(Land))]), {FREELY})")
            + f", Move(what: Those({ALL}, [In(Exile), Not(Among({IT}))]), to: Library, bottom: true, random: true)])))",
        )
    ],
    # Edgar's Awakening
    "When you discard this card, you may pay {B}. When you do, return target creature card from your graveyard to your hand.": [
        triggered(
            "Discards(who: You, what: [This])",
            'MayPay(cost: [Mana("{B}")], then: [Reflexive(body: (targets: [(what: '
            f"[{YARD}, {CREATURE}])], effects: [Move(what: Target(0), to: Hand)]))])",
            more="zone: Graveyard, ",
        )
    ],
    # Three Dog, Galaxy News DJ
    "Whenever you attack, you may pay {2} and sacrifice an Aura attached to ~. When you sacrifice an Aura this way, for each other "
    "attacking creature you control, create a token that's a copy of that Aura attached to that creature.": [
        triggered(
            ATTACKED,
            'MayPay(cost: [Mana("{2}"), Sacrifice(what: [Subtype("Aura"), AttachedTo([This])], slot: "gone")], then: ['
            f'Reflexive(body: (effects: [ForEach(what: All([{CREATURE}, Attacking, Other, {MINE}]), slot: "one", do: ['
            f'Create(token: CopyOf(of: {GONE}), attached: Some(Slot("one")))])]))])',
        )
    ],
    # Icewrought Sentry
    "Whenever you tap an untapped creature an opponent controls, ~ gets +2/+1 until end of turn.": [
        triggered(
            f"Tapped(what: [{CREATURE}, ControlledBy(Opponents)], by: You)",
            "Lasting(what: This, does: [Boost(power: N(2), toughness: N(1))])",
        )
    ],
    # Arbiter of the Ideal
    "Whenever ~ becomes untapped, reveal the top card of your library. If it's an artifact, creature, or land card, you may put it "
    "onto the battlefield with a manifestation counter on it. That permanent is an enchantment in addition to its other types.": [
        triggered(
            "Untapped(what: [This])",
            'Note(what: Top(), slot: "it")',
            f"Reveal(what: {IT})",
            when(
                f"Is({IT}, [OneOf([Type(Artifact), {CREATURE}, {LAND}])])",
                [
                    f'May(then: [Move(what: {IT}, to: Battlefield, counters: [("manifestation", N(1))], being: [CardTypes(types: '
                    "[Enchantment], keep: true)])])"
                ],
            ),
        )
    ],
    # Songcrafter Mage
    "When ~ enters, target instant or sorcery card in your graveyard gains harmonize until end of turn. Its harmonize cost is equal to its mana cost.": [
        triggered(
            ENTERS,
            "Lasting(what: Target(0), does: [Gain([Named(word: Harmonize, cost: [ManaCostOf(of: This)])])])",
            targets=f"(what: [{YARD}, {CARDS}])",
        )
    ],
    # Rosheen Meanderer
    "{T}: Add {C}{C}{C}{C}. Spend this mana only on costs that contain {X}.": [
        activated("Tap", "AddManaOf(choices: These([Colorless]), count: N(4), only: [ForX])")
    ],
    # Elfhame Druid
    "{T}: Add {G}{G}. Spend this mana only to cast kicked spells.": [
        activated(
            "Tap",
            'AddManaOf(choices: These([Green]), count: N(2), only: [Cast([PaidFor("Kicker")])])',
        )
    ],
    # Consume Spirit
    "Spend only black mana on X.": ["XOnly(Black)"],
    # Simic Manipulator
    "{T}, Remove one or more +1/+1 counters from ~: Gain control of target creature with power less than or equal to the number of "
    "+1/+1 counters removed this way.": [
        activated(
            'Tap, RemoveCounters(kinds: ["+1/+1"], count: X), XIs(Ge, N(1))',
            "Lasting(what: Target(0), does: [Control(You)], until: Forever)",
            targets=f"(what: [{CREATURE}, Power(Le, X)])",
        )
    ],
    # Timesifter
    "At the beginning of each upkeep, each player exiles the top card of their library. The player who exiled the card with the greatest "
    "mana value takes an extra turn after this one. If two or more players' cards are tied for greatest, the tied players repeat this "
    "process until the tie is broken.": [
        triggered(
            "Step(step: Upkeep, whose: Players)",
            'Note(what: Players, slot: "still")',
            'Process(does: [Move(what: Top(of: Slot("still")), to: Exile, slot: "cards"), '
            'Note(what: Owner(Those(Slot("cards"), [ManaValue(Eq, Highest(ManaValue, Slot("cards")))])), slot: "still")], '
            'again: Compare(Count(Slot("still")), Ge, N(2)))',
            'ExtraTurn(who: Slot("still"))',
        )
    ],
    # Storm, Windrider
    "Whenever you cast a spell that targets one or more creatures, those creatures gain flying until end of turn.": [
        triggered(
            f"Casts(who: You, what: [Targets([In(Battlefield), {CREATURE}])])",
            f"Lasting(what: Those(TargetsOf(Triggering), [In(Battlefield), {CREATURE}]), does: [Gain([Keyword(Flying)])])",
        )
    ],
    "Creatures with flying can't attack you or block creatures you control.": [
        "Cant(what: Attack(what: [Type(Creature), Has(Flying)], whom: You))",
        f"Cant(what: Block(what: [Type(Creature), Has(Flying)], whom: [{CREATURE}, {MINE}]))",
    ],
    # Unnatural Selection and Imagecrafter
    "{1}: Choose a creature type other than Wall. Target creature becomes that type until end of turn.": [
        activated('Mana("{1}")', *(OTHER_KIND := [
            'ChooseWord(from: Any(CreatureType), except: [Subtype("Wall")], slot: "type")',
            'Lasting(what: Target(0), does: [ChosenType(slot: "type")])',
        ]), targets=f"(what: [{CREATURE}])")
    ],
    "{T}: Choose a creature type other than Wall. Target creature becomes that type until end of turn.": [
        activated("Tap", *OTHER_KIND, targets=f"(what: [{CREATURE}])")
    ],
    # Vengeful Pharaoh
    "Whenever combat damage is dealt to you or a planeswalker you control, if this card is in your graveyard, destroy target attacking "
    "creature, then put this card on top of your library.": [
        triggered(
            f"Damage(source: [], to: [OneOf([AllOf([Player, Among(You)]), AllOf([Type(Planeswalker), {MINE}])])], combat_only: true)",
            "Destroy(Target(0))",
            "Move(what: Those(This, [In(Graveyard)]), to: Library)",
            targets=f"(what: [{CREATURE}, Attacking])",
            more="zone: Graveyard, together: true, only_if: Is(This, [In(Graveyard)]), ",
        )
    ],
    # Quicksilver Fountain, in two lines
    "At the beginning of each player's upkeep, that player puts a flood counter on target non-Island land they control of their "
    "choice. That land is an Island for as long as it has a flood counter on it.": [
        triggered(
            "Step(step: Upkeep, whose: Players)",
            'PutCounters(kind: "flood", on: Target(0))',
            'Lasting(what: Target(0), does: [Subtypes(types: ["Island"])], until: While(Is(Slot("#those"), [HasCounter("flood")])))',
            targets=f'(what: [{LAND}, Not(Subtype("Island")), ControlledBy({HERS})], by: {HERS})',
        )
    ],
    "At the beginning of each end step, if all lands on the battlefield are Islands, remove all flood counters from them.": [
        triggered(
            AT_END,
            f'RemoveCounters(kind: "flood", from: All([{LAND}]))',
            more=f'only_if: Not(Exists([{LAND}, Not(Subtype("Island"))])), ',
        )
    ],
    # Mischievous Quanar
    "{3}{U}{U}: Turn ~ face down.": [activated('Mana("{3}{U}{U}")', "TurnFaceDown(This)")],
    "When ~ is turned face up, copy target instant or sorcery spell. You may choose new targets for that copy.": [
        triggered(
            "TurnedFaceUp(what: [This])",
            "Copy(what: Target(0), new_targets: true)",
            targets=f"(what: [In(Stack), Spell, {CARDS}])",
        )
    ],
    # Reaping Willow and Loch Mare, in three lines
    "{1}{W/B}, Remove two counters from ~: Return target creature card with mana value 3 or less from your graveyard to the "
    "battlefield. Activate only as a sorcery.": [
        activated(
            'Mana("{1}{W/B}"), RemoveCounters(count: N(2), from: [This], among: true)',
            "Move(what: Target(0), to: Battlefield)",
            targets=f"(what: [{YARD}, {CREATURE}, ManaValue(Le, N(3))])",
            more="sorcery_speed: true, ",
        )
    ],
    "{2}{U}, Remove two counters from ~: Tap target creature. Put a stun counter on it.": [
        activated(
            'Mana("{2}{U}"), RemoveCounters(count: N(2), from: [This], among: true)',
            "Tap(Target(0))",
            'PutCounters(kind: "stun", on: Target(0))',
            targets=f"(what: [{CREATURE}])",
        )
    ],
    # Blazing Shoal
    "You may exile a red card with mana value X from your hand rather than pay this spell's mana cost.": [
        "AlternativeCost(cost: [Exile(what: [In(Hand), Color(Red), Other, ManaValue(Eq, X)])])"
    ],
    # Garruk's Harbinger
    "Whenever ~ deals combat damage to a player or planeswalker, look at that many cards from the top of your library. You may reveal a "
    "creature card or Garruk planeswalker card from among them and put it into your hand. Put the rest on the bottom of your library in "
    "a random order.": [
        triggered(
            "Damage(source: [This], to: [OneOf([Player, Type(Planeswalker)])], combat_only: true)",
            look("TriggeringAmount"),
            'Choose(from: [In(Library), Among(Slot("top")), OneOf([Type(Creature), AllOf([Subtype("Garruk"), '
            'Type(Planeswalker)])])], min: N(0), slot: "one")',
            'Reveal(what: Slot("one"))',
            'Move(what: Slot("one"), to: Hand)',
            'Move(what: Those(Slot("top"), [In(Library), Not(Among(Slot("one")))]), to: Library, bottom: true, random: true)',
        )
    ],
    # Dire Blunderbuss
    'Equipped creature gets +3/+0 and has "Whenever ~ attacks, you may sacrifice an artifact other than Dire Blunderbuss. When you do, '
    '~ deals damage equal to its power to target creature."': [
        "Static(what: [Among(Host(This))], does: [Boost(power: N(3)), Gain(["
        + triggered(
            "Attacks(what: [This])",
            f"MayPay(cost: [Sacrifice(what: [Type(Artifact), {MINE}, Not(Among(Giver))])], then: [Reflexive(body: (targets: "
            f"[(what: [{CREATURE}])], effects: [Damage(to: Target(0), amount: Power(This))]))])",
        )
        + "])])"
    ],
    # Prized Amalgam
    "Whenever a creature enters, if it entered from your graveyard or you cast it from your graveyard, return this card from your graveyard "
    "to the battlefield tapped at the beginning of the next end step.": [
        triggered(
            f"AnyOf([Moves(what: [{CREATURE}, OwnedBy(You)], from: Graveyard, to: Battlefield), "
            f"Moves(what: [{CREATURE}, OwnedBy(You), WasCast(You), WasCastFrom(Graveyard)], to: Battlefield)])",
            f"Delayed(ability: (when: {AT_END}, body: (effects: [Move(what: Those(This, [In(Graveyard)]), to: Battlefield, tapped: "
            "true)])))",
            more="zone: Graveyard, ",
        )
    ],
    # Gunner Conscript, in two lines
    **{
        f"When ~ dies, if it was {how}, create a Junk token.": [
            triggered(
                f'Moves(what: [This, Among(Host(All([Subtype("{kind}")])))], from: Battlefield, to: Graveyard)',
                "Create(token: Named(Junk))",
            )
        ]
        for how, kind in (("enchanted", "Aura"), ("equipped", "Equipment"))
    },
    # Molten Disaster
    "If this spell was kicked, it has split second.": [
        'Static(what: [This], zone: Stack, only_if: Paid("Kicker"), does: [Gain([Keyword(SplitSecond)])])'
    ],
    # Chandra's Spitfire and others with what isn't dealt in combat
    "Whenever an opponent is dealt noncombat damage, ~ gets +3/+0 until end of turn.": [
        triggered(
            "Damage(source: [], to: [Opponent], combat: false)",
            "Lasting(what: This, does: [Boost(power: N(3))])",
            more="together: true, ",
        )
    ],
    "Whenever an opponent is dealt noncombat damage, put a +1/+1 counter on ~.": [
        triggered(
            "Damage(source: [], to: [Opponent], combat: false)",
            'PutCounters(kind: "+1/+1", on: This)',
            more="together: true, ",
        )
    ],
    "Whenever one or more opponents are dealt noncombat damage, creatures you control get +1/+0 until end of turn.": [
        triggered(
            "Damage(source: [], to: [Opponent], combat: false)",
            f"Lasting(what: All([{CREATURE}, {MINE}]), does: [Boost(power: N(1))])",
            more="together: true, to_all: true, ",
        )
    ],
    "Whenever a source you control deals noncombat damage to an opponent, ~ gets +1/+0 and gains double strike until end of turn.": [
        triggered(
            f"Damage(source: [{MINE}], to: [Opponent], combat: false)",
            "Lasting(what: This, does: [Boost(power: N(1)), Gain([Keyword(DoubleStrike)])])",
        )
    ],
    # Ormos, Archive Keeper, in two lines
    "If you would draw a card while your library has no cards in it, instead put five +1/+1 counters on ~.": [
        "Replace(would: Draw(who: You), only_if: Compare(CardsIn(Library, You), Eq, N(0)), "
        'does: [Do([PutCounters(kind: "+1/+1", count: N(5), on: This)])])'
    ],
    "{1}{U}{U}, Discard three cards with different names: Draw five cards.": [
        activated(
            'Mana("{1}{U}{U}"), Discard(what: [], count: N(3), together: [DifferentNames])',
            "Draw(who: You, count: N(5))",
        )
    ],
    # Helm of Kaldra
    "{1}: If you control Equipment named ~, Sword of Kaldra, and Shield of Kaldra, create Kaldra, a legendary 4/4 colorless "
    "Avatar creature token. Attach those Equipment to it.": [
        activated(
            'Mana("{1}")',
            when(
                "AllOf(["
                + ", ".join(
                    f'Exists([Subtype("Equipment"), {MINE}, Named("{k} of Kaldra")])'
                    for k in ("Helm", "Sword", "Shield")
                )
                + "])",
                [
                    'Create(token: New(name: Some("Kaldra"), supertypes: [Legendary], types: [Creature], subtypes: ["Avatar"], '
                    'power: N(4), toughness: N(4)), slot: "made")',
                    f'Attach(what: All([Subtype("Equipment"), {MINE}, OneOf([Named("Helm of Kaldra"), Named("Sword of Kaldra"), '
                    'Named("Shield of Kaldra")])]), to: Slot("made"))',
                ],
            ),
        )
    ],
    # Choreographed Sparks is in PARTS; Decree of Annihilation
    "This spell can't be copied.": ["Cant(what: BeCopied([This]))"],
    "When you cycle this card, destroy all lands.": [
        triggered("Does(act: Cycle, what: [This])", f"Destroy(All([{LAND}]))")
    ],
    # Preston Garvey, Minuteman
    "At the beginning of combat on your turn, create a green Aura enchantment token named Settlement attached to up to one target land "
    "you control. It has enchant land and \"Enchanted land has '{T}: Add one mana of any color.'\"": [
        triggered(
            "Step(step: BeginCombat, whose: You)",
            when(
                "Is(Target(0), [])",
                [
                    'Create(token: New(name: Some("Settlement"), colors: [Green], types: [Enchantment], subtypes: ["Aura"], '
                    f"abilities: [Enchant([{LAND}]), Static(what: [Among(Host(This))], does: [Gain([Activated(cost: [Tap], body: "
                    "(effects: [AddManaOf(choices: AnyColor)]))])])]), attached: Some(Target(0)))"
                ],
            ),
            targets=f"(what: [{LAND}, {MINE}], min: N(0))",
        )
    ],
}  # fmt: skip


@line_rule(r"(.+)")
def whole_line(p: Parser, m: re.Match[str]) -> list[str]:
    if not (does := LINES.get(m[1])):
        raise Refused(m[1])
    p.x_said |= bool(re.search(r"\bX\b", str(does)))
    return does


PARTS: Table = {
    # Choreographed Sparks
    'copy target creature spell you control. The copy gains haste and "At the beginning of the end step, sacrifice this token."': (
        "",
        [f"(what: [In(Stack), Spell, {CREATURE}, {MINE}])"],
        [
            'Copy(what: Target(@0), slot: "copies")',
            f'Lasting(what: Slot("copies"), does: [Gain([Keyword(Haste), Triggered(when: {AT_END}, body: (effects: [Sacrifice(who: '
            "You, what: [This])]))])], until: Forever)",
        ],
    ),
    # Power Sink
    "counter target spell unless its controller pays {X}. If that player doesn't, they tap all lands with mana abilities they control "
    "and lose all unspent mana": (
        "",
        ["(what: [In(Stack), Spell])"],
        [
            'Note(what: Controller(Target(0)), slot: "p")',
            'MayPay(who: Slot("p"), cost: [Generic({X})], or_else: [Counter(Target(0)), Tap(All([Type(Land), HasManaAbility, '
            'ControlledBy(Slot("p"))])), TakeMana(from: Slot("p"))])',
        ],
    ),
    # Inside Information
    "exile the top X cards of target opponent's library. You may play those cards this turn. If you cast a spell this way, pay life "
    "equal to its mana value rather than pay its mana cost": (
        "",
        ["(what: [Opponent])"],
        [
            'Move(what: Top(of: Target(0), count: {X}), to: Exile, slot: "it")',
            rules(
                f"MayPlay(what: Those({IT}, [{LAND}]))",
                f"MayPlay(what: Those({IT}, [Not({LAND})]), paying: Some([Life(ManaValue(This))]))",
            ),
        ],
    ),
    # Capital Punishment
    "starting with you, each player votes for death or taxes. Each opponent sacrifices a creature of their choice for each death vote "
    "and discards a card for each taxes vote": (
        "",
        [],
        [
            'Vote(Words(["death", "taxes"]))',
            f'Sacrifice(who: Opponents, what: [{CREATURE}], count: Stored("death"))',
            'Discard(who: Opponents, count: Stored("taxes"))',
        ],
    ),
    # Fire Lord Ozai, in two parts
    "you may sacrifice another creature. If you do, add an amount of {R} equal to the sacrificed creature's power. Until end of combat, "
    "you don't lose this mana as steps end": (
        "Attacks(",
        [],
        [
            f'MayPay(cost: [Sacrifice(what: [{CREATURE}, Other, {MINE}], slot: "gone")], then: [AddManaOf(choices: These([Red]), '
            f"count: Power({GONE}), keep: Some(EndOfCombat))])"
        ],
    ),
    "exile the top card of each opponent's library. Until end of turn, you may play one of those cards without paying its mana cost": (
        "",
        [],
        [
            'Move(what: Top(of: Opponents), to: Exile, slot: "it")',
            rules(f"MayPlay(what: {IT}, once: true, {FREELY})"),
        ],
    ),
    # Illuna, Apex of Wishes
    "exile cards from the top of your library until you exile a nonland permanent card. Put that card onto the battlefield or into your "
    "hand": (
        "",
        [],
        [
            f'ExileUntil(until: [Not({LAND}), {LASTS}], slot: "it", all: "all")',
            f"May(then: [Move(what: {IT}, to: Battlefield)], or_else: [Move(what: {IT}, to: Hand)])",
        ],
    ),
    # Hide in Plain Sight
    "look at the top five cards of your library, cloak two of them, and put the rest on the bottom of your library in a random order": (
        "",
        [],
        [
            look("N(5)"),
            'Choose(from: [In(Library), Among(Slot("top"))], min: N(2), max: N(2), slot: "it")',
            f"Move(what: {IT}, to: Battlefield, face_down: (cloak: true))",
            f'Move(what: Those(Slot("top"), [In(Library), Not(Among({IT}))]), to: Library, bottom: true, random: true)',
        ],
    ),
    # Bioshift
    "move any number of +1/+1 counters from target creature onto another target creature with the same controller": (
        "",
        [f"(what: [{CREATURE}])", f"(what: [{CREATURE}, Not(Among(Target(0))), ControlledBy(Controller(Target(0)))])"],
        [
            'ChooseNumber(max: Counters("+1/+1", Target(0)), slot: "n")',
            'MoveCounters(kind: "+1/+1", count: Stored("n"), from: Target(0), onto: Target(1))',
        ],
    ),
    # Vault 21: House Gambit
    "reveal up to five nonland cards from your hand. For each of those cards that has the same mana value as another card revealed this "
    "way, create a Treasure token": (
        "",
        [],
        [
            f'Choose(from: [In(Hand), OwnedBy(You), Not({LAND})], min: N(0), max: N(5), slot: "it")',
            f"Reveal(what: {IT})",
            f'ForEach(what: {IT}, slot: "one", do: ['
            + when(
                f'Compare(Count(Those({IT}, [ManaValue(Eq, ManaValue(Slot("one")))])), Ge, N(2))',
                ['Remember(slot: "many", value: Sum([Stored("many"), N(1)]))'],
            )
            + "])",
            'Create(token: Named(Treasure), count: Stored("many"))',
        ],
    ),
    # The Phasing of Zhalfir
    "destroy all creatures. For each creature destroyed this way, its controller creates a 2/2 black Phyrexian creature token": (
        "",
        [],
        [
            f"Destroy(All([{CREATURE}]))",
            'ThisWay("gone")',
            f'ForEach(what: Players, slot: "p", do: [Create(who: Slot("p"), count: Count(Those({GONE}, [ControlledBy(Slot("p"))])), '
            f"token: {token(2, 2, 'Black', 'Phyrexian')})])",
        ],
    ),
    "another target nonland permanent phases out. It can't phase in for as long as you control ~": (
        "",
        [f"(what: [Not({LAND}), Other])"],
        [
            'Note(what: Target(0), slot: "it")',
            f"Phase(out: {IT})",
            f"Rules(rules: [Cant(what: PhaseIn([Among({IT})]))], until: While(Is(This, [{MINE}])))",
        ],
    ),
    # Avenge
    "destroy all creatures. You gain 1 life for each creature destroyed this way": (
        "",
        [],
        [
            f"Destroy(All([{CREATURE}]))",
            'ThisWay("gone")',
            f"GainLife(who: You, amount: Count({GONE}))",
        ],
    ),
    # Ecstatic Beauty
    "put four time counters on each of those cards that has suspend": (
        "",
        [],
        [
            f'PutCounters(kind: "time", count: N(4), on: Those({IT}, [In(Exile), Has(Suspend)]))',
        ],
    ),
    # Daretti, Ingenious Iconoclast
    "choose target artifact card in a graveyard or artifact on the battlefield. Create three tokens that are copies of it": (
        "",
        ["(what: [Type(Artifact), OneOf([In(Graveyard), In(Battlefield)])])"],
        ["Create(token: CopyOf(of: Target(0)), count: N(3))"],
    ),
    # Indulge, and Excess
    "whenever a creature you control attacks this turn, create a 1/1 green and white Citizen creature token that's tapped and "
    "attacking": (
        "",
        [],
        [
            f"Delayed(this_turn: true, ability: (when: Attacks(what: [{CREATURE}, {MINE}]), body: (effects: [Create(token: "
            f"{token(1, 1, 'Green, White', 'Citizen')}, tapped: true, combat: Attacking())])))"
        ],
    ),
    "create a Treasure token for each creature you controlled that dealt combat damage to a player this turn": (
        "",
        [],
        [
            f"Create(token: Named(Treasure), count: HowMany(when: Damage(source: [{CREATURE}, {MINE}], to: [Player], combat_only: "
            "true)))"
        ],
    ),
    # Vault 112: Sadistic Simulation
    "pay any amount of {E}. If you paid one or more {E} this way, shuffle your library, then exile that many cards from the top. You may "
    "play one of those cards without paying its mana cost": (
        "",
        [],
        [
            'ChooseNumber(max: Counters("energy", You), slot: "n")',
            when(
                'Compare(Stored("n"), Ge, N(1))',
                [
                    'MayPay(must: true, cost: [Energy(Stored("n"))], then: [Shuffle(), Move(what: Top(count: Stored("n")), to: Exile, '
                    f'slot: "it"), CastFree(what: {IT}, play: true)])'
                ],
            ),
        ],
    ),
    # Estrid, the Masked, in two parts
    "create a white Aura enchantment token named Mask attached to another target permanent. The token has enchant permanent and umbra "
    "armor": (
        "",
        ["(what: [Other])"],
        [
            'Create(token: New(name: Some("Mask"), colors: [White], types: [Enchantment], subtypes: ["Aura"], abilities: [Enchant([]), '
            "Keyword(UmbraArmor)]), attached: Some(Target(0)))"
        ],
    ),
    "return all non-Aura enchantment cards from your graveyard to the battlefield, then do the same for Aura cards": (
        "",
        [],
        [
            f'Move(what: All([{YARD}, Type(Enchantment), Not(Subtype("Aura"))]), to: Battlefield)',
            f'Move(what: All([{YARD}, Subtype("Aura")]), to: Battlefield)',
        ],
    ),
    # Urza Assembles the Titans, in two parts
    "scry 4, then you may reveal the top card of your library. If a planeswalker card is revealed this way, put it into your hand": (
        "",
        [],
        [
            "Act(act: Scry, count: N(4))",
            'Note(what: Top(), slot: "it")',
            f"May(then: [Reveal(what: {IT}), "
            + when(f"Is({IT}, [Type(Planeswalker)])", [f"Move(what: {IT}, to: Hand)"])
            + "])",
        ],
    ),
    "you may activate the loyalty abilities of planeswalkers you control twice this turn rather than only once": (
        "",
        [],
        [rules(f"LoyaltyMore(what: [Type(Planeswalker), {MINE}], n: 1)")],
    ),
    # Braids's Frightful Return
    "target opponent may sacrifice a nonland, nontoken permanent of their choice. If they don't, they lose 2 life and you draw a card": (
        "",
        ["(what: [Opponent])"],
        [
            f"MayPay(who: Target(0), cost: [Sacrifice(what: [Not({LAND}), Not(Token)])], or_else: [LoseLife(who: Target(0), amount: "
            "N(2)), Draw(who: You)])"
        ],
    ),
    # Fiery Annihilation
    "~ deals 5 damage to target creature. Exile up to one target Equipment attached to that creature. If that creature would die this "
    "turn, exile it instead": (
        "",
        [
            f"(what: [{CREATURE}])",
            '(what: [Subtype("Equipment"), AttachedTo([Among(Target(0))])], min: N(0))',
        ],
        [
            "Damage(to: Target(0), amount: N(5))",
            "Move(what: Target(1), to: Exile)",
            rules(
                "Replace(would: Move(what: [Among(Target(0))], from: Battlefield, to: Graveyard), does: [To(zone: Exile)])"
            ),
        ],
    ),
    # Decree of Annihilation
    "exile all artifacts, creatures, and lands from the battlefield, all cards from all graveyards, and all cards from all hands": (
        "",
        [],
        [
            f"Move(what: Each([All([OneOf([Type(Artifact), {CREATURE}, {LAND}])]), All([In(Graveyard)]), All([In(Hand)])]), to: Exile)"
        ],
    ),
    # Open the Omenpaths
    "add two mana of any one color and two mana of any other color. Spend this mana only to cast creature or enchantment spells": (
        "",
        [],
        [
            'ChooseWord(from: Any(Color), slot: "a")',
            'ChooseWord(from: Any(Color), other_than: ["a"], slot: "b")',
            *(
                f'AddManaOf(choices: Chosen("{k}"), count: N(2), only: [Cast([OneOf([{CREATURE}, Type(Enchantment)])])])'
                for k in "ab"
            ),
        ],
    ),
    # Torgaar, Famine Incarnate
    "up to one target player's life total becomes half their starting life total, rounded down": (
        "Moves(",
        ["(what: [Player], min: N(0))"],
        ["SetLife(who: Target(0), to: Half(of: StartingLife))"],
    ),
    # The Master, Gallifrey's End
    "you may exile it. If you do, choose an opponent with the most life among your opponents. That player faces a villainous choice — "
    "They lose 4 life, or you create a token that's a copy of that card": (
        "Moves(",
        [],
        [
            'MayPay(cost: [Exile(what: [In(Graveyard), Among(Now(Triggering))], slot: "gone")], then: ['
            'Choose(from: [Opponent, Life(Eq, Most(of: Opponents, each: Life(Slot("it"))))], slot: "p"), '
            'VillainousChoice(who: Slot("p"), slot: "they", options: [[LoseLife(who: Slot("they"), amount: N(4))], '
            f"[Create(token: CopyOf(of: Now({GONE})))]])])"
        ],
    ),
    # Chandra, Flame's Catalyst, in two parts
    "you may cast target red instant or sorcery card from your graveyard. If that spell would be put into your graveyard, exile it "
    "instead": (
        "",
        [f"(what: [{YARD}, Color(Red), {CARDS}])"],
        [
            'CastPaying(what: Target(0), slot: "spell")',
            rules(
                'Replace(would: Move(what: [Among(Slot("spell"))], to: Graveyard), does: [To(zone: Exile)])',
                more=", until: Forever",
            ),
        ],
    ),
    "until end of turn, you may cast spells from your hand without paying their mana costs": (
        "",
        [],
        [rules("MayPayFor(who: You, from: [Hand], cost: [])")],
    ),
    # Kaya, Orzhov Usurper, in two parts
    "exile up to two target cards from a single graveyard. You gain 2 life if at least one creature card was exiled this way": (
        "",
        ["(what: [In(Graveyard)], min: N(0), max: N(2), together: [SamePlayer])"],
        [
            'Move(what: Target(0), to: Exile, slot: "gone")',
            when(some(f"Those({GONE}, [{CREATURE}])"), ["GainLife(who: You, amount: N(2))"]),
        ],
    ),
    "~ deals damage to target player equal to the number of cards that player owns in exile and you gain that much life": (
        "",
        ["(what: [Player])"],
        [
            'Remember(slot: "n", value: Count(All([In(Exile), OwnedBy(Target(0))])))',
            'Damage(to: Target(0), amount: Stored("n"))',
            'GainLife(who: You, amount: Stored("n"))',
        ],
    ),
    # Kellan, Planar Trailblazer, in two parts
    'if ~ is a Scout, it becomes a Human Faerie Detective and gains "Whenever Kellan deals combat damage to a player, exile the top card of '
    'your library. You may play that card this turn."': (
        "",
        [],
        [
            when(
                'Is(This, [Subtype("Scout")])',
                [
                    'Lasting(what: This, does: [Subtypes(types: ["Human", "Faerie", "Detective"]), Gain([Triggered(when: '
                    "Damage(source: [This], to: [Player], combat_only: true), body: (effects: [Move(what: Top(), to: Exile, slot: "
                    f'"it"), {rules(f"MayPlay(what: {IT})")}]))])], until: Forever)'
                ],
            )
        ],
    ),
    "if ~ is a Detective, it becomes a 3/2 Human Faerie Rogue and gains double strike": (
        "",
        [],
        [
            when(
                'Is(This, [Subtype("Detective")])',
                [
                    'Lasting(what: This, does: [Subtypes(types: ["Human", "Faerie", "Rogue"]), Base(power: N(3), toughness: N(2)), '
                    "Gain([Keyword(DoubleStrike)])], until: Forever)"
                ],
            )
        ],
    ),
    # Will Kenrith
    "target player draws two cards. Until your next turn, instant, sorcery, and planeswalker spells that player casts cost {2} less to "
    "cast": (
        "",
        ["(what: [Player])"],
        [
            "Draw(who: Target(0), count: N(2))",
            rules(
                "CostChange(of: Spells(cast_by: Target(0), what: [OneOf([Type(Instant), Type(Sorcery), Type(Planeswalker)])]), by: "
                'Less(mana: "{2}"))',
                more=", until: NextTurn(You)",
            ),
        ],
    ),
    # Goblin Game
    "each player hides at least one item, then all players reveal them simultaneously. Each player loses life equal to the number of "
    "items they revealed. The player who revealed the fewest items then loses half their life, rounded up. If two or more players are "
    "tied for fewest, each loses half their life, rounded up": (
        "",
        [],
        [
            'ChooseNumber(secret: true, who: Players, min: 1, max: N(1000), slot: "n")',
            'LoseLife(who: Players, amount: NumberOf("n", Slot("them")))',
            'LoseLife(who: All([Player, Not(ChoseNumber("n", Gt, Times(-1, Most(of: Players, each: Times(-1, NumberOf("n", '
            'Slot("it")))))))]), amount: Half(of: Life(Slot("them")), up: true))',
        ],
    ),
    # Volcanic Offering, in two parts
    "destroy target nonbasic land you don't control and target nonbasic land of an opponent's choice you don't control": (
        "",
        [
            f"(what: [{LAND}, Not(Supertype(Basic)), Not({MINE})])",
            f"(what: [{LAND}, Not(Supertype(Basic)), Not({MINE})], by: Opponents)",
        ],
        ["Destroy(Each([Target(0), Target(1)]))"],
    ),
    "~ deals 7 damage to target creature you don't control and 7 damage to target creature of an opponent's choice you don't control": (
        "also",
        [f"(what: [{CREATURE}, Not({MINE})])", f"(what: [{CREATURE}, Not({MINE})], by: Opponents)"],
        ["Damage(to: Each([Target(2), Target(3)]), amount: N(7))"],
    ),
    # Too Evil to Stay Dead
    "choose target creature card in your graveyard with mana value 4 or less. If this spell was cast using teamwork, instead choose "
    "target creature card in your graveyard. Return the chosen card to the battlefield": (
        "",
        [f'(what: [{YARD}, {CREATURE}, ManaValue(Le, If(Paid("Teamwork"), N(1000), N(4)))])'],
        ["Move(what: Target(0), to: Battlefield)"],
    ),
    # Nick Fury, Agent of S.H.I.E.L.D.
    "look at the top seven cards of your library. You may put a Hero, Equipment, or Vehicle card from among them onto the battlefield. "
    "If it's a double-faced card, you may transform it. Put the rest on the bottom of your library in a random order": (
        "",
        [],
        [
            look("N(7)"),
            'Choose(from: [In(Library), Among(Slot("top")), OneOf([Subtype("Hero"), Subtype("Equipment"), Subtype("Vehicle")])], min: '
            'N(0), slot: "it")',
            f'Move(what: {IT}, to: Battlefield, slot: "new")',
            when(
                'Is(Slot("new"), [In(Battlefield), DoubleFaced])',
                ['May(then: [Transform(Slot("new"))])'],
            ),
            'Move(what: Those(Slot("top"), [In(Library)]), to: Library, bottom: true, random: true)',
        ],
    ),
    # Ms. Marvel, Kamala Khan
    "until end of turn, ~ gains \"Ms. Marvel's base power is equal to the number of cards in your hand.\"": (
        "",
        [],
        ["Lasting(what: This, does: [Gain([Static(what: [This], does: [Base(power: HandSize(You))])])])"],
    ),
    # Unexpectedly Absent
    "put target nonland permanent into its owner's library just beneath the top X cards of that library": (
        "",
        [f"(what: [Not({LAND})])"],
        ["Move(what: Target(0), to: Library, beneath: {X})"],
    ),
    # Rowan Kenrith
    'target player gets an emblem with "Whenever you activate an ability that isn\'t a mana ability, copy it. You may choose new targets '
    'for the copy."': (
        "",
        ["(what: [Player])"],
        [
            "Emblem(who: Target(0), abilities: ["
            + triggered("Activates(who: You)", "Copy(what: TriggeringOther, new_targets: true)")
            + "])"
        ],
    ),
    # Founding the Third Path, in two parts
    "you may cast an instant or sorcery spell with mana value 1 or 2 from your hand without paying its mana cost": (
        "",
        [],
        [
            f"CastFree(what: All([In(Hand), OwnedBy(You)]), only: [{CARDS}, ManaValue(Ge, N(1)), ManaValue(Le, N(2))])"
        ],
    ),
    # Radiate
    "choose target instant or sorcery spell that targets only a single permanent or player. Copy that spell for each other permanent or "
    "player the spell could target. Each copy targets a different one of those permanents and players": (
        "",
        [f"(what: [In(Stack), {CARDS}, Spell, TargetsOnly([OneOf([In(Battlefield), Player])])])"],
        [
            "Copy(what: Target(0), each: Some(Each([All([Not(Among(TargetsOf(Target(0))))]), Those(Players, "
            "[Player, Not(Among(TargetsOf(Target(0))))])])))"
        ],
    ),
    # Howl of the Horde
    "if you attacked this turn, when you next cast an instant or sorcery spell this turn, copy that spell an additional time. You may choose new targets for the "
    "copy": (
        "",
        [],
        [
            when(f"Happened(when: {ATTACKED})", [f"Delayed(this_turn: true, next: true, ability: (when: Casts(who: You, what: [{CARDS}]), body: (effects: [Copy(what: "
            "Triggering, new_targets: true)])))"]),
        ],
    ),
    # Full Bore
    "target creature you control gets +3/+2 until end of turn. If that creature was cast for its warp cost, it also gains trample and "
    "haste until end of turn": (
        "",
        [f"(what: [{CREATURE}, {MINE}])"],
        [
            "Lasting(what: Target(0), does: [Boost(power: N(3), toughness: N(2))])",
            when(
                'Is(Target(0), [PaidFor("Warp")])',
                ["Lasting(what: Target(0), does: [Gain([Keyword(Trample), Keyword(Haste)])])"],
            ),
        ],
    ),
    # Cut Short
    "destroy target planeswalker that was activated this turn or tapped creature": (
        "",
        [
            f"(what: [OneOf([AllOf([Type(Planeswalker), ActivatedNow]), AllOf([{CREATURE}, Tapped])])])"
        ],
        ["Destroy(Target(0))"],
    ),
    # An Unearthly Child
    "reveal cards from the top of your library until you reveal a Doctor card, a card with doctor's companion, or a Vehicle card. Put "
    "that card into your hand and the rest on the bottom of your library in a random order": (
        "",
        [],
        [
            (WANTED := 'OneOf([Subtype("Doctor"), Has(DoctorsCompanion), Subtype("Vehicle")])')
            and f'Note(what: TopUntil(what: [{WANTED}]), slot: "all")',
            f"Reveal(what: {ALL})",
            f'Note(what: Those({ALL}, [{WANTED}]), slot: "it")',
            f"Move(what: {IT}, to: Hand)",
            f"Move(what: Those({ALL}, [In(Library), Not(Among({IT}))]), to: Library, bottom: true, random: true)",
        ],
    ),
    # Verdant Mastery
    "search your library for up to four basic land cards and reveal them. Put one of them onto the battlefield tapped under an "
    "opponent's control if the {3}{G} cost was paid. Put two of them onto the battlefield tapped under your control and the rest into "
    "your hand. Then shuffle": (
        "",
        [],
        [
            'Search(what: [Supertype(Basic), Type(Land)], max: N(4), reveal: true, slot: "found")',
            when(
                'Paid("{3}{G}")',
                [
                    'Choose(from: [Opponent], slot: "foe")',
                    'Choose(from: [In(Library), Among(Slot("found"))], slot: "one")',
                    'Move(what: Slot("one"), to: Battlefield, under: Player(Slot("foe")), tapped: true)',
                ],
            ),
            'Choose(from: [In(Library), Among(Slot("found"))], min: N(2), max: N(2), slot: "two")',
            'Move(what: Slot("two"), to: Battlefield, tapped: true)',
            'Move(what: Those(Slot("found"), [In(Library)]), to: Hand)',
            "Shuffle()",
        ],
    ),
    # Avenge, Jaya, Fiery Negotiator, in three parts
    "exile the top two cards of your library. Choose one of them. You may play that card this turn": (
        "",
        [],
        [
            'Move(what: Top(count: N(2)), to: Exile, slot: "all")',
            f'Choose(from: [In(Exile), Among({ALL})], slot: "it")',
            rules(f"MayPlay(what: {IT})"),
        ],
    ),
    "choose target creature an opponent controls. Whenever you attack this turn, ~ deals damage equal to the number of attacking "
    "creatures to that creature": (
        "",
        [f"(what: [{CREATURE}, ControlledBy(Opponents)])"],
        [
            'Note(what: Target(0), slot: "it")',
            f"Delayed(this_turn: true, ability: (when: {ATTACKED}, body: (effects: [Damage(to: {IT}, amount: Count(All([{CREATURE}, "
            "Attacking])))])))",
        ],
    ),
    'you get an emblem with "Whenever you cast a red instant or sorcery spell, copy it twice. You may choose new targets for the '
    'copies."': (
        "",
        [],
        [
            "Emblem(abilities: ["
            + triggered(
                f"Casts(who: You, what: [Color(Red), {CARDS}])",
                "Copy(what: Triggering, count: N(2), new_targets: true)",
            )
            + "])"
        ],
    ),
}  # fmt: skip


@rule(any_of(PARTS))
def part(t: Text, m: re.Match[str]) -> list[str]:
    does = as_said(PARTS, t, m)
    if not does:
        raise Refused(m[0])
    return does
