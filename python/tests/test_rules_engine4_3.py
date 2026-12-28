"""The last single cards that speak of each player, of opponents or of that player, played by three.

What is expected here was written from the texts and the rules, not from the definitions.
"""

from test_rules_by_three_directions import Trio
from test_rules_engine4_1 import on
from test_rules_engine4_2 import attack, block


def test_jaws() -> None:
    """Whoever sacrifices it, each opponent is dealt damage, and only by a noncreature artifact."""
    t = Trio("Jaws, Relentless Predator", "Mind Stone", "Ornithopter", hand="Shatter")
    t.act("left", "activate", "Mind Stone")
    assert t.life() == [20, 19, 19]
    t.act("me", "cast", "Shatter", "Ornithopter")
    assert t.life() == [20, 19, 19]


def test_evangelize() -> None:
    """Its controller chooses the opponent, who chooses among their own creatures."""
    t = Trio("", "Hill Giant; Memnite", "Gray Ogre; Ornithopter", hand="Evangelize")
    t.act("me", "cast", "Evangelize", "right", "Ornithopter")
    assert t.asked[-2:] == ["me Opponent", "right Targets"]
    assert (t.board("me"), t.board("right")) == (["Ornithopter"], ["Gray Ogre"])


def test_hall_of_gemstone() -> None:
    """The player whose upkeep it is chooses, for the lands of everybody, until the turn ends."""
    t = Trio("Hall of Gemstone", "", "", hand="Shock; Healing Salve", lands="2 Plains; 2 Wastes")
    assert t.options(0, "cast", "Healing Salve") and not t.options(0, "cast", "Shock")
    on(t, "left", "PrecombatMain", "red")
    assert t.asked[-1] == "left ChooseWord"
    t.turn_to(0)
    assert t.options(0, "cast", "Shock") and not t.options(0, "cast", "Healing Salve")
    on(t, "right", "PrecombatMain", "green")
    t.turn_to(0)
    assert not t.options(0, "cast", "Shock") and not t.options(0, "cast", "Healing Salve")


def test_damping_engine() -> None:
    """Whoever has more than each of the others, not only more than one of them."""
    t = Trio("Damping Engine", "Memnite; Ornithopter", "", hand="Memnite", lands="2 Plains")
    assert t.options(0, "cast", "Memnite")
    t = Trio("Damping Engine", "Memnite", "", hand="Memnite", lands="2 Plains")
    assert t.options(0, "cast", "Memnite")
    t = Trio("Damping Engine; Ornithopter", "Memnite", "", hand="Memnite", lands="2 Plains")
    assert not t.options(0, "cast", "Memnite")


def test_storage_matrix() -> None:
    """Each in their own untap step, for their own permanents."""
    mine = "Storage Matrix; Hill Giant (tapped); Sol Ring (tapped)"
    t = Trio(mine, "Gray Ogre (tapped); Mind Stone (tapped)", "", active=2, step="End")
    on(t, "me", "Upkeep", "creature")
    assert t.asked == ["me ChooseWord"]
    assert [t.the(n)["tapped"] for n in ("Hill Giant", "Sol Ring", "Gray Ogre")] == [
        False,
        True,
        True,
    ]
    on(t, "left", "Upkeep", "artifact")
    assert t.asked[-1] == "left ChooseWord"
    assert [t.the(n)["tapped"] for n in ("Mind Stone", "Sol Ring", "Gray Ogre")] == [
        False,
        True,
        True,
    ]


def test_diseased_vermin() -> None:
    """Only an opponent whom it has dealt damage to."""
    t = Trio("Diseased Vermin", "", "")
    t.attack_with(("Diseased Vermin", "right"))
    assert t.life() == [20, 20, 19]
    on(t, "me", "PrecombatMain")
    assert t.life() == [20, 20, 18]
    t.attack_with(("Diseased Vermin", "left"))
    assert t.life() == [20, 19, 18]
    on(t, "me", "PrecombatMain", "left")
    assert t.life() == [20, 17, 18]


def test_takklemaggot() -> None:
    """The creature's controller chooses the next one, whoever controls it."""
    t = Trio("", "Memnite", "Hill Giant; Gray Ogre", hand="Takklemaggot; Shock")
    t.act("me", "cast", "Takklemaggot", "Memnite")
    t.act("me", "cast", "Shock", "Memnite", "Gray Ogre")
    assert t.asked[-1] == "left ChooseObjects"
    on(t, "right", "Draw")
    assert (t.size("Gray Ogre"), t.size("Hill Giant"), t.life()) == ("2/1", "3/3", [20, 20, 20])


def test_takklemaggot_without_a_creature() -> None:
    """In the upkeep of the one whose creature it was."""
    t = Trio("", "", "Memnite", hand="Takklemaggot; Shock")
    t.act("me", "cast", "Takklemaggot", "Memnite")
    t.act("me", "cast", "Shock", "Memnite")
    assert t.board("me") == ["Takklemaggot"]
    on(t, "left", "Draw")
    assert t.life() == [20, 20, 20]
    on(t, "right", "Draw")
    assert t.life() == [20, 20, 19]
    on(t, "me", "Draw")
    assert t.life() == [20, 20, 19]


def test_cunning_giant() -> None:
    """A creature of the player it attacks, not of another one."""
    t = Trio("Cunning Giant", "Hill Giant", "Gray Ogre")
    t.attack_with(("Cunning Giant", "left"), picks=("Hill Giant",))
    assert (t.life(), t.board("left")) == ([20, 20, 20], [])
    t = Trio("Cunning Giant", "", "Gray Ogre")
    t.attack_with(("Cunning Giant", "left"))
    assert t.life() == [20, 16, 20]


def test_sorrows_path() -> None:
    """Two blocking creatures of the same opponent, who may be another one than is attacked."""
    t = Trio(
        "Sorrow's Path", "Hill Giant; Memnite", "Wall of Stone; Gray Ogre; Ornithopter", active=1
    )
    attack(t, ("Hill Giant", "right"), ("Memnite", "right"))
    block(t, ("Gray Ogre", "Hill Giant"), ("Wall of Stone", "Memnite"))
    t.act("me", "activate", "Sorrow's Path", "Gray Ogre", "Wall of Stone")
    # It hurts its controller.
    assert t.life() == [18, 20, 20]
    t.until("PostcombatMain")
    # Now the ogre fights the Memnite, and the wall stops the giant.
    assert (t.board("left"), t.board("right")) == (
        ["Hill Giant"],
        ["Gray Ogre", "Ornithopter", "Wall of Stone"],
    )


def test_general_jarkeld() -> None:
    """What blocks one of the attackers blocks the other one."""
    t = Trio("General Jarkeld", "Hill Giant; Memnite", "Gray Ogre; Wall of Stone", active=1)
    attack(t, ("Hill Giant", "right"), ("Memnite", "right"))
    block(t, ("Gray Ogre", "Hill Giant"), ("Wall of Stone", "Memnite"))
    t.act("me", "activate", "General Jarkeld", "Hill Giant", "Memnite")
    t.until("PostcombatMain")
    assert (t.board("left"), t.board("right")) == (["Hill Giant"], ["Gray Ogre", "Wall of Stone"])


def test_piracy() -> None:
    """The lands of all others, for its controller only."""
    t = Trio("", "Volcanic Island", "Taiga", hand="Piracy; Shock", lands="2 Island")
    t.act("me", "cast", "Piracy")
    for land, red in (("Volcanic Island", True), ("Taiga", True)):
        assert bool(t.options(0, "activate", land)) == red
    assert not t.options(1, "activate", "Taiga")
    t.act("me", "cast", "Shock", "right")
    assert t.life() == [20, 20, 18]


def test_trickbind_on_a_trigger() -> None:
    """The source has left: there is no permanent whose abilities can't be activated."""
    t = Trio("", "Festering Goblin; Hill Giant", "", hand="Shock; Trickbind")
    t.turn_to(0)
    t.submit({"Choose": t.options(0, "cast", "Shock")[0]})
    left = ["Festering Goblin", "Hill Giant"]
    while left or not t.view()["stack"]:
        if t.decision()["reason"] == "Priority":
            t.passes()
        else:
            t.answer(left)
    t.act("me", "cast", "Trickbind")
    assert t.size("Hill Giant") == "3/3"


def test_scouts_warning_and_suspend() -> None:
    """A creature card can be suspended when it could be cast, until a creature spell is cast."""
    hand = "Scout's Warning; 2 Durkwood Baloth; Rift Bolt; Memnite"
    t = Trio("", "", "", hand=hand, lands="Plains; 3 Forest; Mountain")
    on(t, "left", "PrecombatMain")
    t.turn_to(0)
    assert not t.options(0, "activate", "Durkwood Baloth")
    t.act("me", "cast", "Scout's Warning")
    t.turn_to(0)
    assert not t.options(0, "activate", "Rift Bolt")
    # That isn't casting a spell, so it can be done again. [CR 702.62a, 116.2f]
    for left in (1, 0):
        t.act("me", "activate", "Durkwood Baloth")
        t.turn_to(0)
        assert len(t.options(0, "activate", "Durkwood Baloth")) == left
    assert [c["counters"] for c in t.zone(0, "exile")] == [{"time": 5}] * 2


def test_scouts_warning_is_used_up() -> None:
    hand = "Scout's Warning; Durkwood Baloth; Memnite"
    t = Trio("", "", "", hand=hand, lands="Plains; 3 Forest")
    on(t, "left", "PrecombatMain")
    t.turn_to(0)
    t.act("me", "cast", "Scout's Warning")
    t.turn_to(0)
    assert t.options(0, "activate", "Durkwood Baloth")
    t.act("me", "cast", "Memnite")
    t.turn_to(0)
    assert not t.options(0, "activate", "Durkwood Baloth")
