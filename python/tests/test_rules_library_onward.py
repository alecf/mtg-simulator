"""The last single lines about cards that move, are cast from elsewhere, or are remembered.

What is expected here was written from the texts, the rulings and the rules, not from the definitions.
"""

import pytest
from combat_texts import new
from test_audit_hand1 import Three
from test_rules_library_newer import play

from mtg_sim import types as T

GAMES: dict[str, tuple[str, str]] = {
    "for each life": (
        "Oath of Lim-Dûl",
        """
        start: opp main
        me: Oath of Lim-Dûl; Memnite; Ornithopter
        me lands: none
        me hand: Opt
        opp hand: Shock
        opp cast Shock -> me; yes; Memnite
        = me life 18
        = me hand none
        = me board Oath of Lim-Dûl; Ornithopter
    """,
    ),
    "nothing but the oath": (
        "Oath of Lim-Dûl",
        """
        start: opp main
        me: Oath of Lim-Dûl
        me lands: none
        opp hand: Shock
        opp cast Shock -> me
        = me board Oath of Lim-Dûl
    """,
    ),
    "two others": (
        "Starfleet Communicator",
        """
        me: Hill Giant; Memnite; Ornithopter; Starfleet Communicator (on Hill Giant); Starfleet Communicator (on Memnite); Starfleet Communicator (on Memnite)
        me lands: none
        me library: Forest; Shock
        attack Hill Giant -> yes; Forest
        = me library 31
        = me hand none
    """,
    ),
    "out of their graveyard": (
        "Havengul Lich",
        """
        me: Havengul Lich
        opp graveyard: Prodigal Pyromancer; Shock
        = me cant cast Prodigal Pyromancer
        activate Havengul Lich
        cast Prodigal Pyromancer
        = me board Havengul Lich; Prodigal Pyromancer
        = me untapped 16
        activate Havengul Lich -> opp
        = opp life 19
        to opp main
        = me cant activate Havengul Lich
    """,
    ),
    "in the next combat": (
        "Noctis, Heir Apparent",
        """
        me: Noctis, Heir Apparent
        opp: Hill Giant
        activate Noctis, Heir Apparent
        = me exile Noctis, Heir Apparent
        to my main2
        = opp life 18
        = Noctis, Heir Apparent tapped
    """,
    ),
    "as long as it is on top": (
        "Temporal Aperture",
        """
        me: Temporal Aperture
        me library: none
        activate Temporal Aperture
        play Wastes
        = me library 29
        = me cant play Wastes
    """,
    ),
    "a stolen hand": (
        "Apple of Eden, Isu Relic",
        """
        me: Apple of Eden, Isu Relic
        opp hand: Hill Giant; Island; Shock
        opp library: Memnite; Opt
        activate Apple of Eden, Isu Relic
        = me life 16
        = opp hand none
        cast Hill Giant
        = opp hand Memnite
        play Island
        = opp hand Memnite; Opt
        to end
        = opp hand Memnite; Opt; Shock
        = me board Hill Giant
    """,
    ),
    "a disturb cost": (
        "Unblinking Observer",
        """
        me: 2 Unblinking Observer
        me lands: none
        me hand: Curiosity; Opt
        me graveyard: Baithook Angler
        = me cant cast Curiosity
        = me can cast Opt
        = me can cast Baithook Angler
    """,
    ),
    "exiled as it resolves": (
        "Forger's Foundry",
        """
        me: Forger's Foundry
        me lands: none
        me hand: Opt
        activate Forger's Foundry
        cast Opt -> yes
        = me exile Opt
        = me graveyard none
    """,
    ),
    "a copy of each": (
        "Uldaros Theorix",
        """
        me hand: Uldaros Theorix
        me graveyard: Hill Giant; Divination; Shock; Memnite; Forest
        cast Uldaros Theorix -> Hill Giant; Shock; Hill Giant; Shock; Hill Giant; Shock; opp
        = me board Hill Giant; Uldaros Theorix
        = Hill Giant is token
        = opp life 18
        = me exile Hill Giant; Shock
        = me graveyard Divination; Forest; Memnite
    """,
    ),
    "a card in a graveyard": (
        "Spellweaver Volute",
        """
        me hand: Spellweaver Volute; Divination
        me graveyard: Lightning Bolt
        opp graveyard: Shock; Hill Giant
        cast Spellweaver Volute -> Lightning Bolt
        = me board Spellweaver Volute
        cast Divination -> Lightning Bolt; opp
        = opp life 17
        = me exile Lightning Bolt
        = me board Spellweaver Volute
    """,
    ),
    "no other card": (
        "Spellweaver Volute",
        """
        me hand: Spellweaver Volute; Divination
        me graveyard: Lightning Bolt
        cast Spellweaver Volute
        cast Divination -> Lightning Bolt; opp
        = opp life 17
        = me board none
    """,
    ),
    "an empty hand": (
        "Mindstorm Crown",
        """
        start: opp main
        me: Mindstorm Crown
        to my upkeep
        = me life 20
        = me hand Wastes
    """,
    ),
    "a card in hand": (
        "Mindstorm Crown",
        """
        start: opp main
        me: Mindstorm Crown
        me hand: Shock
        to my upkeep
        = me life 19
        = me hand Shock
    """,
    ),
    "for eight more": (
        "Mavinda, Students' Advocate",
        """
        me: Mavinda, Students' Advocate
        me graveyard: Shock
        = me cant cast Shock
        activate Mavinda, Students' Advocate
        cast Shock -> opp
        = me untapped 11
        = me exile Shock
        = opp life 18
    """,
    ),
    "for a friend": (
        "Mavinda, Students' Advocate",
        """
        me: Mavinda, Students' Advocate
        me graveyard: Giant Growth
        activate Mavinda, Students' Advocate
        cast Giant Growth -> Mavinda, Students' Advocate
        = me untapped 19
        = Mavinda, Students' Advocate 5/6
    """,
    ),
    "any number of counters": (
        "Hierophant Bio-Titan",
        """
        me: Hill Giant (+1/+1 3); Memnite (+1/+1 2)
        me hand: Hierophant Bio-Titan
        cast Hierophant Bio-Titan -> 4
        = me board has Hierophant Bio-Titan
        = me untapped 16
    """,
    ),
}


@pytest.mark.parametrize("title", GAMES)
def test_single_lines(title: str) -> None:
    name, lines = GAMES[title]
    play(lines, name)


class Others(Three):
    """What is chosen for the third player is the first or the last that there is."""

    def cast(self, at: int) -> None:
        game = self.game
        d = game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        first = next(i for i, o in enumerate(d.kind.options) if isinstance(o, T.Cast))
        game.submit(T.Choose(first))
        while (d := game.decision) and (d.reason != "Priority" or game.observe(0).stack):
            if isinstance(d.kind, T.SelectObjects):
                last = at if d.reason == "ChooseObjects" else 0
                game.submit(T.Select((d.kind.candidates[last],)))
            else:
                game.submit(T.Choose(0) if d.reason == "Priority" else game.suggest())


def test_for_each_other_opponent() -> None:
    """Zevlor: the third player gets a copy as well, or a permanent of theirs does."""
    play(
        """
        me: Zevlor, Elturel Exile
        me hand: Shock
        activate Zevlor, Elturel Exile
        cast Shock -> opp
        = opp life 18
        """,
        "Zevlor, Elturel Exile",
    )
    drain = new("Test Drain", "Target opponent loses 3 life.", "Sorcery", mana_cost="{R}")
    text = "Destroy target creature an opponent controls."
    strike = new("Test Strike", text, "Sorcery", mana_cost="{R}")
    boards = (["Zevlor, Elturel Exile"], ["Hill Giant"], ["Memnite"])
    for hand, at, lives, theirs in (
        (drain, 0, [20, 17, 17], ["Memnite"]),
        # A permanent isn't a legal target for it, so that no copy is created. [CR 707.10e]
        (drain, -1, [20, 17, 20], ["Memnite"]),
        (strike, -1, [20, 20, 20], []),
    ):
        t = Others(*boards, hand=[hand])
        t.do(T.Activate)
        t.cast(at)
        assert (t.life(), t.names(2)) == (lives, theirs)
        assert t.names(1) == ([] if hand == strike else ["Hill Giant"])
