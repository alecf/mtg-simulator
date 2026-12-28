"""Tokens that know a card exiled for them, or have its abilities, and a type chosen as a cost. What
is expected was written from the cards' text and the rules."""

import pytest

from mtg_playtest import script

PLAYS = """\
- Timothar, Baron of Bats
  me: Timothar, Baron of Bats; Child of Night
  me hand: Murder
  cast Murder -> Child of Night; yes
  = me exile Child of Night
  = Bat 1/1
  to my main
  attack Bat
  = Child of Night tapped
  = me exile none
  = me board lacks Bat
  = opp life 19
- Timothar, Baron of Bats, not paid for
  me: Timothar, Baron of Bats; Child of Night
  me hand: Murder
  cast Murder -> Child of Night; no
  = me graveyard Murder; Child of Night
  = me board lacks Bat
// It has the ability of the Eye that triggers as it enters, and what the other two do later.
- The Book of Vile Darkness
  me: The Book of Vile Darkness; Eye of Vecna; Hand of Vecna
  activate The Book of Vile Darkness
  = Vecna 8/8
  = Vecna has indestructible
  = me exile The Book of Vile Darkness; Eye of Vecna; Hand of Vecna
  = me life 18
  = me hand Wastes
- Invoke Justice
  me hand: Invoke Justice
  me graveyard: Grizzly Bears
  me: Hill Giant
  opp: Serra Angel
  cast Invoke Justice -> Grizzly Bears; me; Hill Giant; Grizzly Bears; 3 to Hill Giant
  = Hill Giant +1/+1 3
  = Grizzly Bears +1/+1 1
- Celestial Reunion
  me: Llanowar Elves; Elvish Mystic
  me hand: Celestial Reunion
  me library: Elvish Archdruid
  cast Celestial Reunion -> kicked; 3; Elf; Elvish Archdruid
  = Elvish Archdruid 2/2
- Celestial Reunion, another type
  me: Llanowar Elves; Elvish Mystic
  me hand: Celestial Reunion
  me library: Hill Giant
  cast Celestial Reunion -> kicked; 4; Elf; Hill Giant
  = me hand Hill Giant
- Celestial Reunion, not paid
  me: Llanowar Elves; Elvish Mystic
  me hand: Celestial Reunion
  me library: Elvish Archdruid
  cast Celestial Reunion -> 3; Elvish Archdruid
  = me hand Elvish Archdruid
// The spell comes back with its target, for its controller, and without being cast.
- Ertai's Meddling
  me hand: Ertai's Meddling
  me: Grizzly Bears; Hill Giant
  start: opp main
  opp hand: Murder
  opp cast Murder -> Hill Giant ...
  cast Ertai's Meddling -> 1; Murder
  = opp exile Murder
  = me board has Hill Giant
  to opp upkeep
  = me graveyard Ertai's Meddling; Hill Giant
  = opp graveyard Murder
- Ertai's Meddling, a creature after two of its controller's upkeeps
  me hand: Ertai's Meddling
  start: opp main
  opp hand: Hill Giant
  opp cast Hill Giant ...
  cast Ertai's Meddling -> 2; Hill Giant
  to opp upkeep
  = opp exile Hill Giant
  = opp board none
  to opp upkeep
  = Hill Giant 3/3
  = opp exile none
// Chosen as it enters attached, and again for each creature. The same creature isn't asked about twice.
- Paleontologist's Pick-Axe
  me: Paleontologist's Pick-Axe; Grizzly Bears; Ornithopter
  me graveyard: Serra Angel; Hill Giant; Murder
  me hand: Naturalize; Memnite
  activate Paleontologist's Pick-Axe #2 -> Serra Angel; Hill Giant; Ornithopter; Serra Angel
  = me exile Serra Angel; Hill Giant; Ornithopter
  = me board Dinosaur Headdress; Serra Angel
  = Serra Angel 4/4
  = Serra Angel has flying
  cast Memnite
  activate Dinosaur Headdress -> Memnite; Hill Giant
  = me board Dinosaur Headdress; Hill Giant; Grizzly Bears
  = Hill Giant 3/3
  cast Naturalize -> Dinosaur Headdress
  = me board Grizzly Bears; Memnite
  = me exile Serra Angel; Hill Giant; Ornithopter
"""
TESTS = script.tests_in(PLAYS)


@pytest.mark.parametrize("test", TESTS, ids=[t.title for t in TESTS])
def test_play(test: script.Test) -> None:
    assert script.run(test) is None
