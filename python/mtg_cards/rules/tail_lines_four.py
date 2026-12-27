"""Yet more lines and parts of effects of single cards, in the manner of `tail_lines`."""

from __future__ import annotations

from mtg_cards.rules.tail_lines import (
    CLAUSES,
    ENTERS,
    INSTANT,
    LINES,
    SLOW,
    activated,
    aim,
    also,
    empty,
    some,
    triggered,
)
from mtg_cards.rules.tail_lines_three import PERMANENT
from mtg_cards.rules.tail_lines_two import ANY_END, HIT, IT, YOURS, later

DIES = "Moves(what: [This], from: Battlefield, to: Graveyard)"
SILVER = 'In(Exile), OwnedBy(You), HasCounter("silver")'
REST_BELOW = "to: Library, bottom: true, random: true"


LINES |= {
    # Prophet of the Scarab
    "When ~ enters, draw cards equal to the number of Zombies you control or the number of Zombie cards in your "
    "graveyard, whichever is greater.": [
        triggered(
            ENTERS,
            'Draw(who: You, count: Max([Count(All([Subtype("Zombie"), ControlledBy(You)])), '
            'Count(All([Subtype("Zombie"), In(Graveyard), OwnedBy(You)]))]))',
        )
    ],
    # Transit Mage
    "When ~ enters, you may search your library for an artifact card with mana value 4 or 5, reveal it, put it into "
    "your hand, then shuffle.": [
        triggered(
            ENTERS,
            "May(then: [Search(what: [Type(Artifact), OneOf([ManaValue(Eq, N(4)), ManaValue(Eq, N(5))])], "
            f'reveal: true, slot: "it"), Move(what: {IT}, to: Hand), Shuffle()])',
        )
    ],
    # Obsessive Pursuit
    "Whenever you attack, put X +1/+1 counters on target attacking creature, where X is the number of permanents "
    "you've sacrificed this turn. If X is three or more, that creature gains lifelink until end of turn.": [
        triggered(
            "AttacksWith(who: You)",
            'Remember(slot: "x", value: HowOften(when: Sacrifices(who: You, what: [])))',
            'PutCounters(kind: "+1/+1", count: Stored("x"), on: Target(0))',
            'If(cond: Compare(Stored("x"), Ge, N(3)), then: [Lasting(what: Target(0), does: '
            "[Gain([Keyword(Lifelink)])])])",
            targets=aim("Type(Creature)", "Attacking"),
        )
    ],
    # Doomsday Excruciator
    "When ~ enters, if it was cast, each player exiles all but the bottom six cards of their library face down.": [
        triggered(
            ENTERS,
            'Note(what: Each([]), slot: "gone")',
            'ForEach(what: Players, slot: "p", do: [Note(what: Each([Slot("gone"), Top(of: Slot("p"), count: '
            'Max([N(0), Sum([CardsIn(Library, Slot("p")), N(-6)])]))]), slot: "gone")])',
            'Move(what: Slot("gone"), to: Exile, face_down: ())',
            more="only_if: WasCast(Players), ",
        )
    ],
    # The Master, Transcendent
    "{T}: Put target creature card in a graveyard that was milled this turn onto the battlefield under your control. "
    "It's a green Mutant with base power and toughness 3/3.": [
        activated(
            "Tap",
            "Move(what: Target(0), to: Battlefield, under: You, being: [Colors(colors: [Green]), "
            'Subtypes(types: ["Mutant"]), Base(power: N(3), toughness: N(3))])',
            targets=aim("Type(Creature)", "In(Graveyard)", "Happened(when: Mills(who: Players))"),
        )
    ],
    # Karn, Scion of Urza
    "+1: Reveal the top two cards of your library. An opponent chooses one of them. Put that card into your hand and "
    "exile the other with a silver counter on it.": [
        activated(
            "Loyalty(N(1))",
            'Note(what: Top(count: N(2)), slot: "two")',
            'Reveal(what: Slot("two"))',
            'Choose(from: [Opponent], slot: "p")',
            'Choose(who: Slot("p"), from: [In(Library), Among(Slot("two"))], slot: "one")',
            'Note(what: Those(Slot("two"), [Not(Among(Slot("one")))]), slot: "other")',
            'Move(what: Slot("one"), to: Hand)',
            'Move(what: Slot("other"), to: Exile, slot: "exiled")',
            'PutCounters(kind: "silver", on: Slot("exiled"))',
        )
    ],
    "−1: Put a card you own with a silver counter on it from exile into your hand.": [
        activated(
            "Loyalty(N(-1))",
            f'Choose(from: [{SILVER}], slot: "it")',
            f"Move(what: {IT}, to: Hand)",
        )
    ],
    # Chainer, Dementia Master
    "{B}{B}{B}, Pay 3 life: Put target creature card from a graveyard onto the battlefield under your control. That "
    "creature is black and is a Nightmare in addition to its other creature types.": [
        activated(
            'Mana("{B}{B}{B}"), Life(N(3))',
            "Move(what: Target(0), to: Battlefield, under: You, being: [Colors(colors: [Black]), "
            'Subtypes(types: ["Nightmare"], keep: true)])',
            targets=aim("Type(Creature)", "In(Graveyard)"),
        )
    ],
    # Radioactive Spider
    "{2}, Sacrifice ~: Search your library for a Spider Hero card, reveal it, put it into your hand, then shuffle. "
    "Activate only as a sorcery.": [
        activated(
            'Mana("{2}"), Sacrifice(what: [This])',
            'Search(what: [Subtype("Spider"), Subtype("Hero")], reveal: true, slot: "it")',
            f"Move(what: {IT}, to: Hand)",
            "Shuffle()",
            more=SLOW,
        )
    ],
    # Radiant Lotus
    "{T}, Sacrifice one or more artifacts: Choose a color. Target player adds three mana of the chosen color for each "
    "artifact sacrificed this way.": [
        activated(
            'Tap, Sacrifice(what: [Type(Artifact)], count: OrMore(N(1)), slot: "gone")',
            'ChooseWord(from: Any(Color), slot: "color")',
            'AddManaOf(who: Target(0), choices: Chosen("color"), same: true, '
            'count: Product([N(3), Count(Slot("gone"))]))',
            targets=aim("Player"),
        )
    ],
    # Soldevi Adnate
    "{T}, Sacrifice a black or artifact creature: Add an amount of {B} equal to the sacrificed creature's mana value.": [
        activated(
            'Tap, Sacrifice(what: [Type(Creature), OneOf([Color(Black), Type(Artifact)])], slot: "it")',
            f"AddManaOf(choices: These([Black]), count: ManaValue({IT}))",
        )
    ],
    # Vastwood Hydra
    "When ~ dies, you may distribute a number of +1/+1 counters equal to the number of +1/+1 counters on ~ among any "
    "number of creatures you control.": [
        triggered(
            DIES,
            # Each of them gets all of its counters at once.
            'May(then: [Remember(slot: "left", value: Counters("+1/+1", Triggering)), '
            f'If(cond: AllOf([Compare(Stored("left"), Ge, N(1)), Exists([Type(Creature), {YOURS}])]), then: [Process(does: ['
            f'Choose(from: [Type(Creature), {YOURS}, Not(Among(Slot("had")))], slot: "it"), '
            f'Note(what: Each([Slot("had"), {IT}]), slot: "had"), '
            f'If(cond: Exists([Type(Creature), {YOURS}, Not(Among(Slot("had")))]), '
            'then: [ChooseNumber(min: 1, max: Stored("left"), slot: "some")], '
            'or_else: [Remember(slot: "some", value: Stored("left"))]), '
            f'PutCounters(kind: "+1/+1", count: Stored("some"), on: {IT}), '
            'Remember(slot: "left", value: Sum([Stored("left"), Times(-1, Stored("some"))]))], '
            f'again: AllOf([Compare(Stored("left"), Ge, N(1)), Exists([Type(Creature), {YOURS}, Not(Among(Slot("had")))])]))])])',
        )
    ],
    # Desmond Miles
    "Whenever ~ deals combat damage to a player, surveil X, where X is the amount of damage it dealt to that player.": [
        triggered(HIT, "Act(act: Surveil, count: TriggeringAmount)")
    ],
    # Nahiri, Forged in Fury
    "Whenever an equipped creature you control attacks, exile the top card of your library. You may play that card "
    "this turn. You may cast Equipment spells this way without paying their mana costs.": [
        triggered(
            f'Attacks(what: [Type(Creature), {YOURS}, Among(Host(All([Subtype("Equipment")])))])',
            'Move(what: Top(), to: Exile, slot: "it")',
            f"Rules(rules: [MayPlay(what: {IT})])",
            f'Rules(rules: [MayPlay(what: Those({IT}, [Subtype("Equipment")]), paying: [])])',
        )
    ],
    # Feather, the Redeemed
    "Whenever you cast an instant or sorcery spell that targets a creature you control, exile that card instead of "
    "putting it into your graveyard as it resolves. If you do, return it to your hand at the beginning of the next end "
    "step.": [
        triggered(
            f"Casts(who: You, what: [{INSTANT}, Targets([Type(Creature), {YOURS}])])",
            "Rules(until: Forever, rules: [Replace(would: Move(what: [Among(Triggering)], from: Stack, to: Graveyard, "
            'resolving: true), does: [To(zone: Exile), Also([Note(what: Now(Triggering), slot: "it"), '
            + later(ANY_END, f"Move(what: {IT}, to: Hand)")
            + "])])])",
        )
    ],
    # Calix, Destiny's Hand
    "−3: Exile target creature or enchantment you don't control until target enchantment you control leaves the "
    "battlefield.": [
        activated(
            "Loyalty(N(-3))",
            "ExileUntilLeaves(what: Target(0), host: Target(1))",
            targets="(what: [OneOf([Type(Creature), Type(Enchantment)]), Not(ControlledBy(You))]), "
            "(what: [Type(Enchantment), ControlledBy(You)])",
        )
    ],
    # Doors of Durin
    "Whenever you attack, scry 2, then you may reveal the top card of your library. If a creature card is revealed "
    "this way, put it onto the battlefield tapped and attacking. Until your next turn, it gains trample if you control "
    "a Dwarf and hexproof if you control an Elf.": [
        triggered(
            "AttacksWith(who: You)",
            "Act(act: Scry, count: N(2))",
            'May(then: [Note(what: Top(), slot: "top"), Reveal(what: Slot("top")), '
            'Move(what: Those(Slot("top"), [Type(Creature)]), to: Battlefield, tapped: true, combat: Attacking(), '
            f'slot: "it"), If(cond: {some("it")}, then: ['
            f"If(cond: {some('d').replace('Slot("d")', 'All([Subtype("Dwarf"), ControlledBy(You)])')}, then: [Lasting(what: {IT}, "
            "does: [Gain([Keyword(Trample)])], until: NextTurn(You))]), "
            f"If(cond: {some('d').replace('Slot("d")', 'All([Subtype("Elf"), ControlledBy(You)])')}, then: [Lasting(what: {IT}, "
            "does: [Gain([Keyword(Hexproof)])], until: NextTurn(You))])])])",
        )
    ],
    # Shelob, Child of Ungoliant
    "Whenever another creature dealt damage this turn by a Spider you controlled dies, create a token that's a copy of "
    'that creature, except it\'s a Food artifact with "{2}, {T}, Sacrifice this token: You gain 3 life," and it loses '
    "all other card types.": [
        triggered(
            'Moves(what: [Type(Creature), Other, Happened(when: Damage(source: [Subtype("Spider"), '
            "ControlledBy(You)]), to: Other)], from: Battlefield, to: Graveyard)",
            "Create(token: CopyOf(of: Triggering, except: [Is([CardTypes(types: [Artifact]), "
            'Subtypes(types: ["Food"]), Gain([Activated(cost: [Mana("{2}"), Tap, Sacrifice(what: [This])], '
            "body: (effects: [GainLife(who: You, amount: N(3))]))])])]))",
        )
    ],
    # Orvar, the All-Form
    "Whenever you cast an instant or sorcery spell, if it targets one or more other permanents you control, create a "
    "token that's a copy of one of those permanents.": [
        triggered(
            f"Casts(who: You, what: [{INSTANT}, Targets([In(Battlefield), ControlledBy(You), Other])])",
            'Choose(from: [In(Battlefield), ControlledBy(You), Other, Among(TargetsOf(Triggering))], slot: "it")',
            f"Create(token: CopyOf(of: {IT}))",
        )
    ],
    # Fractured Powerstone
    "{T}: Roll the planar die. Activate only as a sorcery.": [
        activated("Tap", "RollPlanarDie()", more=SLOW)
    ],
    # Hithlain Rope
    "{1}, {T}: Search your library for a basic land card, put it onto the battlefield tapped, then shuffle. The player "
    "to your right gains control of ~.": [
        activated(
            'Mana("{1}"), Tap',
            'Search(what: [Supertype(Basic), Type(Land)], slot: "it")',
            f"Move(what: {IT}, to: Battlefield, tapped: true)",
            "Shuffle()",
            'Note(what: RightOf(You), slot: "p")',
            'Lasting(what: This, does: [Control(Slot("p"))], until: Forever)',
        )
    ],
    "{2}, {T}: Draw a card. The player to your right gains control of ~.": [
        activated(
            'Mana("{2}"), Tap',
            "Draw(who: You)",
            'Note(what: RightOf(You), slot: "p")',
            'Lasting(what: This, does: [Control(Slot("p"))], until: Forever)',
        )
    ],
    # Soulstone Sanctuary
    "{4}: ~ becomes a 3/3 creature with vigilance and all creature types. It's still a land.": [
        activated(
            'Mana("{4}")',
            "Lasting(what: This, does: [CardTypes(types: [Creature], keep: true), Base(power: N(3), toughness: N(3)), "
            "EverySubtype(Creature), Gain([Keyword(Vigilance)])], until: Forever)",
        )
    ],
}

CLAUSES |= {
    # Cache Grab
    "mill four cards. You may put a permanent card from among the cards milled this way into your hand. If you control "
    "a Squirrel or returned a Squirrel card to your hand this way, create a Food token": (
        [],
        [
            'Mill(who: You, count: N(4), slot: "milled")',
            f'Choose(from: [OneOf([In(Graveyard), In(Exile)]), Among(Slot("milled")), OneOf([{PERMANENT}])], min: N(0), slot: "it")',
            f'Move(what: {IT}, to: Hand, slot: "back")',
            f"If(cond: AnyOf([{some('s').replace('Slot("s")', 'All([Subtype("Squirrel"), ControlledBy(You)])')}, "
            f'Is(Slot("back"), [Subtype("Squirrel")])]), then: [Create(token: Named(Food))])',
        ],
    ),
    # Dream Harvest
    "each opponent exiles cards from the top of their library until they have exiled cards with total mana value 5 or "
    "greater this way. Until end of turn, you may cast cards exiled this way without paying their mana costs": (
        [],
        [
            empty("all"),
            f'ForEach(what: Opponents, slot: "p", do: [{empty("those")}, Process(does: [Move(what: Top(of: Slot("p")), '
            f'to: Exile, slot: "one"), {also("those", 'Slot("one")')}, {also("all", 'Slot("one")')}], again: AllOf(['
            'Compare(ManaValue(Slot("those")), Lt, N(5)), Compare(CardsIn(Library, Slot("p")), Ge, N(1))]))])',
            'Rules(rules: [MayPlay(what: Those(Slot("all"), [Not(Type(Land))]), paying: [])])',
        ],
    ),
    # Earth Rumble
    "earthbend 2. When you do, up to one target creature you control fights target creature an opponent controls": (
        [aim("Type(Land)", "ControlledBy(You)")],
        [
            "Act(act: Earthbend, what: Target(0), count: N(2))",
            f"Reflexive(body: (targets: [(what: [Type(Creature), {YOURS}], min: N(0), max: N(1)), "
            "(what: [Type(Creature), ControlledBy(Opponents)])], effects: [Fight(Target(0), Target(1))]))",
        ],
    ),
}
