"""Mistakes that were found by reading cards against their text: each kind once, so that no rule
makes it again."""

import re

import pytest
from combat_texts import meaning, new, refused

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- Damage that is dealt at once ----


@pytest.mark.parametrize(
    ("text", "whole"),
    [
        (
            "If damage would be dealt to ~, prevent that damage. Remove a +1/+1 counter from ~.",
            True,
        ),
        ("If noncombat damage would be dealt to ~, prevent that damage.", True),
        (
            "{W}: The next time damage would be dealt to ~ this turn, that damage is dealt to any "
            "target instead.",
            True,
        ),
        # Each source for itself.
        ("If a source would deal damage to ~, prevent 1 of that damage.", False),
        ("Prevent all damage that would be dealt to ~.", False),
    ],
)
def test_damage_that_is_dealt_at_once(text: str, whole: bool) -> None:
    assert ("whole: true" in meaning(text)) == whole


def test_two_blockers_take_one_counter() -> None:
    name = new(
        "Test Phantom",
        "~ enters with two +1/+1 counters on it.\n"
        "If damage would be dealt to ~, prevent that damage. Remove a +1/+1 counter from ~.",
    )
    play(f"""
      me: {name} (+1/+1 2)
      opp: Hill Giant; Gray Ogre
      attack {name} | Hill Giant blocks {name}; Gray Ogre blocks {name}
      = {name} +1/+1 1
    """)


# ---- What {X} is ----


@pytest.mark.parametrize(
    ("x", "value"),
    [
        ("the number of creatures you control", "Count(All([Type(Creature), ControlledBy(You)]))"),
        ("~'s power", "Power(This)"),
    ],
)
def test_unless_they_pay_x(x: str, value: str) -> None:
    ron = meaning(
        f"Sacrifice ~: Counter target spell unless its controller pays {{X}}, where X is {x}."
    )
    assert f"cost: [Generic({value})]" in ron
    assert "{X}" not in ron


def test_x_is_what_the_text_says() -> None:
    name = new(
        "Test Rebuff",
        "Counter target spell unless its controller pays {X}, where X is the number of creatures "
        "you control.",
        "Instant",
    )
    # With one land left the opponent can't pay for two creatures, with two left it can.
    for lands, life, answer in ((2, 20, ""), (3, 18, "; yes")):
        play(f"""
          me: Hill Giant; Gray Ogre
          me hand: {name}
          opp hand: Shock
          opp lands: {lands} Mountain
          opp cast Shock -> me ...
          cast {name} -> Shock{answer}
          = me life {life}
        """)


# ---- "Until end of turn, A and B" ----


@pytest.mark.parametrize(
    ("time", "until"),
    [("Until end of turn", ""), ("Until your next turn", ", until: NextTurn(You)")],
)
def test_the_time_is_for_all_of_the_sentence(time: str, until: str) -> None:
    ron = meaning(
        f"{time}, creatures you control get +1/+0 and lands you control gain hexproof.", "Sorcery"
    )
    assert "Forever" not in ron
    assert f"does: [Gain([Keyword(Hexproof)])]{until})" in ron


# ---- What each player chooses ----


def test_each_player_chooses_a_card_of_their_own() -> None:
    name = new(
        "Test Exhume",
        "Each player puts a creature card from their graveyard onto the battlefield.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me graveyard: Hill Giant; Shock
      opp graveyard: Gray Ogre; Runeclaw Bear
      cast {name} -> Hill Giant; Gray Ogre
      = me board Hill Giant
      = opp board Gray Ogre
    """)


def test_each_player_may_do_all_of_it() -> None:
    name = new(
        "Test Windfall", "Each player may discard their hand and draw seven cards.", "Sorcery"
    )
    play(f"""
      me hand: {name}; Shock
      opp hand: 2 Shock
      cast {name} -> no; yes
      = me hand Shock
      = opp hand 7 Wastes
    """)


@pytest.mark.parametrize(
    "text",
    [
        "Each player may draw up to three cards.",
        "Each opponent may create a Treasure token.",
    ],
)
def test_the_engine_asks_only_one_player(text: str) -> None:
    """So they are asked one after the other, and do all of it themselves."""
    ron = meaning(text, "Sorcery")
    assert re.search(
        r'ForEach\(what: (Players|Opponents), slot: "[^"]+", do: \[May\(who: Slot', ron
    )
    assert ron.count("Players") + ron.count("Opponents") == 1


# ---- "Its" and "the rest" ----


def test_its_own_power_is_not_that_of_the_card() -> None:
    ron = meaning(
        "Each creature you control with toughness greater than its power assigns combat damage "
        "equal to its toughness rather than its power."
    )
    assert "TougherThanStrong" in ron
    assert "Power(This)" not in ron


def test_a_card_that_was_not_cast_is_one_of_the_rest() -> None:
    name = new(
        "Test Keeper",
        "Reveal cards from the top of your library until you reveal a nonland card with mana value "
        "3 or less. You may cast that card without paying its mana cost. Put all revealed cards "
        "not cast this way on the bottom of your library in a random order.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me library: Island; Gray Ogre; Hill Giant
      cast {name}
      = me top Hill Giant
      = me library 33
    """)


def test_everybody_shuffles_what_they_own() -> None:
    ron = meaning("{T}: Shuffle ~ and target creature into their owners' libraries.")
    assert "Shuffle(who: Each([Owner(This), Owner(Target(0))]))" in ron


# ---- "Other spells" ----


def test_a_permanent_does_not_count_its_own_spell() -> None:
    # Its own spell is one of those that were cast, if it was cast.
    entering = meaning("~ enters with a +1/+1 counter on it for each other spell cast this turn.")
    assert "Enter(cast: true)" in entering and "N(-1)" in entering
    assert "HowOften(when: Casts(who: Players))" in meaning(
        "This spell costs {3} less to cast for each other spell cast this turn."
    )


# ---- Where one thing is said of two ----


def test_whoever_declines_the_other_thing_gets_the_usual_one() -> None:
    name = new(
        "Test Sweep",
        "Return target creature to its owner's hand. If that creature is red, you may put it on "
        "top of its owner's library instead.",
        "Instant",
    )
    for answer, hand in (("no", "Hill Giant"), ("yes", "none")):
        play(f"""
          opp: Hill Giant
          me hand: {name}
          cast {name} -> Hill Giant; {answer}
          = opp hand {hand}
        """)


def test_where_it_is_played_from_is_said_of_lands_too() -> None:
    ron = meaning(
        "Whenever you play a land or cast a spell from anywhere other than your hand, ~ deals 1 "
        "damage to each opponent."
    )
    places = "[Library, Graveyard, Exile, Command, Outside]"
    assert f"PlaysLand(who: You, from: {places})" in ron
    assert "Casts(who: You, what: [Not(CastFrom(Hand))])" in ron


def test_what_is_found_either_way_goes_where_it_is_said() -> None:
    name = new(
        "Test Triumph",
        "Search your library for up to two basic Forest cards. If you control a Swamp, instead "
        "search your library for up to three land cards. Reveal those cards, put them into your "
        "hand, then shuffle.",
        "Sorcery",
    )
    ron = meaning(
        "Exile the top two cards of your library. If you control a Swamp, exile the top four cards of "
        "your library instead. You may play the exiled cards this turn.",
        "Sorcery",
    )
    assert ron.count('slot: "it"') == 2 and 'MayPlay(what: Slot("it"))' in ron
    play(f"""
      me library: Island; Island
      me hand: {name}
      cast {name} -> Island; Island
      = me hand Island; Island
    """)


def test_under_target_players_control() -> None:
    refused(
        "When ~ enters, you may search your library for a Forest card, put it onto the "
        "battlefield tapped under target player's control, then shuffle."
    )


def test_what_follows_otherwise_is_done_in_either_case() -> None:
    ron = meaning(
        "Search your library for a basic Plains card and reveal it. If you control a Swamp, put "
        "it onto the battlefield tapped. Otherwise, put it into your hand. Then shuffle.",
        "Sorcery",
    )
    assert "Shuffle()])])" in ron.replace(" ", "")
    assert "to:Hand)]),Shuffle()" in ron.replace(" ", "")


def test_an_aura_has_left_when_what_it_enchanted_has() -> None:
    destiny = new(
        "Test Destiny",
        "Enchant creature\nWhen enchanted creature dies, return this card to its owner's hand.",
        "Enchantment — Aura",
    )
    impetus = new(
        "Test Impetus",
        "Enchant creature\nWhen enchanted creature dies, return this card to the battlefield at "
        "the beginning of the next end step.",
        "Enchantment — Aura",
    )
    play(f"""
      me: Hill Giant; {destiny} (on Hill Giant)
      me hand: Murder
      cast Murder -> Hill Giant
      = me hand {destiny}
    """)
    play(f"""
      me: Hill Giant; {impetus} (on Hill Giant); Grizzly Bears
      me hand: Murder
      cast Murder -> Hill Giant
      = me graveyard has {impetus}
      to end
      = me board has {impetus}
    """)


def test_what_was_face_down_is_turned_face_up() -> None:
    name = new(
        "Test Sentry",
        "Whenever a face-down permanent you control is turned face up, put a +1/+1 counter on it "
        "and a +1/+1 counter on this creature.",
    )
    play(f"""
      me: {name}; Hill Giant
      me hand: Coral Trickster
      cast Coral Trickster #2
      activate Coral Trickster -> Hill Giant; no
      = {name} +1/+1 1
      = Coral Trickster +1/+1 1
    """)


def test_you_are_no_permanent() -> None:
    ron = meaning(
        "Destroy target permanent you control. You and each permanent you control gain hexproof "
        "until end of turn.",
        "Instant",
    )
    assert "PlayersHave(have: [Keyword(Hexproof)])" in ron
    assert "Lasting(what: All([ControlledBy(You)]), does: [Gain([Keyword(Hexproof)])])" in ron


def test_what_is_in_the_graveyard_returns_itself() -> None:
    ron = meaning(
        "Whenever you attack with your commander, if this card is in your graveyard, you may "
        "return it to your hand."
    )
    assert "Move(what: This, to: Hand)" in ron
    ron = meaning(
        "Whenever an opponent mills a nonland card, if this creature is in your graveyard, you "
        "may return it to your hand."
    )
    assert "Move(what: This, to: Hand)" in ron


def test_where_a_name_ends() -> None:
    ron = meaning(
        "Search your library for a card named Halvar, God of Battle or an Equipment card, reveal "
        "it, put it into your hand, then shuffle.",
        "Sorcery",
    )
    assert 'OneOf([Named("Halvar, God of Battle"), Subtype("Equipment")])' in ron
    ron = meaning(
        "Search your library and graveyard for a card named Forest, a card named Grizzly Bears, "
        "and a card named Hill Giant. Reveal those cards, put them into your hand, then shuffle.",
        "Sorcery",
    )
    assert re.findall(r'Named\("([^"]+)"\)', ron) == ["Forest", "Grizzly Bears", "Hill Giant"]


def test_twice_its_own_power() -> None:
    name = new(
        "Test Puncher", "{T}: ~ deals damage equal to twice its power to another target creature."
    )
    play(f"""
      me: {name} (+1/+1 1); Serra Angel
      activate {name} -> Serra Angel
      = me graveyard Serra Angel
    """)
    play(f"""
      me: {name}; Colossal Dreadmaw
      activate {name} -> Colossal Dreadmaw
      = Colossal Dreadmaw damage 4
    """)


def test_this_creature_is_another_object_once_it_was_exiled() -> None:
    name = new(
        "Test Skitter",
        "Whenever another creature enters, exile this creature. Return this creature to the "
        "battlefield under its owner's control at the beginning of the next end step.",
    )
    play(f"""
      me: {name}
      me hand: Grizzly Bears
      cast Grizzly Bears
      = me exile {name}
      to opp upkeep
      = me board has {name}
    """)


def test_what_comes_then_waits_as_long() -> None:
    galleon = "When ~ attacks, exile it at end of combat, then return it to the battlefield."
    assert "to: Battlefield)])))" in meaning(galleon)
    later = "When ~ attacks, exile it at the beginning of the next end step, then draw a card."
    assert "Move(what: This, to: Exile), Draw(who: You)])))" in meaning(later)


def test_all_that_follows_if_you_do_needs_it() -> None:
    text = (
        "{1}: Sacrifice a creature. If you do, search your library for a creature card, reveal it, "
        "put it into your hand, then shuffle."
    )
    assert "Shuffle()])]))])" in meaning(text)
    text = (
        "{1}: Sacrifice a creature. If you do, exile the top card of your library, then you may "
        "play it this turn."
    )
    assert 'to: Exile, slot: "it"), Rules(rules: [MayPlay(what: Slot("it"))])])]))])' in meaning(
        text
    )


def test_this_card_is_cycled_from_the_hand() -> None:
    name = new(
        "Test Drift",
        "Whenever you cycle this card or cycle another card while this enchantment is on the "
        "battlefield, you may exile target creature.\nCycling {2}{W}",
        "Enchantment",
    )
    play(f"""
      me hand: {name}
      opp: Hill Giant
      activate {name} -> Hill Giant; yes
      = opp exile Hill Giant
    """)
    play(f"""
      me hand: {name}; Angelsong
      opp: Hill Giant
      activate Angelsong
      = opp board Hill Giant
    """)


def test_the_rest_goes_back_whatever_they_choose() -> None:
    name = new(
        "Test Kindred",
        "At the beginning of your upkeep, you may look at the top five cards of your library. If "
        "you do, you may put a creature card that shares a creature type with ~ from among them "
        "onto the battlefield, then you put the rest of those cards on the bottom of your library "
        "in any order.",
    )
    play(f"""
      me: {name}
      me library: Shock; Shock; Shock; Shock; Shock; Swamp; Swamp
      to my upkeep -> yes
      = me top Swamp
    """)


def test_each_other_player_is_not_the_one_who_did_it() -> None:
    name = new(
        "Test Chronicler",
        "Whenever a player casts their first multicolored spell each turn, each other player "
        "draws a card.",
        "Enchantment",
    )
    play(f"""
      me: {name}
      me hand: Lightning Helix
      cast Lightning Helix -> opp
      = me library 30
      = opp library 29
    """)


def test_what_others_discarded_isnt_what_you_discarded() -> None:
    name = new(
        "Test Fanatic",
        "Each player discards a card. If you discarded a card this way, draw a card.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      opp hand: Shock
      cast {name}
      = opp graveyard Shock
      = me library 30
    """)
    play(f"""
      me hand: {name}; Shock
      cast {name}
      = me library 29
    """)


def test_only_the_second_card_is_with_that() -> None:
    name = new(
        "Test Surveyor",
        "Look at the top five cards of your library. You may reveal a land card or a card with "
        "{X} in its mana cost from among them and put it into your hand. Put the rest on the "
        "bottom of your library in a random order.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me library: Shock; Shock; Swamp; Shock; Shock; Island
      cast {name} -> Swamp
      = me hand Swamp
    """)


def test_the_coin_that_is_flipped_later_decides_later() -> None:
    ron = meaning(
        "Whenever ~ attacks or blocks, flip a coin at end of combat. If you lose the flip, an "
        "opponent gains control of ~."
    )
    assert ron.index("EndCombat") < ron.index("FlipCoin") < ron.index("Stored")
    name = new(
        "Test Efreet",
        "Whenever ~ attacks or blocks, flip a coin at end of combat. If you lose the flip, an "
        "opponent gains control of ~.",
    )
    # Not before the damage, however it lands.
    play(f"""
      me: {name}
      attack {name}
      = opp life 18
    """)


def test_what_was_put_there_is_found_again_later() -> None:
    back = new(
        "Test Rally",
        "Return each creature card from your graveyard to the battlefield. Exile those creatures "
        "at the beginning of your next upkeep.",
        "Sorcery",
    )
    play(f"""
      me hand: {back}
      me graveyard: Hill Giant; Gray Ogre
      cast {back}
      = me board Gray Ogre; Hill Giant
      to my main
      = me board none
      = me exile Gray Ogre; Hill Giant
    """)
    once = new(
        "Test Race",
        "You may put a creature card from your hand onto the battlefield. It gains haste. "
        "Sacrifice it at the beginning of the next end step.",
        "Sorcery",
    )
    play(f"""
      me hand: {once}; Hill Giant
      cast {once} -> Hill Giant
      = me board Hill Giant
      to opp upkeep
      = me graveyard Hill Giant; {once}
    """)


def test_the_first_time_is_not_the_first_of_any_kind() -> None:
    # An earlier attack with less power isn't the first time.
    refused(
        "Whenever you attack with creatures with total power 12 or greater for the first time each "
        "turn, draw a card."
    )
    meaning("Whenever you attack for the first time each turn, draw a card.")


# ---- Who and what is meant ----


def test_another_player_is_somebody() -> None:
    name = new(
        "Test Well", "At the beginning of each other player's draw step, that player draws a card."
    )
    play(f"""
      me: {name}
      to opp main
      = opp hand 2 Wastes
      to my main
      = me hand Wastes
    """)


def test_mana_of_any_type_for_a_card_that_became_a_spell() -> None:
    name = new(
        "Test Thief",
        "Exile the top card of target opponent's library. You may cast that card for as long as it "
        "remains exiled, and mana of any type can be spent to cast that spell.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me lands: 4 Swamp; 3 Island; 1 Plains; 1 Forest
      opp library: Hill Giant
      cast {name}
      cast Hill Giant
      = me board Hill Giant
    """)
