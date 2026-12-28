"""Keywords of permanents from Oracle text (mtg_cards), and what they do in play.

What is expected was written from the text of the cards, not from their definitions.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from mtg_cards import Parser, Refused
from mtg_playtest import script
from mtg_sim import _native

SUBTYPES = [
    "Aura", "Bear", "Cleric", "Elemental", "Elf", "Equipment", "Food", "Fortification", "Giant",
    "Goblin", "God", "Human", "Knight", "Rat", "Shaman", "Soldier", "Spirit", "Swamp", "Vampire",
    "Vehicle", "Warrior", "Wizard", "Wolf", "Zombie",
]  # fmt: skip
PARSER = Parser(SUBTYPES)


def card(text: str, types: str = "Creature — Bear", **more: str) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}{G}", "type_line": types}
    if "Creature" in types:
        c |= {"power": "2", "toughness": "2"}
    return c | {"oracle_text": text} | more


def abilities(c: dict[str, Any]) -> Any:
    return json.loads(_native.read_cards(f"[{PARSER.card(c)}]"))[0]["abilities"]


def written(ron: str) -> Any:
    text = f'[(name: "Test Card", types: [Creature], power: 2, toughness: 2, abilities: [{ron}])]'
    return json.loads(_native.read_cards(text))[0]["abilities"]


CHOSEN = (
    'effects: [ChooseWord(from: Any(Color), slot: "color"), Lasting(what: Target(0),'
    ' does: [Gain([Named(word: Protection, what: [Chosen("color")])])])]'
)
PLAY = 'CastFree(what: Linked("exiled"), play: true)'
BLESSED = "Is(You, [Designated(CitysBlessing)])"


@pytest.mark.parametrize(
    ("text", "ron"),
    [
        ("Partner", "Keyword(Partner)"),
        ("Partner—Friends forever", "Keyword(FriendsForever)"),
        ("Partner—Survivors", "Keyword(Survivors)"),
        ("Partner—Character select", "Keyword(CharacterSelect)"),
        ("Partner—Father & son", "Keyword(FatherAndSon)"),
        ("Choose a Background", "Keyword(ChooseABackground)"),
        ("Doctor's companion", "Keyword(DoctorsCompanion)"),
        (
            "Partner with Trynn, Champion of Freedom (Reminder.)",
            'Named(word: PartnerWith, what: [Named("Trynn, Champion of Freedom")])',
        ),
        (
            "Companion — Your starting deck contains only cards with even mana values.",
            "Companion(each: [], is: [EvenManaValue])",
        ),
        (
            "Companion — Your starting deck contains only cards with mana value 3 or greater"
            " and land cards.",
            "Companion(each: [Not(Type(Land))], is: [ManaValue(Ge, N(3))])",
        ),
        (
            "Companion — Each nonland card in your starting deck shares a card type.",
            "Companion(each: [Not(Type(Land))], together: [ShareCardType])",
        ),
        (
            "Companion — Each nonland card in your starting deck has a different name.",
            "Companion(each: [Not(Type(Land))], together: [DifferentNames])",
        ),
        ("Increment", "Keyword(Increment)"),
        ("Storied", "Keyword(Storied)"),
        ("Space sculptor", "Keyword(SpaceSculptor)"),
        ("Beam me up {3}{W}", 'Named(word: BeamMeUp, cost: [Mana("{3}{W}")])'),
        ("Modular—Sunburst", "Named(word: Modular, n: ColorsSpent)"),
        ("Bloodthirst X", "Named(word: Bloodthirst, n: DamageTaken(Opponents))"),
        (
            "Devour artifact 1",
            'Named(word: DevourQuality, what: [Type(Artifact)], n: N(1), name: "artifact")',
        ),
        (
            "Champion a Goblin or Shaman",
            'Named(word: Champion, what: [OneOf([Subtype("Goblin"), Subtype("Shaman")])])',
        ),
        (
            "Firebending X, where X is this creature's power.",
            "Named(word: Firebending, n: Power(This))",
        ),
        (
            "Mobilize X, where X is the number of creature cards in your graveyard.",
            "Named(word: Mobilize, n: Count(All([Type(Creature), In(Graveyard), OwnedBy(You)])))",
        ),
        (
            "Max speed — {3}, Exile this card from your graveyard: Draw a card.",
            'Named(word: MaxSpeed, ability: Activated(cost: [Mana("{3}"), Exile(what: [This])],'
            " zone: Graveyard, body: (effects: [Draw(who: You)])))",
        ),
        (
            "Power-up — {4}{G}: Put two +1/+1 counters on this creature.",
            'Named(word: PowerUp, ability: Activated(cost: [Mana("{4}{G}")],'
            ' body: (effects: [PutCounters(kind: "+1/+1", count: N(2), on: This)])))',
        ),
        # Which abilities Backup gives is for the engine: those that are printed below it.
        ("Backup 1\nHexproof", "Named(word: Backup, n: N(1)), Keyword(Hexproof)"),
        (
            "Protection from monocolored",
            "Named(word: Protection, what: [Not(Colorless), Not(Multicolored)])",
        ),
        ("Protection from everything", "Named(word: Protection)"),
        (
            "Hexproof from each color",
            ", ".join(
                f"Named(word: HexproofFrom, what: [Color({c})])"
                for c in ("White", "Blue", "Black", "Red", "Green")
            ),
        ),
        (
            "Vigilance, protection from Vampires, from Elves, and from God creatures",
            'Keyword(Vigilance), Named(word: Protection, what: [Subtype("Vampire")]),'
            ' Named(word: Protection, what: [Subtype("Elf")]),'
            ' Named(word: Protection, what: [Type(Creature), Subtype("God")])',
        ),
        (
            "Hexproof from mana value 3 or less",
            "Named(word: HexproofFrom, what: [ManaValue(Le, N(3))])",
        ),
        (
            "{W}: Target creature gains protection from the color of your choice until end of turn.",
            f'Activated(cost: [Mana("{{W}}")], body: (targets: [(what: [Type(Creature)])],'
            f" {CHOSEN}))",
        ),
        (
            "This creature has flying as long as you have the city's blessing.",
            f"Static(what: [This], only_if: {BLESSED}, does: [Gain([Keyword(Flying)])])",
        ),
        (
            "This creature can't attack or block unless you have the city's blessing.",
            f"Cant(what: Attack(what: [This]), only_if: Not({BLESSED})),"
            f" Cant(what: Block(what: [This]), only_if: Not({BLESSED}))",
        ),
        (
            "When this creature dies, create two 1/1 black Rat creature tokens with toxic 1 and"
            ' "This token can\'t block."',
            "Triggered(when: Moves(what: [This], from: Battlefield, to: Graveyard), body: (effects:"
            " [Create(count: N(2), token: New(colors: [Black], types: [Creature],"
            ' subtypes: ["Rat"], power: N(1), toughness: N(1), abilities:'
            " [Named(word: Toxic, n: N(1)), Cant(what: Block(what: [This]))]))]))",
        ),
        # Only a name for the ability. [CR 207.2d]
        (
            "Rope Dart — {1}: Draw a card.",
            'Activated(cost: [Mana("{1}")], body: (effects: [Draw(who: You)]))',
        ),
    ],
)
def test_lines(text: str, ron: str) -> None:
    assert abilities(card(text)) == written(ron)


def test_the_card_under_a_hideaway_land() -> None:
    text = (
        "Hideaway 4\n{G}, {T}: You may play the exiled card without paying its mana cost if"
        " creatures you control have total power 10 or greater."
    )
    ron = (
        'Named(word: Hideaway, n: N(4)), Activated(cost: [Mana("{G}"), Tap], body: (effects:'
        " [If(cond: Compare(Power(All([Type(Creature), ControlledBy(You)])), Ge, N(10)),"
        f" then: [{PLAY}])]))"
    )
    assert abilities(card(text, "Land", mana_cost="")) == written(ron)


@pytest.mark.parametrize(
    "text",
    [
        # Which card?
        "{T}: You may play the exiled card without paying its mana cost.",
        "Hideaway 4\nHideaway 4\n{T}: You may play the exiled card without paying its mana cost.",
        # Qualities that the parser can't say.
        "Protection from the chosen color",
        "Hexproof from everything",
        "Hexproof from activated and triggered abilities",
        "Companion — Each nonland card in your starting deck has a different name.",
        "Firebending X",
        # Labels that mean something don't just go away.
        "Forecast — {1}: Draw a card.",
        "Solved — {1}: Draw a card.",
        "This creature can't attack unless it's sunny.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text))


# ---- In play ----

FREE = {"mana_cost": "{0}"}
#: The parts that are not the usual ones of a creature that costs nothing.
CARDS: dict[str, tuple[str, str, dict[str, str]]] = {
    "Weaver A": ("Partner with Test Weaver B", "Creature — Human", {}),
    "Weaver B": ("Partner with Test Weaver A", "Creature — Human", {}),
    "Tributary": (
        "Tribute 3\nWhen this creature enters, if tribute wasn't paid, you gain 4 life.",
        "Creature — Bear", {},
    ),
    "Racer": (
        "Start your engines!\nMax speed — This creature gets +5/+0.", "Creature — Goblin", {},
    ),
    "Powered": ("Power-up — {4}: Put a +1/+1 counter on this creature.", "Creature — Bear", {}),
    "Exhausted": ("Exhaust — {2}: Put a +1/+1 counter on this creature.", "Creature — Bear", {}),
    "Boaster": ("Boast — {1}: You gain 3 life.", "Creature — Bear", {}),
    "Backer": ("Haste\nBackup 1\nFlying", "Creature — Bear", {}),
    "Job": (
        'Job select\nEquipped creature gets +1/+1, has "Whenever this creature attacks, you gain'
        ' 1 life," and is a Knight in addition to its other types.\nEquip {3}',
        "Artifact — Equipment", {},
    ),
    "Hider": (
        "Hideaway 4\n{T}: You may play the exiled card without paying its mana cost if you control"
        " a Bear.",
        "Artifact", {},
    ),
    "Swarm": (
        "Ravenous\nWhen this creature enters, it deals X damage to any target.",
        "Creature — Bear", {"mana_cost": "{X}", "power": "0", "toughness": "1"},
    ),
    "Ghost": (
        "Haunt\nWhen this creature enters or the creature it haunts dies, you gain 2 life.",
        "Creature — Spirit", {},
    ),
    "Cry": (
        "You gain 1 life.\nHaunt\nWhen the creature this card haunts dies, you gain 5 life.",
        "Sorcery", {},
    ),
    "Champ": ("Champion a Bear", "Creature — Giant", {}),
    "Eater": (
        "Devour 2\nWhen this creature enters, you gain 3 life for each creature it devoured.",
        "Creature — Bear", {},
    ),
    "Grower": ("Increment", "Creature — Wizard", {}),
    "Garrison": (
        "Fortified land has indestructible.\nWhenever fortified land becomes tapped, you gain"
        " 1 life.\nFortify {3}",
        "Artifact — Fortification", {},
    ),
    "Pair": (
        "Soulbond\nAs long as this creature is paired with another creature, each of those"
        ' creatures has "{T}: You gain 1 life."',
        "Creature — Spirit", {},
    ),
    "Blessed": (
        "Ascend\nThis creature gets +2/+2 as long as you have the city's blessing.",
        "Creature — Bear", {},
    ),
    "Thirsty": ("Bloodthirst X", "Creature — Vampire", {}),
    "Drab": ("Protection from monocolored", "Creature — Spirit", {}),
    "Mother": (
        "{T}: Target creature you control gains protection from the color of your choice until"
        " end of turn.",
        "Creature — Cleric", {},
    ),
    "White Ward": (
        "Enchant creature\nAs this Aura enters, choose a color.\nEnchanted creature has protection"
        " from the chosen color. This effect doesn't remove this Aura.\nSacrifice this Aura: Target"
        " creature gains protection from the chosen color until end of turn.",
        "Enchantment — Aura", {"mana_cost": "{W}"},
    ),
    "Mutation": (
        "Return target creature to its owner's hand. Create X 1/1 green Elf creature tokens, where"
        " X is that creature's mana value.",
        "Sorcery", {},
    ),
    "Bomb": (
        "Sacrifice this creature: It deals damage equal to its power to any target.",
        "Creature — Goblin", {},
    ),
    "Vehicle": (
        "Exhaust — {3}: This Vehicle becomes an artifact creature. Put a +1/+1 counter on it.\n"
        "Crew 5",
        "Artifact — Vehicle", {"power": "3", "toughness": "3"},
    ),
    "Mobile": (
        "Mobilize X, where X is the number of creature cards in your graveyard.",
        "Creature — Warrior", {},
    ),
    "Ring": (
        "When Test Ring enters, if you cast it, you gain protection from everything until your"
        " next turn.",
        "Legendary Artifact", {},
    ),
}  # fmt: skip


@pytest.fixture(scope="module", autouse=True)
def cards() -> None:
    made = [
        PARSER.card(card(text, types, name=f"Test {name}", **{**FREE, **more}))
        for name, (text, types, more) in CARDS.items()
    ]
    _native.add_cards(f"[{', '.join(made)}]")


@pytest.mark.parametrize(
    "lines",
    [
        # Partner with: the other one is looked for.
        "me hand: Test Weaver A\nme library: Test Weaver B\ncast Test Weaver A -> me; yes;"
        " Test Weaver B\n= me hand Test Weaver B",
        # Tribute, unpaid and paid.
        "me hand: Test Tributary\ncast Test Tributary -> opp; no\n= me life 24\n"
        "= Test Tributary 2/2",
        "me hand: Test Tributary\ncast Test Tributary -> opp; yes\n= me life 20\n"
        "= Test Tributary 5/5",
        # Speed 1 at once, and one more in each turn of yours in which an opponent loses life.
        "me hand: Test Racer\nme: Hill Giant\ncast Test Racer\n= Test Racer 2/2\n"
        "attack Hill Giant\n= Test Racer 2/2\nto my main\nattack Hill Giant\n= Test Racer 2/2\n"
        "to my main\nattack Hill Giant\n= Test Racer 7/2",
        # Only once each: Power-up and Exhaust. Boast needs an attack.
        "me: Test Powered (sick)\nactivate Test Powered\n= Test Powered 3/3\n"
        "= me cant activate Test Powered",
        "me: Test Exhausted\nactivate Test Exhausted\n= Test Exhausted 3/3\nto my main\n"
        "= me cant activate Test Exhausted",
        "me: Test Boaster\n= me cant activate Test Boaster\nattack Test Boaster\n"
        "activate Test Boaster\n= me life 23\n= me cant activate Test Boaster",
        # Backup gives what is below it, and not what is above.
        "me: Hill Giant\nme hand: Test Backer\ncast Test Backer -> Hill Giant\n"
        "= Hill Giant 4/4\n= Hill Giant has flying\n= Hill Giant lacks haste\n"
        "to my main\n= Hill Giant lacks flying",
        # Job select: a Hero that carries it.
        "me hand: Test Job\ncast Test Job\n= Hero 2/2\n= Hero is Knight\nto my main\nattack Hero\n"
        "= me life 21",
        # Hideaway.
        "me: Runeclaw Bear\nme hand: Test Hider\nme library: Shock; Island; Island; Island\n"
        "cast Test Hider -> Shock\nactivate Test Hider -> Shock; opp\n= opp life 18",
        "me: Hill Giant\nme hand: Test Hider\nme library: Shock; Island; Island; Island\n"
        "cast Test Hider -> Shock\nactivate Test Hider\n= opp life 20\n= me graveyard none",
        # Ravenous: X counters, a card for 5 or more, and X is still known.
        "me hand: Test Swarm\ncast Test Swarm -> 5; opp\n= Test Swarm 5/6\n= opp life 15\n"
        "= me library 29",
        # Haunt.
        "me: Test Ghost; Hill Giant\nme hand: Murder; Murder\n"
        "cast Murder -> Test Ghost; Hill Giant\n= me life 20\n= me exile Test Ghost\n"
        "cast Murder -> Hill Giant\n= me life 22",
        "me: Hill Giant\nme hand: Test Cry; Murder\ncast Test Cry -> Hill Giant\n= me life 21\n"
        "= me exile Test Cry\ncast Murder -> Hill Giant\n= me life 26",
        # Champion: the other one comes back, and without one it is sacrificed.
        "me: Runeclaw Bear\nme hand: Test Champ; Murder\ncast Test Champ -> yes\n"
        "= me board Test Champ\ncast Murder -> Test Champ\n= me board Runeclaw Bear",
        "me: Hill Giant\nme hand: Test Champ\ncast Test Champ\n= me board Hill Giant",
        # Devour.
        "me: Runeclaw Bear; Hill Giant\nme hand: Test Eater\n"
        "cast Test Eater -> Runeclaw Bear; Hill Giant\n= Test Eater 6/6\n= me life 26",
        # Increment: more mana spent than its power or toughness.
        "me: Test Grower\nme hand: Hill Giant; Runeclaw Bear\ncast Runeclaw Bear\n"
        "= Test Grower 2/2\ncast Hill Giant\n= Test Grower 3/3",
        # Soulbond: both of them have it, for as long as they are a pair.
        "me: Hill Giant\nme hand: Test Pair; Murder\n= me cant activate Hill Giant\n"
        "cast Test Pair -> Hill Giant\nactivate Hill Giant\n= me life 21\n"
        "cast Murder -> Test Pair\n= me cant activate Hill Giant",
        # Ascend: twenty lands are enough.
        "me hand: Test Blessed\ncast Test Blessed\n= Test Blessed 4/4",
        "me lands: 2 Island\nme hand: Test Blessed\ncast Test Blessed\n= Test Blessed 2/2",
        # Bloodthirst X.
        "me: Hill Giant\nme hand: Test Thirsty\nattack Hill Giant\ncast Test Thirsty\n"
        "= Test Thirsty 5/5",
        # From one color, but not from two or none.
        "opp: Test Drab\nme hand: Murder; Terminate\n= me cant cast Murder\n"
        "cast Terminate -> Test Drab\n= opp graveyard Test Drab",
        # The color is chosen as it resolves.
        "me: Test Mother; Hill Giant\nopp hand: Shock; Murder\nactivate Test Mother -> Hill Giant;"
        " red\n= opp cast Shock targets me; opp; Test Mother\n"
        "= opp cast Murder targets Test Mother; Hill Giant",
        # A white Aura that gives protection from white stays, and still knows the color when gone.
        "me: Hill Giant; Runeclaw Bear\nme hand: Test White Ward\n"
        "cast Test White Ward -> Hill Giant; white\n"
        "= me board Hill Giant; Runeclaw Bear; Test White Ward",
        "me: Hill Giant; Runeclaw Bear\nme hand: Test White Ward\nopp hand: Shock\n"
        "cast Test White Ward -> Hill Giant; red\nactivate Test White Ward -> Runeclaw Bear\n"
        "= opp cast Shock targets me; opp; Hill Giant",
        # What was known last: a mana value in a hand, a power that has gone.
        "opp: Hill Giant\nme hand: Test Mutation\ncast Test Mutation -> Hill Giant\n"
        "= me count Elf 4\n= opp hand Hill Giant",
        "me: Test Bomb (+1/+1 3)\nactivate Test Bomb -> opp\n= opp life 15",
        # An animation for good.
        "me: Test Vehicle\nactivate Test Vehicle\n= Test Vehicle 4/4\nto my main\n"
        "attack Test Vehicle\n= opp life 16",
        # Mobilize X looks when it resolves.
        "me: Test Mobile\nme graveyard: Hill Giant; Hill Giant; Shock\nattack Test Mobile\n"
        "= opp life 16",
        # Protection of a player, which ends.
        "me hand: Test Ring\nopp hand: Shock\ncast Test Ring\n= opp cast Shock targets opp\n"
        "to my main\n= opp cast Shock targets me; opp",
    ],
)
def test_in_play(lines: str) -> None:
    [test] = script.tests_in("- it\n" + lines)
    assert script.run(test) is None


def test_fortify() -> None:
    lines = (
        "me: Test Garrison\nactivate Test Garrison -> Forest\n= me life 20\n"
        "= Test Garrison lacks flying"
    )
    [test] = script.tests_in("- it\n" + lines)
    assert script.run(test) is None


def test_every_card_here_is_played() -> None:
    source = Path(__file__).read_text()
    played = source[source.index("def cards()") :]
    assert not [n for n in CARDS if not re.search(rf"Test\s+{n}\b", played)]


def test_what_is_said_about_a_draft() -> None:
    """It does nothing in a game, but what was noted would matter. [CR 905.2, 905.2b]"""
    spy = (
        "Reveal this card as you draft it. You may look at the next card drafted from this booster pack.\n"
        "Flying"
    )
    assert abilities(card(spy)) == written("Keyword(Flying)")
    with pytest.raises(Refused):
        PARSER.card(card("Draft this card face up.\nIf you removed a card from the draft, this creature has flying."))
