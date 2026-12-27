"""Static abilities that go on about other keywords, exiled cards, and what comes "this way".

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import PARSER, meaning, new
from test_library import Table
from test_rules_statics import AURA

from mtg_cards import Refused
from mtg_sim import types as T

BEARS, ELVES, GIANT, ANGEL = "Grizzly Bears", "Llanowar Elves", "Hill Giant", "Serra Angel"
PARSER.subtypes |= {"Angel", "Dragon", "Giant", "Merfolk"}


def can_cast(t: Table, name: str) -> bool:
    return bool(t.options(T.Cast, name))


def they_can_cast(t: Table, name: str) -> bool:
    """Whether the opponent could, if you passed now."""
    t.game.submit(T.Choose(0))
    d = t.game.decision
    assert d and d.player == 1, d
    return can_cast(t, name)


# ---- "The same is true for" ----


# [CR 702.1c, 607.2a]
@pytest.mark.parametrize(("card", "has"), [(ANGEL, {"Flying", "Vigilance"}), (BEARS, set())])
def test_what_an_exiled_card_has(card: str, has: set[str]) -> None:
    eater = new(
        "Test Eater 2",
        "When this creature enters, exile target card from a graveyard.\n"
        "This creature has flying as long as a card exiled with it has flying. The same is true "
        "for haste, trample, and vigilance.",
    )
    t = Table(hand=[eater], graveyard=[card])
    t.cast(eater, card)
    assert t.names("exile") == [card]
    assert t.keywords(eater) == has


# [CR 608.2h]
def test_what_others_have_is_found_out_once() -> None:
    marshal = new(
        "Test Marshal",
        "{1}: Creatures you control gain flying until end of turn if a creature you control has "
        "flying. The same is true for vigilance and trample.",
    )
    t = Table([marshal, ANGEL, BEARS], hand=["Murder"])
    t.activate(marshal)
    assert t.keywords(BEARS) == {"Flying", "Vigilance"}
    t.cast("Murder", ANGEL)
    assert t.names("graveyard") == ["Murder", ANGEL]
    assert t.keywords(BEARS) == {"Flying", "Vigilance"}
    t = Table([marshal, BEARS], theirs=[ANGEL])
    t.activate(marshal)
    assert t.keywords(BEARS) == set()


# ---- Names ----


# [CR 201.2a, 607.2a]
@pytest.mark.parametrize("name", [BEARS, ELVES])
def test_no_more_of_that_name(name: str) -> None:
    binding = new(
        "Test Binding",
        "When this enchantment enters, exile target nonland permanent an opponent controls until "
        "this enchantment leaves the battlefield.\nYour opponents can't cast spells with the same "
        "name as the exiled card.",
        "Enchantment",
    )
    t = Table(hand=[binding], theirs=[name], their_hand=[BEARS])
    t.cast(binding, name)
    assert t.names("exile", 1) == [name]
    t.to("End")
    t.to("PrecombatMain")
    assert t.game.observe(0).active == 1
    assert can_cast(t, BEARS) == (name != BEARS)


def test_cheaper_for_each_of_that_name() -> None:
    locket = new(
        "Test Locket",
        "Spells you cast cost {1} less to cast for each card with the same name as that spell in "
        "your graveyard.",
        "Artifact",
    )
    big = new("Test Lump", "Vigilance", "Creature — Bear", mana_cost="{30}")
    lots = {n: Table([locket], hand=[big], graveyard=[big] * n + [BEARS] * 3) for n in (0, 19)}
    assert [can_cast(t, big) for t in lots.values()] == [False, True]


def test_a_name_that_was_chosen_in_secret() -> None:
    cheap = "Hidden agenda\nSpells with the chosen name you cast cost {1} less to cast."
    assert 'cast_by: You, what: [Chosen("name")]' in meaning(cheap)
    with pytest.raises(Refused):
        meaning("Spells with the chosen name you cast cost {1} less to cast.")


# ---- What can be cast ----


def test_nothing_beyond_their_means() -> None:
    means = new(
        "Test Means",
        "Each opponent can't cast noncreature spells with mana value greater than the number of "
        "lands that player controls.",
        "Enchantment",
    )
    dear = new("Test Dear", "Draw a card.", "Instant", mana_cost="{3}")
    free = new("Test Free", "This spell costs {40} less to cast.\nDraw a card.", "Instant", mana_cost="{40}")  # fmt: skip
    for mine in ([], [means]):
        t = Table(mine, their_hand=[dear, free])
        assert they_can_cast(t, dear)
        assert can_cast(t, free) == (not mine)


# [CR 307.1]
def test_only_fists_in_combat() -> None:
    fists = new(
        "Test Fists",
        "During combat, players can't cast instant spells or activate abilities that aren't mana "
        "abilities.",
        "Enchantment",
    )
    pump = new("Test Pump 2", "{1}: This creature gets +1/+0 until end of turn.")
    t = Table([fists, pump], hand=["Shock"])
    assert can_cast(t, "Shock")
    assert t.options(T.Activate, pump)
    t.to("BeginCombat")
    assert not can_cast(t, "Shock")
    assert not t.options(T.Activate, pump)
    t.to("PostcombatMain")
    assert can_cast(t, "Shock")


@pytest.mark.parametrize(("spell", "drawn"), [("Shock", 1), ("Shivan Dragon", 1), (BEARS, 0)])
def test_one_or_the_other(spell: str, drawn: int) -> None:
    whelp = new("Test Whelp 2", "Whenever you cast a noncreature or Dragon spell, draw a card.")
    t = Table([whelp], hand=[spell])
    t.cast(spell)
    assert t.drawn() == drawn


# [CR 601.2h]
@pytest.mark.parametrize(("cost", "size"), [("{R}{G}", 2), ("{G}{G}", 4)])
def test_unless_two_colors_were_spent(cost: str, size: int) -> None:
    exemplar = new(
        f"Test Exemplar {size}",
        "This creature enters with two +1/+1 counters on it unless two or more colors of mana were "
        "spent to cast it.",
        mana_cost=cost,
    )
    t = Table(hand=[exemplar])
    t.cast(exemplar)
    assert t.size(exemplar) == (size, size)


# ---- Damage and combat ----


# [CR 615.1]
@pytest.mark.parametrize("company", [True, False])
def test_spells_that_target_it_do_no_harm(company: bool) -> None:
    horse = new(
        "Test Horse",
        "As long as you control another creature, prevent all damage that would be dealt to this "
        "creature by spells that target it.",
    )
    quake = new("Test Quake 2", "Test Quake 2 deals 1 damage to each creature.", "Sorcery")
    t = Table([horse, *([GIANT] if company else [])], hand=["Shock"])
    t.cast("Shock", horse)
    assert (horse in t.names()) == company
    t = Table([horse, GIANT], hand=[quake, quake])
    t.cast(quake)
    t.cast(quake)
    assert t.names() == [GIANT]


# [CR 702.3b, 609.4]
def test_a_knight_that_needs_something_to_wear() -> None:
    novice = new(
        "Test Novice",
        "Defender\nAs long as this creature is enchanted or equipped, it can attack as though it "
        "didn't have defender.",
    )
    scarf = new("Test Scarf", "Enchant creature\nEnchanted creature gets +1/+0.", AURA)
    for worn in (False, True):
        t = Table([novice], hand=[scarf])
        if worn:
            t.cast(scarf, novice)
            t.attack(novice)
            assert t.the(novice).tapped
        else:
            with pytest.raises(ValueError, match="possible"):
                t.attack(novice)


# ---- How others enter ----


@pytest.mark.parametrize(
    "text",
    [
        # Nothing is asked about abilities in a graveyard when something enters.
        "As long as this creature is in your graveyard, each Bear creature you control enters with "
        "an additional +1/+1 counter on it.",
        # What enters can't be told from others that enter later.
        "When this creature dies, return target artifact or creature card from your graveyard to "
        "the battlefield. If a creature enters this way, it enters with an additional +1/+1 "
        "counter on it.",
    ],
)
def test_entering_that_stays_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


# [CR 122.6]
def test_exiled_with_a_counter() -> None:
    rayami = new(
        "Test Fallen",
        "If a nontoken creature would die, exile that card with a blood counter on it instead.\n"
        "As long as an exiled creature card with a blood counter on it has flying, this creature "
        "has flying. The same is true for vigilance and trample.",
    )
    t = Table([rayami], theirs=[ANGEL], hand=["Murder"])
    assert t.keywords(rayami) == set()
    t.cast("Murder", ANGEL)
    assert t.names("exile", 1) == [ANGEL]
    assert t.keywords(rayami) == {"Flying", "Vigilance"}


@pytest.mark.parametrize(("shown", "size"), [([], 2), (["Sol Ring", "Ornithopter"], 4)])
def test_a_counter_for_each_card_shown(shown: list[str], size: int) -> None:
    thresher = new(
        "Test Thresher",
        "As this creature enters, you may reveal any number of other artifact cards from your "
        "hand. This creature enters with a +1/+1 counter on it for each card revealed this way.",
    )
    t = Table(hand=[thresher, "Sol Ring", "Ornithopter", BEARS])
    t.cast(thresher, *shown)
    assert t.size(thresher) == (size, size)
    assert len(t.names("hand")) == 3


# [CR 702.16b]
def test_safe_from_whatever_is_like_the_exiled_card() -> None:
    golem = new(
        "Test Golem",
        "When this creature enters, exile target card from a graveyard.\n"
        "This creature has protection from each of the exiled card's card types.",
    )
    t = Table(hand=[golem, "Shock"], graveyard=[BEARS, "Murder"])
    t.cast(golem, "Murder")
    t.game.submit(T.Choose(t.options(T.Cast, "Shock")[0]))
    k = t.game.decision and t.game.decision.kind
    assert isinstance(k, T.SelectObjects)
    assert t.the(golem).id not in k.candidates


@pytest.mark.parametrize(
    "text",
    [
        "This creature has flying as long as a card exiled with it has flying. The same is true "
        "for friendship.",
        "This creature has flying as long as a card exiled with it has trample. The same is true "
        "for haste.",
        "This creature has protection from each of the exiled card's card types.",
        "Your opponents can't cast spells with the same name as the exiled card.",
        "As long as this creature is in your graveyard, each other Bear you control enters with a "
        "+1/+1 counter on it.",
        "Whenever you cast a noncreature or Friend spell, draw a card.",
        "Prevent all damage that would be dealt to this creature by spells that love it.",
    ],
)
def test_what_is_still_not_known(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)
