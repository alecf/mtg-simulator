"""Numbers that a text defines, damage that is changed on its way, and what everybody may do.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import meaning, new, refused
from test_library import OPPONENT, Table
from test_rules_combat_moves import block, swing, until

from mtg_sim import types as T

SPELL = "Instant"
SORCERY = "Sorcery"
ART = "Artifact"
ENCHANTMENT = "Enchantment"
ME = T.Player(0)


def ping(n: int) -> str:
    """Something that deals this much damage as often as one likes."""
    return new(f"Sum Pinger {n}", f"{{0}}: ~ deals {n} damage to any target.", ART)


@pytest.mark.parametrize(
    ("text", "types", "expected"),
    [
        (
            "If an instant or sorcery source would deal 3 or more damage to you, it deals 2 damage to "
            "you instead.",
            ENCHANTMENT,
            "to: [Among(You)]), only_if: Compare(TriggeringAmount, Ge, N(3)), does: [Amount(N(2))]",
        ),
        (
            "During your turn, prevent all damage that would be dealt to ~ by spells that target it.",
            "Creature",
            "by: [In(Stack), Spell, Targets([This])], to: [This]",
        ),
        (
            "~'s power and toughness are each equal to your life total minus the life total of an "
            "opponent with the most life.",
            "Creature",
            "Base(power: Sum([Life(You), Times(-1, Highest(Life, Opponents))])",
        ),
        (
            "Whenever one or more creatures you control deal combat damage to a player, if it's the "
            "first combat phase of your turn, draw a card.",
            "Creature",
            "only_if: AllOf([FirstCombat, TurnOf(You)])",
        ),
    ],
)
def test_words(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Who may say no may also have nothing to discard.
        ("Each player may sacrifice a creature. Each player who doesn't loses 3 life.", SPELL),
        # Whose is "its"?
        (
            "If damage would be dealt to you, it deals that damage to its controller instead.",
            ENCHANTMENT,
        ),
        ("Prevent all damage that would be dealt by creatures of your choice this turn.", SPELL),
        ("Whenever ~ attacks, draw X cards.", "Creature"),
        ("During any turn you attacked with a creature, you may play that card.", SPELL),
        ("Create a Food token for each opponent you attacked.", SPELL),
    ],
)
def test_refused(text: str, types: str) -> None:
    refused(text, types)


# ---- Damage of another size ----


def test_no_more_than_three() -> None:
    presence = new(
        "Sum Presence",
        "If a source would deal 4 or more damage to a permanent or player, that source deals 3 damage "
        "to that permanent or player instead.",
        ENCHANTMENT,
    )
    big, small = ping(5), ping(2)
    t = Table([presence, big, small])
    t.activate(big, OPPONENT)
    assert t.life() == (20, 17)
    t.activate(small, OPPONENT)
    assert t.life() == (20, 15)


def test_little_does_not_hurt_it() -> None:
    giant = new(
        "Sum Giant",
        "If a source would deal 3 or less damage to ~, prevent that damage.",
        toughness="4",
    )
    big, small = ping(5), ping(2)
    t = Table([big, small], [], [giant])
    t.activate(small, giant)
    t.activate(small, giant)
    t.activate(small, giant)
    assert t.names(player=1) == [giant]
    t.activate(big, giant)
    assert t.names(player=1) == []


def test_not_below_seven() -> None:
    wurm = new(
        "Sum Wurm",
        "As long as you have 7 or more life, damage that would reduce your life total to less than 7 "
        "reduces it to 7 instead.",
    )
    big = ping(5)
    t = Table([big], [], [wurm])
    for life in (15, 10, 7, 7):
        t.activate(big, OPPONENT)
        assert t.life() == (20, life)


# ---- Damage that goes elsewhere ----


def test_back_to_who_cast_it() -> None:
    aegis = new(
        "Sum Aegis",
        "{1}: The next time an instant or sorcery spell would deal damage to you this turn, that spell "
        "deals that damage to its controller instead.",
        ENCHANTMENT,
    )
    small = ping(2)
    t = Table([], ["Shock", "Shock"], [aegis, small])
    # Nothing is changed before the ability has been activated.
    t.cast("Shock", OPPONENT)
    assert t.life() == (20, 18)
    t = Table([aegis, small], ["Shock", "Shock"])
    t.activate(aegis)
    t.activate(small, ME)
    assert t.life() == (18, 20)
    t.cast("Shock", ME)
    t.cast("Shock", ME)
    assert t.life() == (14, 20)


def test_cards_instead_of_life() -> None:
    sanctuary = new(
        "Sum Sanctuary",
        "If damage would be dealt to a player, that player exiles that many cards from the top of their "
        "library instead.",
        ART,
    )
    big = ping(5)
    t = Table([sanctuary, big])
    t.activate(big, OPPONENT)
    assert (t.life(), t.drawn(1), len(t.cards("exile", 1)), t.drawn()) == ((20, 20), 5, 5, 0)


def test_an_eye() -> None:
    eye = new(
        "Sum Eye",
        "The next time a source of your choice would deal damage to you this turn, instead that source "
        "deals that much damage to you and ~ deals that much damage to that source's controller.",
        SPELL,
    )
    t = Table([], [eye], ["Hill Giant"], active=1)
    until(t, "Attackers")
    t.game.submit(T.Attack({t.the("Hill Giant").id: ME}))
    until(t, "Blockers")
    t.game.submit(T.Block({}))
    while t.game.decision.reason != "Priority" or t.game.decision.player:
        t.game.submit(T.Choose(0))
    t.cast(eye, "Hill Giant")
    t.to("PostcombatMain")
    assert t.life() == (17, 17)


# ---- Prevention and what follows ----


def test_that_many_off_the_library() -> None:
    mask = new(
        "Sum Mask",
        "{0}: The next time a source of your choice would deal damage to you this turn, prevent that "
        "damage. Exile cards from the top of your library equal to the damage prevented this way.",
        ART,
    )
    big = ping(5)
    t = Table([mask, big])
    t.activate(mask, big)
    t.activate(big, ME)
    assert (t.life(), t.drawn()) == ((20, 20), 5)
    t.activate(big, ME)
    assert (t.life(), t.drawn()) == ((15, 20), 5)


def test_only_from_such_a_source() -> None:
    passage = new(
        "Sum Passage",
        "The next time a source of your choice would deal damage to any target this turn, prevent that "
        "damage. If damage from a red source is prevented this way, ~ deals that much damage to the "
        "source's controller.",
        SPELL,
    )
    for cost, life in (("{R}", 17), ("{G}", 20)):
        pinger = new(f"Sum Mage {cost}", "{0}: ~ deals 3 damage to any target.", mana_cost=cost)
        t = Table([pinger], [passage])
        t.cast(passage, OPPONENT, pinger)
        t.activate(pinger, OPPONENT)
        assert t.life() == (life, 20)


def test_you_and_your_creatures() -> None:
    bane = new(
        "Sum Bane",
        "The next time a source of your choice would deal damage to you and/or creatures you control this "
        "turn, prevent that damage. If damage from a black source is prevented this way, you gain that "
        "much life.",
        SPELL,
    )
    rain = new(
        "Sum Rain", "{0}: ~ deals 1 damage to each creature and each player.", mana_cost="{B}"
    )
    t = Table([rain, "Hill Giant"], [bane])
    t.cast(bane, rain)
    t.activate(rain)
    # Two creatures and the player.
    assert t.life() == (23, 19)
    assert t.the("Hill Giant").damage == 0
    t.activate(rain)
    assert t.life() == (22, 18)


def test_all_but_one() -> None:
    field = new(
        "Sum Field",
        "{1}: The next time an unblocked creature of your choice would deal combat damage to you this "
        "turn, prevent all but 1 of that damage.",
        ART,
    )
    t = Table([field], [], ["Craw Wurm"], active=1)
    until(t, "Attackers")
    t.game.submit(T.Attack({t.the("Craw Wurm").id: ME}))
    until(t, "Blockers")
    t.game.submit(T.Block({}))
    for _ in range(20):
        if t.game.decision.reason == "Priority" and t.game.decision.player == 0:
            break
        t.game.submit(T.Choose(0))
    t.activate(field, "Craw Wurm")
    t.to("PostcombatMain")
    assert t.life() == (19, 20)


def test_grows_of_it() -> None:
    duo = new(
        "Sum Duo",
        "When ~ enters, choose target creature you control. If damage would be dealt to that creature this "
        "turn, prevent that damage and put that many +1/+1 counters on it.",
    )
    small = ping(2)
    t = Table([small, "Hill Giant", "Gray Ogre"], [duo])
    t.cast(duo, "Hill Giant")
    t.activate(small, "Hill Giant")
    t.activate(small, "Hill Giant")
    assert t.size("Hill Giant") == (7, 7)
    t.activate(small, "Gray Ogre")
    assert t.names() == ["Hill Giant", duo, small]


def test_twice_from_one() -> None:
    blaze = new(
        "Sum Blaze",
        "Each time target permanent would deal damage to a permanent or player this turn, it deals double "
        "that damage to that permanent or player instead.",
        SPELL,
    )
    small, big = ping(2), ping(5)
    t = Table([small, big], [blaze])
    t.cast(blaze, small)
    t.activate(small, OPPONENT)
    t.activate(small, OPPONENT)
    assert t.life() == (20, 12)
    t.activate(big, OPPONENT)
    assert t.life() == (20, 7)


def test_all_combat_damage_but_theirs() -> None:
    awe = new(
        "Sum Awe",
        "Prevent all combat damage that would be dealt this turn except combat damage that would be dealt "
        "by enchanted creatures and enchantment creatures.",
        SPELL,
    )
    muse = new("Sum Muse", "Vigilance", "Enchantment Creature — Bear", power="4", toughness="4")
    t = Table([muse, "Hill Giant"], [awe])
    t.cast(awe)
    swing(t, muse, "Hill Giant")
    t.to("PostcombatMain")
    assert t.life() == (20, 16)


# ---- What X is ----


def test_x_of_the_spell() -> None:
    krasis = new(
        "Sum Krasis",
        "When you cast this spell, you gain half X life and draw half X cards. Round down each time.\n"
        "~ enters with X +1/+1 counters on it.",
        mana_cost="{X}{G}{U}",
    )
    t = Table([], [krasis])
    t.game.submit(T.Choose(t.options(T.Cast, krasis)[0]))
    while t.game.decision.reason != "Priority":
        if isinstance(t.game.decision.kind, T.AskNumber):
            t.game.submit(T.Number(5))
        else:
            t.answer([], True, False)
    t.settle()
    assert (t.life(), t.drawn(), t.size(krasis)) == ((22, 20), 2, (7, 7))


def test_the_difference() -> None:
    bulwark = new(
        "Sum Bulwark",
        "{0}: ~ deals X damage to target opponent, where X is the number of cards in your hand minus the "
        "number of cards in that player's hand.",
        ENCHANTMENT,
    )
    t = Table([bulwark], ["Shock"] * 4, their_hand=["Shock"])
    t.activate(bulwark, OPPONENT)
    assert t.life() == (20, 17)
    t = Table([bulwark], ["Shock"], their_hand=["Shock"] * 3)
    t.activate(bulwark, OPPONENT)
    assert t.life() == (20, 20)


def test_cards_that_cycle() -> None:
    flare = new(
        "Sum Flare",
        "~ deals X damage to any target and you gain X life, where X is the number of cards with a cycling "
        "ability in your graveyard.",
        SPELL,
    )
    one = new("Sum Cycler", "Cycling {2}")
    two = new("Sum Swampcycler", "Swampcycling {2}")
    t = Table([], [flare], graveyard=[one, two, "Hill Giant"])
    t.cast(flare, OPPONENT)
    assert t.life() == (22, 18)


def test_divided_by_counters() -> None:
    core = new(
        "Sum Core",
        "~ enters with three age counters on it.\nWhenever you gain life, ~ deals X damage divided as you "
        "choose among any number of target creatures, where X is the number of age counters on it.",
        ENCHANTMENT,
    )
    balm = new("Sum Balm", "You gain 1 life.", SPELL)
    t = Table([], [core, balm], ["Hill Giant"])
    t.cast(core)
    t.cast(balm, "Hill Giant")
    assert (t.names(player=1), t.life()) == ([], (21, 20))


def test_damage_by_artifacts() -> None:
    polarity = new(
        "Sum Polarity",
        "You gain X life, where X is twice the damage dealt to you so far this turn by artifacts.",
        SPELL,
    )
    small = ping(2)
    t = Table([small], [polarity, "Shock"])
    t.activate(small, ME)
    t.cast("Shock", ME)
    t.cast(polarity)
    assert t.life() == (20, 20)


def test_half_of_it_to_you() -> None:
    flame = new(
        "Sum Flame",
        "~ deals X damage to target opponent or planeswalker and half X damage, rounded up, to you, where X "
        "is the number of Mountains you control.",
        SORCERY,
    )
    t = Table([], [flame])
    t.cast(flame, OPPONENT)
    assert t.life() == (17, 15)


def test_excess_and_colors() -> None:
    agony = new(
        "Sum Agony",
        "~ deals 5 damage to target creature. Exile cards from the top of your library equal to the excess "
        "damage dealt to that creature this way. You may play those cards until the end of your next turn.",
        SORCERY,
    )
    t = Table([], [agony], ["Gray Ogre"])
    t.cast(agony, "Gray Ogre")
    assert (t.names(player=1), len(t.cards("exile"))) == ([], 3)
    t = Table([], [agony], ["Craw Wurm"])
    t.cast(agony, "Craw Wurm")
    assert (t.names(player=1), len(t.cards("exile"))) == ([], 1)


# ---- Everybody ----


def test_half_of_everything() -> None:
    pox = new(
        "Sum Pox",
        "Each player loses half their life, then discards half the cards in their hand, then sacrifices half "
        "the creatures they control of their choice. Round up each time.",
        SORCERY,
    )
    t = Table(
        ["Hill Giant"] * 3,
        [pox, "Shock", "Shock", "Shock"],
        ["Hill Giant"],
        their_hand=["Shock"] * 2,
    )
    t.cast(pox)
    assert t.life() == (10, 10)
    assert (len(t.names("hand")), len(t.cards("hand", 1))) == (1, 1)
    assert (len(t.names()), t.names(player=1)) == (1, [])


def test_whoever_does_not_discard() -> None:
    gwen = new(
        "Sum Gwen", "Each player may discard a card. Each player who doesn't loses 3 life.", SORCERY
    )
    t = Table([], [gwen, "Shock"])
    t.cast(gwen, "Shock")
    # The opponent has no card to discard.
    assert (t.names("graveyard"), t.life()) == (["Shock", gwen], (20, 17))
    t = Table([], [gwen, "Shock"])
    t.cast(gwen)
    assert (t.names("hand"), t.life()) == (["Shock"], (17, 17))


def test_those_who_threw_it_away() -> None:
    snort = new(
        "Sum Snort",
        "Each player may discard their hand and draw five cards. Then ~ deals 5 damage to each opponent who "
        "discarded their hand this way.",
        SORCERY,
    )
    t = Table([], [snort, "Shock"], their_hand=["Shock"])
    t.cast(snort)
    assert (t.life(), t.drawn(), t.drawn(1)) == ((20, 15), 5, 5)
    t = Table([], [snort, "Shock"], their_hand=["Shock"])
    t.cast(snort, yes=False)
    assert (t.life(), t.drawn(), t.drawn(1)) == ((20, 20), 0, 0)


def test_investigate_or_lose_life() -> None:
    wernog = new(
        "Sum Wernog",
        "When ~ enters, each opponent may investigate. Each opponent who doesn't loses 1 life. You "
        "investigate X times, where X is one plus the number of opponents who investigated this way.",
    )
    t = Table([], [wernog])
    t.cast(wernog)
    assert (t.names(), t.names(player=1), t.life()) == (
        ["Clue Token"] * 2 + [wernog],
        ["Clue Token"],
        (20, 20),
    )
    t = Table([], [wernog])
    t.cast(wernog, yes=False)
    assert (t.names(), t.names(player=1), t.life()) == (["Clue Token", wernog], [], (20, 19))


def test_top_or_bottom() -> None:
    spouts = new(
        "Sum Spouts",
        "For each attacking creature, its owner puts it on their choice of the top or bottom of their library.",
        SPELL,
    )
    t = Table(["Hill Giant", "Gray Ogre", "Craw Wurm"], [spouts, "Shock"])
    swing(t, "Hill Giant", "Gray Ogre")
    t.cast(spouts, "Hill Giant")
    assert t.names() == ["Craw Wurm"]
    # Two more cards than at the beginning are in the library.
    assert t.drawn() == -2


def test_unless_somebody_was_hurt() -> None:
    antagonism = new(
        "Sum Antagonism",
        "At the beginning of each player's end step, ~ deals 2 damage to that player unless one of their "
        "opponents was dealt damage this turn.",
        ENCHANTMENT,
    )
    small = ping(1)
    for hurt, life in ((OPPONENT, (20, 19)), (ME, (17, 20)), (None, (18, 20))):
        t = Table([antagonism, small])
        if hurt is not None:
            t.activate(small, hurt)
        t.to("End")
        t.settle()
        assert t.life() == life


# ---- Combat ----


def test_only_in_turns_with_an_attack() -> None:
    researcher = new(
        "Sum Researcher",
        "Haste\nWhen ~ enters, exile the top card of your library. During any turn you attacked with ~, you "
        "may play that card.",
    )
    t = Table([], [researcher], library={"Ornithopter": 10})
    t.cast(researcher)

    def there() -> int:
        [card] = t.cards("exile")
        options = t.game.decision.kind.options
        return sum(getattr(o, "card", None) == card.id for o in options)

    assert there() == 0
    swing(t, researcher)
    t.to("PostcombatMain")
    assert there() == 1


def test_can_not_block_yours() -> None:
    storm = new(
        "Sum Storm",
        "Flying\nCreatures with flying can't attack you or block creatures you control.",
    )
    bird = new("Sum Bird", "Flying")
    t = Table([storm, "Hill Giant"], [], [bird, "Gray Ogre"])
    swing(t, "Hill Giant")
    d = until(t, "Blockers")
    assert not d.allows(block(t, {bird: "Hill Giant"}))
    assert d.allows(block(t, {"Gray Ogre": "Hill Giant"}))


def test_a_debt_or_a_loss() -> None:
    massacre = new(
        "Sum Massacre",
        "Whenever a creature an opponent controls dies, they may pay 3 life. If they don't, return that card "
        "under your control with a finality counter on it.",
        ENCHANTMENT,
    )
    t = Table([massacre], ["Shock"], ["Gray Ogre"])
    t.cast("Shock", "Gray Ogre")
    assert (t.names(), t.names(player=1), t.life()) == ([massacre], [], (20, 17))
    t = Table([massacre], ["Shock"], ["Gray Ogre"])
    t.cast("Shock", "Gray Ogre", yes=False)
    assert (t.names(), t.life()) == (["Gray Ogre", massacre], (20, 20))


def test_one_more_combat() -> None:
    tifa = new(
        "Sum Tifa",
        "Whenever one or more creatures you control with power 7 or greater deal combat damage to a player, "
        "untap all creatures you control. If it's the first combat phase of your turn, there is an additional "
        "combat phase after this phase.",
        power="7",
    )
    t = Table([tifa])
    swing(t, tifa)
    swing(t, tifa)
    t.to("PostcombatMain")
    assert t.life() == (20, 6)


def test_other_kinds_of_storm() -> None:
    hex_ = new(
        "Sum Hex",
        "~ deals 1 damage to each nonblack creature and an additional 1 damage to each green creature.",
        SORCERY,
    )
    t = Table([], [hex_], ["Runeclaw Bear", "Gray Ogre"])
    t.cast(hex_)
    assert t.names(player=1) == ["Gray Ogre"]
    assert t.the("Gray Ogre").damage == 1
