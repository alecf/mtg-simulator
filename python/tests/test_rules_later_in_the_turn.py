"""What comes of a fight, a kill or an attack, and of prevented damage, from Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import meaning, new, refused
from test_library import OPPONENT, Table
from test_rules_attacking_and_blocking import block, swing, until

from mtg_sim import types as T

SPELL = "Instant"
ME = T.Player(0)
ENCHANTED = 'Among(Host(All([Subtype("Aura")])))'


# ---- From a sentence to its meaning ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Choose target creature you control and target creature you don't control. Those "
            "creatures fight each other.",
            "Fight(Target(0), Target(1))",
        ),
        (
            "Destroy target enchanted creature or enchantment creature.",
            f"[OneOf([AllOf([Type(Creature), {ENCHANTED}]), "
            "AllOf([Type(Creature), Type(Enchantment)])])]",
        ),
        (
            "Destroy target land or nonblack creature.",
            "[OneOf([Type(Land), AllOf([Type(Creature), Not(Color(Black))])])]",
        ),
        (
            "Counter target red instant or sorcery spell.",
            "[In(Stack), Spell, OneOf([Type(Instant), Type(Sorcery)]), Color(Red)]",
        ),
        ("Destroy all creatures that aren't enchanted.", f"[Type(Creature), Not({ENCHANTED})]"),
        (
            "Destroy all creatures with power greater than target creature's power.",
            "Destroy(All([Type(Creature), Power(Gt, Power(Target(0)))]))",
        ),
        (
            "Prevent all combat damage that would be dealt by creatures other than target "
            "creature this turn.",
            "Damage(by: [Type(Creature), Not(Among(Target(0)))], combat: true)",
        ),
    ],
)
def test_effects(text: str, expected: str) -> None:
    assert expected in meaning(text, SPELL)


def test_both_at_end_of_combat() -> None:
    found = meaning(
        "When ~ attacks, at end of combat, sacrifice it and it deals 5 damage to you.", "Creature"
    )
    # The damage waits as long as the sacrifice does.
    assert (
        "body: (effects: [Sacrifice(who: You, what: [This]), Damage(to: You, amount: N(5))])"
        in found.partition("Delayed(")[2]
    )


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # The creature that has this is dealt the damage or another one is.
        ("If damage would be dealt to ~, prevent that damage. When it does, draw a card.",
         "Creature"),
        ("Counter target red or shiny spell.", SPELL),
        ("Those creatures fight each other.", SPELL),
    ],
)  # fmt: skip
def test_refused(text: str, types: str) -> None:
    refused(text, types)


# ---- In play ----


def test_chosen_creatures_fight() -> None:
    duel = new(
        "Test Duel",
        "Choose target creature you control and target creature you don't control. Those creatures "
        "fight each other.",
        "Sorcery",
    )
    t = Table(["Hill Giant"], [duel], ["Runeclaw Bear", "Gray Ogre"])
    t.cast(duel, "Hill Giant", "Runeclaw Bear")
    assert t.names() == ["Hill Giant"]
    assert t.names(player=1) == ["Gray Ogre"]


def test_excess_damage() -> None:
    blast = new(
        "Test Overkill",
        "Test Overkill deals 5 damage to target creature. If excess damage was dealt to that "
        "creature this way, draw a card.",
        "Sorcery",
    )
    t = Table([], [blast], ["Hill Giant"])
    t.cast(blast, "Hill Giant")
    assert t.names(player=1) == []
    assert t.drawn() == 1
    # Five damage is no more than enough here. [CR 120.10]
    stout = new("Test Stout", "Vigilance", toughness="5")
    t = Table([], [blast], [stout])
    t.cast(blast, stout)
    assert t.names(player=1) == []
    assert t.drawn() == 0


def test_if_the_target_is_so() -> None:
    mend = new(
        "Test Blessing",
        "Target creature gets +2/+2 until end of turn. If it's an enchanted creature or "
        "enchantment creature, it also gains hexproof until end of turn.",
        SPELL,
    )
    aura = new("Test Halo", "Enchant creature", "Enchantment — Aura")
    t = Table(["Runeclaw Bear"], [mend, aura])
    t.cast(mend, "Runeclaw Bear")
    assert t.size("Runeclaw Bear") == (4, 4)
    assert "Hexproof" not in t.keywords("Runeclaw Bear")
    t = Table(["Runeclaw Bear"], [mend, aura])
    t.cast(aura, "Runeclaw Bear")
    t.cast(mend, "Runeclaw Bear")
    assert "Hexproof" in t.keywords("Runeclaw Bear")


def test_dies_enchanted() -> None:
    """Whether it was enchanted is looked up as it was before it died. [CR 603.10a]"""
    mourner = new(
        "Test Mourner",
        "Whenever an enchanted creature you control dies, draw a card.",
        "Enchantment",
    )
    aura = new("Test Halo", "Enchant creature", "Enchantment — Aura")
    slay = new("Test Slay", "Destroy target creature.", SPELL)
    t = Table([mourner, "Runeclaw Bear"], [aura, slay])
    t.cast(aura, "Runeclaw Bear")
    t.cast(slay, "Runeclaw Bear")
    assert t.drawn() == 1
    t = Table([mourner, "Runeclaw Bear"], [slay])
    t.cast(slay, "Runeclaw Bear")
    assert t.drawn() == 0


def test_watched_creature() -> None:
    mark = new(
        "Test Mark",
        "Choose target creature you control. Whenever that creature deals combat damage to a "
        "player this turn, draw a card.",
        "Sorcery",
    )
    t = Table(["Gray Ogre", "Hill Giant"], [mark])
    t.cast(mark, "Gray Ogre")
    t.attack("Gray Ogre")
    assert t.drawn() == 1
    t = Table(["Gray Ogre", "Hill Giant"], [mark])
    t.cast(mark, "Gray Ogre")
    t.attack("Hill Giant")
    assert t.drawn() == 0


def test_any_target_that_is_not_so() -> None:
    wrath = new(
        "Test Wrathful",
        "When Test Wrathful enters, it deals 2 damage to any target that isn't a Dragon.",
        "Creature — Dragon",
    )
    t = Table([], [wrath], ["Runeclaw Bear"])
    t.cast(wrath, OPPONENT)
    assert t.life() == (20, 18)
    t = Table([], [wrath], ["Runeclaw Bear"])
    t.cast(wrath, "Runeclaw Bear")
    assert t.names(player=1) == []
    t = Table([], [wrath])
    t.game.submit(T.Choose(t.options(T.Cast, wrath)[0]))
    d = until(t, "Targets")
    assert t.the(wrath).id not in d.kind.candidates


def test_no_combat_damage() -> None:
    calm = new(
        "Test Calm",
        "Whenever Test Calm attacks, it assigns no combat damage this turn.",
    )
    t = Table([calm, "Hill Giant"])
    t.attack(calm, "Hill Giant")
    assert t.life() == (20, 17)


def test_attack_alone() -> None:
    lone = new("Test Lone", "Whenever Test Lone attacks alone, draw a card.")
    t = Table([lone, "Gray Ogre"])
    t.attack(lone)
    assert t.drawn() == 1
    t = Table([lone, "Gray Ogre"])
    t.attack(lone, "Gray Ogre")
    assert t.drawn() == 0


def test_all_of_theirs() -> None:
    purge = new("Test Purge", "Destroy all creatures target player controls.", "Sorcery")
    t = Table(["Gray Ogre"], [purge], ["Runeclaw Bear", "Hill Giant"])
    t.cast(purge, OPPONENT)
    assert t.names() == ["Gray Ogre"]
    assert t.names(player=1) == []


def test_stronger_than_the_target() -> None:
    fell = new(
        "Test Fell",
        "Destroy all creatures with power greater than target creature's power.",
        "Sorcery",
    )
    t = Table(["Gray Ogre"], [fell], ["Runeclaw Bear", "Hill Giant"])
    t.cast(fell, "Gray Ogre")
    assert t.names() == ["Gray Ogre"]
    assert t.names(player=1) == ["Runeclaw Bear"]


def test_its_controller_pays_for_it() -> None:
    thorn = new(
        "Test Thorn",
        "Whenever Test Thorn becomes the target of a spell or ability an opponent controls, that "
        "player loses 4 life.",
        toughness="5",
    )
    zap = new("Test Zap", "Test Zap deals 1 damage to target creature.", SPELL)
    t = Table([], [zap], [thorn])
    t.cast(zap, thorn)
    assert t.life() == (16, 20)
    # A spell of its own controller doesn't count.
    t = Table([thorn], [zap])
    t.cast(zap, thorn)
    assert t.life() == (20, 20)


# ---- Damage that is prevented, and what comes of that ----


def until_castable(t: Table, name: str) -> None:
    """Passes until the first player can cast this."""
    for _ in range(50):
        d = until(t, "Priority")
        if d.player == 0 and t.options(T.Cast, name):
            return
        t.game.submit(T.Choose(0))
    raise AssertionError(name)


def test_damage_thrown_back() -> None:
    palm = new(
        "Test Palm",
        "The next time a source of your choice would deal damage to you this turn, prevent that "
        "damage. If damage is prevented this way, Test Palm deals that much damage to that "
        "source's controller.",
        SPELL,
    )
    t = Table([], [palm], ["Hill Giant", "Gray Ogre"], active=1)
    d = until(t, "Attackers")
    assert d.player == 1
    giant, ogre = t.the("Hill Giant").id, t.the("Gray Ogre").id
    t.game.submit(T.Attack({giant: ME, ogre: ME}))
    until_castable(t, palm)
    t.cast(palm, "Hill Giant")
    t.to("PostcombatMain")
    # Only what the chosen one deals: the Ogre's two still come.
    assert t.life() == (18, 17)


def test_when_damage_is_prevented_this_way() -> None:
    """That is a trigger of its own, with a target chosen by then. [CR 603.12]"""
    guard = new(
        "Test Vindicator",
        "If damage would be dealt to Test Vindicator, prevent that damage. When damage is "
        "prevented this way, Test Vindicator deals that much damage to any other target.",
    )
    t = Table([guard], [], ["Hill Giant"])
    swing(t, guard)
    until(t, "Blockers")
    t.game.submit(block(t, {"Hill Giant": guard}))
    until(t, "Targets")
    t.settle(OPPONENT)
    assert t.names() == [guard]
    assert t.life() == (20, 17)


def test_nothing_prevented() -> None:
    skies = new(
        "Test Kshield",
        "Prevent all combat damage that would be dealt to you this turn. For each 1 damage "
        "prevented this way, create a 2/1 white Spirit creature token.",
        SPELL,
    )
    for attackers, tokens in ((["Hill Giant"], 3), ([], 0)):
        t = Table([], [skies], ["Hill Giant"], active=1)
        until(t, "Attackers")
        t.game.submit(T.Attack({t.the(n).id: ME for n in attackers}))
        until_castable(t, skies)
        t.cast(skies)
        t.to("PostcombatMain")
        assert t.life() == (20, 20)
        assert len(t.names()) == tokens


def test_double_from_two_kinds() -> None:
    war = new(
        "Test Warfare",
        "If a red or artifact source you control would deal damage to an opponent or a permanent "
        "an opponent controls, it deals that much damage plus 1 instead.",
        "Enchantment",
    )
    ping = "{0}: Test Ping deals 1 damage to any target."
    red = new("Test Ping", ping, "Artifact")
    green = new("Test Prick", ping.replace("Ping", "Prick"), "Enchantment")
    t = Table([war, red, green])
    t.activate(red, OPPONENT)
    assert t.life() == (20, 18)
    t.activate(green, OPPONENT)
    assert t.life() == (20, 17)
    t.activate(red, ME)
    assert t.life() == (19, 17)


def test_a_number_for_what_triggers() -> None:
    """What was rolled is still known to what triggers because of it."""
    bronze = new(
        "Test Bronze",
        "When Test Bronze enters, roll a d20. When you do, put X +1/+1 counters on each of up to "
        "two target creatures, where X is the result.",
    )
    t = Table([], [bronze], ["Hill Giant"])
    t.cast(bronze, "Hill Giant")
    power, toughness = t.size("Hill Giant")
    assert power == toughness and 4 <= power <= 23
