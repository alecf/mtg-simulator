"""A few cards that say something common in their own words: what is done for each flip that was won, more of
the tokens of another result, and a spell that is taken after a flip.
"""

import re

from ..parse import NUM, Refused, Text, more, number, rule


@rule(
    r"for each flip you won, create a token that's a copy of that creature((?:\. Those tokens .+)?)"
)
def copies_for_flips(t: Text, m: re.Match[str]) -> list[str]:
    """As many tokens as flips were won, all at once, and what is said of them."""
    found = t.effects(f"Create two tokens that are copies of that creature{m[1].rstrip('.')}.")
    if not found[0].startswith("Create(count: N(2), "):
        raise Refused(m[0])
    return [found[0].replace("N(2)", 'Stored("flip")', 1), *found[1:]]


@rule(rf"create ({NUM}) of those tokens")
def more_of_those(t: Text, m: re.Match[str]) -> list[str]:
    """In a table of results: those that another result creates one of."""
    made = re.findall(r"\| Create an? ([^.|\n]*? creature) token\.$", t.cards.about, re.M)
    if len(made) != 1 or t.cards.about.count(" of those tokens") != t.cards.about.count(" | ") - 1:
        raise Refused(m[0])
    if number(m[1]) == "X":
        raise Refused(m[0])
    return t.clause(f"create {m[1]} {made[0]} tokens")


@more("each", r"opponent who has more cards in (?:their )?hand than you")
def with_more_cards(t: Text, m: re.Match[str]) -> str:
    return "Count(All([Opponent, HasCards(Hand, Gt, HandSize(You))]))"


@rule(r"gain control of that spell and you may choose new targets for it")
def takes_that_spell(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 115.7d]"""
    if len(t.targets) != 1 or "In(Stack), Spell" not in t.targets[0]:
        raise Refused(m[0])
    return [
        "Lasting(what: Target(0), does: [Control(You)], until: Forever)",
        "ChangeTargets(what: Target(0), how: New)",
    ]
