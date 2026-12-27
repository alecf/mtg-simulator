"""Damage, combat and life in the words of single cards that were left.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import asked, new, refused
from test_keywords_paid import Paying
from test_library import LANDS, LIBRARY, OPPONENT, Table
from test_rules_combat_moves import block, swing, until

from mtg_sim import Game, Position, Side
from mtg_sim import types as T

SPELL = "Instant"
SORCERY = "Sorcery"
AURA = "Enchantment"
ME = T.Player(0)
BOLT = "Lightning Bolt"


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Nobody saddled anything, and nobody may draw.
        (
            "When ~ enters, at end of combat, exile it and up to one creature that saddled it this turn, "
            "then return those cards to the battlefield under their owner's control.",
            "Creature",
        ),
        (
            "If that creature was dealt excess damage this turn, you get X {E}, where X is that excess damage.",
            SPELL,
        ),
        # Is that all at once, or from each of them?
        ("Whenever ~ is dealt 3 or more damage, draw a card.", "Creature"),
        ("Equip {2}. Activate only once each turn.", "Artifact — Equipment"),
    ],
)
def test_refused(text: str, types: str) -> None:
    refused(text, types)


def test_for_the_artifacts_they_had() -> None:
    bane = new(
        "Last Bane",
        "Destroy X target artifacts. Last Bane deals damage to each player equal to the number of artifacts "
        "they controlled that were put into a graveyard this way.",
        SORCERY,
        mana_cost="{X}{G}",
    )
    trinket = new("Last Trinket", "{T}: You gain 1 life.", "Artifact")
    bauble = new("Last Bauble", "{T}: You gain 1 life.", "Artifact")
    firm = new("Last Firm", "Indestructible\n{T}: You gain 1 life.", "Artifact")
    mine = new("Last Mine", "{T}: You gain 1 life.", "Artifact")
    t = Paying([mine], [bane], [trinket, bauble, firm])
    t.x = 4
    t.cast(bane, mine, trinket, bauble, firm)
    assert t.names(player=1) == [firm]
    assert t.life() == (19, 18)


def test_the_dearest_card() -> None:
    specter = new(
        "Last Specter",
        "Whenever Last Specter deals combat damage to a player, each opponent discards a card. Each player "
        "who discarded a card with the greatest mana value among cards discarded this way loses life equal "
        "to that mana value.",
    )
    t = Table([specter], their_hand=["Hill Giant"])
    t.attack(specter)
    assert t.life() == (20, 14)
    t = Table([specter])
    t.attack(specter)
    assert t.life() == (20, 18)


def test_the_same_type() -> None:
    dread = new(
        "Last Dread",
        "At the beginning of your upkeep, each player discards a card. Each opponent who discarded a card "
        "that shares a card type with the card you discarded loses 3 life.",
        AURA,
    )
    for theirs, life in (("Gray Ogre", 17), (BOLT, 20)):
        t = Table([dread], ["Hill Giant"], their_hand=[theirs], active=1, step="End")
        t.to("Upkeep")
        assert t.names("graveyard", 1) == [theirs]
        assert t.life() == (20, life)


def test_an_end_to_combat() -> None:
    mandate = new(
        "Last Mandate",
        "Untap all creatures you control. If it's a combat phase, you may end the combat phase.",
        SPELL,
    )
    t = Table(["Gray Ogre"], [mandate])
    swing(t, "Gray Ogre")
    t.to("DeclareAttackers")
    assert t.the("Gray Ogre").tapped
    t.game.submit(T.Choose(t.options(T.Cast, mandate)[0]))
    t.settle()
    t.to("PostcombatMain")
    assert t.life() == (20, 20)
    assert not t.the("Gray Ogre").tapped
    t = Table(["Gray Ogre"], [mandate])
    t.cast(mandate)
    assert t.game.observe(0).step == "PrecombatMain"
    t.attack("Gray Ogre")
    assert t.life() == (20, 18)


def test_who_drew_stays_away() -> None:
    doctor = new(
        "Last Doctor",
        "At the beginning of your end step, each player may draw a card. Each opponent who does can't attack "
        "you or permanents you control during their next turn.",
    )
    for yes in (True, False):
        t = Table([doctor], [], ["Gray Ogre"])
        t.to("End", yes=yes)
        assert t.drawn(1) == int(yes)
        d = until(t, "Attackers")
        while d.player != 1:
            t.answer([], True, False)
            d = until(t, "Attackers")
        assert d.allows(T.Attack({t.the("Gray Ogre").id: ME})) != yes


def test_with_its_rider() -> None:
    steed = new(
        "Last Steed",
        "Whenever Last Steed attacks while saddled, at end of combat, exile it and up to one creature that "
        "saddled it this turn, then return those cards to the battlefield under their owner's control.\n"
        "Saddle 1",
    )
    t = Table([steed, "Gray Ogre", "Hill Giant"])
    horse, ogre, giant = (t.the(n).id for n in (steed, "Gray Ogre", "Hill Giant"))
    t.game.submit(T.Choose(t.options(T.Activate, steed)[0]))
    t.game.submit(T.Select((ogre,)))
    t.settle()
    swing(t, steed)
    t.to("EndCombat", "Gray Ogre")
    assert t.life() == (20, 18)
    assert t.the("Gray Ogre").id != ogre
    assert t.the(steed).id != horse
    assert t.the("Hill Giant").id == giant
    t = Table([steed, "Gray Ogre"])
    horse = t.the(steed).id
    t.attack(steed)
    assert t.the(steed).id == horse


def test_cheaper_as_you_attack() -> None:
    strife = new(
        "Last Strife",
        "This spell costs {1} less to cast for each opponent you're attacking.\nDestroy target creature.",
        SPELL,
        mana_cost="{25}{W}",
    )
    t = Table(["Gray Ogre"], [strife], ["Hill Giant"])
    assert not t.options(T.Cast, strife)
    swing(t, "Gray Ogre")
    t.to("DeclareAttackers")
    assert t.options(T.Cast, strife)
    t.to("PostcombatMain")
    assert not t.options(T.Cast, strife)


def test_the_next_may_copy_it() -> None:
    brawl = new(
        "Last Brawl",
        "Target creature you control fights target creature the opponent to your left controls. Then that "
        "player may copy this spell and may choose new targets for the copy.",
        SORCERY,
    )
    wall = new("Last Slab", "Vigilance", power="1", toughness="12")
    t = Table([wall], [brawl], ["Hill Giant"])
    t.cast(brawl, wall, "Hill Giant", yes=False)
    assert t.names(player=1) == ["Hill Giant"]
    assert t.the(wall).damage == 3
    t = Table([wall], [brawl], ["Hill Giant"])
    t.cast(brawl, wall, "Hill Giant")
    # The copy is theirs, which you may copy again, and so on until one of them is dead.
    assert t.names(player=1) == []


def test_once_for_all_that_hit() -> None:
    thief = new(
        "Last Thief",
        "Whenever one or more creatures you control deal combat damage to one or more players, draw a card, "
        "then discard a card. If you have a full party, instead draw three cards.",
    )
    t = Table([thief, "Gray Ogre"])
    t.attack(thief, "Gray Ogre")
    assert (t.drawn(), len(t.cards("hand"))) == (1, 0)
    party = [
        new(f"Last {kind}", "Vigilance", f"Creature — {kind}")
        for kind in ("Cleric", "Warrior", "Wizard")
    ]
    rogue = new("Last Changeling", "Changeling")
    t = Table([thief, rogue, *party])
    t.attack(thief)
    assert (t.drawn(), len(t.cards("hand"))) == (3, 3)


def test_only_such_a_target() -> None:
    sliver = new(
        "Last Cautery",
        "{1}: Prevent the next 1 damage that would be dealt to target player, planeswalker, or Elf creature "
        "this turn.",
    )
    elf = new("Last Elf", "Vigilance", "Creature — Elf")
    t = Table([sliver, elf, "Gray Ogre"])
    t.game.submit(T.Choose(t.options(T.Activate, sliver)[0]))
    for _ in range(20):
        d = asked(t.game)
        if isinstance(d.kind, T.SelectObjects) or d.reason == "Targets":
            break
        t.answer([], True, False)
    found = str(d.kind)
    assert str(t.the(elf).id) in found
    assert str(t.the("Gray Ogre").id) not in found


def test_as_many_as_are_attacked() -> None:
    liara = new(
        "Last Liara",
        "Whenever you attack, spells you cast from exile this turn cost {X} less to cast, where X is the "
        "number of players being attacked. Exile the top X cards of your library. Until end of turn, you may "
        "cast spells from among those exiled cards.",
    )
    t = Table([liara, "Gray Ogre"], library={"Hill Giant": 9})
    t.attack(liara, "Gray Ogre")
    assert t.names("exile") == ["Hill Giant"]
    t = Table([liara], library={"Hill Giant": 9})
    t.to("PostcombatMain")
    assert t.names("exile") == []


def test_it_has_to_attack_next_turn() -> None:
    gideon = new(
        "Last Gideon",
        "+2: Up to one target creature an opponent controls attacks Last Gideon during its controller's next "
        "turn if able.",
        "Legendary Planeswalker",
        loyalty="4",
    )
    t = Table([gideon], [], ["Gray Ogre", "Hill Giant"])
    walker, ogre, giant = (t.the(n).id for n in (gideon, "Gray Ogre", "Hill Giant"))
    t.activate(gideon, "Gray Ogre")
    d = until(t, "Attackers")
    while d.player != 1:
        t.answer([], True, False)
        d = until(t, "Attackers")
    at = [o for o in (T.Attack({ogre: w}) for w in (ME, walker)) if d.allows(o)]
    assert at == [T.Attack({ogre: walker})]
    assert not d.allows(T.Attack({}))
    assert not d.allows(T.Attack({giant: ME}))


def test_with_a_commander_or_itself() -> None:
    leader = new(
        "Last Leader",
        "Whenever you attack with Last Leader and/or your commander, for each opponent, create a 1/1 red "
        "Goblin creature token that's tapped and attacking that player.",
    )
    t = Table([leader, "Gray Ogre"])
    t.attack(leader, "Gray Ogre")
    assert t.life() == (20, 15)
    t = Table([leader, "Gray Ogre"])
    t.attack("Gray Ogre")
    assert t.life() == (20, 18)


def test_all_who_are_attacked() -> None:
    chaos = new(
        "Last Chaos",
        "Whenever one or more Goblins you control attack one or more players, you and those players each "
        "draw a card, then discard a card at random.",
    )
    goblin = new("Last Goblin", "Vigilance", "Creature — Goblin")
    t = Table([chaos, goblin])
    t.attack(goblin)
    assert (t.drawn(), t.drawn(1)) == (1, 1)
    assert (len(t.cards("graveyard")), len(t.cards("graveyard", 1))) == (1, 1)
    t = Table([chaos, goblin])
    t.attack(chaos)
    assert (t.drawn(), t.drawn(1)) == (0, 0)


def test_the_most_life() -> None:
    gate = new(
        "Last Gate",
        "{1}: Choose a player with the most life or tied for most life. Target creature can't be blocked by "
        "creatures that player controls this turn.",
        AURA,
    )
    for hit, blocked in ((ME, False), (OPPONENT, True)):
        t = Table([gate, "Gray Ogre"], [BOLT], ["Hill Giant"])
        t.cast(BOLT, hit)
        t.activate(gate, "Gray Ogre")
        swing(t, "Gray Ogre")
        d = until(t, "Blockers")
        assert d.allows(block(t, {"Hill Giant": "Gray Ogre"})) == blocked


def test_what_hits_others() -> None:
    nelly = new(
        "Last Nelly",
        "Whenever one or more creatures an opponent controls deal combat damage to one or more of your "
        "opponents, you and the controller of those creatures each draw a card.",
    )
    skaab = new(
        "Last Skaab",
        "Whenever one or more creatures you control deal combat damage to one or more of your opponents, you "
        "may draw cards equal to the number of opponents dealt damage this way. If you do, discard that many "
        "cards.",
    )
    t = Table([nelly, skaab, "Gray Ogre"])
    t.attack(skaab, "Gray Ogre")
    # One opponent was hit, by two creatures, which are yours.
    assert (t.drawn(), len(t.cards("graveyard"))) == (1, 1)
    # Three players: another one is hit.
    sides = [
        Side(LANDS + own, library=LIBRARY) for own in ([nelly], ["Gray Ogre", "Hill Giant"], [])
    ]
    game = Game(Position(sides, active=1, turn=5), auto_forced=False, check_invariants=True)
    before = [p.library_size for p in game.observe(0).players]
    for _ in range(80):
        d = asked(game)
        view = game.observe(0)
        if view.step == "PostcombatMain":
            break
        if d.reason == "Attackers":
            ids = [c.id for c in view.battlefield if c.name in ("Gray Ogre", "Hill Giant")]
            game.submit(T.Attack({i: T.Player(2) for i in ids}))
        elif d.reason == "Priority":
            game.submit(T.Choose(0))
        else:
            game.submit(game.suggest())
    view = game.observe(0)
    assert [p.life for p in view.players] == [20, 20, 15]
    assert [b - p.library_size for b, p in zip(before, view.players, strict=True)] == [1, 1, 0]


def test_back_into_the_library() -> None:
    lost = new(
        "Last Lost",
        "When one or more of your opponents are dealt combat damage during your turn, draw two cards. If your "
        "library has no cards in it, you win the game. Last Lost's owner shuffles it into their library.",
    )
    t = Table([lost, "Gray Ogre"])
    t.attack("Gray Ogre")
    assert t.names() == ["Gray Ogre"]
    assert (len(t.cards("hand")), t.game.observe(0).players[0].library_size) == (2, 39)
    t = Table([lost, "Gray Ogre"], library={"Forest": 2})
    swing(t, "Gray Ogre")
    while t.game.decision is not None:
        t.game.submit(t.game.suggest())
    assert t.game.outcome and t.game.outcome.winner == 0
    wizard = new(
        "Last Sage", "{6}: Last Sage's owner shuffles it into their library and draws three cards."
    )
    t = Table([wizard])
    t.activate(wizard)
    assert len(t.cards("hand")) == 3


def test_the_armed_ones() -> None:
    cloud = new(
        "Last Cloud",
        "Whenever Last Cloud attacks, draw a card for each equipped attacking creature you control. Then if "
        "Last Cloud has power 7 or greater, create two Treasure tokens.",
    )
    blade = new("Last Blade", "Equipped creature gets +5/+0.\nEquip {1}", "Artifact — Equipment")
    t = Table([cloud, "Gray Ogre", blade])
    t.activate(blade, cloud)
    t.attack(cloud, "Gray Ogre")
    assert t.drawn() == 1
    assert t.names().count("Treasure Token") == 2
    t = Table([cloud, "Gray Ogre", blade])
    t.activate(blade, "Gray Ogre")
    t.attack(cloud)
    assert t.drawn() == 0
    assert "Treasure Token" not in t.names()


def test_untapped_for_a_curse() -> None:
    curse = new(
        "Last Curse",
        "Enchant player\nWhenever enchanted player is attacked, untap all nonland permanents you control. Each "
        "opponent attacking that player untaps all nonland permanents they control.",
        "Enchantment — Aura",
    )
    t = Table(["Gray Ogre"], [curse])
    t.cast(curse, OPPONENT)
    swing(t, "Gray Ogre")
    t.to("DeclareAttackers")
    assert not t.the("Gray Ogre").tapped
    t.to("PostcombatMain")
    assert t.life() == (20, 18)


def test_peace_is_over() -> None:
    truce = new(
        "Last Truce",
        "Enchant opponent\nWhen you attack enchanted opponent or a planeswalker they control or when they attack "
        "you or a planeswalker you control, sacrifice Last Truce.",
        "Enchantment — Aura",
    )
    t = Table(["Gray Ogre"], [truce])
    t.cast(truce, OPPONENT)
    t.attack()
    assert t.names() == ["Gray Ogre", truce]
    t = Table(["Gray Ogre"], [truce])
    t.cast(truce, OPPONENT)
    t.attack("Gray Ogre")
    assert t.names() == ["Gray Ogre"]


def test_another_white_one() -> None:
    sorin = new(
        "Last Sorin",
        "−1: Gain control of target creature. Put a lifelink counter on it if you control a white permanent "
        "other than that creature or Last Sorin.",
        "Legendary Planeswalker",
        loyalty="4",
        mana_cost="{W}",
    )
    lions = "Savannah Lions"
    t = Table([sorin], [], [lions, "Gray Ogre"])
    t.activate(sorin, lions)
    assert dict(t.the(lions).counters) == {}
    t = Table([sorin, lions], [], ["Gray Ogre"])
    t.activate(sorin, "Gray Ogre")
    assert dict(t.the("Gray Ogre").counters) == {"lifelink": 1}
