"""Cards between zones: what single cards say, once more."""

from __future__ import annotations

import re

from ..parse import TOGETHER, Parser, Refused, Text, line_rule, more, rule
from .choices_lone import Table, any_of, as_said, when
from .choices_solo import token
from .library_extra import BURIED_THEN, HERS, HOST, SPELL, one_more
from .library_unique import (
    CREATURE,
    IT,
    LAND,
    MINE,
    NOTHING,
    ONE,
    OPPONENT,
    PLAYER,
    THEIRS,
    TOP,
    YARD,
    cards,
    is_,
)

COLORS = ("White", "Blue", "Black", "Red", "Green")
#: What a spell can be. Lands aren't cast.
SPELL_TYPES = (
    "Artifact",
    "Battle",
    "Creature",
    "Enchantment",
    "Instant",
    "Kindred",
    "Planeswalker",
    "Sorcery",
)
PERMANENT_TYPES = (
    "Artifact",
    "Battle",
    "Creature",
    "Enchantment",
    "Kindred",
    "Land",
    "Planeswalker",
)
ENTERS = "Moves(what: [This], to: Battlefield"
ATTACKS = "Attacks(what: [This]"
END = "Step(step: End, whose: You"
MADE, GONE = 'Slot("made")', 'Slot("gone")'
DELVED = 'PaidWith("Delve")'
HERO = 'Subtype("Hero")'


def next_end(*what: str) -> str:
    """At the beginning of the next end step."""
    return (
        f"Delayed(ability: (when: Step(step: End, whose: Players), "
        f"body: (effects: [{', '.join(what)}])))"
    )


def one_for_each(conditions: list[str]) -> str:
    """How many of these are so."""
    return f"Sum([{', '.join(f'If({c}, N(1), N(0))' for c in conditions)}])"


def permanents(color: str) -> str:
    """How many have this color."""
    return f"Count(All([In(Battlefield), Color({color})]))"


#: "The most common color among all permanents or a color tied for most common".
COMMON = "AnyOf([{}])".format(
    ", ".join(
        f"AllOf([Is(Target(0), [Color({c})]), Compare({permanents(c)}, Ge, "
        f"Max([{', '.join(permanents(x) for x in COLORS)}]))])"
        for c in COLORS
    )
)

#: The opponents that creatures are attacking now.
UNDER_ATTACK = (
    'ForEach(what: Opponents, slot: "it", do: [If('
    f"cond: Exists([{CREATURE}, Attacking, AttackingWhom({IT})]), then: [{one_more('those')}])])"
)

ODD_OR_EVEN = (
    'ForEach(what: All([Type(Creature)]), slot: "each", do: ['
    'Remember(slot: "power", value: Power(Slot("each"))), '
    'If(cond: Compare(Times(2, Half(of: Stored("power"))), Eq, Stored("power")), '
    f'then: [If(cond: Chose("which", "even"), then: [Note(what: Each([{IT}, Slot("each")]), slot: "it")])], '
    f'or_else: [If(cond: Chose("which", "odd"), then: [Note(what: Each([{IT}, Slot("each")]), slot: "it")])])])'
)

LEFT: Table = {
    # ---- Libraries ----
    "target opponent reveals cards from the top of their library until they reveal a creature card. That player puts all "
    "noncreature cards revealed this way into their graveyard, then you put the creature card onto the battlefield under your "
    "control": (
        "",
        [OPPONENT],
        [
            f'Note(what: TopUntil(of: Target(0), what: [{CREATURE}]), slot: "it")',
            f"Reveal(what: {IT})",
            f'Note(what: {cards(IT, CREATURE)}, slot: "one")',
            f"Move(what: {cards(IT, f'Not(Among({ONE}))')}, to: Graveyard)",
            f"Move(what: {ONE}, to: Battlefield, under: You)",
        ],
    ),
    "the controller of target artifact sacrifices it, then reveals cards from the top of their library until they reveal an "
    "artifact card. That player puts that card onto the battlefield, then shuffles all other cards revealed this way into their "
    "library": (
        "",
        ["(what: [Type(Artifact)])"],
        [
            'Note(what: Controller(Target(0)), slot: "who")',
            'Sacrifice(who: Slot("who"), what: [Among(Target(0))])',
            'Note(what: TopUntil(of: Slot("who"), what: [Type(Artifact)]), slot: "it")',
            f"Reveal(what: {IT})",
            f'Note(what: {cards(IT, "Type(Artifact)")}, slot: "one")',
            f"Move(what: {ONE}, to: Battlefield, under: Owner)",
            'Shuffle(who: Slot("who"))',
        ],
    ),
    "look at the top two cards of your library. Manifest one of those cards, then put the other on the top or bottom of your "
    "library": (
        "",
        [],
        [
            'Note(what: Top(count: N(2)), slot: "top")',
            f"Reveal(what: {TOP}, to: You)",
            f'Choose(from: [In(Library), Among({TOP})], slot: "one")',
            f"Move(what: {ONE}, to: Battlefield, face_down: (manifest: true))",
            f'Choose(from: [In(Library), Among({TOP}), Not(Among({ONE}))], min: N(0), slot: "under")',
            'Move(what: Slot("under"), to: Library, bottom: true)',
        ],
    ),
    "exile the top three cards of your library face down. You may look at those cards for as long as they remain exiled. Until your "
    "next turn, you may play those cards. At the beginning of your next upkeep, put any of those cards you didn't play into your "
    "graveyard": (
        "",
        [],
        [
            'Move(what: Top(count: N(3)), to: Exile, face_down: (), slot: "it")',
            f"Rules(rules: [Shows(what: {IT}, to: You)], until: Forever)",
            f"Rules(rules: [MayPlay(what: {IT})], until: NextTurn(You))",
            "Delayed(ability: (when: Step(step: Upkeep, whose: You), "
            f"body: (effects: [Move(what: {cards(IT, 'In(Exile)')}, to: Graveyard)])))",
        ],
    ),
    "reveal the top card of your library. If it isn't a creature card, put it into your graveyard. Otherwise, put that card onto the "
    "battlefield. That creature gains haste. Sacrifice it at the beginning of the next end step": (
        "",
        [],
        [
            'Note(what: Top(), slot: "it")',
            f"Reveal(what: {IT})",
            when(
                is_(IT, CREATURE),
                [
                    f'Move(what: {IT}, to: Battlefield, slot: "made")',
                    f"Lasting(what: {MADE}, does: [Gain([Keyword(Haste)])], until: Forever)",
                    next_end(f"Sacrifice(who: You, what: [Among({MADE})])"),
                ],
                [f"Move(what: {IT}, to: Graveyard)"],
            ),
        ],
    ),
    "reveal the top card of your library. If it's a land card, untap ~ and it gets +1/+1 until end of turn": (
        "",
        [],
        [
            'Note(what: Top(), slot: "it")',
            f"Reveal(what: {IT})",
            when(
                is_(IT, LAND),
                ["Untap(This)", "Lasting(what: This, does: [Boost(power: N(1), toughness: N(1))])"],
            ),
        ],
    ),
    "tap target creature. Its controller mills two cards. That creature doesn't untap during its controller's next untap step": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            "Tap(Target(0))",
            "Mill(who: Controller(Target(0)), count: N(2))",
            "Rules(rules: [Cant(what: UntapInStep([Among(Target(0))]))], "
            "until: AfterUntap(Controller(Target(0))))",
        ],
    ),
    # ---- Graveyards ----
    "return target creature card from your graveyard to the battlefield. If this spell was kicked, you gain life equal to that "
    "card's mana value. Otherwise, you lose that much life": (
        "",
        [f"(what: [{CREATURE}, {YARD}])"],
        [
            'Remember(slot: "value", value: ManaValue(Target(0)))',
            "Move(what: Target(0), to: Battlefield)",
            when(
                'Paid("Kicker")',
                ['GainLife(who: You, amount: Stored("value"))'],
                ['LoseLife(who: You, amount: Stored("value"))'],
            ),
        ],
    ),
    "return target creature card from your graveyard to the battlefield. If a Hero enters this way, it enters with two additional "
    "+1/+1 counters on it": (
        "",
        [f"(what: [{CREATURE}, {YARD}])"],
        [
            "Move(what: Target(0), to: Battlefield, "
            f'counters: [("+1/+1", If({is_("Target(0)", HERO)}, N(2), N(0)))])'
        ],
    ),
    "return target creature card from your graveyard to the battlefield. Then if it isn't your main phase, blight 2": (
        "",
        [f"(what: [{CREATURE}, {YARD}])"],
        [
            "Move(what: Target(0), to: Battlefield)",
            when(
                "Not(AllOf([TurnOf(You), AnyOf([During(PrecombatMain), During(PostcombatMain)])]))",
                ["Act(act: Blight, count: N(2))"],
            ),
        ],
    ),
    "shuffle ~ and up to three target cards from a single graveyard into their owners' libraries": (
        "",
        ["(what: [In(Graveyard)], min: N(0), max: N(3), together: [SamePlayer])"],
        [
            'Note(what: Owner(This), slot: "mine")',
            'Note(what: Owner(Target(0)), slot: "theirs")',
            "Move(what: Each([This, Target(0)]), to: Library)",
            'Shuffle(who: Each([Slot("mine"), Slot("theirs")]))',
        ],
    ),
    "return up to one target creature card, up to one target Mount card, up to one target Vehicle card, and up to one target "
    "creature card with no abilities from your graveyard to your hand": (
        "",
        [
            f"(what: [{what}, {YARD}], min: N(0))"
            for what in (
                CREATURE,
                'Subtype("Mount")',
                'Subtype("Vehicle")',
                f"{CREATURE}, NoAbilities",
            )
        ],
        ["Move(what: Each([Target(0), Target(1), Target(2), Target(3)]), to: Hand)"],
    ),
    "return up to one target artifact card, up to one target land card, and up to one target non-Aura enchantment card from your "
    "graveyard to the battlefield. They are 5/5 Elemental creatures in addition to their other types": (
        "",
        [
            f"(what: [{what}, {YARD}], min: N(0))"
            for what in ("Type(Artifact)", LAND, 'Type(Enchantment), Not(Subtype("Aura"))')
        ],
        [
            "Move(what: Each([Target(0), Target(1), Target(2)]), to: Battlefield, being: ["
            'CardTypes(types: [Creature], keep: true), Subtypes(types: ["Elemental"], keep: true), '
            "Base(power: N(5), toughness: N(5))])"
        ],
    ),
    "return target creature card with mana value X or less from your graveyard to the battlefield, where X is the number of players "
    "you attacked this combat": (
        ATTACKS,
        [
            f"(what: [{CREATURE}, {YARD}, ManaValue(Le, Count(All([Player, AttackedBy(You)])))])",
        ],
        ["Move(what: Target(0), to: Battlefield)"],
    ),
    "exile all creatures and planeswalkers with mana value 3 or less from the battlefield and all creature and planeswalker cards "
    "with mana value 3 or less from all graveyards": (
        "",
        [],
        [
            f"Move(what: All([OneOf([In(Battlefield), In(Graveyard)]), OneOf([{CREATURE}, "
            "Type(Planeswalker)]), ManaValue(Le, N(3))]), to: Exile)"
        ],
    ),
    "exile up to two target cards from a single graveyard. If this spell was kicked, instead exile target player's graveyard. "
    "Create a 2/2 black Rogue creature token for each creature card exiled this way": (
        "",
        [
            '(what: [In(Graveyard)], min: N(0), max: If(Paid("Kicker"), N(0), N(2)), together: [SamePlayer])',
            '(what: [Player], min: TimesPaid("Kicker"), max: TimesPaid("Kicker"))',
        ],
        [
            when(
                'Paid("Kicker")',
                ['Note(what: All([In(Graveyard), OwnedBy(Target(1))]), slot: "it")'],
                ['Note(what: Target(0), slot: "it")'],
            ),
            f'Move(what: {IT}, to: Exile, slot: "gone")',
            f"Create(count: Count({cards(GONE, CREATURE)}), "
            f"token: {token(2, 2, 'Black', 'Rogue')})",
        ],
    ),
    "exile all permanents. For as long as any of those cards remain exiled, at the beginning of each player's upkeep, that player "
    "returns one of the exiled cards they own to the battlefield": (
        "",
        [],
        [
            'Move(what: All([In(Battlefield)]), to: Exile, slot: "it")',
            f"Delayed(until: While(Exists([In(Exile), Among({IT})])), "
            "ability: (when: Step(step: Upkeep, whose: Players), body: (effects: ["
            f'Choose(who: {HERS}, from: [In(Exile), Among({IT}), OwnedBy({HERS})], slot: "one"), '
            f"Move(what: {ONE}, to: Battlefield, under: Owner)])))",
        ],
    ),
    "each player creates a green Elephant creature token. Those creatures have \"This token's power and toughness are each equal to "
    "the number of creature cards in its controller's graveyard.\"": (
        "",
        [],
        [
            "Create(who: Players, token: "
            + token(
                0,
                0,
                "Green",
                "Elephant",
                f"Defines([Base(power: Count(All([{CREATURE}, {YARD}])), "
                f"toughness: Count(All([{CREATURE}, {YARD}])))])",
            )
            + ")"
        ],
    ),
    "create a 1/1 white Cat creature token with lifelink, a 1/1 white Bird creature token with flying, and a 2/4 white Ox creature "
    "token. For each of those tokens, you may put an Aura card from your hand and/or graveyard onto the battlefield attached to it": (
        "Moves(what: [This], from: Battlefield",
        [],
        [
            f'Create(token: {token(1, 1, "White", "Cat", "Keyword(Lifelink)")}, slot: "cat")',
            f'Create(token: {token(1, 1, "White", "Bird", "Keyword(Flying)")}, slot: "bird")',
            f'Create(token: {token(2, 4, "White", "Ox")}, slot: "ox")',
            'ForEach(what: Each([Slot("cat"), Slot("bird"), Slot("ox")]), slot: "made", do: ['
            'Choose(from: [OneOf([In(Hand), In(Graveyard)]), OwnedBy(You), Subtype("Aura")], min: N(0), '
            f'slot: "one"), Move(what: {ONE}, to: Battlefield, attached: {MADE})])',
        ],
    ),
    # ---- Hands ----
    "target opponent reveals their hand. You may copy an instant or sorcery card in it. If you do, you may cast the copy without "
    "paying its mana cost": (
        "",
        [OPPONENT],
        [
            f"Reveal(what: All([{THEIRS}]))",
            f'Choose(from: [{THEIRS}, {SPELL}], min: N(0), slot: "one")',
            f'CopyCard(what: {ONE}, slot: "copy")',
            'CastFree(what: Slot("copy"))',
        ],
    ),
    "each player on your team may discard a card, then each player who discarded a card this way draws a card": (
        ENTERS,
        [],
        [
            # They choose in turn and discard at the same time. [CR 101.4]
            f'ForEach(what: Team, slot: "it", do: [May(who: {IT}, then: [Choose(who: {IT}, from: [In(Hand), OwnedBy({IT})], '
            f'slot: "one"), Note(what: Each([Slot("all"), {ONE}]), slot: "all")])])',
            'Discard(who: Team, these: Slot("all"), slot: "gone")',
            'Draw(who: Owner(Slot("gone")))',
        ],
    ),
    "reveal any number of cards in your hand. You gain 2 life for each green mana symbol in those cards' mana costs": (
        "",
        [],
        [
            f'Choose(from: [{MINE}], min: N(0), max: N(1000), slot: "it")',
            f"Reveal(what: {IT})",
            f"GainLife(who: You, amount: Times(2, ManaSymbols([Green], {IT})))",
        ],
    ),
    "target creature gets -X/-X until end of turn, where X is 7 minus the number of cards in that creature's controller's hand": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            # Never less than zero. [CR 107.1b]
            'Remember(slot: "x", value: Max([N(0), Sum([N(7), Times(-1, HandSize(Controller(Target(0))))])]))',
            'Lasting(what: Target(0), does: [Boost(power: Times(-1, Stored("x")), '
            'toughness: Times(-1, Stored("x")))])',
        ],
    ),
    "until end of turn, if target player would draw a card, instead that player skips that draw and you draw a card": (
        "",
        [PLAYER],
        ["Rules(rules: [Replace(would: Draw(who: Target(0)), does: [Do([Draw(who: You)])])])"],
    ),
    "draw a card for each card type among spells you've cast this turn": (
        END,
        [],
        [
            "Draw(who: You, count: "
            + one_for_each(
                [f"Happened(when: Casts(who: You, what: [Type({k})]))" for k in SPELL_TYPES]
            )
            + ")"
        ],
    ),
    "you draw X cards and gain X life, where X is the number of colors among permanents you control and spells you've cast this "
    "turn": (
        "",
        [],
        [
            'Remember(slot: "x", value: '
            + one_for_each(
                [
                    f"AnyOf([Exists([In(Battlefield), Color({c}), ControlledBy(You)]), "
                    f"Happened(when: Casts(who: You, what: [Color({c})]))])"
                    for c in COLORS
                ]
            )
            + ")",
            'Draw(who: You, count: Stored("x"))',
            'GainLife(who: You, amount: Stored("x"))',
        ],
    ),
    # ---- The battlefield ----
    "exile target nonlegendary creature, then return it to the battlefield under its owner's control. If it entered under your "
    "control, put a +1/+1 counter on it. Otherwise, tap it": (
        "",
        [f"(what: [{CREATURE}, Not(Supertype(Legendary))])"],
        [
            'Move(what: Target(0), to: Exile, slot: "it")',
            f'Move(what: {IT}, to: Battlefield, under: Owner, slot: "made")',
            when(
                is_(MADE, "ControlledBy(You)"),
                [f'PutCounters(kind: "+1/+1", on: {MADE})'],
                [f"Tap({MADE})"],
            ),
        ],
    ),
    "for each Spirit, return it to its owner's hand unless that player pays {3}": (
        "",
        [],
        [
            NOTHING.format('"gone"'),
            'ForEach(what: All([Subtype("Spirit")]), slot: "it", do: [MayPay('
            f'who: Owner({IT}), cost: [Mana("{{3}}")], or_else: [{one_more("gone")}])])',
            'Move(what: Slot("gone"), to: Hand)',
        ],
    ),
    "return all Islands to their owners' hands. Each player sacrifices a Plains or a white permanent of their choice for each white "
    "permanent they control": (
        "",
        [],
        [
            'Move(what: All([Subtype("Island")]), to: Hand)',
            'ForEach(what: Players, slot: "each", do: [Sacrifice(who: Slot("each"), '
            'what: [OneOf([Subtype("Plains"), Color(White)])], '
            'count: Count(All([In(Battlefield), Color(White), ControlledBy(Slot("each"))])))])',
        ],
    ),
    "return target permanent to its owner's hand if that permanent shares a color with the most common color among all permanents or "
    "a color tied for most common": (
        "",
        ["(what: [])"],
        [when(COMMON, ["Move(what: Target(0), to: Hand)"])],
    ),
    "you may put a +1/+1 counter on a creature. Then choose odd or even. Return each creature with power of the chosen quality to "
    "its owner's hand": (
        "",
        [],
        [
            f'Choose(from: [{CREATURE}], min: N(0), slot: "one")',
            f'PutCounters(kind: "+1/+1", on: {ONE})',
            'ChooseWord(from: Named(["odd", "even"]), slot: "which")',
            NOTHING.format('"it"'),
            ODD_OR_EVEN,
            f"Move(what: {IT}, to: Hand)",
        ],
    ),
    "put a +1/+1 counter on each creature you control that entered this turn. If you put two or more +1/+1 counters on creatures "
    "this way, draw a card": (
        "",
        [],
        [
            f'PutCounters(kind: "+1/+1", on: All([{CREATURE}, ControlledBy(You), EnteredNow]), slot: "many")',
            when('Compare(Stored("many"), Ge, N(2))', ["Draw(who: You)"]),
        ],
    ),
    "distribute X +1/+1 counters among any number of target creatures you control, where X is the number of creature cards in your "
    "graveyard as you cast this spell": (
        "",
        [
            f"(what: [{CREATURE}, ControlledBy(You)], min: N(0), max: Count(All([{CREATURE}, {YARD}])), "
            f"divide: Count(All([{CREATURE}, {YARD}])))"
        ],
        ['PutCounters(kind: "+1/+1", count: Divided, on: Target(0))'],
    ),
    "surveil X, where X is the number of opponents being attacked": (
        "AttacksWith(who: You",
        [],
        [
            NOTHING.format('"those"'),
            UNDER_ATTACK,
            'Act(act: Surveil, count: Count(Slot("those")))',
        ],
    ),
    "create a 2/2 blue and black Zombie Rogue creature token, then put two +1/+1 counters on that token for each spell you've cast "
    "this turn other than the first": (
        ENTERS,
        [],
        [
            f'Create(token: {token(2, 2, "Blue, Black", "Zombie Rogue")}, slot: "made")',
            f'PutCounters(kind: "+1/+1", on: {MADE}, count: Times(2, Max([N(0), Sum(['
            "HowOften(when: Casts(who: You)), N(-1)])])))",
        ],
    ),
    "create two 3/1 red Elemental creature tokens with trample and haste. Sacrifice those tokens at the beginning of your next "
    "upkeep": (
        "",
        [],
        [
            "Create(count: N(2), token: "
            f'{token(3, 1, "Red", "Elemental", "Keyword(Trample)", "Keyword(Haste)")}, slot: "made")',
            "Delayed(ability: (when: Step(step: Upkeep, whose: You), body: (effects: ["
            f"Sacrifice(who: You, what: [Among({MADE})], count: N(2))])))",
        ],
    ),
    "~ deals 2 damage to any target. If this spell was kicked, that creature can't be regenerated this turn and if it would die this "
    "turn, exile it instead": (
        "",
        ["(what: [AnyTarget])"],
        [
            "Damage(to: Target(0), amount: N(2))",
            when(
                f'AllOf([Paid("Kicker"), {is_("Target(0)", CREATURE)}])',
                [
                    "Rules(rules: [Cant(what: BeRegenerated([Among(Target(0))])), "
                    "Replace(would: Move(what: [Among(Target(0))], from: Battlefield, to: Graveyard), "
                    "does: [To(zone: Exile)])])"
                ],
            ),
        ],
    ),
    "the next time you would draw a card this turn, ~ deals 2 damage to any target instead": (
        "",
        ["(what: [AnyTarget])"],
        [
            "Rules(rules: [Replace(would: Draw(who: You), next: Time, "
            "does: [Do([Damage(to: Target(0), amount: N(2))])])])"
        ],
    ),
    "manifest dread if this is the first time this ability has resolved this turn. Otherwise, you may turn a permanent you control "
    "face up": (
        "Moves(what: [Type(Land), ControlledBy(You)",
        [],
        [
            when(
                "Compare(TimesResolved, Eq, N(1))",
                ["Act(act: ManifestDread)"],
                [
                    'Choose(from: [In(Battlefield), FaceDown, ControlledBy(You)], min: N(0), slot: "one")',
                    f"TurnFaceUp({ONE})",
                ],
            )
        ],
    ),
    "until end of turn, if a creature would enter and it wasn't cast, exile it instead": (
        "",
        [],
        [
            # A token would cease to exist there. [CR 111.7]
            f"Rules(rules: [Replace(would: Enter(what: [{CREATURE}, Not(Token)], cast: Some(false)), "
            f"does: [To(zone: Exile)]), Replace(would: Enter(what: [{CREATURE}, Token], "
            "cast: Some(false)), does: [Do([])])])"
        ],
    ),
    "search your library and/or graveyard for up to five Doctor cards, reveal them, and put them into your hand. If you search your "
    "library this way, shuffle. If this spell was kicked, put those cards onto the battlefield instead of putting them into your "
    "hand": (
        "",
        [],
        [
            'Search(zones: [Library, Graveyard], what: [Subtype("Doctor")], max: N(5), reveal: true, slot: "it")',
            # A search finds all it can in a graveyard, but "up to" is up to the player. [CR 701.23b]
            f'Choose(from: [In(Graveyard), Among({IT})], min: N(0), max: N(5), slot: "one")',
            f'Note(what: Each([{cards(IT, "In(Library)")}, {ONE}]), slot: "it")',
            when(
                'Paid("Kicker")',
                [f"Move(what: {IT}, to: Battlefield)"],
                [f"Move(what: {IT}, to: Hand)"],
            ),
            "Shuffle()",
        ],
    ),
    "sacrifice X lands. For each land sacrificed this way, draw a card. You may play X additional lands this turn. Lands you control "
    "enter tapped this turn": (
        "",
        [],
        [
            f'Sacrifice(who: You, what: [{LAND}], count: {{X}}, slot: "gone")',
            f"Draw(who: You, count: Count({GONE}))",
            f"Rules(rules: [Replace(would: Enter(what: [{LAND}, ControlledBy(You)]), does: [Tapped])])",
            # Each of X times one more.
            'Remember(slot: "left", value: {X})',
            when(
                'Compare(Stored("left"), Ge, N(1))',
                [
                    "Process(does: [Rules(rules: [MoreLands(1)]), "
                    'Remember(slot: "left", value: Sum([Stored("left"), N(-1)]))], '
                    'again: Compare(Stored("left"), Ge, N(1)))'
                ],
            ),
        ],
    ),
    "any number of target players each mill that many cards. Then you may collect evidence 9. When you do, you may cast target nonland "
    "card from defending player's graveyard without paying its mana cost": (
        "Damage(source: [This]",
        ["(what: [Player], min: N(0), max: N(1000))"],
        [
            "Mill(who: Target(0), count: TriggeringAmount)",
            "MayPay(cost: [CollectEvidence(N(9))], then: [Reflexive(body: ("
            f"targets: [(what: [Not({LAND}), In(Graveyard), OwnedBy(TriggeringPlayer)])], "
            "effects: [CastFree(what: Target(0))]))])",
        ],
    ),
    "you may sacrifice a token or a land. If you do, you gain 3 life": (
        "AnyOf(",
        [],
        [
            f"MayPay(cost: [Sacrifice(what: [OneOf([Token, {LAND}])])], "
            "then: [GainLife(who: You, amount: N(3))])"
        ],
    ),
    "you may return ~ from your graveyard to the battlefield attached to a creature that shares a creature type with that creature": (
        "Moves(what: [Among(Host(This))]",
        [],
        [
            f'May(then: [Choose(from: [{CREATURE}, SharesCreatureType(Triggering)], slot: "one"), '
            f"Move(what: Now(This), to: Battlefield, attached: {ONE})])"
        ],
    ),
    "that player reveals the top card of their library. If that card is a land card, destroy that creature. Otherwise, it gets "
    "+3/+3 until end of turn": (
        "Step(step: Upkeep, whose: Controller(Host(This))",
        [],
        [
            f'Note(what: Top(of: {HERS}), slot: "it")',
            f"Reveal(what: {IT})",
            when(
                is_(IT, LAND),
                ["Destroy(Host(This))"],
                ["Lasting(what: Host(This), does: [Boost(power: N(3), toughness: N(3))])"],
            ),
        ],
    ),
    "exile another creature you control until ~ leaves the battlefield. When you do, distribute X +1/+1 counters among any number of "
    "target creatures, where X is the exiled creature's power": (
        ENTERS,
        [],
        [
            f'Choose(from: [{CREATURE}, Other, ControlledBy(You)], slot: "one")',
            f'Remember(slot: "power", value: Max([N(0), Power({ONE})]))',
            f"ExileUntilLeaves(what: {ONE})",
            when(
                f"Happened(when: Moves(what: [Among({ONE})], from: Battlefield, to: Exile))",
                [
                    f'Reflexive(x: Stored("power"), body: (targets: [(what: [{CREATURE}], min: N(0), max: X, '
                    'divide: X)], effects: [PutCounters(kind: "+1/+1", count: Divided, on: Target(0))]))'
                ],
            ),
        ],
    ),
    "exile up to one target legendary artifact card or legendary land card from a graveyard and put a discovery counter on it. You "
    "may play a card from exile with a discovery counter on it this turn": (
        ATTACKS,
        [
            f"(what: [Supertype(Legendary), OneOf([Type(Artifact), {LAND}]), In(Graveyard)], min: N(0))"
        ],
        [
            'Move(what: Target(0), to: Exile, slot: "it")',
            f'PutCounters(kind: "discovery", on: {IT})',
            'Note(what: All([In(Exile), HasCounter("discovery")]), slot: "all")',
            'Rules(rules: [MayPlay(what: Slot("all"), once: true)])',
        ],
    ),
    "target player exiles all cards from their hand face down. At the beginning of the end step of that player's next turn, that "
    "player returns those cards to their hand": (
        "",
        [PLAYER],
        [
            'Note(what: Target(0), slot: "who")',
            'Remember(slot: "turn", value: TurnsTaken(Target(0)))',
            f'Move(what: All([{THEIRS}]), to: Exile, face_down: (), slot: "it")',
            'Delayed(ability: (when: Step(step: End, whose: Slot("who")), '
            'provided: Compare(TurnsTaken(Slot("who")), Gt, Stored("turn")), '
            f"body: (effects: [Move(what: {IT}, to: Hand)])))",
        ],
    ),
    "create a Lander token. At the beginning of the end step on your next turn, sacrifice that token": (
        ENTERS,
        [],
        [
            'Create(token: Named(Lander), slot: "made")',
            'Remember(slot: "turn", value: TurnsTaken(You))',
            "Delayed(ability: (when: Step(step: End, whose: You), "
            'provided: Compare(TurnsTaken(You), Gt, Stored("turn")), '
            f"body: (effects: [Sacrifice(who: You, what: [Among({MADE})], count: N(1000))])))",
        ],
    ),
}


@rule(any_of(LEFT))
def left(t: Text, m: re.Match[str]) -> list[str]:
    return as_said(LEFT, t, m)


# ---- Whole lines ----

WORDS = {
    "flying": "Flying",
    "first strike": "FirstStrike",
    "double strike": "DoubleStrike",
    "deathtouch": "Deathtouch",
    "hexproof": "Hexproof",
    "haste": "Haste",
    "indestructible": "Indestructible",
    "lifelink": "Lifelink",
    "menace": "Menace",
    "reach": "Reach",
    "trample": "Trample",
    "vigilance": "Vigilance",
}
LEAVES = "Moves(what: [This], from: Battlefield)"
COPIED = 'Note(what: Slot("new"), slot: "made"), Link("made")'
IS_MADE = 'Among(Linked("made"))'


def triggered(when_: str, effects: list[str], targets: str = "", more_: str = "") -> str:
    aims = f"targets: [{targets}], " if targets else ""
    return f"Triggered(when: {when_}, {more_}body: ({aims}effects: [{', '.join(effects)}]))"


#: What must be said elsewhere on the card (or ""), and the abilities.
LINES: dict[str, tuple[str, list[str]]] = {
    "Whenever ~ attacks, you may return an instant or sorcery card exiled with ~ to its owner's hand.": (
        "Delve",
        [
            triggered(
                ATTACKS + ")",
                [
                    f'Choose(from: [In(Exile), Among(Now({DELVED})), {SPELL}], min: N(0), slot: "one")',
                    f"Move(what: {ONE}, to: Hand)",
                ],
            )
        ],
    ),
    "Whenever one or more creatures an opponent controls deal combat damage to you, that opponent gets a poison counter.": (
        "",
        [
            triggered(
                f"Damage(source: [{CREATURE}, ControlledBy(Opponents)], to: [Among(You)], combat_only: true)",
                ['PutCounters(kind: "poison", on: Controller(Triggering))'],
                more_="together: true, by_controller: true, ",
            )
        ],
    ),
    "When ~ leaves the battlefield, exile all Sand Warriors.": (
        "",
        [
            triggered(
                LEAVES,
                [
                    'Move(what: All([In(Battlefield), Subtype("Sand"), Subtype("Warrior")]), to: Exile)'
                ],
            )
        ],
    ),
    "Whenever one or more creatures you control deal combat damage to a player, if this card is in your graveyard, you may pay "
    "{2}{R}{R}{R}. If you do, you may cast it without paying its mana cost.": (
        "",
        [
            triggered(
                f"Damage(source: [{CREATURE}, ControlledBy(You)], to: [Player], combat_only: true)",
                ['MayPay(cost: [Mana("{2}{R}{R}{R}")], then: [CastFree(what: This)])'],
                more_="together: true, zone: Graveyard, ",
            )
        ],
    ),
    "If a creature spell you cast this turn was countered by a spell or ability an opponent controlled, you may pay {0} rather than "
    "pay this spell's mana cost.": (
        "",
        [
            'AlternativeCost(cost: [Mana("{0}")], only_if: Happened(when: '
            f"Countered(what: [Spell, {CREATURE}, WasCast(You)], by: Opponents)))"
        ],
    ),
    "As long as you control a Giant, you may cast this card from your graveyard by paying {U} rather than paying its mana cost. If "
    "you cast this card this way and it would be put into your graveyard, exile it instead.": (
        "",
        [
            'MayCastFrom(zones: [Graveyard], paying: [Mana("{U}")], name: "this way", '
            'only_if: Exists([In(Battlefield), Subtype("Giant"), ControlledBy(You)]))',
            BURIED_THEN.replace(", zone:", ', only_if: Paid("this way"), zone:'),
        ],
    ),
    "As ~ enters, you may put two cards your opponents own from exile into their owners' graveyards. If you do, ~ enters with four "
    "+1/+1 counters on it.": (
        "",
        [
            "Replace(would: Enter(), does: [First([MayPay("
            "cost: [PutInGraveyard(what: [In(Exile), OwnedBy(Opponents)], count: N(2))], "
            'then: [Change([Counters(kind: "+1/+1", count: N(4))])])])])'
        ],
    ),
    "{2}{U}, {T}: Target player draws a card, then exiles a card from their hand. If a creature card is exiled this way, that player "
    "creates a token that's a copy of that card.": (
        "exile all tokens created with",
        [
            'Activated(cost: [Mana("{2}{U}"), Tap], body: (targets: [(what: [Player])], effects: ['
            f'Draw(who: Target(0)), Choose(who: Target(0), from: [{THEIRS}], slot: "one"), '
            f'Move(what: {ONE}, to: Exile, slot: "gone"), '
            + when(
                is_(GONE, CREATURE),
                [
                    f'Create(who: Target(0), token: CopyOf(of: {GONE}), slot: "new")',
                    'Note(what: Each([Linked("made"), Slot("new")]), slot: "made")',
                    'Link("made")',
                ],
            )
            + "]))"
        ],
    ),
    "When ~ leaves the battlefield, exile all tokens created with it at the beginning of the next end step.": (
        "creates a token that's a copy of that card",
        [
            triggered(
                LEAVES,
                [
                    'Note(what: Now(Linked("made")), slot: "those")',
                    next_end(f"Move(what: {cards('Slot("those")', 'In(Battlefield)')}, to: Exile)"),
                ],
            )
        ],
    ),
    "When ~ enters, create a token that's a copy of target nontoken creature.": (
        "When the token leaves the battlefield, sacrifice",
        [
            triggered(
                ENTERS + ")",
                ['Create(token: CopyOf(of: Target(0)), slot: "new")', COPIED],
                f"(what: [{CREATURE}, Not(Token)])",
            )
        ],
    ),
    "When ~ leaves the battlefield, exile the token.": (
        "create a token that's a copy of target nontoken creature",
        [triggered(LEAVES, ['Move(what: Now(Linked("made")), to: Exile)'])],
    ),
    "When the token leaves the battlefield, sacrifice ~.": (
        "create a token that's a copy of target nontoken creature",
        [
            triggered(
                f"Moves(what: [{IS_MADE}], from: Battlefield)",
                ["Sacrifice(who: You, what: [This])"],
            )
        ],
    ),
    "When ~ enters, return target creature card from your graveyard to the battlefield.": (
        "exile the creature put onto the battlefield with",
        [
            triggered(
                ENTERS + ")",
                ['Move(what: Target(0), to: Battlefield, slot: "new")', COPIED],
                f"(what: [{CREATURE}, {YARD}])",
            )
        ],
    ),
    "When the creature put onto the battlefield with ~ dies, exile it and return ~ to its owner's hand.": (
        "return target creature card from your graveyard",
        [
            triggered(
                f"Moves(what: [{IS_MADE}], from: Battlefield, to: Graveyard)",
                ["Move(what: Now(Triggering), to: Exile)", "Move(what: This, to: Hand)"],
            )
        ],
    ),
    "When ~ leaves the battlefield, exile the creature put onto the battlefield with ~.": (
        "return target creature card from your graveyard",
        [triggered(LEAVES, ['Move(what: Now(Linked("made")), to: Exile)'])],
    ),
    "If a creature card with flying was exiled with ~'s delve ability, ~ has flying. The same is true for first strike, double "
    "strike, deathtouch, haste, hexproof, indestructible, lifelink, reach, trample, and vigilance.": (
        "",
        [
            f"Static(what: [This], does: [GainLike(words: [{', '.join(w for w in WORDS.values() if w != 'Menace')}], "
            f"from: All([In(Exile), Among(Now({DELVED})), {CREATURE}]))])"
        ],
    ),
    "This spell costs {1} less to cast for each card type among permanents you've sacrificed this turn.": (
        "",
        [
            'CostChange(of: This, by: Less(mana: "{1}"), times: '
            + one_for_each(
                [
                    f"Happened(when: Sacrifices(who: You, what: [Type({k})]))"
                    for k in PERMANENT_TYPES
                ]
            )
            + ")"
        ],
    ),
    "When you cast a Bolas planeswalker spell, exile this card from your graveyard. That planeswalker enters with an additional "
    "loyalty counter on it.": (
        "",
        [
            triggered(
                'Casts(who: You, what: [Subtype("Bolas"), Type(Planeswalker)])',
                [
                    "Move(what: This, to: Exile)",
                    "Rules(rules: [Replace(would: Enter(what: [Among(Triggering)]), "
                    'does: [Counters(kind: "loyalty")])], until: Forever)',
                ],
                more_="zone: Graveyard, ",
            )
        ],
    ),
    "Whenever a player attacks, if one or more players being attacked are poisoned, the attacking player draws a card.": (
        "",
        [
            triggered(
                "AttacksWith(who: Players)",
                [f"Draw(who: {HERS})"],
                more_="only_if: Exists([Type(Creature), Attacking, "
                'AttackingWhom(All([Player, CounterCount("poison", Ge, N(1))]))]), ',
            )
        ],
    ),
    "You may reveal this card from your opening hand. If you do, when each opponent casts their first spell of the game, counter that "
    "spell unless that player pays {1}.": (
        "",
        [
            'OpeningHand(effects: [Reveal(what: This), ForEach(what: Opponents, slot: "each", do: ['
            'Delayed(ability: (when: Casts(who: Slot("each")), body: (effects: ['
            f'MayPay(who: {HERS}, cost: [Mana("{{1}}")], or_else: [Counter(Triggering)])])))])])'
        ],
    ),
    "{2}{B}{B}: Exile this card and target creature unless that creature's controller pays {2}. Activate only if this card is in your "
    "graveyard.": (
        "",
        [
            f'Activated(cost: [Mana("{{2}}{{B}}{{B}}")], zone: Graveyard, body: (targets: [(what: [{CREATURE}])], '
            'effects: [MayPay(who: Controller(Target(0)), cost: [Mana("{2}")], '
            "or_else: [Move(what: Each([This, Target(0)]), to: Exile)])]))"
        ],
    ),
    "When ~ enters, create X 1/1 Sand Warrior creature tokens that are red, green, and white at the beginning of your next upkeep, "
    "where X is the number of lands you control at that time.": (
        "",
        [
            triggered(
                ENTERS + ")",
                [
                    "Delayed(ability: (when: Step(step: Upkeep, whose: You), body: (effects: ["
                    f"Create(count: Count(All([{LAND}, ControlledBy(You)])), "
                    f"token: {token(1, 1, 'Red, Green, White', 'Sand Warrior')})])))"
                ],
            )
        ],
    ),
    "As ~ enters, discard any number of creature cards. It enters with a flying counter on it if a card discarded this way has flying. "
    "The same is true for first strike, double strike, deathtouch, hexproof, haste, indestructible, lifelink, menace, reach, trample, "
    "and vigilance.": (
        "",
        [
            "Replace(would: Enter(), does: [First(["
            f'Choose(from: [{MINE}, {CREATURE}], min: N(0), max: N(1000), slot: "it"), '
            + ", ".join(
                when(
                    f"Compare(Count({cards(IT, f'Has({ron})')}), Ge, N(1))",
                    [f'Change([Counters(kind: "{word}")])'],
                )
                for word, ron in WORDS.items()
            )
            + f", Discard(who: You, these: {IT})])])"
        ],
    ),
    "Enchanted creature can't attack or block and has \"{7}: Hold for Ransom's controller sacrifices it and draws a card. Activate only as a "
    'sorcery."': (
        "",
        [
            f"Cant(what: Attack(what: [{HOST}]))",
            f"Cant(what: Block(what: [{HOST}]))",
            f'Static(what: [{HOST}], does: [Gain([Activated(cost: [Mana("{{7}}")], sorcery_speed: true, '
            'body: (effects: [Note(what: Controller(Giver), slot: "who"), '
            'Sacrifice(who: Slot("who"), what: [Among(Giver)]), Draw(who: Slot("who"))]))])])',
        ],
    ),
}


@line_rule("|".join(map(re.escape, LINES)))
def whole(p: Parser, m: re.Match[str]) -> list[str]:
    about, abilities = LINES[m[0]]
    if about not in p.about:
        raise Refused(m[0])
    return abilities


@line_rule(
    r"As long as ([^,.]+?) and this card is in your graveyard, it has flashback ((?:\{[^}]+\})+)\."
)
def flashback_while(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        f"Static(what: [This, In(Graveyard)], zone: Graveyard, only_if: {Text(p).condition(m[1])}, "
        f'does: [Gain([Named(word: Flashback, cost: [Mana("{m[2]}")])])])'
    ]


# ---- The spirits of lands ----


@line_rule(
    r"(\{2\}): Enchanted (?:Island|Swamp|Forest|Mountain|Plains) becomes an? (\d+)/(\d+) (white|blue|black|red|green) Spirit creature"
    r"( with flying)? until end of turn\. It's still a land\."
)
def genju(p: Parser, m: re.Match[str]) -> list[str]:
    word = ", Gain([Keyword(Flying)])" if m[5] else ""
    return [
        f'Activated(cost: [Mana("{m[1]}")], body: (effects: [Lasting(what: Host(This), does: ['
        'CardTypes(types: [Creature], keep: true), Subtypes(types: ["Spirit"], keep: true), '
        f"Colors(colors: [{m[4].title()}]), Base(power: N({m[2]}), toughness: N({m[3]})){word}])]))"
    ]


@line_rule(
    r"When enchanted (?:Island|Swamp|Forest|Mountain|Plains|land) is put into a graveyard, you may return ~ from your graveyard to your hand\."
)
def genju_returns(p: Parser, m: re.Match[str]) -> list[str]:
    """It has gone to the graveyard by then too, as nothing was enchanted any more. [CR 704.5m]"""
    return [
        triggered(
            f"Moves(what: [{HOST}], from: Battlefield, to: Graveyard)",
            [f"May(then: [Move(what: {cards('Now(This)', 'In(Graveyard)')}, to: Hand)])"],
        )
    ]


# ---- And a last dozen ----


@more("condition", r"this spell is the first spell you've cast this game")
def first_of_the_game(t: Text, m: re.Match[str]) -> str:
    """Others may be cast before it resolves. As it is cast, it doesn't count yet. [CR 601.2i]"""
    # Not above: the order in which the rules are loaded says which is tried first.
    from .statics_more import noted

    return noted(t, "came first", "Compare(SoFar(You, Casts), Eq, N(0))")


def host_becomes(size: tuple[int, int], color: str, *abilities: str) -> str:
    return (
        'Activated(cost: [Mana("{2}")], body: (effects: [Lasting(what: Host(This), does: ['
        'CardTypes(types: [Creature], keep: true), Subtypes(types: ["Spirit"], keep: true), '
        f"Colors(colors: [{color}]), Base(power: N({size[0]}), toughness: N({size[1]})), "
        f"Gain([{', '.join(abilities)}])])]))"
    )


CAVE = 'Subtype("Cave")'
WIZARDRY = f'Casts(who: You, what: [OneOf([{SPELL}, Subtype("Villain")])])'
CAVES = f"Count(All([{CAVE}, Other, ControlledBy(You)])), Count(All([{CAVE}, {YARD}]))"

MORE_LINES: dict[str, tuple[str, list[str]]] = {
    '{2}: Until end of turn, enchanted Swamp becomes a 2/2 black Spirit creature with "{B}: ~ gets +1/+1 until end of turn." '
    "It's still a land.": (
        "",
        [
            host_becomes(
                (2, 2),
                "Black",
                'Activated(cost: [Mana("{B}")], body: (effects: [Lasting(what: This, '
                "does: [Boost(power: N(1), toughness: N(1))])]))",
            )
        ],
    ),
    '{2}: Until end of turn, enchanted Plains becomes a 2/5 white Spirit creature with "Whenever ~ deals damage, its controller '
    "gains that much life.\" It's still a land.": (
        "",
        [
            host_becomes(
                (2, 5),
                "White",
                triggered(
                    "Damage(source: [This])",
                    ["GainLife(who: Controller(This), amount: TriggeringAmount)"],
                ),
            )
        ],
    ),
    "Whenever you cast your first instant, sorcery, or Villain spell each turn, exile it, then exile cards from the top of your "
    "library until you exile a nonland card. ~ deals damage to each opponent equal to the difference between that spell's mana value "
    "and that nonland card's mana value. You may cast that card without paying its mana cost.": (
        "",
        [
            triggered(
                WIZARDRY,
                [
                    'Remember(slot: "first", value: ManaValue(Triggering))',
                    "Move(what: Triggering, to: Exile)",
                    f'ExileUntil(until: [Not({LAND})], slot: "it", all: "all")',
                    when(
                        f"Compare(Count({IT}), Ge, N(1))",
                        [
                            f'Remember(slot: "second", value: ManaValue({IT}))',
                            "Damage(to: Opponents, amount: Max(["
                            'Sum([Stored("first"), Times(-1, Stored("second"))]), '
                            'Sum([Stored("second"), Times(-1, Stored("first"))])]))',
                            f"CastFree(what: {IT})",
                        ],
                    ),
                ],
                more_=f"provided: Compare(HowOften(when: {WIZARDRY}), Eq, N(1)), ",
            )
        ],
    ),
    "{2}: ~ becomes a 3/3 Elemental creature until end of turn. It's still a Cave land. Activate only if the number of other Caves "
    "you control plus the number of Cave cards in your graveyard is three or greater.": (
        "",
        [
            f'Activated(cost: [Mana("{{2}}")], only_if: Compare(Sum([{CAVES}]), Ge, N(3)), '
            "body: (effects: [Lasting(what: This, does: [CardTypes(types: [Creature], keep: true), "
            'Subtypes(types: ["Elemental"], keep: true), Base(power: N(3), toughness: N(3))])]))'
        ],
    ),
    "{2}{R}, Exile this card from your graveyard: Create a token that's a copy of this card. Sacrifice it at the beginning of the next "
    "end step. Activate only as a sorcery.": (
        "",
        [
            'Activated(cost: [Mana("{2}{R}"), Exile(what: [This])], zone: Graveyard, sorcery_speed: true, '
            'body: (effects: [Create(token: CopyOf(of: This), slot: "made"), '
            + next_end(f"Sacrifice(who: You, what: [Among({MADE})], count: N(1000))")
            + "]))"
        ],
    ),
    "Return ~ to its owner's hand: Target creature you cast this turn has base power and toughness 0/1 until your next upkeep. At the "
    "beginning of your next upkeep, put a +1/+1 counter on that creature.": (
        "",
        [
            f"Activated(cost: [Return(what: [This])], body: (targets: [(what: [{CREATURE}, WasCast(You), EnteredNow])], "
            "effects: [Lasting(what: Target(0), does: [Base(power: N(0), toughness: N(1))], "
            'until: NextStepOf(Upkeep, You)), Note(what: Target(0), slot: "it"), '
            "Delayed(ability: (when: Step(step: Upkeep, whose: You), "
            f'body: (effects: [PutCounters(kind: "+1/+1", on: {IT})])))]))'
        ],
    ),
    "At the beginning of each upkeep, if ~ is on the battlefield, each player creates a 2/2 black Zombie creature token with haste "
    "named Tombspawn for each creature card in their graveyard.": (
        "destroy all tokens created with",
        [
            triggered(
                "Step(step: Upkeep, whose: Players)",
                [
                    f'Create(who: Players, count: Count(All([{CREATURE}, In(Graveyard), OwnedBy(Slot("them"))])), token: '
                    + token(2, 2, "Black", "Zombie", "Keyword(Haste)").replace(
                        "New(", 'New(name: "Tombspawn", '
                    )
                    + ', slot: "made")',
                    'Link("made")',
                ],
                more_="only_if: Is(This, [In(Battlefield)]), ",
            )
        ],
    ),
    "At the beginning of each end step and when ~ leaves the battlefield, destroy all tokens created with ~. They can't be "
    "regenerated.": (
        "named Tombspawn",
        [
            triggered(
                f"AnyOf([Step(step: End, whose: Players), {LEAVES}])",
                ['DestroyForGood(Those(Now(Linked("made")), [In(Battlefield)]))'],
            )
        ],
    ),
    "When enchanted creature dies, you may put a creature card you own with lesser mana value from your hand or from the command zone "
    "onto the battlefield. If you do, return this card to the battlefield attached to that creature at the beginning of the next end "
    "step.": (
        "",
        [
            triggered(
                f"Moves(what: [{HOST}], from: Battlefield, to: Graveyard)",
                [
                    f"Choose(from: [{CREATURE}, OneOf([In(Hand), In(Command)]), OwnedBy(You), "
                    'ManaValue(Lt, ManaValue(Triggering))], min: N(0), slot: "one")',
                    f'Move(what: {ONE}, to: Battlefield, slot: "made")',
                    'Note(what: Now(This), slot: "card")',
                    when(
                        f"Compare(Count({MADE}), Ge, N(1))",
                        [next_end(f'Move(what: Slot("card"), to: Battlefield, attached: {MADE})')],
                    ),
                ],
            )
        ],
    ),
    "When ~ enters, exile target creature an opponent controls.": (
        "put each card exiled with",
        [
            triggered(
                ENTERS + ")",
                ['Move(what: Target(0), to: Exile, slot: "new")', COPIED],
                f"(what: [{CREATURE}, ControlledBy(Opponents)])",
            )
        ],
    ),
    "When ~ leaves the battlefield, put each card exiled with it into its owner's hand.": (
        "As an additional cost to cast this spell, exile a creature you control",
        [
            triggered(
                LEAVES,
                ['Move(what: Each([Now(PaidWith("paid")), Now(Linked("made"))]), to: Hand)'],
            )
        ],
    ),
    "Whenever ~ attacks, if a card is exiled with it, it gets +X/+X until end of turn, where X is the power of the exiled card.": (
        "you may exile a creature card from your graveyard",
        [
            triggered(
                ATTACKS + ")",
                [
                    'Remember(slot: "x", value: Power(Now(PaidWith("paid"))))',
                    'Lasting(what: This, does: [Boost(power: Stored("x"), toughness: Stored("x"))])',
                ],
                more_='only_if: AllOf([Paid("extra"), Exists([In(Exile), Among(Now(PaidWith("paid")))])]), ',
            )
        ],
    ),
}


@line_rule("|".join(map(re.escape, MORE_LINES)))
def another_whole(p: Parser, m: re.Match[str]) -> list[str]:
    about, abilities = MORE_LINES[m[0]]
    if about not in p.about:
        raise Refused(m[0])
    return abilities


def paid_is_known(p: Parser, found: list[str]) -> list[str]:
    """What was exiled as a cost, for an ability that asks for it as `PaidWith("paid")`."""
    if 'PaidWith("paid")' not in str(found):
        return found
    cost = re.compile(
        r"^((?:AdditionalCost\(|OptionalCost\(name: \"extra\", cost: )\[Exile\(what: \[.+\])(\)\]\))$"
    )
    out = [cost.sub(r'\1, slot: "paid"\2', a) for a in found]
    if out == found and 'slot: "paid"' not in str(found):
        raise Refused("what was exiled as a cost")
    return out


TOGETHER.append(paid_is_known)
