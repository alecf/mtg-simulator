"""Which modes can be chosen, what is said around them, and what some of them are made of, from Oracle
text. What is expected here was written from the text and the rules."""

import pytest
from test_rules_choices import Chooser, Mode, meaning, new, refused

from mtg_sim import types as T

BEAR, GIANT, ELF = "Runeclaw Bear", "Hill Giant", "Llanowar Elves"
THEM = T.Player(1)
THREE = "\n• You gain 2 life.\n• Draw a card.\n• Each opponent loses 1 life."


# ---- Which modes ----


def test_one_that_has_not_been_chosen_this_turn() -> None:
    name = new(
        "Test Alliance",
        "Whenever another creature you control enters, choose one that hasn't been chosen this turn —"
        + THREE,
    )
    t = Chooser([name], [ELF, ELF, ELF, ELF])
    t.cast(ELF, Mode(0))
    decided = []
    t.game.submit(T.Choose(t.options(T.Cast, ELF)[0]))
    while t.game.decision and t.game.decision.reason != "Priority" or len(t.names()) < 3:
        d = t.game.decision
        assert d
        if isinstance(d.kind, T.ChooseOne) and isinstance(d.kind.options[0], T.ChooseMode):
            decided = list(d.kind.options)
            break
        t.answer([], True, False)
    # What was chosen before can't be chosen. [CR 700.2]
    assert decided == [T.ChooseMode(1), T.ChooseMode(2)]
    t.settle(Mode(1))
    t.cast(ELF, Mode(2))
    t.cast(ELF)  # None is left, so it does nothing. [CR 603.3c]
    assert t.life() == (22, 19) and t.drawn() == 1


def test_one_that_has_not_been_chosen_at_all() -> None:
    name = new("Test Kit", "{1}: Choose one that hasn't been chosen —" + THREE, "Artifact")
    t = Chooser([name, name])
    t.activate(name, Mode(0))
    t.to("PostcombatMain")
    t.activate(name, Mode(2))
    t.activate(name, Mode(1), nth=1)  # The other one hasn't been asked yet.
    assert t.life() == (22, 19) and t.drawn() == 1
    assert "fresh: Ever" in meaning("{1}: Choose one that hasn't been chosen —" + THREE)


def test_one_at_random() -> None:
    name = new("Test Mood", "When this creature enters, choose one at random —" + THREE)
    seen = set()
    for seed in range(1, 25):
        t = Chooser([], [name], seed=seed)
        t.cast(name)  # Nobody is asked.
        seen.add((*t.life(), t.drawn()))
    assert seen == {(22, 20, 0), (20, 20, 1), (20, 19, 0)}


def test_both_if_something_is_so() -> None:
    text = (
        "Choose one. If you control a Goblin as you cast this spell, you may choose both instead.\n"
        "• You gain 2 life.\n• Draw a card."
    )
    name = new("Test Will", text, "Sorcery")
    t = Chooser([], [name])
    t.cast(name, Mode(0))
    assert t.life() == (22, 20) and t.drawn() == 0
    t = Chooser(["Raging Goblin"], [name, name])
    t.cast(name, Mode(0), Mode(1))
    assert t.life() == (22, 20) and t.drawn() == 1
    t.cast(name, Mode(0))  # They may.
    assert t.life() == (24, 20) and t.drawn() == 1


def test_both_that_must_be_chosen() -> None:
    name = new(
        "Test Titan",
        "When this creature enters, choose one. If you have no cards in hand, choose both instead.\n"
        "• You gain 2 life.\n• Draw a card.",
    )
    t = Chooser([], [name, BEAR])
    t.cast(name, Mode(0))
    assert t.life() == (22, 20) and t.drawn() == 0
    t = Chooser([], [name])
    t.cast(name, Mode(0), Mode(1))
    assert t.life() == (22, 20) and t.drawn() == 1


def test_as_many_as_there_are() -> None:
    name = new(
        "Test Trials",
        "When this creature enters, choose up to X, where X is the number of Elves you control —"
        + THREE,
    )
    t = Chooser([ELF, ELF], [name])
    t.cast(name, Mode(0), Mode(2))
    assert t.life() == (22, 19)
    t = Chooser([], [name])
    t.cast(name)
    assert t.life() == (20, 20) and t.drawn() == 0


def test_x_modes_of_a_spell() -> None:
    # The engine asks for the modes before X. When it doesn't, this can be read.
    refused("Choose X. You may choose the same mode more than once." + THREE, "Sorcery")


def test_different_players() -> None:
    name = new(
        "Test Duo",
        "When this creature enters, choose one or both. Each mode must target a different player.\n"
        "• Target player gains 3 life.\n• Target player loses 1 life.",
    )
    t = Chooser([], [name])
    t.cast(name, Mode(0), Mode(1), T.Player(0), THEM)
    assert t.life() == (23, 19)


# ---- What is said around them ----


def test_modes_after_paying() -> None:
    name = new(
        "Test Hylda",
        "When this creature enters, you may discard a card. When you do, choose one —\n"
        "• This creature deals 3 damage to any target.\n• You gain 2 life.",
    )
    t = Chooser([], [name, ELF], [BEAR])
    t.cast(name, Mode(0), BEAR)
    assert t.names(player=1) == [] and t.names("graveyard") == [ELF]
    t = Chooser([], [name, ELF], [BEAR])
    t.cast(name, yes=False)
    assert t.names(player=1) == [BEAR] and t.names("hand") == [ELF] and t.life() == (20, 20)


def test_as_many_modes_as_were_paid_for() -> None:
    name = new(
        "Test Frillback",
        "When this creature enters, you may pay {G} up to three times. When you pay this cost one or "
        "more times, choose up to that many —" + THREE,
    )
    t = Chooser([], [name])
    t.cast(name, 2, Mode(0), Mode(1))
    assert t.life() == (22, 20) and t.drawn() == 1
    t = Chooser([], [name])
    t.cast(name, 0)
    assert t.life() == (20, 20) and t.drawn() == 0


def test_what_is_done_with_each_mode() -> None:
    name = new(
        "Test Zuko",
        "{1}: Choose one that hasn't been chosen and you lose 2 life —\n• Draw a card.\n"
        "• Put a +1/+1 counter on this creature.",
    )
    t = Chooser([name])
    t.activate(name, Mode(1))
    assert t.life() == (18, 20) and t.size(name) == (3, 3)


def test_what_comes_after_the_modes() -> None:
    name = new(
        "Test Flux",
        "Choose one —\n• You gain 2 life.\n• Each opponent loses 1 life.\nDraw a card.",
        "Instant",
    )
    t = Chooser([], [name, name])
    t.cast(name, Mode(0))
    t.cast(name, Mode(1))
    assert t.life() == (22, 19) and t.drawn() == 2
    refused("Choose one or both —\n• You gain 2 life.\n• Scry 1.\nDraw a card.", "Instant")


def test_modes_that_are_parts_of_a_sentence() -> None:
    text = (
        "At the beginning of your upkeep, choose one at random. Create a red and white creature token "
        "with those characteristics.\n• 3/1 Human Warrior with haste.\n• 1/2 Human Soldier with "
        'haste and "When this token enters, it deals 1 damage to any target."'
    )
    ron = meaning(text, "Enchantment")
    assert (
        'subtypes: ["Human", "Warrior"], power: N(3), toughness: N(1), abilities: [Keyword(Haste)]'
        in ron
    )
    assert "Keyword(Haste), Triggered(when: Moves(what: [This], to: Battlefield)" in ron
    name = new(
        "Test Shape",
        "Choose one. Until end of turn, target creature you control has that base power and toughness, "
        "becomes that creature type, and gains that ability.\n• 1/3 Goblin with hexproof.\n"
        "• 3/3 Elf with trample.",
        "Instant",
    )
    t = Chooser([BEAR], [name])
    t.cast(name, Mode(1), BEAR)
    assert t.size(BEAR) == (3, 3) and "Trample" in t.keywords(BEAR)


def test_cards_that_the_modes_name() -> None:
    name = new(
        "Test Control",
        "Choose up to two. Return those cards from your graveyard to your hand.\n"
        "• Target artifact card.\n• Target creature card.\n• Target land card.",
        "Sorcery",
    )
    t = Chooser([], [name], graveyard=[BEAR, "Memnite", "Shock"])
    t.cast(name, Mode(0), Mode(1), "Memnite", BEAR)
    assert sorted(t.names("hand")) == ["Memnite", BEAR]


@pytest.mark.parametrize(
    "head",
    [
        "Choose one. If you control a Goblin, you may choose three instead.",
        "Choose up to that many —",
        "Choose one that hasn't been chosen by anyone —",
        "You may choose two —",
    ],
)
def test_modes_that_are_not_understood(head: str) -> None:
    refused(head + THREE, "Sorcery")


# ---- Counters of any kind ----


def test_counters_of_any_kind() -> None:
    name = new("Test Act", "Remove up to two counters from target creature.", "Instant")
    ready = new("Test Growth 2", "Put two +1/+1 counters on target creature.", "Instant")
    t = Chooser([BEAR], [ready, name, name])
    t.cast(ready, BEAR)
    assert t.size(BEAR) == (4, 4)
    t.cast(name, BEAR, yes=False)
    assert t.size(BEAR) == (4, 4)
    t.cast(name, BEAR)
    assert t.size(BEAR) == (2, 2)


def test_a_counter_that_must_go() -> None:
    name = new("Test Spinal", "{1}: Remove a counter from target permanent.")
    ready = new("Test Growth 3", "Put a +1/+1 counter on target creature.", "Instant")
    t = Chooser([name, BEAR], [ready])
    t.cast(ready, BEAR)
    t.activate(name, BEAR, yes=False)
    assert t.size(BEAR) == (2, 2)
    t.activate(name, BEAR)  # There is none now.
    assert t.size(BEAR) == (2, 2)


def test_for_each_counter_that_went() -> None:
    name = new(
        "Test Hex",
        "{X}{G}: Remove up to X counters from target permanent. For each counter removed this way, this "
        "creature gets +1/+0 until end of turn.",
    )
    ready = new("Test Growth 4", "Put two +1/+1 counters on target creature.", "Instant")
    t = Chooser([name, BEAR], [ready])
    t.cast(ready, BEAR)
    t.activate(name, 3, BEAR)
    assert t.size(BEAR) == (2, 2) and t.size(name) == (4, 2)


def test_any_number_of_counters() -> None:
    name = new("Test Rhys", "{1}: Remove any number of counters from target creature you control.")
    ready = new("Test Growth 5", "Put three +1/+1 counters on target creature.", "Instant")
    t = Chooser([name, BEAR], [ready])
    t.cast(ready, BEAR)
    t.activate(name, BEAR)
    assert t.size(BEAR) == (2, 2)


def test_players_lose_counters() -> None:
    name = new("Test Act 2", "Each opponent loses all counters.", "Sorcery")
    ready = new("Test Rad", "Target player gets three rad counters.", "Sorcery")
    t = Chooser([], [ready, ready, name])
    t.cast(ready, THEM)
    t.cast(ready, T.Player(0))
    t.cast(name)
    me, them = t.game.observe(0).players
    assert not dict(them.counters) and dict(me.counters) == {"rad": 3}


# ---- Twice X ----


def test_twice_x() -> None:
    name = new("Test Drown", "Target player mills twice X cards.", "Sorcery", mana_cost="{X}{G}")
    t = Chooser([], [name])
    t.cast(name, 2, THEM)
    assert len(t.cards("graveyard", 1)) == 4
    more = new(
        "Test Crackle",
        "Test Crackle deals five times X damage to each of up to X targets.",
        "Sorcery",
        mana_cost="{X}{X}{X}{G}",
    )
    t = Chooser([], [more], [GIANT])
    t.cast(more, 2, THEM, GIANT)
    assert t.life() == (20, 10) and t.names(player=1) == []


def test_half_x() -> None:
    name = new("Test Wan", "Draw half X cards, rounded down.", "Sorcery", mana_cost="{X}{G}")
    t = Chooser([], [name, name])
    t.cast(name, 5)
    assert t.drawn() == 2
    refused("Draw half X cards.", "Sorcery")


# ---- A spell or a permanent ----


def test_a_spell_or_a_creature() -> None:
    name = new("Test Swat", "Return target spell or creature to its owner's hand.", "Instant")
    t = Chooser([], [name, name, GIANT], [BEAR])
    t.cast(name, BEAR)
    assert t.names(player=1) == []
    t.game.submit(T.Choose(t.options(T.Cast, GIANT)[0]))
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer([], True, False)
    t.cast(name, GIANT)
    assert t.names("hand") == [GIANT] and t.names() == []


def test_what_is_said_of_both() -> None:
    ron = meaning(
        "Return target spell or permanent with mana value 1 or greater to its owner's hand.",
        "Instant",
    )
    assert ron.count("ManaValue(Ge, N(1))") == 2


# ---- What enters with more counters ----


@pytest.mark.parametrize(("what", "size"), [(ELF, (3, 3)), (BEAR, (2, 2))])
def test_more_counters_if_its_mana_value_is_that(what: str, size: tuple[int, int]) -> None:
    name = new(
        "Test Return",
        "Return target creature card from your graveyard to the battlefield. If that card has mana value 1 "
        "or less, it enters with two additional +1/+1 counters on it.",
        "Sorcery",
    )
    t = Chooser([], [name], graveyard=[what])
    t.cast(name, what)
    assert t.size(what) == size


@pytest.mark.parametrize("so", ["If an Elf enters this way", "If it enters as a creature"])
def test_what_it_is_as_it_enters_is_not_what_the_card_is(so: str) -> None:
    """[CR 614.12]"""
    refused(
        f"Return target permanent card from your graveyard to the battlefield. {so}, it enters with an "
        "additional +1/+1 counter on it.",
        "Sorcery",
    )


def test_its_abilities_cannot_be_activated() -> None:
    name = new(
        "Test Koma",
        "{1}: Tap target permanent. Its activated abilities can't be activated this turn.",
    )
    pump = new("Test Pump", "{G}: You gain 1 life.")
    t = Chooser([name, pump])
    assert t.options(T.Activate, pump)
    t.activate(name, pump)
    assert not t.options(T.Activate, pump)


def test_each_creature_hurts_its_controller() -> None:
    name = new("Test Charm", "Each creature deals 1 damage to its controller.", "Instant")
    t = Chooser([BEAR], [name], [ELF, ELF, GIANT])
    t.cast(name)
    assert t.life() == (19, 17)


def test_more_lands() -> None:
    name = new("Test Bloom", "You may play up to two additional lands this turn.", "Sorcery")
    t = Chooser([], [name, "Forest", "Forest", "Forest", "Forest"])
    t.cast(name)
    for _ in range(3):
        t.land("Forest")
    assert not t.options(T.PlayLand, "Forest")


def test_suspended_cards() -> None:
    name = new(
        "Test Bug", "Remove two time counters from target permanent or suspended card.", "Instant"
    )
    late = new("Test Late", "Suspend 4—{G}\nTrample")
    t = Chooser([], [name, late])
    t.do(T.SpecialAction, late)
    [there] = t.cards("exile")
    assert dict(there.counters) == {"time": 4}
    t.cast(name, late)
    [there] = t.cards("exile")
    assert dict(there.counters) == {"time": 2}
