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
    "Kindred", "Battle",
}  # fmt: skip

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
PREDEFINED = {"Treasure", "Food", "Clue", "Blood", "Map", "Gold", "Junk", "Lander", "Shard"}
COUNTERS = r"[+-]\d/[+-]\d|[a-z]+(?: strike)?"
PT = r"([+-])(\d+|X)/([+-])(\d+|X)"
MANA = r"(?:\{[^}]+\})+"
SELF = r"(?:~|it)"
PLAYER = (
    r"(?:you|target player|target opponent|each player|each opponent|that player|its controller|"
    r"its owner|that creature's controller)"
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
    #: What it triggers on, if it does.
    when: str = ""

    # ---- What things are ----

    def filters(self, phrase: str, zone: str | None = None) -> list[str]:
        """What a description means: "nonblack creature you control"."""
        out: list[str] = []
        p = phrase.strip()
        # Where it is, or whose.
        while True:
            for pattern, means in SUFFIXES:  # noqa: B007
                if m := re.fullmatch(rf"(.+?) {pattern}", p):
                    break
            else:
                break
            p = m[1]
            found = means(m) if callable(means) else means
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
        return [*self.noun(p, bool(card)), *out]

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
        if len(parts) > 1 and any(f != "Other" for f in front):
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
            if card:
                kinds = "Artifact", "Battle", "Creature", "Enchantment", "Land", "Planeswalker"
                return one_of([f"Type({k})" for k in kinds])
            return ""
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
            if self.targets or self.spell or self.it not in (None, "This"):
                raise Refused("other than which")
            what.append("Other")
        limits = ""
        if m[2]:
            n = number(m[2])
            if n == "X":
                self.x()
            limits += ", min: N(0)" if m[1] else count(m[2], "min")
            limits += count(m[2], "max")
        self.targets.append(f"(what: {listing(what)}{limits})")
        self.players.append(player)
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
        if self.unclear:
            raise Refused(f"which one is {p!r}")
        objects = [i for i, player in enumerate(self.players) if not player]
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
        elif p in ("that player", "they"):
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
            return f"Count(All({listing(self.filters(what))}))"
        if found := more_value(self, p):
            return found
        raise Refused(f"value {p!r}")

    def each(self, p: str) -> str:
        """What there is one of for each: "creature you control"."""
        if p in ("card in your hand", "card in your graveyard"):
            return self.value(p)
        if m := re.fullmatch(rf"({COUNTERS}) counter on ~", p):
            return f'Counters("{m[1]}", This)'
        if found := self.counted(p):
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
        ends = [m for m in re.finditer(r"\.(?: |$)|, then |, and | and |(?<=[.\"]) |, ", text)]
        for m in reversed(ends):
            clause, sep, rest = text[: m.start()], m[0], text[m.end() :]
            if sep in (", ",) and not rest:
                continue
            state = deepcopy(self)
            try:
                if sep.startswith((",", " and")) and re.search(r"\binstead\b", clause):
                    raise Refused(clause)  # The rest would happen in either case.
                found = state.clause(clause)
                state.gone |= any(f.startswith(LEAVES) for f in found)
                state.unclear |= any(f.startswith(OTHERS) for f in found)
                state.mentioned(clause, sep)
                if rest:
                    if sep == ", ":
                        raise Refused(clause)
                    if sep in (". ", "."):
                        rest = re.sub(r"^Then ", "", rest)
                        state.subject = None
                    found = found + state.effects(rest)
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
            elif m := re.fullmatch(r"Pay life equal to (~'s (?:power|toughness))", c):
                out.append(f"Life({self.value(m[1])})")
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
        if found := fixed.get(p) or more_condition(self, p):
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
                when = t.when = t.event(event)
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
    (r"with mana value less than or equal to ~'s power", ["ManaValue(Le, Power(This))"]),
    (r"with a \+1/\+1 counter on (?:it|them)", ['HasCounter("+1/+1")']),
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
    if '"' in text:
        return listing(gained_text(t, text))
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
    kind = [re.match(r"\w+", e[0]) for e in (usual, other)]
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
    return [f"If(cond: {cond}, then: {listing(t.effects(m[2] + '.'))})"]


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

ROMAN = {
    r: n for n, r in enumerate(("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"), 1)
}
#: Names of parts of a card, before what they do: "Hall of Sorrow — Draw two cards."
FLAVOR = r"(?:[A-Z0-9][\w'’!?.,-]*|of|the|and|to|in|a|with|from|on|for)"
#: Those whose lines say more than what they say.
FRAMES = {"Saga", "Class", "Case", "Room", "Spacecraft", "Planet"}


def grouped(text: str) -> list[str]:
    """Its lines, each with the modes that belong to it."""
    out: list[str] = []
    for line in filter(None, (x.strip() for x in text.split("\n"))):
        if line.startswith("•") and out:
            out[-1] += "\n" + line
        else:
            out.append(line)
    return out


def framed(p: Parser, c: Json, names: list[str], text: str, has_x: bool) -> list[str]:
    """The abilities of a Saga, a Class, and so on."""
    lines, out = grouped(text), []
    if "Saga" in names:
        for line in lines:
            if m := re.fullmatch(r"([IVX]+(?:, [IVX]+)*) — (.+)", line, re.S):
                found = p.attempt(line, lambda m=m: chapter(p, m[1], m[2]))  # type: ignore[misc]
                out += found
            else:
                out += p.abilities(line, False, has_x)
        if "Named(word: Chapter" not in str(out) and p.holes is None:
            raise Refused("a Saga without chapters")
        return out
    if "Class" in names:
        parts = split_at(lines, rf"({MANA}): Level (\d)")
        out += p.abilities("\n".join(parts[0][1]), False, has_x)
        for m, inside in parts[1:]:
            assert m
            out.append(f'Named(word: ClassLevel, n: N({m[2]}), cost: [Mana("{m[1]}")])')
            has = []
            for line in inside:
                if e := re.fullmatch(rf"When ~ becomes level {m[2]}, (.+)", line, re.S):
                    level = f"BecomesLevel(what: [This], n: {m[2]})"
                    has += p.attempt(line, lambda e=e, level=level: [when(p, level, e[1])])  # type: ignore[misc]
                else:
                    has += p.abilities(line, False, False)
            out.append(
                f"Static(what: [This], only_if: Compare(Level(This), Ge, N({m[2]})),"
                f" does: [Gain({listing(has)})])"
            )
        return out
    if "Case" in names:
        for line in lines:
            if m := re.fullmatch(r"To solve — (.+)\.", line):
                out += p.attempt(line, lambda m=m: [to_solve(p, m[1])])  # type: ignore[misc]
            elif m := re.fullmatch(r"Solved — (.+)", line, re.S):
                has = p.abilities(m[1], False, False)
                out += [f"Named(word: Solved, ability: {a})" for a in has]
            else:
                out += p.abilities(line, False, has_x)
        return out
    if "Room" in names:
        for line in lines:
            if m := re.fullmatch(r"When you unlock this door, (.+)", line, re.S):
                out += p.attempt(line, lambda m=m: [when(p, "UnlocksThis()", m[1])])  # type: ignore[misc]
            else:
                out += p.abilities(line, False, has_x)
        return out
    # Station cards. [CR 722.2]
    parts = split_at(lines, r"(\d+)\+ \| (.+)")
    out += p.abilities("\n".join(parts[0][1]), False, has_x)
    size = ""
    if "power" in c:
        # Only the reminder says from where on it is a creature, if there are several numbers.
        said = re.search(r"artifact creature at (\d+)\+", c["oracle_text"])
        levels = [m[1] for m, _ in parts[1:] if m]
        size = said[1] if said else levels[0] if len(levels) == 1 else ""
        if size not in levels or not (c["power"] + c["toughness"]).isdigit():
            raise Refused("when it is a creature")
    if parts[1:] and "Keyword(Station)" not in out:
        raise Refused("numbers without station")
    for m, inside in parts[1:]:
        assert m
        has = p.abilities("\n".join([m[2], *inside]), False, False)
        does = [f"Gain({listing(has)})"]
        if m[1] == size:
            does = [
                "CardTypes(types: [Creature], keep: true)",
                f"Base(power: N({c['power']}), toughness: N({c['toughness']}))",
                *does,
            ]
        out.append(
            f'Static(what: [This], only_if: Compare(Counters("charge", This), Ge, N({m[1]})),'
            f" does: {listing(does)})"
        )
    return out


def split_at(lines: list[str], pattern: str) -> list[tuple[re.Match[str] | None, list[str]]]:
    """What comes before the first line like this, and then each of them with what follows it."""
    out: list[tuple[re.Match[str] | None, list[str]]] = [(None, [])]
    for line in lines:
        if m := re.fullmatch(pattern, line, re.S):
            out.append((m, []))
        else:
            out[-1][1].append(line)
    return out


def chapter(p: Parser, numbers: str, text: str) -> list[str]:
    """ "I, II — [effect]" is an ability for each number. [CR 715.2c]"""
    if m := re.fullmatch(rf"{FLAVOR}(?: {FLAVOR})* — (.+)", text, re.S):
        text = m[1]
    t = Text(p)
    body = t.modal(*split_modes(text)) if "\n" in text else t.body(text)
    if not set(numbers.split(", ")) <= ROMAN.keys():
        raise Refused(f"chapter {numbers}")
    return [
        f"Named(word: Chapter, n: N({ROMAN[r]}), ability: Spell{body})" for r in numbers.split(", ")
    ]


def to_solve(p: Parser, condition: str) -> str:
    """[CR 720.3a]"""
    cond = Text(p).condition(condition[:1].lower() + condition[1:])
    return (
        f"Triggered(when: Step(step: End, whose: You), only_if: AllOf([{cond},"
        " Not(Is(This, [Designated(Solved)]))]), body: (effects: [Lasting(what: This,"
        " does: [Become(Solved)], until: Forever)]))"
    )


def when(p: Parser, event: str, effect: str) -> str:
    """An ability that triggers on what only this kind of card has."""
    t = Text(p, when=event)
    body = (
        t.modal(*split_modes(effect[:1].upper() + effect[1:])) if "\n" in effect else t.body(effect)
    )
    return f"Triggered(when: {event}, body: {body})"


def leveler(p: Parser, text: str) -> list[str]:
    """[CR 711.2]"""
    parts = split_at(grouped(text), r"LEVEL (\d+)(?:-(\d+)|\+)")
    out = p.abilities("\n".join(parts[0][1]), False, False)
    for m, inside in parts[1:]:
        assert m
        size = re.fullmatch(r"(\d+)/(\d+)", inside[0]) if inside else None
        if not size:
            raise Refused(m[0])
        cond = f'Compare(Counters("level", This), Ge, N({m[1]}))'
        if m[2]:
            cond = f'AllOf([{cond}, Compare(Counters("level", This), Le, N({m[2]}))])'
        does = [f"Base(power: N({size[1]}), toughness: N({size[2]}))"]
        if has := p.abilities("\n".join(inside[1:]), False, False):
            does.append(f"Gain({listing(has)})")
        out.append(f"Static(what: [This], only_if: {cond}, does: {listing(does)})")
    return out


@keyword_rule(r"read ahead")
def read_ahead(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Keyword(ReadAhead)"]


@keyword_rule(r"station")
def station(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Keyword(Station)"]


@keyword_rule(rf"(level up|mutate) ({MANA})")
def frame_cost(p: Parser, m: re.Match[str]) -> list[str]:
    if "{X}" in m[2]:
        raise Refused(m[0])
    word = m[1].title().replace(" ", "")
    return [f'Named(word: {word}, cost: [Mana("{m[2]}")])']


@rule(r"exile ~, then return it to the battlefield transformed under (your|its owner's) control")
def return_transformed(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or t.moved:
        raise Refused(m[0])
    under = "You" if m[1] == "your" else "Owner"
    return [
        "Move(what: This, to: Exile)",
        f"Move(what: Now(This), to: Battlefield, under: {under}, transformed: true)",
    ]


@rule(r"flip ~")
def flip(t: Text, m: re.Match[str]) -> list[str]:
    return ["Flip(This)"]


@rule(r"(.+) becomes? (un)?prepared")
def prepared(t: Text, m: re.Match[str]) -> list[str]:
    return [f"{'Unprepare' if m[2] else 'Prepare'}({t.thing(m[1])})"]


# ---- What chapters and other lines of these cards often say ----


def quoted(p: Parser, text: str) -> list[str]:
    """The abilities in quotation marks. "This creature" is whatever has them."""
    text = re.sub(
        r"\b[Tt]his (?:token|creature|permanent|land|artifact|enchantment|Equipment|Vehicle)\b(?![^']*'(?!\w))",
        "~",
        text,
    )
    text = re.sub(r"(?<!\w)'(.+?[.!])'(?!\w)", r'"\1"', text)
    holes, p.holes = p.holes, None
    try:
        found = p.abilities(text, False, False)
    finally:
        p.holes = holes
    if not found:
        raise Refused(text)
    return found


def gained_text(t: Text, text: str) -> list[str]:
    """`flying and "Whenever this creature attacks, draw a card."`"""
    m = re.fullmatch(r'(?:([a-z ,]+?),? and )?"([^"]+)"(?: and "([^"]+)")?', text)
    if not m:
        raise Refused(f"quotation {text!r}")
    out = [k for w in words(m[1]) for k in t.cards.keyword(w)] if m[1] else []
    return out + [a for q in (m[2], m[3]) if q for a in quoted(t.cards, q)]


def slotted(effect: str, slot: str) -> str:
    """The same effect, which also remembers what it made or moved."""
    if "slot: " in effect:
        raise Refused("it is remembered already")
    return f'{effect[:-1]}, slot: "{slot}")'


def more_condition(t: Text, p: str) -> str | None:
    if m := re.fullmatch(r"~ is(n't)? (?:prepared|an? (\w+))", p):
        what = "Prepared" if not m[2] else TYPES.get(m[2])
        if what:
            t.it = "This"  # What "it" is after this.
            return f"Not(Is(This, [{what}]))" if m[1] else f"Is(This, [{what}])"
    if m := re.fullmatch(rf"there are ({NUM}) or more ({COUNTERS}) counters on ~", p):
        return f'Compare(Counters("{m[2]}", This), Ge, {number(m[1])})'
    if m := re.fullmatch(rf"there are ({NUM}) or more (.+ cards in your graveyard)", p):
        return f"Compare(Count(All({listing(t.filters(m[2]))})), Ge, {number(m[1])})"
    if m := re.fullmatch(r"creatures you control have total power (\d+) or greater", p):
        return f"Compare(Power(All([Type(Creature), ControlledBy(You)])), Ge, N({m[1]}))"
    if m := re.fullmatch(rf"there are ({NUM}) colors among permanents you control", p):
        return f"Compare(ColorsAmong(All([ControlledBy(You)])), Ge, {number(m[1])})"
    if m := re.fullmatch(r"you've (gained|lost) (.+)", p):
        return t.condition(f"you {m[1]} {m[2]}")
    if m := re.fullmatch(rf"({NUM}) or more creatures attacked this turn", p):
        return f"Compare(AttackedWith(Players), Ge, {number(m[1])})"
    if m := re.fullmatch(r"an opponent controls more (.+) than you", p):
        kind = t.filters(m[1])
        mine = f"Count(All({listing([*kind, 'ControlledBy(You)'])}))"
        return f"Exists([Opponent, Controls({listing(kind)}, Gt, {mine})])"
    if p == "it had a counter on it" and t.it == "Triggering":
        return "Is(Triggering, [HasCounter(None)])"
    return None


def more_value(t: Text, p: str) -> str | None:
    if m := re.fullmatch(r"(twice|three times) (.+)", p):
        return f"Times({2 if m[1] == 'twice' else 3}, {t.value(m[2])})"
    if m := re.fullmatch(r"(one|two|three) plus (.+)", p):
        return f"Sum([{number(m[1])}, {t.value(m[2])}])"
    if m := re.fullmatch(r"half your life(?: total)?, rounded (up|down)", p):
        return f"Half(of: Life(You){', up: true' if m[1] == 'up' else ''})"
    if m := re.fullmatch(r"the greatest mana value among (.+)", p):
        return f"Highest(ManaValue, All({listing(t.filters(m[1]))}))"
    if m := re.fullmatch(r"the total (power|mana value) of (.+)", p):
        stat = "Power" if m[1] == "power" else "ManaValue"
        return f"{stat}(All({listing(t.filters(m[2]))}))"
    return None


@rule(r"(.+?), where X is ([^.]+)(\. (?:It's still a land|They're still lands))?")
def where_x(t: Text, m: re.Match[str]) -> list[str]:
    """Anything with an X that isn't in the cost."""
    if t.has_x or ". " in m[1] or not re.search(r"\bX\b", m[1]):
        raise Refused(m[0])
    value = t.value(m[2])
    before = len(t.targets)
    t.has_x = True
    found = t.effects(f"{m[1]}{m[3] or ''}.")
    t.has_x = t.used_x = False
    x = r'(?<![\w"{])X(?![\w"}])'
    t.targets[before:] = [re.sub(x, value, s) for s in t.targets[before:]]
    return [re.sub(x, value, s) for s in found]


@rule(
    r"exile (.*target .*card.*)\. Copy (?:it|that card)\. "
    r"You may cast the copy( without paying its mana cost)?"
)
def cast_copy(t: Text, m: re.Match[str]) -> list[str]:
    what, card, copy = t.target(m[1]), t.new_slot(), t.new_slot()
    if "max: " in t.targets[-1]:
        raise Refused(m[0])
    return [
        f'Move(what: {what}, to: Exile, slot: "{card}")',
        f'CopyCard(what: Slot("{card}"), slot: "{copy}")',
        f'{"CastFree" if m[2] else "CastPaying"}(what: Slot("{copy}"))',
    ]


@rule(r"add an amount of \{([WUBRGC])\} equal to (.+)")
def add_amount(t: Text, m: re.Match[str]) -> list[str]:
    return [f"AddManaOf(choices: These([{SYMBOLS[m[1]]}]), count: {t.value(m[2])})"]


@rule(
    r"add (one mana of any color|(?:\{[WUBRGC]\})+)\. "
    r"Spend this mana only to cast (?:an? )?(.+?) spells?"
)
def add_for(t: Text, m: re.Match[str]) -> list[str]:
    kinds = t.noun(m[2], card=True)
    only = f"only: [Cast({listing(kinds)})]"
    if m[1].startswith("one"):
        return [f"AddManaOf(choices: AnyColor, {only})"]
    symbols = re.findall(r"\w", m[1])
    if len(set(symbols)) > 1:
        raise Refused(m[0])
    n = "" if len(symbols) == 1 else f", count: N({len(symbols)})"
    return [f"AddManaOf(choices: These([{SYMBOLS[symbols[0]]}]){n}, {only})"]


@rule(r"(.+?) gains? your choice of ([a-z ]+(?:, [a-z ]+)*,? or [a-z ]+) until end of turn")
def gain_choice(t: Text, m: re.Match[str]) -> list[str]:
    what, slot, options = t.thing(m[1]), t.new_slot(), words(m[2])
    names = listing(f'"{o}"' for o in options)
    return [
        f'ChooseWord(from: Named({names}), slot: "{slot}")',
        *(
            f'If(cond: Chose("{slot}", "{o}"), then: [Lasting(what: {what},'
            f" does: [Gain({gained(t, o)})])])"
            for o in options
        ),
    ]


@rule(r'(.+?) gains? ((?:[a-z ,]+)?"[^"]+"(?: and "[^"]+")?)( until end of turn)?')
@rule(r'(?:until end of turn), (.+?) gains? ((?:[a-z ,]+)?"[^"]+"(?: and "[^"]+")?)()')
def gain_quoted(t: Text, m: re.Match[str]) -> list[str]:
    lasts = m[3] is not None
    return [
        f"Lasting(what: {t.thing(m[1])}, does: [Gain({listing(gained_text(t, m[2]))})]"
        f"{'' if lasts else ', until: Forever'})"
    ]


@rule(
    rf"(?:({PLAYER}) )?creates? ({NUM}) (tapped )?(legendary )?(\d+|X)/(\d+|X) ([a-z, ]+?) "
    r"((?:[A-Z][\w'-]+ )+)((?:artifact |enchantment )?)creature tokens?"
    r"(?: named ([A-Z][^\".]+?))?"
    r"(?: with ((?:[a-z ,]+)?\"[^\"]+\"(?: and \"[^\"]+\")?|[a-z, ]+?))?"
    r"( that's tapped and attacking)?(?: for each ([^.\"]+))?"
)
def token_and_more(t: Text, m: re.Match[str]) -> list[str]:
    """Tokens with a name, with abilities in quotation marks, or one for each of something."""
    colors = [] if m[7] == "colorless" else [COLORS.get(w, "") for w in words(m[7])]
    if "" in colors:
        raise Refused(f"colors {m[7]!r}")
    kinds = [t.subtype(w) for w in subtypes(t, m[8].strip())]
    types = ([m[9].strip().title()] if m[9] else []) + ["Creature"]
    parts = [f'name: "{m[10]}"'] if m[10] else []
    if colors:
        parts.append(f"colors: {listing(colors)}")
    if m[4]:
        parts.append("supertypes: [Legendary]")
    parts.append(f"types: {listing(types)}")
    parts.append(f"subtypes: {listing(k[8:-1] for k in kinds)}")
    parts.append(f"power: {t.amount(m[5])}, toughness: {t.amount(m[6])}")
    if m[11]:
        has = listing(gained_text(t, m[11])) if '"' in m[11] else gained(t, m[11])
        parts.append(f"abilities: {has}")
    who, n = subject(t, m), t.amount(m[2])
    if m[13]:
        each = t.each(m[13])
        n = each if n == "N(1)" else f"Times({n[2:-1]}, {each})" if n != "X" else ""
        if not n:
            raise Refused(m[0])
    how = "" if who == "You" else f"who: {who}, "
    how += "" if n == "N(1)" else f"count: {n}, "
    tapped = ", tapped: true" if m[3] or m[12] else ""
    tapped += ", combat: Attacking()" if m[12] else ""
    return [f"Create({how}token: New({', '.join(parts)}){tapped})"]


@rule(r"create ([A-Z][^,.\"]+), a legendary (.+? token)( with .+)?")
def legend(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"create a legendary {m[2]} named {m[1]}{m[3] or ''}")


@rule(
    rf"creates? ({NUM}) (tapped )?tokens? that(?:'s a copy|'re copies| are copies) of (.+?)"
    r"(?:, except (.+))?"
)
def copy_token(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[1])
    what = t.thing(m[3])
    if what.startswith("All("):
        raise Refused(m[0])
    extra = f", except: {exceptions(t, m[4])}" if m[4] else ""
    c = "" if n == "N(1)" else f"count: {n}, "
    return [f"Create({c}token: CopyOf(of: {what}{extra}){', tapped: true' if m[2] else ''})"]


def exceptions(t: Text, text: str) -> str:
    """What comes after "except" of a copy."""
    out = []
    for part in re.split(r",? and (?=it|its|the)|, (?=it|its|the)", text):
        # "It's" is said once for several.
        p = re.sub(r"^(?:it|they|the token|the copy)(?='|\b)", "it", part)
        if p == "it isn't legendary":
            out.append("Supertypes(lose: [Legendary])")
        elif p == "it's legendary":
            out.append("Supertypes(add: [Legendary])")
        elif m := re.fullmatch(r"it's an? (.+) in addition to its other types", p):
            out += becoming(t, m[1])
        elif m := re.fullmatch(r"it has ([a-z ,]+)", p):
            out.append(f"Gain({gained(t, m[1])})")
        elif p == "its power and toughness are equal to ~'s power and toughness":
            out.append("Base(power: Power(This), toughness: Toughness(This))")
        else:
            raise Refused(f"except {part!r}")
    return f"[Is({listing(out)})]"


def becoming(t: Text, text: str, *, keep: bool = True) -> list[str]:
    """What it is to be a "legendary Spider Hero" or an "artifact creature" as well."""
    out, types, kinds, left = [], [], [], text
    if left.startswith("legendary "):
        out.append("Supertypes(add: [Legendary])")
        left = left.removeprefix("legendary ")
    if m := re.fullmatch(r"((?:[A-Z][\w'-]+ ?)*)((?:(?:artifact|enchantment|creature) ?)*)", left):
        kinds = subtypes(t, m[1].strip()) if m[1] else []
        types = [w.title() for w in m[2].split()]
    if not types and not kinds:
        raise Refused(f"becomes {text!r}")
    if types:
        out.append(f"CardTypes(types: {listing(types)}, keep: true)")
    if kinds:
        named = listing(f'"{k}"' for k in kinds)
        out.append(f"Subtypes(types: {named}{', keep: true' if keep else ''})")
    return out


@rule(r"(.+?) becomes? an? (.+) in addition to (?:its|their) other types( until end of turn)?")
def becomes_also(t: Text, m: re.Match[str]) -> list[str]:
    until = "" if m[3] else ", until: Forever"
    return [f"Lasting(what: {t.thing(m[1])}, does: {listing(becoming(t, m[2]))}{until})"]


COLOR_WORDS = r"(?:white|blue|black|red|green)"
STILL = (
    r"(?:\. It's|\. They're| that's| that are) still (?:a land|lands|an? artifact|an enchantment)"
    r"|( in addition to (?:its|their) other types)"
)


@rule(
    r"(until end of turn, )?(.+?) becomes? (?:an? )?(legendary )?(?:([\dX]+)/([\dX]+) )?"
    rf"(?:({COLOR_WORDS}(?: and {COLOR_WORDS})?) )?((?:[A-Z][A-Za-z-]* )*)(artifact )?creatures?"
    r"(?: with (?!base )([a-z, ]+?))??"
    r"(?:(?: with| and) base power and toughness (?:(\d+)/(\d+)|(equal to ~'s power and toughness)))?"
    rf"(?: and gains? ([a-z, ]+?))?( until end of turn)?(?:{STILL})?( until end of turn)?"
)
def animate(t: Text, m: re.Match[str]) -> list[str]:
    """It keeps its types only if that is said, or if it becomes an "artifact creature". Then it
    keeps all but its creature types. [CR 205.1b]"""
    # "It" isn't this object, if the same sentence calls that by its name.
    what = t.thing("that permanent" if m[2] == "it" and m[12] else m[2])
    said = re.search(r"still|in addition", m[0]) is not None
    if not said and not m[8]:
        raise Refused("whether it is still what it was")
    if sum(bool(g) for g in (m[4], m[10], m[12])) != 1:
        raise Refused("its size")
    if m[12]:
        size = "power: Power(This), toughness: Toughness(This)"
    else:
        size = f"power: {t.amount(m[4] or m[10])}, toughness: {t.amount(m[5] or m[11])}"
    does = becoming(t, f"{m[3] or ''}{m[7]}{m[8] or ''}creature", keep=said)
    if m[6]:
        does.append(f"Colors(colors: {listing(COLORS[w] for w in m[6].split(' and '))})")
    does.append(f"Base({size})")
    for words_ in (m[9], m[13]):
        if words_:
            does.append(f"Gain({gained(t, words_)})")
    until = "" if m[1] or m[14] or m[16] else ", until: Forever"
    return [f"Lasting(what: {what}, does: {listing(does)}{until})"]


def delayed(t: Text, word: str, event: str, effect: str, how: str) -> list[str]:
    """An ability that triggers later this turn."""
    if t.targets:
        raise Refused("what was targeted before")
    # Of several sentences, does the last still belong to it? Only if it refers to the event.
    for s in re.split(r"(?<=\.) ", effect)[1:]:
        if not re.search(r"\b(?:it|its|that|them|they|those|the cop(?:y|ies))\b", s, re.I):
            raise Refused(f"when to do this: {s!r}")
    found = Text(t.cards).trigger(f"{word} {event}, {effect}.")
    if "per_turn" in found or "do_once" in found:
        raise Refused(event)
    return [f"Delayed({how}, ability: {found.removeprefix('Triggered')})"]


@rule(r"whenever ([^.]+?) this turn, (.+)")
@rule(r"until end of turn, whenever ([^.]+?), (.+)")
def whenever_this_turn(t: Text, m: re.Match[str]) -> list[str]:
    return delayed(t, "Whenever", m[1], m[2].rstrip("."), "this_turn: true")


@rule(r"when you next cast (an? .*?spell(?: with [^,.]+)?) this turn, (.+)")
def next_cast(t: Text, m: re.Match[str]) -> list[str]:
    how = "this_turn: true, next: true"
    return delayed(t, "When", f"you cast {m[1]}", m[2].rstrip("."), how)


@rule(r"copy (?:it|that spell)(\. You may choose new targets for the cop(?:y|ies))?")
def copy_cast(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(") or t.targets:
        raise Refused(m[0])
    return [f"Copy(what: Triggering{', new_targets: true' if m[1] else ''})"]


#: "They" is about what a cost or an effect before it chose.
REFERS = r"\b(?:it|its|that|those|them|they|this way)\b"


def reflexive(t: Text, text: str) -> str:
    if t.targets or re.search(REFERS, text):
        raise Refused(f"what it is about: {text!r}")
    return f"Reflexive(body: {Text(t.cards).body(text + '.')})"


@rule(r"you may ((?:sacrifice|discard|exile|pay) [^.]+)\. When you do, (.+)")
def may_when(t: Text, m: re.Match[str]) -> list[str]:
    paid = own_cost(t, m[1])
    return [f"MayPay(cost: {listing(paid)}, then: [{reflexive(t, m[2])}])"]


def own_cost(t: Text, text: str) -> list[str]:
    paid, zone = t.cost(text[:1].upper() + text[1:])
    if zone != "Battlefield" or re.search(r"\bX\b", str(paid)):
        raise Refused(text)
    return paid


@rule(r"you may (exile [^.]+ from your graveyard)\. If you do, (.+)")
@rule(r"((?:sacrifice|discard) [^.]+)\. If you do, (.+)")
def if_done(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(REFERS, m[2]) or t.targets:
        raise Refused(f"what it is about: {m[2]!r}")
    must = "" if m[0].startswith("you may") else "must: true, "
    paid = own_cost(t, m[1])
    return [f"MayPay({must}cost: {listing(paid)}, then: {listing(t.effects(m[2] + '.'))})"]


@rule(r"if ([^.]+?), ([^.]+)\. Otherwise, (.+)")
def otherwise(t: Text, m: re.Match[str]) -> list[str]:
    cond = t.condition(m[1])
    other = deepcopy(t)
    then, or_else = t.effects(m[2] + "."), other.effects(m[3] + ".")
    if t.targets != other.targets:
        raise Refused("targets that depend on something")
    return [f"If(cond: {cond}, then: {listing(then)}, or_else: {listing(or_else)})"]


NEXT_END = "when: Step(step: End, whose: Players)"
IT = r"(?:it|them|that token|those tokens|the token|the tokens|that creature|that card)"


@rule(
    r"exile (.*target [^.]+)\. (?:If you do, )?[Rr]eturn (?:it|them|that card|those cards) to the "
    r"battlefield( tapped)? under (its owner's|their owners'|your) control"
    r" at the beginning of the next end step"
)
def flicker(t: Text, m: re.Match[str]) -> list[str]:
    what, slot = t.target(m[1]), t.new_slot()
    if t.players[-1]:
        raise Refused(m[1])
    how = f"{', tapped: true' if m[2] else ''}, under: {'You' if m[3] == 'your' else 'Owner'}"
    return [
        f'Move(what: {what}, to: Exile, slot: "{slot}")',
        f'Delayed(ability: ({NEXT_END}, body: (effects: [Move(what: Slot("{slot}"),'
        f" to: Battlefield{how})])))",
    ]


def about_it(t: Text, sentence: str, slot: str) -> str:
    """What is said of something that an effect has just put onto the battlefield."""
    s = sentence[:1].lower() + sentence[1:]
    it = f'Slot("{slot}")'
    if m := re.fullmatch(rf"(?:{IT}|they) gains? ([a-z ,]+?)( until end of turn)?", s):
        until = "" if m[2] else ", until: Forever"
        return f"Lasting(what: {it}, does: [Gain({gained(t, m[1])})]{until})"
    if m := re.fullmatch(rf"sacrifice ({IT}) at the beginning of the next end step", s):
        # As many as there are, not one of them.
        every = ", count: N(1000)" if m[1] in ("them", "those tokens", "the tokens") else ""
        effect = f"Sacrifice(who: You, what: [Among({it})]{every})"
        return f"Delayed(ability: ({NEXT_END}, body: (effects: [{effect}])))"
    if re.fullmatch(rf"exile {IT} at the beginning of the next end step", s):
        return f"Delayed(ability: ({NEXT_END}, body: (effects: [Move(what: {it}, to: Exile)])))"
    if m := re.fullmatch(rf"put ({NUM}) ({COUNTERS}) counters? on {IT}", s):
        return f'PutCounters(kind: "{m[2]}"{count(m[1])}, on: {it})'
    if m := re.fullmatch(rf"{IT} is an? (.+) in addition to its other types", s):
        return f"Lasting(what: {it}, does: {listing(becoming(t, m[1]))}, until: Forever)"
    raise Refused(f"clause {sentence!r}")


@rule(r"((?:create|return|put|you may put) [^.]+(?:\.\")?[^.]*)\. (.+)")
def then_it(t: Text, m: re.Match[str]) -> list[str]:
    """Something enters, and then more happens to it."""
    first = t.clause(m[1])
    entered = [i for i, e in enumerate(first) if e.startswith("Create(") or "to: Battlefield" in e]
    if entered != [len(first) - 1] or first[-1].startswith(("May(", "If(")):
        raise Refused(m[0])
    old = re.search(r', slot: "([^"]+)"\)$', first[-1])
    slot = old[1] if old else t.new_slot()
    if not old:
        first[-1] = slotted(first[-1], slot)
    return first + [about_it(t, s, slot) for s in re.split(r"\. ", m[2].rstrip("."))]


@rule(
    rf"tap (.*target [^.]+?)(?: and|, then|\. Then|\.) put ({NUM}) stun counters? on (?:it|that creature|each of them|them)"
)
def stun(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    return [f"Tap({what})", f'PutCounters(kind: "stun"{count(m[2])}, on: {what})']


@rule(rf"put ({NUM}) ({COUNTERS}) counters? on each of (.*target .+)")
def counters_on_each(t: Text, m: re.Match[str]) -> list[str]:
    return [f'PutCounters(kind: "{m[2]}"{count(m[1])}, on: {t.thing(m[3])})']


@rule(rf"put ({NUM}) ({COUNTERS}) counters? on an? ([a-z ]+ you control)")
def counters_on_one(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Choose(from: {listing(t.filters(m[3]))}, slot: "{slot}")',
        f'PutCounters(kind: "{m[2]}"{count(m[1])}, on: Slot("{slot}"))',
    ]


@rule(rf"manifest dread, then put ({NUM}) ({COUNTERS}) counters? on that creature")
def manifest_and(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Act(act: ManifestDread, slot: "{slot}")',
        f'PutCounters(kind: "{m[2]}"{count(m[1])}, on: Slot("{slot}"))',
    ]


@rule(
    rf"distribute ({NUM}) ({COUNTERS}) counters among "
    r"(one or two|one, two, or three|any number of|up to two|up to three) target (.+)"
)
def distribute(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[1])
    least, most = {
        "one or two": (1, "N(2)"), "one, two, or three": (1, "N(3)"),
        "any number of": (0, n), "up to two": (0, "N(2)"), "up to three": (0, "N(3)"),
    }[m[3]]  # fmt: skip
    t.targets.append(
        f"(what: {listing(t.filters(m[4]))}, min: N({least}), max: {most}, divide: {n})"
    )
    t.players.append(False)
    return [f'PutCounters(kind: "{m[2]}", count: Divided, on: Target({len(t.targets) - 1}))']


UNTIL = {
    "this turn": "", "until end of turn": "", "until your next turn": ", until: NextTurn(You)",
    "until the end of your next turn": ", until: EndOfNextTurn(You)",
    "for as long as they remain exiled": ", until: Forever",
    "for as long as it remains exiled": ", until: Forever",
}  # fmt: skip
HOW_LONG = "(" + "|".join(UNTIL) + ")"


@rule(
    rf"exile the top (?:({NUM}) )?cards? of your library\. "
    rf"you may play (?:it|them|that card|those cards) {HOW_LONG}"
)
@rule(
    rf"exile the top (?:({NUM}) )?cards? of your library\. "
    rf"{HOW_LONG}, you may play (?:it|them|that card|those cards)"
)
def impulse(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    c = f"count: {t.amount(m[1])}" if m[1] else ""
    return [
        f'Move(what: Top({c}), to: Exile, slot: "{slot}")',
        f'Rules(rules: [MayPlay(what: Slot("{slot}"))]{UNTIL[m[2].lower()]})',
    ]


@rule(r"you may put an? ([^.]+?) from your hand onto the battlefield( tapped)?")
def put_from_hand(t: Text, m: re.Match[str]) -> list[str]:
    slot, what = t.new_slot(), [*t.filters(m[1], "card"), "In(Hand)", "OwnedBy(You)"]
    return [
        f'Choose(from: {listing(what)}, min: N(0), slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Battlefield{", tapped: true" if m[2] else ""})',
    ]


@rule(
    rf"mill ({NUM}) cards(?:\. Then|\.|, then) (you may )?put (an?|up to \w+) ([^.]*?cards?) "
    r"from among (?:them|the milled cards|those cards) (into your hand|onto the battlefield)( tapped)?"
)
def mill_and_put(t: Text, m: re.Match[str]) -> list[str]:
    milled, slot = t.new_slot(), t.new_slot()
    what = [*t.filters(m[4], "card"), "In(Graveyard)", f'Among(Slot("{milled}"))']
    few = m[3].removeprefix("up to ")
    least = ", min: N(0)" if m[2] or few != m[3] else ""
    to = "Hand" if "hand" in m[5] else f"Battlefield{', tapped: true' if m[6] else ''}"
    return [
        f'Mill(who: You{count(m[1])}, slot: "{milled}")',
        f'Choose(from: {listing(what)}{least}{count(few, "max")}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: {to})',
    ]


@rule(r"return an? ([^.]*card) from your graveyard to (your hand|the battlefield)( tapped)?")
def return_one(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    to = "Hand" if "hand" in m[2] else f"Battlefield{', tapped: true' if m[3] else ''}"
    return [
        f'Choose(from: {listing(t.filters(m[1] + " from your graveyard"))}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: {to})',
    ]


@rule(r"return (all [^.]*cards from your graveyard) to (your hand|the battlefield)( tapped)?")
def return_all(t: Text, m: re.Match[str]) -> list[str]:
    to = "Hand" if "hand" in m[2] else f"Battlefield{', tapped: true' if m[3] else ''}"
    return [f"Move(what: {t.thing(m[1])}, to: {to})"]


@rule(r"search your library for a card, put (?:it|that card) into your hand, then shuffle")
def tutor_any(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [f'Search(slot: "{slot}")', f'Move(what: Slot("{slot}"), to: Hand)', "Shuffle()"]


@rule(
    r"search your library for an? ([^.,]+ card), put (?:it|that card) into your graveyard, then shuffle"
)
def entomb(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Search(what: {listing(t.filters(m[1], "card"))}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Graveyard)',
        "Shuffle()",
    ]


@rule(
    r"(target .+? you control|~) (fights|deals damage equal to its power to) (up to one )?(other )?target (.+)"
)
def bite(t: Text, m: re.Match[str]) -> list[str]:
    a = t.thing(m[1])
    b = t.target(f"{m[3] or ''}target {m[5]}")
    if t.players[-1]:
        raise Refused(m[0])
    if m[4]:
        other = "Other" if a == "This" else f"Not(Among({a}))"
        t.targets[-1] = (
            t.targets[-1].replace("]", f", {other}]", 1) if t.targets[-1].count("]") == 1 else ""
        )
        if not t.targets[-1]:
            raise Refused(m[0])
    if m[2] == "fights":
        return [f"Fight({a}, {b})"]
    return [f"Damage(source: {a}, to: {b}, amount: Power({a}))"]


@rule(
    r"create an? (Cursed|Monster|Royal|Sorcerer|Virtuous|Wicked|Young Hero) Role token attached to (.+)"
)
def role(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Create(token: Named({m[1].replace(' ', '')}Role), attached: {t.thing(m[2])})"]


@rule(r"you and target opponent each (.+)")
def both(t: Text, m: re.Match[str]) -> list[str]:
    who = f"Each([You, {t.target('target opponent')}])"
    if d := re.fullmatch(rf"draw ({NUM}) cards?", m[1]):
        return [f"Draw(who: {who}{count(d[1])})"]
    if (d := re.fullmatch(rf"create ({NUM}) (\w+) tokens?", m[1])) and d[2] in PREDEFINED:
        c = count(d[1]).removeprefix(", ")
        return [f"Create(who: {who}, {c + ', ' if c else ''}token: Named({d[2]}))"]
    raise Refused(m[0])


@rule(
    r"for each (opponent|player), ([^.]*?target [^.]+?) that player controls( until ~ leaves the battlefield)?"
)
def for_each_player(t: Text, m: re.Match[str]) -> list[str]:
    """As many targets for each of them. [CR 608.2f]"""
    if t.targets:
        raise Refused(m[0])
    whose = " an opponent controls" if m[1] == "opponent" else ""
    found = t.clause(m[2] + whose + (m[3] or ""))
    if len(t.targets) != 1 or t.players[0]:
        raise Refused(m[0])
    who = "Opponents" if m[1] == "opponent" else "Players"
    t.targets[0] = f"{t.targets[0][:-1]}, each: {who})"
    return found


@rule(
    r"(tap (?:up to one )?target [^.]+)\. (?:It|That creature) doesn't untap during its controller's (?:(next) untap step|untap step for as long as (you control ~|~ remains on the battlefield))"
)
def stays_tapped(t: Text, m: re.Match[str]) -> list[str]:
    first = t.clause(m[1])
    what = "Target(0)"
    if first != [f"Tap({what})"]:
        raise Refused(m[0])
    until = f"AfterUntap(Controller({what}))" if m[2] else AS_LONG[m[3]]
    return [*first, f"Rules(rules: [Cant(what: UntapInStep([Among({what})]))], until: {until})"]


AS_LONG = {
    "you control ~": "While(Exists([This, ControlledBy(You)]))",
    "~ remains on the battlefield": "While(Exists([This]))",
}


@rule(
    r"gain control of (.*target [^.]+) for as long as (you control ~|~ remains on the battlefield)"
)
def control_while(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Lasting(what: {t.thing(m[1])}, does: [Control(You)], until: {AS_LONG[m[2]]})"]


@rule(r"you may play an additional land this turn")
def one_more_land(t: Text, m: re.Match[str]) -> list[str]:
    return ["Rules(rules: [MoreLands(1)])"]


@rule(r"prevent all (combat )?damage that would be dealt to (.+) this turn")
def prevent_to(t: Text, m: re.Match[str]) -> list[str]:
    if "target" in m[2]:
        to = [f"Among({t.thing(m[2])})"]
    elif m[2] == "you":
        to = ["Among(You)"]
    else:
        to = t.filters(m[2])
    combat = ", combat: true" if m[1] else ""
    return [
        f"Rules(rules: [Replace(would: Damage(to: {listing(to)}{combat}), does: [Prevent(None)])])"
    ]


@rule(r"exile ~, then return it to the battlefield")
def return_front(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or t.moved:
        raise Refused(m[0])
    return ["Move(what: This, to: Exile)", "Move(what: Now(This), to: Battlefield, under: You)"]


@rule(r"exile target (player|opponent)'s graveyard")
def no_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    who = t.target(f"target {m[1]}")
    return [f"Move(what: All([In(Graveyard), OwnedBy({who})]), to: Exile)"]


@rule(r"shuffle (.*target cards? from your graveyard) into your library")
def shuffle_in(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Move(what: {t.thing(m[1])}, to: Library)", "Shuffle()"]


@rule(r"(double) the power and toughness of (.+?) until end of turn")
def double_all(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Lasting(what: {t.thing(m[2])}, does: [Multiply(power: 2, toughness: 2)])"]


# ---- Keywords of permanents ----


# ---- Keyword actions ----


# ---- Keywords that are given ----


LAYOUTS = {"transform": "Back", "modal_dfc": "Modal", "adventure": "Adventure", "split": "Split",
           "flip": "Flip", "prepare": "Prepare"}  # fmt: skip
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
        self.subtypes = set(subtypes)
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
            if others and re.search(r"\b(?:it|its|that)\b", effect):
                raise Refused("what is it")
            t.it = "This" if "~" in cost or effect.startswith("It ") else None
            if effect.startswith("It ") and "~" not in cost:
                raise Refused("what is it")
            # What was sacrificed as a cost isn't there to be moved.
            t.moved = "Sacrifice ~" in cost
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
            "~ enters prepared": ["Replace(would: Enter(), does: [Prepared])"],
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
        if m := re.fullmatch(
            r"you may have ~ enter as a copy of (?:any|an?) (.+?)(?: on the battlefield)?(?:, except (.+))?",
            low,
        ):
            extra = f", except: {exceptions(t, m[2])}" if m[2] else ""
            return [
                "Replace(would: Enter(), does: [First([Choose(from: "
                f'{listing(t.filters(m[1]))}, min: N(0), slot: "it"),'
                f' Change([CopyOf(of: Slot("it"){extra})])])])'
            ]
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
        if c["layout"] in ("normal", "saga", "class", "case", "leveler", "mutate"):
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
        if first["type_line"].endswith("Room"):
            kind = "Room"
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

    def attempt(self, line: str, f: Callable[[], list[str]]) -> list[str]:
        """What this gives for a line, or a hole."""
        try:
            return f()
        except Refused as e:
            return [self.hole(line, e)]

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
        names: list[str] = []
        if back:
            names = subtypes(Text(self), back)
            if "Attraction" in names:
                raise Refused(back)
            parts.append("subtypes: " + listing(f'"{n}"' for n in names))
        if "Battle" in types and "defense" not in c:
            raise Refused("its defense isn't known")
        stats = (
            ("loyalty",) if "Spacecraft" in names else ("power", "toughness", "loyalty", "defense")
        )
        for stat in stats:
            if (v := c.get(stat)) is not None:
                if not v.isdigit():
                    v = self.hole(f"{stat} {v}", Refused(f"{stat} {v}"))
                parts.append(f"{stat}: {v}")
        spell = bool({"Instant", "Sorcery"} & set(types))
        text, has_x = self.clean(c), "{X}" in c.get("mana_cost", "")
        if re.search(r"^LEVEL \d", text, re.M):
            abilities = leveler(self, text)
        elif FRAMES & set(names):
            abilities = framed(self, c, names, text, has_x)
        else:
            abilities = self.abilities(text, spell, has_x)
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
            # In quotation marks it isn't what has the ability, so that is left as it is.
            text = re.sub(rf'"[^"]*"|(?<![\w-]){re.escape(n)}(?![\w-])',
                          lambda m: m[0] if m[0].startswith('"') else "~", text)  # fmt: skip
            if " and " in n:  # "Whenever Aang and La attack".
                text = re.sub(r"~ (attack|enter|leave|block)\b", r"~ \1s", text)
        kind = r"creature|land|artifact|enchantment|Aura|Equipment|Vehicle|permanent|planeswalker"
        kind += r"|Saga|Class|Case|Room|Spacecraft|Planet|Siege|battle"
        text = re.sub(
            rf'"[^"]*"|\b[Tt]his (?:{kind})\b',
            lambda m: m[0] if m[0].startswith('"') else "~", text)  # fmt: skip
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
