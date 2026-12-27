"""Life totals, the end of the game, and turns and steps that come or don't, from Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import meaning, new, refused
from test_library import OPPONENT, Table

from mtg_sim import types as T

SPELL = "Sorcery"
YOU = T.Player(0)


# ---- From a sentence to its meaning ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Each opponent loses 3 life. You gain life equal to the life lost this way.",
            'LoseLife(who: Opponents, amount: N(3), slot: "it"), GainLife(who: You, amount: '
            'Stored("it"))',
        ),
        (
            "Target player loses half their life, rounded up.",
            "LoseLife(who: Target(0), amount: Half(of: Life(Target(0)), up: true))",
        ),
        ("Target player's life total becomes 10.", "SetLife(who: Target(0), to: N(10))"),
        ("Double your life total.", "SetLife(who: You, to: Times(2, Life(You)))"),
        ("Target player takes two extra turns after this one.",
         "ExtraTurn(who: Target(0), count: N(2))"),
        (
            "Target opponent skips their next combat phase.",
            "Rules(rules: [Replace(would: Phase(phase: Combat, whose: Target(0)), next: Time, "
            "does: [Do([])])], until: Forever)",
        ),
        (
            "Until your next turn, your life total can't change.",
            "Rules(rules: [Cant(what: GainLife(You)), Cant(what: LoseLife(You))], "
            "until: NextTurn(You))",
        ),
        (
            # All of it is for that time.
            "Until end of turn, your life total can't change, and creatures you control gain "
            "hexproof.",
            "Rules(rules: [Cant(what: GainLife(You)), Cant(what: LoseLife(You))]), Lasting(what: "
            "All([Type(Creature), ControlledBy(You)]), does: [Gain([Keyword(Hexproof)])])]",
        ),
    ],
)  # fmt: skip
def test_effects(text: str, expected: str) -> None:
    assert expected in meaning(text, SPELL)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "If you would gain life, you gain that much life plus 1 instead.",
            "Replace(would: GainLife(who: You), does: [Amount(Sum([TriggeringAmount, N(1)]))])",
        ),
        (
            "You can't lose the game and your opponents can't win the game.",
            "Cant(what: LoseGame(You)), Cant(what: WinGame(Opponents))",
        ),
        ("Skip your draw step.", "Replace(would: Step(step: Draw, whose: You), does: [Do([])])"),
        (
            "If ~ would be destroyed, regenerate it.",
            "Replace(would: Destroy(what: [This]), does: [Regenerate])",
        ),
        (
            "At the beginning of your upkeep, if you control twenty or more artifacts, you win the "
            "game.",
            "effects: [WinGame(You)]",
        ),
    ],
)
def test_said_by_permanents(text: str, expected: str) -> None:
    assert expected in meaning(text)


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # It is another number for each of them.
        ("Each player's life total becomes the number of creatures they control.", SPELL),
        ("Each player loses half their life, rounded up.", SPELL),
        # Which turn that is depends on the turns that are added later.
        ("Take an extra turn after this one. At the beginning of that turn's end step, you lose "
         "the game.", SPELL),
        ("If an opponent would begin an extra turn, that player skips that turn instead.",
         "Creature"),
        ("Each player wins the game.", SPELL),
    ],
)  # fmt: skip
def test_refused(text: str, types: str) -> None:
    refused(text, types)


# ---- In play ----


def test_drained() -> None:
    drain = new(
        "Test Drain",
        "Target opponent loses half their life, rounded up. You gain life equal to the life lost "
        "this way.",
        SPELL,
    )
    t = Table([], [drain])
    t.cast(drain, OPPONENT)
    assert t.life() == (30, 10)
    # Nobody who can't lose life does, and so nothing is gained.
    still = new("Test Emperion", "Your life total can't change.")
    t = Table([], [drain], [still])
    t.cast(drain, OPPONENT)
    assert t.life() == (20, 20)


def test_more_life() -> None:
    more = new("Test Faithmender", "If you would gain life, you gain twice that much life instead.")
    gain = new("Test Gain", "Target player gains 3 life.", SPELL)
    t = Table([more], [gain, gain])
    t.cast(gain, YOU)
    assert t.life() == (26, 20)
    # It is only about yours.
    t.cast(gain, OPPONENT)
    assert t.life() == (26, 23)


def test_life_that_turns_into_loss() -> None:
    remedy = new(
        "Test Remedy",
        "If an opponent would gain life, that player loses that much life instead.",
        "Enchantment",
    )
    gain = new("Test Gain", "Target player gains 3 life.", SPELL)
    t = Table([remedy], [gain, gain])
    t.cast(gain, OPPONENT)
    t.cast(gain, YOU)
    assert t.life() == (23, 17)


def test_new_totals() -> None:
    ten = new("Test Sphinx", "Target player's life total becomes 10.", SPELL)
    swap = new("Test Mirror", "Exchange life totals with target opponent.", SPELL)
    t = Table([], [ten, swap])
    t.cast(ten, OPPONENT)
    assert t.life() == (20, 10)
    t.cast(swap, OPPONENT)
    assert t.life() == (10, 20)


def test_swapped_with_toughness() -> None:
    tree = new(
        "Test Tree", "{0}: Exchange your life total with Test Tree's toughness.", toughness="13"
    )
    t = Table([tree])
    t.activate(tree)
    assert t.life() == (13, 20)
    assert t.size(tree) == (2, 20)


def test_no_loss() -> None:
    angel = new("Test Platinum", "You can't lose the game and your opponents can't win the game.")
    huge = new("Test Huge", "Test Huge deals 50 damage to target player.", SPELL)
    out = new("Test Door", "Target player loses the game.", SPELL)
    t = Table([], [huge, out], [angel])
    t.cast(huge, OPPONENT)
    assert t.life() == (20, -30)
    t.cast(out, OPPONENT)
    assert t.game.decision
    t = Table([], [out])
    t.cast(out, OPPONENT)
    assert t.game.decision is None


def test_turns() -> None:
    again = new("Test Warp", "Take an extra turn after this one.", SPELL)
    skip = new("Test Skip", "You skip your next turn.", SPELL)

    def whose_next(*spells: str) -> int:
        t = Table([], list(spells))
        for s in spells:
            t.cast(s)
        turn = t.game.observe(0).turn
        while t.game.observe(0).turn == turn:
            d = t.game.decision
            assert d
            if d.reason == "Priority":
                t.game.submit(T.Choose(0))
            else:
                t.answer([], True, False)
        return t.game.observe(0).active

    assert whose_next() == 1
    assert whose_next(again) == 0
    # The extra turn is the next one, and is what is skipped. [CR 614.10]
    assert whose_next(again, skip) == 1


def test_no_draw() -> None:
    bargain = new("Test Bargain", "Skip your draw step.\nPay 1 life: Draw a card.", "Enchantment")
    for mine, drawn in (([], 1), ([bargain], 0)):
        t = Table(mine, [], step="Upkeep")
        t.to("PrecombatMain")
        assert t.drawn() == drawn
