"""Noncombat damage, excess damage, and phases that begin with something.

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


@pytest.mark.parametrize(
    ("text", "types", "expected"),
    [
        (
            "Whenever an opponent draws a card except the first one they draw in each of their draw "
            "steps, put a +1/+1 counter on ~.",
            "Creature",
            "Draws(who: Opponents, but_first: true)",
        ),
        (
            "Whenever a source you control deals noncombat damage to an opponent, ~ deals that amount "
            "of damage to target creature that player controls.",
            "Creature",
            "amount: TriggeringAmount",
        ),
        (
            "Until end of turn, you don't lose unspent red mana as steps and phases end.",
            SPELL,
            "KeepsMana(who: You, kinds: [Red])",
        ),
    ],
)
def test_words(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Between which numbers?
        ("Target opponent loses life equal to the difference.", SPELL),
        # Nobody was chosen.
        ("The chosen player loses 3 life.", SPELL),
        # Nothing was exiled, sacrificed or lost before.
        ("You gain life equal to the life you lost when it entered.", SPELL),
        ("~ deals damage equal to the sacrificed creature's power to each creature.", SPELL),
        ("When ~ leaves the battlefield, that player gains 3 life.", "Creature"),
        # It isn't said whose creature is dealt too much.
        (
            "Target creature you control fights another target creature. When excess damage is dealt to "
            "the creature you control this way, draw a card.",
            SORCERY,
        ),
        ("Whenever ~ deals noncombat combat damage to a player, draw a card.", "Creature"),
    ],
)
def test_refused(text: str, types: str) -> None:
    refused(text, types)


BOLT = "Lightning Bolt"


def test_noncombat_damage_to_an_opponent() -> None:
    spitfire = new(
        "Next Spitfire",
        "Whenever an opponent is dealt noncombat damage, Next Spitfire gets +3/+0 until end of turn.",
    )
    t = Table([spitfire], [BOLT, BOLT])
    t.cast(BOLT, OPPONENT)
    assert t.size(spitfire) == (5, 2)
    t.cast(BOLT, ME)
    assert t.size(spitfire) == (5, 2)
    # Combat damage is another thing.
    t = Table([spitfire])
    t.attack(spitfire)
    assert t.life() == (20, 18)
    assert t.size(spitfire) == (2, 2)


def test_noncombat_damage_this_turn() -> None:
    sigil = new(
        "Next Sigil",
        "Choose target creature or planeswalker. If it was dealt noncombat damage this turn, Next Sigil "
        "deals 3 damage to it and you gain 3 life. Otherwise, Next Sigil deals 1 damage to it and you "
        "gain 1 life.",
        SORCERY,
    )
    shock = new("Next Shock", "Next Shock deals 1 damage to any target.", SPELL)
    wall = new("Next Slab", "Vigilance", power="0", toughness="8")
    t = Table([], [sigil, shock], [wall])
    t.cast(sigil, wall)
    assert t.life() == (21, 20)
    t = Table([], [sigil, shock], [wall])
    t.cast(shock, wall)
    t.cast(sigil, wall)
    assert t.life() == (23, 20)


def test_just_as_much_as_its_toughness() -> None:
    taii = new(
        "Next Shot",
        "Whenever a source you control deals noncombat damage to a creature equal to that creature's "
        "toughness, draw a card.",
    )
    three = new("Next Three", "Vigilance", power="1", toughness="3")
    four = new("Next Four", "Vigilance", power="1", toughness="4")
    t = Table([taii], [BOLT, BOLT], [three, four])
    t.cast(BOLT, four)
    assert t.drawn() == 0
    t.cast(BOLT, three)
    assert t.drawn() == 1


def test_the_difference() -> None:
    jaws = new(
        "Next Jaws",
        "Whenever a creature you control enters, target opponent loses life equal to the difference "
        "between that creature's power and its toughness.",
        AURA,
    )
    thin = new("Next Thin", "Vigilance", power="5", toughness="1")
    thick = new("Next Thick", "Vigilance", power="1", toughness="4")
    t = Table([jaws], [thin, thick, "Runeclaw Bear"])
    t.cast(thin)
    assert t.life() == (20, 16)
    t.cast(thick)
    assert t.life() == (20, 13)
    t.cast("Runeclaw Bear")
    assert t.life() == (20, 13)


def test_excess_in_a_fight() -> None:
    rampage = new(
        "Next Rampage",
        "Target creature you control gets +1/+0 until end of turn. It fights target creature an opponent "
        "controls. When excess damage is dealt to the creature an opponent controls this way, destroy up "
        "to one target noncreature artifact with mana value 3 or less.",
        SORCERY,
    )
    trinket = new("Next Trinket", "{T}: You gain 1 life.", "Artifact", mana_cost="{1}")
    t = Table(["Hill Giant"], [rampage], ["Runeclaw Bear", trinket])
    t.cast(rampage, "Hill Giant", "Runeclaw Bear", trinket)
    assert t.names(player=1) == []
    # Three damage to a toughness of three is no more than it takes.
    t = Table(["Runeclaw Bear"], [rampage], ["Hill Giant", trinket])
    t.cast(rampage, "Runeclaw Bear", "Hill Giant")
    assert t.names(player=1) == [trinket]


def test_excess_of_this_fight_only() -> None:
    agni = new(
        "Next Agni",
        "Target creature you control fights target creature an opponent controls. If the creature the "
        "opponent controls is dealt excess damage this way, you gain that much life.",
        SPELL,
    )
    t = Table(["Hill Giant"], [agni], ["Runeclaw Bear"])
    t.cast(agni, "Hill Giant", "Runeclaw Bear")
    assert t.life() == (21, 20)
    t = Table(["Runeclaw Bear"], [agni], ["Hill Giant"])
    t.cast(agni, "Runeclaw Bear", "Hill Giant")
    assert t.life() == (20, 20)


def test_as_much_as_was_too_much() -> None:
    inferno = new(
        "Next Inferno",
        "Next Inferno deals 7 damage to target creature or planeswalker. When it deals excess damage this "
        "way, destroy target artifact or enchantment an opponent controls with mana value less than or "
        "equal to that amount of excess damage.",
        SPELL,
    )
    four = new("Next Relic Four", "{T}: You gain 1 life.", "Artifact", mana_cost="{4}")
    five = new("Next Relic Five", "{T}: You gain 1 life.", "Artifact", mana_cost="{5}")
    t = Table([], [inferno], ["Hill Giant", four, five])
    t.cast(inferno, "Hill Giant", four)
    assert t.names(player=1) == [five]
    # Two too much is too little for either.
    big = new("Next Five Wide", "Vigilance", power="1", toughness="5")
    t = Table([], [inferno], [big, four, five])
    t.cast(inferno, big)
    assert t.names(player=1) == sorted([four, five])


def test_the_same_player_gains_it_back() -> None:
    scourge = new(
        "Next Scourge",
        "When Next Scourge enters, target player loses 3 life.\nWhen Next Scourge leaves the "
        "battlefield, that player gains 3 life.",
    )
    t = Table([], [scourge, BOLT])
    t.cast(scourge, OPPONENT)
    assert t.life() == (20, 17)
    t.cast(BOLT, scourge)
    assert t.life() == (20, 20)
    t = Table([], [scourge, BOLT])
    t.cast(scourge, ME)
    t.cast(BOLT, scourge)
    assert t.life() == (20, 20)
    # Nobody lost any for one that was there before.
    t = Table([scourge], [BOLT])
    t.cast(BOLT, scourge)
    assert t.life() == (20, 20)


def test_the_life_that_was_lost() -> None:
    orgg = new(
        "Next Orgg",
        "When Next Orgg enters, you lose all but 1 life.\nWhen Next Orgg leaves the battlefield, you gain "
        "life equal to the life you lost when it entered.",
    )
    gain = new("Next Gain", "You gain 5 life.", SPELL)
    t = Table([], [orgg, gain, BOLT])
    t.cast(orgg)
    assert t.life() == (1, 20)
    t.cast(gain)
    t.cast(BOLT, orgg)
    assert t.life() == (25, 20)


def test_more_than_you() -> None:
    lands = new(
        "Next Repossession",
        "Next Repossession deals damage to each opponent who controls more lands than you equal to the "
        "difference. Then create a number of Treasure tokens equal to the damage dealt this way.",
        SORCERY,
    )
    t = Table([], [lands], ["Plains", "Plains", "Island"])
    t.cast(lands)
    assert t.life() == (20, 17)
    assert t.names() == ["Treasure Token"] * 3
    t = Table(["Plains"], [lands], ["Plains"])
    t.cast(lands)
    assert t.life() == (20, 20)
    assert t.names() == []


def test_toughness_only_while_it_is_greater() -> None:
    kingpin = new(
        "Next Kingpin",
        "Until end of turn, creatures you control with toughness greater than their power assign combat "
        "damage equal to their toughness rather than their power.",
        SORCERY,
    )
    wall = new("Next Broad", "Vigilance", power="1", toughness="4")
    t = Table([wall, "Hill Giant"], [kingpin])
    t.cast(kingpin)
    t.attack(wall, "Hill Giant")
    assert t.life() == (20, 13)
    t = Table([wall])
    t.attack(wall)
    assert t.life() == (20, 19)


def test_combat_begins_with_untapping() -> None:
    moraug = new(
        "Next Moraug",
        "Landfall — Whenever a land you control enters, if it's your main phase, there's an additional "
        "combat phase after this phase. At the beginning of that combat, untap all creatures you control.",
    )
    # After its attack it is still tapped until that combat begins.
    t = Table([moraug, "Gray Ogre"], ["Forest"])
    t.attack("Gray Ogre")
    assert t.the("Gray Ogre").tapped
    t.land("Forest")
    assert t.the("Gray Ogre").tapped
    swing(t, "Gray Ogre")
    t.to("EndCombat")
    assert t.life() == (20, 16)


def test_no_other_combat_without_a_land() -> None:
    moraug = new(
        "Next Moraug",
        "Landfall — Whenever a land you control enters, if it's your main phase, there's an additional "
        "combat phase after this phase. At the beginning of that combat, untap all creatures you control.",
    )
    t = Table([moraug, "Gray Ogre"])
    t.attack("Gray Ogre")
    t.to("End")
    assert t.life() == (20, 18)
    assert t.the("Gray Ogre").tapped


def test_blocked_by_what_was_destroyed() -> None:
    ride = new(
        "Next Ride",
        "Destroy target blocking creature. Creatures that were blocked by that creature this combat gain "
        "trample until end of turn.",
        SPELL,
    )
    t = Table(["Hill Giant", "Gray Ogre"], [ride], ["Runeclaw Bear"])
    swing(t, "Hill Giant", "Gray Ogre")
    until(t, "Blockers")
    t.game.submit(block(t, {"Runeclaw Bear": "Hill Giant"}))
    until(t, "Priority")
    t.cast(ride, "Runeclaw Bear")
    assert "Trample" in t.keywords("Hill Giant")
    assert "Trample" not in t.keywords("Gray Ogre")
    t.to("PostcombatMain")
    assert t.life() == (20, 15)


def test_what_it_blocked() -> None:
    membrane = new(
        "Next Membrane",
        "Defender\nWhen Next Membrane dies during combat, it deals 6 damage to each creature it blocked "
        "this combat.",
        power="0",
        toughness="1",
    )
    t = Table(["Hill Giant", "Gray Ogre"], [], [membrane])
    swing(t, "Hill Giant", "Gray Ogre")
    until(t, "Blockers")
    t.game.submit(block(t, {membrane: "Hill Giant"}))
    t.to("PostcombatMain")
    assert t.names() == ["Gray Ogre"]
    # Outside of combat nothing happens.
    t = Table(["Hill Giant"], [BOLT], [membrane])
    t.cast(BOLT, membrane)
    assert t.names() == ["Hill Giant"]


def test_from_the_graveyard_as_you_are_hit() -> None:
    pharaoh = new(
        "Next Pharaoh",
        "Whenever combat damage is dealt to you or a planeswalker you control, if this card is in your "
        "graveyard, destroy target attacking creature, then put this card on top of your library.",
    )
    t = Table(["Hill Giant", "Gray Ogre"], [], [])
    them = Table([], [], ["Hill Giant", "Gray Ogre"], graveyard=[pharaoh], active=1)
    until(them, "Attackers")
    d = asked(them.game)
    assert d.player == 1
    them.game.submit(T.Attack({them.the(n).id: ME for n in ("Hill Giant", "Gray Ogre")}))
    them.to("PostcombatMain")
    # Once, though two creatures dealt damage; after that it is in the library.
    assert them.life() == (15, 20)
    assert len(them.names(player=1)) == 1
    assert them.names("graveyard") == []
    t.attack("Hill Giant")
    assert t.names() == ["Gray Ogre", "Hill Giant"]


def test_what_was_turned_face_up() -> None:
    kaust = new(
        "Next Kaust",
        "Haste\nWhenever a creature you control that was turned face up this turn deals combat damage to a "
        "player, draw a card.",
    )
    t = Table([kaust, "Hill Giant"])
    t.attack("Hill Giant")
    assert t.life() == (20, 17)
    assert t.drawn() == 0
    hidden = new("Next Hidden", "Haste\nMorph {R}")
    p = Paying([kaust], [hidden])
    p.special(T.CastAs)
    p.special(T.TurnFaceUp)
    p.attack(hidden)
    assert p.life() == (20, 18)
    assert p.drawn() == 1


def test_two_with_such_an_ability() -> None:
    path = new(
        "Next Path",
        "Whenever you attack with at least two creatures that have first strike, double strike, "
        "vigilance, and/or haste, draw a card.",
        AURA,
    )
    quick = new("Next Quick", "Haste")
    alert = new("Next Alert", "Vigilance")
    t = Table([path, quick, alert])
    t.attack(quick, alert)
    assert t.drawn() == 1
    t = Table([path, quick, "Gray Ogre"])
    t.attack(quick, "Gray Ogre")
    assert t.drawn() == 0


def test_burn_it_or_play_it() -> None:
    spark = new(
        "Next Spark",
        "Choose target creature. Exile the top card of your library. You may have Next Spark deal damage "
        "to that creature equal to the exiled card's mana value. If you don't, you may play that card "
        "until end of turn.",
        SORCERY,
    )
    t = Table([], [spark], ["Gray Ogre"], library={"Hill Giant": 3})
    t.cast(spark, "Gray Ogre")
    assert t.names(player=1) == []
    assert t.names("exile") == ["Hill Giant"]
    t = Table([], [spark], ["Gray Ogre"], library={"Hill Giant": 3})
    t.cast(spark, "Gray Ogre", yes=False)
    assert t.names(player=1) == ["Gray Ogre"]


def test_all_the_sacrificed_ones_worth() -> None:
    infusion = new(
        "Next Infusion",
        "Enchant creature you control\n{R}, Sacrifice enchanted creature: Next Infusion deals damage equal "
        "to the sacrificed creature's power to each creature.",
        "Enchantment — Aura",
    )
    big = new("Next Wide", "Vigilance", power="1", toughness="4")
    t = Table(["Hill Giant"], [infusion], ["Gray Ogre", big])
    t.cast(infusion, "Hill Giant")
    t.activate(infusion)
    assert t.names() == []
    assert t.names(player=1) == [big]


def test_as_much_life_again() -> None:
    dukat = new(
        "Next Dukat",
        "At the beginning of each end step, each opponent loses life equal to the life that player lost "
        "this turn. You gain life equal to the life lost this way.",
    )
    t = Table([dukat], [BOLT])
    t.cast(BOLT, OPPONENT)
    t.to("End")
    assert t.life() == (23, 14)
    t = Table([dukat], [BOLT])
    t.cast(BOLT, ME)
    t.to("End")
    assert t.life() == (17, 20)


def test_kept_mana() -> None:
    ember = new(
        "Next Ember",
        "Add {R}{R}{G}. Until end of turn, you don't lose unspent red mana as steps and phases end.",
        SORCERY,
    )
    gone = new("Next Cinder", "Add {R}{R}{G}.", SORCERY)
    t = Table([], [ember])
    t.cast(ember)
    t.to("PostcombatMain")
    assert t.game.observe(0).players[0].mana == ("Red", "Red")
    t = Table([], [gone])
    t.cast(gone)
    t.to("PostcombatMain")
    assert t.game.observe(0).players[0].mana == ()


def test_the_first_card_of_a_draw_step() -> None:
    leela = new(
        "Next Leela",
        "Whenever an opponent draws a card except the first one they draw in each of their draw steps, "
        "put a +1/+1 counter on Next Leela.",
    )
    two = new("Next Two Cards", "Target player draws two cards.", SORCERY)
    t = Table([leela], [two, two])
    t.cast(two, OPPONENT)
    assert t.size(leela) == (4, 4)
    t.cast(two, ME)
    assert t.size(leela) == (4, 4)
    # Their draw step comes and goes.
    t.to("Draw")
    assert t.size(leela) == (4, 4)


def test_an_axe_that_wants_blood() -> None:
    axe = new(
        "Next Axe",
        "Equipped creature gets +4/+0.\nAt the beginning of your end step, if equipped creature didn't "
        "deal combat damage to a creature this turn, sacrifice it.\nEquip {2}",
        "Artifact — Equipment",
    )
    t = Table([axe, "Gray Ogre"])
    t.activate(axe, "Gray Ogre")
    t.to("End")
    assert t.names() == [axe]
    t = Table([axe, "Gray Ogre"], [], ["Runeclaw Bear"])
    t.activate(axe, "Gray Ogre")
    swing(t, "Gray Ogre")
    until(t, "Blockers")
    t.game.submit(block(t, {"Runeclaw Bear": "Gray Ogre"}))
    t.to("PostcombatMain")
    dead = t.names()
    t.to("End")
    assert t.names() == dead


def test_a_copy_beside_each() -> None:
    mirror = new(
        "Next Mirror",
        "Whenever Next Mirror attacks, for each attacking modified creature you control, create a tapped "
        "and attacking token that's a copy of that creature. Exile those tokens at end of combat.",
    )
    pump = new("Next Counter", "Put a +1/+1 counter on target creature.", SORCERY)
    t = Table([mirror, "Gray Ogre"], [pump])
    t.cast(pump, "Gray Ogre")
    t.attack(mirror, "Gray Ogre")
    # 2, 3 and another 2: the counter isn't copied.
    assert t.life() == (20, 13)
    assert t.names() == ["Gray Ogre", mirror]
    t = Table([mirror, "Gray Ogre"])
    t.attack(mirror, "Gray Ogre")
    assert t.life() == (20, 16)


def hits(t: Table, attacker: str, blockers: list[str], amounts: tuple[int, ...]) -> None:
    """It attacks, is blocked, and its damage is divided like that."""
    swing(t, attacker)
    until(t, "Blockers")
    t.game.submit(block(t, dict.fromkeys(blockers, attacker)))
    until(t, "CombatDamage")
    t.game.submit(T.Divide(amounts))
    t.to("PostcombatMain")


def test_once_whatever_it_hits() -> None:
    """The ruling of Angel of Deliverance. [CR 603.2c]"""
    angel = new(
        "Next Trampler",
        "Trample\nWhenever Next Trampler deals combat damage, put a charge counter on it.",
        power="6",
        toughness="9",
    )
    t = Table([angel], [], ["Gray Ogre"])
    hits(t, angel, ["Gray Ogre"], (2, 4))
    assert t.life() == (20, 16)
    assert dict(t.the(angel).counters) == {"charge": 1}
    link = new(
        "Next Link",
        "Trample\nWhenever Next Link deals damage, you gain that much life.",
        power="6",
        toughness="9",
    )
    t = Table([link], [], ["Gray Ogre"])
    hits(t, link, ["Gray Ogre"], (2, 4))
    assert t.life() == (26, 16)


def test_once_for_each_that_hits() -> None:
    fire = new(
        "Next Alarm",
        "Whenever a creature you control deals combat damage, put a blaze counter on Next Alarm.",
        AURA,
    )
    t = Table([fire, "Gray Ogre", "Hill Giant"])
    t.attack("Gray Ogre", "Hill Giant")
    assert dict(t.the(fire).counters) == {"blaze": 2}
    t = Table([fire, "Gray Ogre"], [BOLT])
    t.cast(BOLT, OPPONENT)
    assert dict(t.the(fire).counters) == {}
