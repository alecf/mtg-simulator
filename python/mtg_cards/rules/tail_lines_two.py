"""More whole lines and parts of effects of single cards, in the manner of `tail_lines`."""

from __future__ import annotations

from mtg_cards.rules.tail_lines import (
    ALL,
    CLAUSES,
    ENTERS,
    INSTANT,
    LINES,
    SLOW,
    YOUR_HAND,
    YOUR_YARD,
    activated,
    aim,
    also,
    empty,
    some,
    triggered,
)

YOURS = "Type(Creature), ControlledBy(You)"
END = "Step(step: End, whose: You)"
ANY_END = "Step(step: End, whose: Players)"
NONCOMBAT = "Damage(source: [ControlledBy(You)], to: [Opponent], combat: false)"
HIT = "Damage(source: [This], to: [Player], combat: true)"
ATTACKS = "Attacks(what: [This])"
IT = 'Slot("it")'
OPPONENT = aim("Opponent")


def anything_for(slot: str) -> str:
    """Mana of any type, or as though it were of any color, for the cards in this slot, which are
    others once they are spells."""
    return f"AnyMana(of: Spells(what: [Among(Now({slot}))]))"


def later(when: str, *does: str) -> str:
    return f"Delayed(ability: (when: {when}, body: (effects: [{', '.join(does)}])))"


def token(
    colors: str, kinds: str, size: tuple[str, str], abilities: str = "", artifact: bool = False
) -> str:
    types = "Artifact, Creature" if artifact else "Creature"
    names = ", ".join(f'"{k}"' for k in kinds.split())
    has = f", abilities: [{abilities}]" if abilities else ""
    return (
        f"New(colors: [{colors}], types: [{types}], subtypes: [{names}], power: {size[0]}, "
        f"toughness: {size[1]}{has})"
    )


LINES |= {
    # Sunforger
    "{R}{W}, Unattach ~: Search your library for a red or white instant card with mana value 4 or less and cast that card "
    "without paying its mana cost. Then shuffle.": [
        activated(
            'Mana("{R}{W}"), Unattach(This)',
            'Search(what: [OneOf([Color(Red), Color(White)]), Type(Instant), ManaValue(Le, N(4))], slot: "it")',
            f"CastFree(what: {IT}, must: true)",
            "Shuffle()",
        )
    ],
    # Eladamri, Korvecdal
    "{G}, {T}, Tap two untapped creatures you control: Reveal a card from your hand or the top card of your library. If you "
    "reveal a creature card this way, put it onto the battlefield. Activate only during your turn.": [
        activated(
            f'Mana("{{G}}"), Tap, TapUntapped(what: [{YOURS}], count: N(2))',
            empty("it"),
            'ChooseWord(from: Named(["hand", "library"]), slot: "where")',
            f'If(cond: Chose("where", "hand"), then: [Choose(from: [{YOUR_HAND}], slot: "it")], '
            'or_else: [Note(what: Top(), slot: "it")])',
            f"Reveal(what: {IT})",
            f"If(cond: Is({IT}, [Type(Creature)]), then: [Move(what: {IT}, to: Battlefield)])",
            more="only_if: TurnOf(You), ",
        )
    ],
    # Thousand Moons Smithy
    "At the beginning of your first main phase, you may tap five untapped artifacts and/or creatures you control. If you do, "
    "transform ~.": [
        triggered(
            "MainPhase(whose: You, nth: 1)",
            "MayPay(cost: [TapUntapped(what: [OneOf([Type(Artifact), Type(Creature)]), ControlledBy(You)], count: N(5))], "
            "then: [Transform(This)])",
        )
    ],
    "Whenever you cast an artifact or creature spell using mana produced by ~, create a white Gnome Soldier artifact "
    "creature token with \"This token's power and toughness are each equal to the number of artifacts and/or creatures you "
    'control."': [
        triggered(
            "Casts(who: You, what: [OneOf([Type(Artifact), Type(Creature)])])",
            'Create(token: New(colors: [White], types: [Artifact, Creature], subtypes: ["Gnome", "Soldier"], abilities: ['
            "Defines([Base(power: Count(All([OneOf([Type(Artifact), Type(Creature)]), ControlledBy(You)])), "
            "toughness: Count(All([OneOf([Type(Artifact), Type(Creature)]), ControlledBy(You)])))])]))",
            more="provided: Compare(SpentFrom(of: Triggering, from: [This]), Ge, N(1)), ",
        )
    ],
    # Dragonhawk, Fate's Tempest
    "Whenever ~ enters or attacks, exile the top X cards of your library, where X is the number of creatures you control with "
    "power 4 or greater. You may play those cards until your next end step. At the beginning of your next end step, ~ deals 2 "
    "damage to each opponent for each of those cards that are still exiled.": [
        triggered(
            f"AnyOf([{ENTERS}, {ATTACKS}])",
            f'Move(what: Top(count: Count(All([{YOURS}, Power(Ge, N(4))]))), to: Exile, slot: "it")',
            f"Rules(rules: [MayPlay(what: {IT})], until: NextStepOf(End, You))",
            later(END, f"Damage(to: Opponents, amount: Times(2, Count(Those({IT}, [In(Exile)]))))"),
        )
    ],
    # Nashi, Moon Sage's Scion
    "Whenever ~ deals combat damage to a player, exile the top card of each player's library. Until end of turn, you may play "
    "one of those cards. If you cast a spell this way, pay life equal to its mana value rather than paying its mana cost.": [
        triggered(
            HIT,
            'Move(what: Top(of: Players), to: Exile, slot: "it")',
            f"Rules(rules: [MayPlay(what: Those({IT}, [Type(Land)]), most: 1), "
            f"MayPlay(what: Those({IT}, [Not(Type(Land))]), most: 1, paying: [Life(ManaValue(This))])])",
        )
    ],
    # Niv-Mizzet, Visionary
    "Whenever a source you control deals noncombat damage to an opponent, you draw that many cards.": [
        triggered(NONCOMBAT, "Draw(who: You, count: TriggeringAmount)")
    ],
    # Chandra's Incinerator
    "Whenever a source you control deals noncombat damage to an opponent, ~ deals that much damage to target creature or "
    "planeswalker that player controls.": [
        triggered(
            NONCOMBAT,
            "Damage(to: Target(0), amount: TriggeringAmount)",
            targets=aim(
                "OneOf([Type(Creature), Type(Planeswalker)])", "ControlledBy(TriggeringPlayer)"
            ),
        )
    ],
    "This spell costs {X} less to cast, where X is the total amount of noncombat damage dealt to your opponents this turn.": [
        'CostChange(of: This, by: Less(mana: "{1}"), times: HowMuch(when: Damage(source: [], to: [Opponent], '
        "combat: false)))"
    ],
    # Leyline Tyrant
    "When ~ dies, you may pay any amount of {R}. When you do, it deals that much damage to any target.": [
        triggered(
            "Moves(what: [This], from: Battlefield, to: Graveyard)",
            'MayPay(cost: [Mana("{R}")], any_number: true, then: [Reflexive(x: X, body: (targets: [(what: [AnyTarget])], '
            "effects: [Damage(to: Target(0), amount: X)]))])",
        )
    ],
    # Brainstealer Dragon
    "At the beginning of your end step, exile the top card of each opponent's library. You may play those cards for as long as "
    "they remain exiled. If you cast a spell this way, you may spend mana as though it were mana of any color to cast it.": [
        triggered(
            END,
            'Move(what: Top(of: Opponents), to: Exile, slot: "it")',
            f"Rules(rules: [MayPlay(what: {IT}), AnyMana(of: Spells(what: [Among(Now({IT}))]), colors_only: true)], "
            "until: Forever)",
        )
    ],
    "Whenever a nonland permanent an opponent owns enters the battlefield under your control, they lose life equal to its mana "
    "value.": [
        triggered(
            "Moves(what: [Not(Type(Land)), OwnedBy(Opponents), ControlledBy(You)], to: Battlefield)",
            "LoseLife(who: Owner(Triggering), amount: ManaValue(Triggering))",
        )
    ],
    # Gonti, Night Minister
    "Whenever a creature deals combat damage to one of your opponents, its controller looks at the top card of that opponent's "
    "library and exiles it face down. They may play that card for as long as it remains exiled. Mana of any type can be spent "
    "to cast a spell this way.": [
        triggered(
            "Damage(source: [Type(Creature)], to: [Opponent], combat: true)",
            'Note(what: Controller(Triggering), slot: "p")',
            'Note(what: Top(of: TriggeringPlayer), slot: "it")',
            f'Reveal(what: {IT}, to: Slot("p"))',
            f'Move(what: {IT}, to: Exile, face_down: (), slot: "it")',
            f'Rules(who: Slot("p"), rules: [Shows(what: {IT}, to: You), MayPlay(what: {IT}), {anything_for(IT)}], '
            "until: Forever)",
        )
    ],
    # Gogo, Mysterious Mime
    "At the beginning of combat on your turn, you may have ~ become a copy of another target creature you control until end of "
    "turn, except its name is ~. If you do, ~ and that creature each get +2/+0 and gain haste until end of turn and attack "
    "this turn if able.": [
        triggered(
            "Step(step: BeginCombat, whose: You)",
            'May(then: [BecomeCopy(what: This, of: Target(0), except: [Is([Name("Gogo, Mysterious Mime")])], '
            'until: EndOfTurn), Note(what: Each([This, Target(0)]), slot: "both"), Lasting(what: Slot("both"), does: ['
            "Boost(power: N(2)), Gain([Keyword(Haste)])]), "
            'Rules(rules: [Must(what: Attack(what: [Among(Slot("both"))]))])])',
            targets=aim(YOURS, "Other"),
        )
    ],
    # Professor Onyx
    "−3: Each opponent sacrifices a creature with the greatest power among creatures that player controls.": [
        activated(
            "Loyalty(N(-3))",
            empty("those"),
            'ForEach(what: Opponents, slot: "p", do: [Choose(who: Slot("p"), from: [Type(Creature), ControlledBy(Slot("p")), '
            'Power(Ge, Highest(Power, All([Type(Creature), ControlledBy(Slot("p"))])))], slot: "one"), '
            f"{also('those', 'Slot("one")')}])",
            f'Sacrifice(who: Opponents, what: [Among(Slot("those"))], count: {ALL})',
        )
    ],
    "−8: Each opponent may discard a card. If they don't, they lose 3 life. Repeat this process six more times.": [
        activated(
            "Loyalty(N(-8))",
            'Remember(slot: "left", value: N(7))',
            'Process(does: [Remember(slot: "left", value: Sum([Stored("left"), N(-1)])), '
            f"{empty('cards')}, {empty('not')}, "
            'ForEach(what: Opponents, slot: "p", do: [Choose(who: Slot("p"), from: [In(Hand), OwnedBy(Slot("p"))], '
            f'min: N(0), slot: "one"), If(cond: {some("one")}, then: [{also("cards", 'Slot("one")')}], '
            f'or_else: [{also("not", 'Slot("p")')}])]), Discard(who: Opponents, these: Slot("cards")), '
            'LoseLife(who: Slot("not"), amount: N(3))], again: Compare(Stored("left"), Ge, N(1)))',
        )
    ],
    # Kozilek, the Broken Reality
    "When you cast this spell, up to two target players each manifest two cards from their hands. For each card manifested this "
    "way, you draw a card.": [
        triggered(
            "Casts(who: You, what: [This])",
            empty("those"),
            'ForEach(what: Target(0), slot: "p", do: [Choose(who: Slot("p"), from: [In(Hand), OwnedBy(Slot("p"))], '
            f'min: N(2), max: N(2), slot: "two"), {also("those", 'Slot("two")')}])',
            'Move(what: Slot("those"), to: Battlefield, face_down: (manifest: true), under: Owner, slot: "made")',
            'Draw(who: You, count: Count(Slot("made")))',
            targets="(what: [Player], min: N(0), max: N(2))",
            more="zone: Stack, ",
        )
    ],
    # The Chain Veil
    "At the beginning of your end step, if you didn't activate a loyalty ability of a planeswalker this turn, you lose 2 life.": [
        triggered(
            END,
            "LoseLife(who: You, amount: N(2))",
            more="only_if: Not(Happened(when: Activates(who: You, loyalty: true))), ",
        )
    ],
    "{4}, {T}: For each planeswalker you control, you may activate one of its loyalty abilities once this turn as though none "
    "of its loyalty abilities have been activated this turn.": [
        activated(
            'Mana("{4}"), Tap',
            # Also of those that come later in the turn. [CR 611.2c]
            "Rules(rules: [LoyaltyMore(what: [Type(Planeswalker), ControlledBy(You)], n: 1)])",
        )
    ],
    # Powerbalance
    "Whenever an opponent casts a spell, you may reveal the top card of your library. If you do, you may cast that card without "
    "paying its mana cost if the two spells have the same mana value.": [
        triggered(
            "Casts(who: Opponents)",
            f'May(then: [Note(what: Top(), slot: "it"), Reveal(what: {IT}), '
            f"CastFree(what: {IT}, only: [ManaValue(Eq, ManaValue(Triggering))])])",
        )
    ],
    # Eclipsed Realms
    "{T}: Add one mana of any color. Spend this mana only to cast a spell of the chosen type or activate an ability of a source "
    "of the chosen type.": [
        activated(
            "Tap",
            'AddManaOf(choices: AnyColor, only: [Cast([Chosen("type")]), Activate([Chosen("type")])])',
        )
    ],
    # Zellix, Sanity Flayer
    "Whenever a player mills one or more creature cards, you create a 1/1 black Horror creature token.": [
        triggered(
            "Mills(who: Players, what: [Type(Creature)])",
            f"Create(token: {token('Black', 'Horror', ('N(1)', 'N(1)'))})",
            more="together: true, by_player: true, ",
        )
    ],
    # Tiamat
    "When ~ enters, if you cast it, search your library for up to five Dragon cards not named ~ that each have different names, "
    "reveal them, put them into your hand, then shuffle.": [
        triggered(
            ENTERS,
            'Search(what: [Subtype("Dragon"), Not(NameOf(This))], max: N(5), together: [DifferentNames], reveal: true, '
            'slot: "it")',
            f"Move(what: {IT}, to: Hand)",
            "Shuffle()",
            more="only_if: WasCast(You), ",
        )
    ],
    # Light-Paws, Emperor's Voice
    "Whenever an Aura you control enters, if you cast it, you may search your library for an Aura card with mana value less than "
    "or equal to that Aura and with a different name than each Aura you control, put that card onto the battlefield attached to "
    "~, then shuffle.": [
        triggered(
            'Moves(what: [Subtype("Aura"), ControlledBy(You)], to: Battlefield)',
            'May(then: [Search(what: [Subtype("Aura"), ManaValue(Le, ManaValue(Triggering)), OtherNameThan(All(['
            'Subtype("Aura"), ControlledBy(You)]))], slot: "it"), '
            f"Move(what: {IT}, to: Battlefield, attached: This), Shuffle()])",
            more="only_if: Is(Triggering, [WasCast(You)]), ",
        )
    ],
    # Ghost Vacuum
    "{6}, {T}, Sacrifice ~: Put each creature card exiled with ~ onto the battlefield under your control with a flying counter on "
    "it. Each of them is a 1/1 Spirit in addition to its other types. Activate only as a sorcery.": [
        activated(
            'Mana("{6}"), Tap, Sacrifice(what: [This])',
            'Move(what: Those(Linked("exiled"), [In(Exile), Type(Creature)]), to: Battlefield, under: You, '
            'counters: [("flying", N(1))], being: [Subtypes(types: ["Spirit"], keep: true), '
            "Base(power: N(1), toughness: N(1))])",
            more=SLOW,
        )
    ],
    # Geode Golem
    "Whenever ~ deals combat damage to a player, you may cast your commander from the command zone without paying its mana cost.": [
        triggered(HIT, "CastFree(what: All([Commander, In(Command), OwnedBy(You)]))")
    ],
    # Study Hall
    "{1}, {T}: Add one mana of any color. When you spend this mana to cast your commander, scry X, where X is the number of times "
    "it's been cast from the command zone this game.": [
        activated(
            'Mana("{1}"), Tap',
            "AddManaOf(choices: AnyColor, when_spent: (on: Cast([Commander, OwnedBy(You)]), body: (effects: ["
            "Act(act: Scry, count: TimesLed(Triggering))])))",
        )
    ],
    # Yuna, Grand Summoner
    "Whenever another permanent you control is put into a graveyard from the battlefield, if it had one or more counters on it, "
    "you may put that number of +1/+1 counters on target creature.": [
        triggered(
            "Moves(what: [Other, ControlledBy(You)], from: Battlefield, to: Graveyard)",
            'May(then: [PutCounters(kind: "+1/+1", count: AllCounters(Triggering), on: Target(0))])',
            targets=aim("Type(Creature)"),
            more="only_if: Is(Triggering, [HasCounter(None)]), ",
        )
    ],
    # Rampant Rejuvenator
    "When ~ dies, search your library for up to X basic land cards, where X is ~'s power, put them onto the battlefield, then "
    "shuffle.": [
        triggered(
            "Moves(what: [This], from: Battlefield, to: Graveyard)",
            'Search(what: [Type(Land), Supertype(Basic)], max: Power(Triggering), slot: "it")',
            f"Move(what: {IT}, to: Battlefield)",
            "Shuffle()",
        )
    ],
    # Ultron, Artificial Malevolence
    # Satoru, the Infiltrator. What wasn't cast has had no mana spent on it.
    "Whenever ~ and/or one or more other nontoken creatures you control enter, if none of them were cast or no mana was spent to "
    "cast them, draw a card.": [
        triggered(
            f"Moves(what: [{YOURS}, OneOf([This, Not(Token)])], to: Battlefield)",
            "Draw(who: You)",
            more="together: true, only_if: Compare(SpentOn(Triggering), Eq, N(0)), ",
        )
    ],
    # Rikku, Resourceful Guardian
    "{1}, {T}: Move a counter from target creature an opponent controls onto target creature you control. Activate only as a "
    "sorcery.": [
        activated(
            'Mana("{1}"), Tap',
            "MoveCounters(count: N(1), from: Target(0), onto: Target(1))",
            targets=f"{aim('Type(Creature)', 'ControlledBy(Opponents)')}, {aim(YOURS)}",
            more=SLOW,
        )
    ],
    # Tidus, Yuna's Guardian
    "At the beginning of combat on your turn, you may move a counter from target creature you control onto a second target "
    "creature you control.": [
        triggered(
            "Step(step: BeginCombat, whose: You)",
            "May(then: [MoveCounters(count: N(1), from: Target(0), onto: Target(1))])",
            targets=f"{aim(YOURS)}, {aim(YOURS, 'Not(Among(Target(0)))')}",
        )
    ],
    # Nicol Bolas, Dragon-God
    "~ has all loyalty abilities of all other planeswalkers on the battlefield.": [
        "Static(what: [This], does: [GainLoyalty(All([Type(Planeswalker), Other]))])"
    ],
    "+1: You draw a card. Each opponent exiles a card from their hand or a permanent they control.": [
        activated(
            "Loyalty(N(1))",
            "Draw(who: You)",
            empty("those"),
            'ForEach(what: Opponents, slot: "p", do: [Choose(who: Slot("p"), from: [OneOf([AllOf([In(Hand), '
            'OwnedBy(Slot("p"))]), AllOf([In(Battlefield), ControlledBy(Slot("p"))])])], slot: "one"), '
            f"{also('those', 'Slot("one")')}])",
            'Move(what: Slot("those"), to: Exile)',
        )
    ],
    "−8: Each opponent who doesn't control a legendary creature or planeswalker loses the game.": [
        activated(
            "Loyalty(N(-8))",
            "LoseGame(Those(Opponents, [Player, Controls([Supertype(Legendary), OneOf([Type(Creature), "
            "Type(Planeswalker)])], Eq, N(0))]))",
        )
    ],
    # Out of the Tombs
    "At the beginning of your upkeep, put two eon counters on ~, then mill cards equal to the number of eon counters on it.": [
        triggered(
            "Step(step: Upkeep, whose: You)",
            'PutCounters(kind: "eon", count: N(2), on: This)',
            'Mill(who: You, count: Counters("eon", This))',
        )
    ],
    "If you would draw a card while your library has no cards in it, instead return a creature card from your graveyard to the "
    "battlefield. If you can't, you lose the game.": [
        "Replace(would: Draw(who: You), only_if: Compare(CardsIn(Library, You), Eq, N(0)), does: [Do(["
        f'Choose(from: [Type(Creature), {YOUR_YARD}], slot: "it"), Move(what: {IT}, to: Battlefield, slot: "back"), '
        f"If(cond: Not({some('back')}), then: [LoseGame(You)])])])"
    ],
    # Court of Locthwain
    "At the beginning of your upkeep, exile the top card of target opponent's library. You may play that card for as long as it "
    "remains exiled, and mana of any type can be spent to cast it. If you're the monarch, until end of turn, you may cast a "
    "spell from among cards exiled with ~ without paying its mana cost.": [
        triggered(
            "Step(step: Upkeep, whose: You)",
            'Move(what: Top(of: Target(0)), to: Exile, slot: "it")',
            f"Rules(rules: [MayPlay(what: {IT}), {anything_for(IT)}], until: Forever)",
            'If(cond: Is(You, [Holds(Monarch)]), then: [Rules(rules: [MayPlay(what: Those(Linked("exiled"), '
            "[Not(Type(Land))]), once: true, paying: [])])])",
            targets=OPPONENT,
        )
    ],
    # Dire Fleet Daredevil
    "When ~ enters, exile target instant or sorcery card from an opponent's graveyard. You may cast it this turn, and mana of any "
    "type can be spent to cast that spell. If that spell would be put into a graveyard, exile it instead.": [
        triggered(
            ENTERS,
            'Move(what: Target(0), to: Exile, slot: "it")',
            f"Rules(rules: [MayPlay(what: Those({IT}, [Not(Type(Land))])), {anything_for(IT)}])",
            f"Rules(rules: [Replace(would: Move(what: [Among(Now({IT}))], from: Stack, to: Graveyard), "
            "does: [To(zone: Exile)])])",
            targets=aim(INSTANT, "In(Graveyard)", "OwnedBy(Opponents)"),
        )
    ],
    # The Second Doctor
    "At the beginning of your end step, each player may draw a card. Each opponent who does can't attack you or permanents you "
    "control during their next turn.": [
        triggered(
            END,
            empty("who"),
            'ForEach(what: Players, slot: "p", do: [May(who: Slot("p"), then: [Draw(who: Slot("p")), '
            f"{also('who', 'Slot("p")')}])])",
            'ForEach(what: Those(Slot("who"), [Opponent]), slot: "p", do: [Rules(rules: [Cant(what: Attack('
            'what: [ControlledBy(Slot("p"))], whom: Each([You, All([ControlledBy(You)])])), only_if: TurnOf(Slot("p")))], '
            'until: EndOfNextTurn(Slot("p")))])',
        )
    ],
    # Sower of Discord
    "As ~ enters, choose two players.": [
        'Replace(would: Enter(), does: [First([Choose(from: [Player], min: N(2), max: N(2), slot: "players"), '
        'Link("players")])])'
    ],
    "Whenever damage is dealt to one of the chosen players, the other chosen player also loses that much life.": [
        triggered(
            'Damage(source: [], to: [Player, Among(Linked("players"))])',
            'LoseLife(who: Those(Linked("players"), [Player, Not(Among(TriggeringPlayer))]), amount: TriggeringAmount)',
        )
    ],
    # Kozilek's Unsealing. What the event says has commas of its own.
    "Whenever you cast a creature spell with mana value 4, 5, or 6, create two 0/1 colorless Eldrazi Spawn creature tokens "
    'with "Sacrifice this token: Add {C}."': [
        triggered(
            "Casts(who: You, what: [Type(Creature), ManaValue(Ge, N(4)), ManaValue(Le, N(6))])",
            "Create(count: N(2), token: "
            + token(
                "",
                "Eldrazi Spawn",
                ("N(0)", "N(1)"),
                "Activated(cost: [Sacrifice(what: [This])], body: (effects: [AddMana([Colorless])]))",
            )
            + ")",
        )
    ],
}

CLAUSES |= {
    # World at War
    "after the second main phase this turn, there's an additional combat phase followed by an additional main phase. At the "
    "beginning of that combat, untap all creatures that attacked this turn": (
        [],
        [
            "Extra(what: [Combat, Main], after: Before(End), with: [(when: Step(step: BeginCombat, whose: Players), "
            "body: (effects: [Untap(All([Type(Creature), Attacked]))]))])"
        ],
    ),
    # Dance of the Manse
    "return up to X target artifact and/or non-Aura enchantment cards each with mana value X or less from your graveyard to the "
    "battlefield. If X is 6 or more, those permanents are 4/4 creatures in addition to their other types": (
        [
            aim(
                'OneOf([Type(Artifact), AllOf([Type(Enchantment), Not(Subtype("Aura"))])])',
                "ManaValue(Le, X)",
                YOUR_YARD,
                more=", min: N(0), max: X",
            )
        ],
        [
            # They are that as they enter. [CR 611.2e]
            "If(cond: Compare(X, Ge, N(6)), then: [Move(what: Target(0), to: Battlefield, being: [CardTypes(types: [Creature], "
            "keep: true), Base(power: N(4), toughness: N(4))])], or_else: [Move(what: Target(0), to: Battlefield)])",
        ],
    ),
    # Ignite the Future
    "exile the top three cards of your library. Until the end of your next turn, you may play those cards. If this spell was cast "
    "from a graveyard, you may play cards this way without paying their mana costs": (
        [],
        [
            'Move(what: Top(count: N(3)), to: Exile, slot: "it")',
            f"If(cond: WasCastFrom(Graveyard), then: [Rules(rules: [MayPlay(what: {IT}, paying: [])], "
            f"until: EndOfNextTurn(You))], or_else: [Rules(rules: [MayPlay(what: {IT})], until: EndOfNextTurn(You))])",
        ],
    ),
}
