"""Cards that were defined twice, by hand and from their text, and differently: what the Oracle text,
the rulings, and the rules say where the two did."""

import functools
import json
import re

import pytest
from several_players import Several, side
from test_rules_choices import all_printed, meaning, new

import mtg_sim
from mtg_playtest import script
from mtg_sim import _native


def plays(text: str) -> None:
    """Each `- title` with its lines, in the language of the tests of cards. `[Name]` is that card as
    its text is read now, whatever the library has."""
    text = re.sub(r"\[([^]]+)\]", lambda m: as_read(m[1]), text)
    tests = script.tests_in(text)
    assert tests
    for test in tests:
        assert script.run(test) is None, test.title


@functools.cache
def as_read(name: str) -> str:
    """Under another name, as nothing can be defined twice."""
    cards, parser = all_printed()
    ron = parser.card(cards[name]).replace(json.dumps(name), json.dumps(f"Tested {name}"))
    _native.add_cards(f"[{ron}]")
    return f"Tested {name}"


# ---- Spells you cast have .. ----


@pytest.mark.parametrize(
    "word", ["cascade", "storm", "demonstrate", "conspire", "casualty 1", "ripple 4"]
)
def test_what_spells_have_as_they_are_cast(word: str) -> None:
    """[CR 611.3a, 601.2i]"""
    ron = meaning(f"Instant and sorcery spells you cast have {word}.")
    assert "Static(what: [In(Stack), Spell, " in ron and "AsCast" not in ron


def test_what_gives_it_pays_for_the_spell() -> None:
    """It is gone as the spell becomes cast, so the spell has nothing that could trigger.
    [CR 611.3a, 601.2i, 702.153a, 702.78a]"""
    new("Test Painter", "The first instant or sorcery spell you cast each turn has casualty 2.")
    plays("""
- another creature is sacrificed
me: Test Painter; Hill Giant
me hand: Shock; Shock
cast Shock -> Optional cost 3; opp; Hill Giant; opp
= opp life 16
- the giver itself is
me: Test Painter
me hand: Shock; Shock
cast Shock -> Optional cost 3; opp
= opp life 18
= me board none
- the second spell has none
me: Test Painter; Hill Giant; Hill Giant
me hand: Shock; Shock
cast Shock -> opp
cast Shock -> opp
= opp life 16
= me count Hill Giant 2
""")


def test_the_first_spell_of_a_turn_has_cascade() -> None:
    """[CR 611.3a, 702.85a]"""
    new("Test Nexus", "The first spell you cast each turn has cascade.", "Enchantment")
    plays("""
- the first and the second
me: Test Nexus
me hand: Shock; Shock
me library: Wastes; Ornithopter; Wastes; Memnite
cast Shock -> opp; Ornithopter
= me board has Ornithopter
cast Shock -> opp
= me board lacks Memnite
""")


def test_replicate_for_the_mana_cost() -> None:
    """[CR 107.3a, 702.56a]"""
    plays("""
- instants
me: [Djinn Illuminatus]
me hand: Shock
cast Shock -> Optional cost 3; Optional cost 3; Done; opp; opp; opp
= opp life 14
- the same X for both
me: [Djinn Illuminatus]
me hand: Blaze
cast Blaze -> Optional cost 3; Done; 2; opp; opp
= opp life 16
- a Sliver becomes tokens, and what is none has no replicate
me: [Hatchery Sliver]
me hand: Metallic Sliver; Memnite
cast Memnite
cast Metallic Sliver -> Optional cost 2; Optional cost 2; Done
= me count Metallic Sliver 3
- a Saga
me: [Ian Chesterton]
me hand: History of Benalia
cast History of Benalia -> Optional cost 8
= me count History of Benalia 2
""")


# ---- As it enters ----


def test_it_has_that_as_it_enters() -> None:
    """[CR 611.2e]"""
    text = "{T}: Return target creature card from your graveyard to the battlefield. It has base power and toughness 4/4."  # fmt: skip
    assert "to: Battlefield, being: [" in meaning(text)
    new("Test Raiser", text)
    new(
        "Test Greeter", "Whenever another creature with power 4 or greater enters, you gain 3 life."
    )
    plays("""
- it enters as a 4/4
me: Test Raiser; Test Greeter
me graveyard: Ornithopter
activate Test Raiser -> Ornithopter
= Ornithopter 4/4
= me life 23
""")


def test_an_enduring_glimmer_enters_as_an_enchantment() -> None:
    """[CR 205.1a, 611.2e]"""
    plays("""
- no creature enters
me: [Enduring Innocence]; Soul Warden
opp hand: Murder
opp cast Murder -> [Enduring Innocence]
= me board has [Enduring Innocence]
= me life 20
""")


# ---- Single cards ----


def test_a_card_that_may_be_revealed_or_not() -> None:
    """Sorin takes life only for a card that was put into the hand."""
    plays("""
- taken
me: [Sorin the Mirthless]
me library: Hill Giant
activate [Sorin the Mirthless] #1 -> yes
= me hand Hill Giant
= me life 16
- left there
me: [Sorin the Mirthless]
me library: Hill Giant
activate [Sorin the Mirthless] #1 -> no
= me hand none
= me life 20
""")


def test_lands_among_what_costs_life_to_cast() -> None:
    """Only a spell costs that life, and a land is played as it is. [CR 305.1, 118.9]"""
    plays("""
- Nashi
me: [Nashi, Moon Sage's Scion]
opp library: Mishra's Factory
me library: Forest
attack [Nashi, Moon Sage's Scion]
play Mishra's Factory
= me board has Mishra's Factory
= me cant play Forest
= me life 20
- Nashi plays only one of them
me: [Nashi, Moon Sage's Scion]
opp library: Memnite
me library: Forest
attack [Nashi, Moon Sage's Scion]
play Forest
= me cant cast Memnite
- Valgavoth
me: [Valgavoth, Terror Eater]
me hand: Stone Rain
opp: Mishra's Factory
cast Stone Rain -> Mishra's Factory
play Mishra's Factory
= me board has Mishra's Factory
= me life 20
""")


def test_one_of_those_cards_may_be_a_land() -> None:
    """Whichever of them is played, it was the one."""
    plays("""
- a land first
me: [Unlucky Witness]
me hand: Shock
me library: Forest; Memnite
cast Shock -> [Unlucky Witness]
play Forest
= me cant cast Memnite
- a spell first
me: [Unlucky Witness]
me hand: Shock
me library: Forest; Memnite
cast Shock -> [Unlucky Witness]
cast Memnite
= me cant play Forest
- for nothing
me: [Fire Lord Ozai]
opp library: Forest
activate [Fire Lord Ozai] #1
play Forest
= me board has Forest
- from outside the game
me hand: [Wish]
me outside: Forest; Memnite
cast [Wish]
play Forest
= me cant cast Memnite
""")


def test_a_mentor_that_is_given() -> None:
    """The counter is for the creature that was mentored. [CR 702.134c]"""
    plays("""
- a shield for the smaller one
me: Hill Giant; Ornithopter; [Aegis of the Legion] (on Hill Giant)
attack Hill Giant; Ornithopter -> Ornithopter
= Ornithopter +1/+1 1
= Ornithopter shield 1
= Hill Giant shield 0
""")


def test_who_crewed_it_may_be_gone() -> None:
    """[CR 702.122c]"""
    plays("""
- one of the two is gone before it resolves
me: [Mighty Servant of Leuk-o]; Hill Giant; Memnite
me hand: Shock
me library: Island; Island; Island
activate [Mighty Servant of Leuk-o] -> Hill Giant; Memnite ...
cast Shock -> Memnite
resolve
attack [Mighty Servant of Leuk-o]
= me hand 2 Island
""")


def test_battlesphere_attacks_a_battle() -> None:
    """It deals damage to a player or a planeswalker, not to a battle."""
    plays("""
- a player
me: [Myr Battlesphere]; Myr Sire
attack [Myr Battlesphere] -> Myr Sire
= opp life 14
- a planeswalker
me: [Myr Battlesphere]; Myr Sire
opp: Karn Liberated
attack [Myr Battlesphere] at Karn Liberated -> Myr Sire
= opp graveyard Karn Liberated
- a battle
me: [Myr Battlesphere]; Myr Sire; Invasion of Zendikar (defense 9)
attack [Myr Battlesphere] at Invasion of Zendikar -> Myr Sire
= Invasion of Zendikar defense 4
""")


def test_a_copy_of_what_is_no_copy_any_more() -> None:
    """Shards copy the creature as it was on the battlefield, with what it had copied.
    [CR 707.2, 707.3, 608.2h]"""
    plays("""
- a clone of a giant
me hand: [Niko, Light of Hope]; Clone
opp: Hill Giant
cast [Niko, Light of Hope]
cast Clone -> Hill Giant
to my main
activate [Niko, Light of Hope] -> Hill Giant
= me count Hill Giant 2
= me exile Clone
""")


def test_a_creature_that_convoked_and_left() -> None:
    """It connives all the same. [CR 702.51c, 701.50b]"""
    plays("""
- shot in response
me: Memnite
me lands: 3 Swamp
me hand: [Lethal Scheme]; Forest
me library: Island; Hill Giant
opp: Hill Giant
opp hand: Shock
cast [Lethal Scheme] -> Hill Giant ...
opp cast Shock -> Memnite
resolve
= me hand Island
= me graveyard [Lethal Scheme]; Memnite; Forest
""")


def test_greater_than_it_was_there() -> None:
    """The exiled creature was a copy, with the mana value of what it copied. [CR 608.2h]"""
    plays("""
- a clone of a wurm
me: [Lukka, Coppercoat Outcast] (loyalty 5)
me hand: Clone
me library: Craw Wurm; Myr Battlesphere
opp: Craw Wurm
cast Clone -> Craw Wurm
activate [Lukka, Coppercoat Outcast] #2 -> Craw Wurm
= me board has Myr Battlesphere
= me board lacks Craw Wurm
""")


def test_an_insect_everywhere_but_there() -> None:
    """[CR 113.6c]"""
    plays("""
- a creature spell
me hand: Essence Scatter
opp hand: [Grist, the Hunger Tide]
start: opp main
opp cast [Grist, the Hunger Tide] ...
= me can cast Essence Scatter
- an Insect card in a library
me: [Grist, the Hunger Tide]
me library: [Grist, the Hunger Tide]; Shock; Shock
activate [Grist, the Hunger Tide] #1
= me count Insect 2
""")


def test_a_role_for_each_is_created_at_once() -> None:
    """[CR 303.4i]"""
    each = "For each creature your opponents control, create a Cursed Role token attached to that creature."  # fmt: skip
    ron = meaning(each, "Sorcery")
    assert (
        "attached: All([Type(Creature), ControlledBy(Opponents)])" in ron and "ForEach" not in ron
    )
    plays("""
- one or two targets
me: Memnite; Ornithopter
me hand: [Become Brutes]
cast [Become Brutes] -> Memnite; Ornithopter
= Memnite 2/2
= Ornithopter 1/3
- one target
me: Memnite; Ornithopter
me hand: [Become Brutes]
cast [Become Brutes] -> Memnite
= Memnite 2/2
= Ornithopter 0/2
- Rats
me: Typhoid Rats
me hand: [Twisted Sewer-Witch]
cast [Twisted Sewer-Witch]
= me count Wicked 2
- copies of an Aura
me: [Three Dog, Galaxy News DJ]; Memnite; Ornithopter; Holy Strength (on [Three Dog, Galaxy News DJ])
attack [Three Dog, Galaxy News DJ]; Memnite; Ornithopter
= me count Holy Strength 2
= Memnite 2/3
= Ornithopter 1/4
""")


def test_each_attacking_opponent_by_themselves() -> None:
    """Several players can attack together, and it triggers for each of them. [CR 805.10]"""
    cards, parser = all_printed()
    assert "together: true, by_controller: true" in parser.card(cards["Coveted Jewel"])


# ---- Cards that were wrong as they were written by hand ----


def test_damage_dealt_together_is_one_event() -> None:
    """[CR 120.4, 603.2c]"""
    plays("""
- Exalted Angel deals damage once
me: Exalted Angel; Ajani's Pridemate
opp: Serra Angel; Wind Drake
attack Exalted Angel | Serra Angel blocks Exalted Angel; Wind Drake blocks Exalted Angel -> 2 to Serra Angel
= me life 24
= Ajani's Pridemate +1/+1 1
- El-Hajjâj
me: El-Hajjâj (+1/+1 3); Ajani's Pridemate
opp: Memnite; Ornithopter
attack El-Hajjâj | Memnite blocks El-Hajjâj; Ornithopter blocks El-Hajjâj -> 2 to Memnite
= me life 24
= Ajani's Pridemate +1/+1 1
- Spirit Loop
me: Craw Wurm; Spirit Loop (on Craw Wurm); Ajani's Pridemate
opp: Memnite; Ornithopter
attack Craw Wurm | Memnite blocks Craw Wurm; Ornithopter blocks Craw Wurm -> 3 to Memnite
= me life 26
= Ajani's Pridemate +1/+1 1
""")


def test_damage_that_becomes_counters() -> None:
    """[CR 615.13]: all of it is prevented by one effect, so there is one event with counters."""
    plays("""
- Phytohydra: two blockers
me: Phytohydra; Hardened Scales
opp: Memnite; Goblin Piker
attack Phytohydra | Memnite blocks Phytohydra; Goblin Piker blocks Phytohydra
= Phytohydra +1/+1 4
- Stormwild Capridor
me: Hill Giant; Memnite
me hand: Coordinated Clobbering
opp: Stormwild Capridor; Hardened Scales
cast Coordinated Clobbering -> Hill Giant; Memnite; Stormwild Capridor
= Stormwild Capridor +1/+1 5
""")


def test_the_same_permanent_as_both_targets() -> None:
    """A planeswalker that is a creature is dealt both. [CR 115.3, 601.2c]"""
    plays("""
- Volcanic Offering: two of them
me hand: Volcanic Offering
opp: Craw Wurm; Colossal Dreadmaw; Mishra's Factory; Evolving Wilds
cast Volcanic Offering -> Mishra's Factory; Evolving Wilds; Craw Wurm; Colossal Dreadmaw
= opp board none
- both at once
me hand: Volcanic Offering
opp: Ripjaw Raptor; Mishra's Factory; Evolving Wilds
cast Volcanic Offering -> Mishra's Factory; Evolving Wilds; Ripjaw Raptor; Ripjaw Raptor
= opp hand Wastes
- 14 to a 9/14
me hand: Volcanic Offering
opp: Autochthon Wurm; Mishra's Factory; Evolving Wilds
cast Volcanic Offering -> Mishra's Factory; Evolving Wilds; Autochthon Wurm; Autochthon Wurm
= opp graveyard has Autochthon Wurm
- 14 to a 9/14, as it is read
me hand: [Volcanic Offering]
opp: Autochthon Wurm; Mishra's Factory; Evolving Wilds
cast [Volcanic Offering] -> Mishra's Factory; Evolving Wilds; Autochthon Wurm; Autochthon Wurm
= opp graveyard has Autochthon Wurm
- Huntmaster of the Fells
start: opp end
me: Huntmaster of the Fells; March of the Machines
opp: The Aetherspark (loyalty 8)
to my main -> The Aetherspark; The Aetherspark
= opp graveyard The Aetherspark
""")


def test_a_power_that_is_remembered() -> None:
    """[CR 608.2h]"""
    plays("""
- Terror of the Peaks: the creature grew, and is gone
me: Terror of the Peaks
me hand: Dryad Arbor; Giant Growth
opp hand: Murder
play Dryad Arbor -> opp ...
opp cast Murder -> Dryad Arbor ...
cast Giant Growth -> Dryad Arbor
= me graveyard has Dryad Arbor
= opp life 16
""")


def test_a_whole_hand_without_cards() -> None:
    """You can choose to discard an empty hand, and draw. [CR 609.3]"""
    text = "You may discard your hand. If you do, draw three cards."
    assert "count: HandSize(You)" in meaning(text, "Sorcery")
    plays("""
- Phyrexian Dragon Engine: an empty hand
me graveyard: Phyrexian Dragon Engine
activate Phyrexian Dragon Engine
= me hand 3 Wastes
- Phyrexian Dragon Engine: some cards
me hand: Shock
me graveyard: Phyrexian Dragon Engine
activate Phyrexian Dragon Engine
= me hand 3 Wastes
= me graveyard Shock
- Clive
me hand: [Clive, Ifrit's Dominant]
cast [Clive, Ifrit's Dominant]
= me hand 2 Wastes
- Clive, and cards
me hand: [Clive, Ifrit's Dominant]; Shock
cast [Clive, Ifrit's Dominant] -> yes
= me hand 2 Wastes
= me graveyard Shock
- Knollspine Dragon
me hand: [Knollspine Dragon]; Shock
cast Shock -> opp
cast [Knollspine Dragon]
= me hand 2 Wastes
- Amber Gristle O'Maul
me: [Amber Gristle O'Maul]
attack [Amber Gristle O'Maul]
= me hand Wastes
- Oath of Scholars
start: opp end
me: [Oath of Scholars]
opp hand: 2 Island
to my draw
= me hand 4 Wastes
""")


def test_what_was_done_and_to_what() -> None:
    plays("""
- Glaring Spotlight: those that come later
me: Glaring Spotlight
me hand: Raging Goblin
opp: Hill Giant
activate Glaring Spotlight
cast Raging Goblin
= Raging Goblin lacks hexproof
attack Raging Goblin | Hill Giant cant block Raging Goblin
= opp life 19
- Momentum Breaker: who can't be made to sacrifice
me hand: Momentum Breaker
opp: Sigarda, Host of Herons
opp hand: Shock
cast Momentum Breaker
= opp hand none
= opp board Sigarda, Host of Herons
- Ghostly Dancers: only one thing to choose
me hand: Ghostly Dancers
me graveyard: Curiosity
cast Ghostly Dancers
= me hand Curiosity
- Ghostly Dancers: a door and no card
me hand: Ghostly Dancers; Bottomless Pool
cast Bottomless Pool
cast Ghostly Dancers
= me count Spirit 2
- Ghostly Dancers: both
me hand: Ghostly Dancers; Bottomless Pool
me graveyard: Curiosity
cast Bottomless Pool
cast Ghostly Dancers -> unlock a door
= me graveyard Curiosity
= me count Spirit 2
- Hauntwoods Shrieker manifests dread
me: Hauntwoods Shrieker; Paranormal Analyst
me library: Hill Giant; Shock; Island
attack Hauntwoods Shrieker -> Hill Giant
= me hand Shock
- Grist mills an Insect into exile
me: Grist, the Hunger Tide; Rest in Peace
me library: Grist, the Hunger Tide; Shock; Shock
activate Grist, the Hunger Tide #1
= me count Insect 2
- Ashling: two tokens at once, and both are sacrificed
me: Ashling, the Limitless; Doubling Season; Air Elemental
me hand: Fling
cast Fling -> opp; Air Elemental
= me count Air Elemental 2
to opp upkeep -> no
= me count Air Elemental 0
- Mimic Vat: one of two cards that were one permanent
me: Mimic Vat; Mishra, Claimed by Gix; Phyrexian Dragon Engine
me hand: Murder
attack Mishra, Claimed by Gix; Phyrexian Dragon Engine -> mode 4; mode 5; mode 6
cast Murder -> Mishra, Lost to Phyrexia
activate Mimic Vat -> Phyrexian Dragon Engine
= me count Phyrexian Dragon Engine 1
= me count Mishra 0
- Mimic Vat: a card that makes no token
me: Mimic Vat; Yarok's Wavecrasher
me hand: Murder
activate Mimic Vat
= me board has Mimic Vat
""")


class Held(script.Table):
    """What is on the stack can be answered here."""

    def one(self) -> None:
        """Let only the top of the stack resolve, or the game go on by a step."""
        for _ in range(2):
            self.passes()
            self.announce([])

    def until_there_is_one(self) -> None:
        while not self.view()["stack"]:
            self.one()

    def then(self, text: str) -> None:
        for line in text.strip().splitlines():
            self.check(line[2:]) if line.startswith("= ") else self.do(line)


def held(text: str) -> Held:
    return Held(script.tests_in(f"- held\n{text}")[0])


def shift() -> None:
    if "Test Shift" not in mtg_sim.card_names():
        spell = 'Spell(effects: [Attach(what: All([Subtype("Aura")]), to: You)])'
        _native.add_cards(f'[(name: "Test Shift", mana_cost: "{{U}}", types: [Instant], abilities: [{spell}])]')  # fmt: skip


def test_who_it_triggered_for() -> None:
    """The Aura is on another player when "that player" is looked for. [CR 608.2h]"""
    shift()
    t = held("start: my end\nme: Curse of the Bloody Tome (on opp)\nme hand: Test Shift")
    t.until_there_is_one()
    t.then("cast Test Shift\n= opp graveyard 2 Wastes\n= me graveyard Test Shift")


def test_whose_upkeep_is_followed_by_another() -> None:
    shift()
    t = held("start: my end\nme: Paradox Haze (on opp)\nme hand: Test Shift\nopp: Phyrexian Arena")
    t.until_there_is_one()
    t.then("cast Test Shift\nto opp draw\n= opp life 18\n= opp hand 3 Wastes")


def test_a_spell_that_you_cast_and_another_player_controls() -> None:
    """[CR 112.2, 701.6a]"""
    t = held(
        """
me: Multani's Presence
opp: Multani's Presence
me hand: Divination; Counterspell
opp hand: Commandeer
""".strip()
    )
    t.do("cast Divination ...")
    t.do("opp cast Commandeer -> Divination ...")
    t.one()
    t.then("cast Counterspell -> Divination\n= me hand Wastes\n= opp hand none")


def test_each_opponent_chooses_whatever_the_others_did() -> None:
    """Development: the next one is asked even after the first let you draw. [CR 608.2e]"""
    t = Several(side(hand="Research"), side(), side())
    t.cast("Development", "1:yes", "2:yes", "1:no", "2:yes", "1:no", "2:no")
    assert (t.sizes("hand"), t.names()) == ([3, 0, 0], ["Elemental"])
