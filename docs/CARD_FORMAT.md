# The card format

For whoever writes cards by hand, and for the author of a program that generates them from Oracle
text. It has three parts:

- this document: how to translate a card, everyday phrases, and then one topic after another;
- [`CARD_REFERENCE.md`](CARD_REFERENCE.md): every type with all its parts, generated from the code;
- the fixture cards in [`crates/cards/data`](../crates/cards/data): real cards under their Oracle
  names. Together with their Oracle text, looked up by name, they are examples to test a compiler
  against.

The types in [`card.rs`](../crates/engine/src/card.rs) *are* the format. Files are lists of cards in
[RON](https://github.com/ron-rs/ron), and unknown fields are errors. Within the tables, `..` stands for
something left out.

## Translating a card

1. **The frame.** Name, mana cost, color indicator, types, power and so on are copied. Leave out what
   isn't printed. More than one face or half: see "Cards with something else printed on them".
2. **Paragraphs.** Each paragraph of the text is one ability, or several for a list of keywords.
   Reminder text (in parentheses) and ability words ("Landfall —") mean nothing and are left out
   (207.2). For an instant or sorcery, everything that isn't another kind of ability goes into one
   `Spell`, in the order of the text (608.2c).
3. **The kind of ability** follows from its form (113.3): a colon outside quotation marks makes it
   `Activated`; "when", "whenever", or "at" at its beginning `Triggered`; "if ... would ... instead",
   "prevent", "as ... enters", "enters with", and "skip" `Replace`; everything else on a permanent
   is static: `Static` for what objects are or have, and `Cant`, `Must`, `CostChange`, or
   one of the other abilities for what players and creatures may do.
4. **Targets.** Every use of the word "target" becomes an entry in `targets`, in the order of the text,
   and the effects call them `Target(0)`, `Target(1)`. What the text says about the target ("target
   creature you control") is its `what`. Without the word "target" nothing is a target: "choose a
   creature" is the effect `Choose`, made as the spell resolves.
5. **Effects** are one entry for each instruction. Things that happen at the same time, such as "each
   creature gets", "destroy all", or "each player discards", are one entry about several objects.
   "Then" and a new sentence are a new entry. "Each player ..., then ..." for one after the other is
   `ForEach`.
6. **Pronouns** have to be resolved:

   | Text | Meaning |
   |---|---|
   | the card's own name, "this creature" | `This` |
   | "you", "your" | `You` |
   | "it", "that creature", after a target | `Target(0)` |
   | "it", after something an earlier effect made, moved, or chose | give that effect a `slot: "it"` and say `Slot("it")` |
   | "it", "that player", "that much", in a triggered ability | `Triggering`, `TriggeringPlayer`, `TriggeringAmount`; for the other party, such as what was dealt the damage, `TriggeringOther` |
   | "return it", "exile it", about something that has changed zones as the ability triggered | `Now(Triggering)`, or `Now(This)` (400.7) |
   | "enchanted creature", "equipped creature" | `Host(This)` |
   | "its controller", "its owner" | `Controller(..)`, `Owner(..)` |
   | "the exiled card", from another ability of this card | `Link("x")` there and `Linked("x")` here (607) |
   | "they", for each of several players in turn | the slot of `ForEach` |
   | "this way" | the slot of the effect that did it, or `Stored("..")` for a number |

7. **Durations.** `Lasting` and `Rules` end at the end of the turn. If the text says no duration, write
   `until: Forever`.
8. **Defaults.** Filters are about permanents on the battlefield unless they name a zone. `ControlledBy`
   and `OwnedBy` aren't implied by "your graveyard": that is `In(Graveyard), OwnedBy(You)`.
9. **Check it.** Reading a definition finds misspelled words and fields. It doesn't find a `Target(1)`
   where there is one target, or a `Slot` that nothing fills: these are simply empty in a game. A
   compiler should look for them itself, and compare a few cards of each pattern with a test like those
   in `crates/cards/tests/rules`.

What can't be written this way needs a new part in `card.rs`. Better refuse such a card than
leave out a sentence: a card without one of its abilities makes every simulation with it wrong
without a sign of that.

## Everyday phrases

A test reads every entry on the right, so they can be copied as they are. In these tables `Target(0)` is
a target from `targets: [(what: [Type(Creature)])]`, or whatever else the text says.

### Everyday abilities

| Oracle text | Ability |
|---|---|
| "Flying, vigilance" | `Keyword(Flying), Keyword(Vigilance)` |
| "Ward {2}" | `Named(word: Ward, cost: [Mana("{2}")])` |
| "{T}: Add {G}." | `Activated(cost: [Tap], body: (effects: [AddMana([Green])]))` |
| "{T}: Add one mana of any color." | `Activated(cost: [Tap], body: (effects: [AddManaOf(choices: AnyColor)]))` |
| "{1}{R}, Sacrifice this creature: It deals 2 damage to any target." | `Activated(cost: [Mana("{1}{R}"), Sacrifice(what: [This])], body: (targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(2))]))` |
| "[Cost]: [effect]. Activate only as a sorcery and only once each turn." | `Activated(cost: [Tap], sorcery_speed: true, per_turn: 1, body: (effects: [Draw(who: You)]))` |
| "+1: Draw a card." of a planeswalker | `Activated(cost: [Loyalty(N(1))], body: (effects: [Draw(who: You)]))` |
| "When this creature enters, draw a card." | `Triggered(when: Moves(what: [This], to: Battlefield), body: (effects: [Draw(who: You)]))` |
| "When this creature enters, you may destroy target artifact." | `Triggered(when: Moves(what: [This], to: Battlefield), body: (targets: [(what: [Type(Artifact)])], effects: [May(then: [Destroy(Target(0))])]))` |
| "At the beginning of your upkeep, if you control no creatures, you lose 1 life." | `Triggered(when: Step(step: Upkeep, whose: You), only_if: Not(Exists([Type(Creature), ControlledBy(You)])), body: (effects: [LoseLife(who: You, amount: N(1))]))` |
| "Creatures you control get +1/+1." | `Static(what: [Type(Creature), ControlledBy(You)], does: [Boost(power: N(1), toughness: N(1))])` |
| "Other Goblins you control have haste." | `Static(what: [Subtype("Goblin"), ControlledBy(You), Other], does: [Gain([Keyword(Haste)])])` |
| "As long as you control an Island, this creature has flying." | `Static(what: [This], only_if: Exists([Subtype("Island"), ControlledBy(You)]), does: [Gain([Keyword(Flying)])])` |
| "Enchant creature", "Enchanted creature gets +2/+2." | `Enchant([Type(Creature)]), Static(what: [Among(Host(This))], does: [Boost(power: N(2), toughness: N(2))])` |
| "Equipped creature has trample.", "Equip {3}" | `Static(what: [Among(Host(This))], does: [Gain([Keyword(Trample)])]), Named(word: Equip, cost: [Mana("{3}")])` |
| "This land enters tapped." | `Replace(would: Enter(), does: [Tapped])` |
| "This creature enters with X +1/+1 counters on it." | `Replace(would: Enter(), does: [Counters(kind: "+1/+1", count: X)])` |
| "As an additional cost to cast this spell, sacrifice a creature." | `AdditionalCost([Sacrifice(what: [Type(Creature)])])` |
| "If [condition], you may cast this spell without paying its mana cost." | `AlternativeCost(cost: [], only_if: Exists([Type(Creature), ControlledBy(You)]))` |
| "This spell costs {1} less to cast for each creature you control." | `CostChange(of: This, by: Less(mana: "{1}"), times: Count(All([Type(Creature), ControlledBy(You)])))` |
| "Creature spells you cast cost {1} less to cast." | `CostChange(of: Spells(cast_by: You, what: [Type(Creature)]), by: Less(mana: "{1}"))` |
| "You may play an additional land on each of your turns." | `MoreLands(1)` |
| "You may activate the loyalty abilities of [this] twice each turn rather than only once." | `LoyaltyTwice([This])` |
| "You have no maximum hand size." | `HandSize(who: You, to: Unlimited)` |
| "Choose one — Draw a card. / You gain 3 life." | `Spell(modes: (options: [(effects: [Draw(who: You)]), (effects: [GainLife(who: You, amount: N(3))])]))` |

### Everyday effects

| Oracle text | Effects |
|---|---|
| "[This] deals 3 damage to any target." | `Damage(to: Target(0), amount: N(3))` |
| "[This] deals 2 damage to each creature and each player." | `Damage(to: Each([All([Type(Creature)]), Players]), amount: N(2))` |
| "Target creature deals damage equal to its power to target creature." | `Damage(source: Target(0), to: Target(1), amount: Power(Target(0)))` |
| "Destroy target creature." | `Destroy(Target(0))` |
| "Destroy all creatures. They can't be regenerated." | `DestroyForGood(All([Type(Creature)]))` |
| "Exile target creature." | `Move(what: Target(0), to: Exile)` |
| "Exile target creature until this leaves the battlefield." | `ExileUntilLeaves(what: Target(0))` |
| "Return target creature to its owner's hand." | `Move(what: Target(0), to: Hand)` |
| "Put target creature on top of its owner's library." | `Move(what: Target(0), to: Library)` |
| "... on the bottom of its owner's library." | `Move(what: Target(0), to: Library, bottom: true)` |
| "Its owner shuffles it into their library." | `Move(what: Target(0), to: Library), Shuffle(who: Owner(Target(0)))` |
| "Return target creature card from your graveyard to the battlefield." | `Move(what: Target(0), to: Battlefield)` |
| "Put [it] onto the battlefield under your control." | `Move(what: Target(0), to: Battlefield, under: You)` |
| "Exile target creature, then return it to the battlefield under its owner's control." | `Move(what: Target(0), to: Exile, slot: "it"), Move(what: Slot("it"), to: Battlefield, under: Owner)` |
| "Return it to the battlefield at the beginning of the next end step." | `Move(what: Target(0), to: Exile, slot: "it"), Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [Move(what: Slot("it"), to: Battlefield, under: Owner)])))` |
| "Counter target spell." | `Counter(Target(0))` |
| "Counter target spell unless its controller pays {3}." | `MayPay(who: Controller(Target(0)), cost: [Mana("{3}")], or_else: [Counter(Target(0))])` |
| "Draw two cards." | `Draw(who: You, count: N(2))` |
| "Draw two cards, then discard a card." | `Draw(who: You, count: N(2)), Discard(who: You)` |
| "Each player discards their hand." | `Discard(who: Players, these: All([In(Hand)]))` |
| "Target opponent reveals their hand. You choose a nonland card from it. That player discards that card." | `Reveal(what: All([In(Hand), OwnedBy(Target(0))])), Choose(from: [In(Hand), OwnedBy(Target(0)), Not(Type(Land))], slot: "it"), Discard(who: Target(0), these: Slot("it"))` |
| "Mill three cards." | `Mill(who: You, count: N(3))` |
| "Scry 2." "Surveil 1." | `Act(act: Scry, count: N(2)), Act(act: Surveil, count: N(1))` |
| "Look at the top three cards of your library. Put one of them into your hand and the rest on the bottom in any order." | `Note(what: Top(count: N(3)), slot: "top"), Reveal(what: Slot("top"), to: You), Choose(from: [In(Library), Among(Slot("top"))], slot: "it"), Move(what: Slot("it"), to: Hand), Move(what: Those(Slot("top"), [Not(Among(Slot("it")))]), to: Library, bottom: true)` |
| "Search your library for a basic land card, put it onto the battlefield tapped, then shuffle." | `Search(what: [Type(Land), Supertype(Basic)], slot: "it"), Move(what: Slot("it"), to: Battlefield, tapped: true), Shuffle()` |
| "Search your library for a creature card, reveal it, put it into your hand, then shuffle." | `Search(what: [Type(Creature)], reveal: true, slot: "it"), Move(what: Slot("it"), to: Hand), Shuffle()` |
| "You gain 3 life and each opponent loses 3 life." | `GainLife(who: You, amount: N(3)), LoseLife(who: Opponents, amount: N(3))` |
| "You gain life equal to the life lost this way." | `LoseLife(who: Opponents, amount: N(1), slot: "lost"), GainLife(who: You, amount: Stored("lost"))` |
| "Target creature gets +3/+3 and gains trample until end of turn." | `Lasting(what: Target(0), does: [Boost(power: N(3), toughness: N(3)), Gain([Keyword(Trample)])])` |
| "Creatures you control gain indestructible until end of turn." | `Lasting(what: All([Type(Creature), ControlledBy(You)]), does: [Gain([Keyword(Indestructible)])])` |
| "Gain control of target creature until end of turn. Untap it." | `Lasting(what: Target(0), does: [Control(You)]), Untap(Target(0))` |
| "Gain control of target creature." | `Lasting(what: Target(0), does: [Control(You)], until: Forever)` |
| "Put a +1/+1 counter on each creature you control." | `PutCounters(kind: "+1/+1", on: All([Type(Creature), ControlledBy(You)]))` |
| "Each opponent gets a poison counter." | `PutCounters(kind: "poison", on: Opponents)` |
| "Proliferate." | `Act(act: Proliferate)` |
| "Tap target creature. It doesn't untap during its controller's next untap step." | `Tap(Target(0)), Rules(rules: [Cant(what: UntapInStep([Among(Target(0))]))], until: AfterUntap(Controller(Target(0))))` |
| "Create two 1/1 white Soldier creature tokens with vigilance." | `Create(count: N(2), token: New(types: [Creature], subtypes: ["Soldier"], colors: [White], power: N(1), toughness: N(1), abilities: [Keyword(Vigilance)]))` |
| "Create a Treasure token." | `Create(token: Named(Treasure))` |
| "Create a token that's a copy of target creature." | `Create(token: CopyOf(of: Target(0)))` |
| "Each player sacrifices a creature of their choice." | `Sacrifice(who: Players, what: [Type(Creature)])` |
| "Sacrifice this creature at the beginning of the next end step." | `Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [Sacrifice(who: You, what: [This])])))` |
| "Copy target spell. You may choose new targets for the copy." | `Copy(what: Target(0), new_targets: true)` |
| "You may pay {2}. If you do, draw a card." | `MayPay(cost: [Mana("{2}")], then: [Draw(who: You)])` |
| "You may sacrifice a creature. If you don't, you lose 2 life." | `MayPay(cost: [Sacrifice(what: [Type(Creature)])], or_else: [LoseLife(who: You, amount: N(2))])` |
| "If you control an artifact, draw a card. Otherwise, scry 1." | `If(cond: Exists([Type(Artifact), ControlledBy(You)]), then: [Draw(who: You)], or_else: [Act(act: Scry, count: N(1))])` |
| "When you do, ..." | `MayPay(cost: [Discard(count: N(1), what: [])], then: [Reflexive(body: (targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(2))]))])` |
| "Creatures can't block this turn." | `Rules(rules: [Cant(what: Block(what: [Type(Creature)]))])` |
| "Prevent all combat damage that would be dealt this turn." | `Rules(rules: [Replace(would: Damage(combat: true), does: [Prevent(None)])])` |
| "Target creature can't be blocked this turn." | `Rules(rules: [Cant(what: Block(whom: [Among(Target(0))]))])` |
| "Take an extra turn after this one." | `ExtraTurn()` |
| "You get an emblem with [ability]." | `Emblem(abilities: [Static(what: [Type(Creature), ControlledBy(You)], does: [Boost(power: N(1), toughness: N(1))])])` |
| "Target player loses the game." | `LoseGame(Target(0))` |
| "For each player, ..., one after the other" | `ForEach(what: Players, slot: "they", do: [Sacrifice(who: Slot("they"), what: [Type(Creature)])])` |

### Everyday costs

| Oracle text | Cost |
|---|---|
| "{2}{G}, {T}" | `Mana("{2}{G}"), Tap` |
| "Pay 2 life" | `Life(N(2))` |
| "Sacrifice this artifact" | `Sacrifice(what: [This])` |
| "Sacrifice another creature" | `Sacrifice(what: [Type(Creature), Other])` |
| "Discard a card", "discard this card" | `Discard(what: []), Discard(what: [This])` |
| "Exile two cards from your graveyard" | `Exile(what: [In(Graveyard), OwnedBy(You)], count: N(2))` |
| "Tap two untapped creatures you control" | `TapUntapped(what: [Type(Creature)], count: N(2))` |
| "Remove a charge counter from this" | `RemoveCounters(kinds: ["charge"])` |
| "Return a land you control to its owner's hand" | `Return(what: [Type(Land)])` |

### Everyday triggers

| Oracle text | `when` |
|---|---|
| "When this creature enters" | `Moves(what: [This], to: Battlefield)` |
| "Whenever another creature you control enters" | `Moves(what: [Type(Creature), ControlledBy(You), Other], to: Battlefield)` |
| "Whenever a land you control enters" (landfall) | `Moves(what: [Type(Land), ControlledBy(You)], to: Battlefield)` |
| "When this creature dies" | `Moves(what: [This], from: Battlefield, to: Graveyard)` |
| "Whenever this creature enters or attacks" | `AnyOf([Moves(what: [This], to: Battlefield), Attacks(what: [This])])` |
| "When this leaves the battlefield" | `Moves(what: [This], from: Battlefield)` |
| "At the beginning of your upkeep", "of each end step" | `AnyOf([Step(step: Upkeep, whose: You), Step(step: End, whose: Players)])` |
| "At the beginning of combat on your turn" | `Step(step: BeginCombat, whose: You)` |
| "Whenever this creature attacks" | `Attacks(what: [This])` |
| "Whenever you attack" | `AttacksWith(who: You)` |
| "Whenever this creature blocks", "becomes blocked" | `AnyOf([Blocks(what: [This]), BecomesBlocked(what: [This])])` |
| "Whenever this creature deals combat damage to a player" | `Damage(source: [This], to: [Player], combat_only: true)` |
| "Whenever this creature is dealt damage" | `Damage(source: [], to: [This])` |
| "Whenever you cast a noncreature spell" | `Casts(who: You, what: [Not(Type(Creature))])` |
| "Whenever this becomes the target of a spell or ability an opponent controls" | `Targeted(what: [This], by: [ControlledBy(Opponents)])` |
| "Whenever you draw a card" | `Draws(who: You)` |
| "Whenever an opponent discards a card" | `Discards(who: Opponents)` |
| "Whenever you gain life", "whenever a player loses life" | `AnyOf([GainsLife(who: You), LosesLife(who: Players)])` |
| "Whenever you sacrifice a permanent" | `Sacrifices(who: You, what: [])` |
| "Whenever this becomes tapped" | `Tapped(what: [This])` |
| "Whenever one or more +1/+1 counters are put on this" | `CountersPut(kind: "+1/+1", what: [This])` |
| "Whenever you tap a land for mana" | `TappedForMana(what: [Type(Land), ControlledBy(You)])` |
| "When you control no Islands" (a state) | `State(Not(Exists([Subtype("Island"), ControlledBy(You)])))` |

"Whenever one or more creatures ..." is the trigger for one with `together: true` beside `when`, and "this
ability triggers only once each turn" is `per_turn: 1`. What is so as it happens, without an "if", is
`provided: ..`, which isn't asked again: "attacks while saddled", "whenever you draw your second card each
turn" is `when: Draws(who: You), provided: Compare(HowOften(when: Draws(who: You)), Eq, N(2))`.

### Everyday conditions

| Oracle text | Condition |
|---|---|
| "if you control a Forest" | `Exists([Subtype("Forest"), ControlledBy(You)])` |
| "if you control three or more artifacts" | `Compare(Count(All([Type(Artifact), ControlledBy(You)])), Ge, N(3))` |
| "if an opponent controls more lands than you" | `Exists([Opponent, Controls([Type(Land)], Gt, Count(All([Type(Land), ControlledBy(You)])))])` |
| "if you have 5 or less life" | `Compare(Life(You), Le, N(5))` |
| "if you have no cards in hand" | `Compare(HandSize(You), Eq, N(0))` |
| "if there are seven or more cards in your graveyard" (threshold) | `Compare(CardsIn(Graveyard, You), Ge, N(7))` |
| "if it's your turn", "if it's not your turn" | `AnyOf([TurnOf(You), Not(TurnOf(You))])` |
| "if a creature died this turn" (morbid) | `Happened(when: Moves(what: [Type(Creature)], from: Battlefield, to: Graveyard))` |
| "if you gained 3 or more life this turn" | `Compare(HowMuch(when: GainsLife(who: You)), Ge, N(3))` |
| "if you had a land enter the battlefield under your control this turn" | `Happened(when: Moves(what: [Type(Land), ControlledBy(You)], to: Battlefield))` |
| "if you've cast two or more spells this turn" | `Compare(HowOften(when: Casts(who: You)), Ge, N(2))` |
| "if you attacked this turn" (raid) | `Compare(AttackedWith(You), Ge, N(1))` |
| "if it has a +1/+1 counter on it" | `Is(Triggering, [HasCounter("+1/+1")])` |
| "as long as this creature is tapped" | `Is(This, [Tapped])` |
| "if you cast it" | `WasCast(You)` |
| "if this spell was kicked" | `Paid("Kicker")` |

"If an opponent controls more" with several opponents compares with all of them together when it is
written like that; "if any one opponent does" is `Exists` with a player filter, or `ForEach`.

**What has happened** is asked in the words of triggers: whatever comes after "whenever" can be asked of the
turn so far, and it is as things were then, wherever they are now (608.2i). `Happened(when: ..)` is a
condition, `HowOften(when: ..)` a number of times, and `HowMuch(when: ..)` the amounts together. The filter
`Happened(when: .., to: ..)` is what it happened to: `It` (what died, what dealt the damage), `Player`, or
`Other` (what was dealt damage). `during: LastTurn` and `during: Combat` look elsewhere. What counts by
itself (`first`, `exactly`), and steps, can't be asked, and the card is refused.

### Everyday numbers

| Oracle text | Value |
|---|---|
| "X" of the cost | `X` |
| "the number of creatures you control" | `Count(All([Type(Creature), ControlledBy(You)]))` |
| "twice the number of cards in your hand" | `Times(2, HandSize(You))` |
| "the number of creatures that died this turn" | `HowOften(when: Moves(what: [Type(Creature)], from: Battlefield, to: Graveyard))` |
| "the amount of life you gained this turn" | `HowMuch(when: GainsLife(who: You))` |
| "its power", "that spell's mana value" | `Sum([Power(Target(0)), ManaValue(Target(0))])` |
| "half their life, rounded up" | `Half(of: Life(Target(0)), up: true)` |
| "the number of cards in all graveyards" | `CardsIn(Graveyard, Players)` |
| "the number of charge counters on this" | `Counters("charge", This)` |
| "the greatest power among creatures you control" | `Highest(Power, All([Type(Creature), ControlledBy(You)]))` |
| "the number of card types among cards in all graveyards" | `TypesAmong(All([In(Graveyard)]))` |
| "that much" | `TriggeringAmount` |
| "1 plus the number of ..." | `Sum([N(1), Count(All([Type(Land)]))])` |

### Everyday descriptions

| Oracle text | Filters |
|---|---|
| "nonland permanent an opponent controls" | `Not(Type(Land)), ControlledBy(Opponents)` |
| "artifact or enchantment" | `OneOf([Type(Artifact), Type(Enchantment)])` |
| "nonblack, nonartifact creature" | `Type(Creature), Not(Color(Black)), Not(Type(Artifact))` |
| "creature with flying", "without flying" | `OneOf([Has(Flying), Not(Has(Flying))])` |
| "creature with power 4 or greater" | `Type(Creature), Power(Ge, N(4))` |
| "permanent with mana value 3 or less" | `ManaValue(Le, N(3))` |
| "attacking or blocking creature" | `Type(Creature), OneOf([Attacking, Blocking])` |
| "tapped creature", "nontoken creature" | `Type(Creature), Tapped, Not(Token)` |
| "legendary Elf", "basic land" | `OneOf([AllOf([Supertype(Legendary), Subtype("Elf")]), AllOf([Supertype(Basic), Type(Land)])])` |
| "creature card in your graveyard" | `Type(Creature), In(Graveyard), OwnedBy(You)` |
| "instant or sorcery spell" | `In(Stack), Spell, OneOf([Type(Instant), Type(Sorcery)])` |
| "activated or triggered ability" | `In(Stack), OneOf([ActivatedAbility, TriggeredAbility])` |
| "creature named Llanowar Elves" | `Type(Creature), Named("Llanowar Elves")` |
| "player or planeswalker" | `OneOf([Player, Type(Planeswalker)])` |
| "another target creature", with this as the source | `Type(Creature), Other` |
| "another target creature", beside a first target | `Type(Creature), Not(Among(Target(0)))` |

### Everyday restrictions

| Oracle text | Ability |
|---|---|
| "This creature can't block." | `Cant(what: Block(what: [This]))` |
| "This creature can't be blocked." | `Cant(what: Block(whom: [This]))` |
| "... can't be blocked except by two or more creatures." | `Cant(what: BeBlockedByFewerThan(n: 2, what: [This]))` |
| "This creature attacks each combat if able." | `Must(what: Attack(what: [This]))` |
| "Enchanted creature can't attack or block, and its activated abilities can't be activated." | `Cant(what: Attack(what: [Among(Host(This))])), Cant(what: Block(what: [Among(Host(This))])), Cant(what: Use(Abilities(of: [Among(Host(This))], mana: true)))` |
| "Creatures can't attack you unless their controller pays {2} for each creature they control that's attacking you." | `AttackCost(whom: You, cost: [Mana("{2}")])` |
| "This spell can't be countered." | `Cant(what: BeCountered([This]))` |
| "Players can't gain life." | `Cant(what: GainLife(Players))` |
| "Your opponents can't cast more than one spell each turn." | `Cant(what: CastMoreThan(who: Opponents, each_turn: 1))` |
| "You may cast spells as though they had flash." | `AsThoughFlash(of: Spells(cast_by: You))` |
| "If a creature would die, exile it instead." | `Replace(would: Move(what: [Type(Creature)], from: Battlefield, to: Graveyard), does: [To(zone: Exile)])` |
| "If an effect would create tokens, it creates twice that many instead." | `Replace(would: CreateTokens(who: Players), does: [Amount(Times(2, TriggeringAmount))])` |

### Everyday durations

| Oracle text | `until` |
|---|---|
| "until end of turn", "this turn" | `EndOfTurn` |
| "until your next turn" | `NextTurn(You)` |
| "until the end of your next turn" | `EndOfNextTurn(You)` |
| "during your next turn" (of `Rules`) | `DuringNextTurn(You)`: it does nothing before |
| "for as long as you control this" | `While(Exists([This, ControlledBy(You)]))` |
| no duration | `Forever` |

## A card

What isn't printed is left out. A card without `mana_cost` has none, which isn't `{0}`.
Basic lands need no ability: a basic land type brings its own (305.6).

```ron
(name: "Llanowar Elves", mana_cost: "{G}", types: [Creature], subtypes: ["Elf", "Druid"],
 power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Green])])),
])
```

## Abilities

| Text | Ability |
|---|---|
| What an instant or sorcery does | `Spell(body)` |
| "[Cost]: [effect]" | `Activated(cost, body, ...)` |
| "Any player may activate this ability" | `Activated(cost, anybody: true, body)`; `You` is whoever activates it |
| "Any player may activate this ability but only if [this spell] is on the stack" | `Activated(cost, zone: Stack, anybody: true, body)` |
| "Destroy target creature of an opponent's choice they control" | `Activated(opponent: "they", body: (targets: [(what: [Type(Creature), ControlledBy(Slot("they"))], by: Slot("they"))], ..))`: it can be activated if there is a target for one of them |
| "Target opponent who controls more creatures than you do as you activate this ability" | `(what: [Opponent], as_chosen: [Controls([Type(Creature)], Gt, Count(..))])`: neither asked as it resolves nor of a new target |
| "When/Whenever/At ..." | `Triggered(when, only_if, body, ...)`; `only_if` is an intervening "if" |
| "[These] get/have/are/lose ..." | `Static(what, does, only_if)` |
| "[This]'s power is equal to ...", changeling | `Defines(does)` (characteristic-defining, 604.3) |
| "[Something] can't ..." | `Cant(what, only_if)` |
| "attacks if able" | `Must` |
| "cost {1} less" | `CostChange` |
| "Enchant [quality]" | `Enchant(filters)` |
| "Morph [cost]", "disguise [cost]" | `Morph(cost)`, `Morph(cost, disguise: true)` |
| A keyword | `Keyword(Flying)` |
| "Cycling {2}", "equip legendary creature {3}" | `Named(word: Cycling, cost: [..])`, see below |

Paragraphs are abilities; one paragraph can hold several.

### Keyword abilities

A keyword without anything after it is `Keyword(Flanking)`. One with a cost, a number, or a quality
is `Named(word, cost, n, what, name)`, with only the parts that the card has:

| Oracle text | |
|---|---|
| "Ward {2}", "Ward—Pay 3 life" | `Named(word: Ward, cost: [Mana("{2}")])`, `cost: [Life(N(3))]` |
| "Echo {X}, where X is your life total" | `Named(word: Echo, cost: [Generic(Life(You))])` |
| "Basic landcycling {1}" | `Named(word: Typecycling, what: [Type(Land), Supertype(Basic)], cost: [Mana("{1}")])` |
| "Equip legendary creature {3}" | `Named(word: Equip, what: [Supertype(Legendary)], cost: [Mana("{3}")])` |

What most of them mean is written in this same language in `crates/engine/src/keywords.ron`, where
`Given` stands for the card's cost, number, or filters. The engine puts those abilities next to the
keyword and removes them with it, so nothing about a keyword is written on a card besides its line.
`Named(word: Protection, what: [Color(Red)])` is protection from red, without `what` it is
protection from everything, and `spares` is what "this effect doesn't remove". Several qualities
are several abilities. "You have hexproof" is `PlayersHave(have: [Keyword(Hexproof)])`.
Enchant, landwalk, and morph have forms of their own (`Enchant(..)`, `Landwalk(..)`, `Morph(..)`).
`Has(Cycling)` finds variants such as typecycling too, and so do `Lose([Cycling])` and
`Abilities(word: Some(Cycling))` in costs and prohibitions. "The same is true for ..." is
`GainLike(words, from)`. "When you cycle this card" is `Does(act: Cycle, what: [This])`, and
"whenever you cycle or discard a card" just `Discards(who: You)`.

A keyword with a number is `Named(word: Bushido, n: N(1))`. What a keyword's ability has done can
be a trigger: `Does(act: Exploit, what: [This])`, and `Evolve`, `Mentor`, `Renown`, and `Train` in
the same way. "Gain life equal to the life lost this way" and "if counters were put on it this
way" use the `slot` of `LoseLife` and `PutCounters`.

"Both creatures" of a soulbond pair are `Each([This, PairedWith(This)])`, "as long as this creature
is paired" is `Is(This, [Paired])`. "The creature it haunts dies" is
`Moves(what: [Among(TiedTo(This))], from: Battlefield, to: Graveyard)`, which works in exile.
The card exiled with hideaway is `Linked("exiled")`. Backup gives what is written below it on the
card, so the order of the abilities matters there.

What a card has in square brackets because of cleave is `Bracketed([ManaValue(Le, N(2))])` among the
filters.

Bestow is `Named(word: Bestow, cost: [...])`, and "enchanted creature" is `Among(Host(This))` as on
an Aura. Splice is `Named(word: Splice, what: [Subtype("Arcane")], cost: [...])`; the text it adds
is everything on the card, which can't be modal. Assist is a plain keyword.

Vanishing without a number is `n: N(0)`. "Bloodthirst X" is `n: DamageTaken(Opponents)`, and
"modular—sunburst" is `n: ColorsSpent`. "It devoured" is `Linked("devoured")`, and "if tribute
wasn't paid" is `Compare(Stored("tribute"), Eq, N(0))`. The cost of cumulative upkeep can be
anything, such as `AddMana([Red])` or `Draw(N(1))`; `Repeat(count, [...])` is a cost paid that many
times.

Banding is `Keyword(Banding)`, and "bands with other legendary creatures" is
`Named(word: BandsWithOther, what: [Supertype(Legendary), Type(Creature)])`. "Creatures banded with
this" is `BandedWith(This)`.

"[It] phases out" is `Phase(out: ..)`, with `back` for "all phased-out creatures phase in" at the
same time, and `PhaseOutUntilLeaves` for "until this leaves the battlefield". No filter finds a
permanent that is phased out. For triggers there are `PhasesOut` and `PhasesIn`.

## Bodies: targets and effects

A body has `targets`, `effects` that are carried out in order, and perhaps `modes`.
`Target(0)` in an effect is the first entry of `targets`. Each entry is one use of the
word "target", with `min` and `max` for "up to two".

```ron
(name: "Lightning Bolt", mana_cost: "{R}", types: [Instant], abilities: [
    Spell(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(3))]),
])
```

An effect can put what it did into a named `slot` for later ones (`Slot("name")`).
`Link("name")` keeps it for the other ability it is linked with, which calls it
`Linked("name")` (607):

```ron
(name: "Oblivion Ring", mana_cost: "{2}{W}", types: [Enchantment], abilities: [
    Triggered(
        when: Moves(what: [This], to: Battlefield),
        body: (
            targets: [(what: [Not(Type(Land)), Other])],
            effects: [Move(what: Target(0), to: Exile, slot: "exiled"), Link("exiled")],
        ),
    ),
    Triggered(
        when: Moves(what: [This], from: Battlefield),
        body: (effects: [Move(what: Linked("exiled"), to: Battlefield, under: Owner)]),
    ),
])
```

### Less common wordings

| Oracle text | Written as |
|---|---|
| "As long as this isn't on the battlefield, it's ..." (113.6c) | `Static(elsewhere: true, does: [...])` |
| "If this is the third time this ability has resolved this turn" (603.7h) | `Compare(TimesResolved, Eq, N(3))` |
| "When you do [this] and [that] in the same turn" (603.1b) | `HasDone(You, [This, That])` as `only_if` |
| "This ability can't be countered" (603.1a) | `uncounterable: true` in the body |
| "You may pay {1} any number of times. When you do" (603.12a) | `MayPay(any_number: true, ...)`; X is how many times |
| "Any time you could mulligan" (103.5b) | `CouldMulligan(effects: [...])` |
| "Repeat this process" | `Process(does: [...], again: ...)` |
| "Flip a coin. If you win the flip, ..." | `FlipCoin(slot: "won")`, then `If(cond: Compare(Stored("won"), Ge, N(1)), then: [...])` |
| "Each player flips a coin. Each player whose coin comes up heads ..." | `FlipCoin(who: Players, uncalled: true, slot: "heads")`, then `Slot("heads")` |
| "Flip a coin until you lose a flip" | `FlipCoin(until_lost: true, slot: "won")` |
| "Roll a d20 and add [number]", "roll two six-sided dice" | `RollDice(sides: 20, plus: ..., slot: "roll")`, `RollDice(sides: 6, count: N(2), slot: "roll")`; then `Stored("roll")` is the result, or the sum, and `Stored("roll 1")` that of the first |
| "1-9 \| ...", "10 \| ...", "15+ \| ..." | `Table(of: Stored("roll"), rows: [(from: 1, to: 9, does: [...]), (from: 10, to: 10, does: [...]), (from: 15, does: [...])])` |
| "Store those results on it", "reroll any number of its stored results" | `RollDice(..., store: true)`, `RerollStored`; `MostStoredAlike` |
| "Whenever you win a coin flip", "whenever you roll one or more dice", "whenever you roll a 6" | `Flips(who: You, won: true)`, `Rolls(who: You)` with `together: true`, `Rolls(who: You, result: 6)` |
| "If you would flip a coin, instead flip two coins and ignore one" | `Replace(would: FlipCoin(who: You), does: [TwoCoins])`; `Heads` for coins that come up heads |
| "If you would roll one or more dice, instead roll that many plus one and ignore the lowest roll" | `Replace(would: RollDice(who: You), does: [ExtraDie])` |
| "The next time target player would roll one or more dice, they roll that many plus one and you choose one of those rolls to ignore" | `Replace(would: RollDice(who: Target(0)), next: Time, does: [ExtraDieFor(You)])` |
| "If you would roll one or more planar dice, instead roll that many plus one and ignore one" | `ExtraPlanarDie` |
| "Whenever you roll one or more six-sided dice, you may exchange one of those results with its base power or toughness" | `ExchangesRoll(sides: 6)` |
| "After you roll a die, you may pay 1 life. If you do, increase or decrease the result by 1. Do this only once each turn" | `AfterRoll(cost: [Life(N(1))], once: true)`; with `reroll: true`, "to reroll one or more dice" |
| "Cards exiled with its delve ability" (607.2q) | `Now(PaidWith("Delve"))` |
| "Choose ... at random" | `Choose(random: true, ...)` |
| "They cast it without paying its mana cost if able" (118.8c) | `CastFree(must: true, ...)` |
| "You may play the exiled card without paying its mana cost" (305.2a) | `CastFree(what: Linked("exiled"), play: true)`: also a land, if they could play one now |
| "Whenever [this] enlists a creature" (702.154c) | `Does(act: Enlist, to: [This])` |
| "Transform this creature", "convert" (701.27) | `Transform(This)`; `Transforms(what: [This])` triggers, on the face that says "transforms into" itself |
| "Return it to the battlefield transformed" (712.11a) | `Move(what: Now(This), to: Battlefield, transformed: true)` |
| "If no spells were cast last turn" | `Not(Exists([Player, SpellsCastLastTurn(Ge, 1)]))` |
| "As though those cards were in your graveyard" (609.4a) | `AsThoughOwn(Graveyard)`, in `Rules` or by itself |
| "[Spells] you cast gain [ability] as you cast them" (610.5) | `AsCast(of: Spells(...), gain: [Gain([...])])` |
| "The Ring tempts you" (701.54) | `Act(act: Tempt)`; `Does(act: Tempt, who: You)` triggers |
| "[This] is your Ring-bearer" (701.54e) | `Is(This, [Designated(RingBearer), ControlledBy(You)])` |
| "The Ring has tempted you four or more times" | `Compare(TimesTempted(You), Ge, N(4))` |
| "If you cast it any time a sorcery couldn't have been cast" (603.7g) | `CastAtOwnTime` as `only_if` |

`AsCast` is settled as the spell is put on the stack (601.2a), and the spell keeps the ability when
what gave it has left: right for what a spell gains as it is cast. "Spells you cast have cascade" is a
static ability instead (611.3a), `Static(what: [In(Stack), Spell, ControlledBy(You)], ..)`, so that a
giver that was sacrificed to pay for the spell gives nothing. Convoke, delve, and improvise given that
way are an `AsCast` nevertheless, as what can be cast is otherwise not found from the hand. With
`meanwhile: true` they end when what gave them stops doing so.

### Several things together, and other fine print

| Oracle text | Written as |
|---|---|
| "Any number of target creatures with different powers", "with total mana value 3 or less" | `together: [Different(Power)]`, `[Total(ManaValue, Le, N(3))]` in a target, a `Choose`, or a `Search`; also `DifferentNames`, `SameName`, `DifferentPlayers`, `SamePlayer` ("from a single graveyard"), `Same(ManaValue)`, `ShareCreatureType`, `ShareCardType`, `ShareLandType`, `ShareColor` |
| "Up to one creature card and up to one land card", "a basic land card of each type" | `together: [OneEach([[Type(Creature)], [Type(Land)]])]` with `max: N(2)` |
| "Choose X", "choose up to X" (modes) | `modes: (number: (X, X), options: [..])`, `(N(0), X)` |
| "Choose one. If you control a commander as you cast this spell, you may choose both instead" | `modes: (if_so: (cond: Exists([..]), max: 2), options: [..])` |
| "Choose one that hasn't been chosen [this turn]" | `modes: (fresh: Ever, options: [..])`, `fresh: Turn` |
| "Choose one at random"; "each mode must target a different player" | `random: true`; `other_players: true` in `modes` |
| "Choose 1, 2, or 3 at random" | `ChooseNumber(min: 1, max: N(3), random: true, slot: "n")` |
| "Choose artifact, creature, or land" | `ChooseWord(from: These([CardType(Artifact), CardType(Creature), CardType(Land)]), slot: "type")`, "choose a card type" is `from: Any(CardType)`, "a planeswalker type" `Any(PlaneswalkerType)`; `Link` and `Chosen("type")` as for other words |
| "Add {U} or one mana of the chosen color" | `AddManaOf(choices: AnyOf([These([Blue]), Chosen("color")]))` |
| "X can't be 0" | `XIs(Ge, N(1))` among the costs |
| "Spend only black and/or red mana on X", "no more than the amount of {B} spent on X" | `XOnlyAmong([Black, Red])`, `SpentOnX(Black)` |
| "Spend only colored mana on X. No more than one mana of each color may be spent this way" | `XOneOfEach` |
| "Until end of turn, spells and abilities you control that would add colored mana instead add that much white mana" | `Replace(would: AddsMana(who: You), does: [ManaOf(of: These([White]), rather_than: [White, Blue, ..])])`; `Mana(from: ..)` is only what is tapped for mana |
| "Until end of turn, any time you could activate a mana ability, you may pay 1 life. If you do, add {C}" | `Emblem(name: "Channel", this_turn: true, abilities: [Activated(cost: [Life(N(1))], ..)])` |
| "You may spend mana from snow sources as though it were mana of any color to cast those spells" | `snow_as_any: true` in `MayPlayFrom` |
| "Whenever you cast a spell with {H} in its mana cost" | the filter `PhyrexianCost` |
| "Spells that share a color with the spell most recently cast this turn" | the filter `SharesColorWithLastSpell` |
| "For each kind of counter on it, put another counter of that kind on it or remove one from it" | `ForEachKind(of: Target(0), slot: "kind", do: [..])`, where the kind is `"=kind"` |
| "A player activates an ability of an artifact without {T} in its activation cost" | `tap: false` in `Activates` |
| "This turn and next turn" | `until: EndOfFollowingTurn` |
| "Can't be the targets of spells or activated abilities" | `not_triggered: true` in `BeTargeted` |
| "That damage can't be dealt instead to another permanent or player", of what deals it | `Cant(what: RedirectDamageFrom(by: [This], to: [Type(Creature)]))` |
| "Can't be destroyed by lethal damage unless lethal damage dealt by a single source is marked on it" | `Cant(what: DieOfManySources([This]))` |
| "Attacking doesn't cause creatures you control to tap" | `AttacksUntapped(what: [..], only_if: ..)` |
| "You choose how each player votes this turn" | `Rules(rules: [ChoosesVotes])` |
| "Secretly choose a number between 1 and 5 that hasn't been chosen" | `ChooseWord(secret: true, from: Fresh(["1", ..]), slot: "mine")`, asked with `ChoseWord("mine", "1")`; `Remember(slot: "1", value: N(1)), Link("1")` once it is revealed, so that it isn't chosen again |
| "Remove X counters from it: ... for each counter removed this way", with X counted from what is there | `x_as_paid: true` in the `Activated` |
| "The damage dealt this way" | `Damage(.., total: "dealt")`, then `Stored("dealt")` |
| "The number of different powers among ..." | `Different(Power, All([..]))` |
| "The greatest number of cards in a player's hand" | `Most(of: Players, each: HandSize(Slot("it")))` |
| "The greatest number of them that have a creature type in common", "with the same name" | `MostOfOneType(All([..]))`, `MostOfOneName(All([..]))` |
| "The number of {R} in the mana costs of ..." | `ManaSymbols([Red], All([..]))` |
| "The number of times it has mutated"; "your third turn of the game" | `TimesMutated(This)`; `TurnsTaken(You)` |
| "You've cast another spell named ~ this game", "the first spell you've cast this game" | `Compare(SoFar(You, CastsOf("..")), Ge, N(2))`, `Compare(SoFar(You, Casts), Eq, N(0))`; also `Cycled("..")` and `ExtraTurns` |
| "The player to your left", "to your right" | `LeftOf(You)`, `RightOf(You)` |
| "Under target player's control" | `Move(.., to: Battlefield, under: Player(Target(0)))` |
| "Each player may play an additional land this turn", "that player may play that card" | `Rules(who: Players, rules: [MoreLands(1)])`: as if abilities of theirs said so |
| "Until your next turn, whenever a creature attacks, ..." | `Delayed(until: NextTurn(You), ability: (when: .., body: ..))` |
| "Whenever one or more loyalty counters are removed from ..." | `CountersRemoved(kind: "loyalty", what: [..])`; `TriggeringAmount` is how many |
| "Whenever a time counter is removed from ..." (for each of them) | `CountersRemoved(kind: "time", what: [..], each: true)`, and `CountersPut(.., each: true)` for those that are put |
| "As long as this is in the command zone or on the battlefield, other ... cost {1} less" (eminence) | `CostChange(.., in_command_zone: true)` |
| "Except the first one they draw in each of their draw steps" | `Draws(who: Opponents, but_first: true)` |
| "Whenever a player draws their first card during each of their draw steps" | `Draws(who: Players, only_first: true)` |
| "You may activate loyalty abilities of ... on any player's turn any time you could cast an instant" | `LoyaltyAsInstant([..])` |
| "Has all loyalty abilities of ..."; "except its starting loyalty is 1" | `GainLoyalty(All([..]))`; `Loyalty(N(1))` in `except` |
| "As though its power were 2 greater" (crews, saddles, stations, combat damage) | `StrongerFor(to: [Crew, Saddle], by: N(2))` |
| "You may activate abilities of creatures you control as though those creatures had haste" | `AsThoughHaste(what: [..], to: [Activate])`; `[Attack]` for "can attack as though it had haste" |
| "Untap all ... during each other player's untap step" | `AlsoUntaps([..])` |
| "During your next untap step, as you untap your permanents, return this to its owner's hand" | `Rules(rules: [ReturnsAsUntaps([This])], until: AfterUntap(You))` |
| "You draw a card during each opponent's draw step" | `AlsoDraws(in_step_of: Opponents)` |
| "The first activated ability of an artifact you activate each turn costs {2} less" | `CostChange(of: Abilities(activated_by: You, of: [Type(Artifact)]), by: Less(mana: "{2}"), only_if: Compare(Activations(what: [Type(Artifact)]), Eq, N(0)))`; mana abilities count |
| "Creatures with islandwalk can be blocked as though they didn't have islandwalk" | `BlockAsThough(.., land: [Subtype("Island")])` |
| "Loses islandwalk", "with islandwalk" | `LoseThese([Landwalk([Subtype("Island")])])`, the filter `HasExactly(Landwalk([Subtype("Island")]))`: other landwalk isn't meant |
| "This ability costs {1} less to activate for each creature you control" | `Activated(costs: [(by: Less(mana: "{1}"), times: Count(All([..])))], ..)`, and the same `costs` in `Named` for "equip {3}. This ability costs {2} less to activate if it targets a legendary creature" (`only_if: Is(Target(0), [Supertype(Legendary)])`). As `CostChange`, whose `of` is this ability here |
| "You may exile any number of white cards from your hand. This spell costs {2} less to cast for each card exiled this way" | `AdditionalCost([Exile(what: [In(Hand), OwnedBy(You), Color(White), Other], count: OrMore(N(0)), early: true, slot: "exiled")])` and `CostChange(by: Less(mana: "{2}"), times: Count(PaidWith("exiled")))` |
| "Equip abilities you activate that target this creature cost {3} less" | `CostChange(of: Abilities(activated_by: You, word: Equip, targets: [This]), ..)` |
| "... for each [quality] it has" (of the spell whose cost is changed) | `Triggering` in the `times`, `by`, and `only_if` of a `CostChange`; for abilities it is their source |
| "For each {B} in a cost, you may pay 2 life rather than pay that mana" | `LifeFor([Black])` |
| "Domain", "the number of basic land types among lands you control" | `BasicLandTypes(All([Type(Land), ControlledBy(You)]))` |
| "Each creature deals 1 damage to its controller" | `Damage(source: All([..]), to: Controller(Slot("source")), ..)` |
| "Prevent the next 5 damage that would be dealt to any number of targets, divided as you choose" | a target with `divide: N(5)`, `Rules(each: Target(0), rules: [Replace(would: Damage(to: [Among(Slot("it"))]), next: Damage(Divided), does: [Prevent(None)])])` |
| "Activated ability from an artifact source" | `[In(Stack), SourceIs([Type(Artifact)])]` |
| "Exile it with three time counters on it instead" (of a countered spell) | `CounterTo(what: Target(0), to: Exile)`, `PutCounters(kind: "time", count: N(3), on: Those(Now(Target(0)), [In(Exile)]))` |
| "Flashback costs you pay cost {2} less" | `CostChange(of: Spells(cast_by: You, paid: "Flashback"), by: Less(mana: "{2}"))` |
| "If you cast a spell this way, pay life equal to its mana value rather than pay its mana cost" | `MayPlayFrom(.., paying: [Life(ManaValue(This))])`: `This` is the spell |
| "Spells and abilities your opponents control can't cause you to discard cards or sacrifice permanents" | `Cant(what: Cause(by: Opponents, who: You, to: [Discard, Sacrifice]))`; "can't cause their controller to search their library" is `Cause(by: Opponents, to: [Search])` |
| "Those permanents can't phase in" | `Cant(what: PhaseIn([..]))` |
| "Shares a card type with it", "a permanent type" | the filters `SharesCardType(Slot("it"))`, `SharesPermanentType(..)` |
| "Drawn this turn"; "with mana cost {0} or {1}" | the filters `DrawnNow`; `CostIs(["{0}", "{1}"])` |
| "With base power 1"; "with power greater than its base power" | the filters `BasePower(Eq, N(1))`, `BaseToughness`; `Pumped` |
| "From each color that's not in your commander's color identity" | the filter `OutsideIdentity` |
| "Destroy all creatures. You gain 1 life for each creature destroyed this way" | `Destroy(..)`, `ThisWay("gone")`, then `Slot("gone")`: what the effect just before it did something to (moved, destroyed, tapped, untapped, countered, damaged, or put counters on or took them from), as it last was |
| "Whenever you cast or copy an instant or sorcery spell" | `AnyOf([Casts(who: You, what: [..]), Copies(who: You, what: [..])])`; `Triggering` is the spell or the copy |
| "The copy gains haste", of copies that an effect makes | `Copy(.., slot: "copies")` |
| "Whenever you activate an ability, copy it" | `Activates(..)`: `TriggeringOther` is the ability on the stack, `Copy(what: TriggeringOther, new_targets: true)` |
| "When you cycle this card, ... X" (the X of its cycling cost) | `TriggeringAmount` with `Does(act: Cycle, ..)` |
| "Whenever a source deals noncombat damage" | `Damage(.., combat: false)` |
| "Whenever a player mills one or more creature cards" | `Mills(what: [..])` with `together: true, by_player: true` in the `Triggered` |
| "Whenever a spell or ability an opponent controls causes you to discard a card" | `Discards(who: You, caused_by: Opponents)`; "If .. causes you to discard this card, put it onto the battlefield instead" is `Replace(would: Move(to: Graveyard, discard: true, caused_by: Opponents), zone: Hand, does: [To(zone: Battlefield)])` |
| "Whenever you play a card from exile" | `AnyOf([PlaysLand(who: You, from: [Exile]), Casts(who: You, what: [CastFrom(Exile)])])` |
| "Until you reveal two land cards" | `TopUntil(of: You, what: [Type(Land)], count: N(2))`; also `ExileUntil(.., count: N(2))` |
| "The 'legend rule' doesn't apply to permanents you control" | `Cant(what: LegendRule([ControlledBy(You)]))` |
| "Creatures entering don't cause abilities of permanents your opponents control to trigger" | `Cant(what: Trigger(when: Moves(what: [Type(Creature)], to: Battlefield), of: [ControlledBy(Opponents)]))` |
| "Each opponent can cast spells only any time they could cast a sorcery" | `Cant(what: UseUnless(of: Spells(cast_by: Opponents), unless: SorceryTime(TriggeringPlayer)))` |
| "Can't be sacrificed"; "can't be turned face up"; "damage isn't removed from it during cleanup steps" | `Cant(what: BeSacrificed([..]))`; `TurnFaceUp([..])`; `HealInCleanup([..])` |
| "Can't have -1/-1 counters put on them" | `Cant(what: PutCountersOf(kind: "-1/-1", on: [..]))` |
| "You don't lose unspent red mana as steps and phases end"; "that mana becomes colorless instead" | `KeepsMana(who: You, kinds: [Red])`; `KeepsMana(who: You, becomes: Colorless)` |
| "You may cast spells from your hand without paying their mana costs"; "you may pay {0} rather than pay the mana cost for Zombie creature spells you cast" | `MayPayFor(who: You, from: [Hand], cost: [])`; `MayPayFor(who: You, what: [Type(Creature), Subtype("Zombie")], cost: [Mana("{0}")])`, also in `Rules`; `once: true` is "once during each of your turns", with `any_turn: true` "once each turn" |
| "Once each turn, you may cast a creature spell from the top of your library" | `MayPlayFrom(.., once: true, any_turn: true)`; without `any_turn` it is once in each of your turns |
| "You may activate its loyalty abilities two more times this turn" | `Rules(rules: [LoyaltyMore(what: [This], n: 2)])` |
| "For each mana from a Treasure spent to cast it" | `SpentFrom(of: This, from: [Subtype("Treasure")])` |
| "If it wasn't cast", "if you cast it from your hand" (of any object) | the filters `Not(WasCast(Players))`; `WasCast(You), WasCastFrom(Hand)` |
| "An opponent who lost 2 or more life this turn" | the filter `LostLife(Ge, N(2))` with `Player` |
| "Remove up to three counters from it"; "move a counter from it onto ..." (of kinds that are chosen) | `RemoveCounters(count: N(3), from: .., up_to: true)`; `MoveCounters(count: N(1), from: .., onto: ..)`, both without a `kind` |
| "Take an extra turn after this one. At the beginning of that turn's end step, you lose the game" | `ExtraTurn(with: [(when: Step(step: End, whose: Players), body: (effects: [LoseGame(You)]))])` |
| "There's an additional combat phase after this phase. At the beginning of that combat, ..." | `Extra(what: [Combat], with: [(when: Step(step: BeginCombat, whose: Players), body: (..))])` |
| "After the first postcombat main phase this turn, there's an additional combat phase followed by an additional main phase. At the beginning of that combat, ..." | `Extra(what: [Combat, Main], after: Before(End), with: [..])` |
| "Each player loses half their life, rounded up"; "damage to each player equal to the number of creatures that player controls" | `LoseLife(who: Players, amount: Half(of: Life(Slot("them")), up: true))`: `Slot("them")` in the amount of `LoseLife`, `GainLife`, `SetLife`, and `Damage` is whoever it is for |
| "The greatest of", "but not less than 0" | `Max([.., N(0)])`; `Min([..])` |
| "For each other instant and sorcery spell you've cast before it this turn" | `EarlierCasts(of: Triggering, who: You, what: [Other, OneOf([Type(Instant), Type(Sorcery)])])` |
| "Whenever you cast a spell that targets one or more permanents, gain control of those permanents" | `TargetsOf(Triggering)` |
| "Exactly two colors"; "double-faced" | the filters `ColorCount(Eq, N(2))`; `DoubleFaced` |
| "Remove three counters from among creatures you control" (a cost) | `RemoveCounters(count: N(3), from: [Type(Creature), ControlledBy(You)], among: true)`, of `kinds` if some are named |
| "For each opponent, create a token that's attacking that player" (not a planeswalker of theirs) | `Create(.., combat: AttackingPlayers(Opponents))` |
| "Starting with the next opponent in turn order, each player ..." | `ForEach(what: Players, after_you: true, ..)` |
| "Whenever a creature is dealt damage" (once for all that is dealt to it at the same time); "whenever a spell you control deals damage" (once for all it deals) | `Damage(source: [], to: [..])` or `Damage(source: [..])` with `together: true` in the `Triggered` |
| "Whenever one or more creatures you control deal combat damage to one or more players" | `together: true, to_all: true`; without `to_all` it is once for each player |
| "Whenever a spell or ability you control counters a spell" | `Countered(what: [Spell], by: You)` |
| "With mana value less than or equal to the number of cards in its controller's graveyard" | `ManaValue(Le, CardsIn(Graveyard, Controller(Slot("candidate"))))`: `Slot("candidate")` in the number of `Power`, `Toughness`, `PowerAndToughness`, and `ManaValue` is what is being asked about |
| "With total power and toughness 5 or less" | the filter `PowerAndToughness(Le, N(5))` |
| "If you cast it during your main phase, you may choose up to one other target" | `max: If(.., N(2), N(1))`, a number that depends on a condition |
| "Four or more permanent types among cards in your graveyard" | `Compare(PermanentTypesAmong(All([In(Graveyard), OwnedBy(You)])), Ge, N(4))` |
| "You may cast spells from the top of your library by paying 2 life in addition to paying their other costs" | `MayPlayFrom(from: Library, plus: [Life(N(2))])` |
| "If this creature hasn't been exerted this turn, you may exert it as it attacks" | `MayAsAttacks(only_if: .., ..)` |
| "This creature assigns no combat damage this turn" | `Rules(rules: [Cant(what: AssignCombatDamage([This]))])` |
| "You may cast that card. If you do / if you don't, ..." | `CastFree(what: .., slot: "it")`, also `CastFor` and `CastPaying`: the spells that were cast, so `If(cond: Compare(Count(Slot("it")), Ge, N(1)), ..)`. `only: [..]` is what the spell has to be like, in all three |
| "If you controlled a Dragon as you cast this spell" | `NotesAsCast(name: "dragon", only_if: Exists([Subtype("Dragon"), ControlledBy(You)]))` as an ability of its own, asked with `SoAsCast("dragon")` by the spell or the permanent that it became |
| "Add two mana of different colors" | `AddManaOf(choices: AnyColor, count: N(2), different: true)` |
| "Spend this mana only to cast an Equipment spell or activate an equip ability" | `only: [Cast([Subtype("Equipment")]), Word(Equip)]` |
| "Equip {0}. Activate only once each turn." | `Named(word: Equip, cost: [Mana("{0}")], per_turn: 1)` |
| "You may cast an instant spell from among those cards this turn" (one, and then no other) | `Rules(rules: [MayPlay(what: Those(Slot("it"), [Type(Instant)]), once: true)])` |
| "Players can't pay life or sacrifice nonland permanents to cast spells or activate abilities" | `Cant(what: PayWith(life: true, sacrifice: [Not(Type(Land))]))`, or `who: Opponents` |
| "As long as it hasn't dealt damage yet" | the filter `Not(HasDealtDamage)` |
| "The number of times it's been cast from the command zone this game" | `TimesLed(This)`; `CommanderCasts` is for all your commanders together |
| "Choose two colors" | `ChooseWord(from: Any(Color), slot: "a"), ChooseWord(from: Any(Color), other_than: ["a"], slot: "b")` |
| "Pay any amount of life" as an instruction, which isn't losing life | `ChooseNumber(max: Life(You), slot: "n"), MayPay(must: true, cost: [Life(Stored("n"))])` |
| "Whenever you cast a kicked spell", "spend this mana only to cast kicked spells" | the filter `PaidFor("Kicker")`, whichever kicker costs it has: `Casts(who: You, what: [PaidFor("Kicker")])`, `only: [Cast([PaidFor("Kicker")])]` |
| "Can't attack or block unless you tap an untapped creature you control not declared as an attacking or blocking creature" | `AttackCost` and `BlockCost` with `TapUntapped(what: [Type(Creature), ControlledBy(You), Not(ChosenToAttack), Not(ChosenToBlock)])` |
| "As long as it's attacking alone" | the filter `AttackingAlone` |
| "A third of their life, rounded up" | `Share(of: Life(Slot("them")), parts: 3, up: true)` |
| "Whenever you pay life" | `LosesLife(who: You, paid: true)` |
| "Whenever this Equipment becomes attached to a creature", also as it enters | `Attached(what: [This], to: [Type(Creature)])`; the creature is `TriggeringOther` |
| "During your last turn" | `during: YourLastTurn` |
| "If you haven't been dealt combat damage since your last turn" | `Compare(HowOften(when: Damage(source: [], to: [Among(You)], combat: true), during: SinceYourLastTurn), Eq, N(0))` |
| "Three or more sources you controlled dealt damage this turn" | `Compare(HowMany(when: Damage(source: [ControlledBy(You)])), Ge, N(3))`: each is counted once, unlike `HowOften` |
| "Return target card to the battlefield. If a creature enters this way, it enters with a +1/+1 counter on it" | `Rules(rules: [Replace(would: Enter(what: [Among(Target(0)), Type(Creature)]), does: [Counters(kind: "+1/+1")])])` before the `Move` |
| "Each player secretly chooses a number. The players with the highest number lose that much life" | `ChooseNumber(who: Players, max: .., secret: true, slot: "n")`; what each chose is `NumberOf("n", <player>)`, those who chose like this are `All([Player, ChoseNumber("n", Eq, Most(of: Players, each: NumberOf("n", Slot("it"))))])` |
| "Each player secretly chooses fame or money" | `ChooseWord(who: Players, from: Named(["fame", "money"]), secret: true, slot: "w")`; `All([Player, ChoseWord("w", "money")])` |
| "You choose which creatures attack this turn", "you choose which creatures block this turn and how those creatures block" | `Rules(rules: [ChoosesCombat(attacks: true, blocks: true)])` |
| "The next opponent in the chosen direction" | `ChooseWord(from: Named(["left", "right"]), slot: "way")`, `Toward("way", You)` |
| "And mana of any type can be spent to cast that spell" | `any_mana: true` in `MayPlay` or `MayPlayFrom` |
| "And you may spend colorless mana as though it were mana of any color to cast that spell" | `colorless_as_any: true` in `MayPlay` |
| "From among cards in your graveyard you've surveilled this turn" | `Happened(when: Does(act: Surveil, who: You))` in the `what` |
| "You may cast creature spells from your graveyard using their dash abilities" | `MayPlayFrom(from: Graveyard, what: [Type(Creature)], word: Dash)`, also in `MayCastFrom` |
| "You may cast sorcery spells from any graveyard" | `MayPlayFrom(from: Graveyard, whose: Players, what: [Type(Sorcery)])`; "as though they were in your graveyard" is `AsThoughOwn(Graveyard)` |
| "You may activate equip abilities any time you could cast an instant" | `AsThoughFlash(of: Abilities(activated_by: You, word: Equip))` |
| "Spend only black mana on X" | `XOnly(Black)` as an ability of its own |
| "Spend this mana only on costs that contain {X}" | `only: [ForX]` |
| "Spend this mana only to turn creatures face up", "to foretell cards", "to unlock doors" | `only: [Special(of: TurnFaceUp, what: [Type(Creature)])]`, `Special(of: Foretell)`, `Special(of: Unlock)` |
| "Whenever you tap an untapped creature an opponent controls" | `Tapped(what: [Type(Creature), ControlledBy(Opponents)], by: You)` |
| "An opponent separates them into a face-down pile and a face-up pile" | `Piles(what: Slot("all"), by: Opponents, face_down: true, slot: "one", other: "two")`; whoever separates them has to have looked at them |
| "Whenever you tap a land for mana of the chosen color" | `TappedForMana(what: [Type(Land), ControlledBy(You)], chosen: "color")`, also in `AddsMana` |
| "You may exile a green card with mana value X from your hand rather than pay this spell's mana cost" | `AlternativeCost(cost: [Exile(what: [Color(Green), In(Hand), Other, ManaValue(Eq, X)])])` |
| "Equip {X}, where X is its mana value"; "you may pay {X} rather than pay the mana cost, where X is that spell's mana value" | `Named(word: Equip, cost: [Generic(ManaValue(This))])`; `MayPayFor(.., cost: [Generic(ManaValue(This))])`, where `This` is the spell |
| "Exile two creature cards from a single graveyard", "tap two creatures you control that share a creature type" as a cost | `Exile(what: [Type(Creature), In(Graveyard)], count: N(2), together: [SamePlayer])`, `TapUntapped(.., together: [ShareCreatureType])` |
| "Can't attack you unless its controller pays {X}, where X is the number of counters on that creature" | `AttackCost(whom: You, cost: [Generic(AllCounters(Slot("it")))])`: `Slot("it")` is the creature, also in `BlockCost` |
| "Whenever this creature is dealt 3 or more damage" | `Damage(source: [], to: [This])` with `together: true, least: 3`: all that is dealt at once counts together |
| "Creatures you control can boast twice during each of your turns rather than once" | `MoreActivations(what: [Type(Creature), ControlledBy(You)], word: Boast)`: one more each turn, or `n: 2`. For what can be activated only once it is one more altogether: `word: PowerUp` |
| "Turn target creature face down. It's a 2/2 Cyberman artifact creature" | `TurnFaceDownAs(what: Target(0), being: [CardTypes(types: [Artifact, Creature]), Subtypes(types: ["Cyberman"]), Base(power: N(2), toughness: N(2))])` |
| "For each unlocked door among Rooms you control", "for each different name among" them | `UnlockedDoors(All([Subtype("Room"), ControlledBy(You)]))`, `DoorNames(All([..]))` |
| "Equal to the number of colors of mana spent to cast that spell" | `ColorsSpentOn(Triggering)`, where `ColorsSpent` is about this |
| "Each player mills cards equal to the number of cards in their hand" | `Mill(who: Players, count: HandSize(Slot("them")))`: also in the counts of `Create`, `PutCounters` and `Draw`, and in the `token` of `Create` |
| "Each player chooses a permanent and puts a counter on it"; "each of them creates a copy of the creature they chose": first all choose, then it happens for all at once | in a `ForEach(what: Players, slot: "they", ..)`: `Choose(who: Slot("they"), .., slot: "one")`, `Note(what: Slot("one"), slot: "chosen", by: Slot("they"))`; after it `PutCounters(kind: .., who: Players, on: ChosenBy("chosen", Slot("them")))`, `Create(who: Players, token: CopyOf(of: ChosenBy("chosen", Slot("them"))))` |
| "Each attacking creature gets +1/+0 for each land defending player controls" | `Lasting(what: All([Type(Creature), Attacking]), does: [Boost(power: Count(All([Type(Land), ControlledBy(DefenderFor(Slot("it")))])))])`: whom each one attacks; `Defender` is for what is about one attacker |
| "Choose a card name, then goad all creatures with a name chosen for this" | `LinkAlso("name")`: `Chosen("name")` is any of those chosen so far; with `Link` it is the last one |
| "Its owner may play that card. A spell cast this way costs {2} more" | `Rules(rules: [MayPlay(what: Slot("it"), by_owner: true, name: "taxed"), CostChange(of: Spells(paid: "taxed"), by: More([Mana("{2}")]))], until: Forever)`: the name is known by whatever asks how a spell was cast |
| "You may pay {0} rather than pay the equip cost of the first equip ability you activate each turn"; "remove a loyalty counter from a planeswalker you control rather than pay its crew cost" | `MayPayToActivate(of: Abilities(activated_by: You, word: Equip), cost: [Mana("{0}")], only_if: Compare(HowOften(when: Activates(who: You, word: Equip)), Eq, N(0)))`; `MayPayToActivate(of: Abilities(activated_by: You, of: [This], word: Crew), cost: [RemoveCounters(kinds: ["loyalty"], from: [Type(Planeswalker), ControlledBy(You)])])` |
| "Proliferate. Destroy each permanent that got a counter this way" | `Act(act: Proliferate, slot: "got"), Destroy(Slot("got"))` |
| "Return it to the battlefield. It's an Aura enchantment with enchant creature you control" | `Move(what: Now(This), to: Battlefield, being: [CardTypes(types: [Enchantment]), Subtypes(types: ["Aura"]), LoseAbilities, Gain([Enchant([..]), ..])])`; its controller chooses what it enchants |
| "Choose X. You may choose the same mode more than once" | `modes: (number: (X, X), repeat: true, ..)`: X is announced first |
| "You may cast this card from your graveyard using its warp ability" | `MayCastFrom(zones: [Graveyard], word: Warp)` |
| "Plotting cards from your hand costs {2} less", "unlock costs you pay cost {1} less" | `CostChange(of: Special(of: Plot, by: You, what: [In(Hand)]), by: Less(mana: "{2}"))`, `Special(of: Unlock, by: You)` |
| "Players can't pay life to cast spells or to activate abilities that aren't mana abilities" | `Cant(what: PayWith(life: true, but_mana: true))` |
| "Buyback costs cost {2} less", "flashback costs cost {2} less" | `CostChange(of: Spells(paid: "Buyback"), by: Less(mana: "{2}"))`: with the name of an additional or alternative cost it takes only from the generic mana in that cost |
| "X damage divided evenly, rounded down, among any number of targets" | `Damage(to: Target(0), amount: Quotient(X, Count(Target(0))))` |
| "It deals 2 damage to target creature and 1 damage to target opponent" | `Damage(to: Target(0), amount: N(2), and: [(Target(1), N(1))])`: all at the same time |
| "Lands that could produce {C}" | the filter `CouldProduce(Colorless)` |
| "Remove X counters from a creature you control", of whatever kinds | `RemoveCounters(count: X, from: [..], among: true, single: true)`: all from the same one |
| "This creature can't be the target of abilities"; "creatures can't be the targets of spells" | `Cant(what: BeTargeted(what: [This], abilities: true))`; `BeTargeted(what: [Type(Creature)], from: [Spell])`, which isn't about abilities of spells |
| "Whenever you activate an ability", if mana abilities count too | `Activates(who: You, mana: true)`; the trigger itself uses the stack |
| "Rock has 'Equipped creature has "Sacrifice Rock: ..."'" | `Giver` is what gives an ability its text: `Gain([Activated(cost: [Sacrifice(what: [Among(Giver)])], ..)])` |
| "The bottom card of your library" | `Bottom()`, or `Bottom(of: .., count: N(3))`, lowest first |
| "Into its owner's library just beneath the top X cards" | `Move(what: Target(0), to: Library, beneath: X)` |
| "Equal to its base power" | `BasePower(Target(0))`, `BaseToughness(..)` |
| "With a mana ability" | the filter `HasManaAbility` |
| "With an activated ability", "with an activated ability that isn't a mana ability" | the filters `HasActivatedAbility()`, `HasActivatedAbility(but_mana: true)` |
| "If you control one or more other creatures that spell could target" | `Exists([Type(Creature), Other, ControlledBy(You), CouldTarget(Triggering)])`: a filter; it could be each of the targets of that spell or ability |
| "The number of creature types among ..." | `CreatureTypesAmong(All([..]))` |
| "That its controller hasn't controlled continuously since the beginning of the turn", haste or not | the filter `NewlyControlled` |
| "The total mana value of other spells you've cast this turn" | `HowMuch(when: Casts(who: You, what: [Other]))` |
| "5 or more damage dealt by a source you controlled this turn": the most that one of them dealt | `HowMuch(when: Damage(source: [ControlledBy(You)]), of_one: true)` |
| "Choose a creature type other than Wall" | `ChooseWord(from: Any(CreatureType), except: [Subtype("Wall")], slot: "type")` |
| "Until this card is cast from exile" | `until: CastFromExile(Now(This))` |
| "The chosen color is green" | `Chose("color", "Green")` |
| "You may cast a spell from among those cards", from a graveyard or a hand | `MayPlay(what: Slot("it"), from: Graveyard, once: true)`, whoever's graveyard it is; `from: Hand` for somebody's hand that they have seen; `milled: true` instead of `from` if they were milled, wherever that has put them |
| "You may play that card without paying its mana cost" | `MayPlay(what: Slot("it"), paying: Some([]))`, lands too |
| "For each even result"; "if you rolled 6 exactly seven times" | `Rolled("roll", Even)`, `Odd`; `Compare(Rolled("roll", Is(Eq, 6)), Eq, N(7))`, after `RollDice(.., slot: "roll")` |
| "This spell can't be copied" | `Cant(what: BeCopied([This]))` |
| "Unattach this Equipment", "untap a tapped creature you control", "put a card from your hand on top of your library" (costs) | `Unattach(This)` (`Giver` in an ability that the Equipment gives); `UntapTapped(what: [Type(Creature)])`; `OnTop(what: [In(Hand), OwnedBy(You)])`, `OnBottom(..)` |
| "As this enters, you may have it become a copy of any creature until end of turn, except it has haste" | `Change([CopyOf(of: Slot("it"), except: [Is([Gain([Keyword(Haste)])])], until: EndOfTurn)])` after `Choose` in `First`; "except it has this's other abilities" is `except: [OtherAbilities]` |
| "That doesn't have the same name as another permanent you control", and whatever else no filter says | `Where(Not(Exists([In(Battlefield), ControlledBy(You), NameOf(Slot("candidate")), Not(Among(Slot("candidate")))])))`: any condition, about `Slot("candidate")` |
| "The first spell you cast each turn that mana from a Treasure was spent to cast has cascade" | `Static(what: [In(Stack), Spell, ControlledBy(You), Where(Compare(SpentFrom(of: Slot("candidate"), ..), Ge, N(1))), Where(Compare(EarlierCasts(of: Slot("candidate"), who: You, what: [..]), Eq, N(0)))], does: [Gain([Keyword(Cascade)])])` |
| "If you would copy a spell one or more times, instead copy it that many times plus an additional time. You may choose new targets for the additional copy" | `MoreCopies` |
| "Whenever a creature attacking causes a triggered ability of that creature to trigger, copy that ability" | `Triggered(when: TriggersOwn(Attacks(what: [Type(Creature)])), body: (effects: [Copy(what: Triggering)]))`; `Triggers(..)` is any ability that this makes trigger |
| "You gain control of target opponent during their next turn. After that turn, they take an extra turn" | `ControlNextTurn(who: Target(0), extra: true)` |
| "Spend only mana of the chosen color to activate this ability" | `Activated(.., only_mana: "color")` |
| "It has all activated abilities of [those]. You may spend mana as though it were mana of any color to activate those abilities" | `Static(what: [This], does: [GainActivated(..)])`, `AnyMana(of: Some(OwnGiven), colors_only: true)` |
| "A triggered ability of an emblem you own" | `[Emblem, OwnedBy(You)]` |
| "Take an extra turn. During that turn, damage can't be prevented" | `ExtraTurn(rules: [Cant(what: PreventDamage())])` |
| "Can attack your opponents as though they had haste" | `AsThoughHaste(what: [..], to: [Attack], whom: Opponents)` |
| "Each controls the other during their next turn" | `ControlNextTurn(who: .., by: ..)` |
| "A player losing unspent mana causes that player to lose that much life" | `ManaBurns(Players)` |
| "If an opponent would create tokens, they are created under your control instead" | `Replace(would: CreateTokens(who: Opponents), does: [Under(You)])` |
| "Doesn't untap during its controller's next two untap steps" | `until: AfterUntapsOf(Target(0), N(2))` |
| "Whenever you roll a die's highest natural result", "if a result was 10 or higher" | `Rolls(who: You, highest: true)`, `Compare(TriggeringMost, Ge, N(10))` |
| "As this becomes attached to a creature, choose a color" | `Replace(would: Attach(to: [Type(Creature)]), does: [First([..])])`; "it enters attached to that creature" is `Change([AttachedTo(..)])` |
| "Its name is the chosen name" | `ChosenName("name")` |
| "The number of times you chose a mode for that spell" | `ModesOf(Triggering)`: 0 if it isn't modal |
| "Has all activated abilities of [those] except mana abilities" | `GainNonmana(..)` |
| "Remove it from combat. Creatures it was blocking that had become blocked by only that creature become unblocked" | `Unblock(..)`, and `Join(what: .., combat: Blocking(what: ..))` has it block another one |
| "Those creatures are now attacking that player" | `Reselect(what: .., to: ..)`; "you may reselect which player it is attacking" is `Reselect(what: .., players: true)` |
| "The next spell they cast this turn has cascade" | `NextSpell(who: .., does: [Gain([Keyword(Cascade)])])` |
| "It has 'return the exiled card'", on a token | `LinkTo("card", Slot("tokens"))`, and `Linked("card")` in the ability that the token has |
| "For each 1 life they paid this way" | `Remember(slot: "paid", by: Slot("they"), value: ..)`, then `NumberOf("paid", Slot("them"))` |
| "Instead of declaring blockers, each defending player divides any number of creatures they control into piles. Assign each pile to a different attacking creature at random" | `Rules(rules: [BlocksInPiles])` |
| "Tapped creatures you control can block as though they were untapped" | `BlockTapped([Type(Creature), ControlledBy(You)])` |
| "The attacking player chooses how each creature blocks" | `ChoosesCombat(who: Those(Players, [Player, ActivePlayer]), blocks: true)` |
| "Rather than the attacking player, you assign the combat damage of each creature attacking you" | `AssignsForAttackers` |
| "A backup ability", "a modular triggered ability" | `[OfWord(Backup)]`, `[OfWord(Modular), TriggeredAbility]` |
| "Note one of its creature types that hasn't been noted" | `ChooseWord(from: CreatureTypesOf(Triggering), other_than: ["type"], slot: "type"), LinkAlso("type")`; how many there are is `WordsNoted("type", This)` |
| "When you gain control of this from another player" | `GainsControl(who: You, what: [This])` |
| "Whenever a mana ability of this creature resolves" | `AddsMana(what: [This], ability: true)` |
| "For each player who has lost the game" | `PlayersLost` |
| "The number of times that player has cast their commander from the command zone this game" | `CommanderCastsOf(Target(0))` |
| "That attacked during its controller's last turn" | `Happened(when: Attacks(..), during: LastTurnOf(Controller(..)))` |
| "If this creature blocked or became blocked since your last upkeep" | `[SinceUpkeep(blocked: true, was_blocked: true)]`: any of these |
| "A player that ~ didn't attack during your last combat" | `[Opponent, Not(AttackedLastCombat(This))]` |
| "For each point of bushido it has" | `KeywordNumber(Bushido, Slot("it"))` |
| "The number of times that spell was kicked" | `TimesPaidFor("Kicker", Triggering)` |
| "If this ability has been activated four or more times this turn", for a mana ability too | `Compare(TimesActivated, Ge, N(4))` |
| "The greatest amount of damage dealt by a source to a permanent or player this turn" | `HowMuch(when: Damage(source: []), to_one: true)` |
| "The total power of the creatures that died this turn" | `TotalOf(stat: Power, when: Moves(what: [Type(Creature)], from: Battlefield, to: Graveyard))` |
| "The controller of the last red spell that dealt damage to you this turn" | `Controller(Latest(when: Damage(source: [Spell, Color(Red)], to: [Among(You)])))` |
| "If it was attacking or blocking alone" | `[OneOf([AttackingAlone, BlockingAlone])]` |
| "A creature without a name" | `[Nameless]` |
| "Can't become the monarch", "can't become suspected" | `Cant(what: Take(You, Monarch))`, `Cant(what: Become([..], Suspected))`; the filter `CanBecome(Suspected)` leaves out those that can't |
| "Your opponents can't venture into the dungeon more than once each turn" | `Cant(what: VentureMoreThan(who: Opponents, each_turn: 1))` |
| "Other players can't gain control of them" | `Cant(what: GainControl(who: .., what: [..]))` |
| "Can't activate abilities that aren't mana abilities or loyalty abilities" | `Cant(what: Use(Abilities(.., mana: false, but_loyalty: true)))` |
| "Cumulative upkeep—[do something]", "Ward—[do something]", "{6}, Roll a d8:" | the cost `Do(does: [..])`; `needs: [..]` is what there has to be for it, and with `uses_up: true` another one each time |
| "You may pay {0} rather than pay the echo cost" | `MayPayEcho(of: [..], cost: [Mana("{0}")])` |
| "Rather than pay {2} for each previous time you've cast this spell from the command zone, pay 2 life" | `CommanderTax([Life(N(2))])` |
| "You may pay {R}{G}. Spend only mana produced by Treasures" | `AlternativeCost(cost: [..], name: "..", only_from: [Subtype("Treasure")])` |
| "For each mana in this ability's activation cost, you may tap an untapped creature rather than pay that mana" | `Activated(.., instead: [Type(Creature), Untapped, ControlledBy(You)])` |
| "Spend this mana only on costs that contain {C}", "only to pay cumulative upkeep costs", "only to turn creatures face up" | `only: [ForColorless]`, `only: [Upkeep]`, `only: [Special(of: Manifested), Special(of: Morph)]` |
| "If life was paid to activate it", "if you removed two or more loyalty counters", "if permanents were sacrificed" | `Compare(PaidOn(TriggeringOther, Life), Ge, N(1))`, `Loyalty`, `Sacrificed` |
| "If {S} of any of that spell's colors was spent" | `Compare(SpentFrom(of: Triggering, snow: true, colors_of: Triggering), Ge, N(1))` |
| "Whenever its cumulative upkeep is paid", "for each {B} or {R} spent this way" | `UpkeepPaid(what: [This], paid: true)`, `TriggeringMana([Black, Red])` |
| "For each black mana symbol in their activation costs" | `times: ActivationSymbols([Black])` in a `CostChange` |
| "A color of the mana spent on this activation" | `ChooseWord(from: ColorsSpent, slot: "c")` |
| "Tapped to pay for its abilities", "tapped to pay a teamwork cost" | `TapUntapped(.., act: TapFor)` with `Does(act: TapFor, what: [..], to: [This])`; `Does(act: Teamwork, what: [This])` |
| "Whenever a [white instant] causes you to gain life" | `GainsLife(who: You, by: [Spell, ..])` |
| "If a spell or ability would cause its controller to gain life" | `Replace(would: GainLife(who: Players, by_own: true), ..)` |
| "Whenever a creature has four or more fuse counters on it" | `StateOf([Type(Creature), Where(..)])`, for each of them by itself |
| "As long as this is on the stack, spells that target it cost {2} more" | `CostChange(of: Spells(what: [Targets([This])]), by: .., on_stack: true)` |
| "Loses all abilities except mana abilities" | `LoseButMana` |
| "You can't choose an untapped creature as this spell's target as you cast it" | `EnchantAsCast([Not(Untapped)])` besides `Enchant` |
| "Lethal damage dealt to creatures you control is determined by their power" | `LethalByPower([Type(Creature), ControlledBy(You)])` |
| "The spell's controller may choose new targets for it" | `ChangeTargets(what: Target(0), how: New, by: Controller(Target(0)))` |
| "Reveals each card they draw", "when they draw a card with the chosen name" | `RevealsDrawn(REF)`, `Draws(who: REF, what: [Chosen("name")])` |
| "Except for creatures that couldn't attack" | `CouldAttack` in the description of the others |
| "If this leaves the battlefield, this effect continues until end of turn" | the same `Static` in `Rules(rules: [..])`, in a `Replace` of leaving with `Also` |
| "If a creature an opponent controls attacks, all creatures that opponent controls attack if able" (508.1d) | `Must(what: Attack(what: [Type(Creature), ControlledBy(Opponents)], if_attacks: [Type(Creature), ControlledBy(Controller(Slot("it")))]))` |
| "This must be blocked by exactly one creature if able", "by two or more", "by an Eldrazi" | `Must(what: BeBlocked(what: [This], exactly: true))`, `BeBlocked(.., least: 2)`, `BeBlocked(.., by: [Subtype("Eldrazi")])` |
| "This can block an additional creature each combat for each Equipment attached to it" | `MoreBlocks(what: [This], n: 1, times: Count(..))` |
| "This can't attack during extra turns" | `Cant(what: Attack(what: [This]), only_if: ExtraTurn)` |
| "Whenever you put one or more counters on another creature, put the same number and kind of counters on this" | `CountersPut(what: [Type(Creature), Other], by: You)`, then `TheseCounters(on: This)`; `one_each: true` for "one of each of those kinds"; who put them is `TriggeringOther` |
| "Whenever players finish voting, each opponent who voted for a choice you didn't vote for loses 2 life" (701.38) | `Triggered(when: Voted, body: (effects: [LoseLife(who: All([Opponent, VotedUnlike(You)]), amount: N(2))]))`, and `VotedLike(You)` |
| "Each player secretly votes for another player. For each vote ..." | `Vote(Secret(Each(what: [Player, Not(Among(Slot("voter")))], slot: "v")))`, then `Slot("v")` and `AmountFor("v", Slot("them"))` |
| "Each player secretly votes for up to one creature" | the same with `up_to: true`: whoever votes for none is done, and nobody has a vote then |
| "Whenever the final chapter ability of a Saga you control resolves" or "triggers" (715.2d) | `Resolves(what: [FinalChapter, SourceIs([Subtype("Saga"), ControlledBy(You)])])`, the Saga is `TriggeringOther`; `FinalChapterTriggers(of: [Subtype("Saga"), ControlledBy(You)])` |
| "If you were the monarch as the turn began" | `Held(You, Monarch)` |
| "If damage would result in all loyalty counters on it being removed, instead all but one are removed" | `KeepsLoyalty(what: [..])` |
| "Proliferate X times, where X is the number of planeswalker types among planeswalkers you control" | `Times(times: PlaneswalkerTypesAmong(All([..])), do: [Act(act: Proliferate)])` |
| "For each kind of counter among permanents you control", "the number of different kinds of counters among" them | `CounterKinds(All([ControlledBy(You)]))` |
| "Target spell that's the second spell cast this turn" | `[In(Stack), Spell, NthSpell(2)]` |
| "Each creature you control is no longer goaded" | `NoLongerGoaded(All([Type(Creature), ControlledBy(You)]))` |
| "Each time it regenerated this turn" | `Regenerates(what: [This])` in `Happened` or `HowOften` |
| "Hasn't dealt combat damage yet"; "each opponent it has dealt damage to this game"; "dealt combat damage this game by a creature named ..." | `Not(HasDealtCombatDamage)`; `HurtBy(This)`; `HurtByNamed("..")` |
| "This ability triggers only once" | `Triggered(once: true, ..)` |
| "All damage is dealt to you as though its source had infect" | `DamageAsThough(has: Infect, to: [Among(You)])` |
| "Until a player casts a creature spell" | `until: Event(Casts(who: Players, what: [Type(Creature)]))` |
| "You may spend white mana as though it were red mana" (609.4b) | `AnyMana(spent: [White], like: [Red])` |
| "You may spend white mana as though it were mana of any color. You may spend other mana only as though it were colorless mana" | `AnyMana(colors_only: true, spent: [White], others_colorless: true)` |
| "Spend only mana produced by creatures to cast this spell" (106.6) | `OnlyManaFrom([Type(Creature)])` |
| "When this dies, return it to the battlefield flipped" (710.2) | `Move(what: Now(Triggering), to: Battlefield, flipped: true)` |
| "Target opponent chosen at random" | `(what: [Opponent], random: true)` |
| "Reselect the targets at random" | `ChangeTargets(what: Target(0), how: Random)` |
| "You may cast creature spells by paying {E} rather than their mana costs. If you cast a spell this way, you may cast it as though it had flash" | `MayPayFor(who: You, what: [Type(Creature)], cost: [Energy(N(1))], name: Some("prayers"))`, `AsThoughFlash(of: Spells(cast_by: You, what: [Type(Creature)], paid: Some("prayers")))` |
| "Enchanted creature can't attack, and its activated abilities can't be activated. That creature's controller may sacrifice a permanent for that player to ignore this effect" (116.2d) | each `Cant` with `only_if: Not(Ignores(Controller(Host(This))))`, and one of them with `unless_paid: Some([..]), paid_by: Some(Controller(Host(This)))` |
| "Whenever a spell or ability is put onto the stack, if it has a single target" | `Triggered(when: TargetsChosen(), only_if: Is(Triggering, [In(Stack), TargetCount(Eq, 1)]), ..)` |
| "Distribute three +1/+1 counters among any number of creatures you control", without targets | `Choose(from: [Type(Creature), ControlledBy(You)], min: N(0), max: N(3), slot: "c"), Divide(total: N(3), among: Slot("c"), slot: "c"), PutCounters(kind: "+1/+1", on: Slot("c"), count: AmountFor("c", Slot("them")))` |
| "At the beginning of their next draw step unless they pay {2} before that step" (116.2c) | `Delayed(unless: (Slot("they"), [Mana("{2}")]), ability: (when: Step(step: Draw, whose: Slot("they")), ..))` |
| "Above [it]" in a graveyard, "directly above it" | `Above(of: This)`, `Above(of: This, next: true)`; the bottom card is `Not(Above(of: All([In(Graveyard), OwnedBy(You)])))` |
| "That shares a land type with it"; "an Aura card that could enchant it" | `SharesLandType(Target(0))`; `CouldEnchant(Target(0))` |
| "Cards you exiled", whatever did it | `ExiledBy(You)` |
| "The number of different mana costs among ..."; "its total toxic value" | `DifferentCosts(All([..]))`; `TotalToxic(Target(0))` |
| "Each player may play lands and cast spells from among cards exiled with ~"; "when they do" | `MayPlayFrom(from: Exile, what: [Among(Linked("exiled"))], whose: Players, who: Players)`; `Triggered(when: PlaysThisWay(who: Players), ..)` |
| "Mana as though it were mana of any color" to cast those | `any_mana: true, colors_only: true`; without `colors_only` it is "mana of any type" |
| "You may play up to two of those cards" | `Rules(rules: [MayPlay(what: Slot("it"), most: Some(2))])`; `most: 1` is "one of those cards" where lands can be among them, as `once` counts only spells |
| "Until end of combat on your next turn" | `until: EndOfCombatNextTurn(You)` |
| "You may cast it by paying {1} more", "by paying its suspend cost", as part of an effect | `CastPaying(what: .., plus: [Mana("{1}")])`, `CastPaying(what: .., word: Some(Suspend))` |
| "You may reveal the first card you draw each turn"; "draw from the bottom of your library" | `RevealsFirstDrawn(may: true, ..)`; `DrawsFromBottom` |
| "Whenever you put cards on the bottom of your library while scrying"; "when its echo cost is paid" | `Does(act: ScryAway, who: You)`, how many is `TriggeringAmount`; `Does(act: Echo, what: [This])` |
| "Whenever you remove a counter from it" | `CountersRemoved(.., by: Some(You))` |
| "While you're casting a sorcery spell", "while activating a craft ability" | `Announcing(what: [Type(Sorcery)])`, `Announcing(word: Craft)`, mostly as `provided` |
| "You can't spend mana to cast this spell" | `CastWithoutMana` |
| "If this card is in a graveyard, effects from spells named Muscle Burst count it as ..." | `CountsAs("Muscle Burst")`: what those spells count with `Named("Muscle Burst")` includes it |
| "Counters remain on ~ as it moves to any zone other than a player's hand or library" | `KeepsCounters` |
| "Assigns combat damage as though its power were positive" | `AssignsNegative([This])` |
| "Planeswalkers you control aren't put into their owners' graveyards for having 0 loyalty" | `Cant(what: DieWithoutLoyalty([Type(Planeswalker), ControlledBy(You)]))` |
| "If a spell or ability you control would counter a spell, instead ..." | `Replace(would: Counter(what: [Spell], by: You), does: [Do([..])])` |
| "Has all triggered abilities of ..."; "each of those abilities only once each turn" | `GainTriggered(..)`; `GainActivatedOnce(..)` |
| "That has another activated ability", said by one of its abilities | `HasActivatedAbility(another: true)` |
| "Reverse the game's turn order" | `ReverseTurnOrder` |
| "Exile a creature card from your graveyard and pay its mana cost" | `cost: [Exile(what: [..], early: true, slot: "it"), ManaCostOf(of: PaidWith("it"))]`; targets can be about it too: `ManaValue(Le, ManaValue(PaidWith("it")))` |
| "Exile any number of other cards from your graveyard with four or more card types among them" | `Exile(what: [In(Graveyard), OwnedBy(You), Other], types: N(4))` |
| "With fifteen or more black mana symbols among their mana costs" (a cost) | `total: (Symbols(Black), N(15))` |
| "As an additional cost, choose a creature you control or a warped creature card you own in exile" | `Choose(what: [OneOf([..])], slot: "one")`, then `PaidWith("one")`. Nothing happens to it |
| "The player puts it onto the stack as a copy of the original spell" (707.10, Ertai's Meddling) | `Note(what: Target(0), slot: "spell")` before it is exiled, then `Move(what: Slot("card"), to: Stack, as_spell: Slot("spell"), under: Player(..))`: it has its targets, modes, X and costs paid, and isn't cast |
| "As this becomes attached to a creature, choose an exiled card. Equipped creature is a copy of the last chosen card" (707.2c) | `Replace(would: Attach(..), does: [First([Choose(.., slot: "one"), RememberCopy(of: Slot("one"), slot: "copy"), Link("copy")])])`, and the ability `IsCopy(what: Host(This), slot: "copy")` |
| "Create a token. It gains 'When this token deals damage, return the exiled card'" | `Lasting(what: Slot("token"), does: [Gain([..])], until: Forever, remembers: ["known"])`, and `Linked("known")` in that ability |
| "Create a token with all triggered abilities of the exiled cards" | `New(.., triggered_of: Those(.., [In(Exile)]))`: a copy of the token has them too |
| "Choose a creature type and behold two creatures of that type" as a cost | `Behold(.., count: N(2), together: [ShareCreatureType], slot: "two"), ChooseSharedType(of: "two", slot: "type")`, then `Chosen("type")` |
| "Copy that card X times" | `CopyCard(what: .., times: X, slot: "copies")` |
| "For each card you put on top of your library", after surveilling | `Act(act: Surveil, count: N(2), slot: "kept")`, then `Stored("kept")` |
| "Reduce that opponent's speed by 1. This effect can't reduce their speed below 1" | `IncreaseSpeed(who: .., by: N(-1))` |
| "If you turned a permanent face up"; "whenever a spell or ability causes its controller to shuffle their library" | `TurnedFaceUp(what: [], by: Some(You))`; `Shuffles(who: Players, own: true)` |
| "The last card you drew this turn" | the filter `LastDrawn` |
| "If that opponent's speed is greater than each other player's speed" | `Compare(Speed(Slot("them")), Gt, Highest(Speed, Those(Players, [..])))` |
| "Cards they exiled with this", said by each player | `Note(what: Slot("it"), slot: "it", by: TriggeringPlayer), Link("it")`, then `ChosenBy("it", You)` in the linked ability |
| "You may foretell cards from your hand on any player's turn" | `AsThoughFlash(of: Special(of: Foretell, by: Some(You), what: [In(Hand)]))` |
| "Put it onto the battlefield with two +1/+1 counters on it instead of putting it into your graveyard" | `does: [To(zone: Battlefield), Counters(kind: "+1/+1", count: N(2))]`, in this order |
| "Whenever one or more lands enter without being played" | `Moves(what: [Type(Land)], to: Battlefield, unplayed: true)` |
| "Whenever a player puts a Forest onto the battlefield", whoever controls it then | `Moves(what: [Subtype("Forest")], to: Battlefield, put_by: Players)`, and "that player" is `TriggeringPlayer` |
| "If an opponent would put a land onto the battlefield" | `Enter(what: [Type(Land)], put_by: Opponents)` |
| "That player puts it onto the battlefield", which only matters to the two above | `Move(what: Slot("it"), to: Battlefield, under: Owner, put_by: Owner(Slot("it")))`: without `put_by` you do |
| "Whenever a spell or ability you control exiles one or more permanents" | `Moves(what: [], from: Battlefield, to: Exile, by: You)`, `together: true`; nobody does what the rules do or what pays a cost |
| "When a player doesn't pay this enchantment's cumulative upkeep" | `Does(act: MissUpkeep, what: [This])`; the player is `TriggeringPlayer` |
| "Choose a counter on target permanent. Give it another counter of that kind", or remove it | `ChooseWord(from: CountersOn(Target(0)), slot: "kind")`, then `PutCounters(kind: "=kind", on: Target(0))` or `RemoveCounters(kind: "=kind", ..)` |
| "For each Aura you controlled that was attached to it", also after it has left | `Count(Those(AttachedTo(Triggering), [ControlledBy(You), Subtype("Aura")]))` |
| "Whenever one or more Pirates you control deal damage to your opponents, each of those opponents ..." | `together: true, to_all: true` with `TriggeringPlayers` |
| "You may choose two" (modes; that many or none) | `modes: (optional: true, min: 2, max: 2, ..)` |
| "Distribute up to that many counters among any number of target creatures" | a target with `divide: N(3), up_to: true`: how many is announced as well |
| "Double the value of X" of a spell on the stack | `DoubleX(Triggering)` |
| "This ability can't be copied"; "this ability still resolves if its target becomes illegal" | `uncopiable: true`; `always_resolves: true` in the body |
| "Where X is the greatest power among creatures you controlled as you cast this spell" | `NotesNumber(name: "power", number: Highest(Power, ..))`, then `AsCast("power")` |
| "Can't be countered by blue or black spells" | `Cant(what: BeCounteredBy(what: [Spell, ControlledBy(You)], by: [Spell, OneOf([Color(Blue), Color(Black)])]))` |
| "Ward abilities of those creatures don't trigger" | `Cant(what: TriggerWord(word: Ward, of: [..]))` |
| "Can be the targets of spells and abilities as though they didn't have hexproof", for everybody | `TargetAsThough(what: [..], lacks: Hexproof, by: Players)` |
| "Has an activated ability with {T} in its cost" | `HasActivatedAbility(tap: true)` |
| "Can only attack alone" | `Cant(what: AttackBeside([This]))` |
| "Can attack players who attacked you during their last turn as though it didn't have defender" | `AttackAsThough(what: [This], lacks: Defender, whom: Those(Players, [AttackedLastTurn(You)]))` |
| "Whenever a spell or ability an opponent controls destroys a permanent you control" | `Destroyed(what: [ControlledBy(You)], by: Opponents)`; the player is who controls that spell or ability |
| "Exile target creature until an opponent becomes the monarch" | `ExileUntilMonarch(what: Target(0), who: Opponents)` |
| "If an ability of a creature is countered this way, that permanent loses all abilities" | `Those(SourceOf(Slot("it")), [In(Battlefield), Type(Creature)])` after `ThisWay("it")` |
| "Has the power, toughness, and creature types of the last creature card exiled with it" | `Last(Those(Linked("exiled"), [Type(Creature)]))` in `Base` and in `CreatureTypesOf(..)` |
| "Triggered abilities you control can't cause you to sacrifice or exile creature tokens you control" | `Cant(what: TriggersRemove(by: You, what: [..]))` |
| "Stun counters can't be removed from permanents your opponents control" | `Cant(what: RemoveCounters(kind: "stun", from: [ControlledBy(Opponents)]))` |
| "Return each Aura card from your graveyard to the battlefield. Only creatures can be enchanted this way" | `Move(what: .., to: Battlefield, onto: Some([Type(Creature)]))` |
| "This mana can't be spent to pay generic mana costs" | `AddManaOf(choices: .., only: [NotGeneric])` |
| "More than one of the same mana symbol in its mana cost" | `RepeatedSymbol` |
| "Can't be blocked unless all creatures defending player controls block it" | `Cant(what: BeBlockedByFewerThanAll([This]))` |
| "Mana abilities of this cost an additional 1 life to activate" | `CostChange(of: Abilities(of: [This], only_mana: true), by: More([Life(N(1))]))` |
| "The first activated ability you activate during your turn that targets a creature you control costs {2} less" | `CostChange(of: Abilities(activated_by: You, targets: [..], first: true), by: Less(mana: "{2}"), only_if: TurnOf(You))` |
| "Move a counter of each kind not on this from another permanent onto this" | `MoveCounters(count: N(1), from: Target(0), onto: This, lacking: true)` |
| "When you spend this mana to cast a spell or activate an ability, copy that spell or ability" | `when_spent: (on: AnyOf([Cast([]), Activate([])]), ..)`; the spell is `Those(Triggering, [Spell])`, the ability `TriggeringOther` |
| "Whenever you attack with creatures with total power 6 or greater" | `AttacksWith(who: You, power: 6)` |
| "Your starting deck contains at least twenty cards more than the minimum deck size" | `Companion(larger: 20)` |
| "As this enters, you may exchange its text box and another creature's" | `Change([ExchangeText(Slot("it"))])` after `Choose` in `First` |
| "There is an additional combat phase. They attack that combat if able" | `Extra(what: [Combat])`, then `Rules(rules: [..], until: DuringNextPhase)` |
| "During their next combat phase" | `Rules(rules: [..], until: DuringNextCombat(Target(0)))` |
| "Note the type of mana spent to pay this activation cost" | `ChooseWord(from: ManaSpent, slot: "mana"), LinkAnew("mana")`, then `AddManaOf(choices: Chosen("mana"))` |
| "Counter target loyalty ability of a planeswalker" | `[In(Stack), LoyaltyAbility, SourceIs([Type(Planeswalker)])]` |
| "For each land destroyed this way, its controller may search ... for a basic land card" | `ThisWay("gone")`, then `Search(who: Controller(Slot("gone")), optional: "searched", max: Count(Those(Slot("gone"), [ControlledBy(Slot("them"))])), ..)`: one search each, all at once |
| "If you had no cards in hand at the beginning of this turn" | `Compare(AsTurnBegan(Hand, You), Eq, N(0))`; also `AsTurnBegan(Life, ..)` and `AsTurnBegan(UntappedLands, ..)` |
| "If this started the turn untapped" | `Is(This, [BeganTurnUntapped])` |
| "Search your library and/or graveyard" | words to choose from, without the library unless `CanSearchLibrary` holds; `CanSearchTheirs(Target(0))` if a target player searches theirs |
| "Activated abilities with {T} in their costs can't be activated" | `Cant(what: Use(Abilities(of: [..], tap: true)))` |
| "If a spell or ability that targets it would cause a source to deal damage to it" | `Replace(would: Damage(to: [Among(Target(0))], caused_by: [Targets([Among(Target(0))])]), does: [Prevent(None)])` |
| "Black and/or red permanents and spells are colorless sources of damage" | `ColorlessSources([OneOf([Color(Black), Color(Red)]), OneOf([In(Battlefield), Spell])])` |
| "For each colored mana symbol in its mana cost, add one mana of that color" | `AddManaCost(of: .., colored: true)` |
| "Lands produce mana of the chosen color instead of any other color" (colorless mana stays) | `Replace(would: Mana(from: [Type(Land)], who: Players), does: [ManaOf(of: Chosen("color"), rather_than: [White, Blue, ..])])` |
| "You may tap lands you don't control for mana. Spend this mana only to cast spells" | `Rules(rules: [TapsForMana(what: [Type(Land), Not(ControlledBy(You))], only: [Cast([])])])` |
| "Enters with a counter on it for each kind of counter on this" | `Replace(would: Enter(what: [..]), does: [CountersLike(This)])` |
| "Target creature of an opponent's choice they control", of a spell | `Spell(opponent: Some("they"), targets: [(what: [Type(Creature), ControlledBy(Slot("they"))], by: Some(Slot("they")))], ..)` |
| "If it's unblocked, you may have it assign its combat damage to a creature defending player controls" | `AssignsElsewhere(what: [This])`; with `divided: true` "divided as you choose among defending player and/or any number of creatures they control" |
| "Each player chooses artifact, creature, or land during their untap step. They can untap only permanents of that type" | `UntapsOneOf(types: [Artifact, Creature, Land], only_if: ..)` |
| "Remove both from combat. Each one then blocks all creatures the other was blocking", if it could | `SwapBlocks(Target(0))` with two blocking creatures; with two attacking ones, what blocks one of them blocks the other |
| "Until end of turn, you may pay {1} any time you could cast an instant. If you do, ..." | `Rules(rules: [Special(cost: [Mana("{1}")], when: AnyTime, zone: Battlefield, effects: [..])])` |
| "Can't be the target of spells that can target only Walls" | `Cant(what: BeTargeted(what: [This], from: [Spell, CanTargetOnly([Subtype("Wall")])]))`; for abilities `[Not(Spell), ..]` and `abilities: true` |
| "Counter target spell if it would destroy a land you control" | `If(cond: WouldDestroy(spell: Target(0), which: [Type(Land), ControlledBy(You)]), then: [..])`: what it does by itself, without a choice or luck |
| "As an additional cost to cast this spell, choose a creature type" | `AdditionalCost([Do(does: [ChooseWord(from: Any(CreatureType), slot: "type")])])`, then `Chosen("type")`, also on the battlefield |
| "It gains 'At the beginning of that player's upkeep, ...'" of a card that is put onto the battlefield | `Move(.., remembers: ["they"], being: [.., Gain([Triggered(when: Step(step: Upkeep, whose: Linked("they")), ..)])])` |
| "The next time one or more creatures enter this turn, they enter as copies" | `Replace(would: Enter(what: [..]), next: Time, does: [CopyOf(..)])`: all that enter together |

A delayed or reflexive ability knows the numbers and words that the effect which created it had
found out (`Stored("n")`, `Chosen("type")`), and an emblem also what its maker is linked to.

What a `together` says has to be so of any smaller choice too, because things are chosen one after
the other: "with total power 4 or greater" can't be written with it.

### Cards with something else printed on them

`other: ...` after the abilities of a card says what else is on it, written like a card. The rest of
the definition is the front face, the left half, or the card's normal characteristics.

| Card | `other` |
|---|---|
| Nonmodal double-faced (712.2) | `Back(name: .., types: [..], ..)`, with a color indicator and no mana cost. Its mana value is that of the front face without the card saying so (202.3b) |
| Modal double-faced (712.3) | `Modal(name: .., ..)` |
| Split (709) | `Split(name: .., ..)`, the right half. Fuse is `Keyword(Fuse)` on both; `Keyword(Aftermath)` is on the right one only |
| Room (709.5) | `Room(name: .., ..)`, the right half, with the shared types written on both. "When you unlock this door" is `UnlocksThis()`, "unlock a door of" is `Door(what: .., unlock: true)`, "whenever you fully unlock a Room" is `FullyUnlocks(what: [Subtype("Room")])` |
| Flip (710) | `Flip(name: .., ..)`, the bottom half, without a mana cost. "Flip this" is the effect `Flip(This)` |
| Adventurer (716), omen (721) | `Adventure(.., subtypes: ["Adventure"], ..)`, `Omen(.., subtypes: ["Omen"], ..)`. Exiling or shuffling it is a rule, not an ability |
| Preparation (723) | `Prepare(name: .., ..)`, the prepare spell. "Enters prepared" is `[Prepared]` in a `Replace` of entering; "becomes prepared" and "becomes unprepared" are `Prepare(..)` and `Unprepare(..)`. The copy in exile is a rule, not an ability |
| Meld (713) | `Meld(with: "Midnight Scavengers", into: (name: "Chittering Host", ..))` on the card that melds them, `Meld(with: "Graf Rats")` on its counterpart. "Exile them, then meld them" is `Move(.., to: Exile, slot: "pair")` and `Meld(what: Slot("pair"))`; "it enters tapped and attacking" adds `tapped: true, combat: Some(Attacking())` |
| Prototype (719) | `Prototype(mana_cost: "{2}{R}", power: 3, toughness: 2)`, which is all there is to the ability |

A split card is called "Fire // Ice" in the game and by its left half in decklists. Effects:
`Named(word: Disturb, cost: [..])` and `Named(word: MoreThanMeetsTheEye, cost: [..])` are on the
front face; in general `MayCastFrom` and `AlternativeCost` have `transformed: true` for "you may cast
this card transformed", as `CastFree` and `Move` do. `CastFree(only: [..])` is "if the resulting spell
is ...". Mutate is `Named(word: Mutate, cost: [..])`, and "whenever this creature mutates" is
`Mutates(what: [This])`. A replacement effect about "a card" says `Not(Token)`, and then applies to the
cards in a merged token as well.

Filters: `HasAdventure`, `HasOmen`,
`HasPrepareSpell`, `Prepared`, `PrepareSpell` (a spell cast as one), and `Transformed` ("a transformed
permanent").

### Sagas, Classes, levels, Cases, and station cards

| Oracle text | Card data |
|---|---|
| "I, II — [Effect]" (715.2) | `Named(word: Chapter, n: N(1), ability: Spell(..))`, and the same for 2. The lore counters and the sacrifice are rules |
| "Read ahead" (702.155) | `Keyword(ReadAhead)` |
| "{2}{U}: Level 2" of a Class (717.2) | `Named(word: ClassLevel, n: N(2), cost: [..])` |
| what a Class has from that level on | `Static(what: [This], only_if: Compare(Level(This), Ge, N(2)), does: [Gain([..])])` |
| "When this Class becomes level 2" | `Triggered(when: BecomesLevel(what: [This], n: 2), ..)`, inside that `Gain` |
| "Level up {W}", "LEVEL 2-6 3/3 First strike" (711.2) | `Named(word: LevelUp, cost: [..])`; `Static(.., only_if: AllOf([Compare(Counters("level", This), Ge, N(2)), ..]), does: [Base(..), Gain([..])])` |
| "Station", "8+ \| Flying, 1/5" (722.2) | `Keyword(Station)`; `Static(.., only_if: Compare(Counters("charge", This), Ge, N(8)), does: [CardTypes(types: [Creature], keep: true), Base(..), Gain([..])])`. The card itself has no power or toughness |
| "To solve — [condition]" (720.3a) | `Triggered(when: Step(step: End, whose: You), only_if: AllOf([.., Not(Is(This, [Designated(Solved)]))]), body: (effects: [Lasting(what: This, does: [Become(Solved)], until: Forever)]))` |
| "Solved — [ability]" (702.169) | `Named(word: Solved, ability: ..)` |

### Attractions

An Attraction card has the subtype, and `lights`, which lists the combinations of numbers that are lit
up on cards with this name (718.1). `CardDb::find("Fortune Teller (2 4 6)")`, and a list of cards,
picks one of them; without numbers it is the first. They are given to a game as `Deck.attractions`.

| Card text | Here |
|---|---|
| "Visit — [Effect]", with "claim the prize!" and "Prize — ..." | `Named(word: Visit, ability: Spell(...))`; what the prize does is an `If` at its end |
| "Open an Attraction", "roll to visit your Attractions" | `Act(act: OpenAttraction)`, `Act(act: RollToVisit)` |
| "Whenever you visit an Attraction" | `Triggered(when: Does(act: Visit, who: You), ...)` |
| "Whenever you roll to visit your Attractions, if the result is 6" | `when: Does(act: RollToVisit, who: You), only_if: Compare(TriggeringAmount, Eq, N(6))` |
| "The number of Attractions you've visited this turn" | `Visited(You)` |

### Vanguards, schemes, and conspiracies

They have the types `Vanguard`, `Scheme`, and `Conspiracy`, and are described in `casual.ron`.

| Card text | Here |
|---|---|
| "Hand +1, life -5" of a vanguard | `hand_modifier: 1, life_modifier: -5` |
| "When you set this scheme in motion" | `Triggered(when: Does(act: SetInMotion, who: You, what: [This]), ...)` |
| "Abandon this scheme", "set that scheme in motion again" | `Act(act: Abandon, what: This)`, `Act(act: SetInMotion, what: Triggering)` |
| "Schemes can't be set in motion" | `Cant(what: Do(SetInMotion))` |
| "Hidden agenda", "double agenda" | `HiddenAgenda()`, `HiddenAgenda(double: true)`; "the chosen name" is `Chosen("name")`, and the second one `Chosen("other name")` |
| "Start the game with this conspiracy face up. You are the starting player." | `StartingPlayer` |
| "Your starting deck can't have basic land cards", "your starting hand size is five" | `DeckWithout([Type(Land), Supertype(Basic)])`, `StartingHand(5)` |
| "Before drawing your opening hand, choose 1, 2, or 3" | `BeforeHand(effects: [..])` |
| "Draw an additional hand of seven cards ... shuffle all but one of your hands into your library" | `ExtraHand(7)` |
| "As long as every card in your card pool started the game in your library or in the command zone" | the condition `WholePool` |
| "Your minimum deck size is reduced by five." | `DeckRule(FewerCards(5))` |

### Planes, phenomena, and the planar die

They have the types `Plane` and `Phenomenon`, and are described in `planes.ron`. "You" is the planar
controller, and in Two-Headed Giant both players of the team.

| Card text | Here |
|---|---|
| "Whenever chaos ensues" | `Triggered(when: Does(act: ChaosEnsues, who: Players, what: [This]), ...)` |
| "When you planeswalk to", "when you encounter" | `Triggered(when: Does(act: Planeswalk, who: You, what: [This]), ...)` |
| "When you planeswalk away from" | the same with `PlaneswalkAway` |
| "Planeswalk", "planeswalk to that card" | `Act(act: Planeswalk)`, `Act(act: Planeswalk, what: Slot("x"))` |
| "Chaos ensues", "chaos ensues on that card" | `Act(act: ChaosEnsues)`, `Act(act: ChaosEnsues, what: Slot("x"))` |
| "Roll the planar die", "whenever you roll the planar die" | `RollPlanarDie()`, `RollsPlanarDie(who: You)`, with `face: Chaos` for one face |
| "Reveal cards from the top of your planar deck until you reveal two plane cards" | `TopCards(deck: Planes, count: N(2), until: [Type(Plane)])` |
| "Until a player planeswalks", "until a player planeswalks away from a plane" | `until: Planeswalk`, `until: LeavesPlane` |
| "Each blank roll of the planar die is a {CHAOS} roll" | the rule `BlankIsChaos` |

### Ante and cards from a draft

They are in `ante.ron`.

| Card text | Here |
|---|---|
| "Remove this card from your deck before playing if you're not playing for ante." | `DeckRule(OnlyForAnte)` |
| "Ante the top card of your library" | `Act(act: Ante, what: Top())`; "each card in the ante" is `All([In(Ante)])` |
| "You own that card", "exchange ownership" | `Own(what: Slot("x"))`, `Own(who: Target(0), what: This)` |
| "Before you shuffle your deck to start the game, you may reveal this card from your deck and exile a creature card you drafted that isn't in your deck" | `SetsAside(what: [Type(Creature)], max: 1)` |
| "A card you exiled with cards named X" | `In(Exile), SetAsideFor("X")` |
| "The highest number you noted for cards named X" | `Noted("X")` |
| "A color (name, creature type) you noted for cards named X" | the filters `NotedColor("X")`, `NotedName("X")`, `NotedType("X")` |
| "A color chosen as you drafted cards named X", "a player you noted for cards named X" | the palette `Noted("X")`, the filter `NotedPlayer("X")` |
| "If you removed a creature card with flying from the draft with cards named X" | the condition `NotedWord("X", "flying")`: the keywords are noted |
| "The number of cards you removed from the draft", "if you guessed correctly" | `Noted("X")`: how many there were is noted as one number |

What a card says about the draft itself does nothing in a game and isn't described [CR 905.2]; the notes are given with the deck.

### Terms of CR 700

| Text | Data |
|---|---|
| "your devotion to black", "... to that color" (700.5) | `Devotion(to: [Black])`, `Devotion(chosen: "color")` |
| "separates those cards into two piles" (700.3) | `Piles(what: .., by: Opponents, chooser: You, slot: "one", other: "two")`; `slot` is the chosen one. With `chooser: Opponents` you say which of them when there are piles |
| "Each opponent separates the creatures they control into two piles. For each opponent, you choose one" (608.2c) | `Separate(what: .., by: Slot("p"), slot: "one", other: "two")` in a `ForEach`, noting all first and all second piles; then `ChoosePile(of: (Those(Slot("first"), [ControlledBy(Slot("p"))]), Those(Slot("second"), ..)), slot: "one", other: "two")` in another one (Make an Example) |
| "An opponent chooses one —" (700.2e) | `modes: (by: Opponents, options: [..])`; "that player" is `Slot("chooser")` |
| "historic", "modified", "outlaw", "worthy" | the filters `Historic`, `Modified`, `Outlaw`, `Worthy` |
| "that was activated this turn" (700.10) | the filter `ActivatedNow` |
| "the number of creatures in your party", "a full party" (700.8) | `Party(You)`, `Compare(Party(You), Eq, N(4))` |
| "the number of times you descended this turn", "if you descended this turn" (700.11) | `Descended(You)`, `Compare(Descended(You), Ge, N(1))` |
| "Whenever you commit a crime", "if you've committed a crime this turn" (700.13) | `Does(act: CommitCrime, who: You)`, `HasDone(You, [CommitCrime])` |
| "Whenever you expend 4" (700.14) | `Expends(who: You, n: 4)` |
| "Whenever you face a dilemma", "dilemmas you've faced this turn" (700.17) | `Does(act: FaceDilemma, who: You)`, `Dilemmas(You)` |
| "a planeswalker or a legendary creature" | `OneOf([Type(Planeswalker), AllOf([Supertype(Legendary), Type(Creature)])])` |
| "If you would lose the game, instead" (704.7) | `Replace(would: LoseGame(who: You), does: [Do([..])])` |

### Commanders

| Text | Data |
|---|---|
| "your commander" as something on the battlefield | the filters `Commander, OwnedBy(You)` |
| "your commander" wherever it is (903.3e) | `Commanders`: `SharesCreatureType(Commanders)` |
| "a commander" | the filter `Commander` |
| "any color in your commander's color identity" | `AddManaOf(choices: CommanderIdentity)` |
| "the number of colors in your commanders' color identity" | `CommanderColors`; a cost with it can't be paid without a commander |
| "for each time you've cast your commander from the command zone this game" | `CommanderCasts` |
| "If [this] is your commander, choose a color before the game begins. [This] is the chosen color." | `Defines([CommanderColor])` |
| "Partner", "Partner—Friends forever", "Choose a Background", "Doctor's companion" | `Keyword(Partner)`, `Keyword(FriendsForever)`, `Keyword(ChooseABackground)`, `Keyword(DoctorsCompanion)` |
| "Partner with [name]" | `Named(word: PartnerWith, what: [Named("Toothy, Imaginary Friend")])` |
| "Commander ninjutsu {U}{B}" | `Named(word: CommanderNinjutsu, cost: [Mana("{U}{B}")])` |
| "if [this] is in the command zone or on the battlefield" | two triggers, one of them with `zone: Command` |

### Teams

| Text | Data |
|---|---|
| "your team", "creatures your team controls" (102.4) | `Team`: `Type(Creature), ControlledBy(Team)`; without teams that is `You` |
| "each of your teammates" (102.3) | `Those(Team, [Teammate])` |
| "target teammate" | the filter `Teammate` |
| "You don't lose the game for having 0 or less life" | `Cant(what: LoseForLife(You))` |
| "the active player" (805.9) | first `Choose(from: [ActivePlayer], slot: "it")`, which asks only if a team shares the turn |
| "unless you control more creatures than attacking player" (805.10c) | the reference `AttackingPlayer`, for whether something can block |
| "[Two creatures] each deal damage equal to their power" | `Damage(source: Target(0), to: Target(1), amount: Power(Slot("source")))` |

### Making decks

These do nothing in a game. The deck checker (`decks.rs`) reads them.

| Text | Data |
|---|---|
| "[This] can be your commander." (903.3a) | `DeckRule(CanBeCommander)` |
| "A deck can have any number of cards named [this].", "up to seven" | `DeckRule(Copies(None))`, `DeckRule(Copies(Some(7)))` |
| "A deck with this commander can have Angel cards of any color identity" (903.5e) | `DeckRule(AnyIdentity([Subtype("Angel")]))` |
| "The color identity of instant and sorcery cards in your deck can include one color of your choice not in your commander's color identity" | `DeckRule(OneMoreColor([OneOf([Type(Instant), Type(Sorcery)])]))` |
| "A deck with this commander has no maximum deck size." | `DeckRule(NoMaximum)` |

### Rules about single cards

| Text | Data |
|---|---|
| "Choose a card name that hasn't been chosen from among ..." (707.13) | `ChooseWord(from: Fresh(["Terror", ..]), slot: "name")` |
| "Create a copy of the card with the chosen name. You may cast the copy." (707.13) | `CopyNamedCard(name: "name", slot: "copy")`, `CastPaying(what: Slot("copy"))` |
| "Note the name of [it]. Put it onto the battlefield face down. It's a 3/3 creature with [abilities]" (707.14) | `Note(what: .., slot: "noted")`, `Move(.., remembers: ["noted"], face_down: (being: [..]))`; those abilities find it as `Linked("noted")` |
| "Space sculptor", "the sector of your choice" (702.158) | `Keyword(SpaceSculptor)`, `ChooseWord(from: AnySector, slot: "sector")`, the filter `InSector("sector")` |
| "can be blocked this turn only by creatures in the same sector" | `Cant(what: BlockAcrossSectors)` |
| "the exiled cards used to craft it" (702.167c) | `CraftedWith` |
| "Craft with one or more Dinosaurs" | `n: OrMore(N(1))` |
| "assigns combat damage equal to its toughness rather than its power and stations permanents using its toughness" | `UsesToughness(what: .., to: [AssignDamage, Station])` |
| "with toughness greater than its power" | the filter `TougherThanStrong` |
| "lose life from radiation" (729.1a) | `LoseLife(who: You, radiation: true)` as what would happen |
| "The first time you would draw a card each turn except the first card you draw during each of your draw steps" | `Replace(would: Draw(who: You, first_other: true), ..)` |
| "If a cycling ability of another nonland card would cause you to draw a card, instead ..." | `Replace(would: Draw(who: You, cycled: Some([Not(Type(Land))])), ..)`; the cycled card is `Triggering` |
| "Whenever you solve a Case", "whenever a spell or ability causes a player to guess or to group cards into a pile" | `Does(act: Solve, who: You)`, `Does(act: Guess, ..)`, `Does(act: Pile, ..)`. `Separate` is a pile already; other effects say it with `Did(act: Pile, who: You)` |
| "Note the mana value of each card as it's put into exile", "the greatest number noted this turn" | `NotesExiled`, `GreatestNoted` |
| "one of those sorcery spells", what something has happened to this turn | `Among(Past(when: Casts(who: .., what: [Type(Sorcery)])))` |
| "the player who controlled that creature the last time it became blocked by that Wall" (608.2i) | `ControllerThen(of: Slot("it"), when: BecomesBlocked(.., each: true))` |
| "Whenever a player chooses one or more targets", but not because of permanents with this name | `TargetsChosen(new_but_by: Some([Named("Psychic Battle")]))` |
| "When you roll a natural 20" (706.2) | `Rolls(who: You, natural: Some(20))` |
| "Note the type and amount of mana spent to pay this activation cost", "add its last noted type and amount of mana" | `NoteManaSpent("mana")`, `AddNotedMana(slot: "mana", only: [Cast([Among(Last(Linked("card")))])])` |
| "a creature card whose mana cost could be paid by the mana you spent on {X}", "cast it face down as a 2/2 creature spell" | the filter `PaidByX`, `CastFree(.., masked: true)` |
| "If it would assign or deal damage, be dealt damage, or become tapped, instead it's turned face up and ..." | `Replace(would: Assign(what: ..), does: [First([TurnFaceUp(..)])])`, likewise `Damage(..)` and `Tap(what: ..)` |

### Stickers

Sticker sheets are in `crates/cards/data/sheets.ron`: the words on the name stickers, how many art
stickers there are, and the ability stickers and the power and toughness stickers, each with its ticket
cost first. `mtg_cards::sticker_sheets()` finds them, and they are given to a game as `Deck.stickers`.

| Card text | Here |
|---|---|
| "You get {TK}{TK}" | `PutCounters(kind: "ticket", count: N(2), on: You)` |
| "You may put a name sticker on a nonland permanent you own" | `PutSticker(on: All([..]), kinds: [Name], optional: true)`. Without `kinds` it can be any sticker |
| "... with ticket cost X or less without paying that cost" | `PutSticker(.., free: X)` |
| "Whenever you put an art sticker on a creature" | `Triggered(when: PutsSticker(who: You, kind: Art, on: [Type(Creature)]), ..)` |
| "Move a sticker from [that] onto [this]" (123.3d) | `PutSticker(from: .., on: ..)` |
| "stickered", "with a name sticker on it" | `Stickered(None)`, `Stickered(Name)` |
| "three or more words in its name" | `WordsInName(Ge, N(3))` |
| "the number of o's on name stickers on it" | `StickerLetters(letters: "o", on: ..)` |
| "each name sticker on it with eight or more letters", "that begins with the chosen letter" | `Stickers(kind: Some(Name), on: .., at_least: 8)`, `begins: Some("letter")` after `ChooseWord(from: Named([..]), slot: "letter")` |
| "the number of unique vowels on that sticker" | `UniqueVowels("it")` after `PutSticker(.., slot: "it")` |
| "for each name sticker on it with seven or fewer letters" | `Stickers(on: This, letters: Some(7))` |
| "has all abilities of ability stickers on [those]" | `GainStickers(..)` in a `Static` |
| the total power, or toughness, of stickers on [those] | `StickerPower(..)`, `StickerToughness(..)` |
| "Sticker kicker {1}" (702.33h) | `Named(word: StickerKicker, cost: [..])` |
| "When you do, up to X target ..., where X is ..." | `Reflexive(x: .., body: ..)` |

### Day and night, craft, and Sieges

| Oracle text | Card data |
|---|---|
| "Daybound", "Nightbound" (702.145) | `Keyword(Daybound)` on the front face, `Keyword(Nightbound)` on the back face |
| "Restart the game, leaving in exile [those]" (728) | `Restart(leaving: ..)`, then what is done before the first turn |
| "Players play a Magic subgame" (730) | `Subgame(winners: "won")`; who didn't win is `All([Player, Not(Among(Slot("won")))])` |
| "End the turn", "end the combat phase" (725) | `EndTurn`, `EndCombatPhase` |
| "You control target player during that player's next turn" (724) | `ControlNextTurn(who: Target(0))` |
| "You become the monarch", "take the initiative" (726, 727) | `Take(title: Monarch)`, `Take(title: Initiative)` |
| "If an opponent is the monarch" | `Exists([Opponent, Holds(Monarch)])` |
| "Whenever you become the monarch" | `Takes(who: You, title: Monarch)` |
| "Venture into the dungeon", "into Undercity" (701.49) | `Venture()`, `Venture(into: "Undercity")` |
| "Whenever you complete a dungeon" | `CompletesDungeon(who: You)` |
| "If you've completed a dungeon", "completed [name]" | `Compare(DungeonsCompleted(You), Ge, N(1))`, `Completed(You, "[name]")` |
| A room of a dungeon (309.4) | `Triggered(when: Room(name: .., leads_to: [..]), ..)`, the topmost room first |
| "It becomes night", "if it's night" (732.1) | `BecomeTime(Night)`, `Time(Night)` |
| "Whenever day becomes night or night becomes day" | `Triggered(when: TimeChanges, ..)` |
| "Creatures played by your opponents enter tapped" (cast by them, or a land that they play) | `Replace(would: Enter(what: [Type(Creature)], played: Opponents), does: [Tapped])` |
| "This enters transformed" | `Replace(would: Enter(what: [This]), does: [Transformed])` |
| "Craft with creature {4}{B}" (702.167) | `Named(word: Craft, what: [Type(Creature)], n: N(1), cost: [Mana("{4}{B}")])` |
| "Craft with two that share a card type"; "choose a card type shared among the cards used to craft it" | `together: [ShareCardType]` in the `Craft`; `ChooseWord(from: SharedCardTypes(CraftedWith), slot: "type")` |
| "Damage that would be dealt to that creature this turn can't be prevented or dealt instead to another permanent or player" | `Rules(rules: [Cant(what: PreventDamage(to: [Among(Target(0))])), Cant(what: RedirectDamage([Among(Target(0))]))])` |
| "Return it to the battlefield with the noted number and kind of counters on it": what that had as it left | `Move(what: Slot("card"), to: Battlefield, counters_of: Slot("was"))` |
| "Discards all cards with the same name as a card spliced onto that spell" | `Discard(who: Controller(Target(0)), these: All([In(Hand), NamedAsSplicedOnto(Target(0))]))`, before it is countered |
| "The next [creature] spell you cast this turn can be cast without paying its mana cost" | `NextSpell(what: [Type(Creature)], rules: [MayPayFor(who: You, what: [Type(Creature)], cost: [])])` |
| "For each creature attacking you, create a token that's a copy of that creature and that's blocking that creature" | `Create(token: CopyOf(of: All([Attacking])), combat: BlockingCopied)` |
| A Siege (310.12) | Subtype `Siege`, a `defense`, and the back face. That it is exiled and cast when it is defeated comes with the subtype |

### What a spell is cast for, and from where

Kicker, buyback, flashback, escape, evoke, dash, blitz, spectacle, surge, and the like are
`Named(word: Kicker, cost: [..])`; jump-start, retrace, and rebound are plain keywords. Whether
that cost was paid is `Paid("Kicker")`, and how often is `TimesPaid("Multikicker")`: the word, or
the `name` that the card gives if it has several and refers to them ("kicker {1}{B} and/or {G}").
An ability finds only what was paid for the abilities it came with: what is printed on the card
knows nothing of a bargain ability that something else gave the spell (607.5).

| Oracle text | Card data |
|---|---|
| "If this spell was kicked, it deals 4 damage instead" | `If(cond: Paid("Kicker"), then: [..], or_else: [..])` |
| "If kicked, ... another target creature" | a target with `min: TimesPaid("Kicker"), max: TimesPaid("Kicker")`; it can't be kicked if there is none |
| "Enters with a +1/+1 counter for each time it was kicked" | `Replace(would: Enter(), does: [Counters(kind: "+1/+1", count: TimesPaid("Multikicker"))])` |
| "Escape—{4}{G}, Exile three other cards from your graveyard" | `Named(word: Escape, cost: [Mana("{4}{G}"), Exile(what: [In(Graveyard), OwnedBy(You), Other], count: N(3))])` |
| "Escapes with a +1/+1 counter" | `Replace(would: Enter(), only_if: Paid("Escape"), does: [..])` |
| "For one spell this turn, you may spend mana as though it were mana of any type to pay that spell's mana cost" | `Rules(rules: [MayPayFor(who: You, cost: [ManaCostOf(of: This, any_type: true)], once: true, any_turn: true)])`: each of these is for one spell |
| "Gains flashback. The flashback cost is equal to its mana cost" | `Gain([Named(word: Flashback, cost: [ManaCostOf(of: This)])])` |
| "Creatures that convoked it" | `PaidWith("Convoke")` |
| "Costs {1} less if it's bargained" | `CostChange(of: This, by: Less(mana: "{1}"), only_if: Paid("Bargain"))` |
| "Affinity for artifacts", "casualty 2", "ripple 4" | `Named(word: Affinity, what: [Type(Artifact)])`, `Named(word: Casualty, n: N(2))`, `Named(word: Ripple, n: N(4))` |
| "As you cascade, ..." | `Replace(would: Act(act: Cascade, who: You), does: [Also([..])])`; `Triggering` is the exiled cards |
| "Spree", "Tiered", "+ {2} — Destroy target artifact" | `Keyword(Spree)` and `modes: (max: 2, options: [(cost: [Mana("{2}")], targets: [..], effects: [..]), ..])` |
| "Entwine {1}", "Escalate {2}" | `Named(word: Entwine, cost: [Mana("{1}")])`; the modes are written as usual, with `max: 2` for "one or both" |
| "Choose one. If this spell was kicked, choose any number instead" | `modes: (if_paid: (name: "Kicker", min: 0, max: 3), options: [..])` |
| "Whenever you cast a spell from your library" | `Casts(who: You, what: [CastFrom(Library)])` |
| "Choose up to five {P} worth of modes" | `modes: (min: 0, max: 5, repeat: true, paws: 5, options: [(paws: 1, ..), ..])` |
| "Overload {4}{R}" | `Named(word: Overload, cost: [..])`; the spell is written with its target |
| "Awaken 4—{5}{U}" | `Named(word: Awaken, n: N(4), cost: [Mana("{5}{U}")])` |
| "Emerge {5}{U}", "Emerge from artifact", "Goblin offering" | `Named(word: Emerge, ..)`, `Named(word: EmergeFrom, what: [Type(Artifact)], ..)`, `Named(word: Offering, what: [Subtype("Goblin")])` |
| "If its prowl cost was paid" | `Paid("Prowl")` |
| "Madness {R}" | `Named(word: Madness, cost: [Mana("{R}")])`; whether it was cast for that is `Paid("Madness")` |
| "Ninjutsu {1}{U}", "Transmute {1}{U}{U}", "Unearth {B}", "Embalm {W}" | `Named(word: Ninjutsu, cost: [Mana("{1}{U}")])`, and so on; "Eternalize—{2}{W}{W}, Discard a card" has both in `cost` |
| "Dredge 3", "Reinforce X—{X}{W}{W}" | `Named(word: Dredge, n: N(3))`, `Named(word: Reinforce, n: X, cost: [Mana("{X}{W}{W}")])` |
| "Forecast — {2}{U}, Reveal this card from your hand: Each player draws a card" | `Named(word: Forecast, ability: Activated(cost: [Mana("{2}{U}")], body: (..)))`: the keyword adds the rest |
| "Harmonize {5}{U}", "Mayhem {1}{R}", "Web-slinging {W}" | `Named(word: Harmonize, cost: [..])`, `Mayhem`, `WebSlinging`; "mayhem" without a cost is `Keyword(MayhemFree)`; `Paid("WebSlinging")` |
| "If it was embalmed" | `Is(This, [Designated(Embalmed)])` |
| "Crew 3", "Saddle 2", "Absorb 1", "Mobilize 1" | `Named(word: Crew, n: N(3))`, and so on |
| "Whenever this creature crews a Vehicle", "whenever this Vehicle becomes crewed" | `Does(act: Crew, what: [This])` with the Vehicle as `TriggeringOther`, `Does(act: BecomeCrewed, what: [This])` with the number of creatures as `TriggeringAmount` |
| "Whenever this creature becomes saddled" | `Does(act: BecomeSaddled, what: [This])`, as the ability resolves, with the number of creatures that saddled it |
| "Creature that crewed it this turn", "attacks while saddled", "can't crew Vehicles" | `TappedFor(Crew, This)`, `Attacks(what: [This, Designated(Saddled)])`, `Cant(what: BeUsedFor(what: [..], act: Crew))` |
| "Impending 4—{2}{R}{R}", "Squad {2}", "Offspring {2}", "Reconfigure {R}" | `Named(word: Impending, n: N(4), cost: [..])`, `Named(word: Squad, cost: [..])`, and so on |
| "Suspend 4—{U}", "it gains suspend" | `Named(word: Suspend, n: N(4), cost: [Mana("{U}")])`; without number and cost it is `Keyword(SuspendOnly)`; "suspended" is `[In(Exile), Has(Suspend), HasCounter("time")]` |
| "Foretell {1}{U}", "plot {3}{R}", "warp {1}{W}" | `Named(word: Foretell, cost: [..])`, and so on; "whenever you foretell a card" is `Does(act: Foretell, who: You)` |
| "It becomes foretold/plotted"; "if this spell was foretold"; "a spell was warped this turn" | `Act(act: BecomePlotted, what: Slot("it"))`; `Was(Foretold)`; `CastNow(Warp)` |
| "Void — if a nonland permanent left the battlefield this turn or a spell was warped this turn" | `AnyOf([LeftNow(except: [Land]), CastNow(Warp)])` |
| "Until end of turn, you may play that card" (in exile) | `Rules(rules: [MayPlay(what: Slot("it"))])`; "creature spells from among those" is `what: Those(Slot("it"), [Type(Creature)])` |
| "Once during each of your turns, you may play a land from your graveyard. If you do, it gains [ability]" | `MayPlayFrom(from: Graveyard, what: [Type(Land)], once: true, gains: [Gain([..])])` |
| "You control your opponents while they're searching their libraries" | `ControlPlayers(who: Opponents, searching: true)`; for a time it is one of the `rules` of `Rules`, perhaps with `only_if: IsResolving(..)` |
| "While an opponent is searching their library, they exile each card they find" | `Replace(would: Find(who: Opponents), does: [Do([Move(what: Triggering, to: Exile, slot: "it"), ..])])` |
| "The player plays that card if able. They can activate mana abilities only if the mana is spent on it" | `CastPaying(who: .., what: .., play: true, must: true, spend_all: true)` |
| "At the beginning of your second main phase" | `when: MainPhase(whose: You, nth: 2)` |
| "Your life total becomes equal to your starting life total" | `SetLife(who: You, to: StartingLife)` |
| "Redistribute any number of players' life totals" | `RedistributeLife(Players)` |
| "For each opponent, gain control of target permanent that player controls" | `targets: [(what: [..], each: Opponents)]`: one for each of them, all of them `Target(0)` |
| "For each of them, exile ..., then ..." (several targets, one after the other) | `ForEach(what: Target(0), slot: "it", do: [..])` |
| "As you put this into your deck, circle two colors"; "one mana of either of the circled colors" | `circles: 2` beside the name; `AddManaOf(choices: Circled)`. In a deck list the card is "Cryptic Spires (W U)" |
| "You may plot nonland cards from the top of your library" | `SpecialFrom(word: Plot, zone: Library, what: [..])` |
| "Companion — Each nonland card in your starting deck has an odd mana value" | `Companion(each: [Not(Type(Land))], is: [Not(EvenManaValue)])` |
| "Companion — Each nonland card in your starting deck shares a card type", or "has a different name" | `Companion(each: [Not(Type(Land))], together: [ShareCardType])`, or `[DifferentNames]` |
| "Whenever this becomes untapped" (inspired) | `Untapped(what: [This])` |
| "If you would pay life, ... instead" | `Replace(would: PayLife(who: You), does: [Do([..])])`; the cost is still paid |
| "Reveal the first card you draw each turn. Whenever you reveal a basic land card this way, draw a card" | `RevealsFirstDrawn(what: [In(Hand), Type(Land), Supertype(Basic)], body: (..))` |
| "Copy that spell. The copy targets that token" | `Copy(what: .., at: Slot("it"))`: one is chosen if there are several. "Copy it for each creature it could target" is `each` |
| "Gains all activated abilities of target creature" | `Lasting(what: This, does: [GainActivated(Target(0))])` |
| "Creature blocking or blocked by this" | `OneOf([BlockingWhat(This), BlockedByWhat(This)])` |
| "Any time you could cast an instant, you may discard this card" and other special actions | `Special(when: AnyTime, cost: [Discard(what: [This])])` |
| "Until you lose control of the spell or the permanent it becomes" | `until: While(Is(Slot("#those"), [ControlledBy(You)]))` |
| "Time travel" | `Act(act: TimeTravel)` |
| "If you have the city's blessing", "an enduring story" | `Is(You, [Designated(CitysBlessing)])`, `EnduringStory`; `Keyword(Ascend)` works on permanents and on spells |
| "Max speed — [ability]", "∞ — [ability]" | `Named(word: MaxSpeed, ability: ..)`, `Infinity`; "your speed" is `Speed(You)` |
| "Until end of combat, you don't lose this mana" | `AddManaOf(.., keep: EndOfCombat)` |
| "Power-up — [cost]: [effect]" | `Named(word: PowerUp, ability: Activated(..))` |
| "Gift a card"; "if the gift was promised" | `Named(word: Gift, ability: Spell(effects: [Draw(who: PaidWith("Gift"))]))`; `Paid("Gift")` |
| "Teamwork 2"; "if this spell was cast using teamwork" | `Named(word: Teamwork, n: N(2))`; `Paid("Teamwork")` |
| "... for the rest of the game" (a repeating delayed trigger) | `Delayed(always: true, ability: ..)` |
| "Boast — {4}{R}: ...", "Exhaust — {R}: ..." | `Named(word: Boast, ability: Activated(cost: [Mana("{4}{R}")], body: (..)))`; "whenever you activate a boast ability" is `Activates(who: You, word: Boast)` |

A permanent that is chosen with the cost and changes what the rest costs is
`Sacrifice(what: [..], early: true, slot: "it")`, and `PaidWith("it")` from then on. A card with
several `Spell` abilities is announced with all of them and does them in this order.

They are built from `AlternativeCost(cost, name, only_if)`, `OptionalCost(name, cost, repeat)`,
`MayCastFrom(zones, paying, plus, name)`, where `plus` is an additional cost, and `Replace` with
`zone: Stack`, which works while the spell is there (`resolving: true`: only as it resolves). What a spell
forbids while it is on the stack is `Cant(what, zone: Stack)`, as for split second, and
"when you cast this spell" is `Triggered(when: Casts(who: You, what: [This]), zone: Stack, ..)`.

### Keyword actions

`Act(act: Scry, count: N(2))` is "scry 2". `who` does it ("you" if it is left out), or `what`
if permanents do it ("this" if it is left out): `Act(act: Explore, what: Target(0))`. What
each action means is written in this same language in `crates/engine/src/actions.ron`, so a new
keyword action made of known instructions is an entry there and in `Act`.

| Text | In the format |
|---|---|
| "Whenever you scry" | `Triggered(when: Does(act: Scry, who: You), ...)` |
| "Whenever a creature you control explores" | `Does(act: Explore, what: [Type(Creature), ControlledBy(You)])` |
| "Whenever a creature you control explores a land card" | the same with `to: [Type(Land)]`: as the card was when it was revealed |
| "If you would scry a number of cards, ... instead" | `Replace(would: Act(act: Scry, who: You), ...)` |
| "Amass Orcs 2" | `Act(act: Amass, kind: "Orc", count: N(2))`; the Army is what `slot` names |
| "Monstrosity 3"; "when this becomes monstrous, ... X" | `Act(act: Monstrosity, count: N(3))`; `Does(act: Monstrosity, what: [This])`, `TriggeringAmount` |
| "Clash with an opponent. If you win, ..." | `Act(act: Clash, who: Each([You, Slot("opponent")]), slot: "won")` |

`ForEach(what, slot, do)` carries out instructions for one after another of several objects or
players: those of one player after another in turn order, and among those of one player in the order
that the controller of the spell or ability chooses (608.2f).

Some have code of their own:

| Text | In the format |
|---|---|
| "Waterbend {3}" as a cost; "whenever you waterbend" | `Waterbend("{3}")`; `Does(act: Waterbend, who: You)` |
| "By waterbending {X}, where X is its mana value" | `WaterbendX(ManaValue(This))` as a cost |
| "Your creatures can help cast this spell" and similar | `PayInstead(what: [Type(Creature), ControlledBy(You)], colored: true)` |
| "Learn" | `Act(act: Learn)` |
| "You may reveal a creature card you own from outside the game and put it into your hand" | `Choose(from: [In(Outside), OwnedBy(You), Type(Creature)], min: N(0), slot: "it")`, `Reveal(what: Slot("it"))`, `Move(what: Slot("it"), to: Hand)` |
| "You may play a card you own from outside the game this turn" | `Rules(rules: [MayPlay(what: All([In(Outside), OwnedBy(You)]), from: Outside, once: true)])`; "from outside the game or from your graveyard" is `MayPlayFrom(from: Outside, or_from: Graveyard, what: [..])` |
| "If you cast it" | `only_if: Some(WasCast(You))` |
| "As long as this card is in your graveyard, if you would ..., you may instead ..." | `Replace(..., may: true, zone: Graveyard)` |
| "Discover 3"; "discover again for the same value" | `Act(act: Discover, count: N(3))`; `count: TriggeringAmount` |
| "Exile cards from the top of your library until you exile a [card]" | `ExileUntil(until: [...], slot: "it", all: "rest")` |
| "Reveal cards from the top of your library until you reveal a [card]" | `Reveal(what: TopUntil(what: [...]))` |
| "You may collect evidence 6" as a cost; "if evidence was collected" | `OptionalCost(name: "evidence", cost: [CollectEvidence(N(6))])`; `Paid("evidence")` |
| "Any number of [these] with total power 3 or greater" in a cost | `total: (Power, N(3))` in what a cost picks |
| "Forage or pay {B}" as a cost | `OneOf([[Forage], [Mana("{B}")]])` |
| "Each player votes for time or knowledge" | `Vote(Words(["time", "knowledge"]))`, then `Stored("time")` or `Slot("time")` |
| "Each player votes for a creature" | `Vote(Objects(what: [Type(Creature)], slot: "most"))`, with `up_to: true` for "up to one creature" |
| "Target opponent faces a villainous choice" | `VillainousChoice(who: Target(0), slot: "they", options: [[...], [...]])` |
| "Airbend target creature"; "earthbend 2" | `Act(act: Airbend, what: Target(0))`; a target land you control and `Act(act: Earthbend, what: Target(0), count: N(2))` |
| "Its owner may cast it for {2} rather than its mana cost" | `Lasting(..., does: [Gain([MayCastFrom(zones: [Exile], paying: [Mana("{2}")])])], until: Forever)` |
| "Return it to the battlefield with a +1/+1 counter on it" | `Move(..., to: Battlefield, counters: [("+1/+1", N(1))])` |
| "Put it into its owner's library third from the top" (401.7) | `Move(..., to: Library, nth: 3)` |
| "Create a Tarmogoyf token" (111.11) | `Create(token: OfCard("Tarmogoyf"))` |
| "With a name originally printed in the Homelands expansion" (206.3) | the filter `FirstPrintedIn(Homelands)`; also `ArabianNights`, `Antiquities` |
| "Players can't play lands with ..." | `Cant(what: PlayLandsLike([...]))` |
| "As this Aura is turned face up, you may attach it to a creature" (303.4k) | `Replace(would: TurnFaceUp(), does: [Also([Choose(from: [Type(Creature), HostFor(This)], min: N(0), slot: "it"), Attach(to: Slot("it"))])])` |
| "As this permanent transforms into [this], attach it to a player" (701.27i) | the same with `would: Transform(what: [This])` and `from: [Player, HostFor(This)]`, on the face it transforms into |
| "Attach them to another creature" | `Choose(from: [Type(Creature), HostForAll(Slot("all"))], slot: "host")`: one that can have all of them |
| "It blocks an attacking creature of your choice" | `Choose(from: [Type(Creature), AttackingSideOf(Target(0))], slot: "whom")`, then `Join(.., combat: Blocking(what: Slot("whom")))` |
| "As this is turned face up, you may choose another creature. If you do, until this is turned face down, it becomes a copy of it" | `Replace(would: TurnFaceUp(), does: [First([Choose(from: [Type(Creature), Other], min: N(0), slot: "it"), Change([CopyOf(of: Slot("it"), until: While(Not(Is(This, [FaceDown]))))])])])` |
| "[It] gains protection from the chosen player" (702.16k) | `Note(what: Linked("foe"), slot: "foe")`, then `Gain([Named(word: Protection, what: [BelongsTo(Slot("foe"))])])`: the ability is given with who that is |
| "All damage already dealt to it is healed" | `Heal(Target(0))` |
| "Double target creature's power and toughness" | `Lasting(what: Target(0), does: [Multiply(power: 2, toughness: 2)])` |
| "Double target player's life total" | `SetLife(who: Target(0), to: Times(2, Life(Target(0))))` |
| "Double the number of each kind of counter on [that]" | `DoubleCounters(on: Target(0))` |
| "Exchange target opponent's life total with this creature's toughness" | `ExchangeNumbers(Life(Target(0)), Toughness(This))` |
| "Exchange your hand and graveyard" | `ExchangeCards(what, from, with, in_zone)` |
| "Target creature you control fights target creature you don't control" | `Fight(Target(0), Target(1))` |
| "Goad target creature" | `Lasting(what: Target(0), does: [Goaded], until: NextTurn(You))` |
| "You may behold a Dragon" as a cost | `OptionalCost(name: "behold", cost: [Behold(what: [Subtype("Dragon")])])` |
| "Discards two cards at random"; "that player discards that card" | `Discard(..., random: true)`; `Discard(..., these: Slot("it"))` |
| "If an opponent would mill" or "search a library" | `Replace(would: Mill(who: Opponents), ...)`, `Search(who: Opponents)` |
| "that many [these] tokens are created instead" | `Replace(would: CreateTokens(who: You, types: [Creature]), does: [Tokens(...)])` |
| "Support 2" on a creature | targets `[Type(Creature), Other]`, up to 2, and `PutCounters(on: Target(0))` |
| "As long as it's monstrous"; "suspected creature" | `Is(This, [Designated(Monstrous)])`; `Designated(Suspected)` |
| "It's no longer suspected" | `NoLonger(what: Target(0), is: Suspected)` |
| "You may exert this creature as it attacks. When you do, ..." | `MayAsAttacks(cost: [Exert], body: ...)` |
| "Blight 2 or pay {1}" as a cost | `OneOf([[Blight(count: N(2))], [Mana("{1}")]])` |
| "Whenever this Equipment becomes unattached" | `Triggered(when: Unattached(what: [This]), ...)` |

## Filters, references, values, conditions

- A **filter** list is a description: `[Type(Creature), ControlledBy(You)]` is "creature
  you control". All of them must hold; use `OneOf` and `Not` for the rest. It is about
  the battlefield unless it says `In(zone)`; for spells write `In(Stack), Spell`.
- A **reference** (`Ref`) is a set of particular objects or players: `This`, `You`,
  `Target(0)`, `Controller(Target(0))`, `All(filters)`, `Host(This)` ("enchanted
  creature"), `Triggering`. `Among(ref)` makes a filter of one.
- A **value** is a number: `N(2)`, `X`, `Count(All(filters))`, `Power(This)`.
- A **condition** is a question: `Exists(filters)`, `Is(ref, filters)`, `Compare`.

"You" is whoever controls the ability, as in the rules.

## Continuous effects

`Static(what, does)` lasts as long as the object has the ability, and applies to whatever
matches at any moment. `what` is the object itself if it is left out.

```ron
(name: "Honor of the Pure", mana_cost: "{1}{W}", types: [Enchantment], abilities: [
    Static(
        what: [Type(Creature), Color(White), ControlledBy(You)],
        does: [Boost(power: N(1), toughness: N(1))],
    ),
])
```

A spell or ability does the same with the effect `Lasting(what, does, until)`. It is
settled then which objects that is about (611.2c). `until` is the end of the turn if it
is left out; text that names no duration needs `until: Forever`.

```ron
(name: "Master Thief", mana_cost: "{2}{U}{U}", types: [Creature], subtypes: ["Human", "Rogue"],
 power: 2, toughness: 2, abilities: [
    Triggered(
        when: Moves(what: [This], to: Battlefield),
        body: (targets: [(what: [Type(Artifact)])], effects: [Lasting(
            what: Target(0),
            does: [Control(You)],
            until: While(Exists([This, ControlledBy(You)])),
        )]),
    ),
])
```

What it `does` is a list. Never split one effect into several abilities: the parts share
what they apply to, even over several layers (613.6). The engine puts each part in its
layer, so the order in the list doesn't matter for that.

| Text | `Modify` |
|---|---|
| "gains control of" | `Control(You)`; "their owners control them" is `Control(Owner(Slot("it")))` |
| "gets +2/+2" | `Boost(power: N(2), toughness: N(2))` |
| "has base power and toughness 1/1" | `Base(power: N(1), toughness: N(1))` |
| "is 4/4 and has ..." as a definition of `*/*` | `Defines([Base(...)])` |
| "has/gains flying" | `Gain([Keyword(Flying)])`; any ability can be there |
| "loses all abilities", "loses flying" | `LoseAbilities`, `Lose([Flying])` |
| "can't have or gain flying" | `CantHave([Flying])` |
| "is a Mountain" | `Subtypes(types: ["Mountain"])` |
| "is a Zombie in addition to its other types" | `Subtypes(types: ["Zombie"], keep: true)` |
| "becomes a 3/3 creature that's still a land" | `CardTypes(types: [Creature], keep: true), Base(...)` |
| "becomes an artifact creature" | also `keep: true` (205.1b) |
| "is every creature type" | `EverySubtype(Creature)` |
| "is black", "is colorless" | `Colors(colors: [Black])`, `Colors(colors: [])` |
| "switch its power and toughness" | `Switch` |
| "Replace all instances of one color word with another" | the effect `ChangeText` |

A subtype has no effect on something without a matching card type, so an effect that makes
a creature must say so with `CardTypes` as well.

```ron
(name: "Humility", mana_cost: "{2}{W}{W}", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [LoseAbilities, Base(power: N(1), toughness: N(1))]),
])
```

```ron
(name: "Tarmogoyf", mana_cost: "{1}{G}", types: [Creature], subtypes: ["Lhurgoyf"], power: 0, toughness: 1, abilities: [
    Defines([Base(
        power: TypesAmong(All([In(Graveyard)])),
        toughness: Sum([TypesAmong(All([In(Graveyard)])), N(1)]),
    )]),
])
```

Rules that change for a time, such as "creatures can't block this turn", are abilities in
`Rules`; "the next spell you cast this turn" is `NextSpell`. Copying is `BecomeCopy`, with the
list `Except` for what comes after "except" (707.9).

## Replacement and prevention effects

`Replace` says what `would` happen, optionally `only_if` something, and what it `does` to
that event:

| Oracle text | `would` | `does` |
|---|---|---|
| "If a creature would die, exile it instead" | `Move(from: Battlefield, to: Graveyard)` | `[To(zone: Exile)]` |
| "It deals double that damage instead" | `Damage(..)` | `[Amount(Times(2, TriggeringAmount))]` |
| "Prevent that damage" | `Damage(..)` | `[Prevent(None)]` |
| "Prevent 1 of that damage" | `Damage(..)` | `[Prevent(N(1))]` |
| "If this creature would be dealt damage, prevent that damage and remove a +1/+1 counter from it" | `Damage(to: [This], whole: true)` | `[Prevent(None), Also([RemoveCounters(..)])]` |
| "That damage is dealt to you instead" | `Damage(..)` | `[Redirect(You)]` |
| "If you would draw a card, (something) instead" | `Draw(who: You)` | `[Do([..])]` |
| "You skip that draw instead" | `Draw(who: You)` | `[Do([])]` |
| "Skip your draw step" | `Step(step: Draw, whose: You)` | `[Do([])]` |
| "You skip your next turn" | `Turn(who: You)`, with `next: Time` | `[Do([])]` |
| "If you would draw two or more cards, (something) instead" | `DrawCards(who: You, at_least: 2)` | `[Do([..])]` |
| "It produces twice as much of that mana instead" | `Mana(who: You)` | `[ManaTimes(2)]` |
| "It produces {B} instead of any other type and amount" | `Mana(from: [Type(Land)])` | `[ManaOf(of: These([Black]), count: N(1))]` |
| "If you would create one or more tokens, instead create those tokens plus that many Squirrels" | `CreateTokens(who: You)` | `[AndTokens(count: TriggeringAmount, token: New(..))]` |
| "If you would create a Clue, Food, or Treasure token, instead create one of each" | `CreateTokens(who: You, subtypes: ["Clue", "Food", "Treasure"])` | `[OneTokenOfEach([Clue, Food, Treasure])]` |
| "If a player would begin an extra turn, that player skips that turn instead" | `Turn(who: Players, extra: true)` | `[Do([])]` |
| "Lands you control enter untapped" | `Enter(what: [Type(Land), ControlledBy(You)])` | `[Untapped]`, whether something else says that they enter tapped or not |
| "If an opponent would put one or more counters on a permanent or player, they put half that many instead" | `PutCounters(on: [], by: Opponents)` | `[Amount(Half(of: TriggeringAmount))]` |
| "Each other creature you control enters as a Mutant in addition to its other types" (another permanent says it, so it isn't copied) | `Enter(what: [Type(Creature), Other, ControlledBy(You)])` | `[Gains([Subtypes(types: ["Mutant"], keep: true)])]` |
| "If you would create one or more tokens, instead create that many tokens that are copies of this" | `CreateTokens(who: You)` | `[TokensLike(CopyOf(of: This))]` |
| "It enters tapped and attacking instead" | `Enter(what: ..)` | `[Tapped, Joins(Attacking())]` |
| "Regenerate it" | `Destroy(..)` | `[Regenerate]` |

`Do` replaces the event. `Also` adds effects directly after it; there, the damage that was
prevented is `Stored("prevented")`. In `only_if` and `does`, `Triggering`, `TriggeringPlayer`,
`TriggeringOther`, and `TriggeringAmount` are about the event, as for triggered abilities: for
damage they are its source, the player and the player or permanent it would be dealt to, and
how much it is. `may: true` is "you may", and `anywhere: true` makes an ability work in every
zone ("from anywhere").

`DrawCards` is about how many cards one instruction draws and comes before `Draw`, which is
about each card. "Damage that would reduce your life total to less than 1" compares with
`LifeOtherwise`, the life total after everything else that happens at the same time.

`Draw(who: You, slot: "drawn")` stores the cards that were drawn, for "draw a card and reveal
it": what is drawn instead of them isn't stored. "If that mana is spent on a creature spell, it
gains haste" is `when_spent` in `AddManaOf` with `at_once: true`; without that it is the
triggered ability "when that mana is spent".

A spell or ability that makes such an effect puts the ability in `Rules`. `next: Time` is "the
next time", `next: Damage(N(3))` "the next 3 damage"; `each` makes a separate shield for each
of several objects.

```ron
(name: "Swans of Bryn Argoll", mana_cost: "{2}{W/U}{W/U}", types: [Creature],
 subtypes: ["Bird", "Spirit"], power: 4, toughness: 3, abilities: [
    Keyword(Flying),
    Replace(would: Damage(to: [This]), does: [
        Prevent(None),
        Also([Draw(who: Controller(Triggering), count: Stored("prevented"))]),
    ]),
])
```

```ron
(name: "Mending Hands", mana_cost: "{W}", types: [Instant], abilities: [
    Spell(targets: [(what: [AnyTarget])], effects: [Rules(rules: [Replace(
        would: Damage(to: [Among(Target(0))]),
        next: Damage(N(4)),
        does: [Prevent(None)],
    )])]),
])
```

### Entering the battlefield

`Enter()` is about this permanent itself, and `Enter(what: [..])` about others; `TurnFaceUp()`
is "as this is turned face up". What they match is the permanent as it would be. A triggered
"when this enters" isn't one of these: that is `Moves(what: [This], to: Battlefield)`.

| Oracle text | `does` |
|---|---|
| "enters tapped" | `[Tapped]` |
| "enters with two charge counters on it" | `[Counters(kind: "charge", count: N(2))]` |
| "enters as a copy of" | `[CopyOf(of: .., except: [..])]` |
| "enter under your control instead" | `[Under(You)]` |
| "enters as a 2/2 with flying" | `[Being([Base(..), Gain([..])])]` |
| "as this enters, ..." | `[First([..effects..])]` |

`First` carries out effects before it enters. Among them, `Change([..])` does any of the above
depending on what was chosen or paid. For "choose a color as this enters", use `ChooseWord` and
then `Link`; the other abilities say `Chosen("color")`, `ChosenColor`, or `ChosenType`.
"Choose a nonland card name" is `ChooseWord(from: CardNames([Not(Type(Land))]), slot: "name")`, and
what has that name is `Chosen("name")` too. Anchor
words and other words without a meaning are `ChooseWord(from: Named([..]))` and the condition
`Chose("slot", "word")`.

```ron
(name: "Watery Grave", types: [Land], subtypes: ["Island", "Swamp"], abilities: [
    Replace(would: Enter(), does: [First([
        MayPay(cost: [Life(N(2))], or_else: [Change([Tapped])]),
    ])]),
])
```

```ron
(name: "Clone", mana_cost: "{3}{U}", types: [Creature], subtypes: ["Shapeshifter"],
 power: 0, toughness: 0, abilities: [
    Replace(would: Enter(), does: [First([
        Choose(from: [Type(Creature)], min: N(0), slot: "it"),
        Change([CopyOf(of: Slot("it"))]),
    ])]),
])
```

"Lands can't enter the battlefield" is `Cant(what: Enter(what: [Type(Land)]))`.

`whole: true` is for "if damage would be dealt to ...": all the damage dealt to it at the same
time counts once. Leave it out for "if a source would deal damage ...", which is about each source.

What replaces part of the same spell's effect ("deals 4 damage instead if ...", 614.15) isn't a
`Replace`: write it as an `If` or as a value in that spell. "If that spell is countered this
way, exile it instead of putting it into its owner's graveyard" is
`CounterTo(what: Target(0), to: Exile)`.

## Face down

`Morph(cost)` covers casting face down and turning up. An effect that puts cards onto the
battlefield face down has `face_down`, with `manifest: true` for "manifest", `cloak: true` for "cloak", or `being`
if it says what the card is.

```ron
(name: "Exalted Angel", mana_cost: "{4}{W}{W}", types: [Creature], subtypes: ["Angel"],
 power: 4, toughness: 5, abilities: [
    Keyword(Flying),
    Triggered(when: Damage(source: [This]), together: true, body: (effects: [
        GainLife(who: You, amount: TriggeringAmount),
    ])),
    Morph(cost: [Mana("{2}{W}{W}")]),
])
```
