"""The last of what is left for later: until a step, a game not lost, what died this way. [CR 603.7]"""

import pytest
from test_keywords_given import meaning, new
from test_library import OPPONENT, Table

from mtg_cards import Refused
from mtg_sim import types as T

BEAR, GIANT = "Runeclaw Bear", "Hill Giant"
SPARED = (
    "Choose an opponent. At the beginning of that player's next end step, you draw a card if they didn't attack you that "
    "turn. Otherwise, create three 1/1 white Human Soldier creature tokens."
)


def test_until_your_next_upkeep() -> None:
    """[CR 500.4] Still so in the opponent's turn, no more once the upkeep has begun."""
    name = new(
        "Resting Tutor",
        "Until your next upkeep, target creature gets +2/+2.",
        "Sorcery",
    )
    t = Table([BEAR], [name])
    t.cast(name, BEAR)
    assert t.size(BEAR) == (4, 4)
    t.to("Upkeep")
    assert t.game.observe(0).active == 1 and t.size(BEAR) == (4, 4)
    t.to("End")
    assert t.size(BEAR) == (4, 4)
    t.to("Upkeep")
    assert t.game.observe(0).active == 0 and t.size(BEAR) == (2, 2)


def test_the_step_is_said() -> None:
    assert "NextStepOf(End, You)" in meaning(
        "Target creature gains flying until your next end step.", "Sorcery"
    )
    with pytest.raises(Refused):  # Nothing in it lasts.
        meaning("Until your next upkeep, draw a card.", "Sorcery")


def test_not_lost() -> None:
    """[CR 614.1a, 704.5a] Only the next time."""
    name = new(
        "Resting Reversal",
        "The next time you would lose the game this turn, instead draw seven cards and your life total becomes 1.",
        "Instant",
    )
    drain = new("Resting Drain", "You lose 30 life.", "Sorcery")
    t = Table([], [name, drain, drain])
    t.cast(name)
    t.cast(drain)
    assert t.life()[0] == 1 and t.drawn() == 7 and t.game.decision
    t.cast(drain)
    assert t.game.decision is None


def test_lost_without_it() -> None:
    drain = new("Resting Drain", "You lose 30 life.", "Sorcery")
    t = Table([], [drain])
    t.cast(drain)
    assert t.game.decision is None


def test_for_each_that_died() -> None:
    """[CR 700.4] What can't be destroyed or is exiled instead hasn't died; a token has."""
    name = new(
        "Resting Infestation",
        "Destroy all creatures target player controls. For each creature that died this way, that player creates two 1/1 "
        "red Goblin creature tokens.",
        "Sorcery",
    )
    rock = new("Resting Rock", "Indestructible", power="3", toughness="3")
    t = Table([BEAR], [name], [BEAR, GIANT, rock])
    t.cast(name, OPPONENT)
    theirs = t.names(player=1)
    assert theirs.count("Goblin Token") == 4 and rock in theirs and len(theirs) == 5
    assert t.names() == [BEAR]

    maker = new("Resting Maker", "Create a 2/2 green Bear creature token.", "Instant")
    t = Table([], [name, maker])
    t.cast(maker)
    t.cast(name, T.Player(0))
    assert t.names() == ["Goblin Token"] * 2

    void = new("Resting Void", "If a creature would die, exile it instead.", "Enchantment")
    t = Table([void], [name], [BEAR])
    t.cast(name, OPPONENT)
    assert t.names(player=1) == []


def test_each_attack_hurts_the_chosen_one() -> None:
    """The target was chosen before; nothing is asked at the attack. [CR 603.7c]"""
    name = new(
        "Resting Negotiation",
        "Choose target creature an opponent controls. Whenever you attack this turn, ~ deals damage equal to the number of "
        "attacking creatures to that creature.",
        "Sorcery",
    )
    t = Table([BEAR, GIANT], [name], [GIANT, BEAR])
    t.cast(name, BEAR)
    assert BEAR in t.names(player=1)
    mine = {c.id for c in t.cards() if c.name in (BEAR, GIANT)}
    while t.game.observe(0).step != "PostcombatMain":
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            t.game.submit(T.Attack(dict.fromkeys(mine, OPPONENT)))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    assert t.names(player=1) == [GIANT]


def test_sacrificed_for_life() -> None:
    """[CR 608.2h] Its toughness as it last was; nothing for what is gone before."""
    name = new(
        "Resting Embrace",
        "Untap target creature you don't control and gain control of it. It gains haste until end of turn. At the "
        "beginning of the next end step, sacrifice it. If you do, you gain life equal to its toughness.",
        "Instant",
    )
    doom = new("Resting Doom", "Destroy target creature.", "Instant")
    t = Table([], [name, doom], [GIANT])
    t.cast(name, GIANT)
    assert t.names() == [GIANT]
    t.to("End")
    assert t.names() == [] and t.life() == (23, 20)
    t = Table([], [name, doom], [GIANT])
    t.cast(name, GIANT)
    t.cast(doom, GIANT)
    t.to("End")
    assert t.life() == (20, 20)


@pytest.mark.parametrize("attacks", [False, True])
def test_spared_or_not(attacks: bool) -> None:
    """[CR 508.6]"""
    name = new("Resting Prince", SPARED, "Sorcery")
    t = Table([], [name], [BEAR])
    t.cast(name)
    t.to("End")
    assert t.names() == [] and t.drawn() == 0  # It is the end step of that player that counts.
    [bear] = [c.id for c in t.cards(player=1) if c.name == BEAR]
    me = type(OPPONENT)(0)
    for _ in range(200):
        view, d = t.game.observe(0), t.game.decision
        assert d
        if view.active == 1 and view.step == "End" and d.reason == "Priority" and not view.stack:
            break
        if d.reason == "Attackers":
            t.game.submit(T.Attack({bear: me} if attacks else {}))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    assert t.life()[0] == (18 if attacks else 20)
    assert (len(t.names()), t.drawn()) == ((3, 0) if attacks else (0, 1))


def test_what_died_comes_as_something_else() -> None:
    """Lorcan's: the card in the graveyard is what is put onto the battlefield. [CR 400.7]"""
    name = "Lorcan, Warlock Collector"
    doom = new("Resting Doom", "Destroy target creature.", "Instant")
    t = Table([name], [doom, doom], [GIANT])
    t.cast(doom, GIANT)
    assert t.names() == sorted([GIANT, name]) and t.life() == (16, 20)
    t.cast(doom, GIANT)
    assert t.names() == [name] and t.names("graveyard", 1) == []
    assert t.names("exile", 1) == [GIANT]

    t = Table([name], [doom], [GIANT])
    t.cast(doom, GIANT, yes=False)
    assert t.names() == [name] and t.life() == (20, 20)


def test_what_is_put_down_this_way_can_be_attached() -> None:
    """Gilgamesh's. [CR 603.12]"""
    blade = new(
        "Resting Blade",
        "Equipped creature gets +2/+0.\nEquip {3}",
        "Artifact — Equipment",
    )
    name = new(
        "Resting Master",
        "Whenever ~ enters or attacks, look at the top six cards of your library. You may put any number of Equipment cards "
        "from among them onto the battlefield. Put the rest on the bottom of your library in a random order. When you put "
        "one or more Equipment onto the battlefield this way, you may attach one of them to a Warrior you control.",
        "Creature — Human Warrior",
        power="3",
        toughness="3",
    )
    t = Table([], [name], library={blade: 40})
    t.cast(name, *[blade] * 6)
    assert t.names().count(blade) == 6 and t.size(name) == (5, 3)
    t = Table([], [name])
    t.cast(name)
    assert t.names() == [name] and t.size(name) == (3, 3)


def test_a_curse_on_every_spell_but_the_first() -> None:
    new("Resting Nothing", "You gain 1 life.", "Instant")
    name = new(
        "Resting Curse",
        "Enchant player\nWhenever enchanted player casts a spell other than the first spell they cast each turn or copies "
        "a spell, this Aura deals 2 damage to them.",
        "Enchantment — Aura",
    )
    t = Table([], [name, "Resting Nothing", "Resting Nothing"])
    t.cast(name, T.Player(0))
    assert t.life() == (20, 20)
    t.cast("Resting Nothing")  # The Curse was the first.
    assert t.life() == (19, 20)
    t.cast("Resting Nothing")
    assert t.life() == (18, 20)


def test_a_random_player_and_then_a_fight() -> None:
    """Strax's: without another creature of that player there is no target."""
    name = new(
        "Resting Nurse",
        "{2}, Sacrifice an artifact: Choose a player at random. When you do, ~ fights another target creature that player "
        "controls.\nWhenever ~ deals damage to a creature, put a +1/+1 counter on ~.",
        power="4",
        toughness="4",
    )
    scrap = new("Resting Scrap", "Indestructible", "Artifact")
    t = Table([name, scrap, BEAR], [], [BEAR])
    t.activate(name)
    assert t.size(name) == (5, 5)
    assert len(t.names()) + len(t.names(player=1)) == 2
    t = Table([name, scrap])
    t.activate(name)
    assert t.size(name) == (4, 4)


def test_each_exiles_one() -> None:
    """Augusta's: lands don't count."""
    name = new(
        "Resting Returned",
        "Whenever ~ attacks, each player exiles a card from their graveyard. When one or more nonland cards are exiled this "
        "way, put that many +1/+1 counters on target attacking creature.",
    )
    t = Table([name], graveyard=[GIANT])
    t.attack(name)
    assert t.size(name) == (3, 3) and t.names("graveyard") == []
    t = Table([name], graveyard=["Forest"])
    t.attack(name)
    assert t.size(name) == (2, 2)


def test_once_for_all_that_a_spell_damages() -> None:
    """[CR 603.2c] And for each spell of its own."""
    name = new("Resting Torch", "Whenever a spell you control deals damage, draw a card.")
    storm = new("Resting Storm", "~ deals 1 damage to each creature and each player.", "Sorcery")
    t = Table([name, GIANT], [storm, storm], [GIANT])
    t.cast(storm)
    assert t.drawn() == 1
    t.cast(storm)
    assert t.drawn() == 2


def test_once_for_each_player_who_mills(monkeypatch: pytest.MonkeyPatch) -> None:
    name = new(
        "Resting Miller", "Whenever a player mills one or more creature cards, you gain 1 life."
    )
    mill = new("Resting Grind", "Each player mills three cards.", "Sorcery")
    mine = new("Resting Mine", "You mill three cards.", "Sorcery")
    t = Table([name], [mill, mine], library={BEAR: 40})
    t.cast(mine)
    assert t.life() == (21, 20)
    t.cast(mill)  # There are only lands in the opponent's library.
    assert len(t.cards("graveyard", 1)) == 3 and t.life() == (22, 20)
    monkeypatch.setattr("test_library.LIBRARY", {BEAR: 40})
    t = Table([name], [mill], library={BEAR: 40})
    t.cast(mill)
    assert t.life() == (22, 20)
