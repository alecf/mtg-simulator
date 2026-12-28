"""More single lines about cards that move, are cast from elsewhere, or are remembered."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, line_rule, more, rule
from .library_newer import GONE, INSTANT, NO_LAND, OPPONENT, STAY, UPKEEP, triggered

ENTERS = "Moves(what: [This], to: Battlefield)"
DIES = "Moves(what: [This], from: Battlefield, to: Graveyard)"
CREATURE = "Type(Creature)"
YARD = "In(Graveyard), OwnedBy(You)"
IMPRINTED = 'All([In(Exile), Among(Linked("exiled"))])'
IT, ONE, CARD = 'Slot("it")', 'Slot("one")', "Now(Triggering)"
#: Paid or lost: both remove the counters. [CR 107.14]
ENERGY = 'HowMuch(when: CountersRemoved(kind: "energy", what: [Among(You)]))'
#: This turn, out of a library.
MILLED = "Happened(when: Moves(from: Library, to: Graveyard))"
GREATEST = f"HowMuch(when: Casts(who: You, what: [{INSTANT}]), of_one: true)"


def activated(cost: str, *does: str, targets: str = "", more: str = "") -> str:
    aims = f"targets: [{targets}], " if targets else ""
    return f"Activated(cost: [{cost}], {more}body: ({aims}effects: [{', '.join(does)}]))"


def one_of(slot: str, options: dict[str, str]) -> list[str]:
    """ "Do this or that": chosen as it resolves, since they aren't modes."""
    names = ", ".join(f'"{name}"' for name in options)
    return [
        f'ChooseWord(from: Named([{names}]), slot: "{slot}")',
        *(f'If(cond: Chose("{slot}", "{n}"), then: [{does}])' for n, does in options.items()),
    ]


def gains(what: str, *words: str) -> dict[str, str]:
    return {
        w: f"Lasting(what: {what}, does: [Gain([Keyword({w.title().replace(' ', '')})])]{STAY})"
        for w in words
    }


#: Both have the same card types.
ALIKE = ", ".join(
    f'Compare(TypesAmong(Slot("{s}")), Eq, TypesAmong(Each([Slot("a"), Slot("b")])))' for s in "ab"
)

LINES: dict[str, list[str]] = {
    # Kosei, Penitent Warlord
    'As long as ~ is enchanted, equipped, and has a counter on it, ~ has "Whenever Kosei deals combat damage to an opponent, you draw '
    'that many cards and Kosei deals that much damage to each other opponent."': [
        'Static(what: [This, HasCounter(None)], only_if: AllOf([Exists([Subtype("Aura"), AttachedTo([This])]), '
        'Exists([Subtype("Equipment"), AttachedTo([This])])]), does: [Gain(['
        + triggered(
            "Damage(source: [This], to: [Opponent], combat_only: true)",
            "Draw(who: You, count: TriggeringAmount)",
            "Damage(to: All([Opponent, Not(Among(TriggeringPlayer))]), amount: TriggeringAmount)",
        )
        + "])])"
    ],
    # Demonic Covenant
    "At the beginning of your end step, create a 5/5 black Demon creature token with flying, then mill two cards. If two cards that share "
    "all their card types were milled this way, sacrifice ~.": [
        triggered(
            "Step(step: End, whose: You)",
            'Create(token: New(colors: [Black], types: [Creature], subtypes: ["Demon"], power: N(5), toughness: N(5), '
            "abilities: [Keyword(Flying)]))",
            'Mill(who: You, count: N(2), slot: "milled")',
            'ForEach(what: Slot("milled"), slot: "a", do: [ForEach(what: Those(Slot("milled"), [Not(Among(Slot("a")))]), slot: "b", '
            f'do: [If(cond: AllOf([{ALIKE}]), then: [Remember(slot: "alike", value: N(1))])])])',
            'If(cond: Compare(Stored("alike"), Ge, N(1)), then: [Sacrifice(who: You, what: [This])])',
        )
    ],
    # Omnath, Locus of All
    "At the beginning of your first main phase, look at the top card of your library. You may reveal that card if it has three or more "
    "colored mana symbols in its mana cost. If you do, add three mana in any combination of its colors and put it into your hand. If you "
    "don't reveal it, put it into your hand.": [
        triggered(
            "MainPhase(whose: You, nth: 1)",
            'Note(what: Top(), slot: "it")',
            f"Reveal(what: {IT}, to: You)",
            f"If(cond: Compare(ManaSymbols([White, Blue, Black, Red, Green], {IT}), Ge, N(3)), then: [May(then: ["
            f"Reveal(what: {IT}), AddManaOf(choices: ColorsOf({IT}), count: N(3))])])",
            f"Move(what: {IT}, to: Hand)",
        )
    ],
    # Inspired Idea
    "Draw three cards. [Your maximum hand size is reduced by three for the rest of the game.]": [
        'Spell(effects: [Draw(who: You, count: N(3)), If(cond: Not(Paid("Cleave")), then: '
        f"[Rules(rules: [HandSize(who: You, to: Change(N(-3)))]{STAY})])])"
    ],
    # Coram, the Undertaker
    "During each of your turns, you may play a land and cast a spell from among cards in graveyards that were put there from libraries "
    "this turn.": [
        f"MayPlayFrom(from: Graveyard, whose: Players, what: [{kind}, {MILLED}], once: true)"
        for kind in ("Type(Land)", NO_LAND)
    ],
    # Ian Malcolm, Chaotician
    "During each player's turn, that player may cast a spell from among the cards they don't own exiled with ~, and mana of any type can be "
    "spent to cast it.": [
        "PlayersHave(who: All([Player, ActivePlayer]), have: [MayPlayFrom(from: Exile, "
        f'what: [Among(Linked("exiled")), Not(OwnedBy(You)), {NO_LAND}], any_mana: true, once: true)])'
    ],
    # Uba Mask: whoever would draw exiled their own card.
    "If a player would draw a card, that player exiles that card face up instead.": [
        "Replace(would: Draw(who: Players), does: [Do([Move(what: Top(of: TriggeringPlayer), to: Exile, "
        'slot: "exiled"), Link("exiled")])])'
    ],
    "Each player may play lands and cast spells from among cards they exiled with ~ this turn.": [
        'PlayersHave(who: Players, have: [MayPlayFrom(from: Exile, what: [Among(Linked("exiled")), OwnedBy(You), '
        "Happened(when: Moves(to: Exile))])])"
    ],
    # Qasali Ambusher
    "If a creature is attacking you and you control a Forest and a Plains, you may cast ~ without paying its mana cost and as though it had "
    "flash.": [
        f'AlternativeCost(cost: [], name: "ambush", only_if: AllOf([Exists([{CREATURE}, AttackingWhom(You)]), '
        'Exists([Subtype("Forest"), ControlledBy(You)]), Exists([Subtype("Plains"), ControlledBy(You)])]))',
        'AsThoughFlash(of: Spells(cast_by: You, what: [This]), only_if: Paid("ambush"))',
    ],
    # Quantum Reduction
    "You may cast this spell as though it had flash if it's cast using teamwork.": [
        'AsThoughFlash(of: Spells(cast_by: You, what: [This]), only_if: Paid("Teamwork"))'
    ],
    # Rally the Horde
    "Exile the top card of your library. Exile the top card of your library. Exile the top card of your library. If the last card exiled "
    "isn't a land card, repeat this process. Create a 1/1 red Warrior creature token for each nonland card exiled this way.": [
        "Spell(effects: [Process(does: ["
        + 3
        * (
            'Move(what: Top(), to: Exile, slot: "last"), Note(what: Each([Slot("all"), Slot("last")]), slot: "all"), '
        )
        + f'], again: Exists([In(Exile), Among(Slot("last")), {NO_LAND}])), '
        f'Create(count: Count(Those(Slot("all"), [{NO_LAND}])), '
        'token: New(colors: [Red], types: [Creature], subtypes: ["Warrior"], power: N(1), toughness: N(1)))])'
    ],
    # Lich's Mirror
    "If you would lose the game, instead shuffle your hand, your graveyard, and all permanents you own into your library, then draw seven "
    "cards and your life total becomes 20.": [
        "Replace(would: LoseGame(who: You), does: [Do([Move(what: Each([All([In(Hand), OwnedBy(You)]), "
        f"All([{YARD}]), All([OwnedBy(You)])]), to: Library), Shuffle(who: You), Draw(who: You, count: N(7)), "
        "SetLife(who: You, to: N(20))])])"
    ],
    # Maralen, Fae Ascendant
    "Once each turn, you may cast a spell with mana value less than or equal to the number of Elves and Faeries you control from among cards "
    "exiled with ~ this turn without paying its mana cost.": [
        f'MayPlayFrom(from: Exile, what: [Among(Linked("exiled")), {NO_LAND}, Happened(when: Moves(to: Exile)), '
        'ManaValue(Le, Count(All([OneOf([Subtype("Elf"), Subtype("Faerie")]), ControlledBy(You)])))], '
        "once: true, any_turn: true, paying: Some([]))"
    ],
    # Cemetery Prowler: what is in both is what each has, without what they have together.
    "Spells you cast cost {1} less to cast for each card type they share with cards exiled with ~.": [
        'CostChange(of: Spells(cast_by: You), by: Less(mana: "{1}"), times: Sum([TypesAmong(Triggering), '
        f"TypesAmong({IMPRINTED}), Times(-1, TypesAmong(Each([Triggering, {IMPRINTED}])))]))"
    ],
    # Weftwalking
    "The first spell each player casts during each of their turns may be cast without paying its mana cost.": [
        "MayPayFor(who: All([Player, ActivePlayer, SpellsCast(Eq, 0)]), what: [], cost: [])"
    ],
    # Opal Titan
    "When an opponent casts a creature spell, if ~ is an enchantment, ~ becomes a 4/4 Giant creature with protection from each of that "
    "spell's colors.": [
        triggered(
            f"Casts(who: Opponents, what: [{CREATURE}])",
            'Lasting(what: This, does: [CardTypes(types: [Creature]), Subtypes(types: ["Giant"]), '
            f"Base(power: N(4), toughness: N(4))]{STAY})",
            *(
                f"If(cond: Is(Triggering, [Color({c})]), then: [Lasting(what: This, "
                f"does: [Gain([Named(word: Protection, what: [Color({c})])])]{STAY})])"
                for c in ("White", "Blue", "Black", "Red", "Green")
            ),
            more="only_if: Is(This, [Type(Enchantment)]), ",
        )
    ],
    # Naya Soulbeast
    "When you cast this spell, each player reveals the top card of their library. ~ enters with X +1/+1 counters on it, where X is the "
    "total mana value of all cards revealed this way.": [
        triggered(
            "Casts(who: You, what: [This])",
            'Note(what: Top(of: Players), slot: "tops")',
            'Reveal(what: Slot("tops"))',
            'Remember(slot: "x", value: ManaValue(Slot("tops")))',
            f"Rules(rules: [Replace(would: Enter(what: [Among({CARD})]), "
            f'does: [Counters(kind: "+1/+1", count: Stored("x"))])]{STAY})',
            more="zone: Stack, ",
        )
    ],
    # Cherished Hatchling
    "When ~ dies, you may cast Dinosaur spells this turn as though they had flash, and whenever you cast a Dinosaur spell this turn, it gains "
    '"When ~ enters, you may have it fight another target creature."': [
        triggered(
            DIES,
            'Rules(rules: [AsThoughFlash(of: Spells(cast_by: You, what: [Subtype("Dinosaur")]))])',
            'Delayed(this_turn: true, ability: (when: Casts(who: You, what: [Subtype("Dinosaur")]), body: (effects: ['
            "Lasting(what: Triggering, does: [Gain(["
            + triggered(
                ENTERS,
                "May(then: [Fight(This, Target(0))])",
                targets=f"(what: [{CREATURE}, Other])",
            )
            + f"])]{STAY})])))",
        )
    ],
    # Relentless Dead: only the X that is the target's mana value returns it.
    "When ~ dies, you may pay {X}. If you do, return another target Zombie creature card with mana value X from your graveyard to the "
    "battlefield.": [
        triggered(
            DIES,
            "MayPay(cost: [Generic(ManaValue(Target(0)))], then: [Move(what: Target(0), to: Battlefield)])",
            targets=f'(what: [{CREATURE}, Subtype("Zombie"), {YARD}, Not(Among(Now(This)))])',
        )
    ],
    # Võx, Child of the Collective
    "When ~ enters and at the beginning of your first main phase, the next artifact creature spell and the next Spacecraft spell you cast this "
    "turn have undaunted.": [
        triggered(
            f"AnyOf([{ENTERS}, MainPhase(whose: You, nth: 1)])",
            f"NextSpell(what: [Type(Artifact), {CREATURE}], does: [Gain([Keyword(Undaunted)])])",
            'NextSpell(what: [Subtype("Spacecraft")], does: [Gain([Keyword(Undaunted)])])',
        )
    ],
    # Lagrella, the Magpie
    "When ~ enters, exile any number of other target creatures controlled by different players until ~ leaves the battlefield. When an "
    "exiled card enters under your control this way, put two +1/+1 counters on it.": [
        triggered(
            ENTERS,
            "ExileUntilLeaves(what: Target(0))",
            'Note(what: Now(Target(0)), slot: "gone")',
            f"Delayed(always: true, ability: (when: Moves(what: [Among(Now({GONE})), ControlledBy(You)], from: Exile, "
            'to: Battlefield), body: (effects: [PutCounters(kind: "+1/+1", count: N(2), on: Triggering)])))',
            targets=f"(what: [{CREATURE}, Other], min: N(0), max: N(1000), together: [DifferentPlayers])",
        )
    ],
    # Eon Frolicker
    "When ~ enters, if you cast it, target opponent takes an extra turn after this one. Until your next turn, you and planeswalkers you control "
    "gain protection from that player.": [
        triggered(
            ENTERS,
            "ExtraTurn(who: Target(0))",
            "Rules(rules: [PlayersHave(who: You, have: [Named(word: Protection, what: [ControlledBy(Target(0))])]), "
            "Static(what: [Type(Planeswalker), ControlledBy(You)], "
            "does: [Gain([Named(word: Protection, what: [ControlledBy(Target(0))])])])], until: NextTurn(You))",
            targets=OPPONENT,
            more="only_if: WasCast(You), ",
        )
    ],
    # Dack Fayden, Helping Hand
    "When ~ enters, reveal cards from the top of your library until you reveal X creature cards, where X is the number of opponents you have. "
    "Put those creature cards onto the battlefield, then shuffle. They're goaded for the rest of the game. For each of those permanents, choose "
    "a different opponent. Each opponent gains control of the permanent for which they were chosen.": [
        triggered(
            ENTERS,
            f'Note(what: TopUntil(what: [{CREATURE}], count: Count(Opponents)), slot: "all")',
            'Reveal(what: Slot("all"))',
            f'Move(what: Those(Slot("all"), [{CREATURE}]), to: Battlefield, slot: "put")',
            "Shuffle(who: You)",
            f'Lasting(what: Slot("put"), does: [Goaded]{STAY})',
            'ForEach(what: Slot("put"), slot: "one", do: ['
            'Choose(from: [Opponent, Not(Among(Slot("done")))], slot: "they"), '
            'Note(what: Each([Slot("done"), Slot("they")]), slot: "done"), '
            f'Lasting(what: {ONE}, does: [Control(Slot("they"))]{STAY})])',
        )
    ],
    # Parallel Thoughts: the pile is in an order that nobody knows, so its top card is any of them.
    "When ~ enters, search your library for seven cards, exile them in a face-down pile, and shuffle that pile. Then shuffle your library.": [
        triggered(
            ENTERS,
            'Search(what: [], max: N(7), slot: "it")',
            f'Move(what: {IT}, to: Exile, face_down: (), slot: "exiled")',
            'Link("exiled")',
            "Shuffle()",
        )
    ],
    "If you would draw a card, you may instead put the top card of the pile you exiled into your hand.": [
        "Replace(would: Draw(who: You), may: true, does: [Do([Choose(from: [In(Exile), "
        f'Among(Linked("exiled"))], random: true, slot: "one"), Move(what: {ONE}, to: Hand)])])'
    ],
    # Aradesh, the Founder
    "Whenever a creature you control attacks, if it enlisted a creature this combat, the creature that attacked gains double strike until end of "
    "turn. If that creature's power is 4 or greater, draw a card.": [
        triggered(
            f"Attacks(what: [{CREATURE}, ControlledBy(You)])",
            "Lasting(what: Triggering, does: [Gain([Keyword(DoubleStrike)])])",
            "If(cond: Is(Triggering, [Power(Ge, N(4))]), then: [Draw(who: You)])",
            more="only_if: Happened(when: Does(act: Enlist, what: [], to: [Among(Triggering)]), during: Combat), ",
        )
    ],
    # Spellweaver Helix: a copy that is cast isn't a card. [CR 707.12]
    "Whenever a player casts a card, if it has the same name as one of the cards exiled with ~, you may copy the other. If you do, you may cast "
    "the copy without paying its mana cost.": [
        triggered(
            f"Casts(who: Players, what: [Not(SpellCopy), NameOf({IMPRINTED})])",
            f'Note(what: Those({IMPRINTED}, [Not(NameOf(Triggering))]), slot: "other")',
            f'If(cond: Compare(Count(Slot("other")), Eq, N(0)), then: [Choose(from: [In(Exile), Among({IMPRINTED})], slot: "other")])',
            'May(then: [CopyCard(what: Slot("other"), slot: "copy"), CastFree(what: Slot("copy"))])',
            more=f"only_if: Compare(Count({IMPRINTED}), Ge, N(2)), ",
        )
    ],
    # Ice Cave: one payment is enough, so nobody is asked after it.
    "Whenever a player casts a spell, any other player may pay that spell's mana cost. If a player does, counter the spell.": [
        triggered(
            "Casts(who: Players)",
            'ForEach(what: All([Player, Not(Among(TriggeringPlayer))]), slot: "p", do: ['
            'If(cond: Compare(Stored("paid"), Eq, N(0)), then: ['
            'MayPay(who: Slot("p"), cost: [ManaCostOf(of: Triggering)], then: [Remember(slot: "paid", value: N(1))])])])',
            'If(cond: Compare(Stored("paid"), Ge, N(1)), then: [Counter(Triggering)])',
        )
    ],
    # Spirit of Resilience
    "Whenever one or more cards leave your graveyard, put a +1/+1 counter on ~, then you may have ~ become a copy of an artifact or creature card "
    "from among those cards until end of turn.": [
        triggered(
            "Moves(what: [OwnedBy(You), Not(Token)], from: Graveyard)",
            'PutCounters(kind: "+1/+1", on: This)',
            f'Note(what: Those(Triggering, [OneOf([Type(Artifact), {CREATURE}])]), slot: "all")',
            'ForEach(what: Slot("all"), slot: "one", do: [If(cond: Compare(Stored("copied"), Eq, N(0)), then: [May(then: ['
            f'BecomeCopy(what: This, of: {ONE}, until: EndOfTurn), Remember(slot: "copied", value: N(1))])])])',
            more="together: true, ",
        )
    ],
    # Feather, Radiant Arbiter
    "Whenever you cast a noncreature spell that targets only ~, you may choose any number of other creatures that spell could target and pay {2} for "
    "each of those creatures. If you do, for each of those creatures, copy that spell. The copy targets that creature.": [
        triggered(
            f"Casts(who: You, what: [Not({CREATURE}), TargetsOnly([This])])",
            f'Choose(from: [{CREATURE}, Other, CouldTarget(Triggering)], min: N(0), max: N(1000), slot: "some")',
            'If(cond: Compare(Count(Slot("some")), Ge, N(1)), then: ['
            'MayPay(cost: [Repeat(Count(Slot("some")), [Mana("{2}")])], then: [Copy(what: Triggering, each: Slot("some"))])])',
        )
    ],
    # Gandalf of the Secret Fire
    "Whenever you cast an instant or sorcery spell from your hand during an opponent's turn, exile that card with three time counters on it instead of "
    "putting it into your graveyard as it resolves. Then if the exiled card doesn't have suspend, it gains suspend.": [
        triggered(
            f"Casts(who: You, what: [{INSTANT}, CastFrom(Hand)])",
            "Rules(rules: [Replace(would: Move(what: [Among(Triggering)], from: Stack, to: Graveyard, resolving: true), "
            f'does: [To(zone: Exile), Also([PutCounters(kind: "time", count: N(3), on: {CARD}), '
            f"Lasting(what: Those({CARD}, [Not(Has(Suspend))]), does: [Gain([Keyword(SuspendOnly)])]{STAY})])])]{STAY})",
            more="provided: TurnOf(Opponents), ",
        )
    ],
    # Wiretapping
    "Whenever you draw your first card during each of your draw steps, draw a card. Then if you have nine or more cards in hand, you may play the "
    "exiled card without paying its mana cost.": [
        triggered(
            "Draws(who: You, only_first: true)",
            "Draw(who: You)",
            "If(cond: Compare(HandSize(You), Ge, N(9)), then: "
            '[CastFree(what: Linked("exiled"), play: true)])',
        )
    ],
    # Priority Boarding
    "Whenever you roll a die, you may reveal the top card of your library. Do this only once each turn. Whenever you reveal a card with mana value less "
    "than the result this way, you may exile it. If you do, you may play it this turn.": [
        triggered(
            "Rolls(who: You)",
            f'May(then: [Note(what: Top(), slot: "it"), Reveal(what: {IT}), If(cond: AllOf([Compare(Count({IT}), Ge, N(1)), '
            f"Compare(ManaValue({IT}), Lt, TriggeringAmount)]), then: [Reflexive(body: (effects: [May(then: ["
            f'Move(what: {IT}, to: Exile, slot: "gone"), Rules(rules: [MayPlay(what: {GONE})])])]))])])',
            more="do_once: true, ",
        )
    ],
    # Stromgald Spy
    "Whenever ~ attacks and isn't blocked, you may have defending player play with their hand revealed for as long as ~ remains on the battlefield. If "
    "you do, ~ assigns no combat damage this turn.": [
        triggered(
            "Unblocked(what: [This])",
            'May(then: [Note(what: Defender, slot: "they"), '
            'Rules(rules: [Shows(what: All([In(Hand), OwnedBy(Slot("they"))]), to: Players)], until: While(Exists([This]))), '
            "Rules(rules: [Cant(what: AssignCombatDamage([This]))])])",
        )
    ],
    # Meandering Towershell: not in another combat of this turn, and never if that turn has none.
    "Whenever ~ attacks, exile it. Return it to the battlefield under your control tapped and attacking at the beginning of the declare attackers step "
    "on your next turn.": [
        triggered(
            "Attacks(what: [This])",
            'Move(what: This, to: Exile, slot: "gone")',
            'Remember(slot: "turn", value: TurnNumber)',
            "Delayed(next: true, until: EndOfNextTurn(You), ability: (when: Step(step: DeclareAttackers, whose: You), "
            'provided: Compare(TurnNumber, Gt, Stored("turn")), body: (effects: '
            f"[Move(what: {GONE}, to: Battlefield, under: You, tapped: true, combat: Attacking())])))",
        )
    ],
    # Aetherplasm
    "Whenever ~ blocks a creature, you may return ~ to its owner's hand. If you do, you may put a creature card from your hand onto the battlefield "
    "blocking that creature.": [
        triggered(
            f"Blocks(what: [This], whom: [{CREATURE}], each: true)",
            'May(then: [Move(what: This, to: Hand, slot: "back"), If(cond: Compare(Count(Slot("back")), Ge, N(1)), then: ['
            f'Choose(from: [In(Hand), OwnedBy(You), {CREATURE}], min: N(0), slot: "one"), '
            f"Move(what: {ONE}, to: Battlefield, combat: Blocking(what: TriggeringOther))])])",
        )
    ],
    # Panglacial Wurm
    "While you're searching your library, you may cast this card from your library.": [
        "CastWhileSearching"
    ],
    # Rootwater Shaman: "enchant creature you control" is another ability.
    "You may cast Aura spells with enchant creature as though they had flash.": [
        "AsThoughFlash(of: Spells(cast_by: You, "
        f'what: [Subtype("Aura"), HasExactly(Enchant([{CREATURE}]))]))'
    ],
    # Pure Intentions
    "Whenever a spell or ability an opponent controls causes you to discard cards this turn, return those cards from your graveyard to your hand.": [
        "Spell(effects: [Delayed(this_turn: true, ability: (when: Discards(who: You, caused_by: Opponents), together: true, "
        f"body: (effects: [Move(what: Those({CARD}, [In(Graveyard)]), to: Hand)])))])"
    ],
    # Mavinda, Students' Advocate
    "{0}: You may cast target instant or sorcery card from your graveyard this turn. If that spell doesn't target a creature you control, it costs {8} "
    "more to cast this way. If that spell would be put into your graveyard, exile it instead. Activate only once each turn.": [
        activated(
            'Mana("{0}")',
            f'Note(what: Target(0), slot: "it"), Rules(rules: [MayPlay(what: {IT}, from: Graveyard, name: "mavinda"), '
            f'CostChange(of: Spells(cast_by: You, what: [Among(Now({IT})), Not(Targets([In(Battlefield), {CREATURE}, ControlledBy(You)]))], '
            'paid: "mavinda"), by: More([Mana("{8}")])), '
            f'Replace(would: Move(what: [Among(Now({IT})), PaidFor("mavinda")], from: Stack, to: Graveyard), '
            "does: [To(zone: Exile)])])",
            targets=f"(what: [{INSTANT}, {YARD}])",
            more="per_turn: 1, ",
        )
    ],
    # Marshland Bloodcaster
    "{1}{B}, {T}: Rather than pay the mana cost of the next spell you cast this turn, you may pay life equal to that spell's mana value.": [
        activated(
            'Mana("{1}{B}"), Tap',
            "NextSpell(what: [], rules: [MayPayFor(who: You, what: [], cost: [Life(ManaValue(This))])])",
        )
    ],
    # Hauntwoods Shrieker
    "{1}{G}: Reveal target face-down permanent. If it's a creature card, you may turn it face up.": [
        activated(
            'Mana("{1}{G}")',
            "Reveal(what: Target(0))",
            f"If(cond: Is(Target(0), [Printed([{CREATURE}])]), then: [May(then: [TurnFaceUp(Target(0))])])",
            targets="(what: [FaceDown, In(Battlefield)])",
        )
    ],
    # Flowstone Sculpture
    "{2}, Discard a card: Put a +1/+1 counter on ~ or ~ gains flying, first strike, or trample.": [
        activated(
            'Mana("{2}"), Discard(what: [])',
            *one_of(
                "pick",
                {
                    "+1/+1 counter": 'PutCounters(kind: "+1/+1", on: This)',
                    **gains("This", "flying", "first strike", "trample"),
                },
            ),
        )
    ],
    # Nature's Blessing
    "{G}{W}, Discard a card: Put a +1/+1 counter on target creature or that creature gains banding, first strike, or trample.": [
        activated(
            'Mana("{G}{W}"), Discard(what: [])',
            *one_of(
                "pick",
                {
                    "+1/+1 counter": 'PutCounters(kind: "+1/+1", on: Target(0))',
                    **gains("Target(0)", "banding", "first strike", "trample"),
                },
            ),
            targets=f"(what: [{CREATURE}])",
        )
    ],
    # Niko, Light of Hope
    "{2}, {T}: Exile target nonlegendary creature you control. Shards you control become copies of it until the next end step. Return it to the battlefield "
    "under its owner's control at the beginning of the next end step.": [
        activated(
            'Mana("{2}"), Tap',
            'Move(what: Target(0), to: Exile, slot: "gone")',
            f'BecomeCopy(what: All([Subtype("Shard"), ControlledBy(You)]), of: {GONE}, until: NextStep(End))',
            f"Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [Move(what: {GONE}, to: Battlefield, under: Owner)])))",
            targets=f"(what: [{CREATURE}, Not(Supertype(Legendary)), ControlledBy(You)])",
        )
    ],
    # Sword of the Ages
    "{T}, Sacrifice ~ and any number of creatures you control: ~ deals X damage to any target, where X is the total power of the creatures sacrificed this way, "
    "then exile ~ and those creature cards.": [
        activated(
            f'Tap, Sacrifice(what: [This]), Sacrifice(what: [{CREATURE}, Other], count: OrMore(N(0)), slot: "paid")',
            'Damage(to: Target(0), amount: Power(Slot("paid")))',
            f'Move(what: Each([Now(This), Those(Now(Slot("paid")), [{CREATURE}])]), to: Exile)',
            targets="(what: [AnyTarget])",
        )
    ],
    # Altar of the Lost
    "{T}: Add two mana in any combination of colors. Spend this mana only to cast spells with flashback from a graveyard.": [
        activated(
            "Tap",
            "AddManaOf(choices: AnyColor, count: N(2), only: [Cast([Has(Flashback), CastFrom(Graveyard)])])",
        )
    ],
    # Creeping Peeper
    "{T}: Add {U}. Spend this mana only to cast an enchantment spell, unlock a door, or turn a permanent face up.": [
        activated(
            "Tap",
            "AddManaOf(choices: These([Blue]), only: [Cast([Type(Enchantment)]), Special(of: Unlock), Special(of: TurnFaceUp)])",
        )
    ],
    # Volshe Tideturner
    "{T}: Add {U}. Spend this mana only to cast an instant or sorcery spell or a kicked spell.": [
        activated(
            "Tap",
            f'AddManaOf(choices: These([Blue]), only: [Cast([{INSTANT}]), Cast([PaidFor("Kicker")])])',
        )
    ],
    # Garth One-Eye
    "{T}: Choose a card name that hasn't been chosen from among Disenchant, Braingeyser, Terror, Shivan Dragon, Regrowth, and Black Lotus. Create a copy of the "
    "card with the chosen name. You may cast the copy.": [
        activated(
            "Tap",
            'ChooseWord(from: Fresh(["Disenchant", "Braingeyser", "Terror", "Shivan Dragon", "Regrowth", "Black Lotus"]), slot: "name")',
            'CopyNamedCard(name: "name", slot: "copy")',
            'CastPaying(what: Slot("copy"))',
        )
    ],
    # Alaundo the Seer
    "{T}: Draw a card, then exile a card from your hand and put a number of time counters on it equal to its mana value. It gains \"When the last time counter is "
    "removed from this card, if it's exiled, you may cast it without paying its mana cost. If you cast a creature spell this way, it gains haste until end of "
    'turn." Then remove a time counter from each other card you own in exile.': [
        activated(
            "Tap",
            "Draw(who: You)",
            'Choose(from: [In(Hand), OwnedBy(You)], slot: "one")',
            f'Move(what: {ONE}, to: Exile, slot: "it")',
            f'PutCounters(kind: "time", count: ManaValue({IT}), on: {IT})',
            f"Lasting(what: {IT}, does: [Gain(["
            + triggered(
                'LastCounterRemoved(kind: "time", what: [This])',
                'CastFree(what: This, slot: "cast")',
                f'Lasting(what: Those(Slot("cast"), [{CREATURE}]), does: [Gain([Keyword(Haste)])])',
                more="only_if: Is(This, [In(Exile)]), zone: Exile, ",
            )
            + f"])]{STAY})",
            f'RemoveCounters(kind: "time", count: N(1), from: All([In(Exile), OwnedBy(You), Not(Among({IT}))]))',
        )
    ],
    # Sutured Ghoul
    "As ~ enters, exile any number of creature cards from your graveyard.": [
        f'Replace(would: Enter(), does: [First([Choose(from: [{YARD}, {CREATURE}], min: N(0), max: N(1000), slot: "it"), '
        f'Move(what: {IT}, to: Exile, slot: "exiled"), Link("exiled")])])'
    ],
    "~'s power is equal to the total power of the exiled cards and its toughness is equal to their total toughness.": [
        f"Defines([Base(power: Power({IMPRINTED}), toughness: Toughness({IMPRINTED}))])"
    ],
    # Scion of Halaster
    'Commander creatures you own have "The first time you would draw a card each turn, instead look at the top two cards of your library. Put one of them into your '
    'graveyard and the other back on top of your library. Then draw a card."': [
        f"Static(what: [Commander, {CREATURE}, OwnedBy(You)], does: [Gain([Replace(would: Draw(who: You), "
        "only_if: Compare(HowOften(when: Draws(who: You)), Eq, N(0)), does: [Do(["
        f'Note(what: Top(count: N(2)), slot: "it"), Reveal(what: {IT}, to: You), '
        f'Choose(from: [In(Library), Among({IT})], slot: "one"), Move(what: {ONE}, to: Graveyard), Draw(who: You)])])])])'
    ],
    # Retriever Phoenix
    "As long as this card is in your graveyard, if you would learn, you may instead return this card to the battlefield.": [
        "Replace(would: Act(act: Learn, who: You), zone: Graveyard, may: true, does: [Do([Move(what: This, to: Battlefield)])])"
    ],
    # Firestorm Phoenix
    "If ~ would die, return it to its owner's hand instead. Until that player's next turn, that player plays with that card revealed in their hand and can't "
    "play it.": [
        f"Replace(would: Move(what: [This, {CREATURE}], from: Battlefield, to: Graveyard), does: [To(zone: Hand), "
        "Also([Rules(rules: [Shows(what: Now(This), to: Players), Cant(what: Use(Spells(what: [Among(Now(This))])))], "
        "until: NextTurn(Owner(This)))])])"
    ],
    # Lobelia, Defender of Bag End
    "When ~ enters, look at the top card of each opponent's library and exile those cards face down.": [
        triggered(
            ENTERS,
            'Note(what: Top(of: Opponents), slot: "it")',
            f"Reveal(what: {IT}, to: You)",
            f'Move(what: {IT}, to: Exile, face_down: (), slot: "exiled")',
            'Link("exiled")',
        )
    ],
    # Blaster Hulk
    "This spell costs {1} less to cast for each {E} you've paid or lost this turn.": [
        f'CostChange(of: This, by: Less(mana: "{{1}}"), times: {ENERGY})'
    ],
    # Serum Powder
    "Any time you could mulligan and this card is in your hand, you may exile all the cards from your hand, then draw that many cards.": [
        'CouldMulligan((effects: [Move(what: All([In(Hand), OwnedBy(You)]), to: Exile, slot: "gone"), '
        f"Draw(who: You, count: Count({GONE}))]))"
    ],
}


@line_rule(r"(.+)")
def word_for_word(p: Parser, m: re.Match[str]) -> list[str]:
    if m[0] not in LINES:
        raise Refused(m[0])
    return LINES[m[0]]


# ---- Parts of lines ----


@more(
    "value",
    r"the greatest mana value among instant and sorcery spells you've cast this turn",
)
def greatest_cast(t: Text, m: re.Match[str]) -> str:
    return GREATEST


@more("value", r"\{E\} you've paid or lost this turn")
def energy_gone(t: Text, m: re.Match[str]) -> str:
    return ENERGY


@more("condition", r"you've paid or lost (four) or more \{E\} this turn")
def energy_enough(t: Text, m: re.Match[str]) -> str:
    return f"Compare({ENERGY}, Ge, N(4))"


@more("target", r"target creature card from an opponent's graveyard")
def out_of_theirs(t: Text, m: re.Match[str]) -> str:
    t.targets.append("(what: [Type(Creature), In(Graveyard), OwnedBy(Opponents)])")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


@rule(r"If the modified creature was sacrificed, draw a card")
def was_modified(t: Text, m: re.Match[str]) -> list[str]:
    return ['If(cond: Is(Slot("sacrificed"), [Modified]), then: [Draw(who: You)])']


@rule(r"assimilate target creature card from an opponent's graveyard")
def assimilates_theirs(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.72]"""
    return [f"Act(act: Assimilate, what: {out_of_theirs(t, m)})"]


@rule(r"Until end of turn, you may play a card exiled with ~ without paying its mana cost")
def one_of_the_stolen(t: Text, m: re.Match[str]) -> list[str]:
    return ['Rules(rules: [MayPlay(what: Linked("exiled"), once: true, paying: Some([]))])']
