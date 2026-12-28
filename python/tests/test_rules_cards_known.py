"""Tokens that know a card exiled for them, or have its abilities, and a type chosen as a cost. What
is expected was written from the cards' text and the rules."""

import pytest

from mtg_playtest import script

PLAYS = """\
// A copy of what died, and the card comes back to the graveyard with it.
- Hofri Ghostforge
  me: Hofri Ghostforge; Hill Giant
  me hand: 2 Murder
  cast Murder -> Hill Giant
  = me exile Hill Giant
  = Hill Giant 4/4
  = Hill Giant has trample
  = Hill Giant is Giant
  cast Murder -> Hill Giant
  = me exile none
  = me graveyard 2 Murder; Hill Giant
- Hofri Ghostforge, not itself, nor a creature of others
  me: Hofri Ghostforge
  me hand: 2 Murder
  opp: Hill Giant
  cast Murder -> Hill Giant
  = opp graveyard Hill Giant
  cast Murder -> Hofri Ghostforge
  = me graveyard 2 Murder; Hofri Ghostforge
- Timothar, Baron of Bats
  me: Timothar, Baron of Bats; Child of Night
  me hand: Murder
  cast Murder -> Child of Night -> yes
  = me exile Child of Night
  = Bat 1/1
  next turn
  next turn
  attack Bat
  = Child of Night tapped
  = me exile none
  = no Bat
  = opp life 19
- Timothar, Baron of Bats, not paid for
  me: Timothar, Baron of Bats; Child of Night
  me hand: Murder
  cast Murder -> Child of Night -> no
  = me graveyard Murder; Child of Night
  = no Bat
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
  cast Invoke Justice -> Grizzly Bears; me -> Hill Giant; Grizzly Bears -> 3; 1
  = Hill Giant +1/+1 3
  = Grizzly Bears +1/+1 1
- Celestial Reunion
  me: Llanowar Elves; Elvish Mystic
  me hand: Celestial Reunion
  me library: Elvish Archdruid
  cast Celestial Reunion x=3 -> yes; Llanowar Elves; Elvish Mystic; Elf; Elvish Archdruid
  = Elvish Archdruid 2/2
- Celestial Reunion, another type
  me: Llanowar Elves; Elvish Mystic
  me hand: Celestial Reunion
  me library: Hill Giant
  cast Celestial Reunion x=4 -> yes; Llanowar Elves; Elvish Mystic; Elf; Hill Giant
  = me hand Hill Giant
- Celestial Reunion, not paid
  me: Llanowar Elves; Elvish Mystic
  me hand: Celestial Reunion
  me library: Elvish Archdruid
  cast Celestial Reunion x=3 -> no; Elvish Archdruid
  = me hand Elvish Archdruid
"""
TESTS = script.tests_in(PLAYS)


@pytest.mark.parametrize("test", TESTS, ids=[t.name for t in TESTS])
def test_play(test: script.Test) -> None:
    assert script.run(test) is None
