"""Wordings that one card has each, nearly all of them on Sagas, Rooms, and cards with two faces.

What is expected here was written from the Oracle text and the rules, not from the definitions.
"""

import pytest
from test_library import OPPONENT, Table, next_upkeep
from test_rules_sheets import add, card, kind, refused, two

from mtg_sim import types as T

add(
    card("Small Cub", ""),
    card("Big Cub", "", mana_cost="{5}{G}", power="5", toughness="5"),
    card("Small Rat", "", "Creature — Rat", mana_cost="{B}"),
    card("Plain Spell", "You gain 1 life.", "Sorcery"),
    card("Plain Relic", "", "Artifact"),
    card("Plain Blade", "Equipped creature gets +1/+0.\nEquip {1}", "Artifact — Equipment"),
    card("Kill Call", "Destroy target creature.", "Sorcery"),
    card("Relic Kill", "Destroy target artifact.", "Sorcery"),
    card("Give Call", "Create a 1/1 green Bear creature token.", "Sorcery"),
)

SMALL = {"Small Cub": 30}


def spell(name: str, text: str, types: str = "Sorcery") -> str:
    add(card(name, text, types))
    return name


def play(t: Table, name: str) -> None:
    """A land or a spell, from exile."""
    t.game.submit(T.Choose(from_exile(t, name)[0]))
    t.settle()


def from_exile(t: Table, name: str) -> list[int]:
    d = t.game.decision
    assert d and d.reason == "Priority"
    ids = {c.id for c in t.game.observe(0).exile if c.name == name}
    return [i for i, o in enumerate(kind(d).options) if getattr(o, "card", None) in ids]


# ---- Cards in exile ----


@pytest.mark.parametrize(("top", "becomes"), [("Forest", True), ("Small Rat", True)])
def test_a_card_that_it_exiled(top: str, becomes: bool) -> None:
    front = card(
        "Vision Cub",
        "{T}: This creature deals 2 damage to you. Exile the top card of your library. You may play that card this turn. Activate only as a sorcery.\n"
        "When you play a card exiled with this creature, transform this creature.",
    )
    add(two("transform", front, card("Vision Bear", "", power="4", toughness="3")))
    t = Table(["Vision Cub"], ["Forest", "Small Rat"], library={top: 30})
    t.activate("Vision Cub")
    assert t.life()[0] == 18
    play(t, top)
    assert "Vision Bear" in t.names()
    # A card from the hand isn't one of those.
    t = Table(["Vision Cub"], ["Small Rat"], library={top: 30})
    t.activate("Vision Cub")
    t.cast("Small Rat")
    assert "Vision Cub" in t.names()


@pytest.mark.parametrize("top", ["Forest", "Small Rat"])
def test_land_or_spell_from_exile(top: str) -> None:
    text = (
        "{1}: Exile the top card of your library. You may play that card this turn.\n"
        "Whenever you play a land from exile or cast a spell from exile, put a +1/+1 counter on Ghost Cub.\n"
        "Remove two counters from Ghost Cub: You gain 1 life."
    )
    add(card("Ghost Cub", text))
    t = Table(["Ghost Cub"], [top], library={top: 30})
    if top == "Forest":
        t.land("Forest")
    else:
        t.cast("Small Rat")
    assert t.the("Ghost Cub").counters == {}
    t = Table(["Ghost Cub"], library={top: 30})
    t.activate("Ghost Cub")
    play(t, top)
    assert t.the("Ghost Cub").counters == {"+1/+1": 1}
    assert len(t.options(T.Activate, "Ghost Cub")) == 1  # There is only one counter.


def test_time_counters_and_suspend() -> None:
    text = (
        "Exile the top five cards of your library. For each nonland card exiled this way, put a number of time "
        "counters on that card equal to its mana value. If it doesn't have suspend, it gains suspend."
    )
    t = Table(hand=[spell("Part Call", text)], library={"Small Rat": 30})
    t.cast("Part Call")
    assert [c.counters for c in t.cards("exile")] == [{"time": 1}] * 5
    next_upkeep(t)
    t.to("End")
    t.to("Upkeep", *["Small Rat"] * 5)
    # The last counters are gone: they are cast.
    assert t.names() == ["Small Rat"] * 5
    t = Table(hand=["Part Call"], library={"Forest": 30})
    t.cast("Part Call")
    assert [c.counters for c in t.cards("exile")] == [{}] * 5


def test_votes_about_the_exiled() -> None:
    text = (
        "I — Exile target nontoken creature an opponent controls until this Saga leaves the battlefield.\n"
        "II — Starting with you, each player votes for innocent or guilty. If guilty gets more votes, the owner of each card exiled with this Saga puts that card on the bottom of their library."
    )
    add(card("Trial Saga", text, "Enchantment — Saga"))
    t = Table(hand=["Trial Saga"], theirs=["Small Cub"])
    t.cast("Trial Saga", "Small Cub")
    assert t.names("exile", 1) == ["Small Cub"]
    before = t.game.observe(1).players[1].library_size
    t.to("End")
    t.to("PrecombatMain")
    t.to("End")
    said = 0
    for _ in range(100):
        d = t.game.decision
        view = t.game.observe(0)
        assert d
        if (
            view.step == "PrecombatMain"
            and view.active == 0
            and d.reason == "Priority"
            and not view.stack
        ):
            break
        if d.reason == "Vote":
            t.game.submit(T.Choose(1))
            said += 1
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    assert said == 2
    assert (t.names("exile", 1), t.names(player=1)) == ([], [])
    assert t.game.observe(1).players[1].library_size == before  # One was drawn, and one put there.


def test_others_come_back() -> None:
    text = (
        "Whenever this Vehicle enters or attacks, exile up to one other target creature until this Vehicle leaves the battlefield. "
        "If a creature is put into exile this way, return each other card exiled with this Vehicle to the battlefield under its owner's control.\nCrew 1"
    )
    add(card("Limousine", text, "Artifact — Vehicle", power="4", toughness="4"))
    t = Table(["Small Cub"], ["Limousine", "Relic Kill"], ["Small Rat", "Big Cub"])
    t.cast("Limousine", "Small Rat")
    assert t.names(player=1) == ["Big Cub"]
    next_upkeep(t)
    next_upkeep(t)
    t.to("PrecombatMain")
    t.activate("Limousine")
    t.attack("Limousine", picks=["Big Cub"])
    assert (t.names(player=1), t.names("exile", 1)) == (["Small Rat"], ["Big Cub"])
    t.cast("Relic Kill", "Limousine")
    assert t.names(player=1) == ["Big Cub", "Small Rat"]


def test_two_of_each_player_until_it_leaves() -> None:
    text = (
        "When this Vehicle enters, each player chooses two nontoken, non-Vehicle creatures they control. Exile them until this Vehicle leaves the battlefield.\n"
        "Whenever this Vehicle attacks, put a card exiled with it into its owner's graveyard. If you do, investigate.\nCrew 1"
    )
    add(card("Steamboat", text, "Artifact — Vehicle", power="4", toughness="4"))
    t = Table(["Small Cub"], ["Steamboat", "Relic Kill"], ["Small Rat"] * 3)
    t.cast("Steamboat")
    assert (t.names(), t.names(player=1)) == (["Steamboat"], ["Small Rat"])
    t.cast("Relic Kill", "Steamboat")
    assert (t.names(), t.names(player=1)) == (["Small Cub"], ["Small Rat"] * 3)


def test_two_return_and_the_rest_do_not() -> None:
    text = (
        "I — For each player, exile up to one other target enchantment or creature that player controls until this Saga leaves the battlefield.\n"
        "II — Return two cards exiled with this Saga to the battlefield under their owners' control and put the rest on the bottom of their owners' libraries."
    )
    add(card("Vault Saga", text, "Enchantment — Saga"))
    t = Table(["Small Cub"], ["Vault Saga"], ["Small Rat"])
    t.cast("Vault Saga", "Small Cub", "Small Rat")
    assert (t.names(), t.names(player=1)) == (["Vault Saga"], [])
    next_upkeep(t)
    next_upkeep(t)
    t.to("PrecombatMain")
    assert (t.names(), t.names(player=1)) == (["Small Cub"], ["Small Rat"])


def test_with_hatching_counters() -> None:
    text = (
        "Look at the top three cards of your library. Exile one of them face down with a hatching counter on it, "
        "then put the rest on the bottom of your library in any order."
    )
    egg = "When Hatch Egg dies, you may cast a creature spell from among cards you own in exile with hatching counters on them without paying its mana cost."
    add(card("Hatch Egg", egg))
    t = Table(["Hatch Egg"], [spell("Hatch Call", text), "Kill Call"], library={"Big Cub": 30})
    t.cast("Hatch Call")
    assert [c.counters for c in t.cards("exile")] == [{"hatching": 1}]
    t.cast("Kill Call", "Hatch Egg", "")  # Face down, it has no name.
    assert t.names() == ["Big Cub"]
    t = Table(["Hatch Egg"], ["Hatch Call", "Kill Call"], library={"Plain Spell": 30})
    t.cast("Hatch Call")
    t.cast("Kill Call", "Hatch Egg")
    assert t.life()[0] == 20  # It isn't a creature spell.


def test_exiled_from_each_graveyard() -> None:
    text = (
        "{T}: Each opponent exiles a card from their graveyard. You may exile a card from your graveyard.\n"
        "Whenever Bay Cub deals combat damage to a player, return each creature card you own exiled with it to the battlefield."
    )
    add(card("Bay Cub", text), card("Fill Call", "Each player mills a card.", "Sorcery"))
    t = Table(["Bay Cub"], ["Fill Call"], library=SMALL)
    t.cast("Fill Call")
    t.activate("Bay Cub")
    assert (t.names("exile"), t.names("graveyard")) == (["Small Cub"], ["Fill Call"])
    assert t.cards("graveyard", 1) == []
    assert len(t.cards("exile", 1)) == 1
    next_upkeep(t)
    next_upkeep(t)
    t.to("PrecombatMain")
    t.attack("Bay Cub")
    assert t.names() == ["Bay Cub", "Small Cub"]


# ---- Libraries ----


def test_two_lands_from_the_top() -> None:
    text = (
        "Reveal cards from the top of your library until you reveal two land cards. Put those land cards onto the "
        "battlefield tapped and the rest on the bottom of your library in a random order."
    )
    t = Table(hand=[spell("Voyage Call", text)], library={"Forest": 10, "Small Cub": 10})
    before = len(t.cards())
    t.cast("Voyage Call")
    assert len(t.cards()) == before + 2
    assert t.game.observe(0).players[0].library_size == 18
    assert t.names() == []
    t = Table(hand=["Voyage Call"], library={"Small Cub": 10})
    t.cast("Voyage Call")
    assert t.game.observe(0).players[0].library_size == 10


def test_until_it_is_legendary() -> None:
    text = (
        "Exile cards from the top of your library until you exile a legendary card. You may play that card for as long "
        "as this Saga remains on the battlefield. Put the rest of those exiled cards on the bottom of your library in a random order."
    )
    add(
        card("Doctor Saga", f"I — {text}\nII — You gain 1 life.", "Enchantment — Saga"),
        card("Known Cub", "", "Legendary Creature — Bear"),
    )
    t = Table(hand=["Doctor Saga"], library={"Known Cub": 1, "Small Cub": 9})
    t.cast("Doctor Saga")
    assert t.names("exile") == ["Known Cub"]
    assert t.game.observe(0).players[0].library_size == 9
    assert from_exile(t, "Known Cub") != []
    # Sacrificed after II, it doesn't allow that any more.
    next_upkeep(t)
    next_upkeep(t)
    t.to("PrecombatMain")
    assert t.names() == []
    assert from_exile(t, "Known Cub") == []


def test_reveal_two_kinds_each() -> None:
    text = (
        "Each player looks at the top five cards of their library and may reveal a land card and/or an instant or sorcery card from among them. "
        "Each player puts the cards they revealed this way into their hand and the rest on the bottom of their library in a random order. Each player gains 3 life."
    )
    t = Table(hand=[spell("Vast Call", text)], library={"Forest": 3, "Plain Spell": 2})
    t.cast("Vast Call", "Forest", "Plain Spell")
    assert sorted(c.name for c in t.cards("hand")) == ["Forest", "Plain Spell"]
    assert t.life() == (23, 23)


# ---- Fights and damage ----


def test_they_must_attack_it() -> None:
    text = "+2: Up to one target creature an opponent controls attacks Battle Gideon during its controller's next turn if able."
    add(card("Battle Gideon", text, "Legendary Planeswalker — Gideon", loyalty="3"))
    t = Table(["Battle Gideon"], theirs=["Small Cub", "Small Rat"])
    t.activate("Battle Gideon", "Small Cub")
    for _ in range(200):
        d = t.game.decision
        assert d
        if d.reason == "Attackers" and d.player == 1:
            break
        t.game.submit(T.Choose(0)) if d.reason == "Priority" else t.answer([], True, False)
    assert d and d.player == 1
    with pytest.raises(ValueError, match="."):
        t.game.submit(T.Attack({}))
    # Without a target nothing goes wrong.
    t = Table(["Battle Gideon"])
    t.activate("Battle Gideon")
    next_upkeep(t)


def test_what_is_more_than_enough() -> None:
    text = (
        "Whenever Tyrant Cub attacks, you may sacrifice another artifact. When you do, Tyrant Cub deals damage equal to the "
        "sacrificed artifact's mana value to target creature. If excess damage would be dealt to that creature this way, "
        "instead that damage is dealt to that creature's controller and you convert Tyrant Cub."
    )
    front = card("Tyrant Cub", text)
    add(
        two("transform", front, card("Tyrant Bear", "")),
        card("Costly Relic", "", "Artifact", mana_cost="{5}"),
    )
    for theirs, life, name in (("Small Cub", 15, "Tyrant Bear"), ("Big Cub", 18, "Tyrant Cub")):
        t = Table(["Tyrant Cub", "Costly Relic"], theirs=[theirs])
        t.attack("Tyrant Cub", picks=[theirs])
        assert (t.names(player=1), t.life()[1], t.names()) == ([], life, [name])


def test_one_more_untap_step() -> None:
    text = (
        "Whenever Saboteur Cub deals combat damage to a player, convert it. If you do, there is an additional beginning phase "
        "after this phase."
    )
    add(two("transform", card("Saboteur Cub", text), card("Saboteur Bear", "")))
    t = Table(["Saboteur Cub"], library=SMALL)
    drawn = len(t.cards("hand"))
    t.game.submit  # noqa: B018
    t.attack("Saboteur Cub")
    assert not t.the("Saboteur Bear").tapped
    assert len(t.cards("hand")) == drawn + 1


def test_first_combat_only() -> None:
    text = (
        "This Saga deals 4 damage to target creature an opponent controls. At the beginning of the next combat this turn, "
        "gain control of that creature until end of turn. Untap it. It gains haste until end of turn."
    )
    add(card("Wrath Saga", f"I — {text}\nII — You gain 1 life.", "Enchantment — Saga"))
    t = Table(hand=["Wrath Saga"], theirs=["Big Cub"])
    t.cast("Wrath Saga", "Big Cub")
    assert t.names(player=1) == ["Big Cub"]
    t.to("BeginCombat")
    assert t.names() == ["Big Cub", "Wrath Saga"]
    t.attack("Big Cub")
    assert t.life()[1] == 15
    next_upkeep(t)
    assert t.names(player=1) == ["Big Cub"]


def test_tokens_for_what_was_destroyed() -> None:
    text = (
        "For each player, destroy up to one target creature that player controls. For each creature destroyed this way, "
        "its controller creates a 3/3 green Bear creature token with deathtouch."
    )
    add(card("Hard Cub", "Indestructible"))
    t = Table(["Hard Cub"], [spell("Curse Call", text)], ["Small Cub"])
    t.cast("Curse Call", "Hard Cub", "Small Cub")
    assert (t.names(), t.names(player=1)) == (["Hard Cub"], ["Bear Token"])


def test_shares_a_type_with_the_target() -> None:
    text = "Killer Call deals 3 damage to target creature and each other creature that shares a creature type with it."
    t = Table(["Small Cub", "Small Rat"], [spell("Killer Call", text)], ["Big Cub", "Small Rat"])
    t.cast("Killer Call", "Big Cub")
    assert (t.names(), t.names(player=1)) == (["Small Rat"], ["Big Cub", "Small Rat"])
    assert t.the("Big Cub").damage == 3


# ---- What is given up ----


def test_they_may_give_up() -> None:
    text = "Target opponent may sacrifice a nonland, nontoken permanent of their choice. If they don't, they lose 2 life and you draw a card."
    for yes, theirs, life in ((True, [], 20), (False, ["Small Cub"], 18)):
        t = Table([], [spell("Fright Call", text)], ["Small Cub"])
        t.cast("Fright Call", OPPONENT, yes=yes)
        assert (t.names(player=1), t.life()[1], t.drawn()) == (theirs, life, int(not yes))
    t = Table([], ["Fright Call"])
    t.cast("Fright Call", OPPONENT)
    assert t.life()[1] == 18


def test_or_it_is_tapped() -> None:
    text = "At the beginning of your upkeep, you may sacrifice an artifact, enchantment, or token. If you don't, tap this creature."
    add(card("Maw Cub", text))
    for more, yes, tapped in (
        (["Plain Relic"], True, False),
        (["Plain Relic"], False, True),
        ([], True, True),
    ):
        t = Table(["Maw Cub", *more], active=1)
        t.to("End")
        t.to("PrecombatMain", yes=yes)
        assert t.the("Maw Cub").tapped == tapped


def test_one_of_every_kind() -> None:
    text = "Each player sacrifices an artifact, a creature, an enchantment, a land, and a planeswalker of their choice."
    t = Table(["Small Cub", "Small Cub"], [spell("Free Call", text)], ["Plain Relic"])
    lands = len(t.cards())
    t.cast("Free Call")
    assert (t.names(), t.names(player=1)) == (["Small Cub"], [])
    assert len(t.cards()) == lands - 2


def test_as_many_as_its_colors() -> None:
    text = "Sacrifice a creature. Return up to X cards from your graveyard to your hand, where X is the number of colors that creature was. Exile this card."
    add(card("Clear Cub", "", mana_cost="{2}"))
    for given, n in (("Small Cub", 1), ("Clear Cub", 0)):
        t = Table([given], [spell("Bound Call", text)], graveyard=["Plain Relic", "Plain Spell"])
        t.cast("Bound Call", *["Plain Spell"] * n)
        assert t.names("hand") == ["Plain Spell"] * n
        assert t.names("exile") == ["Bound Call"]


# ---- Tokens ----


def test_another_token_instead() -> None:
    text = "If you would create a Bear token, create a 3/3 blue Rat creature token instead."
    add(card("Fish Talent", text, "Enchantment"))
    t = Table(["Fish Talent"], ["Give Call"])
    t.cast("Give Call")
    assert t.names() == ["Fish Talent", "Rat Token"]
    assert t.size("Rat Token") == (3, 3)


def test_copies_of_what_it_exiled() -> None:
    text = (
        "I — Exile target creature card from your graveyard. Create a token that's a copy of it, except it isn't legendary and is a Rat in addition to its other types.\n"
        "II — Create a token that's a copy of a card exiled with this Saga, except it isn't legendary and is a Rat in addition to its other types."
    )
    add(
        card("Clone Saga", text, "Enchantment — Saga"),
        card("Queen Cub", "", "Legendary Creature — Bear"),
    )
    t = Table(hand=["Clone Saga"], graveyard=["Queen Cub"])
    t.cast("Clone Saga", "Queen Cub")
    assert len([c for c in t.cards() if "Queen Cub" in c.name]) == 1
    next_upkeep(t)
    next_upkeep(t)
    t.to("PrecombatMain")
    assert len([c for c in t.cards() if "Queen Cub" in c.name]) == 2


def test_attacks_as_two() -> None:
    text = (
        "Whenever this creature attacks, create a tapped and attacking token that's a copy of it. Put a +1/+1 counter on that token "
        "for each +1/+1 counter on this creature. Sacrifice that token at the beginning of the next end step."
    )
    add(
        card("Twin Cub", text),
        card("Grow Call", "Put two +1/+1 counters on target creature.", "Sorcery"),
    )
    t = Table(["Twin Cub"], ["Grow Call"])
    t.cast("Grow Call", "Twin Cub")
    t.attack("Twin Cub")
    assert t.life()[1] == 20 - 4 - 4
    next_upkeep(t)
    assert len(t.names()) == 1


# ---- Face down, and copies ----


def test_the_top_cards_as_creatures() -> None:
    text = (
        "Whenever Ship Cub deals combat damage to a player, put the top two cards of that player's library onto the battlefield "
        "face down under your control. They're 2/2 Horror artifact creatures."
    )
    add(card("Ship Cub", text))
    t = Table(["Ship Cub"])
    t.attack("Ship Cub")
    hidden = [c for c in t.cards() if c.name == ""]
    assert [(c.power, c.toughness) for c in hidden] == [(2, 2)] * 2
    assert all("Horror" in str(c.subtypes) for c in hidden)


def test_face_up_or_a_counter() -> None:
    text = "Whenever a creature you control deals combat damage to a player, turn that creature face up or put a +1/+1 counter on it."
    add(
        card("Staff Relic", text, "Enchantment"),
        card("Morph Cub", "Morph {1}", power="4", toughness="4"),
    )
    t = Table(["Staff Relic", "Small Cub"])
    t.attack("Small Cub")
    assert t.the("Small Cub").counters == {"+1/+1": 1}


def test_until_what_it_returned_leaves() -> None:
    front = card("Lab", "{1}: Transform this land.", "Land")
    back = card(
        "Mystery",
        "When this land transforms into Mystery, return target creature card from your graveyard to the battlefield.\n"
        "When the creature put onto the battlefield with Mystery leaves the battlefield, transform Mystery.",
        "Land",
    )
    add(two("transform", front, back))
    t = Table(["Lab", "Small Cub"], ["Kill Call", "Kill Call"], graveyard=["Big Cub"])
    t.activate("Lab")
    assert t.names() == ["Big Cub", "Mystery", "Small Cub"]
    t.cast("Kill Call", "Small Cub")
    assert "Mystery" in t.names()
    t.cast("Kill Call", "Big Cub")
    assert t.names() == ["Lab"]


# ---- Spells from other places ----


def test_a_copy_that_may_be_cast() -> None:
    text = (
        "Exile target instant or sorcery card from your graveyard. Copy it. You may cast the copy."
    )
    t = Table(hand=[spell("Path Call", text)], graveyard=["Plain Spell"])
    t.cast("Path Call", "Plain Spell", "Plain Spell")
    assert (t.life()[0], t.names("exile")) == (21, ["Plain Spell"])
    assert sum(c.tapped for c in t.cards()) == 4  # The copy is paid for.
    t = Table(hand=["Path Call"], graveyard=["Plain Relic"])
    assert t.options(T.Cast, "Path Call") == []


@pytest.mark.parametrize(("power", "copied"), [("1", True), ("2", False)])
def test_as_much_as_the_damage(power: str, copied: bool) -> None:
    text = (
        "Whenever one or more creature tokens you control deal combat damage to a player, exile target instant or sorcery card with mana value "
        "equal to the damage dealt from their graveyard. Copy it. You may cast the copy without paying its mana cost. If you do, convert Spy Cub."
    )
    add(
        two("transform", card("Spy Cub", text), card("Spy Bear", "")),
        card(
            "Bear One",
            "Create a 1/1 green Bear creature token. It gains haste until end of turn.",
            "Sorcery",
        ),
        card(
            "Bear Two",
            "Create a 2/2 green Bear creature token. It gains haste until end of turn.",
            "Sorcery",
        ),
        card("Cheap Spell", "You gain 1 life.", "Sorcery", mana_cost="{G}"),
        card("Fill Both", "Each player discards their hand.", "Sorcery"),
    )
    maker = {"1": "Bear One", "2": "Bear Two"}[power]
    t = Table(["Spy Cub"], ["Fill Both"], their_hand=["Cheap Spell"])
    t.cast("Fill Both")
    assert t.names("graveyard", 1) == ["Cheap Spell"]
    t = Table(["Spy Cub"], [maker, "Fill Both"], their_hand=["Cheap Spell"])
    t.cast(maker)
    t.cast("Fill Both")
    t.attack("Bear Token", picks=["Cheap Spell"] * 2 if copied else [])
    assert (t.names("exile", 1) == ["Cheap Spell"]) is copied
    assert (t.life()[0] == 21) is copied
    assert ("Spy Bear" in t.names()) is copied


def test_from_each_graveyard() -> None:
    text = (
        "Each opponent mills three cards, then you may cast a spell from each opponent's graveyard without paying its mana cost. "
        "If a spell cast this way would be put into a graveyard, exile it instead."
    )
    t = Table(
        hand=[spell("Jet Call", text), "Drop Hand"][:1], their_hand=["Plain Spell"], theirs=[]
    )
    add(card("Drop Hand", "Each player discards a card.", "Sorcery"))
    t = Table(hand=["Jet Call", "Drop Hand", "Plain Relic"], their_hand=["Plain Spell"])
    t.cast("Drop Hand", "Plain Relic")
    t.cast("Jet Call", "Plain Spell")
    assert t.life()[0] == 21
    assert t.names("graveyard", 1) == []
    assert t.names("exile", 1) == ["Plain Spell"]


def test_only_with_a_rat() -> None:
    text = (
        "Look at the top two cards of your library and exile them face down. For as long as they remain exiled, you may play them "
        "if you control a Rat."
    )
    t = Table(hand=[spell("Shape Call", text), "Small Rat"], library=SMALL)
    t.cast("Shape Call")
    assert from_exile(t, "Small Cub") == []
    t.cast("Small Rat")
    d = t.game.decision
    assert d
    exiled = {c.id for c in t.game.observe(0).exile}
    assert len([o for o in kind(d).options if getattr(o, "card", None) in exiled]) == 2


# ---- Lands and mana ----


def test_more_for_lands_of_the_same_name() -> None:
    text = "Whenever a land you control is tapped for mana, add an additional one mana of any type that land produced for each other land you control with the same name as it."
    add(card("Essence", text, "Enchantment"))
    t = Table(["Essence"])
    t.activate("Forest")
    assert t.game.observe(0).players[0].mana == ("Green",) * 5


# ---- Rules of a kind ----


def test_they_cannot_attack_then() -> None:
    text = "Whenever an opponent casts a spell during their turn, they can't attack you or planeswalkers you control this turn."
    add(card("Glyph Cub", text))
    for casts in (True, False):
        t = Table(["Glyph Cub"], theirs=["Big Cub"], their_hand=["Plain Spell"], active=1)
        if casts:
            t.cast("Plain Spell")
        asked = False
        while t.game.observe(0).step != "PostcombatMain":
            d = t.game.decision
            assert d
            if d.reason == "Attackers":
                asked |= bool(kind(d).pairs)
                t.game.submit(T.Attack({}))
            else:
                t.game.submit(T.Choose(0))
        assert asked is not casts


def test_scries_first() -> None:
    text = "If a creature you control would explore, instead you scry 1, then that creature explores.\n{1}: Target creature you control explores."
    add(card("Twist Relic", text, "Enchantment"))
    t = Table(["Twist Relic", "Small Cub"], library={"Forest": 30})
    asked = []
    t.game.submit(T.Choose(t.options(T.Activate, "Twist Relic")[0]))
    for _ in range(50):
        d = t.game.decision
        assert d
        if d.reason == "Priority" and not t.game.observe(0).stack:
            break
        asked.append(d.reason)
        t.game.submit(T.Choose(0)) if d.reason == "Priority" else t.answer([], True, False)
    # The land may be put on the bottom before it is explored.
    assert asked.count("ChooseObjects") >= 1, asked
    assert len(t.cards("hand")) == 1


def test_if_all_share_a_type() -> None:
    text = (
        "I, II — Draw two cards, then exile a card from your hand.\n"
        "III — If all cards exiled with this Saga share a card type, you gain 10 life."
    )
    add(card("Good Saga", text, "Enchantment — Saga"))
    for kinds, life in ((["Small Cub", "Small Rat"], 30), (["Small Cub", "Plain Spell"], 20)):
        t = Table(hand=["Good Saga", *kinds], library={"Forest": 30})
        t.cast("Good Saga", kinds[0])
        t.to("End")
        t.to("PrecombatMain")
        t.to("End")
        t.to("PrecombatMain", kinds[1])
        assert t.names("exile") == sorted(kinds)
        for _ in range(2):
            t.to("End")
            t.to("PrecombatMain")
        assert t.life()[0] == life


def test_choices_of_the_defending_player() -> None:
    text = (
        "Whenever this Vehicle attacks, defending player faces a villainous choice — That player sacrifices a creature of their choice, "
        "or you gain control of a creature of your choice that player controls until end of turn. If you gain control of a creature this way, "
        "tap it, and it's attacking that player.\nCrew 1"
    )
    add(card("Shuttle", text, "Artifact — Vehicle", power="2", toughness="2"))
    for option, life in ((0, 18), (1, 13)):
        t = Table(["Shuttle", "Small Cub"], theirs=["Big Cub"])
        t.activate("Shuttle")
        done = False
        for _ in range(200):
            d = t.game.decision
            assert d
            if done and t.game.observe(0).step == "PostcombatMain":
                break
            if d.reason == "Attackers":
                t.game.submit(T.Attack({t.the("Shuttle").id: OPPONENT}))
                done = True
            elif d.reason == "Priority":
                t.game.submit(T.Choose(0))
            elif d.player == 1 and isinstance(d.kind, T.ChooseOne) and len(kind(d).options) == 2:
                t.game.submit(T.Choose(option))
            else:
                t.answer([], True, False)
        assert (t.life()[1], t.names(player=1)) == (life, [])


def on_the_stack(t: Table, name: str) -> None:
    """Its ability is activated and paid for, and hasn't resolved yet."""
    t.game.submit(T.Choose(t.options(T.Activate, name)[0]))
    while (d := t.game.decision) and d.reason != "Priority":
        t.answer([], True, False)


def test_only_abilities_of_such_a_source_are_countered() -> None:
    """[CR 113.7]"""
    add(
        card("Gain Relic", "{1}: You gain 1 life.", "Artifact"),
        card("Gain Cub", "{1}: You gain 1 life."),
        card("Gain Golem", "{1}: You gain 1 life.", "Artifact Creature — Bear"),
    )
    rust = spell(
        "Relic Rust", "Counter target activated ability from an artifact source.", "Instant"
    )
    for source, life in (("Gain Relic", 0), ("Gain Golem", 0), ("Gain Cub", 1)):
        t = Table([source], [rust])
        before = t.life()[0]
        on_the_stack(t, source)
        assert len(t.options(T.Cast, rust)) == (0 if life else 1), source
        if not life:
            t.cast(rust)
        else:
            t.settle()
        assert t.life()[0] == before + life, source


def test_crafted_with_red_spells() -> None:
    """[CR 702.167a] Only red ones count, and nothing that is neither an instant nor a sorcery."""
    front = card(
        "Red Vein", "Craft with four or more red instant and/or sorcery cards {1}{R}", "Artifact"
    )
    back = card("Red Heart", "{T}: You gain 1 life.", "Artifact", color_indicator=["R"])
    add(
        two("transform", front, back),
        card("Red Bolt", "You gain 1 life.", "Instant", mana_cost="{R}"),
        card("Red Call", "You gain 1 life.", "Sorcery", mana_cost="{R}"),
        card("Red Cub", "", mana_cost="{R}"),
    )
    reds = ["Red Bolt", "Red Bolt", "Red Call"]
    t = Table(["Red Vein"], graveyard=[*reds, "Plain Spell", "Red Cub"])
    assert t.options(T.Activate, "Red Vein") == []
    t = Table(["Red Vein"], graveyard=[*reds, "Red Call", "Plain Spell", "Red Cub"])
    t.activate("Red Vein")
    assert t.names() == ["Red Heart"]
    assert t.names("exile") == sorted([*reds, "Red Call"])
    assert t.names("graveyard") == ["Plain Spell", "Red Cub"]


def test_what_stays_refused() -> None:
    for text in (
        "Exile target creature until this Saga leaves the battlefield. Return two cards exiled with it.",
        "Whenever you play a land from exile or cast a spell, put a +1/+1 counter on Unclear Cub.",
        "At the beginning of the next combat, gain control of target creature.",
        "Reveal cards from the top of your library until you reveal two land cards or a creature card. Put those cards into your hand.",
        "Each player sacrifices an artifact, a creature, or a land of their choice.",
        "If you would create a Bear token, create a token instead.",
        # The engine doesn't turn cards in exile face up, and doesn't count this for cards in hand.
        "Exile the top card of your library face down. Turn the exiled card face up.",
        # Nor does an emblem know what was chosen.
        'Choose a creature type. You get an emblem with "Creatures you control of the chosen type get +3/+3."',
        "Once during each of your turns, you may cast a spell from your hand by paying life equal to its mana value rather than paying its mana cost.",
    ):
        assert refused(card("Unclear Cub", text)), text
