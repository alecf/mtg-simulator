"""What is done for each flip that was won, more of the tokens of another result, and a spell that is taken
after a flip, from Oracle text. What is expected here was written from the text and the rules."""

from test_rules_choices import Chooser, meaning, new, refused

BEAR, GIANT, ELF = "Runeclaw Bear", "Hill Giant", "Llanowar Elves"
MARCH = (
    "Whenever a nontoken creature you control enters, flip a coin until you lose a flip. For each flip you "
    "won, create a token that's a copy of that creature. Those tokens gain haste. Exile them at the "
    "beginning of the next end step."
)
GOBLINS = (
    "Roll a d20.\n1—9 | Create a 1/1 red Goblin creature token.\n10—19 | Create two of those tokens.\n"
    "20 | Create three of those tokens."
)


def test_a_token_for_each_flip_that_was_won() -> None:
    name = new("Test March", MARCH, "Enchantment")
    seen = set()
    for seed in range(1, 12):
        t = Chooser([name], [BEAR], seed=seed)
        t.cast(BEAR)
        tokens = t.names().count(BEAR) - 1
        seen.add(tokens)
        assert tokens >= 0
        t.to("Upkeep")
        assert t.names().count(BEAR) == 1
    assert 0 in seen and max(seen) >= 2


def test_as_many_of_those_tokens() -> None:
    name = new("Test Swarm", GOBLINS, "Sorcery")
    seen = set()
    for seed in range(1, 25):
        t = Chooser([], [name], seed=seed)
        t.cast(name)
        seen.add(len(t.names()))
    assert {1, 2} <= seen <= {1, 2, 3}
    refused("Create two of those tokens.", "Sorcery")
    refused("Draw a card. Create two of those tokens.", "Sorcery")


def test_a_spell_that_is_taken_or_countered() -> None:
    said = meaning(
        "Choose target spell, then flip a coin. If you win the flip, gain control of that spell and you may "
        "choose new targets for it. If you lose the flip, counter that spell.",
        "Instant",
    )
    won, _, lost = said.partition("Eq, N(0)")
    assert "Control(You)" in won and "ChangeTargets(" in won and "Counter(Target(0))" in lost
    refused("Choose target creature. Gain control of that spell and you may choose new targets for it.", "Instant")  # fmt: skip


def test_a_card_for_each_opponent_with_more() -> None:
    text = "Draw a card for each opponent who has more cards in their hand than you."
    name = new("Test Tide", text, "Sorcery")
    for theirs, drawn in (([BEAR, ELF, GIANT], 1), ([], 0)):
        t = Chooser([], [name, ELF], their_hand=theirs)
        t.cast(name)
        assert t.drawn() == drawn
