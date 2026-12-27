"""Other targets, repeated deeds, what something was, chosen cards, coins for each of several, face-down
cards, and goading, from Oracle text. What is expected here was written from the text and the rules."""

import pytest
from test_rules_choices import Chooser, Mode, meaning, new, refused

from mtg_sim import types as T

BEAR, GIANT, ELF = "Runeclaw Bear", "Hill Giant", "Llanowar Elves"
THEM = T.Player(1)


def begin(t: Chooser, name: str, *picks: object) -> None:
    """Cast this, and leave it on the stack."""
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    left = list(picks)
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer(left, True, False)
    assert not left


# ---- Other targets ----


def test_changing_the_target() -> None:
    name = new(
        "Test Deflection", "Change the target of target spell with a single target.", "Instant"
    )
    t = Chooser([BEAR], ["Shock", name], [ELF])
    begin(t, "Shock", BEAR)
    t.cast(name, "Shock", ELF)
    assert t.names() == [BEAR] and t.names(player=1) == []


def test_choosing_new_targets() -> None:
    name = new(
        "Test Redirect", "You may choose new targets for target spell or ability.", "Instant"
    )
    t = Chooser([BEAR], ["Shock", name], [ELF])
    begin(t, "Shock", ELF)
    t.cast(name, "Shock", BEAR)
    assert t.names() == [] and t.names(player=1) == [ELF]


def test_changing_the_target_to_this() -> None:
    name = new(
        "Test Spellskite",
        "{1}: Change a target of target spell or ability to this creature.",
        toughness="4",
    )
    t = Chooser([name, BEAR], ["Shock"])
    begin(t, "Shock", BEAR)
    t.activate(name, "Shock")
    assert t.names() == [BEAR, name]


@pytest.mark.parametrize(
    "text",
    [
        "Change the target of target spell with a single target. The new target must be an artifact.",
        "You may choose new targets for target creature.",
        "Change the target of that spell.",
    ],
)
def test_targets_that_are_not_changed_like_that(text: str) -> None:
    refused(text, "Instant")


# ---- Several times ----


def test_as_often_as_that() -> None:
    name = new("Test Growth", "Proliferate X times.", "Sorcery", mana_cost="{X}{G}")
    ready = new("Test Start", "Put a +1/+1 counter on target creature.", "Sorcery", mana_cost="{G}")
    t = Chooser([BEAR], [ready, name])
    t.cast(ready, BEAR)
    t.cast(name, 2, BEAR, BEAR)
    assert t.size(BEAR) == (5, 5)


def test_once_for_each() -> None:
    name = new(
        "Test Investigator",
        "Investigate for each creature you control.",
        "Sorcery",
        mana_cost="{G}",
    )
    seen = new("Test Gumshoe", "Whenever you investigate, you gain 1 life.")
    t = Chooser([seen, BEAR], [name])
    t.cast(name)
    # Each is something to see. [CR 701.16]
    assert t.names().count("Clue Token") == 2 and t.life() == (22, 20)
    t = Chooser([], [name])
    t.cast(name)
    assert t.names() == []


def test_it_explores_twice() -> None:
    name = new("Test Ranger", "When this creature enters, it explores, then it explores again.")
    t = Chooser([], [name], library={"Forest": 10})
    t.cast(name)
    assert len(t.cards("hand")) == 2 and t.size(name) == (2, 2)


def test_what_is_done_for_each_vote() -> None:
    name = new(
        "Test Secrets",
        "Starting with you, each player votes for evidence or bribery. For each evidence vote, "
        "investigate. For each bribery vote, create a Treasure token.",
        "Sorcery",
    )
    t = Chooser([], [name])
    t.cast(name, Mode(0), Mode(1))
    assert t.names() == ["Clue Token", "Treasure Token"]
    refused(
        "Starting with you, each player votes for evidence or bribery. For each evidence vote, search "
        "your library for a land card and put it onto the battlefield.",
        "Sorcery",
    )


# ---- What it was ----


@pytest.mark.parametrize(("what", "life"), [(BEAR, 22), (GIANT, 20)])
def test_what_its_mana_value_was(what: str, life: int) -> None:
    name = new(
        "Test Ruin",
        "Return target creature to its owner's hand. If its mana value was 2 or less, you gain 2 life.",
        "Sorcery",
    )
    t = Chooser([], [name], [what])
    t.cast(name, what)
    assert t.names(player=1) == [] and t.life() == (life, 20)


def test_what_a_countered_spell_was() -> None:
    name = new(
        "Test Gale",
        "Counter target spell. If it was a creature spell, draw a card.",
        "Instant",
    )
    for first, picks, drawn in ((BEAR, (), 1), ("Shock", (THEM,), 0)):
        t = Chooser([], [first, name])
        begin(t, first, *picks)
        t.cast(name, first)
        assert t.drawn() == drawn and first in t.names("graveyard")


def test_a_card_that_was_a_creature() -> None:
    name = new(
        "Test Ooze",
        "{1}: Exile target card from a graveyard. If it was a creature card, put a +1/+1 counter on "
        "this creature.",
    )
    t = Chooser([name], graveyard=[BEAR, "Shock"])
    t.activate(name, "Shock")
    assert t.size(name) == (2, 2)
    t.activate(name, BEAR)
    assert t.size(name) == (3, 3) and t.names("graveyard") == []


@pytest.mark.parametrize(
    "text",
    [
        "Destroy up to one target creature. If it was a Human, draw a card.",
        "Destroy target creature. If it was dealt damage this turn, draw a card.",
        "Tap target creature. If it was a Human, draw a card.",
        "Destroy two target creatures. If that creature was a Human, draw a card.",
    ],
)
def test_what_nobody_knows_it_was(text: str) -> None:
    refused(text, "Sorcery")


# ---- One thing, or otherwise another ----


def test_or_otherwise() -> None:
    name = new(
        "Test Fool",
        "Draw a card if you control a creature. Otherwise, you gain 1 life.",
        "Sorcery",
    )
    for mine, drawn, life in (([BEAR], 1, 20), ([], 0, 21)):
        t = Chooser(mine, [name])
        t.cast(name)
        assert (t.drawn(), t.life()[0]) == (drawn, life)


def test_an_enchantment_when_it_comes_back() -> None:
    name = new(
        "Test Glimmer",
        "When this creature dies, if it was a creature, return it to the battlefield under its owner's "
        "control. It's an enchantment.",
        "Enchantment Creature — Bear",
    )
    t = Chooser([name], ["Murder"])
    t.cast("Murder", name)
    c = t.the(name)
    assert [str(x) for x in c.types] == ["Enchantment"] and not c.subtypes


# ---- Chosen cards ----


def test_the_chosen_cards_come_back() -> None:
    name = new(
        "Test Victims",
        "Choose two target creature cards in your graveyard. Sacrifice a creature. If you do, return the "
        "chosen cards to the battlefield tapped.",
        "Sorcery",
    )
    t = Chooser([ELF], [name], graveyard=[BEAR, GIANT])
    t.cast(name, BEAR, GIANT)
    assert t.names() == [GIANT, BEAR] and t.the(BEAR).tapped
    assert ELF in t.names("graveyard")
    t = Chooser([], [name], graveyard=[BEAR, GIANT])
    t.cast(name, BEAR, GIANT)
    assert t.names() == []


def test_casting_the_chosen_card() -> None:
    name = new(
        "Test Lurker",
        "{1}: Choose target creature card in your graveyard. You may cast that card this turn.",
    )
    t = Chooser([name], graveyard=[BEAR, ELF])
    assert t.options(T.Cast, BEAR) == []
    t.activate(name, BEAR)
    assert t.options(T.Cast, ELF) == []
    t.cast(BEAR)
    assert BEAR in t.names()


# ---- The Army ----


def test_the_army_that_was_amassed() -> None:
    name = new(
        "Test Foray",
        "Amass Zombies 2. When you do, Test Foray deals X damage to target creature an opponent controls, "
        "where X is the amassed Army's power.",
        "Sorcery",
    )
    t = Chooser([], [name], [GIANT])
    t.cast(name, GIANT)
    assert t.names(player=1) == [GIANT]  # Two damage isn't enough.
    t = Chooser([], [name], [BEAR])
    t.cast(name, BEAR)
    assert t.names(player=1) == []


# ---- Coins ----


def test_a_coin_for_each_creature() -> None:
    name = new(
        "Test Showstopper",
        "Flip a coin for each creature that isn't an Elf. Destroy each creature whose coin comes up "
        "tails.",
        "Sorcery",
    )
    left = set()
    for seed in range(1, 25):
        t = Chooser([ELF, BEAR], [name], [GIANT], seed=seed)
        t.cast(name)
        assert ELF in t.names()
        left.add((BEAR in t.names(), GIANT in t.names(player=1)))
    assert len(left) == 4


def test_a_coin_for_each_blocker() -> None:
    name = new(
        "Test Chance",
        "For each blocking creature, flip a coin. If you win the flip, prevent all combat damage that "
        "would be dealt by that creature this turn.",
        "Instant",
    )
    died = set()
    for seed in range(1, 25):
        t = Chooser([BEAR, GIANT], [name], [BEAR, GIANT], seed=seed)
        mine = {c.name: c.id for c in t.cards() if c.name in (BEAR, GIANT)}
        theirs = {c.name: c.id for c in t.cards(player=1) if c.name in (BEAR, GIANT)}
        while (d := t.game.decision) and d.reason != "Blockers":
            t.game.submit(
                T.Attack({i: T.Player(1) for i in mine.values()})
                if d.reason == "Attackers"
                else T.Choose(0)
            )
        t.game.submit(T.Block({theirs[BEAR]: (mine[BEAR],), theirs[GIANT]: (mine[GIANT],)}))
        t.settle()
        t.cast(name)
        t.to("PostcombatMain")
        assert t.names(player=1) == []
        died.add((BEAR in t.names("graveyard"), GIANT in t.names("graveyard")))
    assert len(died) == 4


def test_everybody_flips() -> None:
    name = new(
        "Test Assassin",
        "Each player flips a coin. Each player whose coin comes up tails sacrifices a creature of their "
        "choice.",
        "Sorcery",
    )
    left = set()
    for seed in range(1, 25):
        t = Chooser([BEAR], [name], [BEAR], seed=seed)
        t.cast(name)
        left.add((len(t.names()), len(t.names(player=1))))
    assert left == {(0, 0), (0, 1), (1, 0), (1, 1)}


# ---- For each player ----


def test_one_of_each_graveyard() -> None:
    name = new(
        "Test Breach",
        "For each player, choose a creature card in that player's graveyard. Put those cards onto the "
        "battlefield under your control.",
        "Sorcery",
    )
    t = Chooser([], ["Shock", name], [ELF], graveyard=[BEAR, GIANT])
    t.cast("Shock", ELF)
    t.cast(name, BEAR)
    assert t.names() == [ELF, BEAR] and t.names("graveyard", player=1) == []


def test_friend_or_foe() -> None:
    name = new(
        "Test Maneuver",
        "For each player, choose friend or foe. Each friend returns a creature card from their graveyard "
        "to their hand. Each foe sacrifices a creature of their choice.",
        "Sorcery",
    )
    t = Chooser([BEAR], [name], [GIANT], graveyard=[ELF])
    t.cast(name, Mode(0), Mode(1))
    assert t.names() == [BEAR] and ELF in t.names("hand") and t.names(player=1) == []
    t = Chooser([BEAR], [name], [GIANT], graveyard=[ELF])
    t.cast(name, Mode(0), Mode(0))
    assert t.names() == [BEAR] and t.names(player=1) == [GIANT]


# ---- Face-down cards, goading, and the rest ----


def test_a_card_from_hand_face_down() -> None:
    name = new("Test Scroll", "{1}, {T}: Manifest a card from your hand.", "Artifact")
    t = Chooser([name], [GIANT])
    t.activate(name, GIANT)
    assert t.cards("hand") == []
    [c] = [c for c in t.cards() if c.power is not None]
    assert (c.power, c.toughness) == (2, 2)


def test_goading_it() -> None:
    name = new("Test Taunt", "Tap target creature an opponent controls and goad it.", "Sorcery")
    t = Chooser([], [name], [GIANT])
    t.cast(name, GIANT)
    assert t.the(GIANT).tapped
    assert "does: [Goaded], until: NextTurn(You)" in meaning(
        "Tap target creature an opponent controls and goad it.", "Sorcery"
    )


def test_attached_to_what_was_manifested() -> None:
    name = new(
        "Test Tools",
        "When this Equipment enters, manifest dread, then attach this Equipment to that creature.\n"
        "Equipped creature gets +2/+2.\nEquip {2}",
        "Artifact — Equipment",
    )
    t = Chooser([], [name])
    t.cast(name)
    [c] = [c for c in t.cards() if c.power is not None]
    assert (c.power, c.toughness) == (4, 4)


def test_if_you_controlled_it() -> None:
    name = new(
        "Test Basics",
        "Return target creature to its owner's hand. If you controlled that permanent, draw a card.",
        "Sorcery",
    )
    for what, drawn in ((BEAR, 1), (GIANT, 0)):
        t = Chooser([BEAR], [name], [GIANT])
        t.cast(name, what)
        assert t.drawn() == drawn


def test_one_of_several_counters() -> None:
    name = new(
        "Test Trainer",
        "Put your choice of a reach, menace, or trample counter on target creature.",
        "Sorcery",
    )
    t = Chooser([BEAR], [name])
    t.cast(name, BEAR, Mode(1))
    assert t.keywords(BEAR) == {"Menace"}


def test_a_lost_flip_takes_it_back() -> None:
    name = new(
        "Test Thumbless",
        "Whenever you cast an instant or sorcery spell, flip a coin. If you lose the flip, return that "
        "spell to its owner's hand. If you win the flip, copy that spell, and you may choose new targets "
        "for the copy.",
    )
    seen = set()
    for seed in range(1, 15):
        t = Chooser([name], ["Shock"], seed=seed)
        t.cast("Shock", THEM)
        seen.add((sum(t.life()), "Shock" in t.names("hand")))
    assert seen == {(40, True), (36, False)}
