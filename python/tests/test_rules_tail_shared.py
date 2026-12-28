"""Wordings that several of the last cards share, played.

What is expected here was written from the texts and the rules, not from the definitions.
"""

from combat_texts import card, refused
from test_audit_settle import Fair, fair

import mtg_sim
from mtg_cards import Parser
from mtg_playtest import script
from mtg_sim import _native

PARSER = Parser(["Bear", "Borg", "Elf", "Performer"])


def new(name: str, text: str, types: str = "Creature — Bear", **more: str) -> str:
    """The engine gets this card."""
    assert name not in mtg_sim.card_names()
    _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def play(lines: str) -> None:
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- Kicked spells. Burst Lightning's kicker is {4}. ----


def test_a_kicked_spell_of_mine() -> None:
    name = new(
        "Shared Roost",
        "Kicker {2}{U}\nWhen this enchantment enters, if it was kicked, create a 2/2 blue Bear creature token with "
        "flying.\nWhenever you cast a kicked spell, create a 2/2 blue Bear creature token with flying.",
        "Enchantment",
        mana_cost="{U}",
    )
    for how, bears in (("kicked", 1), ("no", 0)):
        # Its own ability doesn't see it being cast.
        play(f"""
          me hand: {name}
          cast {name}{" -> kicked 2" if how == "kicked" else ""}
          = me count Bear {bears}
        """)
    play(f"""
      me: {name}
      me hand: 2 Burst Lightning
      cast Burst Lightning -> opp
      = me count Bear 0
      cast Burst Lightning -> kicked 2; opp
      = me count Bear 1
      = Bear has flying
    """)


def test_not_the_opponents_kicked_spell() -> None:
    mine = new("Shared Riptide", "Whenever you cast a kicked spell, this creature has base power and toughness 5/5 until end of turn.")  # fmt: skip
    all_ = new("Shared Infestation", "Whenever a player kicks a spell, you create a 1/1 green Elf creature token.", "Enchantment")  # fmt: skip
    play(f"""
      me: {mine}; {all_}
      opp hand: 2 Burst Lightning
      opp cast Burst Lightning -> kicked 2; me
      = {mine} 2/2
      = me count Elf 1
      opp cast Burst Lightning -> me
      = me count Elf 1
    """)


def test_if_that_spell_was_kicked() -> None:
    name = new(
        "Shared Firefletcher",
        "Whenever you cast a spell, if that spell was kicked, put a +1/+1 counter on Shared Firefletcher, then Shared "
        "Firefletcher deals damage equal to the number of +1/+1 counters on it to each opponent.",
    )
    play(f"""
      me: {name} (+1/+1 1)
      me hand: 2 Burst Lightning
      cast Burst Lightning -> me
      = {name} 3/3
      = opp life 20
      cast Burst Lightning -> kicked 2; me
      = {name} 4/4
      = opp life 18
    """)


def test_mana_only_for_kicked_spells() -> None:
    name = new("Shared Tideturner", "{T}: Add {U}. Spend this mana only to cast an instant or sorcery spell or a kicked spell.")  # fmt: skip
    # Gnarlid with its kicker {4} costs {6}{G}, the bears {1}{G}.
    lands = "me lands: 6 Forest"
    play(f"""
      {lands}
      me: {name}
      me hand: Baloth Gorger; Grizzly Bears
      = me can cast Baloth Gorger
    """)
    play(f"""
      me lands: 1 Forest
      me: {name}
      me hand: Grizzly Bears; Opt
      = me cant cast Grizzly Bears
      = me can cast Opt
    """)


# ---- Counters ----


def test_the_tide() -> None:
    """[CR 603.8]: it falls as soon as there are four."""
    name = new(
        "Shared Tide",
        "This creature enters with a tide counter on it.\nAt the beginning of your upkeep, put a tide counter on this "
        "creature.\nAs long as there is exactly one tide counter on this creature, it gets -1/-1.\nAs long as there are "
        "exactly three tide counters on this creature, it gets +1/+1.\nWhenever there are four or more tide counters on "
        "this creature, remove all tide counters from it.",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      cast {name}
      = {name} 1/1
      to my main
      = {name} 2/2
      = {name} tide 2
      to my main
      = {name} 3/3
      to my main
      = {name} tide 0
      = {name} 2/2
    """)


def test_used_up() -> None:
    name = new(
        "Shared Arrows",
        "At the beginning of your upkeep, if there are no arrowhead counters on this artifact, sacrifice it.\n{T}, "
        "Remove an arrowhead counter from this artifact: Put a -1/-1 counter on target creature.",
        "Artifact",
    )
    play(f"""
      me: {name} (arrowhead 2)
      opp: Hill Giant
      activate {name} -> Hill Giant
      = Hill Giant 2/2
      to my main
      = me board {name}
      activate {name} -> Hill Giant
      to opp main
      = me board {name}
      to my main
      = me graveyard {name}
    """)


# ---- Energy ----


def test_energy_that_is_gone() -> None:
    name = new(
        "Shared Generatorium",
        "If you would get one or more {E}, you get that many plus one {E} instead.\n"
        "{T}: Draw a card. Activate only if you've paid or lost four or more {E} this turn.",
        "Artifact",
    )
    use = new("Shared Battery", "{0}: You get {E}.\nPay {E}{E}: You gain 1 life.", "Artifact")
    play(f"""
      me: {name}; {use}
      activate {use}
      = me energy 2
      activate {use} #2
      = me cant activate {name}
      activate {use}
      = me energy 2
      activate {use} #2
      = me energy 0
      activate {name}
      = me hand Wastes
      to opp main
      = me cant activate {name}
    """)


def test_less_for_the_energy_paid() -> None:
    use = new("Shared Cell", "Pay {E}: You gain 1 life.\n{0}: You get {E}{E}.", "Artifact")
    name = new("Shared Blaster", "This spell costs {1} less to cast for each {E} you've paid or lost this turn.", mana_cost="{3}")  # fmt: skip
    play(f"""
      me lands: 1 Island
      me: {use}
      me hand: {name}
      activate {use}
      = me cant cast {name}
      activate {use}
      = me cant cast {name}
      activate {use}
      = me can cast {name}
    """)


# ---- Damage ----


def test_five_of_one_source() -> None:
    name = new(
        "Shared Cultist",
        "At the beginning of your end step, if a source you controlled dealt 5 or more damage this turn, create a 4/4 "
        "red Bear creature token with flying.",
        "Enchantment",
    )
    # Three and two of two sources aren't five of one.
    play(f"""
      me: {name}; Hill Giant; Grizzly Bears
      attack Hill Giant; Grizzly Bears
      to end
      = me count Bear 1
    """)
    # Twice three of the same one are.
    play(f"""
      me: {name}; Fencing Ace; Bonesplitter (on Fencing Ace)
      attack Fencing Ace
      to end
      = opp life 14
      = me count Bear 1
    """)


def test_unharmed_since_my_last_turn() -> None:
    name = new(
        "Shared Monarch",
        "At the beginning of your upkeep, if you haven't been dealt combat damage since your last turn, you draw a card "
        "and you lose 1 life.",
        "Enchantment",
    )
    play(f"""
      me: {name}
      opp: Prodigal Sorcerer
      opp activate Prodigal Sorcerer -> me
      to my main
      = me life 18
      = me hand 2 Wastes
    """)
    play(f"""
      me: {name}
      opp: Hill Giant
      start: opp main
      opp attack Hill Giant
      to my main
      = me life 17
      = me hand Wastes
    """)


# ---- What it did in my last turn ----


def test_it_attacked_in_my_last_turn() -> None:
    name = new("Shared Turtle", "This creature can't attack if it attacked during your last turn.")
    sled = new("Shared Sled", "This creature doesn't untap during your untap step if it attacked during your last turn.")  # fmt: skip
    play(f"""
      me: {name}; {sled}
      attack {name}; {sled}
      to my main
      = me cant attack {name}
      = {sled} tapped
      = {name} untapped
      to my upkeep
      to my main
      = me can attack {name}
      = {sled} untapped
    """)


# ---- Types and Rooms ----


def test_types_among_but_borg() -> None:
    """The one that is every type is a Borg, too. [CR 702.73a]"""
    name = new(
        "Shared Archer",
        "{G}, {T}: Target creature you control gets +X/+X until end of turn, where X is the number of creature types "
        "among non-Borg creatures you control. Activate only as a sorcery.",
        "Creature — Bear Borg",
    )
    play(f"""
      me: {name}; Grizzly Bears; Llanowar Elves; Mirror Entity
      opp: Hill Giant
      activate {name} -> Grizzly Bears
      = Grizzly Bears 5/5
    """)


def test_unlocked_doors() -> None:
    """Of mine alone, and each of one Room. [CR 709.5]"""
    name = new(
        "Shared Soulrager",
        "This creature gets +3/+0 as long as there are two or more unlocked doors among Rooms you control.",
    )
    room = "Experimental Lab"
    play(f"""
      me: {name}
      me hand: Experimental Lab
      opp hand: Experimental Lab
      cast {room}
      = {name} 2/2
      activate {room}
      = {name} 5/2
    """)
    play(f"""
      me: {name}
      me hand: Experimental Lab
      opp hand: Experimental Lab
      cast {room}
      to opp main
      opp cast {room}
      = {name} 2/2
    """)


# ---- Stickers ----


def test_a_sticker_on_what_entered() -> None:
    """A name sticker costs no tickets, so that the one just got stays. [CR 123.3b]"""
    name = new("Shared Flitter", "When Shared Flitter enters, you get {TK}, then you may put a sticker on a nonland permanent you own.")  # fmt: skip
    t = Fair([], [], hands=[[name]], libraries=[fair({"Forest": 20})])
    t.cast(name)
    me = t.game.observe(0).players[0]
    [sticker] = [s for s in me.stickers if s.on is not None]
    # It is the only nonland permanent.
    [it] = [c for c in t.cards() if "Creature" in c.types]
    assert sticker.on == it.id
    assert me.counters.get("ticket", 0) == 1 - (sticker.cost or 0)


def test_an_art_sticker_alone() -> None:
    """An art sticker costs nothing. [CR 123.3b]"""
    name = new(
        "Shared Pyrodancer",
        "When this creature enters, you may put an art sticker on a nonland permanent you own.\n"
        "{2}{R}: Another target creature with an art sticker on it gets +2/+0 and gains menace until end of turn.",
        "Creature — Bear Performer",
        mana_cost="{2}{R}",
    )
    t = Fair(["Hill Giant"], [], hands=[[name]], libraries=[fair({"Forest": 20})])
    t.cast(name)
    assert [s.kind for s in t.game.observe(0).players[0].stickers if s.on is not None] == ["Art"]


def test_what_isnt_read() -> None:
    refused("As long as there are three counters on this creature, it gets +1/+1.")
    refused(
        "{T}: Draw a card. Activate only if a source you controlled dealt 5 damage this turn.",
        "Artifact",
    )
