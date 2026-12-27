"""What is compared with something that isn't named, "other" than which, and what is done instead.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import OPPONENT, Table
from test_rules_library import REST, Known
from test_rules_named_again import PARSER, new

from mtg_cards import Refused

# ---- "With lesser mana value" ----


def test_lesser_than_the_one_that_was_sacrificed() -> None:
    """Riveteers Ascendancy."""
    name = new(
        "Test Ascendancy",
        "Whenever you sacrifice a creature, you may return target creature card with lesser mana "
        "value from your graveyard to the battlefield tapped.",
        "Enchantment",
    )
    altar = new("Test Rather Altar", "Sacrifice a creature: You gain 1 life.", "Artifact")
    t = Table([name, altar, "Hill Giant"], graveyard=["Runeclaw Bear", "Air Elemental"])
    t.activate(altar)
    assert t.names() == sorted([name, altar, "Runeclaw Bear"])
    # Neither the elemental nor the giant itself has less.
    t = Table([name, altar, "Hill Giant"], graveyard=["Air Elemental"])
    t.activate(altar)
    assert t.names() == sorted([name, altar]) and len(t.names("graveyard")) == 2


def test_equal_or_lesser_is_not_itself() -> None:
    """Body Launderer: "another" is another card, although the dead one is a new object there."""
    name = new(
        "Test Launderer",
        "When this creature dies, return another target creature card with equal or lesser power "
        "from your graveyard to the battlefield.",
        "Creature — Bear",
    )
    t = Table([name], ["Lightning Bolt"])
    t.cast("Lightning Bolt", name)
    assert t.names() == [] and name in t.names("graveyard")
    t = Table([name], ["Lightning Bolt"], graveyard=["Runeclaw Bear", "Hill Giant"])
    t.cast("Lightning Bolt", name)
    assert t.names() == ["Runeclaw Bear"]


def test_with_greater_power() -> None:
    """Éowyn, Fearless Knight."""
    name = new(
        "Test Fearless",
        "When this creature enters, exile target creature an opponent controls with greater power.",
        "Creature — Knight",
        mana_cost="{W}",
    )
    t = Table(hand=[name], theirs=["Runeclaw Bear", "Hill Giant"])
    t.cast(name)
    assert t.names(player=1) == ["Runeclaw Bear"]
    t = Table(hand=[name], theirs=["Runeclaw Bear"])
    t.cast(name)
    assert t.names(player=1) == ["Runeclaw Bear"]


def test_two_that_could_be_meant() -> None:
    for text in (
        "Target creature fights another target creature. Destroy all creatures with lesser power.",
        "Destroy all creatures with lesser power.",
    ):
        with pytest.raises(Refused):
            PARSER.card({"name": "Test", "layout": "normal", "mana_cost": "{1}",
                         "type_line": "Sorcery", "oracle_text": text})  # fmt: skip


# ---- "Another", "each other" ----


@pytest.mark.parametrize("graveyard", [[], ["Sol Ring"]])
def test_myr_retriever(graveyard: list[str]) -> None:
    """ "Another target artifact card" isn't the one that died, whatever object it is now."""
    name = new(
        "Test Retriever",
        "When this creature dies, return another target artifact card from your graveyard to your "
        "hand.",
        "Artifact Creature — Bear",
    )
    t = Table([name], ["Lightning Bolt"], graveyard=graveyard)
    t.cast("Lightning Bolt", name)
    assert t.names("hand") == graveyard


def test_another_than_the_other_one_that_died() -> None:
    """Jackdaw Savior, with any mana value."""
    name = new(
        "Test Savior",
        "Whenever this creature or another creature you control dies, return another target "
        "creature card from your graveyard to your hand.",
        "Creature — Bear",
    )
    t = Table([name, "Hill Giant"], ["Lightning Bolt"])
    t.cast("Lightning Bolt", "Hill Giant")
    assert t.names("hand") == [] and t.names() == [name]
    t = Table([name, "Hill Giant"], ["Lightning Bolt"], graveyard=["Air Elemental"])
    t.cast("Lightning Bolt", "Hill Giant")
    assert t.names("hand") == ["Air Elemental"]


def test_each_other_than_the_target() -> None:
    """Phalanx Tactics."""
    name = new(
        "Test Phalanx",
        "Target creature you control gets +2/+1 until end of turn. Each other creature you control "
        "gets +1/+1 until end of turn.",
    )
    t = Table(["Hill Giant", "Runeclaw Bear"], [name], ["Air Elemental"])
    t.cast(name, "Hill Giant")
    assert t.size("Hill Giant") == (5, 4) and t.size("Runeclaw Bear") == (3, 3)
    assert t.size("Air Elemental") == (4, 4)


def test_the_others_of_that_player() -> None:
    """Public Execution: who controlled it is still known after it has been destroyed."""
    name = new(
        "Test Execution",
        "Destroy target creature an opponent controls. Each other creature that player controls "
        "gets -2/-0 until end of turn.",
    )
    t = Table(["Hill Giant"], [name], ["Air Elemental", "Runeclaw Bear"])
    t.cast(name, "Air Elemental")
    assert t.names(player=1) == ["Runeclaw Bear"] and t.size("Runeclaw Bear") == (0, 2)
    assert t.size("Hill Giant") == (3, 3)


def test_all_but_the_new_ones() -> None:
    """Martial Coup."""
    name = new(
        "Test Coup",
        "Create two 1/1 white Goblin creature tokens. Destroy all other creatures.",
    )
    t = Table(["Hill Giant"], [name], ["Air Elemental"])
    t.cast(name)
    assert t.names() == ["Goblin Token"] * 2 and t.names(player=1) == []


def test_other_than_this_or_than_the_target() -> None:
    """In an ability it could be either."""
    with pytest.raises(Refused):
        new(
            "Test Unclear Other",
            "{T}: Target creature gets +1/+1 until end of turn. Each other creature gets -1/-1 "
            "until end of turn.",
            "Creature — Bear",
        )


def test_what_killed_it_grows() -> None:
    """Vampiric Embrace: the dead creature can't get a counter, so it is the other one."""
    name = new(
        "Test Embrace",
        "Enchant creature\nWhenever a creature dealt damage by enchanted creature this turn dies, "
        "put a +1/+1 counter on that creature.",
        "Enchantment — Aura",
    )
    claw = new("Test Claw", "Target creature fights another target creature.")
    t = Table(["Hill Giant"], [name, claw], ["Runeclaw Bear"])
    t.cast(name, "Hill Giant")
    t.cast(claw, "Hill Giant", "Runeclaw Bear")
    assert t.names(player=1) == [] and t.size("Hill Giant") == (4, 4)


# ---- "Instead" ----


@pytest.mark.parametrize(("cards", "life"), [(6, 16), (7, 14)])
def test_more_damage_that_cant_be_prevented(cards: int, life: int) -> None:
    """Lightning Surge."""
    name = new(
        "Test Surge",
        "~ deals 4 damage to any target.\nThreshold — If there are seven or more cards in your "
        "graveyard, instead ~ deals 6 damage to that permanent or player and the damage can't be "
        "prevented.",
    )
    t = Table(hand=[name], graveyard=["Island"] * cards)
    t.cast(name, OPPONENT)
    assert t.life() == (20, life)


@pytest.mark.parametrize(("mine", "drawn"), [([], 1), (["Runeclaw Bear"], 3)])
def test_instead_of_both(mine: list[str], drawn: int) -> None:
    """Rix Maadi Reveler: what is replaced is all of the sentence."""
    name = new(
        "Test Reveler",
        "Discard a card, then draw a card. If you control a creature, instead discard your hand, "
        "then draw three cards.",
    )
    t = Table(mine, [name, "Hill Giant", "Air Elemental"])
    t.cast(name)
    assert t.drawn() == drawn
    assert len(t.cards("hand")) == (1 + 1 if not mine else 3)


@pytest.mark.parametrize(("mine", "found"), [([], 1), (["Runeclaw Bear"], 2)])
def test_two_instead_of_one(mine: list[str], found: int) -> None:
    """See the Unwritten."""
    name = new(
        "Test Unwritten",
        "Reveal the top four cards of your library. You may put a creature card from among them "
        "onto the battlefield. Put the rest into your graveyard.\nFerocious — If you control a "
        "creature, you may put two creature cards onto the battlefield instead of one.",
    )
    top = ["Hill Giant", "Air Elemental", "Island", "Island"]
    t = Known(top, [name], mine)
    t.cast(name, *top[:found])
    assert t.names() == sorted([*mine, *top[:found]])
    assert t.size_of(0) == len(REST)


def test_which_number_is_another() -> None:
    with pytest.raises(Refused):
        new(
            "Test Which Number",
            "Search your library for a creature card and a land card, reveal them, put them into "
            "your hand, then shuffle. If you control a creature, search your library for two "
            "artifact cards instead of one.",
        )


# ---- How much mana was spent ----


@pytest.mark.parametrize(
    ("victim", "left"), [("Sol Ring", []), ("Runeclaw Bear", ["Runeclaw Bear"])]
)
def test_the_colors_that_were_spent(victim: str, left: list[str]) -> None:
    """Prismatic Ending with X = 0, so that one color was spent."""
    name = new(
        "Test Ending",
        "Converge — Exile target nonland permanent if its mana value is less than or equal to the "
        "number of colors of mana spent to cast this spell.",
        mana_cost="{W}",
    )
    t = Table(hand=[name], theirs=[victim])
    t.cast(name, victim)
    assert t.names(player=1) == left
    # The X of its cost isn't in its text.
    PARSER.card(
        {"name": "Test", "layout": "normal", "mana_cost": "{X}{W}", "type_line": "Sorcery",
         "oracle_text": "Converge — Create a 1/1 white Goblin creature token for each color of mana "
         "spent to cast this spell."}
    )  # fmt: skip
    with pytest.raises(Refused):
        new("Test Useless X", "Draw a card.", mana_cost="{X}{W}")
