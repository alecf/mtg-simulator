"""What was wrong on cards that the parser had made, found by reading them against their text and by
playing them. What is expected was written from their text and the rules."""

import pytest
from combat_texts import meaning, new
from several_players import Several, side

from mtg_playtest import script


def play(lines: str) -> None:
    [test] = script.tests_in(f"- game\n{lines}")
    assert script.run(test) is None


# ---- If you do, and what is done anyway ----


def test_the_rest_whether_one_was_exiled_or_not() -> None:
    new(
        "Own Luck",
        "Look at the top three cards of your library. You may exile a nonland card from among them. If you do, it "
        "becomes plotted. Put the rest into your hand.",
        "Sorcery",
    )
    play("""
        me hand: Own Luck
        me library: Shock; Island; Hill Giant
        cast Own Luck -> none
        = me hand Shock; Island; Hill Giant
        = me exile none
    """)
    play("""
        me hand: Own Luck
        me library: Shock; Island; Hill Giant
        cast Own Luck -> Hill Giant
        = me hand Shock; Island
        = me exile Hill Giant
    """)


def test_otherwise_is_about_the_card() -> None:
    new(
        "Goblin Sergeant",
        "Whenever this creature or another Goblin dies, you may pay {2}{R}. If you do, reveal the top card of your "
        "library. If it's a Goblin permanent card, put it onto the battlefield. Otherwise, put it into your graveyard.",
        "Creature — Goblin",
    )
    start = "me: Goblin Sergeant; Mons's Goblin Raiders\nme hand: Shock\nme library: "
    dies = "\ncast Shock -> Mons's Goblin Raiders; "
    play(f"""{start}Raging Goblin; Island{dies}yes
        = me board Goblin Sergeant; Raging Goblin
    """)
    play(f"""{start}Hill Giant; Island{dies}yes
        = me graveyard Shock; Mons's Goblin Raiders; Hill Giant
        = me library 31
    """)
    play(f"""{start}Hill Giant; Island{dies}no
        = me graveyard Shock; Mons's Goblin Raiders
        = me library 32
    """)


# ---- At the same time ----


@pytest.mark.parametrize(
    "text",
    [
        "Each player may discard up to three cards. ~ deals damage to each player equal to 3 minus the number of cards "
        "they discarded this way.",
        "~ deals 2 damage to each creature for each Aura attached to that creature.",
    ],
)
def test_all_of_them_at_once(text: str) -> None:
    """[CR 120.3, 608.2c]"""
    made = meaning(text, "Sorcery").split("abilities")[1]
    assert made.count("Damage(") == 1
    assert "ForEach" not in made.partition("Damage(")[2]


def test_to_each_as_much_as_it_says() -> None:
    new(
        "Bane of Three",
        "Destroy X target artifacts. ~ deals damage to each player equal to the number of artifacts they controlled "
        "that were put into a graveyard this way.",
        "Sorcery",
        mana_cost="{X}{X}{R}",
    )
    t = Several(
        side("Sol Ring", hand="Bane of Three"),
        side("Ornithopter; Mox Jet; Darksteel Ingot"),
        side("Mox Ruby"),
    )
    t.cast("Bane of Three", "4", "Sol Ring", "Ornithopter", "Darksteel Ingot", "Mox Ruby")
    assert t.life() == [19, 19, 19]
    new(
        "Curse of Auras",
        "~ deals 2 damage to each creature for each Aura attached to that creature.",
        "Sorcery",
    )
    play("""
        me: Serra Angel; Holy Strength (on Serra Angel); Hill Giant
        opp: Shivan Dragon; Holy Strength (on Shivan Dragon); Flight (on Shivan Dragon)
        me hand: Curse of Auras
        cast Curse of Auras
        = Serra Angel damage 2
        = Hill Giant damage 0
        = Shivan Dragon damage 4
    """)


def test_mind_bomb() -> None:
    new(
        "Head Bomb",
        "Each player may discard up to three cards. ~ deals damage to each player equal to 3 minus the number of cards "
        "they discarded this way.",
        "Sorcery",
    )
    t = Several(
        side(hand="Head Bomb; Shock"),
        side(hand="Shock; Shock; Shock"),
        side(hand="Shock; Shock"),
    )
    t.cast("Head Bomb", "0:Shock", "1:Shock", "1:Shock", "1:Shock")
    assert t.life() == [18, 20, 17]


# ---- From whose graveyard ----


def test_from_your_graveyard() -> None:
    new(
        "Yard Watcher",
        "Whenever you cast a spell from your graveyard, draw a card.\nWhenever you cast a spell from a graveyard, you "
        "gain 1 life.",
        "Enchantment",
    )
    t = Several(
        side("Yard Watcher", hand="Diluvian Primordial", lands=["Island"] * 7),
        side(graveyard="Shock"),
        side(),
    )
    t.cast("Diluvian Primordial", "Shock", "Shock", "p1")
    assert t.life() == [21, 18, 20]
    assert t.sizes("hand") == [0, 0, 0]
    play("""
        me: Yard Watcher
        me graveyard: Think Twice
        me library: Shock; Shock
        cast Think Twice
        = me hand Shock; Shock
        = me life 21
    """)
    text = "{T}: Add {R}. Spend this mana only to cast spells from your graveyard."
    assert "Cast([OneOf([CastFrom(Graveyard), In(Graveyard)]), OwnedBy(You)])" in meaning(text)


# ---- Cast, not play ----


def test_the_land_on_the_back_cannot_be_cast() -> None:
    """[CR 712.11b, 305.1]"""
    new(
        "Mind Theft",
        "Target player reveals their hand. You choose an instant or sorcery card from it and exile that card. You may "
        "cast that card for as long as it remains exiled. At the beginning of the next end step, if you haven't cast "
        "the card, return it to its owner's hand.",
        "Sorcery",
    )
    play("""
        me hand: Mind Theft
        opp hand: Valakut Awakening
        cast Mind Theft -> opp
        = opp exile Valakut Awakening
        = me cant play Valakut Stoneforge
        = me can cast Valakut Awakening
        to end
        = opp hand Valakut Awakening
    """)


@pytest.mark.parametrize(
    ("text", "types"),
    [
        (
            "Counter target spell. If a permanent spell is countered this way, exile it instead of putting it into its "
            "owner's graveyard. You may cast that card without paying its mana cost for as long as it remains exiled.",
            "Instant",
        ),
        (
            "{2}{U}{R}, {T}: Exile the top card of your library. Until your next turn, you may cast it if it's an "
            "instant or sorcery spell.",
            "Land",
        ),
        (
            "Instant and sorcery spells you control have lifelink.\nAt the beginning of your upkeep, exile an instant "
            "or sorcery card at random from your graveyard. You may cast it this turn. If a spell cast this way would "
            "be put into your graveyard, exile it instead.",
            "Creature — Bear",
        ),
        (
            "Whenever an Elf you control dies, exile it.\n{T}, Pay 2 life: Until end of turn, you may cast a creature "
            "spell from among cards exiled with this artifact.",
            "Artifact",
        ),
        (
            "Whenever a face-down creature you control dies, exile it if it's an instant or sorcery card. You may cast "
            "that card until the end of your next turn.",
            "Enchantment",
        ),
        (
            "{3}{U}: Target opponent reveals a card at random from their hand. If it's an instant or sorcery card, "
            "exile it. You may cast it without paying its mana cost for as long as it remains exiled. At the beginning "
            "of the next end step, if you haven't cast it, return it to its owner's hand. Activate only as a sorcery.",
            "Enchantment",
        ),
    ],
)
def test_no_land_is_cast(text: str, types: str) -> None:
    assert "Not(Type(Land))" in meaning(text, types).partition("MayPlay(")[2]


def test_the_adventure_of_a_land() -> None:
    """It isn't one of the nonland cards, whatever else is written on it. [CR 715.4]"""
    new(
        "Fevered Doubt",
        "Each opponent exiles cards from the top of their library until they exile a nonland card. You may cast any "
        "number of spells from among those nonland cards without paying their mana costs.",
        "Sorcery",
    )
    t = Several(
        side(hand="Fevered Doubt"),
        side(library="Midgar, City of Mako; Hill Giant"),
        side(library="Serra Angel"),
    )
    t.cast("Fevered Doubt", "Hill Giant", "Serra Angel")
    asked = [q for q in t.asked if "CastNow" in q]
    assert asked
    assert not any("Midgar" in q or "Reactor" in q for q in asked)
    assert t.names() == ["Hill Giant", "Serra Angel"]


# ---- Cards that are there, and others that aren't ----


def test_a_token_is_no_land_card() -> None:
    new(
        "Waste Waker",
        "Whenever ~ attacks, you and defending player each discard a card or sacrifice a permanent. You draw a card "
        "for each land card put into a graveyard this way.",
        "Creature — Bear",
    )
    text = meaning(
        "Whenever ~ attacks, you and defending player each discard a card or sacrifice a permanent. You draw a card "
        "for each land card put into a graveyard this way."
    )
    assert "Type(Land), Not(Token)" in text
    play("""
        me: Waste Waker
        opp hand: Island
        attack Waste Waker -> Forest; Island
        = me library 28
    """)


def test_nothing_on_top_of_the_library() -> None:
    new(
        "First Officer",
        "Whenever ~ attacks, reveal the top card of your library. You may cast that card without paying its mana cost "
        "if that spell's mana value is equal to or less than the number of differently named lands you control. If "
        "it's a land card, you may put it onto the battlefield tapped. If that card is still on top of your library, "
        "draw a card.",
        "Creature — Bear",
    )

    def hand(library: str, *picks: str) -> int:
        t = Several(side("First Officer", library=library), side())
        t.attacks({"First Officer": "p1"}, *picks)
        return t.sizes("hand")[0]

    assert hand("Shock; Squire", "Shock", "p1") == 0
    assert hand("Shock; Squire") == 1
    assert hand("Forest; Squire", "yes") == 0
    assert hand("Forest; Squire", "no") == 1


# ---- In which order ----


def test_an_opponent_who_sees_the_piles() -> None:
    new(
        "Dark Riddles",
        "Look at the top four cards of your library and separate them into a face-down pile and a face-up pile. An "
        "opponent chooses one of the piles. Put that pile into your hand and the other into your graveyard.",
        "Instant",
    )
    t = Several(
        side(hand="Dark Riddles", library="Shock; Island; Squire; Hill Giant"), side(), side()
    )
    t.cast("Dark Riddles", "0:Shock", "0:Squire", "0:p2", "2:face-down pile")
    assert t.names("hand") == ["Hill Giant"]
    assert t.names("graveyard") == ["Dark Riddles", "Shock", "Squire"]


# ---- What a permanent has made ----


def test_tokens_of_everybody() -> None:
    """One that is linked twice would be destroyed twice."""
    new(
        "Stone Stairs",
        "At the beginning of each upkeep, if ~ is on the battlefield, each player creates a 2/2 black Zombie creature "
        "token with haste named Tombspawn for each creature card in their graveyard.\nAt the beginning of each end "
        "step and when ~ leaves the battlefield, destroy all tokens created with ~. They can't be regenerated.",
        "Enchantment",
    )
    t = Several(
        side("Stone Stairs", graveyard="Squire; Squire; Shock"),
        side(graveyard="Hill Giant"),
        side(),
        step="end",
    )

    def tokens() -> list[int]:
        return [t.names(player=p).count("Tombspawn") for p in t.players]

    t.until("draw", active=1)
    assert tokens() == [2, 1, 0]
    t.until("draw", active=2)
    assert tokens() == [2, 1, 0]
    t.until("end")
    assert tokens() == [0, 0, 0]


# ---- What the spell costs instead ----


def test_energy_for_its_own_mana_value() -> None:
    new(
        "Charged Bear",
        "When ~ enters, you get {E}{E}. Then if you cast it from your hand, exile cards from the top of your library "
        "until you exile a nonland card. You may cast that card by paying an amount of {E} equal to its mana value "
        "rather than paying its mana cost.",
        "Creature — Bear",
        mana_cost="{1}{R}",
    )

    def energy(t: Several) -> int:
        return int(t.view()["players"][0]["counters"].get("energy", 0))

    t = Several(side(hand="Charged Bear", library="Island; Lightning Bolt"), side())
    t.cast("Charged Bear", "Lightning Bolt", "p1")
    assert t.life() == [20, 17]
    assert energy(t) == 1
    t = Several(side(hand="Charged Bear", library="Island; Hill Giant"), side())
    t.cast("Charged Bear")
    assert t.names("exile") == ["Hill Giant"]
    assert energy(t) == 2
