"""What was dealt, attacked, blocked and lost this turn, and what is said in rarer words.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import meaning, new, refused
from test_library import OPPONENT, Table
from test_rules_combat_moves import block, swing, until

from mtg_sim import types as T

SPELL = "Instant"
SORCERY = "Sorcery"
ENCHANTMENT = "Enchantment"
ME = T.Player(0)


def big(name: str, power: str = "3", toughness: str = "6", text: str = "Vigilance") -> str:
    return new(name, text, power=power, toughness=toughness)


# ---- From a sentence to its meaning ----


@pytest.mark.parametrize(
    ("text", "types", "expected"),
    [
        (
            "If an opponent would begin an extra turn, that player skips that turn instead.",
            ENCHANTMENT,
            "Replace(would: Turn(who: Opponents, extra: true), does: [Do([])])",
        ),
        (
            "You win the game if you control a land of each basic land type and a creature of each "
            "color.",
            SORCERY,
            "Compare(BasicLandTypes(All([Type(Land), ControlledBy(You)])), Eq, N(5))",
        ),
        (
            "Destroy target creature that blocked or was blocked by a Zombie this turn.",
            SPELL,
            "(what: [Type(Creature), OneOf([Happened(when: Blocks(what: [], "
            'whom: [Subtype("Zombie")])), Happened(when: BecomesBlocked(what: [], '
            'by: [Subtype("Zombie")]))])])',
        ),
        (
            "Creatures the active player controls attack this turn if able.",
            SPELL,
            "Must(what: Attack(what: [Type(Creature), ControlledBy(All([Player, ActivePlayer]))]))",
        ),
    ],
)
def test_effects(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Which other creatures, if there are two players or two targets?
        ("Tap up to two target creatures. Other creatures they control can't block this turn.",
         SPELL),
        # To each of them, or to all of them together?
        ("Whenever an instant or sorcery spell you control deals damage, draw a card.",
         ENCHANTMENT),
        ("Prevent the next 5 damage that would be dealt this turn to any number of targets.",
         SPELL),
        # One more number than there are targets.
        ("~ deals 1 damage to any target and 3 damage to a third target.", SPELL),
    ],
)  # fmt: skip
def test_refused(text: str, types: str) -> None:
    refused(text, types)


# ---- Who was dealt how much ----


def test_seven_damage_to_one_of_them() -> None:
    knoll = new(
        "Rare Knoll",
        "{T}: Draw a card. Activate only if an opponent was dealt 4 or more damage this turn.",
        ENCHANTMENT,
    )
    t = Table([knoll], ["Shock"] * 3)
    t.cast("Shock", OPPONENT)
    assert t.options(T.Activate, knoll) == []
    t.cast("Shock", ME)
    # Two to each isn't four to one.
    assert t.options(T.Activate, knoll) == []
    t.cast("Shock", OPPONENT)
    t.activate(knoll)
    assert t.drawn() == 1


def test_life_that_one_of_them_lost() -> None:
    night = new(
        "Rare Night",
        "At the beginning of each end step, if a player lost 4 or more life this turn, you gain 5 "
        "life.",
        ENCHANTMENT,
    )
    t = Table([night], ["Shock", "Shock"])
    t.cast("Shock", OPPONENT)
    t.cast("Shock", ME)
    t.to("End")
    assert t.life() == (18, 18)
    t = Table([night], ["Shock", "Shock"])
    t.cast("Shock", OPPONENT)
    t.cast("Shock", OPPONENT)
    t.to("End")
    assert t.life() == (25, 16)


def test_only_what_was_hurt() -> None:
    drop = new(
        "Rare Drop",
        "Rare Drop deals 1 damage to any target that was dealt damage this turn.",
        SPELL,
    )
    wall = big("Rare Wall")
    t = Table([], [drop, "Shock", "Shock"], [wall, "Hill Giant"])
    assert t.options(T.Cast, drop) == []
    t.cast("Shock", wall)
    t.game.submit(T.Choose(t.options(T.Cast, drop)[0]))
    d = until(t, "Targets") if t.game.decision.reason != "Priority" else t.game.decision
    assert set(d.kind.candidates) == {t.the(wall).id}
    t.settle(wall)
    assert t.the(wall).damage == 3


def test_what_hurt_players_control() -> None:
    kite = new(
        "Rare Kite",
        "{X}: Destroy each nonland permanent with mana value X whose controller was dealt combat "
        "damage by Rare Kite this turn.",
        power="1",
    )
    t = Table([kite, "Gray Ogre"], [], ["Gray Ogre", "Runeclaw Bear"])
    swing(t, kite)
    t.to("PostcombatMain")
    t.game.submit(T.Choose(t.options(T.Activate, kite)[0]))
    while t.game.decision.reason != "Priority" or t.cards("stack"):
        k = t.game.decision.kind
        if isinstance(k, T.AskNumber):
            t.game.submit(T.Number(3))
        elif t.game.decision.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    # A Gray Ogre costs three, and only the other player was hurt.
    assert t.names() == ["Gray Ogre", kite]
    assert t.names(player=1) == ["Runeclaw Bear"]


def test_four_damage_to_it() -> None:
    zubera = big(
        "Rare Zubera",
        "1",
        "4",
        "When Rare Zubera dies, if 4 or more damage was dealt to it this turn, draw three cards.",
    )
    t = Table([zubera], ["Shock", "Shock"])
    t.cast("Shock", zubera)
    t.cast("Shock", zubera)
    assert t.drawn() == 3
    t = Table([zubera], ["Doom Blade", "Shock"])
    t.cast("Shock", zubera)
    t.cast("Doom Blade", zubera)
    assert t.drawn() == 0


# ---- Shields ----


def test_a_shield_for_each_of_them() -> None:
    aid = new(
        "Rare Aid",
        "Prevent the next 5 damage that would be dealt this turn to any number of targets, divided "
        "as you choose.",
        SPELL,
    )
    t = Table(["Hill Giant"], [aid, "Shock"])
    t.cast(aid, ME)
    t.cast("Shock", ME)
    assert t.life() == (20, 20)


def test_one_for_each() -> None:
    mist = new(
        "Rare Mist",
        "Prevent the next 1 damage that would be dealt to each creature and each player this turn.",
        SPELL,
    )
    t = Table(["Runeclaw Bear"], [mist, "Shock", "Shock"], ["Hill Giant"])
    t.cast(mist)
    t.cast("Shock", OPPONENT)
    assert t.life() == (20, 19)
    t.cast("Shock", "Runeclaw Bear")
    assert t.names() == ["Runeclaw Bear"]


def test_back_at_them() -> None:
    laugh = new(
        "Rare Laugh",
        "Prevent all damage that would be dealt to you and planeswalkers you control this turn by "
        "sources you don't control. If damage from a creature source is prevented this way, Rare "
        "Laugh deals that much damage to that creature. If damage from a noncreature source is "
        "prevented this way, Rare Laugh deals that much damage to the source's controller.",
        SPELL,
    )
    t = Table([], [laugh, "Shock"], ["Hill Giant", "Runeclaw Bear"])
    t.cast(laugh)
    # What is your own isn't prevented.
    t.cast("Shock", ME)
    assert t.life() == (18, 20)
    # What theirs would deal hurts it instead.
    t = Table([], [laugh], ["Hill Giant"])
    until(t, "Attackers")
    t.game.submit(T.Attack({}))
    until(t, "Attackers")
    t.game.submit(T.Attack({t.the("Hill Giant").id: ME}))
    while not t.options(T.Cast, laugh):
        t.game.submit(T.Choose(0))
    t.cast(laugh)
    t.to("PostcombatMain")
    assert (t.life(), t.names(player=1)) == ((20, 20), [])


# ---- Attackers and blockers ----


def test_who_was_attacked() -> None:
    tenor = new(
        "Rare Front",
        "Whenever Rare Front attacks, you gain X life, where X is the number of opponents you "
        "attacked this turn.",
    )
    t = Table([tenor])
    swing(t, tenor)
    t.to("PostcombatMain")
    assert t.life() == (21, 18)


def test_those_it_attacked_lose() -> None:
    angel = new(
        "Rare Destiny",
        "At the beginning of your end step, each player Rare Destiny attacked this turn loses the "
        "game.",
    )
    t = Table([angel, "Hill Giant"])
    swing(t, "Hill Giant")
    t.to("Upkeep")
    assert t.game.decision
    t = Table([angel, "Hill Giant"])
    swing(t, angel)
    until_over(t)
    assert t.game.decision is None


def until_over(t: Table) -> None:
    for _ in range(200):
        if (d := t.game.decision) is None:
            return
        t.game.submit(T.Choose(0)) if d.reason == "Priority" else t.answer([], True, False)


def test_who_blocked_it() -> None:
    ferret = big(
        "Rare Ferret",
        "0",
        "9",
        "At end of combat, tap all creatures that blocked Rare Ferret this turn.",
    )
    t = Table([ferret], [], ["Hill Giant", "Gray Ogre"])
    swing(t, ferret)
    until(t, "Blockers")
    t.game.submit(block(t, {"Hill Giant": ferret}))
    t.to("PostcombatMain")
    assert t.the("Hill Giant").tapped
    assert not t.the("Gray Ogre").tapped


def test_the_others_cannot_block() -> None:
    mark = new(
        "Rare Mark",
        "Target creature an opponent controls blocks this turn if able. Untap that creature. Other "
        "creatures that player controls can't block this turn.",
        SORCERY,
    )
    t = Table(["Runeclaw Bear"], [mark], ["Hill Giant", "Gray Ogre"])
    t.cast(mark, "Hill Giant")
    swing(t, "Runeclaw Bear")
    d = until(t, "Blockers")
    assert not d.allows(T.Block({}))
    assert not d.allows(block(t, {"Gray Ogre": "Runeclaw Bear"}))
    assert d.allows(block(t, {"Hill Giant": "Runeclaw Bear"}))


def test_past_the_blockers() -> None:
    focus = new(
        "Rare Focus",
        "You may have creatures you control assign their combat damage this turn as though they "
        "weren't blocked.",
        SORCERY,
    )
    for cast, life in ((True, 17), (False, 20)):
        t = Table(["Hill Giant"], [focus], [big("Rare Wall")])
        if cast:
            t.cast(focus)
        swing(t, "Hill Giant")
        until(t, "Blockers")
        t.game.submit(block(t, {"Rare Wall": "Hill Giant"}))
        t.to("PostcombatMain")
        assert t.life() == (20, life)


def test_its_toughness_for_a_turn() -> None:
    beach = new(
        "Rare Beach",
        "Target creature you control assigns combat damage equal to its toughness rather than its "
        "power this turn.",
        SORCERY,
    )
    t = Table([big("Rare Wall"), "Hill Giant"], [beach])
    t.cast(beach, "Rare Wall")
    swing(t, "Rare Wall", "Hill Giant")
    t.to("PostcombatMain")
    assert t.life() == (20, 11)


def test_walls_that_fight() -> None:
    arcades = new(
        "Rare Arcades",
        "Each creature you control with defender assigns combat damage equal to its toughness "
        "rather than its power and can attack as though it didn't have defender.",
        ENCHANTMENT,
    )
    wall = big("Rare Rampart", "0", "5", "Defender")
    t = Table([arcades, wall])
    swing(t, wall)
    t.to("PostcombatMain")
    assert t.life() == (20, 15)


def test_only_while_it_has_vigilance() -> None:
    footing = new(
        "Rare Footing",
        "Enchant creature\nAs long as enchanted creature has vigilance, it assigns combat damage "
        "equal to its toughness rather than its power.",
        "Enchantment — Aura",
    )
    plain = big("Rare Plain", "3", "6", "")
    for creature, life in ((big("Rare Wall"), 14), (plain, 17)):
        t = Table([creature], [footing])
        t.cast(footing, creature)
        swing(t, creature)
        t.to("PostcombatMain")
        assert t.life() == (20, life)


def test_unless_it_attacked() -> None:
    furor = new(
        "Rare Furor", "At the beginning of your end step, sacrifice Rare Furor unless it attacked "
        "this turn.",
    )  # fmt: skip
    t = Table([furor])
    t.attack(furor)
    t.to("End")
    assert t.names() == [furor]
    t = Table([furor])
    t.to("End")
    assert t.names() == []


# ---- Life ----


def test_two_exchange_life() -> None:
    conduit = new("Rare Conduit", "Two target players exchange life totals.", SORCERY)
    t = Table([], [conduit, "Shock"])
    t.cast("Shock", OPPONENT)
    t.cast(conduit, ME, OPPONENT)
    assert t.life() == (18, 20)


def test_as_much_as_at_first() -> None:
    archangel = new(
        "Rare Archangel",
        "When Rare Archangel enters, if your life total is less than your starting life total, it "
        "becomes equal to your starting life total.",
    )
    t = Table([], [archangel, "Shock"])
    t.cast("Shock", ME)
    t.cast(archangel)
    assert t.life()[0] == 20
    gain = new("Rare Gain", "You gain 5 life.", SPELL)
    t = Table([], [archangel, gain])
    t.cast(gain)
    t.cast(archangel)
    assert t.life()[0] == 25


# ---- Damage ----


def test_three_targets() -> None:
    cone = new(
        "Rare Cone",
        "Rare Cone deals 1 damage to any target, 2 damage to another target, and 3 damage to a "
        "third target.",
        SORCERY,
    )
    t = Table([], [cone], ["Hill Giant", "Gray Ogre"])
    t.cast(cone, OPPONENT, "Gray Ogre", "Hill Giant")
    assert t.life() == (20, 19)
    assert t.names(player=1) == []


def test_all_of_them_are_exiled() -> None:
    spike = new(
        "Rare Spike",
        "Rare Spike deals 2 damage to target creature, 3 damage to another target creature, and 4 "
        "damage to a third target creature. If a creature dealt damage this way would die this "
        "turn, exile it instead.",
        SORCERY,
    )
    t = Table(
        [], [spike, "Doom Blade"], ["Gray Ogre", "Hill Giant", big("Rare Wall"), "Centaur Courser"]
    )
    t.cast(spike, "Gray Ogre", "Hill Giant", "Rare Wall")
    assert t.names("exile", 1) == ["Gray Ogre", "Hill Giant"]
    t.cast("Doom Blade", "Centaur Courser")
    assert t.names("graveyard", 1) == ["Centaur Courser"]


def test_more_for_what_is_blue() -> None:
    blue = new("Rare Blue", "Vigilance", mana_cost="{U}", power="1", toughness="4")
    barrage = new(
        "Rare Barrage",
        "Rare Barrage deals 1 damage to target creature or planeswalker. It deals 5 damage instead "
        "if that target is white and/or blue.",
        SPELL,
    )
    t = Table([], [barrage, barrage], [blue, "Hill Giant"])
    t.cast(barrage, blue)
    t.cast(barrage, "Hill Giant")
    assert t.names(player=1) == ["Hill Giant"]


def test_each_other_creature() -> None:
    bond = new(
        "Rare Bond",
        "Choose target creature. Whenever that creature is dealt damage this turn, it deals that "
        "much damage to each other creature and each player.",
        SPELL,
    )
    wall = big("Rare Wall")
    t = Table(["Runeclaw Bear"], [bond, "Shock"], [wall, "Hill Giant"])
    t.cast(bond, wall)
    t.cast("Shock", wall)
    assert t.life() == (18, 18)
    assert (t.names(), t.the(wall).damage) == ([], 2)


def test_each_creature_hurts_itself() -> None:
    reckoning = new(
        "Rare Reckoning", "Each creature deals damage to itself equal to its power.", SORCERY
    )
    t = Table(["Hill Giant"], [reckoning], [big("Rare Wall")])
    t.cast(reckoning)
    assert (t.names(), t.names(player=1)) == ([], ["Rare Wall"])
    assert t.the("Rare Wall").damage == 3


def test_as_much_as_was_dealt() -> None:
    corrupt = new(
        "Rare Corrupt",
        "Rare Corrupt deals 4 damage to any target. You gain life equal to the damage dealt this "
        "way.",
        SORCERY,
    )
    t = Table([], [corrupt])
    t.cast(corrupt, OPPONENT)
    assert t.life() == (24, 16)


def test_until_your_next_turn() -> None:
    still = new(
        "Rare Still",
        "Until your next turn, whenever a creature becomes tapped, destroy it.",
        SORCERY,
    )
    t = Table(["Hill Giant"], [still], ["Gray Ogre"])
    t.cast(still)
    swing(t, "Hill Giant")
    t.to("PostcombatMain")
    assert t.names() == []
    # In the turn of the other player as well.
    until(t, "Attackers")
    t.game.submit(T.Attack({t.the("Gray Ogre").id: ME}))
    t.to("PostcombatMain")
    assert t.names(player=1) == []


# ---- What the event is about ----


def test_a_player_or_a_planeswalker() -> None:
    curse = new(
        "Rare Curse",
        "Enchant player\nAt the beginning of enchanted player's upkeep, Rare Curse deals 1 damage to "
        "that player or a planeswalker that player controls.",
        "Enchantment — Aura",
    )
    t = Table([], [curse])
    t.cast(curse, OPPONENT)
    t.to("Upkeep")
    assert t.life() == (20, 19)


def test_what_is_attached_to_the_target() -> None:
    bare = new("Rare Bare", "Destroy all Auras attached to target creature.", SORCERY)
    aura = new(
        "Rare Aura", "Enchant creature\nEnchanted creature gets +1/+1.", "Enchantment — Aura"
    )
    t = Table(["Hill Giant", "Gray Ogre"], [aura, aura, bare])
    t.cast(aura, "Hill Giant")
    t.cast(aura, "Gray Ogre")
    t.cast(bare, "Hill Giant")
    assert (t.size("Hill Giant"), t.size("Gray Ogre")) == ((3, 3), (3, 3))


def test_the_one_with_the_least() -> None:
    nodes = new(
        "Rare Nodes",
        "Destroy the creature with the least power. It can't be regenerated. If two or more "
        "creatures are tied for least power, you choose one of them.",
        SORCERY,
    )
    t = Table(["Runeclaw Bear"], [nodes], ["Gray Ogre", "Hill Giant"])
    t.cast(nodes, "Gray Ogre")
    assert (t.names(), t.names(player=1)) == (["Runeclaw Bear"], ["Hill Giant"])


def test_the_player_with_the_least_life_takes_it() -> None:
    keeper = new(
        "Rare Keeper",
        "At the beginning of your upkeep, the player with the lowest life total gains control of "
        "Rare Keeper. If two or more players are tied for lowest life total, you choose one of them, "
        "and that player gains control of Rare Keeper.",
    )
    t = Table([], ["Shock"], [keeper])
    t.cast("Shock", ME)
    t.to("Upkeep")
    t.settle()
    assert t.names() == [keeper]


def test_they_choose_the_target() -> None:
    abyss = new(
        "Rare Abyss",
        "At the beginning of each player's upkeep, destroy target nonartifact creature that player "
        "controls of their choice. It can't be regenerated.",
        ENCHANTMENT,
    )
    t = Table([abyss, "Hill Giant"], [], ["Gray Ogre"])
    t.to("Upkeep")
    t.settle()
    assert (t.names(), t.names(player=1)) == (["Hill Giant", abyss], [])


def test_half_of_what_each_has() -> None:
    pox = new("Rare Pox", "Each player loses half their life, rounded up.", SORCERY)
    t = Table([], [pox, "Shock"])
    t.cast("Shock", OPPONENT)
    t.cast(pox)
    assert t.life() == (10, 9)


def test_no_extra_turns() -> None:
    gnat = new(
        "Rare Gnat",
        "If an opponent would begin an extra turn, that player skips that turn instead.",
        ENCHANTMENT,
    )
    warp = new("Rare Warp", "Take an extra turn after this one.", SORCERY)
    for theirs, next_is in (([], ME), ([gnat], OPPONENT)):
        t = Table([], [warp], theirs)
        t.cast(warp)
        t.to("End")
        t.to("Upkeep")
        assert t.game.decision.player == next_is.number
