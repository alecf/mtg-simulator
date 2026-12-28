"""The last single cards that speak of each player or an opponent, played by three, and those with
what is face down.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import test_rules_lines_about_opponents as six
import test_rules_lines_damage_replaced as five
from test_rules_by_three_directions import Trio

import mtg_sim
from mtg_cards import Parser
from mtg_playtest import script
from mtg_sim import _native

CARDS = five.CARDS | six.CARDS
PARSER = Parser(sorted({*five.KINDS, *six.KINDS}))


def known(name: str) -> None:
    """The engine gets this card, if it doesn't know it."""
    if name not in mtg_sim.card_names():
        types, cost, size, text = CARDS[name]
        power, _, toughness = size.partition("/")
        c = {"name": name, "layout": "normal", "type_line": types, "mana_cost": cost}
        c |= {"oracle_text": text}
        c |= {"power": power, "toughness": toughness} if toughness else {}
        _native.add_cards(f"[{PARSER.card(c)}]")


def trio(*boards: str, hand: str = "", **more: str | int) -> Trio:
    said = "\n".join([*boards, hand])
    for name in CARDS:
        if name in said:
            known(name)
    return Trio(*boards, hand=hand, **more)  # type: ignore[arg-type]


def test_nihiloor() -> None:
    """For each opponent another creature, and a target that isn't stronger."""
    t = trio(
        "Hill Giant; Memnite",
        "Craw Wurm; Goblin Piker",
        "Ornithopter; Serra Angel",
        hand="Nihiloor",
    )
    t.act("me", "cast", "Nihiloor", "Hill Giant", "Memnite", "Goblin Piker", "Ornithopter")
    assert t.board("me") == ["Goblin Piker", "Hill Giant", "Memnite", "Nihiloor", "Ornithopter"]
    assert (t.board("left"), t.board("right")) == (["Craw Wurm"], ["Serra Angel"])


def test_ice_cave() -> None:
    """The player of the spell can't pay, and one of the others is enough."""
    t = trio("", "Ice Cave", "", hand="Shock")
    t.act("me", "cast", "Shock", "left", "no", "yes")
    assert t.life() == [20, 20, 20]
    assert t.asked[-2:] == ["left MayPay", "right MayPay"]


def test_whims_of_the_fates() -> None:
    """Each loses one pile of three, and nothing else."""
    t = trio("Hill Giant", "Memnite", "Craw Wurm", hand="Whims of the Fates", lands="6 Mountain")
    t.act("me", "cast", "Whims of the Fates", "Hill Giant", "Mountain", "Memnite", "Craw Wurm")
    left = [len(t.zone(p, "board")) for p in range(3)]
    # Piles of two, none and five; and for the others of one, none and six.
    assert left[0] in (5, 7, 2) and left[1] in (6, 7, 1) and left[2] in (6, 7, 1)
    assert left != [7, 7, 7]


def test_false_cure() -> None:
    t = trio("", "", "", hand="False Cure; Healing Salve")
    t.act("me", "cast", "False Cure")
    t.act("me", "cast", "Healing Salve", "mode 1", "right")
    assert t.life() == [20, 20, 17]


def test_sands_of_time() -> None:
    t = trio("Sands of Time", "Hill Giant (tapped); Memnite", "Craw Wurm", active=1, step="Upkeep")
    t.until("PrecombatMain")
    tapped = {n: t.the(n)["tapped"] for n in ("Hill Giant", "Memnite", "Craw Wurm")}
    assert tapped == {"Hill Giant": False, "Memnite": True, "Craw Wurm": False}


def test_keldon_twilight() -> None:
    t = trio("Keldon Twilight", "Hill Giant", "Craw Wurm", active=1)
    t.until("End")
    t.until("Cleanup") if t.view()["stack"] else None
    t.until("Upkeep")
    assert (t.board("left"), t.board("right")) == ([], ["Craw Wurm"])


def test_infernal_denizen() -> None:
    """One opponent, who chooses."""
    t = trio("Infernal Denizen; Hill Giant", "", "", step="Upkeep", lands="6 Island")
    t.until("PrecombatMain", "right", "Hill Giant")
    assert (t.board("me"), t.board("right")) == (["Infernal Denizen"], ["Hill Giant"])


def test_land_equilibrium() -> None:
    """Only those of an opponent with as many lands."""
    t = trio("", "Land Equilibrium", "", hand="Maze of Ith")
    t.act("me", "play", "Maze of Ith", "Maze of Ith")
    assert t.lands() == [20, 20, 20]


def test_smoke_teller() -> None:
    known("Smoke Teller")
    (test,) = script.tests_in("""- Smoke Teller
        me: Smoke Teller
        opp hand: Battering Craghorn
        start: opp main
        opp cast Battering Craghorn #2
        activate Smoke Teller
    """)
    t = script.Table(test)
    for line in t.lines:
        t.do(line)
    assert "Battering Craghorn" in str(t.view(0))


def test_admiral_beckett_brass() -> None:
    """Only what is controlled by the player whom three Pirates have hit."""
    crew = ["Admiral Beckett Brass", "Daring Saboteur", "Dire Fleet Captain"]
    t = trio("; ".join(crew), "Craw Wurm; Memnite", "Serra Angel")
    t.attack_with(*((c, "left") for c in crew), picks=("no",))
    t.until("End", "Craw Wurm")
    assert t.board("me") == sorted([*crew, "Craw Wurm"])
    assert (t.board("left"), t.board("right")) == (["Memnite"], ["Serra Angel"])


def test_admiral_beckett_brass_hits_two() -> None:
    """Three Pirates, but not one player."""
    crew = ["Admiral Beckett Brass", "Daring Saboteur", "Dire Fleet Captain"]
    t = trio("; ".join(crew), "Memnite", "Ornithopter")
    t.attack_with((crew[0], "left"), (crew[1], "right"), (crew[2], "left"), picks=("no",))
    t.until("End")
    assert (t.board("left"), t.board("right")) == (["Memnite"], ["Ornithopter"])


def test_echo_chamber() -> None:
    """The opponent who is chosen chooses the target among what they control."""
    t = trio("Echo Chamber", "Craw Wurm; Memnite", "Serra Angel; Ornithopter")
    t.act("me", "activate", "Echo Chamber", "right", "Serra Angel")
    assert t.board("me") == ["Echo Chamber", "Serra Angel"]
    assert "right Targets" in t.asked


def test_doomsday_confluence() -> None:
    """Each player sacrifices, and each opponent discards."""
    t = trio("Hill Giant", "Craw Wurm", "Ornithopter; Serra Angel", hand="Doomsday Confluence")
    t.act("me", "cast", "Doomsday Confluence", "1", "Mode 1")
    assert (t.board("me"), t.board("left"), t.board("right")) == ([], [], ["Ornithopter"])
