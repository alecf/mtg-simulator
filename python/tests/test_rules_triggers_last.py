"""Events and conditions that only a card or two ask about."""

import pytest
from test_keywords_given import meaning, new
from test_library import OPPONENT, Table
from test_rules_triggers import fight

from mtg_cards import Refused
from mtg_sim import types as T

BEAR, GIANT = "Runeclaw Bear", "Hill Giant"
ENCHANTMENT = "Enchantment"


@pytest.fixture(autouse=True)
def spells() -> None:
    new("Last Ping", "Last Ping deals 2 damage to any target.", "Instant", mana_cost="{R}", colors='["R"]')  # fmt: skip
    new("Last Doom", "Destroy target creature.", "Instant")
    new("Last Edict", "Sacrifice an artifact.", "Instant")
    new("Last Smash", "Destroy target artifact.", "Instant")
    new("Last Aura", "Enchant creature\nEnchanted creature gets +1/+1.", "Enchantment — Aura")
    new("Last Relic", "{T}: Add {C}.", "Artifact")


def test_a_spell_deals_damage_once() -> None:
    """[CR 603.2c]"""
    name = new("Last Commando", "Whenever an instant or sorcery spell you control deals damage, you gain 1 life.", ENCHANTMENT)  # fmt: skip
    new("Last Quake", "Last Quake deals 1 damage to each creature and each player.", "Sorcery")
    t = Table([name, GIANT], ["Last Quake"], [GIANT, GIANT])
    t.cast("Last Quake")
    assert t.life() == (20, 19)
    t = Table([name, BEAR])
    fight(t, [BEAR], [])
    assert t.life() == (20, 18)


def test_exactly_as_much_as_it_is_tough() -> None:
    name = new(
        "Last Shot",
        "Whenever a source you control deals noncombat damage to a creature equal to that creature's toughness, "
        "draw a card.",
        ENCHANTMENT,
    )
    for victim, cards in ((BEAR, 1), (GIANT, 0)):
        t = Table([name], ["Last Ping"], [victim])
        t.cast("Last Ping", victim)
        assert t.drawn() == cards


def test_only_target_is_hit() -> None:
    name = new(
        "Last Imodane",
        "Whenever an instant or sorcery spell you control that targets only a single creature deals damage to that "
        "creature, ~ deals that much damage to each opponent.",
    )
    t = Table([name], ["Last Ping", "Last Ping"], [GIANT])
    t.cast("Last Ping", GIANT)
    assert t.life() == (20, 18)
    t.cast("Last Ping", OPPONENT)
    assert t.life() == (20, 16)


def test_it_was_enchanted() -> None:
    """[CR 603.10a]"""
    name = new(
        "Last Conscript",
        "When this creature dies, if it was enchanted, you gain 3 life.",
    )
    t = Table([name], ["Last Doom"])
    t.cast("Last Doom", name)
    assert t.life()[0] == 20
    t = Table([name], ["Last Aura", "Last Doom"])
    t.cast("Last Aura", name)
    t.cast("Last Doom", name)
    assert t.life()[0] == 23


def test_it_was_not_sacrificed() -> None:
    name = new(
        "Last Miter",
        "Whenever an artifact you control is put into a graveyard from the battlefield, if it wasn't "
        "sacrificed, you may pay {3}. If you do, draw a card.",
        ENCHANTMENT,
    )
    t = Table([name, "Last Relic"], ["Last Edict"])
    t.cast("Last Edict")
    assert t.drawn() == 0
    t = Table([name, "Last Relic"], ["Last Smash"])
    t.cast("Last Smash", "Last Relic")
    assert t.drawn() == 1


def test_power_was_different() -> None:
    name = new(
        "Last Prophet",
        "Whenever a creature you control dies, if its power was different from its base power, draw a card.",
        ENCHANTMENT,
    )
    new("Last Shrink", "Target creature gets -1/-0 until end of turn.", "Instant")
    t = Table([name, BEAR], ["Last Doom"])
    t.cast("Last Doom", BEAR)
    assert t.drawn() == 0
    t = Table([name, BEAR], ["Last Shrink", "Last Doom"])
    t.cast("Last Shrink", BEAR)
    t.cast("Last Doom", BEAR)
    assert t.drawn() == 1


def test_control_that_is_lost() -> None:
    """[CR 603.10d] Not for what leaves the battlefield."""
    name = new(
        "Last Thief",
        "Whenever an opponent gains control of a permanent from you, you gain 5 life.",
        ENCHANTMENT,
    )
    new("Last Present", "Target opponent gains control of target creature you control.", "Sorcery")
    t = Table([name, BEAR], ["Last Doom"])
    t.cast("Last Doom", BEAR)
    assert t.life()[0] == 20
    t = Table([name, BEAR], ["Last Present"])
    t.cast("Last Present", OPPONENT, BEAR)
    assert t.life()[0] == 25


def test_from_elsewhere_than_the_hand() -> None:
    name = new(
        "Last Goblin",
        "Whenever you play a land or cast a spell from anywhere other than your hand, you gain 1 life.",
        ENCHANTMENT,
    )
    new("Last Again", "You gain 10 life.\nFlashback {1}", "Sorcery")
    t = Table([name], ["Last Again", "Forest"])
    t.cast("Last Again")
    t.land("Forest")
    assert t.life()[0] == 30
    t.cast("Last Again")
    assert t.life()[0] == 41


def test_its_ability_is_copied() -> None:
    """[CR 602.2b, 707.10]"""
    name = new(
        "Last Mentor",
        "Whenever you activate an ability that targets a creature or player, copy that ability. You may choose "
        "new targets for the copy.",
        ENCHANTMENT,
    )
    new(
        "Last Rod", "{1}: Last Rod deals 1 damage to any target.\n{2}: You gain 1 life.", "Artifact"
    )
    t = Table([name, "Last Rod"])
    t.activate("Last Rod", OPPONENT, OPPONENT)
    assert t.life() == (20, 18)
    t.activate("Last Rod", nth=1)
    assert t.life() == (21, 18)


def test_spell_or_ability_at_this_alone() -> None:
    name = new(
        "Last Bill",
        "Whenever you cast an instant or sorcery spell that targets only ~ or activate an ability that targets only "
        "~, copy that spell or ability. You may choose new targets for the copy.",
    )
    new("Last Growth", "Put a +1/+1 counter on target creature.", "Instant")
    new("Last Whetstone", "{1}: Put a +1/+1 counter on target creature.", "Artifact")
    t = Table([name, BEAR, "Last Whetstone"], ["Last Growth", "Last Growth"])
    t.cast("Last Growth", name)
    assert t.size(name) == (4, 4)
    t.activate("Last Whetstone", name)
    assert t.size(name) == (6, 6)
    t.cast("Last Growth", BEAR)
    assert (t.size(name), t.size(BEAR)) == ((6, 6), (3, 3))


def test_an_ability_that_entering_caused() -> None:
    """[CR 603.3b]"""
    name = new(
        "Last Proctor",
        "Whenever a permanent entering causes a triggered ability to trigger, counter that ability unless its "
        "controller pays {2}.",
        ENCHANTMENT,
    )
    new("Last Visitor", "When this creature enters, you gain 4 life.")
    for pays, life in ((True, 24), (False, 20)):
        t = Table([name], ["Last Visitor"])
        t.cast("Last Visitor", yes=pays)
        assert t.life()[0] == life


def test_mana_once_a_turn() -> None:
    name = new(
        "Last Carpet",
        "At the beginning of each of your main phases, if you haven't added mana with this ability this turn, you "
        "may add X mana of any one color, where X is the number of Islands target opponent controls.",
        ENCHANTMENT,
    )
    t = Table([name], step="Upkeep")
    t.to("PrecombatMain")
    assert len(t.game.observe(0).players[0].mana) == 5
    t.to("PostcombatMain")
    assert len(t.game.observe(0).players[0].mana) == 0


def test_the_first_otter_but_this_one() -> None:
    name = new(
        "Last Alania",
        "Whenever you cast a spell, if it's the first instant spell, the first sorcery spell, or the first Elf "
        "spell other than ~ you've cast this turn, you may have target opponent draw a card. If you do, copy that "
        "spell. You may choose new targets for the copy.",
        "Creature — Elf",
    )
    new("Last Elf", "", "Creature — Elf")
    t = Table(hand=[name, "Last Elf", "Last Elf"])
    t.cast(name)
    t.cast("Last Elf")
    assert t.names("battlefield").count("Last Elf") == 2 and t.drawn(1) == 1
    t.cast("Last Elf")
    assert t.names("battlefield").count("Last Elf") == 3 and t.drawn(1) == 1


def test_another_red_spell() -> None:
    """[CR 400.7d]"""
    name = new(
        "Last Hothead",
        "This creature enters with two -1/-1 counters on it unless you've cast another red spell this turn.",
        power="4", toughness="4", mana_cost="{3}{R}", colors='["R"]',
    )  # fmt: skip
    t = Table(hand=[name])
    t.cast(name)
    assert t.size(name) == (2, 2)
    t = Table(hand=["Last Ping", name])
    t.cast("Last Ping", OPPONENT)
    t.cast(name)
    assert t.size(name) == (4, 4)


def test_milled_creature() -> None:
    name = new(
        "Last Alchemist",
        "Whenever a creature card is put into an opponent's graveyard from their library, you gain 1 life.",
        ENCHANTMENT,
    )
    new("Last Grind", "Target opponent mills three cards.", "Sorcery")
    t = Table([name], ["Last Grind"])
    t.cast("Last Grind")
    assert t.life()[0] == 20  # Those were lands.


def test_as_many_as_it_had_counters() -> None:
    name = new(
        "Last Urchin",
        "Whenever a creature you control with one or more counters on it dies, you gain that much life.",
        ENCHANTMENT,
    )
    new("Last Three", "Put three +1/+1 counters on target creature.", "Sorcery")
    t = Table([name, BEAR, GIANT], ["Last Three", "Last Doom", "Last Doom"])
    t.cast("Last Three", BEAR)
    t.cast("Last Doom", GIANT)
    assert t.life()[0] == 20
    t.cast("Last Doom", BEAR)
    assert t.life()[0] == 23


def test_who_controls_it() -> None:
    """[CR 603.8]"""
    name = new(
        "Last Bombshell",
        "When a player other than ~'s owner controls it, that player sacrifices it. If the player does, ~ deals 7 "
        "damage to the player.",
        "Artifact Creature — Bear",
    )
    new("Last Present", "Target opponent gains control of target creature you control.", "Sorcery")
    t = Table([name], ["Last Present"])
    t.cast("Last Present", OPPONENT, name)
    assert t.life() == (20, 13) and name in t.names("graveyard")


def test_all_of_one_color() -> None:
    name = new("Last Cause", "Nonartifact creatures get +2/+2 as long as they all share a color.", ENCHANTMENT)  # fmt: skip
    t = Table([name, BEAR], theirs=["Llanowar Elves"])
    assert t.size(BEAR) == (4, 4)
    t = Table([name, BEAR], theirs=[GIANT])
    assert t.size(BEAR) == (2, 2)


@pytest.mark.parametrize(
    "text",
    [
        # Several sources would each be a trigger.
        "Whenever a source you control deals noncombat damage to one or more of your opponents during your turn, "
        "draw a card.",
        "Whenever you activate an ability of a creature, draw a card.",  # It could be a mana ability.
        "Whenever a creature enters, if it was enchanted, draw a card.",
        "Whenever ~ deals 4 or more damage, draw a card.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


def test_two_that_attack_you() -> None:
    """[CR 508.3b, 603.4]"""
    name = new(
        "Last Diplomat",
        "Whenever an opponent attacks with creatures, if two or more of those creatures are attacking you and/or "
        "planeswalkers you control, draw a card.",
    )
    for attackers, cards in (([BEAR, GIANT], 1), ([BEAR], 0)):
        t = Table([name], theirs=[BEAR, GIANT], active=1)
        done = False
        while not (done and t.game.observe(0).step == "PostcombatMain"):
            d = t.game.decision
            assert d
            if d.reason == "Attackers":
                t.game.submit(T.Attack({t.the(n).id: T.Player(0) for n in attackers}))
                done = True
            elif d.reason == "Blockers":
                t.game.submit(T.Block({}))
            else:
                t.game.submit(T.Choose(0))
        assert t.drawn() == cards


def test_other_cards_put_into_exile() -> None:
    """[CR 603.2c] Together once, and only from these two zones."""
    name = new(
        "Last Blade",
        "Whenever one or more cards are put into exile from your library and/or your graveyard, put a +1/+1 counter "
        "on Last Blade.",
    )
    new("Last Rest", "Exile the top two cards of your library.", "Sorcery")
    new("Last Path", "Exile target creature.", "Instant")
    t = Table([name, BEAR], ["Last Rest", "Last Path"])
    t.cast("Last Rest")
    assert t.size(name) == (3, 3)
    t.cast("Last Path", BEAR)
    assert t.size(name) == (3, 3)
