"""Static abilities that change what players may do, and those of a few cards each.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import PARSER, meaning, new
from test_library import Table
from test_rules_statics import AURA, choosing, paid

from mtg_cards import Refused
from mtg_sim import types as T

BEARS, ELVES, GIANT = "Grizzly Bears", "Llanowar Elves", "Hill Giant"
PARSER.subtypes |= {"Giant", "Kithkin", "Jace"}


def is_tapped(t: Table, name: str) -> bool:
    return bool(t.the(name).tapped)


# ---- Untapping, haste, loyalty ----


# [CR 502.3]
def test_untapping_in_the_turns_of_others() -> None:
    muse = new(
        "Test Early Riser",
        "Untap all creatures you control during each other player's untap step.",
        "Artifact",
    )
    for mine in ([muse], []):
        t = Table([*mine, ELVES], theirs=["Birds of Paradise"], step="PrecombatMain")
        t.activate(ELVES)
        assert is_tapped(t, ELVES)
        t.to("End")
        t.to("Upkeep")
        assert t.game.observe(0).active == 1
        assert is_tapped(t, ELVES) == (not mine)


# [CR 302.6]
def test_abilities_that_need_no_haste() -> None:
    boots = new(
        "Test Slippers",
        "You may activate abilities of creatures you control as though those creatures had haste.",
        "Artifact",
    )
    for mine in ([boots], []):
        t = Table(mine, hand=[ELVES])
        t.cast(ELVES)
        assert bool(t.options(T.Activate, ELVES)) == bool(mine)
        # They still can't attack.
        while t.game.decision and t.game.decision.reason == "Priority":
            t.game.submit(T.Choose(0))
        d = t.game.decision
        assert d
        assert not isinstance(d.kind, T.DeclareAttackers) or not d.kind.options


# [CR 606.3]
def test_loyalty_in_answer_to_something() -> None:
    walker = new(
        "Test Quick Walker",
        "You may activate loyalty abilities of Test Quick Walker on any player's turn any time you "
        "could cast an instant.\n+1: You gain 2 life.",
        "Legendary Planeswalker — Jace",
        loyalty="3",
    )
    t = Table([walker], step="Upkeep")
    before = t.life()[0]
    t.activate(walker)
    assert t.life()[0] == before + 2
    assert not t.options(T.Activate, walker)  # Only once each turn all the same.


# ---- What can't be forced ----


# [CR 101.2]
@pytest.mark.parametrize("mine", [True, False])
def test_what_others_cannot_make_you_do(mine: bool) -> None:
    shield = new(
        "Test Guard 2",
        "Spells and abilities your opponents control can't cause you to discard cards or sacrifice "
        "permanents.",
        "Enchantment",
    )
    edict = new("Test Edict 2", "Each player sacrifices a creature.", "Sorcery")
    t = Table([BEARS], theirs=[GIANT, *([shield] if mine else [])], hand=[edict])
    t.cast(edict)
    assert BEARS not in t.names()  # What one does oneself is no matter.
    assert (GIANT in t.names(player=1)) == mine


# [CR 614.10, 500.7]
def test_an_extra_turn_that_is_skipped() -> None:
    nexus = new(
        "Test Nexus 2",
        "If a player would begin an extra turn, that player skips that turn instead.",
        "Artifact",
    )
    again = new("Test Again 3", "Take an extra turn after this one.", "Sorcery")
    for mine in ([nexus], []):
        t = Table(mine, hand=[again])
        t.cast(again)
        t.to("End")
        t.to("Upkeep")
        assert t.game.observe(0).active == (1 if mine else 0)


# ---- Tokens ----


# [CR 701.7b]
def test_tokens_besides_those() -> None:
    more = new(
        "Test Baker",
        "If you would create one or more tokens, instead create those tokens plus an additional Food "
        "token.",
        "Enchantment",
    )
    two = new("Test Pair 2", "Create two 1/1 white Kithkin creature tokens.", "Sorcery")
    t = Table([more], hand=[two])
    t.cast(two)
    assert t.names() == ["Food Token", "Kithkin Token", "Kithkin Token", more]


def test_one_of_each_token() -> None:
    maker = new(
        "Test Maker 2",
        "If you would create a Clue, Food, or Treasure token, instead create one of each.",
        "Artifact",
    )
    food = new("Test Two Foods", "Create two Food tokens.", "Sorcery")
    other = new("Test Blood", "Create a Blood token.", "Sorcery")
    t = Table([maker], hand=[food, other])
    t.cast(other)
    assert t.names() == ["Blood Token", maker]
    t.cast(food)
    assert t.names() == [
        "Blood Token",
        *["Clue Token"] * 2,
        *["Food Token"] * 2,
        maker,
        *["Treasure Token"] * 2,
    ]


def test_another_token_for_each_of_a_kind() -> None:
    cook = new(
        "Test Cook",
        "If you would create a Food token, instead create a Food token and a Treasure token.",
        "Enchantment",
    )
    food = new("Test Food Pair", "Create two Food tokens.", "Sorcery")
    t = Table([cook], hand=[food])
    t.cast(food)
    assert t.names() == ["Food Token", "Food Token", cook, "Treasure Token", "Treasure Token"]


# ---- Costs ----


# [CR 118.9]
def test_life_for_the_top_of_the_library() -> None:
    citadel = new(
        "Test Citadel",
        "You may look at the top card of your library any time.\n"
        "You may play lands and cast spells from the top of your library. If you cast a spell this "
        "way, pay life equal to its mana value rather than pay its mana cost.",
        "Artifact",
    )
    t = Table([citadel], library={GIANT: 10})
    d = t.game.decision
    assert d
    assert isinstance(d.kind, T.ChooseOne)
    [i] = [i for i, o in enumerate(d.kind.options) if isinstance(o, T.Cast)]
    life = t.life()[0]
    t.game.submit(T.Choose(i))
    t.settle()
    assert t.names() == [GIANT, citadel]
    assert t.life()[0] == life - 4
    assert paid(t) == 0


def test_abilities_that_aim_at_it_cost_more() -> None:
    warden = new(
        "Test Warden 3",
        "Abilities your opponents activate that target a creature you control cost {2} more to "
        "activate.",
        "Enchantment",
    )
    tapper = new("Test Tapper", "{1}: Tap target creature.", "Artifact")
    for whose, cost in ((GIANT, 3), (BEARS, 1)):
        t = Table([tapper, BEARS], theirs=[warden, GIANT])
        t.activate(tapper, whose)
        assert is_tapped(t, whose)
        assert paid(t) == cost


def test_each_other_spell_costs_more() -> None:
    sphere = new(
        "Test Damper",
        "Each spell a player casts costs {1} more to cast for each other spell that player has cast "
        "this turn.",
        "Artifact",
    )
    t = Table([sphere], hand=[ELVES, ELVES])
    t.cast(ELVES)
    assert paid(t) == 1
    t.cast(ELVES)
    assert paid(t) == 3


def test_equipment_for_the_colorless() -> None:
    blade = new(
        "Test Ghost Blade",
        "Test Ghost Blade's equip ability costs {2} less to activate if it targets a colorless "
        "creature.\nEquip {3}",
        "Artifact — Equipment",
    )
    for whose, cost in (("Ornithopter", 1), (BEARS, 3)):
        t = Table([blade, "Ornithopter", BEARS])
        t.activate(blade, whose)
        assert paid(t) == cost


# ---- Card types ----


def test_a_card_type_that_is_chosen() -> None:
    key = new(
        "Test Key 2",
        "As Test Key 2 enters, choose artifact, creature, enchantment, instant, or sorcery.\n"
        "Spells you cast of the chosen type cost {1} less to cast.",
        "Artifact",
    )
    t = Table(hand=[key, GIANT, "Divination"])
    choosing(t, key, "Creature")
    t.settle()
    start = paid(t)
    t.cast(GIANT)
    assert paid(t) == start + 3
    t.cast("Divination")
    assert paid(t) == start + 6


# ---- Numbers, and what was done ----


# [CR 107.4e, 202.1]
def test_symbols_in_a_mana_cost() -> None:
    light = new(
        "Test Radiance 2",
        "Each creature you control gets +1/+1 for each green mana symbol in its mana cost.",
        "Enchantment",
    )
    t = Table([light, "Kalonian Tusker", BEARS, GIANT])
    assert (t.size("Kalonian Tusker"), t.size(BEARS), t.size(GIANT)) == ((5, 5), (3, 3), (3, 3))


def test_what_was_looked_at_this_turn() -> None:
    phantasm = new(
        "Test Phantasm",
        "Defender\nAs long as you've scried or surveilled this turn, Test Phantasm gets +1/+0 and can "
        "attack as though it didn't have defender.",
    )
    seer = new("Test Seer", "Scry 1.", "Sorcery")
    t = Table([phantasm], hand=[seer])
    assert t.size(phantasm) == (2, 2)
    t.cast(seer)
    assert t.size(phantasm) == (3, 2)
    life = t.life()[1]
    t.attack(phantasm)
    assert t.life()[1] == life - 3


def test_counters_that_were_put_this_turn() -> None:
    proud = new(
        "Test Proud",
        "As long as you've put one or more +1/+1 counters on a creature this turn, Test Proud has "
        "lifelink.",
    )
    growth = new("Test Small Growth", "Put a +1/+1 counter on target creature.", "Sorcery")
    t = Table([proud, ELVES], hand=[growth])
    assert "Lifelink" not in t.keywords(proud)
    t.cast(growth, ELVES)
    assert "Lifelink" in t.keywords(proud)


# [CR 601.3]
def test_too_early_in_the_game() -> None:
    late = new(
        "Test Late 2",
        "You can't cast Test Late 2 during your first, second, or third turns of the game.",
    )
    t = Table(hand=[late])  # The fifth turn of the game is the third of whoever began.
    assert not t.options(T.Cast, late)
    for _ in range(2):
        t.to("End")
        t.to("PrecombatMain")
    assert t.options(T.Cast, late)


def test_only_from_the_graveyard() -> None:
    knight = new(
        "Test Dead", "You may cast this card from your graveyard, but not from anywhere else."
    )
    assert not Table(hand=[knight]).options(T.Cast, knight)
    t = Table(graveyard=[knight])
    t.cast(knight)
    assert t.names() == [knight]


# ---- Combat ----


# [CR 508.1c]
def test_one_condition_within_another() -> None:
    flail = new(
        "Test Flail",
        "As long as Test Flail is attached to a creature, your opponents can't cast spells during "
        "your turn.\nEquip {1}",
        "Artifact — Equipment",
    )
    t = Table([flail, BEARS], their_hand=["Shock"])

    def they_can() -> bool:
        t.game.submit(T.Choose(0))
        d = t.game.decision
        assert d
        assert d.player == 1
        return bool(t.options(T.Cast, "Shock"))

    assert they_can()
    t = Table([flail, BEARS], their_hand=["Shock"])
    t.activate(flail, BEARS)
    assert not they_can()


# [CR 702.14c]
def test_neither_wings_nor_islands() -> None:
    tide = new(
        "Test Tide 2",
        "Creatures without flying or islandwalk can't attack.",
        "Enchantment",
    )
    walker = new("Test Swimmer", "Islandwalk")
    other = new("Test Wader", "Swampwalk")
    t = Table([tide, walker, other, BEARS, "Serra Angel"])
    while t.game.decision and t.game.decision.reason != "Attackers":
        t.game.submit(T.Choose(0))
    d = t.game.decision
    assert d
    assert isinstance(d.kind, T.DeclareAttackers)
    names = {c.id: c.name for c in t.cards()}
    assert {names[a] for a in d.kind.options} == {walker, "Serra Angel"}


# [CR 607.2d]
def test_a_number_that_is_chosen() -> None:
    counter = new(
        "Test Counter of Things",
        "As Test Counter of Things enters, choose a number between 1 and 5.\n"
        "Whenever you cast a spell with mana value, power, or toughness equal to the chosen number, "
        "you gain 1 life.",
        "Artifact",
    )
    for n in (2, 3, 4, 5):
        t = Table(hand=[counter, GIANT, BEARS])
        t.game.submit(T.Choose(t.options(T.Cast, counter)[0]))
        while t.game.decision and not isinstance(t.game.decision.kind, T.AskNumber):
            if t.game.decision.reason == "Priority":
                t.game.submit(T.Choose(0))
            else:
                t.answer([], True, False)
        t.game.submit(T.Number(n))
        t.settle()
        start = t.life()[0]
        t.cast(GIANT)  # A 3/3 for four mana.
        found = [t.life()[0] - start]
        t.cast(BEARS)
        expected = [int(n in (3, 4)), int(n in (3, 4)) + int(n == 2)]
        assert [*found, t.life()[0] - start] == expected


# [CR 108.3]
def test_what_is_somebody_elses() -> None:
    thief = new(
        "Test Hoarder",
        "As long as you control a creature you don't own, Test Hoarder gets +2/+2.",
        power="1",
        toughness="1",
    )
    theft = new("Test Theft 2", "Gain control of target creature.", "Sorcery")
    t = Table([thief, BEARS], theirs=[GIANT], hand=[theft])
    assert t.size(thief) == (1, 1)
    t.cast(theft, GIANT)
    assert t.size(thief) == (3, 3)


# [CR 508.1a]
def test_stronger_for_each_attack() -> None:
    fury = new(
        "Test Fury 2",
        "Each creature you control gets +1/+0 for each time it has attacked this turn.",
        "Enchantment",
    )
    t = Table([fury, BEARS, ELVES])
    t.attack(BEARS)
    assert t.size(BEARS) == (3, 2)
    assert t.size(ELVES) == (1, 1)


# [CR 103.4]
def test_less_than_half_of_their_life() -> None:
    angel = new(
        "Test Merciless One",
        "Test Merciless One gets +3/+3 for each opponent whose life total is less than half their "
        "starting life total.",
        power="4",
        toughness="4",
    )
    drain = new("Test Drain 2", "Target opponent loses 10 life.", "Sorcery")
    prick = new("Test Prick 2", "Target opponent loses 1 life.", "Sorcery")
    t = Table([angel], hand=[drain, prick])
    t.cast(drain)
    assert t.size(angel) == (4, 4)  # Exactly half isn't less.
    t.cast(prick)
    assert t.size(angel) == (7, 7)


# [CR 508.1b]
def test_the_one_with_the_most_life() -> None:
    bold = new(
        "Test Bold One",
        "Whenever Test Bold One attacks a player, if no opponent has more life than that player, you "
        "gain 5 life.",
    )
    t = Table([bold])
    before = t.life()[0]
    t.attack(bold)
    # They have the most among your opponents, whatever you have.
    assert t.life()[0] == before + 5


# [CR 702.21a]
@pytest.mark.parametrize("toys", [0, 1, 2])
def test_ward_for_what_there_is(toys: int) -> None:
    guarded = new(
        "Test Guarded One",
        "Test Guarded One has ward {X}, where X is the number of artifacts you control.",
    )
    toy = new("Test Guard 2 Toy", "Test Guard 2 Toy enters tapped.", "Artifact")
    zap = new("Test Unwarded Zap", "Destroy target creature.", "Instant", mana_cost="{B}")
    t = Table(theirs=[guarded, *[toy] * toys], hand=[zap])
    t.cast(zap, guarded)
    assert paid(t) == 1 + toys
    assert guarded not in t.names(player=1)
    t = Table(theirs=[guarded, *[toy] * toys], hand=[zap])
    t.cast(zap, guarded, yes=False)
    assert guarded in t.names(player=1)  # Even {0} has to be paid. [CR 118.5]


# [CR 303.4b]
def test_another_aura_on_it() -> None:
    face = new(
        "Test Face",
        "Enchant creature\nEnchanted creature gets +2/+2.\n"
        "As long as another Aura is attached to enchanted creature, it has first strike.",
        AURA,
    )
    plain = new("Test Ribbon", "Enchant creature\nEnchanted creature gets +0/+1.", AURA)
    t = Table([BEARS, GIANT], hand=[face, plain, plain])
    t.cast(face, BEARS)
    t.cast(plain, GIANT)
    assert "FirstStrike" not in t.keywords(BEARS)
    t.cast(plain, BEARS)
    assert "FirstStrike" in t.keywords(BEARS)
    assert "FirstStrike" not in t.keywords(GIANT)


# [CR 301.5, 301.5c]
def test_clues_that_can_be_worn() -> None:
    proof = new(
        "Test Proof",
        "When Test Proof enters, create two Clue tokens.\n"
        'Clues you control are Equipment in addition to their other types and have "Equipped creature '
        'gets +2/+0" and equip {2}.',
        "Enchantment",
    )
    t = Table([BEARS, ELVES], hand=[proof])
    t.cast(proof)
    assert t.names().count("Clue Token") == 2
    t.activate("Clue Token", BEARS, nth=1)  # The other ability draws a card.
    assert t.size(BEARS) == (4, 2)
    assert t.size(ELVES) == (1, 1)


# [CR 105.2]
def test_the_most_common_color() -> None:
    djinn = new(
        "Test Djinn 2",
        "Test Djinn 2 gets -2/-2 as long as green is the most common color among all permanents or is tied "
        "for most common.",
        power="5",
        toughness="5",
        mana_cost="{R}",
    )
    for others, size in (([], (5, 5)), ([ELVES], (3, 3)), ([ELVES, GIANT], (5, 5))):
        assert Table([djinn, *others]).size(djinn) == size


# [CR 118.12, 202.1]
@pytest.mark.parametrize("pays", [True, False])
def test_its_own_mana_cost(pays: bool) -> None:
    flux = new(
        "Test Flux 2",
        'Enchant creature\nEnchanted creature has "At the beginning of your upkeep, sacrifice this '
        'creature unless you pay its mana cost."',
        AURA,
    )
    t = Table([GIANT, BEARS], hand=[flux])
    t.cast(flux, GIANT)
    t.to("Upkeep")  # Of the other player.
    t.to("End")
    t.to("Upkeep", yes=pays)
    t.settle(yes=pays)
    assert paid(t) == (4 if pays else 0)
    assert (GIANT in t.names()) == pays
    assert BEARS in t.names()


# [CR 702.16b]
def test_protection_from_the_colors_that_you_have() -> None:
    guest = new(
        "Test Guest", "Test Guest has protection from each color among permanents you control."
    )
    bolt = new("Test Red Bolt", "Destroy target creature.", "Instant", mana_cost="{R}")
    for mine, safe in (([GIANT], True), ([ELVES], False)):
        t = Table([guest, *mine], hand=[bolt])
        t.cast(bolt, *([] if safe else [guest]))
        assert (guest in t.names()) == safe
        assert (mine[0] in t.names()) != safe


# [CR 607.2d]
def test_a_creature_that_is_chosen() -> None:
    guard = new(
        "Test Loyal Guard",
        "As this creature enters, choose another creature you control.\n"
        "Sacrifice this creature: The chosen creature gains indestructible until end of turn.",
    )
    doom = new("Test Doom for All", "Destroy all creatures.", "Sorcery")
    t = Table([BEARS, GIANT], hand=[guard, doom])
    t.cast(guard, BEARS)
    t.activate(guard)
    t.cast(doom)
    assert BEARS in t.names()
    assert GIANT not in t.names()


# [CR 614.1c]
def test_counters_for_the_creatures_of_the_chosen_opponent() -> None:
    sad = new(
        "Test Sad One",
        "As Test Sad One enters, choose an opponent. Test Sad One enters with a -1/-1 counter on it for "
        "each creature that player controls.",
        power="6",
        toughness="6",
    )
    for theirs, size in (([], 6), ([BEARS, GIANT], 4)):
        t = Table([ELVES], theirs=theirs, hand=[sad])
        t.cast(sad)
        assert t.size(sad) == (size, size)


# [CR 614.12a]
@pytest.mark.parametrize("shown", [True, False])
def test_shown_or_there_already(shown: bool) -> None:
    pupil = new(
        "Test Pupil",
        "As Test Pupil enters, you may reveal a Giant card from your hand. If you do or if you control a "
        "Giant, Test Pupil enters with a +1/+1 counter on it.",
        power="1",
        toughness="1",
    )
    for there, held, size in (
        ([GIANT], [], 2),
        ([GIANT], [GIANT], 2),
        ([], [GIANT], 2 if shown else 1),
        ([BEARS], [BEARS], 1),
    ):
        t = Table(there, hand=[pupil, *held])
        t.cast(pupil, yes=shown)
        assert t.size(pupil) == (size, size)


# [CR 702.16b]
def test_protection_from_odd_or_even() -> None:
    odd = new(
        "Test Odd One",
        "As Test Odd One enters, choose odd or even.\n"
        "Test Odd One has protection from each mana value of the chosen quality.",
    )
    three = new("Test Three 2", "Destroy target creature.", "Instant", mana_cost="{2}{B}")
    for word in ("odd", "even"):
        t = Table([ELVES], hand=[odd, three])
        choosing(t, odd, f"index={int(word == 'even')}")
        t.settle()
        if word == "odd":
            t.cast(three)  # The Elves are the only target.
            assert ELVES not in t.names()
        else:
            t.cast(three, odd)
        assert (odd in t.names()) == (word == "odd")


# [CR 614.1c, 702.33]
def test_cards_milled_as_it_enters() -> None:
    leech = new(
        "Test Leech",
        "Kicker {U}\nAs Test Leech enters, if it was kicked, mill four cards.",
    )
    for kicked in (True, False):
        t = Table(hand=[leech])
        t.cast(leech, kicked=kicked)
        assert len(t.cards("graveyard")) == (4 if kicked else 0)


# [CR 107.1c, 607.2d]
def test_haste_or_tapped_by_parity() -> None:
    rule = new(
        "Test Prerogative",
        "As this enchantment enters, choose odd or even. (Zero is even.)\n"
        "Each creature with mana value of the chosen quality has haste.\n"
        "Each creature without mana value of the chosen quality enters tapped.",
        "Enchantment",
    )
    for index, fast, slow in ((0, ELVES, GIANT), (1, GIANT, ELVES)):  # One mana, and four.
        t = Table(hand=[rule, ELVES, GIANT])
        choosing(t, rule, f"index={index}")
        t.settle()
        t.cast(ELVES)
        t.cast(GIANT)
        assert "Haste" in t.keywords(fast)
        assert "Haste" not in t.keywords(slow)
        assert is_tapped(t, slow)
        assert not is_tapped(t, fast)


# [CR 201.2]
def test_what_there_is_already() -> None:
    full = new(
        "Test Full Market",
        "Players can't cast spells with the same name as a nontoken permanent.\n"
        "Players can't play nonbasic lands with the same name as a nontoken permanent.",
        "Enchantment",
    )
    t = Table([full, BEARS, "Mutavault"], hand=[BEARS, GIANT, "Mutavault", "Forest"])
    assert not t.options(T.Cast, BEARS)
    assert t.options(T.Cast, GIANT)
    assert not t.options(T.PlayLand, "Mutavault")
    assert t.options(T.PlayLand, "Forest")


# [CR 305.2]
def test_a_creature_or_a_land() -> None:
    jockey = new(
        "Test Jockey",
        "You can't cast Test Jockey if you've played a land this turn.\n"
        "You can't play lands if Test Jockey was cast this turn.",
    )
    t = Table(hand=[jockey, "Forest"])
    assert t.options(T.Cast, jockey)
    t.cast(jockey)
    assert not t.options(T.PlayLand, "Forest")
    t = Table(hand=[jockey, "Forest"])
    t.land("Forest")
    assert not t.options(T.Cast, jockey)
    assert Table([jockey], hand=["Forest"]).options(T.PlayLand, "Forest")


# [CR 702.16b]
def test_the_one_number_that_hurts() -> None:
    scarred = new(
        "Test Unscarred",
        "As Test Unscarred enters, choose 2, 3, or 4 at random.\n"
        "Test Unscarred has protection from each mana value other than the chosen number.",
    )
    hits = {
        n: new(
            f"Test Hit {n}", "Destroy target creature.", "Instant", mana_cost=f"{{{n - 1}}}{{B}}"
        )
        for n in (2, 3, 4, 5)
    }
    t = Table(hand=[scarred, *hits.values()])
    t.cast(scarred)
    assert [bool(t.options(T.Cast, name)) for name in hits.values()].count(True) == 1
    assert not t.options(T.Cast, hits[5])


# [CR 101.2]
@pytest.mark.parametrize("fights", [True, False])
def test_fighting_or_casting(fights: bool) -> None:
    arbiter = new(
        "Test Arbiter",
        "Each opponent who attacked with a creature this turn can't cast spells.",
        "Enchantment",
    )
    # Theirs, on my turn.
    t = Table([BEARS], theirs=[arbiter], hand=[ELVES])
    assert t.options(T.Cast, ELVES)
    if fights:
        t.attack(BEARS)
    t.to("PostcombatMain")
    assert bool(t.options(T.Cast, ELVES)) == (not fights)


# [CR 101.2]
def test_who_has_more_than_you() -> None:
    ward = new(
        "Test Ward of Things",
        "Each opponent who controls more creatures than you can't cast creature spells. The same is true "
        "for artifacts and enchantments.\n"
        "Each opponent who controls more lands than you can't play lands.",
        "Artifact",
    )
    ring = new("Test Plain Ring", "Test Plain Ring enters tapped.", "Artifact")
    for mine, creature, land in (
        ([], True, True),
        ([BEARS], False, True),
        (["Forest"], True, False),
    ):
        t = Table(mine, theirs=[ward], hand=[ELVES, ring, "Forest"])
        assert bool(t.options(T.Cast, ELVES)) == creature
        assert t.options(T.Cast, ring)
        assert bool(t.options(T.PlayLand, "Forest")) == land


# [CR 205.3g]
def test_one_ability_for_each_kind() -> None:
    golem = new(
        "Test Many Golem",
        "Test Many Golem has trample as long as you control a Giant, haste as long as you control an "
        "Island, and flying as long as you control a Kithkin.",
    )
    assert {"Trample", "Haste"} <= set(Table([golem, GIANT]).keywords(golem))
    assert "Flying" not in Table([golem, GIANT]).keywords(golem)
    assert "Trample" not in Table([golem, BEARS]).keywords(golem)


# [CR 604.3, 604.3a]
def test_what_it_is_in_every_zone() -> None:
    many = new("Test Many Kinds", "Test Many Kinds is also a Kithkin, Bear, and Giant.")
    colorful = new("Test Colorful One", "Test Colorful One is all colors.")
    giants = new(
        "Test Giant Call", "Return target Giant card from your graveyard to your hand.", "Sorcery"
    )
    blues = new(
        "Test Blue Call", "Return target blue card from your graveyard to your hand.", "Sorcery"
    )
    t = Table(hand=[giants, blues], graveyard=[many, colorful, BEARS])
    t.cast(giants)
    assert t.names("hand") == [blues, many]
    t.cast(blues)
    assert t.names("hand") == [colorful, many]


@pytest.mark.parametrize(
    "text",
    [
        "Untap all creatures you control during each other player's upkeep.",
        "Untap all creatures you control during each other player's untap step if they can.",
        "You may activate abilities of creatures you control as though those creatures had flying.",
        "Spells and abilities your opponents control can't cause you to lose life.",
        "If you would create one or more tokens, instead create those tokens plus a surprise.",
        "If you would create a Clue or Food token, instead create one of a kind.",
        "If you would create a Food token, instead create one of each.",
        "If an opponent would begin an extra turn, you skip that turn instead.",
        "Abilities your opponents activate that target a friend of yours cost {2} more to activate.",
        "Each creature you control gets +1/+1 for each purple mana symbol in its mana cost.",
        "As long as you've scried or sung this turn, this creature gets +1/+0.",
        "Spells you cast of the chosen type cost {1} less to cast.",
        "Ninjutsu costs cost their controllers {2} less.",
        "Creatures without flying or lavawalk can't attack.",
        "As ~ enters, choose a number.\nSpells with mana value equal to the chosen number can't be cast.",
        "Whenever you cast a spell with mana value equal to the chosen number, draw a card.",
        "Each creature you control gets +1/+0 for each time it has blocked or been late this turn.",
        "You may cast this card from your graveyard, but not from your hand.",
    ],
)
def test_words_that_are_not_known(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)
