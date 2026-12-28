"""Lines and parts of effects of single cards that are played less, in the manner of `tail_lines`."""

from __future__ import annotations

from mtg_cards.rules.tail_lines import (
    ALL,
    CLAUSES,
    ENTERS,
    INSTANT,
    LINES,
    activated,
    aim,
    triggered,
)
from mtg_cards.rules.tail_lines_two import ANY_END, ATTACKS, END, IT, YOURS, later, token

from ..tucking import tuck
from ..words import HITS

NOT_THIRDS = "Type(Creature), Not(Token), ControlledBy(Opponents)"
OUTLAWS = ", ".join(
    f'Subtype("{t}")' for t in ("Assassin", "Mercenary", "Pirate", "Rogue", "Warlock")
)
#: "[These] can be played for as long as they remain exiled, and mana of any type can be spent to cast them."
KEPT = 'Rules(until: Forever, rules: [MayPlay(what: Slot("those"), any_mana: true)])'
MANIFEST = "Move(what: Top(), to: Battlefield, face_down: (manifest: true))"


def dressed(kind: str) -> str:
    """What an Aura or Equipment is attached to."""
    return f'Among(Host(All([Subtype("{kind}")])))'


LINES |= {
    # Sarkhan's Unsealing
    "Whenever you cast a creature spell with power 4, 5, or 6, ~ deals 4 damage to any target.": [
        triggered(
            "Casts(who: You, what: [Type(Creature), Power(Ge, N(4)), Power(Le, N(6))])",
            "Damage(to: Target(0), amount: N(4))",
            targets=aim("AnyTarget"),
        )
    ],
    "Whenever you cast a creature spell with power 7 or greater, ~ deals 4 damage to each opponent and each creature "
    "and planeswalker they control.": [
        triggered(
            "Casts(who: You, what: [Type(Creature), Power(Ge, N(7))])",
            "Damage(to: Each([Opponents, All([OneOf([Type(Creature), Type(Planeswalker)]), ControlledBy(Opponents)])]), "
            "amount: N(4))",
        )
    ],
    # Ruxa, Patient Professor
    "Whenever ~ enters or attacks, return target creature card with no abilities from your graveyard to your hand.": [
        triggered(
            f"AnyOf([{ENTERS}, {ATTACKS}])",
            "Move(what: Target(0), to: Hand)",
            targets=aim("Type(Creature)", "NoAbilities", "In(Graveyard)", "OwnedBy(You)"),
        )
    ],
    # Altar of the Pantheon
    "{T}: Add one mana of any color. If you control a God, a Demigod, or a legendary enchantment, you gain 1 life.": [
        activated(
            "Tap",
            "AddManaOf(choices: AnyColor)",
            'If(cond: Compare(Count(All([ControlledBy(You), OneOf([Subtype("God"), Subtype("Demigod"), '
            "AllOf([Supertype(Legendary), Type(Enchantment)])])])), Ge, N(1)), then: "
            "[GainLife(who: You, amount: N(1))])",
        )
    ],
    # Froghemoth
    "Whenever ~ deals combat damage to a player, exile up to that many target cards from their graveyard. Put a +1/+1 "
    "counter on ~ for each creature card exiled this way. You gain 1 life for each noncreature card exiled this way.": [
        triggered(
            HITS,
            'Move(what: Target(0), to: Exile, slot: "gone")',
            'PutCounters(kind: "+1/+1", count: Count(Those(Slot("gone"), [Type(Creature)])), on: This)',
            'GainLife(who: You, amount: Count(Those(Slot("gone"), [Not(Type(Creature))])))',
            targets=aim(
                "In(Graveyard)",
                "OwnedBy(TriggeringPlayer)",
                more=", min: N(0), max: TriggeringAmount",
            ),
        )
    ],
    # Undead Alchemist
    "Whenever a creature card is put into an opponent's graveyard from their library, exile that card and create a 2/2 "
    "black Zombie creature token.": [
        triggered(
            "Moves(what: [Type(Creature), OwnedBy(Opponents)], from: Library, to: Graveyard)",
            "Move(what: Now(Triggering), to: Exile)",
            f"Create(token: {token('Black', 'Zombie', ('N(2)', 'N(2)'))})",
        )
    ],
    # Chandra, Dressed to Kill
    "+1: Exile the top card of your library. If it's red, you may cast it this turn.": [
        activated(
            "Loyalty(N(1))",
            'Move(what: Top(), to: Exile, slot: "it")',
            f"Rules(rules: [MayPlay(what: Those({IT}, [Color(Red), Not(Type(Land))]))])",
        )
    ],
    # Koll, the Forgemaster
    "Whenever another nontoken creature you control dies, if it was enchanted or equipped, return it to its owner's "
    "hand.": [
        triggered(
            f"Moves(what: [{YOURS}, Other, Not(Token), OneOf([{dressed('Aura')}, {dressed('Equipment')}])], "
            "from: Battlefield, to: Graveyard)",
            "Move(what: Now(Triggering), to: Hand)",
        )
    ],
    # Memory Jar
    "{T}, Sacrifice ~: Each player exiles all cards from their hand face down and draws seven cards. At the beginning "
    "of the next end step, each player discards their hand and returns to their hand each card they exiled this way.": [
        activated(
            "Tap, Sacrifice(what: [This])",
            'Move(what: All([In(Hand)]), to: Exile, face_down: (), slot: "kept")',
            "Draw(who: Players, count: N(7))",
            later(
                ANY_END,
                f"Discard(who: Players, count: {ALL})",
                'Move(what: Slot("kept"), to: Hand)',
            ),
        )
    ],
    # Double Down
    "Whenever you cast an outlaw spell, copy that spell.": [
        triggered(f"Casts(who: You, what: [OneOf([{OUTLAWS}])])", "Copy(what: Triggering)")
    ],
    # Lost in the Maze
    "When ~ enters, tap X target creatures. Put a stun counter on each of those creatures you don't control.": [
        triggered(
            ENTERS,
            "Tap(Target(0))",
            'PutCounters(kind: "stun", on: Those(Target(0), [Not(ControlledBy(You))]))',
            targets=aim("Type(Creature)", more=", min: X, max: X"),
        )
    ],
    # Black Cat, Cunning Thief
    "When ~ enters, look at the top nine cards of target opponent's library, exile two of them face down, then put the "
    "rest on the bottom of their library in a random order. You may play the exiled cards for as long as they remain "
    "exiled. Mana of any type can be spent to cast spells this way.": [
        triggered(
            ENTERS,
            'Note(what: Top(of: Target(0), count: N(9)), slot: "nine")',
            'Reveal(what: Slot("nine"), to: You)',
            'Choose(from: [In(Library), Among(Slot("nine"))], min: N(2), max: N(2), slot: "two")',
            'Note(what: Those(Slot("nine"), [Not(Among(Slot("two")))]), slot: "rest")',
            'Move(what: Slot("two"), to: Exile, face_down: (), slot: "those")',
            tuck('Slot("rest")', "on the bottom of your library in a random order"),
            KEPT,
            targets=aim("Opponent"),
        )
    ],
    # Blightwing Bandit
    "Whenever you cast your first spell during each opponent's turn, look at the top card of that player's library, "
    "then exile it face down. You may play that card for as long as it remains exiled, and mana of any type can be "
    "spent to cast it.": [
        triggered(
            "Casts(who: You)",
            'Note(what: Top(of: All([ActivePlayer])), slot: "top")',
            'Reveal(what: Slot("top"), to: You)',
            'Move(what: Slot("top"), to: Exile, face_down: (), slot: "those")',
            KEPT,
            more="provided: AllOf([Compare(HowOften(when: Casts(who: You)), Eq, N(1)), TurnOf(Opponents)]), ",
        )
    ],
    # Vraska, the Silencer
    "Whenever a nontoken creature an opponent controls dies, you may pay {1}. If you do, return that card to the "
    "battlefield tapped under your control. It's a Treasure artifact with \"{T}, Sacrifice ~: Add one mana of any "
    'color," and it loses all other card types.': [
        triggered(
            f"Moves(what: [{NOT_THIRDS}], from: Battlefield, to: Graveyard)",
            'MayPay(cost: [Mana("{1}")], then: [Move(what: Now(Triggering), to: Battlefield, tapped: true, under: You, being: ['
            'CardTypes(types: [Artifact]), Subtypes(types: ["Treasure"]), '
            "Gain([Activated(cost: [Tap, Sacrifice(what: [This])], body: (effects: [AddManaOf(choices: AnyColor)]))])])])",
        )
    ],
    # Jace, Mirror Mage
    "When ~ enters, if ~ was kicked, create a token that's a copy of ~, except it's not legendary and its starting "
    "loyalty is 1.": [
        triggered(
            ENTERS,
            "Create(token: CopyOf(of: This, except: [Is([Supertypes(lose: [Legendary])]), Loyalty(N(1))]))",
            more='only_if: Paid("Kicker"), ',
        )
    ],
    "0: Draw a card and reveal it. Remove a number of loyalty counters equal to that card's mana value from ~.": [
        activated(
            "Loyalty(N(0))",
            'Draw(who: You, slot: "it")',
            f"Reveal(what: {IT})",
            f'RemoveCounters(kind: "loyalty", count: ManaValue({IT}), from: This)',
        )
    ],
    # Nissa of Shadowed Boughs
    "+1: Untap target land you control. You may have it become a 3/3 Elemental creature with haste and menace until "
    "end of turn. It's still a land.": [
        activated(
            "Loyalty(N(1))",
            "Untap(Target(0))",
            "May(then: [Lasting(what: Target(0), does: [CardTypes(types: [Creature], keep: true), Subtypes(types: "
            '["Elemental"], keep: true), Base(power: N(3), toughness: N(3)), Gain([Keyword(Haste), Keyword(Menace)])])])',
            targets=aim("Type(Land)", "ControlledBy(You)"),
        )
    ],
    "−5: You may put a creature card with mana value less than or equal to the number of lands you control onto the "
    "battlefield from your hand or graveyard with two +1/+1 counters on it.": [
        activated(
            "Loyalty(N(-5))",
            "Choose(from: [Type(Creature), OneOf([In(Hand), In(Graveyard)]), OwnedBy(You), ManaValue(Le, "
            'Count(All([Type(Land), ControlledBy(You)])))], min: N(0), slot: "it")',
            f'Move(what: {IT}, to: Battlefield, counters: [("+1/+1", N(2))])',
        )
    ],
    # Whisperwood Elemental
    "At the beginning of your end step, manifest the top card of your library.": [
        triggered(END, MANIFEST)
    ],
    'Sacrifice ~: Until end of turn, face-up nontoken creatures you control gain "When ~ dies, manifest the top card '
    'of your library."': [
        activated(
            "Sacrifice(what: [This])",
            f"Lasting(what: All([{YOURS}, Not(Token), Not(FaceDown)]), does: [Gain([Triggered(when: "
            f"Moves(what: [This], from: Battlefield, to: Graveyard), body: (effects: [{MANIFEST}]))])])",
        )
    ],
    # Reyhan, Last of the Abzan
    "Whenever a creature you control dies or is put into the command zone, if it had one or more +1/+1 counters on it, "
    "you may put that many +1/+1 counters on target creature.": [
        triggered(
            f"AnyOf([Moves(what: [{YOURS}], from: Battlefield, to: Graveyard), "
            f"Moves(what: [{YOURS}], to: Command)])",
            'May(then: [PutCounters(kind: "+1/+1", count: Counters("+1/+1", Triggering), on: Target(0))])',
            targets=aim("Type(Creature)"),
            more='only_if: Is(Triggering, [HasCounter("+1/+1")]), ',
        )
    ],
    # Obeka, Splitter of Seconds
    "Whenever ~ deals combat damage to a player, you get that many additional upkeep steps after this phase.": [
        triggered(
            HITS, "Extra(what: [Step(Upkeep)], after: ThisPhase, count: TriggeringAmount, who: You)"
        )
    ],
    # Stiltzkin, Moogle Merchant
    "{2}, {T}: Target opponent gains control of another target permanent you control. If they do, you draw a card.": [
        activated(
            'Mana("{2}"), Tap',
            'Note(what: Target(0), slot: "p")',
            'Lasting(what: Target(1), does: [Control(Slot("p"))], until: Forever)',
            'If(cond: Is(Target(1), [ControlledBy(Slot("p"))]), then: [Draw(who: You)])',
            targets="(what: [Opponent]), (what: [ControlledBy(You), Other])",
        )
    ],
}

CLAUSES |= {
    # Mind Grind
    "each opponent reveals cards from the top of their library until they reveal X land cards, then puts all cards "
    "revealed this way into their graveyard": (
        [],
        [
            'ForEach(what: Opponents, slot: "p", do: [Note(what: TopUntil(of: Slot("p"), what: [Type(Land)], count: X), '
            'slot: "shown"), Reveal(what: Slot("shown")), Note(what: Each([Slot("all"), Slot("shown")]), slot: "all")])',
            'Move(what: Slot("all"), to: Graveyard)',
        ],
    ),
    # Heartless Conscription
    "exile all creatures. For each card exiled this way, you may play that card for as long as it remains exiled, and "
    "mana of any type can be spent to cast that spell. Exile ~": (
        [],
        [
            'Move(what: All([Type(Creature)]), to: Exile, slot: "those")',
            KEPT,
            "Move(what: This, to: Exile)",
        ],
    ),
    # Epic Experiment
    "exile the top X cards of your library. You may cast instant and sorcery spells with mana value X or less from "
    "among them without paying their mana costs. Then put all cards exiled this way that weren't cast into your "
    "graveyard": (
        [],
        [
            'Move(what: Top(count: X), to: Exile, slot: "those")',
            f'CastFree(what: Those(Slot("those"), [{INSTANT}, ManaValue(Le, X)]), any_number: true)',
            'Move(what: Those(Slot("those"), [In(Exile)]), to: Graveyard)',
        ],
    ),
    # Bane's Contingency
    "counter target spell. If that spell targets a commander you control, instead counter that spell, scry 2, then "
    "draw a card": (
        [aim("In(Stack)", "Spell")],
        [
            "If(cond: Is(Target(0), [Targets([Commander, In(Battlefield), ControlledBy(You)])]), "
            "then: [Counter(Target(0)), Act(act: Scry, count: N(2)), Draw(who: You)], or_else: [Counter(Target(0))])"
        ],
    ),
}
