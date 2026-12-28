"""Damage, destruction and combat in words that only one or two cards use.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import asked, meaning, new, refused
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
            "Whenever a creature attacking one of your opponents becomes blocked by two or more "
            "creatures, that attacking creature gains deathtouch until end of turn.",
            "Creature",
            "Lasting(what: Triggering, does: [Gain([Keyword(Deathtouch)])])",
        ),
        (
            "Prevent all damage that black sources and red sources would deal this turn.",
            SPELL,
            "Damage(by: [OneOf([Color(Black), Color(Red)])])",
        ),
        (
            "~ gets +3/+3 for each opponent whose life total is less than half their starting life total.",
            "Creature",
            "Count(All([Opponent, Life(Lt, Half(of: StartingLife, up: true))]))",
        ),
        (
            # One of yours isn't among them, however strong it is.
            "Destroy target creature with the greatest power among creatures your opponents control.",
            SPELL,
            "(what: [Type(Creature), ControlledBy(Opponents), Power(Ge, Highest(Power, "
            "All([Type(Creature), ControlledBy(Opponents)])))])",
        ),
    ],
)
def test_words(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Which of them was dealt damage?
        (
            "Destroy two target creatures. If that creature wasn't dealt damage this turn, draw a card.",
            SPELL,
        ),
        ("Target opponent chooses a creature they control. Sacrifice that creature.", SPELL),
        # Nothing says which one is meant.
        ("Destroy that planeswalker.", SPELL),
        ("Destroy target permanent with that spell's mana value.", SPELL),
        ("Draw a card. ~ deals 2 damage to that creature.", SPELL),
        ("Target creature gains flying until end of turn. Destroy one of them at random.", SORCERY),
        (
            "Whenever a creature enters, that attacking creature gains flying until end of turn.",
            "Creature",
        ),
    ],
)
def test_refused(text: str, types: str) -> None:
    refused(text, types)


# ---- What somebody else decides ----


def test_its_controller_aims() -> None:
    pandemonium = new(
        "Lone Pandemonium",
        "Whenever a creature enters, that creature's controller may have it deal damage equal to its "
        "power to any target of their choice.",
        AURA,
    )
    t = Table([pandemonium], ["Hill Giant"])
    t.cast("Hill Giant", OPPONENT)
    assert t.life() == (20, 17)
    t = Table([pandemonium], ["Hill Giant"])
    t.cast("Hill Giant", OPPONENT, yes=False)
    assert t.life() == (20, 20)
    # Now the opponent does, whose creature it is.
    t = Table([], ["Hill Giant"], [pandemonium])
    t.cast("Hill Giant", OPPONENT)
    assert t.life() == (20, 17)


def test_they_choose() -> None:
    edict = new(
        "Lone Edict",
        "Target opponent chooses a creature they control. Destroy that creature.",
        SORCERY,
    )
    idol = new("Lone Idol", "Indestructible")
    t = Table(["Craw Wurm"], [edict], ["Hill Giant"])
    t.cast(edict)
    assert (t.names(), t.names(player=1)) == (["Craw Wurm"], [])
    t = Table([], [edict], [idol])
    t.cast(edict)
    assert t.names(player=1) == [idol]


def test_both_destroy_their_own() -> None:
    burning = new(
        "Lone Burning",
        "You destroy four lands you control, then target opponent destroys four lands they control. "
        "Then ~ deals 4 damage to each creature.",
        SORCERY,
    )
    t = Table(["Craw Wurm"], [burning], ["Hill Giant"])
    t.cast(burning)
    assert [len(t.cards(player=p)) for p in (0, 1)] == [21, 21]


def test_back_to_hand_or_life() -> None:
    clock = new(
        "Lone Clock",
        "At the beginning of each player's upkeep, that player returns a creature they control to its "
        "owner's hand unless they pay 2 life.",
        "Artifact",
    )
    for yes, life, there in ((True, 18, ["Hill Giant"]), (False, 20, [])):
        t = Table([clock, "Gray Ogre"], [], ["Hill Giant"])
        for _ in range(200):
            if t.game.observe(0).step == "Draw" and t.game.observe(0).active == 1:
                break
            if asked(t.game).reason == "Priority":
                t.game.submit(T.Choose(0))
            else:
                t.answer([], yes, False)
        assert (t.life(), t.names(player=1)) == ((20, life), there)
        assert t.names() == ["Gray Ogre", clock]


# ---- How much ----


def test_gain_what_they_lost() -> None:
    shriek = new(
        "Lone Shriek",
        "Target opponent loses 1 life for each creature you control. You gain that much life.",
        SORCERY,
    )
    t = Table(["Hill Giant", "Gray Ogre"], [shriek])
    t.cast(shriek)
    assert t.life() == (22, 18)
    t = Table([], [shriek])
    t.cast(shriek)
    assert t.life() == (20, 20)


def test_whichever_is_greater() -> None:
    chomp = new(
        "Lone Chomp",
        "~ deals damage to target creature equal to 2 or the greatest power among Elves you control, "
        "whichever is greater.",
        SORCERY,
    )
    lord = new("Lone Elf", "Vigilance", "Creature — Elf", power="5", toughness="5")
    for mine, there in (([], ["Hill Giant"]), (["Llanowar Elves"], ["Hill Giant"]), ([lord], [])):
        t = Table(mine, [chomp], ["Hill Giant"])
        t.cast(chomp, "Hill Giant")
        assert t.names(player=1) == there
    t = Table(["Llanowar Elves"], [chomp], ["Gray Ogre"])
    t.cast(chomp, "Gray Ogre")
    assert t.names(player=1) == []


def test_as_much_as_it_was_dealt() -> None:
    whip = new(
        "Lone Whip",
        "{0}: ~ deals damage to target creature equal to the damage already dealt to it this turn.",
        "Artifact",
    )
    t = Table([whip], ["Shock", "Shock"], ["Giant Spider", "Hill Giant"])
    t.cast("Shock", "Giant Spider")
    t.activate(whip, "Hill Giant")
    assert t.names(player=1) == ["Giant Spider", "Hill Giant"]
    t.activate(whip, "Giant Spider")
    assert t.names(player=1) == ["Hill Giant"]


def test_counting_what_went() -> None:
    assault = new(
        "Lone Assault",
        "Destroy all artifacts, then ~ deals damage to each creature equal to the number of artifacts "
        "that were put into graveyards from the battlefield this turn.",
        SORCERY,
    )
    t = Table(["Sol Ring"], [assault], ["Sol Ring", "Gray Ogre", "Hill Giant"])
    t.cast(assault)
    assert t.names(player=1) == ["Hill Giant"]
    t = Table([], [assault], ["Gray Ogre"])
    t.cast(assault)
    assert t.names(player=1) == ["Gray Ogre"]


def test_the_spell_of_the_right_size() -> None:
    doom = new(
        "Lone Doom",
        "~ enters with three doom counters on it.\nWhenever you cast a spell with mana value equal to "
        "the number of doom counters on ~, ~ deals that much damage to any target. Then put a doom "
        "counter on ~.",
        AURA,
    )
    t = Table([], [doom, "Gray Ogre", "Hill Giant", "Runeclaw Bear"])
    t.cast(doom)
    t.cast("Runeclaw Bear")
    assert t.life() == (20, 20)
    t.cast("Gray Ogre", OPPONENT)
    assert t.life() == (20, 17)
    t.cast("Hill Giant", OPPONENT)
    assert t.life() == (20, 13)


# ---- Which ----


def test_not_hurt_before() -> None:
    faithful = new(
        "Lone Faithful",
        "When ~ enters, destroy up to one other target creature. If that creature wasn't dealt damage "
        "this turn, its controller draws two cards.",
    )
    t = Table([], [faithful], ["Hill Giant"])
    t.cast(faithful, "Hill Giant")
    assert (t.names(player=1), t.drawn(1), t.drawn()) == ([], 2, 0)
    t = Table([], [faithful, "Shock"], ["Hill Giant"])
    t.cast("Shock", "Hill Giant")
    t.cast(faithful, "Hill Giant")
    assert (t.names(player=1), t.drawn(1)) == ([], 0)
    t = Table([], [faithful])
    t.cast(faithful)
    assert (t.drawn(), t.drawn(1)) == (0, 0)


def test_those_of_them() -> None:
    blow = new(
        "Lone Blow",
        "Up to three target creatures can't block this turn. Destroy any of them that are Giants.",
        SORCERY,
    )
    t = Table(["Craw Wurm"], [blow], ["Hill Giant", "Gray Ogre"])
    t.cast(blow, "Hill Giant", "Gray Ogre")
    assert t.names(player=1) == ["Gray Ogre"]
    swing(t, "Craw Wurm")
    t.to("PostcombatMain")
    assert t.life() == (20, 14)


def test_one_of_three() -> None:
    wild = new(
        "Lone Wild",
        "Choose three target nonland permanents. Destroy one of them at random.",
        SORCERY,
    )
    t = Table(["Hill Giant"], [wild], ["Gray Ogre", "Craw Wurm"])
    t.cast(wild, "Hill Giant", "Gray Ogre", "Craw Wurm")
    assert len(t.names()) + len(t.names(player=1)) == 2


def test_of_the_same_color() -> None:
    plague = new(
        "Lone Plague",
        "Whenever a creature enters, destroy all other creatures that share a color with it. They "
        "can't be regenerated.",
        AURA,
    )
    t = Table([plague, "Gray Ogre", "Craw Wurm"], ["Hill Giant"])
    t.cast("Hill Giant")
    assert t.names() == ["Craw Wurm", "Hill Giant", plague]


def test_as_dear_as_the_spell() -> None:
    kirin = new(
        "Lone Kirin",
        "Whenever you cast a creature spell, destroy all permanents with that spell's mana value.",
        AURA,
        mana_cost="{8}",
    )
    t = Table([kirin, "Gray Ogre"], ["Hill Giant"], ["Hill Giant", "Runeclaw Bear"])
    t.cast("Hill Giant")
    assert t.names() == ["Gray Ogre", "Hill Giant", kirin]
    assert t.names(player=1) == ["Runeclaw Bear"]


def test_its_host() -> None:
    shatter = new(
        "Lone Shatter",
        "Enchant creature\nEnchanted creature gets -5/-0.\nWhen enchanted creature becomes tapped or is "
        "dealt damage, destroy it.",
        "Enchantment — Aura",
    )
    icy = new("Lone Icy", "{0}: Tap target creature.", "Artifact")
    t = Table([icy], [shatter, "Shock"], ["Craw Wurm", "Hill Giant"])
    t.cast(shatter, "Craw Wurm")
    t.activate(icy, "Hill Giant")
    assert t.names(player=1) == ["Craw Wurm", "Hill Giant"]
    t.cast("Shock", "Craw Wurm")
    assert t.names(player=1) == ["Hill Giant"]


def test_what_it_wears() -> None:
    light = new(
        "Lone Light",
        "~ deals 2 damage to target creature. Destroy up to one Equipment attached to that creature.",
        SPELL,
    )
    pike = new("Lone Pike", "Equipped creature gets +1/+1.\nEquip {0}", "Artifact — Equipment")
    spare = new("Lone Spare", "Equipped creature gets +1/+1.\nEquip {5}", "Artifact — Equipment")
    t = Table([pike, spare, "Hill Giant"], [light])
    t.activate(pike, "Hill Giant")
    t.cast(light, "Hill Giant", pike)
    assert t.names() == ["Hill Giant", spare]


# ---- What was given up ----


def test_demon() -> None:
    demon = new(
        "Lone Demon",
        "{0}: Sacrifice a creature other than ~, then each opponent loses life equal to the "
        "sacrificed creature's power. If you can't sacrifice a creature, tap ~ and you lose 7 life.",
    )
    t = Table([demon, "Hill Giant"])
    t.activate(demon)
    assert (t.names(), t.life()) == ([demon], (20, 17))
    t.activate(demon)
    assert (t.names(), t.life(), t.the(demon).tapped) == ([demon], (13, 17), True)


def test_for_what_they_sacrificed() -> None:
    consume = new(
        "Lone Consume",
        "Target player sacrifices a creature with the greatest power among creatures they control. "
        "You gain life equal to its power.",
        SORCERY,
    )
    t = Table([], [consume], ["Craw Wurm", "Gray Ogre"])
    t.cast(consume, OPPONENT)
    assert (t.names(player=1), t.life()) == (["Gray Ogre"], (26, 20))


def test_a_friend_is_hurt() -> None:
    guardian = new(
        "Lone Guardian",
        "When ~ enters, you may have it deal 2 damage to another creature you control. If you do, "
        "draw a card.",
    )
    t = Table(["Gray Ogre"], [guardian])
    t.cast(guardian, "Gray Ogre")
    assert (t.names(), t.drawn()) == ([guardian], 1)
    t = Table(["Gray Ogre"], [guardian])
    t.cast(guardian)
    assert (t.names(), t.drawn()) == (["Gray Ogre", guardian], 0)


# ---- Combat ----


def test_for_each_player_attacked() -> None:
    pack = new(
        "Lone Pack",
        "Attacking creatures get +X/+0 until end of turn, where X is the number of players being "
        "attacked.",
        SPELL,
    )
    t = Table(["Hill Giant", "Gray Ogre"], [pack])
    swing(t, "Hill Giant")
    t.cast(pack)
    assert (t.size("Hill Giant"), t.size("Gray Ogre")) == ((4, 3), (2, 2))


def test_beside_it() -> None:
    skirmisher = new(
        "Lone Skirmisher",
        "Whenever ~ attacks, another target creature attacking the same player or planeswalker gains "
        "flying until end of turn.",
    )
    t = Table([skirmisher, "Hill Giant", "Gray Ogre"])
    swing(t, skirmisher, "Hill Giant")
    t.settle()
    assert "Flying" in t.keywords("Hill Giant")
    assert "Flying" not in t.keywords("Gray Ogre")


def test_out_of_the_fight() -> None:
    arc = new(
        "Lone Arc",
        "Untap any number of target creatures. Prevent all combat damage that would be dealt to and "
        "dealt by those creatures this turn.",
        SPELL,
    )
    t = Table(["Hill Giant", "Craw Wurm"], [arc], ["Gray Ogre"])
    swing(t, "Hill Giant", "Craw Wurm")
    until(t, "Blockers")
    t.game.submit(block(t, {"Gray Ogre": "Hill Giant"}))
    t.cast(arc, "Hill Giant")
    t.to("PostcombatMain")
    assert (t.names(player=1), t.life()) == (["Gray Ogre"], (20, 14))
    assert not t.the("Hill Giant").tapped


# ---- Damage and what it does ----


def test_breaks_instead() -> None:
    cultist = new(
        "Lone Cultist",
        "{0}: The next time damage would be dealt to target creature this turn, destroy that creature "
        "instead.",
        "Artifact",
    )
    t = Table([cultist], ["Shock", "Shock"], ["Craw Wurm", "Hill Giant"])
    t.activate(cultist, "Craw Wurm")
    assert t.names(player=1) == ["Craw Wurm", "Hill Giant"]
    t.cast("Shock", "Hill Giant")
    t.cast("Shock", "Craw Wurm")
    assert t.names(player=1) == ["Hill Giant"]


def test_more_and_sure_after_an_attack() -> None:
    storm = new(
        "Lone Storm",
        "~ deals 4 damage to any target.\nRaid — If you attacked this turn, instead ~ deals 5 damage to "
        "that permanent or player and the damage can't be prevented.",
        SORCERY,
    )
    shield = new("Lone Shield", "Prevent all damage that would be dealt to you.", AURA)
    t = Table(["Hill Giant"], [storm], [shield])
    t.cast(storm, OPPONENT)
    assert t.life() == (20, 20)
    t = Table(["Hill Giant"], [storm], [shield])
    swing(t, "Hill Giant")
    t.to("PostcombatMain")
    assert t.life() == (20, 20)
    t.cast(storm, OPPONENT)
    assert t.life() == (20, 15)


def test_no_life_for_them() -> None:
    flames = new(
        "Lone Flames",
        "~ deals 4 damage to target player or planeswalker. The damage can't be prevented. If that "
        "player or that planeswalker's controller would gain life this turn, that player gains no "
        "life instead.",
        SPELL,
    )
    balm = new("Lone Balm", "Each player gains 3 life.", SPELL)
    t = Table([], [flames, balm])
    t.cast(flames, OPPONENT)
    t.cast(balm)
    assert t.life() == (23, 16)


def test_auras_burn() -> None:
    barbs = new(
        "Lone Barbs",
        "Each enchantment deals 2 damage to its controller, then each Aura attached to a creature "
        "deals 2 damage to the creature it's attached to.",
        SPELL,
    )
    curse = new(
        "Lone Curse", "Enchant creature\nEnchanted creature gets +0/+1.", "Enchantment — Aura"
    )
    t = Table(["Craw Wurm"], [curse, barbs], ["Gray Ogre", "Hill Giant"])
    t.cast(curse, "Hill Giant")
    t.cast(barbs)
    assert (t.life(), t.names(player=1)) == ((18, 20), ["Gray Ogre", "Hill Giant"])
    assert t.the("Hill Giant").damage == 2


def test_no_longer_indestructible_and_gone() -> None:
    within = new(
        "Lone Within",
        "~ deals 3 damage to any target. If a creature is dealt damage this way, it loses "
        "indestructible until end of turn. If that creature would die this turn, exile it instead.",
        SORCERY,
    )
    stone = new("Lone Stone", "Indestructible", toughness="4")
    t = Table([], [within, "Shock"], [stone, "Hill Giant"])
    t.cast(within, stone)
    assert t.names(player=1) == ["Hill Giant", stone]
    t.cast("Shock", stone)
    assert (t.names(player=1), t.names("exile", 1)) == (["Hill Giant"], [stone])
    t = Table([], [within])
    t.cast(within, OPPONENT)
    assert t.life() == (20, 17)


def test_only_in_the_fateful_hour() -> None:
    mists = new(
        "Lone Mists",
        "Fateful hour — If you have 5 or less life, tap all attacking creatures. Those creatures don't "
        "untap during their controller's next untap step.",
        SPELL,
    )
    t = Table(["Hill Giant"], [mists])
    swing(t, "Hill Giant")
    t.cast(mists)
    assert len(t.game.observe(0).players) == 2
    t.to("PostcombatMain")
    assert t.life() == (20, 17)


def test_pay_life_for_the_card() -> None:
    kinzu = new(
        "Lone Kinzu",
        "Whenever another nontoken creature you control dies, you may pay 2 life and exile it. If you "
        "do, draw a card.",
    )
    t = Table([kinzu, "Gray Ogre"], ["Shock"])
    t.cast("Shock", "Gray Ogre")
    assert (t.life(), t.drawn(), t.names("exile")) == ((18, 20), 1, ["Gray Ogre"])
    t = Table([kinzu, "Gray Ogre"], ["Shock"])
    t.cast("Shock", "Gray Ogre", yes=False)
    assert (t.life(), t.drawn(), t.names("exile")) == ((20, 20), 0, [])


def test_creatures_that_were_milled() -> None:
    indignation = new(
        "Lone Indignation",
        "Mill four cards. Target player loses 2 life for each creature card put into your graveyard "
        "this way.",
        SORCERY,
    )
    t = Table([], [indignation], library={"Hill Giant": 10})
    t.cast(indignation, OPPONENT)
    assert t.life() == (20, 12)
    t = Table([], [indignation])
    t.cast(indignation, OPPONENT)
    assert t.life() == (20, 20)
