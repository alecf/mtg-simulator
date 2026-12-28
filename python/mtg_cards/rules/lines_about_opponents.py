"""A sixth part of the whole lines that only one card has each."""

from __future__ import annotations

import re

from ..parse import Parser, line_rule
from .lines_combat_and_counters import CREATURE, activated, lasting, put, spell
from .single_returned_from_graveyards import triggered

#: Subtypes that a creature can have besides creature types. [CR 205.3g, 205.3h, 205.3i, 205.3j, 205.3q]
OTHER_KINDS = re.findall(
    r"[\w'-]+",
    # Artifact types.
    "Attraction, Blood, Bobblehead, Book, Clue, Communicator, Contraption, Equipment, Food, Fortification, Gold, "
    "Heartwood, Incubator, Infinity, Junk, Lander, Map, Mutagen, Powerstone, Spacecraft, Stone, Treasure, Vehicle, Vibranium, "
    # Enchantment types.
    "Aura, Background, Cartouche, Case, Class, Curse, Plan, Role, Room, Rune, Saga, Shard, Shrine, "
    # Land types.
    "Cave, Desert, Forest, Gate, Island, Lair, Locus, Mine, Mountain, Plains, Planet, Power-Plant, Sphere, Swamp, Tower, "
    "Town, Urza's, "
    # Planeswalker types.
    "Ajani, Aminatou, Angrath, Arlinn, Arzakon, Ashiok, Bahamut, Basri, Bolas, Calix, Chandra, Comet, Dack, Dakkon, Daretti, "
    "Davriel, Dellian, Dihada, Domri, Dovin, Dyfed, Ellywick, Elminster, Elspeth, Estrid, Feroz, Freyalise, Garruk, Gideon, "
    "Greensleeves, Grist, Guff, Huatli, Jace, Jared, Jaya, Jeska, Kaito, Karn, Kasmina, Kaya, Kiora, Koth, Liliana, Lolth, "
    "Lukka, Minsc, Mordenkainen, Nahiri, Narset, Niko, Nissa, Nixilis, Oko, Quintorius, Ral, Rowan, Saheeli, Samut, Sarkhan, "
    "Serra, Sifa, Sivitri, Sorin, Szat, Tamiyo, Tasha, Teferi, Teyo, Tezzeret, Thomil, Tibalt, Tyvar, Ugin, Urza, Venser, "
    "Vivien, Vraska, Vronos, Will, Windgrace, Worzel, Wrenn, Xenagos, Yanggu, Yanling, Zariel, "
    # The battle type.
    "Siege",
)
SUPERTYPES = ["Basic", "Legendary", "Ongoing", "Snow", "World"]


def has(what: str) -> str:
    """One if the target has this, and nothing otherwise."""
    return f"Count(All([Among(Target(0)), {what}]))"


ALL_ITS_TYPES = "Sum([{}])".format(
    ", ".join(
        [
            "TypesAmong(Target(0))",
            "CreatureTypesAmong(Target(0))",
            *(has(f"Supertype({s})") for s in SUPERTYPES),
            *(has(f'Subtype("{k}")') for k in OTHER_KINDS),
        ]
    )
)
PIRATES = (
    'Damage(source: [Subtype("Pirate")], to: [Among(Controller(Slot("candidate")))], combat: true)'
)

LINES: dict[str, list[str]] = {
    # Embiggen
    "Until end of turn, target non-Brushwagg creature gets +1/+1 for each supertype, card type, and subtype it has.": [
        spell(
            [lasting("Target(0)", f"Boost(power: {ALL_ITS_TYPES}, toughness: {ALL_ITS_TYPES})")],
            f'(what: [{CREATURE}, Not(Subtype("Brushwagg"))])',
        )
    ],
    # Thromok the Insatiable
    "Devour X, where X is the number of creatures devoured this way": [
        'Named(word: Devour, n: Count(Linked("devoured")))'
    ],
    # Admiral Beckett Brass
    "At the beginning of your end step, gain control of target nonland permanent controlled by a player who was dealt combat "
    "damage by three or more Pirates this turn.": [
        triggered(
            "Step(step: End, whose: You)",
            [lasting("Target(0)", "Control(You)", until="Forever")],
            f"(what: [Not(Type(Land)), Where(Compare(HowMany(when: {PIRATES}), Ge, N(3)))])",
        )
    ],
    # Prophecy
    "Reveal the top card of target opponent's library. If it's a land, you gain 1 life. Then that player shuffles.": [
        spell(
            [
                'Note(what: Top(of: Target(0)), slot: "it")',
                'Reveal(what: Slot("it"))',
                'If(cond: Is(Slot("it"), [Type(Land)]), then: [GainLife(who: You, amount: N(1))])',
                "Shuffle(who: Target(0))",
            ],
            "(what: [Opponent])",
        )
    ],
    # Vazi, Keen Negotiator
    "{T}: Target opponent creates X Treasure tokens, where X is the number of Treasure tokens you created this turn.": [
        activated(
            "Tap",
            [
                "Create(who: Target(0), count: HowOften(when: Moves("
                'what: [Token, Subtype("Treasure"), ControlledBy(You)], to: Battlefield)), token: Named(Treasure))'
            ],
            "(what: [Opponent])",
        )
    ],
    "Whenever an opponent casts a spell or activates an ability, if mana from a Treasure was spent to cast it or activate it, put "
    "a +1/+1 counter on target creature, then draw a card.": [
        triggered(
            "AnyOf([Casts(who: Opponents), Activates(who: Opponents, mana: true)])",
            [put("+1/+1", "Target(0)"), "Draw(who: You)"],
            f"(what: [{CREATURE}])",
            'only_if: Compare(SpentFrom(of: Triggering, from: [Subtype("Treasure")]), Ge, N(1)), ',
        )
    ],
}


@line_rule("|".join(map(re.escape, LINES)))
def whole(p: Parser, m: re.Match[str]) -> list[str]:
    if re.search(r"\bX\b", m[0]):
        p.x_said = True
    return LINES[m[0]]
