"""A sixth part of what single cards say, played.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import pytest
from test_rules_lines_combat_and_counters import play

from mtg_cards import Parser

#: Type, mana cost, power and toughness or loyalty, and text.
CARDS = {
    "Admiral Beckett Brass": (
        "Legendary Creature — Human Pirate",
        "{1}{U}{B}{R}",
        "3/3",
        "Other Pirates you control get +1/+1.\n"
        "At the beginning of your end step, gain control of target nonland permanent controlled "
        "by a player who was dealt combat damage by three or more Pirates this turn.",
    ),
    "Embiggen": (
        "Instant",
        "{G}",
        "",
        "Until end of turn, target non-Brushwagg creature gets +1/+1 for each supertype, card "
        "type, and subtype it has.",
    ),
    "Prophecy": (
        "Sorcery",
        "{W}",
        "",
        "Reveal the top card of target opponent's library. If it's a land, you gain 1 life. Then "
        "that player shuffles.\n"
        "Draw a card at the beginning of the next turn's upkeep.",
    ),
    "Thromok the Insatiable": (
        "Legendary Creature — Hellion",
        "{3}{R}{G}",
        "0/0",
        "Devour X, where X is the number of creatures devoured this way (As this creature "
        "enters, you may sacrifice any number of creatures. It enters with X +1/+1 counters on "
        "it for each of those creatures.)",
    ),
    "Vazi, Keen Negotiator": (
        "Legendary Creature — Human Advisor",
        "{2}{B}{R}{G}",
        "3/3",
        "Haste\n"
        "{T}: Target opponent creates X Treasure tokens, where X is the number of Treasure "
        "tokens you created this turn.\n"
        "Whenever an opponent casts a spell or activates an ability, if mana from a Treasure was "
        "spent to cast it or activate it, put a +1/+1 counter on target creature, then draw a "
        "card.",
    ),
}

GAMES = {
    "Admiral Beckett Brass takes from who was hit by three": """
        me: Admiral Beckett Brass; Daring Saboteur; Dire Fleet Captain
        opp: Craw Wurm; Forest
        attack Admiral Beckett Brass; Daring Saboteur; Dire Fleet Captain -> no
        to end
        = opp board none
    """,
    "Admiral Beckett Brass after two Pirates and another": """
        me: Admiral Beckett Brass; Daring Saboteur; Hill Giant
        opp: Craw Wurm
        attack Admiral Beckett Brass; Daring Saboteur; Hill Giant -> no
        to end
        = opp board Craw Wurm
    """,
    "Embiggen for Creature, Giant": """
        me: Hill Giant
        me hand: Embiggen
        cast Embiggen -> Hill Giant
        = Hill Giant 5/5
        to opp main
        = Hill Giant 3/3
    """,
    "Embiggen for Legendary, Artifact, Creature, Dragon, Construct": """
        me: Traxos, Scourge of Kroog
        me hand: Embiggen
        cast Embiggen -> Traxos, Scourge of Kroog
        = Traxos, Scourge of Kroog 12/12
    """,
    "Embiggen for Snow, Artifact, Creature, Phyrexian, Juggernaut": """
        me: Phyrexian Snowcrusher
        me hand: Embiggen
        cast Embiggen -> Phyrexian Snowcrusher
        = Phyrexian Snowcrusher 11/10
    """,
    "Embiggen for Land, Creature, Forest, Dryad": """
        me: Dryad Arbor
        me hand: Embiggen
        cast Embiggen -> Dryad Arbor
        = Dryad Arbor 5/5
    """,
    "Embiggen for Artifact, Creature, Vehicle": """
        me: Smuggler's Copter; Hill Giant
        me hand: Embiggen
        activate Smuggler's Copter -> Hill Giant
        cast Embiggen -> Smuggler's Copter
        = Smuggler's Copter 6/6
    """,
    "Prophecy finds a land": """
        me hand: Prophecy
        opp library: Forest
        cast Prophecy
        = me life 21
        = me hand none
        to opp main
        = me hand Wastes
    """,
    "Prophecy finds no land": """
        me hand: Prophecy
        opp library: Shock
        cast Prophecy
        = me life 20
        = me unseen Shock
    """,
    "Thromok the Insatiable eats three": """
        me: Memnite; Hill Giant; Goblin Piker; Ornithopter
        me hand: Thromok the Insatiable
        cast Thromok the Insatiable -> Memnite; Hill Giant; Goblin Piker
        = Thromok the Insatiable 9/9
        = me board Ornithopter; Thromok the Insatiable
    """,
    "Vazi, Keen Negotiator gives as many as you made": """
        me: Vazi, Keen Negotiator
        me hand: 2 Strike It Rich
        cast Strike It Rich
        cast Strike It Rich
        activate Vazi, Keen Negotiator
        = opp count Treasure 2
        = me count Treasure 2
    """,
    "Vazi, Keen Negotiator when a Treasure pays": """
        me: Vazi, Keen Negotiator
        opp hand: Strike It Rich; Shock
        opp lands: Mountain
        start: opp main
        opp cast Strike It Rich
        = Vazi, Keen Negotiator 3/3
        opp activate Treasure -> R
        opp cast Shock -> me
        = me life 18
        = opp count Treasure 0
        = Vazi, Keen Negotiator 4/4
        = me hand Wastes
    """,
    "Vazi, Keen Negotiator when lands pay": """
        me: Vazi, Keen Negotiator
        opp hand: Shock
        start: opp main
        opp cast Shock -> me
        = me life 18
        = Vazi, Keen Negotiator 3/3
        = me hand none
    """,
}

KINDS = [
    "Advisor",
    "Aura",
    "Brushwagg",
    "Forest",
    "Hellion",
    "Human",
    "Island",
    "Mountain",
    "Pirate",
    "Plains",
    "Swamp",
    "Treasure",
]

PARSER = Parser(KINDS)


@pytest.mark.parametrize("title", GAMES)
def test_games(title: str) -> None:
    play(title, GAMES[title], CARDS, PARSER)
