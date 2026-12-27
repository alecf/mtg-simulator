"""What was wrong on cards that the parser had made, found by reading them against their text. What
is expected was written from their text and the rules."""

from collections.abc import Sequence
from typing import Any

import pytest
from combat_texts import meaning, new, refused
from test_library import LANDS, LIBRARY

from mtg_playtest import script
from mtg_sim import Game, Position, Side
from mtg_sim import types as T


def play(lines: str) -> None:
    [test] = script.tests_in(f"- game\n{lines}")
    assert script.run(test) is None


class Three:
    """A game of three, in the last one's turn, where the first one acts."""

    def __init__(
        self, name: str, *hands: list[str], mine: Sequence[str] = (), library: Any = LIBRARY
    ) -> None:
        sides = [Side([*LANDS, *mine], hand=[name, *hands[0]], library=library)]
        sides += [Side(LANDS, hand=hand, library=LIBRARY) for hand in hands[1:]]
        position = Position(sides, active=2, step="PrecombatMain", turn=6)
        self.game = Game(position, auto_forced=False, check_invariants=True)
        #: Who was asked something as the spell resolved, and what of.
        self.asked: list[tuple[int, Any]] = []
        self.run(name)

    def run(self, name: str) -> None:
        cast = False
        for _ in range(400):
            d = self.game.decision
            assert d
            view = self.game.observe(d.player)
            if d.reason != "Priority":
                if cast and not d.reason.startswith(("ManaAbilities", "SpendMana")):
                    self.asked.append((d.player, d.kind))
                self.answer(d)
            elif cast and not view.stack:
                return
            elif not cast and d.player == 0 and isinstance(d.kind, T.ChooseOne):
                ids = [c.id for c in view.players[0].hand if c.name == name]
                [i] = [
                    i
                    for i, o in enumerate(d.kind.options)
                    if isinstance(o, T.Cast) and o.card in ids
                ]
                self.game.submit(T.Choose(i))
                cast = True
            else:
                self.game.submit(T.Choose(0))
        raise AssertionError("it never ends")

    def answer(self, d: Any) -> None:
        if isinstance(d.kind, T.SelectObjects):
            self.game.submit(T.Select(tuple(d.kind.candidates[: max(1, d.kind.min)])))
        elif isinstance(d.kind, T.AskYesNo):
            self.game.submit(T.YesNo(True))
        else:
            self.game.submit(self.game.suggest())

    def who(self) -> list[int]:
        return [p for p, _ in self.asked]


# ---- Than which others ----


def test_others_than_the_enchanted_creature() -> None:
    """The Aura itself is no creature."""
    new(
        "Thirsty Aura",
        "Enchant creature\nEnchanted creature gets +1/+1 for each other creature you control.\n"
        "Other creatures you control get -1/-1.",
        "Enchantment — Aura",
    )
    play("""
        me: Hill Giant; Serra Angel
        me hand: Thirsty Aura
        cast Thirsty Aura -> Hill Giant
        = Hill Giant 4/4
        = Serra Angel 3/3
    """)


def test_others_than_the_token() -> None:
    text = meaning(
        "Whenever ~ or another creature you control is turned face up, create a 0/0 green Ooze creature token "
        "with trample. The token enters with X +1/+1 counters on it, where X is the number of other creatures you "
        "control."
    )
    assert "Count(All([Type(Creature), ControlledBy(You)]))" in text


# ---- Copies weren't cast ----


def test_a_copy_was_not_cast_from_elsewhere() -> None:
    """[CR 707.10]"""
    new(
        "Bear Antics",
        "Create a 1/1 green Bear creature token. If this spell was cast from anywhere other than your hand, "
        "put a +1/+1 counter on that creature.\nFlashback {3}{U}",
        "Instant",
    )
    play("""
        me hand: Bear Antics; Twincast
        cast Bear Antics ...
        cast Twincast -> Bear Antics
        = me count Bear 2
        = Bear +1/+1 0
    """)
    play("""
        me graveyard: Bear Antics
        cast Bear Antics
        = Bear +1/+1 1
    """)


# ---- Who chooses, and in which order ----


def test_starting_with_you() -> None:
    """In somebody else's turn, too. [CR 101.4]"""
    pay = (
        "Starting with you, each player may pay any amount of mana. Each player creates X 1/1 white Soldier creature "
        "tokens, where X is the total amount of mana paid this way."
    )
    game = Three(new("Quick Minds", pay, "Instant"), [], [], [])
    assert list(dict.fromkeys(game.who())) == [0, 1, 2]
    put = (
        "Starting with you, each player may put a permanent card from their hand onto the battlefield. "
        "Repeat this process until no one puts a card onto the battlefield."
    )
    bear = ["Runeclaw Bear"]
    game = Three(new("Quick Find", put, "Instant"), bear, bear, bear)
    assert game.who()[:3] == [0, 1, 2]
    pick = (
        "Starting with you, each player chooses a creature. Destroy each creature chosen this way."
    )
    game = Three(new("Quick Heresy", pick, "Instant"), [], [], [], mine=bear * 4)
    assert game.who() == [0, 1, 2]


def test_starting_with_the_next_opponent() -> None:
    text = (
        "Reveal the top ten cards of your library. Starting with the next opponent in turn order, each opponent "
        "chooses a different nonland card from among them. Put the chosen cards into your hand and the rest on the "
        "bottom of your library in a random order."
    )
    game = Three(new("Quick Insights", text, "Instant"), [], [], [], library={"Runeclaw Bear": 40})
    assert game.who()[:2] == [1, 2]


def test_you_say_which_opponent_picks_a_pile() -> None:
    text = (
        "Reveal the top five cards of your library and separate them into two piles. An opponent chooses one of "
        "those piles. Put that pile into your hand and the other into your graveyard."
    )
    game = Three(new("Quick Augury", text, "Instant"), [], [], [])
    [whom] = [
        k.candidates
        for p, k in game.asked
        if p == 0 and isinstance(k, T.SelectObjects) and T.Player(1) in k.candidates
    ]
    assert {*whom} == {T.Player(1), T.Player(2)}


def test_all_friends_discard_before_any_draws() -> None:
    text = meaning(
        "For each player, choose friend or foe. Each friend discards all cards from their hand, then draws that many "
        "cards plus one. ~ deals damage to each foe equal to the number of cards in their hand.",
        "Sorcery",
    )
    friends = text.index('Discard(who: Slot("friends")')
    assert friends < text.index('Draw(who: Slot("friends")')
    assert 'Damage(to: Slot("foes")' in text


# ---- The other case ----


@pytest.mark.parametrize(("answer", "there"), [("yes", 2), ("no", 1)])
def test_who_chooses_not_to_gets_the_other(answer: str, there: int) -> None:
    new(
        "Ruinous Wake",
        "Search your library for a basic land card and reveal it. You may put that card onto the battlefield tapped "
        "if you control a land named Wastes. Otherwise, put that card into your hand. Then shuffle.",
        "Sorcery",
    )
    play(f"""
        me: Wastes
        me hand: Ruinous Wake
        cast Ruinous Wake -> Wastes; {answer}
        = me count Wastes {there}
        = me hand {"none" if there == 2 else "Wastes"}
    """)


# ---- What it is as it enters ----


def test_it_enters_as_that() -> None:
    """What looks for an artifact, or a Zombie, that enters sees it. [CR 611.2e]"""
    new("Zombie Watcher", "Whenever a Zombie you control enters, you gain 1 life.")
    new("Spirit Watcher", "Whenever a Spirit you control enters, you gain 1 life.")
    new(
        "Bad Night Out",
        "For each player, choose a creature card in that player's graveyard. Put those cards onto the battlefield "
        "under your control. They're black Zombies in addition to their other colors and types and they gain decayed.",
        "Sorcery",
    )
    new(
        "Spirit Witness",
        "Return target creature card with mana value 3 or less from your graveyard to the battlefield. Put a flying "
        "counter on it. It's a Spirit in addition to its other types.",
        "Sorcery",
    )
    play("""
        me: Zombie Watcher
        me hand: Bad Night Out
        me graveyard: Hill Giant
        opp graveyard: Serra Angel
        cast Bad Night Out -> Hill Giant; Serra Angel
        = me life 22
        = Hill Giant is Zombie
        = Serra Angel is black
        = Serra Angel has decayed
    """)
    play("""
        me: Spirit Watcher
        me hand: Spirit Witness
        me graveyard: Runeclaw Bear
        cast Spirit Witness -> Runeclaw Bear
        = me life 21
        = Runeclaw Bear has flying
    """)


def test_what_it_becomes_it_becomes_afterwards() -> None:
    text = "Return target creature card from your graveyard to the battlefield. It becomes a Spirit in addition to its other types."
    assert "being:" not in meaning(text, "Sorcery")


# ---- As it was on the battlefield ----


def test_its_controller_reveals() -> None:
    """Not its owner. [CR 608.2h]"""
    new(
        "Chaotic Change",
        "Exile up to one target artifact, up to one target creature, up to one target enchantment, up to one target "
        "planeswalker, and/or up to one target land. For each permanent exiled this way, its controller reveals cards "
        "from the top of their library until they reveal a card that shares a card type with it, puts that card onto "
        "the battlefield, then shuffles.",
        "Sorcery",
    )
    play("""
        me library: Gray Ogre; Shock
        opp library: Runeclaw Bear
        me hand: Threaten; Chaotic Change
        opp: Serra Angel
        cast Threaten -> Serra Angel
        cast Chaotic Change -> Serra Angel
        = me board has Gray Ogre
        = opp board none
        = opp exile Serra Angel
    """)


# ---- Single lines ----


def test_all_landwalk() -> None:
    """Not only that of basic land types. [CR 702.14a]"""
    new("Walker of Lands", "Nonbasic landwalk")
    new(
        "Hammer Home",
        "{T}: Target creature loses all landwalk abilities until end of turn.",
        "Land",
    )
    play("""
        me: Hammer Home; Walker of Lands
        opp: Hammer Home; Hill Giant
        activate Hammer Home -> Walker of Lands
        attack Walker of Lands | Hill Giant blocks Walker of Lands
        = opp life 20
        = me graveyard Walker of Lands
    """)


def test_a_player_you_attack_has_the_initiative() -> None:
    new("Under Sweep",
        "Whenever you attack, if you or a player you're attacking has the initiative, you create two 1/1 white Soldier "
        "creature tokens that are tapped and attacking.", "Enchantment")  # fmt: skip
    play("""
        me: Under Sweep; Hill Giant
        opp hand: Aarakocra Sneak
        start: opp main
        opp cast Aarakocra Sneak
        to my combat
        attack Hill Giant
        = me count Soldier 2
    """)


def test_once_for_all_the_players() -> None:
    text = meaning(
        "Whenever one or more creatures you control deal combat damage to one or more players, draw a card, then "
        "discard a card. If you have a full party, instead draw three cards."
    )
    assert "to_all: true" in text


def test_the_damage_is_dealt_at_once() -> None:
    text = (
        "~ deals damage to each opponent who controls more lands than you equal to the difference. Then create a "
        "number of Treasure tokens equal to the damage dealt this way."
    )
    assert "ForEach" not in meaning(text, "Instant")
    new("Spiteful Loss", text, "Instant")
    game = Three("Spiteful Loss", [], [], []).game.observe(0)
    assert [p.life for p in game.players] == [20, 20, 20]
    play("""
        me lands: 2 Mountain; 2 Forest
        me hand: Spiteful Loss
        cast Spiteful Loss
        = opp life 4
        = me count Treasure 16
    """)


def test_mana_for_kicked_spells_is_refused() -> None:
    """A multikicked spell is kicked, too, and the engine would refuse it. [CR 702.33c, 702.33d]"""
    refused("{T}: Add {G}{G}. Spend this mana only to cast kicked spells.")
