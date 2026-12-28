"""More effects on permanents from Oracle text: several players as targets, counters that say how
long, what may be done to targets, copies of each other, and what was done with something.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import OPPONENT, Table
from test_rules_choices import Chooser, Mode
from test_rules_permanents_and_tokens import PARSER, card, meaning, new

from mtg_cards import Refused
from mtg_sim import types as T

ME = T.Player(0)

# ---- Several players ----


def test_several_target_players() -> None:
    wheel = new("Test Wheel", "Any number of target players each lose 2 life and draw a card.")
    for picks, life in (([ME, OPPONENT], (18, 18)), ([OPPONENT], (20, 18)), ([], (20, 20))):
        t = Table(hand=[wheel])
        t.cast(wheel, *picks)
        assert t.life() == life
        assert t.drawn(1) == (OPPONENT in picks)
        assert t.drawn(0) == (ME in picks)


def test_the_next_paragraph_is_about_you() -> None:
    deal = new("Test Deal", "Any number of target opponents each discard their hands, then draw two "
               "cards.\nDraw a card.")  # fmt: skip
    t = Table(hand=[deal], their_hand=["Shock"])
    t.cast(deal, OPPONENT)
    assert (t.drawn(0), t.drawn(1), t.names("graveyard", 1)) == (1, 2, ["Shock"])


def test_each_with_a_number_of_their_own() -> None:
    song = new(
        "Test Rhythm", "Each player's life total becomes the number of creatures they control."
    )
    t = Table(["Hill Giant", "Runeclaw Bear"], [song], ["Hill Giant"])
    t.cast(song)
    assert t.life() == (2, 1)


def test_those_without_cards() -> None:
    drain = new("Test Thief", "Each opponent with no cards in hand loses 10 life.")
    for hand, life in (([], 10), (["Shock"], 20)):
        t = Table(hand=[drain], their_hand=hand)
        t.cast(drain)
        assert t.life() == (20, life)


def test_players_other_than_the_target() -> None:
    dragons = new("Test Dragons", "Each player other than target player creates a 5/5 red Dragon "
                  "creature token with flying.")  # fmt: skip
    for target, mine, theirs in ((OPPONENT, ["Dragon Token"], []), (ME, [], ["Dragon Token"])):
        t = Table(hand=[dragons])
        t.cast(dragons, target)
        assert (t.names("battlefield", 0), t.names("battlefield", 1)) == (mine, theirs)


def test_those_who_lost_life() -> None:
    hurt = new("Test Sting", "Target opponent loses 1 life.")
    again = new("Test Salt", "Each opponent who lost life this turn loses 3 life.")
    for before, life in (([hurt], 16), ([], 20)):
        t = Table(hand=[*before, again])
        if before:
            t.cast(hurt, OPPONENT)
        t.cast(again)
        assert t.life() == (20, life)


def test_life_totals_change_places() -> None:
    swap = new("Test Conduit", "Two target players exchange life totals.")
    hurt = new("Test Hurt", "You lose 5 life.")
    t = Table(hand=[hurt, swap])
    t.cast(hurt)
    t.cast(swap, ME, OPPONENT)
    assert t.life() == (20, 15)


# ---- "You may have" ----


def test_may_have_something_happen_to_a_target() -> None:
    name = new("Test Prowler", "When this creature enters, you may have target creature get -1/-1 "
               "until end of turn.", "Creature — Rogue")  # fmt: skip
    for yes, size in ((True, (2, 2)), (False, (3, 3))):
        t = Table(hand=[name], theirs=["Hill Giant"])
        t.cast(name, "Hill Giant", yes=yes)
        assert t.size("Hill Giant") == size


# ---- As long as a counter is there ----


def test_for_as_long_as_it_has_the_counter() -> None:
    fire = new("Test Fire", "Put a blaze counter on target land. For as long as that land has a blaze "
               'counter on it, it has "{T}: You gain 7 life."', "Instant")  # fmt: skip
    clean = new("Test Clean", "Remove all counters from target permanent.")
    land = "Drifting Meadow"
    t = Table([land], [fire, clean])
    t.cast(fire, land)
    before = len(t.options(T.Activate, land))
    t.cast(clean, land)
    assert before - len(t.options(T.Activate, land)) == 1


def test_a_word_for_one_counter_or_another() -> None:
    name = new("Test Armorer", "Put a +0/+1 counter or a +1/+0 counter on target creature.")
    for word, size in ((Mode(0), (3, 4)), (Mode(1), (4, 3))):
        t = Chooser(["Hill Giant"], [name])
        t.cast(name, "Hill Giant", word)
        assert t.size("Hill Giant") == size


def test_no_more_counters_than_there_may_be() -> None:
    beast = new("Test Beast", "This creature enters with three +1/+0 counters on it.\n{X}: Put up to X "
                "+1/+0 counters on this creature. This ability can't cause the total number of +1/+0 "
                "counters on this creature to be greater than four.", "Creature — Beast")  # fmt: skip
    t = Chooser(hand=[beast])
    t.cast(beast)
    t.activate(beast, 3, 1)
    assert t.the(beast).counters["+1/+0"] == 4
    t.activate(beast, 3)
    assert t.the(beast).counters["+1/+0"] == 4


# ---- What has left ----


def test_what_it_was() -> None:
    """Looked at as it last was on the battlefield. [CR 608.2h]"""
    name = new("Test Boomerang", "Return target creature to its owner's hand. If it was tapped, draw a "
               "card. If you controlled it, you gain 1 life.")  # fmt: skip
    nap = new("Test Nap", "Tap target creature.")
    for tap, mine in ((True, False), (False, True), (False, False)):
        sides = (["Hill Giant"], []) if mine else ([], ["Hill Giant"])
        t = Table(sides[0], [nap, name], sides[1])
        if tap:
            t.cast(nap, "Hill Giant")
        t.cast(name, "Hill Giant")
        assert (t.drawn(), t.life()[0]) == (int(tap), 20 + mine)


def test_a_token_that_was_returned() -> None:
    make = new("Test Maker", "Create a 1/1 red Goblin creature token.")
    kirin = new("Test Kirin", "Return target creature to its owner's hand. If it was a token, draw a "
                "card.")  # fmt: skip
    for who, n in (("Goblin Token", 1), ("Hill Giant", 0)):
        t = Table(["Hill Giant"], [make, kirin])
        t.cast(make)
        t.cast(kirin, who)
        assert t.drawn() == n


def test_size_of_the_exiled_card() -> None:
    grow = new("Test Desert", "Exile target creature card from your graveyard. Create X 1/1 white Bird "
               "creature tokens with flying, where X is the exiled card's toughness.")  # fmt: skip
    t = Table(hand=[grow], graveyard=["Hill Giant"])
    t.cast(grow, "Hill Giant")
    assert t.names() == ["Bird Token"] * 3


def test_a_copy_unless_it_is_one() -> None:
    sphinx = new("Test Sphinx", "When this creature dies, if it isn't a token, create a token that's a "
                 "copy of it.", "Creature — Sphinx")  # fmt: skip
    kill = new("Test Slay", "Destroy target creature.")
    t = Table([sphinx], [kill, kill])
    t.cast(kill, sphinx)
    assert t.names() == [sphinx]
    t.cast(kill, sphinx)
    assert t.names() == []


def test_as_much_as_that_creature_had() -> None:
    rupture = new("Test Hunger", "Target player sacrifices a creature of their choice. You gain life "
                  "equal to that creature's toughness.")  # fmt: skip
    for theirs, life in ((["Hill Giant"], 23), ([], 20)):
        t = Table(["Runeclaw Bear"], [rupture], theirs)
        t.cast(rupture, OPPONENT)
        assert t.life()[0] == life
        assert t.names() == ["Runeclaw Bear"]


# ---- All with the same name ----


def test_all_with_the_same_name() -> None:
    pulse = new("Test Pulse", "Destroy target creature and all other creatures with the same name as "
                "that creature.")  # fmt: skip
    t = Table(["Hill Giant", "Runeclaw Bear"], [pulse], ["Hill Giant", "Hill Giant"])
    t.cast(pulse, "Hill Giant")
    assert (t.names(), t.names(player=1)) == (["Runeclaw Bear"], [])


def test_all_that_share_a_color() -> None:
    beam = new("Test Beam", "Test Beam deals 2 damage to target creature and each other creature that "
               "shares a color with it.")  # fmt: skip
    t = Table(["Runeclaw Bear"], [beam], ["Llanowar Elves", "Goblin Piker"])
    t.cast(beam, "Llanowar Elves")
    assert (t.names(), t.names(player=1)) == ([], ["Goblin Piker"])


# ---- Another target ----


def test_another_target() -> None:
    groodion = new("Test Groodion", "Target creature gets +2/+2 until end of turn. Another target "
                   "creature gets -2/-2 until end of turn.")  # fmt: skip
    t = Table(["Hill Giant", "Runeclaw Bear"], [groodion])
    t.cast(groodion, "Hill Giant", "Runeclaw Bear")
    assert (t.names(), t.size("Hill Giant")) == (["Hill Giant"], (5, 5))
    # There is no second one.
    t = Table(["Hill Giant"], [groodion])
    assert not t.options(T.Cast, groodion)


def test_it_is_the_target() -> None:
    """Said right after it, whatever the ability is of."""
    ron = meaning("When this creature enters, put a +1/+1 counter on target creature. It gains haste "
                  "until end of turn.", "Creature — Bear")  # fmt: skip
    assert "Lasting(what: Target(0), does: [Gain([Keyword(Haste)])])" in ron


# ---- Copies ----


def test_each_other_becomes_a_copy() -> None:
    weave = new("Test Weave", "Each other creature becomes a copy of target nonlegendary creature until "
                "end of turn.")  # fmt: skip
    t = Table(["Runeclaw Bear"], [weave], ["Hill Giant", "Goblin Piker"])
    t.cast(weave, "Hill Giant")
    assert (t.names(), t.names(player=1)) == (["Hill Giant"], ["Hill Giant"] * 2)
    t.to("Upkeep")
    assert (t.names(), t.names(player=1)) == (["Runeclaw Bear"], ["Goblin Piker", "Hill Giant"])


# ---- Sizes and colors ----


def test_base_power_becomes_what_it_is_now() -> None:
    mangler = new("Test Mangler", "{U}: This creature's base power becomes equal to target creature's "
                  "power.", "Creature — Fish")  # fmt: skip
    grow = new("Test Growth", "Target creature gets +4/+4 until end of turn.")
    t = Table([mangler, "Hill Giant"], [grow])
    t.activate(mangler, "Hill Giant")
    t.cast(grow, "Hill Giant")  # Too late to matter. [CR 608.2h]
    assert (t.size(mangler), t.size("Hill Giant")) == ((3, 2), (7, 7))
    t.to("Upkeep")
    assert t.size(mangler) == (3, 2)


def test_one_size_or_the_other() -> None:
    winds = new("Test Winds", "{U}: You may have this creature's base power and toughness become 4/1 or "
                "1/4 until end of turn.", "Creature — Sphinx")  # fmt: skip
    for word, size in ((Mode(0), (4, 1)), (Mode(1), (1, 4))):
        t = Chooser([winds])
        t.activate(winds, word)
        assert t.size(winds) == size
    t = Chooser([winds])
    t.activate(winds, yes=False)
    assert t.size(winds) == (2, 2)


# ---- Untapping ----


def test_lands_stay_tapped_in_your_next_untap_step() -> None:
    last = new("Test Last Stand", "Tap all lands you control. Lands you control don't untap during your "
               "next untap step.")  # fmt: skip
    t = Table(["Hill Giant"], [last])
    t.cast(last)
    for tapped in (True, False):  # The next one, and then the one after that.
        t.to("Upkeep")
        t.to("End")
        t.to("Upkeep")
        assert {c.tapped for c in t.cards() if c.name == "Plains"} == {tapped}
        t.to("End")


# ---- How often it has resolved ----


def test_the_first_second_and_third_time() -> None:
    took = new("Test Took", "{0}: You gain 1 life if this is the first time this ability has resolved "
               "this turn. If it's the second time, draw a card. If it's the third time, create a 1/1 "
               "red Goblin creature token.", "Artifact")  # fmt: skip
    t = Table([took])
    seen = []
    for _ in range(4):
        t.activate(took)
        seen.append((t.life()[0], t.drawn(), t.names().count("Goblin Token")))
    assert seen == [(21, 0, 0), (21, 1, 0), (21, 1, 1), (21, 1, 1)]


# ---- Kinship ----


def test_kinship() -> None:
    patrol = new("Test Patrol", "At the beginning of your upkeep, you may look at the top card of your "
                 "library. If it shares a creature type with this creature, you may reveal it. If you "
                 "do, each opponent loses 2 life.", "Creature — Goblin Warrior")  # fmt: skip
    for top, yes, life in (("Goblin Piker", True, 18), ("Goblin Piker", False, 20),
                           ("Hill Giant", True, 20)):  # fmt: skip
        t = Table([patrol], library={top: 40}, step="Upkeep", active=1)
        t.to("End")
        t.to("Draw", yes=yes)
        assert t.life()[1] == life


# ---- Licids ----


def test_a_licid() -> None:
    licid = new("Test Licid", "{B}, {T}: This creature loses this ability and becomes an Aura "
                "enchantment with enchant creature. Attach it to target creature. You may pay {B} to end "
                "this effect.\nEnchanted creature gets +1/+1.", "Creature — Licid")  # fmt: skip
    t = Table([licid, "Hill Giant"])
    t.activate(licid, "Hill Giant")
    assert (t.size("Hill Giant"), [str(x) for x in t.the(licid).types]) == ((4, 4), ["Enchantment"])
    assert not t.options(T.Activate, licid)


# ---- Tokens ----


def test_a_token_that_attacks() -> None:
    zev = new("Test Zev", "Whenever this creature attacks, create Ragavan, a legendary 2/1 red Monkey "
              "creature token. Ragavan enters tapped and attacking. Exile that token at end of combat.",
              "Creature — Human Pirate")  # fmt: skip
    t = Table([zev])
    t.attack(zev)
    assert (t.life()[1], t.names()) == (16, [zev])


def test_a_named_token_with_an_ability() -> None:
    ron = meaning('Create a 1/1 colorless Spirit creature token with "This token can\'t block or be '
                  'blocked by non-Spirit creatures."')  # fmt: skip
    spirit = '[Type(Creature), Not(Subtype("Spirit"))]'
    assert f"Cant(what: Block(what: [This], whom: {spirit}))" in ron
    assert f"Cant(what: Block(what: {spirit}, whom: [This]))" in ron
    assert 'name: "Storm Crow"' in meaning(
        "Create a 1/2 blue Bird creature token with flying named Storm Crow."
    )


# ---- How many entered ----


def test_those_that_entered_count_when_they_have_left() -> None:
    make = new("Test Maker", "Create a 1/1 red Goblin creature token.")
    kill = new("Test Slay", "Destroy target creature.")
    count = new("Test Bandit", "Draw cards equal to the number of Goblins that entered the battlefield "
                "under your control this turn.")  # fmt: skip
    t = Table(["Goblin Piker"], [make, make, kill, count])
    t.cast(make)
    t.cast(kill, "Goblin Token")
    t.cast(make)
    t.cast(count)
    assert t.drawn() == 2


# ---- What each has to sacrifice ----


def test_the_other_land_is_not_the_target() -> None:
    ron = meaning("Destroy target land. If that land was legendary, its controller sacrifices another "
                  "land of their choice.")  # fmt: skip
    assert "what: [Type(Land), Not(Among(Target(0)))]" in ron


# ---- Refused ----


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Whose hand, and whose creatures?
        ("Each opponent loses life equal to the life they lost.", "Sorcery"),
        ("Two target players each draw a card. They tap it.", "Sorcery"),
        # Other than the target, or than this?
        ("When this creature enters, target creature gets +1/+1 until end of turn for each other "
         "creature you control.", "Creature — Bear"),
        ("Choose target creature. Tap the chosen land.", "Sorcery"),
        # Which of them is it?
        ("Destroy two target creatures. If it was tapped, draw a card.", "Sorcery"),
        ("You draw a card if this is the first time.", "Sorcery"),
    ],
)  # fmt: skip
def test_not_clear_enough(text: str, types: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, types))
