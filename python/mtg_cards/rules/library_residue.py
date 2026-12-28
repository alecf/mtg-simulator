"""Cards between zones: the last ones that say what no other does."""

from __future__ import annotations

import re

from ..parse import Parser, Text, line_rule, more, rule
from .choices_lone import Table, any_of, as_said, when
from .library import first_rule
from .library_extra import HERS, IMPRINTED, SPELL
from .library_left import forget
from .library_unique import (
    ALL,
    CREATURE,
    IT,
    LAND,
    ONE,
    YARD,
    cards,
    is_,
)

DIES = "Moves(what: [This], from: Battlefield, to: Graveyard"


def cast_before(name: str) -> str:
    return f'Happened(when: Casts(who: You, what: [Named("{name}")]))'


RESIDUE: Table = {
    # ---- Out of exile and graveyards ----
    "you may play one of them without paying its mana cost": (
        "Damage(",
        [],
        [f"CastFree(what: {cards(IMPRINTED, 'In(Exile)')}, play: true)"],
    ),
    "until end of turn, you may cast a creature spell from among cards exiled with ~": (
        "",
        [],
        [
            f"Rules(rules: [MayPlay(what: {cards(IMPRINTED, 'In(Exile)', CREATURE, f'Not({LAND})')}, once: true)])"
        ],
    ),
    "until end of turn, you may cast a creature spell from among cards exiled with ~ without paying its mana cost": (
        "",
        [],
        [
            f"Rules(rules: [MayPlay(what: {cards(IMPRINTED, 'In(Exile)', CREATURE, f'Not({LAND})')}, once: true, paying: Some([]))])"
        ],
    ),
    "exile it and choose target creature an opponent controls. When that creature leaves the battlefield, return this card from exile "
    "to the battlefield under its owner's control": (
        DIES,
        [f"(what: [{CREATURE}, ControlledBy(Opponents)])"],
        [
            'Move(what: Now(This), to: Exile, slot: "it")',
            'Note(what: Target(0), slot: "one")',
            f"Delayed(ability: (when: Moves(what: [Among({ONE})], from: Battlefield), body: (effects: "
            f"[Move(what: {cards(IT, 'In(Exile)')}, to: Battlefield, under: Owner)])))",
        ],
    ),
    "return X target cards with different mana values from your graveyard to your hand. If eight or more cards were returned to your "
    "hand this way, your life total becomes equal to your starting life total. Exile ~": (
        "",
        [f"(what: [{YARD}], min: {{X}}, max: {{X}}, together: [Different(ManaValue)])"],
        [
            'Move(what: Target(0), to: Hand, slot: "it")',
            when(
                f"Compare(Count({cards(IT, 'In(Hand)')}), Ge, N(8))",
                ["SetLife(who: You, to: StartingLife)"],
            ),
            "Move(what: This, to: Exile)",
        ],
    ),
    "put the cards exiled with it into their owner's hand": (
        DIES,
        [],
        [f"Move(what: {cards(IMPRINTED, 'In(Exile)')}, to: Hand)"],
    ),
    "if there are two or more instant and/or sorcery cards in your graveyard, you may copy the spell countered this way. You may choose "
    "new targets for the copy": (
        "also",
        [],
        [
            when(
                f"AllOf([Compare(Count(All([{YARD}, {SPELL}])), Ge, N(2)), "
                "Not(Exists([In(Stack), Among(Target(0))]))])",
                ["May(then: [Copy(what: Target(0), new_targets: true)])"],
            )
        ],
    ),
    "exile them from your graveyard": (
        "Discards(",
        [],
        ["Move(what: Those(Now(Triggering), [In(Graveyard)]), to: Exile)"],
    ),
    "put each card exiled with ~ into its owner's graveyard, then create a 2/2 colorless Robot artifact creature token for each card "
    "put into a graveyard this way. Sacrifice ~": (
        "",
        [],
        [
            f'Move(what: {cards(IMPRINTED, "In(Exile)")}, to: Graveyard, slot: "it")',
            f"Create(count: Count({cards(IT, 'In(Graveyard)')}), token: New(colors: [], types: [Artifact, Creature], "
            'subtypes: ["Robot"], power: N(2), toughness: N(2)))',
            "Sacrifice(who: You, what: [This])",
        ],
    ),
    "return ~ from your graveyard to the battlefield with a finality counter on ~. Then you may attach an Equipment you "
    "control to ~": (
        "",
        [],
        [
            'Move(what: This, to: Battlefield, counters: [("finality", N(1))], slot: "it")',
            'Choose(from: [Subtype("Equipment"), ControlledBy(You)], min: N(0), slot: "one")',
            f"Attach(what: {ONE}, to: {IT})",
        ],
    ),
    "that player exiles a card at random from their hand. The player may play that card this turn. At the beginning of the next end "
    "step, if the player hasn't played the card, they put it into their graveyard": (
        "Step(",
        [],
        [
            f'Choose(random: true, from: [In(Hand), OwnedBy({HERS})], slot: "one")',
            f'Move(what: {ONE}, to: Exile, slot: "it")',
            f"Rules(rules: [MayPlay(what: {IT}, by_owner: true)])",
            "Delayed(ability: (when: Step(step: End, whose: Players), body: "
            f"(effects: [Move(what: {cards(IT, 'In(Exile)')}, to: Graveyard)])))",
        ],
    ),
    "turn all cards exiled with ~ face up. Counter all spells with those names": (
        "",
        [],
        [
            f'Move(what: {cards(IMPRINTED, "In(Exile)")}, to: Exile, slot: "it")',
            f'ForEach(what: {IT}, slot: "one", do: [Counter(All([In(Stack), Spell, NameOf({ONE})]))])',
        ],
    ),
    "exile five target cards from an opponent's graveyard. Return ~ from your graveyard to your hand": (
        "",
        [
            "(what: [In(Graveyard), OwnedBy(Opponents)], min: N(5), max: N(5), together: [SamePlayer])"
        ],
        ["Move(what: Target(0), to: Exile)", "Move(what: This, to: Hand)"],
    ),
    "for each opponent, you may cast up to one target instant or sorcery card from that player's graveyard without paying its mana cost. "
    "If a spell cast this way would be put into a graveyard, exile it instead": (
        "Moves(what: [This], to: Battlefield",
        [
            f"(what: [In(Graveyard), {SPELL}, OwnedBy(Opponents)], min: N(0), max: N(1), each: Opponents)"
        ],
        [
            'CastFree(what: Target(0), any_number: true, slot: "it")',
            f"Rules(rules: [Replace(would: Move(what: [Among(Now({IT}))], from: Stack, to: Graveyard), "
            "does: [To(zone: Exile)])])",
        ],
    ),
    "return target card from your graveyard to your hand. Put up to one other target card from your graveyard on top of your library. "
    "Exile ~. If at least three green mana was spent to cast this spell, instead return those cards to your hand and exile ~": (
        "",
        [f"(what: [{YARD}])", f"(what: [{YARD}, Not(Among(Target(0)))], min: N(0))"],
        [
            when(
                "Compare(ManaSpent(Green), Ge, N(3))",
                ["Move(what: Each([Target(0), Target(1)]), to: Hand)"],
                ["Move(what: Target(0), to: Hand)", "Move(what: Target(1), to: Library)"],
            ),
            "Move(what: This, to: Exile)",
        ],
    ),
    # ---- Libraries ----
    "if you've cast a spell named Peer Through Depths and a spell named Reach Through Mists this turn, you may search your library for "
    "a card named The Unspeakable, put it onto the battlefield, then shuffle": (
        "also",
        [],
        [
            when(
                f"AllOf([{cast_before('Peer Through Depths')}, {cast_before('Reach Through Mists')}])",
                [
                    'May(then: [Search(what: [Named("The Unspeakable")], slot: "found"), '
                    'Move(what: Slot("found"), to: Battlefield), Shuffle()])'
                ],
            )
        ],
    ),
    "destroy all artifacts and enchantments. For each player who controlled a permanent destroyed this way, search your library for a "
    "basic land card or a Desert card. Put those cards onto the battlefield tapped, then shuffle": (
        "Moves(what: [This], to: Battlefield",
        [],
        [
            "Destroy(All([In(Battlefield), OneOf([Type(Artifact), Type(Enchantment)])]))",
            'ThisWay("all")',
            f'Search(what: [OneOf([AllOf([{LAND}, Supertype(Basic)]), Subtype("Desert")])], '
            f'max: Count(Controller({ALL})), slot: "it")',
            f"Move(what: {IT}, to: Battlefield, tapped: true)",
            "Shuffle()",
        ],
    ),
    # ---- Others ----
    "until end of turn, ~ becomes the color of your choice and gains hexproof from that color": (
        "",
        [],
        [
            'ChooseWord(from: Any(Color), slot: "color")',
            'Lasting(what: This, does: [ChosenColor(slot: "color"), Gain([Named(word: Hexproof, what: [Chosen("color")])])])',
        ],
    ),
    "you may return another creature you control to its owner's hand, then put a number of +1/+1 counters equal to that creature's power "
    "on ~": (
        "Step(",
        [],
        [
            f'Choose(from: [{CREATURE}, ControlledBy(You), Other], min: N(0), slot: "one")',
            when(
                f"Compare(Count({ONE}), Ge, N(1))",
                [
                    f"Move(what: {ONE}, to: Hand)",
                    f'PutCounters(kind: "+1/+1", count: Power({ONE}), on: This)',
                ],
            ),
        ],
    ),
    "until end of turn, if a nontoken creature would enter and it wasn't cast, exile it instead": (
        "",
        [],
        [
            f"Rules(rules: [Replace(would: Enter(what: [{CREATURE}, Not(Token)], cast: Some(false)), "
            "does: [To(zone: Exile)])])"
        ],
    ),
}


@rule(any_of(RESIDUE))
def residue(t: Text, m: re.Match[str]) -> list[str]:
    return as_said(RESIDUE, t, m)


@more("cost", r"Discard two nonland cards with the same name")
def a_pair(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    return [f"Discard(what: [Not({LAND})], count: N(2), together: [SameName])"], "Battlefield"


@first_rule(
    r"return up to (\w+) target creature cards of the creature type of your choice from your graveyard to your hand"
)
def all_of_a_type(t: Text, m: re.Match[str]) -> list[str]:
    """The type is chosen first, so they have one in common."""
    t.targets.append(
        f"(what: [{CREATURE}, {YARD}], min: N(0), max: {t.amount(m[1])}, together: [ShareCreatureType])"
    )
    t.players.append(False)
    forget(t)
    return [f"Move(what: Target({len(t.targets) - 1}), to: Hand)"]


# ---- Whole lines ----


@line_rule(
    r"As ~ enters, each opponent reveals their hand\. You choose the name of a nonland card revealed this way\."
)
def names_one(p: Parser, m: re.Match[str]) -> list[str]:
    these = f"All([In(Hand), OwnedBy(Opponents), Not({LAND})])"
    return [
        "Replace(would: Enter(), does: [First([Reveal(what: All([In(Hand), OwnedBy(Opponents)])), "
        f'ChooseWord(from: CardNames([NameOf({these})]), slot: "name"), Link("name")])])'
    ]


@line_rule(
    r"If damage would be dealt to you, exile that many cards from your graveyard instead\. If you can't, you lose the game\."
)
def dead_already(p: Parser, m: re.Match[str]) -> list[str]:
    enough = "Compare(CardsIn(Graveyard, You), Ge, TriggeringAmount)"
    there = f'Choose(from: [{YARD}], min: TriggeringAmount, max: TriggeringAmount, slot: "one")'
    return [
        f"Replace(would: Damage(to: [Among(You)], whole: true), does: [Do([If(cond: {enough}, "
        f"then: [{there}, Move(what: {ONE}, to: Exile)], or_else: [LoseGame(You)])])])"
    ]


@line_rule(
    r"If a player would draw a card, instead they draw a card and reveal it\. If it's a creature card, that player discards it unless they pay (\d+) life\."
)
def shown_as_drawn(p: Parser, m: re.Match[str]) -> list[str]:
    pay = f"MayPay(who: {HERS}, cost: [Life(N({m[1]}))], or_else: [Discard(who: {HERS}, these: {IT})])"
    return [
        f'Replace(would: Draw(who: Players), does: [Do([Draw(who: {HERS}, slot: "it"), Reveal(what: {IT}), '
        f"{when(is_(IT, CREATURE), [pay])}])])"
    ]


@line_rule(
    r"At the beginning of your end step, if you gained life this turn, you may cast ~ from your graveyard\."
)
def grown_back(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        "Triggered(when: Step(step: End, whose: You), zone: Graveyard, "
        "only_if: Happened(when: GainsLife(who: You)), body: (effects: [CastPaying(what: This)]))"
    ]


@line_rule(
    r"As long as ~ is in your graveyard, each (\w+) creature you control enters with an additional \+1/\+1 counter on it\."
)
def from_the_grave(p: Parser, m: re.Match[str]) -> list[str]:
    these = f'[{CREATURE}, Subtype("{m[1]}"), ControlledBy(You)]'
    return [
        f'Replace(would: Enter(what: {these}), zone: Graveyard, does: [Counters(kind: "+1/+1")])'
    ]


@line_rule(
    r"At the beginning of your upkeep, if this card is exiled with an? (\w+) counter on it, remove an? \1 counter from it\. "
    r"(Then if this card has no egg counters on it, return it to the battlefield|If there are no more \1 counters on it, put it into your graveyard and each "
    r"player returns all creature cards from their graveyard to the battlefield)\."
)
def hatches(p: Parser, m: re.Match[str]) -> list[str]:
    kind = m[1]
    then = (
        ["Move(what: This, to: Battlefield)"]
        if m[2].startswith("Then")
        else [
            "Move(what: This, to: Graveyard)",
            f"Move(what: All([In(Graveyard), {CREATURE}]), to: Battlefield, under: Owner)",
        ]
    )
    none = f'Compare(Counters("{kind}", This), Eq, N(0))'
    return [
        "Triggered(when: Step(step: Upkeep, whose: You), zone: Exile, "
        f'only_if: Compare(Counters("{kind}", This), Ge, N(1)), '
        f'body: (effects: [RemoveCounters(kind: "{kind}", count: Some(N(1)), from: This), {when(none, then)}]))'
    ]


@line_rule(r"If ~ would die, instead exile it with three egg counters on it\.")
def back_in_the_egg(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        "Replace(would: Move(what: [This], from: Battlefield, to: Graveyard), "
        'does: [To(zone: Exile), Also([PutCounters(kind: "egg", count: N(3), on: Now(Triggering))])])'
    ]
