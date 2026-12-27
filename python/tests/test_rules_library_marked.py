"""Cards in exile with counters on them, and suspended ones.

What is expected here was written from the text and the rules, not from the definitions.
"""

from combat_texts import new, refused

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


CROAK = (
    "Whenever a permanent card is put into your graveyard from your library, exile it with a croak "
    "counter on it.\nYou may play lands and cast spells from among cards you own in exile with croak "
    "counters on them.\n{T}: Mill a card."
)


def test_played_from_exile() -> None:
    """[CR 122.1] Only those with the counter."""
    name = new("Test Frog", CROAK)
    play(f"""
      me: {name}
      me exile: Runeclaw Bear
      me library: Memnite
      activate {name}
      = me exile Memnite; Runeclaw Bear
      = me cant cast Runeclaw Bear
      cast Memnite
      = me board has Memnite
    """)
    # An instant card stays in the graveyard.
    play(f"""
      me: {name}
      me library: Shock
      activate {name}
      = me graveyard Shock
      = me cant cast Shock
    """)


def test_from_their_graveyard() -> None:
    name = new(
        "Test Burglar",
        "Whenever an opponent discards a card, exile it from their graveyard with a stash counter on "
        "it.\n{T}: Each opponent discards a card.\n{G}: You gain 2 life for each card your opponents "
        "own in exile with a stash counter on it.",
    )
    play(f"""
      me: {name}
      opp hand: Shock
      opp exile: Memnite
      activate {name}
      = opp exile Memnite; Shock
      activate {name}
      = me life 22
    """)


def test_exiled_as_it_resolves() -> None:
    """[CR 608.2n] Not if it is countered, and not from elsewhere."""
    name = new(
        "Test Daydreamer",
        "Whenever you cast an instant or sorcery spell from your hand, exile that card with a dream "
        "counter on it instead of putting it into your graveyard as it resolves.\nWhenever ~ attacks, "
        "you may cast a spell from among cards you own in exile with dream counters on them without "
        "paying its mana cost.",
    )
    play(f"""
      me: {name}
      me hand: Shock
      cast Shock -> opp
      = me exile Shock
      = me graveyard none
      attack {name} -> Shock; opp
      = opp life 14
      = me graveyard Shock
      = me exile none
    """)
    play(f"""
      me: {name}
      me hand: Shock
      opp hand: Counterspell
      cast Shock -> opp ...
      opp cast Counterspell -> Shock
      = me graveyard Shock
      = me exile none
      = opp life 20
    """)


def test_exiled_instead_of_dying() -> None:
    """[CR 614.1a]"""
    name = new(
        "Test Ice",
        "If a nontoken creature an opponent controls would die, exile that card with an ice counter "
        "on it instead.\n{T}: You gain 1 life for each creature card in exile with an ice counter on "
        "it.",
    )
    play(f"""
      me: {name}; Hill Giant
      me hand: Murder; Murder
      opp: Runeclaw Bear
      cast Murder -> Runeclaw Bear
      = opp exile Runeclaw Bear
      = opp graveyard none
      cast Murder -> Hill Giant
      = me graveyard Hill Giant; Murder; Murder
      activate {name}
      = me life 21
    """)


def test_its_controller_may() -> None:
    name = new(
        "Test Sentinel",
        "{1}{W}: Choose another target creature. Its controller may exile it with an aegis counter on "
        "it.\n{2}{W}, {T}: Return all exiled cards with aegis counters on them to the battlefield "
        "under their owners' control.",
    )
    play(f"""
      me: {name}
      me lands: 9 Plains
      opp: Hill Giant
      opp exile: Memnite
      activate {name} -> Hill Giant; no
      = opp board has Hill Giant
      activate {name} -> Hill Giant; yes
      = opp exile Hill Giant; Memnite
      activate {name}
      = opp board has Hill Giant
      = opp exile Memnite
    """)


def test_countered_and_suspended() -> None:
    """[CR 701.6a, 702.62a] It is cast again after three of its owner's upkeeps."""
    name = new(
        "Test Delay",
        "Counter target spell. If the spell is countered this way, exile it with three time counters "
        "on it instead of putting it into its owner's graveyard. If it doesn't have suspend, it gains "
        "suspend.",
        "Instant",
    )
    play(f"""
      start: opp main
      me hand: {name}
      opp hand: Memnite
      opp cast Memnite ...
      cast {name} -> Memnite
      = opp exile Memnite
      to my main
      to opp main
      to my main
      to opp main
      = opp exile Memnite
      to my main
      to opp main -> Memnite
      = opp board has Memnite
    """)


def test_what_is_not_clear() -> None:
    # Whose mana it is for can't be told from the card alone, once it is a spell.
    refused(
        "You may play cards you don't own with stash counters on them from exile, and mana of any "
        "type can be spent to cast those spells."
    )
    refused(
        "Exile target creature with a hit counter on it until ~ leaves the battlefield.", "Aura"
    )
