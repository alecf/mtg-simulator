"""Tokens that know which card was exiled for them, or have its abilities, and other lines that only
one card has."""

import re

from mtg_cards.parse import Parser, Refused, Text, line_rule, more

from .library_leftovers import triggered
from .tail_single import CREATURE, MINE, activated, lasting, mana, put, spell

#: The card itself, in exile: the token's ability doesn't find it anywhere else. [CR 400.7]
KNOWN = 'Note(what: Those(Now(Slot("paid")), [In(Exile)]), slot: "known")'
ITSELF = 'Exile(what: [In(Graveyard), Among(Now(Triggering))], slot: "paid")'


def one_named(name: str, slot: str) -> str:
    return f'Exile(what: [Type(Artifact), {MINE}, Named("{name}")], slot: "{slot}")'


LINES: dict[str, list[str]] = {
    "Whenever another nontoken creature you control dies, exile it. If you do, create a token that's a copy of that creature, except it's "
    'a Spirit in addition to its other types and it has "When this token leaves the battlefield, return the exiled card to its '
    "owner's graveyard.\"": [
        triggered(
            f"Moves(what: [{CREATURE}, Not(Token), {MINE}, Other], from: Battlefield, to: Graveyard)",
            [
                f"MayPay(must: true, cost: [{ITSELF}], then: [{KNOWN}, "
                'Create(token: CopyOf(of: Triggering, except: [Is([Subtypes(types: ["Spirit"], keep: true), Gain(['
                + triggered(
                    "Moves(what: [This], from: Battlefield)",
                    ['Move(what: Linked("known"), to: Graveyard)'],
                )
                + '])])]), remembers: ["known"])])'
            ],
        )
    ],
    "Whenever another nontoken Vampire you control dies, you may pay {1} and exile it. If you do, create a 1/1 black Bat creature token "
    'with flying. It gains "When this token deals combat damage to a player, sacrifice it and return the exiled card to the '
    'battlefield tapped."': [
        triggered(
            f'Moves(what: [Subtype("Vampire"), Not(Token), {MINE}, Other], from: Battlefield, to: Graveyard)',
            [
                f"MayPay(cost: [{mana('{1}')}, {ITSELF}], then: [{KNOWN}, "
                'Create(token: New(colors: [Black], types: [Creature], subtypes: ["Bat"], power: N(1), '
                'toughness: N(1), abilities: [Keyword(Flying)]), slot: "bat"), '
                + lasting(
                    'Slot("bat")',
                    "Gain(["
                    + triggered(
                        "Damage(source: [This], to: [Player], combat_only: true)",
                        [
                            "Sacrifice(who: You, what: [This])",
                            'Move(what: Linked("known"), to: Battlefield, tapped: true)',
                        ],
                    )
                    + "])",
                    until='Forever, remembers: ["known"]',
                )
                + "])"
            ],
        )
    ],
    "{T}, Exile ~ and artifacts you control named Eye of Vecna and Hand of Vecna: Create Vecna, a legendary 8/8 black Zombie God creature "
    "token with indestructible and all triggered abilities of the exiled cards.": [
        activated(
            f"Tap, Exile(what: [This]), {one_named('Eye of Vecna', 'eye')}, {one_named('Hand of Vecna', 'hand')}",
            [
                'Create(token: New(name: "Vecna", colors: [Black], supertypes: [Legendary], types: [Creature], '
                'subtypes: ["Zombie", "God"], power: N(8), toughness: N(8), abilities: [Keyword(Indestructible)], '
                'triggered_of: Those(Each([Now(This), Now(PaidWith("eye")), Now(PaidWith("hand"))]), [In(Exile)])))'
            ],
        )
    ],
    "Search your library for a creature card with mana value X or less, reveal it, put it into your hand, then shuffle. If this spell's "
    "additional cost was paid and the revealed card is the chosen type, put that card onto the battlefield instead of putting it into your "
    "hand.": [
        spell(
            [
                f'Search(what: [{CREATURE}, ManaValue(Le, X)], reveal: true, slot: "it")',
                'If(cond: AllOf([Paid("extra"), Is(Slot("it"), [Chosen("type")])]), '
                'then: [Move(what: Slot("it"), to: Battlefield)], '
                'or_else: [Move(what: Slot("it"), to: Hand)])',
                "Shuffle()",
            ]
        )
    ],
    "Return target permanent card from your graveyard to the battlefield, then distribute four +1/+1 counters among any number of "
    "creatures and/or Vehicles target player controls.": [
        spell(
            [
                "Move(what: Target(0), to: Battlefield)",
                f'Choose(from: [OneOf([{CREATURE}, Subtype("Vehicle")]), ControlledBy(Target(1))], '
                'min: N(0), max: N(4), slot: "some")',
                'Divide(total: N(4), among: Slot("some"), slot: "some")',
                'PutCounters(kind: "+1/+1", on: Slot("some"), count: AmountFor("some", Slot("them")))',
            ],
            "(what: [Not(OneOf([Type(Instant), Type(Sorcery)])), In(Graveyard), OwnedBy(You)]), (what: [Player])",
        )
    ],
    # With what the next line says of it.
    "Target spell's controller exiles it with X delay counters on it.": [
        spell(
            [
                'Note(what: Controller(Target(0)), slot: "they")',
                'Note(what: Target(0), slot: "spell")',
                'Move(what: Target(0), to: Exile, slot: "card")',
                put("delay", 'Those(Now(Slot("card")), [In(Exile)])', "X"),
                "Delayed(always: true, ability: ("
                'when: Step(step: Upkeep, whose: Slot("they")), only_if: Exists([In(Exile), Among(Slot("card"))]), body: (effects: ['
                'RemoveCounters(kind: "delay", count: N(1), from: Slot("card")), '
                'If(cond: Is(Slot("card"), [Not(HasCounter("delay"))]), then: [Move(what: Slot("card"), to: Stack, '
                'as_spell: Slot("spell"), under: Player(Slot("they")))])])))',
            ],
            "(what: [In(Stack), Not(Ability)])",
        )
    ],
}


@line_rule("|".join(map(re.escape, LINES)))
def whole(p: Parser, m: re.Match[str]) -> list[str]:
    if "value X" in m[0] or "with X" in m[0]:
        p.x_said = True
    return LINES[m[0]]


@line_rule(
    r"At the beginning of each of that player's upkeeps, if that card is exiled, remove a delay counter from it\. If the card has no "
    r"delay counters on it, the player puts it onto the stack as a copy of the original spell\."
)
def until_then(p: Parser, m: re.Match[str]) -> list[str]:
    if "exiles it with X delay counters on it." not in p.about:
        raise Refused(m[0])
    return []


@line_rule(r"X can't be 0\.")
def some_x(p: Parser, m: re.Match[str]) -> list[str]:
    return ["AdditionalCost([XIs(Ge, N(1))])"]


@more("cost", r"Choose a creature type and behold two creatures of that type")
def behold_alike(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    """The type is chosen once they are: nobody can do anything in between. [CR 601.2h, 701.4a]"""
    return [
        f'Behold(what: [{CREATURE}], count: N(2), together: [ShareCreatureType], slot: "beheld")',
        'ChooseSharedType(of: "beheld", slot: "type")',
    ], "Battlefield"
