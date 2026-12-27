"""Still more lines and parts of effects of single cards, in the manner of `tail_lines`."""

from __future__ import annotations

from mtg_cards.rules.tail_lines import (
    ALL,
    CLAUSES,
    INSTANT,
    LINES,
    SLOW,
    YOUR_HAND,
    activated,
    aim,
    also,
    empty,
    some,
    triggered,
)
from mtg_cards.rules.tail_lines_two import (
    ANY_END,
    ATTACKS,
    END,
    HIT,
    IT,
    NONCOMBAT,
    OPPONENT,
    YOURS,
    later,
    token,
)

BASIC_TYPES = ", ".join(
    f'Subtype("{t}")' for t in ("Plains", "Island", "Swamp", "Mountain", "Forest")
)
PERMANENT = ", ".join(
    f"Type({t})" for t in ("Artifact", "Battle", "Creature", "Enchantment", "Land", "Planeswalker")
)
DIES = f"Moves(what: [{YOURS}, Other, Not(Token)], from: Battlefield, to: Graveyard)"
OF_COLORS = ("White", "Blue", "Black", "Red", "Green")
#: Spells that were cast by means of the ability with this name.
PAID_ANYHOW = 'AnyMana(of: Spells(paid: "such"))'


LINES |= {
    # Boseiju, Who Endures
    "{1}{G}, Discard this card: Destroy target artifact, enchantment, or nonbasic land an opponent controls. That "
    "player may search their library for a land card with a basic land type, put it onto the battlefield, then "
    "shuffle. This ability costs {1} less to activate for each legendary creature you control.": [
        activated(
            'Mana("{1}{G}"), Discard(what: [This])',
            'Note(what: Controller(Target(0)), slot: "p")',
            "Destroy(Target(0))",
            f'May(who: Slot("p"), then: [Search(who: Slot("p"), what: [Type(Land), OneOf([{BASIC_TYPES}])], slot: "it"), '
            f'Move(what: {IT}, to: Battlefield, under: Owner), Shuffle(who: Slot("p"))])',
            targets=aim(
                "OneOf([Type(Artifact), Type(Enchantment), AllOf([Type(Land), Not(Supertype(Basic))])])",
                "ControlledBy(Opponents)",
            ),
            more='zone: Hand, costs: [(by: Less(mana: "{1}"), times: Count(All([Supertype(Legendary), '
            f"{YOURS}])))], ",
        )
    ],
    # Valgavoth, Terror Eater
    "If a card you didn't control would be put into an opponent's graveyard from anywhere, exile it instead.": [
        "Replace(would: Move(what: [Not(Token), OwnedBy(Opponents), Not(ControlledBy(You))], to: Graveyard), "
        'does: [To(zone: Exile), Also([Note(what: Now(Triggering), slot: "exiled"), Link("exiled")])])'
    ],
    "During your turn, you may play cards exiled with ~. If you cast a spell this way, pay life equal to its mana "
    "value rather than pay its mana cost.": [
        'MayPlay(what: Those(Linked("exiled"), [In(Exile)]), only_if: TurnOf(You), paying: [Life(ManaValue(This))])'
    ],
    # One with the Multiverse
    "Once during each of your turns, you may cast a spell from your hand or the top of your library without paying its "
    "mana cost.": ["MayPayFor(who: You, from: [Hand, Library], cost: [], once: true)"],
    # Sphinx of the Second Sun, and Shadow of the Second Sun
    "At the beginning of each of your postcombat main phases, there is an additional beginning phase after this phase.": [
        triggered(
            "Step(step: PostcombatMain, whose: You)",
            "Extra(what: [Step(Untap), Step(Upkeep), Step(Draw)], after: ThisPhase)",
        )
    ],
    "At the beginning of each of enchanted player's postcombat main phases, there is an additional beginning phase "
    "after this phase.": [
        triggered(
            "Step(step: PostcombatMain, whose: Host(This))",
            "Extra(what: [Step(Untap), Step(Upkeep), Step(Draw)], after: ThisPhase)",
        )
    ],
    # Not of This World
    "This spell costs {7} less to cast if it targets a spell or ability that targets a creature you control with power "
    "7 or greater.": [
        'CostChange(of: This, by: Less(mana: "{7}"), only_if: Is(TargetsOf(This), [Targets([In(Battlefield), '
        f"{YOURS}, Power(Ge, N(7))])]))"
    ],
    # Emrakul, the World Anew
    "Flying, protection from spells and from permanents that were cast this turn": [
        "Keyword(Flying)",
        "Named(word: Protection, what: [OneOf([Spell, AllOf([In(Battlefield), EnteredNow, WasCast(Players)])])])",
    ],
    "Madness—Pay six {C}.": ['Named(word: Madness, cost: [Mana("{C}{C}{C}{C}{C}{C}")])'],
    # Celes, Rune Knight
    "Whenever one or more other creatures you control enter, if one or more of them entered from a graveyard or was "
    "cast from a graveyard, put a +1/+1 counter on each creature you control.": [
        triggered(
            f"AnyOf([Moves(what: [{YOURS}, Other], from: Graveyard, to: Battlefield), "
            f"Moves(what: [{YOURS}, Other, WasCastFrom(Graveyard)], to: Battlefield)])",
            f'PutCounters(kind: "+1/+1", on: All([{YOURS}]))',
            more="together: true, ",
        )
    ],
    # Grist, Voracious Larva
    "Whenever ~ or another creature you control enters, if it entered from your graveyard or you cast it from your "
    "graveyard, you may pay {G}. If you do, exile ~, then return it to the battlefield transformed under its owner's "
    "control.": [
        triggered(
            f"AnyOf([Moves(what: [{YOURS}, OwnedBy(You)], from: Graveyard, to: Battlefield), "
            f"Moves(what: [{YOURS}, OwnedBy(You), WasCastFrom(Graveyard), WasCast(You)], to: Battlefield)])",
            f'MayPay(cost: [Mana("{{G}}")], then: [Move(what: This, to: Exile, slot: "it"), '
            f"Move(what: {IT}, to: Battlefield, under: Owner, transformed: true)])",
        )
    ],
    "+1: Create a 1/1 black and green Insect creature token, then mill two cards. Put a deathtouch counter on the "
    "token if a black card was milled this way.": [
        activated(
            "Loyalty(N(1))",
            f'Create(token: {token("Black, Green", "Insect", ("N(1)", "N(1)"))}, slot: "made")',
            'Mill(who: You, count: N(2), slot: "milled")',
            'If(cond: Compare(Count(Those(Slot("milled"), [Color(Black)])), Ge, N(1)), '
            'then: [PutCounters(kind: "deathtouch", on: Slot("made"))])',
        )
    ],
    # Gwenom, Remorseless
    "Whenever ~ attacks, until end of turn, you may look at the top card of your library any time and you may play "
    "cards from the top of your library. If you cast a spell this way, pay life equal to its mana value rather than "
    "pay its mana cost.": [
        triggered(
            ATTACKS,
            "Rules(rules: [Shows(what: Top(), to: You), MayPlayFrom(from: Library, what: [], "
            "paying: [Life(ManaValue(This))])])",
        )
    ],
    # Tinybones, Bauble Burglar
    "Whenever an opponent discards a card, exile it from their graveyard with a stash counter on it.": [
        triggered(
            "Discards(who: Opponents)",
            'Move(what: Those(Now(Triggering), [In(Graveyard)]), to: Exile, slot: "it")',
            f'PutCounters(kind: "stash", on: {IT})',
        )
    ],
    "During your turn, you may play cards you don't own with stash counters on them from exile, and mana of any type "
    "can be spent to cast those spells.": [
        'MayPlay(what: All([In(Exile), HasCounter("stash"), Not(OwnedBy(You))]), only_if: TurnOf(You), name: "such")',
        PAID_ANYHOW,
    ],
    # Toph, Hardheaded Teacher
    "Whenever you cast a spell, earthbend 1. If that spell is a Lesson, put an additional +1/+1 counter on that land.": [
        triggered(
            "Casts(who: You)",
            "Act(act: Earthbend, what: Target(0), count: N(1))",
            'If(cond: Is(Triggering, [Subtype("Lesson")]), then: [PutCounters(kind: "+1/+1", on: Target(0))])',
            targets=aim("Type(Land)", "ControlledBy(You)"),
        )
    ],
    # Tamiyo, Field Researcher
    "+1: Choose up to two target creatures. Until your next turn, whenever either of those creatures deals combat "
    "damage, you draw a card.": [
        activated(
            "Loyalty(N(1))",
            'Note(what: Target(0), slot: "those")',
            'Delayed(ability: (when: Damage(source: [Among(Slot("those"))], combat: true), together: true, '
            "body: (effects: [Draw(who: You)])), until: NextTurn(You))",
            targets=aim("Type(Creature)", more=", min: N(0), max: N(2)"),
        )
    ],
    # The Ur-Dragon
    "As long as ~ is in the command zone or on the battlefield, other Dragon spells you cast cost {1} less to cast.": [
        'CostChange(of: Spells(cast_by: You, what: [Subtype("Dragon"), Other]), by: Less(mana: "{1}"), '
        "in_command_zone: true)"
    ],
    "Whenever one or more Dragons you control attack, draw that many cards, then you may put a permanent card from "
    "your hand onto the battlefield.": [
        triggered(
            'Attacks(what: [Subtype("Dragon"), ControlledBy(You)])',
            "Draw(who: You, count: Count(Triggering))",
            f'Choose(from: [{YOUR_HAND}, OneOf([{PERMANENT}])], min: N(0), slot: "it")',
            f"Move(what: {IT}, to: Battlefield)",
            more="together: true, ",
        )
    ],
    # Bumi, Unleashed
    "Whenever ~ deals combat damage to a player, untap all lands you control. After this phase, there is an additional "
    "combat phase. Only land creatures can attack during that combat phase.": [
        triggered(
            HIT,
            "Untap(All([Type(Land), ControlledBy(You)]))",
            "Extra(what: [Combat], with: [(when: Step(step: BeginCombat, whose: Players), body: (effects: ["
            "Rules(rules: [Cant(what: Attack(what: [Not(Type(Land))]))], until: EndOfCombat)]))])",
        )
    ],
    # Yedora, Grave Gardener
    "Whenever another nontoken creature you control dies, you may return it to the battlefield face down under its "
    "owner's control. It's a Forest land.": [
        triggered(
            DIES,
            "May(then: [Move(what: Now(Triggering), to: Battlefield, under: Owner, face_down: (being: ["
            'CardTypes(types: [Land]), Subtypes(types: ["Forest"])]))])',
        )
    ],
    # Rose Room Treasurer
    "Whenever another creature you control enters, create a Treasure token if this is the first or second time this "
    "ability has resolved this turn. Otherwise, you may pay {X}. When you do, ~ deals X damage to any target.": [
        triggered(
            f"Moves(what: [{YOURS}, Other], to: Battlefield)",
            "If(cond: Compare(TimesResolved, Le, N(2)), then: [Create(token: Named(Treasure))], or_else: ["
            'MayPay(cost: [Mana("{X}")], choose_x: true, then: [Reflexive(x: X, body: (targets: ['
            "(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: X)]))])])",
        )
    ],
    # Shadow of the Goblin
    "Whenever you play a land or cast a spell from anywhere other than your hand, ~ deals 1 damage to each opponent.": [
        triggered(
            "AnyOf([PlaysLand(who: You, from: [Library, Graveyard, Exile, Command]), "
            "Casts(who: You, what: [Not(CastFrom(Hand))])])",
            "Damage(to: Opponents, amount: N(1))",
        )
    ],
    # Interplanar Beacon
    "{1}, {T}: Add two mana of different colors. Spend this mana only to cast planeswalker spells.": [
        activated(
            'Mana("{1}"), Tap',
            "AddManaOf(choices: AnyColor, count: N(2), different: true, only: [Cast([Type(Planeswalker)])])",
        )
    ],
    # Sorin, Ravenous Neonate
    "−6: Gain control of target creature. It becomes a Vampire in addition to its other types. Put a lifelink counter "
    "on it if you control a white permanent other than that creature or ~.": [
        activated(
            "Loyalty(N(-6))",
            'Lasting(what: Target(0), does: [Control(You), Subtypes(types: ["Vampire"], keep: true)], until: Forever)',
            "If(cond: Exists([Color(White), ControlledBy(You), Not(This), Not(Among(Target(0)))]), "
            'then: [PutCounters(kind: "lifelink", on: Target(0))])',
            targets=aim("Type(Creature)"),
        )
    ],
    # Ral, Leyline Prodigy
    "−8: Exile the top eight cards of your library. You may cast instant and sorcery spells from among them this turn "
    "without paying their mana costs.": [
        activated(
            "Loyalty(N(-8))",
            'Move(what: Top(count: N(8)), to: Exile, slot: "it")',
            f"Rules(rules: [MayPlay(what: Those({IT}, [{INSTANT}]), paying: [])])",
        )
    ],
    # Hope of Ghirapur
    "Sacrifice ~: Until your next turn, target player who was dealt combat damage by ~ this turn can't cast "
    "noncreature spells.": [
        activated(
            "Sacrifice(what: [This])",
            'Note(what: Target(0), slot: "p")',
            'Rules(rules: [Cant(what: Use(Spells(cast_by: Slot("p"), what: [Not(Type(Creature))])))], '
            "until: NextTurn(You))",
            targets=aim(
                "Player",
                "Happened(when: Damage(source: [This], to: [Player], combat: true), to: Player)",
            ),
        )
    ],
    # Solemnity
    "Counters can't be put on artifacts, creatures, enchantments, or lands.": [
        "Cant(what: PutCounters([OneOf([Type(Artifact), Type(Creature), Type(Enchantment), Type(Land)])]))"
    ],
    # Virtue of Courage
    "Whenever a source you control deals noncombat damage to an opponent, you may exile that many cards from the top "
    "of your library. You may play those cards this turn.": [
        triggered(
            NONCOMBAT,
            'May(then: [Move(what: Top(count: TriggeringAmount), to: Exile, slot: "it"), '
            f"Rules(rules: [MayPlay(what: {IT})])])",
        )
    ],
    # Neheb, Dreadhorde Champion
    "Whenever ~ deals combat damage to a player or planeswalker, you may discard any number of cards. If you do, draw "
    "that many cards and add that much {R}. Until end of turn, you don't lose this mana as steps and phases end.": [
        triggered(
            "Damage(source: [This], to: [OneOf([Player, Type(Planeswalker)])], combat: true)",
            f'Choose(from: [{YOUR_HAND}], min: N(0), max: {ALL}, slot: "it")',
            f'Discard(who: You, these: {IT}, slot: "gone")',
            'Draw(who: You, count: Count(Slot("gone")))',
            'AddManaOf(choices: These([Red]), count: Count(Slot("gone")), keep: EndOfTurn)',
        )
    ],
    # Hall of Echoes
    '{5}: ~ becomes a copy of target creature you control until end of turn. The "legend rule" doesn\'t apply to '
    "permanents you control this turn.": [
        activated(
            'Mana("{5}")',
            "BecomeCopy(what: This, of: Target(0), until: EndOfTurn)",
            "Rules(rules: [Cant(what: LegendRule([ControlledBy(You)]))])",
            targets=aim(YOURS),
        )
    ],
    # Vivien, Champion of the Wilds
    "−2: Look at the top three cards of your library. Exile one face down and put the rest on the bottom of your "
    "library in any order. For as long as it remains exiled, you may cast it if it's a creature spell.": [
        activated(
            "Loyalty(N(-2))",
            'Note(what: Top(count: N(3)), slot: "seen")',
            'Reveal(what: Slot("seen"), to: You)',
            'Choose(from: [In(Library), Among(Slot("seen"))], slot: "one")',
            'Move(what: Slot("one"), to: Exile, face_down: (), slot: "it")',
            'Move(what: Those(Slot("seen"), [In(Library), Not(Among(Slot("one")))]), to: Library, bottom: true)',
            f"Rules(rules: [Shows(what: {IT}, to: You), MayPlay(what: Those({IT}, [Type(Creature), Not(Type(Land))]))], "
            "until: Forever)",
        )
    ],
    # Ajani's Chosen
    "Whenever an enchantment you control enters, create a 2/2 white Cat creature token. If that enchantment is an "
    "Aura, you may attach it to the token.": [
        triggered(
            "Moves(what: [Type(Enchantment), ControlledBy(You)], to: Battlefield)",
            f'Create(token: {token("White", "Cat", ("N(2)", "N(2)"))}, slot: "made")',
            'If(cond: Is(Triggering, [Subtype("Aura")]), then: [May(then: [Attach(what: Triggering, to: Slot("made"))])])',
        )
    ],
    # Cloud, Ex-SOLDIER
    "Whenever ~ attacks, draw a card for each equipped attacking creature you control. Then if ~ has power 7 or "
    "greater, create two Treasure tokens.": [
        triggered(
            ATTACKS,
            f'Draw(who: You, count: Count(All([{YOURS}, Attacking, Among(Host(All([Subtype("Equipment")])))])))',
            "If(cond: Is(This, [Power(Ge, N(7))]), then: [Create(count: N(2), token: Named(Treasure))])",
        )
    ],
    # Shay Cormac
    "{1}: Permanents your opponents control lose hexproof, indestructible, protection, shroud, and ward until end of "
    "turn.": [
        activated(
            'Mana("{1}")',
            "Lasting(what: All([ControlledBy(Opponents)]), does: [Lose([Hexproof, HexproofFrom, Indestructible, "
            "Protection, Shroud, Ward])])",
        )
    ],
    # Uchuulon
    "At the beginning of your end step, exile up to one target creature card from an opponent's graveyard. If you do, "
    "create a token that's a copy of ~.": [
        triggered(
            END,
            'Move(what: Target(0), to: Exile, slot: "it")',
            f"If(cond: {some('it')}, then: [Create(token: CopyOf(of: This))])",
            targets=aim(
                "Type(Creature)",
                "In(Graveyard)",
                "OwnedBy(Opponents)",
                more=", min: N(0), max: N(1)",
            ),
        )
    ],
    # Tato Farmer
    "{T}: Put target land card in a graveyard that was milled this turn onto the battlefield tapped under your control.": [
        activated(
            "Tap",
            "Move(what: Target(0), to: Battlefield, tapped: true)",
            targets=aim("Type(Land)", "In(Graveyard)", "Happened(when: Mills(who: Players))"),
        )
    ],
    # Swashbuckler Extraordinaire
    "Whenever you attack, you may sacrifice one or more Treasures. When you do, up to that many target creatures gain "
    "double strike until end of turn.": [
        triggered(
            "AttacksWith(who: You)",
            f'Choose(from: [Subtype("Treasure"), ControlledBy(You)], min: N(0), max: {ALL}, slot: "it")',
            f'Sacrifice(who: You, what: [Among({IT})], count: {ALL}, slot: "gone")',
            f'If(cond: {some("gone")}, then: [Reflexive(x: Count(Slot("gone")), body: (targets: [(what: ['
            "Type(Creature)], min: N(0), max: X)], effects: [Lasting(what: Target(0), does: ["
            "Gain([Keyword(DoubleStrike)])])]))])",
        )
    ],
    # Kharn the Betrayer
    "When you lose control of ~, draw two cards.": [
        triggered("LosesControl(who: You, what: [This])", "Draw(who: You, count: N(2))")
    ],
    "If damage would be dealt to ~, prevent that damage and an opponent of your choice gains control of it.": [
        "Replace(would: Damage(to: [This]), does: [Prevent(None), Also(["
        'Choose(from: [Opponent], slot: "p"), Lasting(what: This, does: [Control(Slot("p"))], until: Forever)])])'
    ],
    # Pyre of Heroes
    "{2}, {T}, Sacrifice a creature: Search your library for a creature card that shares a creature type with the "
    "sacrificed creature and has mana value equal to 1 plus that creature's mana value. Put that card onto the "
    "battlefield, then shuffle. Activate only as a sorcery.": [
        activated(
            'Mana("{2}"), Tap, Sacrifice(what: [Type(Creature)], slot: "gone")',
            'Search(what: [Type(Creature), SharesCreatureType(Slot("gone")), '
            'ManaValue(Eq, Sum([N(1), ManaValue(Slot("gone"))]))], slot: "it")',
            f"Move(what: {IT}, to: Battlefield)",
            "Shuffle()",
            more=SLOW,
        )
    ],
    # Jeska, Thrice Reborn
    "0: Choose target creature. Until your next turn, if that creature would deal combat damage to one of your "
    "opponents, it deals triple that damage to that player instead.": [
        activated(
            "Loyalty(N(0))",
            'Note(what: Target(0), slot: "it")',
            f"Rules(rules: [Replace(would: Damage(by: [Among({IT})], to: [Opponent], combat: true), "
            "does: [Amount(Times(3, TriggeringAmount))])], until: NextTurn(You))",
            targets=aim("Type(Creature)"),
        )
    ],
    # Possibility Storm
    "Whenever a player casts a spell from their hand, that player exiles it, then exiles cards from the top of their "
    "library until they exile a card that shares a card type with it. That player may cast that card without paying "
    "its mana cost. Then they put all cards exiled with ~ on the bottom of their library in a random order.": [
        triggered(
            "Casts(who: Players, what: [CastFrom(Hand)])",
            'Move(what: Triggering, to: Exile, slot: "first")',
            'ExileUntil(who: TriggeringPlayer, until: [SharesCardType(Triggering)], slot: "it", all: "rest")',
            f"CastFree(who: TriggeringPlayer, what: {IT})",
            'Note(what: Each([Slot("first"), Slot("rest")]), slot: "exiled")',
            'Link("exiled")',
            'Move(what: Those(Linked("exiled"), [In(Exile)]), to: Library, bottom: true, random: true)',
        )
    ],
    # Dream Devourer
    "Whenever you foretell a card, ~ gets +2/+0 until end of turn.": [
        triggered(
            "Does(act: Foretell, who: You)", "Lasting(what: This, does: [Boost(power: N(2))])"
        )
    ],
    # Faerie Artisans
    "Whenever a nontoken creature an opponent controls enters, create a token that's a copy of that creature except "
    "it's an artifact in addition to its other types. Then exile all other tokens created with ~.": [
        triggered(
            "Moves(what: [Type(Creature), Not(Token), ControlledBy(Opponents)], to: Battlefield)",
            "Create(token: CopyOf(of: Triggering, except: [Is([CardTypes(types: [Artifact], keep: true)])]), "
            'slot: "new")',
            'Move(what: Those(Linked("made"), [In(Battlefield), Not(Among(Slot("new")))]), to: Exile)',
            'Note(what: Slot("new"), slot: "made")',
            'Link("made")',
        )
    ],
    # Reluctant Role Model
    "At the beginning of your second main phase, if ~ is tapped, put a flying, lifelink, or +1/+1 counter on it.": [
        triggered(
            "MainPhase(whose: You, nth: 2)",
            'ChooseWord(from: Named(["flying", "lifelink", "+1/+1"]), slot: "kind")',
            *(
                f'If(cond: Chose("kind", "{k}"), then: [PutCounters(kind: "{k}", on: This)])'
                for k in ("flying", "lifelink", "+1/+1")
            ),
            more="only_if: Is(This, [Tapped]), ",
        )
    ],
    # Grave Betrayal
    "Whenever a creature you don't control dies, return it to the battlefield under your control with an additional "
    "+1/+1 counter on it at the beginning of the next end step. That creature is a black Zombie in addition to its "
    "other colors and types.": [
        triggered(
            "Moves(what: [Type(Creature), Not(ControlledBy(You))], from: Battlefield, to: Graveyard)",
            'Note(what: Now(Triggering), slot: "it")',
            later(
                ANY_END,
                f'Move(what: {IT}, to: Battlefield, counters: [("+1/+1", N(1))], being: ['
                'Colors(colors: [Black], keep: true), Subtypes(types: ["Zombie"], keep: true)])',
            ),
        )
    ],
    # Sorin, Lord of Innistrad
    "−6: Destroy up to three target creatures and/or other planeswalkers. Return each card put into a graveyard this "
    "way to the battlefield under your control.": [
        activated(
            "Loyalty(N(-6))",
            'Note(what: Target(0), slot: "those")',
            'Destroy(Slot("those"))',
            'ThisWay("those")',
            'Move(what: Those(Now(Slot("those")), [In(Graveyard)]), to: Battlefield)',
            targets=aim(
                "OneOf([Type(Creature), AllOf([Type(Planeswalker), Other])])",
                more=", min: N(0), max: N(3)",
            ),
        )
    ],
    # Flamerush Rider
    "Whenever ~ attacks, create a token that's a copy of another target attacking creature and that's tapped and "
    "attacking. Exile the token at end of combat.": [
        triggered(
            ATTACKS,
            'Create(token: CopyOf(of: Target(0)), tapped: true, combat: Attacking(), slot: "made")',
            later("Step(step: EndCombat, whose: Players)", 'Move(what: Slot("made"), to: Exile)'),
            targets=aim("Type(Creature)", "Attacking", "Other"),
        )
    ],
    # Iridescent Hornbeetle
    "At the beginning of your end step, create a 1/1 green Insect creature token for each +1/+1 counter you've put on "
    "creatures under your control this turn.": [
        triggered(
            END,
            f'Create(count: HowMuch(when: CountersPut(kind: "+1/+1", by: You, what: [{YOURS}])), '
            f"token: {token('Green', 'Insect', ('N(1)', 'N(1)'))})",
        )
    ],
    # Pendant of Prosperity
    "{2}, {T}: Draw a card, then you may put a land card from your hand onto the battlefield. ~'s owner draws a card, "
    "then that player may put a land card from their hand onto the battlefield.": [
        activated(
            'Mana("{2}"), Tap',
            "Draw(who: You)",
            f'Choose(from: [{YOUR_HAND}, Type(Land)], min: N(0), slot: "it")',
            f"Move(what: {IT}, to: Battlefield)",
            'Note(what: Owner(This), slot: "p")',
            'Draw(who: Slot("p"))',
            'Choose(who: Slot("p"), from: [In(Hand), OwnedBy(Slot("p")), Type(Land)], min: N(0), slot: "it")',
            f"Move(what: {IT}, to: Battlefield, under: Owner)",
        )
    ],
    # Cream of the Crop
    "Whenever a creature you control enters, you may look at the top X cards of your library, where X is that "
    "creature's power. If you do, put one of those cards on top of your library and the rest on the bottom of your "
    "library in any order.": [
        triggered(
            f"Moves(what: [{YOURS}], to: Battlefield)",
            'May(then: [Note(what: Top(count: Power(Triggering)), slot: "seen"), Reveal(what: Slot("seen"), to: You), '
            'Choose(from: [In(Library), Among(Slot("seen"))], slot: "one"), '
            'Move(what: Those(Slot("seen"), [Not(Among(Slot("one")))]), to: Library, bottom: true)])',
        )
    ],
    # Elder Brain
    "Whenever ~ attacks a player, exile all cards from that player's hand, then they draw that many cards. You may "
    "play lands and cast spells from among the exiled cards for as long as they remain exiled. If you cast a spell "
    "this way, you may spend mana as though it were mana of any color to cast it.": [
        triggered(
            "Attacks(what: [This], whom: [Player])",
            'Move(what: All([In(Hand), OwnedBy(TriggeringPlayer)]), to: Exile, slot: "it")',
            f"Draw(who: TriggeringPlayer, count: Count({IT}))",
            f"Rules(rules: [MayPlay(what: {IT}), AnyMana(of: Spells(what: [Among(Now({IT}))]), colors_only: true)], "
            "until: Forever)",
        )
    ],
    # Old Stickfingers
    "When you cast this spell, reveal cards from the top of your library until you reveal X creature cards. Put all "
    "creature cards revealed this way into your graveyard, then put the rest on the bottom of your library in a random "
    "order.": [
        triggered(
            "Casts(who: You, what: [This])",
            'Note(what: TopUntil(what: [Type(Creature)], count: XOf(Triggering)), slot: "shown")',
            'Reveal(what: Slot("shown"))',
            'Note(what: Those(Slot("shown"), [Type(Creature)]), slot: "those")',
            'Move(what: Slot("those"), to: Graveyard)',
            'Move(what: Those(Slot("shown"), [Not(Among(Slot("those")))]), to: Library, bottom: true, random: true)',
            more="zone: Stack, ",
        )
    ],
    # Assault Suit
    "At the beginning of each opponent's upkeep, you may have that player gain control of equipped creature until end "
    "of turn. If you do, untap it.": [
        triggered(
            "Step(step: Upkeep, whose: Opponents)",
            'Note(what: TriggeringPlayer, slot: "p")',
            'May(then: [Lasting(what: Host(This), does: [Control(Slot("p"))]), Untap(Host(This))])',
        )
    ],
    # Slicer, Hired Muscle
    "At the beginning of each opponent's upkeep, you may have that player gain control of ~ until end of turn. If you "
    "do, untap ~, goad it, and it can't be sacrificed this turn. If you don't, convert it.": [
        triggered(
            "Step(step: Upkeep, whose: Opponents)",
            'Note(what: TriggeringPlayer, slot: "p")',
            'May(then: [Lasting(what: This, does: [Control(Slot("p"))]), Untap(This), '
            "Lasting(what: This, does: [Goaded], until: NextTurn(You)), "
            "Rules(rules: [Cant(what: BeSacrificed([This]))])], or_else: [Transform(This)])",
        )
    ],
    # Call the Spirit Dragons
    "At the beginning of your upkeep, for each color, put a +1/+1 counter on a Dragon you control of that color. If "
    "you put +1/+1 counters on five Dragons this way, you win the game.": [
        triggered(
            "Step(step: Upkeep, whose: You)",
            empty("those"),
            *(
                f'Choose(from: [Subtype("Dragon"), ControlledBy(You), Color({c})], slot: "one"), '
                f'PutCounters(kind: "+1/+1", on: Slot("one")), ThisWay("one"), {also("those", 'Slot("one")')}'
                for c in OF_COLORS
            ),
            'If(cond: Compare(Count(Slot("those")), Ge, N(5)), then: [WinGame(You)])',
        )
    ],
    # The Millennium Calendar
    "Whenever you untap one or more permanents during your untap step, put that many time counters on ~.": [
        triggered(
            "Untapped(what: [ControlledBy(You)])",
            'PutCounters(kind: "time", count: Count(Triggering), on: This)',
            more="together: true, provided: AllOf([TurnOf(You), During(Untap)]), ",
        )
    ],
    "When there are 1,000 or more time counters on ~, sacrifice it and each opponent loses 1,000 life.": [
        triggered(
            'State(Compare(Counters("time", This), Ge, N(1000)))',
            "Sacrifice(who: You, what: [This])",
            "LoseLife(who: Opponents, amount: N(1000))",
        )
    ],
    # Nelly Borca, Impulsive Accuser
    "Whenever one or more creatures an opponent controls deal combat damage to one or more of your opponents, you and "
    "the controller of those creatures each draw a card.": [
        triggered(
            "Damage(source: [Type(Creature), ControlledBy(Opponents)], to: [Opponent], combat: true)",
            "Draw(who: Each([You, Controller(Triggering)]))",
            more="together: true, by_controller: true, to_all: true, ",
        )
    ],
}

CLAUSES |= {
    # The Queen of Dale
    "you recruit": ([], ["Act(act: Recruit)"]),
    # Improvisation Capstone
    "exile cards from the top of your library until you exile cards with total mana value 4 or greater. You may cast "
    "any number of spells from among them without paying their mana costs": (
        [],
        [
            empty("those"),
            f'Process(does: [Move(what: Top(), to: Exile, slot: "one"), {also("those", 'Slot("one")')}], '
            'again: AllOf([Compare(ManaValue(Slot("those")), Lt, N(4)), Compare(CardsIn(Library, You), Ge, N(1))]))',
            'CastFree(what: Slot("those"), any_number: true)',
        ],
    ),
    # Tasha's Hideous Laughter
    "each opponent exiles cards from the top of their library until that player has exiled cards with total mana value "
    "20 or greater": (
        [],
        [
            f'ForEach(what: Opponents, slot: "p", do: [{empty("those")}, Process(does: [Move(what: Top(of: Slot("p")), '
            f'to: Exile, slot: "one"), {also("those", 'Slot("one")')}], again: AllOf([Compare(ManaValue(Slot("those")), '
            'Lt, N(20)), Compare(CardsIn(Library, Slot("p")), Ge, N(1))]))])'
        ],
    ),
    # Kindred Summons
    "choose a creature type. Reveal cards from the top of your library until you reveal X creature cards of the chosen "
    "type, where X is the number of creatures you control of that type. Put those cards onto the battlefield, then "
    "shuffle the rest of the revealed cards into your library": (
        [],
        [
            'ChooseWord(from: Any(CreatureType), slot: "type")',
            'Note(what: TopUntil(what: [Type(Creature), Chosen("type")], count: Count(All([Type(Creature), Chosen("type"), '
            'ControlledBy(You)]))), slot: "shown")',
            'Reveal(what: Slot("shown"))',
            'Move(what: Those(Slot("shown"), [Type(Creature), Chosen("type")]), to: Battlefield)',
            "Shuffle()",
        ],
    ),
    # Not of This World
    "counter target spell or ability that targets a permanent you control.\nThis spell costs {7} less to cast if it "
    "targets a spell or ability that targets a creature you control with power 7 or greater": (
        [aim("In(Stack)", "Targets([In(Battlefield), ControlledBy(You)])")],
        ["Counter(Target(0))"],
    ),
    # One Ring to Rule Them All
    "the Ring tempts you, then each player mills cards equal to your Ring-bearer's power": (
        [],
        [
            "Act(act: Tempt)",
            "Mill(who: Players, count: Power(All([Designated(RingBearer), ControlledBy(You)])))",
        ],
    ),
    "each opponent loses 1 life for each creature card in that player's graveyard": (
        [],
        [
            'ForEach(what: Opponents, slot: "p", do: [LoseLife(who: Slot("p"), amount: Count(All([Type(Creature), '
            'In(Graveyard), OwnedBy(Slot("p"))])))])'
        ],
    ),
    # Another Round
    "exile any number of creatures you control, then return them to the battlefield under their owner's control. Then "
    "repeat this process X more times": (
        [],
        [
            'Remember(slot: "left", value: Sum([X, N(1)]))',
            'Process(does: [Remember(slot: "left", value: Sum([Stored("left"), N(-1)])), '
            f'Choose(from: [{YOURS}], min: N(0), max: {ALL}, slot: "it"), Move(what: {IT}, to: Exile, slot: "it"), '
            f'Move(what: {IT}, to: Battlefield, under: Owner)], again: Compare(Stored("left"), Ge, N(1)))',
        ],
    ),
    # The Legend of Yangchen
    "starting with you, each player chooses up to one permanent with mana value 3 or greater from among permanents your "
    "opponents control. Exile those permanents": (
        [],
        [
            empty("those"),
            'ForEach(what: Players, slot: "p", do: [Choose(who: Slot("p"), from: [ControlledBy(Opponents), '
            f'ManaValue(Ge, N(3))], min: N(0), slot: "one"), {also("those", 'Slot("one")')}])',
            'Move(what: Slot("those"), to: Exile)',
        ],
    ),
    "you may have target opponent draw three cards. If you do, draw three cards": (
        [OPPONENT],
        ["May(then: [Draw(who: Target(0), count: N(3)), Draw(who: You, count: N(3))])"],
    ),
    "airbend up to one other target nonland permanent": (
        [aim("Not(Type(Land))", "Other", more=", min: N(0), max: N(1)")],
        ["Act(act: Airbend, what: Target(0))"],
    ),
    # Selvala's Stampede
    "starting with you, each player votes for wild or free. Reveal cards from the top of your library until you reveal "
    "a creature card for each wild vote. Put those creature cards onto the battlefield, then shuffle the rest into "
    "your library. You may put a permanent card from your hand onto the battlefield for each free vote": (
        [],
        [
            'Vote(Words(["wild", "free"]))',
            'Note(what: TopUntil(what: [Type(Creature)], count: Stored("wild")), slot: "shown")',
            'Reveal(what: Slot("shown"))',
            'Move(what: Those(Slot("shown"), [Type(Creature)]), to: Battlefield)',
            "Shuffle()",
            f'Choose(from: [{YOUR_HAND}, OneOf([{PERMANENT}])], min: N(0), max: Stored("free"), slot: "it")',
            f"Move(what: {IT}, to: Battlefield)",
        ],
    ),
    # Molten Psyche
    "each player shuffles the cards from their hand into their library, then draws that many cards": (
        [],
        [
            'ForEach(what: Players, slot: "p", do: [Remember(slot: "had", value: HandSize(Slot("p"))), '
            'Move(what: All([In(Hand), OwnedBy(Slot("p"))]), to: Library), Shuffle(who: Slot("p")), '
            'Draw(who: Slot("p"), count: Stored("had"))])'
        ],
    ),
    "if you control three or more artifacts, ~ deals damage to each opponent equal to the number of cards that player has "
    "drawn this turn": (
        [],
        [
            "If(cond: Compare(Count(All([Type(Artifact), ControlledBy(You)])), Ge, N(3)), then: [ForEach(what: Opponents, "
            'slot: "p", do: [Damage(to: Slot("p"), amount: HowOften(when: Draws(who: Slot("p"))))])])'
        ],
    ),
    # Cosmic Intervention
    "if a permanent you control would be put into a graveyard from the battlefield this turn, exile it instead. Return "
    "it to the battlefield under its owner's control at the beginning of the next end step": (
        [],
        [
            "Rules(rules: [Replace(would: Move(what: [ControlledBy(You)], from: Battlefield, to: Graveyard), does: ["
            'To(zone: Exile), Also([Note(what: Now(Triggering), slot: "it"), '
            + later(ANY_END, f"Move(what: {IT}, to: Battlefield, under: Owner)")
            + "])])])"
        ],
    ),
    "you may get two rad counters": (
        [],
        ['May(then: [PutCounters(kind: "rad", count: N(2), on: You)])'],
    ),
    # Surge to Victory
    "exile target instant or sorcery card from your graveyard. Creatures you control get +X/+0 until end of turn, "
    "where X is that card's mana value. Whenever a creature you control deals combat damage to a player this turn, "
    "copy the exiled card. You may cast the copy without paying its mana cost": (
        [aim(INSTANT, "In(Graveyard)", "OwnedBy(You)")],
        [
            'Move(what: Target(0), to: Exile, slot: "card")',
            f'Lasting(what: All([{YOURS}]), does: [Boost(power: ManaValue(Slot("card")))])',
            f"Delayed(this_turn: true, ability: (when: Damage(source: [{YOURS}], to: [Player], combat: true), body: ("
            'effects: [CopyCard(what: Slot("card"), slot: "copy"), CastFree(what: Slot("copy"))])))',
        ],
    ),
    # Prishe's Wanderings
    "search your library for a basic land card or Town card, put it onto the battlefield tapped, then shuffle. When "
    "you search your library this way, put a +1/+1 counter on target creature you control": (
        [],
        [
            'Search(what: [OneOf([AllOf([Type(Land), Supertype(Basic)]), Subtype("Town")])], slot: "it")',
            f"Move(what: {IT}, to: Battlefield, tapped: true)",
            "Shuffle()",
            f"Reflexive(body: (targets: [(what: [{YOURS}])], effects: ["
            'PutCounters(kind: "+1/+1", on: Target(0))]))',
        ],
    ),
    # Flood of Tears
    "return all nonland permanents to their owners' hands. If you return four or more nontoken permanents you control "
    "this way, you may put a permanent card from your hand onto the battlefield": (
        [],
        [
            'Note(what: All([Not(Type(Land))]), slot: "those")',
            'Move(what: Slot("those"), to: Hand)',
            'ThisWay("those")',
            'If(cond: Compare(Count(Those(Slot("those"), [Not(Token), ControlledBy(You)])), Ge, N(4)), then: ['
            f'Choose(from: [{YOUR_HAND}, OneOf([{PERMANENT}])], min: N(0), slot: "it"), '
            f"Move(what: {IT}, to: Battlefield)])",
        ],
    ),
    # Apprentice Necromancer
    "return target creature card from your graveyard to the battlefield. That creature gains haste. At the beginning of the "
    "next end step, sacrifice it": (
        [aim("Type(Creature)", "In(Graveyard)", "OwnedBy(You)")],
        [
            'Move(what: Target(0), to: Battlefield, slot: "it")',
            f"Lasting(what: {IT}, does: [Gain([Keyword(Haste)])], until: Forever)",
            later(ANY_END, f"Sacrifice(who: You, what: [Among({IT})])"),
        ],
    ),
    # Deekah, Fractal Theorist
    "create a 0/0 green and blue Fractal creature token. Put X +1/+1 counters on it, where X is that spell's mana value": (
        [],
        [
            f'Create(token: {token("Green, Blue", "Fractal", ("N(0)", "N(0)"))}, slot: "made")',
            'PutCounters(kind: "+1/+1", count: ManaValue(Triggering), on: Slot("made"))',
        ],
    ),
    # Moonmist
    "transform all Humans. Prevent all combat damage that would be dealt this turn by creatures other than Werewolves "
    "and Wolves": (
        [],
        [
            'Transform(All([Subtype("Human")]))',
            'Rules(rules: [Replace(would: Damage(by: [Type(Creature), Not(OneOf([Subtype("Werewolf"), Subtype("Wolf")]))], '
            "combat: true), does: [Prevent(None)])])",
        ],
    ),
    # Walking Bulwark
    "until end of turn, target creature with defender gains haste, can attack as though it didn't have defender, and assigns "
    "combat damage equal to its toughness rather than its power": (
        [aim("Type(Creature)", "Has(Defender)")],
        [
            "Lasting(what: Target(0), does: [Gain([Keyword(Haste), AttackAsThough(what: [This], lacks: Defender), "
            "UsesToughness(what: [This], to: [AssignDamage])])])"
        ],
    ),
}
