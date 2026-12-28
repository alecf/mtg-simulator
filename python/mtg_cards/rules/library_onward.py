"""The last single lines about cards that move, are cast from elsewhere, or are remembered."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, line_rule
from .library_newer import INSTANT, NO_LAND, STAY, triggered
from .library_newest import CARD, CREATURE, ENTERS, IT, ONE, YARD, activated

TYPES = ("Artifact", "Battle", "Creature", "Enchantment", "Instant", "Kindred", "Planeswalker")
#: "That player or a permanent they control."
THEIRS = "OneOf([Opponent, AllOf([In(Battlefield), ControlledBy(Opponents)])])"
AIMS = "TargetsOf(Triggering)"

LINES: dict[str, list[str]] = {
    # Oath of Lim-Dûl
    "Whenever you lose life, for each 1 life you lost, sacrifice a permanent other than ~ unless you discard a card.": [
        triggered(
            "LosesLife(who: You)",
            'Process(does: [Remember(slot: "times", value: Sum([Stored("times"), N(1)])), '
            "MayPay(cost: [Discard(what: [])], or_else: [Sacrifice(who: You, what: [Other])])], "
            'again: Compare(Stored("times"), Lt, TriggeringAmount))',
        )
    ],
    # Starfleet Communicator
    'Equipped creature has "Whenever ~ attacks, draw X cards, then you may put up to X land cards from your hand onto the battlefield tapped, where X is the '
    'number of other creatures you control with a Communicator attached to them."': [
        "Static(what: [Among(Host(This))], does: [Gain(["
        + triggered(
            "Attacks(what: [This])",
            f'Remember(slot: "x", value: Count(All([{CREATURE}, Other, ControlledBy(You), '
            'Among(Host(All([Subtype("Communicator")])))])))',
            'Draw(who: You, count: Stored("x"))',
            'May(then: [Choose(from: [Type(Land), In(Hand), OwnedBy(You)], min: N(0), max: Stored("x"), slot: "it"), '
            f"Move(what: {IT}, to: Battlefield, tapped: true)])",
        )
        + "])])"
    ],
    # Havengul Lich
    "{1}: You may cast target creature card in a graveyard this turn. When you cast it this turn, ~ gains all activated abilities of that card until end of turn.": [
        activated(
            'Mana("{1}")',
            f'Note(what: Target(0), slot: "it"), Rules(rules: [MayPlay(what: {IT}, from: Graveyard)])',
            f"Delayed(this_turn: true, next: true, ability: (when: Casts(who: You, what: [Among(Now({IT}))]), body: (effects: ["
            f"Lasting(what: This, does: [GainActivated(Triggering)])])))",
            targets=f"(what: [{CREATURE}, In(Graveyard)])",
        )
    ],
    # Noctis, Heir Apparent
    "{3}: Exile ~. Return it to the battlefield under its owner's control tapped and attacking at the beginning of that player's next declare attackers step. "
    "It can't be blocked that combat.": [
        activated(
            'Mana("{3}")',
            'Move(what: This, to: Exile, slot: "gone")',
            'Delayed(ability: (when: Step(step: DeclareAttackers, whose: Owner(Slot("gone"))), body: (effects: '
            '[Move(what: Slot("gone"), to: Battlefield, under: Owner, tapped: true, combat: Attacking(), slot: "back"), '
            'Rules(rules: [Cant(what: Block(whom: [Among(Slot("back"))]))], until: EndOfCombat)])))',
        )
    ],
    # Temporal Aperture: it ends for good once another card is on top, and as the turn ends.
    "{5}, {T}: Shuffle your library, then reveal the top card. Until end of turn, for as long as that card remains on top of your library, play with the top card "
    "of your library revealed and you may play that card without paying its mana cost.": [
        activated(
            'Mana("{5}"), Tap',
            "Shuffle(who: You)",
            'Note(what: Top(), slot: "it")',
            f"Reveal(what: {IT})",
            'Remember(slot: "turn", value: TurnNumber)',
            f"Rules(rules: [Shows(what: Top(), to: Players), MayPlayFrom(from: Library, what: [Among({IT})], paying: Some([]))], "
            f"until: While(AllOf([Is(Top(), [Among({IT})]), Not(During(Cleanup)), "
            'Compare(TurnNumber, Eq, Stored("turn"))])))',
        )
    ],
    # Apple of Eden, Isu Relic
    "{T}, Pay 4 life, Sacrifice ~: Look at target opponent's hand and exile those cards face down. You may play those cards this turn, and mana of any type can be "
    "spent to cast them. Until end of turn, whenever you play a land or cast a spell this way, its owner draws a card. At the beginning of the next end step, return "
    "the exiled cards to their owner's hand. Activate only as a sorcery.": [
        activated(
            "Tap, Life(N(4)), Sacrifice(what: [This])",
            'Move(what: All([In(Hand), OwnedBy(Target(0))]), to: Exile, face_down: (), slot: "it")',
            f"Rules(rules: [Shows(what: {IT}, to: You)], until: Forever)",
            f"Rules(rules: [MayPlay(what: {IT}, any_mana: true)])",
            f"Delayed(this_turn: true, ability: (when: AnyOf([Casts(who: You, what: [Among(Now({IT}))]), "
            f"PlaysLand(who: You, what: [Among(Now({IT}))])]), body: (effects: [Draw(who: Owner(Triggering))])))",
            "Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: ["
            f"Move(what: Those(Now({IT}), [In(Exile)]), to: Hand)])))",
            targets="(what: [Opponent])",
            more="sorcery_speed: true, ",
        )
    ],
    # Unblinking Observer
    "{T}: Add {U}. Spend this mana only to pay a disturb cost or cast an instant or sorcery spell.": [
        activated(
            "Tap",
            f'AddManaOf(choices: These([Blue]), only: [Cast([PaidFor("Disturb")]), Cast([{INSTANT}])])',
        )
    ],
    # Forger's Foundry
    "{T}: Add {U}. When you spend this mana to cast an instant or sorcery spell with mana value 3 or less, you may exile that spell instead of putting it into its "
    "owner's graveyard as it resolves.": [
        activated(
            "Tap",
            f"AddManaOf(choices: These([Blue]), when_spent: (on: Cast([{INSTANT}, ManaValue(Le, N(3))]), body: (effects: ["
            "Rules(rules: [Replace(would: Move(what: [Among(Triggering)], from: Stack, to: Graveyard, resolving: true), may: true, "
            f'does: [To(zone: Exile), Also([Note(what: {CARD}, slot: "exiled"), Link("exiled")])])]{STAY})])))',
        )
    ],
    # Zevlor, Elturel Exile
    "{2}, {T}: When you next cast an instant or sorcery spell that targets only a single opponent or a single permanent an opponent controls this turn, for each other "
    "opponent, choose that player or a permanent they control, copy that spell, and the copy targets the chosen player or permanent.": [
        activated(
            'Mana("{2}"), Tap',
            f"Delayed(this_turn: true, next: true, ability: (when: Casts(who: You, what: [{INSTANT}, TargetsOnly([{THEIRS}])]), body: (effects: ["
            f'ForEach(what: All([Opponent, Not(Among({AIMS})), Not(Among(Controller({AIMS})))]), slot: "p", do: ['
            'Choose(from: [OneOf([Among(Slot("p")), AllOf([In(Battlefield), ControlledBy(Slot("p"))])])], slot: "one"), '
            f'Note(what: Each([Slot("all"), {ONE}]), slot: "all")]), Copy(what: Triggering, each: Slot("all"))])))',
        )
    ],
    # Uldaros Theorix
    "When ~ enters, if you cast ~, exile up to one target nonland card of each card type from your graveyard. Copy those cards. You may cast any number of spells with "
    "total mana value 6 or less from among the copies without paying their mana costs.": [
        triggered(
            ENTERS,
            'Move(what: Target(0), to: Exile, slot: "gone")',
            # Those that won't be cast needn't be copied.
            'Choose(from: [In(Exile), Among(Slot("gone"))], min: N(0), max: N(1000), together: [Total(ManaValue, Le, N(6))], slot: "it")',
            f'CopyCard(what: {IT}, slot: "copies")',
            'CastFree(what: Slot("copies"), any_number: true)',
            targets=f"(what: [{NO_LAND}, {YARD}], min: N(0), max: N(1000), together: [OneEach(["
            + ", ".join(f"[Type({t})]" for t in (*TYPES, "Sorcery"))
            + "])])",
            more="only_if: WasCast(You), ",
        )
    ],
    # Spellweaver Volute
    "Enchant instant card in a graveyard": ["Enchant([Type(Instant), In(Graveyard)])"],
    "Whenever you cast a sorcery spell, copy the enchanted instant card. You may cast the copy without paying its mana cost. If you do, exile the enchanted card and "
    "attach ~ to another instant card in a graveyard.": [
        triggered(
            "Casts(who: You, what: [Type(Sorcery)])",
            'Note(what: Host(This), slot: "old")',
            'CopyCard(what: Slot("old"), slot: "copy")',
            'CastFree(what: Slot("copy"), slot: "cast")',
            'If(cond: Compare(Count(Slot("cast")), Ge, N(1)), then: ['
            'Choose(from: [Type(Instant), In(Graveyard), Not(Among(Slot("old")))], slot: "new"), '
            'Move(what: Slot("old"), to: Exile), Attach(what: This, to: Slot("new"))])',
        )
    ],
    # Mavinda, Students' Advocate
    "{0}: You may cast target instant or sorcery card from your graveyard this turn. If that spell doesn't target a creature you control, it costs {8} "
    "more to cast this way. If that spell would be put into your graveyard, exile it instead. Activate only once each turn.": [
        activated(
            'Mana("{0}")',
            f'Note(what: Target(0), slot: "it"), Rules(rules: [MayPlay(what: {IT}, from: Graveyard, name: "mavinda"), '
            f"CostChange(of: Spells(cast_by: You, what: [Among(Now({IT})), Not(Targets([In(Battlefield), {CREATURE}, ControlledBy(You)]))], "
            'paid: "mavinda"), by: More([Mana("{8}")])), '
            f'Replace(would: Move(what: [Among(Now({IT})), PaidFor("mavinda")], from: Stack, to: Graveyard), '
            "does: [To(zone: Exile)])])",
            targets=f"(what: [{INSTANT}, {YARD}])",
            more="per_turn: 1, ",
        )
    ],
    # Hierophant Bio-Titan
    "As an additional cost to cast this spell, you may remove any number of +1/+1 counters from among creatures you control. This spell costs {2} less to cast for each "
    "counter removed this way.": [
        f'AdditionalCost([XIs(Ge, N(0)), RemoveCounters(kinds: ["+1/+1"], count: X, from: [{CREATURE}, ControlledBy(You)], among: true)])',
        'CostChange(of: This, by: Less(mana: "{2}"), times: X)',
    ],
}


@line_rule(r"(.+)")
def last_word_for_word(p: Parser, m: re.Match[str]) -> list[str]:
    if m[0] not in LINES:
        raise Refused(m[0])
    return LINES[m[0]]


@line_rule(
    r"At the beginning of your upkeep, draw a card if you had no cards in hand at the beginning of this turn\. "
    r"If you had a card in hand, ~ deals (\d) damage to you\."
)
def hand_as_it_began(p: Parser, m: re.Match[str]) -> list[str]:
    """Mindstorm Crown. Nothing gets into a hand or out of it before the upkeep, so it is known as
    this triggers: exactly one of the two does."""
    step = "Step(step: Upkeep, whose: You)"
    none = "Compare(HandSize(You), Eq, N(0))"
    return [
        triggered(step, "Draw(who: You)", more=f"provided: {none}, "),
        triggered(step, f"Damage(to: You, amount: N({m[1]}))", more=f"provided: Not({none}), "),
    ]
