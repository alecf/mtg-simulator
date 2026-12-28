"""Cards of a reader's part, played: what must happen, and right after it what must not. What is
expected comes from the Oracle text and the rules."""

from __future__ import annotations

import json
import re
from typing import Any

import pytest
from several_players import Asks, Several, side

from mtg_playtest import script
from mtg_playtest.script import Wrong
from mtg_playtest.session import variant

PLAYER = r"p(\d)"


class Play(Several):
    """Follows lines like those of `script.GUIDE`, with p0, p1, ... for as many players as there are.

    p1 hand: Shock          a zone, `life` or `lands` of a player; without a word, the battlefield
    start: p1 upkeep        instead of p0's main phase
    p1 cast Shock -> p0     also `activate X #2`, `play X`; with ` ...` it stays on the stack
    attack X at p1; Y at p2 | Z blocks X -> picks
    to p1 upkeep -> picks   `to end` is the next one of anybody
    = asked May             what was asked, and what could be chosen, since the last line without =
    = life 20 17 20         = p1 hand Shock      = X 3/3      = p1 cant cast X
    """

    def __init__(self, text: str) -> None:
        zones: dict[int, dict[str, Any]] = {}
        active, step, led = 0, "main", None
        lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
        while lines:
            if m := re.fullmatch(r"start: (?:p(\d) )?(\w+)", lines[0]):
                active, step = int(m[1] or 0), m[2]
            elif m := re.fullmatch(r"p(\d)(?: (\w+))?:(.*)", lines[0]):
                zones.setdefault(int(m[1]), {})[m[2] or "board"] = m[3].strip()
            else:
                break
            led = "Commander" if "(commander)" in lines.pop(0) else led
        sides = []
        for p in range(max(2, *(n + 1 for n in zones))):
            z = zones.get(p, {})
            more: dict[str, Any] = {"life": int(z.pop("life"))} if "life" in z else {}
            if "lands" in z:
                more["lands"] = script.listed(z.pop("lands"))
            sides.append(side(**z, **more))
        super().__init__(*sides, active=active, step=step, commander=led)  # type: ignore[arg-type]
        self.lines = lines
        self.now = ""

    def go_on(self) -> None:
        for line in self.lines:
            self.now = line
            self.check(line[2:]) if line.startswith("= ") else self.do(line)
        self.whole._game.check_invariants()

    def fits(self, wanted: str, pick: Any, cards: dict[int, Any], me: int) -> bool:
        if wanted in ("kicked", "alt"):  # Whatever its number is.
            word = {"kicked": "OptionalCost", "alt": "AlternativeCost"}[wanted]
            return word in json.dumps(pick)
        return super().fits(wanted, pick, cards, me)

    def answer(self, picks: list[str]) -> None:
        paid = self.game.autotap()
        self.submit(json.loads(paid)) if paid else super().answer(picks)

    def turn_to(self, player: int) -> None:
        for _ in self.players:
            d = self.decision()
            if d is None or d["reason"] != "Priority" or d["decider"] == player:
                break
            self.passes()

    def do(self, line: str) -> None:
        self.asked = []
        hold = line.endswith(" ...")
        what, _, given = line.removesuffix(" ...").partition(" -> ")
        picks = [p.strip() for p in given.split(";") if p.strip()]
        if m := re.fullmatch(r"(?:p(\d) )?(cast|activate|play) (.+?)(?: #(\d+))?", what):
            self.act(int(m[1] or 0), m[2], m[3], picks, int(m[4] or 1) - 1, hold)
        elif what == "resolve":
            self.resolve(*picks)
        elif what == "one":  # Only what is on top of the stack.
            n = len(self.view()["stack"])
            while len(self.view()["stack"]) >= n:
                self.passes()
                self.announce(picks)
            assert not picks, picks
        elif m := re.fullmatch(r"to (?:p(\d) )?(\w+)", what):
            self.until(m[2], *picks, active=int(m[1]) if m[1] else None)
        elif m := re.fullmatch(r"attack (.+?)(?: \| (.+))?", what):
            whom = [x.partition(" at ")[::2] for x in script.listed(m[1])]
            blocks = [x.partition(" blocks ")[::2] for x in script.listed(m[2] or "")]
            if hold:
                self.declare(whom, picks)
            else:
                self.attacks(dict(whom), *picks, blocks=dict(blocks))
        else:
            raise Wrong(f"unknown: {line}")

    def declare(self, whom: list[tuple[str, str]], picks: list[str]) -> None:
        """Only until they attack, and until what triggers then has resolved."""
        while (d := self.decision()) is not None and d["reason"] != "Attackers":
            self.passes() if d["reason"] == "Priority" else self.answer(picks)
        used: list[int] = []
        pairs = []
        for name, at in whom:
            used.append(self.free(name, used)["id"])
            m = re.fullmatch(PLAYER, at)
            pairs.append([used[-1], {"Player": int(m[1])} if m else {"Object": self.the(at)["id"]}])
        self.answer_exactly({"Attack": pairs}, "attack like that")
        self.resolve(*picks)

    def check(self, line: str) -> None:
        if m := re.fullmatch(r"(asked|unasked) (.+)", line):  # As this line's last action went on.
            if any(m[2].lower() in a.lower() for a in self.asked) != (m[1] == "asked"):
                raise Wrong(f"asked: {self.asked}")
        elif m := re.fullmatch(r"life ([-\d ]+)", line):
            script.expect(self.life(), [int(n) for n in m[1].split()])
        elif m := re.fullmatch(r"(?:p(\d) )?(cast|activate) (.+?)(?: #(\d+))? targets (.+)", line):
            self.targets(int(m[1] or 0), m[2], m[3], int(m[4] or 1) - 1, m[5])
        elif m := re.fullmatch(r"p(\d) (can|cant) (cast|activate|play|attack) (.+)", line):
            self.can(int(m[1]), m[2] == "can", m[3], m[4])
        elif (m := re.fullmatch(r"p(\d) (\w+)(?: (.+))?", line)) and not self.named(
            line.rpartition(" ")[0]
        ):
            self.player(int(m[1]), m[2], m[3] or "")
        else:
            self.permanent(line)

    def targets(self, player: int, verb: str, name: str, nth: int, wanted: str) -> None:
        if len(self.players) == 2:
            return super().targets(player, verb, name, nth, wanted)
        t = self.copy()
        t.turn_to(player)
        t.submit({"Choose": t.options(player, verb, name)[nth]})
        while (d := t.decision())["reason"] != "Targets":
            t.answer([])
        cards = t.cards(player)
        found = [variant(e) for e in d["kind"]["Select"]["from"]]
        got = [f"p{v}" if k == "Player" else script.name_of(cards[v]) for k, v in found]
        script.compare(got, script.listed(wanted))
        return None

    def can(self, player: int, yes: bool, verb: str, name: str) -> None:
        if verb != "attack":
            return super().can(player, yes, verb, name)
        t = self.copy()
        name, _, at = name.partition(" at ")
        thing, m = self.the(name)["id"], re.fullmatch(PLAYER, at)
        whom = {"Player": int(m[1])} if m else {"Object": self.the(at)["id"]} if at else None
        while (d := t.decision()) is not None and d["reason"] != "Attackers":
            if d["reason"] == "Priority" and t.view()["step"] in ("PostcombatMain", "End"):
                break
            t.passes() if d["reason"] == "Priority" else t.answer([])
        found = d is not None and d["reason"] == "Attackers"
        can = found and any(
            a == thing and whom in (None, b) for a, b in d["kind"]["Attack"]["pairs"]
        )
        if can != yes:
            raise Wrong(f"it {'can' if can else 'cannot'}")
        return None

    def copy(self) -> Play:
        t = object.__new__(Play)
        t.whole, t.players, t.asked, t.lines = self.whole, self.players, [], []
        t.session = object.__new__(Asks)  # type: ignore[assignment]
        t.session._game = self.game.copy()
        return t


def play(text: str) -> None:
    for part in re.split(r"(?m)^\s*---.*$", text):
        t = Play(part)
        try:
            t.go_on()
        except Exception as e:
            asked = "\n    ".join(t.asked[-8:])
            log = "\n".join(str(t.game.log()).splitlines()[-1:])[-1500:]
            raise AssertionError(f"`{t.now}`: {type(e).__name__} {e}\n    {asked}\n{log}") from None


# ---- Two players ----

ALONE = {
    "Adipose Offspring": """
        p0: Yargle, Glutton of Urborg
        p0 hand: Adipose Offspring
        p0 cast Adipose Offspring -> alt 2
        = p0 graveyard Yargle, Glutton of Urborg
        = p0 count Alien 4
        = Alien 2/2
        --- not for its emerge cost
        p0: Yargle, Glutton of Urborg
        p0 hand: Adipose Offspring
        p0 cast Adipose Offspring
        = p0 count Alien 2
    """,
    "In Search of Greatness": """
        p0: In Search of Greatness; Centaur Courser
        p0 hand: Hill Giant; Runeclaw Bear
        start: p1 end
        to p0 upkeep -> Hill Giant
        = p0 board In Search of Greatness; Centaur Courser; Hill Giant
        = p0 untapped 20
        = unasked ChooseObjects
        --- its own mana value doesn't count, and without a spell that fits, scry
        p0: In Search of Greatness
        p0 hand: Hill Giant; Centaur Courser
        start: p1 end
        to p0 upkeep
        = p0 hand Hill Giant; Centaur Courser
        = asked ChooseObjects
    """,
    "Sword of Once and Future": """
        p0: Runeclaw Bear; Sword of Once and Future (on Runeclaw Bear)
        p0 graveyard: Shock; Divination
        attack Runeclaw Bear at p1 -> Wastes; Wastes; Shock; p1
        = life 20 14
        = p0 graveyard Divination; Wastes; Wastes
        = p0 exile Shock
        = Runeclaw Bear 4/4
        --- not without damage to a player
        p0: Runeclaw Bear; Sword of Once and Future (on Runeclaw Bear)
        p1: Hill Giant
        p0 graveyard: Shock
        attack Runeclaw Bear at p1 | Hill Giant blocks Runeclaw Bear
        = p0 graveyard Shock
        = life 20 20
    """,
    "Merfolk Falconer": """
        p0: Merfolk Falconer
        p0 hand: Burst Lightning; Shock
        p0 cast Burst Lightning -> kicked; p1
        = asked ChooseObjects
        = life 20 16
        p0 cast Shock -> p1
        = unasked ChooseObjects
    """,
    "Explosive Welcome": """
        p0 hand: Explosive Welcome
        p1: Serra Angel; Hill Giant
        p0 lands: 8 Mountain
        p0 cast Explosive Welcome -> Serra Angel; Hill Giant
        = p1 board none
        = life 20 20
        --- the same one can't be both
        p0 hand: Explosive Welcome
        p0 cast Explosive Welcome -> p1; p0
        = life 17 15
    """,
    "Hunter's Bow": """
        p0: Hill Giant
        p1: Serra Angel; Runeclaw Bear
        p0 hand: Hunter's Bow
        p0 cast Hunter's Bow -> Hill Giant; Runeclaw Bear
        = p1 board Serra Angel
        = Hill Giant has Reach
        = Hill Giant has Ward
        = Hill Giant damage 0
        --- nobody has to be dealt damage
        p0: Hill Giant
        p1: Runeclaw Bear
        p0 hand: Hunter's Bow
        p0 cast Hunter's Bow -> Hill Giant; none
        = Hill Giant has Reach
        = Runeclaw Bear damage 0
    """,
    "Champion's Victory": """
        start: p1 main
        p0 hand: Champion's Victory
        p1: Hill Giant; Serra Angel
        = p0 cant cast Champion's Victory
        attack Hill Giant at p0 ...
        p0 cast Champion's Victory -> Hill Giant
        = p1 hand Hill Giant
        = p1 board Serra Angel
        to p1 blocks
        = p0 cant cast Champion's Victory
    """,
    "Ugin's Binding": """
        p0 graveyard: Ugin's Binding
        p0 hand: Meteor Golem; Darksteel Colossus
        p1: Hill Giant; Serra Angel
        p0 cast Meteor Golem -> yes
        = p1 hand Hill Giant; Serra Angel
        = p0 exile Ugin's Binding
        --- mana value 6, or not colorless
        p0 graveyard: Ugin's Binding
        p0 hand: Wurmcoil Engine; Siege Wurm
        p1: Hill Giant
        p0 cast Wurmcoil Engine
        p0 cast Siege Wurm
        = p1 board Hill Giant
        = p0 graveyard Ugin's Binding
    """,
    "Induced Amnesia": """
        p0 hand: Induced Amnesia; Demystify
        p1 hand: Hill Giant; Shock
        p0 cast Induced Amnesia -> p1
        = p1 hand Wastes; Wastes
        p0 cast Demystify -> Induced Amnesia
        = p1 hand Wastes; Wastes; Hill Giant; Shock
        --- only if it goes to the graveyard
        p0 hand: Induced Amnesia; Disperse
        p1 hand: Hill Giant
        p0 cast Induced Amnesia -> p1
        p0 cast Disperse -> Induced Amnesia
        = p1 hand Wastes
        = p0 hand Induced Amnesia
    """,
    "Wormfang Behemoth": """
        p0 hand: Wormfang Behemoth; Hill Giant; Shock; Disperse
        p1 hand: Path to Exile
        p0 cast Wormfang Behemoth
        = p0 hand none
        = p0 exile Hill Giant; Shock; Disperse
        p1 cast Path to Exile -> Wormfang Behemoth
        = p0 hand Hill Giant; Shock; Disperse
        = p0 exile Wormfang Behemoth
    """,
    "Wail of the Forgotten": """
        p0 hand: Wail of the Forgotten
        p0 graveyard: 7 Hill Giant; Shock
        p1: Serra Angel
        p1 hand: Runeclaw Bear
        p0 cast Wail of the Forgotten -> mode 1; Serra Angel
        = p1 hand Runeclaw Bear; Serra Angel
        --- eight permanent cards
        p0 hand: Wail of the Forgotten
        p0 graveyard: 8 Hill Giant
        p0 library: Shock; Island; Shock
        p1: Serra Angel
        p1 hand: Runeclaw Bear
        p0 cast Wail of the Forgotten -> mode 1; mode 2; mode 3; Serra Angel; p1; Runeclaw Bear; Shock
        = p1 hand Serra Angel
        = p0 hand Shock
        = p0 graveyard 8 Hill Giant; Wail of the Forgotten; Island; Shock
    """,
    "Bramble Familiar": """
        p0 hand: Bramble Familiar
        p0 library: Shock; Island; Hill Giant; Honor of the Pure; Shock; Shock; Divination; Serra Angel
        p0 cast Fetch Quest -> Honor of the Pure
        = p0 board Honor of the Pure
        = p0 exile Bramble Familiar
        = p0 graveyard Shock; Island; Hill Giant; Shock; Shock; Divination
        p0 cast Bramble Familiar
        = p0 board Honor of the Pure; Bramble Familiar
        = p0 cant activate Bramble Familiar
        --- a card in hand is needed to take it back
        p0: Bramble Familiar
        p0 hand: Shock
        p0 activate Bramble Familiar #1
        = p0 hand Bramble Familiar
        = p0 graveyard Shock
    """,
    "Showstopping Surprise": """
        p0: Hill Giant; Runeclaw Bear
        p1: Runeclaw Bear; Serra Angel
        p0 hand: Showstopping Surprise
        p0 cast Showstopping Surprise -> Hill Giant
        = p0 board Hill Giant
        = p1 board Serra Angel
        = Serra Angel damage 3
        = Hill Giant damage 0
        = life 20 20
    """,
    "Cryptek": """
        p0: Cryptek; Ornithopter
        p0 hand: 2 Smash to Smithereens
        p0 activate Cryptek -> Ornithopter
        p0 cast Smash to Smithereens -> Ornithopter
        = Ornithopter tapped
        = p0 graveyard Smash to Smithereens
        p0 cast Smash to Smithereens -> Ornithopter
        = p0 board Cryptek
        = p0 graveyard 2 Smash to Smithereens; Ornithopter
    """,
    "Gallifrey Stands": """
        p0: Mirror Gallery; 12 The Tenth Doctor
        p0 hand: Gallifrey Stands
        p0 graveyard: The Tenth Doctor; Hill Giant
        p0 cast Gallifrey Stands
        = p0 hand The Tenth Doctor
        = p0 graveyard Hill Giant
        to p0 upkeep -> The Tenth Doctor
        = p1 lost
        --- twelve are too few
        p0: Gallifrey Stands; Mirror Gallery; 11 The Tenth Doctor
        p0 hand: The Tenth Doctor; Hill Giant
        start: p1 end
        to p0 upkeep -> The Tenth Doctor
        = p0 count The Tenth Doctor 12
        = life 20 20
    """,
    "Ruin in Their Wake": """
        p0 hand: Ruin in Their Wake
        p0 library: Shock; Island; Wastes
        p0 cast Ruin in Their Wake -> Island
        = p0 hand Island
        = p0 untapped 18
        --- with Wastes
        p0: Wastes
        p0 hand: Ruin in Their Wake
        p0 library: Shock; Mountain
        p0 cast Ruin in Their Wake -> Mountain; yes
        = p0 hand none
        = p0 untapped 19
    """,
    "Tony Stark": """
        p0: Tony Stark
        p0 library: Shock; Ornithopter; Island; Shock; Hill Giant
        p0 activate Tony Stark #1 -> Ornithopter
        = p0 hand Ornithopter
        = p0 top Hill Giant
        --- the other side
        p0: Tony Stark
        p0 hand: Bonesplitter; Ornithopter
        p0 activate Tony Stark #2
        = The Invincible Iron Man 5/5
        to p0 combat -> Bonesplitter
        = The Invincible Iron Man 7/5
        = p0 hand Ornithopter
        --- one that is no Equipment
        p0: Tony Stark
        p0 hand: Ornithopter
        p0 activate Tony Stark #2
        to p0 combat -> Ornithopter
        = p0 board Ornithopter; The Invincible Iron Man
        = The Invincible Iron Man 5/5
    """,
    "Concealing Curtains": """
        p0: Concealing Curtains
        p1 hand: Island; Hill Giant
        p1 library: Shock
        p0 activate Concealing Curtains -> p1; Hill Giant
        = Revealing Eye 3/4
        = p1 hand Island; Shock
        = p1 graveyard Hill Giant
        --- nothing chosen, nothing drawn
        p0: Concealing Curtains
        p1 hand: Island; Hill Giant
        p0 activate Concealing Curtains -> p1; none
        = p1 hand Island; Hill Giant
    """,
    "Oildeep Gearhulk": """
        p0 hand: Oildeep Gearhulk
        p1 hand: Island; Hill Giant
        p1 library: Shock
        p0 cast Oildeep Gearhulk -> p1; Island
        = p1 hand Hill Giant; Shock
        --- nothing chosen
        p0 hand: Oildeep Gearhulk
        p1 hand: Island
        p0 cast Oildeep Gearhulk -> p1; none
        = p1 hand Island
    """,
    "River's Grasp": """
        p0 lands: 4 Island
        p0 hand: River's Grasp
        p1: Hill Giant
        p1 hand: Shock
        p0 cast River's Grasp -> Hill Giant; p1
        = p1 hand Hill Giant; Shock
        --- only black mana
        p0 lands: 4 Swamp
        p0 hand: River's Grasp
        p1: Hill Giant
        p1 hand: Shock; Island
        p0 cast River's Grasp -> Hill Giant; p1; Shock
        = p1 board Hill Giant
        = p1 hand Island
    """,
    "Psychic Miasma": """
        p0 hand: Psychic Miasma
        p1 hand: Island
        p0 cast Psychic Miasma -> p1
        = p0 hand Psychic Miasma
        --- a nonland card
        p0 hand: Psychic Miasma
        p1 hand: Shock
        p0 cast Psychic Miasma -> p1
        = p0 graveyard Psychic Miasma
        --- nothing at all
        p0 hand: Psychic Miasma
        p0 cast Psychic Miasma -> p1
        = p0 graveyard Psychic Miasma
    """,
    "Dryad Greenseeker": """
        p0: Dryad Greenseeker
        p0 library: Island; Shock
        p0 activate Dryad Greenseeker -> yes
        = p0 hand Island
        --- no land
        p0: Dryad Greenseeker
        p0 library: Shock
        p0 activate Dryad Greenseeker
        = p0 hand none
        = unasked May
    """,
    "Frost Augur": """
        p0: Frost Augur
        p0 lands: Snow-Covered Island; Island
        p0 library: Snow-Covered Forest
        p0 activate Frost Augur -> yes
        = p0 hand Snow-Covered Forest
        = p0 untapped 1
        --- needs snow mana, and a snow card
        p0: Frost Augur
        p0 lands: 2 Island
        = p0 cant activate Frost Augur
        --- a card that isn't snow
        p0: Frost Augur
        p0 lands: Snow-Covered Island
        p0 library: Island
        p0 activate Frost Augur
        = p0 hand none
    """,
    "Ego Drain": """
        p0 hand: Ego Drain; Hill Giant
        p1 hand: Island; Shock
        p0 cast Ego Drain -> p1; Shock
        = p1 hand Island
        = p0 exile Hill Giant
        --- with a Faerie
        p0: Spellstutter Sprite
        p0 hand: Ego Drain; Hill Giant
        p1 hand: Shock
        p0 cast Ego Drain -> p1
        = p1 hand none
        = p0 hand Hill Giant
    """,
    "Cloven Casting": """
        p0: Cloven Casting
        p0 hand: Lightning Helix; Shock
        p0 cast Lightning Helix -> p1; yes; p1
        = life 26 14
        = p0 untapped 17
        p0 cast Shock -> p1
        = life 26 12
    """,
    "Archmage of Echoes": """
        p0: Archmage of Echoes
        p0 hand: Faerie Miscreant; Hill Giant
        p0 cast Faerie Miscreant
        = p0 count Faerie Miscreant 2
        p0 cast Hill Giant
        = p0 count Hill Giant 1
        --- not an instant that is a Faerie
        p0: Archmage of Echoes
        p1: Hill Giant
        p0 hand: Peppersmoke
        p0 cast Peppersmoke -> Hill Giant
        = Hill Giant 2/2
    """,
    "Endless Evil": """
        p0: Hill Giant; Endless Evil (on Hill Giant)
        start: p1 end
        to p0 upkeep
        = p0 count Hill Giant 2
        = p0 count token 1
        --- a Horror dies
        p0: Phyrexian Rager; Endless Evil (on Phyrexian Rager)
        p0 hand: Shock
        p0 cast Shock -> Phyrexian Rager
        = p0 hand Endless Evil
        --- one that is none
        p0: Runeclaw Bear; Endless Evil (on Runeclaw Bear)
        p0 hand: Shock
        p0 cast Shock -> Runeclaw Bear
        = p0 hand none
        = p0 graveyard Runeclaw Bear; Endless Evil; Shock
    """,
    "Unyaro Griffin": """
        p0: Unyaro Griffin
        p1 hand: Shock
        p1 cast Shock -> p0 ...
        p0 activate Unyaro Griffin -> Shock
        = life 20 20
        = p0 graveyard Unyaro Griffin
        --- not a green one
        p0: Unyaro Griffin
        p1 hand: Giant Growth
        p1: Runeclaw Bear
        p1 cast Giant Growth -> Runeclaw Bear ...
        = p0 cant activate Unyaro Griffin
    """,
    "Origin of the Avengers": """
        p0: Runeclaw Bear
        p0 hand: Origin of the Avengers; Hill Giant
        p0 cast Origin of the Avengers
        to p0 main
        = p0 hand Hill Giant; Wastes; Wastes
        to p0 main
        = Runeclaw Bear 3/3
        = p0 graveyard Origin of the Avengers
        --- a Hero instead of the card
        p0: Origin of the Avengers (lore 1)
        p0 hand: Tony Stark
        start: p1 end
        to p0 main -> Tony Stark
        = p0 board Origin of the Avengers; Tony Stark
        = p0 hand Wastes
    """,
    "Test of Talents": """
        p1 hand: 2 Shock; Hill Giant
        p1 library: Shock; Island; Shock
        p1 graveyard: Shock
        p0 hand: Test of Talents
        p1 cast Shock -> p0 ...
        p0 cast Test of Talents -> Shock; Shock; Shock; Shock; Shock; Shock
        = life 20 20
        = p1 exile 5 Shock
        = p1 count land 20
        = p1 graveyard none
        = p1 library 20
        --- some can stay
        p1 hand: 2 Shock
        p0 hand: Test of Talents
        p1 cast Shock -> p0 ...
        p0 cast Test of Talents -> Shock; none
        = p1 hand Shock
    """,
    "Omo, Queen of Vesuva": """
        p0: Runeclaw Bear
        p0 hand: Omo, Queen of Vesuva
        p1: Mutavault
        p0 cast Omo, Queen of Vesuva -> Mutavault; Runeclaw Bear
        = Mutavault is Island
        = Mutavault is Gate
        = Runeclaw Bear is Goblin
        = Runeclaw Bear is Bear
        = Omo, Queen of Vesuva isnt Goblin
        --- of neither
        p0 hand: Omo, Queen of Vesuva
        p0 cast Omo, Queen of Vesuva -> none; none
        = Omo, Queen of Vesuva everything 0
    """,
    "Chandra, Flame's Fury": """
        p0: Chandra, Flame's Fury (loyalty 8)
        p1: Hill Giant; Serra Angel
        p0: Chandra, Flame's Fury (loyalty 8); Runeclaw Bear
        p0 activate Chandra, Flame's Fury #3 -> p1
        = life 20 10
        = p1 board none
        = p0 board Runeclaw Bear
        --- four and two
        p0: Chandra, Flame's Fury (loyalty 4)
        p1: Serra Angel; Hill Giant
        p0 activate Chandra, Flame's Fury #2 -> Serra Angel
        = life 20 18
        = p1 board Hill Giant
        = Chandra, Flame's Fury loyalty 2
    """,
    "Carnival": """
        p0 hand: Carnival
        p1: Runeclaw Bear; Llanowar Elves
        p0 cast Carnival -> Llanowar Elves
        = life 20 19
        = p1 board Runeclaw Bear
        --- the other half
        p0 hand: Carnival
        p1 hand: Shock; Hill Giant; Island
        p0 cast Carnage -> p1; Shock; Hill Giant
        = life 20 17
        = p1 hand Island
    """,
    "Rakdos Roustabout": """
        p0: Rakdos Roustabout
        p1: Hill Giant
        attack Rakdos Roustabout at p1 | Hill Giant blocks Rakdos Roustabout
        = life 20 19
        --- unblocked
        p0: Rakdos Roustabout
        p1: Hill Giant
        attack Rakdos Roustabout at p1
        = life 20 17
    """,
    "Burning Vengeance": """
        p0: Burning Vengeance
        p0 graveyard: Firebolt
        p0 hand: Shock
        p0 cast Firebolt -> p1; p1
        = life 20 16
        p0 cast Shock -> p1
        = life 20 14
    """,
    "Saavik, Stoic Student": """
        start: p1 main
        p0: Llanowar Elves; Goblin Piker
        p0 hand: Saavik, Stoic Student
        p1: Colossal Dreadmaw; Hill Giant
        attack Colossal Dreadmaw at p0 ...
        p0 cast Saavik, Stoic Student -> Colossal Dreadmaw
        = p1 board Hill Giant
        = Hill Giant damage 0
        --- nobody fights
        p0 hand: Saavik, Stoic Student
        p1: Hill Giant
        p0 cast Saavik, Stoic Student
        = Hill Giant damage 0
    """,
    "The End": """
        p0 hand: The End
        p1: 2 Runeclaw Bear; Hill Giant
        p1 hand: 2 Runeclaw Bear; Shock
        p1 graveyard: Runeclaw Bear
        p1 library: Island; Runeclaw Bear
        p0 cast The End -> Runeclaw Bear; Runeclaw Bear; Runeclaw Bear; Runeclaw Bear; Runeclaw Bear
        = p1 board Runeclaw Bear; Hill Giant
        = p1 exile 5 Runeclaw Bear
        = p0 untapped 16
        = p1 library 19
        --- cheaper with little life
        p0 hand: The End
        p0 life: 5
        p1: Hill Giant
        p0 cast The End -> Hill Giant
        = p0 untapped 18
        --- not with six
        p0 hand: The End
        p0 life: 6
        p0 lands: 2 Swamp
        p1: Hill Giant
        = p0 cant cast The End
    """,
    "Hour of Eternity": """
        p0 hand: Hour of Eternity
        p0 graveyard: Serra Angel; Llanowar Elves; Hill Giant
        p0 lands: 12 Island
        p0 cast Hour of Eternity -> 2; Serra Angel; Llanowar Elves
        = Serra Angel 4/4
        = Llanowar Elves 4/4
        = Llanowar Elves is Zombie
        = Llanowar Elves isnt Elf
        = Llanowar Elves is Black
        = Llanowar Elves isnt Green
        = Serra Angel has Flying
        = p0 count token 2
        = p0 exile Serra Angel; Llanowar Elves
        = p0 graveyard Hill Giant; Hour of Eternity
        --- nothing in the graveyard
        p0 hand: Hour of Eternity
        p0 graveyard: Shock
        p0 cast Hour of Eternity
        = p0 count token 0
    """,
    "The Rise of Sozin": """
        p0: Hill Giant
        p0 hand: The Rise of Sozin
        p1: Serra Angel
        p1 hand: Shock; Runeclaw Bear
        p1 graveyard: Shock
        p1 library: Island; Island; 2 Shock
        p0 cast The Rise of Sozin
        = p0 board The Rise of Sozin
        = p1 board none
        to p0 main -> p1; Shock; Shock; Shock; Shock; Shock
        = p1 exile 4 Shock
        to p0 main
        = Fire Lord Sozin 5/5
        --- the back
        p0: The Rise of Sozin (transformed)
        p1 graveyard: Serra Angel; Hill Giant; Llanowar Elves; Shock
        p0 graveyard: Runeclaw Bear
        attack Fire Lord Sozin at p1 -> yes; 5; Hill Giant; Llanowar Elves
        = p0 board Fire Lord Sozin; Hill Giant; Llanowar Elves
        = life 20 15
        --- six is more than five
        p0: The Rise of Sozin (transformed)
        p1 graveyard: Serra Angel; Llanowar Elves
        attack Fire Lord Sozin at p1 -> yes; 4; Llanowar Elves
        = p1 graveyard Serra Angel
    """,
    "The Stone Brain": """
        p0: The Stone Brain
        p1 hand: 2 Shock; Island
        p1 library: Hill Giant; 3 Shock
        p0 activate The Stone Brain -> p1; Shock; Shock; Shock; Shock; Shock
        = p0 exile The Stone Brain
        = p1 exile 4 Shock
        --- only as a sorcery
        start: p0 end
        p0: The Stone Brain
        = p0 cant activate The Stone Brain
    """,
    "Reap Intellect": """
        p0 hand: Reap Intellect
        p0 lands: 6 Underground Sea
        p1: Hill Giant
        p1 hand: Shock; Hill Giant; Island; Serra Angel
        p1 library: Shock; Island; Hill Giant; Serra Angel
        p1 graveyard: Hill Giant
        p0 cast Reap Intellect -> 2; p1; Shock; Hill Giant; Shock; Shock; Hill Giant; Hill Giant
        = p1 exile 2 Shock; 3 Hill Giant
        = p1 hand Island; Serra Angel
        = p1 board Hill Giant
        --- X is 0
        p0 hand: Reap Intellect
        p0 lands: 4 Underground Sea
        p1 hand: Shock
        p0 cast Reap Intellect -> p1
        = p1 hand Shock
    """,
    "Invasive Surgery": """
        p0 hand: Invasive Surgery
        p0 graveyard: Island; Hill Giant; Shock; Divination
        p1 hand: 2 Divination
        p1 library: Divination
        p1 graveyard: Divination
        start: p1 main
        p1 cast Divination ...
        p0 cast Invasive Surgery -> Divination; Divination; Divination; Divination; Divination
        = p1 exile 4 Divination
        = p1 hand none
        --- three types
        p0 hand: Invasive Surgery
        p0 graveyard: Island; Hill Giant; Shock
        p1 hand: 2 Divination
        start: p1 main
        p1 cast Divination ...
        p0 cast Invasive Surgery -> Divination
        = p1 hand Divination
        = p1 graveyard Divination
    """,
    "Crumble to Dust": """
        p0 hand: Crumble to Dust
        p1: 2 Mutavault
        p1 hand: Mutavault
        p1 library: Mutavault; Island
        p0 cast Crumble to Dust -> Mutavault; Mutavault; Mutavault
        = p1 board Mutavault
        = p1 exile 3 Mutavault
        --- no basic land
        p0 hand: Crumble to Dust
        = p0 cant cast Crumble to Dust
    """,
    "Rivaz of the Claw": """
        p0: Rivaz of the Claw
        p0 lands: 4 Mountain
        p0 graveyard: 2 Shivan Dragon; Hill Giant
        p0 hand: Doom Blade
        = p0 cant cast Hill Giant
        p0 cast Shivan Dragon
        = p0 board Rivaz of the Claw; Shivan Dragon
        = p0 cant cast Shivan Dragon
        --- it is exiled when it dies
        p0: Rivaz of the Claw; Shivan Dragon
        p0 graveyard: Dragon Hatchling
        p0 hand: 2 Lightning Bolt
        p0 cast Dragon Hatchling
        p0 cast Lightning Bolt -> Dragon Hatchling
        = p0 exile Dragon Hatchling
        = p0 graveyard Lightning Bolt
        --- one from the hand goes where all do, and nothing on another's turn
        p0: Rivaz of the Claw
        p0 graveyard: Shivan Dragon
        p0 hand: Dragon Hatchling; Lightning Bolt
        p0 cast Dragon Hatchling
        p0 cast Lightning Bolt -> Dragon Hatchling
        = p0 graveyard Shivan Dragon; Dragon Hatchling; Lightning Bolt
    """,
    "Rhys, the Evermore": """
        p0: Runeclaw Bear
        p0 hand: Rhys, the Evermore; 2 Shock
        p0 cast Rhys, the Evermore -> Runeclaw Bear
        p0 cast Shock -> Runeclaw Bear
        = Runeclaw Bear -1/-1 1
        p0 cast Shock -> Runeclaw Bear
        = p0 board Rhys, the Evermore
        --- counters go, as many as wanted
        p0: Rhys, the Evermore; Runeclaw Bear (+1/+1 3)
        p0 activate Rhys, the Evermore -> Runeclaw Bear; Runeclaw Bear; Runeclaw Bear
        = Runeclaw Bear +1/+1 1
        = Rhys, the Evermore tapped
        --- not another's
        p0: Rhys, the Evermore
        p1: Runeclaw Bear (+1/+1 3)
        = p0 activate Rhys, the Evermore targets Rhys, the Evermore
    """,
    "Granger Guildmage": """
        p0: Granger Guildmage
        p0 activate Granger Guildmage -> p1
        = life 19 19
        --- first strike
        p0: Granger Guildmage; Runeclaw Bear
        p0 activate Granger Guildmage #2 -> Runeclaw Bear
        = Runeclaw Bear has First Strike
        = Granger Guildmage lacks First Strike
        = life 20 20
    """,
    "Grand Architect": """
        p0: Grand Architect; Ornithopter; Merfolk of the Pearl Trident
        p0 lands: Island
        p0 hand: Bonesplitter; Hill Giant; Hedron Crawler
        = Merfolk of the Pearl Trident 2/2
        = Ornithopter 0/2
        = Grand Architect 1/3
        p0 activate Grand Architect #1 -> Ornithopter
        = Ornithopter 1/3
        = p0 can cast Bonesplitter
        = p0 cant cast Hill Giant
        p0 cast Hedron Crawler
        = p0 board Grand Architect; Ornithopter; Merfolk of the Pearl Trident; Hedron Crawler
        --- not another's
        p0: Grand Architect
        p1: Merfolk of the Pearl Trident
        = Merfolk of the Pearl Trident 1/1
    """,
    "Risen Riptide": """
        p0: Risen Riptide (+1/+1 1)
        p0 hand: 2 Burst Lightning
        p0 cast Burst Lightning -> p1
        = life 20 18
        = Risen Riptide 1/6
        p0 cast Burst Lightning -> kicked; p1
        = Risen Riptide 6/6
        to p1 upkeep
        = Risen Riptide 1/6
    """,
    "Kamahl's Sledge": """
        p0 hand: Kamahl's Sledge
        p0 graveyard: 7 Island
        p1: Serra Angel
        p0 cast Kamahl's Sledge -> Serra Angel
        = p1 board none
        = life 20 16
        --- six
        p0 hand: Kamahl's Sledge
        p0 graveyard: 6 Island
        p1: Serra Angel
        p0 cast Kamahl's Sledge -> Serra Angel
        = p1 board none
        = life 20 20
    """,
    "Glissa Sunslayer": """
        p0: Glissa Sunslayer
        p1: Hill Giant (+1/+1 5)
        attack Glissa Sunslayer at p1 -> mode 3; Hill Giant; Hill Giant; Hill Giant; Hill Giant
        = Hill Giant +1/+1 2
        --- an enchantment
        p0: Glissa Sunslayer
        p1: Honor of the Pure
        attack Glissa Sunslayer at p1 -> mode 2; Honor of the Pure
        = p1 board none
        = life 20 17
        --- a card
        p0: Glissa Sunslayer
        attack Glissa Sunslayer at p1 -> mode 1
        = p0 hand Wastes
        = life 19 17
        --- blocked
        p0: Glissa Sunslayer
        p1: Hill Giant
        attack Glissa Sunslayer at p1 | Hill Giant blocks Glissa Sunslayer
        = p0 board Glissa Sunslayer
        = p0 hand none
    """,
    "Spicy Oatmeal Pizza": """
        p0 hand: Spicy Oatmeal Pizza
        p1: Serra Angel
        p0 cast Spicy Oatmeal Pizza -> Serra Angel
        = p1 board none
        = life 17 20
        p0 activate Spicy Oatmeal Pizza
        = life 20 20
        = p0 board none
        --- also at oneself
        p0 hand: Spicy Oatmeal Pizza
        p0 cast Spicy Oatmeal Pizza -> p0
        = life 13 20
    """,
    "Invasion of Fiora": """
        p0: Isamaru, Hound of Konda; Hill Giant
        p1: Runeclaw Bear
        p0 hand: Invasion of Fiora
        p0 cast Invasion of Fiora -> mode 1
        = p0 board Hill Giant; Invasion of Fiora
        = p1 board Runeclaw Bear
        --- both
        p0: Isamaru, Hound of Konda; Hill Giant
        p1: Runeclaw Bear
        p0 hand: Invasion of Fiora
        p0 cast Invasion of Fiora -> mode 1; mode 2
        = p0 board Invasion of Fiora
        = p1 board none
        --- the back removes all counters
        p0: Invasion of Fiora (transformed)
        p1: Hill Giant (+1/+1 3) (-0/-1 1)
        attack Marchesa, Resolute Monarch at p1 -> Hill Giant
        = Hill Giant 3/3
        to p0 upkeep
        = p0 hand Wastes
        = life 19 17
        --- dealt combat damage
        p0: Invasion of Fiora (transformed)
        p1: Hill Giant
        start: p1 main
        attack Hill Giant at p0
        to p0 upkeep
        = p0 hand none
        = life 17 20
    """,
    "Mangara's Blessing": """
        start: p1 main
        p0 hand: Mangara's Blessing
        p1 hand: Mind Rot
        p1 cast Mind Rot -> p0
        = life 22 20
        = p0 graveyard Mangara's Blessing
        to end
        = p0 hand Mangara's Blessing
        --- one's own
        p0: Merfolk Looter
        p0 hand: Mangara's Blessing
        p0 activate Merfolk Looter -> Mangara's Blessing
        to end
        = p0 graveyard Mangara's Blessing
        = life 20 20
        --- cast
        p0 hand: Mangara's Blessing
        p0 cast Mangara's Blessing
        = life 25 20
        to end
        = p0 graveyard Mangara's Blessing
    """,
    "Medicine Runner": """
        p0 hand: Medicine Runner
        p1: Hill Giant (+1/+1 2)
        p0 cast Medicine Runner -> Hill Giant; yes
        = Hill Giant +1/+1 1
        --- not wanted
        p0 hand: Medicine Runner
        p1: Hill Giant (+1/+1 2)
        p0 cast Medicine Runner -> Hill Giant; no
        = Hill Giant +1/+1 2
    """,
    "Skirk Drill Sergeant": """
        p0: Skirk Drill Sergeant
        p0 hand: 2 Shock
        p0 library: Goblin Piker; Hill Giant
        p0 cast Shock -> Skirk Drill Sergeant; yes
        = p0 board Goblin Piker
        = p0 graveyard Skirk Drill Sergeant; Shock
        --- another's Goblin, and a card that isn't one
        p0: Skirk Drill Sergeant
        p0 hand: Shock
        p0 library: Hill Giant
        p1: Goblin Piker
        p0 cast Shock -> Goblin Piker; yes
        = p0 graveyard Shock; Hill Giant
        --- not paid
        p0: Skirk Drill Sergeant
        p0 hand: Shock
        p0 library: Goblin Piker
        p0 cast Shock -> Skirk Drill Sergeant; no
        = p0 top Goblin Piker
        = p0 graveyard Skirk Drill Sergeant; Shock
        --- no Goblin
        p0: Skirk Drill Sergeant; Runeclaw Bear
        p0 hand: Shock
        p0 cast Shock -> Runeclaw Bear
        = unasked MayPay
    """,
    "Osgood, Operation Double": """
        p0 hand: Osgood, Operation Double
        p0 graveyard: Firebolt
        p0 cast Osgood, Operation Double
        = p0 count Osgood, Operation Double 2
        = p0 count token 1
        = p0 count Legendary 1
        p0 cast Firebolt -> p1
        = p0 count Clue 2
        --- a spell from the hand
        p0: Osgood, Operation Double
        p0 hand: Shock
        p0 cast Shock -> p1
        = p0 board Osgood, Operation Double
    """,
    "Bloodstone Goblin": """
        p0: Bloodstone Goblin
        p0 hand: 2 Burst Lightning
        p0 cast Burst Lightning -> p1
        = Bloodstone Goblin 2/2
        = Bloodstone Goblin lacks Menace
        p0 cast Burst Lightning -> kicked; p1
        = Bloodstone Goblin 3/3
        = Bloodstone Goblin has Menace
    """,
    "Dragonspark Reactor": """
        p0 hand: Dragonspark Reactor; Ornithopter; Bonesplitter
        p1: Hill Giant; Serra Angel
        p1 hand: Memnite
        p0 cast Dragonspark Reactor
        p0 cast Ornithopter
        p0 cast Bonesplitter
        = Dragonspark Reactor charge 3
        p0 activate Dragonspark Reactor -> p1; Hill Giant
        = life 20 17
        = p1 board Serra Angel
        --- without a creature, and not for another's artifact
        start: p1 main
        p0: Dragonspark Reactor (charge 2)
        p1 hand: Memnite
        p1 cast Memnite
        = Dragonspark Reactor charge 2
        p0 activate Dragonspark Reactor -> p1; none
        = life 20 18
        = Memnite damage 0
    """,
    "Devoted Grafkeeper": """
        p0 hand: Devoted Grafkeeper
        p0 library: Shock; Island; Hill Giant
        p1: Serra Angel; Runeclaw Bear
        p0 cast Devoted Grafkeeper
        = p0 graveyard Shock; Island
        = Serra Angel untapped
        --- from the graveyard
        p0: Devoted Grafkeeper
        p0 graveyard: Devoted Grafkeeper
        p0 hand: Shock
        p1: Serra Angel; Runeclaw Bear
        p0 cast Departed Soulkeeper -> Serra Angel
        = Serra Angel tapped
        = Runeclaw Bear untapped
        p0 cast Shock -> Departed Soulkeeper
        = p0 exile Devoted Grafkeeper
        = p0 graveyard Shock
        = Runeclaw Bear untapped
    """,
    "Thalia's Geistcaller": """
        p0: Thalia's Geistcaller
        p0 graveyard: Firebolt
        p0 hand: Shock
        p0 cast Firebolt -> p1
        = p0 count Spirit 1
        p0 cast Shock -> p1
        = p0 count Spirit 1
        p0 activate Thalia's Geistcaller
        = p0 count Spirit 0
        = Thalia's Geistcaller has Indestructible
        = p0 cant activate Thalia's Geistcaller
    """,
    "Roost of Drakes": """
        p0 hand: 2 Roost of Drakes; Burst Lightning
        p0 cast Roost of Drakes
        = p0 count Drake 0
        p0 cast Burst Lightning -> kicked; p1
        = p0 count Drake 1
        p0 cast Roost of Drakes -> kicked
        = p0 count Drake 3
    """,
    "Extravagant Spirit": """
        p0: Extravagant Spirit
        p0 hand: 2 Shock
        start: p1 end
        to p0 upkeep -> yes
        = p0 board Extravagant Spirit
        = p0 untapped 18
        --- not paid
        p0: Extravagant Spirit
        p0 hand: 2 Shock
        start: p1 end
        to p0 upkeep -> no
        = p0 board none
        --- more cards than lands
        p0: Extravagant Spirit
        p0 lands: Island
        p0 hand: 2 Shock
        start: p1 end
        to p0 upkeep
        = p0 board none
    """,
    "Fettergeist": """
        p0: Fettergeist; 2 Runeclaw Bear
        p1: Hill Giant
        start: p1 end
        to p0 upkeep -> yes
        = p0 board Fettergeist; 2 Runeclaw Bear
        = p0 untapped 18
        --- not paid
        p0: Fettergeist; Runeclaw Bear
        start: p1 end
        to p0 upkeep -> no
        = p0 board Runeclaw Bear
    """,
    "Megatherium": """
        p0 hand: Megatherium; 3 Shock
        p0 cast Megatherium -> yes
        = p0 board Megatherium
        = p0 untapped 14
        --- not paid
        p0 hand: Megatherium; 3 Shock
        p0 cast Megatherium -> no
        = p0 board none
        = p0 untapped 17
    """,
    "Sparksmith": """
        p0: Sparksmith; Goblin Piker
        p1: Goblin Piker; Hill Giant
        p0 activate Sparksmith -> Hill Giant
        = life 17 20
        = p1 board Goblin Piker
        --- alone
        p0: Sparksmith
        p1: Hill Giant
        p0 activate Sparksmith -> Hill Giant
        = life 19 20
        = Hill Giant damage 1
    """,
    "Sunflare Shaman": """
        p0: Sunflare Shaman
        p0 graveyard: Sunflare Shaman; Shock
        p1 graveyard: Sunflare Shaman
        p0 activate Sunflare Shaman -> p1
        = life 20 19
        = p0 board none
        --- none
        p0: Sunflare Shaman
        p0 graveyard: Hill Giant
        p0 activate Sunflare Shaman -> p1
        = life 20 20
        = Sunflare Shaman damage 0
    """,
    "Synchronized Spellcraft": """
        p0: Merfolk Looter; Goblin Piker; Goblin Piker; Hill Giant
        p0 hand: Synchronized Spellcraft
        p1: Serra Angel
        p0 cast Synchronized Spellcraft -> Serra Angel
        = life 20 18
        = p1 board none
        --- no party, and one's own creature
        p0: Hill Giant; Serra Angel
        p0 hand: Synchronized Spellcraft
        p0 cast Synchronized Spellcraft -> Hill Giant
        = life 20 20
        = p0 board Serra Angel
    """,
    "Judgment Bolt": """
        p0: 2 Bonesplitter; Ornithopter
        p0 hand: Judgment Bolt
        p1: Serra Angel; Bonesplitter
        p0 cast Judgment Bolt -> Serra Angel
        = life 20 18
        = p1 board Bonesplitter
    """,
    "Nael, Avizoa Aeronaut": """
        p0: Nael, Avizoa Aeronaut
        p0 library: Shock; Hill Giant; Serra Angel; Island; Divination; Runeclaw Bear
        attack Nael, Avizoa Aeronaut at p1 -> Serra Angel
        = p0 hand Serra Angel
        = p0 top Runeclaw Bear
        --- two types, nothing kept
        p0: Nael, Avizoa Aeronaut
        p0 lands: Island; Swamp; Island
        p1 lands: Forest; Plains; Mountain
        p0 library: Shock; Hill Giant; Serra Angel
        attack Nael, Avizoa Aeronaut at p1 -> none
        = p0 hand none
        = p0 top Serra Angel
    """,
    "Hoshi Sato, Exolinguist": """
        p0: Llanowar Elves
        p0 hand: Hoshi Sato, Exolinguist
        p0 library: Shock; Hill Giant; Serra Angel; Island; Divination
        p0 cast Hoshi Sato, Exolinguist -> Island
        = p0 hand Island
        = p0 top Divination
        --- three cards only
        p0 hand: Hoshi Sato, Exolinguist
        p0 library: Shock; Hill Giant; Serra Angel
        p0 cast Hoshi Sato, Exolinguist -> Hill Giant
        = p0 hand Hill Giant
        = p0 top Serra Angel
    """,
    "Captain Jonathan Archer": """
        p0 hand: Captain Jonathan Archer
        p0: Runeclaw Bear
        p0 cast Captain Jonathan Archer
        = p0 count token 1
        = Porthos 1/1
        = Porthos is Legendary
        = Porthos is Dog
        --- Human, Officer, Elf and Druid
        p0: Captain Jonathan Archer; Llanowar Elves
        p1: Hill Giant
        p0 activate Captain Jonathan Archer -> Llanowar Elves
        = Llanowar Elves 5/5
        = p0 cant activate Captain Jonathan Archer
        --- not in combat
        start: p0 combat
        p0: Captain Jonathan Archer
        = p0 cant activate Captain Jonathan Archer
    """,
    "Base Camp": """
        p0: Base Camp
        p0 lands: Mountain
        p0 hand: Goblin Piker; Hill Giant; Shock; Honor of the Pure
        = p0 can cast Goblin Piker
        = p0 cant cast Honor of the Pure
        --- enters tapped
        p0 hand: Base Camp
        p0 play Base Camp
        = Base Camp tapped
    """,
    "Castle Garenbrig": """
        p0 lands: Castle Garenbrig; 4 Forest
        p0 hand: Colossal Dreadmaw; Siege Wurm; Divination
        = p0 can cast Colossal Dreadmaw
        --- not with too few lands
        p0 lands: Castle Garenbrig; 3 Forest
        p0 hand: Colossal Dreadmaw
        = p0 cant cast Colossal Dreadmaw
        --- enters
        p0 lands: Island
        p0 hand: Castle Garenbrig
        p0 play Castle Garenbrig
        = Castle Garenbrig tapped
        ---
        p0 lands: Forest
        p0 hand: Castle Garenbrig
        p0 play Castle Garenbrig
        = Castle Garenbrig untapped
    """,
    "Primal Beyond": """
        p0 hand: Primal Beyond; Risen Riptide
        p0 play Primal Beyond -> yes
        = Primal Beyond untapped
        --- no Elemental
        p0 hand: Primal Beyond; Hill Giant
        p0 play Primal Beyond
        = Primal Beyond tapped
        --- its colored mana
        p0 lands: Primal Beyond
        p0 hand: Lightning Bolt; Flamekin Bladewhirl
        = p0 cant cast Lightning Bolt
    """,
    "Dragon Cultist": """
        p0: Hill Giant (commander); Dragon Cultist
        p0 hand: Lava Axe
        p0 cast Lava Axe -> p1
        to p0 end
        = p0 count Dragon 1
        = life 40 35
        --- four by one source, three by another
        p0: Hill Giant (commander); Serra Angel; Dragon Cultist
        attack Hill Giant at p1; Serra Angel at p1
        to p0 end
        = p0 count Dragon 0
        = life 40 33
    """,
    "Aerialephant": """
        p0 hand: Aerialephant
        p0 cast Aerialephant
        = p0 ticket 1
    """,
    "Bioluminary": """
        p0: Bioluminary
        attack Bioluminary at p1
        = p0 ticket 2
        --- blocked
        p0: Bioluminary
        p1: Hill Giant
        attack Bioluminary at p1 | Hill Giant blocks Bioluminary
        = p0 ticket 0
    """,
    "Park Bleater": """
        p0 hand: Park Bleater; Hill Giant; Ornithopter
        p1 hand: Memnite
        p0 cast Park Bleater
        = p0 ticket 0
        p0 cast Hill Giant
        = p0 ticket 1
        p0 cast Ornithopter
        = p0 ticket 2
        --- not another's
        start: p1 main
        p0: Park Bleater
        p1 hand: Memnite
        p1 cast Memnite
        = p0 ticket 0
        = p1 ticket 0
    """,
    "Blorbian Buddy": """
        p0: Blorbian Buddy
        p0 activate Blorbian Buddy
        = p0 ticket 1
        = Blorbian Buddy tapped
        = p0 cant activate Blorbian Buddy
    """,
    "Stiltstrider": """
        p0 hand: Stiltstrider
        p0 cast Stiltstrider
        = p0 ticket 2
    """,
    "Zirda, the Dawnwaker": """
        p0: Zirda, the Dawnwaker; Bonesplitter
        p0 lands: 3 Island
        p1: Hill Giant
        p0 activate Zirda, the Dawnwaker -> Hill Giant
        = p0 untapped 2
        p0 activate Bonesplitter -> Zirda, the Dawnwaker
        = p0 untapped 1
        = p1 cant activate Bonesplitter
        --- two less, for one's own only
        p0: Zirda, the Dawnwaker; Wayfarer's Bauble
        p1: Urza's Engine
        p0 activate Wayfarer's Bauble
        = p0 untapped 19
        p1 activate Urza's Engine
        = p1 untapped 17
        --- the creature
        start: p1 main
        p0: Hill Giant
        p1: Zirda, the Dawnwaker; Runeclaw Bear
        p1 activate Zirda, the Dawnwaker -> Hill Giant
        attack Runeclaw Bear at p0
        = life 18 20
    """,
    "Proficient Pyrodancer": """
        p0 hand: Proficient Pyrodancer
        p0: Hill Giant
        p0 cast Proficient Pyrodancer
        = p0 cant activate Proficient Pyrodancer
    """,
    "Urza's Engine": """
        p0: Urza's Engine; Hill Giant
        p0 activate Urza's Engine #1
        = Urza's Engine has Banding
        = Hill Giant lacks Trample
        p0 activate Urza's Engine #2
        = Hill Giant lacks Trample
    """,
    "Icatian Skirmishers": """
        p0: Icatian Skirmishers; Hill Giant
        attack Icatian Skirmishers at p1; Hill Giant at p1 ...
        = Hill Giant lacks First Strike
    """,
    "Homarid": """
        p0 hand: Homarid
        p0 cast Homarid
        = Homarid tide 1
        = Homarid 1/1
        to p0 upkeep
        = Homarid 2/2
        to p0 upkeep
        = Homarid 3/3
        to p0 upkeep
        = Homarid tide 0
        = Homarid 2/2
        to p0 upkeep
        = Homarid 1/1
    """,
    "Ominous Roost": """
        p0 hand: Ominous Roost; Shock
        p0 graveyard: Firebolt
        p0 cast Ominous Roost
        = p0 count Bird 1
        p0 cast Firebolt -> p1
        = p0 count Bird 2
        p0 cast Shock -> p1
        = p0 count Bird 2
        --- what the Bird can block
        p1: Ominous Roost
        p1 hand: Ominous Roost
        start: p1 main
        p1 cast Ominous Roost
    """,
    "Path to the Festival": """
        p0 lands: Forest; Forest; Mutavault
        p0 hand: Path to the Festival
        p0 library: Shock; Island
        p0 cast Path to the Festival -> Island
        = p0 untapped 0
        = p0 count Island 1
        = unasked ChooseObjects
        --- three types, from the graveyard
        p0 lands: 3 Forest; Swamp; Plains
        p0 graveyard: Path to the Festival
        p0 library: Shock; Island
        p0 cast Path to the Festival -> Island
        = p0 exile Path to the Festival
        = asked ChooseObjects
    """,
    "Infinite Authority": """
        start: p1 main
        p0: Wall of Stone; Infinite Authority (on Wall of Stone)
        p1: Hill Giant; Craw Wurm
        attack Hill Giant at p0; Craw Wurm at p0 | Wall of Stone blocks Hill Giant
        = p1 board Craw Wurm
        = Wall of Stone 0/8
        to p1 end
        = Wall of Stone 1/9
        --- toughness 4
        start: p1 main
        p0: Wall of Stone; Infinite Authority (on Wall of Stone)
        p1: Craw Wurm
        attack Craw Wurm at p0 | Wall of Stone blocks Craw Wurm
        to p1 end
        = p1 board Craw Wurm
        = Wall of Stone 0/8
        --- one that isn't destroyed
        start: p1 main
        p0: Wall of Stone; Infinite Authority (on Wall of Stone)
        p1: Darksteel Myr
        attack Darksteel Myr at p0 | Wall of Stone blocks Darksteel Myr
        to p1 end
        = p1 board Darksteel Myr
        = Wall of Stone 0/8
    """,
    "Wall of Dust": """
        start: p1 main
        p0: Wall of Dust
        p1: Craw Wurm; Hill Giant
        attack Hill Giant at p0; Craw Wurm at p0 | Wall of Dust blocks Hill Giant
        to p1 main
        = p1 cant attack Hill Giant
        = p1 can attack Craw Wurm
        to p1 end
        to p1 main
        = p1 can attack Hill Giant
    """,
    "Dread Wight": """
        p0: Dread Wight
        p1: Wall of Stone; Hill Giant
        attack Dread Wight at p1 | Wall of Stone blocks Dread Wight
        = Wall of Stone paralyzation 1
        = Wall of Stone tapped
        = Hill Giant paralyzation 0
        to p1 upkeep
        = Wall of Stone tapped
        p1 activate Wall of Stone
        = Wall of Stone paralyzation 0
        = Wall of Stone tapped
        to p1 end
        to p1 upkeep
        = Wall of Stone untapped
    """,
    "Liege of the Tangle": """
        p0: Liege of the Tangle; Tundra; Taiga
        p1: Hill Giant
        attack Liege of the Tangle at p1 | Hill Giant blocks Liege of the Tangle -> 5 to Hill Giant; Tundra; none
        = Tundra 8/8
        = Tundra is green
        = Tundra is land
        = Tundra awakening 1
        = Taiga awakening 0
        to p1 upkeep
        = Tundra 8/8
        --- no damage to the player
        p0: Liege of the Tangle; Tundra
        p1: Darksteel Colossus
        attack Liege of the Tangle at p1 | Darksteel Colossus blocks Liege of the Tangle
        = Tundra awakening 0
    """,
    "Bronzehide Lion": """
        p0: Bronzehide Lion; Hill Giant
        p1 hand: Lightning Bolt
        p1: Serra Angel
        p1 cast Lightning Bolt -> Bronzehide Lion
        = p0 board Bronzehide Lion; Hill Giant
        = Bronzehide Lion is Aura
        = Bronzehide Lion isnt creature
        = Bronzehide Lion isnt Cat
        p0 activate Bronzehide Lion
        = Hill Giant has Indestructible
        = Bronzehide Lion lacks Indestructible
        --- nothing to enchant
        p0: Bronzehide Lion
        p1 hand: Lightning Bolt
        p1: Serra Angel
        p1 cast Lightning Bolt -> Bronzehide Lion
        = p0 graveyard Bronzehide Lion
    """,
    "Breath of Fury": """
        p0: Hill Giant; Breath of Fury (on Hill Giant); Runeclaw Bear; Craw Wurm (tapped)
        attack Hill Giant at p1 ...
        to p0 main2 -> Craw Wurm
        = life 20 17
        = p0 graveyard Hill Giant
        = Craw Wurm untapped
        = p0 board Craw Wurm; Runeclaw Bear; Breath of Fury
        --- nothing to move to: no further combat
        p0: Hill Giant; Breath of Fury (on Hill Giant)
        attack Hill Giant at p1
        = p0 board none
        = p0 graveyard Hill Giant; Breath of Fury
        --- blocked
        p0: Hill Giant; Breath of Fury (on Hill Giant); Runeclaw Bear
        p1: Wall of Stone
        attack Hill Giant at p1 | Wall of Stone blocks Hill Giant
        = p0 board Hill Giant; Breath of Fury; Runeclaw Bear
    """,
    "Ochre Jelly": """
        p0 hand: Ochre Jelly; 3 Murder
        p0 cast Ochre Jelly -> 5
        = Ochre Jelly 5/5
        p0 cast Murder -> Ochre Jelly
        = p0 board none
        to p0 end
        = Ochre Jelly 2/2
        = Ochre Jelly is token
        to p0 main
        p0 cast Murder -> Ochre Jelly
        to p0 end
        = Ochre Jelly 1/1
        to p0 main
        p0 cast Murder -> Ochre Jelly
        to p0 end
        = p0 board none
    """,
    "Out of Time": """
        p0: Hill Giant
        p1: Serra Angel (tapped); Runeclaw Bear
        p0 hand: Out of Time; Demystify
        p0 cast Out of Time
        = Out of Time time 3
        = p1 board none
        = p0 board Out of Time
        to p1 main
        = p1 board none
        p0 cast Demystify -> Out of Time
        = p1 board Serra Angel; Runeclaw Bear
        = p0 board Hill Giant
        = Serra Angel untapped
    """,
    "Temporal Distortion": """
        p0: Temporal Distortion; Hill Giant; Runeclaw Bear
        attack Hill Giant at p1
        = Hill Giant hourglass 1
        = Runeclaw Bear hourglass 0
        to p1 upkeep
        = Hill Giant hourglass 1
        to p0 upkeep
        = Hill Giant tapped
        = Hill Giant hourglass 0
        to p1 upkeep
        to p0 upkeep
        = Hill Giant untapped
    """,
    "Cocoon": """
        p0: Hill Giant
        p0 hand: Cocoon
        p0 cast Cocoon -> Hill Giant
        = Hill Giant tapped
        = Cocoon pupa 3
        to p0 upkeep
        to p0 end
        to p0 upkeep
        to p0 end
        to p0 upkeep
        = Cocoon pupa 0
        = Hill Giant tapped
        to p0 end
        to p0 upkeep
        = p0 graveyard Cocoon
        = Hill Giant 4/4
        = Hill Giant has Flying
        = Hill Giant untapped
    """,
    "Illithid Harvester": """
        p0 hand: Illithid Harvester; Pyroclasm
        p1: Serra Angel; Hill Giant; Craw Wurm
        p0 cast Plant Tadpoles -> 2; Serra Angel; Craw Wurm
        = Serra Angel tapped
        = Hill Giant untapped
        to p1 upkeep
        = Serra Angel tapped
        to p0 main
        p0 cast Illithid Harvester -> Serra Angel; none
        p0 cast Pyroclasm
        = p1 board Hill Giant; Craw Wurm
        = p1 graveyard Serra Angel
    """,
    "Goblin Sappers": """
        p0: Goblin Sappers; Hill Giant
        p1: Craw Wurm
        p0 activate Goblin Sappers #1 -> Hill Giant
        attack Hill Giant at p1
        = life 20 17
        to p0 main2
        = p0 board none
        --- the other
        p0: Goblin Sappers; Hill Giant
        p0 activate Goblin Sappers #2 -> Hill Giant
        attack Hill Giant at p1
        to p0 main2
        = p0 board Goblin Sappers
    """,
    "Personal Incarnation": """
        p0: Personal Incarnation
        p1 hand: Shock
        p1 cast Shock -> Personal Incarnation ...
        = p1 cant activate Personal Incarnation
        p0 activate Personal Incarnation
        = Personal Incarnation damage 1
        = life 19 20
        --- another player controls it
        start: p1 main
        p0: Personal Incarnation
        p1 hand: Act of Treason; 2 Shock; Murder
        p1 cast Act of Treason -> Personal Incarnation
        = p1 cant activate Personal Incarnation
        p1 cast Shock -> Personal Incarnation ...
        p0 activate Personal Incarnation
        = life 19 20
        p1 cast Murder -> Personal Incarnation
        = life 9 20
    """,
    "Voodoo Doll": """
        start: p1 end
        p0: Voodoo Doll (pin 2)
        to p0 upkeep
        = Voodoo Doll pin 3
        p0 activate Voodoo Doll -> p1
        = life 20 17
        = p0 untapped 14
        to p0 end
        = p0 board Voodoo Doll
        --- untapped
        start: p1 end
        p0: Voodoo Doll (pin 2)
        to p0 end
        = p0 graveyard Voodoo Doll
        = life 17 20
    """,
    "Blaster Hulk": """
        p0: Blaster Hulk
        p0 lands: 14 Island; 6 Mountain
        p0 hand: 3 Glimmer of Genius; Blaster Hulk
        p1: Serra Angel; Hill Giant
        p0 cast Glimmer of Genius
        p0 cast Glimmer of Genius
        p0 cast Glimmer of Genius
        = p0 energy 6
        = p0 untapped 8
        attack Blaster Hulk at p1 -> yes; Serra Angel; p1; none; 4 to Serra Angel
        = p0 energy 0
        = p1 board Hill Giant
        = life 20 8
        p0 cast Blaster Hulk
        = p0 untapped 6
    """,
    "Foreshadow": """
        p0 hand: Foreshadow
        p1 library: Island
        p0 cast Foreshadow -> Island
        = p0 hand Wastes
        to p1 upkeep
        = p0 hand 2 Wastes
        to p0 upkeep
        = p0 hand 2 Wastes
        --- another card
        p0 hand: Foreshadow
        p1 library: Shock
        p0 cast Foreshadow -> Island
        = p0 hand none
        = p1 graveyard Shock
    """,
    "Brain Pry": """
        p0 hand: 2 Brain Pry
        p1 hand: Shock; Hill Giant
        p0 cast Brain Pry -> p1; Shock
        = p1 hand Hill Giant
        = p0 hand Brain Pry
        p0 cast Brain Pry -> p1; Shock
        = p1 hand Hill Giant
        = p0 hand Wastes
    """,
    "Mindblaze": """
        p0 hand: Mindblaze
        p1 library: Shock; Hill Giant; Shock
        p0 cast Mindblaze -> p1; Shock; 2
        = life 20 12
        --- not exactly
        p0 hand: Mindblaze
        p1 library: Shock; Hill Giant; Shock
        p0 cast Mindblaze -> p1; Shock; 1
        = life 20 20
    """,
    "Cryptic Pursuit": """
        p0: Cryptic Pursuit
        p0 hand: Shock; Pyroclasm
        p0 library: Lightning Bolt; Runeclaw Bear
        p0 cast Shock -> p1
        p0 cast Pyroclasm
        = p0 exile Lightning Bolt
        = p0 graveyard Shock; Pyroclasm; Runeclaw Bear
        to p0 main
        p0 cast Lightning Bolt -> p1
        = life 20 15
        = p0 board Cryptic Pursuit
    """,
    "Sword of the Ages": """
        p0: Sword of the Ages; Hill Giant; Craw Wurm; Runeclaw Bear
        p0 activate Sword of the Ages -> p1; Hill Giant; Craw Wurm; none
        = life 20 11
        = p0 exile Sword of the Ages; Hill Giant; Craw Wurm
        = p0 board Runeclaw Bear
        --- without creatures
        p0: Sword of the Ages; Hill Giant
        p0 activate Sword of the Ages -> p1; none
        = life 20 20
        = p0 board Hill Giant
    """,
    "Goblin Rock Sled": """
        p0: Goblin Rock Sled
        attack Goblin Rock Sled at p1
        to p0 upkeep
        = Goblin Rock Sled tapped
        to p0 end
        to p0 upkeep
        = Goblin Rock Sled untapped
        --- without a Mountain
        p0: Goblin Rock Sled
        p1 lands: 5 Island
        = p0 cant attack Goblin Rock Sled
    """,
    "Izzet Generatorium": """
        p0: Izzet Generatorium
        p0 hand: Harnessed Lightning; Glimmer of Genius
        p1: Craw Wurm
        p0 cast Glimmer of Genius
        = p0 energy 3
        = p0 cant activate Izzet Generatorium
        p0 cast Harnessed Lightning -> Craw Wurm; 4
        = p0 energy 3
        = p1 board none
        p0 activate Izzet Generatorium
        = p0 hand 3 Wastes
        to p1 upkeep
        = p0 cant activate Izzet Generatorium
    """,
    "Radiant Scrollwielder": """
        p0: Radiant Scrollwielder
        p0 hand: Shock
        p0 cast Shock -> p1
        = life 22 18
        to p0 upkeep
        = p0 exile Shock
        p0 cast Shock -> p1
        = life 24 16
        = p0 exile Shock
        = p0 cant cast Shock
        --- only this turn
        start: p1 end
        p0: Radiant Scrollwielder
        p0 graveyard: Shock; Hill Giant
        to p0 upkeep
        = p0 can cast Shock
        to p1 upkeep
        = p0 cant cast Shock
    """,
    "Forger's Foundry": """
        p0: Forger's Foundry
        p0 lands: 2 Island
        p0 hand: Divination; 3 Island
        p0 cast Divination -> yes
        = p0 exile Divination
        play Island
        to p0 main
        play Island
        to p0 main
        play Island
        p0 activate Forger's Foundry -> Divination
        = p0 graveyard Divination
        = p0 hand 6 Wastes
        --- with other mana
        p0: Forger's Foundry (tapped)
        p0 hand: Divination
        p0 cast Divination
        = p0 graveyard Divination
    """,
    "The Masamune": """
        p0: Blood Artist; The Masamune (on Blood Artist)
        p0 hand: Murder
        p1: Hill Giant; Runeclaw Bear
        p0 cast Murder -> Hill Giant; p1; p1
        = life 22 18
        = Blood Artist lacks First strike
        --- on another creature
        p0: Blood Artist; Hill Giant; The Masamune (on Hill Giant)
        p0 hand: Murder
        p1: Runeclaw Bear
        p0 cast Murder -> Runeclaw Bear; p1
        = life 21 19
        attack Hill Giant at p1 ...
        = Hill Giant has First strike
    """,
    "Inspired Idea": """
        p0 hand: Inspired Idea; 3 Shock
        p0 cast Inspired Idea
        to p1 upkeep -> Shock; Shock
        = p0 hand 3 Wastes; Shock
        to p0 end
        to p1 upkeep -> Shock
        = p0 hand 4 Wastes
        --- cleaved
        p0 hand: Inspired Idea; 3 Shock
        p0 cast Inspired Idea -> alt
        to p1 upkeep
        = p0 hand 3 Wastes; 3 Shock
    """,
    "Firebender Ascension": """
        p0: Firebender Ascension (quest 3); Audacious Thief
        attack Audacious Thief at p1 -> yes
        = Firebender Ascension quest 4
        = life 18 18
        = p0 hand 2 Wastes
        --- too few counters
        p0: Firebender Ascension (quest 2); Audacious Thief; Hill Giant
        attack Audacious Thief at p1; Hill Giant at p1
        = Firebender Ascension quest 3
        = life 19 15
    """,
    "Lightning Coils": """
        start: p1 end
        p0: Lightning Coils (charge 5)
        to p0 upkeep
        = p0 count Elemental 5
        = Elemental 3/1
        = Elemental has Haste
        = Lightning Coils charge 0
        to p0 end
        = p0 board Lightning Coils
        --- four
        start: p1 end
        p0: Lightning Coils (charge 3); Hill Giant
        p1: Runeclaw Bear
        p1 hand: 2 Murder
        p1 cast Murder -> Hill Giant
        p1 cast Murder -> Runeclaw Bear
        to p0 upkeep
        = Lightning Coils charge 4
        = p0 count Elemental 0
    """,
    "Fasting": """
        start: p1 end
        p0: Fasting (hunger 1)
        to p0 main -> yes
        = life 22 20
        = p0 hand none
        = Fasting hunger 2
        --- drawing
        start: p1 end
        p0: Fasting (hunger 1)
        to p0 main -> no
        = life 20 20
        = p0 hand Wastes
        = p0 graveyard Fasting
        --- the fifth
        start: p1 end
        p0: Fasting (hunger 4)
        to p0 upkeep
        = p0 graveyard Fasting
    """,
    "Urabrask": """
        p0: Urabrask
        p0 hand: 3 Shock
        p1: Hill Giant
        p0 cast Shock -> p1
        p0 cast Shock -> p1
        = p0 cant activate Urabrask
        p0 cast Shock -> p1
        = life 20 11
        p0 activate Urabrask
        = life 20 8
        = p1 board none
        to p0 main
        = p0 count Treasure 3
        = p0 cant cast Shock
        to p1 main
        to p0 main
        = Urabrask is creature
        p0 cast Shock -> p1
        = life 20 5
        = p0 exile Shock
    """,
    "Spellweaver Helix": """
        p0 hand: Spellweaver Helix; Shock
        p1 hand: Divination
        p0 graveyard: Divination; Lava Axe; Shock
        p1 graveyard: Divination
        p0 cast Spellweaver Helix -> Divination; Lava Axe; yes
        = p0 exile Divination; Lava Axe
        p0 cast Shock -> p1
        = life 20 18
        to p1 main
        p1 cast Divination -> 0:yes; 0:Lava Axe; 0:p1
        = life 20 13
        = p0 exile Divination; Lava Axe
    """,
    "Dawnhand Dissident": """
        p0: Dawnhand Dissident; Craw Wurm (charge 1)
        p0 graveyard: Hill Giant
        p0 activate Dawnhand Dissident #2 -> Hill Giant; Craw Wurm
        = Craw Wurm 4/2
        p0 cast Hill Giant -> Craw Wurm; Craw Wurm
        = Craw Wurm 6/4
        = p0 board Dawnhand Dissident; Craw Wurm; Hill Giant
        --- another's card
        p0: Dawnhand Dissident; Craw Wurm (charge 3)
        p1 graveyard: Hill Giant
        p0 activate Dawnhand Dissident #2 -> Craw Wurm
        = p1 exile Hill Giant
        = p0 cant cast Hill Giant
    """,
    "Yenna, Redtooth Regent": """
        p0: Yenna, Redtooth Regent; Honor of the Pure
        p0 activate Yenna, Redtooth Regent
        = p0 count Honor of the Pure 2
        = Yenna, Redtooth Regent tapped
        to p0 main
        = p0 cant activate Yenna, Redtooth Regent
        --- an Aura
        p0: Yenna, Redtooth Regent; Hill Giant; Craw Wurm; Holy Strength (on Hill Giant)
        p0 activate Yenna, Redtooth Regent -> Craw Wurm
        = Craw Wurm 7/6
        = Yenna, Redtooth Regent untapped
    """,
    "Wyll's Reversal": """
        p0: Emrakul, the Aeons Torn
        p0 hand: Wyll's Reversal
        p1 hand: Shock
        p1 cast Shock -> p0 ...
        p0 cast Wyll's Reversal -> p1; p1
        = life 20 16
        --- no target
        p0 hand: Wyll's Reversal
        p1 hand: Divination
        start: p1 main
        p1 cast Divination ...
        = p0 cant cast Wyll's Reversal
    """,
    "Aurora Shifter": """
        p0: Aurora Shifter; Hill Giant (tapped); Craw Wurm (tapped)
        p0 hand: 2 Glimmer of Genius
        p0 cast Glimmer of Genius
        to p0 main2 -> yes; Hill Giant
        = p0 energy 0
        = p0 count Hill Giant 2
        to p0 main
        p0 cast Glimmer of Genius
        to p0 main2 -> yes; Craw Wurm
        = p0 count Craw Wurm 2
        = p0 count Hill Giant 1
    """,
    "Bewitching Leechcraft": """
        p0 hand: Bewitching Leechcraft
        p1: Hill Giant (+1/+1 2)
        p0 cast Bewitching Leechcraft -> Hill Giant
        = Hill Giant tapped
        to p1 upkeep
        = Hill Giant 4/4
        = Hill Giant untapped
        attack Hill Giant at p0
        to p1 end
        to p1 upkeep
        = Hill Giant 3/3
        = Hill Giant untapped
        attack Hill Giant at p0
        to p1 end
        to p1 upkeep
        = Hill Giant 3/3
        = Hill Giant tapped
    """,
    "Storyweave": """
        p0: History of Benalia (lore 0)
        p0 lands: 12 Forest; 12 Plains; 6 Mountain
        p0 hand: Storyweave; Replenish; Hill Giant
        p0 graveyard: Courser of Kruphix; Nyx-Fleece Ram
        p0 cast Storyweave
        = p0 graveyard History of Benalia; Storyweave; Courser of Kruphix; Nyx-Fleece Ram
        p0 cast Hill Giant
        = Hill Giant 3/3
        p0 cast Replenish
        = Courser of Kruphix 4/6
        = Nyx-Fleece Ram 2/7
        --- one that has entered before, and then a single one, and no more
        p0: History of Benalia (lore 0)
        p0 lands: 12 Forest; 12 Plains; 6 Mountain
        p0 hand: Storyweave; 2 Courser of Kruphix; Nyx-Fleece Ram
        resolve
        p0 cast Nyx-Fleece Ram
        p0 cast Storyweave -> mode 2
        p0 cast Courser of Kruphix
        = Courser of Kruphix 4/6
        = Nyx-Fleece Ram 0/5
        p0 cast Courser of Kruphix
        = Courser of Kruphix +1/+1 2
    """,
    "Cover of Winter": """
        start: p1 main
        p0: Cover of Winter (age 2); Runeclaw Bear; Wall of Stone
        p1: Hill Giant; Craw Wurm; Colossal Dreadmaw
        p1 hand: Shock
        attack Hill Giant at p0; Craw Wurm at p0; Colossal Dreadmaw at p0 | Wall of Stone blocks Colossal Dreadmaw
        = life 15 20
        = Wall of Stone damage 4
        p1 cast Shock -> p0
        = life 13 20
    """,
    "Ancient Imperiosaur": """
        p0: 2 Hill Giant
        p0 lands: 5 Forest
        p0 hand: Ancient Imperiosaur
        p0 cast Ancient Imperiosaur
        = Ancient Imperiosaur 10/10
        --- without convoke
        p0 lands: 7 Forest
        p0 hand: Ancient Imperiosaur
        p0 cast Ancient Imperiosaur
        = Ancient Imperiosaur 6/6
    """,
    "Rain of Riches": """
        p0 lands: 5 Mountain
        p0 hand: Rain of Riches; 2 Shock
        p0 library: Hill Giant; Ornithopter; Island; Memnite
        p0 cast Rain of Riches
        = p0 count Treasure 2
        p0 cast Shock -> p1; Ornithopter
        = p0 count Ornithopter 1
        p0 cast Shock -> p1
        = p0 count Memnite 0
        = life 20 16
    """,
    "Escaped Shapeshifter": """
        p0: Escaped Shapeshifter
        p1: Serra Angel; White Knight
        p1 hand: Murder; Shock
        = Escaped Shapeshifter has Flying
        = Escaped Shapeshifter has First strike
        = Escaped Shapeshifter lacks Trample
        = p1 cast Murder targets Serra Angel
        = p1 cast Shock targets Escaped Shapeshifter; Serra Angel; White Knight; me; opp
        --- its controller's creatures don't count, nor another Shapeshifter
        p0: Escaped Shapeshifter; Serra Angel
        p1: Hill Giant
        = Escaped Shapeshifter lacks Flying
    """,
    "Esix, Fractal Bloom": """
        p0: Esix, Fractal Bloom; Craw Wurm
        p0 hand: 2 Raise the Alarm
        p0 cast Raise the Alarm -> yes; Craw Wurm
        = p0 count Craw Wurm 3
        p0 cast Raise the Alarm
        = p0 count Soldier 2
        = p0 count Craw Wurm 3
        --- the first time is over, even if they were as they are
        p0: Esix, Fractal Bloom; Craw Wurm
        p0 hand: 2 Raise the Alarm
        p0 cast Raise the Alarm -> no
        p0 cast Raise the Alarm
        = p0 count Soldier 4
        --- not in another's turn
        start: p1 main
        p0: Esix, Fractal Bloom; Craw Wurm
        p0 hand: Raise the Alarm
        p0 cast Raise the Alarm
        = p0 count Soldier 2
    """,
    "Wildgrowth Archaic": """
        p0: Wildgrowth Archaic (+1/+1 1)
        p0 lands: Mountain; Forest; Island; Plains
        p0 hand: Hill Giant
        p0 cast Hill Giant
        = Hill Giant 7/7
        --- one color
        p0: Wildgrowth Archaic (+1/+1 1)
        p0 lands: 6 Mountain
        p0 hand: Hill Giant; Ornithopter
        p0 cast Hill Giant
        = Hill Giant 4/4
        p0 cast Ornithopter
        = Ornithopter 0/2
    """,
    "Jade Orb of Dragonkind": """
        p0: Jade Orb of Dragonkind
        p0 lands: 5 Mountain
        p0 hand: Shivan Dragon
        p0 cast Shivan Dragon
        = Shivan Dragon 6/6
        = Shivan Dragon has Hexproof
        to p1 main
        = Shivan Dragon has Hexproof
        to p0 main
        = Shivan Dragon lacks Hexproof
        --- not a Dragon
        p0: Jade Orb of Dragonkind
        p0 lands: 3 Mountain
        p0 hand: Hill Giant
        p0 cast Hill Giant
        = Hill Giant 3/3
    """,
    "Splintering Wind": """
        p0: Splintering Wind; Runeclaw Bear
        p1: Hill Giant
        p0 activate Splintering Wind -> Hill Giant
        = Hill Giant damage 1
        = Splinter 1/1
        = Splinter has Flying
        to p0 upkeep -> no
        = p0 count Splinter 0
        = life 19 20
        = Runeclaw Bear damage 1
        = Hill Giant damage 0
    """,
    "Pledge of Loyalty": """
        p0: Serra Angel; Pledge of Loyalty (on Serra Angel); Hill Giant
        p1 hand: Shock; Murder; Path to Exile
        = p1 cast Shock targets Hill Giant; me; opp
        = p1 cast Path to Exile targets Hill Giant
        = p1 cast Murder targets Hill Giant; Serra Angel
        = p0 board Serra Angel; Pledge of Loyalty; Hill Giant
    """,
    "Rebbec, Architect of Ascension": """
        p0: Rebbec, Architect of Ascension; Ornithopter; Bonesplitter
        p1 hand: Fragmentize; Smash to Smithereens
        = p0 activate Bonesplitter targets Rebbec, Architect of Ascension
        = p1 cant cast Fragmentize
        = p1 cast Smash to Smithereens targets Bonesplitter; Ornithopter
    """,
    "Helm of the Ghastlord": """
        p0: Baleful Strix; Helm of the Ghastlord (on Baleful Strix)
        p1 hand: Shock
        = Baleful Strix 3/3
        attack Baleful Strix at p1
        = p0 hand Wastes
        = p1 hand none
        --- only blue
        p0: Air Elemental; Helm of the Ghastlord (on Air Elemental)
        p1 hand: Shock
        = Air Elemental 5/5
        attack Air Elemental at p1
        = p0 hand Wastes
        = p1 hand Shock
    """,
    "Old-Growth Troll": """
        p0: Old-Growth Troll
        p0 lands: Forest; 2 Mountain
        p1 hand: Murder
        p1 cast Murder -> Old-Growth Troll
        = Old-Growth Troll is Aura
        = Old-Growth Troll isnt creature
        = Old-Growth Troll isnt Troll
        p0 activate Forest
        = p0 graveyard Old-Growth Troll; Forest
        = Troll Warrior 4/4
        --- stolen: under the control of who had it
        start: p1 main
        p0: Old-Growth Troll
        p1 lands: Forest; 6 Swamp; 3 Mountain
        p1 hand: Murder; Act of Treason
        p1 cast Act of Treason -> Old-Growth Troll
        p1 cast Murder -> Old-Growth Troll
        = p1 board Old-Growth Troll
        = p0 board none
    """,
    "Goblin Artisans": """
        p0: 2 Goblin Artisans
        p0 hand: 2 Ornithopter; Shock
        p0 cast Shock -> p1 ...
        = p0 cant activate Goblin Artisans
        resolve
        p0 cast Ornithopter ...
        p0 activate Goblin Artisans ...
        = p0 cant activate Goblin Artisans
    """,
    "Lwaxana Troi, Charming Guest": """
        p0: Lwaxana Troi, Charming Guest; Soul Warden; Essence Warden
        p0 hand: 2 Hill Giant
        p0 activate Lwaxana Troi, Charming Guest -> Soul Warden
        p0 cast Hill Giant
        = life 23 20
        to p0 upkeep -> Lwaxana Troi, Charming Guest
        = Lwaxana Troi, Charming Guest tapped
        to p0 main
        p0 cast Hill Giant
        = life 26 20
        --- once untapped
        p0: Lwaxana Troi, Charming Guest; Soul Warden
        p0 hand: Hill Giant
        p0 activate Lwaxana Troi, Charming Guest -> Soul Warden
        to p0 upkeep -> none
        to p0 main
        p0 cast Hill Giant
        = life 21 20
        --- once she is gone
        p0: Lwaxana Troi, Charming Guest; Soul Warden
        p0 hand: Hill Giant
        p1 hand: Murder
        p0 activate Lwaxana Troi, Charming Guest -> Soul Warden
        p1 cast Murder -> Lwaxana Troi, Charming Guest
        p0 cast Hill Giant
        = life 21 20
    """,
    # MORE2
}


@pytest.mark.parametrize("card", ALONE)
def test_with_two(card: str) -> None:
    play(ALONE[card])


# ---- Three and more ----

MANY = {
    "Inventive Iteration": """
        p0: Inventive Iteration (transformed)
        p0 hand: Runeclaw Bear
        p1 hand: Shock; Goblin Piker
        p2 hand: Doom Blade
        p0 cast Runeclaw Bear
        = p1 can cast Shock
        = p2 cant cast Doom Blade
        to p1 main
        = p1 cant cast Goblin Piker
        = p1 can cast Shock
        to p0 main
        = p2 can cast Doom Blade
        --- II with nothing in the graveyard, and with something
        p0: Inventive Iteration (lore 1)
        p0 graveyard: Hill Giant
        start: p1 end
        to p0 main
        = p0 hand Wastes; Wastes
        ---
        p0: Inventive Iteration (lore 1)
        p0 graveyard: Bonesplitter
        start: p1 end
        to p0 main
        = p0 hand Bonesplitter; Wastes
    """,
    "Command of Unsummoning": """
        start: p1 main
        p0 hand: Command of Unsummoning
        p2 hand: Command of Unsummoning
        p1: Hill Giant; Serra Angel; Runeclaw Bear
        attack Hill Giant at p0; Serra Angel at p0; Runeclaw Bear at p0 ...
        = p2 cant cast Command of Unsummoning
        p0 cast Command of Unsummoning -> Hill Giant; Serra Angel
        = p1 hand Hill Giant; Serra Angel
        = p1 board Runeclaw Bear
    """,
    "Sail into the West": """
        p0 hand: Sail into the West
        p0 graveyard: Shock; Hill Giant; Island
        p1 graveyard: Serra Angel
        p2 graveyard: Runeclaw Bear; Island
        p2 hand: Goblin Piker
        p0 cast Sail into the West -> mode 1; mode 1; mode 2; Shock; Hill Giant; Serra Angel; none
        = p0 hand Shock; Hill Giant
        = p1 hand Serra Angel
        = p2 hand Goblin Piker
        = p2 graveyard Runeclaw Bear; Island
        = p0 exile Sail into the West
        --- embark
        p0 hand: Sail into the West; Shock
        p1 hand: Hill Giant
        p2 hand: Goblin Piker; Serra Angel
        p0 cast Sail into the West -> mode 2; mode 1; mode 2; 0:yes; 1:no; 2:yes
        = p0 hand 7 Wastes
        = p1 hand Hill Giant
        = p2 hand 7 Wastes
        = p2 graveyard Goblin Piker; Serra Angel
        = p0 graveyard Shock; Sail into the West
    """,
    "Haunting Imitation": """
        p0 hand: Haunting Imitation
        p0 library: Serra Angel
        p1 library: Island; Hill Giant
        p2 library: Llanowar Elves
        p0 cast Haunting Imitation
        = p0 board Serra Angel; Llanowar Elves
        = Llanowar Elves 1/1
        = Serra Angel 1/1
        = Llanowar Elves is Spirit
        = Llanowar Elves is Elf
        = Llanowar Elves has Flying
        = p2 top Llanowar Elves
        = p0 graveyard Haunting Imitation
        --- no creature card
        p0 hand: Haunting Imitation
        p0 library: Shock
        p1 library: Island; Hill Giant
        p2 library: Shock
        p0 cast Haunting Imitation
        = p0 board none
        = p0 hand Haunting Imitation
    """,
    "Cavalcade of Calamity": """
        p0: Cavalcade of Calamity; Llanowar Elves; Ornithopter; Goblin Piker
        p2: Chandra, Flame's Fury (loyalty 4)
        attack Llanowar Elves at p1; Ornithopter at Chandra, Flame's Fury; Goblin Piker at p2
        = life 20 18 18
        = Chandra, Flame's Fury loyalty 3
    """,
    "Raid Bombardment": """
        p0: Raid Bombardment; Goblin Piker; Hill Giant
        p2: Chandra, Flame's Fury (loyalty 5)
        attack Goblin Piker at Chandra, Flame's Fury; Hill Giant at p1
        = life 20 17 20
        = Chandra, Flame's Fury loyalty 2
    """,
    "The Fall of Kroog": """
        p0 hand: The Fall of Kroog
        p0: Llanowar Elves
        p1: Llanowar Elves
        p2: Llanowar Elves; Runeclaw Bear
        p2 lands: Mutavault; Island
        p0 cast The Fall of Kroog -> p2; Mutavault
        = life 20 20 17
        = p2 board Runeclaw Bear
        = p1 board Llanowar Elves
        = p0 board Llanowar Elves
    """,
    "Ancient Vendetta": """
        p0 hand: Ancient Vendetta
        p1 hand: Shock
        p2 hand: Shock; Island
        p2 graveyard: 2 Shock
        p2 library: Shock; Hill Giant; Shock
        p0 cast Ancient Vendetta -> p2; Shock; Shock; Shock; Shock; Shock
        = p2 exile 4 Shock
        = p1 hand Shock
        --- a name that nobody has
        p0 hand: Ancient Vendetta
        p2 hand: Shock
        p0 cast Ancient Vendetta -> p2; Hill Giant
        = p2 hand Shock
        = p2 exile none
    """,
    "Kitesail Skirmisher": """
        p0: Kitesail Skirmisher; Hill Giant; Runeclaw Bear; Goblin Piker
        p2: Chandra, Flame's Fury (loyalty 5)
        attack Kitesail Skirmisher at p1; Hill Giant at p1; Runeclaw Bear at p2; Goblin Piker at Chandra, Flame's Fury -> Hill Giant ...
        = Hill Giant has Flying
        = Runeclaw Bear lacks Flying
        --- nobody else attacks that player
        p0: Kitesail Skirmisher; Runeclaw Bear
        p2:
        attack Kitesail Skirmisher at p1; Runeclaw Bear at p2 ...
        = Runeclaw Bear lacks Flying
        = unasked Targets
        --- encore, one for each opponent
        p0 graveyard: Kitesail Skirmisher
        p2:
        p0 activate Kitesail Skirmisher
        = p0 count Kitesail Skirmisher 2
        = p0 exile Kitesail Skirmisher
    """,
    "Bellowing Mauler": """
        p0: Bellowing Mauler; Runeclaw Bear
        p1: Serra Angel; Hill Giant
        p2: Memnite
        to p0 end -> 0:yes; 0:Runeclaw Bear; 1:yes; 1:Hill Giant; 2:no
        = p0 board Bellowing Mauler
        = p1 board Serra Angel
        = p2 board Memnite
        = life 20 20 16
        --- who has none, and whose turn
        p0: Bellowing Mauler
        p2:
        to p0 end -> no
        = life 16 16 16
        to p1 end
        = life 16 16 16
    """,
    "Ninja Teen": """
        p0: Ninja Teen; Runeclaw Bear
        p0 hand: Disperse; Shock
        p1: Goblin Piker
        p2:
        p0 cast Disperse -> Runeclaw Bear
        = life 20 19 19
        p0 cast Shock -> Goblin Piker
        = life 20 19 19
        p0 activate Ninja Teen
        --- the levels
        p0: Ninja Teen; Hill Giant
        p2: Goblin Piker
        p0 graveyard: Runeclaw Bear; Shock
        p0 activate Ninja Teen
        = Hill Giant 4/3
        = Hill Giant has Menace
        = Goblin Piker 2/1
        p0 activate Ninja Teen
        = p0 cant cast Runeclaw Bear
        attack Hill Giant at p1 ...
        to p0 blocks
        = p0 can cast Runeclaw Bear
        p0 cast Runeclaw Bear
        = Runeclaw Bear tapped
        = Runeclaw Bear 3/2
        = p0 hand Hill Giant
    """,
    "Reward the Faithful": """
        p0 hand: Reward the Faithful
        p0: Hill Giant
        p1: Serra Angel
        p2:
        p0 cast Reward the Faithful -> p0; p2
        = life 24 20 24
        --- nobody
        p0 hand: Reward the Faithful
        p0: Hill Giant
        p2: Memnite
        p0 cast Reward the Faithful -> none
        = life 20 20 20
    """,
    "Tinybones Joins Up": """
        p0 hand: Tinybones Joins Up; Isamaru, Hound of Konda; Hill Giant
        p1 hand: Shock; Island
        p2 hand: Serra Angel
        p1 library: Goblin Piker
        p2 library: Runeclaw Bear
        p0 cast Tinybones Joins Up -> p1; p2; 1:Island
        = p1 hand Shock
        = p2 hand none
        p0 cast Hill Giant
        = life 20 20 20
        p0 cast Isamaru, Hound of Konda -> p1; p2
        = life 20 19 19
        = p1 graveyard Island; Goblin Piker
        = p2 graveyard Serra Angel; Runeclaw Bear
    """,
    "Gleaming Splendor": """
        p0: Gleaming Splendor
        p2:
        p0 activate Gleaming Splendor -> p1; p2
        = p0 board Gleaming Splendor
        p0 activate Gleaming Splendor -> p0; p2
        = p0 board Gleaming Splendor; Treasure
        p0 activate Gleaming Splendor -> p0; p2
        = p0 board Gleaming Splendor
    """,
    "Traveling Plague": """
        p0: Runeclaw Bear
        p2: Hill Giant; Traveling Plague (on Hill Giant) (plague 2)
        p1: Serra Angel
        start: p0 end
        = Hill Giant 1/1
        to p1 upkeep -> 2:Serra Angel
        = p2 board Traveling Plague
        = Serra Angel 4/4
        to p2 upkeep
        = Serra Angel 3/3
    """,
    "The Long Reach of Night": """
        p0 hand: The Long Reach of Night
        p0: Runeclaw Bear
        p1: Hill Giant; Serra Angel
        p1 hand: Shock
        p2: Goblin Piker
        p2 hand: Island; Shock
        p0 cast The Long Reach of Night -> 1:no; 2:yes; 2:Island; 1:Hill Giant
        = p1 board Serra Angel
        = p1 hand Shock
        = p2 board Goblin Piker
        = p2 hand Shock
        = p0 board The Long Reach of Night; Runeclaw Bear
        --- the back
        p0: The Long Reach of Night (transformed)
        p1 graveyard: Hill Giant; 2 Runeclaw Bear; Shock
        p2 graveyard: Serra Angel
        attack Animus of Night's Reach at p1 ...
        = Animus of Night's Reach 3/4
        --- nobody has a card to discard
        p0 hand: The Long Reach of Night
        p1: Hill Giant
        p2:
        p0 cast The Long Reach of Night
        = p1 board none
    """,
    "Eager Construct": """
        p0 hand: Eager Construct
        p0 library: Shock
        p1 library: Hill Giant
        p2 library: Serra Angel
        p0 cast Eager Construct -> 0:yes; 0:Shock; 1:no; 2:yes; 2:Serra Angel
        = p0 top Wastes
        = p1 top Hill Giant
        = p2 top Wastes
    """,
    "Myr Custodian": """
        p0 hand: Myr Custodian
        p0 library: Shock; Island
        p1 library: Hill Giant
        p2 library: Serra Angel
        p0 cast Myr Custodian -> 0:Shock; 1:yes; 1:Hill Giant; 2:no
        = p0 top Island
        = p1 top Wastes
        = p2 top Serra Angel
    """,
    "Olórin's Searing Light": """
        p0 hand: Olórin's Searing Light
        p0 graveyard: 2 Shock
        p0: Colossal Dreadmaw
        p1: Serra Angel; Hill Giant
        p2: Hill Giant; Craw Wurm; Runeclaw Bear
        p0 cast Olórin's Searing Light
        = p1 exile Serra Angel
        = p2 exile Craw Wurm
        = life 20 16 14
        = p0 board Colossal Dreadmaw
        --- one such card, and a player with no creature
        p0 hand: Olórin's Searing Light
        p0 graveyard: Shock; Hill Giant
        p1: Serra Angel; Air Elemental
        p2:
        p0 cast Olórin's Searing Light -> 1:Air Elemental
        = p1 board Serra Angel
        = life 20 20 20
    """,
    "Gift of Perfection": """
        p0 hand: Gift of Perfection
        p1 library: Shock; Hill Giant; Island
        p2 library: Island; Shock; Serra Angel; Divination
        p0 cast Gift of Perfection -> Serra Angel
        = p0 board Serra Angel
        = p1 top Island
        = p2 top Divination
    """,
    "Lightning Storm": """
        p0 hand: Lightning Storm; Island
        p1 hand: 2 Forest; Shock
        p2:
        p0 cast Lightning Storm -> p1 ...
        p1 activate Lightning Storm ...
        one -> p2
        p0 activate Lightning Storm -> p2
        = life 20 20 13
        = p1 hand Forest; Shock
        = p0 hand none
    """,
    "Lobelia, Defender of Bag End": """
        p0 hand: Lobelia, Defender of Bag End
        p0: 2 Ornithopter
        p1 library: Hill Giant
        p2 library: Serra Angel; Shock
        p0 cast Lobelia, Defender of Bag End
        = p1 count land 20
        = p2 top Shock
        to p0 upkeep
        to p0 main
        p0 activate Lobelia, Defender of Bag End -> mode 1; Ornithopter
        p0 cast Serra Angel
        = p0 untapped 20
        = p0 board Lobelia, Defender of Bag End; Ornithopter; Serra Angel
        = p0 cant cast Hill Giant
        --- the other mode
        p0: Lobelia, Defender of Bag End; Ornithopter
        p1:
        p2:
        p0 activate Lobelia, Defender of Bag End -> mode 2
        = life 22 18 18
    """,
    "Coram, the Undertaker": """
        p0: Coram, the Undertaker
        p0 graveyard: Runeclaw Bear
        p1 graveyard: Serra Angel
        p0 library: Hill Giant
        p1 library: Mountain
        p2 library: Shock; Island
        = Coram, the Undertaker 4/5
        attack Coram, the Undertaker at p1 ...
        = p0 cant cast Runeclaw Bear
        p0 cast Shock -> p2
        = life 20 20 18
        = p2 graveyard Shock
        to p0 main2
        = p0 cant cast Hill Giant
        p0 play Mountain
        = p0 count land 21
    """,
    "Eye of Doom": """
        p0 hand: Eye of Doom
        p0: Hill Giant
        p1: Serra Angel; Bonesplitter
        p2: Runeclaw Bear
        p0 cast Eye of Doom -> 0:Serra Angel; 1:Hill Giant; 2:Hill Giant
        = Hill Giant doom 2
        = Serra Angel doom 1
        p0 activate Eye of Doom
        = p0 board none
        = p1 board Bonesplitter
        = p2 board Runeclaw Bear
    """,
    "Rampage of the Clans": """
        p0 hand: Rampage of the Clans
        p0: Bonesplitter; Honor of the Pure
        p1: Darksteel Ingot; Ornithopter
        p2: Hill Giant
        p0 cast Rampage of the Clans
        = p0 board 2 Centaur
        = p1 board Darksteel Ingot; Centaur
        = p2 board Hill Giant
    """,
    "Awaken the Erstwhile": """
        p0 hand: Awaken the Erstwhile; Shock
        p1 hand: 3 Island
        p2:
        p0 cast Awaken the Erstwhile
        = p0 board Zombie
        = p1 board 3 Zombie
        = p2 board none
        = p1 hand none
    """,
    "Even the Odds": """
        p0 hand: 2 Even the Odds
        p1: Hill Giant
        p2: Hill Giant; Serra Angel
        p0 cast Even the Odds
        = p0 board 3 Soldier
        = p0 cant cast Even the Odds
        --- as many as one of them has
        p0 hand: Even the Odds
        p1: Hill Giant
        p2:
        = p0 cant cast Even the Odds
    """,
    "Joyful Stormsculptor": """
        p0: Joyful Stormsculptor; Hill Giant
        p0 hand: Siege Wurm; Shock
        p1: Serra Angel
        p2:
        p0 cast Siege Wurm
        = life 20 19 19
        = Serra Angel damage 0
        p0 cast Shock -> p1
        = life 20 17 19
    """,
    "Winds of Abandon": """
        p0 hand: Winds of Abandon
        p0: Runeclaw Bear
        p1: Hill Giant; Serra Angel
        p2: Runeclaw Bear
        p1 library: Shock; Forest; Island
        p2 library: Shock; Shock; Swamp
        p0 cast Winds of Abandon -> alt; 1:Forest; 1:Island; 2:Swamp
        = p1 board none
        = p2 board none
        = p0 board Runeclaw Bear
        = p1 count land 22
        = p2 count land 21
        = p1 untapped 20
        --- only one
        p0 hand: Winds of Abandon
        p1: Hill Giant; Serra Angel
        p1 library: Forest
        p2:
        p0 cast Winds of Abandon -> Hill Giant; Forest
        = p1 exile Hill Giant
        = p1 count land 21
        = p1 board Serra Angel
    """,
    "Conjurer's Ban": """
        p0 hand: Conjurer's Ban; Mutavault; Shock
        p1 hand: Mutavault; Shock
        p2 hand: Mutavault
        p0 cast Conjurer's Ban -> Mutavault
        = p0 hand Mutavault; Shock; Wastes
        = p0 cant play Mutavault
        to p1 main
        = p1 cant play Mutavault
        = p1 can cast Shock
        to p2 main
        = p2 cant play Mutavault
        to p0 main
        = p0 can play Mutavault
    """,
    "Grim Reminder": """
        start: p1 main
        p0 hand: Grim Reminder
        p0 library: Shock; Island
        p1 hand: 2 Shock
        p2 hand: Shock; Divination
        p1 cast Shock -> p2
        p1 cast Shock -> p2
        p2 cast Shock -> p1
        p0 cast Grim Reminder -> Shock
        = life 20 12 10
        --- who cast something else
        start: p2 main
        p0 hand: Grim Reminder
        p0 library: Shock; Island
        p1 hand: Shock
        p2 hand: Divination
        p1 cast Shock -> p2
        p2 cast Divination
        p0 cast Grim Reminder -> Shock
        = life 20 14 18
        = p0 cant activate Grim Reminder
        to p0 upkeep
        = p0 can activate Grim Reminder
    """,
    "Arena": """
        p0: Arena; Colossal Dreadmaw
        p1: Hill Giant; Serra Angel
        p2: Runeclaw Bear
        p0 activate Arena -> p1; 1:Hill Giant
        = p1 board Serra Angel
        = Colossal Dreadmaw damage 3
        = Colossal Dreadmaw tapped
    """,
    "Bloatfly Swarm": """
        p0 hand: Bloatfly Swarm
        p1 hand: 2 Shock; Lightning Bolt
        p2:
        p0 cast Bloatfly Swarm
        = Bloatfly Swarm 5/5
        p1 cast Shock -> Bloatfly Swarm
        = Bloatfly Swarm 3/3
        = Bloatfly Swarm damage 0
        = p0 rad 2
        = p1 rad 2
        = p2 rad 2
        p1 cast Lightning Bolt -> Bloatfly Swarm
        = p0 board none
        = p2 rad 5
    """,
    "Benthic Anomaly": """
        p0 hand: Benthic Anomaly; Murder
        p1: Serra Angel; Hill Giant
        p2: Craw Wurm; Llanowar Elves
        p0 cast Benthic Anomaly -> Serra Angel; Craw Wurm; Serra Angel
        = p0 board Benthic Anomaly; Serra Angel
        = p0 Serra Angel 10/8
        p0 cast Murder -> Serra Angel
        = Serra Angel 10/8
        = Serra Angel is Eldrazi
        = Serra Angel isnt Angel
        = Serra Angel isnt white
        = Serra Angel has Flying
    """,
    "Discordant Spirit": """
        p0: Discordant Spirit
        p1: Hill Giant
        p2: Serra Angel
        start: p1 main
        attack Hill Giant at p0
        to p1 end
        = Discordant Spirit +1/+1 3
        to p2 main
        attack Serra Angel at p0
        to p2 end
        = Discordant Spirit +1/+1 7
        to p0 end
        = Discordant Spirit +1/+1 0
    """,
    "Erithizon": """
        p0: Erithizon
        p1: Hill Giant
        p2: Serra Angel
        attack Erithizon at p2 -> 2:Hill Giant
        = Hill Giant +1/+1 1
        = life 20 20 16
    """,
    "Flamebreak": """
        p0 hand: Flamebreak
        p0: Craw Wurm
        p1: Serra Angel; Drudge Skeletons
        p2: Hill Giant
        p1 activate Drudge Skeletons
        p0 cast Flamebreak
        = life 17 17 17
        = p1 board Serra Angel
        = Serra Angel damage 0
        = p2 board none
        = Craw Wurm damage 3
    """,
    "Pillar Tombs of Aku": """
        p0: Pillar Tombs of Aku; Hill Giant
        p1: Runeclaw Bear
        p2: Serra Angel
        to p1 upkeep -> 1:yes
        = p1 board none
        = life 20 20 20
        = p0 board Pillar Tombs of Aku; Hill Giant
        to p2 upkeep -> 2:no
        = life 20 20 15
        = p0 board Hill Giant
        = p2 board Serra Angel
        --- who has none
        p0: Pillar Tombs of Aku; Hill Giant
        p1:
        p2: Serra Angel
        to p1 upkeep
        = life 20 15 20
        = p0 board Hill Giant
    """,
    "Sokrates, Athenian Teacher": """
        p0: Sokrates, Athenian Teacher
        p1: Craw Wurm; Hill Giant
        p1 hand: Shock
        p2:
        start: p1 main
        p0 activate Sokrates, Athenian Teacher -> Craw Wurm
        attack Craw Wurm at p2; Hill Giant at p2
        = life 20 20 17
        = p1 hand 3 Wastes; Shock
        = p2 hand 3 Wastes
        = p0 hand none
    """,
    "The Phasing of Zhalfir": """
        start: p0 main
        p0: Hill Giant
        p0 hand: The Phasing of Zhalfir; Act of Treason; Raise the Alarm
        p1: Serra Angel; Darksteel Myr
        p2: Craw Wurm; Runeclaw Bear
        p0 lands: 8 Island; 8 Mountain; 8 Plains
        p0 cast Raise the Alarm
        p0 cast Act of Treason -> Craw Wurm
        p0 cast The Phasing of Zhalfir -> 3
        = p0 board 4 Phyrexian
        = p1 board Darksteel Myr; Phyrexian
        = p2 board Phyrexian
        --- until it is gone
        p0 hand: The Phasing of Zhalfir; Demystify
        p1:
        p2: Serra Angel; Craw Wurm
        p0 cast The Phasing of Zhalfir -> 1; Serra Angel
        to p2 main
        = p2 board Craw Wurm
        to p0 main -> Craw Wurm
        = p2 board none
        p0 cast Demystify -> The Phasing of Zhalfir
        = p2 board none
        to p2 upkeep
        = p2 board Serra Angel; Craw Wurm
    """,
    "The Brothers' War": """
        start: p2 end
        p0: The Brothers' War (lore 1)
        p1: Hill Giant
        p2: Craw Wurm; Runeclaw Bear (tapped)
        p3: Colossal Dreadmaw
        to p0 main -> p1; p2
        to p1 main2
        = life 20 20 17 20
        to p2 main2
        = life 20 12 17 20
        to p3 main2
        = life 20 12 17 20
    """,
    "Mercadia's Downfall": """
        p0: Hill Giant; Runeclaw Bear; Memnite
        p0 hand: Mercadia's Downfall
        p1: Strip Mine; Wasteland
        p2: Strip Mine
        attack Hill Giant at p1; Runeclaw Bear at p2 ...
        p0 cast Mercadia's Downfall
        = Hill Giant 5/3
        = Runeclaw Bear 3/2
        = Memnite 1/1
    """,
    "Zndrsplt's Judgment": """
        p0: Hill Giant
        p0 hand: Zndrsplt's Judgment
        p1: Memnite; Goblin Piker
        p2: Craw Wurm; Serra Angel
        p3: Runeclaw Bear
        p0 cast Zndrsplt's Judgment -> mode 1; mode 2; mode 2; mode 1; Memnite; Craw Wurm
        = p0 board 2 Hill Giant
        = p1 board Goblin Piker
        = p1 hand Memnite
        = p2 board Serra Angel
        = p2 hand Craw Wurm
        = p3 board 2 Runeclaw Bear
    """,
    "Riverchurn Monument": """
        p0: Riverchurn Monument
        p1 graveyard: 3 Shock
        p2 graveyard: 2 Shock
        p0 activate Riverchurn Monument #2 -> p1; p2
        = p1 library 17
        = p2 library 18
        = p0 library 20
    """,
    "Singularity Rupture": """
        p0: Memnite
        p0 hand: Singularity Rupture
        p1: Hill Giant
        p1 library: Shock
        p2: Craw Wurm; Darksteel Myr
        p2 library: Shock; Shock; Shock
        p0 cast Singularity Rupture -> p1; p2
        = p0 board none
        = p1 board none
        = p2 board Darksteel Myr
        = p1 library 11
        = p2 library 12
        = p0 library 20
    """,
    "Echo Chamber": """
        p0: Echo Chamber; Hill Giant
        p1: Craw Wurm
        p2: Serra Angel; Runeclaw Bear
        p0 activate Echo Chamber -> p2; 2:Runeclaw Bear
        = p0 board Echo Chamber; Hill Giant; Runeclaw Bear
        attack Runeclaw Bear at p1
        = life 20 18 20
        to p0 end
        = p0 board Echo Chamber; Hill Giant
        = p2 board Serra Angel; Runeclaw Bear
    """,
    "Doomsday Confluence": """
        p0: Runeclaw Bear
        p0 hand: Doomsday Confluence
        p1: Hill Giant
        p1 hand: Shock
        p2: Memnite
        p2 hand: Shock
        p0 cast Doomsday Confluence -> 3; mode 1; mode 2; mode 3
        = p0 board Dalek
        = p1 board none
        = p2 board Memnite
        = p1 hand none
        = p2 hand none
    """,
    "The Pandorica": """
        p0: The Pandorica
        p1: Serra Angel (tapped)
        p2: Craw Wurm
        p0 activate The Pandorica -> Serra Angel
        = p1 board none
        to p1 main
        = p1 board none
        = p0 cant activate The Pandorica
        to p0 main -> none
        = p1 board Serra Angel
        = Serra Angel untapped
    """,
    "Donatello's Science Lesson": """
        p0 hand: Donatello's Science Lesson
        p1: Hill Giant
        p2: Serra Angel; Runeclaw Bear
        p0 cast Donatello's Science Lesson -> Hill Giant; Serra Angel; p0; p2
        = Hill Giant tapped
        = Serra Angel tapped
        = Runeclaw Bear untapped
        = p0 hand Wastes
        = p1 hand none
        = p2 hand Wastes
        --- nobody
        p0 hand: Donatello's Science Lesson
        p2:
        p0 cast Donatello's Science Lesson -> none
        = p0 hand none
    """,
    "March of Souls": """
        p0 hand: March of Souls
        p0: Runeclaw Bear
        p1: Hill Giant; Darksteel Colossus; Drudge Skeletons
        p2: 2 Llanowar Elves
        p1 activate Drudge Skeletons
        p0 cast March of Souls
        = p0 board Spirit
        = p1 board Darksteel Colossus; Spirit; Spirit
        = p2 board 2 Spirit
        = p2 count White 2
    """,
    "Soul of Emancipation": """
        p0 hand: Soul of Emancipation
        p0: Bonesplitter
        p1: Hill Giant; Darksteel Colossus
        p2: Honor of the Pure
        p0 cast Soul of Emancipation -> Bonesplitter; Darksteel Colossus; Honor of the Pure
        = p0 board Soul of Emancipation; Angel
        = p1 board Hill Giant; Darksteel Colossus; Angel
        = p2 board Angel
        = p1 count Angel 1
        --- nothing chosen
        p0 hand: Soul of Emancipation
        p2: Hill Giant
        p0 cast Soul of Emancipation -> none
        = p2 board Hill Giant
        = p0 board Soul of Emancipation
    """,
    "Descent of the Dragons": """
        p0 hand: Descent of the Dragons
        p0: Runeclaw Bear
        p1: Darksteel Colossus; Hill Giant
        p2: 2 Llanowar Elves
        p0 cast Descent of the Dragons -> Runeclaw Bear; Darksteel Colossus; Llanowar Elves; Llanowar Elves
        = p0 board Dragon
        = p1 board Darksteel Colossus; Hill Giant
        = p2 board 2 Dragon
        = p0 count Red 1
    """,
    "Hour of Need": """
        p0 hand: Hour of Need
        p0: Runeclaw Bear
        p1: Darksteel Colossus; Hill Giant
        p2: Llanowar Elves
        p0 cast Hour of Need -> Runeclaw Bear; Darksteel Colossus; Llanowar Elves
        = p0 untapped 13
        = p0 board Sphinx
        = p1 board Hill Giant; Sphinx
        = p2 board Sphinx
        --- without targets it costs as much as with one
        p0 hand: Hour of Need
        p2: Hill Giant
        p0 cast Hour of Need -> none
        = p0 untapped 17
        = p2 board Hill Giant
        --- too few lands for two
        p0 hand: Hour of Need
        p0 lands: 4 Island
        p2: Hill Giant; Runeclaw Bear
        p0 cast Hour of Need -> Hill Giant
        = p2 board Sphinx; Runeclaw Bear
    """,
    "Necromentia": """
        p0 hand: Necromentia
        p1 hand: Shock
        p2 hand: 2 Shock; Island
        p2 graveyard: Shock
        p2 library: Shock; Hill Giant
        p0 cast Necromentia -> p2; Shock; Shock; Shock; Shock; Shock
        = p2 exile 4 Shock
        = p2 board 2 Zombie
        = p1 hand Shock
        = p0 board none
        = p2 library 21
    """,
    "Court of Ambition": """
        p0 hand: Court of Ambition
        p1 hand: Shock; Island; Hill Giant
        p2 hand: Shock
        p0 cast Court of Ambition
        to p0 upkeep -> 1:yes; 1:Shock; 1:Island; 2:no
        = life 20 20 14
        = p1 hand Hill Giant; Wastes
        = p2 hand Shock; Wastes
        --- without the crown
        p0: Court of Ambition
        start: p2 end
        p1 hand: Shock; Island
        p2 hand: Shock
        to p0 upkeep -> 1:yes; 1:Island; 2:no
        = life 20 20 17
        = p1 hand Shock
        = p2 hand Shock
    """,
    "Wildfire Howl": """
        p0 hand: Wildfire Howl
        p1: Hill Giant; Runeclaw Bear
        p2: Serra Angel
        p0 cast Wildfire Howl -> kicked; Hill Giant; p2
        = p1 board none
        = Serra Angel damage 2
        = p2 hand Wastes
        = life 20 20 20
        --- no gift
        p0 hand: Wildfire Howl
        p1: Hill Giant; Runeclaw Bear
        p2: Serra Angel
        p0 cast Wildfire Howl
        = p1 board Hill Giant
        = Hill Giant damage 2
        = p2 hand none
    """,
    "Locke, Treasure Hunter": """
        p0: Locke, Treasure Hunter
        p0 library: Island
        p1 library: Shock
        p2 library: Divination
        p1: Hill Giant
        attack Locke, Treasure Hunter at p1 ...
        = p0 count Treasure 1
        = p1 graveyard Shock
        = p0 cant cast Divination
        p0 cast Shock -> p2
        = life 20 20 18
        = p1 graveyard Shock
        --- only one of them, none without a land milled, and only this turn
        p0: Locke, Treasure Hunter
        p0 library: Shock
        p1 library: Shock
        p2 library: Lightning Bolt
        attack Locke, Treasure Hunter at p1 ...
        = p0 count Treasure 0
        p0 cast Lightning Bolt -> p2
        = p0 cant cast Shock
        to p1 upkeep
        = p0 cant cast Shock
    """,
    "King Narfi's Betrayal": """
        p0 hand: King Narfi's Betrayal
        p0 library: Shock; Island; Hill Giant; Shock
        p1 library: Serra Angel; Shock; Island; Island
        p2 library: Shock; Island; Island; Island
        p0 cast King Narfi's Betrayal -> Hill Giant; Serra Angel
        = p0 exile Hill Giant
        = p1 exile Serra Angel
        = p0 cant cast Serra Angel
        to p0 main
        p0 cast Serra Angel
        = p0 board King Narfi's Betrayal; Serra Angel
        to p1 main
        = p0 cant cast Hill Giant
    """,
    "Bandit's Talent": """
        p0 hand: Bandit's Talent
        p1 hand: Shock; Island; Hill Giant
        p2 hand: 2 Island; Forest
        p0 cast Bandit's Talent -> 1:yes; 1:Shock; 2:Island; 2:Island
        = p1 hand Island; Hill Giant
        = p2 hand Forest
        p0 activate Bandit's Talent
        to p1 upkeep
        = life 20 20 20
        to p2 upkeep
        = life 20 20 18
        --- the third level
        p0: Bandit's Talent
        p1 hand: 2 Island
        p2 hand: Forest
        p0 activate Bandit's Talent
        p0 activate Bandit's Talent
        to p0 upkeep
        to p0 main
        = p0 hand 1 Wastes
        --- both with one
        p0: Bandit's Talent
        p1 lands: Island
        p0 lands: 8 Swamp
        p2 hand: none
        p0 activate Bandit's Talent
        p0 activate Bandit's Talent
        to p1 upkeep
        = life 20 18 20
        to p2 upkeep
        = life 20 18 18
        to p0 main
        = p0 hand 3 Wastes
    """,
    "The Curse of Fenric": """
        p0 hand: The Curse of Fenric
        p0: Hill Giant
        p1: Darksteel Colossus; Serra Angel
        p2: Runeclaw Bear; Llanowar Elves
        p0 cast The Curse of Fenric -> Hill Giant; Darksteel Colossus; Runeclaw Bear
        = p0 board The Curse of Fenric; Mutant
        = p1 board Darksteel Colossus; Serra Angel
        = p2 board Llanowar Elves; Mutant
        = Mutant has Deathtouch
        to p0 main -> Serra Angel
        = Fenric 6/6
        = Fenric is Legendary
        = Fenric is Horror
        = Fenric isnt Angel
        = Fenric lacks Flying
        to p0 main
        = p1 board Darksteel Colossus
        = p0 board none
        --- only for one player
        p0 hand: The Curse of Fenric
        p1: Serra Angel
        p2: Runeclaw Bear
        p0 cast The Curse of Fenric -> Runeclaw Bear
        = p1 board Serra Angel
        = p2 board Mutant
        = p0 board The Curse of Fenric
    """,
    "Possessed Portal": """
        p0: Possessed Portal; Ornithopter
        p1 hand: Shock; Island
        p1 lands: Forest
        p2 lands: Mountain
        to p0 end -> 1:yes; 1:Island; 0:Ornithopter
        = p0 board Possessed Portal
        = p1 hand Shock
        = p1 count land 1
        = p2 count land 0
        to p1 main
        = p1 hand Shock
    """,
    "Mystic Barrier": """
        p0 hand: Mystic Barrier
        p0: Hill Giant
        p1: Serra Angel
        p2: Runeclaw Bear
        p3:
        p0 cast Mystic Barrier -> left
        = p0 can attack Hill Giant at p1
        = p0 cant attack Hill Giant at p2
        = p0 cant attack Hill Giant at p3
        to p1 main
        = p1 can attack Serra Angel at p2
        = p1 cant attack Serra Angel at p0
        to p0 upkeep -> right
        = p0 can attack Hill Giant at p3
        = p0 cant attack Hill Giant at p1
    """,
    "Pramikon, Sky Rampart": """
        p0 hand: Pramikon, Sky Rampart
        p0: Hill Giant
        p1: Chandra, Flame's Fury (loyalty 4)
        p2: Teferi's Protege; Jace, Cunning Castaway (loyalty 4)
        p3:
        p0 cast Pramikon, Sky Rampart -> right
        = p0 can attack Hill Giant at p3
        = p0 cant attack Hill Giant at p1
        = p0 cant attack Hill Giant at Chandra, Flame's Fury
        to p3 main
    """,
    "Magus of the Arena": """
        p0: Magus of the Arena; Colossal Dreadmaw
        p1: Hill Giant; Runeclaw Bear
        p2: Serra Angel
        p0 activate Magus of the Arena -> p2; Colossal Dreadmaw
        = Colossal Dreadmaw damage 4
        = Colossal Dreadmaw tapped
        = p2 board none
        --- the opponent chooses which of theirs
        p0: Magus of the Arena; Colossal Dreadmaw
        p1: Hill Giant; Runeclaw Bear
        p2: Serra Angel
        p0 activate Magus of the Arena -> p1; Colossal Dreadmaw; 1:Runeclaw Bear
        = p1 board Hill Giant
    """,
    "Overencumbered": """
        p0 hand: Overencumbered
        p1: Hill Giant; Bonesplitter
        p2: Serra Angel
        p0 cast Overencumbered -> p1
        = p1 board Hill Giant; Bonesplitter; Clue; Food; Junk
        = p0 board Overencumbered
        = p2 board Serra Angel
        to p1 combat -> 1:no
        = p1 cant attack Hill Giant
        to p2 main
        = p2 can attack Serra Angel
        --- paid
        p0 hand: Overencumbered
        p1: Hill Giant
        p2:
        p0 cast Overencumbered -> p1
        to p1 combat -> 1:yes
        = p1 can attack Hill Giant
        = p1 untapped 17
    """,
    "Mask of Intolerance": """
        p0: Mask of Intolerance
        p0 lands: Island
        p1 lands: Island; Swamp; Forest; Mountain
        p2 lands: Island; Swamp; Forest; 3 Forest
        to p1 upkeep
        = life 20 17 20
        to p2 upkeep
        = life 20 17 20
        to p0 upkeep
        = life 20 17 20
    """,
    "Saproling Infestation": """
        p0: Saproling Infestation
        p0 hand: Burst Lightning
        p1 hand: 2 Burst Lightning
        p2:
        p1 cast Burst Lightning -> kicked; p2
        = p0 count Saproling 1
        p1 cast Burst Lightning -> p2
        = p0 count Saproling 1
        p0 cast Burst Lightning -> kicked; p2
        = p0 count Saproling 2
    """,
    "Thornmantle Striker": """
        p0: Llanowar Elves
        p0 hand: 2 Thornmantle Striker
        p1: Hill Giant (+1/+1 3)
        p2: Serra Angel; Llanowar Elves
        p0 cast Thornmantle Striker -> mode 1; Hill Giant
        = Hill Giant +1/+1 1
        p0 cast Thornmantle Striker -> mode 2; Serra Angel
        = Serra Angel 1/1
    """,
    "Fear, Fire, Foes!": """
        p0 hand: Fear, Fire, Foes!
        p0: Llanowar Elves
        p1: Serra Angel; Hill Giant; Llanowar Elves
        p2: Llanowar Elves
        p0 cast Fear, Fire, Foes! -> 4; Serra Angel
        = p1 board Hill Giant
        = Hill Giant damage 1
        = p0 board Llanowar Elves
        = p2 board Llanowar Elves
        --- damage can't be prevented
        p0 hand: Fear, Fire, Foes!
        p1: White Knight; Kor Firewalker
        p2:
        p0 cast Fear, Fire, Foes! -> 2; White Knight
        = p1 board Kor Firewalker
        = Kor Firewalker damage 1
    """,
    "Insult": """
        p0 hand: Insult; Shock
        p1 hand: Shock
        p1: Chandra, Flame's Fury (loyalty 9)
        p2: Hill Giant
        p0 cast Insult
        p0 cast Shock -> p1
        = life 20 16 20
        p1 cast Shock -> p0
        = life 18 16 20
        p0 cast Injury -> Hill Giant; Chandra, Flame's Fury
        = Chandra, Flame's Fury loyalty 5
        = p2 board none
        = p0 exile Insult
    """,
    "Invasion of Regatha": """
        p0 hand: Invasion of Regatha
        p1: Hill Giant; Llanowar Elves
        p2:
        p0 cast Invasion of Regatha -> p1; p2; Llanowar Elves
        = life 20 20 16
        = p1 board Hill Giant
        = p0 board Invasion of Regatha
        --- the back
        p0: Invasion of Regatha (transformed)
        p0 hand: Shock
        p1 hand: Shock
        p2: Hill Giant
        p0 cast Shock -> p2
        = life 20 20 16
        p1 cast Shock -> p2
        = life 20 20 14
        attack Disciples of the Inferno at p1
        = life 20 15 14
    """,
    "Eternal Flame": """
        p0 hand: Eternal Flame
        p0 lands: 5 Mountain
        p1 lands: Mountain
        p2:
        p0 cast Eternal Flame -> p2
        = life 17 20 15
        --- a planeswalker
        p0 hand: Eternal Flame
        p0 lands: 4 Mountain
        p1: Chandra, Flame's Fury (loyalty 5)
        p2:
        p0 cast Eternal Flame -> Chandra, Flame's Fury
        = Chandra, Flame's Fury loyalty 1
        = life 18 20 20
    """,
    "Soul of Shandalar": """
        p0: Soul of Shandalar
        p1: Hill Giant; Chandra, Flame's Fury (loyalty 5)
        p2: Runeclaw Bear
        p0 activate Soul of Shandalar -> p2; Runeclaw Bear
        = life 20 20 17
        = p2 board none
        p0 activate Soul of Shandalar -> Chandra, Flame's Fury; Hill Giant
        = Chandra, Flame's Fury loyalty 2
        = p1 board Chandra, Flame's Fury
        --- from the graveyard, nobody's creature
        p0 graveyard: Soul of Shandalar
        p0: Llanowar Elves
        p1: Hill Giant
        p2:
        p0 activate Soul of Shandalar -> p2
        = life 20 20 17
        = p0 exile Soul of Shandalar
        = p1 board Hill Giant
        = p0 board Llanowar Elves
    """,
    "Mana Web": """
        p0: Mana Web
        p1 lands: 2 Island; Forest; Tundra
        p1 hand: Opt
        p2:
        start: p1 main
        p1 cast Opt
        = p1 untapped 1
        = Tundra tapped
        = p2 untapped 20
        = p0 untapped 20
    """,
    "Nova Pentacle": """
        start: p1 main
        p0: Nova Pentacle
        p1: Craw Wurm; Hill Giant
        p2: Runeclaw Bear
        p0 activate Nova Pentacle -> p1; 1:Runeclaw Bear; 0:Craw Wurm
        attack Craw Wurm at p0; Hill Giant at p0
        = life 17 20 20
        = p2 graveyard Runeclaw Bear
    """,
    "Sliver Gravemother": """
        p0: Sliver Gravemother
        p0 graveyard: Muscle Sliver; Hill Giant
        p1:
        p2:
        = p0 cant activate Hill Giant
        p0 activate Muscle Sliver
        = p0 untapped 18
        = p0 count Muscle Sliver 2
        = p0 exile Muscle Sliver
        = Muscle Sliver has Haste
        attack Muscle Sliver at p1; Muscle Sliver at p2 ...
        to p0 end
        = p0 count Muscle Sliver 0
    """,
    "Nihiloor": """
        p0: Craw Wurm; Hill Giant
        p0 hand: Nihiloor
        p1: Serra Angel; Emrakul, the Aeons Torn
        p2: Runeclaw Bear; Colossal Dreadmaw
        p0 cast Nihiloor -> Craw Wurm; Hill Giant; Serra Angel; Runeclaw Bear
        = p0 board Craw Wurm; Hill Giant; Nihiloor; Serra Angel; Runeclaw Bear
        to p0 main
        attack Serra Angel at p2
        = life 22 18 16
    """,
    "Hama Pashar, Ruin Seeker": """
        p0: Hama Pashar, Ruin Seeker
        p0 hand: Veteran Dungeoneer
        p1 hand: Veteran Dungeoneer
        p2:
        p0 cast Veteran Dungeoneer -> Tomb of Annihilation
        = life 18 18 18
        to p1 main
        p1 cast Veteran Dungeoneer -> Tomb of Annihilation
        = life 17 17 17
    """,
    "Hellish Rebuke": """
        start: p1 main
        p0 hand: Hellish Rebuke
        p1: Hill Giant; Runeclaw Bear
        p1 hand: 2 Shock
        p2: Craw Wurm
        p0 cast Hellish Rebuke
        p1 cast Shock -> p0
        = p1 board Hill Giant; Runeclaw Bear
        = life 18 20 20
        attack Hill Giant at p0; Runeclaw Bear at p2
        = life 15 18 18
        = p1 board Runeclaw Bear
    """,
    "The Guardian of Forever": """
        start: p0 main
        p0: The Guardian of Forever
        p0 hand: Act of Treason
        p1:
        p2: Hill Giant
        p0 cast Act of Treason -> Hill Giant
        p0 activate The Guardian of Forever
        = p2 graveyard Hill Giant
        to p0 end
        = p2 board Hill Giant
        = p0 board The Guardian of Forever
    """,
    "Vazi, Keen Negotiator": """
        p0: Vazi, Keen Negotiator
        p0 hand: 2 Strike It Rich
        p1 lands: none
        p1 hand: Shock
        p2 hand: Shock
        p0 cast Strike It Rich
        p0 cast Strike It Rich
        p0 activate Vazi, Keen Negotiator -> p1
        = p1 count Treasure 2
        p2 cast Shock -> p1
        = p0 hand none
        p1 cast Shock -> p2; Vazi, Keen Negotiator
        = life 20 18 18
        = Vazi, Keen Negotiator +1/+1 1
        = p0 hand Wastes
    """,
    "Winds of Change": """
        p0: Underworld Dreams
        p0 hand: Winds of Change; Shock
        p1 hand: 3 Shock
        p2:
        p0 cast Winds of Change
        = life 20 17 20
        = p1 library 20
        = p2 hand none
    """,
    "Whirlpool Warrior": """
        p0: Whirlpool Warrior; Underworld Dreams
        p0 hand: Whirlpool Warrior
        p1 hand: 2 Shock
        p2 hand: Shock
        p0 activate Whirlpool Warrior
        = life 20 18 19
        = p0 graveyard Whirlpool Warrior
        --- entering is only for its controller
        p0: Underworld Dreams
        p0 hand: Whirlpool Warrior; Shock
        p1 hand: 2 Shock
        p2:
        p0 cast Whirlpool Warrior
        = life 20 20 20
        = p0 library 20
    """,
    "Molten Psyche": """
        p0: 3 Ornithopter
        p0 hand: Molten Psyche; 2 Shock
        p1 hand: 3 Shock
        p2 hand: Shock
        p0 cast Molten Psyche
        = life 20 17 19
        --- two artifacts
        p0: 2 Ornithopter
        p0 hand: Molten Psyche
        p1 hand: 3 Shock
        p2:
        p0 cast Molten Psyche
        = life 20 20 20
    """,
    "Aboleth Spawn": """
        start: p1 main
        p0: Aboleth Spawn
        p1 hand: Flametongue Kavu; Hill Giant
        p1: Soul Warden
        p2: Serra Angel; Air Elemental
        p1 cast Flametongue Kavu -> 1:Serra Angel; 0:yes; 0:Air Elemental
        = p2 board none
        p1 cast Hill Giant
        = life 20 22 20
    """,
    "Auditore Ambush": """
        p0 hand: Auditore Ambush
        p1: Hill Giant
        p2 graveyard: Ezio, Blade of Vengeance; Shock
        p0 cast Auditore Ambush -> mode 1; mode 2; Hill Giant; p2; 2:mode 2
        = p1 hand Hill Giant
        = p2 hand Ezio, Blade of Vengeance
        = p2 graveyard Shock
    """,
    "Guerrilla Tactics": """
        start: p1 main
        p0 hand: Guerrilla Tactics; Shock
        p1 hand: Mind Rot
        p2:
        p1 cast Mind Rot -> p0; p2
        = life 20 20 16
        --- by one's own spell
        p0 hand: Guerrilla Tactics; Shock; Mind Rot
        p1:
        p2:
        p0 cast Mind Rot -> p0
        = life 20 20 20
        = p0 graveyard Guerrilla Tactics; Shock; Mind Rot
    """,
    "Ferropede": """
        p0: Ferropede
        p1:
        p2: Hill Giant (+1/+1 2)
        attack Ferropede at p1 -> Hill Giant; yes
        = Hill Giant 4/4
        = life 20 19 20
    """,
    "Lord of the Forsaken": """
        p0: Lord of the Forsaken; Hill Giant
        p0 lands: Swamp
        p0 graveyard: Shock; Faithless Looting
        p1:
        p2:
        p0 activate Lord of the Forsaken -> p2
        = p2 library 17
        = p1 library 20
        = p0 graveyard Hill Giant; Shock; Faithless Looting
        = p0 cant cast Shock
    """,
    "Ark of Hunger": """
        p0: Ark of Hunger
        p0 library: Shock; Hill Giant
        p1 graveyard: Shock
        p1: Tormod's Crypt
        p2:
        p0 activate Ark of Hunger
        p0 cast Shock -> p1
        = life 21 17 19
        = p0 graveyard Shock
        p1 activate Tormod's Crypt -> p1
        = life 21 17 19
    """,
    "Hallar, the Firefletcher": """
        p0: Hallar, the Firefletcher
        p0 hand: Burst Lightning; Shock
        p1:
        p2:
        p0 cast Shock -> p1
        = life 20 18 20
        p0 cast Burst Lightning -> kicked; p1
        = life 20 13 19
        = Hallar, the Firefletcher 4/4
    """,
    "Drana and Linvala": """
        p0: Drana and Linvala; Prodigal Sorcerer
        p0 lands: Forest
        p1: Royal Assassin
        p2: Wild Mongrel (tapped); Hill Giant (tapped)
        p1 hand: Shock
        = p1 cant activate Royal Assassin
        = p2 cant activate Wild Mongrel
        = p0 can activate Prodigal Sorcerer
        p0 activate Drana and Linvala -> Hill Giant
        = p2 board Wild Mongrel
    """,
    "Thought Hemorrhage": """
        p0 hand: Thought Hemorrhage
        p1 hand: 2 Shock; Hill Giant
        p1 graveyard: Shock
        p1 library: Island; Shock
        p2 hand: Shock
        p0 cast Thought Hemorrhage -> p1; Shock; Shock; Shock; Shock
        = life 20 14 20
        = p1 exile 4 Shock
        = p1 hand Hill Giant
        = p1 library 21
        = p2 hand Shock
    """,
    "Academic Probation": """
        p0 hand: Academic Probation; Shock
        p1 hand: Shock; Opt
        p2 hand: Shock
        p0 cast Academic Probation -> Shock
        = p0 can cast Shock
        = p1 cant cast Shock
        = p1 can cast Opt
        to p2 main
        = p2 cant cast Shock
        to p0 main
        = p2 can cast Shock
        --- a permanent
        p0 hand: Academic Probation
        p1:
        p2: Royal Assassin; Hill Giant
        p0 cast Academic Probation -> mode 2; Royal Assassin
        = p2 cant activate Royal Assassin
        to p2 main
        = p2 cant attack Royal Assassin
        = p2 can attack Hill Giant
    """,
    "Aku Djinn": """
        start: p2 end
        p0: Aku Djinn; Hill Giant
        p1: Runeclaw Bear
        p2: Serra Angel; Memnite
        to p0 upkeep
        = Runeclaw Bear 3/3
        = Serra Angel 5/5
        = Memnite 2/2
        = Hill Giant 3/3
        = Aku Djinn 5/6
    """,
    "Floral Spuzzem": """
        p0: Floral Spuzzem
        p1: Bonesplitter
        p2: Mind Stone
        attack Floral Spuzzem at p1 -> yes
        = p1 board none
        = p2 board Mind Stone
        = life 20 20 20
        --- not wanted
        p0: Floral Spuzzem
        p1: Bonesplitter
        p2:
        attack Floral Spuzzem at p1 -> no
        = p1 board Bonesplitter
        = life 20 18 20
    """,
    "Sands of Time": """
        p0: Sands of Time; Hill Giant (tapped)
        p1: Serra Angel (tapped); Bonesplitter; Honor of the Pure
        p2: Craw Wurm (tapped)
        to p1 upkeep
        = Serra Angel untapped
        = Bonesplitter tapped
        = Honor of the Pure untapped
        = p1 untapped 0
        = Hill Giant tapped
        = Craw Wurm tapped
        = p0 untapped 20
    """,
    "Winter's Chill": """
        start: p1 main
        p0 lands: 3 Snow-Covered Island
        p0 hand: Winter's Chill
        p1: Hill Giant; Craw Wurm; Runeclaw Bear
        p2:
        attack Hill Giant at p0; Craw Wurm at p2; Runeclaw Bear at p2 ...
        p0 cast Winter's Chill -> 2; Hill Giant; Craw Wurm; 1:no; 1:yes; 1:yes
        to p1 main2
        = life 20 20 12
        = p1 board Hill Giant; Craw Wurm; Runeclaw Bear
    """,
    "Infernal Denizen": """
        start: p2 end
        p0: Infernal Denizen; Hill Giant
        p0 lands: Swamp; Island
        p1:
        p2:
        to p0 upkeep -> p2; 2:Hill Giant
        = Infernal Denizen tapped
        = p2 board Hill Giant
        = p1 board none
        --- with two Swamps
        start: p2 end
        p0: Infernal Denizen; Hill Giant
        p0 lands: 2 Swamp; Island
        p1: Serra Angel
        p2:
        to p0 upkeep
        = p0 untapped 1
        = Infernal Denizen untapped
        p0 activate Infernal Denizen -> Serra Angel
        = p0 board Infernal Denizen; Hill Giant; Serra Angel
        --- over when it is gone
        start: p2 end
        p0: Infernal Denizen; Hill Giant
        p0 lands: Swamp; Island
        p1 hand: Murder
        p2:
        to p0 upkeep -> p2; 2:Hill Giant
        p1 cast Murder -> Infernal Denizen
        = p0 board Hill Giant
    """,
    "Ellie, Vengeful Hunter": """
        p0: Ellie, Vengeful Hunter; Hill Giant
        p1:
        p2:
        p0 activate Ellie, Vengeful Hunter -> p2
        = life 18 20 18
        = Ellie, Vengeful Hunter has Indestructible
        = p0 graveyard Hill Giant
        = p0 cant activate Ellie, Vengeful Hunter
    """,
    "Errant Minion": """
        p0: Hill Giant
        p1: Serra Angel; Errant Minion (on Serra Angel)
        p2:
        to p1 upkeep -> 1:1
        = life 20 19 20
        to p2 upkeep
        = life 20 19 20
        to p0 upkeep
        = life 20 19 20
    """,
    "False Cure": """
        p0 hand: False Cure; Healing Salve
        p1 hand: Healing Salve
        p2: Soul Warden
        p2 hand: Memnite
        p0 cast False Cure
        p1 cast Healing Salve -> mode 1; p1
        = life 20 17 20
        p0 cast Healing Salve -> mode 1; p2
        = life 20 17 17
        to p2 main
        p2 cast Memnite
        = life 20 17 18
    """,
    "Keldon Twilight": """
        p0: Keldon Twilight; Runeclaw Bear; Memnite
        p1: Hill Giant
        p1 hand: Ornithopter
        p2: Craw Wurm; Memnite
        to p1 main -> 0:Memnite
        p1 cast Ornithopter
        to p1 end
        = p1 board Ornithopter
        = p0 board Keldon Twilight; Runeclaw Bear
        to p2 main
        attack Memnite at p1
        to p2 end
        = p2 board Craw Wurm; Memnite
    """,
    "Land Equilibrium": """
        p0: Land Equilibrium
        p0 lands: 3 Island
        p1 lands: 3 Forest
        p1 hand: Mountain
        p2 lands: 2 Forest
        p2 hand: Mountain
        to p1 main
        p1 play Mountain -> Forest
        = p1 count land 3
        = p1 count Mountain 1
        to p2 main
        p2 play Mountain
        = p2 count land 3
    """,
    "Power Leak": """
        p0: Honor of the Pure
        p1: Glorious Anthem; Power Leak (on Glorious Anthem)
        p2:
        to p1 upkeep -> 1:0
        = life 20 18 20
        to p2 upkeep
        to p0 upkeep
        = life 20 18 20
    """,
    "Sizzling Soloist": """
        p0: Sizzling Soloist; Serra Angel
        p0 hand: 2 Ornithopter
        p1: Hill Giant
        p2: Craw Wurm; Wall of Stone
        p0 cast Ornithopter -> Hill Giant
        p0 cast Ornithopter -> Craw Wurm
        attack Sizzling Soloist at p1 | Hill Giant blocks Sizzling Soloist
        = life 20 17 20
        to p2 main2
        = Craw Wurm tapped
    """,
    "Keeper of the Mind": """
        p0: Keeper of the Mind
        p1 hand: Shock
        p2 hand: 2 Shock
        p0 activate Keeper of the Mind
        = p0 hand Wastes
        --- one more is too few
        p0: Keeper of the Mind
        p0 hand: Shock
        p1 hand: 2 Shock
        p2:
        = p0 cant activate Keeper of the Mind
    """,
    "Keeper of the Flame": """
        p0: Keeper of the Flame
        p1 life: 21
        p2 life: 20
        p0 activate Keeper of the Flame
        = life 20 19 20
        to p0 upkeep
        = p0 cant activate Keeper of the Flame
    """,
    "Keeper of the Light": """
        p0: Keeper of the Light
        p0 life: 19
        p1 life: 19
        p2 life: 20
        p0 activate Keeper of the Light
        = life 22 19 20
        to p0 upkeep
        = p0 cant activate Keeper of the Light
    """,
    "Keeper of the Beasts": """
        p0: Keeper of the Beasts
        p1: Hill Giant
        p2: Hill Giant; Memnite
        p0 activate Keeper of the Beasts
        = p0 count Beast 1
        to p0 upkeep
        = p0 cant activate Keeper of the Beasts
    """,
    "Demonic Hordes": """
        start: p2 end
        p0: Demonic Hordes
        p0 lands: Swamp; Island; Tundra
        p1: Taiga
        p2: Savannah
        to p0 upkeep -> p2; 2:Tundra
        = Demonic Hordes tapped
        = p0 graveyard Tundra
        = p1 count Taiga 1
        --- paid
        start: p2 end
        p0: Demonic Hordes
        p1: Taiga
        p2:
        to p0 upkeep -> yes
        = Demonic Hordes untapped
        = p0 untapped 17
        p0 activate Demonic Hordes -> Taiga
        = p1 graveyard Taiga
    """,
    "Worms of the Earth": """
        p0: Worms of the Earth
        p1 hand: Mountain; Rampant Growth
        p2:
        to p1 main -> 1:no; 1:no; 2:no; 2:no; 0:no; 0:no
        = p1 cant play Mountain
        p1 cast Rampant Growth
        = p1 count land 20
        to p2 upkeep -> 2:no; 2:no; 0:no; 0:no; 1:no; 1:yes
        = life 20 15 20
        = p0 graveyard Worms of the Earth
    """,
    "Call to Arms": """
        p0 hand: Call to Arms
        p1: Hill Giant; Goblin Piker; Serra Angel
        p1 lands: 8 Swamp
        p2: White Knight; Runeclaw Bear
        p2 hand: Shock
        p0 cast Call to Arms -> Red; p1
        = White Knight 3/3
        = Serra Angel 5/5
        = Hill Giant 3/3
        = Runeclaw Bear 2/2
        p2 cast Shock -> Goblin Piker
        = p0 graveyard Call to Arms
        = White Knight 2/2
    """,
    "Autumn Willow": """
        p0: Autumn Willow
        p1 hand: Murder
        p2 hand: Murder
        = p1 cant cast Murder
        p0 activate Autumn Willow -> p1
        = p1 can cast Murder
        = p2 cant cast Murder
        to p1 upkeep
        = p1 cant cast Murder
    """,
    "Chaos Lord": """
        start: p2 end
        p0: Chaos Lord; Hill Giant
        p1:
        p2:
        to p0 upkeep -> p2
        = p2 board Chaos Lord
        --- an odd number
        start: p2 end
        p0: Chaos Lord
        p1:
        p2:
        to p0 upkeep -> p2
        = p0 board Chaos Lord
    """,
    "Corrosion": """
        start: p2 end
        p0: Corrosion; Ornithopter
        p1: Bonesplitter; Mind Stone
        p2: Memnite; Lotus Petal; Bonesplitter
        to p0 upkeep -> p1; yes
        = p1 board Mind Stone
        = Mind Stone rust 1
        = p2 board Bonesplitter
        = p0 board Corrosion
    """,
    "Cyclone": """
        start: p2 end
        p0: Cyclone (wind 1); Hill Giant
        p1: Runeclaw Bear
        p2: Memnite; Craw Wurm
        to p0 upkeep -> yes
        = life 18 18 18
        = p1 board none
        = p2 board Craw Wurm
        = Hill Giant damage 2
        --- not paid
        start: p2 end
        p0: Cyclone (wind 1)
        p1:
        p2:
        to p0 upkeep -> no
        = life 20 20 20
        = p0 graveyard Cyclone
    """,
    "Gaea's Liege": """
        p0: Gaea's Liege
        p0 lands: 3 Forest; 4 Island
        p1 lands: 5 Forest
        p2 lands: 1 Forest; Island
        = Gaea's Liege 3/3
        attack Gaea's Liege at p1 ...
        = Gaea's Liege 5/5
        to p0 main2
        = life 20 15 20
        = Gaea's Liege 3/3
        --- a land, until it is gone
        p0: Gaea's Liege
        p1 hand: Murder
        p2: Tundra
        p0 activate Gaea's Liege -> Tundra
        = Tundra is Forest
        = Tundra isnt Island
        p1 cast Murder -> Gaea's Liege
        = Tundra is Island
        = Tundra isnt Forest
    """,
    "Graceful Antelope": """
        p0: Graceful Antelope
        p1 hand: Murder
        p2: Tundra; Taiga
        attack Graceful Antelope at p1 -> Taiga; yes
        = Taiga is Plains
        = Taiga isnt Mountain
        = Tundra is Island
        p1 cast Murder -> Graceful Antelope
        = Taiga is Mountain
        = Taiga isnt Plains
    """,
    "Ley Line": """
        p0: Ley Line; Runeclaw Bear
        p1: Hill Giant
        p2: Memnite
        to p1 upkeep -> 1:Memnite; 1:yes
        = Memnite 2/2
        to p2 upkeep -> 2:Runeclaw Bear; 2:no
        = Runeclaw Bear 2/2
    """,
    "Marsh Casualties": """
        p0: Memnite
        p0 hand: 2 Marsh Casualties
        p1: Hill Giant; Runeclaw Bear
        p2: Runeclaw Bear
        p0 cast Marsh Casualties -> p1
        = Hill Giant 2/2
        = p1 Runeclaw Bear 1/1
        = p2 Runeclaw Bear 2/2
        = Memnite 1/1
        --- kicked
        p0 hand: Marsh Casualties
        p1: Hill Giant; Runeclaw Bear
        p2: Runeclaw Bear
        p0 cast Marsh Casualties -> kicked; p1
        = Hill Giant 1/1
        = p1 board Hill Giant
        = p2 board Runeclaw Bear
    """,
    "Mind Whip": """
        p0: Serra Angel
        p1: Hill Giant; Mind Whip (on Hill Giant)
        p2:
        to p1 upkeep -> 1:no
        = life 20 18 20
        = Hill Giant tapped
        to p2 upkeep
        = life 20 18 20
    """,
    "Monsoon": """
        p0: Monsoon
        p0 lands: Forest
        p1: Tundra
        p1 lands: 3 Island; Swamp
        p2 lands: Forest
        to p1 end
        = life 20 16 20
        = p1 untapped 1
        to p2 end
        = life 20 16 20
    """,
    "Pygmy Hippo": """
        p0: Pygmy Hippo
        p0 lands: none
        p0 hand: Wurmcoil Engine
        p1 lands: 6 Forest
        p2 lands: 6 Forest
        attack Pygmy Hippo at p1 -> yes
        = life 20 20 20
        = p1 untapped 0
        = p2 untapped 6
        p0 cast Wurmcoil Engine
        = p0 board Pygmy Hippo; Wurmcoil Engine
    """,
    "Rhystic Circle": """
        p0: Rhystic Circle
        p1 hand: Shock
        p2 hand: Shock
        p1 cast Shock -> p0 ...
        p0 activate Rhystic Circle -> 0:no; 1:no; 2:no; Shock
        = life 20 20 20
        p2 cast Shock -> p0 ...
        p0 activate Rhystic Circle -> 0:no; 1:yes
        = life 18 20 20
    """,
    "Rhystic Lightning": """
        p0 hand: 2 Rhystic Lightning
        p1: Hill Giant
        p2:
        p0 cast Rhystic Lightning -> Hill Giant; 1:yes
        = Hill Giant damage 2
        = p1 untapped 18
        p0 cast Rhystic Lightning -> p2; 2:no
        = life 20 20 16
    """,
    "Rogue Skycaptain": """
        start: p2 end
        p0: Rogue Skycaptain (wage 1)
        p1:
        p2:
        to p0 upkeep -> yes
        = Rogue Skycaptain wage 2
        = p0 untapped 16
        to p2 end
        to p0 upkeep -> no; p2
        = p2 board Rogue Skycaptain
        = Rogue Skycaptain wage 0
    """,
    "Rumbling Ruin": """
        p0: Serra Angel; Hill Giant (+1/+1 3); Goblin Piker
        p0 hand: Rumbling Ruin
        p1: Hill Giant; Craw Wurm
        p2: Runeclaw Bear; Craw Wurm
        p0 cast Rumbling Ruin
        attack Goblin Piker at p2 | Runeclaw Bear blocks Goblin Piker
        = life 20 20 18
        --- more power than counters
        p0: Hill Giant (+1/+1 3); Goblin Piker
        p0 hand: Rumbling Ruin
        p1:
        p2: Craw Wurm
        p0 cast Rumbling Ruin
        attack Goblin Piker at p2 | Craw Wurm blocks Goblin Piker
        = life 20 20 20
    """,
    "Steam Vines": """
        p0: Mountain
        p1: Tundra; Steam Vines (on Tundra)
        p1 lands: none
        p1 hand: Opt
        p2: Taiga; Hill Giant
        to p1 main
        p1 cast Opt -> 1:Taiga
        = life 20 19 20
        = p1 graveyard Tundra; Opt
        = p1 board Steam Vines
        to p2 main
    """,
    "Taunt": """
        p0 hand: Taunt
        p1: Hill Giant
        p2: Craw Wurm
        p0 cast Taunt -> p1
        to p1 main2
        = life 17 20 20
        to p2 main2
        = life 17 20 20
    """,
    "Prophecy": """
        p0 hand: 2 Prophecy
        p1 library: Shock
        p2 library: Island
        p0 cast Prophecy -> p2
        = life 21 20 20
        p0 cast Prophecy -> p1
        = life 21 20 20
        = p0 hand none
        to p1 upkeep
        = p0 hand 2 Wastes
        to p2 upkeep
        = p0 hand 2 Wastes
    """,
    "Admiral Beckett Brass": """
        p0: Admiral Beckett Brass; Rigging Runner; Kitesail Freebooter; Storm Fleet Spy
        p1: Serra Angel
        p2: Craw Wurm
        attack Rigging Runner at p1; Kitesail Freebooter at p1; Storm Fleet Spy at p1
        to p0 end
        = p0 board has Serra Angel
        = p2 board Craw Wurm
        --- two at one, one at another
        p0: Admiral Beckett Brass; Rigging Runner; Kitesail Freebooter; Storm Fleet Spy
        p1: Serra Angel
        p2: Craw Wurm
        attack Rigging Runner at p1; Kitesail Freebooter at p1; Storm Fleet Spy at p2
        to p0 end
        = p1 board Serra Angel
        = p2 board Craw Wurm
    """,
    "Concussive Bolt": """
        p0: 3 Ornithopter; Hill Giant; Runeclaw Bear
        p0 hand: Concussive Bolt
        p1: Wall of Stone
        p2: Wall of Stone
        p0 cast Concussive Bolt -> p1
        = life 20 16 20
        attack Hill Giant at p1; Runeclaw Bear at p2 | p1 Wall of Stone blocks Hill Giant
        = life 20 13 18
        --- two artifacts
        p0: 2 Ornithopter; Hill Giant
        p0 hand: Concussive Bolt
        p1: Wall of Stone
        p2:
        p0 cast Concussive Bolt -> p1
        attack Hill Giant at p1 | Wall of Stone blocks Hill Giant
        = life 20 16 20
    """,
    "Withering Wisps": """
        p0: Withering Wisps; Snow-Covered Swamp; Hill Giant
        p1: Memnite
        p2: Runeclaw Bear
        p0 activate Withering Wisps
        = life 19 19 19
        = p1 board none
        = Runeclaw Bear damage 1
        = p0 cant activate Withering Wisps
        to p0 end
        = p0 board has Withering Wisps
        --- no creatures
        p0: Withering Wisps
        p1:
        p2:
        to p0 end
        = p0 graveyard Withering Wisps
    """,
    "Lim-Dûl the Necromancer": """
        p0: Lim-Dûl the Necromancer; Runeclaw Bear
        p0 hand: 3 Shock
        p1: Goblin Piker
        p2: Memnite
        p0 cast Shock -> Goblin Piker; yes
        = Goblin Piker is Zombie
        = Goblin Piker is Goblin
        = p0 board has Goblin Piker
        p0 cast Shock -> Memnite; no
        = p2 graveyard Memnite
        p0 cast Shock -> Runeclaw Bear
        = p0 graveyard Runeclaw Bear; 3 Shock
    """,
    "Angry Mob": """
        p0: Angry Mob
        p1 lands: 2 Swamp
        p2 lands: 3 Swamp; Island
        = Angry Mob 7/7
        to p1 upkeep
        = Angry Mob 2/2
    """,
    "Chaos Moon": """
        p0: Chaos Moon; Hill Giant; Runeclaw Bear
        p1 lands: 2 Mountain
        p1 hand: Shock
        p2 lands: 2 Mountain
        to p1 upkeep
        = Hill Giant 4/4
        = Runeclaw Bear 2/2
        p1 cast Shock -> p2
        = p1 untapped 1
        --- even
        p0: Chaos Moon; Hill Giant
        p1 lands: 2 Mountain
        p1 hand: Warping Wail
        p2 lands: 2 Mountain
        to p1 upkeep
        = Hill Giant 2/2
        p1 cast Warping Wail
        = p1 count Eldrazi 1
    """,
    "Eliminate the Impossible": """
        p0: Hill Giant
        p0 hand: Eliminate the Impossible
        p1: Craw Wurm
        p2: Serra Angel
        p0 cast Eliminate the Impossible
        = Craw Wurm 4/4
        = Serra Angel 2/4
        = Hill Giant 3/3
        = p0 count Clue 1
    """,
    "Gideon's Triumph": """
        start: p1 main
        p0: Runeclaw Bear
        p0 hand: Gideon's Triumph
        p1: Hill Giant; Craw Wurm; Memnite
        p2: Serra Angel
        attack Craw Wurm at p2; Memnite at p0 ...
        p0 cast Gideon's Triumph -> p1; Memnite
        = p1 board Hill Giant; Craw Wurm
        = p2 board Serra Angel
    """,
    "Glittering Lion": """
        p0: Glittering Lion
        p1 hand: 2 Shock
        p2:
        p1 cast Shock -> Glittering Lion
        = p0 board Glittering Lion
        p2 activate Glittering Lion
        = p2 untapped 17
        p1 cast Shock -> Glittering Lion
        = p0 board none
    """,
    "Glittering Lynx": """
        p0: Glittering Lynx
        p1 hand: 2 Shock
        p2:
        p1 cast Shock -> Glittering Lynx
        = p0 board Glittering Lynx
        p2 activate Glittering Lynx
        p1 cast Shock -> Glittering Lynx
        = p0 board none
    """,
    "Zygon Infiltrator": """
        p0: Zygon Infiltrator
        p1: Mogg Fanatic
        p2:
        p0 activate Zygon Infiltrator
        = p0 board Mogg Fanatic
        p1 activate Mogg Fanatic -> p2
        = p1 board none
        = p0 board Zygon Infiltrator
    """,
    "Assimilation Aegis": """
        p0: Hill Giant; Memnite
        p0 hand: Assimilation Aegis
        p1: Serra Angel
        p2 hand: Disperse
        p0 cast Assimilation Aegis -> Serra Angel
        = p1 exile Serra Angel
        p0 activate Assimilation Aegis -> Hill Giant
        = p0 board Serra Angel; Memnite; Assimilation Aegis
        p2 cast Disperse -> Assimilation Aegis
        = p0 board Hill Giant; Memnite
        = p1 board Serra Angel
    """,
    "Blade of Shared Souls": """
        p0: Hill Giant; Serra Angel; Memnite; Blade of Shared Souls
        p1 hand: Disperse
        p2: Craw Wurm
        p0 activate Blade of Shared Souls -> Hill Giant; Serra Angel; yes
        = p0 count Serra Angel 2
        p0 activate Blade of Shared Souls -> Memnite; Serra Angel; yes
        = p0 board Hill Giant; 2 Serra Angel; Blade of Shared Souls
        p1 cast Disperse -> Blade of Shared Souls
        = p0 board Hill Giant; Serra Angel; Memnite
    """,
    "Tombstone Stairwell": """
        start: p2 end
        p0: Tombstone Stairwell
        p0 graveyard: 2 Hill Giant; Shock
        p1 graveyard: Memnite
        p1 hand: Disenchant
        p2:
        to p0 upkeep -> yes
        = p0 count Zombie 2
        = p1 count Zombie 1
        = p2 count Zombie 0
        to p0 end
        = p0 count Zombie 0
        = p1 count Zombie 0
    """,
    "Maddening Imp": """
        start: p1 upkeep
        p0: Maddening Imp; Runeclaw Bear
        p1: Hill Giant; Wall of Stone; Serra Angel (tapped)
        p2: Craw Wurm
        p0 activate Maddening Imp
        attack Hill Giant at p2
        = life 20 20 17
        to p1 end
        = p1 board Hill Giant; Wall of Stone
        = p0 board Maddening Imp; Runeclaw Bear
        = p2 board Craw Wurm
        --- only on an opponent's turn
        p0: Maddening Imp
        p1:
        p2:
        = p0 cant activate Maddening Imp
    """,
    "Farrel's Mantle": """
        start: p1 main
        p1: Hill Giant; Farrel's Mantle (on Hill Giant)
        p0: Craw Wurm
        p2: Serra Angel
        attack Hill Giant at p2 -> 1:Serra Angel; 1:yes
        = p2 graveyard Serra Angel
        = life 20 20 20
        --- not wanted
        start: p1 main
        p1: Hill Giant; Farrel's Mantle (on Hill Giant)
        p0: Craw Wurm
        p2: Serra Angel
        attack Hill Giant at p2 -> 1:Serra Angel; 1:no
        = p2 board Serra Angel
        = life 20 20 17
    """,
    "Skulking Killer": """
        p0 hand: Skulking Killer
        p1: Hill Giant
        p2: Craw Wurm; Memnite
        p0 cast Skulking Killer -> Hill Giant
        = Hill Giant 1/1
        --- one that isn't alone
        p0 hand: Skulking Killer
        p1: Hill Giant
        p2: Craw Wurm; Memnite
        p0 cast Skulking Killer -> Craw Wurm
        = Craw Wurm 6/4
    """,
    "Imaginary Threats": """
        start: p1 main
        p0 hand: Imaginary Threats
        p1: Hill Giant; Serra Angel (tapped)
        p2: Craw Wurm
        p0 cast Imaginary Threats -> p1
        to p1 main2
        = Hill Giant tapped
        to p1 upkeep
        = Hill Giant tapped
        = Serra Angel tapped
        to p1 end
        to p1 upkeep
        = Hill Giant untapped
    """,
    "Mindsparker": """
        start: p1 main
        p0: Mindsparker
        p0 hand: Opt
        p1 hand: Opt; Shock
        p2 hand: Healing Salve
        p0 cast Opt
        = life 20 20 20
        p1 cast Opt
        = life 20 18 20
        p1 cast Shock -> p2
        = life 20 18 18
        p2 cast Healing Salve -> mode 1; p1
        = life 20 21 16
    """,
    "Moonhold": """
        start: p1 main
        p0 lands: 3 Mountain
        p0 hand: Moonhold
        p1 hand: Mountain; Memnite
        p2:
        p0 cast Moonhold -> p1
        = p1 cant play Mountain
        = p1 can cast Memnite
        --- with white
        start: p1 main
        p0 lands: 3 Plains
        p0 hand: Moonhold
        p1 hand: Mountain; Memnite
        p2:
        p0 cast Moonhold -> p1
        = p1 can play Mountain
        = p1 cant cast Memnite
        --- with both
        start: p1 main
        p0 lands: Plains; 2 Mountain
        p0 hand: Moonhold
        p1 hand: Mountain; Memnite
        p2:
        p0 cast Moonhold -> p1
        = p1 cant play Mountain
        = p1 cant cast Memnite
    """,
    "Ogre Marauder": """
        p0: Ogre Marauder
        p1: Wall of Stone; Memnite
        p2: Hill Giant
        attack Ogre Marauder at p1 | Wall of Stone blocks Ogre Marauder -> 1:no
        = life 20 17 20
        --- with a sacrifice
        p0: Ogre Marauder
        p1: Wall of Stone; Memnite
        p2: Hill Giant
        attack Ogre Marauder at p1 | Wall of Stone blocks Ogre Marauder -> 1:yes; 1:Memnite
        = life 20 20 20
        = p1 board Wall of Stone
    """,
    "Preacher": """
        p0: Preacher
        p1: Serra Angel
        p2: Hill Giant; Memnite
        p0 activate Preacher -> p2; 2:Memnite
        = p0 board Preacher; Memnite
        = p2 board Hill Giant
        to p0 main -> Preacher
        = p0 board Preacher; Memnite
        to p0 end
        to p0 main -> none
        = p2 board Hill Giant; Memnite
        --- also when it is gone
        p0: Preacher
        p1 hand: Murder
        p2: Memnite
        p0 activate Preacher
        = p0 board Preacher; Memnite
        p1 cast Murder -> Preacher
        = p2 board Memnite
    """,
    "Sky Swallower": """
        p0: Hill Giant; Bonesplitter
        p0 hand: Sky Swallower
        p1:
        p2: Memnite
        p0 cast Sky Swallower -> p2
        = p0 board Sky Swallower
        = p0 count land 0
        = p2 board Memnite; Hill Giant; Bonesplitter
        = p2 count land 40
        = p1 count land 20
    """,
    "Turf War": """
        p0: Tundra
        p0 lands: 5 Mountain
        p0 hand: Turf War
        p1: Taiga; Hill Giant
        p2: Savannah
        p0 cast Turf War -> Tundra; Taiga; Savannah
        = Tundra contested 1
        = Taiga contested 1
        = Savannah contested 1
        to p1 main
        attack Hill Giant at p2
        = p1 count Savannah 1
        = p1 count Taiga 1
        = Savannah untapped
        to p1 end
        to p1 main
        attack Hill Giant at p2
        = p1 count land 22
    """,
    "Waiting in the Weeds": """
        p0 hand: Waiting in the Weeds
        p0 lands: 6 Forest
        p1 lands: 2 Forest; Island
        p2 lands: Island
        p0 cast Waiting in the Weeds
        = p0 count Cat 3
        = p1 count Cat 2
        = p2 count Cat 0
    """,
    "Devouring Greed": """
        p0: 2 Kami of Ancient Law; Hill Giant
        p0 hand: Devouring Greed
        p1:
        p2:
        p0 cast Devouring Greed -> kicked; p2; Kami of Ancient Law; Kami of Ancient Law
        = life 26 20 14
        = p0 board Hill Giant
    """,
    "Inniaz, the Gale Force": """
        p0: Inniaz, the Gale Force; Serra Angel; Air Elemental; Bonesplitter
        p1: Hill Giant; Memnite
        p2: Craw Wurm; Mind Stone
        attack Inniaz, the Gale Force at p1; Serra Angel at p1; Air Elemental at p1 -> Mind Stone; Bonesplitter; Memnite
        = p0 board Inniaz, the Gale Force; Serra Angel; Air Elemental; Mind Stone
        = p1 board Hill Giant; Bonesplitter
        = p2 board Craw Wurm; Memnite
        --- two of them
        p0: Inniaz, the Gale Force; Serra Angel; Hill Giant
        p1: Memnite
        p2: Mind Stone
        attack Inniaz, the Gale Force at p1; Serra Angel at p1; Hill Giant at p1
        = p1 board Memnite
        = p2 board Mind Stone
    """,
    "Beckoning Will-o'-Wisp": """
        p0: Beckoning Will-o'-Wisp; Hill Giant; Runeclaw Bear
        p1:
        p2:
        attack Hill Giant at p1; Runeclaw Bear at p2 -> p1
        = life 20 16 18
    """,
    "Berg Strider": """
        p0 lands: 5 Snow-Covered Island
        p0 hand: Berg Strider
        p1: Hill Giant
        p2:
        p0 cast Berg Strider
        = Hill Giant tapped
        to p1 upkeep
        = Hill Giant tapped
        to p1 end
        to p1 upkeep
        = Hill Giant untapped
        --- without snow
        p0 hand: Berg Strider
        p1: Hill Giant
        p2:
        p0 cast Berg Strider
        = Hill Giant tapped
        to p1 upkeep
        = Hill Giant untapped
    """,
    "Desolation": """
        p0: Desolation
        p0 lands: Plains; Mountain
        p0 hand: Shock
        p1 lands: Mountain; Plains
        p1 hand: Shock
        p2 lands: Mountain; Plains
        p0 cast Shock -> p2
        p1 cast Shock -> p2
        to p0 end -> 0:Mountain; 1:Plains
        = life 20 18 16
        = p0 count land 1
        = p1 count land 1
        = p2 count land 2
    """,
    "Diaochan, Artful Beauty": """
        p0: Diaochan, Artful Beauty; Hill Giant
        p1: Serra Angel; Memnite
        p2: Craw Wurm
        p0 activate Diaochan, Artful Beauty -> p2; Serra Angel; 2:Hill Giant
        = p0 board Diaochan, Artful Beauty
        = p1 board Memnite
        = p2 board Craw Wurm
        to p1 main
        = p0 cant activate Diaochan, Artful Beauty
    """,
    "Empty City Ruse": """
        p0 hand: Empty City Ruse
        p1: Hill Giant
        p2: Craw Wurm
        p0 cast Empty City Ruse -> p1
        to p1 main
        = p1 cant attack Hill Giant
        to p2 main
        = p2 can attack Craw Wurm
        to p2 end
        to p1 main
        = p1 can attack Hill Giant
    """,
    "Eriette, the Beguiler": """
        p0: Eriette, the Beguiler
        p0 hand: Pacifism; 2 Holy Strength; Demystify
        p1: Runeclaw Bear
        p2: Memnite; Hill Giant
        p0 cast Pacifism -> Runeclaw Bear
        = p0 board Eriette, the Beguiler; Pacifism; Runeclaw Bear
        p0 cast Holy Strength -> Hill Giant
        = p2 board Memnite; Hill Giant
        p0 cast Demystify -> Pacifism
        = p1 board Runeclaw Bear
    """,
    "Fear of Immobility": """
        p0: Memnite
        p0 hand: 2 Fear of Immobility
        p1:
        p2: Hill Giant
        p0 cast Fear of Immobility -> Hill Giant
        = Hill Giant tapped
        = Hill Giant stun 1
        p0 cast Fear of Immobility -> Memnite
        = Memnite tapped
        = Memnite stun 0
    """,
    "Gauntlets of Chaos": """
        p0: Gauntlets of Chaos; Memnite; Holy Strength (on Memnite)
        p1: Hill Giant
        p2: Serra Angel; Pacifism (on Serra Angel); Honor of the Pure
        p0 activate Gauntlets of Chaos -> Memnite; Serra Angel
        = p0 board Serra Angel
        = p2 board Memnite; Honor of the Pure
        = p1 board Hill Giant
        = p2 graveyard Pacifism
    """,
    "Glen Elendra's Answer": """
        start: p1 main
        p0 hand: Glen Elendra's Answer; Opt
        p1 hand: Shock
        p2 hand: Shock
        p2: Prodigal Sorcerer
        p0 cast Opt ...
        p1 cast Shock -> p0 ...
        p2 cast Shock -> p0 ...
        p2 activate Prodigal Sorcerer -> p0 ...
        p0 cast Glen Elendra's Answer
        = life 20 20 20
        = p0 count Faerie 3
        = Faerie 1/1
        = p0 graveyard Glen Elendra's Answer; Opt
        = p0 hand Wastes
    """,
    "Keldon Firebombers": """
        p0 hand: Keldon Firebombers
        p1 lands: 5 Forest
        p2 lands: 2 Forest
        p0 cast Keldon Firebombers
        = p0 count land 3
        = p1 count land 3
        = p2 count land 2
    """,
    "Triarch Stalker": """
        p0: Triarch Stalker; Hill Giant; Craw Wurm
        p1: Wall of Stone
        p2: Wall of Stone
        attack Hill Giant at p1; Craw Wurm at p2 | p1 Wall of Stone blocks Hill Giant -> p2
        = life 20 20 14
        --- the one who was chosen can't block with one creature
        p0: Triarch Stalker; Craw Wurm
        p1:
        p2: Wall of Stone
        attack Craw Wurm at p2 | Wall of Stone blocks Craw Wurm -> p2
        = life 20 20 14
    """,
    "Void Mirror": """
        p0: Void Mirror
        p0 hand: Memnite
        p1 hand: Hill Giant; Ornithopter
        p2 lands: 3 Wastes
        p2 hand: Mind Stone
        p0 cast Memnite
        = p0 graveyard Memnite
        to p1 main
        p1 cast Hill Giant
        p1 cast Ornithopter
        = p1 board Hill Giant
        to p2 main
        p2 cast Mind Stone
        = p2 board 3 Wastes
    """,
    "Demonic Covenant": """
        p0: Demonic Covenant; Grinning Demon
        p0 library: Island; Shock; Hill Giant; Forest; Mountain
        p1:
        p2:
        attack Grinning Demon at p2
        = life 19 20 14
        = p0 hand Island
        to p0 end
        = p0 count Demon 3
        = p0 graveyard Shock; Hill Giant
        --- two of the same types
        p0: Demonic Covenant
        p0 library: Shock; Lightning Bolt
        p1:
        p2:
        to p0 end
        = p0 graveyard Demonic Covenant; Shock; Lightning Bolt
        = p0 count Demon 1
    """,
    "Avalanche of Sector 7": """
        p0: Avalanche of Sector 7; Mind Stone
        p1: Mind Stone
        p2: Bonesplitter; Memnite
        = Avalanche of Sector 7 3/3
        p1 activate Mind Stone #1
        = life 20 19 20
        p0 activate Mind Stone #1
        = life 20 19 20
    """,
    "Ripples of Potential": """
        p0: Hill Giant (+1/+1 1); Mind Stone (charge 1); Memnite
        p0 hand: Ripples of Potential
        p1: Craw Wurm (+1/+1 1)
        p2: Serra Angel (+1/+1 1)
        p0 cast Ripples of Potential -> Hill Giant; Craw Wurm; none; Hill Giant; none
        = p0 board Mind Stone; Memnite
        = Craw Wurm +1/+1 2
        = Serra Angel +1/+1 1
        = Mind Stone charge 1
        to p0 upkeep
        = Hill Giant +1/+1 2
    """,
    "Remove": """
        start: p1 main
        p0 hand: Remove
        p1: Hill Giant; Craw Wurm
        p2 hand: Remove
        = p0 cant cast Remove
        attack Hill Giant at p0 ...
        = p2 cant cast Remove
        p0 cast Remove -> Hill Giant
        = p1 hand Hill Giant
    """,
    "Glamer Spinners": """
        p0 hand: Glamer Spinners
        p1: Hill Giant; Memnite; Pacifism (on Hill Giant); Holy Strength (on Hill Giant)
        p2: Craw Wurm
        p0 cast Glamer Spinners -> Hill Giant; Memnite
        = Memnite 2/3
        = Hill Giant 3/3
        = Craw Wurm 6/4
    """,
    "Freyalise's Winds": """
        p0: Freyalise's Winds
        p1: Hill Giant
        p2: Memnite
        start: p1 main
        attack Hill Giant at p2
        = Hill Giant wind 1
        to p1 upkeep
        = Hill Giant tapped
        = Hill Giant wind 0
        = Memnite untapped
        to p1 end
        to p1 upkeep
        = Hill Giant untapped
    """,
    "Basalt Golem": """
        p0: Basalt Golem
        p1: Hill Giant; Memnite
        p2:
        attack Basalt Golem at p1 | Hill Giant blocks Basalt Golem
        = p1 board Memnite; Wall
        = Wall 0/2
        = p2 board none
        --- an artifact creature can't
        p0: Basalt Golem
        p1: Memnite
        p2:
        attack Basalt Golem at p1 | Memnite blocks Basalt Golem
        = life 20 18 20
    """,
    "Cinder Cloud": """
        p0 hand: 2 Cinder Cloud
        p1: Hill Giant
        p2: Serra Angel
        p0 cast Cinder Cloud -> Hill Giant
        = life 20 20 20
        p0 cast Cinder Cloud -> Serra Angel
        = life 20 20 16
    """,
    "Giant Albatross": """
        p0: Giant Albatross
        p1: Air Elemental; Goblin Piker
        p2:
        start: p1 main
        attack Air Elemental at p0 | Giant Albatross blocks Air Elemental -> 0:yes; 1:no
        = p1 board Goblin Piker
        = life 20 20 20
        --- for 2 life
        p0: Giant Albatross
        p1: Air Elemental
        p2:
        start: p1 main
        attack Air Elemental at p0 | Giant Albatross blocks Air Elemental -> 0:yes; 1:yes
        = p1 board Air Elemental
        = life 20 18 20
    """,
    "Kudzu": """
        start: p1 main
        p0: Taiga
        p1: Tundra; Kudzu (on Tundra)
        p1 lands: none
        p1 hand: Opt
        p2: Savannah; Hill Giant
        p1 cast Opt -> 1:Savannah
        = p1 graveyard Tundra; Opt
        = p1 board Kudzu
        --- not wanted
        start: p1 main
        p1: Tundra; Kudzu (on Tundra)
        p1 lands: none
        p1 hand: Opt
        p2: Savannah
        p1 cast Opt -> none
        = p1 graveyard Tundra; Opt; Kudzu
    """,
    "Orcish Farmer": """
        p0: Orcish Farmer
        p1: Tundra
        p2: Taiga
        p0 activate Orcish Farmer -> Taiga
        = Taiga is Swamp
        = Taiga isnt Forest
        to p1 main
        = Taiga is Swamp
        to p2 upkeep
        = Taiga is Forest
        = Taiga isnt Swamp
    """,
    "Thrull Wizard": """
        start: p1 main
        p0: Thrull Wizard
        p1 hand: Murder; Shock
        p2: Hill Giant; Craw Wurm
        p1 cast Shock -> p2 ...
        = p0 cant activate Thrull Wizard
        resolve
        p1 cast Murder -> Hill Giant ...
        p0 activate Thrull Wizard -> 1:no
        = p2 board Hill Giant; Craw Wurm
    """,
    "Simic Guildmage": """
        p0: Simic Guildmage
        p1: Hill Giant (+1/+1 1); Memnite; Holy Strength (on Hill Giant)
        p2: Craw Wurm
        p0 activate Simic Guildmage #1 -> Hill Giant; Memnite
        = Memnite +1/+1 1
        = Hill Giant +1/+1 0
        p0 activate Simic Guildmage #2 -> Holy Strength
        = Memnite 3/4
        = Craw Wurm 6/4
    """,
    "Magnanimous Magistrate": """
        p0: Magnanimous Magistrate (reprieve 5)
        p0 hand: 2 Murder; Act of Treason
        p1: Hill Giant
        p2:
        p0 cast Act of Treason -> Hill Giant
        p0 cast Murder -> Hill Giant; yes
        = p1 board Hill Giant
        = Magnanimous Magistrate reprieve 1
        p0 cast Murder -> Hill Giant
        = p1 graveyard Hill Giant
    """,
    "Death Match": """
        p0: Death Match; Craw Wurm
        p1: Runeclaw Bear
        p1 hand: Memnite
        p2: Hill Giant
        to p1 main
        p1 cast Memnite -> 1:Hill Giant; 1:yes
        = p2 graveyard Hill Giant
        to p2 main
    """,
    "Hellcat, Undying Vigilante": """
        p0 hand: Act of Treason; 2 Murder
        p1: Hellcat, Undying Vigilante
        p2:
        p0 cast Act of Treason -> Hellcat, Undying Vigilante
        p0 cast Murder -> Hellcat, Undying Vigilante
        = p1 board Hellcat, Undying Vigilante
        = Hellcat, Undying Vigilante 3/3
        = Hellcat, Undying Vigilante has Haste
        p0 cast Murder -> Hellcat, Undying Vigilante
        = p1 graveyard Hellcat, Undying Vigilante
    """,
    "Shuriken": """
        p0: Hill Giant; Shuriken (on Hill Giant)
        p1: Craw Wurm
        p2: Runeclaw Bear
        p0 activate Hill Giant -> Runeclaw Bear
        = p2 board Shuriken
        --- from a Ninja
        p0: Ninja of the Deep Hours; Shuriken (on Ninja of the Deep Hours)
        p1: Craw Wurm
        p2:
        p0 activate Ninja of the Deep Hours -> Craw Wurm
        = Craw Wurm damage 2
        = p0 board Ninja of the Deep Hours; Shuriken
    """,
    "Touch of Moonglove": """
        p0: Runeclaw Bear
        p0 hand: Touch of Moonglove; Murder
        p1: Craw Wurm
        p2: Hill Giant
        p0 cast Touch of Moonglove -> Runeclaw Bear
        = Runeclaw Bear 3/2
        attack Runeclaw Bear at p1 | Craw Wurm blocks Runeclaw Bear
        = life 20 18 20
        p0 cast Murder -> Hill Giant
        = life 20 18 20
    """,
    "Tsabo's Web": """
        p0: Mutavault (tapped)
        p0 hand: Tsabo's Web
        p1: Rishadan Port (tapped); Tundra (tapped)
        p2:
        p0 cast Tsabo's Web
        = p0 hand Wastes
        to p1 upkeep
        = Rishadan Port tapped
        = Tundra untapped
        to p0 upkeep
        = Mutavault tapped
    """,
    "War Tax": """
        start: p1 upkeep
        p0: War Tax
        p1: Hill Giant; Memnite
        p1 lands: 4 Forest
        p2:
        p0 activate War Tax -> 2
        attack Hill Giant at p0; Memnite at p2
        = p1 untapped 0
        = life 17 20 19
        to p2 main
        --- too much
        start: p1 upkeep
        p0: War Tax
        p1: Hill Giant
        p1 lands: 2 Forest
        p2:
        p0 activate War Tax -> 3
        to p1 main
        = p1 cant attack Hill Giant
    """,
    "Contested Game Ball": """
        p0: Contested Game Ball (point 3)
        p1: Hill Giant
        p2: Memnite
        p0 activate Contested Game Ball
        = Contested Game Ball point 4
        = p0 hand Wastes
        to p1 main
        attack Hill Giant at p2
        = p0 board Contested Game Ball
        to p2 main
        attack Memnite at p0
        = p2 board Contested Game Ball; Memnite
        = Contested Game Ball untapped
        p2 activate Contested Game Ball
        = p2 board Memnite; Treasure
    """,
    "Stangg": """
        p0: Hill Giant
        p0 hand: Stangg; Murder
        p1:
        p2:
        p0 cast Stangg
        = p0 board Hill Giant; Stangg; Stangg Twin
        = Stangg Twin 3/4
        p0 cast Murder -> Stangg Twin
        = p0 board Hill Giant
        = p0 graveyard Stangg; Murder
        --- the other way round
        p0 hand: Stangg; Unsummon
        p1:
        p2:
        p0 cast Stangg
        p0 cast Unsummon -> Stangg
        = p0 board none
        = p0 hand Stangg
    """,
    "Stangg, Echo Warrior": """
        p0: Stangg, Echo Warrior; Bonesplitter (on Stangg, Echo Warrior); Holy Strength (on Stangg, Echo Warrior)
        p1:
        p2:
        attack Stangg, Echo Warrior at p1 -> p2
        = Stangg Twin 6/6
        = Stangg Twin tapped
        = p0 count Bonesplitter 2
        = life 20 14 14
        to p0 end
        = p0 board Stangg, Echo Warrior; Bonesplitter; Holy Strength
        = Stangg, Echo Warrior 6/6
    """,
    "Spark Rupture": """
        p0: Spark Rupture; Honor of the Pure
        p1: Jace Beleren (loyalty 3)
        p2: Hill Giant
        = Jace Beleren 3/3
        = Jace Beleren isnt planeswalker
        to p1 main
        = p1 cant activate Jace Beleren
        = p1 cant attack Hill Giant
    """,
    "Dancing Sword": """
        p0: Hill Giant; Memnite; Dancing Sword (on Hill Giant)
        p0 hand: 2 Murder
        p1:
        p2:
        = Hill Giant 5/4
        p0 cast Murder -> Hill Giant; yes
        = Dancing Sword 2/1
        = Dancing Sword has Flying
        = Dancing Sword has Ward
        = Dancing Sword is Construct
        = Dancing Sword is artifact
        = Dancing Sword isnt Equipment
        p0 activate Dancing Sword -> Memnite
        = Memnite 1/1
        --- not wanted
        p0: Hill Giant; Memnite; Dancing Sword (on Hill Giant)
        p0 hand: Murder
        p1:
        p2:
        p0 cast Murder -> Hill Giant; no
        = Dancing Sword is Equipment
        = Dancing Sword isnt creature
        = p0 can activate Dancing Sword
    """,
    "Drain Life": """
        p0 lands: 12 Swamp
        p0 hand: 2 Drain Life
        p1:
        p2 life: 3
        p2: Hill Giant (damage 1)
        p0 cast Drain Life -> 4; Hill Giant
        = life 23 20 3
        = p2 board none
        p0 cast Drain Life -> 4; p2
        = life 26 20 -1
    """,
    "Halfdane": """
        start: p2 end
        p0: Halfdane
        p0 hand: Eon Hub; Demystify
        p1: Craw Wurm; Hill Giant
        p2: Serra Angel
        to p0 upkeep -> Craw Wurm
        = Halfdane 6/4
        to p2 end
        to p0 upkeep -> Serra Angel
        = Halfdane 4/4
        to p0 main
        = Halfdane 4/4
        p0 cast Eon Hub
        to p1 main
        = Halfdane 4/4
        to p0 main
        = Halfdane 4/4
    """,
    "Spike Cannibal": """
        p0: Hardened Scales; Runeclaw Bear (+1/+1 1)
        p0 hand: Spike Cannibal
        p1: Hill Giant (+1/+1 2)
        p2: Craw Wurm (+1/+1 1)
        p0 cast Spike Cannibal
        = Spike Cannibal 7/7
        = Runeclaw Bear 2/2
        = Hill Giant 3/3
        = Craw Wurm 6/4
    """,
    "Consuming Ferocity": """
        start: p1 end
        p0: Honor of the Pure
        p1: Hill Giant
        p2: Memnite; Consuming Ferocity (on Memnite)
        to p2 upkeep
        = Memnite 3/1
        to p0 upkeep
        = Memnite 3/1
        to p2 upkeep
        = Memnite 4/1
        to p2 end
        to p2 upkeep
        = life 20 20 15
        = p2 graveyard Memnite; Consuming Ferocity
    """,
    "Triton Tactics": """
        start: p1 main
        p0: Hill Giant (tapped); Wall of Stone
        p0 hand: Triton Tactics
        p1: Craw Wurm; Memnite
        p2:
        p0 cast Triton Tactics -> Hill Giant; Wall of Stone
        = Hill Giant 3/6
        = Hill Giant untapped
        attack Craw Wurm at p0; Memnite at p0 | Wall of Stone blocks Craw Wurm
        = Craw Wurm tapped
        to p1 upkeep
        = Craw Wurm tapped
        = Memnite untapped
        to p1 end
        to p1 upkeep
        = Craw Wurm untapped
    """,
    "Whipgrass Entangler": """
        start: p1 upkeep
        p0: Whipgrass Entangler; Preacher
        p1: Hill Giant; Memnite
        p1 lands: 2 Forest
        p2:
        p0 activate Whipgrass Entangler -> Hill Giant
        attack Hill Giant at p2; Memnite at p2
        = p1 untapped 0
        = life 20 20 16
        --- not enough
        start: p1 upkeep
        p0: Whipgrass Entangler; Preacher
        p1: Hill Giant; Memnite
        p1 lands: 1 Forest
        p2:
        p0 activate Whipgrass Entangler -> Hill Giant
        to p1 main
        = p1 cant attack Hill Giant
        = p1 can attack Memnite
    """,
    "Kosei, Penitent Warlord": """
        p0: Kosei, Penitent Warlord (+1/+1 1); Bonesplitter (on Kosei, Penitent Warlord); Holy Strength (on Kosei, Penitent Warlord)
        p1:
        p2:
        p3:
        attack Kosei, Penitent Warlord at p1
        = p0 hand 4 Wastes
        = life 20 16 16 16
        --- without a counter
        p0: Kosei, Penitent Warlord; Bonesplitter (on Kosei, Penitent Warlord); Holy Strength (on Kosei, Penitent Warlord)
        p1:
        p2:
        attack Kosei, Penitent Warlord at p1
        = p0 hand none
        = life 20 17 20
    """,
    "Noctis, Heir Apparent": """
        p0: Noctis, Heir Apparent; Bonesplitter
        p1:
        p2: Hill Giant
        to p2 upkeep
        p0 activate Noctis, Heir Apparent
        = p0 exile Noctis, Heir Apparent
        to p0 main
        = p0 exile Noctis, Heir Apparent
        to p0 main2 -> p2; Bonesplitter; Noctis, Heir Apparent; yes
        = life 20 20 16
        = Noctis, Heir Apparent tapped
    """,
    # MORE3
}


@pytest.mark.parametrize("card", MANY)
def test_with_more(card: str) -> None:
    play(MANY[card])


# ---- What a line can't say ----


def test_breath_of_fury_takes_what_dealt_the_damage() -> None:
    t = Play("""
        p0: Hill Giant; Craw Wurm; Runeclaw Bear; Breath of Fury (on Hill Giant)
        p0 hand: Aura Graft
    """)
    t.do("attack Hill Giant at p1 ...")
    while not t.view()["stack"]:
        t.passes()
        t.announce([])
    t.do("p0 cast Aura Graft -> Breath of Fury ...")
    t.do("resolve -> Craw Wurm; Runeclaw Bear")
    t.check("p0 board Craw Wurm; Runeclaw Bear; Breath of Fury")
    t.check("p0 graveyard Hill Giant; Aura Graft")


def test_goblin_artisans() -> None:
    t = Play("p0: 9 Goblin Artisans\np0 hand: 9 Ornithopter")
    won = 0
    for _ in range(9):
        t.do("p0 cast Ornithopter ...")
        before = len(t.zone(0, "hand"))
        t.do("p0 activate Goblin Artisans")
        won += len(t.zone(0, "hand")) - before
        t.check(f"p0 count Ornithopter {won}")  # Won: a card, and the spell resolves.
    assert 0 < won < 9


def test_mutalith_vortex_beast() -> None:
    """A coin for each opponent: a card, or 3 damage to that one."""
    t = Play(
        "p0 hand: 3 Mutalith Vortex Beast\np0 lands: 40 Forest; 40 Island; 40 Mountain\np1:\np2:\np3:"
    )
    for _ in range(3):
        t.do("p0 cast Mutalith Vortex Beast")
    hits = [(20 - n) // 3 for n in t.life()]
    cards = len(t.zone(0, "hand"))
    assert hits[0] == 0 and sum(hits) + cards == 9 and 0 < cards < 9
    assert t.life() == [20 - 3 * n for n in hits]


def on_the_stack(t: Play) -> None:
    while not t.view()["stack"]:
        t.passes()
        t.announce([])


def test_tombstone_stairwell_gone_before_its_ability_resolves() -> None:
    t = Play("""
        start: p2 end
        p0: Tombstone Stairwell
        p1 graveyard: 2 Memnite
        p1 hand: Disenchant
        p2:
    """)
    on_the_stack(t)
    t.do("p1 cast Disenchant -> Tombstone Stairwell")
    t.check("p0 graveyard Tombstone Stairwell")
    t.check("p1 count Zombie 0")


def test_whims_of_the_fates_takes_one_pile_of_each() -> None:
    three = "Hill Giant; Memnite; Bonesplitter"
    t = Play(f"p0 hand: Whims of the Fates\np0: {three}\np1: {three}\np2: {three}\np3: {three}")
    piles = [f"{p}:{name}" for p in range(4) for name in ("Hill Giant", "Memnite")]
    t.do(f"p0 cast Whims of the Fates -> {'; '.join(piles)}")
    lost = [sorted(set(three.split("; ")) - set(t.names("board", p))) for p in range(4)]
    # Two in the first pile, nothing in the second, and all others in the third.
    assert all(gone in (["Hill Giant", "Memnite"], [], ["Bonesplitter"]) for gone in lost), lost
    assert len({len(gone) for gone in lost}) > 1
    for p in range(4):
        t.check(f"p{p} count land {0 if lost[p] == ['Bonesplitter'] else 20}")


@pytest.mark.parametrize("pays", [True, False])
def test_tidal_flats(pays: bool) -> None:
    t = Play("""
        start: p1 main
        p0: Tidal Flats; Hill Giant; Craw Wurm
        p1: Hill Giant; Serra Angel
        p2:
    """)
    t.do("attack p1 Hill Giant at p0; Serra Angel at p0 ...")
    while (d := t.decision())["reason"] != "Blockers":
        t.passes()
    assert d["decider"] == 0
    block = [t.the("p0 Hill Giant")["id"], t.the("p1 Hill Giant")["id"]]
    t.answer_exactly({"Block": [block]}, "block like that")
    t.do(f"p0 activate Tidal Flats -> 1:{'yes' if pays else 'no'}")
    t.check("p0 board has Hill Giant")
    t.do("to p1 main2")
    t.check(
        f"p0 board {'Tidal Flats; Craw Wurm' if pays else 'Tidal Flats; Craw Wurm; Hill Giant'}"
    )
    t.check("p1 board Serra Angel")
