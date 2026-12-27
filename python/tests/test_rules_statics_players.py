"""Rules that a card changes for the players: what triggers, what stays, what is paid, and with what.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import PARSER, meaning, new
from test_library import OPPONENT, Table
from test_rules_statics import AURA

from mtg_cards import Refused
from mtg_sim import types as T

BEARS, ELVES, GIANT, SHOCK = "Grizzly Bears", "Llanowar Elves", "Hill Giant", "Shock"
PARSER.subtypes |= {"Giant", "Desert", "Golem", "Treasure"}


def can_cast(t: Table, name: str) -> bool:
    return bool(t.options(T.Cast, name))


def sized(name: str, size: int, text: str = "Vigilance", cost: str = "{1}") -> str:
    return new(name, text, "Creature — Bear", mana_cost=cost, power=str(size), toughness=str(size))


# ---- The legend rule ----


# [CR 704.5j]
@pytest.mark.parametrize(("whose", "left"), [("", 2), (" to creatures you control", 2), (" to artifacts you control", 1)])  # fmt: skip
def test_no_legend_rule(whose: str, left: int) -> None:
    box = new(f"Test Glass{whose}", f'The "legend rule" doesn\'t apply{whose}.', "Artifact")
    hero = new("Test Heroine 2", "Vigilance", "Legendary Creature — Bear")
    t = Table([box, hero], hand=[hero])
    t.cast(hero)
    assert t.names().count(hero) == left


# ---- What doesn't trigger ----


# [CR 603.2]
@pytest.mark.parametrize(("orb", "life"), [(None, 23), ("mine", 20), ("theirs", 20)])
def test_entering_that_triggers_nothing(orb: str | None, life: int) -> None:
    still = new(
        "Test Stillness 2", "Creatures entering don't cause abilities to trigger.", "Artifact"
    )
    monk = new("Test Monk", "When this creature enters, you gain 3 life.")
    gem = new("Test Gem", "When this artifact enters, you gain 3 life.", "Artifact")
    t = Table([still] if orb == "mine" else [], [monk, gem], [still] if orb == "theirs" else [])
    t.cast(monk)
    assert t.life()[0] == life
    t.cast(gem)  # Which isn't a creature.
    assert t.life()[0] == life + 3


# [CR 603.2]
def test_only_theirs_trigger_nothing() -> None:
    mother = new(
        "Test Mother",
        "Permanents entering don't cause abilities of permanents your opponents control to trigger.",
    )
    monk = new("Test Friar", "Whenever a creature enters, you gain 3 life.")
    t = Table([mother, monk], hand=[BEARS], theirs=[monk])
    t.cast(BEARS)
    assert t.life() == (23, 20)


# ---- When others may cast ----


# [CR 307.1]
def test_spells_only_as_sorceries() -> None:
    mage = new(
        "Test Hourglass", "Each opponent can cast spells only any time they could cast a sorcery."
    )
    for mine, late in (([], True), ([mage], False)):
        t = Table(mine, hand=[SHOCK], their_hand=[SHOCK])
        assert can_cast(t, SHOCK)
        t.game.submit(T.Choose(0))
        assert t.game.decision and t.game.decision.player == 1
        assert can_cast(t, SHOCK) == late
        t = Table([], their_hand=[], hand=[SHOCK], theirs=mine)
        t.to("BeginCombat")
        assert can_cast(t, SHOCK) == late
    t = Table(theirs=[mage], hand=[SHOCK])
    assert can_cast(t, SHOCK)


# ---- What can't be done to them ----


# [CR 701.21a]
def test_what_cant_be_sacrificed() -> None:
    held = new("Test Held", "This creature can't be sacrificed.")
    altar = new("Test Slab 2", "Sacrifice a creature: You gain 1 life.", "Artifact")
    t = Table([held, altar])
    assert not t.options(T.Activate, altar)
    t = Table([held, altar, BEARS])
    t.activate(altar)
    assert t.names() == sorted([held, altar])
    t = Table([held], theirs=[], hand=["Murder"])
    t.cast("Murder", held)
    assert t.names() == []


# [CR 514.2]
def test_damage_that_stays() -> None:
    old = sized("Test Tortoise", 5, "Damage isn't removed from this creature during cleanup steps.")
    young = sized("Test Hare", 5)
    t = Table([old, young], hand=[SHOCK, SHOCK])
    t.cast(SHOCK, old)
    t.cast(SHOCK, young)
    t.to("End")
    t.to("PrecombatMain")
    assert (t.the(old).damage, t.the(young).damage) == (2, 0)


# [CR 122.1]
def test_without_counters_of_a_kind() -> None:
    angel = new("Test Pure", "Creatures you control can't have -1/-1 counters put on them.")
    rot = new("Test Rot", "Put a -1/-1 counter on target creature.", "Sorcery")
    grow = new("Test Growth 7", "Put a +1/+1 counter on target creature.", "Sorcery")
    t = Table([angel, BEARS], hand=[rot, rot, grow], theirs=[GIANT])
    t.cast(rot, BEARS)
    t.cast(rot, GIANT)
    t.cast(grow, BEARS)
    assert (t.size(BEARS), t.size(GIANT)) == ((3, 3), (2, 2))


# ---- Mana and what is paid ----


# [CR 118.3]
def test_nobody_pays_with_life_or_creatures() -> None:
    joy = new(
        "Test Joy",
        "Players can't pay life or sacrifice creatures to cast spells or activate abilities.",
        "Enchantment",
    )
    altar = new("Test Shambles", "Sacrifice a creature: You gain 1 life.", "Artifact")
    leech = new("Test Leech 2", "Pay 2 life: You gain 3 life.", "Artifact")
    junk = new("Test Junk", "Sacrifice an artifact: You gain 1 life.", "Artifact")
    all_of = [altar, leech, junk, BEARS]
    for mine, can in (([], [True] * 3), ([joy], [False, False, True])):
        t = Table([*all_of, *mine])
        assert [bool(t.options(T.Activate, n)) for n in all_of[:3]] == can


# [CR 106.4]
@pytest.mark.parametrize(
    ("text", "left"),
    [
        (None, ()),
        ("You don't lose unspent red mana as steps and phases end.", ("Red", "Red")),
        ("You don't lose unspent green mana as steps and phases end.", ()),
        ("If you would lose unspent mana, that mana becomes black instead.", ("Black", "Black")),
    ],
)
def test_mana_that_stays(text: str | None, left: tuple[str, ...]) -> None:
    fire = new("Test Embers", "Add {R}{R}.", "Sorcery")
    mine = [new(f"Test Keeper {len(text)}", text)] if text else []
    t = Table(mine, hand=[fire])
    t.cast(fire)
    t.to("BeginCombat")
    assert t.game.observe(0).players[0].mana == left


# [CR 118.9]
def test_nothing_for_one_spell_each_turn() -> None:
    lith = new(
        "Test Lith",
        "Once each turn, you may pay {0} rather than pay the mana cost for a colorless spell you "
        "cast from your hand.",
        "Artifact",
    )
    big = new("Test Colossus", "Vigilance", "Artifact Creature — Golem", mana_cost="{40}")
    red = new("Test Red Giant", "Vigilance", "Creature — Giant", mana_cost="{39}{R}")
    t = Table([lith], hand=[big, big, red])
    assert not can_cast(t, red)
    t.cast(big)
    assert t.names().count(big) == 1
    assert not can_cast(t, big)
    assert not can_cast(Table(hand=[big]), big)


# [CR 118.9, 119.4]
def test_life_for_one_spell_each_turn() -> None:
    demon = new(
        "Test Tempter",
        "Once during each of your turns, you may cast an enchantment spell by paying life equal to "
        "its mana value rather than paying its mana cost.",
    )
    dream = new(
        "Test Reverie",
        "You have no maximum hand size.",
        "Enchantment",
        mana_cost="{W}{W}{W}{W}{W}{W}",
    )
    huge = new("Test Slumber", "You have no maximum hand size.", "Enchantment", mana_cost="{30}")
    t = Table([demon], hand=[dream, dream, huge])
    assert not can_cast(t, huge)
    t.cast(dream)
    assert t.life()[0] == 14
    assert not can_cast(t, dream)


# ---- From elsewhere ----


# [CR 601.3]
def test_one_from_the_top_each_turn() -> None:
    call = new(
        "Test Muster",
        "You may look at the top card of your library any time.\nOnce each turn, you may cast a "
        "creature spell with power 2 or less from the top of your library.",
        "Enchantment",
    )
    t = Table([call], library={BEARS: 20})
    top = [o for o in t.game.decision.kind.options if isinstance(o, T.Cast)]  # type: ignore[union-attr]
    assert len(top) == 1
    t.game.submit(T.Choose(t.game.decision.kind.options.index(top[0])))  # type: ignore[union-attr]
    t.settle()
    assert t.names() == [BEARS, call]
    assert not [o for o in t.game.decision.kind.options if isinstance(o, T.Cast)]  # type: ignore[union-attr]
    t = Table([call], library={GIANT: 20})
    assert not [o for o in t.game.decision.kind.options if isinstance(o, T.Cast)]  # type: ignore[union-attr]


# [CR 118.8]
def test_from_the_grave_for_more() -> None:
    ship = new(
        "Test Prow",
        "You may cast permanent spells from your graveyard by sacrificing a creature in addition to "
        "paying their other costs.",
        "Enchantment",
    )
    t = Table([ship, ELVES], graveyard=[BEARS, GIANT, SHOCK])
    assert not can_cast(t, SHOCK)
    t.cast(BEARS)
    assert (t.names(), t.names("graveyard")) == ([BEARS, ship], [GIANT, ELVES, SHOCK])
    assert not can_cast(Table([ship], graveyard=[BEARS]), BEARS)


# ---- What enters ----


# [CR 614.1d]
def test_untapped_after_all() -> None:
    stag = new("Test Stag", "Lands you control enter untapped.")
    slow = new("Test Slow Land", "This land enters tapped.\n{T}: Add {C}.", "Land", mana_cost="")
    for mine, tapped in (([], True), ([stag], False)):
        t = Table(mine, hand=[slow])
        t.game.submit(T.Choose(t.options(T.PlayLand, slow)[0]))
        if mine:  # What is said last counts, and that is for its controller to say. [CR 616.1]
            d = t.game.decision
            assert d and d.reason == "Replacement" and isinstance(d.kind, T.ChooseOne)
            own = [i for i, o in enumerate(d.kind.options) if o.source != t.the(stag).id]  # type: ignore[union-attr]
            t.game.submit(T.Choose(own[0]))
        assert t.the(slow).tapped == tapped
    t = Table(theirs=[stag], hand=[slow])
    t.land(slow)
    assert t.the(slow).tapped


# [CR 614.12]
def test_more_for_mana_from_somewhere() -> None:
    painter = new(
        "Test Painter",
        "Other creatures you control enter with an additional +1/+1 counter on them for each mana "
        "from a Treasure spent to cast them.",
    )
    t = Table([painter], hand=[BEARS])
    t.cast(BEARS)
    assert t.size(BEARS) == (2, 2)


# [CR 122.6]
def test_counters_that_you_put() -> None:
    crow = new(
        "Test Crow",
        "If you would put one or more counters on a permanent or player, put twice that many of "
        "each of those kinds of counters on that permanent or player instead.\nIf an opponent would "
        "put one or more counters on a permanent or player, they put half that many of each of "
        "those kinds of counters on that permanent or player instead, rounded down.",
    )
    grow = new("Test Sprout", "Put three +1/+1 counters on target creature.", "Sorcery")
    for where, size in (({}, 5), ({"mine": [crow]}, 8), ({"theirs": [crow]}, 3)):
        mine = [BEARS, *where.get("mine", [])]
        t = Table(mine, hand=[grow], theirs=where.get("theirs", []))
        t.cast(grow, BEARS)
        assert t.size(BEARS) == (size, size)


# [CR 111.2]
def test_other_tokens_the_first_time() -> None:
    crown = new(
        "Test Crown 2",
        "Enchant creature you control\nThe first time you would create one or more tokens each turn, "
        "you may instead create that many tokens that are copies of enchanted permanent.",
        AURA,
    )
    call = new("Test Call 2", "Create two 1/1 white Soldier creature tokens.", "Sorcery")
    t = Table([BEARS], hand=[crown, call, call])
    t.cast(crown, BEARS)
    t.cast(call)
    assert t.names().count(BEARS) == 3
    t.cast(call)
    assert t.names().count(BEARS) == 3
    assert t.names().count("Soldier Token") == 2


# ---- What costs something else ----


# [CR 118.3]
def test_counters_from_several() -> None:
    guide = new(
        "Test Guide",
        "Remove three +1/+1 counters from among creatures you control: You gain 5 life.",
    )
    grow = new("Test Boost", "Put two +1/+1 counters on target creature.", "Sorcery")
    t = Table([guide, BEARS, ELVES], hand=[grow, grow])
    t.cast(grow, BEARS)
    assert not t.options(T.Activate, guide)
    t.cast(grow, ELVES)
    t.activate(guide)
    assert t.life()[0] == 25
    assert t.size(BEARS)[0] + t.size(ELVES)[0] == 4


# [CR 701.3d]
def test_a_weapon_that_is_thrown() -> None:
    spear = new(
        "Test Spear",
        'Equipped creature has "{T}, Unattach Test Spear: This creature deals damage equal to its '
        'power to target player."\nEquip {1}',
        "Artifact — Equipment",
    )
    t = Table([spear, GIANT])
    assert not t.options(T.Activate, GIANT)
    t.activate(spear, GIANT)
    t.activate(GIANT, OPPONENT)
    assert t.life() == (20, 17)
    assert t.the(GIANT).tapped
    assert spear in t.names()
    assert not t.the(spear).attached


# ---- When a spell is cast or copied ----


# [CR 707.10]
def test_cast_or_copied() -> None:
    mage = new(
        "Test Magus", "Whenever you cast or copy an instant or sorcery spell, you gain 1 life."
    )
    twice = new("Test Twice 2", "Copy target instant or sorcery spell.", "Instant")
    t = Table([mage], hand=[SHOCK, twice, BEARS])
    t.cast(BEARS)
    assert t.life()[0] == 20
    t.game.submit(T.Choose(t.options(T.Cast, SHOCK)[0]))
    to: list[object] = [OPPONENT]
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer(to, True, False)
    t.cast(twice, SHOCK)
    # For either of the two that are cast, and for the copy.
    assert t.life() == (23, 16)


# ---- What is asked about the past ----


# [CR 603.4]
@pytest.mark.parametrize(("dealt", "drawn"), [(1, 0), (2, 1)])
def test_a_player_who_lost_much(dealt: int, drawn: int) -> None:
    night = new(
        "Test Nightfall",
        "At the beginning of each end step, if a player lost 4 or more life this turn, you draw a card.",
    )
    t = Table([night], hand=[SHOCK] * dealt)
    for _ in range(dealt):
        t.cast(SHOCK, OPPONENT)
    t.to("End")
    assert t.drawn() == drawn


# [CR 702.11b]
def test_until_it_has_dealt_damage() -> None:
    shy = new("Test Shy 3", "This creature has hexproof as long as it hasn't dealt damage yet.")
    t = Table([shy])
    assert t.keywords(shy) == {"Hexproof"}
    t.attack(shy)
    assert t.keywords(shy) == set()


def test_discarded_by_an_opponent() -> None:
    smite = new(
        "Test Bramble",
        "If a spell or ability an opponent controls causes you to discard this card, put it onto "
        "the battlefield instead of putting it into your graveyard.",
    )
    wane = new("Test Wane", "Target player discards a card.", "Sorcery")
    t = Table(hand=[wane], their_hand=[smite])
    t.cast(wane, OPPONENT)
    assert (t.names(player=1), t.names("graveyard", 1)) == ([smite], [])
    t = Table(hand=[wane, smite])
    t.cast(wane, T.Player(0))
    assert (t.names(), t.names("graveyard")) == ([], sorted([smite, wane]))


# ---- What stays refused ----


@pytest.mark.parametrize(
    "text",
    [
        'The "legend rule" doesn\'t apply to anything strange.',
        "Creatures entering don't cause wonders to trigger.",
        "You don't lose unspent happy mana as steps and phases end.",
        "Once each turn, you may pay {0} rather than pay the mana cost for a wonderful spell you cast.",
        "Each opponent can cast spells only any time they could cast a wish.",
        "Lands you control enter untapped and happy.",
    ],
)
def test_players_what_stays_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


def test_once_each_turn_from_the_graveyard_for_a_creature() -> None:
    name = new(
        "Test Grave Pact",
        "Once during each of your turns, you may cast a permanent spell from your graveyard by "
        "sacrificing a creature in addition to paying its other costs.",
        "Enchantment",
    )
    t = Table([name, "Memnite", "Memnite"], graveyard=["Grizzly Bears", "Hill Giant", "Shock"])
    assert t.options(T.Cast, "Hill Giant") and not t.options(T.Cast, "Shock")
    t.cast("Grizzly Bears", "Memnite")
    assert t.names() == ["Grizzly Bears", "Memnite", name]
    assert t.names("graveyard") == ["Hill Giant", "Memnite", "Shock"]
    assert not t.options(T.Cast, "Hill Giant")
