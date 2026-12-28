# Reference of the card format

Written by `rules/gen_reference.py` from the types in `crates/engine/src`; don't edit it.
[`CARD_FORMAT.md`](CARD_FORMAT.md) says how to choose among these.

How to read it: `Name(A, B)` and `Name(a: A, b: B)` are written just like that, with values of the
types `A` and `B`. A part with `?` can be left out. `[A]` is a list, `A or None` is `Some(..)` or
`None`. Numbers in brackets are the rules that something is about.

## Written as text or lists

| | |
|---|---|
| `ManaCost` | text: `"{2}{W/U}{X}"`; `"{0}"` is a cost of zero |
| `Subtype` | text: `"Elf"`, `"Power-Plant"`; only those of CR 205.3 |
| `CounterKind` | text: `"+1/+1"`, `"loyalty"`, `"flying"` |
| `ColorSet` | a list of `Color` |
| `CardTypes` | a list of `CardType` |
| `Supertypes` | a list of `Supertype` |
| `Slot` | text: a name that you choose for something remembered during a body |
| `Effects` | a list of `Effect` |
| `ObjId` | an object in a game: never on a card, only the engine writes it |

## CardDef

One card as printed. Fields that are absent on the card are left out.

| | |
|---|---|
| `name: text` |  |
| `mana_cost?: ManaCost or None` | Absent means "no mana cost", which is unpayable. [CR 118.6, 202.1b] |
| `color_indicator?: ColorSet or None` |  |
| `supertypes?: Supertypes` |  |
| `types: CardTypes` |  |
| `subtypes?: [Subtype]` |  |
| `abilities?: [Ability]` |  |
| `power?: number or None` |  |
| `toughness?: number or None` |  |
| `loyalty?: number or None` | [CR 306.5a, 209.1] |
| `defense?: number or None` | [CR 310.4a, 210.1] |
| `other?: Other or None` | What else is printed on it, if it is more than one ordinary face. |
| `same_as?: text or None` | The name of the original printing, if this one's name is interchangeable with that. [CR 201.3, 201.3c] |
| `lights?: [[number]]` | The numbers that are lit up on an Attraction card. Cards with the same name can have different ones: this lists what there is, and the card has the first of them. [CR 718.1] |
| `circles?: number` | How many colors are to be circled on it as a deck is made. [CR 207.5] |
| `circled?: [Color]` | Those that have been, for a card in a deck: "Cryptic Spires (W U)". [CR 207.5] |
| `hand_modifier?: number` | Of a vanguard. [CR 211.1] |
| `life_modifier?: number` | [CR 212.1] |

See [Ability](#ability), [Color](#color), [Other](#other).

## Color

The five colors, in WUBRG order. [CR 105.1]

One of `White`, `Blue`, `Black`, `Red`, `Green`.

## Supertype

[CR 205.4a]

One of `Basic`, `Legendary`, `Ongoing`, `Snow`, `World`.

## CardType

[CR 205.2a, 300.1]

One of `Artifact`, `Battle`, `Conspiracy`, `Creature`, `Dungeon`, `Enchantment`, `Instant`, `Kindred`, `Land`, `Phenomenon`, `Plane`, `Planeswalker`, `Scheme`, `Sorcery`, `Vanguard`.

## Ability

The general categories of abilities. [CR 113.3]

| | |
|---|---|
| `Spell(Body)` | What an instant or sorcery does when it resolves. [CR 113.3a] |
| `IsCopy(what: Ref, slot: Slot)` | "[what] is a copy of the chosen creature", as that was when it was chosen: `slot` is linked to this by `Effect::RememberCopy` and `Link`. [CR 707.2c, 613.2a] |
| `Static(Static)` | A continuous effect on objects. [CR 604.2, 611.3] |
| `Defines([Modify])` | A characteristic-defining ability: "[This]'s power is equal to". It works in every zone. [CR 604.3] |
| `Enchant([Filter])` | "Enchant [what]", for an Aura. With several, all of them count. [CR 303.4, 702.5a, 702.5c] |
| `EnchantAsCast([Filter])` | "You can't choose [something that isn't what] as this spell's target as you cast it", for an Aura. It matters neither as it resolves nor when its target is changed. [CR 303.4a, 601.2c] |
| `LethalByPower([Filter])` | "Lethal damage dealt to [what] is determined by their power rather than their toughness": at least 1. [CR 120.4a, 510.1c, 704.5g] |
| `PayInstead(exile?: true or false, what: [Filter], colored?: true or false, slot?: Slot or None)` | "For each generic mana in this spell's total cost, you may [tap one of these] rather than pay that mana." Applies once the total cost is known. [CR 702.51b, 702.126b, 702.66b]<br>`exile`: Exile them rather than tap them.<br>`colored`: For each colored mana one of that color as well.<br>`slot`: Those used are stored in this slot of the spell. [CR 702.51c] |
| `AdditionalCost([Cost])` | "As an additional cost to cast this spell, ..." [CR 118.8, 202.4] |
| `OptionalCost(name: Slot, cost: [Cost], repeat?: true or false)` | "You may pay [cost] as you cast this spell"; whether that was done is asked with `Condition::Paid(name)`. [CR 118.8b]<br>`repeat`: It may be paid any number of times. |
| `Splice(onto: [Filter], cost: [Cost])` | "Splice onto [onto] [cost]": it may be revealed from the hand to add its text to a spell like this. It can't have modes. [CR 702.47a] |
| `AllModes(name: Slot)` | "You may choose all modes of this spell instead of just the number specified." Whether that was done is asked with `Condition::Paid(name)`. [CR 702.42a] |
| `AlternativeCost(cost: [Cost], name?: Slot or None, only_if?: Condition or None, transformed?: true or false, only_from?: [Filter])` | "[If only_if,] you may [cost] rather than pay this spell's mana cost." An empty cost is "without paying its mana cost". [CR 118.9]<br>`name`: Whether it was paid is asked with `Condition::Paid(name)`.<br>`transformed`: "You may cast this card converted": with its back face up, and only for this. [CR 702.162a, 712.8a]<br>`only_from`: "Spend only mana produced by [Treasures] to cast it this way." It needs a `name`. [CR 106.3, 106.6] |
| `AnyTime(only_if: Condition, get: Designation)` | "Any time [only_if] and you don't have [this], you get it for the rest of the game." [CR 702.131b, 702.195a] |
| `OnlyByType` | "You can't enter this dungeon unless you 'venture into [its type]'." |
| `Given` | Only in the definition of a keyword: what the card says after it. |
| `Below` | Only in the definition of a keyword: all abilities printed below it. |
| `Morph(cost: [Cost], mega?: true or false, disguise?: true or false)` | "Morph [cost]", or if `mega`, "megamorph [cost]": you may cast this card face down as a 2/2 creature for {3}, and turn it face up for its morph cost. If `disguise`, "disguise [cost]": the same, but it has ward {2} face down. [CR 702.37a, 702.37b, 702.168a] |
| `CostChange(CostChange)` | "[Those] cost {1} less to cast." [CR 601.2f] |
| `Cant(what: Cant, only_if?: Condition or None, unless_paid?: [Cost] or None, paid_by?: Ref or None, zone?: Zone)` | "[If only_if,] [something] can't [happen]." It says nothing about gaining and losing abilities. [CR 101.2, 101.2a, 614.17]<br>`unless_paid`: "Any player may pay [cost] for that player to ignore this effect until end of turn." [CR 116.2d]<br>`paid_by`: "That creature's controller may": only they.<br>`zone`: `Stack` if it only works while this is a spell. [CR 702.61a] |
| `Replace(Replace)` | "If [something] would [happen], [something else] instead", "prevent all damage that would be dealt to". [CR 614.1, 615.1] |
| `Must(what: Must, only_if?: Condition or None)` | "[Something] attacks or blocks if able [if only_if]." [CR 508.1d, 509.1c] |
| `AttackCost(what?: [Filter], whom?: Ref or None, cost: [Cost], times?: Value, only_if?: Condition or None)` | "[what] can't attack [whom] unless their controller pays [cost] [for each of `times`]." [CR 508.1d, 508.1h] |
| `MayAsAttacks(cost: [Cost], only_if?: Condition or None, body?: Body)` | "You may [cost] as [this] attacks. When you do, [body]", such as "you may exert this creature as it attacks". [CR 508.1g, 603.11, 607.2h, 701.43d] |
| `MayRevealAsDrawn(Body)` | "You may reveal this card from your hand as you draw it if it's the first card you've drawn this turn. When you reveal this card this way, [body]". [CR 121.9, 702.94a] |
| `RevealsFirstDrawn(what?: [Filter], body?: Body, may?: true or false)` | "Reveal the first card you draw each turn. Whenever you reveal a [what] card this way, [body]". That card is `Triggering`. [CR 603.11, 607.2h]<br>`may`: "You may reveal the first card you draw each turn as you draw it." |
| `RevealsDrawn(Ref)` | "[who] reveals each card they draw." [CR 121.9, 701.20a] |
| `DrawsFromBottom` | "You draw cards from the bottom of your library rather than the top." [CR 121.1] |
| `AfterRoll(cost: [Cost], reroll?: true or false, once?: true or false)` | "After you roll a die, you may [cost]. If you do, increase or decrease the result by 1", or reroll it, and others with it. [CR 706.2, 706.2a, 706.2b]<br>`once`: "Only once each turn". |
| `ExchangesRoll(sides: number)` | "If you would roll one or more [six]-sided dice, instead roll them and you may exchange one result with this creature's base power or base toughness." [CR 706.2, 701.12g] |
| `ExtraPlanarDie` | "If you would roll one or more planar dice, instead roll that many planar dice plus one and ignore one." [CR 901.3a, 706.6] |
| `AttacksUntapped(what: [Filter], only_if?: Condition or None)` | "Attacking doesn't cause [what] to tap [if ...]." [CR 508.1f] |
| `BlockCost(what?: [Filter], whom?: [Filter], cost: [Cost], times?: Value, only_if?: Condition or None)` | "[what] can't block [whom] unless their controller pays [cost]." [CR 509.1c, 509.1d] |
| `MoreBlocks(what: [Filter], n?: number or None, times?: Value)` | "[what] can block an additional [n] creatures", or any number of them if there is no `n`. [CR 509.1a]<br>`times`: "For each ...". |
| `AttackAsThough(what: [Filter], lacks: Keyword, whom?: Ref or None)` | "[what] can attack as though they didn't have defender." [CR 609.4]<br>`whom`: "Can attack [these players]". |
| `BlockAsThough(what?: [Filter], whom: [Filter], attackers?: true or false, keyword: Keyword, has: true or false, land?: [Filter])` | "[what] can block [whom] as though [they] had [keyword]". [CR 609.4]<br>`what`: Any, if it names none.<br>`attackers`: Whether that is about the attackers and not the blockers.<br>`has`: False for "didn't have".<br>`land`: Which landwalk it is about, if the keyword is `Landwalk` and it isn't any: "islandwalk" is `[Subtype("Island")]`. [CR 702.14a] |
| `BlockTapped([Filter])` | "Tapped [creatures] can block as though they were untapped." [CR 509.1a, 609.4] |
| `AssignsForAttackers` | "Rather than the attacking player, you assign the combat damage of each creature attacking you", divided among the creatures blocking it as you like. [CR 510.1c] |
| `DamageAsThough(by?: [Filter], has: Keyword, to?: [Filter], only_if?: Condition or None)` | "Damage [by these sources] is dealt as though its source had [has]". [CR 609.4]<br>`to`: "To you": to anything, if there is nothing here. |
| `TargetAsThough(what: [Filter], lacks: Keyword, by?: Ref)` | "[what] with [lacks] can be the targets of spells and abilities you control as though they didn't have [lacks]", hexproof or shroud. [CR 609.4, 702.11e]<br>`by`: Whose spells and abilities, if not only yours. |
| `PlayersHave(who?: Ref, have: [Ability], only_if?: Condition or None)` | "[who] has [these abilities]", such as "you have hexproof". `This` in them is that player. [CR 702.11c, 702.16b, 702.18a] |
| `KeepsLoyalty(what: [Filter], only_if?: Condition or None)` | "If damage dealt to [what] would result in all loyalty counters on it being removed, instead all but one of those counters are removed." [CR 120.3c, 614.1a] |
| `AssignsAsUnblocked([Filter])` | "You may have [what] assign its combat damage as though it weren't blocked." [CR 510.1c] |
| `AssignsElsewhere(what: [Filter], divided?: true or false)` | "You may have [what] assign its combat damage to a creature defending player controls", if it is unblocked. If it is `divided`, "divided as you choose among defending player and/or any number of creatures they control", blocked or not. [CR 510.1c] |
| `ColorlessSources([Filter])` | "[what] are colorless sources of damage." Their color stays what it is for everything else. [CR 609.7] |
| `UntapsOneOf(types: [CardType], only_if?: Condition or None)` | "Each player chooses one of these types during their untap step. That player can untap only permanents of the chosen type this step." [CR 502.3] |
| `UsesToughness(what: [Filter], to: [PowerUse])` | "[what] assigns combat damage equal to its toughness rather than its power", and "stations permanents using its toughness rather than its power". [CR 510.1a, 702.184c] |
| `AssignsNegative([Filter])` | "If its power is negative, [what] assigns combat damage as though its power were positive." [CR 510.1a, 609.4] |
| `KeepsCounters` | "Counters remain on [this] as it moves to any zone other than a player's hand or library." [CR 122.2] |
| `NotesExiled` | "Note the mana value of each card as it's put into exile", while this is on the battlefield. `Value::GreatestNoted` is the greatest one of this turn. [CR 202.3, 406.3a, 607.2d] |
| `CountsAs(text)` | "If this card is in a graveyard, effects from spells named [name] count it as a card named [name]." `Filter::Named` in the text of such a spell finds it. |
| `StrongerFor(what?: [Filter], to: [PowerUse], by: Value)` | "[what] crews Vehicles as though its power were 2 greater." [CR 609.4, 702.122a] |
| `AsThoughHaste(what?: [Filter], to: [HasteUse], whom?: Ref or None)` | "You may activate abilities of [what] as though those creatures had haste", and "[what] can attack as though it had haste". [CR 302.6, 609.4]<br>`whom`: "Can attack your opponents and planeswalkers they control": only these, as in `AttackAsThough`. |
| `AlsoUntaps([Filter])` | "Untap [what] during each other player's untap step." [CR 502.3] |
| `ReturnsAsUntaps([Filter])` | "During your untap step, as you untap your permanents, return [what] to its owner's hand", whether or not it can untap. [CR 502.3] |
| `AlsoDraws(in_step_of: Ref)` | "You draw a card during each [opponent]'s draw step": as that player does, without a trigger. [CR 504.1] |
| `Landwalk([Filter])` | "[Type]walk": it can't be blocked as long as the defending player controls a land like this. [CR 702.14a, 702.14c] |
| `TriggersAgain(when?: When or None, of: [Filter])` | "If [when] causes a triggered ability of [of] to trigger, that ability triggers an additional time." Any cause will do if `when` is absent. [CR 603.2d] |
| `HandSize(who: Ref, to: HandSize)` | "[who] has no maximum hand size", or one that is larger, smaller, or some number. [CR 402.2] |
| `MayStayTapped([Filter])` | "You may choose not to untap [what] during your untap step." [CR 502.3] |
| `MoreLands(number)` | "You may play an additional land on each of your turns." [CR 305.2] |
| `LoyaltyTwice([Filter])` | "You may activate the loyalty abilities of [what] twice each turn rather than only once." [CR 606.3] |
| `LoyaltyMore(what: [Filter], n: number)` | "You may activate [its] loyalty abilities [n] more times this turn". [CR 606.3] |
| `MoreActivations(what: [Filter], word: Keyword, n?: number)` | "Creatures you control can boast twice during each of your turns rather than once": you can activate abilities of `what` with this word [n] more times each turn. [CR 602.5b] |
| `MoreCopies` | "If you would copy a spell one or more times, instead copy it that many times plus an additional time. You may choose new targets for the additional copy." [CR 707.10, 614.1a] |
| `MayPayToActivate(of: Affected, cost: [Cost], only_if?: Condition or None)` | "You may pay [cost] rather than pay the equip cost of [an ability you activate]". What else belongs to cycling, that the card is discarded, stays. "The first equip ability you activate each turn" is asked in `only_if`. [CR 118.9, 602.2b] |
| `ManaBurns(Ref)` | "A player losing unspent mana causes that player to lose that much life." Said by several permanents, it is the same rule. [CR 106.4, 500.5] |
| `KeepsMana(who: Ref, kinds?: [ManaType], becomes?: ManaType or None)` | "You don't lose unspent [green] mana as steps and phases end", or with `becomes`, "if you would lose unspent mana, that mana becomes colorless instead". [CR 106.4, 500.5]<br>`kinds`: Any, if it names none. |
| `MayPayFor(who: Ref, what?: [Filter], from?: [Zone], cost: [Cost], once?: true or false, any_turn?: true or false, name?: Slot or None)` | "[who] may pay [cost] rather than pay the mana cost for [what] spells they cast [from there]". Without paying is `[]`. `This` in the cost is the spell. [CR 118.9]<br>`once`: "Once during each of your turns, you may", used up by a spell cast for this cost.<br>`any_turn`: Together with `once`: "once each turn", whoever's it is.<br>`name`: What paying it is called: "if you cast a spell this way, you may cast it as though it had flash" is `AsThoughFlash` of `Spells(paid: ..)`. |
| `LoyaltyAsInstant([Filter])` | "You may activate loyalty abilities of [what] on any player's turn any time you could cast an instant", still only once each turn. [CR 606.3] |
| `MoreVotes(may?: true or false)` | "While voting, you get an additional vote", or "you may vote an additional time". [CR 701.38d] |
| `ChoosesVotes` | "You choose how each player votes." Whether somebody votes an additional time is still up to them. Of several of these, the one from the latest effect counts. [CR 701.38a, 613.7] |
| `AnyMana(of?: Affected or None, colors_only?: true or false, spent?: [ManaType], like?: [ManaType], others_colorless?: true or false)` | "You may spend mana as though it were mana of any color to [of]", or of any type unless `colors_only`. For anything if `of` is absent. [CR 609.4b]<br>`spent`: "You may spend white mana as though": only mana of these types.<br>`like`: "As though it were red mana": of these types.<br>`others_colorless`: "You may spend other mana only as though it were colorless mana." |
| `CommanderTax([Cost])` | "Rather than pay {2} for each previous time you've cast this spell from the command zone this game, pay [cost] that many times." [CR 903.8] |
| `MayPayEcho(of: [Filter], cost: [Cost])` | "You may pay [cost] rather than pay the echo cost for [of]." [CR 702.30a] |
| `LifeFor([Color])` | "For each {B} in a cost, you may pay 2 life rather than pay that mana." [CR 118.9] |
| `MayPlayFrom(from: Zone, or_from?: Zone or None, what: [Filter], who?: Ref, whose?: Ref, word?: Keyword or None, any_mana?: true or false, colors_only?: true or false, snow_as_any?: true or false, once?: true or false, any_turn?: true or false, paying?: [Cost] or None, plus?: [Cost], gains?: [Modify])` | "You may play lands from your graveyard", "You may cast creature spells from the top of your library": cards like this from this zone of yours. From a library, that is only the top card. [CR 601.3]<br>`or_from`: "From outside the game or from your graveyard": also from there.<br>`who`: "Each player may play lands and cast spells from among those cards": each of these, who is `You` in `what`. [CR 601.3]<br>`whose`: "From any graveyard": whose cards. Theirs can be cast for their usual costs only, not for what they say themselves of being cast from there. [CR 601.3]<br>`word`: "Using their [sneak] abilities": only for the alternative costs of this keyword.<br>`any_mana`: "And mana of any type can be spent to cast those spells." [CR 609.4b]<br>`colors_only`: Together with `any_mana`: "as though it were mana of any color".<br>`snow_as_any`: "And you may spend mana from snow sources as though it were mana of any color to cast those spells." [CR 609.4b, 107.4h]<br>`once`: "Once during each of your turns".<br>`any_turn`: "Once each turn", with `once`.<br>`paying`: "If you cast a spell this way, pay [cost] rather than pay its mana cost". `This` in it is the spell. Lands are played as always. [CR 118.9]<br>`plus`: "You may cast spells ... by [cost] in addition to paying their other costs". Lands can't be played like this. [CR 118.8]<br>`gains`: "If you do, it gains [...]": the land, or the spell and the permanent it becomes. It lasts whatever happens to this. [CR 400.7b, 400.7i, 611.3d] |
| `AsThoughOwn(Zone)` | "You may play lands and cast spells from other players' [graveyards] as though those cards were in your [graveyard]": they still need something that says so there. [CR 609.4a] |
| `NotesAsCast(name: Slot, only_if: Condition)` | "If you controlled a [Dragon] as you cast this spell": whether that was so when it had been cast. It is asked with `Condition::SoAsCast(name)`, of the spell or of the permanent that it became. A copy wasn't cast. [CR 601.2i, 707.10] |
| `NotesNumber(name: Slot, number: Value)` | "Where X is the greatest power among creatures you controlled as you cast this spell": how much that was, for `Value::AsCast(name)`. 0 for a copy. [CR 601.2i, 707.10] |
| `AsCast(of: Affected, gain: [Modify], meanwhile?: true or false)` | "Elemental spells you cast from your hand gain [evoke {4}] as you cast them." They keep it whatever happens to this. [CR 610.5, 601.2a]<br>`meanwhile`: "[Spells] you cast *have* convoke": only as long as this ability works, so not any more if what has it is sacrificed for mana before the spell is paid for. [CR 611.3a, 601.2g] |
| `MayPlay(MayPlay)` | "You may play [these cards]", which something has exiled. [CR 601.3] |
| `ControlPlayers(who: Ref, searching?: true or false, only_if?: Condition or None)` | "You control [who]", as long as something is so, or only "while they're searching their libraries". [CR 724.2] |
| `ChoosesCombat(who?: Ref, attacks?: true or false, blocks?: true or false)` | "You choose which creatures attack", "you choose which creatures block this turn and how those creatures block": for each player. They still pay for it themselves. [CR 508.1, 509.1]<br>`who`: "The attacking player chooses". |
| `BlocksInPiles` | "Instead of declaring blockers, each defending player divides any number of creatures they control into a number of piles equal to the number of attacking creatures. Assign each pile to a different one of those at random. Each creature in a pile that can block that creature does so." [CR 509.1] |
| `XOnly(ManaType)` | "Spend only [black] mana on X", for this spell or the abilities of this. [CR 107.3a, 601.2h] |
| `XOnlyAmong([ManaType])` | "Spend only black and/or red mana on X": of any of these types. [CR 107.3a] |
| `XOneOfEach` | "Spend only colored mana on X. No more than one mana of each color may be spent this way." [CR 107.3a] |
| `OnlyManaFrom([Filter])` | "Spend only mana produced by [creatures] to cast this spell": what produced it is like this, or was when it was last there. [CR 106.3, 601.2h] |
| `CastWithoutMana` | "You can't spend mana to cast this spell." What pays for mana without being mana, such as convoke, still does. [CR 118.14, 601.2h] |
| `MaxCounters(kind: CounterKind, n: number)` | "[This] can't have more than N [kind] counters on it." [CR 122.4] |
| `MayCastFrom(zones: [Zone], play?: true or false, only_if?: Condition or None, paying?: [Cost] or None, plus?: [Cost], name?: Slot or None, transformed?: true or false, word?: Keyword or None)` | "You may cast this card from your graveyard [as long as ...]. Its owner may. [CR 113.6f, 604.6]<br>`play`: "You may play this card": it can be a land. [CR 701.18b]<br>`paying`: "By paying [cost] rather than its mana cost": only this way. [CR 118.9, 118.9a]<br>`plus`: "By [cost] in addition to paying its other costs". [CR 118.8]<br>`name`: Whether it was cast like this is asked with `Condition::Paid(name)`.<br>`transformed`: "You may cast this card transformed". [CR 702.146a, 712.8a]<br>`word`: "Using its [blitz] ability": only for the alternative costs of this keyword. |
| `CastWhileSearching` | "While you're searching your library, you may cast this card from your library." [CR 608.2g, 113.6e] |
| `MoreDevotion` | "Your devotion to each color and each combination of colors is increased by one." [CR 700.5a] |
| `Shows(what: Ref, to?: Ref)` | "Play with the top card of your library revealed", "your opponents play with their hands revealed", or `to: You` for "you may look at ... any time". [CR 401.5] |
| `OpeningHand(Body)` | "If this card is in your opening hand, you may ..." [CR 103.6, 113.6b] |
| `CouldMulligan(Body)` | "Any time you could mulligan and this card is in your hand, you may ..." [CR 103.5b] |
| `AsThoughUnused(word: Keyword, only_if?: Condition or None)` | "[As long as only_if,] you may activate [exhaust] abilities as though they haven't been activated." [CR 609.4, 702.177b] |
| `TapsForMana(what: [Filter], only?: [Spending])` | "You may tap [lands you don't control] for mana. Spend this mana only [so]": their mana abilities with {T} can be activated. [CR 106.12] |
| `Special(Special)` | "Any time you have priority, you may [pay cost and do this]", without using the stack. [CR 116.2] |
| `SpecialFrom(word: Keyword, zone: Zone, what: [Filter])` | "You may [plot] these cards from [the top of your library]", as though they were in your hand. [CR 702.170f] |
| `DeckRule(DeckRule)` | It changes the rules for making decks, and does nothing in a game. [CR 113.6n] |
| `BlankIsChaos` | "Each blank roll of the planar die is a {CHAOS} roll." [CR 901.3a] |
| `StartingPlayer` | "You are the starting player." [CR 103.1c] |
| `DeckWithout([Filter])` | "Your starting deck can't have [these]": while there are any in it, this can't be put into the command zone. [CR 905.4] |
| `StartingHand(number)` | "Your starting hand size is [five]." [CR 103.5] |
| `BeforeHand(Body)` | "Before drawing your opening hand, [do this]." [CR 103.5] |
| `ExtraHand(number)` | "Draw an additional hand of [seven] cards as the game begins. Before taking mulligans, shuffle all but one of your hands into your library." [CR 103.5] |
| `HiddenAgenda(double?: true or false)` | "Hidden agenda", or "double agenda". What is chosen is `Chosen("name")`, and for the second one `Chosen("other name")`. [CR 702.106] |
| `Companion(each?: [Filter], is?: [Filter], larger?: number, together?: [Together])` | "Companion — Each [each] card in your starting deck is [is]." [CR 702.139a]<br>`larger`: "At least [twenty] cards more than the minimum deck size". [CR 100.2a, 100.2b, 903.5a]<br>`together`: "Each [each] card has a different name", "shares a card type". |
| `SetsAside(what: [Filter], min?: number, max?: number or None)` | "Before you shuffle your deck to start the game, you may reveal this card from your deck and exile" so many of these "you drafted that aren't in your deck." [CR 607.2n]<br>`max`: Any number if it is `None`. |
| `CastOnlyIf(Condition)` | "Cast this spell only [if ...]." [CR 601.3] |
| `AsThoughFlash(AsThoughFlash)` | "[You] may cast [something] as though it had flash." [CR 601.3b] |
| `Activated(Activated)` |  |
| `Triggered(Triggered)` |  |
| `Keyword(Keyword)` | An ability named by a word. [CR 702.1] |
| `Named(Named)` | One with a cost, a number, or a quality: "cycling {2}". [CR 702.1a] |

See [Activated](#activated), [Affected](#affected), [AsThoughFlash](#asthoughflash), [Body](#body), [Cant](#cant), [CardType](#cardtype), [Color](#color), [Condition](#condition), [Cost](#cost), [CostChange](#costchange), [DeckRule](#deckrule), [Designation](#designation), [Filter](#filter), [HandSize](#handsize), [HasteUse](#hasteuse), [Keyword](#keyword), [ManaType](#manatype), [MayPlay](#mayplay), [Modify](#modify), [Must](#must), [Named](#named), [PowerUse](#poweruse), [Ref](#ref), [Replace](#replace), [Special](#special), [Spending](#spending), [Static](#static), [Together](#together), [Triggered](#triggered), [Value](#value), [When](#when), [Zone](#zone).

## Other

Another set of characteristics on the same card.

| | |
|---|---|
| `Back(CardDef)` | The back face of a nonmodal double-faced card. [CR 712.2] |
| `Modal(CardDef)` | The back face of a modal double-faced card. [CR 712.3] |
| `Adventure(CardDef)` | The Adventure of an adventurer card: subtype and all. [CR 716.2] |
| `Omen(CardDef)` | The Omen of an omen card. [CR 721.2] |
| `Prepare(CardDef)` | The prepare spell of a preparation card. [CR 723.2] |
| `Split(CardDef)` | The right half of a split card. The rest of the definition is the left half. [CR 709.1] |
| `Meld(with: text, into?: CardDef or None)` | One card of a meld pair, with the name of its counterpart. One of the two also says what they are together. [CR 713.1, 713.1a] |
| `Flip(CardDef)` | The bottom half of a flip card, without its color and mana cost. [CR 710.1b, 710.1c] |
| `Room(CardDef)` | The right half of a split card with a shared type line, such as a Room. [CR 709.5] |
| `Prototype(mana_cost: ManaCost, power: number, toughness: number)` | What a prototype card has instead if it is cast prototyped. [CR 719.2, 702.160a] |

See [CardDef](#carddef).

## Body

The part of a spell or ability that is announced and then carried out. `Target(n)` in the effects means the `n`th entry of `targets`.

| | |
|---|---|
| `cost?: [Cost]` | For a mode: "[cost] — [effects]", an additional cost if it is chosen. [CR 700.2h] |
| `paws?: number` | For a mode: how many pawprint symbols it has. [CR 107.18, 700.2i] |
| `targets?: [Target]` |  |
| `effects?: Effects` |  |
| `modes?: Modes or None` | "Choose one —". Each mode has its own targets and effects. [CR 700.2] |
| `uncounterable?: true or false` | "This ability can't be countered." It isn't part of the effect. [CR 603.1a] |
| `uncopiable?: true or false` | "This ability can't be copied." [CR 101.2, 707.10] |
| `always_resolves?: true or false` | "This ability still resolves if its target becomes illegal." [CR 101.1, 608.2b] |
| `first?: true or false` | "This effect always happens before any other spell abilities of the card." [CR 702.174j] |
| `opponent?: Slot or None` | "Of an opponent's choice", for a spell: its controller chooses an opponent, who is this slot, before the targets are chosen. For an ability it is `Activated::opponent`. |
| `given?: u64` | See `AbilityId::link`, for a spell ability that something gave the spell. Not for cards. |

See [Cost](#cost), [Modes](#modes), [Target](#target).

## Ref

A set of objects and players. An object found earlier is meant whatever it has become. [CR 700.7]

| | |
|---|---|
| `This` | The spell, or the source of the ability, which can be a scheme. [CR 109.2d, 113.7, 201.5, 201.5b, 314.7, 707.11] |
| `You` |  |
| `Opponents` |  |
| `Team` | "Your team": you and your teammates. [CR 102.4] |
| `OpponentsOf(Ref)` | "That player's opponents". |
| `LeftOf(Ref)` | "The player to your left": the next one in turn order of those who are still playing. [CR 103.1] |
| `RightOf(Ref)` | "The player to your right". |
| `Toward(Slot, Ref)` | "The next player in the chosen direction": the word chosen for this slot is "left" or "right". Nobody if there is none. |
| `Players` |  |
| `Commanders` | "Your commander", wherever it is and as it is there. [CR 702.124e, 903.3e] |
| `CraftedWith` | "The exiled cards used to craft" this. [CR 702.167c] |
| `Target(number)` | Those that are still legal. [CR 608.2b] |
| `Controller(Ref)` |  |
| `Owner(Ref)` |  |
| `All([Filter])` | Everything matching. "Your hand" and "your graveyard" are all cards in it. [CR 400.12] |
| `Top(of?: Ref, count?: Value)` | The top cards of their libraries, highest first. |
| `Bottom(of?: Ref, count?: Value)` | The bottom cards of their libraries, lowest first. |
| `TopUntil(of?: Ref, what: [Filter], count?: Value)` | The cards from the top of their library down to the first one like this, or all of them: "until you reveal a creature card".<br>`count`: "Until you reveal two of them". |
| `Each([Ref])` | All of these together, each once. |
| `Those(Ref, [Filter])` | Those of them that are like this, wherever they are. |
| `Triggering` | The object the trigger event was about, as it was then. |
| `Latest(when: When, during?: During, to?: Party)` | What this happened to last: "the last red instant or sorcery spell that dealt damage to you this turn". [CR 608.2i] |
| `Now(Ref)` | What these are now, if they have changed zones since. "Return that card" is about `Now(Triggering)`. [CR 400.7e, 603.6e] |
| `Host(Ref)` | What these are attached to: "enchanted creature" is `Host(This)`. For an Aura that has left, what it was attached to. [CR 303.4b] |
| `ChosenBy(Slot, Ref)` | What `Effect::Note` has kept as chosen by these players, in this ability or, if it was linked, in one linked to it: "cards they exiled with this". [CR 607.2a] |
| `PaidWith(Slot)` | What this spell was paid for with, or the spell that this permanent was, as far as it is there still: "each creature that convoked it" is `PaidWith("Convoke")`. [CR 702.51c] |
| `TopOf(Zone, Ref)` | The top card of their supplementary deck in this part of the command zone. [CR 701.32b, 701.51b] |
| `TopCards(deck: Zone, of?: Ref, count?: Value, until?: [Filter])` | So many from the top of such a deck, or if it says so, from there down to the last of so many that are like this: "until you reveal five plane cards". |
| `TriggeringPlayer` | The player the trigger event was about. |
| `TriggeringPlayers` | All of those that several events at once were about: "each of those opponents". |
| `Defender` | The defending player: whom the attacking creature that this is about attacks, or whose planeswalker, or who protects the battle. [CR 508.5, 508.5a] |
| `DefenderFor(Ref)` | The same for each of these attacking creatures: "+1/+0 for each land defending player controls" is about whom that one attacks. [CR 508.5a] |
| `AttackingPlayer` | The attacking player, for abilities about who can block: whoever controls the creature that would be blocked. [CR 805.10c] |
| `TriggeringOther` | The other party to the trigger event: what was dealt damage, or the spell or ability doing the targeting. |
| `WhomAttacked(Ref)` | What this attacks, or attacked last this turn. [CR 702.49c] |
| `Last(Ref)` | The last one of these, in the order in which they came: "the last card exiled with" it. |
| `SourceOf(Ref)` | The sources of these abilities. [CR 113.7] |
| `Past(when: When, during?: During)` | What this happened to, each once, as it was then: "one of those sorcery spells" that a player has cast this turn. [CR 608.2h, 608.2i] |
| `ControllerThen(of: Ref, when: When)` | "The player who controlled that creature the last time it became blocked by" that: whoever controlled these when this last happened to them this turn. [CR 608.2i] |
| `AttachedTo(Ref)` | What is attached to these, or was as they left the battlefield. [CR 603.10a, 608.2h] |
| `PairedWith(Ref)` | The creatures paired with these. [CR 702.95b] |
| `TargetsOf(Ref)` | What this spell or ability on the stack targets. [CR 115.1] |
| `TiedTo(Ref)` | What these cards haunt or are encoded on: "the creature it haunts". [CR 702.55b, 702.99b] |
| `Giver` | What gave its source this ability: "enchanted creature has "... [this Aura]"". [CR 201.5a] |
| `Maker(ObjId)` | What created the token, which is what `Giver` is in the abilities of a token. Only the engine writes this. [CR 607.1d] |
| `Known(PlayerId)` | This player, whom an effect knew when it gave an ability to something. Only the engine writes this. [CR 702.16k] |
| `Linked(Slot)` | What the source's other ability put aside. [CR 607.2a, 607.2c, 607.2k] |
| `Slot(Slot)` |  |

See [During](#during), [Filter](#filter), [Party](#party), [Value](#value), [When](#when), [Zone](#zone).

## Static

"[what] [does this] as long as [only_if]". [CR 113.3d, 604.1, 611.3, 405.6b]

| | |
|---|---|
| `what?: [Filter]` | Permanents, unless another zone is named. |
| `does: [Modify]` |  |
| `only_if?: Condition or None` |  |
| `zone?: Zone` | Where the ability works from. |
| `elsewhere?: true or false` | "As long as this isn't on the battlefield": it works everywhere but in `zone`. [CR 113.6c] |

See [Condition](#condition), [Filter](#filter), [Modify](#modify), [Zone](#zone).

## Modify

One thing that a continuous effect does. Each kind has its place in the layers, so an effect that does several things is a list of these. In the numbers, and in `Control`, `Slot("it")` is the object being changed. [CR 613.1, 613.6]

| | |
|---|---|
| `Control(Ref)` | This player controls it. [CR 613.1b] |
| `Name(text)` | It has only this name. [CR 612.8] |
| `CreatureNames` | "Has all names of nonlegendary creature cards in addition to its name." [CR 612.7] |
| `Reword(from: Word, to: Word)` | Each `from` in its own text is `to` instead. [CR 612.2] |
| `EachTarget` | It says "each" where it says "target". [CR 702.96a, 702.96c] |
| `NoBrackets` | Without what is in square brackets: `Filter::Bracketed`. [CR 702.148a] |
| `AddText([Ability])` | Its rules text says this as well, after what it says already. [CR 702.47c] |
| `Text([Ability])` | Its rules text is this. [CR 612.5] |
| `FullText(of: Ref, and?: [Ability])` | "It has the full text of [of] and has the text [and]". [CR 612.6] |
| `CardTypes(types: [CardType], keep?: true or false)` | Its card types are these, or it has them in addition if `keep`. "It's still a land" and "becomes an artifact creature" are `keep`. [CR 205.1a, 205.1b] |
| `LoseCardTypes([CardType])` |  |
| `Subtypes(types: [Subtype], keep?: true or false)` | These replace the subtypes from the same set, or are added if `keep`. A land that gets a basic land type loses its own abilities. [CR 205.1a, 305.7] |
| `ChosenName(Slot)` | Its name is the chosen one. Nothing if none was chosen. [CR 607.2d, 607.5a, 612.8] |
| `ChosenType(slot: Slot, keep?: true or false)` | Its subtypes are the chosen one, or it has that in addition if `keep`. Nothing if none was chosen. [CR 607.2d, 607.5a] |
| `CommanderColor` | "If [this] is your commander, choose a color before the game begins. [This] is the chosen color." It stays that wherever it goes. [CR 607.2p, 903.4b] |
| `CreatureTypesOf(Ref)` | "It has the creature types of [this]", instead of those it had. [CR 205.1a] |
| `ChosenColor(slot: Slot, keep?: true or false)` | Its color is the chosen one, or it has that in addition. |
| `EverySubtype(SubtypeKind)` | It is every creature type, for example. |
| `LoseSubtypes(SubtypeKind)` | It loses all creature types, for example. |
| `Supertypes(add?: [Supertype], lose?: [Supertype])` | [CR 205.4b] |
| `Colors(colors: [Color], keep?: true or false)` | Its colors are these, or it has them in addition if `keep`; with an empty list it is colorless. [CR 105.3] |
| `AddWord(word: text, after: number)` | The word of a name sticker, after so many of the words of its name. [CR 123.6, 612.9] |
| `GainStickers(Ref)` | "It has all abilities of ability stickers on [these]". [CR 123.7a] |
| `Gain([Ability])` | It has or gains these abilities. [CR 113.10] |
| `GainLike(words: [Keyword], from: Ref)` | "It has flying if [one of from] has flying. The same is true for" these keywords: all that any of those have, with their costs and qualities. [CR 702.1c] |
| `GainActivated(Ref)` | "Gains all activated abilities of [these]", those they have when the effect begins. If they are linked, those it gains are too. [CR 607.5] |
| `GainActivatedOnce(Ref)` | The same, and "you may activate each of those abilities only once each turn". [CR 602.5b] |
| `GainTriggered(Ref)` | "Has all triggered abilities of [those]". [CR 603.1, 607.5] |
| `GainNonmana(Ref)` | "Has all activated abilities of [those] except mana abilities". [CR 605.1a, 607.5] |
| `GainLoyalty(Ref)` | "Has all loyalty abilities of [those]". [CR 606.1] |
| `LoseAbilities` |  |
| `LoseButMana` | "Loses all abilities except mana abilities". [CR 605.1a, 605.1b] |
| `LoseThis` | "Loses this ability": the one that says so. |
| `LoseAbility(AbilityId)` | The same, once it is known which one that is. |
| `LoseThese([Ability])` | "Loses islandwalk", which isn't every landwalk: all instances of abilities that are exactly like one of these. [CR 113.10b, 702.14a] |
| `Multiply(power?: number, toughness?: number)` | "It gets +X/+0, where X is its power": 2 is "double", and 3 is "triple". What that adds is settled when the effect begins. [CR 701.10a, 701.10b, 701.10c, 701.11a, 701.11b, 701.11c] |
| `Goaded` | It is goaded by the controller of this effect. "Goad [that]" lasts `NextTurn(You)`. [CR 701.15a, 701.15b] |
| `Become(Designation)` | "It becomes monstrous" and the like. [CR 701.37b, 701.60b, 701.64b] |
| `Lose([Keyword])` | It loses all instances of these. [CR 113.10b] |
| `CantHave([Keyword])` | It loses them, and nothing can give it any. [CR 113.11] |
| `Base(power?: Value or None, toughness?: Value or None)` | Its base power and toughness are these, or one of them is. [CR 613.4a, 613.4b] |
| `Boost(power?: Value, toughness?: Value)` | It gets +N/+N. [CR 613.4c] |
| `Switch` | Its power and toughness are switched. [CR 613.4d] |

See [Ability](#ability), [AbilityId](#abilityid), [CardType](#cardtype), [Color](#color), [Designation](#designation), [Keyword](#keyword), [Ref](#ref), [SubtypeKind](#subtypekind), [Supertype](#supertype), [Value](#value), [Word](#word).

## Filter

A quality an object or player may have. A list means all of them.  Objects are looked for on the battlefield unless `In` names another zone. [CR 109.2, 115.2]

| | |
|---|---|
| `Player` | Players match only filters that mention them. |
| `Opponent` |  |
| `Teammate` | [CR 102.3] |
| `ActivePlayer` | "The active player": if several players share a turn, `Choose` one of them first. [CR 805.9] |
| `Defending` | "Defending player", where it could be any of several: `Choose` one of them first, or name what they control with `ControlledBy(All([Defending]))`. `Ref::Defender` is the one that a creature attacks. [CR 508.5a, 802.2a] |
| `AnyTarget` | "Any target": a creature, player, planeswalker, or battle. [CR 115.4] |
| `Life(Cmp, Value)` | A player with that much life. |
| `Controls([Filter], Cmp, Value)` | A player who controls so many permanents like that: "an opponent who controls more lands than you" is `Controls([Type(Land)], Gt, Count(..))`. |
| `HasCards(Zone, Cmp, Value)` | A player with so many cards there: "an opponent who has eight or more cards in their graveyard", "a player with no cards in hand". |
| `CounterCount(CounterKind, Cmp, Value)` | "With three or more [kind] counters on it", or a player who has so many. |
| `SpellsCast(Cmp, number)` | A player who has cast that many spells this turn. |
| `SpellsCastLastTurn(Cmp, number)` | The same for the turn before this one. |
| `In(Zone)` | "[Something] card in [zone]". Without this, it is a permanent. [CR 109.2, 109.2a] |
| `CastFrom(Zone)` | A spell that was cast from there. |
| `Type(CardType)` |  |
| `Supertype(Supertype)` |  |
| `Subtype(Subtype)` |  |
| `Color(Color)` |  |
| `Colorless` |  |
| `SharesColor(Ref)` | "That shares a color with [it]". |
| `SharesColorWithLastSpell` | "That shares a color with the spell most recently cast this turn", as that was when it was cast. [CR 601.2i, 105.2] |
| `PhyrexianCost` | "With {H} in its mana cost": with a Phyrexian mana symbol. [CR 107.4f, 107.4g] |
| `SharesCardType(Ref)` | "That shares a card type with [it]", or with one of these. [CR 205.2a] |
| `SharesPermanentType(Ref)` | "That shares a permanent type with [it]". [CR 110.4] |
| `SourceIs([Filter])` | "Activated ability from an artifact source": an ability on the stack whose source is like this. [CR 113.7] |
| `DrawnNow` | "Drawn this turn", and still in that hand. [CR 121.1] |
| `LastDrawn` | "The last card [they] drew this turn", if it is still in that hand. [CR 121.1] |
| `WasCast(Ref)` | "If it was cast", by them. Of a permanent, the spell that it was. [CR 601.2i] |
| `WasCastFrom(Zone)` | The same, from this zone. |
| `HasDealtDamage` | "That has dealt damage", since it came to where it is. [CR 120.2] |
| `HasDealtCombatDamage` | The same, but only combat damage. |
| `HurtBy(Ref)` | "[This] has dealt damage to [it] this game", of a player or a planeswalker. What has left and come back is something else. [CR 120.1, 400.7] |
| `HurtByNamed(text)` | "Dealt combat damage this game by a creature named [this]", of a player. [CR 510.2] |
| `NthSpell(number)` | "That's the second spell cast this turn", whoever cast them. [CR 601.2i] |
| `FinalChapter` | The final chapter ability of a Saga, on the stack. Of which Saga is asked with `SourceIs`. [CR 715.2d] |
| `VotedLike(Ref)` | "Voted for a choice [they] voted for", or "didn't vote for", of a player. Only where `When::Voted` has triggered. [CR 701.38d] |
| `VotedUnlike(Ref)` |  |
| `LostLife(Cmp, Value)` | Of a player: how much life they lost this turn. [CR 119.3] |
| `CanTargetOnly([Filter])` | "That can target only [those]", of a spell or ability: every target that it could have, in each of its modes, has to be like this by its own words. |
| `CostIs([ManaCost])` | "With mana cost {0} or {1}": exactly one of these. [CR 202.1] |
| `OutsideIdentity` | Of a color that isn't in your commander's color identity. Nothing is without a commander. [CR 903.4f] |
| `Pumped` | "With power greater than its base power". [CR 208.4b] |
| `SharesCreatureType(Ref)` | It has a creature type that one of these has as well. |
| `SharesLandType(Ref)` | "That shares a land type with [it]", or with one of these. [CR 205.3i] |
| `CanGetCounters` | Counters can be put on it. |
| `Multicolored` | [CR 105.2b] |
| `ColorCount(Cmp, Value)` | "That's exactly two colors" is `ColorCount(Eq, N(2))`. [CR 105.2] |
| `DoubleFaced` | It is represented by a double-faced card. [CR 712.1] |
| `HasExactly(Ability)` | "With islandwalk", which isn't any landwalk, or "with [ability]": exactly this one. [CR 702.14a] |
| `Has(Keyword)` | "With [keyword]". |
| `Spell` | A spell, as opposed to an ability on the stack. [CR 109.2b, 113.9] |
| `TriggeredAbility` | An ability on the stack. |
| `ActivatedAbility` |  |
| `LoyaltyAbility` | [CR 606.1] |
| `ControlledBy(Ref)` |  |
| `ProtectedBy(Ref)` | A battle that one of these players protects. [CR 310.9e] |
| `OwnedBy(Ref)` |  |
| `Topmost([Filter])` | The top one of its zone that is like this, such as "the top creature card of your graveyard". |
| `Above(of: Ref, next?: true or false)` | Above one of these in the same graveyard or library, or with `next`, "directly above". [CR 404.2, 401.1] |
| `NoAbilities` | It has no abilities. |
| `Tapped` |  |
| `Untapped` |  |
| `Goaded` | [CR 701.15b] |
| `Designated(Designation)` | "Monstrous", "suspected". "Is your Ring-bearer" is this and under your control. [CR 701.54e] |
| `FaceDown` |  |
| `Bestowed` | It is a bestowed Aura or Aura spell. [CR 702.103b] |
| `HasMorph` | "With a morph ability". |
| `Printed([Filter])` | The card itself is like this, whatever effects say and even if it is face down. [CR 708.12] |
| `Copiable([Filter])` | It is like this with only copy effects, "ignoring any type-changing effects". [CR 613.2c, 702.44a] |
| `Attacking` |  |
| `AttackingAlone` | "Attacking alone": the only attacking creature. Of what has left the battlefield, as it last was. [CR 506.5, 608.2h] |
| `BlockingAlone` | The same for blocking. |
| `SinceUpkeep(attacked?: true or false, blocked?: true or false, was_blocked?: true or false)` | "[It] attacked or blocked since your last upkeep": any of these that say so. What was put onto the battlefield attacking or blocking hasn't. Asked in your upkeep. [CR 508.4, 509.4] |
| `AttackedLastCombat(Ref)` | Of a player: one of these creatures attacked them, and not a planeswalker of theirs, "during your last combat", which is the combat phase of yours before this one. [CR 506.1, 608.2i] |
| `Nameless` | It has no name. [CR 201.2a] |
| `CanBecome(Designation)` | Nothing says that it can't become this: "can't become suspected". [CR 101.2] |
| `PaidFor(Slot)` | This optional cost was paid for it: `PaidFor("Kicker")` is a kicked spell, whichever its kicker costs are, or the permanent that it became. [CR 702.33c, 702.33d] |
| `ChoseNumber(Slot, Cmp, Value)` | A player who secretly chose a number like this. See `Effect::ChooseNumber`. |
| `ChoseWord(Slot, text)` | A player who secretly chose this word. See `Effect::ChooseWord`. |
| `BandedWith(Ref)` | In an attacking band with this, which isn't one of them itself. [CR 702.22c] |
| `EnteredNow` | "That entered this turn". |
| `Happened(when: When, during?: During, to?: Party)` | "That [was dealt damage] this turn", "who [lost life] this turn". See `Value::HowOften`. [CR 608.2i]<br>`to`: Which part this had in it. |
| `PaidByX` | "Whose mana cost could be paid by some amount of, or all of, the mana you spent on {X}" for the ability that is resolving. [CR 202.1a, 601.2h] |
| `ChosenToAttack` | A player has just chosen to attack with it, and pays what that costs. [CR 508.1g] |
| `ChosenToBlock` | The same for blocking. [CR 509.1d] |
| `SummoningSick` | It can't attack because its controller hasn't controlled it since their turn began. [CR 302.6] |
| `NewlyControlled` | Its controller hasn't controlled it continuously since their most recent turn began, whether or not it has haste. |
| `HasManaAbility` | "With a mana ability". [CR 605.1] |
| `HasActivatedAbility(but_mana?: true or false, tap?: true or false, another?: true or false)` | "With an activated ability", or one "that isn't a mana ability". [CR 602.1, 605.1a]<br>`tap`: "With {T} in its cost". [CR 107.5]<br>`another`: "With another activated ability", besides the one that asks: with two or more. |
| `CouldTarget(Ref)` | "That that spell could target": it could be the target each time the spell says "target". [CR 707.10d] |
| `Paired` | [CR 702.95b] |
| `AttackingWhom(Ref)` | Attacking one of these: "attacking you". |
| `AttackingSideOf(Ref)` | "It blocks an attacking creature of your choice": one that this creature, or a player, can block, since it attacks its controller, a planeswalker they control, or a battle they protect. [CR 506.3e, 509.1a, 608.2d] |
| `Blocked` | An attacking creature that is, or isn't, blocked. [CR 509.1h] |
| `Unblocked` |  |
| `BlockingWhat(Ref)` | Blocking one of these. |
| `BlockedByWhat(Ref)` | "Blocked by [these]". [CR 509.1g] |
| `Attacked` | It was declared as an attacker this turn. |
| `CouldAttack` | It could have been declared as an attacker at some time this turn. [CR 508.1a, 508.1c] |
| `BeganTurnUntapped` | "It started the turn untapped." |
| `AttackedWhom(Ref)` | The same, as attacking one of these, whatever it attacks now. [CR 508.6, 508.7a] |
| `ExiledBy(Ref)` | A card in exile that one of these players exiled: they controlled the spell or ability that did it. [CR 109.5, 406.2] |
| `Holds(Title)` | The player who has this. [CR 726.1, 727.1] |
| `Commander` | It is a commander: "your commander" is that and `OwnedBy(You)`. [CR 903.3d] |
| `AttackedBy(Ref)` | A player whom this player attacked with a creature this combat. |
| `AttackedLastTurn(Ref)` | A player who attacked one of these during their own last turn. [CR 508.6] |
| `HadToAttack` | The same in this combat phase, and it had to. [CR 506.7] |
| `NewSinceUpkeep` | It came under its controller's control since the beginning of their last upkeep, asked in their upkeep. [CR 702.30a] |
| `TappedFor(Act, Ref)` | It crewed this, or saddled it, this turn. [CR 702.122c, 702.171c] |
| `DiscardedNow` | A card that its owner discarded this turn. [CR 702.187b] |
| `Bracketed([Filter])` | "[with mana value 2 or less]": all of these, unless the text in square brackets has been removed. Not for the zone something is in. [CR 702.148a] |
| `Given` | Only in `keywords.ron`: the filters that a card gives. |
| `Spared` | Only in `keywords.ron`: what the card says the ability doesn't remove. [CR 702.16n] |
| `BelongsTo(Ref)` | One of these players controls it, or owns it and nobody controls it. [CR 702.16k] |
| `OlderThan(Ref)` | It has been where it is, or attached to what it is, for as long as this or longer. [CR 613.7, 702.16p] |
| `Blocking` |  |
| `Power(Cmp, Value)` |  |
| `Toughness(Cmp, Value)` |  |
| `PowerAndToughness(Cmp, Value)` | "With total power and toughness 5 or less". |
| `BasePower(Cmp, Value)` | "With base power": without counters and effects that add to it. [CR 208.4b] |
| `BaseToughness(Cmp, Value)` |  |
| `ManaValue(Cmp, Value)` |  |
| `EvenManaValue` | "With an even mana value". Zero is even. |
| `RepeatedSymbol` | "Has more than one of the same mana symbol in its mana cost". [CR 107.4] |
| `ManaSpent(Cmp, number)` | A spell that this much mana was spent to cast. |
| `Named(text)` | "Named [name]". |
| `FirstPrintedIn(Expansion)` | "With a name originally printed in the [name] expansion". [CR 206.3] |
| `HostFor(Ref)` | What this could be attached to. [CR 303.4k] |
| `HostForAll(Ref)` | What all of these could be attached to: "attach them to another creature". [CR 303.4j, 608.2d] |
| `CouldEnchant(Ref)` | An Aura that could enchant one of these, wherever it is: "an Aura card that could enchant that creature". [CR 303.4f] |
| `TougherThanStrong` | "With toughness greater than its power". |
| `InSector(Slot)` | It is in the sector chosen as this. [CR 702.158d, 702.158e] |
| `OfWord(Keyword)` | An ability on the stack that is one of this keyword: "a modular triggered ability". [CR 702.1a] |
| `Historic` | It is legendary, an artifact, or a Saga. [CR 700.6] |
| `Modified` | It has counters, is equipped, or is enchanted by an Aura of its controller's. [CR 700.9] |
| `ActivatedNow` | "That was activated this turn". [CR 700.10] |
| `Outlaw` | It is an Assassin, Mercenary, Pirate, Rogue, or Warlock. [CR 700.12, 700.12a] |
| `SetAsideFor(text)` | "Exiled with cards named [this]" by you, before the game began. [CR 607.2n] |
| `NotedColor(text)` | Of a color, with a name, or of a creature type that you noted as you drafted cards named [this]. [CR 905.2b] |
| `NotedName(text)` |  |
| `NotedType(text)` |  |
| `NotedPlayer(text)` | "A player you noted for cards named [this]." |
| `Worthy` | A creature that is legendary, isn't a Villain, and is red or white. [CR 700.16] |
| `Stickered(StickerKind or None)` | It is "stickered", or has a sticker of this kind on it. [CR 123.4] |
| `WordsInName(Cmp, Value)` | "With three or more words in its name". [CR 123.6a] |
| `LitUp(Value)` | This number is lit up on it. [CR 718.1, 702.159a] |
| `NameOf(Ref)` | With the same name as this. [CR 201.2] |
| `NamedAsSplicedOnto(Ref)` | "With the same name as a card spliced onto [that spell]". [CR 702.47c] |
| `OtherNameThan(Ref)` | With a different name than each of these. Something without a name has none that is different. [CR 201.2c] |
| `Chosen(Slot)` | It is the chosen color, has the chosen subtype, or has the chosen name. [CR 607.2d] |
| `CouldProduce(ManaType)` | "That could produce {C}": mana of this type. [CR 106.7] |
| `HasX` | "With {X} in its mana cost", or for an ability on the stack, in its activation cost. |
| `HasCounter(CounterKind or None)` | "With a [kind] counter on it", or with any counter. |
| `Token` |  |
| `HasAdventure` | "That has an Adventure". [CR 716.2a] |
| `HasOmen` | "That has an Omen". [CR 721.2a] |
| `HasPrepareSpell` | "That has a prepare spell". [CR 723.2a] |
| `PrepareSpell` | A spell cast as a prepare spell, or a copy of one. [CR 723.3d] |
| `Prepared` | "Prepared creature". [CR 723.3a] |
| `Transformed` | "Transformed permanent": its back face is up. [CR 701.27h] |
| `SpellCopy` | A copy of a spell, which nobody cast. |
| `TargetCount(Cmp, number)` | Something on the stack with this many targets, as chosen. [CR 115.9a] |
| `Targets([Filter])` | Something on the stack that targets one of these. [CR 115.9b] |
| `TargetsOnly([Filter])` | Targets only one object or player, which is this. [CR 115.9c] |
| `This` | The source itself. |
| `Other` | "Another": anything but the source. |
| `MadeFor(Ref)` | A token that was created "for each" of these players this turn: the one that is for them. [CR 702.141a] |
| `AttachedTo([Filter])` | Attached to something like this. [CR 303.4b] |
| `Emblem` | "An emblem". [CR 114.1] |
| `Among(Ref)` | One of these. "Any other target" is `Not(Among(Target(0)))`. |
| `Not(Filter)` |  |
| `Where(Condition)` | Something for which this holds, where it is `Slot("candidate")` itself: whatever nothing else here can say. "That doesn't have the same name as another permanent." |
| `OneOf([Filter])` |  |
| `AllOf([Filter])` | Within `OneOf` or `Not`: all of these. |

See [Ability](#ability), [Act](#act), [CardType](#cardtype), [Cmp](#cmp), [Color](#color), [Condition](#condition), [Designation](#designation), [During](#during), [Expansion](#expansion), [Keyword](#keyword), [ManaType](#manatype), [Party](#party), [Ref](#ref), [StickerKind](#stickerkind), [Supertype](#supertype), [Title](#title), [Value](#value), [When](#when), [Zone](#zone).

## Cost

One component of a cost. [CR 118.1]

| | |
|---|---|
| `Mana(ManaCost)` |  |
| `ManaCostOf(of: Ref, less?: number, any_type?: true or false)` | "Its mana cost", reduced by this much generic mana. {X} counts as 0. Only for `Effect::MayPay`. [CR 107.3h]<br>`any_type`: "You may spend mana as though it were mana of any type to pay that spell's mana cost", in the cost of a `MayPayFor`. Other costs are paid as always. [CR 609.4b] |
| `Generic(Value)` | "{X}, where X is" this. Only for `Effect::MayPay`. [CR 702.1b] |
| `Tap` | `{T}` [CR 107.5] |
| `Untap` | `{Q}` [CR 107.6] |
| `Loyalty(Value)` | `[+N]`, or `[-N]` if negative. [CR 107.7] |
| `Energy(Value)` | `{E}`, this many times. [CR 107.14] |
| `StickerOnThis` | "You get a ticket counter and you may put a sticker on this spell." [CR 702.33h] |
| `XIs(Cmp, Value)` | "X can't be 0" is `XIs(Ge, N(1))`: nothing to pay, but X can only be chosen like this. [CR 107.3a] |
| `PutCounters(kind: CounterKind, count?: Value, on?: Pick or None)` | "Put a -1/-1 counter on this creature", or on one of `on`, which is chosen while paying. |
| `Blight(count?: Value, slot?: Slot or None)` | "Blight N": put N -1/-1 counters on a creature they control, which can be referred to as `slot`. [CR 701.68a, 701.68b] |
| `Exert` | "Exert this creature". [CR 701.43a] |
| `Waterbend(ManaCost)` | "Waterbend [cost]": artifacts and creatures can be tapped for its generic mana. [CR 701.67a, 701.67b] |
| `WaterbendX(Value)` | "Waterbend {X}, where X is [that]". [CR 701.67a] |
| `CollectEvidence(Value)` | "Collect evidence N". [CR 701.59a, 701.59b] |
| `Forage` | "Forage". [CR 701.61a] |
| `OneOf([[Cost]])` | "[This] or [that]". Which one is announced along with how hybrid mana is paid for. [CR 601.2b] |
| `RemoveCounters(kinds?: [CounterKind], count?: Value, from?: [Filter], among?: true or false, single?: true or false)` | Remove counters of one of these kinds, or of any one kind if there are none here, from one permanent: this one, if nothing else is said.<br>`among`: "From among" several permanents, and of several of these kinds.<br>`single`: With `among`, of several kinds, but all from one: "remove X counters from an artifact". |
| `Mill(Value)` | "Mill a card". [CR 701.17b] |
| `Life(Value)` | Pay life. [CR 118.3b] |
| `GainLife(who: Ref, amount: Value)` | "Have each other player gain 6 life". [CR 119.7] |
| `Sacrifice(Pick)` |  |
| `Discard(Pick)` |  |
| `Exile(Pick)` |  |
| `PutInGraveyard(Pick)` | "Put a card exiled with this into its owner's graveyard". |
| `TapUntapped(Pick)` |  |
| `UntapTapped(Pick)` | "Untap a tapped creature you control". |
| `OnTop(Pick)` | "Put a card from your hand on top of your library". [CR 401.4] |
| `OnBottom(Pick)` | The same on the bottom. |
| `Unattach(Ref)` | "Unattach [this Equipment]", which can be paid only while it is attached to something. [CR 701.3d] |
| `Return(Pick)` | "Return [what] to its owner's hand". |
| `Reveal(Pick)` | "Reveal this card from your hand". [CR 701.20a] |
| `Behold(Pick)` | "Behold a [quality]": choose a permanent they control or reveal a card from their hand. [CR 701.4a] It is only asked whether it was paid, not what the card or permanent is later. [CR 701.4b] |
| `Choose(Pick)` | "Choose a creature you control or a creature card you own in exile". Nothing is revealed. |
| `Given` | Only in `keywords.ron`: the cost that a card gives. |
| `Draw(Value)` | "Draw a card" as a cost. |
| `AddMana([ManaType])` | "Add {R}" as a cost. |
| `ChooseOpponent(Slot)` | "Choose an opponent". [CR 702.174a] |
| `ChooseSharedType(of: Slot, slot: Slot)` | "Choose a creature type and behold two creatures of that type": a type that everything in the slot `of` has, which a cost before this one put there. It is `Filter::Chosen` for the spell. [CR 601.2b] |
| `Repeat(Value, [Cost])` | "[cost] for each ...": all of it that many times. [CR 702.24a] |
| `Do(does: Effects, needs?: [Filter], uses_up?: true or false)` | "Flip a coin", "gain control of a land you don't control", "roll a d8": what the player who pays does, who is `You` in it. It can be paid while there is something like `needs`, or with `uses_up`, something else for each such part. What it stores as numbers is known to what is paid for. [CR 118.1, 118.3] |
| `Echo([Cost])` | Only in `keywords.ron`: an echo cost, which `Ability::MayPayEcho` can offer another one for. [CR 702.30a] |

See [Cmp](#cmp), [Filter](#filter), [ManaType](#manatype), [Pick](#pick), [Ref](#ref), [Value](#value).

## Condition

| | |
|---|---|
| `Compare(Value, Cmp, Value)` |  |
| `Exists([Filter])` | Something matches. |
| `Is(Ref, [Filter])` | The object matches; with last-known information if it has left. |
| `Paid(Slot)` | An optional cost was paid for this, such as collecting evidence. [CR 118.8b, 701.59c] |
| `SoAsCast(Slot)` | What `Ability::NotesAsCast` has noted under this name. |
| `NotedWord(text, text)` | They noted this word as they drafted cards with this name. [CR 905.2b] |
| `WholePool` | "Every card in your card pool started the game in your library or in the command zone." [CR 905.1d] |
| `CanSearchLibrary` | No effect stops you from searching your library. [CR 101.2, 608.2d] |
| `CanSearchTheirs(Ref)` | The same for this player and their library, when you have them search. |
| `WouldDestroy(spell: Ref, which: [Filter])` | "If [spell] would destroy [a land you control]": if it did so by itself when it resolved right now, whatever anybody chose and however lucky they were. |
| `WasCast(Ref)` | "If you cast it", of this object or the spell it was: it was cast, by them. [CR 400.7d] |
| `Happened(when: When, during?: During)` | "If [you gained life] this turn": something has happened, whatever has become of what it happened to. See `Value::HowOften`. [CR 608.2i] |
| `HasHit([Filter])` | "If a player was dealt combat damage this turn by a source that, at the time it dealt that damage, was under your control and" like this. [CR 702.76a, 702.173a] |
| `WasCastFrom(Zone)` | This was cast from this zone. |
| `Chose(Slot, text)` | This word was chosen. [CR 607.2m, 614.12c] |
| `TurnOf(Ref)` | It is this player's turn. |
| `Completed(Ref, text)` | "You've completed [name]", a dungeon. [CR 309.7] |
| `Discarded(Ref)` | They have discarded a card this turn. |
| `CastAtOwnTime` | It was cast "any time a sorcery couldn't have been cast", as its own ability allowed. [CR 603.7g] |
| `IsResolving(Ref)` | This spell or ability is resolving now. |
| `Announcing(who?: Ref, what?: [Filter], word?: Keyword or None)` | "While [you] are casting a [what] spell", or with a `word`, "while [you] are activating a [cycling] ability" of something like this. [CR 601.2, 602.2] |
| `SorceryTime(Ref)` | They could cast a sorcery now if they had priority. [CR 307.5] |
| `Was(Designation)` | The card that this spell was, or that became this permanent, was "foretold" and the like before it was cast. A copy never was. [CR 702.143c] |
| `FirstOfItsName` | "If this is the first time a spell you control with this spell's name has resolved this game", while it does. [CR 702.192a] |
| `HasDone(Ref, [Act])` | They have done all of this this turn: "if you've done all four this turn". [CR 603.1b] |
| `LeftNow(except?: CardTypes)` | "If a permanent left the battlefield this turn" that was none of these types: "nonland". |
| `CastNow(Keyword)` | "If a spell was [warped] this turn": it was cast for the cost of an ability like this. [CR 702.185c] |
| `HasActivated(Ref, Keyword)` | They have begun to activate an ability like this this turn. [CR 702.177b] |
| `During(Step)` | It is this step. |
| `Combat(during?: true or false, before?: Step or None, after?: Step or None)` | "[During combat] [before] [after]" the beginning of these steps: "before attackers are declared" is `before: Some(DeclareAttackers)`, "after combat" is `after: Some(PostcombatMain)`. [CR 506.8] |
| `After(Step)` | The first such step of the turn has ended: "after [a player's] upkeep step". [CR 503.2] |
| `Time(TimeOfDay)` | "It's night." [CR 732.1] |
| `FirstCombat` | It is the first combat phase of the turn. |
| `Ignores(Ref)` | "[who] ignores this effect this turn", as they have paid for that: for what one effect says in several abilities, only one of which has `unless_paid`. [CR 116.2d] |
| `ExtraTurn` | It is an extra turn, whoever's. [CR 500.7] |
| `Held(Ref, Title)` | "If [who] was the monarch as the turn began". [CR 726.1] |
| `Not(Condition)` |  |
| `AnyOf([Condition])` |  |
| `AllOf([Condition])` |  |

See [Act](#act), [Cmp](#cmp), [Designation](#designation), [During](#during), [Filter](#filter), [Keyword](#keyword), [Ref](#ref), [Step](#step), [TimeOfDay](#timeofday), [Title](#title), [Value](#value), [When](#when), [Zone](#zone).

## Designation

Something a permanent can be that isn't a characteristic, and that isn't copied. [CR 701.37b, 701.54b, 701.60b, 701.64b, 702.112b, 702.171b, 720.3b]

One of `Monstrous`, `Suspected`, `Harnessed`, `Renowned`, `Embalmed`, `Saddled`, `Foretold`, `Plotted`, `Warped`, `RingBearer`, `Solved`, `CitysBlessing`, `EnduringStory`.

## CostChange

"[If only_if,] [of] cost [by] [for each of `times`]." [CR 118.7, 601.2f]

| | |
|---|---|
| `of?: Affected` |  |
| `by: Adjust` |  |
| `times?: Value` |  |
| `only_if?: Condition or None` |  |
| `in_command_zone?: true or false` | "As long as this is in the command zone or on the battlefield". [CR 113.6b] |
| `on_stack?: true or false` | "As long as this is on the stack", and nowhere else. [CR 113.6b] |

See [Adjust](#adjust), [Affected](#affected), [Condition](#condition), [Value](#value).

## Cant

What can't happen.

| | |
|---|---|
| `BlockAcrossSectors` | "Creatures in each sector can be blocked only by creatures in the same sector". [CR 702.158e] |
| `Use(Affected)` | These spells can't be cast, or these abilities can't be activated. |
| `CastMoreThan(who: Ref, each_turn: number)` | "[who] can't cast more than one spell each turn." |
| `DrawMoreThan(who: Ref, each_turn: number)` | "[who] can't draw more than one card each turn", or 0 for none. [CR 121.2b] |
| `GainLife(Ref)` | [CR 119.7] |
| `LoseLife(Ref)` | [CR 119.8] |
| `LoseGame(Ref)` |  |
| `LoseForLife(Ref)` | "[who] don't lose the game for having 0 or less life." [CR 104.3b] |
| `WinGame(Ref)` |  |
| `Take(Ref, Title)` | "[who] can't become the monarch." [CR 101.2, 725.1] |
| `Become([Filter], Designation)` | "[what] can't become suspected." [CR 701.60a] |
| `VentureMoreThan(who: Ref, each_turn: number)` | "[who] can't venture into the dungeon more than once each turn." [CR 701.49] |
| `GainControl(who: Ref, what: [Filter])` | "[who] can't gain control of [what]." Whoever has it already keeps it. [CR 101.2] |
| `BeCountered([Filter])` | Spells or abilities like this can't be countered. |
| `BeCounteredBy(what: [Filter], by: [Filter])` | "[what] can't be countered by [blue or black spells]". |
| `BeCopied([Filter])` | "This spell can't be copied." [CR 101.2, 113.6g] |
| `PreventDamage(by?: [Filter], combat?: true or false or None, to?: [Filter])` | Damage dealt by [by], or any damage, can't be prevented. [CR 615.12]<br>`to`: "Damage that would be dealt to [this]". |
| `RedirectDamage([Filter])` | "Damage that would be dealt to [that] can't be dealt instead to another permanent or player." [CR 101.2, 614.9] |
| `RedirectDamageFrom(by: [Filter], to: [Filter])` | The same for damage from [by] only. |
| `BeRegenerated([Filter])` | [CR 701.19c] |
| `Transform([Filter])` | "[what] can't transform", which goes for converting as well. [CR 701.28g] |
| `BeUsedFor(what: [Filter], act: Act)` | "[what] can't crew Vehicles" or "be beamed up": that can't be paid for with it. [CR 702.122d, 702.196b] |
| `Do(Act)` | Nobody can do this keyword action: "schemes can't be set in motion". |
| `PhaseOut([Filter])` | "[what] can't phase out". |
| `BeDestroyed([Filter])` | "[what] can't be destroyed". [CR 702.12b] |
| `DieOfManySources([Filter])` | "[what] can't be destroyed by lethal damage unless lethal damage dealt by a single source is marked on it." Deathtouch isn't lethal damage. [CR 704.5g, 704.5h] |
| `BeTargeted(what: [Filter], from?: [Filter], of?: Ref or None, abilities?: true or false, not_triggered?: true or false)` | "[what] can't be the target of [from] spells or abilities from [from] sources [that [of] control]". `This` can be a player who has the ability. [CR 702.11b, 702.11d, 702.16b]<br>`abilities`: Only of abilities, not of spells: "can't be the target of abilities".<br>`not_triggered`: "Of spells or activated abilities": triggered ones still can. [CR 113.3b, 113.3c] |
| `BeAttached(what: [Filter], to: [Filter], spares?: [Filter])` | "[to] can't be enchanted, equipped, or fortified by [what]". What is attached already and is like `spares`, if that says anything, stays. [CR 702.16c, 702.16d, 702.16n] |
| `Enter(what: [Filter], from?: [Zone])` | "[what] can't enter the battlefield [from these zones]." [CR 614.17d] |
| `PutCounters([Filter])` | "Counters can't be put on [what]." [CR 113.6i] |
| `RemoveCounters(kind: CounterKind, from: [Filter])` | "[Stun] counters can't be removed from [these]." |
| `PutCountersOf(kind: CounterKind, on: [Filter])` | Of one kind only. |
| `BeSacrificed([Filter])` | "[what] can't be sacrificed", neither by an effect nor to pay a cost. [CR 701.21a] |
| `DieWithoutLoyalty([Filter])` | "[what] aren't put into their owners' graveyards for having 0 loyalty." [CR 704.5i] |
| `LegendRule([Filter])` | "The "legend rule" doesn't apply to [what]." [CR 704.5j] |
| `Trigger(when: When, of?: [Filter])` | "[when] doesn't cause abilities [of these] to trigger." [CR 603.2f] |
| `TriggerWord(word: Keyword, of: [Filter])` | "[Ward] abilities of [these] don't trigger." [CR 603.2f] |
| `UseUnless(of: Affected, unless: Condition)` | "[They] can cast spells only any time they could cast a sorcery": `unless` is asked when that is about to be done, and `TriggeringPlayer` is who does it. [CR 601.3] |
| `HealInCleanup([Filter])` | "Damage isn't removed from [what] during cleanup steps." [CR 514.2] |
| `TurnFaceUp([Filter])` | "Can't be turned face up". [CR 708.7] |
| `AssignCombatDamage([Filter])` | "[what] assigns no combat damage". That isn't prevention. [CR 510.1a] |
| `PayWith(who?: Ref, life?: true or false, sacrifice?: [Filter] or None, but_mana?: true or false)` | "[who] can't pay life or sacrifice [these] to cast spells or activate abilities". Other costs aren't meant, nor what an effect does. [CR 101.2, 118.3]<br>`but_mana`: "To activate abilities that aren't mana abilities". |
| `PlayLands(Ref)` | "[who] can't play lands." |
| `PlayLandsLike([Filter])` | "Players can't play lands" like this. |
| `PlayLandsFrom(Ref, Zone)` | "[who] can't play lands from their [graveyards]." |
| `UntapInStep([Filter])` | "[what] doesn't untap during its controller's untap step." [CR 502.3] |
| `UntapMoreThan(n: number, what?: [Filter])` | "Players can't untap more than [n] [what] during their untap steps." |
| `Search(Ref)` | "[They] can't search libraries." |
| `Cause(by: Ref, who?: Ref or None, to: [Caused])` | "Spells and abilities [by] control can't cause [who] to [do this]", or "their controller", if it doesn't say. Costs aren't meant, which are paid by whoever wants to. [CR 101.2] |
| `TriggersRemove(by: Ref, what: [Filter])` | "Triggered abilities [by] control can't cause them to sacrifice or exile [what]". [CR 101.2] |
| `PhaseIn([Filter])` | "[what] can't phase in". |
| `Attack(what?: [Filter], whom?: Ref or None)` | "[what] can't attack [whom]": players, planeswalkers, or battles, or anything if it doesn't say. A condition may speak of the `Ref::Defender`. [CR 508.1c] |
| `AttackMoreThan(n: number, each_turn?: true or false, what?: [Filter], whom?: Ref or None)` | "No more than [n] [what] can attack [whom] each combat", or "each turn". |
| `AttackBeside([Filter])` | "[what] can only attack alone": no other creature attacks if it does. [CR 506.5] |
| `AttackWithout(what: [Filter], others?: [Filter], n?: number)` | "[what] can't attack unless at least [n] [others] also attack". "Can't attack alone" is one of any. |
| `Block(what?: [Filter], whom?: [Filter])` | "[what] can't block [whom]". "[This] can't be blocked by [what]" is the same. [CR 509.1b] |
| `BlockMoreThan(n: number, what?: [Filter])` | "No more than [n] [what] can block each combat." |
| `BlockWithout(what: [Filter], others?: [Filter], n?: number)` | The same as `AttackWithout`, for blocking. |
| `BeBlockedByMoreThan(n: number, what: [Filter])` | "[what] can't be blocked by more than [n] creatures." |
| `BeBlockedByFewerThanAll([Filter])` | "[what] can't be blocked unless all creatures defending player controls block it." |
| `BeBlockedByFewerThan(n: number, what: [Filter])` | "[what] can't be blocked except by [n] or more creatures." |

See [Act](#act), [Affected](#affected), [Caused](#caused), [Condition](#condition), [Designation](#designation), [Filter](#filter), [Keyword](#keyword), [Ref](#ref), [Title](#title), [When](#when), [Zone](#zone).

## Zone

[CR 400.1]

| | |
|---|---|
| `Library` |  |
| `Hand` |  |
| `Battlefield` |  |
| `Graveyard` |  |
| `Stack` |  |
| `Exile` |  |
| `Command` | [CR 408.1, 408.2] |
| `Attractions` | The part of the command zone where a player's Attraction deck is, in a random order that nobody knows. Attraction cards that lie there face up are in `Command`. [CR 718.2, 718.6a] |
| `Schemes` | The part of it where a player's scheme deck is. [CR 314.2, 904.4] |
| `Planes` | The part of it where a player's planar deck is, or the one that everybody uses. [CR 901.4] |
| `Ante` | Only when playing for ante. [CR 400.1, 407.1] |
| `Outside` | Outside the game, where sideboards are. No zone at all by the rules, but a place for cards that effects can bring in. [CR 400.11, 400.11a] |

## Replace

A replacement or prevention effect. In everything but `would`, `Triggering` is the object that the event is about, `TriggeringPlayer` the player, `TriggeringOther` the other party, and `TriggeringAmount` the amount, as for triggered abilities. [CR 614.1, 615.1]

| | |
|---|---|
| `would: Would` |  |
| `only_if?: Condition or None` |  |
| `does: [Instead]` | What happens to the event. Several things are done in this order. |
| `may?: true or false` | "You may". |
| `next?: Next or None` | It is used up by this. Only if a resolving spell or ability creates it. |
| `anywhere?: true or false` | It works from every zone, not only from the battlefield: "put into a graveyard from anywhere". [CR 113.6] |
| `zone?: Zone` | Where it works: also in a graveyard or on the stack, and then only there. [CR 113.6b] |

See [Condition](#condition), [Instead](#instead), [Next](#next), [Would](#would), [Zone](#zone).

## Must

Requirements for attacking and blocking: each is "if able". [CR 508.1d, 509.1c]

| | |
|---|---|
| `Attack(what: [Filter], whom?: Ref or None, if_attacks?: [Filter])` | "[what] attacks [whom] each combat": one requirement for each of them.<br>`if_attacks`: "If [if_attacks] attacks, [what] attacks if able." There, `Slot("it")` is the creature that this is about. |
| `AttackWithOne(who: Ref, whom?: Ref or None)` | "[who] must attack [whom] with at least one creature each combat." |
| `Block(what?: [Filter], whom?: [Filter])` | "[what] blocks [whom] each combat", or "all creatures able to block [whom] do so". |
| `BeBlocked(what: [Filter], by?: [Filter], least?: number, exactly?: true or false)` | "[what] must be blocked."<br>`by`: "By a Dalek", which one of them does.<br>`least`: "By two or more creatures": as long as so many can.<br>`exactly`: "By exactly one creature". |
| `Target(who: Ref, what: [Filter], triggers?: true or false)` | "While choosing targets as part of casting a spell or activating an ability, [who] must choose at least one [what] if able." [CR 601.2c]<br>`triggers`: Also as part of putting a triggered ability on the stack. [CR 603.3d] |

See [Filter](#filter), [Ref](#ref).

## Value

A number computed from the game. [CR 608.2h]

| | |
|---|---|
| `N(number)` |  |
| `Noted(text)` | "The highest number you noted for cards named [this]" as you drafted them. [CR 905.2b] |
| `X` | The announced value of X. An X or Y that the text defines isn't this but what it is defined as. [CR 107.3a, 107.3p] |
| `XOf(Ref)` | The value of X of another spell or ability. [CR 107.3e] |
| `Half(of: Value, up?: true or false)` | Half of it, rounded down unless `up`. [CR 107.1a] |
| `Share(of: Value, parts: number, up?: true or false)` | "A third of [it], rounded up". [CR 107.1a] |
| `Quotient(Value, Value)` | "Divided evenly, rounded down, among [as many as that]": the first by the second. [CR 107.1a] |
| `Unspent(ManaType, Ref)` | How much unspent mana of this type they have. |
| `Count(Ref)` | How many objects or players there are. |
| `UnlockedDoors(Ref)` | How many unlocked doors there are among these Rooms, and how many different names they have. [CR 709.5c] |
| `DoorNames(Ref)` |  |
| `DifferentNames(Ref)` | How many of them can be picked so that all have different names. [CR 201.2b] |
| `Power(Ref)` | Added up, if there are several objects. |
| `Toughness(Ref)` |  |
| `AsCast(Slot)` | What `Ability::NotesNumber` has noted under this name. |
| `BasePower(Ref)` | Without what counters and other effects add. [CR 208.4b] |
| `BaseToughness(Ref)` |  |
| `ManaValue(Ref)` |  |
| `Life(Ref)` |  |
| `HandSize(Ref)` |  |
| `AsTurnBegan(Total, Ref)` | "At the beginning of this turn", "as the turn began": the same for all in the game. |
| `Counters(CounterKind, Ref)` | How many counters of this kind they have, together. |
| `AllCounters(Ref)` | How many counters of all kinds. |
| `Stored(Slot)` | A number remembered earlier while resolving. |
| `Stickers(kind?: StickerKind or None, letters?: number or None, on: Ref, at_least?: number, begins?: Slot or None)` | The number of stickers on them, of this kind if it says so. [CR 123.1]<br>`letters`: "Each name sticker with [n] or fewer letters". The others don't count then.<br>`at_least`: "Name stickers with eight or more letters".<br>`begins`: "Name stickers that begin with the chosen letter". |
| `StickerLetters(letters: text, on: Ref)` | "The number of o's in name stickers on [that]". Give the letters in lower case. [CR 123.6d] |
| `UniqueVowels(Slot)` | "The number of unique vowels on that sticker": the one that the instruction with this slot put on something. [CR 123.6e] |
| `StickerPower(Ref)` | The total power, or toughness, of the stickers on them. [CR 123.8a] |
| `StickerToughness(Ref)` |  |
| `Visited(Ref)` | "The number of Attractions [they] have visited this turn". [CR 701.52a] |
| `MostStoredAlike` | "The greatest number of stored results on it of the same value". [CR 706.8a, 706.8c] |
| `Rolled(Slot, Rolls)` | "For each even result", "if you rolled 6 exactly seven times": how many of the dice whose results are in this slot show that. |
| `Given` | Only in `keywords.ron`: the number that a card gives. |
| `TimesPaid(Slot)` | How many times an optional cost was paid for this. [CR 118.8b] |
| `ModesChosen` | How many modes were chosen for this. |
| `OrMore(Value)` | "One or more", as the count of a cost: that many or any greater number. [CR 702.167a] |
| `StartingLife` | "Your starting life total". [CR 103.4] |
| `CommanderColors` | "The number of colors in your commander's color identity". What refers to it can't be paid without one. [CR 903.4f] |
| `CommanderCasts` | "The number of times you've cast your commander from the command zone this game". |
| `CommanderCastsOf(Ref)` | The same for these players: "each time they've cast a commander from the command zone". |
| `PlayersLost` | "Each player who has lost the game", however and whenever that was. [CR 104.3] |
| `KeywordNumber(Keyword, Ref)` | "For each point of bushido it has": the numbers of all these abilities, together. [CR 702.45b] |
| `TimesPaidFor(Slot, Ref)` | How many times an optional cost was paid for another spell: "the number of times that spell was kicked". A multikicker cost counts each time. [CR 702.33c] |
| `WordsNoted(Slot, Ref)` | How many words were noted for it under this name with `LinkAlso`: "for each creature type noted for [that permanent]". [CR 607.2d] |
| `ModesOf(Ref)` | How many modes were chosen for a spell, and the same one each time that it was chosen. [CR 700.2, 700.2d] |
| `TimesActivated` | How many times this ability has been activated this turn, this time too. Mana abilities count as well. [CR 602.5b, 605.3] |
| `TimesLed(Ref)` | The same for this commander only, whatever it is now. [CR 903.8] |
| `StationPower(Ref)` | Their total power, or toughness for those that station with it. [CR 702.184a, 702.184c] |
| `Devotion(to?: [Color], chosen?: Slot or None, who?: Ref)` | Their devotion to these colors, or to the color chosen as `chosen`. [CR 700.5] |
| `Party(Ref)` | "The number of creatures in [their] party"; four is a full party. [CR 700.8, 700.8c] |
| `Descended(Ref)` | "The number of times [they] descended this turn". [CR 700.11] |
| `Dilemmas(Ref)` | "The number of dilemmas [they've] faced this turn". [CR 700.17] |
| `CardsIn(Zone, Ref)` | How many cards are in their graveyards, libraries, and so on. |
| `Targets` | How many targets this spell has, as chosen. |
| `GreatestNoted` | "The greatest number noted for it this turn" by `Ability::NotesExiled`, or 0. |
| `ColorCount(Ref)` | How many colors it is, added up. [CR 105.2] |
| `ColorsAmong(Ref)` | How many different colors there are among them. |
| `TypesAmong(Ref)` | How many different card types there are among them. |
| `PermanentTypesAmong(Ref)` | The same for permanent types. [CR 110.4] |
| `SpentFrom(of: Ref, from?: [Filter], snow?: true or false, colors_of?: Ref or None)` | How much of the mana spent on [of] came from sources like this: "for each mana from a Treasure spent to cast it". [CR 106.3]<br>`snow`: "Of {S}": only mana from snow sources. [CR 107.4h]<br>`colors_of`: "Of any of that spell's colors". |
| `PaidOn(Ref, Payment)` | "That much life", "if one or more permanents were sacrificed to activate it": how much of this went into casting or activating it. [CR 602.2b] |
| `TriggeringMana([ManaType])` | "For each {B} or {R} spent this way", in an ability that triggers on that, or how much mana of these types that land produced. |
| `ActivationSymbols([Color])` | "For each black mana symbol in their activation costs": only as `times` of a `CostChange` for abilities. [CR 107.4] |
| `BasicLandTypes(Ref)` | "Domain", "the number of basic land types among lands you control". [CR 305.6] |
| `CreatureTypesAmong(Ref)` | "The number of creature types among [them]". [CR 205.3m] |
| `PlaneswalkerTypesAmong(Ref)` | "The number of planeswalker types among [them]". [CR 205.3j] |
| `CounterKinds(Ref)` | "The number of different kinds of counters among [them]". [CR 122.1] |
| `AmountFor(Slot, Ref)` | "For each vote [it] received", or its share of what has been divided: see `Ballot::Each` and `Effect::Divide`, whose `slot` this is. |
| `DifferentCosts(Ref)` | "The number of different mana costs among [them]". What has none isn't counted. [CR 202.1, 202.1b] |
| `TotalToxic(Ref)` | "Its total toxic value". [CR 702.164b] |
| `ManaSpent(ManaType)` | How much of this mana was spent to cast this. [CR 601.2h] |
| `SpentOnX(ManaType)` | How much of this mana was spent on X, if the spell says what can be: see `XOnly`. None for a copy. [CR 601.2h, 707.10] |
| `SpentOn(Ref)` | "The amount of mana spent to cast [that]", or activate it. |
| `PaidWithLife` | How many Phyrexian mana symbols in the cost of the source were paid for with life. [CR 702.150a] |
| `TimesResolved` | How many times this ability has resolved this turn, including now. [CR 603.7h] |
| `Level(Ref)` | 0 without any. [CR 702.179f] Of a Class. Whatever has none is level 1. [CR 717.2b, 717.2d] |
| `FinalChapter(Ref)` | Of a Saga: the greatest number among its chapter abilities, or 0. [CR 715.2d] |
| `Speed(Ref)` |  |
| `TimesTempted(Ref)` | "[N] times" of "the Ring has tempted you [N] times this game". [CR 701.54c] |
| `DungeonsCompleted(Ref)` | How many differently named dungeons they have completed. [CR 309.7] |
| `CastBefore(Ref)` | How many spells anybody cast before this one this turn. [CR 702.40a] |
| `EarlierCasts(of: Ref, who?: Ref, what?: [Filter])` | "For each other instant and sorcery spell you've cast before it this turn": how many of those that [who] cast before this one are like that. |
| `Buried` | How many permanents were put into graveyards this turn. [CR 702.69a] |
| `ColorsSpent` | How many colors of mana were spent to cast the source. [CR 702.44a, 702.44c] |
| `ColorsSpentOn(Ref)` | The same for another spell, or the permanent that it became. [CR 702.44a] |
| `DamageTaken(Ref)` | How much damage these players have been dealt this turn, all together. [CR 702.54b] |
| `LifeLost(Ref)` | How much life they have lost this turn, all together. [CR 702.137a] |
| `Highest(Stat, Ref)` | "The greatest power among them", or the least. 0 if there are none. |
| `Lowest(Stat, Ref)` |  |
| `Different(Stat, Ref)` | How many different numbers they have: "the number of different powers among creatures you control". [CR 208.1, 202.3] |
| `Most(of: Ref, each: Value)` | "The greatest number of [cards in hand] among [those]": the greatest of these numbers, each for one of them, which is `Slot("it")`. 0 if there are none. |
| `MostOfOneType(Ref)` | "The greatest number of creatures you control that have a creature type in common". [CR 205.3m] |
| `ManaSymbols([Color], Ref)` | "The number of {R} symbols in the mana costs of [those]", or of any of these colors. A hybrid symbol counts once. [CR 107.4e, 202.1] |
| `TimesMutated(Ref)` | "The number of times this creature has mutated". [CR 702.140b, 731.2] |
| `TurnNumber` | How many turns have begun in this game. |
| `TurnsTaken(Ref)` | How many turns [who] have taken in this game, this one among them: "your first, second, or third turn of the game" is `Le, N(3)`. |
| `SoFar(Ref, SoFar)` | How often [who] have done something in this whole game. |
| `MostOfOneName(Ref)` | The greatest number of these that have the same name as one another. [CR 201.2a] |
| `TriggeringAmount` | The amount of the trigger event: damage dealt, life gained. |
| `TriggeringMost` | The greatest of these amounts, if there are several at once: "if any of those results was 10 or higher". |
| `LifeOtherwise` | In a replacement effect about losing life: what that player's life total would be after everything else that happens at the same time. [CR 120.4d] |
| `AttackedWith(Ref)` | How many creatures they attacked with this turn. [CR 608.2i] |
| `Activations(who?: Ref, what?: [Filter])` | How many activated abilities of [what] [who] have activated this turn, mana abilities among them. "The first activated ability of an artifact you activate each turn" is `Compare(Activations(..), Eq, N(0))`. [CR 602.2, 605.3] |
| `HowOften(when: When, during?: During)` | How many times something has happened: "the number of [creatures that died] this turn", as they were then and wherever they are now. Whatever a triggered ability can wait for can be asked, except for what counts by itself (`first`, `exactly`) and for steps. [CR 608.2i] |
| `HowMany(when: When, during?: During)` | How many different ones have done it, each counted once: "three or more sources you controlled dealt damage this turn". [CR 608.2i] |
| `NumberOf(Slot, Ref)` | The number that this player chose secretly. See `Effect::ChooseNumber`. |
| `HowMuch(when: When, during?: During, of_one?: true or false, to_one?: true or false)` | The same, but all the amounts together: "the amount of [life you gained] this turn". [CR 608.2i]<br>`of_one`: Only those of the one with the most: "a source you controlled dealt 5 or more damage this turn".<br>`to_one`: Only what one of them did to one other: "the greatest amount of damage dealt by a source to a permanent or player". |
| `TotalOf(stat: Stat, when: When, during?: During)` | A number of what it happened to, as it was then, all together: "the total power of [creatures that died] this turn". [CR 608.2i] |
| `Divided` | This recipient's share of the amount divided on announcement. [CR 601.2d] |
| `Sum([Value])` |  |
| `Max([Value])` | The greatest of these: "minus N, but not less than 0" is `Max([.., N(0)])`. |
| `Min([Value])` | The least of these. |
| `If(Condition, Value, Value)` | The first number if that is so, otherwise the second. [CR 601.2c] |
| `Times(number, Value)` |  |
| `Product([Value])` |  |

See [Color](#color), [Condition](#condition), [During](#during), [Filter](#filter), [Keyword](#keyword), [ManaType](#manatype), [Payment](#payment), [Ref](#ref), [Rolls](#rolls), [SoFar](#sofar), [Stat](#stat), [StickerKind](#stickerkind), [Total](#total), [When](#when), [Zone](#zone).

## Keyword

The word for a keyword ability.

| | |
|---|---|
| `Deathtouch` | [CR 702.2] |
| `Defender` | [CR 702.3] |
| `DoubleStrike` | [CR 702.4] |
| `Cycling` | "Cycling [cost]". [CR 702.29] |
| `Typecycling` | "[Type]cycling [cost]", a variant of cycling. [CR 702.29e] |
| `Echo` | "Echo [cost]". [CR 702.30] |
| `Enchant` | Written as `Ability::Enchant`. [CR 702.5] |
| `Equip` | "Equip [cost]", or "equip [quality] [cost]". [CR 702.6] |
| `EquipPlaneswalker` | "Equip planeswalker [cost]". [CR 702.6e] |
| `Flanking` | [CR 702.25] |
| `Hexproof` | [CR 702.11] |
| `HexproofFrom` | "Hexproof from [quality]". [CR 702.11d] |
| `Indestructible` | [CR 702.12] |
| `Infect` | [CR 702.90] |
| `Lifelink` | [CR 702.15] |
| `Rampage` | "Rampage N". [CR 702.23] |
| `Bushido` | "Bushido N". [CR 702.45] |
| `Frenzy` | "Frenzy N". [CR 702.68] |
| `Exalted` | [CR 702.83] |
| `Annihilator` | "Annihilator N". [CR 702.86] |
| `BattleCry` | [CR 702.91] |
| `Undying` | [CR 702.93] |
| `Evolve` | [CR 702.100] |
| `Extort` | [CR 702.101] |
| `Dethrone` | [CR 702.105] |
| `Outlast` | "Outlast [cost]". [CR 702.107] |
| `Prowess` | [CR 702.108] |
| `Exploit` | [CR 702.110] |
| `Renown` | "Renown N". [CR 702.112] |
| `Devoid` | [CR 702.114] |
| `Ingest` | [CR 702.115] |
| `Myriad` | [CR 702.116] |
| `Melee` | [CR 702.121] |
| `Fabricate` | "Fabricate N". [CR 702.123] |
| `Afflict` | "Afflict N". [CR 702.130] |
| `Mentor` | [CR 702.134] |
| `Afterlife` | "Afterlife N". [CR 702.135] |
| `Decayed` | [CR 702.147] |
| `Training` | [CR 702.149] |
| `Provoke` | [CR 702.39] |
| `Soulshift` | "Soulshift N". [CR 702.46] |
| `Poisonous` | "Poisonous N". [CR 702.70] |
| `Persist` | [CR 702.79] |
| `Amplify` | "Amplify N". [CR 702.38] |
| `Modular` | "Modular N". [CR 702.43] |
| `Fading` | "Fading N". [CR 702.32] |
| `Vanishing` | "Vanishing N". [CR 702.63] |
| `CumulativeUpkeep` | "Cumulative upkeep [cost]". [CR 702.24] |
| `Sunburst` | [CR 702.44] |
| `Bloodthirst` | "Bloodthirst N". [CR 702.54] |
| `Graft` | "Graft N". [CR 702.58] |
| `Changeling` | [CR 702.73] |
| `Haunt` | [CR 702.55] |
| `Hideaway` | "Hideaway N". [CR 702.75] |
| `Miracle` | "Miracle [cost]". [CR 702.94] |
| `Soulbond` | [CR 702.95] |
| `Bestow` | "Bestow [cost]". [CR 702.103] |
| `Splice` | "Splice onto [what] [cost]". [CR 702.47] |
| `Assist` | [CR 702.132] |
| `Cipher` | [CR 702.99] |
| `Cleave` | "Cleave [cost]". What is in square brackets is `Filter::Bracketed`. [CR 702.148] |
| `Compleated` | [CR 702.150] |
| `Epic` | [CR 702.50] |
| `AuraSwap` | "Aura swap [cost]". [CR 702.65] |
| `Encore` | "Encore [cost]". [CR 702.141] |
| `Enlist` | [CR 702.154] |
| `Backup` | "Backup N". The abilities below it are what it gives to another creature. [CR 702.165] |
| `Champion` | "Champion [object]". [CR 702.72] |
| `Devour` | "Devour N". [CR 702.82] |
| `DevourQuality` | "Devour [quality] N", a variant of devour. [CR 702.82c] |
| `Unleash` | [CR 702.98] |
| `Tribute` | "Tribute N". [CR 702.104] |
| `Riot` | [CR 702.136] |
| `Ravenous` | [CR 702.156] |
| `Buyback` | "Buyback [cost]". [CR 702.27] |
| `Kicker` | "Kicker [cost]". [CR 702.33] |
| `StickerKicker` | "Sticker kicker [cost]", a variant of kicker. [CR 702.33h] |
| `Multikicker` | "Multikicker [cost]", a variant of kicker. [CR 702.33c] |
| `Flashback` | "Flashback [cost]". [CR 702.34] |
| `JumpStart` | [CR 702.133] |
| `Fuse` | The keyword ability itself does nothing: the rules ask for it. [CR 702.102] |
| `Aftermath` | On the right half of a split card. [CR 702.127] |
| `Disturb` | "Disturb [cost]". [CR 702.146] |
| `MoreThanMeetsTheEye` | "More Than Meets the Eye [cost]". [CR 702.162] |
| `Daybound` | The rules turn it as it becomes night, or day. [CR 702.145b, 702.145c, 702.145d] |
| `Nightbound` | [CR 702.145e, 702.145f, 702.145g] |
| `Craft` | "Craft with [what] [cost]", `n` of them. [CR 702.167] |
| `LevelUp` | "Level up [cost]". The level symbols of the card are `Ability::Static`, with the abilities, power, and toughness beside them; everything else works as on any card. [CR 107.8, 107.8a, 107.8b, 702.87, 711.2a, 711.2b, 711.4, 711.5, 711.6] |
| `ClassLevel` | "[Cost]: Level N": the activated ability. What the Class has from that level on is `Ability::Static`, and what it always has is written like on any card. [CR 107.16, 107.16a, 717.2, 717.3] |
| `Solved` | "Solved — [ability]". "To solve" is a triggered ability that makes it `Designation::Solved`. [CR 702.169, 720.3a] |
| `Station` | The station symbols are `Ability::Static`. [CR 702.184, 722.2a, 722.2b, 722.2c, 722.4] |
| `Chapter` | "{rN} — [effect]", with that as the spell ability `ability`. One for each number. [CR 107.15, 715.2, 715.2c] |
| `Visit` | [CR 702.159] |
| `ReadAhead` | [CR 702.155] |
| `LivingMetal` | [CR 702.161] |
| `Retrace` | [CR 702.81] |
| `Escape` | "Escape [cost]". [CR 702.138] |
| `Evoke` | "Evoke [cost]". [CR 702.74] |
| `Dash` | "Dash [cost]". [CR 702.109] |
| `Blitz` | "Blitz [cost]". [CR 702.152] |
| `Spectacle` | "Spectacle [cost]". [CR 702.137] |
| `Surge` | "Surge [cost]". [CR 702.117] |
| `Rebound` | [CR 702.88] |
| `Storm` | [CR 702.40] |
| `Gravestorm` | [CR 702.69] |
| `Replicate` | "Replicate [cost]". [CR 702.56] |
| `Conspire` | [CR 702.78] |
| `Casualty` | "Casualty N". [CR 702.153] |
| `Demonstrate` | [CR 702.144] |
| `Cascade` | [CR 702.85] |
| `Ripple` | "Ripple N". [CR 702.60] |
| `SplitSecond` | [CR 702.61] |
| `Affinity` | "Affinity for [what]". [CR 702.41] |
| `Undaunted` | [CR 702.125] |
| `Convoke` | [CR 702.51] |
| `Delve` | [CR 702.66] |
| `Improvise` | [CR 702.126] |
| `Bargain` | [CR 702.166] |
| `Entwine` | "Entwine [cost]". [CR 702.42] |
| `Escalate` | "Escalate [cost]". [CR 702.120] |
| `Spree` | The costs are those of the modes. [CR 702.172] |
| `Tiered` | The costs are those of the modes. [CR 702.183] |
| `Prowl` | "Prowl [cost]". [CR 702.76] |
| `Freerunning` | "Freerunning [cost]". [CR 702.173] |
| `Overload` | "Overload [cost]". [CR 702.96] |
| `Mutate` | "Mutate [cost]". [CR 702.140] |
| `Awaken` | "Awaken N—[cost]". [CR 702.113] |
| `Emerge` | "Emerge [cost]". [CR 702.119] |
| `EmergeFrom` | "Emerge from [what] [cost]", a variant of emerge. [CR 702.119b] |
| `Offering` | "[What] offering". [CR 702.48] |
| `Madness` | "Madness [cost]". [CR 702.35] |
| `Ninjutsu` | "Ninjutsu [cost]". [CR 702.49] |
| `CommanderNinjutsu` | "Commander ninjutsu [cost]". [CR 702.49d] |
| `Partner` | How a deck can have two commanders. These are the ones without a name of their own, those with the name of another card as `what`, and those of the form "partner—[text]". [CR 702.124a, 702.124f, 702.124h, 702.124i, 702.124j] |
| `PartnerWith` |  |
| `CharacterSelect` |  |
| `FatherAndSon` |  |
| `FriendsForever` |  |
| `Survivors` |  |
| `ChooseABackground` | [CR 702.124k] |
| `DoctorsCompanion` | [CR 702.124m] |
| `Dredge` | "Dredge N". [CR 702.52] |
| `Transmute` | "Transmute [cost]". [CR 702.53] |
| `Forecast` | "Forecast — [activated ability]". [CR 702.57] |
| `Recover` | "Recover [cost]". [CR 702.59] |
| `Transfigure` | "Transfigure [cost]". [CR 702.71] |
| `Reinforce` | "Reinforce N—[cost]". [CR 702.77] |
| `Unearth` | "Unearth [cost]". [CR 702.84] |
| `Scavenge` | "Scavenge [cost]". [CR 702.97] |
| `Embalm` | "Embalm [cost]". [CR 702.128] |
| `Eternalize` | "Eternalize [cost]". [CR 702.129] |
| `Harmonize` | "Harmonize [cost]". [CR 702.180] |
| `Mayhem` | "Mayhem [cost]". [CR 702.187b] |
| `MayhemFree` | "Mayhem" without a cost. [CR 702.187c] |
| `WebSlinging` | "Web-slinging [cost]". [CR 702.188] |
| `Absorb` | "Absorb N". [CR 702.64] |
| `Fortify` | "Fortify [cost]". [CR 702.67] |
| `UmbraArmor` | [CR 702.89] |
| `LivingWeapon` | [CR 702.92] |
| `ForMirrodin` | "For Mirrodin!" [CR 702.163] |
| `JobSelect` | [CR 702.182] |
| `Crew` | "Crew N". [CR 702.122] |
| `Saddle` | "Saddle N". [CR 702.171] |
| `Reconfigure` | "Reconfigure [cost]". [CR 702.151] |
| `Mobilize` | "Mobilize N". [CR 702.181] |
| `Squad` | "Squad [cost]". [CR 702.157] |
| `Offspring` | "Offspring [cost]". [CR 702.175] |
| `Impending` | "Impending N—[cost]". [CR 702.176] |
| `Boast` | "Boast — [activated ability]". [CR 702.142] |
| `Exhaust` | "Exhaust — [activated ability]". [CR 702.177] |
| `Ascend` | [CR 702.131] |
| `Storied` | [CR 702.195] |
| `StartYourEngines` | "Start your engines!" [CR 702.179] |
| `MaxSpeed` | "Max speed — [ability]". [CR 702.178] |
| `Infinity` | "∞ — [ability]". [CR 702.186] |
| `Firebending` | "Firebending N". [CR 702.189] |
| `Sneak` | "Sneak [cost]". [CR 702.190] |
| `Increment` | [CR 702.191] |
| `Paradigm` | [CR 702.192] |
| `PowerUp` | "Power-up — [activated ability]". [CR 702.193] |
| `Teamwork` | "Teamwork N". [CR 702.194] |
| `BeamMeUp` | "Beam me up [cost]". [CR 702.196] |
| `Gift` | "Gift a [something]", with what the promised player, `PaidWith("Gift")`, gets as the effects of `ability`. [CR 702.174] |
| `Suspend` | "Suspend N—[cost]". [CR 702.62] |
| `SuspendOnly` | Suspend without a number or a cost, as effects give it to a card in exile. |
| `Foretell` | "Foretell [cost]". [CR 702.143] |
| `Plot` | "Plot [cost]". [CR 702.170] |
| `Warp` | "Warp [cost]". [CR 702.185] |
| `Phasing` | [CR 702.26] |
| `Banding` | [CR 702.22] |
| `BandsWithOther` | "Bands with other [quality]". [CR 702.22b] |
| `Protection` | "Protection from [quality]", or from everything without one. [CR 702.16] |
| `Shroud` | [CR 702.18] |
| `Toxic` | "Toxic N". [CR 702.164] |
| `Wither` | [CR 702.80] |
| `Landwalk` | Written as `Ability::Landwalk`. [CR 702.14] |
| `Morph` | Written as `Ability::Morph`. [CR 702.37] |
| `Megamorph` | A variant of morph. [CR 702.37b] |
| `Disguise` | Written as `Ability::Morph`, too. [CR 702.168] |
| `Ward` | "Ward [cost]". [CR 702.21] |
| `Fear` | [CR 702.36] |
| `FirstStrike` | [CR 702.7] |
| `Flash` | [CR 702.8] |
| `Flying` | [CR 702.9] |
| `Haste` | [CR 702.10] |
| `Horsemanship` | [CR 702.31] |
| `Intimidate` | [CR 702.13] |
| `Menace` | [CR 702.111] |
| `Reach` | [CR 702.17] |
| `Shadow` | [CR 702.28] |
| `Skulk` | [CR 702.118] |
| `SpaceSculptor` | [CR 702.158] |
| `Trample` | [CR 702.19] |
| `TrampleOverPlaneswalkers` | [CR 702.19c] |
| `Vigilance` | [CR 702.20] |

## PowerUse

What a creature's power is used for.

| | |
|---|---|
| `AssignDamage` |  |
| `Station` |  |
| `Crew` | Crewing a Vehicle. [CR 702.122a] |
| `Saddle` | [CR 702.171a] |

## HasteUse

What haste is good for.

| | |
|---|---|
| `Attack` |  |
| `Activate` | Activating abilities with {T} or {Q} in the cost. |

## When

A trigger event. Filters are matched with the ability's controller as "you". What happens can be one event for one ability and several for another. [CR 700.1]

| | |
|---|---|
| `AnyOf([When])` | "Whenever [this] or [that]": a single ability that any of these triggers. Not for state triggers, mana abilities, and those that trigger on other abilities. |
| `Moves(what?: [Filter], from?: Zone or None, to?: Zone or None, resolving?: true or false, unplayed?: true or false, by?: Ref or None, put_by?: Ref or None)` | An object changes zones: enters, dies, leaves. [CR 603.6, 700.4, 700.15]<br>`resolving`: "During its resolution", of an instant or sorcery. [CR 702.55a]<br>`unplayed`: "Without being played", of a land. [CR 305.4]<br>`by`: "[Whose] spell or ability" does it, rather than the rules or somebody who pays a cost.<br>`put_by`: "Whenever [a player] puts [what] onto the battlefield": by playing a land, with a permanent spell, or because an effect says so. Under whose control it is doesn't matter. "That player" is `TriggeringPlayer`. [CR 110.2a, 305.1] |
| `Step(step: Step, whose: Ref, first?: true or false)` | "At the beginning of [whose] [step]". [CR 603.2b, 703.1a]<br>`first`: "The first [step] each turn". |
| `MainPhase(whose: Ref, nth: number)` | "At the beginning of [whose] [second] main phase", counting those of this turn, whatever kind they are. [CR 505.1b] |
| `Casts(who: Ref, what?: [Filter])` | "Whenever [who] casts [what]". [CR 601.2i] |
| `Copies(who: Ref, what?: [Filter])` | "Whenever [who] copies [what]", a spell: once for each copy, which is what this is about. "Cast or copy" is `AnyOf`. [CR 707.10] |
| `TargetsChosen(what?: [Filter], new_but_by?: [Filter] or None)` | "Whenever [what] is put onto the stack", a spell or ability that has targets: once they are chosen. It isn't about targets that change. Not of the past. [CR 601.2c, 602.2b, 603.3d]<br>`new_but_by`: "Whenever a player chooses one or more targets" for [what]: also other ones for something that had some, or for a copy, unless the source of what changes them is like this. A copy that keeps those it has isn't meant then. [CR 115.7, 707.10c] |
| `Loses(who?: [Filter])` | "Whenever a player loses the game." [CR 603.9] |
| `Discards(who?: Ref, what?: [Filter], caused_by?: Ref or None)` | "Whenever [who] discards [what]", which is where it was put by then. Cycling one is discarding it. [CR 701.9, 702.29d]<br>`caused_by`: "A spell or ability [they] control causes [who] to discard". |
| `Mills(who?: Ref, what?: [Filter])` | "Whenever [who] mills [what]", which is where it was put by then. [CR 701.17] |
| `Sacrifices(who: Ref, what: [Filter])` | "Whenever [who] sacrifices [what]". [CR 603.10a, 701.21] |
| `Countered(what: [Filter], by?: Ref or None)` | "Whenever [what] is countered". [CR 603.10e, 701.6]<br>`by`: By a spell or ability that one of these controls. |
| `Destroyed(what: [Filter], by?: Ref or None)` | "Whenever a spell or ability [by] control destroys [what]", whatever happens to that instead of going to a graveyard. The player is who controls that spell or ability. [CR 701.8b] |
| `Unattached(what: [Filter])` | "Whenever [what] becomes unattached from a permanent", also because one of them leaves the battlefield. The other party is what it was attached to. [CR 603.10c, 701.3d] |
| `Attached(what: [Filter], to?: [Filter])` | "Whenever [what] becomes attached to [to]", also as it enters. The other party is what it is attached to now. [CR 303.4f, 701.3a, 701.3b] |
| `Attacks(what: [Filter], whom?: [Filter], alone?: true or false, first?: true or false, with?: [Filter])` | "Whenever [what] attacks". [CR 508.3a]  The player this is about is the defending player, the other party what is attacked.<br>`whom`: "Attacks [whom]": players, planeswalkers, or battles.<br>`alone`: "Attacks alone", or if it says whom, "attacks [a player] alone". [CR 506.5, 506.6]<br>`first`: "For the first time each turn".<br>`with`: "[It] and at least one other [with] attack". |
| `AttacksWith(who?: Ref, what?: [Filter], whom?: [Filter], least?: number, power?: number or None)` | "Whenever [who] attacks [with n or more [what]]", or with `whom`, "[who] attacks [whom]" and "[whom] is attacked", once for each of those. The player this is about is the attacking one, the other party what is attacked, the amount the number of creatures. [CR 508.3b, 508.3d, 508.3e]<br>`power`: "With creatures with total power 6 or greater". |
| `Blocks(what: [Filter], whom?: [Filter], each?: true or false, least?: number, exactly?: number or None, alone?: true or false)` | "Whenever [what] blocks [n or more creatures]", or if `each`, "blocks a [whom]", once for each of those, which are the other party. [CR 509.3a, 509.3b, 509.3e]<br>`exactly`: "Blocks exactly [n] creatures", instead of `least`. That can also come about because one is removed. [CR 509.3e]<br>`alone`: "Blocks alone": no other creature was declared as a blocker. [CR 506.5] |
| `BecomesBlocked(what: [Filter], by?: [Filter], each?: true or false, least?: number, exactly?: number or None)` | "Whenever [what] becomes blocked [by n or more creatures]", or if `each`, "becomes blocked by a [by]". [CR 509.3c, 509.3d, 509.3e]<br>`exactly`: "By exactly [n] creatures", instead of `least`. That can also come about because one is removed. [CR 509.3e] |
| `Unblocked(what: [Filter])` | "Whenever [what] attacks and isn't blocked". [CR 508.3f, 509.3g] |
| `Targeted(what: [Filter], by?: [Filter])` | "Whenever [what] becomes the target of [by]". [CR 601.2c] |
| `LosesControl(who: Ref, what: [Filter])` | "When [who] loses control of [what]", also because it leaves the battlefield. The player this is about is the one who lost it. [CR 603.10d] |
| `GainsControl(who: Ref, what: [Filter])` | "When [who] gains control of [what] from another player". The player this is about is the one who has it now. [CR 603.2] |
| `TurnedFaceUp(what: [Filter], by?: Ref or None)` | "Whenever [what] is turned face up", or "whenever [who] turns [what] face up", as a special action or with an effect of theirs. The latter not of the past. [CR 708.8]<br>`by`: "You turned it face up": who did, by a special action or an effect of theirs. |
| `Mutates(what: [Filter])` | "Whenever [what] mutates". [CR 702.140d] |
| `Transforms(what: [Filter])` | "Whenever [what] transforms", or "transforms into [what]": what it is afterwards. [CR 701.27f] |
| `TappedForMana(what: [Filter], kind?: ManaType or None, chosen?: Slot or None)` | "Whenever [what] is tapped for mana". [CR 106.12a]<br>`kind`: "For {U}", if it says so.<br>`chosen`: "For mana of the chosen color". |
| `AddsMana(who?: Ref, what?: [Filter], kind?: ManaType or None, chosen?: Slot or None, ability?: true or false)` | "Whenever a spell or ability of [what] causes [who] to add mana", whether or not anything was tapped for it. [CR 605.1b]<br>`kind`: "One or more {U}", if it says so.<br>`chosen`: "Of the chosen color".<br>`ability`: "Whenever a mana ability of [what] resolves", and not another spell or ability. |
| `Damage(source: [Filter], to?: [Filter], combat_only?: true or false, combat?: true or false or None)` | "Whenever [source] deals [combat] damage to [to]", or to anything if it is empty. The amount is `Value::TriggeringAmount`. [CR 120.9]<br>`combat`: "Noncombat damage" if it is false. |
| `Excess(what: [Filter], combat?: true or false or None)` | "Whenever [what] is dealt excess [combat] damage". The amount is the excess. [CR 120.10] |
| `Prevented(to: [Filter])` | "Whenever damage that would be dealt to [to] is prevented". [CR 615.13] |
| `GainsLife(who: Ref, by?: [Filter] or None)` | `by`: "Whenever [a white instant spell] causes [who] to gain life", with its costs or its instructions. Not of the past. |
| `LosesLife(who: Ref, paid?: true or false)` | `paid`: "Whenever [who] pays life". [CR 119.4] |
| `Draws(who: Ref, what?: [Filter], but_first?: true or false, only_first?: true or false)` | `what`: "Draws [a card with the chosen name]". Not of the past, and not with the other two.<br>`but_first`: "Except the first one they draw in each of their draw steps". Not of the past.<br>`only_first`: "The first card they draw during each of their draw steps". Not of the past. |
| `Searches(who: Ref)` | "Whenever [who] searches their library". |
| `Flips(who: Ref, won?: true or false or None)` | "Whenever [who] flips a coin", or wins or loses a flip. [CR 705.2] |
| `Rolls(who: Ref, result?: number or None, highest?: true or false, natural?: number or None)` | "Whenever [who] rolls a die", or with `together`, one or more dice; or whenever the result is this. The result is `TriggeringAmount`, all together if there are several. [CR 706.2]<br>`highest`: "A die's highest natural result": what the die shows, whatever is added to it. [CR 706.2]<br>`natural`: "A natural 20": what the die shows. [CR 706.2] |
| `RollsPlanarDie(who: Ref, face?: PlanarFace or None)` | "Whenever [who] rolls [face] on the planar die". [CR 901.8] |
| `Expends(who: Ref, n: number)` | "Whenever [who] expends [n]". [CR 700.14] |
| `PutsSticker(who: Ref, kind?: StickerKind or None, on?: [Filter])` | "Whenever [who] puts a sticker on [that]", of this kind if it says so. [CR 123.3] |
| `Shuffles(who: Ref, own?: true or false)` | "Whenever [who] shuffles their library". [CR 701.24e]<br>`own`: "Whenever a spell or ability causes its controller to shuffle". |
| `PhasesOut(what: [Filter])` | "Whenever [what] phases out". [CR 603.10b] |
| `PhasesIn(what: [Filter])` | "Whenever [what] phases in". |
| `Tapped(what: [Filter], by?: Ref or None)` | "Whenever [what] becomes tapped". [CR 603.2e]<br>`by`: "Whenever you tap [what]", also to pay for something or to attack. |
| `Untapped(what: [Filter])` | "Whenever [what] becomes untapped", which is what inspired abilities are about. [CR 207.2c, 603.2e] |
| `CountersPut(kind?: CounterKind or None, what: [Filter], by?: Ref or None, nth?: number or None, each?: true or false)` | "Whenever one or more [kind] counters are put on [what]", or on a player. [CR 122.6]<br>`by`: Who puts them there, if that matters.<br>`nth`: "When the nth counter is put". [CR 122.7]<br>`each`: "Whenever a counter is put": once for each of them, and not for "one or more". [CR 603.2c] |
| `Regenerates(what: [Filter])` | "Whenever [what] regenerates": it would have been destroyed. [CR 701.19a] |
| `Voted` | "Whenever players finish voting." See `VotedLike`. Not of the past. [CR 701.38d] |
| `Resolves(what: [Filter])` | "Whenever [what] resolves", of an ability: its instructions have been followed, and it has left the stack. Not of the past. [CR 608.2p] |
| `FinalChapterTriggers(of: [Filter])` | "Whenever the final chapter ability of [of] triggers." [CR 603.3b, 715.2d] |
| `UnlocksThis(half?: number)` | "When you unlock this door": the half that this ability is on. [CR 709.5h]<br>`half`: Which half that is, from 0. Filled in when the card is read. |
| `UnlocksDoor(who?: Ref)` | "Whenever [who] unlocks a door". [CR 709.5h] |
| `FullyUnlocks(who?: Ref, what?: [Filter])` | "Whenever [who] fully unlocks [what]". [CR 709.5i] |
| `TimeChanges` | "Whenever day becomes night or night becomes day". [CR 732.1a] |
| `Takes(who: Ref, title: Title)` | "Whenever [who] becomes the monarch", "whenever [who] takes the initiative". |
| `Room(name: text, leads_to?: [text])` | What a room of a dungeon has: "when you move your venture marker into this room". The first one is the topmost room. [CR 309.4, 309.4c] |
| `CompletesDungeon(who: Ref)` | "Whenever [who] completes a dungeon". [CR 309.7] |
| `BecomesLevel(what: [Filter], n: number)` | "When [what] becomes level N". [CR 717.2a] |
| `CountersRemoved(kind?: CounterKind or None, what: [Filter], each?: true or false, by?: Ref or None)` | "Whenever one or more [kind] counters are removed from [what]", also by damage and to pay costs. The amount is how many. [CR 120.3c, 606.4]<br>`each`: "Whenever a counter is removed": once for each of them. [CR 603.2c]<br>`by`: Who removes them, if that matters. |
| `LastCounterRemoved(kind: CounterKind, what: [Filter], by?: Ref or None)` | "When [by] removes the last [kind] counter from [what]". |
| `UpkeepPaid(what: [Filter], paid: true or false)` | "Whenever [this]'s cumulative upkeep is paid", or isn't. `TriggeringMana` counts what mana was spent. [CR 702.24a] |
| `Does(act: Act, who?: Ref, what?: [Filter], to?: [Filter], first?: true or false)` | "Whenever [who] [does a keyword action]", or "whenever [what] explores". The amount is the number. (CR 701)<br>`to`: What it was done to, or, for championing, by.<br>`first`: "For the first time each turn", of crewing and saddling. |
| `Activates(who?: Ref, what?: [Filter], word?: Keyword or None, loyalty?: true or false, mana?: true or false, tap?: true or false or None)` | "Whenever [who] activates a [boast] ability", or "whenever [what] boasts". The object is its source, the other party the ability on the stack, so that it can be copied. Without a `word`, "an ability that isn't a mana ability". [CR 602.1c, 602.2b, 702.142b]<br>`loyalty`: "A loyalty ability". [CR 606.1]<br>`mana`: "An ability", so mana abilities too. Only permanents can wait for those. [CR 602.2, 605.3]<br>`tap`: "Without {T} in its activation cost", or if this is true, with it. [CR 602.1a] |
| `PlaysLand(who?: Ref, what?: [Filter], from?: [Zone])` | "Whenever [who] plays [a land that is what]". Together with `Casts` that is "plays a card". [CR 305.1, 601.1a]<br>`from`: From one of these zones, or from any if it is left out. |
| `PlaysThisWay(who?: Ref)` | "When you do", after "you may play [these cards]" of a `MayPlayFrom` of this source: that player, or whoever its `who` is, plays a card because of it. [CR 603.12a] |
| `State(Condition)` | A state trigger. [CR 603.8, 704.1a] |
| `StateOf([Filter])` | "Whenever [a creature] has [four or more fuse counters on it]": for each of them by itself, which is `Triggering`. [CR 603.8] |
| `Triggers(When)` | "Whenever [event] causes a triggered ability to trigger". [CR 603.3b] |
| `TriggersOwn(When)` | "Whenever a creature [entering] causes a triggered ability of that creature to trigger". `Triggering` is that ability. [CR 603.3b] |

See [Act](#act), [Condition](#condition), [Filter](#filter), [Keyword](#keyword), [ManaType](#manatype), [PlanarFace](#planarface), [Ref](#ref), [Step](#step), [StickerKind](#stickerkind), [Title](#title), [Zone](#zone).

## HandSize

| | |
|---|---|
| `Is(Value)` |  |
| `Change(Value)` | Increased by this, or reduced if it is negative. |
| `Unlimited` |  |

See [Value](#value).

## Affected

The spells or abilities that something is about. The player casting or activating them is `Ref::TriggeringPlayer`.

| | |
|---|---|
| `This` | "This spell". [CR 113.6d] |
| `Spells(cast_by?: Ref or None, what?: [Filter], from?: [Zone], paid?: Slot or None)` | "[what] spells [cast_by] casts", or anybody. Targets are asked about with `Filter::Targets`.<br>`from`: "Cast from graveyards or from exile": from any zone if it doesn't say.<br>`paid`: "Flashback costs", "blitz costs": spells for which the cost with this name is paid. |
| `Next(like?: [Filter])` | The spell that `Effect::NextSpell` is about: any that it could be, until one has been cast. [CR 611.2f]<br>`like`: The effect's own `what`, filled in when it begins. |
| `Abilities(activated_by?: Ref or None, of?: [Filter], mana?: true or false, only_mana?: true or false, loyalty?: true or false, but_loyalty?: true or false, word?: Keyword or None, targets?: [Filter], first?: true or false, tap?: true or false)` | "Activated abilities of [of] that [activated_by] activates", of anything if `of` is empty.<br>`mana`: False if it says "unless they're mana abilities".<br>`only_mana`: "Mana abilities of [of]": no others.<br>`loyalty`: Only loyalty abilities.<br>`but_loyalty`: Not loyalty abilities: "unless they're loyalty abilities".<br>`word`: "Cycling abilities", "equip costs". [CR 702.29f]<br>`targets`: "That target [this]": one of its targets is like this. Only for what they cost.<br>`first`: "The first activated ability you activate each turn that targets [this]".<br>`tap`: "Activated abilities with {T} in their costs". |
| `OwnGiven` | "Those abilities": the activated ones that this has given itself, or that the effect has given that gave it this rule too. [CR 613.1f] |
| `Special(of: SpecialCost, by?: Ref or None, what?: [Filter])` | "Unlock costs you pay", "plotting cards from your hand". Only for what they cost. [CR 116.2k, 116.2m, 118.7] |

See [Filter](#filter), [Keyword](#keyword), [Ref](#ref), [SpecialCost](#specialcost), [Zone](#zone).

## ManaType

The six types of mana. [CR 106.1b]

One of `White`, `Blue`, `Black`, `Red`, `Green`, `Colorless`.

## MayPlay

"[Until ...,] you may play [these exiled cards]". [CR 601.3]

| | |
|---|---|
| `what: Ref` |  |
| `from?: Zone` | Where they are: in exile, if nothing else is said. "From among the milled cards" is `Graveyard`, whoever's it is. |
| `milled?: true or false` | "From among those cards", which were milled: wherever that has put them, as long as everybody can see them there, whatever `from` says. [CR 701.17c] |
| `by_owner?: true or false` | "Its owner may", whoever says so. |
| `once?: true or false` | "You may cast *a* spell from among those cards", or "play a card": one, and then this lets them play no other. For lasting effects. |
| `most?: number or None` | "You may play up to [n] of those cards", lands among them. |
| `later?: true or false` | Only after the turn in which this effect began. [CR 702.143a, 702.170d, 702.185a] |
| `only_if?: Condition or None` | With the player who would play it as `You`. |
| `paying?: [Cost] or None` | "By paying [cost] rather than its mana cost": only this way. [CR 118.9] |
| `word?: Keyword or None` | "For any [foretell] cost it has". [CR 702.143d] |
| `any_mana?: true or false` | "And mana of any type can be spent to cast it." [CR 609.4b] |
| `colorless_as_any?: true or false` | "And you may spend colorless mana as though it were mana of any color to cast it." [CR 609.4b] |
| `name?: Slot or None` | Whether it was cast like this is asked with `Condition::Paid(name)`, also in the `paid` of `Affected::Spells`: "a spell cast this way costs {2} more". |

See [Condition](#condition), [Cost](#cost), [Keyword](#keyword), [Ref](#ref), [Zone](#zone).

## Spending

What mana is spent on. [CR 106.6]

| | |
|---|---|
| `Cast([Filter])` | "To cast [filters] spells". |
| `Activate([Filter])` | "To activate abilities of [filters]". |
| `Word(Keyword)` | "On equip abilities": those of a keyword, whatever they are of. |
| `ForX` | "On costs that contain {X}". |
| `ForColorless` | "To pay a cost that contains {C}". |
| `Upkeep` | "To pay cumulative upkeep costs". [CR 702.24a] |
| `Special(of: SpecialCost, what?: [Filter])` | "To turn creatures face up", "to unlock doors", "to foretell cards", of what is like this. |
| `NotGeneric` | "This mana can't be spent to pay generic mana costs": on anything else. [CR 107.4b] |
| `AnyOf([Spending])` | "To cast a spell or activate an ability": one of these. |
| `AllOf([Spending])` | All of these at once, if two things say what it can be spent on. |
| `Except(Spending)` | Anything else: "this mana can't be spent to ...". |

See [Filter](#filter), [Keyword](#keyword), [SpecialCost](#specialcost).

## Special

A special action that an ability allows. [CR 116.2, 405.6d]

| | |
|---|---|
| `cost?: [Cost]` |  |
| `when: SpecialTime` |  |
| `zone?: Zone` | Where the card has to be. |
| `effects?: Effects` |  |

See [Cost](#cost), [SpecialTime](#specialtime), [Zone](#zone).

## DeckRule

An ability that changes the rules for making decks. [CR 113.6n]

| | |
|---|---|
| `CanBeCommander` | "[This] can be your commander." [CR 903.3a] |
| `Copies(number or None)` | "A deck can have any number of cards named [this]", or up to so many. |
| `OnlyForAnte` | "Remove this card from your deck before playing if you're not playing for ante." [CR 407.3] |
| `AnyIdentity([Filter])` | "A deck with this commander can have [these] cards of any color identity." |
| `OneMoreColor([Filter])` | "The color identity of [these] cards in your deck can include one color of your choice not in your commander's color identity." |
| `NoMaximum` | "A deck with this commander has no maximum deck size." |
| `FewerCards(number)` | "Your minimum deck size is reduced by [this many]." [CR 315.5a] |

See [Filter](#filter).

## Together

What several things have to be like together to be chosen. Whatever is so for all of them is so for some of them.

| | |
|---|---|
| `DifferentNames` | "With different names". What has none doesn't share it. [CR 201.2b] |
| `SameName` | "With the same name". [CR 201.2a] |
| `DifferentPlayers` | "Controlled by different players", or owned if they aren't permanents. |
| `SamePlayer` | "Controlled by the same player", or "from a single graveyard". |
| `Different(Stat)` | "With different powers". |
| `Same(Stat)` | "With the same mana value". |
| `Total(Stat, Cmp, Value)` | "With total power 10 or less". Only `Le` and `Lt`: more must not make it right again. |
| `ShareCreatureType` | "That share a creature type": one that all of them have. |
| `ShareLandType` | "That share a land type". |
| `ShareCardType` | "That share a card type". [CR 205.2a] |
| `ShareColor` | "That share a color". |
| `OneEach([[Filter]])` | "A creature card and/or a land card", "one of each basic land type": each of them can stand for another one of these. |

See [Cmp](#cmp), [Filter](#filter), [Stat](#stat), [Value](#value).

## AsThoughFlash

"You may cast [of] as though it had flash [if only_if / if you pay {2} more]."

| | |
|---|---|
| `of: Affected` |  |
| `cost?: [Cost]` | An additional cost, if it is cast when only this allows it. [CR 601.3c] |
| `only_if?: Condition or None` | May be about choices, such as X or the targets. [CR 601.3b] |

See [Affected](#affected), [Condition](#condition), [Cost](#cost).

## Activated

"[Cost]: [Effect.]" [CR 113.3b, 602.1]

| | |
|---|---|
| `cost: [Cost]` |  |
| `body: Body` |  |
| `sorcery_speed?: true or false` | "Activate only as a sorcery." [CR 602.1b, 602.5d] |
| `as_instant?: true or false` | "Activate only as an instant." This matters for mana abilities, which could otherwise be activated without priority. [CR 602.5e] |
| `anybody?: true or false` | "Any player may activate this ability." [CR 602.2] |
| `per_turn?: number or None` | "Activate only once each turn" and the like. [CR 602.5b] |
| `once?: true or false` | "Activate only once." [CR 602.5b, 702.177a] |
| `only_if?: Condition or None` | "Activate only [if ...]." [CR 602.1b, 602.5] |
| `zone?: Zone` | Where it can be activated from. [CR 113.6, 113.6b, 113.6j] |
| `x?: Value or None` | "X is ...", which its controller then doesn't choose. It can depend on the first targets. [CR 107.3c] |
| `x_as_paid?: true or false` | X stays what it was before the cost was paid: "for each counter removed this way", if all of them are removed. [CR 602.2b] |
| `opponent?: Slot or None` | "An opponent", chosen as it is activated, and referred to as this slot. |
| `costs?: [CostChange]` | "This ability costs {1} less to activate for each [thing]", in whatever zone it works. They can ask about its targets. [CR 601.2f, 602.2b] |
| `only_mana?: Slot or None` | "Spend only mana of the chosen color to activate this ability": the color with this name. Without one it can't be paid for. [CR 602.1b, 607.2d] |
| `instead?: [Filter]` | "For each mana in this ability's activation cost, you may tap [one of these] rather than pay that mana." [CR 118.9] |

See [Body](#body), [Condition](#condition), [Cost](#cost), [CostChange](#costchange), [Filter](#filter), [Value](#value), [Zone](#zone).

## Triggered

"When/Whenever/At [event], if [condition], [effect]." [CR 113.3c, 603.1]

| | |
|---|---|
| `when: When` |  |
| `only_if?: Condition or None` | The intervening "if". [CR 603.4] |
| `provided?: Condition or None` | What is so as the event happens, without an "if": "attacks while saddled", "your second card each turn". It isn't asked again as the ability resolves. [CR 603.2, 603.4] |
| `body: Body` |  |
| `zone?: Zone` |  |
| `together?: true or false` | "One or more": simultaneous events make it trigger once. [CR 603.2c] |
| `by_controller?: true or false` | "One or more [creatures] a player controls": once for each of these players. |
| `by_player?: true or false` | "Whenever a player mills one or more": once for each player. |
| `to_all?: true or false` | Together with `together`, "whenever one or more creatures deal damage to one or more players": once for all of whom they deal it to. [CR 603.2c] |
| `least?: number or None` | Together with `together`, "is dealt 3 or more damage": only if the amounts of all that happens at once are at least this together. [CR 603.2c] |
| `per_turn?: number or None` | "This ability triggers only once each turn." |
| `once?: true or false` | "This ability triggers only once", as long as this is where it is. |
| `do_once?: true or false` | "Do this only once each turn", of something its controller may do. [CR 603.2h] |

See [Body](#body), [Condition](#condition), [When](#when), [Zone](#zone).

## Named

A keyword ability with something that differs from card to card, such as "cycling {2}" or "protection from red". [CR 702.1a]

| | |
|---|---|
| `written: Written` |  |
| `means: Ability` |  |

See [Ability](#ability), [Written](#written).

## Target

One instance of the word "target". [CR 115.1, 601.2c]

| | |
|---|---|
| `what: [Filter]` |  |
| `min?: Value` |  |
| `max?: Value` |  |
| `divide?: Value or None` | An amount divided among these targets on announcement. [CR 601.2d] |
| `up_to?: true or false` | "Distribute up to that many": how many of them is announced as well. |
| `by?: Ref or None` | "Of an opponent's choice": who chooses, if that isn't the controller. [CR 601.7, 602.3] |
| `each?: Ref or None` | "For each opponent, ... target ... that player controls": this many for each of these players, at most one. All of them are `Target(n)`. [CR 608.2f] |
| `together?: [Together]` | "With different names", "with total mana value 3 or less". They are chosen one after the other then. |
| `as_chosen?: [Filter]` | "Who controlled more creatures than you did as you activated this ability": what they have to be like only as they are chosen, neither as it resolves nor when a target is changed. [CR 601.2c, 608.2b] |
| `random?: true or false` | "Chosen at random": nobody chooses it, and each that is legal is as likely as another. Only for one target. [CR 601.2c] |

See [Filter](#filter), [Ref](#ref), [Together](#together), [Value](#value).

## Effect

One instruction of a spell or ability. `who` is a set of players, `what` a set of objects; each instruction affects all of them at once.

| | |
|---|---|
| `AddMana([ManaType])` | "Add ..." [CR 106.4] |
| `AddManaTo(who: Ref, mana: [ManaType])` | "[who] adds ..." |
| `NoteManaSpent(Slot)` | "Note the type and amount of mana spent to pay this activation cost", for a linked ability, instead of what was noted before. [CR 607.2] |
| `AddNotedMana(slot: Slot, only?: [Spending])` | "Add [this]'s last noted type and amount of mana." [CR 106.4, 607.2] |
| `AddManaCost(of: Ref, colored?: true or false)` | "Add mana equal to [of]'s mana cost". [CR 106.8, 106.9, 106.10, 106.11]<br>`colored`: "For each colored mana symbol in its mana cost, one mana of that color". |
| `AddManaOf(who?: Ref, choices: Palette, count?: Value, same?: true or false, different?: true or false, only?: [Spending], when_spent?: WhenSpent or None, keep?: Keep or None)` | "Add [count] mana" of types to choose among, in any combination, or all of one type if `same`.<br>`different`: "Two mana of different colors".<br>`only`: "Spend this mana only to". Anything goes if there is nothing here. [CR 106.6]<br>`when_spent`: "When that mana is spent to". [CR 106.6]<br>`keep`: "Until [then], you don't lose this mana as steps and phases end." |
| `Piles(what: Ref, by?: Ref, chooser?: Ref, face_down?: true or false, slot: Slot, other: Slot)` | [by] separates these into two piles, and [chooser] chooses one of them, which goes into `slot`. The other goes into `other`. [CR 700.3, 700.3a, 700.3b, 700.3c, 700.3d]<br>`face_down`: "Into a face-down pile and a face-up pile": the first one is shown to everybody, and what is in the other is known to those who know it already. [CR 700.3] |
| `Separate(what: Ref, by?: Ref, slot: Slot, other: Slot)` | Only the first half of it: "Each opponent separates the creatures they control into two piles", one player after another in a `ForEach`, before any pile is chosen. [CR 101.4, 608.2c, 700.3] |
| `ChoosePile(of: (Ref, Ref), chooser?: Ref, slot: Slot, other: Slot)` | Only the second half: one of these two piles, which are shown to the player who chooses. |
| `PutSticker(on: Ref, kinds?: [StickerKind], optional?: true or false, free?: Value or None, slot?: Slot or None, from?: Ref or None)` | "Put a sticker on" one of these that you own, which you choose, and "you may". `slot` is then what it was put on, and for `UniqueVowels` the sticker. [CR 123.3, 123.3b, 123.3c]<br>`kinds`: All kinds if there are none here.<br>`free`: "With ticket cost N or less, without paying that sticker's ticket cost."<br>`from`: "Move a sticker from [that] onto [on]". Nothing is paid for it. [CR 123.3d] |
| `Get(who?: Ref, what: Designation)` | "[who] gets the city's blessing", if they don't have it. [CR 702.131a] |
| `CountTempting(who: Ref)` | Only for the Ring: it has tempted them once more. [CR 701.54c] |
| `Take(who?: Ref, title: Title)` | "[who] becomes the monarch", "[who] takes the initiative". [CR 726.1, 727.1] |
| `Restart(leaving: Ref)` | "Restart the game, leaving in exile" these. The instructions after it are followed just before the first turn. [CR 104.6, 728.1, 728.4, 728.5] |
| `Subgame(winners: Slot)` | "Players play a Magic subgame, using their libraries as their decks." Who wins it is put in the slot. [CR 730.1] |
| `EndTurn` | "End the turn", or "end the combat phase". [CR 725.1, 725.2] |
| `EndCombatPhase` |  |
| `ControlNextTurn(who: Ref, by?: Ref, extra?: true or false)` | "You control [who] during that player's next turn", or [by] does. [CR 724.1]<br>`extra`: "After that turn, that player takes an extra turn." [CR 500.7] |
| `Venture(into?: Subtype or None)` | "Venture into the dungeon", or "into [type]". [CR 701.49] |
| `BecomeTime(TimeOfDay)` | "It becomes night." [CR 732.1] |
| `Flip(Ref)` | "Flip [this]." [CR 710.4] |
| `Merge(Ref)` | This spell merges with [what], on top of it or under it. [CR 702.140c, 731.2] |
| `Meld(what: Ref, tapped?: true or false, combat?: InCombat or None)` | "Meld them", and perhaps "it enters tapped and attacking". [CR 701.42a, 508.4] |
| `Prepare(Ref)` | "[What] becomes prepared." [CR 723.3a] |
| `Unprepare(Ref)` | "[What] becomes unprepared." [CR 723.3b] |
| `Door(what: Ref, unlock?: true or false, lock?: true or false)` | "Unlock" or "lock a door of [what]", or whichever they like: half of a Room. [CR 709.5f, 709.5g, 709.5j] |
| `BecomeLevel(what?: Ref, to: Value)` | "[This]'s level becomes N." It isn't what level counters count. [CR 702.87c, 717.2a, 717.2b] |
| `IncreaseSpeed(who?: Ref, by?: Value)` | "Increase [who]'s speed by [by]". With less than 0, "reduce it", which "can't reduce their speed below 1". [CR 702.179c] |
| `Given` | Only in the definition of a keyword: what the card says the effect is. It takes its place among the others. |
| `ActivateMana(who: Ref, what: [Filter])` | "[who] activates a mana ability of each [what] they control." |
| `TakeMana(from: Ref, to?: Ref)` | "[from] loses all unspent mana and [to] adds the mana lost this way." [CR 106.13] |
| `Damage(source?: Ref, to: Ref, amount: Value, and?: [(Ref, Value)], excess_to?: Ref or None, excess?: Slot or None, dealt?: Slot or None, total?: Slot or None)` | The source deals damage. If "each of them deals damage equal to its power", `amount` is `Power(Slot("source"))`. [CR 120.2b]<br>`and`: "And 1 damage to [that]": more that it deals at the same time.<br>`excess_to`: "Excess damage is dealt to [that] instead." [CR 120.4a]<br>`excess`: Remember "the excess damage dealt this way" as a number. [CR 120.10]<br>`dealt`: Remember what was "dealt damage this way".<br>`total`: Remember "the damage dealt this way", all of it, as a number. |
| `GainLife(who: Ref, amount: Value)` |  |
| `LoseLife(who: Ref, amount: Value, radiation?: true or false, slot?: Slot or None)` | `radiation`: "From radiation": because of the ability that comes with rad counters. [CR 729.1a]<br>`slot`: How much life is lost this way in all. |
| `SetLife(who: Ref, to: Value)` | "[who]'s life total becomes [to]." [CR 119.5] |
| `Own(who?: Ref, what: Ref)` | "[who] owns [what]" from now on, as cards for ante say. [CR 407.3] |
| `Fight(Ref, Ref)` | "Those creatures fight each other". [CR 701.14] |
| `ExchangeNumbers(Number, Number)` | "Exchange your life total with this creature's power". [CR 701.12g] |
| `ExchangeCards(what: Ref, from: Zone, with: Ref, in_zone: Zone)` | Exchange cards in one zone with cards in another, which works even if there are none in one of them, unless it is a permanent that is exchanged. If that is attached to something, the other card will be. [CR 701.12d, 701.12e, 701.12f] |
| `DoubleCounters(on: Ref, kind?: CounterKind or None)` | "Double the number of each kind of counter on [that]", or of one kind. [CR 701.10e] |
| `ExchangeLife(Ref)` | Two players exchange life totals. [CR 119.7, 119.8] |
| `RedistributeLife(Ref)` | "Redistribute any number of [these] players' life totals": each of them gets one of those. [CR 119.7, 119.8] |
| `Draw(who: Ref, count?: Value, slot?: Slot or None)` | `slot`: The cards drawn by this, not those drawn instead. [CR 121.6c] |
| `Discard(who: Ref, count?: Value, what?: [Filter], random?: true or false, these?: Ref or None, slot?: Slot or None)` | Each player chooses that many cards of theirs. [CR 701.9b]<br>`what`: Only cards like this. Anything if there is nothing here.<br>`random`: "At random".<br>`these`: "That player discards that card": these, which somebody else has chosen.<br>`slot`: The cards discarded, where they are now. Not those nobody can see there: what they are is undefined. [CR 701.9c] |
| `FlipCoin(who?: Ref, count?: Value, until_lost?: true or false, uncalled?: true or false, slot: Slot)` | They flip so many coins. How many they win is `Stored(slot)`, and `Slot(slot)` is those who won any. [CR 705.1, 705.2]<br>`until_lost`: "Until you lose a flip".<br>`uncalled`: Only about heads and tails: nobody wins or loses, and heads are counted. |
| `RollDice(who?: Ref, sides: number, count?: Value, plus?: Value or None, store?: true or false, slot: Slot)` | They roll so many dice at once. The result is `Stored("[slot]")`; of several, that is their sum, and they are `Stored("[slot] 1")` and so on, which can be compared: "doubles". [CR 706.1, 706.1a, 706.2, 706.4, 706.5]<br>`plus`: "And add [this]", to each of them.<br>`store`: "And store those results on it". [CR 706.8, 706.8a] |
| `RollPlanarDie(who?: Ref, special?: true or false)` | "Roll the planar die." As the special action, the next one costs more. [CR 901.9] |
| `RerollStored` | "Reroll any number of this creature's stored results". [CR 706.8b] |
| `Table(of: Value, rows: [Row])` | A results table: do what is said for this result. "Roll again" is `Process`, around all of it. [CR 706.3, 706.3a, 706.3b, 706.3c] |
| `Mill(who: Ref, count?: Value, slot?: Slot or None)` | Put that many cards from the top of their library into their graveyard. [CR 701.17]<br>`slot`: "The milled cards", if everybody can see where they went. [CR 701.17c] |
| `Reveal(what: Ref, to?: Ref)` | Show cards to everybody, or to `to`: "look at". [CR 701.20] |
| `Search(who?: Ref, of?: Ref or None, optional?: Slot or None, zones?: [Zone], what?: [Filter], max?: Value, reveal?: true or false, again?: true or false, together?: [Together], up_to?: true or false, slot: Slot)` | "[who] searches [of]'s [zones] for [up to max] [what]". The cards found are stored in `slot`. Without a quality in `what`, as many as possible have to be found; otherwise those in hidden zones need not be. "Outside the game" can be among the zones. [CR 701.23, 701.23j]<br>`of`: Their own, unless it says otherwise.<br>`optional`: "May search". Those who do are stored in this slot.<br>`max`: `Slot("them")` in it is each of those who search. [CR 608.2e, 701.23i]<br>`reveal`: "Reveal it". [CR 701.23e]<br>`again`: Another part of the same search: "for a Forest card and a Plains card". The card found first can't be found again. [CR 701.23h]<br>`together`: "With different names", for example.<br>`up_to`: "Up to [max]": they may find fewer in a zone that everybody can see as well. |
| `ExileUntil(who?: Ref, until: [Filter], count?: Value, slot: Slot, all: Slot)` | "[who] exiles cards from the top of their library until they exile a [until]": one after another. The last one is in `slot` if it is like that, and all of them are in `all`.<br>`count`: "Until they exile two of them", which are then all in `slot`. |
| `Unattach(Ref)` | "Unattach [this]." [CR 701.3d] |
| `Heal(Ref)` | "All damage already dealt to it is healed." [CR 701.69a] |
| `Vote(Ballot)` | "Starting with you, each player votes for". No other choice is a vote. [CR 701.38a, 701.38b, 701.38c] |
| `VillainousChoice(who: Ref, slot: Slot, options: [Effects], now?: true or false)` | "[who] faces a villainous choice — [this], or [that]". That player is in `slot` then. [CR 701.55a]<br>`now`: This one player has begun to face it, and chooses now. |
| `Shuffle(who?: Ref, except?: Ref or None)` | "[who] shuffles", all of their library but `except`. [CR 701.24a, 701.24b] |
| `Arrange(Ref)` | "Put them back in any order": these cards, first to last, go on top of the library they are in, the first on top. [CR 401.4] |
| `Destroy(Ref)` |  |
| `ThisWay(Slot)` | Directly after another instruction: those that it really destroyed, tapped, untapped, or moved, or put counters on or removed them from, are in this slot, as they were before. "Destroyed this way". [CR 608.2h] |
| `DestroyForGood(Ref)` | "Destroy [that]. It can't be regenerated." [CR 701.19c] |
| `Regenerate(Ref)` | [CR 701.19a] |
| `ChooseSource(what?: [Filter], slot: Slot)` | "[A source like this] of your choice". [CR 609.7a, 120.7] |
| `Sacrifice(who: Ref, what: [Filter], count?: Value, slot?: Slot or None, act?: Act or None)` | What was sacrificed is stored in `slot`, as it was on the battlefield. [CR 701.21]<br>`act`: "Exploits": what this is, done by the source of the ability. |
| `Move(what: Ref, to: Zone, still?: true or false, bottom?: true or false, nth?: number, beneath?: Value or None, random?: true or false, under?: Under, put_by?: Ref or None, tied_to?: Ref or None, tapped?: true or false, counters?: [(CounterKind, Value)], counters_of?: Ref or None, combat?: InCombat or None, being?: [Modify], face_down?: PutFaceDown or None, transformed?: true or false, flipped?: true or false, remembers?: [Slot], attached?: Ref or None, onto?: Filter or None, as_spell?: Ref or None, slot?: Slot or None)` | Move objects. New objects are stored in `slot`.<br>`still`: Effects that refer to what moves find it where this puts it, unless that is a hidden zone. [CR 400.7k]<br>`nth`: "Third from the top" is 3. [CR 401.7]<br>`beneath`: "Just beneath the top X cards". [CR 401.7]<br>`random`: In a random order.<br>`under`: Whose control they enter the battlefield under.<br>`put_by`: Who puts them onto the battlefield, if it isn't you: "that player puts it onto the battlefield". `Slot("it")` is the card. [CR 110.2a]<br>`tied_to`: "Exile it haunting [that]", or "encoded on [that]". [CR 702.55a, 702.99a]<br>`tapped`: They enter the battlefield tapped.<br>`counters`: They enter the battlefield with these counters. [CR 122.6]<br>`counters_of`: "With the noted number and kind of counters on it": what this has, or had as it left.<br>`combat`: They enter the battlefield attacking or blocking.<br>`being`: "It's a black Zombie in addition to its other colors and types": it enters the battlefield that way. Not for "becomes" or "gains", which is another effect after this one. [CR 611.2e]<br>`face_down`: They enter the battlefield face down, or are exiled face down. [CR 406.3, 708.3]<br>`transformed`: They enter the battlefield transformed, or converted. [CR 712.11a]<br>`flipped`: They enter the battlefield flipped. [CR 110.5b, 710.2]<br>`remembers`: What is stored in these slots is `Linked` to the permanent, before it enters: a copy of it is made from what it was in the graveyard. [CR 607.2, 707.14]<br>`attached`: What an Aura enters the battlefield attached to. If that is missing or can't be enchanted, the Aura stays where it is. [CR 303.4i]<br>`onto`: "Only [creatures] can be enchanted this way": what else an Aura can enter attached to.<br>`as_spell`: "Puts it onto the stack as a copy of the original spell": with all that was announced for that, though it isn't cast. [CR 707.2, 707.10] |
| `Lasting(what?: Ref, does: [Modify], until?: Until, remembers?: [Slot], end?: [Cost] or None)` | These get a continuous effect. What it applies to and all numbers are settled now. [CR 611.2, 611.2c, 611.2d]<br>`remembers`: What is stored in these slots is `Linked` to the abilities that they get. [CR 607.2a]<br>`end`: "You may pay [cost] to end this effect", any time you have priority. [CR 116.2c] |
| `TurnFaceDown(Ref)` | Turn permanents face down, or face up. [CR 708.2a, 708.8] |
| `TurnFaceDownAs(what: Ref, being: [Modify])` | "Turn [that] face down. It's a 2/2 Cyberman artifact creature": with only these characteristics. [CR 708.2, 708.2a] |
| `TurnFaceUp(Ref)` |  |
| `Transform(Ref)` | "Transform [that]", or "convert [that]". [CR 701.27a, 701.28a] |
| `Rules(who?: Ref or None, rules: [Ability], until?: Until, each?: Ref or None)` | "Creatures can't block this turn", "your opponents can't cast spells this turn", "you may play an additional land this turn": for that time, it is as though an ability of yours said so, about anything it applies to by then. [CR 611.2c, 613.11]<br>`who`: Whose abilities they are like, if not yours: "that player may play that card this turn". For several players, each of them has one. `You` in `until` is still you.<br>`each`: A separate effect for each of these, which is `Slot("it")` in the rules: "to each of any number of creatures". [CR 615.11] |
| `NextSpell(who?: Ref, what?: [Filter], does?: [Modify], rules?: [Ability], until?: Until)` | "The next [what] spell you cast this turn": when you put one on the stack, it gets a continuous effect. In `rules`, it is `Affected::Next` or `Slot("it")`. [CR 611.2f]<br>`who`: Whose spell: "the next spell they cast". |
| `ChangeText(what: Ref, kinds: [WordKind], to?: Word or None, not?: [Word], until?: Until)` | "Change the text of [what] by replacing all instances of one [kind] with another." `You` choose both words now, unless it says which the new one is. [CR 612.1, 612.2]<br>`not`: The new word can't be one of these. |
| `ExchangeText(what: Ref, until?: Until)` | "Exchange the text boxes of" two objects. [CR 612.5, 701.12h] |
| `BecomeCopy(what?: Ref, of: Ref, except?: [Except], until?: Until)` | "[what] becomes a copy of [of]", except for some things. What is copied is settled now. [CR 707.2, 707.2a, 707.2b, 707.4] |
| `ExchangeControl(what: Ref, slot?: Slot or None)` | "Exchange control of" two permanents or spells: all of it, or nothing. Those exchanged are in `slot`. [CR 701.12a, 701.12b] |
| `CopyCard(what: Ref, to?: Zone or None, times?: Value, slot: Slot)` | "Copy [cards]", to cast the copies while this resolves. They are where the cards are, and in `slot`. [CR 707.12]<br>`to`: "In exile": where the object is if it doesn't say.<br>`times`: "Copy that card [n] times". |
| `CopyNamedCard(name: Slot, slot: Slot)` | "Create a copy of the card with the chosen name", which the card reference knows. The copy is outside the game. [CR 707.13] |
| `Attach(what?: Ref, to: Ref, as_creature?: true or false)` | "Attach [what] to [to]". [CR 701.3a]<br>`as_creature`: "As though that were a creature". [CR 702.6e] |
| `Counter(Ref)` | [CR 701.6] |
| `CounterTo(what: Ref, to: Zone, bottom?: true or false, under?: Under)` | "Counter [what]. If that spell is countered this way, put it [to] instead of into its owner's graveyard." [CR 614.15, 701.6a] |
| `Tap(Ref)` |  |
| `Untap(Ref)` |  |
| `PutCounters(kind: CounterKind, count?: Value, on: Ref, who?: Ref or None, slot?: Slot or None)` | "Put [count] [kind] counters on", or "[on] gets" for players. [CR 122.1] "Support N" is this for up to N targets. [CR 701.41a]<br>`on`: With `who`, `Slot("them")` in it is each of these players.<br>`who`: Who puts them, if it isn't you: "each player puts a counter on it". [CR 122.6]<br>`slot`: How many are put this way in all. |
| `RemoveCounters(kind?: CounterKind or None, count?: Value or None, from: Ref, up_to?: true or false)` | All of them if there is no count, and of every kind if none is named. With a count but no kind it is that many counters in all, which its controller chooses.<br>`up_to`: "Up to that many". |
| `MoveCounters(kind?: CounterKind or None, count?: Value or None, from: Ref, onto: Ref, up_to?: true or false, lacking?: true or false)` | The same, putting them somewhere else at the same time. [CR 122.5]<br>`lacking`: "Of each kind not on [onto]": the count is for each of those. |
| `TheseCounters(on: Ref, who?: Ref or None, one_each?: true or false)` | "[who] puts the same number and kind of counters on [on]": as those that this triggered on. [CR 122.6]<br>`who`: Who puts them, if it isn't you.<br>`one_each`: "One of each of those kinds". |
| `SameCounters(kind?: CounterKind or None, of: Ref, on: Ref)` | "Put its counters on": as many as something has, or had when it left. [CR 122.8, 122.9] |
| `Create(who?: Ref, count?: Value, token: Token, tapped?: true or false, attached?: Ref or None, combat?: InCombat or None, for_each?: Ref or None, counters?: [(CounterKind, Value)], slot?: Slot or None)` | "[who] creates [count] [token] tokens". They are stored in `slot`. [CR 111.1]<br>`attached`: "Attached to [this]". For each of several, a token of its own. [CR 303.4i]<br>`for_each`: "For each [opponent]": that many for each of these players. `Filter::MadeFor` tells them apart. [CR 702.141a]<br>`counters`: "With [N] [kind] counters on it." [CR 122.6, 701.53a] |
| `Emblem(who?: Ref, name?: text or None, abilities: [Ability], this_turn?: true or false)` | "[who] gets an emblem with [abilities]." [CR 114.2]<br>`name`: Few have one. [CR 701.54c]<br>`this_turn`: Not an emblem: "until end of turn, any time you could activate a mana ability, you may [cost]. If you do, add {C}." It is there like one with that ability until the end of the turn. [CR 118.12, 605.3a, 514.2] |
| `ForEach(what: Ref, slot: Slot, do: Effects, after_you?: true or false)` | "Each player ...", "for each of them ...": all of this for the first, then for the next. Players come in turn order. Of several objects, the first player in turn order who controls any chooses the next. [CR 101.4, 701.44d]<br>`after_you`: "Starting with the next opponent in turn order": you, if you are one of them, are the last. [CR 101.4] |
| `ForEachKind(of: Ref, slot: Slot, do: Effects)` | "For each kind of counter on [of]": all of this for one kind, then for the next. A `CounterKind` of "=" and `slot` in it is that kind, as after `Words::CountersOn`. Which kinds there are is settled before the first. [CR 122.1] |
| `Act(act: Act, who?: Ref, what?: Ref, count?: Value, kind?: Subtype or None, slot?: Slot or None)` | A keyword action: "scry 2" is `Act(act: Scry, count: N(2))`. If something does it or if it is done to something, as in "this creature explores", that is `what`. (CR 701)<br>`kind`: "Amass [subtype] N".<br>`slot`: Who won a clash, the creature chosen, or the like. |
| `NoLongerGoaded(Ref)` | "[what] is no longer goaded". [CR 701.15a] |
| `NoLonger(what?: Ref, is: Designation)` | "It's no longer suspected". [CR 701.60a] |
| `KeepPaid` | Only in `Cost::Do`, at its end: what was stored as numbers is known to what is paid for. |
| `UpkeepPaid(true or false)` | Only in `keywords.ron`: the cumulative upkeep of this has been paid, or not. [CR 702.24a] |
| `Did(act: Act, who: Ref, what?: Ref or None, count?: Value, to?: Ref or None)` | The keyword action has been done, for `When::Does`. [CR 701.22d]<br>`to`: The other object it is about: what it was done to by `what`. |
| `OneMoreOfEach(Ref)` | "Give each one additional counter of each kind already there." [CR 701.34a] |
| `Note(what: Ref, slot: Slot, by?: Ref or None)` | Refer to what `what` is now as `Ref::Slot(slot)` later: "those cards".<br>`by`: As what this player has chosen, for `Ref::ChosenBy`. [CR 608.2e] |
| `RememberCopy(of: Ref, slot: Slot)` | Remember what a copy of this would be, for `Ability::IsCopy`. [CR 707.2c] |
| `Remember(slot: Slot, value: Value, by?: Ref or None)` | Work out a number and remember it as `Value::Stored(slot)`: "that much".<br>`by`: A number of this player's own, which is `Value::NumberOf`: "the life they paid". |
| `ChooseNumber(who?: Ref, min?: number, max: Value, random?: true or false, secret?: true or false, slot: Slot)` | Choose a number and remember it. [CR 107.1c]<br>`random`: "At random": nobody chooses.<br>`secret`: "Each player secretly chooses a number. Then those numbers are revealed": all of `who` do, in turn order, each with a number of their own: `Value::NumberOf`, `Filter::ChoseNumber`. |
| `Copy(who?: Ref, what: Ref, count?: Value, new_targets?: true or false, each?: Ref or None, at?: Ref or None, except?: [Except], slot?: Slot or None)` | "Copy [spell or ability]. You may choose new targets." [CR 707.10, 700.2g]<br>`who`: Who copies it, and controls the copy.<br>`each`: "For each [of these] it could target": each of its targets is that one, or there is no such copy. [CR 707.10d]<br>`at`: "The copy targets [this]". If there are several, one of them is chosen. [CR 707.10e]<br>`slot`: The copies: "that copy gains haste". |
| `DoubleX(Ref)` | "Double the value of X" of a spell on the stack. [CR 107.3a, 701.10a] |
| `ChangeTargets(what: Ref, how: Change, to?: Ref or None, by?: Ref or None)` | "Change the target(s) of" or "choose new targets for". [CR 115.7, 700.2f]<br>`to`: What the new target has to be, if the effect says so.<br>`by`: "The spell's controller may choose new targets for it": who chooses, if not you. |
| `If(cond: Condition, then: Effects, or_else?: Effects)` |  |
| `Times(times: Value, do: Effects)` | "[Do this] X times", one after the other: how often is settled first. [CR 608.2c] |
| `Process(does: Effects, again: Condition)` | "[does]. If [again], repeat this process." |
| `May(who?: Ref, then: Effects, or_else?: Effects)` | "[who] may [then]. If they don't, [or_else]." [CR 603.5] |
| `MayPay(must?: true or false, who?: Ref, cost: [Cost], choose_x?: true or false, any_number?: true or false, max_x?: Value or None, then?: Effects, or_else?: Effects)` | "[who] may pay [cost]. If they do, [then]. If they don't, [or_else]." "Counter it unless its controller pays" is `or_else: [Counter(...)]`. With `must`, "[pay]. If they do, [then]": they pay if they can. [CR 118.12]<br>`choose_x`: "You may pay {X}", without saying what X is: they choose it now. [CR 107.3f]<br>`any_number`: "Any number of times": how often is X, and it isn't paid at all if that is 0. So "when you pay this cost one or more times" is `then`, with X. [CR 603.12a]<br>`max_x`: "where X is less than or equal to", or "up to [three] times". |
| `Choose(who?: Ref, from: [Filter], min?: Value, max?: Value, ordered?: true or false, random?: true or false, together?: [Together], slot: Slot)` | Choose objects without targeting; store them in `slot`. [CR 608.2d, 700.8d]<br>`ordered`: The order of the choices matters, first to last.<br>`random`: "At random": nobody chooses.<br>`together`: "With different names", for example. |
| `ChooseWord(who?: Ref, from: Words, other_than?: [Slot], except?: [Word], secret?: true or false, slot: Slot)` | Choose a color, a creature type, or one of some words, and remember it for `Filter::Chosen` and the like. [CR 607.2d, 607.2f]<br>`other_than`: "Another color": not what was chosen as one of these.<br>`except`: "A creature type other than Wall".<br>`secret`: "Each player secretly chooses [A] or [B]": all of `who` do: `Filter::ChoseWord`. Only for `Named` words. |
| `Link(Slot)` | Remember what is in a slot, be it objects, players, a number, or a word, for the source's linked abilities: "assimilated with [this]" too. [CR 701.72c] They find it with `Ref::Linked`, `Value::Stored`, `Filter::Chosen`, and so on. [CR 607.1, 607.2e] |
| `LinkAnew(Slot)` | The same, and what was remembered under this name before is forgotten: "the last chosen player". |
| `LinkAlso(Slot)` | The same for a word, with those remembered under this name before: "a name chosen for this" is any of them. [CR 607.2d] |
| `LinkTo(Slot, Ref)` | The same as `Link`, for the abilities of another object, those that it was given as it was created: "create a token that's a copy of it, except it has 'When this token leaves the battlefield, return the exiled card'". [CR 607.2] |
| `Change([Instead])` | Change the event that an `Instead::First` is about. |
| `ExileUntilLeaves(what: Ref, host?: Ref)` | "Exile [what] until [host] leaves the battlefield." If it already has, nothing happens. No ability triggers to return them. [CR 610.3] |
| `ExileUntilMonarch(what: Ref, who: Ref)` | "Exile [what] until [an opponent] becomes the monarch". [CR 610.3] |
| `Delayed(ability: Triggered, this_turn?: true or false, next?: true or false, always?: true or false, until?: Until or None, unless?: (Ref, [Cost]) or None)` | Create a delayed triggered ability. [CR 603.7]<br>`this_turn`: "This turn": it can trigger more than once until then. [CR 603.7b]<br>`next`: "When you next": only once even so.<br>`always`: "For the rest of the game", every time.<br>`until`: "Until your next turn, whenever ...": every time until then. [CR 603.7b, 611.2a]<br>`unless`: "Unless [they] pay [cost] before that step": once, any time they have priority until it triggers. [CR 116.2c] |
| `Divide(who?: Ref, total: Value, among: Ref, slot: Slot)` | "Distribute [total] among [these]", "divided as [who] chooses": each of them gets at least one, and how much that is, is `Value::AmountFor(slot, ..)`. Which they are has been chosen before, and no more of them than there is to divide. Nothing here is a target. |
| `CastFree(who?: Ref, what: Ref, must?: true or false, any_number?: true or false, play?: true or false, only?: [Filter], transformed?: true or false, masked?: true or false, slot?: Slot or None)` | "[who] may cast one of [what]" (or `any_number`) "without paying its mana cost" while this resolves. [CR 608.2g]<br>`must`: "They cast it if able", so they don't choose whether to, unless the spell costs something that they don't have to pay or show. [CR 118.8c]<br>`any_number`: "Any number of" them, one after the other in the order they choose. [CR 707.12a]<br>`play`: "Play" rather than "cast", so it can be a land if they could play one now, whatever the time. [CR 305.2a, 305.2b, 305.3]<br>`only`: "If the resulting spell is [like this]", for cards that can be cast as several things. [CR 701.57a, 702.85a]<br>`transformed`: "Cast it transformed". [CR 310.12b, 712.8a]<br>`masked`: "Cast it face down as a 2/2 creature spell", whatever it is. [CR 708.2, 708.4]<br>`slot`: The spells that were cast, or the lands played, for "if you do" and "if you don't". |
| `CastFor(who?: Ref, what: Ref, cost: [Cost], name?: Slot or None, play?: true or false, only?: [Filter], slot?: Slot or None)` | "You may cast [what] by paying [cost] rather than paying its mana cost" while this resolves. Whether it was cast like this is asked with `Paid(name)`. [CR 608.2g, 118.9]<br>`play`: "Play" rather than "cast", as for `CastFree`.<br>`only`: These two are as for `CastFree`. |
| `CastPaying(who?: Ref, what: Ref, play?: true or false, must?: true or false, spend_all?: true or false, word?: Keyword or None, plus?: [Cost], only?: [Filter], slot?: Slot or None)` | "[who] may cast [what]" now, for what it costs. [CR 608.2g]<br>`play`: "Play" rather than "cast", as for `CastFree`.<br>`must`: "If able", they have to. If it proves illegal, they need not try again.<br>`spend_all`: They can activate mana abilities "only if mana they produce is spent" on it, or on others of those. [CR 724.7]<br>`word`: "Pay its [suspend] cost rather than its mana cost": the cost of this keyword ability of it, whichever if it has several. [CR 118.9]<br>`plus`: "By paying [cost] in addition to its other costs." [CR 118.8]<br>`only`: These two are as for `CastFree`. |
| `Extra(what: [Extra], after?: After, count?: Value, who?: Ref or None, with?: [Triggered])` | "After this phase, there is an additional ...". With `who`, "[who] gets", which does nothing in the turn of another player. [CR 500.8, 500.9, 500.10a]<br>`with`: "At the beginning of that combat, ...": triggers of each phase that this adds, once each. Not with steps. |
| `ExtraTurn(who?: Ref, count?: Value, skips?: [Step], with?: [Triggered], rules?: [Ability])` | "[who] takes an extra turn after this one." [CR 500.7]<br>`skips`: "Skip the untap step of that turn." [CR 614.10]<br>`with`: "At the beginning of that turn's end step, ...", once.<br>`rules`: "During that turn, ...". [CR 611.2c] |
| `Join(what: Ref, combat: InCombat)` | "[what] is attacking" or "blocks [that creature]". [CR 508.4, 509.1g] |
| `BecomeBlocked(Ref)` | "Target creature becomes blocked." [CR 509.1h] |
| `RemoveFromCombat(Ref)` | [CR 506.4] |
| `Unblock(Ref)` | "Remove [it] from combat. Creatures it was blocking that had become blocked by only that creature this combat become unblocked." [CR 506.4, 509.1h] |
| `SwapBlocks(Ref)` | Of two blocking creatures: "if each of those creatures could block all creatures that the other is blocking, remove both of them from combat. Each one then blocks all creatures the other was blocking". Of two attacking ones: "if each could be blocked by all creatures that the other is blocked by, each creature that's blocking exactly one of them stops blocking it and is blocking the other". [CR 506.4, 509.1b] |
| `Phase(out?: Ref or None, back?: [Filter] or None)` | "[out] phase out", and at the same time all phased-out permanents like `back` phase in. [CR 702.26] |
| `PhaseOutUntilLeaves(what: Ref, host?: Ref, tapped?: true or false)` | "[what] phases out until [host] leaves the battlefield". [CR 610.4]<br>`tapped`: "Tap it as it phases in this way". |
| `Reselect(who?: Ref, what: Ref, players?: true or false, to?: Ref or None)` | "[who] reselects which player or permanent [what] is attacking." [CR 508.7]<br>`players`: "Which player": it can't be a permanent.<br>`to`: "[They] are now attacking [that player]", without a choice. |
| `DrawGame` | "The game is a draw." [CR 104.4c] |
| `ReverseTurnOrder` | "Reverse the game's turn order." Who sits to whose left doesn't change. [CR 103.8, 500.1] |
| `WinGame(Ref)` | [CR 104.2b] |
| `LoseGame(Ref)` | [CR 104.3e] |
| `Pair(Ref, Ref)` | Pair these two creatures, as long as both are creatures that you control. Nothing happens if that isn't so now, or if one is paired. [CR 702.95a, 702.95c, 702.95d] |
| `Reflexive(body: Body, x?: Value or None)` | "When you do, ..." [CR 603.12]<br>`x`: "Where X is [value]", as it is now. |

See [Ability](#ability), [Act](#act), [After](#after), [Ballot](#ballot), [Body](#body), [Change](#change), [Condition](#condition), [Cost](#cost), [Designation](#designation), [Except](#except), [Extra](#extra), [Filter](#filter), [InCombat](#incombat), [Instead](#instead), [Keep](#keep), [Keyword](#keyword), [ManaType](#manatype), [Modify](#modify), [Number](#number), [Palette](#palette), [PutFaceDown](#putfacedown), [Ref](#ref), [Row](#row), [Spending](#spending), [Step](#step), [StickerKind](#stickerkind), [TimeOfDay](#timeofday), [Title](#title), [Together](#together), [Token](#token), [Triggered](#triggered), [Under](#under), [Until](#until), [Value](#value), [WhenSpent](#whenspent), [Word](#word), [WordKind](#wordkind), [Words](#words), [Zone](#zone).

## Modes

| | |
|---|---|
| `min?: number` |  |
| `max?: number` |  |
| `repeat?: true or false` | "You may choose the same mode more than once." [CR 700.2d] |
| `paws?: number or None` | "Choose up to N {P} worth of modes": the pawprints of the chosen ones together. [CR 700.2i] |
| `by?: Ref` | "An opponent chooses one": that player is then in the slot `chooser`. [CR 700.2e] |
| `if_paid?: OtherNumber or None` | "If this spell was kicked, choose [another number] instead." [CR 601.4] |
| `number?: (Value, Value) or None` | "Choose X", "choose up to X": as many as this instead of `min` and `max`. |
| `if_so?: IfSo or None` | "If you control a commander as you cast this spell, you may choose both instead." [CR 601.2b, 603.3c] |
| `fresh?: Fresh or None` | "Choose one that hasn't been chosen", by this ability of this object. [CR 400.7, 700.2] |
| `random?: true or false` | "Choose one at random": nobody chooses. |
| `optional?: true or false` | "You may choose two": that many or none. Without a mode, the ability is removed from the stack. [CR 603.3c, 700.2b] |
| `other_players?: true or false` | "Each mode must target a different player." |
| `options: [Body]` |  |

See [Body](#body), [Fresh](#fresh), [IfSo](#ifso), [OtherNumber](#othernumber), [Ref](#ref), [Value](#value).

## During

How far something looks back. [CR 608.2i]

| | |
|---|---|
| `Turn` |  |
| `Earlier` | This turn before what is happening now: "for the first time each turn" is `Compare(HowOften(when: .., during: Earlier), Eq, N(0))`, however much happens at once. |
| `LastTurn` | The turn before this one, whoever's it was. |
| `Combat` | "This combat", or the last one of this turn. |
| `YourLastTurn` | "During your last turn": the one before this one, or if this is yours, before it. |
| `SinceYourLastTurn` | "Since your last turn": after that one, or since the game began. |
| `LastTurnOf(Ref)` | "During their last turn", of this player: the same as `YourLastTurn` for somebody else. |

See [Ref](#ref).

## Party

Who or what has a part in an event.

| | |
|---|---|
| `It` | What an ability that triggers on it would call `Ref::Triggering`: what died, or what dealt damage. |
| `Player` | `Ref::TriggeringPlayer`: who gained life, or was dealt damage. |
| `Other` | `Ref::TriggeringOther`: what was dealt damage, or was attacked. |

## Word

A word used as a color word, or as the name of a land type or creature type. [CR 612.2, 612.2a]

| | |
|---|---|
| `Color(Color)` |  |
| `Subtype(Subtype)` |  |
| `CardType(CardType)` | Only for "choose a card type": the text of a card isn't changed like that. [CR 205.2a] |

See [CardType](#cardtype), [Color](#color).

## SubtypeKind

Which card type a subtype belongs to. Instants and sorceries share `Spell`, creatures and kindreds share `Creature`.

One of `Artifact`, `Enchantment`, `Land`, `Planeswalker`, `Spell`, `Creature`, `Plane`, `Dungeon`, `Battle`.

## AbilityId

Tells the abilities of an object apart while effects add and remove some. Each instance is one of its own. [CR 113.2c]

| | |
|---|---|
| `at: u64` | The timestamp of the effect that gave it, or 0 if it is its own. [CR 613.7a] |
| `n: u16` |  |
| `by: ObjId` | The source of that effect: several objects can have the same timestamp. |
| `of?: u64` | Which of that object's abilities the effect is from: two of them give two. 0 for others. [CR 113.2c] |
| `link: u64` | Abilities of an object with the same number here were given to it together, and can be linked. [CR 607.1, 607.1a, 607.5] |

## Cmp

| | |
|---|---|
| `Eq` |  |
| `Le` |  |
| `Ge` |  |
| `Lt` | Less than. |
| `Gt` | More than. |

## Title

What only one player at a time can have. [CR 726.1, 726.3, 727.1, 727.3]

One of `Monarch`, `Initiative`.

## Act

A keyword action. Its own rule says what it means. [CR 701.1]

| | |
|---|---|
| `Adapt` | "Adapt N". [CR 701.46] |
| `Airbend` | "Airbend [that]". [CR 701.65] |
| `Amass` | "Amass [subtype] N". [CR 701.47] |
| `Assimilate` | "Assimilate [that]". [CR 701.72] |
| `Blight` | "Blight N". [CR 701.68] |
| `Bolster` | "Bolster N". [CR 701.39] |
| `Clash` | [CR 701.30] |
| `Connive` | "[This] connives N". [CR 701.50] |
| `Cycle` | Discard a card for its cycling ability. [CR 702.29c] |
| `Cascade` | Between exiling cards for a cascade ability and casting one: "as you cascade". [CR 702.85b] |
| `Waterbend` | Only as a cost. [CR 701.67] |
| `CollectEvidence` | Only as a cost. [CR 701.59] |
| `Detain` | "Detain [that]". [CR 701.35] |
| `Discover` | "Discover N". [CR 701.57] |
| `Earthbend` | "Earthbend N", of a target. [CR 701.66] |
| `EmpowerJace` | "Empower Jace N". [CR 701.71] |
| `Endure` | "[This] endures N". [CR 701.63] |
| `Exert` | "Exert [this]". [CR 701.43] |
| `Explore` | "[This] explores". [CR 701.44] |
| `Fight` | There is no template for it: `Effect::Fight` does it. [CR 701.14] |
| `Fateseal` | "Fateseal N". [CR 701.29] |
| `Forage` | Only as a cost. [CR 701.61] |
| `Harness` | "Harness [this]". [CR 701.64] |
| `Incubate` | [CR 701.16] [CR 701.53] |
| `Investigate` |  |
| `Learn` | [CR 701.48] |
| `ManifestDread` | "Manifest dread". [CR 701.62] |
| `Monstrosity` | "Monstrosity N". [CR 701.37] |
| `Populate` | [CR 701.36] |
| `Proliferate` | [CR 701.34] |
| `Recruit` | [CR 701.70] |
| `Scry` | "Scry N". [CR 701.22] |
| `Surveil` | "Surveil N". [CR 701.25] |
| `Suspect` | "Suspect [that]". [CR 701.60] |
| `Tempt` | "The Ring tempts [who]". `what` is the creature chosen, if there was one. [CR 701.54] |
| `ChooseRingBearer` | "Choose a creature as your Ring-bearer". Only as something that triggers. [CR 701.54a] |
| `OpenAttraction` | "Open an Attraction". The object is the Attraction. [CR 701.51] |
| `ClaimPrize` | Claim the prize of an Attraction. [CR 702.159b] |
| `RollToVisit` | "Roll to visit your Attractions". As something that triggers, once that has been done; the number is the result. [CR 701.52] |
| `Visit` | "Visits an Attraction", which is the object. [CR 701.52a] |
| `SetInMotion` | "Sets a scheme in motion": the top one of their deck, or `what` again (which can't be `This`). If it is several, one at a time. The object is the scheme. [CR 701.32] |
| `Abandon` | "Abandon this scheme". [CR 701.33] |
| `Planeswalk` | "Planeswalk", or "planeswalk to [that]", which is in the planar deck. As something that triggers, "planeswalks to [that]", which is also how phenomena are encountered. [CR 312.5, 701.31] |
| `PlaneswalkAway` | "Planeswalks away from [that]". Only as something that triggers. [CR 701.31d] |
| `ChaosEnsues` | "Chaos ensues", for all planes, or "for [that]". [CR 311.7] |
| `Ante` | "Antes [that]", which only its owner can do. [CR 407.4] |
| `CommitCrime` | "Commits a crime". Only as something that triggers, or that has been done. [CR 700.13] |
| `FaceDilemma` | "Faces a dilemma". Only as something that triggers, or that has been done. [CR 700.17] |
| `VillainousChoice` | Begun by `Effect::VillainousChoice`, so that it can be replaced. [CR 701.55c] |
| `Evolve` | "Evolves", when counters are put on it that way. [CR 702.100b] |
| `Exploit` | "Exploits a creature". [CR 702.110b] |
| `Champion` | "Is championed": `what` is, and `to` is what championed it. [CR 702.72c] |
| `Mentor` | "Mentors a creature". [CR 702.134c] |
| `Renown` | "Becomes renowned". [CR 702.112b] |
| `Train` | "Trains". [CR 702.149c] |
| `Crew` | "Crews": `what` is tapped to crew `to`. [CR 702.122b] |
| `BecomeCrewed` | "Becomes crewed", when the ability resolves. The number is how many creatures crewed it. [CR 702.122e] |
| `BecomeSaddled` | "Becomes saddled", when the ability resolves. The number is how many creatures saddled it. [CR 702.171b] |
| `Teamwork` | Tapped to pay a teamwork cost. Only as something that triggers. [CR 702.194a] |
| `TapFor` | `what` is tapped to pay for an ability of `to`. Only for what asks for that. |
| `Echo` | "[Its] echo cost is paid". Only as something that triggers. [CR 702.30a] |
| `ScryAway` | "Puts one or more cards on the bottom of their library while scrying". Only as something that triggers. The number is how many. [CR 701.22a] |
| `Guess` | "Guesses": whatever spell or ability is resolving has made [who] guess. Only as something that triggers or has happened; the spell or ability is `Triggering`. |
| `Pile` | "Groups cards or permanents into a pile" because of a spell or ability, likewise. [CR 700.3] |
| `Solve` | "Solves a Case": it becomes solved. Only as something that triggers. [CR 720.3a, 720.3b] |
| `Foretell` | "Foretells a card": the special action. [CR 702.143c] |
| `BecomeForetold` | "[That] becomes foretold", of a card in exile. [CR 702.143d] |
| `Plot` | "Plots a card": the special action. [CR 702.170e] |
| `BecomePlotted` | "[That] becomes plotted", of a card in exile. [CR 702.170c] |
| `BecomeWarped` | Only for the cards that a warp ability has exiled. [CR 702.185b] |
| `Firebend` | "Firebends": the ability has resolved. [CR 702.189b] |
| `BeamUp` | "Is beamed up": it is returned to a hand to pay for that. [CR 702.196b] |
| `Gift` | "Gives a gift". [CR 702.174c] |
| `TimeTravel` | "Time travel". [CR 701.56] |
| `MissUpkeep` | "Doesn't pay [this]'s cumulative upkeep." [CR 702.24a] |
| `Saddle` | "Saddles": `what` is tapped to saddle `to`. [CR 702.171c] |
| `Enlist` | "Enlists": `what` is tapped for an enlist ability of `to`. [CR 702.154c] |

## Expansion

Expansions that cards refer to: "with a name originally printed in ...". [CR 206.3]

One of `ArabianNights`, `Antiquities`, `Homelands`.

## StickerKind

One of `Name`, `Ability`, `PowerToughness`, `Art`.

## Pick

"[count] [what]", chosen while paying. They can be referred to as `slot`.

| | |
|---|---|
| `what: [Filter]` |  |
| `total?: (Stat, Value) or None` | "Any number of [what] with total [power] N or greater", instead of `count`. |
| `types?: Value or None` | "Any number of [what] with N or more card types among them", instead of `count`. [CR 205.2a] |
| `together?: [Together]` | What they have to be like together: `[SamePlayer]` is "from a single graveyard". |
| `act?: Act or None` | The keyword action that this is. [CR 701.59a, 701.61a] |
| `count?: Value` |  |
| `slot?: Slot or None` |  |
| `early?: true or false` | Which one is chosen as the spell is announced, though it is paid with later, or which ones if the count is `OrMore`. What the spell costs can depend on it: it is `PaidWith(slot)`. [CR 702.48b, 702.119c] |
| `optional?: true or false` | "Up to" that many. |
| `random?: true or false` | "At random". Such a cost is paid after the others. [CR 601.2h] |

See [Act](#act), [Filter](#filter), [Stat](#stat), [Together](#together), [Value](#value).

## Step

Steps, with each main phase counted as one. [CR 500.1]

One of `Untap`, `Upkeep`, `Draw`, `PrecombatMain`, `BeginCombat`, `DeclareAttackers`, `DeclareBlockers`, `CombatDamage`, `EndCombat`, `PostcombatMain`, `End`, `Cleanup`.

## TimeOfDay

A designation that the game has, or neither of them. [CR 732.1]

One of `Day`, `Night`.

## Adjust

| | |
|---|---|
| `More([Cost])` | "Cost {1} more", or "cost an additional ...". |
| `Less(mana: ManaCost, colored_only?: true or false, leaves_one?: true or false)` | "Cost {1} less". [CR 118.7a, 118.7b, 118.7c, 118.7d]<br>`colored_only`: "This effect reduces only the amount of colored mana you pay."<br>`leaves_one`: "This effect can't reduce the mana in that cost to less than one mana." |
| `LessLike(Ref)` | "Its total cost is reduced by [that]'s mana cost". [CR 118.7, 702.48a] |
| `AtLeast(number)` | "Each spell that would cost less than N mana to cast costs N mana to cast." |

See [Cost](#cost), [Ref](#ref).

## Caused

What spells and abilities can't cause players to do.

| | |
|---|---|
| `Discard` |  |
| `Sacrifice` |  |
| `Search` | "Search their library": their own. |

## Would

An event that would happen.

| | |
|---|---|
| `Move(what?: [Filter], from?: Zone or None, to?: Zone or None, resolving?: true or false, discard?: true or false, caused_by?: Ref or None)` | [what] would change zones: "die", "be put into a graveyard from anywhere".<br>`resolving`: "As it resolves", of an instant or sorcery. [CR 608.2n]<br>`discard`: "If a player would discard [what]". [CR 701.9a]<br>`caused_by`: "If a spell or ability [they] control causes" that. Only of discarding. |
| `Destroy(what: [Filter], by_effect?: true or false)` | [what] would be destroyed. [CR 701.8]<br>`by_effect`: "As the result of an effect": not by a state-based action. |
| `Damage(by?: [Filter], to?: [Filter], combat?: true or false or None, whole?: true or false, caused_by?: [Filter])` | [by], or any source, would deal damage to [to], or to anything. [CR 609.7]<br>`combat`: "Combat damage", or "noncombat damage" if it is false.<br>`whole`: "If damage would be dealt to [to]" is about all that is dealt to it at the same time, and "if a source would deal damage" about that of each source. It matters if what happens doesn't depend on the amount. [CR 122.1c]<br>`caused_by`: "If a spell or ability that is [so] would cause a source to deal damage". |
| `Draw(who: Ref, but_first?: true or false, first_other?: true or false, cycled?: [Filter] or None)` | One card. [CR 614.11]<br>`but_first`: "Except the first one they draw in each of their draw steps".<br>`first_other`: "The first time they would draw a card each turn except" that one, which doesn't count as the first time.<br>`cycled`: "If a cycling ability of [this] would cause" it. The source of that ability, which is the cycled card, is `Triggering`. |
| `Act(act: Act, who?: Ref, what?: [Filter])` | [who], or one of [what] that they control, would do this keyword action. |
| `GainLife(who: Ref, by_own?: true or false)` | `by_own`: "If a spell or ability would cause its controller to gain life". [CR 608.2c] |
| `LoseLife(who: Ref, from_damage?: true or false, radiation?: true or false)` | `from_damage`: "Damage that would reduce [their] life total". [CR 120.4c]<br>`radiation`: "Lose life from radiation". [CR 729.1a] |
| `PayLife(who: Ref)` | "If you would pay life". The amount is `Value::TriggeringAmount`. What happens instead still pays the cost. [CR 118.11, 119.4] |
| `LoseGame(who: Ref)` | "If you would lose the game". It doesn't apply to conceding. [CR 104.3a, 704.7] |
| `PutCounters(on: [Filter], kind?: CounterKind or None, by_effect?: true or false, entering?: true or false, by?: Ref or None)` | Counters would be put on [on]. [CR 614.16]<br>`by_effect`: "If an effect would": not to pay a cost.<br>`entering`: "If it would enter with counters on it". [CR 122.6, 702.150a]<br>`by`: "If [they] would put": whoever does it. [CR 614.16] |
| `CreateTokens(who: Ref, types?: [CardType], subtypes?: [Subtype])` | One or more tokens would be created under the control of [who]. [CR 614.16]<br>`types`: "Creature tokens", as they are created: what continuous effects will do to them doesn't matter. [CR 701.7b]<br>`subtypes`: "Clue, Food, or Treasure tokens": with one of these. |
| `DrawCards(who: Ref, at_least: number)` | [who] would draw at least that many cards at once: "two or more". Before any of the single draws. [CR 121.2a] |
| `Mill(who: Ref)` | [CR 701.17] |
| `FlipCoin(who: Ref, first?: true or false)` | [who] would flip a coin, or with `first`, flip any for the first time in a turn. Of several flipped at once, each is such an event. [CR 705.1] |
| `RollDice(who: Ref)` | [who] would roll one or more dice. [CR 706.1] |
| `Find(who: Ref)` | [who] would find a card while searching their library, there or in another zone. [CR 701.23] |
| `Counter(what: [Filter], by?: Ref)` | "If a spell or ability [they] control would counter" [what]. [CR 701.6a] |
| `Search(who: Ref)` | [who] would search a library. [CR 701.23f] |
| `Mana(from?: [Filter], who?: Ref, at_least?: number)` | Mana would be produced as [who] taps [from] for mana. [CR 106.12b]<br>`at_least`: "For two or more mana". |
| `AddsMana(who?: Ref)` | Spells and abilities [who] controls would add mana, whether or not something is tapped for it. [CR 106.4, 106.3] |
| `Turn(who: Ref, extra?: true or false)` | [who] would begin a turn. Doing nothing instead is skipping it. [CR 614.10]<br>`extra`: Only "an extra turn". [CR 500.7] |
| `Phase(phase: Phase, whose: Ref)` | A phase of [whose] turn would begin. |
| `Step(step: Step, whose: Ref)` |  |
| `Untap(what: [Filter])` | [what] would become untapped. |
| `Tap(what: [Filter])` | [what] would become tapped. |
| `Assign(what: [Filter])` | [what] would assign combat damage, before any is assigned. [CR 510.1] |
| `Enter(what?: [Filter], from?: [Zone], cast?: true or false or None, played?: Ref or None, put_by?: Ref or None)` | [what] would enter the battlefield, as it would be there. An ability about how its own source enters has `This`; one about others never applies to its source. [CR 614.1c, 614.1d, 614.12]<br>`from`: From one of these zones, if there are any.<br>`cast`: Whether it was cast.<br>`played`: Played by one of these players, as a land or as a spell. [CR 701.18b]<br>`put_by`: "If [a player] would put [what] onto the battlefield", as in `Moves`. |
| `TurnFaceUp(what?: [Filter])` | "As [this] is turned face up". [CR 614.1e] |
| `Attach(what?: [Filter], to?: [Filter])` | "As [what] becomes attached to [to]", when it enters attached to it as well. Not if it is attached to that already. [CR 614.1c, 701.3a] |
| `Transform(what?: [Filter])` | "As [this] transforms". [CR 701.27i] |

See [Act](#act), [CardType](#cardtype), [Filter](#filter), [Phase](#phase), [Ref](#ref), [Step](#step), [Zone](#zone).

## Instead

What happens to an event that would happen.

| | |
|---|---|
| `Do(Effects)` | It doesn't happen. This does, which may be nothing. |
| `Also(Effects)` | It happens, and this directly afterwards. In a prevention effect, the damage that was prevented is the number "prevented". [CR 615.5] |
| `Untapped` | It enters untapped, whatever says that it enters tapped. [CR 614.1d] |
| `Amount(Value)` | It is this much damage or life, or this many counters or tokens. |
| `Prevent(Value or None)` | Prevent the damage, or this much of it. [CR 615.1a] |
| `Redirect(Ref)` | The damage is dealt to this instead. [CR 614.9] |
| `To(zone: Zone, reveal?: true or false, bottom?: true or false, shuffle?: true or false)` | It goes to this zone.<br>`reveal`: "Reveal it".<br>`bottom`: "On the bottom".<br>`shuffle`: "Shuffle it into its owner's library". |
| `Regenerate` | Remove all damage from it, tap it, and remove it from combat instead of destroying it. [CR 614.8, 701.19] |
| `TwoCoins` | "Flip two coins and ignore one", for each that would be flipped. [CR 705.2] |
| `Heads` | The coin comes up heads, and they win the flip. [CR 705.3] |
| `ExtraDie` | "Roll that many dice plus one and ignore the lowest roll". [CR 706.6] |
| `ExtraDieFor(Ref)` | "Roll that many dice plus one and [who] chooses one of those rolls to ignore", having seen all of them. [CR 706.6] |
| `AttachedTo(Ref)` | "It enters attached to that creature", if it can be. [CR 301.5b] |
| `Tapped` | It enters tapped. |
| `Prepared` | It enters prepared, if it has a prepare spell. [CR 723.3a] |
| `Transformed` | It enters transformed, if it is a nonmodal double-faced card. [CR 616.1d, 702.145b] |
| `Counters(kind: CounterKind, count?: Value)` | It enters, or is turned face up, with these counters. [CR 122.6] |
| `Under(Ref)` | It enters under the control of this player. |
| `CopyOf(of: Ref, except?: [Except], then?: Effects, until?: Until)` | It enters, or is turned face up, as a copy of this. If there is nothing to copy, nothing changes. [CR 707.5, 614.1e]<br>`then`: "When you do", or what else happens after it has entered, unless it became a copy of something else after that. [CR 603.11, 707.9g]<br>`until`: "Until end of turn": how long it is one. [CR 611.2, 707.4] |
| `ExchangeText(Ref)` | "Exchange [its] text box and another creature's". [CR 612.5, 701.12h] |
| `Being([Modify])` | It is this as well: a part of its copiable values. [CR 208.2b, 707.2] |
| `Gains([Modify])` | Another permanent says that it is or has this as well, as long as it is there: that isn't copied. [CR 611.2e, 707.2] |
| `Joins(InCombat)` | It enters attacking or blocking as well, unless something else says how. [CR 508.4e] |
| `Tokens(TokenDef)` | "That many [these] tokens are created instead". |
| `TokensLike(Token)` | The same for any token: "that many tokens that are copies of [this]". [CR 707.2] |
| `OneTokenOfEach([Predefined])` | "Create one of each [of these] instead" of each token that this is about, with as many of each. [CR 701.7b] |
| `AndTokens(token: Token, count?: Value)` | "Those tokens plus [count] [token]" are created instead. They are tapped, or attacking, or whatever, if the others are. [CR 701.7b] |
| `TopOnly(number)` | Only this many cards from the top of the library are searched. [CR 701.23f] |
| `ManaTimes(number)` | "Twice as much of that mana": that many times as much. |
| `ManaOf(of: Palette, count?: Value or None, rather_than?: [ManaType])` | "[of] instead of any other type", the first type if there are several, and "[count] mana" if it says so. [CR 106.12b]<br>`rather_than`: "Colorless mana instead of white mana": only mana of these types becomes that. |
| `CountersLike(Ref)` | "Enters with a counter of that kind for each kind of counter on [of]". |
| `First(Effects)` | Do this before it happens: "as [this] enters, ...". `Effect::Change` in it is about the event, and `Effect::Link` remembers something for the abilities of what enters. [CR 614.12a] |

See [Except](#except), [InCombat](#incombat), [ManaType](#manatype), [Modify](#modify), [Palette](#palette), [Predefined](#predefined), [Ref](#ref), [Token](#token), [TokenDef](#tokendef), [Until](#until), [Value](#value), [Zone](#zone).

## Next

How much a shield can take. [CR 614.3, 615.3]

| | |
|---|---|
| `Time` | "The next time". With `Enter`, that is all that enter at the same time. [CR 615.8] |
| `Damage(Value)` | "The next [N] damage". [CR 615.7] |

See [Value](#value).

## Total

What is remembered of each player as a turn begins. [CR 608.2i]

One of `Life`, `Hand`, `UntappedLands`.

## Rolls

What a die shows.

| | |
|---|---|
| `Even` |  |
| `Odd` |  |
| `Is(Cmp, number)` |  |

See [Cmp](#cmp).

## Payment

Something other than mana that was used to activate an ability or cast a spell.

| | |
|---|---|
| `Life` | How much life was paid. [CR 118.3b] |
| `Loyalty` | How many loyalty counters were removed. [CR 606.4] |
| `Sacrificed` | How many permanents were sacrificed. [CR 701.21a] |

## Stat

A number that something has.

| | |
|---|---|
| `Power` |  |
| `Toughness` |  |
| `ManaValue` |  |
| `Life` |  |
| `Speed` | Of players. Without a speed it is 0. [CR 702.179a] |
| `Symbols(Color)` | "Black mana symbols in their mana costs". [CR 107.4] |

See [Color](#color).

## SoFar

What is counted from the beginning of the game.

| | |
|---|---|
| `Casts` | "The first spell you've cast this game". [CR 601.2i] |
| `CastsOf(text)` | "You've cast another spell named [name] this game", which counts this one too. |
| `Cycled(text)` | "You've cycled a card named [name] four or more times this game". [CR 702.29a] |
| `ExtraTurns` | "You haven't begun an extra turn this game". [CR 500.7] |

## PlanarFace

A face of the planar die. [CR 107.11, 107.12, 901.3a]

| | |
|---|---|
| `Blank` | Four of the six. |
| `Chaos` |  |
| `Planeswalker` |  |

## SpecialCost

A special action with a cost. [CR 116.2b, 116.2h, 116.2m]

| | |
|---|---|
| `TurnFaceUp` | For whatever cost that is done, also the two that follow. |
| `Morph` | Only for a morph or megamorph cost. [CR 702.37b, 702.37e] |
| `Manifested` | Only for the mana cost of a creature that was manifested. [CR 701.40b] |
| `Foretell` |  |
| `Unlock` |  |
| `Plot` |  |

## SpecialTime

When a player who has priority can take a special action.

| | |
|---|---|
| `AnyTime` | [CR 116.2e] |
| `YourTurn` | During their turn. [CR 116.2h] |
| `Sorcery` | In a main phase of theirs while the stack is empty. [CR 116.2g, 116.2k] |
| `ToCast` | If they could begin to cast this card. [CR 116.2f] |

## Written

What a card says about it.

| | |
|---|---|
| `word: Keyword` |  |
| `cost?: [Cost]` | The [keyword] cost, without the other costs that the rules add. [CR 702.1a] |
| `n?: Value or None` | The number after it. It is worked out again whenever it matters. [CR 702.1b] |
| `what?: [Filter]` | "From red", "[this] landwalk", "for artifacts". |
| `together?: [Together]` | "Craft with two that share a card type": what those have to be like together. [CR 702.167a] |
| `spares?: [Filter]` | What "this effect doesn't remove" from what has protection. [CR 702.16n, 702.16p] |
| `ability?: Ability or None` | "Forecast — [ability]": what the keyword is a part of. [CR 702.57a] |
| `below?: [Ability]` | What is printed below it, if that matters. Filled in when the card is read. [CR 702.165a] |
| `name?: Slot or None` | Tells it apart from others with the same word on this object, for `Condition::Paid` and the like. The word itself if it isn't there. |
| `costs?: [CostChange]` | "Equip {4}. This ability costs {1} less to activate for each ..." [CR 602.2b] |
| `per_turn?: number or None` | "Equip {0}. Activate only once each turn." [CR 602.5b] |

See [Ability](#ability), [Cost](#cost), [CostChange](#costchange), [Filter](#filter), [Keyword](#keyword), [Together](#together), [Value](#value).

## Palette

Types of mana to choose among. If there are none, no mana is made. [CR 106.5]

| | |
|---|---|
| `These([ManaType])` |  |
| `AnyColor` | One of the five. [CR 105.4] |
| `Chosen(Slot)` | "The chosen color". Nothing if none was chosen. [CR 607.5a] |
| `Circled` | "Either of the circled colors": those on this card, or whatever it copies. [CR 207.5] |
| `Triggering` | "Any type that land produced", in an ability that triggers on that. |
| `ColorsOf(Ref)` | "A color of a permanent you control". |
| `CommanderIdentity` | "Any color in your commander's color identity". Nothing without one. [CR 903.4f] |
| `CouldProduce(what: Ref, colors_only?: true or false)` | "Any type that a land you control could produce", or only "any color". [CR 106.7] |
| `Noted(text)` | "Any color chosen as you drafted cards named [this]". [CR 905.2b] |
| `AnyOf([Palette])` | "{U} or one mana of the chosen color": any of these. |

See [ManaType](#manatype), [Ref](#ref).

## WhenSpent

"When that mana is spent to [on], [body]." The spell, or the source of the ability, is `Ref::Triggering`, and an ability on the stack `TriggeringOther`. [CR 106.6]

| | |
|---|---|
| `on: Spending` |  |
| `body: Body` |  |
| `at_once?: true or false` | "If that mana is spent on": at once, without a trigger. |

See [Body](#body), [Spending](#spending).

## Keep

How long mana isn't lost. [CR 106.4, 500.5]

One of `EndOfCombat`, `EndOfTurn`.

## InCombat

How something enters combat by an effect. Its controller chooses what it attacks or blocks if the effect doesn't say. [CR 508.4, 509.4]

| | |
|---|---|
| `Attacking(whom?: Ref or None)` |  |
| `AttackingEach(Ref)` | For tokens: that many for each of these players, attacking "that player or a planeswalker they control". [CR 702.116a] |
| `AttackingPlayers(Ref)` | The same, but attacking that player. |
| `Blocking(what?: Ref or None)` |  |
| `BlockingCopied` | For tokens that are copies of attacking creatures: each is "blocking that creature". |

See [Ref](#ref).

## Number

A number that can be exchanged with another. [CR 701.12g]

| | |
|---|---|
| `Life(Ref)` |  |
| `Power(Ref)` |  |
| `Toughness(Ref)` |  |

See [Ref](#ref).

## Row

Part of a results table: for "10", "10-19", or "10+". [CR 706.3a]

| | |
|---|---|
| `from?: number` |  |
| `to?: number` |  |
| `does: Effects` |  |

## Ballot

What players vote for. [CR 701.38b]

| | |
|---|---|
| `Words([Slot])` | `Value::Stored("death")` is the number of death votes, and `Slot("death")` who cast them. |
| `Objects(what: [Filter], slot: Slot, up_to?: true or false)` | "Votes for a [what]": those with the most votes, or tied for most, are in `slot`.<br>`up_to`: "Votes for up to one [what]". |
| `Each(what: [Filter], slot: Slot, up_to?: true or false)` | "For another player", "for a creature you don't control": players or objects that can be others for each voter, who is `Slot("voter")`. Whatever has got a vote is in `slot`, and `Value::AmountFor` says how many. `up_to`: "votes for up to one". |
| `Secret(Ballot)` | "Each player secretly votes for": the votes are revealed together, so there is no order to speak of. [CR 101.4] |

See [Filter](#filter).

## Under

Whose control permanents enter under. [CR 110.2, 110.2a]

| | |
|---|---|
| `You` |  |
| `Owner` |  |
| `Player(Ref)` | "Under target player's control". `Slot("it")` is the card. |

See [Ref](#ref).

## PutFaceDown

How something is put somewhere face down.

| | |
|---|---|
| `being?: [Modify]` | All characteristics it has on the battlefield, such as "it's a Forest land". A 2/2 creature if there are none. [CR 708.2, 708.2a] |
| `manifest?: true or false` | "Manifest": it can be turned face up for its mana cost if it is a creature card. [CR 701.40a] |
| `cloak?: true or false` | "Cloak": the same, but it has ward {2}. [CR 701.58a] |

See [Modify](#modify).

## Until

How long an effect lasts. [CR 611.2a]

| | |
|---|---|
| `EndOfTurn` | "Until end of turn" or "this turn". [CR 514.2] |
| `EndOfCombat` | [CR 500.5a] |
| `NextTurn(Ref)` | "Until [their] next turn". [CR 500.4] |
| `NextStep(Step)` | "Until the next end step". [CR 500.4] |
| `NextStepOf(Step, Ref)` | "Until [their] next upkeep". [CR 500.4] |
| `AfterUntap(Ref)` | Until [their] next untap step has ended. Together with `Cant::UntapInStep` and `TurnOf` that is "it doesn't untap during your next untap step". [CR 701.43a] |
| `AfterUntapsOf(Ref, Value)` | Until so many untap steps of this object's controller have ended, whoever that is each time: "it doesn't untap during its controller's next two untap steps". |
| `EndOfNextTurn(Ref)` | "Until the end of [their] next turn". |
| `EndOfCombatNextTurn(Ref)` | "Until end of combat on [their] next turn", or until the end of that turn if there is none. |
| `DuringNextTurn(Ref)` | "During [their] next turn": it does nothing before that turn. Only for `Rules`. |
| `DuringNextPhase` | "That combat": during the phase after this one, which `Effect::Extra` has just added. It does nothing before that. Only for `Rules`. [CR 500.8] |
| `DuringNextCombat(Ref)` | "During [their] next combat phase": the first one of theirs to begin after this, whatever turn it is in. It does nothing before that. Only for `Rules`. [CR 500.11, 611.2a] |
| `While(Condition)` | "For as long as". What the effect affects is `Slot("#those")`, be it a spell or the permanent it becomes. [CR 611.2b] |
| `TakenFrom(Ref)` | "Until another player gains control of it", which this one controls now. [CR 701.54a] |
| `CastFromExile(Ref)` | "Until this card is cast from exile": where it is now. If it isn't there any more, it is over already. |
| `Event(When)` | "Until a player casts a creature spell": until this happens. [CR 611.2a] |
| `Planeswalk` | "Until a player planeswalks". [CR 901.11] |
| `LeavesPlane` | "Until a player planeswalks away from a plane", not only from a phenomenon. [CR 901.11] |
| `EndOfFollowingTurn` | "This turn and next turn", whoever's that is. [CR 514.2] |
| `Forever` | It says nothing about that. [CR 611.2a] |

See [Condition](#condition), [Ref](#ref), [Step](#step), [Value](#value), [When](#when).

## WordKind

| | |
|---|---|
| `Color` |  |
| `BasicLandType` |  |
| `LandType` | Any land type, basic or not. |
| `CreatureType` |  |
| `CardType` | "Choose a card type". [CR 205.2a] |
| `PlaneswalkerType` | "Choose a planeswalker type". [CR 205.3j] |

## Except

What comes after "except" when something is copied. It becomes part of what copies of the copy will have. [CR 707.9]

| | |
|---|---|
| `Loyalty(Value)` | "Its starting loyalty is 1". [CR 306.5b, 707.9b] |
| `Is([Modify])` | "It's 7/7", "it's an artifact in addition to its other types", "it has haste". [CR 707.9a, 707.9b] |
| `ThisAbility` | "It has this ability": the one that is resolving. [CR 707.9a] |
| `OtherAbilities` | "It has [this]'s other abilities": what it has printed besides the one that makes it a copy. Only for something that enters as a copy. [CR 707.9a] |
| `NoManaCost` | "It has no mana cost". [CR 707.9b] |
| `KeepsColor` | "It doesn't copy that creature's color", but keeps its own. [CR 707.9c] |
| `Counters(kind: CounterKind, count?: Value)` | "It enters with [count] additional [kind] counters on it." Only for something that enters as a copy. [CR 707.9e] |
| `IfIs(what: [Filter], then: [Except])` | "If it's [what], ...". Only for something that enters as a copy. [CR 707.9f] |

See [Filter](#filter), [Modify](#modify), [Value](#value).

## Token

What token an effect creates.

| | |
|---|---|
| `Named(Predefined)` | "Create a Treasure token." [CR 111.10] |
| `CopyOf(of: Ref, except?: [Except])` | "A token that's a copy of" each of these. [CR 111.12, 707.2] |
| `OfCard(text)` | "Create a [name] token", if that is the name of a card. [CR 111.11] |
| `New(TokenDef)` | The effect describes it. [CR 111.3] |

See [Except](#except), [Predefined](#predefined), [Ref](#ref), [TokenDef](#tokendef).

## Change

How the targets of something are changed. [CR 115.7]

| | |
|---|---|
| `All` | "Change the target(s)": all of them to others, or none. [CR 115.7a] |
| `One` | "Change a target". [CR 115.7b] |
| `New` | "Change any targets" or "choose new targets". [CR 115.7c, 115.7d] |
| `Random` | "Reselect the targets at random": each among all that are legal, the present one too. One for which there is none stays. |

## Words

What there is to choose among.

| | |
|---|---|
| `Any(WordKind)` | "Choose a color", "choose a creature type". |
| `These([Word])` | "Choose Island or Swamp". |
| `ColorsSpent` | The colors of the mana spent on this: one that "shares a color with the mana spent on this activation cost". [CR 105.2, 602.2b] |
| `Named([text])` | Words without a meaning of their own, such as anchor words. [CR 607.2f, 607.2m, 614.12c] |
| `Fresh([text])` | "That hasn't been chosen" by this ability before. [CR 607.2d] |
| `AnySector` | One of the three sectors. [CR 702.158d] |
| `CardNames([Filter])` | "Choose a [nonland] card name": of a card like this. [CR 201.4, 201.4a] |
| `CreatureTypesOf(Ref)` | "One of its creature types". [CR 205.3m] |
| `CountersOn(Ref)` | "Choose a counter on [these]": one of their kinds. What puts or removes counters of the kind `"=slot"` is about the chosen one. [CR 122.1] |
| `SharedCardTypes(Ref)` | "Choose a card type shared among [these]": one that at least two of them have. [CR 205.2a] |
| `ManaSpent` | "The type of mana spent to pay this activation cost", one of them if there are several. Mana of it is `Palette::Chosen`. [CR 106.1b, 602.2b] |

See [Filter](#filter), [Ref](#ref), [Word](#word), [WordKind](#wordkind).

## Extra

Phases and steps that effects add to a turn.

| | |
|---|---|
| `Combat` | A combat phase. |
| `Main` | A main phase, which is a postcombat one. [CR 505.1a] |
| `Step(Step)` | A step, in a phase without any others if it comes after a phase. [CR 500.10] |

See [Step](#step).

## After

| | |
|---|---|
| `ThisPhase` |  |
| `ThisStep` |  |
| `Before(Step)` | Directly before the next one of these this turn. [CR 500.9] |

See [Step](#step).

## OtherNumber

How many modes are chosen if an optional cost of the spell is paid.

| | |
|---|---|
| `name: Slot` | The name of that cost. |
| `min: number` |  |
| `max: number` |  |

## IfSo

How many modes are chosen if something is so as they are chosen.

| | |
|---|---|
| `cond: Condition` |  |
| `min?: number` |  |
| `max: number` |  |

See [Condition](#condition).

## Fresh

Since when a mode hasn't been chosen.

| | |
|---|---|
| `Turn` | "That hasn't been chosen this turn". |
| `Ever` | "That hasn't been chosen". |

## Phase

[CR 500.1]

| | |
|---|---|
| `Beginning` |  |
| `Main` | Either of them. |
| `Combat` |  |
| `Ending` |  |

## TokenDef

The "text" of a token. What it leaves out, the token doesn't have. [CR 111.3]

| | |
|---|---|
| `name?: text or None` | Absent: its subtypes and the word "Token". [CR 111.4, 111.9] |
| `colors?: ColorSet` |  |
| `supertypes?: Supertypes` |  |
| `types: CardTypes` |  |
| `subtypes?: [Subtype]` |  |
| `loyalty?: number or None` |  |
| `chosen_type?: Slot or None` | "Of the chosen type": that comes before its other subtypes. |
| `abilities?: [Ability]` |  |
| `triggered_of?: Ref or None` | "With all triggered abilities of [those]", which are its own from then on. [CR 111.4] |
| `power?: Value or None` |  |
| `toughness?: Value or None` |  |
| `back?: TokenDef or None` | The back face of a double-faced token. [CR 111.10i, 712.2] |

See [Ability](#ability), [Ref](#ref), [Value](#value).

## Predefined

Tokens the rules define. Those whose abilities can't be expressed yet are missing. [CR 111.10]

| | |
|---|---|
| `Treasure` | [CR 111.10a] |
| `Food` | [CR 111.10b] |
| `Gold` | [CR 111.10c] |
| `Walker` | [CR 111.10d] |
| `Shard` | [CR 111.10e] |
| `Clue` | [CR 111.10f] |
| `Blood` | [CR 111.10g] |
| `Powerstone` | [CR 111.10h] |
| `Incubator` | Double-faced. [CR 111.10i, 701.53b] |
| `CursedRole` | Roles: Auras with only their own name. [CR 303.7, 111.10j] |
| `MonsterRole` | [CR 111.10k] |
| `RoyalRole` | [CR 111.10m] |
| `SorcererRole` | [CR 111.10n] |
| `VirtuousRole` | [CR 111.10p] |
| `WickedRole` | [CR 111.10q] |
| `YoungHeroRole` | [CR 111.10r] |
| `Map` | [CR 111.10s] |
| `Junk` | [CR 111.10t] |
| `Lander` | [CR 111.10u] |
| `Mutagen` | [CR 111.10v] |
| `Vibranium` | [CR 111.10w] |
| `Heartwood` | [CR 111.10x] |
