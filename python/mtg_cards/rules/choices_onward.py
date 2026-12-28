"""More single cards, each from the whole of its line: what attacks and is attacked, what comes back, and what
is cast from somewhere else."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, destroyed, line_rule, rule
from .choices_lines import (
    CARDS,
    CREATURE,
    DIES,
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
)  # fmt: skip
from .choices_lone import Table, any_of, as_said, when
from .choices_solo import token

THEIRS, DEFENDED = "ControlledBy(Opponents)", "ControlledBy(Defender)"
WEARER = "Among(Host(This))"
STEP = "Step(step: {0}, whose: {1})"
MY_UPKEEP, MY_END, MY_COMBAT = (STEP.format(s, "You") for s in ("Upkeep", "End", "BeginCombat"))
ANY_END = STEP.format("End", "Players")
ATTACKS = "Attacks(what: [This])"
HITS = "Damage(source: [This], to: [Player], combat: true)"
STAY = ", until: Forever"
HASTY = "does: [Gain([Keyword(Haste)])]"
EXILED = 'Linked("exiled")'
STILL_EXILED = f"All([In(Exile), Among({EXILED})])"
EXILES_IT = 'Replace(would: Move(what: [Among(Slot("cast")){0}], from: Stack, to: Graveyard), does: [To(zone: Exile)])'
BASIC = "Type(Land), Supertype(Basic)"
HIT = 'In(Exile), OwnedBy(TriggeringOther), HasCounter("hit")'
LOST_THREE = "Opponent, LostLife(Ge, N(3))"
GANG = 'OneOf([Subtype("Goblin"), Subtype("Orc"), Subtype("Army")])'
# The dice of one roll are numbered. More players than this aren't attacked at a time.
#: As far as the table asks: 20, 10 or more, or less, or 0 if nobody is attacked. Of any number of dice.
BEST_ROLL = "Max([{}])".format(
    ", ".join(
        f'If(Compare(Rolled("roll", Is(Ge, {i})), Ge, N(1)), N({i}), N(0))' for i in (1, 10, 20)
    )
)


def zombies(more: str) -> str:
    return f'[Subtype("Zombie"), {MINE}{more}]'


def while_with(kind: str, keyword: str) -> str:
    """Multiclass Baldric's "[keyword] if you control a [kind]"."""
    return (
        f'Static(what: [{WEARER}], only_if: Exists([Subtype("{kind}"), {MINE}]), '
        f"does: [Gain([Keyword({keyword})])])"
    )


def limit(cost: int, power: int) -> str:
    """One of the tiers of Vincent's Limit Break."""
    back = triggered(DIES, "Move(what: Now(This), to: Battlefield, tapped: true, under: Owner)")
    return (
        f'(cost: [Mana("{{{cost}}}")], targets: [(what: [{CREATURE}, {MINE}])], effects: [Lasting(what: Target(0), '
        f"does: [Gain([{back}]), Base(power: N({power}), toughness: N(2))])])"
    )


LINES: dict[str, list[str]] = {
    # Knowledge Pool
    "Whenever a player casts a spell from their hand, that player exiles it. If the player does, they may cast a spell from among other "
    "cards exiled with ~ without paying its mana cost.": [
        triggered(
            "Casts(who: Players, what: [CastFrom(Hand)])",
            f'Note(what: {STILL_EXILED}, slot: "others")',
            # What it exiles is linked wherever another ability asks for that.
            'Move(what: Each([Triggering]), to: Exile, slot: "exiled")',
            when(
                some('Those(Slot("exiled"), [In(Exile)])'),
                ['CastFree(who: TriggeringPlayer, what: Slot("others"))'],
            ),
        )
    ],
    # Bilbo, Thief in the Night
    "Whenever ~ attacks, you may cast an artifact, instant, or sorcery spell from your graveyard. If an instant or sorcery spell cast "
    "this way would be put into your graveyard, exile it instead.": [
        triggered(
            ATTACKS,
            f'CastPaying(what: All([{YARD}]), only: [OneOf([Type(Artifact), Type(Instant), Type(Sorcery)])], slot: "cast")',
            rules(EXILES_IT.format(f", {CARDS}"), more=STAY),
        )
    ],
    # The Peregrine Dynamo
    "{1}, {T}: Copy target activated or triggered ability you control from another legendary source that's not a commander. You may "
    "choose new targets for the copy.": [
        activated(
            'Mana("{1}"), Tap',
            "Copy(what: Target(0), new_targets: true)",
            targets=f"(what: [In(Stack), OneOf([ActivatedAbility, TriggeredAbility]), {MINE}, "
            "SourceIs([Supertype(Legendary), Not(Commander), Not(Among(This))])])",
        )
    ],
    # Kaervek, the Punisher
    "Whenever you commit a crime, exile up to one target black card from your graveyard and copy it. You may cast the copy. If you do, "
    "you lose 2 life.": [
        triggered(
            "Does(act: CommitCrime, who: You)",
            'Move(what: Target(0), to: Exile, slot: "it")',
            f'CopyCard(what: Those({IT}, [In(Exile)]), slot: "copy")',
            'CastPaying(what: Slot("copy"), slot: "cast")',
            when(some('Slot("cast")'), ["LoseLife(who: You, amount: N(2))"]),
            targets=f"(what: [{YARD}, Color(Black)], min: N(0))",
        )
    ],
    # Archon of Coronation
    "As long as you're the monarch, damage doesn't cause you to lose life.": [
        "Replace(would: LoseLife(who: You, from_damage: true), only_if: Is(You, [Player, Holds(Monarch)]), does: [Do([])])"
    ],
    # Rocco, Street Chef
    "At the beginning of your end step, each player exiles the top card of their library. Until your next end step, each player may "
    "play the card they exiled this way.": [
        triggered(
            MY_END,
            "Move(what: Top(of: Players), to: Exile, slot: \"it\")",
            rules(f"MayPlay(what: {IT}, by_owner: true)", more=", until: NextStepOf(End, You)"),
        )
    ],
    "Whenever a player plays a land from exile or casts a spell from exile, you put a +1/+1 counter on target creature and create a "
    "Food token.": [
        triggered(
            "AnyOf([PlaysLand(who: Players, from: [Exile]), Casts(who: Players, what: [CastFrom(Exile)])])",
            'PutCounters(kind: "+1/+1", on: Target(0))',
            "Create(token: Named(Food))",
            targets=f"(what: [{CREATURE}])",
        )
    ],
    # Anrakyr the Traveller
    "Whenever ~ attacks, you may cast an artifact spell from your hand or graveyard by paying life equal to its mana value rather than "
    "paying its mana cost.": [
        triggered(
            ATTACKS,
            f"CastFor(what: Each([All([{HAND}]), All([{YARD}])]), cost: [Life(ManaValue(This))], only: [Type(Artifact)])",
        )
    ],
    # Satya, Aetherflux Genius
    "Whenever ~ attacks, create a tapped and attacking token that's a copy of up to one other target nontoken creature you control. "
    "You get {E}{E}. At the beginning of the next end step, sacrifice that token unless you pay an amount of {E} equal to its mana "
    "value.": [
        triggered(
            ATTACKS,
            'Create(token: CopyOf(of: Target(0)), tapped: true, combat: Attacking(), slot: "made")',
            'PutCounters(kind: "energy", count: N(2), on: You)',
            when(
                some('Slot("made")'),
                [
                    f"Delayed(next: true, ability: (when: {ANY_END}, body: (effects: ["
                    'MayPay(cost: [Energy(ManaValue(Slot("made")))], or_else: [Sacrifice(who: You, what: [Among(Slot("made"))], count: N(1000))])])))'
                ],
            ),
            targets=f"(what: [{CREATURE}, Not(Token), Other, {MINE}], min: N(0))",
        )
    ],
    # Hylda of the Icy Crown
    "Whenever you tap an untapped creature an opponent controls, you may pay {1}. When you do, choose one —\n"
    "• Create a 4/4 white and blue Elemental creature token.\n"
    "• Put a +1/+1 counter on each creature you control.\n"
    "• Scry 2, then draw a card.": [
        triggered(
            f"Tapped(what: [{CREATURE}, {THEIRS}], by: You)",
            'MayPay(cost: [Mana("{1}")], then: [Reflexive(body: (modes: (options: ['
            f"(effects: [Create(token: {token(4, 4, 'White, Blue', 'Elemental')})]), "
            f'(effects: [PutCounters(kind: "+1/+1", on: All([{CREATURE}, {MINE}]))]), '
            "(effects: [Act(act: Scry, count: N(2)), Draw(who: You)])])))])",
        )
    ],
    # Colfenor's Urn
    "At the beginning of the end step, if three or more cards have been exiled with ~, sacrifice it. If you do, return those cards to "
    "the battlefield under their owner's control.": [
        triggered(
            ANY_END,
            f"MayPay(must: true, cost: [Sacrifice(what: [This])], then: [Move(what: {STILL_EXILED}, to: Battlefield, under: Owner)])",
            more=f"only_if: {some(EXILED, 'N(3)')}, ",
        )
    ],
    # Transcendent Dragon
    "When ~ enters, if you cast it, counter target spell. If that spell is countered this way, exile it instead of putting it into its "
    "owner's graveyard, then you may cast it without paying its mana cost.": [
        triggered(
            ENTERS,
            "CounterTo(what: Target(0), to: Exile)",
            "CastFree(what: Those(Now(Target(0)), [In(Exile)]))",
            targets="(what: [In(Stack), Spell])",
            more="only_if: WasCast(You), ",
        )
    ],
    # Fall of Cair Andros
    "Whenever a creature an opponent controls is dealt excess noncombat damage, amass Orcs X, where X is that excess damage.": [
        triggered(
            f"Excess(what: [{CREATURE}, {THEIRS}], combat: false)",
            'Act(act: Amass, kind: "Orc", count: TriggeringAmount)',
        )
    ],
    # Shakedown Heavy
    "Whenever ~ attacks, defending player may have you draw a card. If they do, untap ~ and remove it from combat.": [
        triggered(
            ATTACKS, "May(who: Defender, then: [Draw(who: You), Untap(This), RemoveFromCombat(This)])"
        )
    ],
    # Leonin Shikari
    "You may activate equip abilities any time you could cast an instant.": [
        "AsThoughFlash(of: Abilities(activated_by: You, word: Equip))"
    ],
    # Grothama, All-Devouring
    'Other creatures have "Whenever ~ attacks, you may have it fight Grothama, All-Devouring."': [
        f"Static(what: [{CREATURE}, Other], does: [Gain([{triggered(ATTACKS, 'May(then: [Fight(This, Giver)])')}])])"
    ],
    "When ~ leaves the battlefield, each player draws cards equal to the amount of damage dealt to ~ this turn by sources they "
    "controlled.": [
        triggered(
            "Moves(what: [This], from: Battlefield)",
            'ForEach(what: Players, slot: "p", do: [Draw(who: Slot("p"), count: '
            'HowMuch(when: Damage(source: [ControlledBy(Slot("p"))], to: [Among(This)])))])',
        )
    ],
    # Underdark Rift
    "{5}, {T}, Exile ~: Roll a d10. Put target artifact, creature, or planeswalker into its owner's library just beneath the top X "
    "cards of that library, where X is the result. Activate only as a sorcery.": [
        activated(
            'Mana("{5}"), Tap, Exile(what: [This])',
            'RollDice(sides: 10, slot: "roll")',
            'Move(what: Target(0), to: Library, beneath: Stored("roll"))',
            targets="(what: [OneOf([Type(Artifact), Type(Creature), Type(Planeswalker)])])",
            more="sorcery_speed: true, ",
        )
    ],
    # Primordial Mist
    "At the beginning of your end step, you may manifest the top card of your library.": [
        triggered(MY_END, "May(then: [Move(what: Top(), to: Battlefield, face_down: (manifest: true))])")
    ],
    "Exile a face-down permanent you control face up: You may play that card this turn.": [
        activated(
            f'Exile(what: [FaceDown, {MINE}], slot: "gone")',
            rules('MayPlay(what: Those(Now(PaidWith("gone")), [In(Exile)]))'),
        )
    ],
    # Marvo, Deep Operative
    "Whenever ~ attacks, clash with defending player.": [
        triggered(ATTACKS, "Act(act: Clash, who: Each([You, Defender]))")
    ],
    "Whenever you win a clash, draw a card. Then you may cast a spell from your hand with mana value 8 or less without paying its mana "
    "cost.": [
        triggered(
            "Does(act: Clash, who: You)",
            "Draw(who: You)",
            f"CastFree(what: All([{HAND}]), only: [ManaValue(Le, N(8))])",
            more="provided: Compare(TriggeringAmount, Eq, N(1)), ",
        )
    ],
    # Azula, Cunning Usurper
    "During your turn, you may cast cards exiled with ~ and you may cast them as though they had flash. Mana of any type can be spent "
    "to cast those spells.": [
        f"MayPlay(what: All([In(Exile), Among({EXILED}), Not(Type(Land))]), only_if: TurnOf(You), any_mana: true)",
        f"AsThoughFlash(of: Spells(cast_by: You, what: [Among(Now({EXILED}))], from: [Exile]), only_if: TurnOf(You))",
    ],
    # Iron Mastiff
    "Whenever ~ attacks, roll a d20 for each player being attacked and ignore all but the highest roll.\n"
    "1—9 | ~ deals damage equal to its power to you.\n"
    "10—19 | ~ deals damage equal to its power to defending player.\n"
    "20 | ~ deals damage equal to its power to each opponent.": [
        triggered(
            ATTACKS,
            'RollDice(sides: 20, count: Count(All([Player, AttackedBy(Players)])), slot: "roll")',
            f"Table(of: {BEST_ROLL}, rows: [(from: 1, to: 9, does: [Damage(to: You, amount: Power(This))]), "
            "(from: 10, to: 19, does: [Damage(to: Defender, amount: Power(This))]), "
            "(from: 20, does: [Damage(to: Opponents, amount: Power(This))])])",
        )
    ],
    # Lily Bowen, Raging Grandma
    "At the beginning of your upkeep, double the number of +1/+1 counters on ~ if its power is 16 or less. Otherwise, remove all but "
    "one +1/+1 counter from it, then you gain 1 life for each +1/+1 counter removed this way.": [
        triggered(
            MY_UPKEEP,
            when(
                "Compare(Power(This), Le, N(16))",
                ['DoubleCounters(on: This, kind: "+1/+1")'],
                [
                    'Remember(slot: "n", value: Max([Sum([Counters("+1/+1", This), N(-1)]), N(0)]))',
                    'RemoveCounters(kind: "+1/+1", count: Stored("n"), from: This)',
                    'GainLife(who: You, amount: Stored("n"))',
                ],
            ),
        )
    ],
    # Scriv, the Obligator
    "Whenever ~ enters or attacks, create a white Aura enchantment token named Contract attached to target creature an opponent "
    'controls. The token has enchant creature and "Whenever enchanted creature attacks, it gets +2/+0 until end of turn if it\'s '
    'attacking one of your opponents. Otherwise, its controller loses 2 life."': [
        triggered(
            f"AnyOf([{ENTERS}, {ATTACKS}])",
            'Create(token: New(name: "Contract", colors: [White], types: [Enchantment], subtypes: ["Aura"], abilities: ['
            f"Enchant([{CREATURE}]), "
            + triggered(
                f"Attacks(what: [{WEARER}])",
                when(
                    "Is(Triggering, [AttackingWhom(Opponents)])",
                    ["Lasting(what: Triggering, does: [Boost(power: N(2))])"],
                    ["LoseLife(who: Controller(Triggering), amount: N(2))"],
                ),
            )
            + "]), attached: Target(0))",
            targets=f"(what: [{CREATURE}, {THEIRS}])",
        )
    ],
    # Taskmaster, Mercenary Mimic
    "At the beginning of your first main phase, until your next turn, ~ becomes a copy of up to one target creature on the battlefield "
    "or creature card in a graveyard, except his name is ~ and ~ is a legendary Human Mercenary Villain creature.": [
        triggered(
            "MainPhase(whose: You, nth: 1)",
            'BecomeCopy(what: This, of: Target(0), except: [Is([Name("Taskmaster, Mercenary Mimic"), Supertypes(add: [Legendary]), '
            'CardTypes(types: [Creature]), Subtypes(types: ["Human", "Mercenary", "Villain"])])], until: NextTurn(You))',
            targets=f"(what: [{CREATURE}, OneOf([In(Battlefield), In(Graveyard)])], min: N(0))",
        )
    ],
    # Spider-Verse
    'The "legend rule" doesn\'t apply to Spiders you control.': [
        f'Cant(what: LegendRule([Subtype("Spider"), {MINE}]))'
    ],
    "Whenever you cast a spell from anywhere other than your hand, you may copy it. If you do, you may choose new targets for the "
    "copy. If the copy is a permanent spell, it gains haste. Do this only once each turn.": [
        triggered(
            "Casts(who: You, what: [Not(CastFrom(Hand))])",
            'May(then: [Copy(what: Triggering, new_targets: true, slot: "copies"), '
            f'Lasting(what: Those(Slot("copies"), [Not({CARDS})]), {HASTY}{STAY})])',
            more="do_once: true, ",
        )
    ],
    # Geralf, the Fleshwright
    "Whenever a Zombie you control enters, put a +1/+1 counter on it for each other Zombie that entered the battlefield under your "
    "control this turn.": [
        triggered(
            f"Moves(what: {zombies('')}, to: Battlefield)",
            'PutCounters(kind: "+1/+1", count: HowOften(when: Moves(what: '
            f"{zombies(', Not(Among(Triggering))')}, to: Battlefield)), on: Triggering)",
        )
    ],
    # Deathmist Raptor
    "Whenever a permanent you control is turned face up, you may return this card from your graveyard to the battlefield face up or "
    "face down.": [
        triggered(
            f"TurnedFaceUp(what: [{MINE}])",
            'May(then: [ChooseWord(from: Named(["face up", "face down"]), slot: "way"), '
            + when(
                'Chose("way", "face down")',
                ["Move(what: This, to: Battlefield, face_down: ())"],
                ["Move(what: This, to: Battlefield)"],
            )
            + "])",
            more="zone: Graveyard, ",
        )
    ],
    # Lobelia Sackville-Baggins
    "When ~ enters, exile target creature card from an opponent's graveyard that was put there from the battlefield this turn, then "
    "create X Treasure tokens, where X is the exiled card's power.": [
        triggered(
            ENTERS,
            'Move(what: Target(0), to: Exile, slot: "it")',
            f"Create(count: Power({IT}), token: Named(Treasure))",
            targets=f"(what: [{CREATURE}, In(Graveyard), OwnedBy(Opponents), Happened(when: Moves(from: Battlefield, to: Graveyard))])",
        )
    ],
    # Vincent's Limit Break
    'Until end of turn, target creature you control gains "When ~ dies, return it to the battlefield tapped under its owner\'s control" '
    "and has the chosen base power and toughness.\n"
    "• Galian Beast — {0} — 3/2.\n"
    "• Death Gigas — {1} — 5/2.\n"
    "• Hellmasker — {3} — 7/2.": [
        f"Spell(modes: (options: [{limit(0, 3)}, {limit(1, 5)}, {limit(3, 7)}]))"
    ],
    # Fangorn, Tree Shepherd
    "Whenever one or more Treefolk you control attack, add twice that much {G}.": [
        triggered(
            'AttacksWith(who: You, what: [Subtype("Treefolk")])',
            "AddManaOf(choices: These([Green]), count: Times(2, TriggeringAmount))",
        )
    ],
    "You don't lose unspent green mana as steps and phases end.": ["KeepsMana(who: You, kinds: [Green])"],
    # Anax, Hardened in the Forge
    'Whenever ~ or another nontoken creature you control dies, create a 1/1 red Satyr creature token with "This token can\'t block." If '
    "the creature had power 4 or greater, create two of those tokens instead.": [
        triggered(
            f"Moves(what: [OneOf([This, AllOf([{CREATURE}, Not(Token), {MINE}])])], from: Battlefield, to: Graveyard)",
            "Create(count: If(Is(Triggering, [Power(Ge, N(4))]), N(2), N(1)), token: "
            'New(colors: [Red], types: [Creature], subtypes: ["Satyr"], power: N(1), toughness: N(1), '
            "abilities: [Cant(what: Block(what: [This]))]))",
        )
    ],
    # Kotis, Sibsig Champion
    "Once during each of your turns, you may cast a creature spell from your graveyard by exiling three other cards from your graveyard "
    "in addition to paying its other costs.": [
        f"MayPlayFrom(from: Graveyard, what: [{CREATURE}, Not(Type(Land))], once: true, "
        f"plus: [Exile(what: [{YARD}, Other], count: N(3))])"
    ],
    "Whenever one or more creatures you control enter, if one or more of them entered from a graveyard or was cast from a graveyard, "
    "put two +1/+1 counters on ~.": [
        triggered(
            f"Moves(what: [{CREATURE}, {MINE}], to: Battlefield)",
            'PutCounters(kind: "+1/+1", count: N(2), on: This)',
            more="only_if: "
            + some(
                "Those(Triggering, [OneOf([Happened(when: Moves(what: [], from: Graveyard, to: Battlefield)), WasCastFrom(Graveyard)])])"
            )
            + ", together: true, ",
        )
    ],
    # Multiclass Baldric
    "Equipped creature has lifelink if you control a Cleric, deathtouch if you control a Rogue, haste if you control a Warrior, and "
    "flying if you control a Wizard.": [
        while_with("Cleric", "Lifelink"),
        while_with("Rogue", "Deathtouch"),
        while_with("Warrior", "Haste"),
        while_with("Wizard", "Flying"),
    ],
    # Nuka-Nuke Launcher
    "Whenever equipped creature attacks, until the end of defending player's next turn, that player gets two rad counters whenever they "
    "cast a spell.": [
        triggered(
            f"Attacks(what: [{WEARER}])",
            'Note(what: Defender, slot: "p")',
            'Delayed(until: EndOfNextTurn(Slot("p")), ability: (when: Casts(who: Slot("p")), '
            'body: (effects: [PutCounters(kind: "rad", count: N(2), on: Slot("p"))])))',
        )
    ],
    # Sigurd, Jarl of Ravensthorpe; its boast is in PARTS
    "Whenever you put a lore counter on a Saga you control, put a +1/+1 counter on up to one other target creature.": [
        triggered(
            f'CountersPut(kind: "lore", what: [Subtype("Saga"), {MINE}], by: You, each: true)',
            'PutCounters(kind: "+1/+1", on: Target(0))',
            targets=f"(what: [{CREATURE}, Other], min: N(0))",
        )
    ],
    # Legion's Initiative
    "{R}{W}, Exile ~: Exile all creatures you control. At the beginning of the next combat, return those cards to the battlefield under "
    "their owner's control and those creatures gain haste until end of turn.": [
        activated(
            'Mana("{R}{W}"), Exile(what: [This])',
            f'Move(what: All([{CREATURE}, {MINE}]), to: Exile, slot: "those")',
            "Delayed(next: true, ability: (when: Step(step: BeginCombat, whose: Players), body: (effects: ["
            'Move(what: Those(Slot("those"), [In(Exile)]), to: Battlefield, under: Owner, slot: "back"), '
            f'Lasting(what: Slot("back"), {HASTY})])))',
        )
    ],
    # Sword of the Meek
    "Whenever a 1/1 creature you control enters, you may return this card from your graveyard to the battlefield, then attach it to "
    "that creature.": [
        triggered(
            f"Moves(what: [{CREATURE}, {MINE}, Power(Eq, N(1)), Toughness(Eq, N(1))], to: Battlefield)",
            "May(then: [Move(what: This, to: Battlefield), Attach(what: Now(This), to: Triggering)])",
            more="zone: Graveyard, ",
        )
    ],
    # Demonlord Belzenlok
    "When ~ enters, exile cards from the top of your library until you exile a nonland card, then put that card into your hand. If the "
    "card's mana value is 4 or greater, repeat this process. ~ deals 1 damage to you for each card put into your hand this way.": [
        triggered(
            ENTERS,
            'Remember(slot: "n", value: N(0))',
            'Process(does: [ExileUntil(until: [Not(Type(Land))], slot: "it", all: "all"), '
            f'Remember(slot: "worth", value: ManaValue({IT})), '
            f'Move(what: {IT}, to: Hand, slot: "had"), '
            'Remember(slot: "n", value: Sum([Stored("n"), Count(Those(Slot("had"), [In(Hand)]))]))], '
            'again: Compare(Stored("worth"), Ge, N(4)))',
            'Damage(to: You, amount: Stored("n"))',
        )
    ],
    # Etrata, the Silencer
    "Whenever ~ deals combat damage to a player, exile target creature that player controls and put a hit counter on that card. That "
    "player loses the game if they own three or more exiled cards with hit counters on them. ~'s owner shuffles ~ into their library.": [
        triggered(
            HITS,
            'Move(what: Target(0), to: Exile, slot: "it")',
            f'PutCounters(kind: "hit", on: Those({IT}, [In(Exile)]))',
            when(some(f"All([{HIT}])", "N(3)"), ["LoseGame(TriggeringOther)"]),
            "Move(what: This, to: Library)",
            "Shuffle(who: Owner(This))",
            targets=f"(what: [{CREATURE}, ControlledBy(TriggeringOther)])",
        )
    ],
    # Baral and Kari Zev
    "Whenever you cast your first instant or sorcery spell each turn, you may cast a spell with lesser mana value that shares a card "
    "type with it from your hand without paying its mana cost. If you don't, create First Mate Ragavan, a legendary 2/1 red Monkey "
    "Pirate creature token. It gains haste until end of turn.": [
        triggered(
            f"Casts(who: You, what: [{CARDS}])",
            f"CastFree(what: All([{HAND}]), only: [ManaValue(Lt, ManaValue(Triggering)), SharesCardType(Triggering)], "
            'slot: "cast")',
            when(
                'Compare(Count(Slot("cast")), Eq, N(0))',
                [
                    'Create(token: New(name: "First Mate Ragavan", colors: [Red], supertypes: [Legendary], types: [Creature], '
                    'subtypes: ["Monkey", "Pirate"], power: N(2), toughness: N(1)), slot: "made")',
                    f'Lasting(what: Slot("made"), {HASTY})',
                ],
            ),
            more=f"provided: Compare(HowOften(when: Casts(who: You, what: [{CARDS}])), Eq, N(1)), ",
        )
    ],
    # Voracious Bibliophile
    "Whenever you cast a spell with one or more targets, draw that many cards.": [
        triggered(
            "Casts(who: You, what: [TargetCount(Ge, 1)])",
            "Draw(who: You, count: Count(TargetsOf(Triggering)))",
        )
    ],
    # The Mimeoplasm
    "As ~ enters, you may exile two creature cards from graveyards. If you do, it enters as a copy of one of those cards with a number "
    "of additional +1/+1 counters on it equal to the power of the other card.": [
        "Replace(would: Enter(), does: [First(["
        + when(
            some(f"All([In(Graveyard), {CREATURE}])", "N(2)"),
            [
                f'May(then: [Choose(from: [In(Graveyard), {CREATURE}], min: N(2), max: N(2), slot: "two"), '
                'Move(what: Slot("two"), to: Exile, slot: "gone"), '
                'Choose(from: [In(Exile), Among(Slot("gone"))], slot: "like"), '
                'Remember(slot: "n", value: Power(Those(Slot("gone"), [Not(Among(Slot("like")))]))), '
                'Change([CopyOf(of: Slot("like")), Counters(kind: "+1/+1", count: Stored("n"))])])'
            ],
        )
        + "])])"
    ],
    # Witch-king, Bringer of Ruin
    "Whenever ~ attacks, defending player sacrifices a creature with the least power among creatures they control.": [
        triggered(
            ATTACKS,
            f"Sacrifice(who: Defender, what: [{CREATURE}, Power(Le, Lowest(Power, All([{CREATURE}, {DEFENDED}])))])",
        )
    ],
    # Protection Racket
    "At the beginning of your upkeep, repeat the following process for each opponent in turn order. Reveal the top card of your library. "
    "That player may pay life equal to that card's mana value. If they do, exile that card. Otherwise, put it into your hand.": [
        triggered(
            MY_UPKEEP,
            'ForEach(what: Opponents, after_you: true, slot: "p", do: ['
            'Note(what: Top(), slot: "it"), '
            f"Reveal(what: {IT}), "
            f'MayPay(who: Slot("p"), cost: [Life(ManaValue({IT}))], then: [Move(what: {IT}, to: Exile)], '
            f"or_else: [Move(what: {IT}, to: Hand)])])",
        )
    ],
    # Desert Warfare
    "At the beginning of combat on your turn, if you control five or more Deserts, create that many 1/1 red, green, and white Sand "
    "Warrior creature tokens. They gain haste.": [
        triggered(
            MY_COMBAT,
            f'Create(count: Count(All([Subtype("Desert"), {MINE}])), token: '
            'New(colors: [Red, Green, White], types: [Creature], subtypes: ["Sand", "Warrior"], power: N(1), toughness: N(1)), '
            'slot: "made")',
            f'Lasting(what: Slot("made"), {HASTY}{STAY})',
            more="only_if: " + some(f'All([Subtype("Desert"), {MINE}])', "N(5)") + ", ",
        )
    ],
    # The Great Goblin
    "Whenever you put one or more counters on a Goblin, Orc, or Army you control, ~ deals 2 damage to target opponent.": [
        triggered(
            f"CountersPut(what: [{GANG}, {MINE}], by: You)",
            "Damage(to: Target(0), amount: N(2))",
            targets="(what: [Opponent])",
        )
    ],
    # Bre of Clan Stoutarm
    "At the beginning of your end step, if you gained life this turn, exile cards from the top of your library until you exile a nonland "
    "card. You may cast that card without paying its mana cost if the spell's mana value is less than or equal to the amount of life you "
    "gained this turn. Otherwise, put it into your hand.": [
        triggered(
            MY_END,
            'ExileUntil(until: [Not(Type(Land))], slot: "it", all: "all")',
            f'CastFree(what: {IT}, only: [ManaValue(Le, HowMuch(when: GainsLife(who: You)))], slot: "cast")',
            when(
                'Compare(Count(Slot("cast")), Eq, N(0))', [f"Move(what: Those({IT}, [In(Exile)]), to: Hand)"]
            ),
            more="only_if: Compare(HowMuch(when: GainsLife(who: You)), Ge, N(1)), ",
        )
    ],
    # Cyclone Summoner
    "When ~ enters, if you cast it from your hand, return all permanents to their owners' hands except for Giants, Wizards, and lands.": [
        triggered(
            ENTERS,
            'Move(what: All([Not(OneOf([Subtype("Giant"), Subtype("Wizard"), Type(Land)]))]), to: Hand)',
            more="only_if: AllOf([WasCast(You), WasCastFrom(Hand)]), ",
        )
    ],
    # Mr. Foxglove
    "Whenever ~ attacks, draw cards equal to the number of cards in defending player's hand minus the number of cards in your hand. If "
    "you didn't draw cards this way, you may put a creature card from your hand onto the battlefield.": [
        triggered(
            ATTACKS,
            'Note(what: Each([]), slot: "drawn")',
            'Draw(who: You, count: Max([Sum([HandSize(Defender), Times(-1, HandSize(You))]), N(0)]), slot: "drawn")',
            when(
                'Compare(Count(Slot("drawn")), Eq, N(0))',
                [
                    f'Choose(from: [{HAND}, {CREATURE}], min: N(0), slot: "one")',
                    'Move(what: Slot("one"), to: Battlefield)',
                ],
            ),
        )
    ],
    # Sharae of Numbing Depths
    "Whenever you tap one or more untapped creatures your opponents control, draw a card. This ability triggers only once each turn.": [
        triggered(
            f"Tapped(what: [{CREATURE}, {THEIRS}], by: You)",
            "Draw(who: You)",
            more="per_turn: 1, together: true, ",
        )
    ],
    # Behemoth of Vault 0
    "When ~ dies, you may pay an amount of {E} equal to target nonland permanent's mana value. When you do, destroy that permanent.": [
        triggered(
            DIES,
            'Note(what: Target(0), slot: "it")',
            f"MayPay(cost: [Energy(ManaValue({IT}))], then: [Reflexive(body: (effects: [Destroy({IT})]))])",
            targets="(what: [Not(Type(Land))])",
        )
    ],
    # Mindleech Mass
    "Whenever ~ deals combat damage to a player, you may look at that player's hand. If you do, you may cast a spell from among those "
    "cards without paying its mana cost.": [
        triggered(
            HITS,
            "May(then: [Reveal(what: All([In(Hand), OwnedBy(TriggeringOther)]), to: You), "
            "CastFree(what: All([In(Hand), OwnedBy(TriggeringOther)]))])",
        )
    ],
    # Kethis, the Hidden Hand
    "Exile two legendary cards from your graveyard: Until end of turn, each legendary card in your graveyard gains \"You may play this "
    'card from your graveyard."': [
        activated(
            f"Exile(what: [{YARD}, Supertype(Legendary)], count: N(2))",
            f'Note(what: All([{YARD}, Supertype(Legendary)]), slot: "those")',
            rules('MayPlayFrom(from: Graveyard, what: [Among(Slot("those"))])'),
        )
    ],
    # Sin Prodder
    "At the beginning of your upkeep, reveal the top card of your library. Any opponent may have you put that card into your graveyard. "
    "If a player does, ~ deals damage to that player equal to that card's mana value. Otherwise, put that card into your hand.": [
        triggered(
            MY_UPKEEP,
            'Note(what: Top(), slot: "it")',
            f"Reveal(what: {IT})",
            f'Remember(slot: "worth", value: ManaValue({IT}))',
            'Note(what: Each([]), slot: "who")',
            'ForEach(what: Opponents, slot: "p", do: ['
            + when(
                'Compare(Count(Slot("who")), Eq, N(0))',
                [f'May(who: Slot("p"), then: [Move(what: {IT}, to: Graveyard), Note(what: Slot("p"), slot: "who")])'],
            )
            + "])",
            when(
                some('Slot("who")'),
                ['Damage(to: Slot("who"), amount: Stored("worth"))'],
                [f"Move(what: Those({IT}, [In(Library)]), to: Hand)"],
            ),
        )
    ],
    # Davros, Dalek Creator
    "At the beginning of your end step, create a 3/3 black Dalek artifact creature token with menace if an opponent lost 3 or more life "
    "this turn. Then each opponent who lost 3 or more life this turn faces a villainous choice — You draw a card, or that player "
    "discards a card.": [
        triggered(
            MY_END,
            when(
                f"Exists([{LOST_THREE}])",
                [
                    'Create(token: New(colors: [Black], types: [Artifact, Creature], subtypes: ["Dalek"], power: N(3), toughness: N(3), '
                    "abilities: [Keyword(Menace)]))"
                ],
            ),
            f'VillainousChoice(who: All([{LOST_THREE}]), slot: "they", options: [[Draw(who: You)], '
            '[Discard(who: Slot("they"), count: N(1))]])',
        )
    ],
    # Littjara Mirrorlake
    "{2}{G}{G}{U}, {T}, Sacrifice ~: Create a token that's a copy of target creature you control, except it enters with an additional "
    "+1/+1 counter on it. Activate only as a sorcery.": [
        activated(
            'Mana("{2}{G}{G}{U}"), Tap, Sacrifice(what: [This])',
            'Create(token: CopyOf(of: Target(0)), counters: [("+1/+1", N(1))])',
            targets=f"(what: [{CREATURE}, {MINE}])",
            more="sorcery_speed: true, ",
        )
    ],
    # Rootweaver Druid
    "When ~ enters, each opponent may search their library for up to three basic land cards. They each put one of those cards onto the "
    "battlefield tapped under your control and the rest onto the battlefield tapped under their control. Then each player who searched "
    "their library this way shuffles.": [
        triggered(
            ENTERS,
            'ForEach(what: Opponents, slot: "p", do: [May(who: Slot("p"), then: ['
            f'Search(who: Slot("p"), what: [{BASIC}], max: N(3), slot: "found"), '
            f"{one_more('did', 'Slot("p")')}, "
            'Choose(who: Slot("p"), from: [In(Library), Among(Slot("found"))], slot: "one"), '
            f"{one_more('mine', 'Slot("one")')}, "
            f"{one_more('theirs', 'Those(Slot("found"), [Not(Among(Slot("one")))])')}])])",
            'Move(what: Slot("mine"), to: Battlefield, tapped: true, under: You)',
            'Move(what: Slot("theirs"), to: Battlefield, tapped: true, under: Owner)',
            'Shuffle(who: Slot("did"))',
        )
    ],
    # Godsend
    "Whenever equipped creature blocks or becomes blocked by one or more creatures, you may exile one of those creatures.": [
        triggered(
            f"AnyOf([Blocks(what: [{WEARER}]), BecomesBlocked(what: [{WEARER}])])",
            f"Choose(from: [{CREATURE}, OneOf([BlockingWhat(Host(This)), BlockedByWhat(Host(This))])], min: N(0), "
            'slot: "one")',
            'Move(what: Slot("one"), to: Exile, slot: "exiled")',
            'Link("exiled")',
        )
    ],
    "Your opponents can't cast spells with the same name as a card exiled with ~.": [
        f"Cant(what: Use(Spells(cast_by: Opponents, what: [NameOf({STILL_EXILED})])))"
    ],
    # Arna Kennerüd, Skycaptain
    "Whenever a modified creature you control attacks, double the number of each kind of counter on it. Then for each nontoken permanent "
    "attached to it, create a token that's a copy of that permanent attached to that creature.": [
        triggered(
            f"Attacks(what: [{CREATURE}, Modified, {MINE}])",
            "DoubleCounters(on: Triggering)",
            "Create(token: CopyOf(of: All([Not(Token), AttachedTo([Among(Triggering)])])), attached: Triggering)",
        )
    ],
    # Shilgengar, Sire of Famine
    "Sacrifice another creature: Create a Blood token. If you sacrificed an Angel this way, create a number of Blood tokens equal to its "
    "toughness instead.": [
        activated(
            f'Sacrifice(what: [{CREATURE}, Other], slot: "gone")',
            'Create(count: If(Is(PaidWith("gone"), [Subtype("Angel")]), Toughness(PaidWith("gone")), N(1)), token: Named(Blood))',
        )
    ],
    # Shark Shredder, Killer Clone
    "Whenever ~ deals combat damage to a player, put up to one target creature card from that player's graveyard onto the battlefield "
    "under your control. It enters tapped and attacking that player.": [
        triggered(
            HITS,
            "Move(what: Target(0), to: Battlefield, under: You, tapped: true, combat: Attacking(whom: TriggeringOther))",
            targets=f"(what: [{CREATURE}, In(Graveyard), OwnedBy(TriggeringOther)], min: N(0))",
        )
    ],
    # Intellect Devourer
    "When ~ enters, each opponent exiles a card from their hand until ~ leaves the battlefield.": [
        triggered(
            ENTERS,
            'ForEach(what: Opponents, slot: "p", do: ['
            'Choose(who: Slot("p"), from: [In(Hand), OwnedBy(Slot("p"))], slot: "one"), '
            f"{one_more('all', 'Slot("one")')}])",
            'ExileUntilLeaves(what: Slot("all"))',
            'Note(what: All([In(Exile), Among(Now(Slot("all")))]), slot: "exiled")',
            'Link("exiled")',
        )
    ],
}  # fmt: skip


@line_rule(r"((?:.|\n)+)")
def whole_line(p: Parser, m: re.Match[str]) -> list[str]:
    if not (does := LINES.get(m[1])):
        raise Refused(m[1])
    return does


PARTS: Table = {
    # Empty the Laboratory
    "sacrifice X Zombies, then reveal cards from the top of your library until you reveal a number of Zombie creature cards equal to "
    "the number of Zombies sacrificed this way. Put those cards onto the battlefield and the rest on the bottom of your library in a "
    "random order": (
        "",
        [],
        [
            'Sacrifice(who: You, what: [Subtype("Zombie")], count: X, slot: "gone")',
            when(
                some('Slot("gone")'),
                [
                    f'Note(what: TopUntil(of: You, what: [{CREATURE}, Subtype("Zombie")], count: Count(Slot("gone"))), slot: "all")',
                    'Reveal(what: Slot("all"))',
                    f'Move(what: Those(Slot("all"), [{CREATURE}, Subtype("Zombie")]), to: Battlefield)',
                    'Move(what: Those(Slot("all"), [In(Library)]), to: Library, bottom: true, random: true)',
                ],
            ),
        ],
    ),
    # Sorceress's Schemes
    "return target instant or sorcery card from your graveyard or exiled card with flashback you own to your hand. Add {R}": (
        "",
        [f"(what: [OneOf([AllOf([{YARD}, {CARDS}]), AllOf([In(Exile), OwnedBy(You), Has(Flashback)])])])"],
        ["Move(what: Target(0), to: Hand)", "AddMana([Red])"],
    ),
    # Hostile Negotiations
    "exile the top three cards of your library in a face-down pile, then exile the top three cards of your library in another face-down "
    "pile. Look at the cards in each pile, then turn a pile of your choice face up. An opponent chooses one of those piles. Put that pile "
    "into your hand and the other into your graveyard. You lose 3 life": (
        "",
        [],
        [
            'Did(act: Pile, who: You)',
            *(
                f'Move(what: Top(count: N(3)), to: Exile, face_down: (), slot: "{pile}")'
                for pile in ("one", "two")
            ),
            *(f'Reveal(what: Slot("{pile}"), to: You)' for pile in ("one", "two")),
            'ChooseWord(from: Named(["first pile", "second pile"]), slot: "up")',
            when('Chose("up", "first pile")', ['Reveal(what: Slot("one"))'], ['Reveal(what: Slot("two"))']),
            'Choose(from: [Opponent], slot: "player")',
            'ChooseWord(who: Slot("player"), from: Named(["first pile", "second pile"]), slot: "pick")',
            when(
                'Chose("pick", "first pile")',
                ['Move(what: Slot("one"), to: Hand)', 'Move(what: Slot("two"), to: Graveyard)'],
                ['Move(what: Slot("two"), to: Hand)', 'Move(what: Slot("one"), to: Graveyard)'],
            ),
            "LoseLife(who: You, amount: N(3))",
        ],
    ),
    # Liliana the Repentant
    "put a +1/+1 counter on Liliana": ("also", [], ['PutCounters(kind: "+1/+1", on: This)']),
    # Warp World
    "each player shuffles all permanents they own into their library, then reveals that many cards from the top of their library. Each "
    "player puts all artifact, creature, and land cards revealed this way onto the battlefield, then does the same for enchantment "
    "cards, then puts all cards revealed this way that weren't put onto the battlefield on the bottom of their library": (
        "",
        [],
        [
            'Note(what: All([In(Battlefield)]), slot: "old")',
            'Move(what: Slot("old"), to: Library)',
            "Shuffle(who: Players)",
            'Note(what: Each([]), slot: "top")',
            'ForEach(what: Players, slot: "p", do: ['
            + one_more("top", 'Top(of: Slot("p"), count: Count(Those(Slot("old"), [OwnedBy(Slot("p"))])))')
            + "])",
            'Reveal(what: Slot("top"))',
            'Move(what: Those(Slot("top"), [OneOf([Type(Artifact), Type(Creature), Type(Land)])]), to: Battlefield, under: Owner)',
            'Move(what: Those(Slot("top"), [In(Library), Type(Enchantment)]), to: Battlefield, under: Owner)',
            'Move(what: Those(Slot("top"), [In(Library)]), to: Library, bottom: true)',
        ],
    ),
    # Irencrag Feat
    "add seven {R}. You can cast only one more spell this turn": (
        "",
        [],
        [
            f"AddMana([{', '.join(['Red'] * 7)}])",
            'Remember(slot: "n", value: HowOften(when: Casts(who: You)))',
            rules(
                'Cant(what: Use(Spells(cast_by: You)), only_if: Compare(HowOften(when: Casts(who: You)), Gt, Stored("n")))'
            ),
        ],
    ),
    # Sigurd, Jarl of Ravensthorpe
    "put a lore counter on target Saga you control or remove one from it": (
        "",
        [f'(what: [Subtype("Saga"), {MINE}])'],
        [
            'ChooseWord(from: Named(["put", "remove"]), slot: "way")',
            when(
                'AllOf([Chose("way", "remove"), Is(Target(0), [HasCounter("lore")])])',
                ['RemoveCounters(kind: "lore", count: N(1), from: Target(0))'],
                ['PutCounters(kind: "lore", on: Target(0))'],
            ),
        ],
    ),
    # Endless Detour
    "the owner of target spell, nonland permanent, or card in a graveyard puts it on their choice of the top or bottom of their "
    "library": (
        "",
        ["(what: [OneOf([AllOf([In(Stack), Spell]), AllOf([In(Battlefield), Not(Type(Land))]), In(Graveyard)])])"],
        [
            "May(who: Owner(Target(0)), then: [Move(what: Target(0), to: Library)], or_else: [Move(what: Target(0), to: Library, bottom: true)])"
        ],
    ),
    # Red Sun's Twilight
    "destroy up to X target artifacts. If X is 5 or more, for each artifact destroyed this way, create a token that's a copy of it. Those "
    "tokens gain haste. Exile them at the beginning of the next end step": (
        "",
        ["(what: [Type(Artifact)], min: N(0), max: X)"],
        [
            *destroyed("Target(0)"),
            when(
                "Compare(X, Ge, N(5))",
                [
                    'Create(token: CopyOf(of: Slot("gone")), slot: "made")',
                    f'Lasting(what: Slot("made"), {HASTY}{STAY})',
                    f"Delayed(next: true, ability: (when: {ANY_END}, body: (effects: "
                    '[Move(what: Slot("made"), to: Exile)])))',
                ],
            ),
        ],
    ),
    # Eventide's Shadow
    "remove any number of counters from among permanents on the battlefield. You draw cards and lose life equal to the number of counters "
    "removed this way": (
        "",
        [],
        [
            'Note(what: All([HasCounter(None)]), slot: "those")',
            'Remember(slot: "old", value: AllCounters(Slot("those")))',
            'RemoveCounters(count: N(100000), from: Slot("those"), up_to: true)',
            'Remember(slot: "n", value: Sum([Stored("old"), Times(-1, AllCounters(Slot("those")))]))',
            'Draw(who: You, count: Stored("n"))',
            'LoseLife(who: You, amount: Stored("n"))',
        ],
    ),
    # Call for Aid
    "gain control of all creatures target opponent controls until end of turn. Untap those creatures. They gain haste until end of turn. "
    "You can't attack that player this turn. You can't sacrifice those creatures this turn": (
        "",
        ["(what: [Opponent])"],
        [
            f'Note(what: All([{CREATURE}, ControlledBy(Target(0))]), slot: "those")',
            'Lasting(what: Slot("those"), does: [Control(You)])',
            'Untap(Slot("those"))',
            f'Lasting(what: Slot("those"), {HASTY})',
            rules(
                f"Cant(what: Attack(what: [{MINE}], whom: Target(0)))",
                f'Cant(what: BeSacrificed([Among(Slot("those")), {MINE}]))',
            ),
        ],
    ),
    # Attempted Murder
    "choose target creature. Roll X six-sided dice. For each even result, put two -1/-1 counters on that creature. For each odd result, "
    "create a 1/2 blue Bird creature token with flying named Storm Crow": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            'RollDice(sides: 6, count: X, slot: "roll")',
            'PutCounters(kind: "-1/-1", count: Times(2, Rolled("roll", Even)), on: Target(0))',
            'Create(count: Rolled("roll", Odd), token: New(name: "Storm Crow", colors: [Blue], types: [Creature], subtypes: ["Bird"], '
            "power: N(1), toughness: N(2), abilities: [Keyword(Flying)]))",
        ],
    ),
    # Dewdrop Cure
    "return up to two target creature cards each with mana value 2 or less from your graveyard to the battlefield. If the gift was "
    "promised, instead return up to three target creature cards each with mana value 2 or less from your graveyard to the battlefield": (
        "",
        [f'(what: [{YARD}, {CREATURE}, ManaValue(Le, N(2))], min: N(0), max: If(Paid("Gift"), N(3), N(2)))'],
        ["Move(what: Target(0), to: Battlefield)"],
    ),
    # Blood for Bones
    "return a creature card from your graveyard to the battlefield, then return another creature card from your graveyard to your hand": (
        "",
        [],
        [
            f'Choose(from: [{YARD}, {CREATURE}], slot: "one")',
            'Move(what: Slot("one"), to: Battlefield)',
            f'Choose(from: [{YARD}, {CREATURE}, Not(Among(Slot("one")))], slot: "two")',
            'Move(what: Slot("two"), to: Hand)',
        ],
    ),
}  # fmt: skip


@rule(any_of(PARTS))
def part(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\bX\b", m[1]):
        t.cards.x_said = True
    return as_said(PARTS, t, m)
