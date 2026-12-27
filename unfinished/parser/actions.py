"""Translates Oracle text into card definitions (docs/CARD_FORMAT.md), or refuses.

A card is refused unless every word of every line is understood. There is no "close enough": a card
that lacks one of its abilities would make every game with it wrong without a sign of that.

A rule is a pattern for a whole clause and what it means. A text is taken apart by trying the longest
clause first, so that a rule for two sentences wins over the rules for each of them.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

Json = dict[str, Any]


class Refused(Exception):
    """This isn't understood."""


NUMBERS = {
    w: n
    for n, w in enumerate(
        [
            "zero",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
            "thirteen",
        ]
    )
} | {"a": 1, "an": 1, "fifteen": 15, "twenty": 20}
NUM = r"(?:\d+|X|" + "|".join(sorted(NUMBERS, key=len, reverse=True)) + ")"
COLORS = {"white": "White", "blue": "Blue", "black": "Black", "red": "Red", "green": "Green"}
SYMBOLS = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green", "C": "Colorless"}
TYPES = {
    t.lower(): f"Type({t})"
    for t in ("Creature", "Artifact", "Enchantment", "Land", "Planeswalker", "Battle")
}
SPELL_TYPES = TYPES | {"instant": "Type(Instant)", "sorcery": "Type(Sorcery)"}
SUPERTYPES = {"legendary": "Legendary", "basic": "Basic", "snow": "Snow"}
CARD_TYPES = {
    *("Creature", "Artifact", "Enchantment", "Land", "Planeswalker", "Instant", "Sorcery"),
    "Kindred",
}

#: Keywords that are one word in the format.
PLAIN = {
    k.lower(): k.title().replace(" ", "").replace("-", "")
    for k in """deathtouch,defender,double strike,flanking,hexproof,indestructible,infect,lifelink,
    exalted,battle cry,undying,evolve,extort,dethrone,prowess,exploit,devoid,ingest,myriad,melee,
    mentor,decayed,training,provoke,persist,sunburst,changeling,soulbond,assist,unleash,riot,rebound,
    storm,gravestorm,conspire,demonstrate,cascade,split second,undaunted,convoke,delve,improvise,
    bargain,retrace,jump-start,umbra armor,living weapon,ascend,phasing,banding,shroud,wither,fear,
    first strike,flash,flying,haste,horsemanship,intimidate,menace,reach,shadow,skulk,trample,
    vigilance,enlist,compleated,daybound,nightbound""".replace("\n", "").split(",")
    for k in [k.strip()]
} | {"for mirrodin!": "ForMirrodin", "start your engines!": "StartYourEngines"}
#: "[Keyword] [cost]". Only those that mean the same whatever else the card says.
WITH_COST = {
    k: k.title().replace(" ", "").replace("-", "")
    for k in """cycling,equip,ward,echo,outlast,flashback,evoke,dash,blitz,spectacle,surge,madness,
    ninjutsu,unearth,scavenge,embalm,eternalize,bestow,buyback,encore,plot,foretell,replicate,
    reconfigure,transmute,cumulative upkeep,recover,escape,miracle,warp,squad,offspring,
    level up,harmonize,mayhem,sneak,prowl,freerunning,web-slinging,kicker,multikicker,entwine,
    overload""".replace("\n", "")
    .replace(" ", "~")
    .split(",")
    for k in [k.strip("~").replace("~", " ").strip()]
}
#: These change what the rest of the text means, or need more than their cost, so not here.
for k in ("level up", "entwine", "overload", "multikicker"):
    del WITH_COST[k]
WITH_NUMBER = {
    k: k.title()
    for k in [
        "rampage",
        "bushido",
        "frenzy",
        "annihilator",
        "renown",
        "fabricate",
        "afflict",
        "afterlife",
        "soulshift",
        "\n    poisonous",
        "modular",
        "fading",
        "vanishing",
        "bloodthirst",
        "graft",
        "toxic",
        "crew",
        "saddle",
        "casualty",
        "ripple",
        "dredge",
        "\n    absorb",
        "mobilize",
        "firebending",
        "devour",
        "tribute",
        "amplify",
        "hideaway",
        "teamwork",
    ]
    for k in [k.strip()]
    if k not in ("tribute", "hideaway", "teamwork")
}
#: They mean nothing. [CR 207.2c]
ABILITY_WORDS = set(
    """Adamant,Addendum,Alliance,Battalion,Bloodrush,Celebration,Chroma,Cohort,Constellation,
    Converge,Corrupted,Coven,Delirium,Descend 4,Descend 8,Domain,Eerie,Eminence,Enrage,Fateful hour,
    Fathomless descent,Ferocious,Flurry,Formidable,Grandeur,Hellbent,Heroic,Imprint,Inspired,
    Kinship,Landfall,Lieutenant,Magecraft,Metalcraft,Morbid,Pack tactics,Paradox,Parley,Radiance,
    Raid,Rally,Revolt,Secret council,Spell mastery,Strive,Survival,Threshold,Undergrowth,Valiant,
    Void,Will of the council""".replace("\n    ", "").split(",")
)
PREDEFINED = {"Treasure", "Food", "Clue", "Blood", "Map", "Gold", "Junk", "Lander", "Shard",
              "Powerstone", "Mutagen", "Vibranium", "Heartwood"}  # fmt: skip
LAND_TYPES = ("Plains", "Island", "Swamp", "Mountain", "Forest")
COUNTERS = r"[+-]\d/[+-]\d|[a-z]+(?: strike)?"
PT = r"([+-])(\d+|X)/([+-])(\d+|X)"
MANA = r"(?:\{[^}]+\})+"
SELF = r"(?:~|it)"
PLAYER = (
    r"(?:you|target player|target opponent|each player|each opponent|that player|its controller|"
    r"its owner|that creature's controller|defending player|that opponent)"
)

#: Effects that bring up other objects, which a later "it" may be about.
OTHERS = ("Create(", "Search(", "Note(", "Sacrifice(who", "Discard(", "Draw(", "Mill(", "Reveal(",
          "May(", "MayPay(", "If(",
          *(f"Act(act: {a}" for a in ("Amass", "Connive", "EmpowerJace", "Endure", "Incubate", "Recruit")))  # fmt: skip

#: Effects after which a target isn't where it was.
LEAVES = ("Move(what: Target(", "Destroy(Target(", "DestroyForGood(Target(", "Counter(Target(",
          "ExileUntilLeaves(", "Act(act: Airbend, what: Target(")  # fmt: skip

Rule = Callable[["Text", "re.Match[str]"], list[str]]
EFFECTS: list[tuple[re.Pattern[str], Rule]] = []


def rule(pattern: str) -> Callable[[Rule], Rule]:
    compiled = re.compile(pattern)

    def add(f: Rule) -> Rule:
        EFFECTS.append((compiled, f))
        return f

    return add


def number(word: str) -> str:
    """As a `Value`."""
    if word == "X":
        return "X"
    n = NUMBERS.get(word.lower())
    if n is None:
        if not word.isdigit():
            raise Refused(f"number {word!r}")
        n = int(word)
    return f"N({n})"


def count(word: str, name: str = "count") -> str:
    """`, count: N(2)`, or nothing for one."""
    n = number(word)
    return "" if n == "N(1)" else f", {name}: {n}"


def signed(sign: str, n: str) -> str:
    v = number(n)
    if sign == "+":
        return v
    return "Times(-1, X)" if v == "X" else f"N(-{n})"


def boost(m: re.Match[str], at: int, times: str | None = None) -> str:
    parts = []
    for name, sign, n in (("power", m[at], m[at + 1]), ("toughness", m[at + 2], m[at + 3])):
        if n == "0":
            continue
        v = signed(sign, n)
        if times:
            v = times if v == "N(1)" else f"Times({'-' * (sign == '-')}{n}, {times})"
        parts.append(f"{name}: {v}")
    return f"Boost({', '.join(parts)})"


def listing(items: Iterable[str]) -> str:
    return "[" + ", ".join(items) + "]"


def one_of(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"OneOf({listing(items)})"


def all_of(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"AllOf({listing(items)})"


def words(text: str) -> list[str]:
    """The parts of "a, b, or c" and "a and b"."""
    return re.split(r",? (?:or|and) |, ", text)


@dataclass
class Text:
    """What has been read of one spell or ability."""

    cards: Parser
    targets: list[str] = field(default_factory=list)
    #: Whether each target is a player.
    players: list[bool] = field(default_factory=list)
    #: What "it" and "that player" are, if there is no target.
    it: str | None = None
    that_player: str | None = None
    #: "It" has changed zones, so where it is now has to be asked for.
    moved: bool = False
    #: Something else has been mentioned since, which "it" could mean: a token, a card found.
    unclear: bool = False
    #: A target has changed zones, so "it" may be a new object. [CR 400.7]
    gone: bool = False
    #: Who did what the clause before says: "you draw a card and lose 1 life".
    subject: str | None = None
    has_x: bool = False
    used_x: bool = False
    spell: bool = False
    slots: int = 0
    #: What has just been created or manifested, which "it" then is: "one", or "many", or "named"
    #: for a Treasure and the like, which only "that token" is.
    made: str | None = None
    #: How many targets there were then.
    made_at: int = 0
    #: What the players have voted for.
    votes: tuple[str, ...] = ()
    #: The top card of a library has just been revealed, and "it" is that one.
    shown: bool = False
    #: The same, but only "that card" is, since "it" may be something mentioned later.
    top: bool = False
    #: The words with which each target was named.
    said: dict[int, str] = field(default_factory=dict)

    # ---- What things are ----

    def filters(self, phrase: str, zone: str | None = None) -> list[str]:
        """What a description means: "nonblack creature you control"."""
        out: list[str] = []
        p = phrase.strip()
        if (found := whose_or_where(self, p, zone)) is not None:
            return found
        # Where it is, or whose.
        while True:
            for pattern, means in SUFFIXES:  # noqa: B007
                if m := re.fullmatch(rf"(.+?) {pattern}", p):
                    break
            else:
                break
            p = m[1]
            found = means(m) if callable(means) else means
            if re.search(r"\bX\b", str(found)):
                self.x()
            out = [*found, *out]
            if "In(" in found[0]:
                zone = "card"
        card = re.fullmatch(r"(?:(.+) )?cards?", p)
        if bool(card) != (zone == "card"):
            raise Refused(f"which zone: {phrase!r}")
        if card:
            if card[1] is None:
                return out
            p = card[1]
        found = self.noun(p, bool(card))
        # "Artifact, enchantment, or creature with flying": only creatures have that.
        if (
            any(re.match(r"(?:Not\()?Has\(|(?:Power|Toughness)\(", f) for f in out)
            and found[:1]
            and (m := re.fullmatch(r"OneOf\(\[((?:\w+\(\w+\), )+)Type\(Creature\)\]\)", found[0]))
        ):
            return [f"OneOf([{m[1]}{all_of(['Type(Creature)', *out[:1]])}])", *found[1:], *out[1:]]
        return [*found, *out]

    def noun(self, p: str, card: bool = False) -> list[str]:
        front: list[str] = []
        types = SPELL_TYPES if card else TYPES
        if p.startswith("attacking or blocking "):
            front.append("OneOf([Attacking, Blocking])")
            p = p.removeprefix("attacking or blocking ")
        while True:
            word, _, rest = p.partition(" ")
            low = word.lower().rstrip(",")
            f = self.adjective(low)
            if f is None or not rest:
                break
            if f == "Other" and (self.spell or self.targets or self.it not in (None, "This")):
                raise Refused("other than which")
            front.append(f)
            p = rest
            if re.match(r"(?:or|and) ", p):
                raise Refused(f"adjectives {p!r}")
        parts = words(p)
        kinds = [self.kind(x, types, card) for x in parts]
        # "Tapped artifact or creature": is the creature tapped? "Another" and "other" are clear.
        # What is said to be basic all is, since only lands are.
        clear = {"Other", "Supertype(Basic)"} if set(parts) <= set(LAND_TYPES) else {"Other"}
        if len(parts) > 1 and not set(front) <= clear:
            raise Refused(f"what goes with what: {p!r}")
        if len(kinds) > 1:
            if "" in kinds:
                raise Refused(p)
            return [one_of([all_of(k.split("; ")) for k in kinds]), *front]
        main = [k for k in kinds[0].split("; ") if k]
        if not main and not front:
            return []
        return [*main, *front]

    def kind(self, p: str, types: dict[str, str], card: bool) -> str:
        """One noun, perhaps with a subtype before it. Several filters are joined by "; "."""
        if p in ("permanent", "permanents"):
            return "Not(OneOf([Type(Instant), Type(Sorcery)]))" if card else ""
        if card and p.endswith(" permanent"):
            before = p.removesuffix(" permanent")
            return f"{self.subtype(before)}; Not(OneOf([Type(Instant), Type(Sorcery)]))"
        low = p.lower()
        for t, f in types.items():
            plural = "sorceries" if t == "sorcery" else "batt" + "les" if t == "battle" else t + "s"
            if low in (t, plural) and p[0].islower():
                return f
            for form in (t, plural):
                if p.endswith(" " + form):
                    before = p.removesuffix(" " + form)
                    return f"{f}; {types.get(before) or self.subtype(before)}"
        # Of permanents, "target tapped" says too little. A spell can be just "blue".
        if card and low != "other" and (alone := self.adjective(low)):
            return alone
        return self.subtype(p)

    def subtype(self, p: str) -> str:
        if not p[:1].isupper():
            raise Refused(f"noun {p!r}")
        forms = [p]
        if p.endswith("s"):
            forms = [p[:-1]]
        if p.endswith("ies"):
            forms += [p[:-3] + "y"]
        if p.endswith("ves"):
            forms += [p[:-3] + "f"]
        if p.endswith("es"):
            forms += [p[:-2]]
        # "Plains" and the like are their own plural.
        forms.append(p)
        if p.endswith("men"):
            forms += [p[:-3] + "man"]
        for f in forms:
            if f in self.cards.subtypes:
                return f'Subtype("{f}")'
        raise Refused(f"subtype {p!r}")

    def adjective(self, w: str) -> str | None:
        if w in COLORS:
            return f"Color({COLORS[w]})"
        if w in SUPERTYPES:
            return f"Supertype({SUPERTYPES[w]})"
        plain = {
            "colorless": "Colorless", "multicolored": "Multicolored", "tapped": "Tapped",
            "untapped": "Untapped", "attacking": "Attacking", "blocking": "Blocking",
            "other": "Other", "another": "Other", "historic": "Historic", "token": "Token",
            "goaded": "Goaded", "suspected": "Designated(Suspected)",
        }  # fmt: skip
        if w in plain:
            return plain[w]
        if w.startswith("non"):
            rest = w[3:].removeprefix("-")
            if rest in SPELL_TYPES:
                return f"Not({SPELL_TYPES[rest]})"
            if rest == "token":
                return "Not(Token)"
            if rest and (f := self.adjective(rest)):
                return f"Not({f})"
            if rest.capitalize() in self.cards.subtypes:
                return f'Not(Subtype("{rest.capitalize()}"))'
        return None

    def target(self, phrase: str) -> str:
        """Announce a target: "target creature", "up to two target lands"."""
        phrase = re.sub(r"^any number of ", "up to 99 ", phrase)
        m = re.fullmatch(rf"(?:(up to )?({NUM}) )?(other |another )?target (.+)", phrase)
        if not m:
            raise Refused(f"target {phrase!r}")
        what, player = self.target_filters(m[4], plural=bool(m[2]) and m[2] != "one")
        if m[3]:
            what.append(other_target(self, m[3].strip()))
        limits = ""
        if m[2]:
            n = number(m[2])
            if n == "X":
                self.x()
            limits += ", min: N(0)" if m[1] else count(m[2], "min")
            limits += count(m[2], "max")
        self.targets.append(f"(what: {listing(what)}{limits})")
        self.players.append(player)
        self.said[len(self.targets) - 1] = m[4]
        return f"Target({len(self.targets) - 1})"

    def target_filters(self, p: str, plural: bool) -> tuple[list[str], bool]:
        special = {
            "player": ["Player"], "opponent": ["Opponent"],
            "player or planeswalker": ["OneOf([Player, Type(Planeswalker)])"],
            "opponent or planeswalker": ["OneOf([Opponent, Type(Planeswalker)])"],
        }  # fmt: skip
        if p in special:
            return special[p], True
        if m := re.fullmatch(r"(creature|permanent|nonland permanent) or spell", p):
            # Where nothing else is named, it would be the battlefield alone.
            there = ["In(Battlefield)", *self.filters(m[1])]
            return [f"OneOf([{all_of(there)}, AllOf([In(Stack), Spell])])"], False
        if m := re.fullmatch(r"(?:(.+) )?spells?(?: with mana value (\d+) or (less|greater))?", p):
            out = ["In(Stack)", "Spell"]
            if m[1]:
                out += self.noun(m[1], card=True)
            if m[2]:
                out.append(f"ManaValue({'Le' if m[3] == 'less' else 'Ge'}, N({m[2]}))")
            return out, False
        return self.filters(p), False

    def thing(self, p: str) -> str:
        """The objects that an effect is about."""
        if p == "~":
            return "This"
        if found := known(self, p):
            return found
        if p in ("it", "that creature", "that permanent", "that land", "that artifact"):
            if self.gone:
                raise Refused(f"where {p!r} is now")
            return self.pronoun(p)
        if p in ("they", "them", "those creatures"):
            if len(self.targets) != 1 or "max" not in self.targets[0]:
                raise Refused(p)
            return "Target(0)"
        if p in ("enchanted creature", "enchanted permanent", "equipped creature",
                 "enchanted land", "enchanted artifact"):  # fmt: skip
            return "Host(This)"
        if re.search(r"\btarget\b", p):
            found = self.target(p)
            if self.players[-1]:
                raise Refused(f"object {p!r}")
            return found
        if m := re.fullmatch(r"(?:each|all) (.+)", p):
            return f"All({listing(self.filters(m[1]))})"
        # "Creatures you control".
        if re.match(r"[a-zA-Z' -]+s\b.* control\b", p):
            return f"All({listing(self.filters(p))})"
        raise Refused(f"object {p!r}")

    def pronoun(self, p: str) -> str:
        if self.shown and p == "it":
            return 'Slot("top")'
        if found := just_made(self, p):
            return found
        if self.unclear and not self.other_kind(p):
            raise Refused(f"which one is {p!r}")
        objects = [i for i, player in enumerate(self.players) if not player]
        if objects and self.other_kind(p):
            return "Triggering"
        if objects:
            if len(objects) > 1 or "max" in self.targets[objects[0]]:
                raise Refused(f"which one is {p!r}")
            # "It" could be the source as well.
            if self.it and p == "it":
                raise Refused("which one is 'it'")
            return f"Target({objects[0]})"
        if self.it is None or (p != "it" and self.it == "This"):
            raise Refused(f"what is {p!r}")
        return self.it

    def other_kind(self, p: str) -> bool:
        """Whether "that creature" can't be a target, since only lands are."""
        return (
            p == "that creature"
            and self.it == "Triggering"
            and bool(self.targets)
            and all(re.match(r"lands?\b", self.said.get(i, "")) for i in range(len(self.targets)))
        )

    def moving(self, p: str) -> str:
        """The same, for something that is to be moved."""
        what = self.thing(p)
        if self.moved and what == self.it:
            return f"Now({what})"
        return what

    def player(self, p: str) -> str:
        p = p.strip().lower()
        who = {
            "": "You", "you": "You", "each player": "Players", "each opponent": "Opponents",
            "your opponents": "Opponents", "players": "Players",
        }.get(p)  # fmt: skip
        if who:
            pass
        elif p.startswith("target "):
            who = self.target(p)
        elif p == "defending player":
            if self.spell:
                raise Refused(f"which player is {p!r}")
            who = "Defender"
        elif p in ("that player", "they", "that opponent"):
            found = [i for i, player in enumerate(self.players) if player]
            if any("Any" in self.targets[i] or "OneOf" in self.targets[i] for i in found):
                raise Refused("it may not be a player")
            if len(found) == 1 and self.that_player is None:
                who = f"Target({found[0]})"
            elif not found and self.that_player:
                who = self.that_player
            else:
                raise Refused("which player")
        elif p in ("its controller", "that creature's controller"):
            who = f"Controller({self.pronoun('that creature')})"
        elif p == "its owner":
            who = f"Owner({self.pronoun('that creature')})"
        else:
            raise Refused(f"player {p!r}")
        self.subject = who
        return who

    def x(self) -> str:
        if not self.has_x:
            raise Refused("X isn't announced")
        self.used_x = True
        return "X"

    def amount(self, word: str) -> str:
        n = number(word)
        return self.x() if n == "X" else n

    def value(self, p: str) -> str:
        """ "The number of creatures you control"."""
        if p == "X":
            return self.x()
        if p in ("the number of cards in your hand", "card in your hand"):
            return "HandSize(You)"
        if p in ("the number of cards in your graveyard", "card in your graveyard"):
            return "CardsIn(Graveyard, You)"
        if m := re.fullmatch(r"(?:its|that creature's) (power|toughness|mana value)", p):
            stat = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}[m[1]]
            return f"{stat}({self.pronoun('that creature' if 'that' in p else 'it')})"
        if m := re.fullmatch(r"~'s (power|toughness)", p):
            return f"{m[1].title()}(This)"
        if m := re.fullmatch(rf"the number of ({COUNTERS}) counters on ~", p):
            return f'Counters("{m[1]}", This)'
        if m := re.fullmatch(r"the greatest (power|toughness) among (.+)", p):
            return f"Highest({m[1].title()}, All({listing(self.filters(m[2]))}))"
        if m := re.fullmatch(
            r"the (?:total )?amount of life you(?:'ve)? (gained|lost) this turn", p
        ):
            return f"HowMuch(when: {'GainsLife' if m[1] == 'gained' else 'LosesLife'}(who: You))"
        if m := re.fullmatch(r"the number of (.+)", p):
            if found := self.counted(m[1]):
                return found
            what = m[1].removesuffix(" on the battlefield")
            if (n := more_values(self, p)) is not None:
                return n
            return f"Count(All({listing(self.filters(what))}))"
        if (n := more_values(self, p)) is not None:
            return n
        raise Refused(f"value {p!r}")

    def each(self, p: str) -> str:
        """What there is one of for each: "creature you control"."""
        if p in ("card in your hand", "card in your graveyard"):
            return self.value(p)
        if m := re.fullmatch(rf"({COUNTERS}) counter on ~", p):
            return f'Counters("{m[1]}", This)'
        if found := self.counted(p):
            return found
        if found := more_each(self, p):
            return found
        return f"Count(All({listing(self.filters(p.removesuffix(' on the battlefield')))}))"

    def counted(self, p: str) -> str | None:
        """How often something happened this turn: "creatures that died this turn"."""
        if re.fullmatch(r"cards? you(?:'ve| have) drawn this turn", p):
            return "HowOften(when: Draws(who: You))"
        if re.fullmatch(r"cards? you(?:'ve| have) discarded this turn", p):
            return "HowOften(when: Discards(who: You))"
        if m := re.fullmatch(r"(other )?(.*?spells?) you(?:'ve| have) cast this turn", p):
            return f"HowOften(when: {self.casts(m[2], bool(m[1]))})"
        if m := re.fullmatch(r"(.+?) that died( under your control)? this turn", p):
            how = "from: Battlefield, to: Graveyard"
            return f"HowOften(when: {self.moved_then(m[1], how, bool(m[2]))})"
        if re.fullmatch(r"lands? you had enter the battlefield under your control this turn", p):
            return f"HowOften(when: {self.moved_then('land', 'to: Battlefield', True)})"
        if p == "1 life your opponents have lost this turn":
            return "HowMuch(when: LosesLife(who: Opponents))"
        if re.fullmatch(r"creatures? that attacked this turn", p):
            return "AttackedWith(Players)"  # Whatever has become of them.
        return None

    def new_slot(self) -> str:
        self.slots += 1
        return "it" if self.slots == 1 else f"it {self.slots}"

    # ---- Effects ----

    def effects(self, text: str) -> list[str]:
        """All of this, or nothing."""
        text = text.strip()
        failed = Refused(f"clause {text!r}")
        ends = [
            m
            for m in re.finditer(r"\.(?: |$)|, then |, and | and |(?<=[.\"]) |, |(?<=\.\")$", text)
        ]
        for m in reversed(ends):
            clause, sep, rest = text[: m.start()], m[0], text[m.end() :]
            if sep in (", ",) and not rest:
                continue
            state = deepcopy(self)
            try:
                if sep.startswith((",", " and")) and re.search(r"\binstead\b", clause):
                    raise Refused(clause)  # The rest would happen in either case.
                if not sep.startswith(".") and depends(clause) and rest:
                    raise Refused(clause)  # The same.
                found = state.clause(clause)
                state.gone |= any(f.startswith(LEAVES) for f in found)
                state.unclear |= any(f.startswith(OTHERS) for f in found)
                state.mentioned(clause, sep)
                note_made(state, clause, found)
                if rest:
                    if sep == ", ":
                        raise Refused(clause)
                    if sep in (". ", "."):
                        rest = re.sub(r"^Then ", "", rest)
                        state.subject = None
                    found = keep_made(found, state.effects(rest))
            except Refused as e:
                # The shortest clause that isn't understood says the most.
                failed = e
                continue
            self.__dict__.update(state.__dict__)
            return found
        raise failed

    def mentioned(self, clause: str, sep: str) -> None:
        """Whether "it" is this object from here on, rather than what the event was about."""
        if self.spell or self.it not in (None, "Triggering") or not re.search(r"(?<!\w)~", clause):
            return
        if sep.startswith(".") and not re.search(r"\b(?:it|its|that)\b", clause):
            self.it = "This"
        elif self.it:
            self.unclear = True

    def clause(self, text: str) -> list[str]:
        for t in {text: 0, text[:1].lower() + text[1:]: 0}:
            for pattern, f in EFFECTS:
                if m := pattern.fullmatch(t):
                    state = deepcopy(self)
                    try:
                        found = f(state, m)
                    except Refused:
                        continue
                    self.__dict__.update(state.__dict__)
                    return found
        raise Refused(f"clause {text!r}")

    def body(self, text: str) -> str:
        return self.finish(self.effects(text))

    def finish(self, effects: list[str]) -> str:
        targets = f"targets: {listing(self.targets)}, " if self.targets else ""
        if 'Slot("token")' in str(effects) and 'slot: "token"' not in str(effects):
            raise Refused("which token")
        return f"({targets}effects: {listing(effects)})"

    def modal(self, head: str, options: list[str]) -> str:
        limits = {
            "Choose one —": "", "Choose two —": "min: 2, max: 2, ",
            "Choose one or both —": "max: 2, ", "Choose one or more —": f"max: {len(options)}, ",
        }  # fmt: skip
        if head not in limits or len(options) < 2:
            raise Refused(f"modes {head!r}")
        bodies = []
        for o in options:
            t = deepcopy(self)
            bodies.append(t.body(re.sub(r"^[A-Z][\w' ,!-]+ — ", "", o)))
            self.used_x |= t.used_x
        return f"(modes: ({limits[head]}options: {listing(bodies)}))"

    # ---- Costs ----

    def cost(self, text: str) -> tuple[list[str], str]:
        """What to pay, and the zone that the ability works in."""
        out, zone = [], "Battlefield"
        for i, part in enumerate(re.split(r", (?:and )?", text)):
            c = part if i == 0 else part[:1].upper() + part[1:]
            if c == "{T}":
                out.append("Tap")
            elif c == "{Q}":
                out.append("Untap")
            elif re.fullmatch(MANA, c) and "{E}" not in c:
                out.append(f'Mana("{c}")')
                self.has_x |= "{X}" in c
            elif m := re.fullmatch(r"([+−-]?)(\d+|X)", c):
                n = signed("+" if m[1] in ("", "+") else "-", m[2])
                self.has_x |= m[2] == "X"
                out.append(f"Loyalty({n})")
            elif m := re.fullmatch(rf"Pay ({NUM}) life", c):
                out.append(f"Life({self.amount(m[1])})")
            elif c == "Sacrifice ~":
                out.append("Sacrifice(what: [This])")
            elif m := re.fullmatch(rf"Sacrifice ({NUM}|another) (.+)", c):
                other = ["Other"] if m[1] == "another" else []
                n = "" if other else count(m[1])
                if "X" in n:
                    raise Refused(c)
                out.append(f"Sacrifice(what: {listing(self.filters(m[2]) + other)}{n})")
            elif c.endswith(" at random") and (found := action_cost(self, c)):
                out.append(found)
            elif m := re.fullmatch(rf"Discard ({NUM}) (.+)", c):
                what = [] if m[2] in ("card", "cards") else self.filters(m[2], "card")
                out.append(f"Discard(what: {listing(what)}{count(m[1])})")
            elif c == "Exile this card from your graveyard":
                out.append("Exile(what: [This])")
                zone = "Graveyard"
            elif m := re.fullmatch(rf"Exile ({NUM}) (.+ from your graveyard)", c):
                out.append(f"Exile(what: {listing(self.filters(m[2]))}{count(m[1])})")
            elif m := re.fullmatch(rf"Remove ({NUM}) ({COUNTERS}) counters? from ~", c):
                out.append(f'RemoveCounters(kinds: ["{m[2]}"]{count(m[1])})')
            elif m := re.fullmatch(rf"Tap ({NUM}) untapped (.+) you control", c):
                out.append(f"TapUntapped(what: {listing(self.filters(m[2]))}{count(m[1])})")
            elif m := re.fullmatch(
                rf"Return ({NUM}) (.+) you control to (?:its|their) owner's hand", c
            ):
                out.append(f"Return(what: {listing(self.filters(m[2]))}{count(m[1])})")
            elif m := re.fullmatch(rf"Waterbend ({MANA})", c):
                out.append(f'Waterbend("{m[1]}")')
                self.has_x |= "{X}" in c
            elif c == "Return ~ to its owner's hand":
                out.append("Return(what: [This])")
            elif c == "Discard this card":
                out.append("Discard(what: [This])")
                zone = "Hand"
            elif found := action_cost(self, c):
                out.append(found)
            else:
                raise Refused(f"cost {c!r}")
        return out, zone

    def condition(self, p: str) -> str:
        fixed = {
            "it's your turn": "TurnOf(You)", "it's not your turn": "Not(TurnOf(You))",
            "you attacked this turn": "Compare(AttackedWith(You), Ge, N(1))",
            "you have no cards in hand": "Compare(HandSize(You), Eq, N(0))",
            "~ is tapped": "Is(This, [Tapped])", "~ is untapped": "Is(This, [Untapped])",
            "~ is attacking": "Is(This, [Attacking])",
            "you cast it": "WasCast(You)",
            "~ was kicked": 'Paid("Kicker")', "this spell was kicked": 'Paid("Kicker")',
            "it was kicked": 'Paid("Kicker")',
            "it's day": "Time(Day)", "it's night": "Time(Night)",
            "it's neither day nor night": "Not(AnyOf([Time(Day), Time(Night)]))",
            "no spells were cast last turn": "Not(Exists([Player, SpellsCastLastTurn(Ge, 1)]))",
        }  # fmt: skip
        if p in ("it was kicked", "you cast it") and self.it != "This":
            raise Refused(f"what is it in {p!r}")
        if found := fixed.get(p):
            return found
        if m := re.fullmatch(rf"you control ({NUM}) or more (.+)", p):
            f = listing([*self.filters(m[2]), "ControlledBy(You)"])
            return f"Compare(Count(All({f})), Ge, {number(m[1])})"
        if m := re.fullmatch(rf"you control ({NUM}) or fewer (.+)", p):
            f = listing([*self.filters(m[2]), "ControlledBy(You)"])
            return f"Compare(Count(All({f})), Le, {number(m[1])})"
        if m := re.fullmatch(r"you control an? ([A-Z]\w+) or an? ([A-Z]\w+)", p):
            f = f"OneOf([{self.subtype(m[1])}, {self.subtype(m[2])}])"
            return f"Exists([{f}, ControlledBy(You)])"
        if p == "you have two or more opponents":
            return "Compare(Count(Opponents), Ge, N(2))"
        if m := re.fullmatch(r"you control (?:an?|(another)) (.+)", p):
            f = listing([*self.filters(m[2]), "ControlledBy(You)", *(["Other"] if m[1] else [])])
            return f"Exists({f})"
        if m := re.fullmatch(r"you control no (other )?(.+)", p):
            f = listing([*self.filters(m[2]), "ControlledBy(You)", *(["Other"] if m[1] else [])])
            return f"Not(Exists({f}))"
        if m := re.fullmatch(rf"there are ({NUM}) or more cards in your graveyard", p):
            return f"Compare(CardsIn(Graveyard, You), Ge, {number(m[1])})"
        if m := re.fullmatch(rf"you have ({NUM}) or (less|more) life", p):
            return f"Compare(Life(You), {'Le' if m[2] == 'less' else 'Ge'}, {number(m[1])})"
        if m := re.fullmatch(rf"you have ({NUM}) or more cards in hand", p):
            return f"Compare(HandSize(You), Ge, {number(m[1])})"
        if m := re.fullmatch(rf"(you) (gained|lost) ({NUM}) or more life this turn", p):
            when, _ = self.past(f"{m[1]} {m[2]} life this turn")
            return f"Compare(HowMuch(when: {when}), Ge, {number(m[3])})"
        # By one player: one spell each isn't enough.
        if m := re.fullmatch(rf"a player cast ({NUM}) or more spells last turn", p):
            n = re.fullmatch(r"N\((\d+)\)", number(m[1]))
            if not n:
                raise Refused(f"condition {p!r}")
            return f"Exists([Player, SpellsCastLastTurn(Ge, {n[1]})])"
        if state := described(self, p):
            return state
        during = ""
        if p.endswith(" last turn"):
            p, during = p.removesuffix(" last turn") + " this turn", ", during: LastTurn"
        when, least = self.past(p)
        if least == "N(1)":
            return f"Happened(when: {when}{during})"
        return f"Compare(HowOften(when: {when}{during}), Ge, {least})"

    def past(self, p: str) -> tuple[str, str]:
        """What happened this turn, as something that an ability could trigger on, and how often
        it has to have happened: "two or more creatures died this turn"."""
        if not p.endswith(" this turn"):
            raise Refused(f"condition {p!r}")
        p = p.removesuffix(" this turn")
        some = rf"(an?|another|{NUM} or more) (.+?)"
        fixed = {
            "you gained life": "GainsLife(who: You)", "you lost life": "LosesLife(who: You)",
            "you gained or lost life": "AnyOf([GainsLife(who: You), LosesLife(who: You)])",
            "an opponent lost life": "LosesLife(who: Opponents)",
            "an opponent gained life": "GainsLife(who: Opponents)",
            "an opponent was dealt damage": "Damage(source: [], to: [Opponent])",
        }  # fmt: skip
        if found := fixed.get(p):
            return found, "N(1)"
        if m := re.fullmatch(r"you(?:'ve| have)? (drawn|discarded) (.+?) cards?", p):
            what = {"drawn": "Draws", "discarded": "Discards"}[m[1]]
            return f"{what}(who: You)", self.at_least(m[2])
        if m := re.fullmatch(rf"you(?:'ve| have)? cast {some}", p):
            return self.casts(m[2], m[1] == "another"), self.at_least(m[1])
        places = {
            "died": "from: Battlefield, to: Graveyard",
            "left the battlefield": "from: Battlefield",
            "entered the battlefield": "to: Battlefield",
        }
        # Whose it was is asked of it as it was then.
        if m := re.fullmatch(rf"{some} ({'|'.join(places)})( under your control)?", p):
            return self.moved_then(m[2], places[m[3]], bool(m[4]), m[1]), self.at_least(m[1])
        if m := re.fullmatch(rf"you had {some} enter the battlefield under your control", p):
            return self.moved_then(m[2], places["entered the battlefield"], True, m[1]), (
                self.at_least(m[1])
            )
        raise Refused(f"condition {p + ' this turn'!r}")

    def at_least(self, word: str) -> str:
        if word in ("a", "an", "another"):
            return "N(1)"
        n = re.fullmatch(rf"({NUM}) or more", word)
        if not n or number(n[1]) == "X":
            raise Refused(f"how many: {word!r}")
        return number(n[1])

    def casts(self, what: str, other: bool = False) -> str:
        m = re.fullmatch(r"(?:(.+) )?spells?", what)
        if not m:
            raise Refused(f"cast {what!r}")
        found = self.noun(m[1], card=True) if m[1] else []
        if other:
            # A permanent isn't the spell that it was, which would count as another one.
            if not self.spell:
                raise Refused("another than which")
            found.append("Other")
        return f"Casts(who: You{f', what: {listing(found)}' if found else ''})"

    def moved_then(self, what: str, how: str, yours: bool, word: str = "a") -> str:
        found = self.filters(re.sub(r" you controlled$", " you control", what))
        if yours:
            found.append("ControlledBy(You)")
        if word == "another":
            if self.spell or self.it not in (None, "This"):
                raise Refused("another than which")
            found.append("Other")
        return f"Moves(what: {listing(found)}, {how})"

    # ---- Triggers ----

    def trigger(self, text: str) -> str:
        m = re.fullmatch(r"(When|Whenever|At) (.+)", text)
        if not m:
            raise Refused(text)
        rest, extra = m[2], ""
        for sentence, meaning in (
            (" This ability triggers only once each turn.", "per_turn: 1, "),
            (" Do this only once each turn.", "do_once: true, "),
        ):
            if rest.endswith(sentence):
                rest, extra = rest.removesuffix(sentence), extra + meaning
        failed = Refused(f"trigger {text!r}")
        # Where the event ends isn't marked, since it can have commas of its own.
        for comma in re.finditer(", ", rest):
            event, effect = rest[: comma.start()], rest[comma.end() :]
            t = deepcopy(self)
            try:
                when = t.event(event)
            except Refused as e:
                failed = failed if str(failed).startswith("clause") else e
                continue
            only_if = ""
            if effect.startswith("if "):
                for c in re.finditer(", ", effect):
                    u = deepcopy(t)
                    try:
                        only_if = f"only_if: {u.condition(effect[3 : c.start()])}, "
                    except Refused as e:
                        failed = e
                        continue
                    t, effect = u, effect[c.end() :]
                    break
                else:
                    raise failed
            if "\n" in effect:
                head, *options = effect.split("\n")
                body = t.modal(head[:1].upper() + head[1:], [o.removeprefix("• ") for o in options])
            else:
                body = t.body(effect)
            return f"Triggered(when: {when}, {only_if}{extra}body: {body})"
        raise failed

    def event(self, p: str) -> str:
        steps = {
            "the beginning of your upkeep": ("Upkeep", "You"),
            "the beginning of each upkeep": ("Upkeep", "Players"),
            "the beginning of each player's upkeep": ("Upkeep", "Players"),
            "the beginning of each opponent's upkeep": ("Upkeep", "Opponents"),
            "the beginning of your end step": ("End", "You"),
            "the beginning of each end step": ("End", "Players"),
            "the beginning of your draw step": ("Draw", "You"),
            "the beginning of combat on your turn": ("BeginCombat", "You"),
        }
        if p in steps:
            step, whose = steps[p]
            if whose != "You":
                self.that_player = "TriggeringPlayer"
            return f"Step(step: {step}, whose: {whose})"
        fixed = {
            "day becomes night or night becomes day": "TimeChanges",
            "you gain life": "GainsLife(who: You)", "you draw a card": "Draws(who: You)",
            "an opponent draws a card": "Draws(who: Opponents)",
            "an opponent loses life": "LosesLife(who: Opponents)",
            "you attack": "AttacksWith(who: You)", "you discard a card": "Discards(who: You)",
            "an opponent discards a card": "Discards(who: Opponents)",
            "~ becomes tapped": "Tapped(what: [This])", "~ is turned face up": "TurnedFaceUp(what: [This])",
            "~ mutates": "Mutates(what: [This])", "you cycle this card": "Does(act: Cycle, what: [This])",
            "you scry": "Does(act: Scry, who: You)", "you surveil": "Does(act: Surveil, who: You)",
        }  # fmt: skip
        if p in fixed:
            if p.startswith("an opponent"):
                self.that_player = "TriggeringPlayer"
            if p in ("~ is turned face up", "~ becomes tapped", "~ mutates"):
                self.it = "This"
            return fixed[p]
        # What casts a spell.
        if m := re.fullmatch(
            r"(you|a player|an opponent) casts? (?:an? |(another ))?(.*?)spell", p
        ):
            who = {"you": "You", "a player": "Players", "an opponent": "Opponents"}[m[1]]
            if m[2]:
                raise Refused(p)
            what = self.noun(m[3].strip(), card=True) if m[3].strip() else []
            if who != "You":
                self.that_player = "TriggeringPlayer"
            return f"Casts(who: {who}{f', what: {listing(what)}' if what else ''})"
        if m := re.fullmatch(
            r"(you|a player|an opponent) casts? an? (?:([a-z]+) )?spell with mana value (\d+) or (less|greater)",
            p,
        ):
            who = {"you": "You", "a player": "Players", "an opponent": "Opponents"}[m[1]]
            what = self.noun(m[2], card=True) if m[2] else []
            what.append(f"ManaValue({'Le' if m[4] == 'less' else 'Ge'}, N({m[3]}))")
            if who != "You":
                self.that_player = "TriggeringPlayer"
            return f"Casts(who: {who}, what: {listing(what)})"
        if m := re.fullmatch(r"~ deals (combat )?damage to (a player|an opponent|a creature)", p):
            to = {"a player": "Player", "an opponent": "Opponent", "a creature": "Type(Creature)"}[
                m[2]
            ]
            self.it = "This"
            if to != "Type(Creature)":
                self.that_player = "TriggeringOther"
            return f"Damage(source: [This], to: [{to}]{', combat_only: true' if m[1] else ''})"
        if p == "~ is dealt damage":
            self.it = "This"
            return "Damage(source: [], to: [This])"
        if p in ("equipped creature attacks", "enchanted creature attacks"):
            return "Attacks(what: [Among(Host(This))])"
        if p in ("enchanted creature dies", "equipped creature dies"):
            return "Moves(what: [Among(Host(This))], from: Battlefield, to: Graveyard)"
        m = re.fullmatch(
            r"(~|~ or another .+?|an? .+?|another .+?) "
            r"((?:enters|dies|attacks|blocks|becomes blocked|leaves the battlefield|"
            r"attacks alone|is put into a graveyard from the battlefield)"
            r"(?: or (?:enters|dies|attacks|blocks|becomes blocked|leaves the battlefield))?)",
            p,
        )
        if not m:
            raise Refused(f"event {p!r}")
        if m[1] == "~":
            what, self.it = ["This"], "This"
        else:
            phrase = re.sub(r"^an? ", "", m[1])
            if m[1].startswith("~ or another "):
                others = self.filters(phrase.removeprefix("~ or another "))
                what = [f"OneOf([This, {all_of(others)}])"]
            elif phrase.startswith("another "):
                what = [*self.filters(phrase.removeprefix("another ")), "Other"]
            else:
                what = self.filters(phrase)
            self.it = "Triggering"
        w = listing(what)
        verbs = {
            "enters": f"Moves(what: {w}, to: Battlefield)",
            "dies": f"Moves(what: {w}, from: Battlefield, to: Graveyard)",
            "is put into a graveyard from the battlefield": f"Moves(what: {w}, from: Battlefield, to: Graveyard)",
            "leaves the battlefield": f"Moves(what: {w}, from: Battlefield)",
            "attacks": f"Attacks(what: {w})", "attacks alone": f"Attacks(what: {w}, alone: true)",
            "blocks": f"Blocks(what: {w})", "becomes blocked": f"BecomesBlocked(what: {w})",
        }  # fmt: skip
        parts = m[2].split(" or ")
        self.moved = any("dies" in v or "leaves" in v or "graveyard" in v for v in parts)
        found = [verbs[v] for v in parts]
        return found[0] if len(found) == 1 else f"AnyOf({listing(found)})"


def compare(name: str) -> Callable[[re.Match[str]], list[str]]:
    def meaning(m: re.Match[str]) -> list[str]:
        how = {"less": "Le", "greater": "Ge", None: "Eq"}[m[3]]
        return [f"{name}({how}, N({m[2]}))"]

    return meaning


SUFFIXES: list[tuple[str, Any]] = [
    (r"you control", ["ControlledBy(You)"]),
    (r"you don't control", ["Not(ControlledBy(You))"]),
    (r"(?:an opponent controls|your opponents control)", ["ControlledBy(Opponents)"]),
    (r"(?:in|from) your graveyard", ["In(Graveyard)", "OwnedBy(You)"]),
    (r"(?:in|from) a graveyard", ["In(Graveyard)"]),
    (r"with power (\d+)(?: or (less|greater))?", compare("Power")),
    (r"with toughness (\d+)(?: or (less|greater))?", compare("Toughness")),
    (r"with mana value (\d+)(?: or (less|greater))?", compare("ManaValue")),
    (r"with a \+1/\+1 counter on (?:it|them)", ['HasCounter("+1/+1")']),
    (r"with mana value X or less", ["ManaValue(Le, X)"]),
    (r"named ~", ["NameOf(This)"]),
    (r"attached to ~", ["AttachedTo([This])"]),
    (r"that was dealt damage this turn", ["Happened(when: Damage(source: []), to: Other)"]),
    (r"that entered this turn", ["EnteredNow"]),
    (r"that attacked this turn", ["Happened(when: Attacks(what: []))"]),
    (
        r"that (?:was|were) put there from the battlefield this turn",
        ["Happened(when: Moves(from: Battlefield, to: Graveyard))"],
    ),
    (
        r"with(out)? (flying|defender|reach|trample|haste|deathtouch|first strike|lifelink|vigilance)",
        lambda m: [f"Not(Has({PLAIN[m[3]]}))" if m[2] else f"Has({PLAIN[m[3]]})"],
    ),
]


def gained(t: Text, text: str) -> str:
    """The keywords in "flying and haste", as abilities."""
    out: list[str] = []
    for k in words(text):
        out += t.cards.keyword(k)
    return listing(out)


# ---- What a clause does ----


@rule(rf"({SELF}) deals ({NUM}) damage to (.+)")
def damage(t: Text, m: re.Match[str]) -> list[str]:
    if m[1] == "it" and t.it != "This":
        raise Refused("what deals damage")
    return [f"Damage(to: {recipient(t, m[3])}, amount: {t.amount(m[2])})"]


@rule(rf"({SELF}) deals damage equal to (.+?) to (.+)")
@rule(rf"({SELF}) deals X damage to ()(.+), where X is (.+)")
def damage_equal(t: Text, m: re.Match[str]) -> list[str]:
    if m[1] == "it" and t.it != "This":
        raise Refused("what deals damage")
    to = recipient(t, m[3])
    value = m[2] or m[4]
    if m[2] and not t.spell:
        # What deals the damage is what the sentence is about.
        value = re.sub(r"^its (?=power|toughness)", "~'s ", value)
        value = re.sub(r"\bon it$", "on ~", value)
    if value.startswith("its "):
        raise Refused("whose power")
    return [f"Damage(to: {to}, amount: {t.value(value)})"]


def recipient(t: Text, p: str) -> str:
    if p == "any target":
        t.targets.append("(what: [AnyTarget])")
        # It may be either, so neither "it" nor "that player" is clear.
        t.players.append(True)
        return f"Target({len(t.targets) - 1})"
    if p == "each creature and each player":
        return "Each([All([Type(Creature)]), Players])"
    try:
        return t.player(p)
    except Refused:
        return t.thing(p)


@rule(r"destroy (.+?)(\. (?:It|They|That creature) can't be regenerated)?")
def destroy(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Destroy{'ForGood' if m[2] else ''}({t.thing(m[1])})"]


@rule(r"exile (.+)")
def exile(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Move(what: {t.moving(m[1])}, to: Exile)"]


@rule(r"exile (.+?) until ~ leaves the battlefield")
def exile_until(t: Text, m: re.Match[str]) -> list[str]:
    return [f"ExileUntilLeaves(what: {t.thing(m[1])})"]


@rule(
    r"exile (.+?), then return (?:it|that card) to the battlefield under (its owner's|your) control"
)
def blink(t: Text, m: re.Match[str]) -> list[str]:
    what, slot = t.thing(m[1]), t.new_slot()
    under = "You" if m[2] == "your" else "Owner"
    return [
        f'Move(what: {what}, to: Exile, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Battlefield, under: {under})',
    ]


@rule(r"return (.+?) to (?:its owner's|their owners'|their owner's) hands?")
def bounce(t: Text, m: re.Match[str]) -> list[str]:
    if "graveyard" in m[1]:
        raise Refused("a card in a graveyard")
    return [f"Move(what: {t.moving(m[1])}, to: Hand)"]


@rule(r"return an? (.+ you control) to its owner's hand")
def bounce_own(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Choose(from: {listing(t.filters(m[1]))}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Hand)',
    ]


@rule(r"return (.*target .+ from your graveyard) to your hand")
def regrow(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Move(what: {t.target(m[1])}, to: Hand)"]


@rule(r"return (.*target .+ from your graveyard) to the battlefield( tapped)?")
@rule(r"put (target .+ from a graveyard) onto the battlefield()( under your control)")
def reanimate(t: Text, m: re.Match[str]) -> list[str]:
    if m.lastindex == 3:
        return [f"Move(what: {t.target(m[1])}, to: Battlefield, under: You)"]
    tapped = ", tapped: true" if m[2] else ""
    return [f"Move(what: {t.target(m[1])}, to: Battlefield{tapped})"]


@rule(r"put (target .+) on (top|the bottom) of its owner's library")
def tuck(t: Text, m: re.Match[str]) -> list[str]:
    if "graveyard" in m[1]:
        raise Refused("a card in a graveyard")
    return [f"Move(what: {t.thing(m[1])}, to: Library{', bottom: true' if m[2] != 'top' else ''})"]


@rule(r"(?:(you) )?(tap|untap) (.+)")
def tap(t: Text, m: re.Match[str]) -> list[str]:
    return [f"{m[2].title()}({t.thing(m[3])})"]


@rule(r"counter (target .*spell.*)")
def counter(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Counter({t.target(m[1])})"]


@rule(rf"counter (target .*spell.*) unless its controller pays ({MANA})")
def counter_unless(t: Text, m: re.Match[str]) -> list[str]:
    what = t.target(m[1])
    if "{X}" in m[2]:
        t.x()
    return [f'MayPay(who: Controller({what}), cost: [Mana("{m[2]}")], or_else: [Counter({what})])']


@rule(rf"(?:({PLAYER}) )?draws? ({NUM}) cards?")
def draw(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[2])
    c = "" if n == "N(1)" else f", count: {n}"
    return [f"Draw(who: {subject(t, m)}{c})"]


def subject(t: Text, m: re.Match[str]) -> str:
    """Who does it: who is named, whoever did the last thing, or you."""
    if m[1]:
        return t.player(m[1])
    # "Draws" goes on about the player before, and "draw" is about you.
    verb = m[0].split(" ")[0]
    if verb.endswith("s") and not verb.endswith("ss"):
        if t.subject in (None, "You"):
            raise Refused(f"who {verb}")
        return t.subject
    return "You"


@rule(r"draw a card for each (.+)")
@rule(r"draw cards equal to (.+)")
def draw_each(t: Text, m: re.Match[str]) -> list[str]:
    n = t.value(m[1]) if "equal" in m[0] else t.each(m[1])
    return [f"Draw(who: You, count: {n})"]


@rule(rf"(?:({PLAYER}) )?discards? ({NUM}) cards?( at random)?")
def discard(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[2])
    c = "" if n == "N(1)" else f", count: {n}"
    return [f"Discard(who: {subject(t, m)}{c}{', random: true' if m[3] else ''})"]


@rule(rf"(?:({PLAYER}) )?discards? (?:your|their) hand")
def discard_hand(t: Text, m: re.Match[str]) -> list[str]:
    who = subject(t, m)
    cards = "[In(Hand)]" if who == "Players" else f"[In(Hand), OwnedBy({who})]"
    return [f"Discard(who: {who}, these: All({cards}))"]


@rule(rf"(?:({PLAYER}) )?(gain|lose)s? ({NUM}) life")
def life(t: Text, m: re.Match[str]) -> list[str]:
    return [f"{m[2].title()}Life(who: {subject(t, m)}, amount: {t.amount(m[3])})"]


@rule(rf"(?:({PLAYER}) )?(gain|lose)s? (\d+) life for each (.+)")
def life_each(t: Text, m: re.Match[str]) -> list[str]:
    who, n = subject(t, m), t.each(m[4])
    return [
        f"{m[2].title()}Life(who: {who}, amount: {n if m[3] == '1' else f'Times({m[3]}, {n})'})"
    ]


@rule(rf"(?:({PLAYER}) )?(gain|lose)s? life equal to (.+)")
@rule(rf"(?:({PLAYER}) )?(gain|lose)s? X life, where X is (.+)")
def life_equal(t: Text, m: re.Match[str]) -> list[str]:
    who = subject(t, m)
    return [f"{m[2].title()}Life(who: {who}, amount: {t.value(m[3])})"]


@rule(rf"({PLAYER}) loses ({NUM}) life and you gain that much life")
def drain(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    return [
        f'LoseLife(who: {who}, amount: {t.amount(m[2])}, slot: "lost")',
        'GainLife(who: You, amount: Stored("lost"))',
    ]


@rule(rf"(?:({PLAYER}) )?mills? ({NUM}) cards?")
def mill(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[2])
    return [f"Mill(who: {subject(t, m)}{'' if n == 'N(1)' else f', count: {n}'})"]


@rule(rf"(scry|surveil|discover) ({NUM})")
def act(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Act(act: {m[1].title()}, count: {t.amount(m[2])})"]


@rule(r"(proliferate|investigate|populate|recruit|learn|manifest dread|time travel)")
def plain_act(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Act(act: {m[1].title().replace(' ', '')})"]


@rule(r"the Ring tempts you")
def tempt(t: Text, m: re.Match[str]) -> list[str]:
    return ["Act(act: Tempt)"]


@rule(r"you become the monarch")
def monarch(t: Text, m: re.Match[str]) -> list[str]:
    return ["Take(who: You, title: Monarch)"]


@rule(rf"(.+?) (explores|connives|endures)(?: ({NUM}))?")
def explore(t: Text, m: re.Match[str]) -> list[str]:
    word = m[2].title().removesuffix("s")
    if (word == "Explore") == bool(m[3]) and word != "Connive":
        raise Refused(m[0])
    n = f", count: {t.amount(m[3])}" if m[3] else ""
    return [f"Act(act: {word}, what: {t.thing(m[1])}{n})"]


@rule(r"(airbend|detain|suspect) (.+)")
def act_on(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Act(act: {m[1].title()}, what: {t.thing(m[2])})"]


@rule(r"goad (.+)")
def goad(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Lasting(what: {t.thing(m[1])}, does: [Goaded], until: NextTurn(You))"]


@rule(rf"earthbend ({NUM})")
def earthbend(t: Text, m: re.Match[str]) -> list[str]:
    # The target is only in the rules for it. [CR 701.66a]
    what = t.target("target land you control")
    return [f"Act(act: Earthbend, what: {what}, count: {t.amount(m[1])})"]


@rule(rf"amass (\w+) ({NUM})")
def amass(t: Text, m: re.Match[str]) -> list[str]:
    kind = re.fullmatch(r'Subtype\(("[^"]+")\)', t.subtype(m[1]))
    if not kind:
        raise Refused(m[0])
    return [f"Act(act: Amass, kind: {kind[1]}, count: {t.amount(m[2])})"]


@rule(rf"(incubate|blight|empower Jace) ({NUM})")
def make_with(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Act(act: {m[1].title().replace(' ', '')}, count: {t.amount(m[2])})"]


@rule(r"(proliferate|investigate|populate) (twice|three times|four times)")
def act_again(t: Text, m: re.Match[str]) -> list[str]:
    # One time after the other: each can be what something triggers from.
    times = {"twice": 2, "three times": 3, "four times": 4}[m[2]]
    return [f"Act(act: {m[1].title()})"] * times


@rule(rf"(monstrosity|adapt|bolster) ({NUM})")
def grow(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Act(act: {m[1].title()}, count: {t.amount(m[2])})"]


@rule(rf"put ({NUM}) ({COUNTERS}) counters? on (.+)")
def put_counters(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[1])
    c = "" if n == "N(1)" else f", count: {n}"
    return [f'PutCounters(kind: "{m[2]}"{c}, on: {t.thing(m[3])})']


@rule(rf"({PLAYER}) gets? ({NUM}) poison counters?")
def poison(t: Text, m: re.Match[str]) -> list[str]:
    return [f'PutCounters(kind: "poison"{count(m[2])}, on: {t.player(m[1])})']


@rule(r"you get ((?:\{E\})+)")
def energy(t: Text, m: re.Match[str]) -> list[str]:
    return [f'PutCounters(kind: "energy"{count(str(m[1].count("E")))}, on: You)']


@rule(rf"remove ({NUM}) ({COUNTERS}) counters? from ~")
def remove_counters(t: Text, m: re.Match[str]) -> list[str]:
    return [f'RemoveCounters(kind: "{m[2]}", count: {t.amount(m[1])}, from: This)']


@rule(rf"(.+?) gets? {PT}(?: and gains? ([^.]+?))? until end of turn")
@rule(rf"until end of turn, (.+?) gets? {PT}(?: and gains? ([^.]+?))?")
def pump(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    if "X" in (m[3], m[5]):
        t.x()
    gain = f", Gain({gained(t, m[6])})" if m[6] else ""
    return [f"Lasting(what: {what}, does: [{boost(m, 2)}{gain}])"]


@rule(rf"(.+?) gets? {PT} until end of turn for each (.+)")
@rule(rf"(.+?) gets? {PT} until end of turn, where X is (.+)")
def pump_each(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    if "other " in m[6] and what != "This":
        raise Refused("other than which")
    if "where X" not in m[0]:
        if "X" in (m[3], m[5]):
            raise Refused("X for each")
        return [f"Lasting(what: {what}, does: [{boost(m, 2, t.each(m[6]))}])"]
    value, parts = t.value(m[6]), []
    for name, sign, n in (("power", m[2], m[3]), ("toughness", m[4], m[5])):
        if n == "X":
            parts.append(f"{name}: {value if sign == '+' else f'Times(-1, {value})'}")
        elif n != "0":
            parts.append(f"{name}: {signed(sign, n)}")
    return [f"Lasting(what: {what}, does: [Boost({', '.join(parts)})])"]


@rule(r"(.+?) gains? ([^.\d]+?) until end of turn")
@rule(r"until end of turn, (.+?) gains? ([^.\d]+)")
def gain_until(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Lasting(what: {t.thing(m[1])}, does: [Gain({gained(t, m[2])})])"]


@rule(rf"(.+?) gains? ([a-z ,]+?) and gets? {PT} until end of turn")
def gain_and_pump(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    if "X" in (m[4], m[6]):
        raise Refused("X")
    return [f"Lasting(what: {what}, does: [Gain({gained(t, m[2])}), {boost(m, 3)}])"]


@rule(r"(.+?) gains? ([a-z ,]+?) and gets? \+X/\+X until end of turn, where X is (.+)")
def gain_and_pump_x(t: Text, m: re.Match[str]) -> list[str]:
    what, v = t.thing(m[1]), t.value(m[3])
    if "other " in m[3]:
        raise Refused("other than which")
    return [
        f"Lasting(what: {what}, does: [Gain({gained(t, m[2])}), Boost(power: {v}, toughness: {v})])"
    ]


@rule(r"(.+?) loses (flying|defender|all abilities) until end of turn")
def lose_until(t: Text, m: re.Match[str]) -> list[str]:
    what = "LoseAbilities" if m[2] == "all abilities" else f"Lose([{PLAIN[m[2]]}])"
    return [f"Lasting(what: {t.thing(m[1])}, does: [{what}])"]


@rule(r"gain control of (.+?)( until end of turn)?")
def control(t: Text, m: re.Match[str]) -> list[str]:
    if "~" in m[1] or " for as long" in m[1]:
        raise Refused(m[1])
    until = "" if m[2] else ", until: Forever"
    return [f"Lasting(what: {t.thing(m[1])}, does: [Control(You)]{until})"]


@rule(r"(target .+?) can't block this turn")
def cant_block(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Rules(rules: [Cant(what: Block(what: [Among({t.thing(m[1])})]))])"]


@rule(r"(target .+?|~|it) can't be blocked this turn")
def cant_be_blocked(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Rules(rules: [Cant(what: Block(whom: [Among({t.thing(m[1])})]))])"]


@rule(
    r"(creatures(?: without flying| you don't control| your opponents control)?) can't block this turn"
)
def none_block(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Rules(rules: [Cant(what: Block(what: {listing(t.filters(m[1]))}))])"]


@rule(r"prevent all combat damage that would be dealt this turn")
def fog(t: Text, m: re.Match[str]) -> list[str]:
    return ["Rules(rules: [Replace(would: Damage(combat: true), does: [Prevent(None)])])"]


@rule(r"regenerate (.+)")
def regenerate(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Regenerate({t.thing(m[1])})"]


@rule(r"(target creature.*?) fights (target creature.+)")
def fight(t: Text, m: re.Match[str]) -> list[str]:
    a = t.thing(m[1])
    return [f"Fight({a}, {t.thing(m[2])})"]


@rule(r"sacrifice (~|it)")
def sacrifice_this(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    if t.moved:
        raise Refused("it has left")
    return [f"Sacrifice(who: You, what: [{'This' if what == 'This' else f'Among({what})'}])"]


@rule(rf"(?:({PLAYER}) )?sacrifices? ({NUM}|another) (.+?)(?: of their choice)?")
def sacrifice(t: Text, m: re.Match[str]) -> list[str]:
    who, other = subject(t, m), ["Other"] if m[2] == "another" else []
    n = "" if other or t.amount(m[2]) == "N(1)" else f", count: {t.amount(m[2])}"
    if "control" in m[3]:
        raise Refused(m[3])
    return [f"Sacrifice(who: {who}, what: {listing(t.filters(m[3]) + other)}{n})"]


@rule(
    rf"(?:({PLAYER}) )?creates? ({NUM}) (tapped )?(\d+|X)/(\d+|X) ([a-z, ]+?) "
    r"((?:[A-Z][\w'-]+ )+)((?:artifact |enchantment )?)creature tokens?(?: with ([a-z, ]+?))?"
    r"( that's tapped and attacking)?"
)
def token(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[2])
    c = "" if n == "N(1)" else f"count: {n}, "
    colors = [] if m[6] == "colorless" else [COLORS.get(w, "") for w in words(m[6])]
    if "" in colors:
        raise Refused(f"colors {m[6]!r}")
    kinds = [t.subtype(w) for w in subtypes(t, m[7].strip())]
    types = ([m[8].strip().title()] if m[8] else []) + ["Creature"]
    parts = []
    if colors:
        parts.append(f"colors: {listing(colors)}")
    parts.append(f"types: {listing(types)}")
    parts.append(f"subtypes: {listing(k[8:-1] for k in kinds)}")
    parts.append(f"power: {t.amount(m[4])}, toughness: {t.amount(m[5])}")
    if m[9]:
        parts.append(f"abilities: {gained(t, m[9])}")
    tapped = ", tapped: true" if m[3] or m[10] else ""
    who = subject(t, m)
    c = c if who == "You" else f"who: {who}, {c}"
    if m[10]:
        tapped += ", combat: Attacking()"
    return [f"Create({c}token: New({', '.join(parts)}){tapped})"]


def subtypes(t: Text, text: str) -> list[str]:
    """Those in "Phyrexian Germ", of which some are two words long."""
    out, left = [], text.split(" ")
    while left:
        n = next((n for n in (3, 2, 1) if " ".join(left[:n]) in t.cards.subtypes), 0)
        if not n:
            raise Refused(f"subtype {left[0]!r}")
        out.append(" ".join(left[:n]))
        left = left[n:]
    return out


@rule(rf"(?:({PLAYER}) )?creates? ({NUM}) (tapped )?(\w+) tokens?")
def predefined(t: Text, m: re.Match[str]) -> list[str]:
    if m[4] not in PREDEFINED:
        raise Refused(f"token {m[4]!r}")
    who = subject(t, m)
    n = t.amount(m[2])
    c = "" if n == "N(1)" else f"count: {n}, "
    w = "" if who == "You" else f"who: {who}, "
    return [f"Create({w}{c}token: Named({m[4]}){', tapped: true' if m[3] else ''})"]


LAND = r"[Ss]earch your library for (?:an?|up to (\w+)) (.+? cards?),"


@rule(LAND + r" put (?:it|that card|them) onto the battlefield( tapped)?, then shuffle")
def fetch(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    most = count(m[1], "max") if m[1] else ""
    return [
        f'Search(what: {listing(t.filters(m[2], "card"))}{most}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Battlefield{", tapped: true" if m[3] else ""})',
        "Shuffle()",
    ]


@rule(
    LAND
    + r" (reveal (?:it|that card|them), )?put (?:it|that card|them) into your hand, then shuffle"
)
def tutor(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    most = count(m[1], "max") if m[1] else ""
    # Any card needn't be revealed, and has to be found.
    what = t.filters(m[2], "card")
    if bool(what) != bool(m[3]):
        raise Refused(m[0])
    reveal = ", reveal: true" if m[3] else ""
    first = f"what: {listing(what)}{most}{reveal}, " if what else most[2:] + (", " if most else "")
    return [f'Search({first}slot: "{slot}")', f'Move(what: Slot("{slot}"), to: Hand)', "Shuffle()"]


@rule(
    r"search your library for up to two basic land cards, reveal those cards, put one onto the "
    r"battlefield tapped and the other into your hand, then shuffle"
)
def cultivate(t: Text, m: re.Match[str]) -> list[str]:
    # If there is only one, it goes onto the battlefield.
    return [
        'Search(what: [Type(Land), Supertype(Basic)], max: N(2), reveal: true, slot: "found")',
        'Choose(from: [In(Library), Among(Slot("found"))], slot: "it")',
        'Move(what: Slot("it"), to: Battlefield, tapped: true)',
        'Move(what: Those(Slot("found"), [Not(Among(Slot("it")))]), to: Hand)',
        "Shuffle()",
    ]


@rule(rf"look at the top ({NUM}) cards of your library, then put them back in any order")
def ponder(t: Text, m: re.Match[str]) -> list[str]:
    n = 'Count(Slot("top"))'
    return [
        f'Note(what: Top(count: {number(m[1])}), slot: "top")',
        'Reveal(what: Slot("top"), to: You)',
        f'Choose(from: [In(Library), Among(Slot("top"))], min: {n}, max: {n}, ordered: true, '
        'slot: "order")',
        'Arrange(Slot("order"))',
    ]


@rule(r"you may shuffle")
def may_shuffle(t: Text, m: re.Match[str]) -> list[str]:
    return ["May(then: [Shuffle()])"]


@rule(
    rf"look at the top ({NUM}) cards of your library\. Put one of them into your hand and the "
    r"(?:rest|other) (on the bottom of your library in (?:any|a random) order|into your graveyard)"
)
def dig(t: Text, m: re.Match[str]) -> list[str]:
    to = "Graveyard" if "graveyard" in m[2] else "Library, bottom: true"
    if "random" in m[2]:
        to += ", random: true"
    return [
        f'Note(what: Top(count: {number(m[1])}), slot: "top")',
        'Reveal(what: Slot("top"), to: You)',
        'Choose(from: [In(Library), Among(Slot("top"))], slot: "it")',
        'Move(what: Slot("it"), to: Hand)',
        f'Move(what: Those(Slot("top"), [Not(Among(Slot("it")))]), to: {to})',
    ]


@rule(
    rf"look at the top ({NUM}) cards of your library\. "
    rf"(You may reveal|You may put|Put) (an?|up to {NUM}) (.+?) from among them "
    r"(and put (?:it|them) into your hand|onto the battlefield(?: tapped)?)\. Put the rest "
    r"(on the bottom of your library in (?:any|a random) order|into your graveyard)"
)
def dig_for(t: Text, m: re.Match[str]) -> list[str]:
    shown, many, to_hand = "reveal" in m[2], m[3].startswith("up to "), "hand" in m[5]
    if shown != to_hand or (m[2] == "Put" and not many):
        raise Refused(m[2])
    n = number(m[3].removeprefix("up to ")) if many else "N(1)"
    f = listing(["In(Library)", 'Among(Slot("top"))', *t.filters(m[4], "card")])
    to = "Graveyard" if "graveyard" in m[6] else "Library, bottom: true"
    if "random" in m[6]:
        to += ", random: true"
    tapped = ", tapped: true" if "tapped" in m[5] else ""
    return [
        f'Note(what: Top(count: {number(m[1])}), slot: "top")',
        'Reveal(what: Slot("top"), to: You)',
        f'Choose(from: {f}, min: N(0), max: {n}, slot: "it")',
        *(['Reveal(what: Slot("it"))'] if shown else []),
        f'Move(what: Slot("it"), to: {"Hand" if to_hand else "Battlefield"}{tapped})',
        f'Move(what: Those(Slot("top"), [Not(Among(Slot("it")))]), to: {to})',
    ]


@rule(
    r"(target (?:player|opponent)) reveals their hand\. You choose (.+?) from it\. That player discards that card"
)
def duress(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    what = re.sub(r"^an? ", "", m[2])
    f = listing(["In(Hand)", f"OwnedBy({who})", *t.filters(what, "card")])
    return [
        f"Reveal(what: All([In(Hand), OwnedBy({who})]))",
        f'Choose(from: {f}, slot: "it")',
        f'Discard(who: {who}, these: Slot("it"))',
    ]


@rule(r"add (.+)")
def add_mana(t: Text, m: re.Match[str]) -> list[str]:
    text = m[1]
    if re.fullmatch(MANA, text):
        found = [SYMBOLS.get(s) for s in re.findall(r"\{([^}]+)\}", text)]
        if None in found:
            raise Refused(text)
        return [f"AddMana({listing(str(f) for f in found)})"]
    parts = words(text)
    if len(parts) > 1 and " or " in text and all(re.fullmatch(r"\{[WUBRGC]\}", p) for p in parts):
        return [f"AddManaOf(choices: These({listing(SYMBOLS[p[1]] for p in parts)}))"]
    if text == "one mana of any color in your commander's color identity":
        return ["AddManaOf(choices: CommanderIdentity)"]
    if n := re.fullmatch(r"\{([WUBRGC])\} for each (.+)", text):
        return [f"AddManaOf(choices: These([{SYMBOLS[n[1]]}]), count: {t.each(n[2])})"]
    if n := re.fullmatch(rf"({NUM}) mana of any color", text):
        if number(n[1]) != "N(1)":
            raise Refused(text)
        return ["AddManaOf(choices: AnyColor)"]
    if n := re.fullmatch(rf"({NUM}) mana of any one color", text):
        return [f"AddManaOf(choices: AnyColor, count: {t.amount(n[1])}, same: true)"]
    if n := re.fullmatch(rf"({NUM}) mana in any combination of colors", text):
        return [f"AddManaOf(choices: AnyColor, count: {t.amount(n[1])})"]
    raise Refused(f"mana {text!r}")


@rule(r"take an extra turn after this one")
def extra_turn(t: Text, m: re.Match[str]) -> list[str]:
    return ["ExtraTurn()"]


@rule(r"attach (~|it) to (target creature you control)")
def attach(t: Text, m: re.Match[str]) -> list[str]:
    if t.thing(m[1]) != "This":
        raise Refused("what is attached")
    return [f"Attach(to: {t.target(m[2])})"]


@rule(r"you may (.+?)\. If you do, (.+)")
def may_if(t: Text, m: re.Match[str]) -> list[str]:
    cost = m[1].removeprefix("pay ") if re.fullmatch(rf"pay {MANA}", m[1]) else m[1]
    if not re.match(r"(?:sacrifice|discard|pay|\{)", cost) or "{X}" in cost:
        raise Refused("it may not be possible")
    paid, zone = t.cost(cost[:1].upper() + cost[1:])
    if zone != "Battlefield":
        raise Refused(m[1])
    then = t.effects(m[2] + ".")
    return [f"MayPay(cost: {listing(paid)}, then: {listing(then)})"]


@rule(r"you may have (~|it) deal (.+)")
def may_deal(t: Text, m: re.Match[str]) -> list[str]:
    return [f"May(then: {listing(t.effects(f'{m[1]} deals {m[2]}.'))})"]


@rule(r"it becomes (day|night)")
def becomes_time(t: Text, m: re.Match[str]) -> list[str]:
    return [f"BecomeTime({m[1].title()})"]


@rule(r"(?:you may )?transform ~")
def transform(t: Text, m: re.Match[str]) -> list[str]:
    return ["May(then: [Transform(This)])" if m[0].startswith("you") else "Transform(This)"]


@rule(r"you may (.+)")
def may(t: Text, m: re.Match[str]) -> list[str]:
    if ". " in m[1] or re.match(r"(?:play|cast|pay|look|reveal|choose|have) ", m[1]):
        raise Refused(m[1])
    return [f"May(then: {listing(t.effects(m[1] + '.'))})"]


@rule(r"([^.]+)\. If ([^.,]+), (?:instead ([^.]+)|([^.]+) instead)")
def instead(t: Text, m: re.Match[str]) -> list[str]:
    # Only if it does the same with another number, or the same and then more: anything else could
    # need other targets.
    usual = t.clause(m[1])
    then = deepcopy(t)
    other = then.effects(m[3] + ".") if m[3] else then.clause(m[4])
    kind = [re.match(r"\w+", str(e[:1])[2:]) for e in (usual, other)]
    if (
        len(usual) != 1
        or (len(other) != 1 and other[:1] != usual)
        or str(kind[0] and kind[0][0]) != str(kind[1] and kind[1][0])
    ):
        raise Refused(m[0])
    if then.targets != t.targets:
        raise Refused("instead of which target")
    return [f"If(cond: {t.condition(m[2])}, then: {listing(other)}, or_else: {listing(usual)})"]


@rule(r"if (.+?), (.+)")
def conditional(t: Text, m: re.Match[str]) -> list[str]:
    if ". " in m[2] or " instead" in m[2]:
        raise Refused(m[2])
    cond = t.condition(m[1])
    before = len(t.targets)
    then = t.effects(m[2] + ".")
    only_if_paid(t, before, cond)
    return [f"If(cond: {cond}, then: {listing(then)})"]


#: Cards with two sets of characteristics, and what the engine calls the second one.
KeywordRule = Callable[["Parser", "re.Match[str]"], list[str]]
#: Keywords that need more than the tables above. The first whose pattern fits decides.
KEYWORDS: list[tuple[re.Pattern[str], KeywordRule]] = []


def keyword_rule(pattern: str) -> Callable[[KeywordRule], KeywordRule]:
    """What a keyword as it is printed means: "Devour artifact 2"."""
    compiled = re.compile(pattern, re.I)

    def add(f: KeywordRule) -> KeywordRule:
        KEYWORDS.append((compiled, f))
        return f

    return add


# ---- Keywords of spells ----


# ---- Keywords about what is paid ----


# ---- Kinds of cards ----


# ---- Keywords of permanents ----


# ---- Keyword actions ----


#: Effects that a slot can be added to: what is created or manifested by them.
MAKES = re.compile(
    r"Create\(|Act\(act: ManifestDread|Move\(.*face_down: \((?:manifest|cloak): true\)"
)
THEY = r"(?:it|them|that card|those cards|the card|the cards)"
#: Creature types that only tokens have.
TOKEN_KINDS = {
    "Army", "Balloon", "Blinkmoth", "Camarid", "Caribou", "Deserter", "Graveborn", "Llama", "Orb",
    "Pentavite", "Pincher", "Prism", "Scion", "Sculpture", "Serf", "Servo", "Splinter", "Tentacle",
    "Tetravite", "Triskelavite",
}  # fmt: skip


def note_made(t: Text, clause: str, found: list[str]) -> None:
    """Remembers what "it" is after "create a token", or after a card is revealed."""
    if REVEALED in found:
        t.shown = found[-1] == REVEALED
        t.top = True
    else:
        t.shown = t.shown and not re.search(r"(?<!\w)~|\btarget\b|\btokens?\b", clause)
        t.top = t.top and not re.search(r"\btarget [^.]*\bcard|\bsearch", clause)
    makes = [e for e in found if MAKES.match(e)]
    if len(makes) == 1 and found[-1] == makes[0]:
        many = "count: " in makes[0]
        named = "token: Named(" in makes[0]
        t.made, t.made_at = "many" if many else "named" if named else "one", len(t.targets)
    elif (
        re.search(r"\bCreate\(|ManifestDread|face_down", str(found))
        or any(e.startswith(OTHERS) for e in found)
        or re.search(r"(?<!\w)~|\btarget\b", clause)
    ):
        t.made = None


def keep_made(found: list[str], rest: list[str]) -> list[str]:
    """Puts what has been created into a slot if something later is about it."""
    later = str(rest)
    if 'Slot("token")' in later and found and MAKES.match(found[-1]):
        if 'slot: "token"' in later:
            raise Refused("which token")
        found = [*found[:-1], found[-1][:-1] + ', slot: "token")']
    return found + rest


def just_made(t: Text, p: str) -> str | None:
    """What was created just before this, if these words are about it."""
    if t.made is None:
        return None
    objects = [i for i, player in enumerate(t.players) if not player]
    if t.made == "many":
        clear = p in ("those tokens", "the tokens") or (
            p in ("they", "them", "those creatures", "each of them") and not objects
        )
    elif p in ("that token", "the token"):
        clear = True
    elif p == "it":
        clear = t.made == "one" and len(t.targets) == t.made_at
    else:
        clear = p == "that creature" and t.made == "one" and not objects
        clear = clear and t.it in (None, "This")
    return 'Slot("token")' if clear else None


REVEALED = 'Reveal(what: Slot("top"))'


def known(t: Text, p: str) -> str | None:
    """Objects that aren't said by a description of their own."""
    if t.shown and p == "it" or t.top and p in ("that card", "the card", "the revealed card"):
        return 'Slot("top")'
    if found := just_made(t, p):
        return found
    if p in ("he", "him", "she", "her", "himself", "herself"):
        # Only a card with a name is called that.
        if t.it != "This":
            raise Refused(f"who is {p!r}")
        return "This"
    if m := re.fullmatch(r"the (?:chosen )?creature ((?:you|an opponent) .+)", p):
        fits = [i for i, s in t.said.items() if s.startswith("creature") and s.endswith(" " + m[1])]
        if len(fits) != 1 or t.gone or "max" in t.targets[fits[0]]:
            raise Refused(f"which one is {p!r}")
        return f"Target({fits[0]})"
    if p in ("those creatures", "each of those creatures", "each of them") and not t.gone:
        objects = [i for i, player in enumerate(t.players) if not player]
        if len(objects) == 1 and "max" in t.targets[objects[0]]:
            return f"Target({objects[0]})"
    whose = r"(?:target (?:player|opponent)|that player|defending player)"
    if m := re.fullmatch(
        rf"(?:(?:all|each) )?((?!target\b|up to\b|another\b).+ {whose} controls)", p
    ):
        if not p.startswith(("all ", "each ")) and not re.match(r"[A-Za-z ,-]+s\b", m[1]):
            raise Refused(p)
        return f"All({listing(t.filters(m[1]))})"
    return None


def other_target(t: Text, word: str) -> str:
    """ "Another target creature": than the first target, or than the source."""
    objects = [i for i, player in enumerate(t.players) if not player]
    if len(objects) == 1:
        return f"Not(Among(Target({objects[0]})))"
    if t.targets or t.spell or t.it not in (None, "This"):
        raise Refused("other than which")
    return "Other"


def depends(clause: str) -> bool:
    """Whether the last sentence of this is something that isn't always done, so that what comes
    after a comma or an "and" isn't either."""
    last = re.split(r"\. ", clause)[-1]
    return bool(
        re.match(r"(?:Then )?(?:if|when you do|otherwise)\b", last, re.I)
        or re.search(r" (?:if|unless) ", last)
    )


def only_if_paid(t: Text, before: int, cond: str) -> None:
    """There are targets only if it was kicked. [CR 702.33g]"""
    if not (m := re.fullmatch(r"Paid\((\"[^\"]+\")\)", cond)):
        return
    n = f"TimesPaid({m[1]})"
    for i, target in enumerate(t.targets[before:], before):
        what, _, limits = target[:-1].partition("], min: ")
        what = what.removesuffix("]") + "]"
        least, _, most = limits.partition(", max: ")
        least = "N(0)" if least == "N(0)" else n if not least else scaled_by(least, n)
        t.targets[i] = f"{what}, min: {least}, max: {scaled_by(most, n) if most else n})"


def scaled_by(value: str, n: str) -> str:
    if not (m := re.fullmatch(r"N\((\d+)\)", value)):
        raise Refused("how many targets")
    return f"Times({m[1]}, {n})"


def whose_or_where(t: Text, p: str, zone: str | None) -> list[str] | None:
    """Descriptions that say which player or which object they are about."""
    who = r"target player|target opponent|that player|defending player"
    before = t.subject
    if m := re.fullmatch(rf"(.+) ({who}) controls", p):
        whose = t.player(m[2])
        t.subject = before
        return [*t.filters(m[1], zone), f"ControlledBy({whose})"]
    if m := re.fullmatch(rf"(.+?) (?:from|in) ({who})'s graveyard", p):
        whose = t.player(m[2])
        t.subject = before
        return [*t.filters(m[1], "card"), "In(Graveyard)", f"OwnedBy({whose})"]
    if m := re.fullmatch(r"(.+?) attached to (it|that creature|enchanted creature)", p):
        return [*t.filters(m[1], zone), f"AttachedTo([Among({t.thing(m[2])})])"]
    if m := re.fullmatch(r"(.+?) with the same name as (it|that creature)", p):
        return [*t.filters(m[1], zone), f"NameOf({t.pronoun(m[2])})"]
    if m := re.fullmatch(r"(.*?)cards? named ([A-Z][^.\"]+)", p):
        if zone != "card" or re.search(
            r" or | with | from | in your | and |and/or|cards? |, (?:an?|reveal|put)\b", m[2]
        ):
            raise Refused(p)
        return [*(t.filters(m[1] + "card", zone)), f'Named("{m[2]}")']
    return None


def more_values(t: Text, p: str) -> str | None:
    stats = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}
    if t.top and (
        m := re.fullmatch(r"(?:that card's|the revealed card's) (power|toughness|mana value)", p)
    ):
        return f'{stats[m[1]]}(Slot("top"))'
    if m := re.fullmatch(r"(that|the) (\w+)'s (power|toughness|mana value)", p):
        # A spell isn't a creature, so what kind it is has to fit.
        objects = [i for i, player in enumerate(t.players) if not player]
        if len(objects) != 1 or m[1] != "that":
            return None
        said = t.said.get(objects[0], "")
        if not re.search(rf"\b{m[2]}\b", said) or "max" in t.targets[objects[0]]:
            return None
        return f"{stats[m[3]]}(Target({objects[0]}))"
    if m := re.fullmatch(r"half (.+), rounded (up|down)", p):
        return f"Half(of: {t.value(m[1])}{', up: true' if m[2] == 'up' else ''})"
    if m := re.fullmatch(r"(?:twice|two times) (.+)", p):
        return f"Times(2, {t.value(m[1])})"
    if m := re.fullmatch(rf"({NUM}) plus (.+)", p):
        return f"Sum([{number(m[1])}, {t.value(m[2])}])"
    if m := re.fullmatch(rf"(.+) plus ({NUM})", p):
        return f"Sum([{t.value(m[1])}, {number(m[2])}])"
    if p in ("your life total", "your life"):
        return "Life(You)"
    if p == "your speed":
        return "Speed(You)"
    if m := re.fullmatch(r"your devotion to (\w+)", p):
        return f"Devotion(to: [{COLORS[m[1]]}])" if m[1] in COLORS else None
    if m := re.fullmatch(r"the number of (.+)", p):
        if m[1] == "opponents you have":
            return "Count(Opponents)"
        if m[1] == "creatures in your party":
            return "Party(You)"
        if m[1] in ("cards in their hand", "cards in that player's hand"):
            return f"HandSize({asked(t, 'that player')})"
        if n := re.fullmatch(rf"({COUNTERS}) counters on (it|that creature)", m[1]):
            return f'Counters("{n[1]}", {t.pronoun(n[2])})'
        if n := re.fullmatch(r"colors among (.+)", m[1]):
            return f"ColorsAmong(All({listing(t.filters(n[1]))}))"
    if m := re.fullmatch(r"the total (power|toughness|mana value) of (.+)", p):
        return f"{stats[m[1]]}(All({listing(t.filters(m[2]))}))"
    if m := re.fullmatch(r"the greatest mana value among (.+)", p):
        return f"Highest(ManaValue, All({listing(t.filters(m[1]))}))"
    return None


def asked(t: Text, p: str) -> str:
    """A player of whom something is asked, who doesn't become the one who does what follows."""
    before = t.subject
    who = t.player(p)
    t.subject = before
    return who


def more_each(t: Text, p: str) -> str | None:
    if m := re.fullmatch(r"(.+) vote", p):
        if m[1] not in t.votes:
            raise Refused(f"votes for {m[1]!r}")
        return f'Stored("{m[1]}")'
    if p in ("opponent", "opponent you have", "of your opponents"):
        return "Count(Opponents)"
    if m := re.fullmatch(rf"({COUNTERS}) counter on (it|that creature)", p):
        return f'Counters("{m[1]}", {t.pronoun(m[2])})'
    if m := re.fullmatch(r"color among (.+)", p):
        return f"ColorsAmong(All({listing(t.filters(m[1]))}))"
    return None


def described(t: Text, p: str) -> str | None:
    """Conditions about what something is like, or about a cost of this group."""
    if p == "evidence was collected":
        return 'Paid("evidence")'
    if t.top and (
        m := re.fullmatch(r"(?:it|that card)(?:'s| is) (?:an? )?(.+ card)", p)
        or re.fullmatch(r"(?:an? )(.+ card) (?:is|was) revealed this way", p)
        or re.fullmatch(r"you reveal(?:ed)? an? (.+ card) this way", p)
    ):
        is_one = f'Is(Slot("top"), {listing(kinds_of_card(t, m[1]))})'
        t.shown = True  # So "it" is the card in what follows.
        return is_one
    if p in ("you've completed a dungeon", "you have completed a dungeon"):
        return "Compare(DungeonsCompleted(You), Ge, N(1))"
    if p == "you have the initiative":
        return "Is(You, [Holds(Initiative)])"
    if re.fullmatch(r"an? [A-Z][\w-]+ was beheld", p):
        return 'Paid("behold")'
    if p in ("this spell's additional cost was paid", "~'s additional cost was paid"):
        return 'Paid("additional")'
    if m := re.fullmatch(rf"X is ({NUM}) or (more|less)", p):
        return f"Compare({t.x()}, {'Ge' if m[2] == 'more' else 'Le'}, {number(m[1])})"
    one = r"(it|~|that creature|the token|that token|the creature (?:you|an opponent) [a-z' ]*controls?)"
    if m := re.fullmatch(rf"{one}(?:'s| is) (not )?(.+)", p):
        what = m[3]
        words_for = {
            "monstrous": ["Designated(Monstrous)"], "suspected": ["Designated(Suspected)"],
            "legendary": ["Supertype(Legendary)"], "goaded": ["Goaded"],
            "attacking": ["Attacking"], "blocking": ["Blocking"], "tapped": ["Tapped"],
            "untapped": ["Untapped"],
        }  # fmt: skip
        found = words_for.get(what)
        if found is None and what in COLORS:
            found = [f"Color({COLORS[what]})"]
        if found is None:
            if not re.match(r"an? ", what) or " card" in what:
                return None
            found = t.noun(re.sub(r"^an? |(?<=, )an? |(?<=or )an? ", "", what))
        cond = f"Is({t.thing(m[1])}, {listing(found)})"
        return f"Not({cond})" if m[2] else cond
    if m := re.fullmatch(
        r"(its|that creature's|~'s) (power|toughness|mana value) is (\d+)(?: or (greater|less))?", p
    ):
        how = {"greater": "Ge", "less": "Le", None: "Eq"}[m[4]]
        return f"Compare({t.value(f'{m[1]} {m[2]}')}, {how}, N({m[3]}))"
    if m := re.fullmatch(rf"{one} has (power|toughness) (\d+) or (greater|less)", p):
        how = "Ge" if m[4] == "greater" else "Le"
        return f"Compare({m[2].title()}({t.thing(m[1])}), {how}, N({m[3]}))"
    return None


# ---- Keyword actions: as costs ----


def about_cost(effect: str) -> bool:
    """Whether "it" could be what was sacrificed or discarded to pay for this: unless something
    else has been mentioned before, or this is only about something that would happen."""
    m = re.search(
        r"\b(?:it|its|that (?:card|creature|permanent|land|artifact|token)(?:'s)?)\b", effect
    )
    if not m:
        return False
    before = effect[: m.start()]
    return not re.search(r"\btarget (?!player|opponent)|\b[Ss]earch|\b[Cc]reate|\breveal a", before)


def action_cost(t: Text, c: str) -> str | None:
    if c == "Exile ~":
        return "Exile(what: [This])"
    if c == "Exert ~":
        return "Exert"
    if c == "Forage":
        return "Forage"
    if c in ("Discard your hand", "Discard all the cards in your hand"):
        return "Discard(what: [], count: HandSize(You))"
    if m := re.fullmatch(rf"Collect evidence ({NUM})", c):
        return f"CollectEvidence({t.amount(m[1])})"
    if m := re.fullmatch(rf"Blight ({NUM})", c):
        return f"Blight({count(m[1])[2:]})" if m[1] != "X" else None
    if m := re.fullmatch(rf"Mill ({NUM}) cards?", c):
        return f"Mill({t.amount(m[1])})"
    if m := re.fullmatch(rf"Discard ({NUM}) cards? at random", c):
        return f"Discard(what: []{count(m[1])}, random: true)"
    if m := re.fullmatch(r"Behold an? ([A-Z][\w-]+)", c):
        return f"Behold(what: [{t.subtype(m[1])}])"
    if m := re.fullmatch(rf"Behold ({NUM}) ([A-Z][\w-]+)", c):
        return f"Behold(what: [{t.subtype(m[2])}]{count(m[1])})"
    if m := re.fullmatch(r"Reveal an? ([^.]+ card) from your hand", c):
        return f"Reveal(what: [In(Hand), OwnedBy(You), {', '.join(kinds_of_card(t, m[1]))}])"
    if m := re.fullmatch(rf"(Blight .+|Behold .+|Forage|Reveal .+|Collect .+) or pay ({MANA})", c):
        first = action_cost(t, m[1])
        if first is None or "{X}" in m[2]:
            return None
        return f'OneOf([[{first}], [Mana("{m[2]}")]])'
    return None


def optional_cost(p: Parser, s: str) -> list[str] | None:
    """ "You may collect evidence 6", which is asked about by its name."""
    m = re.fullmatch(r"as an additional cost to cast this spell, you may (.+)", s)
    if not m:
        return None
    paid = action_cost(Text(p), m[1][:1].upper() + m[1][1:])
    if paid is None or "OneOf" in paid:
        return None
    names = {"collect": "evidence", "behold": "behold"}
    name = names.get(m[1].partition(" ")[0], "additional")
    return [f'OptionalCost(name: "{name}", cost: [{paid}])']


# ---- Keyword actions: in static abilities ----


def action_static(t: Text, s: str) -> list[str] | None:
    if m := re.fullmatch(r"You may exert ~ as it attacks(?:\. When you do, (.+))?", s):
        if not m[1]:
            return ["MayAsAttacks(cost: [Exert])"]
        inner = Text(t.cards, it="This")
        return [f"MayAsAttacks(cost: [Exert], body: {inner.body(m[1] + '.')})"]
    if m := re.fullmatch(r"([Ee]nchanted creature .+?)(?:,? and is|, is) goaded", s):
        found = t.cards.static(m[1] + ".")
        if len(found) != 1 or not re.fullmatch(r"Static\(.*does: \[.*\]\)", found[0]):
            raise Refused(s)
        return [found[0][:-2] + ", Goaded])"]
    if m := re.fullmatch(r"([Gg]oaded creatures .+) can't (block|attack)", s):
        what = listing(t.filters(m[1][:1].lower() + m[1][1:]))
        return [f"Cant(what: {m[2].title()}(what: {what}))"]
    if s == "If ~ would be destroyed, regenerate it":
        return ["Replace(would: Destroy(what: [This]), does: [Regenerate])"]
    if (
        m := re.fullmatch(
            r"As ~ enters, you may (behold .+|reveal .+)\. If you don't, (?:~|it) enters tapped", s
        )
    ) and (paid := action_cost(t, m[1][:1].upper() + m[1][1:])):
        return [
            f"Replace(would: Enter(), does: [First([MayPay(cost: [{paid}], "
            "or_else: [Change([Tapped])])])])"
        ]
    if m := re.fullmatch(
        r"If (~|a source|a (?:.+ )?source you control|a (?:.*)creature you control(?: .+)?) would "
        r"deal (combat |noncombat )?damage(?: to (.+?))?, it deals (double|triple) that damage"
        r"(?: to (.+?))? instead",
        s,
    ):
        return [multiplied(t, m)]
    if s == "Play with the top card of your library revealed":
        return ["Shows(what: Top())"]
    return None


def multiplied(t: Text, m: re.Match[str]) -> str:
    """ "If a source you control would deal damage to a player, it deals double that damage"."""
    by: list[str] = []
    if m[1] == "~":
        by = ["This"]
    elif m[1] == "a source you control":
        by = ["ControlledBy(You)"]
    elif n := re.fullmatch(r"an? (.+) source you control", m[1]):
        by = [t.kind(n[1], TYPES, False), "ControlledBy(You)"]
    elif m[1] != "a source":
        by = t.filters(m[1][2:])
    whom = {
        None: [], "a permanent or player": [], "a player": ["Player"], "an opponent": ["Opponent"],
        "an opponent or a permanent an opponent controls":
            ["OneOf([Opponent, ControlledBy(Opponents)])"],
        "enchanted player": ["Among(Host(This))"], "a creature": ["Type(Creature)"],
    }  # fmt: skip
    again = {None, "that player", "that permanent or player", "that player or permanent"}
    if m[3] not in whom or m[5] not in again or ("; " in str(by)):
        raise Refused(m[0])
    parts = []
    if by:
        parts.append(f"by: {listing(by)}")
    if whom[m[3]]:
        parts.append(f"to: {listing(whom[m[3]])}")
    if m[2]:
        parts.append(f"combat: {'false' if m[2].startswith('non') else 'true'}")
    k = 2 if m[4] == "double" else 3
    return (
        f"Replace(would: Damage({', '.join(parts)}), does: [Amount(Times({k}, TriggeringAmount))])"
    )


# ---- Keyword actions: how often, if, and for how many ----


@rule(r"([^.\"]*\bX\b[^.\"]*?), where X is ([^\"]+?)")
def where_x(t: Text, m: re.Match[str]) -> list[str]:
    return with_x(t, m[1], m[2])


def with_x(t: Text, text: str, value: str, sentences: bool = False) -> list[str]:
    """An X that the text itself defines. It is settled as this is done."""
    if t.has_x or re.search(r"\{X\}" if sentences else r"\{X\}|\. ", text + value):
        raise Refused("two kinds of X")
    before, used = len(t.targets), t.used_x
    t.has_x = True
    found = t.effects(text + ".")
    t.has_x, t.used_x = False, used
    n = t.value(value)
    about = [i for i, e in enumerate(found) if re.search(r"\bX\b", e)]
    asked_twice = len(about) > 1 or 'slot: "token"' in str(found[: about[0]] if about else "")
    t.targets[before:] = [re.sub(r"\bX\b", n, x) for x in t.targets[before:]]
    if not asked_twice:
        return [re.sub(r"\bX\b", n, e) for e in found]
    found = [re.sub(r"\bX\b", 'Stored("X")', e) for e in found]
    found.insert(about[0], f'Remember(slot: "X", value: {n})')
    return found


def times(effects: list[str], n: str) -> list[str]:
    """One time after the other, so that each can be what something triggers from."""
    if m := re.fullmatch(r"N\((\d+)\)", n):
        return effects * int(m[1])
    go_on = 'Compare(Stored("left"), Ge, N(1))'
    less = 'Remember(slot: "left", value: Sum([Stored("left"), N(-1)]))'
    return [
        f'Remember(slot: "left", value: {n})',
        f"If(cond: {go_on}, then: [Process(does: {listing([*effects, less])}, again: {go_on})])",
    ]


@rule(rf"([^.,\"]+?) (?:(twice)|({NUM}) times)")
def again_and_again(t: Text, m: re.Match[str]) -> list[str]:
    if not re.match(
        r"(?:(?:you )?(?:proliferate|investigate|populate|manifest dread|time travel|venture|scry|"
        r"surveil|incubate|bolster|amass)|(?:~|it) (?:explores|connives))\b",
        m[1],
    ):
        raise Refused(m[0])
    n = "N(2)" if m[2] else t.amount(m[3])
    if m[2] is None and n in ("N(2)", "N(1)"):
        raise Refused(m[0])
    return times(t.effects(m[1] + "."), n)


@rule(
    r"((?:you )?(?:creates?|draws?|mills?|puts?|scry|surveil|investigate)\b[^.\"]*?) for each ([^.\",]+)"
)
def for_each(t: Text, m: re.Match[str]) -> list[str]:
    found = t.effects(m[1] + ".")
    if len(found) != 1:
        raise Refused(m[0])
    each = t.each(m[2])
    if "Other" in each and t.targets:
        raise Refused("other than which")
    return [scaled(found[0], each)]


def scaled(effect: str, n: str) -> str:
    """The same as often as this: "create a token for each"."""
    at = {"Create": "token: ", "PutCounters": "on: "}.get(effect.partition("(")[0], ")")
    several = ("Create(", "PutCounters(", "Draw(", "Mill(", "Act(act: Scry")
    if not effect.startswith(several) and effect != "Act(act: Investigate)":
        raise Refused("for each")
    cut = effect.rindex(at) if at == ")" else effect.index(at)
    head, tail = effect[:cut], effect[cut:]
    if "count: " in head:
        head, k = re.subn(r"count: N\((\d+)\)", rf"count: Times(\1, {n})", head)
        if k != 1:
            raise Refused("for each")
        return head + tail
    return f"{head}, count: {n})" if at == ")" else f"{head}count: {n}, {tail}"


@rule(r"([^.\"]+?) (if|unless) ([^.,\"]+)")
def only_if(t: Text, m: re.Match[str]) -> list[str]:
    if " instead" in m[0] or re.search(r" (?:if|unless) ", m[1]):
        raise Refused(m[0])
    found = t.effects(m[1] + ".")
    whose = re.findall(r"\bthe creature (?:you|an opponent) (?:don't )?controls?\b", m[1], re.I)
    asked_about = m[3]
    if len(set(whose)) == 1:
        # "The creature you control gets +2/+1 if it's a Knight."
        asked_about = re.sub(r"^it(?='s| is| has)", whose[0].lower(), asked_about)
    cond = t.condition(asked_about)
    if m[2] == "unless":
        cond = f"Not({cond})"
    return [f"If(cond: {cond}, then: {listing(found)})"]


@rule(r"([^.\"]+(?:\. They can't be regenerated)?)\. If ([^.,\"]+), instead ([^.\"]+)")
def one_or_other(t: Text, m: re.Match[str]) -> list[str]:
    """Something else entirely, without targets, so that it doesn't matter when it is decided."""
    cond, targets = t.condition(m[2]), len(t.targets)
    found = f"If(cond: {cond}, {either(t, m[3], m[1])})"
    if len(t.targets) > targets or "Other" in found:
        raise Refused(m[0])
    return [found]


@rule(
    rf"~ deals ({NUM}) damage to (target [^.\"]+|any target)\. If ([^.,\"]+), (?:it|~) deals "
    rf"({NUM}) damage(?: to that \w+(?: or \w+)?)? instead"
)
@rule(
    rf"~ deals ({NUM}) damage to (target [^.\"]+|any target)\. If ([^.,\"]+), instead (?:it|~) "
    rf"deals ({NUM}) damage(?: to that \w+(?: or \w+)?)?"
)
def more_damage(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:it|its|that)\b", m[3]) or t.targets:
        raise Refused("what is it")
    to = recipient(t, m[2])
    cond = t.condition(m[3])
    more, less = (f"Damage(to: {to}, amount: {t.amount(n)})" for n in (m[4], m[1]))
    return [f"If(cond: {cond}, then: [{more}], or_else: [{less}])"]


@rule(r"if ([^.\"]+?), ([^.\"]+)\. Otherwise, ([^.\"]+)")
def if_otherwise(t: Text, m: re.Match[str]) -> list[str]:
    if " instead" in m[0] or re.search(r"\b(?:day|night)\b", m[1]):
        raise Refused(m[0])  # It may also be neither.
    cond = t.condition(m[1])
    return [f"If(cond: {cond}, {either(t, m[2], m[3])})"]


def either(t: Text, one: str, other: str) -> str:
    """Two things of which only one is done."""
    before = deepcopy(t)
    then = t.effects(one + ".")
    if len(t.targets) > len(before.targets) and re.search(r"\b(?:it|that|they)\b", other):
        raise Refused("which one was meant")
    t.gone, t.unclear, t.moved = before.gone, before.unclear, before.moved
    t.it, t.made, t.subject = before.it, before.made, before.subject
    or_else = t.effects(other + ".")
    t.unclear, t.gone, t.made = True, t.gone or any(f.startswith(LEAVES) for f in then), None
    return f"then: {listing(then)}, or_else: {listing(or_else)}"


@rule(r"you may ([^.]+)\. When you do, ([^.]+)")
@rule(r"you may ([^.]+)\. If you do, ([^.]+)")
@rule(r"you may ([^.]+)\. If you do, ([^.]+)\. Otherwise, ([^.]+)")
@rule(r"you may ([^.]+)\. If you don't, ()([^.]+)")
def may_pay(t: Text, m: re.Match[str]) -> list[str]:
    """What is paid for is a cost, so all of it or nothing."""
    if not re.match(
        r"(?:collect evidence|forage|blight|sacrifice|discard|pay|exert|mill|"
        r"exile .+ from your graveyard|remove .+ counters? from)\b",
        m[1],
    ):
        raise Refused("it may not be possible")
    cost = m[1].removeprefix("pay ") if re.fullmatch(rf"pay {MANA}", m[1]) else m[1]
    if "{X}" in cost or re.search(r"\bX\b", cost) or " and " in cost:
        raise Refused(cost)
    paid, zone = t.cost(cost[:1].upper() + cost[1:])
    if zone != "Battlefield":
        raise Refused(m[1])
    others = not re.match(r"(?:pay|collect|forage)", m[1]) and "~" not in m[1]
    if others and re.search(r"\b(?:it|its|that)\b", m[2]) and not re.match(r"blight", m[1]):
        raise Refused("what is it")
    t.moved = t.moved or "sacrifice ~" in m[1]
    parts = [f"cost: {listing(paid)}"]
    if "When you do" in m[0]:
        parts.append(f"then: [{reflexive(t, m[2])}]")
    elif m.lastindex == 3 and m[2]:
        parts.append(either(t, m[2], m[3]))
    elif m[2]:
        parts.append(f"then: {listing(t.effects(m[2] + '.'))}")
    else:
        parts.append(f"or_else: {listing(t.effects(m[3] + '.'))}")
    return [f"MayPay({', '.join(parts)})"]


def reflexive(t: Text, text: str) -> str:
    """ "When you do, ...": an ability with targets of its own. [CR 603.12]"""
    if t.targets and re.search(r"\b(?:it|its|that|those|they|them)\b", text):
        raise Refused("a target of the ability before")
    inner = Text(t.cards, it=t.it, that_player=t.that_player, moved=t.moved, unclear=t.unclear)
    return f"Reflexive(body: {inner.body(text[:1].lower() + text[1:] + '.')})"


@rule(rf"you may (draw {NUM} cards?)\. If you do, ([^.\"]+)")
def may_draw(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:it|its|that)\b", m[2]):
        raise Refused("what is it")
    return [f"May(then: {listing(t.effects(f'{m[1]}. {m[2]}.'))})"]


@rule(r"you may (collect evidence \d+|forage)")
def may_act(t: Text, m: re.Match[str]) -> list[str]:
    paid = action_cost(t, m[1][:1].upper() + m[1][1:])
    return [f"MayPay(cost: [{paid}])"]


@rule(r"you may have ([^.]+?) (fight|mill|discard|explore|connive|deal|gain|lose|draw)( [^.]+)?")
def may_have(t: Text, m: re.Match[str]) -> list[str]:
    if m[1] == "you" or "you may " in m[0][8:]:
        raise Refused(m[0])
    return [f"May(then: {listing(t.effects(f'{m[1]} {m[2]}s{m[3] or ""}.'))})"]


# ---- Keyword actions: fight, attach, double, exchange ----


@rule(r"choose (?:(two) )?(target [^.]+?)(?: and ((?:another )?target [^.]+?))?")
def choose_targets(t: Text, m: re.Match[str]) -> list[str]:
    t.target(f"{m[1]} {m[2]}" if m[1] else m[2])
    if m[3]:
        t.target(m[3])
    # They are chosen as this is put on the stack.
    return []


@rule(r"(.+?) fights? (.+)")
def fights(t: Text, m: re.Match[str]) -> list[str]:
    if m[2] == "each other":
        if m[1] not in ("those creatures", "they", "the chosen creatures"):
            raise Refused(m[0])
        objects = [i for i, player in enumerate(t.players) if not player]
        if len(objects) != 2 or t.gone or any("max" in t.targets[i] for i in objects):
            raise Refused("which creatures fight")
        return [f"Fight(Target({objects[0]}), Target({objects[1]}))"]
    a = t.thing(m[1])
    b = t.thing(m[2])
    if "All(" in a + b or re.search(r"max: (?!N\(1\))", " ".join(t.targets)):
        raise Refused("one creature with another")
    return [f"Fight({a}, {b})"]


@rule(r"attach (~|it|(?:up to one )?(?:other )?target (?:Equipment|Aura).*?) to (.+)")
def attach_to(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    if m[1] == "it" and what != "This":
        raise Refused("what is attached")
    to = t.thing(m[2])
    if "All(" in to or to == what:
        raise Refused(m[2])
    w = "" if what == "This" else f"what: {what}, "
    return [f"Attach({w}to: {to})"]


@rule(r"(double|triple) (.+?)'s power( and toughness)? until end of turn")
@rule(r"(double|triple) the power( and toughness)? of (.+?) until end of turn")
@rule(r"until end of turn, (double|triple) (.+?)'s power( and toughness)?")
@rule(r"(double|triple) (its) power( and toughness)? until end of turn")
def double_power(t: Text, m: re.Match[str]) -> list[str]:
    whom, both = (m[3], m[2]) if "the power" in m[0] else (m[2], m[3])
    what = t.thing("it" if whom == "its" else whom)
    n = 2 if m[1] == "double" else 3
    tough = f", toughness: {n}" if both else ""
    return [f"Lasting(what: {what}, does: [Multiply(power: {n}{tough})])"]


@rule(rf"double the number of (?:({COUNTERS}) counters|each kind of counter) on (.+)")
def double_counters(t: Text, m: re.Match[str]) -> list[str]:
    kind = f', kind: "{m[1]}"' if m[1] else ""
    return [f"DoubleCounters(on: {t.thing(m[2])}{kind})"]


@rule(r"double (your|target player's|target opponent's) life total")
def double_life(t: Text, m: re.Match[str]) -> list[str]:
    who = "You" if m[1] == "your" else t.player(m[1].removesuffix("'s"))
    return [f"SetLife(who: {who}, to: Times(2, Life({who})))"]


@rule(r"exchange control of (~|target .+?) and ((?:another )?target .+)")
@rule(r"exchange control of (two target .+)")
def exchange_control(t: Text, m: re.Match[str]) -> list[str]:
    if m.lastindex == 1:
        return [f"ExchangeControl(what: {t.target(m[1])})"]
    a = t.thing(m[1])
    return [f"ExchangeControl(what: Each([{a}, {t.target(m[2])}]))"]


@rule(r"exchange life totals with (target (?:player|opponent))")
@rule(r"two target players exchange life totals")
def exchange_life(t: Text, m: re.Match[str]) -> list[str]:
    if m[0].startswith("two"):
        t.targets.append("(what: [Player], min: N(2), max: N(2))")
        t.players.append(True)
        return [f"ExchangeLife(Target({len(t.targets) - 1}))"]
    return [f"ExchangeLife(Each([You, {t.player(m[1])}]))"]


@rule(r"you may have (two target players exchange life totals)")
def may_exchange_life(t: Text, m: re.Match[str]) -> list[str]:
    return [f"May(then: {listing(t.clause(m[1]))})"]


@rule(r"exchange (your|target opponent's|target player's) life total with ~'s (power|toughness)")
def exchange_number(t: Text, m: re.Match[str]) -> list[str]:
    who = "You" if m[1] == "your" else t.player(m[1].removesuffix("'s"))
    return [f"ExchangeNumbers(Life({who}), {m[2].title()}(This))"]


# ---- Keyword actions: with the library ----


@rule(rf"({PLAYER}) (scries|surveils) ({NUM})")
def others_scry(t: Text, m: re.Match[str]) -> list[str]:
    act = {"scries": "Scry", "surveils": "Surveil"}[m[2]]
    return [f"Act(act: {act}, who: {t.player(m[1])}, count: {t.amount(m[3])})"]


@rule(r"fateseal (\d+)")
def fateseal(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Act(act: Fateseal, what: Opponents, count: N({m[1]}))"]


@rule(rf"({PLAYER}) mills half (?:your|their) library, rounded (up|down)")
def mill_half(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    if who in ("Players", "Opponents"):
        raise Refused("half of each library")
    up = ", up: true" if m[2] == "up" else ""
    return [f"Mill(who: {who}, count: Half(of: CardsIn(Library, {who}){up}))"]


@rule(rf"({PLAYER}) mills cards equal to (.+)")
def mill_equal(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Mill(who: {t.player(m[1])}, count: {t.value(m[2])})"]


@rule(
    rf"mill ({NUM}) cards?(?:\.|, then) (?:then )?(you may )?(?:put|return) (an? [^.]+? card) from "
    r"among (?:them|the milled cards|those cards|the cards milled this way) (?:in)?to your hand"
)
def mill_and_take(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    f = listing(['Among(Slot("milled"))', "In(Graveyard)", *kinds_of_card(t, m[3])])
    least = "min: N(0), " if m[2] else ""
    return [
        f'Mill(who: You{count(m[1])}, slot: "milled")',
        f'Choose(from: {f}, {least}slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Hand)',
    ]


@rule(r"shuffle your library")
def shuffle(t: Text, m: re.Match[str]) -> list[str]:
    return ["Shuffle()"]


@rule(
    rf"(?:({PLAYER}) )?shuffles? (?:your|their) (hand and graveyard|graveyard and hand|graveyard|hand) into (?:your|their) library"
)
@rule(
    rf"(?:({PLAYER}) )?shuffles? the cards from (?:your|their) (hand) into (?:your|their) library"
)
def shuffle_in(t: Text, m: re.Match[str]) -> list[str]:
    who = subject(t, m)
    zones = [z.title() for z in m[2].split(" and ")]
    where = f"In({zones[0]})" if len(zones) == 1 else f"OneOf([In({zones[0]}), In({zones[1]})])"
    owned = "" if who == "Players" else f", OwnedBy({who})"
    return [f"Move(what: All([{where}{owned}]), to: Library)", f"Shuffle(who: {who})"]


@rule(
    r"shuffle (~|it|enchanted creature|target .+?|up to .+?|any number of target .+?) into (its owner's|their owner's|your) library"
)
@rule(r"(~|target .+?|enchanted creature)'s owner shuffles it into (their) library")
@rule(r"choose (target .+?)\. Its owner shuffles it into (their) library")
@rule(r"the owner of (target .+?) shuffles it into (their) library")
def shuffle_away(t: Text, m: re.Match[str]) -> list[str]:
    if m[2] == "your" and "your graveyard" not in m[1]:
        raise Refused(m[0])
    if "graveyard" in m[1] and m[2] != "your":
        raise Refused(m[0])
    what = t.moving(m[1])
    many = re.search(r"max: (?!N\(1\))", t.targets[-1]) if t.targets else None
    if many and m[2] != "your":
        raise Refused("whose libraries")
    who = "You" if m[2] == "your" else f"Owner({what})"
    # Whoever owned it shuffles even if it was a token.
    return [f"Move(what: {what}, to: Library)", f"Shuffle(who: {who})"]


@rule(
    r"(target player) shuffles ((?:up to \w+|any number of) target cards?) from their graveyard into their library"
)
def shuffle_theirs(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    limits = re.sub(r"target cards?", "target cards from that player's graveyard", m[2])
    return [f"Move(what: {t.target(limits)}, to: Library)", f"Shuffle(who: {who})"]


def kinds_of_card(t: Text, text: str) -> list[str]:
    """What is looked for: "a basic land card or a Gate card"."""
    text = re.sub(r"^an? ", "", text)
    parts = re.split(r"(?<=card) or (?:an? )?|(?<=cards) (?:and/)?or |(?<=cards) and/or ", text)
    if len(parts) == 1:
        return t.filters(text, "card")
    if any(not re.search(r"\bcards?\b", p) for p in parts):
        raise Refused(text)
    return [one_of([all_of(t.filters(p, "card")) for p in parts])]


def looked_for(t: Text, text: str) -> str:
    """The same with how many, as arguments of `Search`."""
    m = re.fullmatch(rf"(an?|up to {NUM}|{NUM}|any number of) (.+)", text)
    if not m:
        raise Refused(f"search for {text!r}")
    what = kinds_of_card(t, m[2])
    most = ""
    if m[1] == "any number of":
        most = "max: N(999)"
    elif m[1] not in ("a", "an"):
        n = m[1].removeprefix("up to ")
        t.amount(n)
        most = count(n, "max")[2:]
    if not what and m[1].startswith(("up", "any")):
        raise Refused("they would have to be found")
    return ", ".join(x for x in (f"what: {listing(what)}" if what else "", most) if x)


SEARCH = (
    rf"(?:({PLAYER}) )?(may )?search(?:es)? (?:your|their) library for ([^.]+?)"
    rf"(?:,?(?: and)? (reveal)s? {THEY})?"
)
SHUFFLED = r"(?:,|,? and)?(?: then)? shuffles?"
INTO = (
    r"(onto the battlefield( tapped)?(?: under their control)?|into (?:your|their) hand|"
    r"into (?:your|their) graveyard)"
)


@rule(rf"{SEARCH},?(?: and| then)? puts? {THEY} {INTO}{SHUFFLED}")
def search_for(t: Text, m: re.Match[str]) -> list[str]:
    who = subject(t, m)
    if who == "You" and m[2]:
        raise Refused("see may")
    what, slot = looked_for(t, m[3]), t.new_slot()
    if who in ("Opponents", "Players") and not m[2]:
        raise Refused("one after the other")
    parts = ([f"who: {who}"] if who != "You" else []) + ([what] if what else [])
    if m[2]:
        parts.append('optional: "searched"')
    if m[4]:
        parts.append("reveal: true")
    to = "Battlefield" if "battlefield" in m[5] else "Hand" if "hand" in m[5] else "Graveyard"
    extra = ", tapped: true" if m[6] else ""
    if to == "Battlefield" and who != "You":
        extra += ", under: Owner"
    shuffler = 'who: Slot("searched")' if m[2] else "" if who == "You" else f"who: {who}"
    return [
        f"Search({', '.join([*parts, f'slot: {chr(34)}{slot}{chr(34)}'])})",
        f'Move(what: Slot("{slot}"), to: {to}{extra})',
        f"Shuffle({shuffler})",
    ]


@rule(rf"{SEARCH}(?:,| and)? then shuffles? and puts? {THEY} on top(?: of (?:your|their) library)?")
def search_top(t: Text, m: re.Match[str]) -> list[str]:
    who = subject(t, m)
    if m[2] or who in ("Opponents", "Players"):
        raise Refused("see may")
    what, slot = looked_for(t, m[3]), t.new_slot()
    if "max" in what:
        raise Refused("in which order")
    parts = ([f"who: {who}"] if who != "You" else []) + ([what] if what else [])
    if m[4]:
        parts.append("reveal: true")
    w = "" if who == "You" else f"who: {who}, "
    return [
        f"Search({', '.join([*parts, f'slot: {chr(34)}{slot}{chr(34)}'])})",
        f'Shuffle({w}except: Slot("{slot}"))',
    ]


@rule(
    r"(you may )?search your library and/or graveyard for (.+?), (reveal) it,?(?: and| then)? put it "
    r"into your hand\. If you search your library this way, shuffle"
)
def search_both(t: Text, m: re.Match[str]) -> list[str]:
    what, slot = looked_for(t, m[2]), t.new_slot()
    if not what:
        raise Refused(m[2])
    move = f'Move(what: Slot("{slot}"), to: Hand)'
    both, one = (
        f'Search(zones: [{z}], {what}, reveal: true, slot: "{slot}")'
        for z in ("Library, Graveyard", "Graveyard")
    )
    only = listing([one, move])
    if m[1]:
        only = f"[May(then: {only})]"
    # They needn't look into both, and shuffle only if they have looked into the library.
    return [f"May(then: {listing([both, move, 'Shuffle()'])}, or_else: {only})"]


@rule(
    r"(search your library for up to X [^.]+?), where X is ([^.]+?)[.,] ([Rr]eveal those cards, )?([Pp]ut those cards [^.]+)"
)
def search_x(t: Text, m: re.Match[str]) -> list[str]:
    shown = "reveal those cards, " if m[3] else ""
    return with_x(t, f"{m[1]}, {shown}{m[4][:1].lower() + m[4][1:]}", m[2])


@rule(
    r"search (its controller)'s graveyard, hand, and library for (all|any number of) cards with the "
    r"same name as that (\w+) and exile them\. Then that player shuffles"
)
def extract(t: Text, m: re.Match[str]) -> list[str]:
    objects = [i for i, player in enumerate(t.players) if not player]
    if len(objects) != 1 or m[1] != "its controller" or "max" in t.targets[objects[0]]:
        raise Refused(m[0])
    if not re.search(rf"\b{m[3]}\b", t.said.get(objects[0], "")):
        raise Refused("the same name as what")
    one = f"Target({objects[0]})"
    return [
        f"Search(of: Controller({one}), zones: [Graveyard, Hand, Library], what: [NameOf({one})], "
        'max: N(999), slot: "them")',
        'Move(what: Slot("them"), to: Exile)',
        f"Shuffle(who: Controller({one}))",
    ]


#: Where one card can go.
INTO_ANY = (
    r"(onto the battlefield( tapped)?(?: under your control)?|into (?:your|their) hand|"
    r"into (?:your|their) graveyard|on the bottom of (?:your|their) library)"
)
REST = r"(on the bottom of your library in (?:any|a random) order|into your graveyard)"


def rest_to(text: str) -> str:
    if "graveyard" in text:
        return "Graveyard"
    return "Library, bottom: true" + (", random: true" if "random" in text else "")


@rule(
    rf"(reveal|look at) the top ({NUM}) cards of your library(?:\.|,) (?:then )?[Pp]ut all (.+? cards?)"
    rf"(?: revealed this way| from among them)? (into your hand|onto the battlefield(?: tapped)?) and "
    rf"(?:put )?the rest {REST}"
)
def take_all(t: Text, m: re.Match[str]) -> list[str]:
    if m[1] != "reveal":
        raise Refused(m[0])
    to = "Hand" if "hand" in m[4] else "Battlefield"
    if "tapped" in m[4]:
        to += ", tapped: true"
    return [
        f'Note(what: Top(count: {t.amount(m[2])}), slot: "top")',
        'Reveal(what: Slot("top"))',
        f'Move(what: Those(Slot("top"), {listing(kinds_of_card(t, m[3]))}), to: {to})',
        f'Move(what: Those(Slot("top"), [In(Library)]), to: {rest_to(m[5])})',
    ]


@rule(
    rf"reveal cards from the top of your library until you reveal (an? .+? card)\. Put (?:that|the revealed) "
    rf"card (into your hand|onto the battlefield( tapped)?)(?:,? then put| and(?: put)?) "
    rf"(?:the rest|all other cards revealed this way) {REST}"
)
def reveal_until(t: Text, m: re.Match[str]) -> list[str]:
    f = listing(kinds_of_card(t, m[1]))
    to = "Hand" if "hand" in m[2] else "Battlefield"
    if m[3]:
        to += ", tapped: true"
    return [
        f'Note(what: TopUntil(what: {f}), slot: "all")',
        'Reveal(what: Slot("all"))',
        f'Move(what: Those(Slot("all"), {f}), to: {to})',
        f'Move(what: Those(Slot("all"), [In(Library)]), to: {rest_to(m[4])})',
    ]


@rule(
    r"reveal the top card of your library\. If it's an? ([^.]+? card), (you may )?put (?:it|that card) "
    r"(into your hand|onto the battlefield( tapped)?)"
    r"(?:\. Otherwise, (you may )?put (?:it|that card) (into your hand|into your graveyard|on the bottom of your library))?"
)
def reveal_top(t: Text, m: re.Match[str]) -> list[str]:
    f = listing(kinds_of_card(t, m[1]))
    to = "Hand" if "hand" in m[3] else "Battlefield"
    if m[4]:
        to += ", tapped: true"
    then = f'Move(what: Slot("top"), to: {to})'
    if m[2]:
        then = f"May(then: [{then}])"
    other = ""
    if m[6]:
        there = "Hand" if "hand" in m[6] else rest_to(m[6])
        move = f'Move(what: Slot("top"), to: {there})'
        other = f", or_else: [{f'May(then: [{move}])' if m[5] else move}]"
    return [
        'Note(what: Top(), slot: "top")',
        'Reveal(what: Slot("top"))',
        f'If(cond: Is(Slot("top"), {f}), then: [{then}]{other})',
    ]


@rule(rf"(?:({PLAYER}) )?reveals? the top card of (?:your|their) library")
def show_top(t: Text, m: re.Match[str]) -> list[str]:
    who = subject(t, m)
    if who in ("Players", "Opponents"):
        raise Refused("several cards")
    of = "" if who == "You" else f"of: {who}"
    return [f'Note(what: Top({of}), slot: "top")', REVEALED]


@rule(
    rf"(?:(you|that player) )?(may )?(puts?|exiles?) (it|that card|the revealed card) ?{INTO_ANY}?"
)
def move_shown(t: Text, m: re.Match[str]) -> list[str]:
    if not (t.shown if m[4] == "it" else t.top) or m[3].startswith("put") != bool(m[5]):
        raise Refused("which card")
    to = "Exile"
    if m[5]:
        to = "Battlefield" if "battlefield" in m[5] else "Hand" if "hand" in m[5] else rest_to(m[5])
    if m[1] == "that player" or m[3].endswith("s"):
        if to == "Battlefield":
            raise Refused("under whose control")
        who = asked(t, "that player") if m[1] else subject(t, m)
    else:
        who = "You"
    tapped = ", tapped: true" if m[6] else ""
    move = f'Move(what: Slot("top"), to: {to}{tapped})'
    w = "" if who == "You" else f"who: {who}, "
    return [f"May({w}then: [{move}])" if m[2] else move]


@rule(
    r"look at the top card of (target (?:player|opponent))'s library(\. You may put that card into their graveyard)?"
)
def look_at_top(t: Text, m: re.Match[str]) -> list[str]:
    note = [
        f'Note(what: Top(of: {t.player(m[1])}), slot: "top")',
        'Reveal(what: Slot("top"), to: You)',
    ]
    return [*note, 'May(then: [Move(what: Slot("top"), to: Graveyard)])'] if m[2] else note


@rule(
    r"((?:look at|reveal) the top X cards of your library), where X is ([^.\"]+?)"
    r"(, then put them back in any order|\. [^\"]+)"
)
def top_x(t: Text, m: re.Match[str]) -> list[str]:
    return with_x(t, m[1] + m[3], m[2], sentences=True)


@rule(
    rf"look at the top ({NUM}) cards of your library(?:\. Put|, put) ({NUM}) of (?:them|those cards) into "
    rf"your hand(?: and|,) (?:put )?the (?:rest|other) {REST}"
)
def dig_several(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[2])
    if "X" in n:
        raise Refused(m[2])
    return [
        f'Note(what: Top(count: {t.amount(m[1])}), slot: "top")',
        'Reveal(what: Slot("top"), to: You)',
        f'Choose(from: [In(Library), Among(Slot("top"))]{count(m[2], "min")}{count(m[2], "max")}, '
        'slot: "it")',
        'Move(what: Slot("it"), to: Hand)',
        f'Move(what: Those(Slot("top"), [In(Library)]), to: {rest_to(m[3])})',
    ]


@rule(
    rf"(?:look at the top ({NUM}) cards of your library\. You may reveal (an?|any number of|up to {NUM}) "
    r"([^.]+?) from among them and put (?:the revealed cards|that card|them|it) into your hand\. "
    rf"Put the rest(?: of the cards)? {REST})"
)
def dig_shown(t: Text, m: re.Match[str]) -> list[str]:
    each = re.split(r" and/or an? ", m[3]) if m[2] in ("a", "an") else [m[3]]
    if any(not re.search(r"\bcards?\b", k) for k in each):
        raise Refused(m[3])
    n = {"a": "", "an": "", "any number of": ", max: N(999)"}.get(m[2])
    if n is None:
        n = f", max: {t.amount(m[2].removeprefix('up to '))}"
    out = [
        f'Note(what: Top(count: {t.amount(m[1])}), slot: "top")',
        'Reveal(what: Slot("top"), to: You)',
    ]
    chosen: list[str] = []
    for i, k in enumerate(each):
        slot = "it" if i == 0 else f"it {i + 1}"
        f = ["In(Library)", 'Among(Slot("top"))', *kinds_of_card(t, k)]
        f += [f"Not(Among({c}))" for c in chosen]
        out.append(f'Choose(from: {listing(f)}, min: N(0){n}, slot: "{slot}")')
        chosen.append(f'Slot("{slot}")')
    what = chosen[0] if len(chosen) == 1 else f"Each({listing(chosen)})"
    return [
        *out,
        f"Reveal(what: {what})",
        f"Move(what: {what}, to: Hand)",
        f'Move(what: Those(Slot("top"), [In(Library)]), to: {rest_to(m[4])})',
    ]


@rule(
    rf"reveal the top ({NUM}) cards of your library( and separate them into two piles)?\. An opponent "
    r"(separates those cards into two piles|chooses one of those piles)\. Put (?:one|that) pile into "
    r"your hand and the other into your graveyard"
)
def piles(t: Text, m: re.Match[str]) -> list[str]:
    if bool(m[2]) == m[3].startswith("separates"):
        raise Refused(m[0])
    who = 'chooser: Slot("opponent")' if m[2] else 'by: Slot("opponent")'
    return [
        f'Note(what: Top(count: {t.amount(m[1])}), slot: "top")',
        'Reveal(what: Slot("top"))',
        'Choose(from: [Opponent], slot: "opponent")',
        f'Piles(what: Slot("top"), {who}, slot: "one", other: "two")',
        'Move(what: Slot("one"), to: Hand)',
        'Move(what: Slot("two"), to: Graveyard)',
    ]


@rule(r"(target (?:player|opponent)|that player) reveals a card at random from their hand")
def show_one(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    return [f'Choose(from: [In(Hand), OwnedBy({who})], random: true, slot: "top")', REVEALED]


@rule(
    rf"look at the top ({NUM}) cards of your library\. Put one of (?:them|those cards) into your hand"
    r"(?: and|,) the (?:rest|other) (on the bottom of your library)"
)
def dig_two(t: Text, m: re.Match[str]) -> list[str]:
    # Only one card needs no order.
    if number(m[1]) != "N(2)":
        raise Refused("in which order")
    return t.clause(m[0] + " in any order")


@rule(
    rf"(reveal|look at) the top ({NUM}) cards of your library\. (You may put|Put) (an?|any number of|up to {NUM}) "
    r"([^.]+?) from among them (into your hand|onto the battlefield( tapped)?)"
    rf"(?:(?: and|\. (?:Then )?[Pp]ut) the rest(?: of the cards)?(?: revealed this way)? {REST})"
)
def dig_some(t: Text, m: re.Match[str]) -> list[str]:
    kinds = m[5]
    # "A creature card and/or a land card" is one of each.
    each = re.split(r" and/or an? | and an? ", kinds) if m[4] in ("a", "an") else [kinds]
    if any(not re.search(r"\bcards?\b", k) for k in each):
        raise Refused(kinds)
    must = m[3] == "Put" and m[4] in ("a", "an") and m[1] == "reveal"
    if m[1] == "look at" and ("hand" in m[6] or m[3] == "Put" and m[4] in ("a", "an")):
        raise Refused("it would have to be revealed, or there may be none")
    n = {"a": "", "an": "", "any number of": ", max: N(999)"}.get(m[4])
    if n is None:
        n = f", max: {t.amount(m[4].removeprefix('up to '))}"
    out = [
        f'Note(what: Top(count: {t.amount(m[2])}), slot: "top")',
        f'Reveal(what: Slot("top"){"" if m[1] == "reveal" else ", to: You"})',
    ]
    chosen: list[str] = []
    for i, k in enumerate(each):
        slot = "it" if i == 0 else f"it {i + 1}"
        taken = [f"Not(Among({c}))" for c in chosen]
        f = listing(["In(Library)", 'Among(Slot("top"))', *kinds_of_card(t, k), *taken])
        least = "" if must else ", min: N(0)"
        out.append(f'Choose(from: {f}{least}{n}, slot: "{slot}")')
        chosen.append(f'Slot("{slot}")')
    what = chosen[0] if len(chosen) == 1 else f"Each({listing(chosen)})"
    to = "Hand" if "hand" in m[6] else "Battlefield" + (", tapped: true" if m[7] else "")
    out.append(f"Move(what: {what}, to: {to})")
    out.append(f'Move(what: Those(Slot("top"), [In(Library)]), to: {rest_to(m[8])})')
    return out


@rule(
    r"(discard .+?|sacrifice (?:~|it)|exile (?:~|it)) unless you (discard .+?|sacrifice .+?|exile .+? from your graveyard|pay .+?|return .+? to its owner's hand)"
)
def unless_you(t: Text, m: re.Match[str]) -> list[str]:
    """What isn't possible isn't done, and then the rest happens. [CR 118.12a]"""
    pay = m[2].removeprefix("pay ") if re.fullmatch(rf"pay {MANA}", m[2]) else m[2]
    if re.search(r"\bX\b|\bto you\b| and ", pay):
        raise Refused(m[2])
    paid, zone = t.cost(pay[:1].upper() + pay[1:])
    if zone != "Battlefield":
        raise Refused(m[2])
    return [f"MayPay(cost: {listing(paid)}, or_else: {listing(t.effects(m[1] + '.'))})"]


@rule(
    rf"({PLAYER}) (loses|discards|sacrifices) ([^.]+?) unless they "
    r"(discard (?:an? |\w+ )[^.]*?cards?|sacrifice an? [^.]+?|pay \d+ life|pay \{\d+\})"
)
def unless_they(t: Text, m: re.Match[str]) -> list[str]:
    who = asked(t, m[1])
    if who in ("Players", "Opponents") or " or " in m[4]:
        raise Refused("one after the other")
    text = re.sub(r" of their choice", "", m[4]).removeprefix("pay ")
    text = f"Pay {text}" if "life" in text else text[:1].upper() + text[1:]
    paid, _ = t.cost(text)
    then = t.effects(f"{m[1]} {m[2]} {m[3]}.")
    if m[1].startswith("target"):
        # It is one target, though it was read twice.
        if len(t.targets) != 2 or t.targets[0] != t.targets[1]:
            raise Refused(m[0])
        del t.targets[1], t.players[1]
        t.said.pop(1, None)
        then = [e.replace("Target(1)", "Target(0)") for e in then]
    return [f"MayPay(who: {who}, cost: {listing(paid)}, or_else: {listing(then)})"]


@rule(
    r"discard (?:all the cards in your hand|your hand)(?:, then|\. Then|, and| and) draw that many cards( plus one)?"
)
def new_hand(t: Text, m: re.Match[str]) -> list[str]:
    n = 'Sum([Stored("hand"), N(1)])' if m[1] else 'Stored("hand")'
    return [
        'Remember(slot: "hand", value: HandSize(You))',
        "Discard(who: You, count: HandSize(You))",
        f"Draw(who: You, count: {n})",
    ]


@rule(r"discard any number of cards, then draw that many cards( plus one)?")
def new_cards(t: Text, m: re.Match[str]) -> list[str]:
    n = 'Sum([Stored("n"), N(1)])' if m[1] else 'Stored("n")'
    return [
        'ChooseNumber(max: HandSize(You), slot: "n")',
        'Discard(who: You, count: Stored("n"))',
        f"Draw(who: You, count: {n})",
    ]


@rule(r"(target (?:player|opponent)|that player) reveals their hand")
def show_hand(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Reveal(what: All([In(Hand), OwnedBy({t.player(m[1])})]))"]


@rule(r"look at (target (?:player|opponent)|that player)'s hand")
def look_at_hand(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Reveal(what: All([In(Hand), OwnedBy({t.player(m[1])})]), to: You)"]


@rule(
    r"((?:target (?:player|opponent)|that player) reveals their hand|look at (?:target (?:player|opponent)|that player)'s hand)"
    r"(?:\.|, then|,| and) (?:[Yy]ou )?(may )?choose (an? [^.]+? card) from it( with mana value [^.]+?)?"
    r"(?:\.|, then|,| and) ([Tt]hat player discards that card|[Tt]hey discard that card|"
    r"[Ee]xile that card( until ~ leaves the battlefield)?)"
)
def pick_from_hand(t: Text, m: re.Match[str]) -> list[str]:
    first = t.clause(m[1])
    whose = re.search(r"OwnedBy\((.+?)\)\]\)", first[0])
    if not whose:
        raise Refused(m[1])
    who, slot = whose[1], t.new_slot()
    f = ["In(Hand)", f"OwnedBy({who})", *kinds_of_card(t, m[3] + (m[4] or ""))]
    least = "min: N(0), " if m[2] else ""
    that = f'Slot("{slot}")'
    if m[6]:
        then = f"ExileUntilLeaves(what: {that})"
    elif "xile" in m[5]:
        then = f"Move(what: {that}, to: Exile)"
    else:
        then = f"Discard(who: {who}, these: {that})"
    return [*first, f'Choose(from: {listing(f)}, {least}slot: "{slot}")', then]


# ---- Keyword actions: creating ----


def written(t: Text, text: str) -> list[str]:
    """The abilities in 'flying and "This token can't block."', of a token."""
    out: list[str] = []
    for quote, plain in re.findall(r'"([^"]+)"|([^"]+)', text):
        if quote:
            if "~" in quote:
                raise Refused("which of the two is this")
            q = re.sub(r"\b([Tt])his (?:token|creature)\b", "~", quote).rstrip(",")
            holes, t.cards.holes = t.cards.holes, None
            try:
                out += t.cards.abilities(q if q.endswith((".", ")")) else q + ".", False, False)
            finally:
                t.cards.holes = holes
            continue
        plain = re.sub(r"^,? ?and |,? and ?$", "", plain.strip(" ,")).strip(" ,")
        for k in words(plain) if plain and plain != "and" else []:
            out += t.cards.keyword(k)
    if not out:
        raise Refused(text)
    return out


@rule(
    rf"(?:({PLAYER}) )?creates? ({NUM}|a number of) ([^\"]+?) tokens?"
    r"(?: named ([A-Z][\w' -]*?))?(?: with ((?:\"[^\"]+\"|[^\".])+?))?( that's tapped and attacking)?"
    r"(?: equal to ([^\"]+))?"
)
def described_token(t: Text, m: re.Match[str]) -> list[str]:
    if (m[2] == "a number of") != bool(m[7]):
        raise Refused(m[0])
    head = re.fullmatch(
        r"(tapped )?(and attacking )?(?:(\d+|X)/(\d+|X) )?(legendary )?([a-z, ]*?)"
        r"((?:[A-Z][\w'-]+ )*)((?:(?:artifact|enchantment|creature|land)(?: |$))+)",
        m[3] + " ",
    )
    if not head:
        raise Refused(f"token {m[3]!r}")
    types = head[8].split()
    colors = [w for w in re.split(r",? and |, | ", head[6].strip()) if w]
    if any(c not in COLORS and c != "colorless" for c in colors) or len(set(types)) < len(types):
        raise Refused(f"colors {head[6]!r}")
    if not colors and types != ["land"]:
        raise Refused("of which color")
    # Only creatures and Vehicles have power.
    if bool(head[3]) != ("creature" in types or "Vehicle " in head[7]):
        raise Refused(f"token {m[3]!r}")
    parts = [f'name: "{m[4]}"'] if m[4] else []
    if colors != ["colorless"] and colors:
        parts.append(f"colors: {listing(COLORS[c] for c in colors)}")
    if head[5]:
        parts.append("supertypes: [Legendary]")
    parts.append(f"types: {listing(x.title() for x in types)}")
    if head[7]:
        kinds = [t.subtype(w) for w in subtypes(t, head[7].strip())]
        parts.append(f"subtypes: {listing(k[8:-1] for k in kinds)}")
    if head[3]:
        parts.append(f"power: {t.amount(head[3])}, toughness: {t.amount(head[4])}")
    if m[5]:
        parts.append(f"abilities: {listing(written(t, m[5]))}")
    who = subject(t, m)
    n = t.value(m[7]) if m[7] else t.amount(m[2])
    return [
        create(who, n, f"New({', '.join(parts)})", bool(head[1] or m[6]), bool(head[2] or m[6]))
    ]


def create(who: str, n: str, token: str, tapped: bool = False, attacking: bool = False) -> str:
    parts = [] if who == "You" else [f"who: {who}"]
    if n != "N(1)":
        parts.append(f"count: {n}")
    parts.append(f"token: {token}")
    if tapped:
        parts.append("tapped: true")
    if attacking:
        parts.append("combat: Attacking()")
    return f"Create({', '.join(parts)})"


@rule(
    r"((?:.+ )?creates? .+? tokens?(?: [^.\"]*)?)\. (?:It|They) (?:has|have) ([^.\"]*\".+\"|[a-z ,]+)"
)
def token_with(t: Text, m: re.Match[str]) -> list[str]:
    """ "Create a 1/1 creature token. It has "Sacrifice this token: Add {C}."" is all one token."""
    found = t.effects(m[1] + ".")
    one = re.fullmatch(
        r"(Create\(.*token: New\(.*?toughness: [^,()]+(?:\(\d+\))?)(, abilities: \[.*\])?(\).*\))",
        found[-1],
    )
    if not one or one[2] or sum("Create(" in e for e in found) != 1:
        raise Refused(m[0])
    return [*found[:-1], f"{one[1]}, abilities: {listing(written(t, m[2]))}{one[3]}"]


@rule(
    rf"(?:({PLAYER}) )?creates? ({NUM}) (tapped )?(and attacking )?tokens? that(?:'s a copy| are copies) of "
    r"([^.\"]+?)(?:, except (.+))?"
)
def copy_token(t: Text, m: re.Match[str]) -> list[str]:
    who, n = subject(t, m), t.amount(m[2])
    if t.moved and m[5] in ("~", "it"):
        raise Refused("it has left")
    what = t.thing(m[5])
    if "All(" in what or "max" in str(t.targets):
        raise Refused(m[5])
    more = f", except: [Is({listing(exceptions(t, m[6]))})]" if m[6] else ""
    return [create(who, n, f"CopyOf(of: {what}{more})", bool(m[3]), bool(m[4]))]


def exceptions(t: Text, text: str) -> list[str]:
    """What comes after "except"."""
    out: list[str] = []
    it = r"(?:it|the token|they)"
    for p in re.split(
        rf",? and (?={it}(?:'s| is| has| have| are)\b)|, (?={it}(?:'s| is| has| have| are)\b)", text
    ):
        if re.fullmatch(rf"{it}(?:'s not| isn't| aren't) legendary", p):
            out.append("Supertypes(lose: [Legendary])")
        elif m := re.fullmatch(rf"{it} ha(?:s|ve) (.+)", p):
            out.append(f"Gain({listing(written(t, m[1]))})")
        elif (m := re.fullmatch(rf"{it}'s an? ([a-z]+) in addition to its other types", p)) and (
            m[1] in TYPES
        ):
            out.append(f"CardTypes(types: [{m[1].title()}], keep: true)")
        elif (m := re.fullmatch(rf"{it}'s an? ([A-Z]\w+) in addition to its other types", p)) and (
            kind := t.subtype(m[1])
        ):
            out.append(f"Subtypes(types: [{kind[8:-1]}], keep: true)")
        elif m := re.fullmatch(rf"{it}'s (\d+)/(\d+)", p):
            out.append(f"Base(power: N({m[1]}), toughness: N({m[2]}))")
        else:
            raise Refused(f"except {p!r}")
    return out


@rule(rf"(?:({PLAYER}) )?creates? an? (tapped )?(\w+(?: \w+)?) Role token attached to (.+)")
def role(t: Text, m: re.Match[str]) -> list[str]:
    name = m[3].replace(" ", "")
    if name not in ("Cursed", "Monster", "Royal", "Sorcerer", "Virtuous", "Wicked", "YoungHero"):
        raise Refused(f"role {m[3]!r}")
    if subject(t, m) != "You" or m[2]:
        raise Refused(m[0])
    to = t.thing(m[4])
    if "All(" in to:
        raise Refused(m[4])
    return [f"Create(token: Named({name}Role), attached: {to})"]


AFTER = {"the beginning of the next end step": "End", "end of combat": "EndCombat"}


@rule(
    rf"(exile|sacrifice) (it|that token|the token|them|those tokens|the tokens|~) at ({'|'.join(AFTER)})"
)
@rule(
    rf"at ({'|'.join(AFTER)}), (exile|sacrifice) (it|that token|the token|them|those tokens|the tokens|~)"
)
def later(t: Text, m: re.Match[str]) -> list[str]:
    do, what, when = (m[2], m[3], m[1]) if m[0].startswith("at ") else (m[1], m[2], m[3])
    one = t.thing(what)
    if one == "This" and do == "sacrifice" and not t.moved:
        then = "Sacrifice(who: You, what: [This])"
    elif one != 'Slot("token")':
        raise Refused(f"{what!r} by then")
    elif do == "exile":
        then = f"Move(what: {one}, to: Exile)"
    else:
        then = f"Sacrifice(who: You, what: [Among({one})])"
    step = f"when: Step(step: {AFTER[when]}, whose: Players)"
    return [f"Delayed(ability: ({step}, body: (effects: [{then}])))"]


@rule(rf"(?:({PLAYER}) )?(manifest|cloak)s? the top (?:({NUM}) )?cards? of (?:your|their) library")
def manifest(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1]) if m[1] else "You"
    if who in ("Players", "Opponents"):
        raise Refused("one after the other")
    of = [] if who == "You" else [f"of: {who}"]
    if m[3]:
        of.append(f"count: {t.amount(m[3])}")
    under = "" if who == "You" else "under: Owner, "
    return [f"Move(what: Top({', '.join(of)}), to: Battlefield, {under}face_down: ({m[2]}: true))"]


@rule(rf"({PLAYER}) manifests dread")
def manifest_dread(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Act(act: ManifestDread, who: {t.player(m[1])})"]


# ---- Keyword actions: the others ----


@rule(rf"support ({NUM})")
def support(t: Text, m: re.Match[str]) -> list[str]:
    # A permanent supports others, a spell any. [CR 701.41a]
    if t.targets:
        raise Refused("other than which")
    n = t.amount(m[1])
    other = [] if t.spell else ["Other"]
    t.targets.append(f"(what: {listing(['Type(Creature)', *other])}, min: N(0), max: {n})")
    t.players.append(False)
    return [f'PutCounters(kind: "+1/+1", on: Target({len(t.targets) - 1}))']


@rule(r"you ((?:scry|surveil|proliferate|investigate|populate|exile|put|tap|untap|bolster)\b[^.]*)")
def you_do(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(m[1])


@rule(r"(?:you )?venture into the dungeon")
def venture(t: Text, m: re.Match[str]) -> list[str]:
    return ["Venture()"]


@rule(r"(?:you )?take the initiative")
def initiative(t: Text, m: re.Match[str]) -> list[str]:
    return ["Take(who: You, title: Initiative)"]


@rule(rf"open ({NUM}) Attractions?")
def open_attraction(t: Text, m: re.Match[str]) -> list[str]:
    n = re.fullmatch(r"N\((\d)\)", number(m[1]))
    if not n:
        raise Refused(m[0])
    return ["Act(act: OpenAttraction)"] * int(n[1])


@rule(r"roll to visit your Attractions")
def visit(t: Text, m: re.Match[str]) -> list[str]:
    return ["Act(act: RollToVisit)"]


@rule(r"goad (it|them)")
def goad_it(t: Text, m: re.Match[str]) -> list[str]:
    # Nothing goads itself, so it is the target.
    objects = [i for i, player in enumerate(t.players) if not player]
    if len(objects) != 1 or t.gone or (m[1] == "it") == ("max" in t.targets[objects[0]]):
        raise Refused(f"what is {m[1]!r}")
    what = f"Target({objects[0]})"
    return [f"Lasting(what: {what}, does: [Goaded], until: NextTurn(You))"]


@rule(r"harness ~")
def harness(t: Text, m: re.Match[str]) -> list[str]:
    return ["Act(act: Harness, what: This)"]


@rule(r"assimilate (target .+)")
def assimilate(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Act(act: Assimilate, what: {t.target(m[1])})"]


@rule(rf"({PLAYER}) blights ({NUM})")
def others_blight(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Act(act: Blight, who: {t.player(m[1])}{count(m[2])})"]


@rule(r"(it|~|he|she) (explores|connives) again")
def explores_again(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Act(act: {m[2].title()[:-1]}, what: {t.thing(m[1])})"]


@rule(r"(~|it|all suspected creatures|target creature.*?)(?:'s| is| are) no longer suspected")
def no_longer_suspected(t: Text, m: re.Match[str]) -> list[str]:
    return [f"NoLonger(what: {t.thing(m[1])}, is: Suspected)"]


@rule(r"clash with an opponent")
@rule(r"clash with an opponent\. If you win, ([^.]+)")
@rule(r"clash with an opponent\. If you win, ([^.]+)\. Otherwise, ([^.]+)")
def clash(t: Text, m: re.Match[str]) -> list[str]:
    found = [
        'Choose(from: [Opponent], slot: "opponent")',
        'Act(act: Clash, who: Each([You, Slot("opponent")]), slot: "won")',
    ]
    if not m.lastindex:
        return found
    if " instead" in m[0] or "repeat" in m[0] or "additional" in m[0]:
        raise Refused(m[0])
    then = "then: " + listing(t.effects(m[1] + ".")) if m.lastindex == 1 else either(t, m[1], m[2])
    return [*found, f'If(cond: Is(You, [Among(Slot("won"))]), {then})']


COUNTERED = (
    r"\. If (?:that|the) spell is countered this way, (?:exile it instead of putting it into its owner's "
    r"graveyard|put (?:it|that card) (on top of its owner's library|on the bottom of its owner's "
    r"library|into its owner's hand) instead of into that player's graveyard)"
)


@rule(rf"(counter target [^.]*spell[^.]*?){COUNTERED}")
def counter_to(t: Text, m: re.Match[str]) -> list[str]:
    found = ", ".join(t.clause(m[1]))
    to = "Exile" if not m[2] else "Hand" if "hand" in m[2] else "Library"
    if m[2] and "bottom" in m[2]:
        to += ", bottom: true"
    changed, n = re.subn(r"\bCounter\((Target\(\d+\))\)", rf"CounterTo(what: \1, to: {to})", found)
    if n != 1:
        raise Refused(m[0])
    return [changed]


@rule(r"(target creature|it|that creature|~) can't be regenerated this turn")
def no_regenerating(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Rules(rules: [Cant(what: BeRegenerated([Among({t.thing(m[1])})]))])"]


@rule(r"(you may )?(transform|convert) (it|target .+)")
def transform_it(t: Text, m: re.Match[str]) -> list[str]:
    done = f"Transform({t.thing(m[3])})"
    if t.moved:
        raise Refused("it has left")
    return [f"May(then: [{done}])" if m[1] else done]


@rule(
    r"(?:starting with you, )?each player votes for ([\w' ]+?(?:, [\w' ]+?)*,? or [\w' ]+)\. (.+)"
)
def vote(t: Text, m: re.Match[str]) -> list[str]:
    options = [w.lower() for w in words(m[1])]
    if any(w.startswith(("a ", "an ")) for w in options):
        raise Refused("objects")
    cast = f"Vote(Words({listing(chr(34) + w + chr(34) for w in options)}))"
    more = re.fullmatch(
        r"If ([\w' ]+) gets more votes, ([^.]+)\. If ([\w' ]+) gets more votes or the vote is tied, "
        r"([^.]+)\.?",
        m[2],
    )
    if more:
        if [more[1].lower(), more[3].lower()] not in (options, options[::-1]):
            raise Refused(m[0])
        cond = f'Compare(Stored("{more[1].lower()}"), Gt, Stored("{more[3].lower()}"))'
        return [cast, f"If(cond: {cond}, {either(t, more[2], more[4])})"]
    t.votes = tuple(options)
    return [cast, *t.effects(m[2] if m[2].endswith(".") else m[2] + ".")]


@rule(
    r"(?:starting with you, )?each player votes for an? ([^.]+)\. (Exile|Destroy) each permanent with the most votes or "
    r"tied for most votes"
)
def vote_for(t: Text, m: re.Match[str]) -> list[str]:
    then = 'Move(what: Slot("most"), to: Exile)' if m[2] == "Exile" else 'Destroy(Slot("most"))'
    return [f'Vote(Objects(what: {listing(t.filters(m[1]))}, slot: "most"))', then]


@rule(rf"({PLAYER}) faces a villainous choice — ([^.\"]+?), or ([^.\"]+)")
def villainous_choice(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    options = []
    for text in (m[2], m[3]):
        # Who faces it is "they" there, one after the other if there are several.
        o = Text(t.cards, that_player='Slot("they")')
        text = re.sub(r"^They ", "that player ", text)
        text = re.sub(r"^they ", "that player ", text)
        verb = r"\b(lose|draw|discard|sacrifice|mill|exile)\b"
        if text.startswith("that player "):
            text = re.sub(verb, lambda v: v[1] + "s", text, count=1)
        effects = o.effects(text[:1].lower() + text[1:] + ".")
        if o.targets:
            raise Refused("targets of a choice")
        options.append(listing(effects))
    return [f'VillainousChoice(who: {who}, slot: "they", options: {listing(options)})']


# ---- Keywords that are given ----


LAYOUTS = {"transform": "Back", "modal_dfc": "Modal", "adventure": "Adventure", "split": "Split"}
LETTERS = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green"}


@dataclass
class Draft:
    """A definition with TODO1, TODO2 and so on for what isn't understood."""

    ron: str
    #: Those lines, each with the reason.
    holes: list[tuple[str, str]]


class Parser:
    """Needs to know all subtypes, to tell Elves from Merfolk."""

    def __init__(self, subtypes: Iterable[str]) -> None:
        self.subtypes = set(subtypes) | TOKEN_KINDS
        self.holes: list[tuple[str, str]] | None = None

    # ---- Keywords ----

    def keyword(self, text: str) -> list[str]:
        low = text.strip().lower()
        if low in PLAIN:
            return [f"Keyword({PLAIN[low]})"]
        if (m := re.fullmatch(r"([a-z ]+?) (\d+)", low)) and m[1] in WITH_NUMBER:
            return [f"Named(word: {WITH_NUMBER[m[1]]}, n: N({m[2]}))"]
        if m := re.fullmatch(r"([A-Za-z -]+?)(?: ((?:\{[^}]+\})+)|—(.+))", text.strip()):
            word = m[1].lower()
            if "{X}" in (m[2] or ""):
                raise Refused(text)
            if m[2] or word in WITH_COST:
                cost = [f'Mana("{m[2]}")'] if m[2] else self.words_cost(m[3])
                if word in WITH_COST:
                    return [f"Named(word: {WITH_COST[word]}, cost: {listing(cost)})"]
                if word in ("morph", "megamorph", "disguise") and word == "morph":
                    return [f"Morph(cost: {listing(cost)})"]
                if word == "disguise":
                    return [f"Morph(cost: {listing(cost)}, disguise: true)"]
                if word.endswith("cycling"):
                    kind = word.removesuffix("cycling").strip()
                    if kind == "basic land":
                        what = "[Type(Land), Supertype(Basic)]"
                    elif kind.title() in self.subtypes:
                        what = f'[Subtype("{kind.title()}")]'
                    else:
                        raise Refused(text)
                    return [f"Named(word: Typecycling, what: {what}, cost: {listing(cost)})"]
        if m := re.fullmatch(r"suspend (\d+)—((?:\{[^}]+\})+)", low):
            if "x" in m[2]:
                raise Refused(text)
            return [f'Named(word: Suspend, n: N({m[1]}), cost: [Mana("{m[2].upper()}")])']
        if m := re.fullmatch(r"(protection|hexproof) from (.+)", low):
            word = "Protection" if m[1] == "protection" else "HexproofFrom"
            qualities = []
            for q in re.split(r",? and from | and from |, from ", m[2]):
                if q in COLORS:
                    qualities.append(f"Color({COLORS[q]})")
                elif q.removesuffix("s") in TYPES and word == "Protection":
                    qualities.append(TYPES[q.removesuffix("s")])
                elif q.capitalize().removesuffix("s") in self.subtypes and word == "Protection":
                    qualities.append(f'Subtype("{q.capitalize().removesuffix("s")}")')
                else:
                    raise Refused(text)
            return [f"Named(word: {word}, what: [{q}])" for q in qualities]
        if low.endswith("walk"):
            kind = low.removesuffix("walk").title()
            if kind in ("Plains", "Island", "Swamp", "Mountain", "Forest", "Desert"):
                return [f'Landwalk([Subtype("{kind}")])']
        if low == "affinity for artifacts":
            return ["Named(word: Affinity, what: [Type(Artifact)])"]
        for pattern, f in KEYWORDS:
            if m := pattern.fullmatch(text.strip()):
                return f(self, m)
        raise Refused(f"keyword {text!r}")

    def words_cost(self, text: str) -> list[str]:
        """What is written after a dash: "Ward—Pay 2 life"."""
        found, zone = Text(self).cost(text.rstrip("."))
        if zone != "Battlefield" or "Loyalty" in str(found):
            raise Refused(text)
        return found

    def keywords(self, line: str) -> list[str]:
        if "—" in line:
            return self.keyword(line)
        out: list[str] = []
        for part in re.split(r"[,;] (?!from)", line):
            out += self.keyword(part)
        return out

    # ---- Lines ----

    def activated(self, line: str) -> list[str]:
        cost, _, effect = line.partition(": ")
        if '"' in cost or not effect:
            raise Refused(line)
        t, extra = Text(self), ""
        for sentence, meaning in (
            (
                " Activate only as a sorcery and only once each turn.",
                "sorcery_speed: true, per_turn: 1, ",
            ),
            (" Activate only as a sorcery.", "sorcery_speed: true, "),
            (" Activate only once each turn.", "per_turn: 1, "),
            (" Activate only during your turn.", "only_if: TurnOf(You), "),
            (" Activate only once.", "once: true, "),
            (" Any player may activate this ability.", "anybody: true, "),
        ):
            if effect.endswith(sentence):
                effect, extra = effect.removesuffix(sentence), extra + meaning
        if m := re.fullmatch(r"(.+\.) Activate only if (.+)\.", effect):
            if "only_if" in extra:
                raise Refused(line)
            effect, extra = m[1], extra + f"only_if: {t.condition(m[2])}, "
        paid, zone = t.cost(cost)
        returning = {
            "Return this card from your graveyard to your hand.": "Move(what: This, to: Hand)",
            "Return this card from your graveyard to the battlefield.": "Move(what: This, to: Battlefield)",
            "Return this card from your graveyard to the battlefield tapped.": "Move(what: This, to: Battlefield, tapped: true)",
        }
        if effect in returning:
            body, zone = f"(effects: [{returning[effect]}])", "Graveyard"
        else:
            if "this card" in effect:
                raise Refused(effect)
            others = re.search(r"(?:Sacrifice|Discard|Exile|Tap|Return) (?!~)", cost)
            if others and about_cost(effect):
                raise Refused("what is it")
            t.it = "This" if "~" in cost or effect.startswith("It ") else None
            if effect.startswith("It ") and "~" not in cost:
                raise Refused("what is it")
            # What was sacrificed as a cost isn't there to be moved.
            t.moved = "Sacrifice ~" in cost or "Exile ~" in cost
            body = t.modal(*split_modes(effect)) if "\n" in effect else t.body(effect)
        where = "" if zone == "Battlefield" else f"zone: {zone}, "
        return [f"Activated(cost: {listing(paid)}, {where}{extra}body: {body})"]

    def static(self, line: str) -> list[str]:
        """Of a permanent."""
        t = Text(self)
        s = line.removesuffix(".")
        fixed = {
            "~ can't block": ["Cant(what: Block(what: [This]))"],
            "~ can't be blocked": ["Cant(what: Block(whom: [This]))"],
            "~ can't attack": ["Cant(what: Attack(what: [This]))"],
            "~ can't attack or block": ["Cant(what: Attack(what: [This]))", "Cant(what: Block(what: [This]))"],
            "~ attacks each combat if able": ["Must(what: Attack(what: [This]))"],
            "~ can't be blocked except by two or more creatures": ["Cant(what: BeBlockedByFewerThan(n: 2, what: [This]))"],
            "~ can't be blocked by more than one creature": ["Cant(what: BeBlockedByMoreThan(n: 1, what: [This]))"],
            "~ can block only creatures with flying": ["Cant(what: Block(what: [This], whom: [Not(Has(Flying))]))"],
            "~ doesn't untap during your untap step": ["Cant(what: UntapInStep([This]))"],
            "you may choose not to untap ~ during your untap step": ["MayStayTapped([This])"],
            "enchanted creature can't attack or block": [
                "Cant(what: Attack(what: [Among(Host(This))]))", "Cant(what: Block(what: [Among(Host(This))]))"],
            "enchanted creature can't attack": ["Cant(what: Attack(what: [Among(Host(This))]))"],
            "enchanted creature can't block": ["Cant(what: Block(what: [Among(Host(This))]))"],
            "enchanted creature can't be blocked": ["Cant(what: Block(whom: [Among(Host(This))]))"],
            "equipped creature can't be blocked": ["Cant(what: Block(whom: [Among(Host(This))]))"],
            "enchanted creature can't attack or block, and its activated abilities can't be activated": [
                "Cant(what: Attack(what: [Among(Host(This))]))", "Cant(what: Block(what: [Among(Host(This))]))",
                "Cant(what: Use(Abilities(of: [Among(Host(This))], mana: true)))"],
            "you control enchanted creature": ["Static(what: [Among(Host(This))], does: [Control(You)])"],
            "you control enchanted permanent": ["Static(what: [Among(Host(This))], does: [Control(You)])"],
            "as ~ enters, you may pay 2 life. If you don't, it enters tapped": [
                "Replace(would: Enter(), does: [First([MayPay(cost: [Life(N(2))], or_else: [Change([Tapped])])])])"],
            "if it's neither day nor night, it becomes day as ~ enters": [
                "Replace(would: Enter(what: [This]), does: [First([If(cond: Not(AnyOf([Time(Day), Time(Night)])),"
                " then: [BecomeTime(Day)])])])"],
            "you have no maximum hand size": ["HandSize(who: You, to: Unlimited)"],
            "you may play an additional land on each of your turns": ["MoreLands(1)"],
            "you may play two additional lands on each of your turns": ["MoreLands(2)"],
            "~ enters tapped": ["Replace(would: Enter(), does: [Tapped])"],
            "you have hexproof": ["PlayersHave(have: [Keyword(Hexproof)])"],
            "you have shroud": ["PlayersHave(have: [Keyword(Shroud)])"],
        }  # fmt: skip
        fixed["enchanted creature doesn't untap during its controller's untap step"] = [
            "Cant(what: UntapInStep([Among(Host(This))]))"
        ]
        low = s[:1].lower() + s[1:]
        if low in fixed:
            return fixed[low]
        if m := re.fullmatch(rf"~ enters with ({NUM}) ({COUNTERS}) counters? on it", s):
            n = number(m[1])
            c = "" if n == "N(1)" else f", count: {n}"
            return [f'Replace(would: Enter(), does: [Counters(kind: "{m[2]}"{c})])']
        if m := re.fullmatch(
            r"prevent all (combat )?damage that would be dealt (to|by|to and dealt by) (~|enchanted creature)",
            low,
        ):
            it = "[This]" if m[3] == "~" else "[Among(Host(This))]"
            combat = ", combat: true" if m[1] else ""
            return [
                f"Replace(would: Damage({way}: {it}{combat}), does: [Prevent(None)])"
                for way in ("to", "by")
                if way in m[2].split(" ")
            ]
        if m := re.fullmatch(r"~ enters tapped unless (.+)", s):
            cond = Text(self).condition(m[1])
            return [f"Replace(would: Enter(), only_if: Not({cond}), does: [Tapped])"]
        if m := re.fullmatch(r"enchant (.+)", low):
            special = {"player": ["Player"], "opponent": ["Opponent"]}
            return [f"Enchant({listing(special.get(m[1]) or t.filters(m[1]))})"]
        if m := re.fullmatch(r"~ can't be blocked by (.+)", s):
            return [f"Cant(what: Block(what: {listing(t.filters(m[1]))}, whom: [This]))"]
        if m := re.fullmatch(r"(.*?)[Ss]pells you cast cost (\{\d+\}) less to cast", s):
            kind = m[1].strip()
            if kind and kind.partition(" ")[0] not in self.subtypes:
                kind = kind[:1].lower() + kind[1:]
            what = t.noun(kind, card=True) if kind else []
            w = f", what: {listing(what)}" if what else ""
            return [f'CostChange(of: Spells(cast_by: You{w}), by: Less(mana: "{m[2]}"))']
        if found := action_static(t, s):
            return found
        cond = ""
        if m := re.fullmatch(r"[Aa]s long as (.+?), (.+)", s):
            cond, s = f"only_if: {t.condition(m[1])}, ", m[2]
        elif m := re.fullmatch(r"[Dd]uring your turn, (.+)", s):
            cond, s = "only_if: TurnOf(You), ", m[1]
        elif m := re.fullmatch(r"(.+) as long as (.+)", s):
            cond, s = f"only_if: {t.condition(m[2])}, ", m[1]
        m = re.fullmatch(
            rf"(.+?) (?:gets? {PT}(?: for each (.+?))?(?: and (?:has|have) (.+))?|(?:has|have) (.+))",
            s,
        )
        if not m:
            raise Refused(f"static {line!r}")
        does = []
        if m[2]:
            if "X" in (m[3], m[5]) or ("other " in (m[6] or "") and m[1] not in ("~", "it")):
                raise Refused(line)
            does.append(boost(m, 2, t.each(m[6]) if m[6] else None))
        if m[7] or m[8]:
            does.append(f"Gain({gained(t, m[7] or m[8])})")
        who = m[1][:1].lower() + m[1][1:]
        if who == "~" or (cond and who == "it"):
            whom = "[This]"
        elif who in ("enchanted creature", "equipped creature"):
            whom = "[Among(Host(This))]"
        else:
            phrase = re.sub(r"^(?:all|each) ", "", who)
            if phrase.partition(" ")[0].capitalize() in self.subtypes or m[1][:1].isupper():
                first = m[1].partition(" ")[0]
                try:
                    t.subtype(first)
                    phrase = m[1]
                except Refused:
                    pass
            whom = listing(t.filters(phrase))
        return [f"Static(what: {whom}, {cond}does: {listing(does)})"]

    def any_kind(self, line: str) -> list[str] | None:
        """What a spell can say as well as a permanent."""
        s = line.removesuffix(".")
        if s == "this spell can't be countered":
            return ["Cant(what: BeCountered([This]))"]
        if found := optional_cost(self, s):
            return found
        if m := re.fullmatch(r"as an additional cost to cast this spell, (.+)", s):
            found, zone = Text(self).cost(m[1][:1].upper() + m[1][1:])
            if zone != "Battlefield":
                raise Refused(line)
            return [f"AdditionalCost({listing(found)})"]
        if m := re.fullmatch(r"this spell costs (\{\d+\}) less to cast for each (.+)", s):
            return [
                f'CostChange(of: This, by: Less(mana: "{m[1]}"), times: {Text(self).each(m[2])})'
            ]
        if m := re.fullmatch(r"this spell costs (\{\d+\}) less to cast if (.+)", s):
            return [
                f'CostChange(of: This, by: Less(mana: "{m[1]}"), only_if: {Text(self).condition(m[2])})'
            ]
        return None

    # ---- Cards ----

    def card(self, c: Json) -> str:
        """The definition of a card, given as Scryfall has it, in RON."""
        if c["layout"] == "normal":
            return f"({self.face(c)})"
        if c["layout"] == "prototype":
            # What it has instead is said in its first line. [CR 719.2]
            line, _, rest = c["oracle_text"].partition("\n")
            m = re.match(rf"Prototype ({MANA}) — (\d+)/(\d+)(?: \(|$)", line)
            if not m:
                raise Refused(line)
            small = f'mana_cost: "{m[1]}", power: {m[2]}, toughness: {m[3]}'
            return f"({self.face(c | {'oracle_text': rest})}, other: Prototype({small}))"
        kind = LAYOUTS.get(c["layout"])
        if kind is None or len(c.get("card_faces", [])) != 2:
            raise Refused(f"layout {c['layout']}")
        first, second = c["card_faces"]
        if second["type_line"].endswith("Omen"):
            kind = "Omen"
        return f"({self.face(first)}, other: {kind}({self.face(second)}))"

    def draft(self, c: Json) -> Draft:
        """As much of it as is understood, for somebody else to finish. Raises Refused if that
        would be nothing."""
        holes: list[tuple[str, str]] = []
        self.holes = holes
        try:
            return Draft(self.card(c), holes)
        finally:
            self.holes = None

    def hole(self, line: str, why: Refused) -> str:
        """Goes on without this if it is for a draft."""
        if self.holes is None:
            raise why
        self.holes.append((line, str(why)))
        return f"TODO{len(self.holes)}"

    def face(self, c: Json) -> str:
        """The fields of one set of characteristics."""
        front, _, back = c["type_line"].partition(" — ")
        kinds = front.split(" ")
        supers = [w for w in kinds if w in ("Legendary", "Basic", "Snow", "World")]
        types = [w for w in kinds if w not in supers]
        if not types or not set(types) <= CARD_TYPES:
            raise Refused(f"type {front!r}")
        name = c["name"].replace('"', '\\"')
        parts = [f'name: "{name}"']
        if c.get("mana_cost"):
            parts.append(f'mana_cost: "{c["mana_cost"]}"')
        if c.get("color_indicator"):
            colors = listing(LETTERS[x] for x in c["color_indicator"])
            parts.append(f"color_indicator: {colors}")
        if supers:
            parts.append(f"supertypes: {listing(supers)}")
        parts.append(f"types: {listing(types)}")
        if back:
            names = subtypes(Text(self), back)
            if set(names) & {"Saga", "Class", "Case", "Room", "Attraction", "Spacecraft", "Planet"}:
                raise Refused(back)
            parts.append("subtypes: " + listing(f'"{n}"' for n in names))
        for stat in ("power", "toughness", "loyalty"):
            if (v := c.get(stat)) is not None:
                if not v.isdigit():
                    v = self.hole(f"{stat} {v}", Refused(f"{stat} {v}"))
                parts.append(f"{stat}: {v}")
        spell = bool({"Instant", "Sorcery"} & set(types))
        abilities = self.abilities(self.clean(c), spell, "{X}" in c.get("mana_cost", ""))
        if abilities:
            parts.append(f"abilities: {listing(abilities)}")
        return ", ".join(parts)

    def clean(self, c: Json) -> str:
        """Its text without what means nothing, and with "~" for itself."""
        text = re.sub(r" ?\([^)]*\)", "", c["oracle_text"])
        names = [c["name"]]
        if "Legendary" in c["type_line"] and "," in c["name"]:
            names.append(c["name"].partition(",")[0])
        for n in names:
            text = re.sub(rf"(?<![\w-]){re.escape(n)}(?![\w-])", "~", text)
            if " and " in n:  # "Whenever Aang and La attack".
                text = re.sub(r"~ (attack|enter|leave|block)\b", r"~ \1s", text)
        kind = r"creature|land|artifact|enchantment|Aura|Equipment|Vehicle|permanent|planeswalker"
        text = re.sub(rf"\b[Tt]his (?:{kind})\b", "~", text)
        return text.strip()

    def abilities(self, text: str, spell: bool, has_x: bool) -> list[str]:
        lines: list[str] = []
        for line in filter(None, (x.strip() for x in text.split("\n"))):
            # Modes belong to what is before them.
            if line.startswith("•") and lines:
                lines[-1] += "\n" + line
            else:
                lines.append(line)
        out: list[str] = []
        said: list[str] = []
        used_x, at = False, 0
        for line in lines:
            before = len(out)
            try:
                word, dash, rest = line.partition(" — ")
                if dash and word in ABILITY_WORDS:
                    line = rest
                low = line[:1].lower() + line[1:]
                if (found := self.any_kind(low)) is not None:
                    out += found
                    continue
                if not line.endswith((".", '"')) or line.count("—") == 1 and " — " not in line:
                    try:
                        out += self.keywords(line)
                        continue
                    except Refused:
                        if (
                            not line.endswith(".")
                            and "\n" not in line
                            and not low.startswith("enchant ")
                        ):
                            raise
                if spell:
                    if said and re.match(r"If [^.]+ instead\b", line):
                        said[-1] += " " + line
                        continue
                    if not said:
                        at = len(out)
                    said.append(line)
                elif re.match(r"(?:When|Whenever|At) ", line):
                    # Only X of a spell or of a cost is known here.
                    out.append(Text(self).trigger(line))
                elif re.match(r"[^\".]*?: ", line):
                    out += self.activated(line)
                else:
                    if "enters with X" in line:
                        if not has_x:
                            raise Refused("X")
                        used_x = True
                    out += self.static(line)
            except Refused as e:
                del out[before:]
                out.append(self.hole(line, e))
        if said:
            try:
                t = Text(self, has_x=has_x, spell=True)
                if any("\n" in s for s in said):
                    if len(said) > 1:
                        raise Refused("modes and more")
                    head, options = split_modes(said[0])
                    body = t.modal(head, options)
                else:
                    body = t.finish([e for s in said for e in t.effects(s)])
                used_x |= t.used_x
                out.insert(at, "Spell" + body)
            except Refused as e:
                out.insert(at, self.hole("\n".join(said), e))
        elif spell and self.holes is None:
            raise Refused("a spell that says nothing")
        if self.holes is not None:
            return out
        if has_x and not used_x:
            raise Refused("X means nothing")
        if "Kicker" in str(out) and 'Paid("Kicker")' not in str(out):
            raise Refused("kicker")
        for name in re.findall(r'OptionalCost\(name: "(\w+)"', str(out)):
            if f'Paid("{name}")' not in str(out):
                raise Refused(f"what comes of paying for {name}")
        return out


def split_modes(text: str) -> tuple[str, list[str]]:
    head, *options = text.split("\n")
    return head, [o.removeprefix("• ") for o in options]


def all_subtypes(cards: Iterable[Json]) -> set[str]:
    """Every subtype there is, from the type lines. A few are two words long.

    Give only cards that tournaments know: joke cards have types like "Elves".
    """
    out: set[str] = set()
    for c in cards:
        for line in c.get("type_line", "").split(" // "):
            _, _, back = line.partition(" — ")
            if line.startswith("Plane "):
                continue
            back = back.replace("Time Lord", "Time_Lord")
            out |= {w.replace("_", " ") for w in back.split(" ") if w}
    return out
