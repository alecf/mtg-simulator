"""What is done only if something is so, where that is said last; what something was before it left;
and which one "it" is.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import asked, meaning, new, refused
from test_library import OPPONENT, Table
from test_rules_attacking_and_blocking import block, swing, until

from mtg_sim import types as T

SPELL = "Instant"
SORCERY = "Sorcery"
SLAY = "Destroy target creature."


# ---- From a sentence to its meaning ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Draw a card if you control a Wizard.",
            'If(cond: Exists([Subtype("Wizard"), ControlledBy(You)]), then: [Draw(who: You)])',
        ),
        (
            "Destroy target creature. If it was a Zombie, draw a card.",
            '[Destroy(Target(0)), If(cond: Is(Target(0), [Subtype("Zombie")]), '
            "then: [Draw(who: You)])]",
        ),
        (
            "Destroy target creature. If that creature wasn't attacking, you lose 2 life.",
            'Note(what: Those(Target(0), [Attacking]), slot: "it"), Destroy(Target(0)), '
            'If(cond: Not(Compare(Count(Slot("it")), Ge, N(1)))',
        ),
        (
            "Mill a card. Put a +1/+1 counter on target creature. It gains trample until end of "
            "turn.",
            "Lasting(what: Target(0), does: [Gain([Keyword(Trample)])])",
        ),
        (
            "Destroy target creature if it's white. A creature destroyed this way can't be "
            "regenerated.",
            "If(cond: Is(Target(0), [Color(White)]), then: [DestroyForGood(Target(0))])",
        ),
    ],
)
def test_effects(text: str, expected: str) -> None:
    assert expected in meaning(text, SPELL)


@pytest.mark.parametrize(
    "text",
    [
        # Both, or only the second?
        "Destroy target creature and draw a card if you control a Wizard.",
        # Whether that is so whenever the card is played.
        "Exile the top card of your library. You may play that card this turn if it's a Wizard.",
        # Nothing has left.
        "Draw a card. If it was a Zombie, draw a card.",
        # Which of the two?
        "Tap target creature. Create a 1/1 green Saproling creature token. It gains trample until "
        "end of turn. If that creature was a Zombie, draw a card.",
    ],
)
def test_refused(text: str) -> None:
    refused(text, SPELL)


# ---- In play ----


def test_only_if_you_control_one() -> None:
    lore = new("Test Lore", "You gain 2 life. Draw a card if you control a Giant.", SORCERY)
    t = Table(["Hill Giant"], [lore])
    t.cast(lore)
    assert (t.life(), t.drawn()) == ((22, 20), 1)
    t = Table(["Gray Ogre"], [lore])
    t.cast(lore)
    assert (t.life(), t.drawn()) == ((22, 20), 0)


def test_otherwise() -> None:
    either = new(
        "Test Either",
        "Draw a card if you control a Giant. Otherwise, you gain 3 life.",
        SORCERY,
    )
    t = Table(["Hill Giant"], [either])
    t.cast(either)
    assert (t.life(), t.drawn()) == ((20, 20), 1)
    t = Table([], [either])
    t.cast(either)
    assert (t.life(), t.drawn()) == ((23, 20), 0)


def test_what_it_was() -> None:
    """It is a card by then: the last that was known of it tells. [CR 608.2h]"""
    slay = new("Test Giant Slayer", f"{SLAY} If that creature was a Giant, draw a card.", SORCERY)
    t = Table([], [slay], ["Hill Giant", "Gray Ogre"])
    t.cast(slay, "Hill Giant")
    assert (t.names(player=1), t.drawn()) == (["Gray Ogre"], 1)
    t = Table([], [slay], ["Hill Giant", "Gray Ogre"])
    t.cast(slay, "Gray Ogre")
    assert (t.names(player=1), t.drawn()) == (["Hill Giant"], 0)


def test_it_was_tapped() -> None:
    tap = new("Test Tap", "Tap target creature.", SPELL)
    slay = new("Test Sleeper", f"{SLAY} If it was tapped, draw a card.", SPELL)
    t = Table([], [tap, slay], ["Hill Giant"])
    t.cast(tap, "Hill Giant")
    t.cast(slay, "Hill Giant")
    assert t.drawn() == 1
    t = Table([], [slay], ["Hill Giant"])
    t.cast(slay, "Hill Giant")
    assert t.drawn() == 0


@pytest.mark.parametrize("does", [SLAY, "Exile target creature.",
                                  "Return target creature to its owner's hand."])  # fmt: skip
def test_it_was_attacking(does: str) -> None:
    name = f"Test Ambush {does.split()[0]}"
    slay = new(name, f"{does} If it was attacking, you gain 3 life.", SPELL)
    t = Table(["Hill Giant", "Gray Ogre"], [slay])
    swing(t, "Hill Giant")
    until(t, "Priority")
    t.cast(slay, "Hill Giant")
    assert t.life()[0] == 23
    t = Table(["Hill Giant", "Gray Ogre"], [slay])
    swing(t, "Hill Giant")
    until(t, "Priority")
    t.cast(slay, "Gray Ogre")
    assert t.life()[0] == 20


def test_it_had_counters() -> None:
    grow = new("Test Grow", "Put a +1/+1 counter on target creature.", SPELL)
    slay = new("Test Pruner", f"{SLAY} If it had a +1/+1 counter on it, draw a card.", SPELL)
    t = Table([], [grow, slay], ["Hill Giant"])
    t.cast(grow, "Hill Giant")
    t.cast(slay, "Hill Giant")
    assert t.drawn() == 1
    t = Table([], [grow, slay], ["Hill Giant", "Gray Ogre"])
    t.cast(grow, "Gray Ogre")
    t.cast(slay, "Hill Giant")
    assert t.drawn() == 0


def test_it_was_dealt_damage() -> None:
    ping = new("Pinging If", "Pinging If deals 1 damage to any target.", SPELL)
    slay = new(
        "Test Finisher", f"{SLAY} If that creature was dealt damage this turn, draw a card.", SPELL
    )
    t = Table([], [ping, slay], ["Hill Giant"])
    t.cast(ping, "Hill Giant")
    t.cast(slay, "Hill Giant")
    assert t.drawn() == 1
    t = Table([], [ping, slay], ["Hill Giant"])
    t.cast(ping, OPPONENT)
    t.cast(slay, "Hill Giant")
    assert t.drawn() == 0


def test_what_was_countered() -> None:
    deny = new(
        "Test Deny",
        "Counter target spell. If it was a creature spell, draw a card.",
        SPELL,
    )
    for spell, cards in (("Grizzly Bears", 1), ("Shock", 0)):
        t = Table([], [deny, spell])
        t.game.submit(T.Choose(t.options(T.Cast, spell)[0]))
        while asked(t.game).reason != "Priority" or not t.game.observe(0).stack:
            t.answer([OPPONENT], True, False)
        t.cast(deny, spell)
        assert t.drawn() == cards
        assert t.names("graveyard") == sorted([deny, spell])


def test_it_is_the_newest_target() -> None:
    train = new(
        "Test Trainer",
        "When Test Trainer enters, target opponent draws a card. Put a +1/+1 counter on target "
        "creature. It gains flying until end of turn.",
    )
    t = Table(["Hill Giant"], [train])
    t.cast(train, OPPONENT, "Hill Giant")
    assert t.size("Hill Giant") == (4, 4)
    assert "Flying" in t.keywords("Hill Giant")
    assert "Flying" not in t.keywords(train)
    assert t.drawn(player=1) == 1


def test_not_by_regeneration() -> None:
    """Half of it is only for a white one."""
    purge = new(
        "Purging If",
        "Destroy target creature if it's white. A creature destroyed this way can't be "
        "regenerated.",
        SPELL,
    )
    white = new("Test Paladin", "Vigilance", mana_cost="{W}", colors=["W"])  # type: ignore[arg-type]
    t = Table([], [purge], [white, "Hill Giant"])
    t.cast(purge, white)
    assert t.names(player=1) == ["Hill Giant"]
    t = Table([], [purge], [white, "Hill Giant"])
    t.cast(purge, "Hill Giant")
    assert t.names(player=1) == ["Hill Giant", white]


def test_none_are_regenerated_and_counted() -> None:
    fall = new(
        "Test Downfall",
        "Destroy all creatures. They can't be regenerated. Draw a card for each creature destroyed "
        "this way.",
        SORCERY,
    )
    rock = new("Test Rock", "Indestructible")
    t = Table(["Hill Giant", rock], [fall], ["Gray Ogre"])
    t.cast(fall)
    assert (t.names(), t.drawn()) == ([rock], 2)


def test_blocked_or_not() -> None:
    """ "If it was blocked" is about its fight, which is over when the creature has left."""
    end = new("Test End", f"{SLAY} If it was blocking, you gain 1 life.", SPELL)
    t = Table(["Gray Ogre"], [end], ["Hill Giant"])
    swing(t, "Gray Ogre")
    until(t, "Blockers")
    t.game.submit(block(t, {"Hill Giant": "Gray Ogre"}))
    t.cast(end, "Hill Giant")
    assert t.life()[0] == 21
