"""Keywords that change how a spell's own text is read or cast, from kicker to paradigm.

What is expected of the cards in play was written from their text, not from their definitions.
"""

import json
from collections.abc import Sequence
from typing import Any

import pytest
from test_library import OPPONENT, Table

from mtg_cards import Parser, Refused
from mtg_sim import _native
from mtg_sim import types as T

BEAR, COURSER, STONE = "Runeclaw Bear", "Centaur Courser", "Mind Stone"
PARSER = Parser(
    ["Arcane", "Aura", "Bear", "Elf", "Faerie", "Forest", "Horror", "Human", "Mountain", "Rogue"]
    + ["Saproling", "Snake", "Treefolk", "Warrior", "Zombie"]
)
KICKER = 'Named(word: Kicker, cost: [Mana("{2}")])'
#: One target that is chosen only if this was paid, and one only if it wasn't.
ONCE = 'min: TimesPaid("{0}"), max: TimesPaid("{0}")'
UNLESS = (
    'min: Sum([N(1), Times(-1, TimesPaid("{0}"))]), max: Sum([N(1), Times(-1, TimesPaid("{0}"))])'
)


def printed(text: str, types: str = "Sorcery", cost: str = "{1}{G}", **more: Any) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": cost, "type_line": types}
    if types.startswith("Creature"):
        c |= {"power": "2", "toughness": "2"}
    return c | {"oracle_text": text} | more


def abilities(c: dict[str, Any]) -> Any:
    return json.loads(_native.read_cards(f"[{PARSER.card(c)}]"))[0]["abilities"]


def written(ron: str) -> Any:
    return json.loads(_native.read_cards(f'[(name: "T", types: [Sorcery], abilities: [{ron}])]'))[
        0
    ]["abilities"]


ADDED: set[str] = set()


def made(name: str, *args: Any, **more: Any) -> str:
    """The name of a card with this text, which is put among those that the engine knows."""
    if name not in ADDED:
        _native.add_cards(f"[{PARSER.card(printed(*args, name=name, **more))}]")
        ADDED.add(name)
    return name


def play(
    t: Table,
    name: str,
    *picks: Any,
    ways: Sequence[Any] = (),
    kind: type = T.Cast,
    nth: int = 0,
) -> None:
    """Cast it, choosing `ways` (options, or kinds of them) among modes and costs, in this order."""
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    if kind is T.Cast:
        begin = t.options(kind, name)
    else:
        begin = [i for i, o in enumerate(d.kind.options) if isinstance(o, kind)]
    t.game.submit(T.Choose(begin[nth]))
    left, still = list(picks), list(ways)
    for _ in range(400):
        d = t.game.decision
        assert d
        if d.reason == "Priority":
            if not t.game.observe(0).stack:
                break
            t.game.submit(T.Choose(0))
            continue
        options = d.kind.options if isinstance(d.kind, T.ChooseOne) else ()
        fit = [
            i
            for i, o in enumerate(options)
            if still and (o == still[0] or isinstance(still[0], type) and isinstance(o, still[0]))
        ]
        if fit:
            still.pop(0)
            t.game.submit(T.Choose(fit[0]))
        else:
            t.answer(left, True, False)
    assert not left and not still, f"never chosen: {left} {still}"


def tapped(t: Table) -> int:
    """What it cost, if only lands were tapped."""
    return len([c for c in t.cards() if c.tapped])


KICK = T.PayOptionalCost
INSTEAD = T.PayAlternativeCost


# ---- What lines mean ----


@pytest.mark.parametrize(
    ("text", "ron"),
    [
        (
            "Kicker {2}\nDraw a card. If this spell was kicked, target player discards a card.",
            f"{KICKER}, Spell(targets: [(what: [Player], {ONCE.format('Kicker')})], effects:"
            ' [Draw(who: You), If(cond: Paid("Kicker"), then: [Discard(who: Target(0))])])',
        ),
        (
            # The usual target isn't chosen if it is kicked, and there are others.
            "Kicker {2}\nReturn target creature card from your graveyard to your hand. If this"
            " spell was kicked, instead return two target creature cards from your graveyard to"
            " your hand.",
            f"{KICKER}, Spell(targets: [(what: [Type(Creature), In(Graveyard), OwnedBy(You)],"
            f" {UNLESS.format('Kicker')}), (what: [Type(Creature), In(Graveyard), OwnedBy(You)],"
            ' min: Times(2, TimesPaid("Kicker")), max: Times(2, TimesPaid("Kicker")))], effects:'
            ' [If(cond: Paid("Kicker"), then: [Move(what: Target(1), to: Hand)],'
            " or_else: [Move(what: Target(0), to: Hand)])])",
        ),
        (
            "Escalate {G}\nChoose one or both —\n• Draw a card.\n• You gain 3 life.",
            'Named(word: Escalate, cost: [Mana("{G}")]), Spell(modes: (max: 2, options:'
            " [(effects: [Draw(who: You)]), (effects: [GainLife(who: You, amount: N(3))])]))",
        ),
        (
            "Spree\n+ {2} — Draw a card.\n+ {1} — You gain 3 life.",
            'Keyword(Spree), Spell(modes: (max: 2, options: [(cost: [Mana("{2}")], effects:'
            ' [Draw(who: You)]), (cost: [Mana("{1}")], effects:'
            " [GainLife(who: You, amount: N(3))])]))",
        ),
        (
            "Draw a card.\nSplice onto Arcane—Sacrifice two Mountains.",
            'Spell(effects: [Draw(who: You)]), Named(word: Splice, what: [Subtype("Arcane")],'
            ' cost: [Sacrifice(what: [Subtype("Mountain")], count: N(2))])',
        ),
        (
            "Gift a card\nDraw a card. If the gift wasn't promised, you lose 2 life.",
            'Named(word: Gift, ability: Spell(effects: [Draw(who: PaidWith("Gift"))])),'
            ' Spell(effects: [Draw(who: You), If(cond: Not(Paid("Gift")), then:'
            " [LoseLife(who: You, amount: N(2))])])",
        ),
        (
            "Prowl {B}\nDraw a card. If this spell's prowl cost was paid, you gain 3 life.",
            'Named(word: Prowl, cost: [Mana("{B}")]), Spell(effects: [Draw(who: You),'
            ' If(cond: Paid("Prowl"), then: [GainLife(who: You, amount: N(3))])])',
        ),
        ("Draw a card.\nEpic", "Spell(effects: [Draw(who: You)]), Keyword(Epic)"),
    ],
)
def test_what_lines_mean(text: str, ron: str) -> None:
    assert abilities(printed(text)) == written(ron)


@pytest.mark.parametrize(
    "text",
    [
        # What it pays for isn't there, or isn't understood.
        "Kicker {2}\nDraw a card.",
        "Bargain\nDraw a card.",
        "Draw a card. If this spell was kicked, draw two cards instead.",
        "Kicker {2}\nDraw a card. If this spell was kicked, juggle.",
        "Overload {X}\nDestroy target artifact.",
        # What would "each" be?
        "Overload {2}\nTarget creature gets +X/+0 until end of turn, where X is its power.",
        "Overload {2}\nTap target creature. Untap target land.",
        # The cards that return are other objects than the targets were. [CR 400.7]
        "Return up to two target creature cards from your graveyard to the battlefield. Put a"
        " +1/+1 counter on each of those creatures.",
        # Those that opponents still control are others.
        "Gain control of all artifacts your opponents control until end of turn. Untap them.",
        # More than a filter is in the brackets.
        "Cleave {2}\nDraw a card [and juggle].",
    ],
)
def test_refusing_what_is_unclear(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(printed(text))


# ---- Optional costs ----


def test_kicker_with_more_targets() -> None:
    name = made(
        "Test River",
        "Kicker—Sacrifice a land.\nReturn target nonland permanent to its owner's hand. If this"
        " spell was kicked, return another target nonland permanent to its owner's hand.",
    )
    t = Table(hand=[name], theirs=[BEAR, COURSER])
    play(t, name, BEAR)
    assert t.names(player=1) == [COURSER]
    t = Table(hand=[name], theirs=[BEAR, COURSER])
    play(t, name, COURSER, BEAR, ways=[KICK])
    assert t.names(player=1) == [] and len(t.names("hand", 1)) == 2


def test_kicked_creatures() -> None:
    text = "If this creature was kicked, it enters with two +1/+1 counters on it and with haste."
    name = made("Test Kavu", f"Kicker {{2}}{{R}}\nFirst strike\n{text}", "Creature — Bear")
    t = Table(hand=[name])
    play(t, name)
    assert t.size(name) == (2, 2) and t.keywords(name) == {"FirstStrike"}
    t = Table(hand=[name])
    play(t, name, ways=[KICK])
    assert t.size(name) == (4, 4) and t.keywords(name) == {"FirstStrike", "Haste"}
    t.attack(name)
    assert t.life() == (20, 16)


def test_multikicker() -> None:
    counted = "This creature enters with a +1/+1 counter on it for each time it was kicked."
    name = made("Test Pack", f"Multikicker {{1}}\n{counted}", "Creature — Bear")
    for times in range(3):
        t = Table(hand=[name])
        play(t, name, ways=[KICK] * times)
        assert t.size(name) == (2 + times, 2 + times) and tapped(t) == 2 + times


def test_a_target_for_each_kick() -> None:
    name = made(
        "Test Storm",
        "Multikicker {1}\nChoose any target, then choose another target for each time this spell"
        " was kicked. Test Storm deals 2 damage to each of them.",
        "Instant",
    )
    t = Table(hand=[name], theirs=[BEAR, COURSER])
    play(t, name, OPPONENT, BEAR, ways=[KICK])
    assert t.life() == (20, 18) and t.names(player=1) == [COURSER]


def test_two_kickers() -> None:
    enters = "When this creature enters, if it was kicked with its"
    name = made(
        "Test Spell Mage",
        f"Kicker {{R}} and/or {{W}}\n{enters} {{R}} kicker, it deals 2 damage to any target.\n"
        f"{enters} {{W}} kicker, destroy target artifact.",
        "Creature — Bear",
    )
    t = Table(hand=[name], theirs=[STONE])
    play(t, name, OPPONENT, ways=[KICK])  # Only the first.
    assert t.life() == (20, 18) and t.names(player=1) == [STONE]
    t = Table(hand=[name], theirs=[STONE])
    play(t, name, STONE, OPPONENT, ways=[KICK, KICK])
    assert t.life() == (20, 18) and t.names(player=1) == []


def test_modes_of_kicked_spells() -> None:
    name = made(
        "Test Inscription",
        "Kicker {2}\nChoose one. If this spell was kicked, choose any number instead.\n"
        "• Target opponent discards two cards.\n• Destroy target creature.\n• You gain 3 life.",
    )
    t = Table(hand=[name], theirs=[BEAR], their_hand=[STONE] * 3)
    play(t, name, OPPONENT, BEAR, ways=[T.ChooseMode(0), T.ChooseMode(1), T.ChooseMode(2)])
    assert t.names(player=1) == [] and len(t.names("hand", 1)) == 1 and t.life() == (23, 20)
    assert tapped(t) == 4  # More than one mode, so it had to be kicked.
    t = Table(hand=[name], theirs=[BEAR])
    play(t, name, BEAR, ways=[T.ChooseMode(1), T.DoneChoosing, T.DoneChoosing])
    assert t.names(player=1) == [] and tapped(t) == 2


def test_bargain() -> None:
    name = made(
        "Test Grapple",
        "Bargain\nThis spell costs {1} less to cast if it's bargained.\nTarget creature gets -2/-2"
        " until end of turn. If this spell was bargained, that creature gets -5/-5 until end of"
        " turn instead.",
        "Instant",
    )
    t = Table([STONE], [name], [COURSER])
    play(t, name, COURSER)
    assert t.size(COURSER) == (1, 1) and tapped(t) == 2 and t.names() == [STONE]
    t = Table([STONE], [name], [COURSER])
    play(t, name, COURSER, ways=[KICK])
    assert t.names(player=1) == [] and t.names() == [] and tapped(t) == 1


def test_gift() -> None:
    name = made(
        "Test Recycling",
        "Gift a card\nReturn target permanent card from your graveyard to your hand. If the gift"
        " was promised, instead return two target permanent cards from your graveyard to your"
        " hand.",
    )
    t = Table(hand=[name], graveyard=[BEAR, STONE, "Doom Blade"])
    play(t, name, STONE)
    assert t.names("hand") == [STONE] and t.drawn(1) == 0
    t = Table(hand=[name], graveyard=[BEAR, STONE, "Doom Blade"])
    play(t, name, BEAR, STONE, ways=[KICK])
    assert t.names("hand") == [STONE, BEAR] and t.drawn(1) == 1


def test_gift_of_a_permanent() -> None:
    name = made(
        "Test Kitnap",
        "Gift a card\nEnchant creature\nWhen this Aura enters, tap enchanted creature. If the gift"
        " wasn't promised, put three stun counters on it.\nYou control enchanted creature.",
        "Enchantment — Aura",
    )
    for ways, counters, drawn in (([], {"stun": 3}, 0), ([KICK], {}, 1)):
        t = Table(hand=[name], theirs=[COURSER])
        play(t, name, COURSER, ways=ways)
        assert t.names() == [COURSER, name] and t.the(COURSER).tapped
        assert t.the(COURSER).counters == counters and t.drawn(1) == drawn


def test_teamwork() -> None:
    name = made(
        "Test Inquiry",
        "Teamwork 2\nDraw three cards. Then discard a card unless this spell was cast using"
        " teamwork.",
    )
    for ways, hand in (([], 2), ([KICK], 3)):
        t = Table([BEAR], [name])
        play(t, name, ways=ways)
        assert len(t.cards("hand")) == hand and t.the(BEAR).tapped == bool(ways)


# ---- Other costs instead ----


def test_overload() -> None:
    text = "Test Electrickery deals 1 damage to target creature you don't control."
    name = made("Test Electrickery", f"{text}\nOverload {{3}}", "Instant")
    weak = ["Young Pyromancer", "Zulaport Cutthroat"]
    t = Table([weak[1]], [name], [*weak, COURSER])
    play(t, name, weak[1], ways=[T.PayNormalCost])
    assert t.names(player=1) == [COURSER, weak[0]] and tapped(t) == 2
    t = Table([weak[1]], [name], [*weak, COURSER])
    play(t, name, ways=[INSTEAD])
    assert t.names(player=1) == [COURSER] and t.names() == [weak[1]] and tapped(t) == 3


def test_cleave() -> None:
    name = made("Test Peril", "Cleave {3}\nDestroy all creatures [with mana value 2 or less].")
    for way, theirs in ((T.PayNormalCost, [COURSER]), (INSTEAD, [])):
        t = Table(hand=[name], theirs=[BEAR, COURSER])
        play(t, name, ways=[way])
        assert t.names(player=1) == theirs
    # With nothing to target otherwise, it can still be cast for its cleave cost.
    name = made("Test Retribution", "Cleave {3}\nDestroy target [attacking] creature.", "Instant")
    t = Table(hand=[name], theirs=[BEAR])
    play(t, name, BEAR)
    assert t.names(player=1) == [] and tapped(t) == 3


def test_awaken() -> None:
    name = made("Test Path", "Destroy target creature.\nAwaken 4—{4}")
    t = Table(hand=[name], theirs=[BEAR])
    play(t, name, BEAR, "Forest", ways=[INSTEAD])
    [land] = [c for c in t.cards() if "Creature" in c.types]
    assert t.names(player=1) == [] and tapped(t) == 4
    assert (land.name, land.power, land.toughness) == ("Forest", 4, 4) and "Land" in land.types
    t = Table(hand=[name], theirs=[BEAR])
    play(t, name, BEAR, ways=[T.PayNormalCost])
    assert t.names(player=1) == [] and not [c for c in t.cards() if "Creature" in c.types]


def test_surge() -> None:
    name = made(
        "Test Tyrant",
        "Surge {1}\nWhen this creature enters, if its surge cost was paid, it deals 3 damage to"
        " any target.",
        "Creature — Bear",
        "{5}",
    )
    t = Table(hand=[name])
    play(t, name)
    assert t.life() == (20, 20)
    t = Table(hand=["Ponder", name])
    play(t, "Ponder")
    play(t, name, OPPONENT, ways=[INSTEAD])
    assert t.life() == (20, 17)


# ---- Modes and targets that cost more ----


def test_entwine() -> None:
    name = made("Test Grip", "Choose one —\n• Draw a card.\n• You gain 3 life.\nEntwine {1}")
    t = Table(hand=[name])
    play(t, name, ways=[T.ChooseMode(1)])
    assert (t.drawn(), t.life()[0], tapped(t)) == (0, 23, 2)
    t = Table(hand=[name])
    play(t, name, ways=[T.ChooseAllModes])
    assert (t.drawn(), t.life()[0], tapped(t)) == (1, 23, 3)


def test_escalate() -> None:
    options = "• Draw a card.\n• You gain 3 life.\n• Destroy target artifact."
    name = made("Test Resistance", f"Escalate {{1}}\nChoose one or more —\n{options}")
    t = Table(hand=[name], theirs=[STONE])
    play(t, name, STONE, ways=[T.ChooseMode(0), T.ChooseMode(1), T.ChooseMode(2)])
    assert (t.drawn(), t.life()[0], tapped(t)) == (1, 23, 4) and t.names(player=1) == []


def test_spree() -> None:
    name = made("Test Derailment", "Spree\n+ {1} — Draw a card.\n+ {3} — You gain 3 life.")
    for modes, drawn, life, cost in (([1], 0, 23, 5), ([0, 1], 1, 23, 6)):
        t = Table(hand=[name])
        play(t, name, ways=[T.ChooseMode(i) for i in modes])
        assert (t.drawn(), t.life()[0], tapped(t)) == (drawn, life, cost)


def test_tiered() -> None:
    name = made(
        "Test Magic",
        "Tiered\n• Thunder — {0} — Test Magic deals 2 damage to target creature.\n"
        "• Thundara — {3} — Test Magic deals 4 damage to target creature.",
        "Instant",
    )
    for mode, theirs, cost in ((0, [COURSER], 2), (1, [], 5)):
        t = Table(hand=[name], theirs=[COURSER])
        play(t, name, COURSER, ways=[T.ChooseMode(mode)])
        assert t.names(player=1) == theirs and tapped(t) == cost


def test_strive() -> None:
    name = made(
        "Test Heroics",
        "Strive — This spell costs {2} more to cast for each target beyond the first.\nAny number"
        " of target creatures each get +2/+2 until end of turn. Untap those creatures.",
        "Instant",
    )
    for picks, cost in (([BEAR], 2), ([BEAR, COURSER], 4)):
        t = Table([BEAR, COURSER], [name])
        play(t, name, *picks)
        assert tapped(t) == cost and t.size(BEAR) == (4, 4)
        assert t.size(COURSER) == ((5, 5) if COURSER in picks else (3, 3))


# ---- Text that is added, or comes back ----


def test_splice() -> None:
    ray = made(
        "Test Ray",
        "Test Ray deals 2 damage to any target.\nSplice onto Arcane {1}",
        "Instant — Arcane",
    )
    surge = made("Test Surge", "You gain 3 life.", "Instant — Arcane")
    t = Table(hand=[surge, ray])
    play(t, surge, OPPONENT, ways=[T.Splice])
    assert t.life() == (23, 18) and t.names("hand") == [ray] and tapped(t) == 3


def test_epic() -> None:
    text = "Create a 1/1 green Snake creature token for each card in your hand.\nEpic"
    name = made("Test Epic Swarm", text)
    t = Table(hand=[name, BEAR])
    play(t, name)
    snakes = len([c for c in t.cards() if c.token])
    assert snakes == 1 and not t.options(T.Cast, BEAR)
    t.to("End")
    t.to("Upkeep")  # The opponent's.
    assert len([c for c in t.cards() if c.token]) == 1
    t.to("End")
    t.to("Upkeep")
    assert len([c for c in t.cards() if c.token]) == 2


def test_cipher() -> None:
    name = made("Test Thoughts", "You gain 3 life.\nCipher")
    t = Table([BEAR], [name])
    play(t, name, BEAR)
    assert t.life() == (23, 20) and t.names("graveyard") == []
    t.attack(BEAR, picks=[name])
    assert t.life() == (26, 18)


def test_paradigm() -> None:
    name = made("Test Practicum", "You gain 3 life.\nParadigm")
    t = Table(hand=[name])
    play(t, name)
    assert t.life() == (23, 20) and t.names("exile") == [name]
    t.to("End")
    t.to("PrecombatMain")
    assert t.life() == (23, 20)  # The opponent's.
    t.to("End")
    t.to("PrecombatMain", name)
    assert t.life() == (26, 20)


def halves(name: str, *texts: str, cost: str = "{1}{G}") -> str:
    """A split card."""
    if name not in ADDED:
        faces = [
            {"name": n, "mana_cost": cost, "type_line": "Sorcery", "oracle_text": text}
            for n, text in zip(name.split(" // "), texts, strict=True)
        ]
        c = {"name": name, "layout": "split", "type_line": "Sorcery // Sorcery"}
        _native.add_cards(f"[{PARSER.card(c | {'card_faces': faces})}]")
        ADDED.add(name)
    return name.partition(" // ")[0]


def test_fuse() -> None:
    name = halves("Test Wear // Test Tear", "Draw a card.\nFuse", "You gain 3 life.\nFuse")
    for kind, nth, drawn, life in (
        (T.CastAs, 0, 1, 20),
        (T.CastAs, 1, 0, 23),
        (T.Cast, 0, 1, 23),
    ):
        t = Table(hand=[name])
        play(t, "Test Wear // Test Tear", kind=kind, nth=nth)
        assert (t.drawn(), t.life()[0]) == (drawn, life)


def test_aftermath() -> None:
    name = halves("Test Cut // Test Ribbons", "Draw a card.", "Aftermath\nYou gain 3 life.")
    t = Table(hand=[name])
    play(t, name, kind=T.CastAs)  # Only the left half can be cast from there.
    assert (t.drawn(), t.life()[0]) == (1, 20)
    play(t, name, kind=T.CastAs)
    assert (t.drawn(), t.life()[0]) == (1, 23)
    assert t.names("graveyard") == [] and t.names("exile") == ["Test Cut // Test Ribbons"]


# ---- What those cards have besides their keywords ----


def test_casting_from_a_graveyard() -> None:
    name = made(
        "Test Vengeance",
        "You gain 2 life. If this spell was cast from a graveyard, you gain 5 life instead.\n"
        "Flashback {1}",
    )
    t = Table(hand=[name])
    play(t, name)
    assert t.life() == (22, 20)
    play(t, name)
    assert t.life() == (27, 20) and t.names("exile") == [name]


def test_the_size_of_a_token_is_settled() -> None:
    """X is counted once, as the token is created. [CR 608.2h]"""
    name = made(
        "Test Promise",
        "Create an X/X black Horror creature token, where X is the number of cards in your hand.",
    )
    t = Table(hand=[name, BEAR, COURSER])
    play(t, name)
    play(t, BEAR)
    assert t.size("Horror Token") == (2, 2)
