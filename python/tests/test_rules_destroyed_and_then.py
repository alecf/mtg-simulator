"""Destruction that something follows from, and combat and life in the words of single cards.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import asked, meaning, new, refused
from test_keywords_paid import Paying
from test_library import OPPONENT, Table
from test_rules_attacking_and_blocking import block, swing, until

from mtg_sim import types as T

SPELL = "Instant"
SORCERY = "Sorcery"
AURA = "Enchantment"
ME = T.Player(0)
BOLT = "Lightning Bolt"


@pytest.mark.parametrize(
    ("text", "types", "expected"),
    [
        (
            "Whenever a creature an opponent controls is dealt excess noncombat damage, draw a card.",
            "Creature",
            "Excess(what: [Type(Creature), ControlledBy(Opponents)], combat: Some(false))",
        ),
        (
            "{T}: Draw a card. You can't activate this ability during combat.",
            "Creature",
            "only_if: Not(Combat(during: true))",
        ),
    ],
)
def test_words(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # As much as what?
        ("You gain that much life.", SPELL),
        ("Create that many 1/1 green Insect creature tokens.", SPELL),
        ("Sacrifice a permanent for each 1 life you lost.", SPELL),
        ("~ deals damage equal to the excess to any target other than that permanent.", SPELL),
        # Nobody dealt damage to them, or cast anything.
        ("That player discards cards equal to the damage.", SPELL),
        ("They can't attack you or planeswalkers you control this turn.", SPELL),
        # There is no fight that it could come before.
        (
            "Draw a card. The creature you control gets +2/+2 until end of turn before it fights if you "
            "control a creature with power 4 or greater.",
            SORCERY,
        ),
        (
            "Choose another attacking creature with lesser power. That creature gains flying until end of turn.",
            SPELL,
        ),
    ],
)
def test_refused(text: str, types: str) -> None:
    refused(text, types)


def test_as_many_as_were_removed() -> None:
    ant = new(
        "Later Ant",
        "Whenever you draw a card, put a +1/+1 counter on Later Ant.\n{2}{G}, Remove any number of +1/+1 "
        "counters from Later Ant: Create that many 1/1 green Elf creature tokens.",
    )
    two = new("Later Two Cards", "Draw two cards.", SORCERY)
    for n in (0, 1, 2):
        t = Paying([ant], [two])
        t.cast(two)
        assert t.size(ant) == (4, 4)
        t.x = n
        t.activate(ant)
        assert t.size(ant) == (4 - n, 4 - n)
        assert len(t.names()) == 1 + n


def test_as_many_as_were_sacrificed() -> None:
    skin = new(
        "Later Skin",
        "{2}, Sacrifice another creature: Put a +1/+1 counter on Later Skin.\nAt the beginning of your end "
        "step, if you sacrificed one or more permanents this turn, Later Skin deals that much damage to "
        "any target.",
    )
    t = Table([skin, "Gray Ogre", "Hill Giant"])
    t.activate(skin, "Gray Ogre")
    t.activate(skin)
    t.to("End", OPPONENT)
    assert t.life() == (20, 18)
    t = Table([skin, "Gray Ogre"])
    t.to("End")
    assert t.life() == (20, 20)


NEW_LAND = (
    "Destroy all nonbasic lands. For each land destroyed this way, its controller may search their "
    "library for a basic land card and put it onto the battlefield. Then each player who searched their "
    "library this way shuffles."
)


def test_another_land_for_each() -> None:
    ashes = new("Later Ashes", NEW_LAND, SORCERY)
    gate = new("Later Gate", "{T}: Add {C}.", "Land")
    firm = new("Later Rock", "Indestructible\n{T}: Add {C}.", "Land")
    t = Table([gate], [ashes], [gate, firm])
    t.cast(ashes, "Plains", "Forest")
    assert t.names() == []
    # Nobody searches for what wasn't destroyed.
    assert t.names(player=1) == [firm]
    assert len(t.cards()) == 26
    assert len(t.cards(player=1)) == 27
    assert (t.drawn(), t.drawn(1)) == (1, 1)
    t = Table([gate], [ashes], [gate])
    t.cast(ashes, yes=False)
    assert (len(t.cards()), t.drawn()) == (25, 0)


def test_something_else_from_the_library() -> None:
    whim = new(
        "Later Whim",
        "Destroy X target artifacts and/or creatures. For each permanent destroyed this way, its "
        "controller reveals cards from the top of their library until an artifact or creature card is "
        "revealed and exiles that card. Those players put the exiled cards onto the battlefield, then "
        "shuffle.",
        SORCERY,
        mana_cost="{X}{R}",
    )
    firm = new("Later Firm", "Indestructible")
    t = Paying(["Gray Ogre"], [whim], [firm], library={"Hill Giant": 2, "Forest": 9})
    t.x = 2
    t.cast(whim, "Gray Ogre", firm)
    # What wasn't destroyed gives nothing, and the lands stay where they are.
    assert t.names() == ["Hill Giant"]
    assert t.names(player=1) == [firm]
    assert t.game.observe(0).players[0].library_size == 10
    assert t.names("exile") == []


FLOURISH = (
    "Destroy target artifact or creature you don't control. If that permanent is destroyed this way, its "
    "controller exiles cards from the top of their library until they exile a nonland card, then they may "
    "cast that card without paying its mana cost."
)


def test_another_spell_for_it() -> None:
    flourish = new("Later Flourish", FLOURISH, SPELL)
    firm = new("Later Firm", "Indestructible")
    t = Table([], [flourish], ["Gray Ogre"])
    t.cast(flourish, "Gray Ogre")
    assert t.names(player=1) == []
    # There is no such card in their library, and all of it is exiled.
    assert t.drawn(1) == 40
    t = Table([], [flourish], [firm])
    t.cast(flourish, firm)
    assert t.names(player=1) == [firm]
    assert t.drawn(1) == 0


def test_fed_by_planeswalkers() -> None:
    spell = new(
        "Later Elder",
        "Destroy any number of target planeswalkers. Choose a planeswalker you control. Put two loyalty "
        "counters on it for each planeswalker destroyed this way.",
        SORCERY,
    )
    walker = {"types": "Legendary Planeswalker", "loyalty": "3"}
    mine = new("Later Mine", "+1: You gain 1 life.", **walker)
    first = new("Later First", "+1: You gain 1 life.", **walker)
    second = new("Later Second", "+1: You gain 1 life.", **walker)
    t = Table([mine], [spell], [first, second])
    t.cast(spell, first, second)
    assert t.names(player=1) == []
    assert dict(t.the(mine).counters)["loyalty"] == 7


def test_no_regeneration_for_creatures() -> None:
    storm = new(
        "Later Storm",
        "Destroy all lands or all creatures. Creatures destroyed this way can't be regenerated.",
        SORCERY,
    )
    troll = new("Later Troll", "{G}: Regenerate Later Troll.")
    t = Table([], [storm], [troll, "Gray Ogre"])
    text = meaning(
        "Destroy all lands or all creatures. Creatures destroyed this way can't be regenerated.",
        SORCERY,
    )
    assert "Destroy(All([Type(Land)]))" in text and "DestroyForGood(" in text
    t.cast(storm)
    # Either the one or the other, but not both.
    lands = sum(
        c.name in ("Plains", "Island", "Swamp", "Mountain", "Forest") for c in t.cards(player=1)
    )
    assert (lands, len(t.names(player=1))) in ((0, 2), (25, 0))


def test_excess_goes_on() -> None:
    fury = new(
        "Later Fury",
        "Whenever a creature an opponent controls is dealt excess noncombat damage, Later Fury deals "
        "damage equal to the excess to any target other than that permanent.",
    )
    t = Table([fury], [BOLT], ["Runeclaw Bear"])
    t.cast(BOLT, "Runeclaw Bear", OPPONENT)
    assert t.life() == (20, 19)
    # In combat that isn't so.
    t = Table([fury, "Hill Giant"], [], ["Runeclaw Bear"])
    swing(t, "Hill Giant")
    until(t, "Blockers")
    t.game.submit(block(t, {"Runeclaw Bear": "Hill Giant"}))
    t.to("PostcombatMain")
    assert t.life() == (20, 20)


def test_spells_before_that_one() -> None:
    tower = new(
        "Later Tower",
        "Whenever an instant or sorcery spell is cast during your turn, Later Tower deals damage to any "
        "target equal to 1 plus the number of instant and sorcery spells cast before that spell this turn.",
        "Artifact",
    )
    gain = new("Later Gain", "You gain 1 life.", SPELL)
    t = Table([tower], [gain, gain])
    t.cast(gain, OPPONENT)
    assert t.life() == (21, 19)
    t.cast(gain, OPPONENT)
    assert t.life() == (22, 17)


def test_a_spell_that_deals_damage() -> None:
    commando = new(
        "Later Commando",
        "Whenever an instant or sorcery spell you control deals damage, create a 1/1 red Soldier creature "
        "token.",
    )
    sweep = new(
        "Later Sweep", "Later Sweep deals 1 damage to each creature and each player.", SORCERY
    )
    gain = new("Later Gain", "You gain 1 life.", SPELL)
    t = Table([commando, "Hill Giant"], [sweep, gain], ["Gray Ogre"])
    t.cast(sweep)
    # Once, though it is dealt to five.
    assert len(t.names()) == 3
    t.cast(gain)
    assert len(t.names()) == 3


def test_a_permanent_for_each_life() -> None:
    tomb = new(
        "Later Tomb",
        "You don't lose the game for having 0 or less life.\nWhenever you lose life, sacrifice a permanent "
        "for each 1 life you lost.",
        "Artifact",
    )
    t = Table([tomb], [BOLT, BOLT])
    before = len(t.cards())
    t.cast(BOLT, ME)
    assert len(t.cards()) == before - 3
    t.cast(BOLT, OPPONENT)
    assert len(t.cards()) == before - 3


def test_if_nobody_lost_any() -> None:
    blitz = new(
        "Later Blitz",
        "At the beginning of your end step, target opponent loses life equal to the life that player lost "
        "this turn. If no life is lost this way, you gain 5 life.",
    )
    t = Table([blitz], [BOLT])
    t.cast(BOLT, OPPONENT)
    t.to("End")
    assert t.life() == (20, 14)
    t = Table([blitz])
    t.to("End")
    assert t.life() == (25, 20)


PUNCH = (
    "Target creature you control fights target creature you don't control.\nFerocious — The creature you "
    "control gets +2/+2 until end of turn before it fights if you control a creature with power 4 or "
    "greater."
)


def test_stronger_before_the_fight() -> None:
    punch = new("Later Punch", PUNCH, SORCERY)
    four = new("Later Four", "Vigilance", power="4", toughness="4")
    t = Table(["Runeclaw Bear", four], [punch], ["Hill Giant"])
    t.cast(punch, "Runeclaw Bear", "Hill Giant")
    assert t.names(player=1) == []
    assert t.names() == [four, "Runeclaw Bear"]
    t = Table(["Runeclaw Bear"], [punch], ["Hill Giant"])
    t.cast(punch, "Runeclaw Bear", "Hill Giant")
    assert t.names(player=1) == ["Hill Giant"]
    assert t.names() == []


def test_roused_if_it_is_strong() -> None:
    fury = new(
        "Later Ent",
        "Put a +1/+1 counter on target creature you control if its power is 4 or greater. Then that "
        "creature gets +1/+1 until end of turn and fights target creature you don't control.",
        SORCERY,
    )
    four = new("Later Four", "Vigilance", power="4", toughness="4")
    six = new("Later Six", "Vigilance", power="1", toughness="6")
    t = Table([four], [fury], [six])
    t.cast(fury, four, six)
    assert t.names(player=1) == []
    assert t.size(four) == (6, 6)
    t = Table(["Hill Giant"], [fury], [six])
    t.cast(fury, "Hill Giant", six)
    assert t.names(player=1) == [six]
    assert t.size("Hill Giant") == (4, 4)


def test_as_many_as_that_player_has() -> None:
    jurin = new(
        "Later Jurin",
        "Whenever Later Jurin attacks, each creature you control attacking a player gets +1/+0 until end "
        "of turn for each creature that player controls.",
    )
    t = Table([jurin, "Gray Ogre"], [], ["Hill Giant", "Runeclaw Bear"])
    t.attack(jurin, "Gray Ogre")
    assert t.life() == (20, 12)
    t = Table([jurin, "Gray Ogre"])
    t.attack(jurin)
    assert t.life() == (20, 18)


def test_a_permanent_of_their_choice() -> None:
    griffin = new(
        "Later Griffin",
        "Whenever Later Griffin deals combat damage to a player, destroy target nonland permanent of that "
        "player's choice that one of your opponents controls.",
    )
    t = Table([griffin], [], ["Hill Giant", "Gray Ogre"])
    asks: list[int] = []
    swing(t, griffin)
    for _ in range(60):
        d = asked(t.game)
        if t.game.observe(0).step == "PostcombatMain":
            break
        if d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            if isinstance(d.kind, T.SelectObjects) and d.reason != "Blockers":
                asks.append(d.player)
            t.answer(["Gray Ogre"] if isinstance(d.kind, T.SelectObjects) else [], True, False)
    assert asks == [1]
    assert t.names(player=1) == ["Hill Giant"]


def test_they_stay_away() -> None:
    keep = new(
        "Later Keep",
        "Whenever an opponent casts a spell, they can't attack you or planeswalkers you control this turn.",
        AURA,
    )
    ogre = "Gray Ogre"
    gain = new("Later Gain", "You gain 1 life.", SPELL)
    t = Table([ogre], [], [keep])
    assert until(t, "Attackers").allows(T.Attack({t.the(ogre).id: OPPONENT}))
    t = Table([ogre], [gain], [keep])
    t.cast(gain)
    assert not until(t, "Attackers").allows(T.Attack({t.the(ogre).id: OPPONENT}))


def test_from_the_hand() -> None:
    gates = new(
        "Later Gates",
        "When Later Gates enters, you gain 1 life.\n{4}: Put this card from your hand onto the battlefield.",
        "Land",
    )
    sneak = new(
        "Later Sneak",
        "{2}, Return an unblocked attacking creature you control to its owner's hand: Put this card from "
        "your hand onto the battlefield tapped and attacking.",
        power="5",
        toughness="5",
    )
    t = Table([], [gates])
    t.activate(gates)
    assert t.names() == [gates]
    assert t.life() == (21, 20)
    assert not t.the(gates).tapped
    t = Table(["Gray Ogre"], [sneak])
    assert not t.options(T.Activate, sneak)
    swing(t, "Gray Ogre")
    t.to("DeclareBlockers")
    t.activate(sneak)
    t.to("PostcombatMain")
    assert t.names() == [sneak]
    assert t.names("hand") == ["Gray Ogre"]
    assert t.life() == (20, 15)


def test_not_during_combat() -> None:
    djinn = new(
        "Later Djinn", "{1}: You gain 1 life. You can't activate this ability during combat."
    )
    t = Table([djinn, "Gray Ogre"])
    t.activate(djinn)
    assert t.life() == (21, 20)
    swing(t, "Gray Ogre")
    t.to("DeclareBlockers")
    assert not t.options(T.Activate, djinn)
    t.to("PostcombatMain")
    assert t.options(T.Activate, djinn)


def test_found_in_the_rubble() -> None:
    craft = new(
        "Later Craft",
        "Later Craft deals 5 damage to target creature, planeswalker, or battle. Look at the top X cards "
        "of your library, where X is the excess damage dealt this way. You may exile one of those cards. "
        "Put the rest on the bottom of your library in a random order. You may play the exiled card this "
        "turn.",
        SORCERY,
    )
    t = Table([], [craft], ["Runeclaw Bear"], library={"Hill Giant": 9})
    t.cast(craft, "Runeclaw Bear", "Hill Giant")
    assert t.names("exile") == ["Hill Giant"]
    seen = t.game.observe(0).players[0]
    assert seen.library_size == 8
    five = new("Later Five", "Vigilance", power="1", toughness="5")
    t = Table([], [craft], [five], library={"Hill Giant": 9})
    t.cast(craft, five)
    assert t.names("exile") == []


def test_a_wound_for_you_and_itself() -> None:
    minion = new(
        "Later Minion",
        "At the beginning of your upkeep, Later Minion deals 5 damage to you unless you sacrifice a "
        "creature other than Later Minion. If Later Minion deals damage to you this way, tap it.",
    )
    t = Table([minion, "Gray Ogre"], active=1, step="End")
    t.to("Upkeep")
    assert (t.life(), t.names()) == ((20, 20), [minion])
    assert not t.the(minion).tapped
    t = Table([minion, "Gray Ogre"], active=1, step="End")
    t.to("Upkeep", yes=False)
    assert (t.life(), len(t.names())) == ((15, 20), 2)
    assert t.the(minion).tapped


def test_seven_red_mana() -> None:
    stroke = new(
        "Later Stroke",
        "Later Stroke deals 7 damage divided as you choose among one, two, or three targets. If at least "
        "seven red mana was spent to cast this spell, instead Later Stroke deals 7 damage to each of those "
        "permanents and/or players.",
        SORCERY,
        mana_cost="{6}{R}",
    )
    t = Table([], [stroke])
    t.cast(stroke, OPPONENT, ME)
    mine, theirs = t.life()
    assert mine + theirs == 33
    red = new(
        "Later Red Stroke",
        "Later Red Stroke deals 7 damage divided as you choose among one, two, or three targets. If at "
        "least seven red mana was spent to cast this spell, instead Later Red Stroke deals 7 damage to "
        "each of those permanents and/or players.",
        SORCERY,
        mana_cost="{R}{R}{R}{R}{R}{R}{R}",
    )
    t = Table(["Mountain", "Mountain"], [red])
    t.cast(red, OPPONENT, ME)
    assert t.life() == (13, 13)


def test_two_that_attack_together() -> None:
    love = new(
        "Later Love",
        "Whenever you attack with exactly two creatures, those creatures gain first strike until end of "
        "turn, then draw a card. Whenever either of those creatures deals combat damage to a player this "
        "combat, put a +1/+1 counter on it.",
        AURA,
    )
    t = Table([love, "Gray Ogre", "Hill Giant"])
    t.attack("Gray Ogre", "Hill Giant")
    assert t.drawn() == 1
    assert (t.size("Gray Ogre"), t.size("Hill Giant")) == ((3, 3), (4, 4))
    t = Table([love, "Gray Ogre", "Hill Giant"])
    t.attack("Hill Giant")
    assert t.drawn() == 0
    assert t.size("Hill Giant") == (3, 3)


def test_one_with_lesser_power() -> None:
    kamiz = new(
        "Later Kamiz",
        "Whenever you attack, target attacking creature can't be blocked this turn. Then choose another "
        "attacking creature with lesser power. That creature gains double strike until end of turn.",
    )
    t = Table([kamiz, "Gray Ogre", "Hill Giant"])
    t.attack("Gray Ogre", "Hill Giant", picks=["Hill Giant"])
    assert t.life() == (20, 13)
    t = Table([kamiz, "Gray Ogre", "Hill Giant"])
    t.attack("Gray Ogre", "Hill Giant", picks=["Gray Ogre"])
    assert t.life() == (20, 15)


def test_a_wound_for_each_card() -> None:
    thief = new(
        "Later Thief",
        "Whenever one or more creatures you control deal combat damage to a player, that player mills a "
        "card for each 1 damage dealt to them. If the player mills at least one land card this way, you "
        "draw a card.",
    )
    t = Table([thief, "Hill Giant"])
    t.attack(thief, "Hill Giant")
    assert (t.drawn(), t.drawn(1)) == (1, 5)
    t = Table([thief, "Hill Giant"])
    t.to("PostcombatMain")
    assert (t.drawn(), t.drawn(1)) == (0, 0)


def test_one_after_another_type() -> None:
    cistern = new(
        "Later Cistern",
        "Whenever one or more cards are put into your graveyard from your library, each opponent loses 1 "
        "life for each card type among those cards.",
        AURA,
    )
    mill = new("Later Mill", "Mill three cards.", SORCERY)
    t = Table([cistern], [mill], library={"Hill Giant": 9})
    t.cast(mill)
    assert t.life() == (20, 19)
    t = Table([cistern], [mill], library={"Forest": 1, "Hill Giant": 2})
    t.cast(mill)
    assert t.life() == (20, 18)


def test_cards_for_the_damage() -> None:
    poppet = new(
        "Later Poppet",
        "Hellbent — Whenever Later Poppet deals combat damage to a player, if you have no cards in hand, "
        "that player discards cards equal to the damage.",
        power="3",
        toughness="3",
    )
    t = Table([poppet], their_hand=["Forest"] * 4)
    t.attack(poppet)
    assert len(t.cards("hand", 1)) == 1
    t = Table([poppet], ["Hill Giant"], their_hand=["Forest"] * 4)
    t.attack(poppet)
    assert len(t.cards("hand", 1)) == 4


def test_back_at_end_of_combat() -> None:
    arthur = new(
        "Later Arthur",
        "Whenever Later Arthur attacks, look at the top six cards of your library. You may put a creature "
        "card from among them onto the battlefield tapped and attacking. Put the rest on the bottom of "
        "your library in a random order. Return that creature to its owner's hand at end of combat.",
    )
    t = Table([arthur], library={"Hill Giant": 9})
    t.attack(arthur, picks=["Hill Giant"])
    assert t.life() == (20, 15)
    assert t.names() == [arthur]
    assert t.names("hand") == ["Hill Giant"]
    t = Table([arthur])
    t.attack(arthur)
    assert t.life() == (20, 18)
    assert t.names("hand") == []
