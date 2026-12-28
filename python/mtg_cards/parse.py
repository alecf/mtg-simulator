"""Translates Oracle text into card definitions (docs/CARD_FORMAT.md), or refuses.

A card is refused unless every word of every line is understood. There is no "close enough": a card
that lacks one of its abilities would make every game with it wrong without a sign of that.

A rule is a pattern for a whole clause and what it means. A text is taken apart by trying the longest
clause first, so that a rule for two sentences wins over the rules for each of them.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from copy import copy, deepcopy
from dataclasses import dataclass, field
from functools import cache, wraps
from inspect import signature
from typing import Any, cast

from .matching import KEPT, Card, Finder, State, replace_name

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
} | {"a": 1, "an": 1, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
     "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}  # fmt: skip
NUM = r"(?:\d+|X|that much|that many|" + "|".join(sorted(NUMBERS, key=len, reverse=True)) + ")"
#: "Two or more", "no": see `Text.how_many`.
MANY = (
    rf"(?:{NUM} or (?:more|greater|fewer|less)|"
    rf"(?:at least|exactly|more than|fewer than|less than|at most) {NUM}|no)"
)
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
    "Kindred", "Battle", "Conspiracy",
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
#: Before a dash these mean something: keywords, chapters, and what is chosen or rolled.
MEANT = set(
    """boast,exhaust,power-up,max speed,forecast,companion,to solve,solved,visit,start your engines!,prize,chaos,
    teamwork,paradigm,partner,ward,escape,cleave,companion,gift,station""".replace(
        "\n    ", ""
    ).split(",")
)


def is_name(word: str) -> bool:
    """Whether what is before " — " only names the ability: an ability word or a flavor word.
    [CR 207.2c, 207.2d]"""
    if word in ABILITY_WORDS:
        return True
    if word.lower() in MEANT or re.search(r'[:"|{}+•]', word) or "choice" in word:
        return False
    # Not chapters, nor results of dice.
    if not re.search(r"[A-Z][a-z]|[A-Z]{2,}|^\.\.\.", re.sub(r"\b[IVX]+\b", "", word)):
        return False
    return not re.match(r"(?:When|Whenever|At|If|As|Then|Choose|Until) .+ .+", word)


#: A power or toughness that an ability defines, and what is printed with it: "1+*".
STAR = re.compile(r"(?:(\d+)[+-])?\*(?:\+(\d+))?")
PREDEFINED = {"Treasure", "Food", "Clue", "Blood", "Map", "Gold", "Junk", "Lander", "Shard"}
COUNTERS = r"[+-]\d/[+-]\d|[a-z]+(?: strike)?"
PT = r"([+-])(\d+|X)/([+-])(\d+|X)"
MANA = r"(?:\{[^}]+\})+"
SELF = r"(?:~|it)"
#: Damage that is dealt to something, by whatever deals it.
DEALT_ONCE = (
    r"Damage\(source: \[\], to: \[.+\](?:, combat_only: true|, combat: (?:Some\()?\w+\)?)?\)"
)
#: "Whenever this deals combat damage", whatever it is dealt to: once for each that deals it. [CR 603.2c]
DEALS_ONCE = r"Damage\(source: \[(?:(?!\bto: ).)*\](?:, combat_only: true|, combat: Some\((?:true|false)\))?\)"
PLAYER = (
    r"(?:you|target player|target opponent|each player|each opponent|that player|its controller|"
    r"its owner|that creature's controller)"
)

#: Effects that bring up other objects, which a later "it" may be about.
OTHERS = ("Create(", "Search(", "Note(", "Sacrifice(who", "Discard(", "Draw(", "Mill(", "Reveal(",
          "May(", "MayPay(", "If(",
          *(f"Act(act: {a}" for a in ("Amass", "Connive", "EmpowerJace", "Endure", "Incubate", "Recruit")))  # fmt: skip


def brings_up_others(effect: str) -> bool:
    if effect.startswith(("May(", "If(")):
        # What may be done to a target, or is done to it under some condition, is about that alone.
        return any(o in effect for o in (*OTHERS, "Choose(") if o not in ("May(", "If("))
    return effect.startswith(OTHERS)


#: Effects after which a target isn't where it was.
LEAVES = ("Move(what: Target(", "Destroy(Target(", "DestroyForGood(Target(", "Counter(Target(",
          "ExileUntilLeaves(", "Act(act: Airbend, what: Target(")  # fmt: skip

#: Something is done to it, wherever it is by then.
ACTED_ON = (
    r"Lasting\(what: |PutCounters\(kind: \"[^\"]*\", (?:count: [^\"]+?, )?on: |MayPlay\(what: |"
    r"Attach\((?:what: (?:\w+|\w+\(\"?[\w ]+\"?\)), to: |to: |what: )|"
    r"(?:Tap|Untap|Destroy|Transform|Goad|RemoveFromCombat|Attacking|Now|CopyOf)\((?:of: )?|"
    r"(?:Sacrifice|Attack|Block|Damage|Spells|UntapInStep|Move)\([^\"]*?Among\(|Cast(?:Free|Paying)\((?:who: \w+(?:\(\"?[\w ]+\"?\))?, )?what: |Note\(what: "
)
WENT = re.compile(r'(?<!\w)Move\(what: (Slot\("[^"]+"\)|This), to: (Battlefield|Exile|Graveyard)')


def ends_at(s: str, i: int) -> int:
    """Where the bracket closes that opens at `i` or after it."""
    depth = 0
    for m in re.compile(r'"[^"]*"|[(\[)\]]').finditer(s, i):
        depth += (m[0] in ("(", "[")) - (m[0] in (")", "]"))
        if not depth and m[0] in (")", "]"):
            return m.start()
    return len(s)


def not_done(s: str, i: int) -> list[tuple[int, int]]:
    """What isn't done if that at `i` is: the `or_else` of all that it is in."""
    out = []
    for m in re.finditer(r"(?<!\w)(?:If|May|MayPay)\(", s[:i]):
        end = ends_at(s, m.start())
        if end < i:
            continue
        for o in re.finditer(r", or_else: (?=\[)", s[m.start() : end]):
            a = m.start() + o.start()
            inner = s[m.end() : a]
            if a > i and len(re.findall(r"[(\[]", inner)) == len(re.findall(r"[)\]]", inner)):
                out.append((a, ends_at(s, a)))
    return out


def found_again(effects: str) -> str:
    """What was moved is another object by then, so what is done to it afterwards has to be about
    what it has become. [CR 400.7, 400.7k]"""
    at = 0
    while m := WENT.search(effects, at):
        at = m.end()
        end = ends_at(effects, m.start())
        named = re.search(r', slot: ("[^"]+")$', effects[m.start() : end])
        ref, old = m[1], m[1][5:-1]
        if named and named[1] in (old, '"kept"'):
            continue
        skip = not_done(effects, m.start())
        later = [
            (d.start(), ends_at(effects, d.start())) for d in re.finditer(r"Delayed\(", effects)
        ]
        here = []
        for x in re.finditer(
            rf"(?:{ACTED_ON}|(?P<move>Move\(what: ))(?:Those\()?{re.escape(ref)}(?!\w)", effects
        ):
            if x.start() < end or any(a < x.start() < b for a, b in skip):
                continue
            if any(a < m.start() < b < x.start() for a, b in later):
                continue  # It will be moved only after that.
            then = any(a < x.start() < b for a, b in later)
            if (
                (ref == "This" or named)
                and not (x["move"] and then)
                and (x["move"] or ref == "This")
            ):
                continue  # It may not have been moved, or that is about what it was.
            if x["move"] and effects.startswith(", [In(Library)", x.end()):
                continue  # Only if it wasn't.
            if x["move"] and not then:
                if f"Note(what: Each([]), slot: {old})" in effects[end : x.start()]:
                    continue
                if ref != "This" and not named:
                    continue  # `triggers_moved` gives what it has become a name.
                raise Refused(f"whether {ref} has been moved")
            here.append(x.end())
        if not here:
            continue
        again = effects.find(f"Note(what: Each([]), slot: {old})", end)
        if again > 0:
            here = [x for x in here if x < again]  # What is called that from there on is another.
            if not here:
                continue
        rest = effects[end:]
        if f"slot: {old}" in rest:
            raise Refused(f"which {ref} that is")
        if named or ref == "This" or f"Not(Among({ref}))" in rest:
            name = named[1] if named else '"it now"'
            for i in reversed(here):
                effects = effects[: i - len(ref)] + f"Slot({name})" + effects[i:]
        else:
            name = old
        if not named:
            effects = f"{effects[:end]}, slot: {name}{effects[end:]}"
    return effects


#: What a condition is that has gone to `Text.provided`: a fact about the event, which nothing changes
#: later, so that it isn't asked again as the ability resolves.
SETTLED = "SETTLED"

Rule = Callable[["Text", "re.Match[str]"], list[str]]
EFFECTS: list[tuple[re.Pattern[str], Rule]] = []
FITTING = Finder(EFFECTS)


def rule(pattern: str) -> Callable[[Rule], Rule]:
    compiled = re.compile(pattern)

    def add(f: Rule) -> Rule:
        EFFECTS.append((compiled, f))
        return f

    return add


def found_for_each(gone: str, like: str, *, may: bool, tapped: bool) -> list[str]:
    """Everybody searches once, all at the same time, for as many cards as things of theirs are gone.
    [CR 608.2e, 701.23h, 701.23i]"""
    many = f'Count(Those({gone}, [ControlledBy(Slot("them"))]))'
    who = f"Controller({gone})"
    how, searched = ('optional: "searched", ', 'Slot("searched")') if may else ("", who)
    return [
        f'Search(who: {who}, {how}what: {like}, max: {many}, slot: "found")',
        f'Move(what: Slot("found"), to: Battlefield, under: Owner{", tapped: true" if tapped else ""})',
        f"Shuffle(who: {searched})",
    ]


#: Only one player at a time can decide something. `rules/persons.py` knows how all of them do.
ONE_DECIDES = re.compile(
    r"\b(?:Choose|ChooseWord|ChooseNumber|May|MayPay|AddManaOf)\("
    r"(?:must: true, )?who: (?:Players|Opponents|OpponentsOf|All|Each)\b"
)

#: Rules that take a clause apart into others, tried where no rule knows it as a whole.
LAST: list[tuple[re.Pattern[str], Rule]] = []
LAST_FITTING = Finder(LAST)


def last_rule(pattern: str) -> Callable[[Rule], Rule]:
    """Like `rule`, but tried after all others."""
    compiled = re.compile(pattern)

    def add(f: Rule) -> Rule:
        LAST.append((compiled, f))
        return f

    return add


#: What players do.
VERBS = re.findall(
    r"\w+",
    """add discard sacrifice create lose gain mill exile put return tap untap reveal pay choose
    get become take skip surveil investigate proliferate cast play look destroy flip roll vote
    separate manifest cloak control win populate attach move remove distribute double exchange
    repeat incubate amass learn discover venture goad detain face transform regenerate note own
    copy scry search draw shuffle counter end bolster support clash explore connive blight
    fateseal airbend earthbend prevent start skip pass turn""",
)
#: "Draw a card", without who does it.
DO_IT = re.compile(rf"(?:{'|'.join(VERBS)})\b")
#: Several players each decide, and what they do then doesn't show that any more.
ALL_MAY = re.compile(r"(?:then )?(?:each|any) [\w ]+? may ", re.I)

#: What can go on after a comma: one more thing that the same player does.
LISTED = re.compile(r"(?:reveal|put|exile|attach|shuffle|discard|draw|lose|gain|return)(?:e?s)? ")

#: Called with every clause that was read and what it means, to remember what the next one can refer to.
AFTER: list[Callable[[Text, str, list[str]], None]] = []
#: Called with the words of an event and of what happens then, to say what the second can refer to.
AFTER_EVENT: list[Callable[[Text, str, str], None]] = []
#: Given effects and those after them, they add the slots that the later ones refer to.
NAMED_LATER: list[Callable[[list[str], list[str]], list[str]]] = []
#: Given all that an ability does, they put it into the form that the engine has for it.
FINISH: list[Callable[[Text, list[str]], list[str]]] = []
#: Given the abilities of a card, they add what one of them has to remember for another.
TOGETHER: list[Callable[[Parser, list[str]], list[str]]] = []
#: The same for all abilities of a face, also those of chapters and levels.
OF_FACE: list[Callable[[Parser, list[str]], list[str]]] = []

#: What the modules in `mtg_cards/rules` add to the methods of `Text`: by the name of a method, patterns
#: and what they mean. They are tried where the method itself refuses.
MORE: dict[str, list[tuple[re.Pattern[str], Callable[..., Any]]]] = {"says": [], "subject": []}
SAYS_FITTING, SUBJECTS_FITTING = Finder(MORE["says"]), Finder(MORE["subject"])


def more(method: str, pattern: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """More that a method of `Text` or `Parser` understands: `@more("event", r"you win a clash")`. The
    function gets what the method was called on and the match, and gives what the method gives.
    It can raise `Refused`. What it changes in a `Text` is kept only if it doesn't.

    A function for "filters" can ask for the zone as well, with a third parameter. Two that aren't
    methods are open, too: "subject", for what a static ability is about (as `those`), and "says",
    for what is said about it: `f(t, m, out, own, number_of)` adds to a `Said`. "Quality" is what
    protection and hexproof can be from: `f(p, m)` as `other_quality`."""
    compiled = re.compile(pattern)

    def add(f: Callable[..., Any]) -> Callable[..., Any]:
        MORE.setdefault(method, []).append((compiled, f))
        return f

    return add


@cache
def takes_more(f: Callable[..., Any]) -> bool:
    return len(signature(f).parameters) > 2


def open_to_more[Method: Callable[..., Any]](method: Method) -> Method:
    name = method.__name__
    rules = Finder(MORE.setdefault(name, []))

    @wraps(method)
    def tried(self: Any, p: str, *args: Any, **kwargs: Any) -> Any:
        before = self.__dict__.copy()
        try:
            return method(self, p, *args, **kwargs)
        except Refused as e:
            more_args = args or (None,)
            for m, f in rules.fits(p):
                state = self
                if isinstance(self, Text):
                    state = object.__new__(Text)
                    state.__dict__.update(before)
                    state = state.copy()
                try:
                    found = f(state, m, *more_args) if takes_more(f) else f(state, m)
                except Refused:
                    continue
                if state is not self:
                    self.__dict__.update(state.__dict__)
                return found
            raise e

    return cast(Method, tried)


#: Stands for something that isn't the same for each card, and is kept for each of them.
OF_THE_CARD: Any = object()


def remembered[Method: Callable[..., Any]](method: Method) -> Method:
    """A method of `Text` that is worked out only once for the same text, if all that was read before is the
    same, too. Taking a text apart in every possible way comes by the same pieces again and again."""
    name = method.__name__
    #: These change nothing if they refuse.
    tries = name in ("effects", "clause")

    @wraps(method)
    def tried(self: Text, p: str, *args: Any, **kwargs: Any) -> Any:
        card = self.cards.__dict__
        memory, now = card["memory"], card["now"]
        if kwargs or now["holes"] is not None:  # The holes of a draft are noted elsewhere.
            return method(self, p, *args, **kwargs)
        key: Any = (name, p, args, self.key())
        try:
            kept = memory.get(key)
        except TypeError:  # A rule gave a `Text` something that can't be looked up.
            return method(self, p, *args)
        if kept is OF_THE_CARD:
            Card.asked += 1  # For whatever this is a part of.
            key = (key, self.cards.key())
            kept = memory.get(key)
        if kept is None:
            asked, changes = Card.asked, card["changes"]
            failed = None
            try:
                found = method(self, p, *args)
            except Refused as e:
                found, failed = None, e.args
            if card["changes"] == changes:
                state = None
                if failed is None or not tries:
                    state = self.state()
                    del state["cards"]
                kept = found.copy() if found.__class__ is list else found, failed, state
                if len(memory) >= KEPT:
                    memory.clear()
                if Card.asked != asked and len(key) == 4:
                    memory[key] = OF_THE_CARD
                    key = (key, self.cards.key())
                memory[key] = kept
        else:
            found, failed, state = kept
            if state is not None:
                self.__dict__.update(state)
                self.__dict__.update(self.state())
            found = found.copy() if found.__class__ is list else found
        if failed is not None:
            raise Refused(*failed)
        return found

    return cast(Method, tried)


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


def not_each(ability: str) -> str:
    """In the numbers of a `Lasting`, "it" is each object that it changes. If it is what was chosen or
    moved before ("for each card discarded this way"), that is kept under another name."""
    out, at = "", 0
    for m in re.finditer(r"\bLasting\(", ability):
        depth, end = 0, m.start()
        for end in range(m.end() - 1, len(ability)):
            depth += (ability[end] in "([") - (ability[end] in ")]")
            if not depth:
                break
        whole = ability[m.start() : end + 1]
        what, _, does = whole.partition(", does: ")
        size = re.search(r"\b(?:Boost|Base)\(", does)
        if (
            m.start() < at
            or not size
            or 'slot: "it"' not in ability[: m.start()]
            or 'Slot("it")' in what
        ):
            continue
        depth = 0
        for end in range(size.end() - 1, len(does)):
            depth += (does[end] in "([") - (does[end] in ")]")
            if not depth:
                break
        numbers = does[size.start() : end + 1]
        if 'Slot("it")' not in numbers or "All(" in what and "Count(" not in numbers:
            continue
        kept = whole.replace(numbers, numbers.replace('Slot("it")', 'Slot("it before")'))
        out += f'{ability[at : m.start()]}Note(what: Slot("it"), slot: "it before"), {kept}'
        at = m.start() + len(whole)
    return out + ability[at:]


def listing(items: Iterable[str]) -> str:
    return "[" + ", ".join(items) + "]"


def both(conditions: list[str]) -> str:
    return conditions[0] if len(conditions) == 1 else f"AllOf({listing(conditions)})"


def static_subject(text: str) -> str | None:
    """What "it" is in the rest of a sentence that begins like this."""
    if re.match(r"~('s)? ", text):
        return "This"
    if re.match(r"(?:[Ee]nchanted|[Ee]quipped) \w+('s)? ", text):
        return "Host(This)"
    return None


def how_many(event: str) -> str:
    """How several of them are counted: one source is one, however often it deals damage. [CR 608.2i]"""
    return "HowMany" if re.match(r"Damage\(source: \[[^\]]", event) else "HowOften"


def one_of(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"OneOf({listing(items)})"


def all_of(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"AllOf({listing(items)})"


#: This is put into a graveyard, or it or another is.
DIED = re.compile(r"Moves\(what: \[This\], from: Battlefield")
DIES = re.compile(r"Moves\(what: \[.*\], from: Battlefield, to: Graveyard\)$")

#: Cards whose name their text says only as a verb: "Exile target nonwhite attacking creature".
VERB_NAMES = {"Exile", "Regenerate"}
#: "If enchanted creature is untapped, tap it": nothing else has been mentioned.
OF_THE_HOST = re.compile(
    r"if (?:enchanted|equipped) (?:creature|permanent|land|artifact) (?:is|isn't|has|doesn't have) "
    r"(?:(?!\b(?:you|~|a|an|creatures?|player|opponent)\b)[^,])+, "
)

#: What can only be done to something on the battlefield.
ON_THE_DEAD = r"((?:PutCounters\([^()]*on|Lasting\(what): )Triggering\b"
#: Subtypes of something that needn't be a creature.
NO_CREATURES = re.compile(
    r"\b(?:Equipment|Vehicle|Aura|Saga|Curse|Shrine|Spacecraft|Treasure|Food|Clue|Blood|Map|Class|Case|Room)s?\b"
)


def words(text: str) -> list[str]:
    """The parts of "a, b, or c" and "a and b"."""
    # "Protection from red and from blue" is one of them.
    return re.split(r",? (?:and/or|or|and) (?!from )|, (?!(?:and )?from )", text)


SAID_OF_ALL = re.compile(
    r" (?:from a (?P<graveyard>single) graveyard|controlled by (?P<players>different players|the same (?:player|opponent))|"
    r"with total (?P<total>power|toughness|mana value) (?:(?P<n>X|\d+) or less|less than or equal to (?P<value>.+?)(?= from | in | onto |$))|"
    r"(?:with|that (?:each )?have) different (?P<different>names|powers|toughnesses|mana values)|"
    r"that each have a different (?P<each>mana value|power) (?=(?:X|\d+) or less)|"
    r"that (?:each )?share a (?P<share>creature type|land type|card type|color)(?! with)|"
    r"with the same (?P<same>name|power|toughness|mana value)(?! as))"
)


def as_a_whole(t: Text, p: str) -> tuple[str, list[str]]:
    """Takes out what is said about several things together, and not about each of them: "from a
    single graveyard", "with total mana value 4 or less", "with different names"."""
    stat = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue",
            "powers": "Power", "toughnesses": "Toughness", "mana values": "ManaValue"}  # fmt: skip
    out: list[str] = []
    while m := SAID_OF_ALL.search(p):
        instead = ""
        if m["graveyard"]:
            out.append("SamePlayer")
            instead = " from a graveyard"
        elif m["players"]:
            out.append("DifferentPlayers" if "different" in m["players"] else "SamePlayer")
            instead = " an opponent controls" if "opponent" in m["players"] else ""
        elif m["total"]:
            most = t.amount(m["n"]) if m["n"] else t.value(m["value"])
            out.append(f"Total({stat[m['total']]}, Le, {most})")
        elif m["different"] == "names":
            out.append("DifferentNames")
        elif m["different"]:
            out.append(f"Different({stat[m['different']]})")
        elif m["each"]:
            out.append(f"Different({stat[m['each']]})")
            instead = f" with {m['each']} "
        elif m["share"]:
            out.append("Share" + m["share"].title().replace(" ", ""))
        else:
            out.append("SameName" if m["same"] == "name" else f"Same({stat[m['same']]})")
        p = p[: m.start()] + instead + p[m.end() :]
    return p, out


#: The name that a mode can have.
MODE_NAME = r"^[A-Z][\w' ,!-]+ — "

#: Forms of modal texts: what the head and the modes mean together, as a whole body. [CR 700.2]
MODAL: list[Callable[[Text, str, list[str]], str | None]] = []

#: How many modes are chosen, as the first parts of `Modes`, for a head and so many modes.
HOW_MANY: list[Callable[[Text, str, int], str | None]] = []


@dataclass
class Text(State):
    """What has been read of one spell or ability."""

    cards: Parser
    targets: list[str] = field(default_factory=list)
    #: Whether each target is a player.
    players: list[bool] = field(default_factory=list)
    #: What "it" and "that player" are, if there is no target.
    it: str | None = None
    that_player: str | None = None
    #: What else took part in the event, which is what "that creature" means if "it" is this.
    that_other: str | None = None
    #: What an event says is so as it happens, without an "if".
    provided: list[str] = field(default_factory=list)
    #: "One or more": what happens at once makes it trigger once.
    together: bool = False
    by_player: bool = False  # What is `together` is so for each player.
    #: Where the ability has to work, if not on the battlefield.
    works_in: str | None = None
    #: Whether what is being read can say that: "if this card is in your graveyard".
    can_say_where: bool = False
    #: Whether what is being read is asked about an event, and may be a fact about it: `SETTLED`.
    can_settle: bool = False
    #: What limits how often it triggers, if the event says so.
    per_turn: bool = False
    #: "It" has changed zones, so where it is now has to be asked for.
    moved: bool = False
    #: This object has changed zones: the effects before moved it, or it is an Aura and enchanted
    #: creature has left the battlefield, so it has too before anything resolves.
    this_left: bool = False
    #: Something else has been mentioned since, which "it" could mean: a token, a card found.
    unclear: bool = False
    #: A target has changed zones, so "it" may be a new object. [CR 400.7]
    gone: bool = False
    #: Who did what the clause before says: "you draw a card and lose 1 life".
    subject: str | None = None
    #: What "that much" is, in what is said right after the event.
    much: str | None = None
    has_x: bool = False
    used_x: bool = False
    spell: bool = False
    #: The cost of this spell is being found out, so that it isn't cast yet.
    cast_later: bool = False
    slots: int = 0
    #: Something has been said before this clause.
    begun: bool = False
    #: What "those creatures" are, if they aren't targets.
    group: str | None = None
    #: The kind of counters of which any number was removed as a cost: that many are X.
    removed: str | None = None
    #: Whether those were all there were.
    all_removed: bool = False
    #: What this sentence is about, for "and can attack this turn".
    same: str | None = None
    #: "One" or "many", if `MADE` is what was just made, or put onto the battlefield.
    made: str | None = None
    #: The objects that the last sentence was about.
    last: set[str] | None = None
    #: The objects that the last effect was about, if they are all of a kind.
    they: str | None = None
    #: How often a keyword was chosen.
    choices: int = 0
    #: The slots of the words that this has chosen: "color", "type".
    chose: list[str] = field(default_factory=list)
    #: What else has been decided, and where that is: {"roll": "one"} once a die has been rolled.
    notes: dict[str, str] = field(default_factory=dict)
    #: What it triggers on, if it does.
    when: str = ""
    #: The kind of counters that an effect has just removed, if later ones ask how many.
    taken: str | None = None
    #: What was done to `Slot("done")`, and whether those still there have to be left out.
    done: tuple[str, bool, str] | None = None
    #: "Those creatures" that were noted.
    these: str | None = None
    #: The target that was "exiled" or "returned", for "the creature exiled this way".
    acted: dict[str, str] = field(default_factory=dict)
    #: The one object that a static ability is about.
    about: str | None = None
    #: The cards that were looked at, found, or moved: see `rules/library.py`.
    seen: Any = None
    #: Whether somebody else can be the subject of only one sentence, see `rules/persons.py`.
    alone: bool = False
    #: What the cost was paid with: "sacrificed", for "the sacrificed creature", and that cost.
    paid_for: dict[str, str] = field(default_factory=dict)
    #: What some words are certain to mean: "that creature", which was just sacrificed or exiled.
    known_as: dict[str, str] = field(default_factory=dict)

    def copy(self) -> Text:
        """To try something: `t.__dict__.update(tried.__dict__)` if it went well."""
        new = object.__new__(type(self))
        new.__dict__ = self.state()
        return new

    __copy__ = copy

    def __deepcopy__(self, memo: object) -> Text:
        return self.copy()

    # ---- What things are ----

    def chosen(self, word: str, that: bool = False) -> str:
        """The slot of "the chosen type", which this text chose, or the card as it entered. With
        `that`, it is "that type", which has to be from this text. [CR 607.2d]"""
        slot = word.rpartition(" ")[2]
        here = [c for c in self.chose if c.rpartition(" ")[2] == slot]
        if not here and not that:
            here = [c for c in self.cards.chosen_entering() if c.rpartition(" ")[2] == slot]
        # "The chosen creature type" could be one of several.
        if " " in word:
            here = [c for c in here if c == word or (slot == "type" and c.endswith(word))]
        if len(here) != 1:
            raise Refused(f"the chosen {word}")
        return slot

    @open_to_more
    def filters(self, phrase: str, zone: str | None = None) -> list[str]:
        """What a description means: "nonblack creature you control"."""
        if m := re.fullmatch(CHOSEN, phrase.strip()):
            one = f'Chosen("{self.chosen(m[4], m[3] != "the chosen")}")'
            return [*self.filters(m[1] + m[5], zone), f"Not({one})" if m[2] else one]
        out: list[str] = []
        creatures: list[list[str]] = []
        p = phrase.strip()
        # Where it is, or whose.
        while True:
            if not (fitting := SUFFIXES_FITTING.fits(p)):
                break
            fit, means = fitting[0]
            p = fit[1]
            found = means(fit) if callable(means) else means
            out = [*found, *out]
            if "In(" in found[0]:
                zone = "card"
            if re.match(r"Has\(|Not\(Has\(|Power|Toughness", found[0]) and re.search(
                r" (?:or|and) ", p
            ):
                creatures.append(found)
                out = out[len(found) :]
        if m := re.fullmatch(r"(?:(.+) )?tokens?", p):
            if zone == "card":
                raise Refused(f"which zone: {phrase!r}")
            return [*(self.noun(m[1]) if m[1] else []), "Token", *out]
        card = re.fullmatch(r"(?:(.+) )?cards?", p)
        if bool(card) != (zone == "card"):
            raise Refused(f"which zone: {phrase!r}")
        if card:
            if card[1] is None:
                return out
            p = card[1]
        kinds = self.noun(p, bool(card))
        if creatures:
            return [*only_the_last(kinds, [f for found in creatures[::-1] for f in found]), *out]
        return [*kinds, *out]

    def other_is_this(self) -> bool:
        """Whether "another creature" is one other than this. If the event is about a creature that
        is still there, it could be other than that one."""
        gone = r"(?:Casts|Sacrifices|Discards)\(|Moves\(.*from: Battlefield"
        no_creature = r"Moves\(what: \[Type\((?:Land|Artifact|Enchantment)\), ControlledBy\(You\)\]"
        return self.it in (None, "This") or (
            self.it == "Triggering" and bool(re.match(f"{gone}|{no_creature}", self.when))
        )

    def other_than(self, noun: str) -> str:
        """In a static ability about other objects than its source: "Enchanted creature gets +2/+2 for
        each other enchantment" is about what isn't this Aura, "for each other creature" isn't."""
        if re.search(r"\b(?:creatures?|[A-Z](?!ura|quip)[a-z]+)\b", noun):
            return f"Not(Among({self.about}))"
        if re.match(r"(?:enchantment|Aura|Equipment)s?\b", noun) and self.about == "Host(This)":
            return "Other"
        raise Refused("other than which")

    def by_host(self) -> bool:
        """Whether this happens when the enchanted or equipped creature does something."""
        return self.it == "Triggering" and bool(
            re.match(r"(?:Attacks|Moves)\(what: \[Among\(Host", self.when or "")
        )

    def one_other(self) -> bool:
        """Whether "each other creature", in what a spell says, is each but its only target."""
        return (
            self.spell
            and self.it is self.that_other is self.made is None
            and len(self.targets) == 1
            and "ax: " not in self.targets[0]
            and "Type(" in self.targets[0]
        )

    def noun(self, p: str, card: bool = False) -> list[str]:
        front: list[str] = []
        types = SPELL_TYPES if card else TYPES
        if p.startswith("attacking or blocking "):
            front.append("OneOf([Attacking, Blocking])")
            p = p.removeprefix("attacking or blocking ")
        p = p.replace(" and/or ", " or ")
        if card and (m := re.fullmatch(r"([A-Z]\w+ or [A-Z]\w+) permanents?", p)):
            # Both of them have to be permanent cards.
            return [*self.noun(m[1], card), "Not(OneOf([Type(Instant), Type(Sorcery)]))"]
        if m := re.fullmatch(rf"({'|'.join(COLORS)}) or ({'|'.join(COLORS)}) (.+)", p):
            front.append(f"OneOf([Color({COLORS[m[1]]}), Color({COLORS[m[2]]})])")
            p = m[3]
        elif m := re.fullmatch(rf"({'|'.join(COLORS)}) or (artifact|enchantment) (creatures?)", p):
            # "Black" says something about a creature, so both do. "Tapped artifact or creature"
            # is another matter.
            front.append(f"OneOf([Color({COLORS[m[1]]}), {TYPES[m[2]]}])")
            p = m[3]
        elif each := self.each_its_own(p, card):
            return each
        while True:
            word, _, rest = p.partition(" ")
            low = word.lower().rstrip(",")
            f = self.adjective(low) or self.with_attached(low, rest)
            if f is None or not rest:
                break
            if f == "Other" and not self.targets and self.by_host():
                f = "Not(Among(Triggering))"  # Than the enchanted creature, not than the Aura.
            if f == "Other" and self.spell and self.made and not self.targets:
                f = f"Not(Among({MADE}))"
            if f == "Other" and self.one_other():
                f = "Not(Among(Target(0)))"  # A spell isn't one of them itself.
            this = self.other_is_this() and not (card and self.it == "Triggering")
            if f == "Other" and self.about in ("Triggering", "Host(This)"):
                f = self.other_than(rest)
            if f == "Other" and (self.spell or self.targets or not this):
                raise Refused("other than which")
            front.append(f)
            p = rest
            if re.match(r"(?:or|and) ", p):
                raise Refused(f"adjectives {p!r}")
        parts = words(p)
        kinds = [self.kind(x, types, card) for x in parts]
        # "Tapped artifact or creature": is the creature tapped? "Another" and "other" are clear.
        # "Red instant or sorcery": there is nothing else that both words could belong to.
        both = {x.lower() for x in parts} <= {"instant", "instants", "sorcery", "sorceries"}
        clear = r"Other$|Colorless$|Multicolored$|Color\(" if both else r"Other$"
        if len(parts) > 1 and not all(re.match(clear, f) for f in front):
            raise Refused(f"what goes with what: {p!r}")
        if len(kinds) > 1:
            if "" in kinds:
                raise Refused(p)
            if (
                p[:1].isupper()
                and (last := re.fullmatch(r"(Type\(Creature\)); Subtype.*", kinds[-1]))
                and all(re.fullmatch(r"Subtype\(.*", k) for k in kinds[:-1])
                and not NO_CREATURES.search(p)
            ):
                # "Angel, Demon, or Dragon creature": each of them has to be a creature.
                kinds = [f"{last[1]}; {k}" for k in kinds[:-1]] + [kinds[-1]]
            permanent = "; " + self.kind("permanent", types, True)
            if kinds[-1].endswith(permanent):
                # "Bird and/or Cleric permanent cards": neither may be an instant.
                if not all(re.fullmatch(r"Subtype\(.*", k) for k in kinds[:-1]):
                    raise Refused(p)
                kinds = [k + permanent for k in kinds[:-1]] + [kinds[-1]]
            return [one_of([all_of(k.split("; ")) for k in kinds]), *front]
        main = [k for k in kinds[0].split("; ") if k]
        if not main and any(f.startswith("Among(Host(All(") for f in front):
            # "Enchanted permanent": a player can be enchanted, too, but isn't a permanent.
            main = ["In(Battlefield)"]
        return [*main, *front]

    def each_its_own(self, p: str, card: bool) -> list[str] | None:
        """ "Artifact or nonbasic land", "legendary artifact or legendary creature": all that says
        something of its own, if it is clear what goes with what. And "red or green" cards."""
        parts = words(p)
        if len(parts) < 2 or re.match(r"(?:other|another) ", p):
            return None
        # "Noncreature, nonland permanent" is one kind that is both.
        if not re.search(r", (?:and/or|or|and) " if ", " in p else r" (?:and/or|or|and) ", p):
            return None
        first = [x.partition(" ") for x in parts]
        own = [bool(rest) and self.adjective(w.lower()) is not None for w, _, rest in first]
        if any(own):
            if not all(own[own.index(True) :]):
                return None  # "Tapped artifact or creature": is the creature tapped?
            alone = [self.adjective(w.lower()) for w, _, rest in first if not rest]
            if any(alone):
                # "Red, white, or black creature": whatever its color is, it is a creature.
                if not all(alone) or own.index(True) != len(parts) - 1:
                    return None
                word, _, noun = first[-1]
                last = str(self.adjective(word.lower()))
                return [*self.noun(noun, card), one_of([*map(str, alone), last])]
        elif not (card and " " not in "".join(parts) and any(map(self.adjective, parts))):
            return None
        return [one_of([all_of(self.noun(x, card)) for x in parts])]

    def kind(self, p: str, types: dict[str, str], card: bool) -> str:
        """One noun, perhaps with a subtype before it. Several filters are joined by "; "."""
        if p in ("permanent", "permanents"):
            return "Not(OneOf([Type(Instant), Type(Sorcery)]))" if card else ""
        if card and re.fullmatch(r"[A-Z]\S+ permanents?", p):
            # "A Dragon permanent card", which could be a creature or a Saga.
            return f"{self.subtype(p.split()[0])}; {self.kind('permanent', types, card)}"
        low = p.lower()
        if low in ("commander", "commanders") and not card:
            return "Commander"
        for t, f in types.items():
            plural = "sorceries" if t == "sorcery" else "batt" + "les" if t == "battle" else t + "s"
            if low in (t, plural) and p[0].islower():
                return f
            for form in (t, plural):
                if p.endswith(" " + form):
                    before = p.removesuffix(" " + form)
                    return f"{f}; {types.get(before) or self.subtype(before)}"
        if card and p[0].isupper() and (m := re.fullmatch(r"(.+) permanents?", p)):
            return f"Not(OneOf([Type(Instant), Type(Sorcery)])); {self.subtype(m[1])}"
        # Of permanents, "target tapped" says too little. A spell can be just "blue".
        if card and low != "other" and (alone := self.adjective(low)):
            return alone
        return self.subtype(p)

    def subtype(self, p: str) -> str:
        if not p[:1].isupper():
            raise Refused(f"noun {p!r}")
        forms = [{"Mice": "Mouse", "Oxen": "Ox", "Pegasi": "Pegasus"}.get(p, p)]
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

    def with_attached(self, word: str, rest: str) -> str | None:
        """ "Enchanted creatures you control": any, and not the one that this is attached to."""
        kind = {"enchanted": "Aura", "equipped": "Equipment"}.get(word)
        if not kind:
            return None
        its_own = re.search(r"^(?:Enchant|Equip)\b", self.cards.about, re.M)
        if its_own and not re.match(r"[a-z]+s\b", rest):
            raise Refused(f"which one is {word}")
        return f'Among(Host(All([Subtype("{kind}")])))'

    def adjective(self, w: str) -> str | None:
        if w in COLORS:
            return f"Color({COLORS[w]})"
        if w in SUPERTYPES:
            return f"Supertype({SUPERTYPES[w]})"
        plain = {
            "colorless": "Colorless", "multicolored": "Multicolored", "tapped": "Tapped",
            "untapped": "Untapped", "attacking": "Attacking", "blocking": "Blocking",
            "other": "Other", "another": "Other", "historic": "Historic", "token": "Token",
            "double-faced": "DoubleFaced",
            "modified": "Modified", "commander": "Commander", "goaded": "Goaded",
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

    @open_to_more
    def target(self, phrase: str) -> str:
        """Announce a target: "target creature", "up to two target lands"."""
        said = phrase.lower()
        phrase, together = as_a_whole(self, phrase)
        about = self.cards.about.lower()
        if together and re.search(r"\btarget [^.]*\band $", about[: max(about.find(said), 0)]):
            raise Refused(f"which of the targets: {said!r}")
        phrase = re.sub(r"^any number of ", "up to 99 ", phrase)
        some = re.match(
            r"(?:one or (two|more)|one, two, or (three)) (?=(?:other )?target )", phrase
        )
        if some:
            phrase = f"{ {'more': '99'}.get(some[1], some[1] or some[2]) } {phrase[some.end() :]}"
        m = re.fullmatch(rf"(?:(up to )?({NUM}) )?(other |another )?target (.+)", phrase)
        if not m:
            raise Refused(f"target {phrase!r}")
        what, player = self.target_filters(m[4], plural=bool(m[2]) and m[2] != "one")
        if m[3] and self.spell and len(self.targets) == 1 and self.players == [False]:
            if "max" in self.targets[0]:
                raise Refused("other than which")
            what.append("Not(Among(Target(0)))")
        elif m[3] and not self.targets and self.by_host():
            what.append("Not(Among(Triggering))")
        elif (
            m[3]
            and not self.targets
            and self.it == "Triggering"
            and DIES.search(self.when or "")
            and "In(Graveyard)" in what
        ):
            what.append("Not(Among(Now(Triggering)))")  # Than the card of the one that died.
        elif m[3]:
            if self.targets or self.spell or not self.other_is_this():
                raise Refused("other than which")
            if self.it == "Triggering" and re.search(r"In\((?!Stack)", str(what)):
                if not re.search(r"Moves\(.*to: Graveyard\)$", self.when):
                    raise Refused("other than which")
                what.append("Not(Among(Now(Triggering)))")  # The card of what has just died.
            else:
                what.append("Other")
        limits = ""
        if m[2]:
            n = number(m[2])
            if n == "X":
                self.x()
            limits += ", min: N(0)" if m[1] else ", min: N(1)" if some else count(m[2], "min")
            limits += count(m[2], "max")
        if together:
            if not m[2] or m[2] == "one":
                raise Refused(phrase)
            limits += f", together: {listing(together)}"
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
        if m := re.fullmatch(
            r"(creature|permanent|nonland permanent) or spell|spell or ((?:nonland )?permanent)", p
        ):
            # Where nothing else is named, it would be the battlefield alone.
            there = ["In(Battlefield)", *self.filters(m[1] or m[2])]
            return [f"OneOf([{all_of(there)}, AllOf([In(Stack), Spell])])"], False
        if m := re.fullmatch(r"(?:(.+) )?spells?(?: with mana value (\d+) or (less|greater))?", p):
            out = ["In(Stack)", "Spell"]
            if m[1]:
                out += self.noun(m[1], card=True)
            if m[2]:
                out.append(f"ManaValue({'Le' if m[3] == 'less' else 'Ge'}, N({m[2]}))")
            return out, False
        return self.filters(p), False

    @open_to_more
    def thing(self, p: str) -> str:
        """The objects that an effect is about."""
        if p == "~":
            return "This"
        if p.startswith("the chosen ") and p in self.known_as:
            return self.known_as[p]
        if self.made == "one" and re.fullmatch(r"it|(?:that|the) (?:creature|permanent|token)", p):
            return MADE
        if self.made == "many" and re.fullmatch(r"they|them|(?:those|the) (?:creatures|tokens)", p):
            return MADE
        if self.they and p in ("they", "them", "those creatures", "those permanents"):
            return self.they
        if p in ("it", "that creature", "that permanent", "that land", "that artifact"):
            if self.gone and p not in self.known_as:
                raise Refused(f"where {p!r} is now")
            return self.pronoun(p)
        p = p.removeprefix("each of ") if p in ("each of them", "each of those creatures") else p
        if p in ("they", "them", "those creatures"):
            if self.group and not self.targets and not self.unclear:
                return self.group
            if len(self.targets) != 1 or "max" not in self.targets[0]:
                raise Refused(p)
            if self.gone or self.unclear:
                raise Refused(f"which ones are {p!r}, and where")
            return "Target(0)"
        if p in ("enchanted creature", "enchanted permanent", "equipped creature",
                 "enchanted land", "enchanted artifact"):  # fmt: skip
            if self.it:
                self.it, self.moved = "Host(This)", False
            return "Host(This)"
        if re.search(r"\btarget\b", p):
            found = self.target(p.removesuffix(" each") if "target creatures" in p else p)
            if self.players[-1]:
                raise Refused(f"object {p!r}")
            return found
        if m := re.fullmatch(r"(?:each|all) (.+)", p):
            return self.all_these(m[1])
        # "Creatures you control".
        if re.match(r"[a-zA-Z' -]+s\b.* control\b", p):
            return self.all_these(p)
        raise Refused(f"object {p!r}")

    def all_these(self, p: str) -> str:
        found = f"All({listing(self.filters(p))})"
        # Later there may be others like that, unless only what stays the same is asked for.
        same = re.sub(r'(?:Type|Subtype|Color|Supertype|ControlledBy|Not|OneOf)\(|"', "", found)
        self.unclear |= self.group is not None and self.group != found
        changes = re.search(r"Tapped|Untapped|EnteredNow|Modified|Attacking|Blocking", found)
        self.group = found if "(" not in same.removeprefix("All(") and not changes else None
        return found

    def pronoun(self, p: str) -> str:
        if p in self.known_as:
            return self.known_as[p]
        if self.unclear:
            raise Refused(f"which one is {p!r}")
        objects = [
            i for i, player in enumerate(self.players)
            if not player and not other_kind(p, self.targets[i])
        ]  # fmt: skip
        if not objects and p != "it" and self.that_other:
            return self.that_other
        if not objects and self.that_other and self.last and self.that_other in self.last:
            # "Tap that creature and it doesn't untap ...".
            if self.last != {self.that_other}:
                raise Refused("which one is 'it'")
            return self.that_other
        if objects:
            if len(objects) > 1 or "max" in self.targets[objects[0]]:
                raise Refused(f"which one is {p!r}")
            # "It" could be the source as well.
            cycled = self.when == "Does(act: Cycle, what: [This])"  # That card is away by then.
            if self.it and p == "it" and self.last != {f"Target({objects[0]})"} and not cycled:
                raise Refused("which one is 'it'")
            return f"Target({objects[0]})"
        if self.it is None or (p != "it" and self.it == "This"):
            raise Refused(f"what is {p!r}")
        if (
            p == "it"
            and self.it == "This"
            and self.last != {"This"}
            and any(re.search(r"AnyTarget|OneOf\(\[(?:Player|Opponent)", x) for x in self.targets)
        ):
            raise Refused("which one is 'it'")  # Perhaps the target, which can be a creature.
        return self.it

    def moving(self, p: str) -> str:
        """The same, for something that is to be moved."""
        if self.known_as.get(p) == "TriggeringOther":
            return "TriggeringOther"
        if self.known_as.get(p, "").startswith("Target(") and not self.gone:
            return self.known_as[p]
        if p in self.known_as and not p.startswith("the chosen "):
            raise Refused(f"where {p!r} is now")
        what = self.thing(p)
        if self.this_left and what == "This":
            return self.what_this_became()
        if self.moved and what == self.it:
            return f"Now({what})"
        if what == "This" and self.when.startswith("Moves(what: [Among(Host(This))], from:"):
            return "Now(This)"  # An Aura goes to the graveyard after what it enchanted. [CR 400.7f]
        return what

    def what_this_became(self) -> str:
        """An Aura whose creature has left is found only in the graveyard. [CR 400.7f, 603.6e]"""
        if "Moves(what: [Among(Host(This))], from: Battlefield" in self.when:
            return "Those(Now(This), [In(Graveyard)])"
        return "Now(This)"

    @open_to_more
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
            of = "that creature" if p.startswith("that") else "that one"
            who = f"Controller({self.pronoun(of)})"
        elif p == "its owner":
            who = f"Owner({self.pronoun('that one')})"
        else:
            raise Refused(f"player {p!r}")
        self.subject = who
        return who

    def x(self) -> str:
        if not self.has_x and "HasX" in self.when and self.when.startswith("Casts("):
            return "XOf(Triggering)"  # "Whenever you cast a spell with {X} in its mana cost".
        if not self.has_x and "X of" in self.notes:
            return 'Stored("X")'  # An earlier sentence said what it is.
        if not self.has_x:
            if self.when.startswith("Casts(who: You, what: [This]"):
                return "XOf(Triggering)"  # The one announced for that spell. [CR 107.3i]
            raise Refused("X isn't announced")
        self.used_x = True
        return "X"

    def amount(self, word: str) -> str:
        if word in ("that much", "that many"):
            if self.much is None:
                raise Refused(word)
            return self.much
        n = number(word)
        return self.x() if n == "X" else n

    @open_to_more
    def value(self, p: str) -> str:
        """ "The number of creatures you control"."""
        if p == "X":
            return self.x()
        if found := removed_value(self, p):
            return found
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
        if m := re.fullmatch(r"the number of times (?:this spell|~|it|he|she) was kicked", p):
            return 'TimesPaid("Kicker")'
        if m := re.fullmatch(r"the number of (.+)", p):
            if found := self.counted(m[1]):
                return found
            what = m[1].removesuffix(" on the battlefield")
            return f"Count(All({listing(self.filters(what))}))"
        if found := more_value(self, p):
            return found
        raise Refused(f"value {p!r}")

    @open_to_more
    def excepted(self, p: str) -> str:
        """What comes after "except" of a copy, which `rules.effects_copies` reads."""
        raise Refused(f"except {p!r}")

    @open_to_more
    def each(self, p: str) -> str:
        """What there is one of for each: "creature you control"."""
        if p in ("card in your hand", "card in your graveyard"):
            return self.value(p)
        if re.fullmatch(r"time (?:this spell|~|it|he|she) was kicked", p):
            return 'TimesPaid("Kicker")'
        if found := removed_value(self, p):
            return found
        if m := re.fullmatch(rf"({COUNTERS}) counter on ~", p):
            return f'Counters("{m[1]}", This)'
        if p == "creature it devoured" and "Devour" in self.cards.about:
            return 'Count(Linked("devoured"))'
        if found := self.counted(p):
            return found
        return f"Count(All({listing(self.filters(p.removesuffix(' on the battlefield')))}))"

    def counted(self, p: str) -> str | None:
        """How often something happened this turn: "creatures that died this turn"."""
        if m := re.fullmatch(r"creatures? that (crewed|saddled) (?:it|~) this turn", p):
            # Also those that have left since. [CR 608.2i]
            act = "Crew" if m[1] == "crewed" else "Saddle"
            return f"HowMany(when: Does(act: {act}, what: [Type(Creature)], to: [This]))"
        if m := re.fullmatch(r"creatures? that convoked (~|this spell|it)", p):
            # Those that have left the battlefield since have convoked it too. [CR 608.2i]
            if m[1] == "it" and self.the("it") != "This":
                raise Refused(p)
            return 'Count(PaidWith("Convoke"))'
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
        if m := re.fullmatch(
            r"(.+?) that entered(?: the battlefield)? under your control this turn", p
        ):
            return f"HowOften(when: {self.moved_then(m[1], 'to: Battlefield', True)})"
        return None

    def new_slot(self) -> str:
        self.slots += 1
        return "it" if self.slots == 1 else f"it {self.slots}"

    # ---- Effects ----

    @remembered
    def effects(self, text: str, new: bool = True) -> list[str]:
        """All of this, or nothing."""
        text = text.strip()
        if " this way" in text and (twice := done_twice(text)):
            raise Refused(f"which of them were {twice} this way: {text!r}")
        failed = Refused(f"clause {text!r}")
        ends = [
            m for m in re.finditer(r"\.(?: |$)|, then |, and | and |(?<=[.\"]) |, |(?<=\")$", text)
        ]
        fresh: Text | None = None
        for m in reversed(ends):
            clause, sep, rest = text[: m.start()], m[0], text[m.end() :]
            if clause.count('"') % 2:
                continue  # Within an ability that something gets.
            if sep in (", ",) and not rest:
                continue
            state = fresh or self.copy()
            fresh = state
            try:
                if sep.startswith((",", " and")) and re.search(r"\binstead\b|\b[Uu]nless ", clause):
                    raise Refused(clause)  # The rest would happen in either case.
                if sep != ". " and rest and re.search(r"\b[Ww]hen (?:you|they) do, ", clause):
                    raise Refused(text)  # All of that comes later.
                if (
                    sep not in (". ", ".", " ")
                    and rest
                    and re.match(
                        r"[Ii]f |[Oo]therwise, |[Aa]t (?:the beginning|end|this turn's) ", clause
                    )
                ):
                    raise Refused(text)  # All of it is done only if that is so.
                if sep.startswith((",", " and")) and re.match(
                    r"(?:If|When|Otherwise|if|when)\b", clause.rpartition(". ")[2]
                ):
                    raise Refused(clause)  # So would it here.
                if sep.startswith((",", " and")) and re.match(
                    r"(?i)for each [^,]+, ", clause.rpartition(". ")[2]
                ):
                    raise Refused(clause)  # And this is done for each of them, too.
                if sep.startswith((",", " and")) and re.match(
                    r"(?i)at (?:this turn's next )?end of combat, ", clause.rpartition(". ")[2]
                ):
                    raise Refused(clause)  # And this would happen now.
                if sep.strip(" .") and re.search(r"\. (?:If|When) [^.]*$", clause):
                    raise Refused(text)  # The rest would happen even if they don't.
                if sep in (" and ", ", and ") and re.match(
                    r"[^.]*\b(?:unless|if (?!able|not|you do|[^.]*\bwould\b))\b", rest
                ):
                    raise Refused(text)  # Perhaps only if both aren't to happen.
                if sep in (" and ", ", and ") and re.search(
                    r"^\w[^,]* if (?!able|not\b|you do\b)[^,\"]*$", clause.rpartition(". ")[2]
                ):
                    raise Refused(text)  # Perhaps the rest is a part of what has to be so.
                if sep not in (". ", ".", " ") and re.match(r"[Yy]ou and [^.]+? each ", clause):
                    raise Refused(text)  # Each of them does what comes then, too.
                if sep.startswith((",", " and")) and ELSE.search(clause):
                    raise Refused(text)  # Both are what happens then.
                time = OPENS.match(clause) if sep in (" and ", ", and ") else None
                if time and not re.match(rf"[^.]* (?:{LASTS})\b", rest):
                    # "Until end of turn, this gets +1/+0 and creatures you control gain trample".
                    rest = time[0] + rest
                found = state.clause(clause)
                if (
                    sep == ", then "
                    and found
                    and found[-1].startswith("Delayed(ability: (when: St")
                ):
                    raise Refused(text)  # What comes then waits for that time too.
                fresh = None  # It stays as it was if that wasn't understood.
                if (
                    not sep.startswith(".")
                    and found
                    and (
                        found[-1].startswith(("May(", "MayPay("))
                        or ALL_MAY.match(clause.rpartition(". ")[2])
                    )
                    and DO_IT.match(rest)
                    and not re.match(r"put (?:it|them|that card|those cards) back\b", rest)
                ):
                    raise Refused(text)  # Both, or nothing.
                state.gone |= any(f.startswith(LEAVES) for f in found)
                state.unclear |= any(brings_up_others(f) for f in found)
                state.this_left |= any(f.startswith("Move(what: This,") for f in found)
                state.mentioned(clause, sep)
                if (
                    sep not in (". ", ".", " ")
                    and rest
                    and found
                    and found[-1].startswith("May(")
                    and "or_else" not in found[-1]
                    and re.search(r"\bmay\b", clause)
                    and not re.match(r"you may ", rest)
                ):
                    raise Refused(text)  # Whoever doesn't do the one doesn't do the other.
                if "that much" not in clause and "that many" not in clause:
                    state.much = None
                state.begun = True
                if any(f.startswith(("Move(", "Destroy")) for f in found):
                    state.group = None
                if "ControlledBy" in (state.group or "") and any("Control(" in f for f in found):
                    state.group = None  # It would be others now.
                made = goes_on(state, clause, found, new)
                for f in AFTER:
                    f(state, clause, found)
                if rest and "to: Battlefield" in str(found) and "Delayed(" in found[-1]:
                    # It isn't there yet, and is another object once it is.
                    refers_to_it = re.match(
                        r"(?:(?:Then )?(?:That|Those|The) [a-z]+|It|They)\b", rest
                    )
                    if refers_to_it:
                        raise Refused(clause)
                if rest:
                    # "Search your library for a card, reveal it, put it into your hand".
                    if sep == ", " and not (LISTED.match(rest) or in_a_row(clause, rest)):
                        raise Refused(clause)
                    if sep in (". ", ".", " "):
                        rest = re.sub(r"^Then ", "", rest)
                        state.subject = state.same = None
                    more = state.effects(rest, sep in (". ", ".", " "))
                    if found and found[-1].startswith("Delayed("):
                        # What will only be known later, such as how a coin lands, isn't yet.
                        for slot in re.findall(r'slot: "([^"]+)"', found[-1]):
                            used = re.search(rf'(?:Slot|Stored)\("{re.escape(slot)}"\)', str(more))
                            if used and f'slot: "{slot}"' not in str([*found[:-1], *more]):
                                raise Refused(text)
                    if found and found[-1].startswith("Move(what: This, to: Battlefield"):
                        # "Return ~ to the battlefield. ... exile ~": what has returned, and not
                        # what the card has become since. [CR 400.7]
                        more = [f.replace("Now(This)", MADE) for f in more]
                        made = made or MADE in str(more)
                    if found and found[-1] == "Move(what: This, to: Exile)":
                        # The same for "exile ~ ... return it": only what this has exiled.
                        after = [
                            f.replace("Now(This)", GONE)
                            if f.startswith(("Move(", "Note(", "Delayed("))
                            else f
                            for f in more
                        ]
                        if after != more:
                            found, more = [*found[:-1], EXILED], after
                    if made and MADE in str(more):
                        found[-1] = found[-1][:-1] + ', slot: "made")'
                    for name_it in NAMED_LATER:
                        found = name_it(found, more)
                    found = rest_first(found + more)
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
        elif (self.it is None and not self.unclear or self.when.startswith("Casts(")) and not (
            re.search(r"\bthat\b", clause)
        ):
            self.it, self.moved = "This", False  # A spell isn't what "it gains flying" is about.
        elif self.it:
            self.unclear = True
        elif re.fullmatch(r"(?:\w+|(?:put|remove) [^,.]+ counters? (?:on|from)) ~", clause, re.I):
            # "Tap this creature and put a +1/+1 counter on it": there is nothing else.
            self.it = "This"

    @remembered
    def clause(self, text: str) -> list[str]:
        both = {text: 0, text[:1].lower() + text[1:]: 0}
        for t, rules in [(t, FITTING) for t in both] + [(t, LAST_FITTING) for t in both]:
            for m, f in rules.fits(t):
                state = self.copy()
                try:
                    found = f(state, m)
                except Refused:
                    continue
                if ONE_DECIDES.search(str(found)):
                    continue
                if len(found) == 1 and found[0].startswith(("May(", "MayPay(", "If(")):
                    # Perhaps nothing was decided.
                    state.notes = {k: v for k, v in state.notes.items() if k in self.notes}
                self.__dict__.update(state.__dict__)
                return found
        raise Refused(f"clause {text!r}")

    def this_host(self, found: list[str]) -> list[str]:
        """ "Enchanted creature attacks this turn if able" stays about the creature that is enchanted
        now, wherever the Aura goes. [CR 608.2h, 611.2c]"""
        host = "Host(This)"
        if not any(f.startswith("Rules(") and host in f for f in found):
            return found
        slot = self.new_slot()
        now = [f.replace(host, f'Slot("{slot}")') if f.startswith("Rules(") else f for f in found]
        return [f'Note(what: {host}, slot: "{slot}")', *now]

    def body(self, text: str) -> str:
        self.subject = None  # Who a condition was about isn't who does this.
        return self.finish(self.effects(text))

    def finish(self, effects: list[str]) -> str:
        effects = self.this_host(effects)
        if not effects:
            raise Refused("it does nothing")
        effects = self.remember_x(effects)
        for form in FINISH:
            effects = form(self, effects)
        targets = f"targets: {listing(self.targets)}, " if self.targets else ""
        return f"({targets}effects: {found_again(listing(effects))})"

    def remember_x(self, effects: list[str]) -> list[str]:
        """ "Look at the top X cards, where X is ...": later sentences have the same X, whatever has
        become of what was counted."""
        if 'Stored("X")' not in str(effects):
            return effects
        value = self.notes["X of"]
        if 'Stored("X")' in str(self.targets) or value.startswith('Stored("X")'):
            raise Refused("an X that isn't known yet")
        for i, effect in enumerate(effects):
            if 'Stored("X")' in effect:
                break
            if value in effect:
                if set(re.findall(r'Slot\("([^"]+)"\)', value)) & set(
                    re.findall(r'slot: "([^"]+)"', effect)
                ):
                    break
                said = effect.replace(value, 'Stored("X")')
                return [
                    *effects[:i],
                    f'Remember(slot: "X", value: {value})',
                    said,
                    *effects[i + 1 :],
                ]
        raise Refused("where X is found out")

    def results(self, head: str, rows: list[str]) -> list[str]:
        """What a result table does, after what is before it. [CR 706.3]"""
        found, out = self.effects(head), []
        if self.notes.get("roll") != "one":
            raise Refused(f"what is rolled: {head!r}")
        after = deepcopy(self)
        for row in rows:
            m = ROW.fullmatch(row)
            if not m:
                raise Refused(f"result {row!r}")
            t = deepcopy(after)
            # A row can have targets, which are chosen whatever the result will be.
            t.targets, t.players = deepcopy(self.targets), deepcopy(self.players)
            to = "" if m[3] else f"to: {m[2] or m[1]}, "
            out.append(f"(from: {m[1]}, {to}does: {listing(t.effects(m[4]))})")
            self.targets, self.players = t.targets, t.players
            self.used_x |= t.used_x
        return [*found, f'Table(of: Stored("roll"), rows: {listing(out)})']

    def modal(self, head: str, options: list[str]) -> str:
        if all(ROW.fullmatch(o) for o in options):
            return self.finish(self.results(head, options))
        for form in MODAL:
            if found := form(self, head, options):
                return found
        limits = self.how_many_modes(head, len(options))
        if "by: " in limits:
            self.that_player = 'Slot("chooser")'
        bodies = []
        for o in options:
            t = self.copy()
            o = re.sub(MODE_NAME, "", o)
            if self.spell:
                o = re.sub(r"\bThis spell deals\b", "~ deals", o)
            if m := re.fullmatch(rf"\+ ({MANA}) — (.+)", o):
                bodies.append(f'(cost: [Mana("{m[1]}")], {t.body(m[2])[1:]}')
            elif m := re.fullmatch(r"((?:\{P\})+) — (.+)", o):
                bodies.append(f"(paws: {len(m[1]) // 3}, {t.body(m[2])[1:]}")
            else:
                bodies.append(t.body(o))
            self.used_x |= t.used_x
        return f"(modes: ({limits}options: {listing(bodies)}))"

    def how_many_modes(self, head: str, there: int) -> str:
        """ "Choose one or more —" and the like, as the first parts of `Modes`."""
        failed = Refused(f"modes {head!r}")
        if there < 2:
            raise failed
        if self.spell and (m := MORE_MODES.fullmatch(head)):
            name, least = paid(m[1]), "0" if m[2] == "any number" else "2"
            if there != 2 and least == "2" or not name or not name[1]:
                raise failed
            return f'if_paid: (name: "{name[0]}", min: {least}, max: {there}), '
        for form in HOW_MANY:
            if found := form(self, head, there):
                return found
        again = " You may choose the same mode more than once."
        if m := re.fullmatch(rf"Choose up to ({NUM}) \{{P\}} worth of modes\.{again}", head):
            most = NUMBERS[m[1]]
            return f"min: 0, max: {most}, repeat: true, paws: {most}, "
        m = re.fullmatch(
            r"(Choose|An opponent chooses) ([a-z ]+?)(?: —|\.)", head.replace(again, "")
        )
        if not m:
            raise failed
        few, most = {
            "one or both": (1, 2), "one or more": (1, there), "any number": (0, there),
        }.get(m[2], (0, 0))  # fmt: skip
        if n := re.fullmatch(rf"(up to )?({NUM})", m[2]):
            most = NUMBERS.get(n[2], 0)
            few = 0 if n[1] else most
        repeat = again in head
        if not most or (most > there and not repeat) or (m[2] == "one or both" and there != 2):
            raise failed
        parts = ["by: Opponents"] if m[1] != "Choose" else []
        parts += [f"min: {few}"] if few != 1 else []
        parts += [f"max: {most}"] if most != 1 else []
        parts += ["repeat: true"] if repeat else []
        return "".join(p + ", " for p in parts)

    # ---- Costs ----

    @open_to_more
    def cost(self, text: str) -> tuple[list[str], str]:
        """What to pay, and the zone that the ability works in."""
        out, zone = [], "Battlefield"
        text = text.replace("your life, rounded up", "your life rounded up")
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
                self.has_x |= m[1] == "X"
                out.append(f"Life({self.amount(m[1])})")
            elif c == "Sacrifice ~":
                out.append("Sacrifice(what: [This])")
            elif found_choice := either_cost(self, c):
                out.append(found_choice)
            elif m := re.fullmatch(rf"Discard ({NUM}) cards? at random", c):
                out.append(f"Discard(what: []{count(m[1])}, random: true)")
            elif m := re.fullmatch(rf"Sacrifice ({NUM}|another) (.+)", c):
                other = ["Other"] if m[1] == "another" else []
                n = "" if other else count(m[1])
                out.append(f"Sacrifice(what: {listing(self.filters(m[2]) + other)}{n})")
            elif m := re.fullmatch(rf"Discard ({NUM}) (.+)", c):
                what = [] if m[2] in ("card", "cards") else self.filters(m[2], "card")
                out.append(f"Discard(what: {listing(what)}{count(m[1])})")
            elif c == "Exile this card from your graveyard":
                out.append("Exile(what: [This])")
                zone = "Graveyard"
            elif m := re.fullmatch(rf"Exile ({NUM}) (?!other )(.+ from your graveyard)", c):
                out.append(f"Exile(what: {listing(self.filters(m[2]))}{count(m[1])})")
            elif m := re.fullmatch(rf"Remove ({NUM}) ({COUNTERS}) counters? from ~", c):
                out.append(f'RemoveCounters(kinds: ["{m[2]}"]{count(m[1])})')
            elif m := re.fullmatch(rf"Tap ({NUM}) untapped (.+) you control", c):
                out.append(f"TapUntapped(what: {listing(self.filters(m[2]))}{count(m[1])})")
            elif m := re.fullmatch(
                rf"Return ({NUM}) (.+) you control to (?:its|their) owner's hand", c
            ):
                what = [*self.filters(m[2]), "ControlledBy(You)"]
                out.append(f"Return(what: {listing(what)}{count(m[1])})")
            elif m := re.fullmatch(rf"Waterbend ({MANA})", c):
                out.append(f'Waterbend("{m[1]}")')
                self.has_x |= "{X}" in c
            elif c == "Return ~ to its owner's hand":
                out.append("Return(what: [This])")
            else:
                found, where = more_cost(self, c)
                out += found
                if where != "Battlefield":
                    if zone not in ("Battlefield", where):
                        raise Refused(f"cost {c!r}")
                    zone = where
        self.has_x |= bool(re.search(r"\bX\b", str(out)))
        return out, zone

    @remembered
    @open_to_more
    def condition(self, p: str) -> str:
        """What has to be so: who or what, and what is said of them. What isn't one of the common
        sentences is taken apart: "you have two or fewer cards in hand"."""
        for read in (
            Text.known, Text.of_player, Text.of_amount, Text.of_object, Text.in_the_past,
            Text.of_two,
        ):  # fmt: skip
            state = self.copy()
            try:
                found = read(state, p)
            except Refused:
                continue
            if found:
                self.__dict__.update(state.__dict__)
                return found
        raise Refused(f"condition {p!r}")

    def of_two(self, p: str) -> str | None:
        """ "You control a Swamp and it's your turn"."""
        for word, name in ((" and ", "AllOf"), (" or ", "AnyOf")):
            for at in re.finditer(word, p):
                one, other = p[: at.start()].removesuffix(","), p[at.end() :].removeprefix("if ")
                # Only whole sentences: not "you control a Swamp and a Plains".
                try:
                    return f"{name}([{self.condition(one)}, {self.condition(other)}])"
                except Refused:
                    continue
        return None

    def how_many(self, p: str) -> tuple[str, str]:
        """ "Two or more", as what to compare with."""
        said = {
            "or more": "Ge", "or greater": "Ge", "or fewer": "Le", "or less": "Le", None: "Eq",
            "at least": "Ge", "exactly": "Eq", "more than": "Gt", "fewer than": "Lt",
            "less than": "Lt", "at most": "Le",
        }  # fmt: skip
        if p == "no":
            return "Eq", "N(0)"
        if m := re.fullmatch(rf"({NUM}) (or (?:more|greater|fewer|less))", p):
            return said[m[2]], self.amount(m[1])
        if m := re.fullmatch(
            rf"(at least|exactly|more than|fewer than|less than|at most) ({NUM})", p
        ):
            return said[m[1]], self.amount(m[2])
        raise Refused(f"how many: {p!r}")

    def one_player(self, word: str) -> tuple[str | None, str | None]:
        """Who it is, or what one of several has to be: there has to be one who fits."""
        if word in ("you", "your"):
            return "You", None
        if word in ("an opponent", "an opponent's"):
            return None, "Opponent"
        if word in ("a player", "a player's"):
            return None, "Player"
        if word in ("that player", "they", "their", "that player's"):
            return self.player("that player"), None
        if word == "defending player":
            return "Defender", None
        if re.fullmatch(OF_THAT, word):
            ref = self.player(word)
            self.that_player = self.that_player or ref  # Who "they" are after that.
            return ref, None
        raise Refused(f"who: {word!r}")

    def of_player(self, p: str) -> str | None:
        """What a player has, controls, or is."""
        p = re.sub(r"^you're ", "you are ", p)
        p = re.sub(r"^you've ", "you have ", p)
        who_ = f"you|an opponent|a player|that player|they|defending player|{OF_THAT}"
        if p == "there is no monarch":
            return "Not(Exists([Player, Holds(Monarch)]))"
        if m := re.fullmatch(rf"your opponents control ({MANY}) (.+)", p):
            cmp, n = self.how_many(m[1])
            f = listing([*self.filters(m[2]), "ControlledBy(Opponents)"])
            return f"Compare(Count(All({f})), {cmp}, {n})"
        if m := re.fullmatch(
            r"(?:your opponents control|no opponent controls) (?:no |an? )(.+)", p
        ):
            return f"Not(Exists({listing([*self.filters(m[1]), 'ControlledBy(Opponents)'])}))"
        if m := re.fullmatch(
            rf"(your|an opponent's|a player's|that player's) library has ({MANY}) cards in it", p
        ):
            cmp, n = self.how_many(m[2])
            return self.said_of(m[1], f"HasCards(Library, {cmp}, {n})")
        if m := re.fullmatch(rf"(a|your) (graveyard|library) has ({MANY}) cards in it", p):
            cmp, n = self.how_many(m[3])
            zone = m[2].title()
            return self.said_of(
                "a player" if m[1] == "a" else "you", f"HasCards({zone}, {cmp}, {n})"
            )
        if p == "your life total is less than or equal to half your starting life total":
            return "Compare(Life(You), Le, Half(of: StartingLife))"
        if m := re.fullmatch(rf"your life total is ({MANY})", p):
            cmp, n = self.how_many(m[1])
            return f"Compare(Life(You), {cmp}, {n})"
        if m := re.fullmatch(
            rf"you have at least ({NUM}) life more than your starting life total", p
        ):
            return f"Compare(Life(You), Ge, Sum([StartingLife, {number(m[1])}]))"
        if m := re.fullmatch(rf"your devotion to (\w+)(?: and (\w+))? is ({MANY})", p):
            colors = [COLORS[c] for c in (m[1], m[2]) if c in COLORS]
            if len(colors) != (2 if m[2] else 1):
                raise Refused(p)
            cmp, n = self.how_many(m[3])
            return f"Compare(Devotion(to: {listing(colors)}), {cmp}, {n})"
        m = re.fullmatch(rf"({who_}) (.+)", p)
        if not m:
            return None
        who, rest = m[1], m[2]
        rest = re.sub(
            r"^(has|controls|is)\b",
            lambda x: {"has": "have", "is": "are"}.get(x[1], "control"),
            rest,
        )
        titles = {"the monarch": "Monarch", "the initiative": "Initiative"}
        if m := re.fullmatch(r"(?:are|have) (the monarch|the initiative)", rest):
            return self.said_of(who, f"Holds({titles[m[1]]})")
        if who == "you":
            mine = {
                "have the city's blessing": "Is(You, [Designated(CitysBlessing)])",
                "control your commander": "Exists([Commander, OwnedBy(You), ControlledBy(You)])",
                "control a commander": "Exists([Commander, ControlledBy(You)])",
                "have max speed": "Compare(Speed(You), Ge, N(4))",
                "have a full party": "Compare(Party(You), Ge, N(4))",
            }
            if found := mine.get(rest):
                return found
        # So many, or more than somebody else.
        if m := re.fullmatch(rf"have ({MANY}) life", rest):
            cmp, n = self.how_many(m[1])
            return self.said_of(who, f"Life({cmp}, {n})")
        in_ = r"cards? in (hand|(?:your|their) hand|(?:your|their) graveyard)"
        if m := re.fullmatch(rf"have ({MANY}) {in_}", rest):
            cmp, n = self.how_many(m[1])
            zone = "Hand" if "hand" in m[2] else "Graveyard"
            return self.said_of(who, f"HasCards({zone}, {cmp}, {n})")
        if m := re.fullmatch(rf"have ({MANY}) ([a-z]+) counters?", rest):
            cmp, n = self.how_many(m[1])
            return self.said_of(who, f'CounterCount("{m[2]}", {cmp}, {n})')
        if m := re.fullmatch(
            r"have more (life|cards in hand) than (you|an opponent|each opponent)", rest
        ):
            return self.more(who, m[2], m[1])
        if m := re.fullmatch(r"control more (.+?) than (you|an opponent|each opponent)", rest):
            return self.more(who, m[2], self.filters(m[1]))
        if m := re.fullmatch(rf"control ({MANY}) (.+?) with (different names|the same name)", rest):
            if who != "you" or m[3] != "different names":
                raise Refused(p)
            cmp, n = self.how_many(m[1])
            f = listing([*self.filters(m[2]), "ControlledBy(You)"])
            return f"Compare(DifferentNames(All({f})), {cmp}, {n})"
        if m := re.fullmatch(rf"control ({MANY}) (.+)", rest):
            cmp, n = self.how_many(m[1])
            return self.said_of(who, f"Controls({listing(self.filters(m[2]))}, {cmp}, {n})")
        if m := re.fullmatch(r"(don't control|control) (another|an?|any) (.+)", rest):
            # "A white or blue creature", but not two that can be different ones.
            what = self.filters(m[3])
            if m[2] == "another":
                if self.it not in (None, "This"):
                    raise Refused("another than which")
                what.append("Other")
            ref, some = self.one_player(who)
            f = listing([*what, f"ControlledBy({ref or some + 's'})"])  # type: ignore[operator]
            found = f"Exists({f})"
            if m[1] == "control":
                return found
            if not ref:
                raise Refused(p)
            return f"Not({found})"
        return None

    def said_of(self, who: str, said: str) -> str:
        ref, some = self.one_player(who)
        return f"Is({ref}, [{said}])" if ref else f"Exists([{some}, {said}])"

    def more(self, who: str, than: str, of: str | list[str]) -> str:
        """Who has more of this than somebody else: life, cards in hand, or permanents."""

        def has(cmp: str, other: str) -> str:
            if of == "life":
                return f"Life({cmp}, Life({other}))"
            if of == "cards in hand":
                return f"HasCards(Hand, {cmp}, HandSize({other}))"
            f = [*of, f"ControlledBy({other})"]
            return f"Controls({listing(list(of))}, {cmp}, Count(All({listing(f)})))"

        if than == "you" and who != "you":
            return self.said_of(who, has("Gt", "You"))
        if who != "you" or than == "you":
            raise Refused(f"more than {than}")
        if than == "an opponent":
            return f"Exists([Opponent, {has('Lt', 'You')}])"
        return f"Not(Exists([Opponent, {has('Ge', 'You')}]))"

    def of_amount(self, p: str) -> str | None:
        """How many there are of something, or how great something is."""
        p = re.sub(r"^there's ", "there is ", p)
        if m := re.fullmatch(rf"there are ({MANY}) (card types|colors) among (.+)", p):
            cmp, n = self.how_many(m[1])
            what = "Types" if m[2] == "card types" else "Colors"
            return f"Compare({what}Among(All({listing(self.filters(m[3]))})), {cmp}, {n})"
        if m := re.fullmatch(rf"there are ({MANY}) ({COUNTERS}) counters on (~|it)", p):
            cmp, n = self.how_many(m[1])
            return f'Compare(Counters("{m[2]}", {self.the(m[3])}), {cmp}, {n})'
        if m := re.fullmatch(rf"(~|it) has ({MANY}) ({COUNTERS}) counters on it", p):
            cmp, n = self.how_many(m[2])
            return f'Compare(Counters("{m[3]}", {self.the(m[1])}), {cmp}, {n})'
        if m := re.fullmatch(r"there (?:is an?|are no) (.+)", p):
            found = f"Exists({listing(self.filters(m[1].removesuffix(' on the battlefield')))})"
            return f"Not({found})" if "are no " in p else found
        if m := re.fullmatch(r"no (.+?) (?:is|are) on the battlefield", p):
            return f"Not(Exists({listing(self.filters(m[1]))}))"
        if m := re.fullmatch(rf"(?:there are|you have) ({MANY}) (.+)", p):
            there = self.filters(m[2].removesuffix(" on the battlefield"))
            if p.startswith("you have") and "OwnedBy(You)" not in there:
                raise Refused(p)
            cmp, n = self.how_many(m[1])
            return f"Compare(Count(All({listing(there)})), {cmp}, {n})"
        if m := re.fullmatch(
            rf"(.+? (?:you|your opponents) control) have total (power|toughness) ({MANY})", p
        ):
            cmp, n = self.how_many(m[3])
            return f"Compare({m[2].title()}(All({listing(self.filters(m[1]))})), {cmp}, {n})"
        if m := re.fullmatch(
            rf"(X|(?:its|~'s|(?:that|enchanted|equipped) creature's) (?:power|toughness|mana value)) (is|was) (\d+|{MANY})",
            p,
        ):
            if (m[2] == "was") != (self.moved and m[1] != "X"):
                raise Refused(p)
            cmp, n = ("Eq", number(m[3])) if m[3].isdigit() else self.how_many(m[3])
            if m[1] == "X":
                return f"Compare({self.x()}, {cmp}, {n})"
            whose, _, stat = m[1].partition(" ")
            if whose in ("that", "enchanted", "equipped"):
                stat = stat.partition(" ")[2]
                whose += " creature"
            of = {"its": "it", "~'s": "~"}.get(whose, whose)
            return f"Compare({stat.title().replace(' V', 'V')}({self.the(of)}), {cmp}, {n})"
        nth = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5}
        m = re.fullmatch(r"this is the (\w+) time this ability has resolved this turn", p)
        if m and m[1] in nth:
            return f"Compare(TimesResolved, Eq, N({nth[m[1]]}))"
        if m := re.fullmatch(
            rf"(?:({MANY}) mana was|no mana was) spent to cast (it|~|this spell|that spell)", p
        ):
            cmp, n = self.how_many(m[1] or "no")
            return f"Compare(SpentOn({self.the(m[2])}), {cmp}, {n})"
        m = re.fullmatch(rf"at least ({NUM}) (\w+) mana was spent to cast (?:this spell|~)", p)
        if m and m[2] in COLORS:
            return f"Compare(ManaSpent({COLORS[m[2]]}), Ge, {number(m[1])})"
        if m := re.fullmatch(r"((?:\{[WUBRG]\})+) was spent to cast (?:this spell|~|it)", p):
            if p.endswith(" it") and self.it != "This":
                raise Refused(p)
            pips = m[1].strip("{}").split("}{")
            names = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green"}
            each = [
                f"Compare(ManaSpent({names[c]}), Ge, N({pips.count(c)}))"
                for c in dict.fromkeys(pips)
            ]
            return both(each)
        return None

    def that_spell(self) -> str:
        """The spell that was cast, or is the target, whatever "it" is by now."""
        targets = [i for i, x in enumerate(self.targets) if "In(Stack)" in x]
        cast = self.when.startswith("Casts(")
        if (
            len(targets) == 1
            and not cast
            and re.search(r"\[In\(Stack\), Spell\b", self.targets[targets[0]])
        ):
            if "max" in self.targets[targets[0]]:
                raise Refused("which one is that spell")
            return f"Target({targets[0]})"
        if targets or not (cast or self.it == "Triggering"):
            raise Refused("that spell")
        return "Triggering"

    def the(self, p: str) -> str:
        """One object that a condition is about."""
        if p in ("~", "this spell", "this card"):
            return "This"
        if p == "that spell":
            return self.that_spell()
        if re.fullmatch(r"(?:enchanted|equipped) \w+", p):
            return "Host(This)"
        return self.thing(p)

    def of_object(self, p: str) -> str | None:
        """What an object is, has, or targets."""
        for short, whole in (("it's ", "it is "), ("isn't ", "is not "), ("wasn't ", "was not "),
                             ("it hasn't ", "it has not ")):  # fmt: skip
            p = re.sub(rf"(^| ){short}", rf"\1{whole}", p)
        if p == "it is the first combat phase of the turn":
            return "FirstCombat"
        if p in ("it is your main phase", "it is not their turn"):
            if p == "it is your main phase":
                return (
                    "AllOf([TurnOf(You), AnyOf([During(PrecombatMain), During(PostcombatMain)])])"
                )
            return f"Not(TurnOf({self.player('they')}))"
        if m := re.fullmatch(r"(it|this spell|~) targets (an? .+|you|~)", p):
            if m[2] in ("you", "~"):
                what = "[Among(You)]" if m[2] == "you" else "[This]"
            else:
                # A permanent, unless it says "card" or "spell".
                f = self.filters(m[2].partition(" ")[2])
                what = listing(f if any("In(" in x for x in f) else ["In(Battlefield)", *f])
            return f"Is({self.the(m[1])}, [Targets({what})])"
        # What it was cast from, or by whom.
        zones = {
            "your hand": "Hand",
            "your graveyard": "Graveyard",
            "a graveyard": "Graveyard",
            "exile": "Exile",
        }
        if m := re.fullmatch(r"you cast (it|~)(?: from (.+))?", p):
            if m[2] and m[2] not in zones:
                raise Refused(p)
            if self.the(m[1]) == "Triggering" and m[2] and "to: Battlefield" in self.when:
                return f"Is(Triggering, [WasCast(You), WasCastFrom({zones[m[2]]})])"
            if self.the(m[1]) != "This":
                raise Refused(p)
            return f"AllOf([WasCast(You), WasCastFrom({zones[m[2]]})])" if m[2] else "WasCast(You)"
        if m := re.fullmatch(r"(it|~) was (not )?cast", p):
            if self.the(m[1]) != "This":
                raise Refused(p)
            return "Not(WasCast(Players))" if m[2] else "WasCast(Players)"
        if m := re.fullmatch(r"this spell was (not )?cast from (.+)", p):
            other = m[2].removeprefix("anywhere other than ")
            if other not in zones:
                raise Refused(p)
            found = f"WasCastFrom({zones[other]})"
            if other != m[2]:
                if m[1]:
                    raise Refused(p)
                # A copy wasn't cast from anywhere. [CR 707.10]
                return f"AllOf([WasCast(Players), Not({found})])"
            return f"Not({found})" if m[1] else found
        if m := re.fullmatch(r"(an? .+?|" + MANY + r" .+?) (?:is|are) attacking( you)?", p):
            attacks = "AttackingWhom(You)" if m[2] else "Attacking"
            if one := re.fullmatch(r"an? (.+)", m[1]):
                return f"Exists({listing([*self.filters(one[1]), attacks])})"
            many = re.fullmatch(rf"({MANY}) (.+)", m[1])
            if not many:
                raise Refused(p)
            cmp, n = self.how_many(many[1])
            return f"Compare(Count(All({listing([*self.filters(many[2]), attacks])})), {cmp}, {n})"
        thing = (
            r"~|it|this card|(?:enchanted|equipped) (?:creature|permanent|land|artifact)|"
            r"that (?:creature|permanent|land|artifact)"
        )
        m = re.fullmatch(rf"({thing}) (is|was|has|had|had no|does not have) (not )?(.+)", p)
        if not m:
            return None
        # What it was is asked of what has moved, and what it is of what is still there.
        if (m[2] in ("was", "had")) != (self.moved and m[1] not in ("~", "this card")):
            raise Refused(p)
        if m[4] == "in your graveyard":
            # Only an ability that works there is meant, and not anywhere else.
            if m[1] not in ("~", "this card") or m[3] or not self.can_say_where:
                raise Refused(p)
            self.works_in = "Graveyard"
            # It was mentioned last: "if this card is in your graveyard, you may return it".
            if self.it != "This":
                self.it, self.moved = "This", False
        for word, kind in (("equipped", "Equipment"), ("enchanted", "Aura")):
            if m[4] == word and m[2] == "is":
                found = f'Exists([Subtype("{kind}"), AttachedTo([Among({self.the(m[1])})])])'
                return f"Not({found})" if m[3] else found
        like = self.is_like(m[4], m[1]) if m[2] in ("is", "was") else self.has_got(m[4])
        ref = self.the(m[1])
        if ref == "This" and m[1] == "it" and self.moved and "what: [This" not in self.when:
            raise Refused(p)  # This, or what isn't there any more?
        found = f"Is({ref}, {listing(like)})"
        return f"Not({found})" if m[3] else found

    def is_like(self, p: str, of: str) -> list[str]:
        """What it is: "tapped", "a Human", "white"."""
        plain = {
            "monstrous": "Designated(Monstrous)", "renowned": "Designated(Renowned)",
            "suspected": "Designated(Suspected)", "saddled": "Designated(Saddled)",
            "harnessed": "Designated(Harnessed)", "modified": "Modified", "a creature": "Type(Creature)",
            "paired with another creature": "Paired", "a token": "Token", "blocked": "Blocked",
            "on the battlefield": "In(Battlefield)", "in your graveyard": "In(Graveyard)",
            "attached to a creature": "AttachedTo([Type(Creature)])", "your commander": "Commander",
        }  # fmt: skip
        if found := plain.get(p):
            if p == "your commander":
                return [found, "OwnedBy(You)"]
            return [found]
        if m := re.fullmatch(r"(an?) (.+)", p):
            if m[2].endswith((" card", " spell")):
                return self.noun(m[2].rpartition(" ")[0], card=True)
            return self.filters(m[2])
        if found := self.adjective(p):
            if found in ("Other", "Token"):
                raise Refused(p)
            return [found]
        raise Refused(f"is {p!r}")

    def has_got(self, p: str) -> list[str]:
        if m := re.fullmatch(rf"(?:an? ({COUNTERS}) counter|(?:a )?counters?) on it", p):
            return [f'HasCounter("{m[1]}")' if m[1] else "HasCounter(None)"]
        if m := re.fullmatch(rf"({MANY}) ({COUNTERS}) counters on it", p):
            cmp, n = self.how_many(m[1])
            return [f'CounterCount("{m[2]}", {cmp}, {n})']
        if p in PLAIN:
            return [f"Has({PLAIN[p]})"]
        raise Refused(f"has {p!r}")

    def in_the_past(self, p: str) -> str | None:
        """What happened this turn, as an event that an ability could wait for."""
        fixed = {
            "you descended this turn": "Compare(Descended(You), Ge, N(1))",
            "a spell was warped this turn": "CastNow(Warp)",
            "a nonland permanent left the battlefield this turn": "LeftNow(except: [Land])",
            "~ entered this turn": "Is(This, [EnteredNow])",
        }
        if found := fixed.get(p):
            return found
        if m := re.fullmatch(rf"(?:you attacked with )({MANY}) creatures this turn", p):
            cmp, n = self.how_many(m[1])
            return f"Compare(AttackedWith(You), {cmp}, {n})"
        m = re.fullmatch(r"(.+) this (turn|combat)", p)
        if not m:
            return None
        said, during = m[1], ", during: Combat" if m[2] == "combat" else ""
        no = False
        for a, b in (("you haven't ", "you "), ("you didn't ", "you "), ("~ didn't ", "~ ")):
            if said.startswith(a):
                said, no = b + said.removeprefix(a), True
        said = re.sub(r"^(you|they)(?:'ve| have) ", r"\1 ", said)
        said = re.sub(r"^(an opponent|a player) has ", r"\1 ", said)
        count = "N(1)"
        if " or more " in said:
            # So many altogether, one at a time.
            many = re.fullmatch(rf"(you \w+) ({NUM}) or more (.+?)s", said)
            if not many:
                raise Refused(p)
            count, said = number(many[2]), f"{many[1]} a {many[3]}"
        when = self.did(said)
        t = Text(self.cards, it=self.it if self.it == "This" else None)
        event = t.event(when)
        if t.provided or t.together or t.works_in or t.per_turn or "In(Battlefield)" in event:
            raise Refused(p)
        if "Other" in event and self.it not in (None, "This"):
            raise Refused("other than which")
        if (
            "Other" in event
            and "Casts(" in event
            and not (self.spell or re.search(r"\bthis spell\b", self.cards.about))
        ):
            # A permanent isn't the spell that it was, which would count as another one. [CR 400.7]
            raise Refused("another than which")
        if re.search(r"Step\(|MainPhase\(|State\(|Triggers|first:", event):
            raise Refused(p)
        if count != "N(1)":
            return f"Compare({how_many(event)}(when: {event}{during}), Ge, {count})"
        found = f"Happened(when: {event}{during})"
        return f"Not({found})" if no else found

    def did(self, p: str) -> str:
        """An event told in the present: "you sacrificed a Clue" is "you sacrifice a Clue"."""
        for was, now in (
            ("was put into", "is put into"), ("was dealt", "is dealt"), ("were dealt", "are dealt"),
        ):  # fmt: skip
            if was in p:
                return p.replace(was, now)
        m = re.fullmatch(r"(you|an opponent|a player|~|an? .+?|another .+?) (\w+)( .+)?", p)
        while m:
            verb = {
                "sacrificed": "sacrifice", "committed": "commit", "scried": "scry",
                "surveilled": "surveil", "cast": "cast", "discarded": "discard", "played": "play",
                "gained": "gain", "lost": "lose", "drawn": "draw", "drew": "draw",
                "attacked": "attack", "blocked": "block", "left": "leave", "died": "die",
                "dealt": "deal", "cycled": "cycle", "proliferated": "proliferate",
                "investigated": "investigate", "transformed": "transform", "completed": "complete",
                "activated": "activate", "put": "put", "discard": "discard", "attack": "attack",
            }.get(m[2])  # fmt: skip
            if verb:
                break
            # The verb comes later: "a creature card left your graveyard".
            longer = re.fullmatch(rf"({re.escape(m[1])} \w+) (\w+)( .+)?", p)
            if not longer or not re.match(r"an? |another ", p):
                raise Refused(p)
            m = longer
        else:
            raise Refused(p)
        one = m[1] != "you"
        rest = m[3] or ""
        if m[2] == "attacked" and rest == " or blocked":
            return f"{m[1]} attacks or blocks"
        if one and verb == "play":
            verb = "plays"
        elif one:
            verb = verb[:-1] + "ies" if verb == "scry" else verb + "s"
        return f"{m[1]} {verb}{rest}"

    def known(self, p: str) -> str:
        entered = re.match(r"Moves\(what: (?!\[This\]).*to: Battlefield", self.when)
        fixed = {
            "it's your turn": "TurnOf(You)", "it's not your turn": "Not(TurnOf(You))",
            "you attacked this turn": "Compare(AttackedWith(You), Ge, N(1))",
            "you have no cards in hand": "Compare(HandSize(You), Eq, N(0))",
            "~ is tapped": "Is(This, [Tapped])", "~ is untapped": "Is(This, [Untapped])",
            "~ is attacking": "Is(This, [Attacking])",
            # What entered, unless that is this itself. [CR 400.7d]
            "you cast it": "Is(Triggering, [WasCast(You)])" if entered else "WasCast(You)",
            "it's day": "Time(Day)", "it's night": "Time(Night)",
            "it's neither day nor night": "Not(AnyOf([Time(Day), Time(Night)]))",
            "no spells were cast last turn": "Not(Exists([Player, SpellsCastLastTurn(Ge, 1)]))",
        }  # fmt: skip
        if found := (
            fixed.get(p)
            or other_condition(self, p)
            or paid_condition(self, p)
            or more_condition(self, p)
        ):
            return found
        if again := paid(p):
            return f'Paid("{again[0]}")' if again[1] else f'Not(Paid("{again[0]}"))'
        if re.fullmatch(r"(?:~|it|this spell) was kicked twice", p):
            return 'Compare(TimesPaid("Kicker"), Ge, N(2))'
        if m := re.fullmatch(r"this spell was cast from (a graveyard|exile|your hand)", p):
            zone = {"a graveyard": "Graveyard", "exile": "Exile", "your hand": "Hand"}[m[1]]
            return f"Is(This, [CastFrom({zone})])"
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
        if found := asked(self, p):
            return found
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
        m = re.fullmatch(r"(When|Whenever|At) (.+)", text, re.S)
        if not m:
            raise Refused(text)
        rest, extra = m[2], ""
        for sentence, meaning in (
            (" This ability triggers only once each turn.", "per_turn: 1, "),
            (" This ability triggers only twice each turn.", "per_turn: 2, "),
            (" Do this only once each turn.", "do_once: true, "),
        ):
            if rest.endswith(sentence):
                rest, extra = rest.removesuffix(sentence), extra + meaning
        failed = Refused(f"trigger {text!r}")
        # Where the event ends isn't marked, since it can have commas of its own.
        for comma in re.finditer(", ", rest.partition("\n")[0]):
            event, effect = rest[: comma.start()], rest[comma.end() :]
            if re.match(r"(?:\w+, )*or |if it isn't a mana ability, ", effect):
                continue  # "An ability of an artifact, creature, or land".
            if re.match(r"(?:blocks|attacks|dies), or ", effect):
                continue  # One of several events.
            if event.endswith("dealt damage by enchanted creature this turn dies"):
                # The dead one can't get any: it is the one that did it. (Vampiric Embrace)
                effect = re.sub(r"(counters? on) that creature", r"\1 enchanted creature", effect)
            t = self.copy()
            try:
                when = t.when = t.event(event)
                t.this_left = "Moves(what: [Among(Host(This))], from: Battlefield" in when
                if t.together and t.group is None and (at_once := AT_ONCE.fullmatch(event)):
                    t.group = "Now(Triggering)" if at_once["gone"] else "Triggering"
            except Refused as e:
                failed = failed if str(failed).startswith("clause") else e
                continue
            count_at_once(t, when)
            for f in AFTER_EVENT:
                f(t, event, effect)
            if t.it is None and re.match(
                r"(?:(?:Damage|Attacks|Blocks)\(|Moves\(.*to: Battlefield)" if t.together
                else r"AttacksWith\(.*(?:what|least): ", when
            ):  # fmt: skip
                t.group = "Triggering"  # "Those creatures" are all that did it.
            # "One or more": how many there are, and what they are now.
            if (
                t.it is None
                and t.together
                and re.match(r"(?:Moves|Discards|Sacrifices|Mills)\(", when)
            ):
                t.much = t.much or "Count(Triggering)"
                t.group = t.group or (
                    "Triggering" if ", to: Battlefield" in when else "Now(Triggering)"
                )
            elif (
                when.startswith("AttacksWith(") and " attack with " in f" {event}" and t.it is None
            ):
                t.much, t.group = t.much or "TriggeringAmount", t.group or "Triggering"
            # What several sources deal to it at once is damage it is dealt once. [CR 603.2c]
            # "By a single source" is about what each of them deals.
            once = (
                " dealt " in event
                and re.fullmatch(DEALT_ONCE, when)
                and (not t.provided or "during: Earlier" in t.provided)
            )
            if re.fullmatch(DEALS_ONCE, when) and not when.startswith("Damage(source: [], "):
                once = not re.search(r"TriggeringOther|TriggeringAmount", str(t.provided))
            extra += "together: true, " if t.together or once else ""
            if t.together and re.match(r"Unblocked\(.*ControlledBy\(Opponents\)", when):
                extra += "by_controller: true, "  # Several of them can attack at once. [CR 805.10]
            if least := t.notes.get("least"):  # "Is dealt 3 or more damage", all of it together.
                extra += f"least: {least}, "
            extra += "by_player: true, " if t.by_player else ""
            if t.per_turn:
                if "per_turn" in extra:
                    raise Refused(text)
                extra += "per_turn: 1, "
            only_if = ""
            if effect.startswith("if "):
                for c in re.finditer(", ", effect.partition("\n")[0]):
                    if re.match(r"there are [^,]+, and ", effect[c.end() :]):
                        continue  # "If A, B, and C": that was only the first of them.
                    u = t.copy()
                    u.can_say_where = u.can_settle = True
                    try:
                        asked = u.condition(effect[3 : c.start()])
                        if asked != SETTLED and u.provided != t.provided:
                            raise Refused("what is asked when")
                    except Refused as e:
                        failed = e
                        continue
                    only_if = "" if asked == SETTLED else f"only_if: {asked}, "
                    whole, said, effect = effect, effect[3 : c.start()], effect[c.end() :]
                    if re.match(r"(?:~|this card) is in your ", said):
                        # "You may return it": what has been mentioned last.
                        u.it, u.moved, u.unclear = "This", False, False
                    elif t.it is None and re.match(r"~ (?!and\b)", said) and u.it is None:
                        u.it = "This"  # "If this didn't attack, put a counter on it".
                    if u.it is None and re.match(OF_THE_HOST, whole):
                        u.it = "Host(This)"
                    t = u
                    t.notes["only if"] = only_if
                    t.notes["compared"] = only_if[9:-2]
                    break
                else:
                    raise failed
            if t.provided:
                extra = f"provided: {both(t.provided)}, {extra}"
            effect = t.from_graveyard(effect)
            t.can_say_where = t.can_settle = False
            if "\n" in effect:
                head, *options = effect.split("\n")
                body = t.modal(head[:1].upper() + head[1:], [o.removeprefix("• ") for o in options])
            else:
                body = t.body(effect)
            # The effect can say that as well: "return this card from your graveyard to your hand".
            extra += f"zone: {t.works_in}, " if t.works_in else ""
            if DIED.search(when):
                # Its card is another object now, which `Other` says nothing about. [CR 400.7]
                body = re.sub(
                    r"(\(what: \[[^\]]*?\bIn\(Graveyard\)[^\]]*?), Other(?=[,\]])",
                    r"\1, Not(Among(Now(This)))",
                    body,
                )
            if DIES.search(when) and re.search(ON_THE_DEAD, body):
                # "That creature" is one that is still there: what killed it, if anything.
                if "Among(Host(This))" not in when:
                    raise Refused(f"what becomes of the dead one: {effect!r}")
                body = re.sub(ON_THE_DEAD, r"\1Host(This)", body)
            return f"Triggered(when: {when}, {only_if}{extra}body: {body})"
        raise failed

    def from_graveyard(self, effect: str) -> str:
        """An ability that moves its card out of the graveyard works only there, unless the event was
        what put it there. [CR 113.6m]"""
        if not BURIED.search(hide(effect)[0]):
            return effect
        if '"' in effect:
            raise Refused(effect)
        about = re.search(r"\bThis\b", self.when)
        if (
            self.this_left
            or self.moved
            and re.match(r"\w+\((?:act: \w+, )?what: \[This\]", self.when)
        ):
            self.notes["buried"] = self.what_this_became()
        elif about or self.works_in not in (None, "Graveyard"):
            raise Refused(effect)
        else:
            self.notes["buried"], self.works_in = "This", "Graveyard"
        return re.sub(r"\bthis card\b", "~", effect)

    @remembered
    @open_to_more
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
            if p == "you cycle this card":
                # The card is in the graveyard by then.
                self.it, self.moved, self.notes["cycled"] = "This", True, "yes"
            if p.endswith(" life"):
                self.much = "TriggeringAmount"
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
            self.it, self.much = "This", "TriggeringAmount"
            if to != "Type(Creature)":
                self.that_player = "TriggeringOther"
            else:
                self.that_other = "TriggeringOther"
            return f"Damage(source: [This], to: [{to}]{', combat_only: true' if m[1] else ''})"
        if p == "~ is dealt damage":
            self.it, self.much = "This", "TriggeringAmount"
            return "Damage(source: [], to: [This])"
        if p in ("equipped creature attacks", "enchanted creature attacks"):
            self.it = "Triggering"
            return "Attacks(what: [Among(Host(This))])"
        if p in ("enchanted creature dies", "equipped creature dies"):
            self.it, self.moved = "Triggering", True  # "Return that card", which it is now.
            return "Moves(what: [Among(Host(This))], from: Battlefield, to: Graveyard)"
        for read in (Text.either_event, Text.while_so, Text.steps, Text.done_by, Text.happens_to):
            state = self.copy()
            try:
                found = read(state, p)
            except Refused:
                continue
            if found:
                self.__dict__.update(state.__dict__)
                return found
        raise Refused(f"event {p!r}")

    def either_event(self, p: str) -> str | None:
        """Two events of one ability: "~ enters and at the beginning of your upkeep"."""
        parts = re.split(r" and (?:whenever|when|at) | or (?:whenever|when|at) ", p)
        if len(parts) == 1:
            return (
                "AttacksWith(whom: [Among(Host(This))])"
                if p == "enchanted player is attacked"
                else None
            )
        states = [self.copy() for _ in parts]
        whens = [t.event(part) for t, part in zip(states, parts, strict=True)]
        first = states[0]
        for t in states[1:]:
            if t.by_player or (t.provided, t.together, t.works_in, t.per_turn, t.moved) != (
                first.provided, first.together, first.works_in, first.per_turn, first.moved
            ):  # fmt: skip
                raise Refused(p)
            for name in ("it", "that_player", "that_other", "much"):
                if getattr(t, name) != getattr(first, name):
                    setattr(first, name, None)
        self.__dict__.update(first.__dict__)
        flat = [w[7:-2] if w.startswith("AnyOf([") else w for w in whens]
        return f"AnyOf({listing(flat)})"

    def while_so(self, p: str) -> str | None:
        """An event and what is so as it happens: "~ attacks while you control a Goblin"."""
        if p.startswith("~ attacks while saddled"):
            if p != "~ attacks while saddled":
                raise Refused(p)
            self.it = "This"
            return "Attacks(what: [This, Designated(Saddled)])"
        if m := re.fullmatch(r"(.+?) for the first time each turn", p):
            # Of one of several objects, it would be the first time for each of them.
            if not re.match(r"(?:~|you|enchanted creature|equipped creature) ", p):
                raise Refused(p)
            so = len(self.provided)
            when = self.event(m[1])
            if len(self.provided) > so:
                raise Refused(p)  # The times when that wasn't so would be counted too.
            before = f"HowOften(when: {when}, during: Earlier)"
            self.provided.append(f"Compare({before}, Eq, N(0))")
            self.per_turn = True
            return when
        if m := re.fullmatch(r"(.+?) (?:while|during) (.+)", p):
            during = {
                "your turn": "TurnOf(You)", "an opponent's turn": "TurnOf(Opponents)",
                "each opponent's turn": "TurnOf(Opponents)",
                "each of your turns": "TurnOf(You)", "each of your opponents' turns": "TurnOf(Opponents)",
                "combat": None, "their turn": None,
            }  # fmt: skip
            when = self.event(m[1])
            said = during[m[2]] if m[2] in during else Text(self.cards).condition(m[2])
            if said is None:
                raise Refused(p)
            if said == "Exists([This])" and "what: [This]" in when:
                # "You cycle this card or cycle another card while ~ is on the battlefield".
                said = f"AnyOf([Is(Triggering, [This]), {said}])"
            self.provided.append(said)
            return when
        return None

    def steps(self, p: str) -> str | None:
        """ "The beginning of your upkeep"."""
        if p == "end of combat":
            return "Step(step: EndCombat, whose: Players)"
        m = re.fullmatch(r"the beginning of (.+)", p)
        if not m:
            return None
        p = m[1]
        if p == "the end step":
            return "Step(step: End, whose: Players)"
        if m := re.fullmatch(r"your (first|second) main phase", p):
            return f"MainPhase(whose: You, nth: {1 if m[1] == 'first' else 2})"
        if p == "each combat":
            return "Step(step: BeginCombat, whose: Players)"
        if p == "combat on each opponent's turn":
            self.that_player = "TriggeringPlayer"
            return "Step(step: BeginCombat, whose: Opponents)"
        steps = {"upkeep": "Upkeep", "draw step": "Draw", "end step": "End"}
        whose = {
            "your": "You", "each": "Players", "each player's": "Players",
            "each opponent's": "Opponents", "enchanted player's": "Host(This)",
            "each of your opponents'": "Opponents",
        }  # fmt: skip
        if m := re.fullmatch(r"(.+?) (upkeep|draw step|end step)", p):
            who = whose.get(m[1])
            if who:
                if who != "You":
                    self.that_player = "TriggeringPlayer"
                return f"Step(step: {steps[m[2]]}, whose: {who})"
        if m := re.fullmatch(
            r"the (upkeep|draw step|end step) of enchanted (?:creature|permanent|land|artifact)'s controller",
            p,
        ):
            self.that_player = "TriggeringPlayer"
            self.it = self.that_other = "Host(This)"
            return f"Step(step: {steps[m[1]]}, whose: Controller(Host(This)))"
        return None

    def who_does(self, word: str) -> str:
        who = {
            "you": "You", "a player": "Players", "an opponent": "Opponents",
            "enchanted player": "Host(This)", "another player": "Opponents",
        }.get(word)  # fmt: skip
        if who is None or word == "another player":
            raise Refused(f"who: {word!r}")
        if who != "You":
            self.that_player = "TriggeringPlayer"
        return who

    def some(self, p: str, card: bool = False) -> list[str]:
        """What one of these is, or "one or more" of them: "another artifact you control"."""
        m = re.fullmatch(r"(an?|another|one or more(?: other)?) (.+)", p)
        if not m:
            raise Refused(f"some {p!r}")
        if m[1].startswith("one or more"):
            self.together = True
        what = self.filters(m[2], "card" if card else None)
        if m[1] in ("another", "one or more other"):
            if self.it not in (None, "This") or self.spell:
                raise Refused("other than which")
            what.append("Other")
        return what

    def done_by(self, p: str) -> str | None:
        """What a player does."""
        who_ = r"(you|a player|an opponent|enchanted player)"
        m = re.fullmatch(rf"{who_} (.+)", re.sub(r"^you're ", "you are ", p))
        if not m:
            return None
        who, rest = self.who_does(m[1]), m[2]
        if rest == "cast this spell" and who == "You":
            self.it, self.works_in = "This", "Stack"
            return "Casts(who: You, what: [This])"
        # "Your second card each turn" counts what the same player has done.
        that = "You" if who == "You" else "TriggeringPlayer"
        nth = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5}
        whose = "your" if who == "You" else "their"
        if m := re.fullmatch(rf"draws? {whose} (\w+) card each turn", rest):
            if m[1] not in nth:
                raise Refused(p)
            self.provided.append(f"Compare(HowOften(when: Draws(who: {that})), Eq, N({nth[m[1]]}))")
            return f"Draws(who: {who})"
        if m := re.fullmatch(rf"casts? {whose} (\w+) (.*?)spell (each turn|during .+)", rest):
            if m[1] not in nth:
                raise Refused(p)
            what = self.noun(m[2].strip(), card=True) if m[2].strip() else []
            f = f", what: {listing(what)}" if what else ""
            count = f"HowOften(when: Casts(who: {that}{f}))"
            self.provided.append(f"Compare({count}, Eq, N({nth[m[1]]}))")
            if m[3] != "each turn":
                turn = {
                    "during each opponent's turn": "TurnOf(Opponents)",
                    "during each of your turns": "TurnOf(You)",
                    "during each of your opponents' turns": "TurnOf(Opponents)",
                }.get(m[3])
                if turn is None:
                    raise Refused(p)
                self.provided.append(turn)
            self.it = "Triggering"
            return f"Casts(who: {who}{f})"
        if m := re.fullmatch(r"casts? (.+)", rest):
            what = self.spell_cast(m[1])
            # "Whenever you cast a spell that targets ~, put a counter on it."
            self.it = "This" if "Targets([This])" in what else "Triggering"
            return f"Casts(who: {who}{f', what: {listing(what)}' if what else ''})"
        if m := re.fullmatch(r"plays? a land(?: from (.+))?", rest):
            if m[1]:
                raise Refused(p)
            self.it = "Triggering"
            return f"PlaysLand(who: {who})"
        if m := re.fullmatch(r"sacrifices? (~|.+)", rest):
            self.moved = True
            if m[1] == "~":
                self.it = "This"
                return f"Sacrifices(who: {who}, what: [This])"
            what = self.some(m[1])
            self.it = None if self.together else "Triggering"
            if self.together and who != "You":
                raise Refused(p)  # Once for each player who does it.
            return f"Sacrifices(who: {who}, what: {listing(what)})"
        if m := re.fullmatch(
            r"(discards?|cycles?|cycles? or discards?) (?:(a|another|one or more) (?:(.+) )?cards?|this card)",
            rest,
        ):
            if m[2] is None:
                if who != "You" or m[1] not in ("cycle", "discard"):
                    raise Refused(p)
                self.it = "This"
                self.moved = True
                return (
                    "Does(act: Cycle, what: [This])"
                    if m[1] == "cycle"
                    else "Discards(what: [This])"
                )
            what = self.noun(m[3], card=True) if m[3] else []
            if m[2] == "another":
                what.append("Other")
            self.together = m[2] == "one or more"
            self.by_player = self.together and who != "You"  # Once for each who does it.
            self.it, self.moved = (None if self.together else "Triggering"), True
            f = f", what: {listing(what)}" if what else ""
            # Cycling a card is discarding it. [CR 702.29d]
            if m[1] in ("cycle", "cycles"):
                return f"Does(act: Cycle, who: {who}{f})"
            return f"Discards(who: {who}{f})"
        if m := re.fullmatch(r"(gains?|loses?) life", rest):
            self.much = "TriggeringAmount"
            return f"{'GainsLife' if m[1].startswith('g') else 'LosesLife'}(who: {who})"
        if re.fullmatch(r"draws? a card", rest):
            return f"Draws(who: {who})"
        if who == "You" and rest in ("are dealt damage", "'re dealt damage"):
            self.much = "TriggeringAmount"
            return "Damage(source: [], to: [Among(You)])"
        if m := re.fullmatch(
            rf"attacks?(?: (a player|an opponent|enchanted player))?(?: with ({NUM}) or more (.+))?",
            rest,
        ):
            whom = {
                "a player": "[Player]",
                "an opponent": "[Opponent]",
                "enchanted player": "[Among(Host(This))]",
            }
            f = f", whom: {whom[m[1]]}" if m[1] else ""
            if m[1] and who == "You":
                self.that_player = "TriggeringOther"
            if m[2]:
                kind = m[3].removesuffix(" you control")
                what = [x for x in self.filters(kind) if x != "Type(Creature)"]
                f += f", what: {listing(what)}" if what else ""
                n = number(m[2])
                if n != "N(1)":
                    f += f", least: {n[2:-1]}"
            self.much = "TriggeringAmount"
            return f"AttacksWith(who: {who}{f})"
        acts = {
            "scry": "Scry", "surveil": "Surveil", "proliferate": "Proliferate", "investigate": "Investigate",
            "commit a crime": "CommitCrime", "face a dilemma": "FaceDilemma", "discover": "Discover",
            "manifest dread": "ManifestDread", "open an attraction": "OpenAttraction",
            "populate": "Populate", "time travel": "TimeTravel", "give a gift": "Gift", "clash": "Clash",
            "amass": "Amass", "incubate": "Incubate", "earthbend": "Earthbend", "airbend": "Airbend",
            "waterbend": "Waterbend", "firebend": "Firebend", "learn": "Learn",
            "recruit": "Recruit", "blight": "Blight", "roll to visit your attractions": "RollToVisit",
            "forage": "Forage", "collect evidence": "CollectEvidence",
        }  # fmt: skip
        verb = rest.lower()
        if who != "You":
            verb = re.sub(
                r"^(\w+?)(?:ies\b|s\b)",
                lambda m: m[1] + ("y" if m[0].endswith("ies") else ""),
                verb,
            )
        did = [acts.get(v) for v in re.split(r", or | or |, ", verb)]
        if all(did):
            whens = [f"Does(act: {a}, who: {who})" for a in did]
            return whens[0] if len(whens) == 1 else f"AnyOf({listing(whens)})"
        if m := re.fullmatch(r"expends? (\d+)", rest):
            return f"Expends(who: {who}, n: {m[1]})"
        if m := re.fullmatch(r"(wins?|loses?|flips?) a coin(?: flip)?", rest):
            how = {"w": ", won: true", "l": ", won: false", "f": ""}[m[1][0]]
            return f"Flips(who: {who}{how})"
        if m := re.fullmatch(r"rolls? (?:(one or more dice)|a die|an? (\d+))", rest):
            self.together = bool(m[1])
            return f"Rolls(who: {who}{f', result: {m[2]}' if m[2] else ''})"
        if m := re.fullmatch(r"taps? (an? .+) for mana", rest):
            what = self.some(m[1])
            self.it = "Triggering"
            return f"TappedForMana(what: {listing([*what, f'ControlledBy({who})'])})"
        if m := re.fullmatch(
            r"puts? one or more (\+1/\+1|-1/-1|[a-z]+) counters on (~|an? .+)", rest
        ):
            what = ["This"] if m[2] == "~" else self.some(m[2])
            self.it = "This" if m[2] == "~" else "Triggering"
            self.that_player, self.much = None, "TriggeringAmount"
            return f'CountersPut(kind: "{m[1]}", what: {listing(what)}, by: {who})'
        if re.fullmatch(r"completes? a dungeon", rest):
            return f"CompletesDungeon(who: {who})"
        if re.fullmatch(r"becomes? the monarch", rest):
            return f"Takes(who: {who}, title: Monarch)"
        if re.fullmatch(r"takes? the initiative", rest):
            return f"Takes(who: {who}, title: Initiative)"
        if m := re.fullmatch(r"(searches|search|shuffles?) (?:your|their) library", rest):
            return f"{'Shuffles' if 'hu' in m[1] else 'Searches'}(who: {who})"
        if m := re.fullmatch(r"unlock this door", rest):
            return "UnlocksThis()"
        if m := re.fullmatch(r"unlocks? a door", rest):
            return f"UnlocksDoor(who: {who})"
        if m := re.fullmatch(r"fully unlocks? a Room", rest):
            return f"FullyUnlocks(who: {who})"
        if m := re.fullmatch(r"activates? an? (boast|exhaust|power-up) ability", rest):
            return f"Activates(who: {who}, word: {m[1].title().replace('-Up', 'Up')})"
        if m := re.fullmatch(r"activates? a loyalty ability", rest):
            return f"Activates(who: {who}, loyalty: true)"
        if m := re.fullmatch(r"activates? an ability that isn't a mana ability", rest):
            return f"Activates(who: {who})"
        if who == "You" and (m := re.fullmatch(r"control no (.+)", rest)):
            return f"State({self.condition('you ' + rest)})"
        return None

    def spell_cast(self, p: str) -> list[str]:
        """Which spell: "a red spell from your graveyard that targets ~"."""
        what: list[str] = []
        if m := re.fullmatch(CHOSEN, p):
            one = f'Chosen("{self.chosen(m[4], m[3] != "the chosen")}")'
            return [*self.spell_cast(m[1] + m[5]), f"Not({one})" if m[2] else one]
        if m := re.fullmatch(r"(.+?) that targets (~|you|an? .+)", p):
            p = m[1]
            if m[2] == "~":
                what.append("Targets([This])")
            elif m[2] == "you":
                what.append("Targets([Among(You)])")
            elif m[2] in ("a player", "an opponent"):
                what.append(f"Targets([{m[2].split(' ')[1].title()}])")
            else:
                those = self.filters(m[2].partition(" ")[2])
                what.append(f"Targets({listing(['In(Battlefield)', *those])})")
        if m := re.fullmatch(r"(.+?) from (.+)", p):
            zones = {
                "your graveyard": ["CastFrom(Graveyard)", "OwnedBy(You)"], "a graveyard": ["CastFrom(Graveyard)"],
                "exile": ["CastFrom(Exile)"], "your hand": ["CastFrom(Hand)"],
                "anywhere other than your hand": ["Not(CastFrom(Hand))"],
                "anywhere other than their hand": ["Not(CastFrom(Hand))"],
            }  # fmt: skip
            if m[2] not in zones:
                raise Refused(p)
            p, what = m[1], what + zones[m[2]]
        if m := re.fullmatch(r"(.+?) with mana value (\d+)(?: or (less|greater))?", p):
            how = {"less": "Le", "greater": "Ge", None: "Eq"}[m[3]]
            p, what = m[1], [*what, f"ManaValue({how}, N({m[2]}))"]
        if m := re.fullmatch(r"(.+?) with \{X\} in its mana cost", p):
            p, what = m[1], [*what, "HasX"]
        m = re.fullmatch(r"(an?|another) (?:(.+) )?spell", p)
        if not m:
            raise Refused(f"spell {p!r}")
        if m[1] == "another":
            raise Refused("another than which")
        return [*(self.noun(m[2], card=True) if m[2] else []), *what]

    def happens_to(self, p: str) -> str | None:
        """What an object does, or what is done to it."""
        if m := re.fullmatch(
            r"one or more (\+1/\+1|-1/-1|[a-z]+) counters are put on (~|an? .+)", p
        ):
            what = ["This"] if m[2] == "~" else self.some(m[2])
            self.it = "This" if m[2] == "~" else "Triggering"
            self.much = "TriggeringAmount"
            return f'CountersPut(kind: "{m[1]}", what: {listing(what)})'
        host = r"(?:enchanted|equipped|fortified) (?:creature|permanent|land|artifact|planeswalker)"
        one = rf"~|{host}|(?:~ or another|an?|another|one or more(?: other)?) .+?"
        verbs = (
            r"enters?|leaves? the battlefield|dies?|die|attacks?|blocks?|becomes? |is |are |deals? |"
            r"transforms?|exploits? |explores?|connives?|mutates?|trains?|crews? |saddles? |leaves? "
        )
        m = re.fullmatch(rf"({one}|~ and at least {NUM} other creatures?) ((?:{verbs}).*)", p)
        if not m:
            return None
        who, rest = m[1], m[2]
        if at_least := re.fullmatch(rf"~ and at least ({NUM}) other creatures?", who):
            if rest not in ("attack", "attacks"):
                raise Refused(p)
            self.it = "This"
            n = re.fullmatch(r"N\((\d+)\)", number(at_least[1]))
            if not n:
                raise Refused(p)
            self.provided.append("Is(This, [Attacking])")
            return f"AttacksWith(who: You, least: {int(n[1]) + 1})"
        card = bool(re.search(r"\bcards?\b", who))
        if who == "~":
            what, it = ["This"], "This"
        elif re.fullmatch(host, who):
            what, it = ["Among(Host(This))"], "Triggering"
        elif who.startswith("~ or another "):
            others = self.filters(who.removeprefix("~ or another "))
            what, it = [f"OneOf([This, {all_of(others)}])"], "Triggering"
        elif source := re.fullmatch(r"a source(?: (you control|an opponent controls))?", who):
            if not rest.startswith("deals "):
                raise Refused(p)
            whose = {"you control": "You", "an opponent controls": "Opponents"}.get(source[1])
            what, it = [f"ControlledBy({whose})"] if whose else [], "Triggering"
        else:
            what, it = self.some(who, card), "Triggering"
        whens = []
        # "Enters or attacks", "blocks or becomes blocked by a creature": each with what follows.
        parts = re.split(rf" or (?={verbs})", rest)
        if by := re.fullmatch(r"blocks or becomes blocked by (.+)", rest):
            parts = [f"blocks {by[1]}", f"becomes blocked by {by[1]}"]
        for part in parts:
            state = self.copy()
            state.it, state.that_other = it, None
            state.much = None
            whens.append(state.verb(what, part, len(parts) > 1, card, "permanent" in who))
            # What is known afterwards is only what is so in either case.
            for name in ("it", "that_other", "that_player", "much"):
                if len(whens) > 1 and getattr(self, name) != getattr(state, name):
                    setattr(state, name, None)
            state.moved |= self.moved and len(whens) > 1
            self.__dict__.update(state.__dict__)
        if self.together:
            self.it = None
        return whens[0] if len(whens) == 1 else f"AnyOf({listing(whens)})"

    def verb(self, what: list[str], p: str, several: bool, card: bool, permanent: bool) -> str:
        """One thing that happens to these: "attacks alone", "is dealt damage"."""
        w = listing(what)
        this = what == ["This"]
        p = re.sub(
            r"^(enter|leave|die|attack|block|become|deal|transform|explore|connive)\b", r"\1s", p
        )
        p = re.sub(r"^are ", "is ", p)
        field = "from: Battlefield"
        moves = {
            "enters": "to: Battlefield",
            "enters from a graveyard": "from: Graveyard, to: Battlefield",
            "dies": f"{field}, to: Graveyard",
            "leaves the battlefield": field,
            "is put into a graveyard from the battlefield": f"{field}, to: Graveyard",
            "is put into exile from the battlefield": f"{field}, to: Exile",
        }
        if found := moves.get(p):
            self.moved = p.startswith(("dies", "leaves", "is put"))
            return f"Moves(what: {w}, {found})"
        if p in ("enters under your control", "enters tapped", "enters untapped"):
            state = {"y": "ControlledBy(You)", "t": "Tapped", "u": "Untapped"}[
                p.split(" ")[1][0] if "under" not in p else "y"
            ]
            return f"Moves(what: {listing([*what, state])}, to: Battlefield)"
        if p == "leaves your graveyard":
            self.moved = True
            if not any(x == "In(Graveyard)" for x in what) and "card" not in w:
                return f"Moves(what: {listing([*what, 'OwnedBy(You)'])}, from: Graveyard)"
            raise Refused(p)
        if p in ("is put into your graveyard from the battlefield", "is put into your graveyard from anywhere",
                 "is put into a graveyard from anywhere", "is put into your graveyard from your library"):  # fmt: skip
            yours = [*what, "OwnedBy(You)"] if "your graveyard" in p else what
            if card:
                yours = [*yours, "Not(Token)"]
                if p.endswith("anywhere"):  # Nor is a copy of a spell a card. [CR 108.2]
                    yours = [*yours, "Not(SpellCopy)"]
            origin = {"battlefield": f"{field}, ", "library": "from: Library, "}.get(
                p.split(" ")[-1], ""
            )
            self.moved = bool(origin == f"{field}, ")
            if this and not self.moved:
                self.works_in = "Graveyard"
                if several:
                    raise Refused(p)
            return f"Moves(what: {listing(yours)}, {origin}to: Graveyard)"
        if p == "attacks":
            return f"Attacks(what: {w})"
        if p == "attacks alone":
            return f"Attacks(what: {w}, alone: true)"
        if m := re.fullmatch(
            r"attacks (you|a player|you or a planeswalker you control|one of your opponents|a player or planeswalker)",
            p,
        ):
            whom = {
                "you": "[Among(You)]", "a player": "[Player]", "one of your opponents": "[Opponent]",
                "you or a planeswalker you control": "[OneOf([Among(You), AllOf([Type(Planeswalker), ControlledBy(You)])])]",
                "a player or planeswalker": "[OneOf([Player, Type(Planeswalker)])]",
            }[m[1]]  # fmt: skip
            if m[1] in ("a player", "one of your opponents"):
                if self.together:
                    raise Refused(p)  # Once for each of these players.
                self.that_player = "TriggeringPlayer"
            return f"Attacks(what: {w}, whom: {whom})"
        if p == "attacks and isn't blocked":
            return f"Unblocked(what: {w})"
        if p == "blocks":
            return f"Blocks(what: {w})"
        if p == "becomes blocked":
            return f"BecomesBlocked(what: {w})"
        if m := re.fullmatch(r"(blocks|becomes blocked by) (an? .+)", p):
            if self.together:
                raise Refused(p)
            by = self.filters(m[2].partition(" ")[2])
            if this:
                self.that_other = "TriggeringOther"
            else:
                self.unclear = True
            if m[1] == "blocks":
                return f"Blocks(what: {w}, whom: {listing(by)}, each: true)"
            return f"BecomesBlocked(what: {w}, by: {listing(by)}, each: true)"
        if m := re.fullmatch(r"deals (combat |noncombat )?damage(?: to (.+))?", p):
            if m[1] == "noncombat ":
                raise Refused(p)
            only = ", combat_only: true" if m[1] else ""
            self.much = "TriggeringAmount"
            to = ""
            if m[2]:
                to = f", to: {self.hit(m[2], this)}"
            if permanent:
                w = listing(["In(Battlefield)", *what])  # Not just any source.
            return f"Damage(source: {w}{to}{only})"
        if m := re.fullmatch(r"is dealt (combat )?damage", p):
            self.much = "TriggeringAmount"
            if self.together:
                raise Refused(p)
            if not this:
                # What dealt the damage is what the event is about.
                self.it = "TriggeringOther"
            return f"Damage(source: [], to: {w}{', combat_only: true' if m[1] else ''})"
        simple = {
            "becomes tapped": "Tapped", "becomes untapped": "Untapped", "is turned face up": "TurnedFaceUp",
            "mutates": "Mutates", "transforms": "Transforms", "becomes unattached": "Unattached",
        }  # fmt: skip
        if p == "is turned face up" and "FaceDown" in what:
            # That goes without saying, and by then it isn't any longer. Nor is its kind known.
            w = listing([f for f in what if f != "FaceDown"])
            if re.search(r"Type|Token|Color|Power|Toughness", w):
                raise Refused(p)
        if name := simple.get(p):
            return f"{name}(what: {w})"
        if p == "transforms into ~" and this:
            # Said by the face that it becomes, which is the one that has this ability then.
            return "Transforms(what: [This])"
        if m := re.fullmatch(
            r"becomes the target of (a spell or ability|a spell|an ability)(?: (you control|an opponent controls))?",
            p,
        ):
            by = ["Spell"] if m[1] == "a spell" else ["Not(Spell)"] if m[1] == "an ability" else []
            if m[2]:
                by.append(
                    "ControlledBy(You)" if m[2] == "you control" else "ControlledBy(Opponents)"
                )
            if self.together:
                raise Refused(p)
            if not (this or what == ["Among(Host(This))"]):
                w = listing(["In(Battlefield)", *what])  # Not a creature spell.
            return f"Targeted(what: {w}{f', by: {listing(by)}' if by else ''})"
        acts = {
            "explores": "Explore", "connives": "Connive", "exploits a creature": "Exploit",
            "becomes monstrous": "Monstrosity", "becomes renowned": "Renown", "trains": "Train",
            "becomes crewed": "BecomeCrewed", "evolves": "Evolve", "mentors a creature": "Mentor",
            "crews a Vehicle": "Crew", "saddles a Mount": "Saddle",
        }  # fmt: skip
        if act := acts.get(p):
            if p in ("mentors a creature", "exploits a creature"):
                self.that_other = "TriggeringOther"  # "That creature" is the other one.
            return f"Does(act: {act}, what: {w})"
        if m := re.fullmatch(r"is tapped for mana", p):
            self.that_player = "TriggeringPlayer"
            return f"TappedForMana(what: {w})"
        raise Refused(f"event {p!r}")

    def hit(self, p: str, this: bool) -> str:
        """What is dealt damage, as a list of filters."""
        players = {
            "a player": "[Player]", "an opponent": "[Opponent]", "you": "[Among(You)]",
            "one of your opponents": "[Opponent]",
        }  # fmt: skip
        if found := players.get(p):
            if p != "you":
                self.that_player = "TriggeringPlayer"
            return found
        either = {
            "a player or planeswalker": "[OneOf([Player, Type(Planeswalker)])]",
            "a player or battle": "[OneOf([Player, Type(Battle)])]",
            "an opponent or battle": "[OneOf([Opponent, Type(Battle)])]",
        }
        if found := either.get(p):
            return found
        if p == "~":
            return "[This]"
        if not re.match(r"an? ", p) or self.together:
            raise Refused(p)
        if this:
            self.that_other = "TriggeringOther"
        else:
            self.unclear = True
        return listing(self.filters(p.partition(" ")[2]))


def compare(name: str) -> Callable[[re.Match[str]], list[str]]:
    def meaning(m: re.Match[str]) -> list[str]:
        how = {"less": "Le", "greater": "Ge", None: "Eq"}[m[3]]
        return [f"{name}({how}, N({m[2]}))"]

    return meaning


#: "Creatures [of the chosen type] you control", with what is before and after it.
CHOSEN = (
    r"(.+?)(?: (?:of|(that (?:aren't|isn't) of)|that (?:are|is) of) (the chosen|that) "
    r"((?:creature |land )?type|color))(| .+)"
)

#: Abilities that a card has by a word, with a cost of its own. [CR 702.1d]
A_WORD = (
    "cycling|flashback|awaken|kicker|morph|disturb|warp|suspend|foretell|eternalize|embalm|escape|"
    "unearth|madness"
)


def having(*said: str) -> list[str]:
    """ "With flashback or disturb"."""
    found = ["HasMorph" if w == "morph" else f"Has({w.title()})" for w in said]
    return found if len(found) == 1 else [f"OneOf([{', '.join(found)}])"]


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
        # The first is the text before.
        rf"with(out)? ({'|'.join(sorted(PLAIN, key=len, reverse=True))}|flashback|toxic|crew)",
        lambda m: [f"{'Not(' * bool(m[2])}Has({PLAIN.get(m[3], m[3].title())}){')' * bool(m[2])}"],
    ),
    (
        # A variant of it is one too: "with cycling" finds typecycling. [CR 702.29e, 702.33c]
        rf"with (?:(?:an? )?({A_WORD}) abilit(?:y|ies)|({A_WORD})(?: or ({A_WORD}))?)",
        lambda m: having(*(w for w in m.groups()[1:] if w)),
    ),
    (r"you own", ["OwnedBy(You)"]),
    (r"other than ~", ["Other"]),
    (r"with an? ([a-z]+|[+-]1/[+-]1) counter on (?:it|them)", lambda m: [f'HasCounter("{m[2]}")']),
    (r"with (?:a counter|counters) on (?:it|them)", ["HasCounter(None)"]),
]
SUFFIXES_FITTING = Finder(SUFFIXES, lambda pattern: re.compile(rf"(.+?) {pattern}"))


def gained(t: Text, text: str) -> str:
    """The keywords in "flying and haste", as abilities."""
    return listing(abilities_in(t, text))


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
    value = m[2] or m[4]
    if re.search(r"\b(?:its|his|her|their)\b", value):
        raise Refused("whose power")
    amount = None
    if re.search(r"\bit\b", value) and m[1] == "~" and not t.targets:
        # "~ deals damage equal to the number of counters on it to target creature".
        state = deepcopy(t)
        state.it = "This"
        amount = state.value(value)
    to = recipient(t, m[3])
    return [f"Damage(to: {to}, amount: {amount or t.value(value)})"]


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


@rule(
    rf"(you may )?exile (.+?) with ({NUM} time counters|a number of time counters) on it"
    r"( equal to its mana value)?(\. If it doesn't have suspend, it gains suspend)"
)
def suspended(t: Text, m: re.Match[str]) -> list[str]:
    if ("number of" in m[3]) != bool(m[4]):
        raise Refused(m[0])
    slot, out = t.new_slot(), []
    if hand := re.fullmatch(r"an? (?:(.+) )?card from your hand", m[2]):
        kind = t.noun(hand[1], card=True) if hand[1] else []
        chosen = t.new_slot()
        out = [f'Choose(from: {listing(["In(Hand)", "OwnedBy(You)", *kind])}, slot: "{chosen}")']
        what = f'Slot("{chosen}")'
    else:
        what = t.moving(m[2])
    it = f'Slot("{slot}")'
    count = f"ManaValue({it})" if m[4] else number(m[3].split(" ")[0])
    out += [
        f'Move(what: {what}, to: Exile, slot: "{slot}")',
        f'PutCounters(kind: "time", count: {count}, on: {it})',
        f"Lasting(what: Those({it}, [Not(Has(Suspend))]), until: Forever, "
        "does: [Gain([Keyword(SuspendOnly)])])",
    ]
    return [f"May(then: {listing(out)})"] if m[1] else out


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


def subject(t: Text, m: re.Match[str]) -> str:
    """Who does it: who is named, whoever did the last thing, or you."""
    if m[1]:
        return t.player(m[1])
    # "Draws" goes on about the player before, and "draw" is about you.
    verb = m[0].split(" ")[0]
    if t.subject and t.subject == t.notes.get("each of them"):
        return t.subject  # "Two target players each draw a card and lose 1 life".
    if verb.endswith("s") and not verb.endswith("ss"):
        if t.subject in (None, "You"):
            raise Refused(f"who {verb}")
        return t.subject
    return "You"


@rule(rf"(?:({PLAYER}) )?(gain|lose)s? ({NUM}) life")
def life(t: Text, m: re.Match[str]) -> list[str]:
    return [f"{m[2].title()}Life(who: {subject(t, m)}, amount: {t.amount(m[3])})"]


def same_for_all(who: str, amount: str) -> None:
    """Refuses "each opponent loses life equal to the number of cards in their hand": another number for
    each of them, and none of a player who was mentioned before."""
    if re.match(r"Players|Opponents|All\(|Each\(", who) and re.search(
        r"\b(?:they|their)\b", amount
    ):
        raise Refused(f"another number for each of them: {amount!r}")


@rule(rf"(?:({PLAYER}) )?(gain|lose)s? (\d+) life for each (.+)")
def life_each(t: Text, m: re.Match[str]) -> list[str]:
    who, n = subject(t, m), t.each(m[4])
    same_for_all(who, m[4])
    return [
        f"{m[2].title()}Life(who: {who}, amount: {n if m[3] == '1' else f'Times({m[3]}, {n})'})"
    ]


@rule(rf"(?:({PLAYER}) )?(gain|lose)s? life equal to (.+)")
@rule(rf"(?:({PLAYER}) )?(gain|lose)s? X life, where X is (.+)")
def life_equal(t: Text, m: re.Match[str]) -> list[str]:
    who = subject(t, m)
    same_for_all(who, m[3])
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
        each = t.each(m[6])
        if what.startswith("All(") and "Defender" in each:  # Each has its own. [CR 508.5a]
            one = f'Slot("{t.new_slot()}")'
            each = re.sub(r"\bDefender\b", f"DefenderFor({one})", each)
            does = f"Lasting(what: {one}, does: [{boost(m, 2, each)}])"
            return [f"ForEach(what: {what}, slot: {one[5:-1]}, do: [{does}])"]
        return [f"Lasting(what: {what}, does: [{boost(m, 2, each)}])"]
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


@rule(
    r"(?:(you|target player|target opponent) )?gains? control of (.+?)(?: (until end of turn|for as long as .+))?"
)
def control(t: Text, m: re.Match[str]) -> list[str]:
    who = subject(t, m)  # "That player untaps it and gains control of it".
    if " for as long" in m[2] or ("~" in m[2] and who == "You"):
        raise Refused(m[2])
    if m[3] and m[3] not in DURATIONS:
        raise Refused(f"duration {m[3]!r}")
    last = DURATIONS[m[3]] if m[3] else "Forever"
    until = "" if last == "EndOfTurn" else f", until: {last}"
    return [f"Lasting(what: {t.thing(m[2])}, does: [Control({who})]{until})"]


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


@rule(r"sacrifice (~|it|that (?:creature|permanent|artifact|land|enchantment|token))")
def sacrifice_this(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    if t.moved and m[1] != "~" and (m[1] == "it" or t.it in (None, "This")):
        raise Refused("it has left")
    # Doubled, "that token" is two of them, and all are sacrificed. [CR 614.1a]
    every = ", count: N(1000)" if what == MADE else ""
    return [f"Sacrifice(who: You, what: [{'This' if what == 'This' else f'Among({what})'}]{every})"]


@rule(rf"(?:({PLAYER}) )?sacrifices? ({NUM}|another) (.+?)(?: of their choice)?")
def sacrifice(t: Text, m: re.Match[str]) -> list[str]:
    who, other = subject(t, m), ["Other"] if m[2] == "another" else []
    n = "" if other or t.amount(m[2]) == "N(1)" else f", count: {t.amount(m[2])}"
    if "control" in m[3] or other and who.startswith("Controller(") and not t.targets:
        raise Refused(m[3])  # Another than theirs, which isn't this.
    if other and t.targets and not t.players[-1]:
        other = ["Not(Among(Target(0)))"]  # "Its controller sacrifices another land".
        if len(t.targets) > 1:
            raise Refused(m[0])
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
            # "Are Foods", of several.
            out.append(t.subtype(left.pop(0))[len('Subtype("') : -len('")')])
            continue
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


@rule(r"you may shuffle")
def may_shuffle(t: Text, m: re.Match[str]) -> list[str]:
    return ["May(then: [Shuffle()])"]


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


#: Words for what the sentences before were about.
ABOUT_IT = re.compile(
    r"\b(?:it|its|that|those|them|they|their|this way|(?:the|a) cop(?:y|ies)|the tokens?|the rest|the others?|"
    r"the (?:sacrificed|discarded|exiled|returned|revealed|tapped|milled))\b",
    re.I,
)


def sentences(text: str) -> list[str]:
    """Those of an ability in quotes belong to it."""
    out: list[str] = []
    for s in re.split(r'(?<=\.) |(?<=\.") ', text):
        if out and out[-1].count('"') % 2:
            out[-1] += " " + s
        else:
            out.append(s)
    return out


def one_condition(text: str) -> None:
    """Whether all of these sentences are about "if you do": the later ones have to say so."""
    for s in sentences(text)[1:]:
        if not ABOUT_IT.search(s) or re.match(
            r"(?:Then if|If (?:you|they|that player) (?:do|don't)|Otherwise)\b", s
        ):
            raise Refused(f"when to do this: {s!r}")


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
    t.subject = None
    if re.search(r"(?:, then|,? and) you may ", m[1]):
        raise Refused(m[1])  # Another choice, whatever this one was.
    if re.search(r", then you ", m[1]):
        raise Refused(m[1])  # "Then you put the rest on the bottom": that isn't up to them.
    if re.search(r" at the beginning of (?:the|your) next ", m[1]):
        raise Refused("whether it is decided now or then")
    if re.search(r" (?:unless (?!you\b)|if (?!able\b))", m[1]):
        raise Refused("who decides first")
    return [f"May(then: {listing(even_if_empty(t.effects(m[1] + '.')))})"]


def even_if_empty(found: list[str]) -> list[str]:
    """Discarding a whole hand is possible with no cards in it, unlike discarding cards that aren't
    there, and can be chosen for what comes after, as rulings of Clive and others say."""
    whole = r"these: All\(\[In\(Hand\), OwnedBy\((\w+)\)\]\)"
    return [re.sub(whole, r"count: HandSize(\1)", found[0]), *found[1:]] if found else found


#: "The damage can't be prevented", for a spell that deals some only once.
SURELY = "Rules(rules: [Cant(what: PreventDamage(by: [This]))])"


def fewer_changes(usual: list[str], other: list[str]) -> bool:
    """Whether something gets less than otherwise: "becomes an artifact creature 4/3 [...] it has
    base power and toughness 1/1 instead"."""
    if len(usual) != 1 or len(other) != 1 or not other[0].startswith("Lasting("):
        return False
    kinds = [set(re.findall(r"(?:does: \[|\), )([A-Z]\w+)\(", e[0])) for e in (usual, other)]
    return kinds[1] < kinds[0]


@rule(r"([^.]+)\. If ([^.,]+), (?:instead ([^.]+)|([^.]+) instead)")
def instead(t: Text, m: re.Match[str]) -> list[str]:
    begun, before, slots = t.begun, len(t.targets), t.slots
    state = t.copy()
    try:
        usual = t.clause(m[1])
    except Refused:
        # "Draw a card, then discard a card. If ..., instead draw two cards": instead of both.
        if begun:
            raise
        t.__dict__.update(state.__dict__)
        usual = t.effects(m[1] + ".")
    then, middle = t.copy(), len(t.targets)
    then.slots = slots  # What comes after this is about what either of them found.
    then.condition(m[2])  # Which "it" may be about.
    if re.match(r"(?:search|exile|return|destroy|draw|discard)\b", m[3] or ""):
        then.subject = None  # That is for you to do, whoever shuffled just before.
    cond, text = t.condition(m[2]), spell_does(t, m[2], m[3] or m[4])
    if n := re.fullmatch(rf"~ deals ({NUM}) damage", text):
        # To what it is dealt goes without saying.
        if len(usual) != 1 or not (d := re.fullmatch(r"(Damage\(to: .+), amount: .+?\)", usual[0])):
            raise Refused(m[0])
        other = [f"{d[1]}, amount: {then.amount(n[1])})"]
    elif n := re.fullmatch(rf"create ({NUM}) of those tokens", text):
        if len(usual) != 1 or not (
            d := re.fullmatch(r"Create\((?:count: .+?, )?(token: .+)", usual[0])
        ):
            raise Refused(m[0])
        other = [f"Create(count: {then.amount(n[1])}, {d[1]}"]
    else:
        other = then.effects(text + ".") if m[3] else then.clause(text)
    if not usual or not other:
        raise Refused(m[0])  # Only targets, which would have to be others.
    made, too = (re.findall(r'slot: "([^"]+)"', str(e)) for e in (usual, other))
    if any(f'Slot("{name}")' in str(other) for name in set(made) - set(too)):
        raise Refused(m[0])  # Only the last part of what was said before is replaced.
    # What comes later finds what either of them has brought up.
    names = [re.findall(r'slot: "([^"]+)"', str(e)) for e in (other, usual)]
    if len(names[0]) == len(names[1]):
        same = dict(zip(*names, strict=True))
        other = [re.sub(r'"([^"]+)"', lambda n: f'"{same.get(n[1], n[1])}"', e) for e in other]
    if " becomes " in m[1] and re.search(r"\b(?:it|that [a-z]+) has ", text):
        raise Refused("what else it becomes")
    if m[4] and text.startswith("you may ") and not m[1].lower().startswith("you may "):
        # Whoever doesn't do the other thing does the usual one.
        if len(other) != 1 or not other[0].startswith("May(then: ") or "or_else" in other[0]:
            raise Refused(m[0])
        other = [f"{other[0][:-1]}, or_else: {listing(usual)})"]
    kind = [re.match(r"\w+", e[0]) for e in (usual, other)]
    # It does the same with another number, or the same and then more. If it does something else,
    # it has to be clear how much of what was said before is replaced.
    if begun and (
        len(usual) != 1
        or (len(other) != 1 and other[:1] != usual)
        or str(kind[0] and kind[0][0]) != str(kind[1] and kind[1][0])
    ):
        raise Refused(m[0])
    if fewer_changes(usual, other):
        raise Refused(f"whether the rest of it still happens: {m[0]!r}")
    about = [i for i in range(before, middle) if f"Target({i})" in str(other)]
    if len(then.targets) > middle or len(about) < middle - before:
        # What isn't done has no targets. [CR 702.33g, 702.174m, 702.194c]
        yes = re.fullmatch(r'Paid\("([^"]+)"\)', cond)
        if not yes:
            raise Refused("instead of which target")
        for i in range(before, len(then.targets)):
            if i not in about:
                then.targets[i] = only_when(then.targets[i], yes[1], i >= middle)
    elif about_these(usual) != about_these([e for e in other if e != SURELY]):
        raise Refused(f"what is 'it' in {m[0]!r}")
    t.targets, t.players = then.targets, then.players
    t.slots, t.used_x = max(t.slots, then.slots), t.used_x or then.used_x
    t.gone |= any(f.startswith(LEAVES) for f in [*usual, *other])
    # What was found or made is one thing or another from here on.
    t.seen = t.these = t.made = None
    return [f"If(cond: {cond}, then: {listing(other)}, or_else: {listing(usual)})"]


@rule(r"if (.+?), (.+)")
def conditional(t: Text, m: re.Match[str]) -> list[str]:
    if ". " in m[2] or re.search(r"\binstead\b", m[2]):
        raise Refused(m[2])
    cond, before = t.condition(m[1]), len(t.targets)
    t.subject = None
    t.notes["compared"] = cond
    unclear = t.unclear
    if re.match(r"~ (?:is|has|isn't|doesn't)\b", m[1]) and not (t.targets or t.spell):
        # "It" is not something that was made before.
        t.made, t.it, t.unclear = None, "This", False
    then = t.effects(spell_does(t, m[1], m[2]) + ".")
    t.unclear |= unclear
    if said := paid(m[1]):
        # Those are chosen only if it was paid. [CR 702.33g, 702.174m, 702.194c]
        if t.spell:
            for i in range(before, len(t.targets)):
                t.targets[i] = only_when(t.targets[i], said[0], said[1])
        elif len(t.targets) > before:
            raise Refused("targets of an ability")
    return [f"If(cond: {cond}, then: {listing(then)})"]


#: Cards with two sets of characteristics, and what the engine calls the second one.
KeywordRule = Callable[["Parser", "re.Match[str]"], list[str]]
#: Keywords that need more than the tables above. The first whose pattern fits decides.
KEYWORDS: list[tuple[re.Pattern[str], KeywordRule]] = []
KEYWORDS_FITTING = Finder(KEYWORDS)


def keyword_rule(pattern: str) -> Callable[[KeywordRule], KeywordRule]:
    """What a keyword as it is printed means: "Devour artifact 2"."""
    compiled = re.compile(pattern, re.I)

    def add(f: KeywordRule) -> KeywordRule:
        KEYWORDS.append((compiled, f))
        return f

    return add


# ---- Keywords of spells ----

#: What is said about how a spell was paid for.
PAID = (
    r"(?:this spell|~|it|he|she) (?:was|wasn't) (?:kicked(?: with its (?:\{[^}]+\})+ kicker)?|"
    r"bargained|cast using teamwork)|it's bargained|the gift (?:was|wasn't) promised|"
    r"evidence (?:was|wasn't) collected|"
    r"(?:this spell's|~'s|its|his|her) [a-z-]+ cost (?:was|wasn't) paid"
)
#: "Choose one. If this spell was kicked, choose any number instead."
MORE_MODES = re.compile(rf"Choose one\. If ({PAID}), choose (both|any number) instead\.")


def paid(p: str) -> tuple[str, bool] | None:
    """The name of the cost that this is about, and whether it has to have been paid."""
    if not re.fullmatch(PAID, p):
        return None
    yes = "wasn't" not in p
    if m := re.search(rf"with its ({MANA}) kicker", p):
        return f"{m[1]} kicker", yes
    if p.startswith("evidence"):
        return "extra", yes
    if m := re.search(r" ([a-z-]+) cost ", p):
        if m[1] == "additional":
            return "extra", yes
        if m[1] not in WITH_COST:
            raise Refused(f"cost {m[1]!r}")
        return WITH_COST[m[1]], yes
    words = {"kicked": "Kicker", "bargained": "Bargain", "teamwork": "Teamwork", "gift": "Gift"}
    return next(name for word, name in words.items() if word in p), yes


def only_when(target: str, name: str, yes: bool) -> str:
    """A target that is chosen only if this was paid, or only if it wasn't."""
    m = re.fullmatch(r"\((what: .+?\])(?:, min: N\((\d+)\))?(?:, max: N\((\d+)\))?\)", target)
    if not m:
        raise Refused(f"how many: {target!r}")
    once = f'OncePaid("{name}")' if yes else f'Sum([N(1), Times(-1, OncePaid("{name}"))])'

    def times(n: str | None) -> str:
        return {None: once, "0": "N(0)", "1": once}.get(n, f"Times({n}, {once})")

    return f"({m[1]}, min: {times(m[2])}, max: {times(m[3])})"


#: What `paid` calls the costs that come on top of others.
def spell_does(t: Text, cond: str, text: str) -> str:
    """What happens if this is so. "If this spell was kicked, it also deals": the spell does."""
    text = text.removeprefix("also ")
    if not paid(cond):
        return text
    if t.spell and re.search(r"\b(?:this spell|~|it)\b", cond):
        text = re.sub(r"^it (also )?deals ", r"~ \1deals ", text)
    text = re.sub(r"\b(gets?) an additional (?=[+-])", r"\1 ", text)
    return re.sub(r"^also |(?<= )also (?=(?:deals?|gains?|gets?) )", "", text)


def in_order(line: str) -> str:
    """With the condition first: "Draw a card if this spell was kicked"."""
    out = []
    for s in re.split(r"(?<=\.) ", line):
        m = re.fullmatch(rf"(Then )?(?:Also )?([^.\"]+?)( instead)? (if|unless) ({PAID})\.", s)
        if m and not s.startswith("This spell") and not re.match(r"(?:If|When|Whenever|At) ", m[2]):
            cond = m[5]
            if m[4] == "unless":
                if "wasn't" in cond or " was " not in cond:
                    raise Refused(s)
                cond = cond.replace(" was ", " wasn't ")
            does = m[2][:1].lower() + m[2][1:]
            s = f"{m[1] or ''}If {cond}, {does}{m[3] or ''}."
        out.append(s)
    return " ".join(out)


#: "10—19 | [effect]", or "15+ | [effect]".
ROW = re.compile(r"(\d+)(?:(?:[—–-]| or )(\d+)|(\+))? (?:\||—) (.+)")


#: A paragraph that replaces what the one before it says.
INSTEAD_IF = re.compile(
    r"(?:[A-Z][\w' ]+ — )?(?!(?:If|When|Whenever|At|As) )[^.\"]+ instead if [^.\"]+\.(?: [^\n]+)?"
)


def if_first(m: re.Match[str]) -> str:
    """[ability word], [this] instead if [that]."""
    return f"{m[1]}If {m[3]}, {m[2][:1].lower()}{m[2][1:]} instead."


def lines_of(text: str) -> list[str]:
    """The abilities, each with its modes, which are written the same for all keywords."""
    text = re.sub(
        rf"^Tiered((?:\n• [^\n]+? — {MANA} — [^\n]+)+)$",
        lambda m: "Tiered\nChoose one —" + re.sub(r"• [^\n]+? — (?=\{)", "• + ", m[1]),
        text,
        flags=re.M,
    )
    text = re.sub(
        rf"^Spree((?:\n\+ {MANA} — [^\n]+)+)$",
        lambda m: "Spree\nChoose one or more —" + m[1].replace("\n+", "\n• +"),
        text,
        flags=re.M,
    )
    text = re.sub(r"^(?=(?:\{P\})+ — )", "• ", text, flags=re.M)
    text = re.sub(r"^(\d+) or less \|", r"1—\1 |", text, flags=re.M)  # Of a results table.
    if m := re.search(r"^As an additional cost to cast this spell, you may (collect evidence|behold an? \w+)", text, re.M):  # fmt: skip
        done = "evidence was collected" if m[1][0] == "c" else rf"a{m[1][8:]} was beheld"
        text = re.sub(rf"(?i)\b{done}\b", "this spell's additional cost was paid", text)
    text = re.sub(r"^(\d+) or less(?= \|)", r"1—\1", text, flags=re.M)
    lines: list[str] = []
    for line in filter(None, (x.strip() for x in text.split("\n"))):
        # So does what happens before the fight that is told of there.
        if lines and re.search(r"\bThe creature you control gets .+ before it fights\b", line):
            lines[-1] += " " + re.sub(r"^\w+ — ", "", line)
            continue
        # Modes belong to what is before them.
        if (line.startswith("•") or ROW.fullmatch(line)) and lines:
            lines[-1] += "\n" + line
        elif lines and INSTEAD_IF.fullmatch(line) and not re.search(r"[:\n]", lines[-1]):
            # "Threshold — [Effect] instead if ..." is about the paragraph before it.
            lines[-1] += " " + re.sub(r"^[A-Z][\w' ]+ — ", "", line)
        else:
            lines.append(line)
    # "Add {B}{B}{B}{B}{B} instead if there are seven or more cards in your graveyard."
    turned = (
        re.sub(r"^((?:[A-Z][a-z]+ — )?)([A-Z][^.:\"]*?) instead if ([^.\"]+)\.$", if_first, x)
        for x in lines
    )
    return [x if "\n" in x else in_order(x) for x in turned]


def bracketed(whole: str, less: str) -> str:
    """The definition of a spell with cleave: the first one is with what is in square brackets,
    the second one without it. They may differ only in what something has to be like."""
    for start in re.finditer(r"(?:what: |from: |All\()\[", whole):
        ends, depth = [start.end()], 0
        for i in range(start.end(), len(whole)):
            depth += (whole[i] in "([") - (whole[i] in ")]")
            if depth < 0:
                ends.append(i + 2)
                break
            if not depth and whole.startswith(", ", i + 1):
                ends.append(i + 3)
        for a in ends:
            for b in ends:
                if a >= b:
                    continue
                rest = whole[:a] + whole[b:] if b < ends[-1] else whole[: a - 2] + whole[b - 2 :]
                if a == ends[0] and b == ends[-1]:
                    rest = whole[:a] + whole[b - 2 :]
                if rest == less and "In(" not in whole[a:b]:
                    return f"{whole[:a]}Bracketed([{whole[a : b - 2]}]){whole[b - 2 :]}"
    raise Refused("what is in brackets")


def linked(out: list[str]) -> list[str]:
    """With what was paid called as the keywords of this card call it. [CR 607.2i, 702.33e]"""
    text = "\n".join(out)
    several = re.findall(r'word: Kicker, [^\n]*?name: "([^"]+)"', text)
    if several or "word: Multikicker" in text:
        if 'OncePaid("Kicker")' in text or 'name: "Kicker"' in text:
            raise Refused("kicked how often")
        names = several or ["Multikicker"]
        for word, join in (("TimesPaid", "Sum"), ("Paid", "AnyOf")):
            each = [f'{word}("{n}")' for n in names]
            whole = each[0] if len(each) == 1 else f"{join}({listing(each)})"
            text = re.sub(rf'\b{word}\("Kicker"\)', lambda _, w=whole: w, text)  # type: ignore[misc]
    text = text.replace("OncePaid(", "TimesPaid(")
    for name in set(re.findall(r'Paid\("([^"]+)"\)|if_paid: \(name: "([^"]+)"', text)):
        n = name[0] or name[1]
        # The condition of modes has a name as well, which pays for nothing.
        there = re.sub(r'if_paid: \(name: "[^"]+"', "", text)
        if not re.search(
            rf'word: {re.escape(n)}\b|Keyword\({re.escape(n)}\)|name: "{re.escape(n)}"', there
        ):
            raise Refused(f"nothing is paid as {n!r}")
    # Otherwise the text that depends on it wasn't understood as that.
    for word in ("Kicker", "Multikicker", "Bargain", "Teamwork"):
        if re.search(rf"(?:word: |Keyword\(){word}\b", text) and not re.search(
            r'Paid\("|if_paid', text
        ):
            raise Refused(word.lower())
    return text.split("\n") if out else out


@keyword_rule(rf"(entwine|escalate|overload|cleave|multikicker)(?: ({MANA})|—(.+))")
def cost_of_spell(p: Parser, m: re.Match[str]) -> list[str]:
    if "{X}" in (m[2] or ""):
        raise Refused(m[0])
    cost = [f'Mana("{m[2]}")'] if m[2] else p.words_cost(m[3])
    return [f"Named(word: {m[1].title()}, cost: {listing(cost)})"]


@keyword_rule(rf"kicker ({MANA}) and/or ({MANA})")
def two_kickers(p: Parser, m: re.Match[str]) -> list[str]:
    if "{X}" in m[0]:
        raise Refused(m[0])
    return [f'Named(word: Kicker, cost: [Mana("{c}")], name: "{c} kicker")' for c in (m[1], m[2])]


@keyword_rule(rf"awaken (\d+)—({MANA})")
def awaken(p: Parser, m: re.Match[str]) -> list[str]:
    return [f'Named(word: Awaken, n: N({m[1]}), cost: [Mana("{m[2]}")])']


@keyword_rule(rf"splice onto (arcane|instant or sorcery)(?: ({MANA})|—(.+))")
def splice(p: Parser, m: re.Match[str]) -> list[str]:
    onto = {"arcane": 'Subtype("Arcane")'}.get(
        m[1].lower(), "OneOf([Type(Instant), Type(Sorcery)])"
    )
    cost = [f'Mana("{m[2]}")'] if m[2] else p.words_cost(m[3])
    return [f"Named(word: Splice, what: [{onto}], cost: {listing(cost)})"]


@keyword_rule(r"cipher|epic|fuse|aftermath|paradigm|spree|tiered")
def plain_of_spell(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Keyword({m[0].title()})"]


@keyword_rule(r"teamwork (\d+)")
def teamwork(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Named(word: Teamwork, n: N({m[1]}))"]


@keyword_rule(r"gift (a card|a food|a treasure|a tapped fish|an octopus|an extra turn)")
def gift(p: Parser, m: re.Match[str]) -> list[str]:
    who = 'who: PaidWith("Gift")'

    def sea(kind: str, n: int) -> str:
        return (
            f'token: New(colors: [Blue], types: [Creature], subtypes: ["{kind}"], '
            f"power: N({n}), toughness: N({n}))"
        )

    # [CR 702.174d..702.174i]
    effect = {
        "a card": f"Draw({who})",
        "a food": f"Create({who}, token: Named(Food))",
        "a treasure": f"Create({who}, token: Named(Treasure))",
        "a tapped fish": f"Create({who}, tapped: true, {sea('Fish', 1)})",
        "an octopus": f"Create({who}, {sea('Octopus', 8)})",
        "an extra turn": f"ExtraTurn({who})",
    }[m[1].lower()]
    return [f"Named(word: Gift, ability: Spell(effects: [{effect}]))"]


@rule(r"choose ((?:any number of )?target .+)")
def choose_target(t: Text, m: re.Match[str]) -> list[str]:
    # What is done to it comes later.
    if t.targets or " and " in m[1] or "opponent" in m[1] or "player" in m[1]:
        raise Refused(m[0])
    t.target(m[1])
    return []


@rule(
    r"choose (any target|target creature), then choose another target( creature)? for each time "
    r"this spell was kicked"
)
def target_for_each_kick(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or bool(m[2]) != (m[1] == "target creature"):
        raise Refused(m[0])
    n = 'Sum([N(1), TimesPaid("Kicker")])'
    what = "Type(Creature)" if m[2] else "AnyTarget"
    t.targets.append(f"(what: [{what}], min: {n}, max: {n})")
    t.players.append(not m[2])
    return []


@rule(r"(any number of target creatures) can't block this turn")
def several_cant_block(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Rules(rules: [Cant(what: Block(what: [Among({t.thing(m[1])})]))])"]


@rule(r"(create .+? tokens?(?: with [a-z, ]+?)?) for each (.+)")
def create_each(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(m[1])
    if len(found) != 1 or not found[0].startswith("Create(token: "):
        raise Refused(m[0])
    return [f"Create(count: {t.each(m[2])}, {found[0].removeprefix('Create(')}"]


@rule(r"([^.]+), where X is (the number of [^.]+)")
def where_x(t: Text, m: re.Match[str]) -> list[str]:
    if t.has_x:
        raise Refused("which X")
    before = len(t.targets)
    t.has_x = True
    found = t.clause(m[1])
    t.has_x = t.used_x = False
    value = t.value(m[2])
    if "Other" in value or "{X}" in str(found):
        raise Refused(m[0])
    if sum(bool(re.search(r"\bX\b", f)) for f in found) > 1:
        raise Refused("worked out only once")  # `where_any_x` can. [CR 608.2h]
    new = [re.sub(r"\bX\b", value, x) for x in t.targets[before:]]
    # How many targets there are is decided before anything else can be counted.
    if new != t.targets[before:] and "TimesPaid" not in value:
        raise Refused("how many targets")
    t.targets[before:] = new
    t.notes["X of"] = value
    return [re.sub(r"\bX\b", value, f) for f in found]


def kicked_static(p: Parser, line: str) -> list[str] | None:
    """ "If ~ was kicked, it enters with two +1/+1 counters on it and with haste"."""
    if m := re.fullmatch(
        rf"~ enters with ({NUM}) ({COUNTERS}) counters? on (?:it|him|her) for each (.+)", line
    ):
        n, times = number(m[1]), Text(p).each(m[3])
        if n == "X" or "Other" in times:
            raise Refused(line)
        c = times if n == "N(1)" else f"Times({n[2:-1]}, {times})"
        return [f'Replace(would: Enter(), does: [Counters(kind: "{m[2]}", count: {c})])']
    m = re.fullmatch(
        rf"If ([^,]+), (?:it|~|he|she) enters with ({NUM}) ({COUNTERS}) counters? on "
        r'(?:it|him|her)(?: and with (?:([a-z, ]+)|"(.+)"))?',
        line,
    )
    if not m or not paid(m[1]) or number(m[2]) == "X":
        return None
    cond = Text(p).condition(m[1])
    out = [
        f'Replace(would: Enter(), only_if: {cond}, does: [Counters(kind: "{m[3]}"{count(m[2])})])'
    ]
    if m[4] or m[5]:
        has = gained(Text(p), m[4]) if m[4] else listing(p.abilities(m[5], False, False))
        # As long as it is there, which a copy of it knows nothing of. [CR 707.2]
        out.append(f"Static(what: [This], only_if: {cond}, does: [Gain({has})])")
    return out


# ---- Keywords about what is paid ----

WITH_COST |= {
    "disturb": "Disturb",
    "emerge": "Emerge",
    "more than meets the eye": "MoreThanMeetsTheEye",
    "transfigure": "Transfigure",
    "aura swap": "AuraSwap",
    "mutate": "Mutate",
}
PLAIN |= {"living metal": "LivingMetal", "mayhem": "MayhemFree"}
ABILITY_WORDS |= {"Channel", "Renew"}
#: All of them are written as `Morph`.
MORPHS = {"morph": "", "megamorph": ", mega: true", "disguise": ", disguise: true"}
#: Costs of casting: X in one of them is the X of the spell.
OF_SPELLS = (
    "kicker|madness|freerunning|warp|foretell|flashback|harmonize|bestow|surge|miracle|buyback|"
    "dash|blitz|evoke|spectacle|prowl|sneak|mayhem|escape|emerge"
)
#: The same as whole lines that announce an X.
WITH_X = re.compile(
    rf"^(?:As an additional cost to cast this spell, (?!you may)[^.\n]*(?<!\w)\{{?X\b|"
    rf"(?:{OF_SPELLS})(?: |—)[^.\n]*(?<!\w)\{{?X\b[^.\n]*(?:\. X can't be 0)?\.?$)",
    re.I | re.M,
)


@keyword_rule(rf"emerge from (.+?) ({MANA})")
def emerge_from(p: Parser, m: re.Match[str]) -> list[str]:
    what = listing(Text(p).filters(m[1]))
    return [f'Named(word: EmergeFrom, what: {what}, cost: [Mana("{m[2]}")])']


@keyword_rule(r"(.+) offering")
def offering(p: Parser, m: re.Match[str]) -> list[str]:
    kind = TYPES.get(m[1].lower()) or Text(p).subtype(m[1])
    return [f"Named(word: Offering, what: [{kind}])"]


@keyword_rule(rf"craft with (.+?) ({MANA})")
def craft(p: Parser, m: re.Match[str]) -> list[str]:
    n = re.fullmatch(rf"(?:({NUM})( or more)?(?: (.+))?|(.+))", m[1])
    assert n
    # "Card" would mean only those in a graveyard. [CR 702.167b]
    if n[1] == "X" or re.search(r"\b(?:cards?|that|with)\b", m[1]):
        raise Refused(m[0])
    kind = n[3] or n[4]
    what = Text(p).filters(kind) if kind else []
    if not kind and not n[2]:
        raise Refused(m[0])
    many = number(n[1] or "one")
    many = f"OrMore({many})" if n[2] else many
    return [f'Named(word: Craft, what: {listing(what)}, n: {many}, cost: [Mana("{m[2]}")])']


#: What there can be affinity for besides permanents with a type.
AFFINITY = {
    "tokens": "Token",
    "outlaws": "Outlaw",
    "historic permanents": "Historic",
}


@keyword_rule(r"affinity for (.+)")
def affinity(p: Parser, m: re.Match[str]) -> list[str]:
    what = [AFFINITY[m[1]]] if m[1] in AFFINITY else Text(p).filters(m[1])
    return [f"Named(word: Affinity, what: {listing(what)})"]


@keyword_rule(rf"reinforce (\d+|X)—({MANA})")
def reinforce(p: Parser, m: re.Match[str]) -> list[str]:
    if (m[1].upper() == "X") != ("{X}" in m[2]):
        raise Refused(m[0])
    return [f'Named(word: Reinforce, n: {number(m[1])}, cost: [Mana("{m[2]}")])']


@keyword_rule(rf"impending (\d+)—({MANA})")
def impending(p: Parser, m: re.Match[str]) -> list[str]:
    if "{X}" in m[2]:
        raise Refused(m[0])
    return [f'Named(word: Impending, n: N({m[1]}), cost: [Mana("{m[2]}")])']


@keyword_rule(r"vanishing")
def vanishing(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Named(word: Vanishing, n: N(0))"]  # [CR 702.63b]


@keyword_rule(rf"cumulative upkeep ({MANA}) or ({MANA})")
def cumulative_upkeep(p: Parser, m: re.Match[str]) -> list[str]:
    cost = f'OneOf([[Mana("{m[1]}")], [Mana("{m[2]}")]])'
    return [f"Named(word: CumulativeUpkeep, cost: [{cost}])"]


def upkeep_cost(text: str) -> list[str] | None:
    """The costs that only cumulative upkeep has."""
    if text == "Draw a card":
        return ["Draw(N(1))"]
    if n := re.fullmatch(rf"Add ({MANA})", text):
        found = [SYMBOLS.get(x) for x in re.findall(r"\{([^}]+)\}", n[1])]
        if None in found:
            raise Refused(text)
        return [f"AddMana({listing(str(f) for f in found)})"]
    if n := re.fullmatch(rf"Pay ({MANA}) and (\d+) life", text):
        return [f'Mana("{n[1]}")', f"Life(N({n[2]}))"]
    return None


def forecast(p: Parser, line: str) -> list[str] | None:
    """ "Forecast — [cost], Reveal this card from your hand: [effect]" """
    m = re.fullmatch(r"forecast — (.+), Reveal (?:this card|~) from your hand: (.+)", line)
    if not m:
        return None
    # It is a card in a hand as this happens.
    if re.search(r"~|this card|Activate", m[2]):
        raise Refused(line)
    [found] = p.activated(f"{m[1]}: {m[2]}")
    if "zone:" in found:
        raise Refused(line)
    return [f"Named(word: Forecast, ability: {found})"]


def in_zone(t: Text, p: str, zone: str) -> str:
    """A description of cards of yours in this zone: "blue card"."""
    m = re.fullmatch(r"(?:(other|another) )?(?:(.+?) )?cards?", p)
    if not m:
        raise Refused(f"cards {p!r}")
    what = t.noun(m[2], card=True) if m[2] else []
    other = ["Other"] if m[1] else []
    return listing([f"In({zone})", "OwnedBy(You)", *what, *other])


def more_cost(t: Text, c: str) -> tuple[list[str], str]:
    """The costs that aren't the most common ones, each with the zone it is paid in."""
    here = "Battlefield"
    if c == "Exile ~":
        return ["Exile(what: [This])"], here
    if c == "Discard this card":
        return ["Discard(what: [This])"], "Hand"
    if c == "Exile this card from your hand":
        return ["Exile(what: [In(Hand), This])"], "Hand"
    if c == "Discard your hand":
        return ["Discard(what: [], count: HandSize(You))"], here
    if re.fullmatch(r"Discard another card named ~", c) and t.cards.name:
        return [f'Discard(what: [Named("{t.cards.name}")])'], here
    if m := re.fullmatch(r"Pay ((?:\{E\})+)", c):
        return [f"Energy(N({m[1].count('E')}))"], here
    if m := re.fullmatch(rf"Pay ({NUM}) \{{E\}}", c):
        return [f"Energy({number(m[1])})"], here
    if c == "Pay half your life rounded up":
        return ["Life(Half(of: Life(You), up: true))"], here
    if m := re.fullmatch(rf"Mill ({NUM}) cards?", c):
        return [f"Mill({number(m[1])})"], here
    # Counters.
    if m := re.fullmatch(rf"Put ({NUM}) ({COUNTERS}) counters? on (~|an? .+ you control)", c):
        on = "" if m[3] == "~" else f", on: (what: {listing(t.filters(no_article(m[3])))})"
        return [f'PutCounters(kind: "{m[2]}"{count(m[1])}{on})'], here
    # "From among" could be several permanents, and two counters without a kind different ones.
    if m := re.fullmatch(
        rf"Remove (?:an?|({NUM}) ({COUNTERS})|an? ({COUNTERS})) counters? from (~|an? .+ you control)",
        c,
    ):
        kind = m[2] or m[3]
        parts = [f'kinds: ["{kind}"]'] if kind else []
        if m[1] and number(m[1]) != "N(1)":
            parts.append(f"count: {number(m[1])}")
        if m[4] != "~":
            parts.append(f"from: {listing(t.filters(no_article(m[4])))}")
        return [f"RemoveCounters({', '.join(parts)})"], here
    if m := re.fullmatch(rf"Remove all ({COUNTERS}) counters from ~", c):
        if t.removed or t.has_x:
            raise Refused(c)
        t.removed, t.all_removed = m[1], True
        return [f'RemoveCounters(kinds: ["{m[1]}"], count: Counters("{m[1]}", This))'], here
    # How many it will be is chosen like any X.
    if m := re.fullmatch(rf"Remove any number of ({COUNTERS}) counters from ~", c):
        if t.removed or t.has_x:
            raise Refused(c)
        t.removed = m[1]
        return [f'RemoveCounters(kinds: ["{m[1]}"], count: X)'], here
    if m := re.fullmatch(r"(Remove .+ from ~) and sacrifice it", c):
        found, _ = t.cost(m[1])
        return [*found, "Sacrifice(what: [This])"], here
    # Cards and permanents.
    if m := re.fullmatch(rf"Reveal ({NUM}) (.+) (?:from|in) your hand", c):
        return [f"Reveal(what: {in_zone(t, m[2], 'Hand')}{count(m[1])})"], here
    if m := re.fullmatch(rf"Exile ({NUM}) (.+) from your hand", c):
        return [f"Exile(what: {in_zone(t, m[2], 'Hand')}{count(m[1])})"], here
    if m := re.fullmatch(rf"Exile ({NUM}) (other .+) from your graveyard", c):
        return [f"Exile(what: {in_zone(t, m[2], 'Graveyard')}{count(m[1])})"], here
    if m := re.fullmatch(r"Exile (another .+) from your graveyard", c):
        return [f"Exile(what: {in_zone(t, m[1], 'Graveyard')})"], here
    if m := re.fullmatch(r"Exile the top (?:(.+) )?card of your graveyard", c):
        what = t.noun(m[1], card=True) if m[1] else []
        return [f"Exile(what: [In(Graveyard), OwnedBy(You), Topmost({listing(what)})])"], here
    if m := re.fullmatch(rf"Exile the top (?:({NUM}) )?cards? of your library", c):
        n = number(m[1] or "one")
        top = "Top()" if n == "N(1)" else f"Top(count: {n})"
        return [f"Exile(what: [In(Library), Among({top})]{count(m[1] or 'one')})"], here
    if m := re.fullmatch(rf"Exile (?:({NUM})|(another)) (.+ you control)", c):
        what = [*t.filters(m[3]), *(["Other"] if m[2] else [])]
        return [f"Exile(what: {listing(what)}{count(m[1] or 'one')})"], here
    if m := re.fullmatch(rf"Tap (?:another|({NUM}) other) untapped (.+) you control", c):
        what = [*t.filters(m[2]), "Other"]
        return [f"TapUntapped(what: {listing(what)}{count(m[1] or 'one')})"], here
    if re.fullmatch(r"Sacrifice enchanted (?:creature|permanent|land|artifact)", c):
        return ["Sacrifice(what: [Among(Host(This))])"], here
    raise Refused(f"cost {c!r}")


def no_article(p: str) -> str:
    return re.sub(r"^an? ", "", p)


#: What a cost does to what it is paid with.
DONE_TO = {
    "Sacrifice": "sacrificed", "Discard": "discarded", "Exile": "exiled", "Reveal": "revealed",
    "TapUntapped": "tapped", "Return": "returned",
}  # fmt: skip


def paid_things(costs: list[str]) -> dict[str, str]:
    """What can be called "the sacrificed creature": those of the only cost that does that."""
    words = [DONE_TO.get(c.partition("(")[0]) for c in costs]
    return {
        word: c
        for word, c in zip(words, costs, strict=True)
        if word and words.count(word) == 1 and "This]" not in c
    }


def with_slots(costs: str, body: str) -> str:
    """The costs, with the slots that the rest asks about."""
    for verb, word in DONE_TO.items():
        if f'Slot("{word}")' not in body:
            continue
        # "Sacrifice a creature or sacrifice a modified creature": either of them.
        paid = [*re.finditer(rf"\b{verb}\(what: ", costs)]
        for m in reversed(paid if "OneOf([[" in costs else paid[:1]):
            end = closing(costs, m.start() + len(verb))
            costs = f'{costs[:end]}, slot: "{word}"{costs[end:]}'
    return costs


def closing(text: str, at: int) -> int:
    """Where the bracket that opens here is closed."""
    depth = 0
    for i, c in enumerate(text[at:], at):
        depth += (c in "([") - (c in ")]")
        if depth == 0:
            return i
    raise ValueError(text)


def after_you(cost: str) -> str:
    """ "[You] pay {2}, "[you] discard a card": the way it is written as a cost."""
    # Only of mana is it not said there that it is paid.
    return re.sub(r"^Pay (?=(?:\{[^E}]+\})+$)", "", cost[:1].upper() + cost[1:])


def either_cost(t: Text, c: str) -> str | None:
    """ "[Cost] or [cost]", if both are costs by themselves."""
    amount = rf"(?:\{{[^}}]+\}})+|{NUM} life"
    if m := re.fullmatch(rf"Pay ({amount}) or ({amount})", c):
        parts = ["pay " + x for x in m.groups()]
    elif m := re.fullmatch(
        r"(.+) or ((?:pay|discard|sacrifice|remove|reveal|exile|tap|return) .+)", c
    ):
        parts = list(m.groups())
    else:
        return None
    ways = []
    for part in parts:
        found, zone = t.cost(after_you(part))
        if zone != "Battlefield" or "count: X" in str(found):
            raise Refused(f"cost {part!r}")
        ways.append(listing(found))
    return f"OneOf({listing(ways)})"


#: Whether a spell was cast for one of these can be asked.
ASKED = {
    WITH_COST[w]: w
    for w in ("madness", "prowl", "surge", "spectacle", "sneak", "emerge", "freerunning", "mayhem",
              "evoke", "dash", "blitz", "web-slinging", "warp", "disturb", "escape", "bestow")
}  # fmt: skip


def paid_condition(t: Text, p: str) -> str | None:
    """Conditions about how this was cast."""
    if t.it not in (None, "This"):
        return None
    # "She" is the card itself, if nothing else has been mentioned.
    whose = r"(?:~|this spell)'s" if t.targets else r"(?:(?:~|this spell)'s|its|his|her|their)"
    if m := re.fullmatch(rf"{whose} (additional|[a-z-]+) cost (was|wasn't) paid", p):
        word = "extra" if m[1] == "additional" else WITH_COST.get(m[1])
        if word != "extra" and word not in ASKED:
            return None
        return f'Paid("{word}")' if m[2] == "was" else f'Not(Paid("{word}"))'
    if re.fullmatch(r"~ escaped" if t.targets else r"(?:~|it) escaped", p):
        return 'Paid("Escape")'
    if m := re.fullmatch(r"evidence (was|wasn't) collected", p):
        return 'Paid("extra")' if m[1] == "was" else 'Not(Paid("extra"))'
    if p in ("this spell was foretold", "~ was foretold"):
        return "Was(Foretold)"
    if p == "this spell was cast from a graveyard":
        return "WasCastFrom(Graveyard)"
    return None


def paid_is_there(found: list[str]) -> None:
    """What is asked about must be something that this card can be cast for, and the other way
    around: an optional cost that nothing asks about would mean that a line is missing."""
    text = str(found)
    for word in ("extra", *ASKED):
        name = 'name: "extra"' if word == "extra" else f"word: {word},"
        if f'Paid("{word}")' in text and name not in text:
            raise Refused(f"{word} wasn't there to be paid")
    if 'name: "extra"' in text and text.count('"extra"') < 2:
        raise Refused("what the optional cost is for")
    if "Was(Foretold)" in text and "word: Foretell" not in text:
        raise Refused("foretold")


@rule(r"([^.,]+) unless ([^.,]+)")
def unless(t: Text, m: re.Match[str]) -> list[str]:
    """ "Sacrifice it unless it escaped". Only for a single instruction: of two, which?"""
    if re.search(r"\b(?:and|then|may|instead)\b", m[1]):
        raise Refused(m[0])
    if n := re.fullmatch(
        r"you ((?:pay|sacrifice|discard|waterbend|return|exile|tap|mill) .+)", m[2]
    ):
        # The instruction is read first: it is what "that" in the cost could mean.
        then = t.clause(m[1])
        cost, zone = Text(t.cards).cost(after_you(n[1]))
        if zone != "Battlefield" or re.search(r"\bX\b|\bThis\b", str(cost)):
            raise Refused(m[0])
        return [f"MayPay(cost: {listing(cost)}, or_else: {listing(then)})"]
    cond = t.condition(m[2])
    return [f"If(cond: Not({cond}), then: {listing(t.clause(m[1]))})"]


@rule(rf"exile ~ with ({NUM}) ({COUNTERS}) counters? on it")
def exile_with(t: Text, m: re.Match[str]) -> list[str]:
    """What a spell with suspend does with itself."""
    if not t.spell or "X" in number(m[1]):
        raise Refused(m[0])
    slot = t.new_slot()
    return [
        f'Move(what: This, to: Exile, slot: "{slot}")',
        f'PutCounters(kind: "{m[2]}"{count(m[1])}, on: Slot("{slot}"))',
    ]


@rule(r"convert (~|it)")
def convert(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    if t.moved:
        raise Refused("it has left")
    return [f"Transform({what})"]


@rule(
    r"return (~|it) to the battlefield (tapped )?(?:converted|transformed)"
    r" under (?:its|his|her|their) owner's control"
)
def return_converted(t: Text, m: re.Match[str]) -> list[str]:
    what = t.moving(m[1])
    if not what.startswith("Now("):
        raise Refused(m[0])
    tapped = ", tapped: true" if m[2] else ""
    return [f"Move(what: {what}, to: Battlefield, under: Owner{tapped}, transformed: true)"]


def removed_value(t: Text, p: str) -> str | None:
    """ "[The number of] storage counters removed this way", in the ability that this paid for."""
    m = re.fullmatch(rf"(?:the number of )?(?:({COUNTERS}) )?counters? removed this way", p)
    if not m or not t.removed or m[1] not in (None, t.removed):
        return None
    return "X"


def paid_line(p: Parser, line: str) -> list[str] | None:
    """Lines of permanents about how they were cast, and about what keywords cost."""
    s = line.removesuffix(".")
    if s == "If ~ would be put into a graveyard from anywhere, exile it instead":
        return ["Replace(would: Move(what: [This], to: Graveyard), does: [To(zone: Exile)])"]
    if m := re.fullmatch(rf"~ escapes with ({NUM}) ({COUNTERS}) counters? on it", s):
        n = count(m[1])
        if "X" in n:
            raise Refused(line)
        put = f'Counters(kind: "{m[2]}"{n})'
        return [f'Replace(would: Enter(), only_if: Paid("Escape"), does: [{put}])']
    if m := re.fullmatch(
        r"(Equip|Ninjutsu|Cycling|Boast) (?:costs you pay cost (\{\d+\}) less|"
        r"abilities you activate cost (\{\d+\}) less to activate)(?: for each (.+))?",
        s,
    ):
        times = f", times: {Text(p).each(m[4])}" if m[4] else ""
        of = f"Abilities(activated_by: You, word: {m[1]})"
        return [f'CostChange(of: {of}, by: Less(mana: "{m[2] or m[3]}"){times})']
    return None


# ---- Kinds of cards ----


# ---- Keywords of permanents ----

WITH_COST |= {"fortify": "Fortify", "beam me up": "BeamMeUp"}
PLAIN |= {
    "partner": "Partner",
    "partner—friends forever": "FriendsForever",
    "partner—survivors": "Survivors",
    "partner—character select": "CharacterSelect",
    "partner—father & son": "FatherAndSon",
    "choose a background": "ChooseABackground",
    "doctor's companion": "DoctorsCompanion",
    "job select": "JobSelect",
    "ravenous": "Ravenous",
    "haunt": "Haunt",
    "increment": "Increment",
    "storied": "Storied",
    "space sculptor": "SpaceSculptor",
}
#: Without what they do to the rest of the card, which has to be understood as well.
WITH_NUMBER |= {"tribute": "Tribute", "hideaway": "Hideaway", "backup": "Backup"}

#: What a whole line means, if it is none of the usual kinds.
LINES: list[tuple[re.Pattern[str], KeywordRule]] = []
LINES_FITTING = Finder(LINES)


def line_rule(pattern: str) -> Callable[[KeywordRule], KeywordRule]:
    compiled = re.compile(pattern, re.S)

    def add(f: KeywordRule) -> KeywordRule:
        LINES.append((compiled, f))
        return f

    return add


def other_quality(written: str, whole: str, p: Parser) -> list[str]:
    """What else protection or hexproof can be from: for each ability, filters that are all needed.
    Nothing at all is everything."""
    q = written.lower()
    if q == "each color":
        return [f"Color({c})" for c in COLORS.values()]
    if q == "everything" and whole.lower() == "protection from everything":
        return [""]
    fixed = {
        "monocolored": "Not(Colorless), Not(Multicolored)",
        "multicolored": "Multicolored",
        "colorless": "Colorless",
        "each of your opponents": "BelongsTo(Opponents)",
        "instants": "Type(Instant)",
        "sorceries": "Type(Sorcery)",
    }
    if q in fixed:
        return [fixed[q]]
    # Only the one that is chosen as this enters.
    entering = "As ~ enters, choose a color." in p.about.split("\n")
    if q == "the chosen color" and entering and p.about.count("choose a color") == 1:
        return ['Chosen("color")']
    if q.removesuffix("s") in TYPES:
        return [TYPES[q.removesuffix("s")]]
    if m := re.fullmatch(r"mana value (\d+) or (less|greater)", q):
        return [f"ManaValue({'Le' if m[2] == 'less' else 'Ge'}, N({m[1]}))"]
    if re.fullmatch(r"(?:non-)?[A-Za-z]+ creatures|[A-Z][a-z]+", written):
        return [", ".join(Text(p).filters(written))]
    for pattern, f in MORE.get("quality", ()):
        if m := pattern.fullmatch(written):
            return f(p, m)  # type: ignore[no-any-return]
    raise Refused(whole)


@line_rule(r"Partner with (.+?)(?<!\.)")
def partner_with(p: Parser, m: re.Match[str]) -> list[str]:
    # The name can have a comma.
    return [f'Named(word: PartnerWith, what: [Named("{m[1]}")])']


@keyword_rule(r"modular—sunburst")
def modular_sunburst(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Named(word: Modular, n: ColorsSpent)"]


@keyword_rule(r"bloodthirst x")
def bloodthirst_x(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Named(word: Bloodthirst, n: DamageTaken(Opponents))"]


@keyword_rule(r"devour ([a-z]+) (\d+)")
def devour_quality(p: Parser, m: re.Match[str]) -> list[str]:
    what = Text(p).kind(m[1], TYPES, False)
    return [f'Named(word: DevourQuality, what: [{what}], n: N({m[2]}), name: "{m[1]}")']


@keyword_rule(r"champion an? (.+)")
def champion(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Named(word: Champion, what: {listing(Text(p).filters(m[1]))})"]


@line_rule(r"When an? (.+) is championed with ~, (.+)")
def championed(p: Parser, m: re.Match[str]) -> list[str]:
    what = listing(Text(p).filters(m[1]))
    body = Text(p).body(m[2])
    return [f"Triggered(when: Does(act: Champion, what: {what}, to: [This]), body: {body})"]


#: Those whose number is asked for when their ability resolves or is looked at, not on casting.
COUNTING = "annihilator|bushido|firebending|frenzy|mobilize|rampage|soulshift|toxic|afflict"


@line_rule(rf"(?:(~) has )?({COUNTING}|{COUNTING.title()}) X, where X is (.+)\.")
def keyword_x(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p, it="This")
    n = t.value(re.sub(r"\bon it$", "on ~", m[3]))
    ability = f"Named(word: {WITH_NUMBER[m[2].lower()]}, n: {n})"
    return [f"Static(what: [This], does: [Gain([{ability}])])" if m[1] else ability]


@line_rule(r"(Boast|Exhaust|Power-up) — (.+)")
def labelled(p: Parser, m: re.Match[str]) -> list[str]:
    word = m[1].title().replace("-", "")
    return [f"Named(word: {word}, ability: {a})" for a in p.activated(m[2])]


@line_rule(r"Max speed — (.+)")
def max_speed(p: Parser, m: re.Match[str]) -> list[str]:
    out = []
    for a in p.inner(m[1]):
        if n := re.fullmatch(r"MayCastFrom\((.+)\)", a):
            # Looked for on the card itself, before anything could give it. [CR 702.178b]
            if "only_if: " in a:
                raise Refused(m[0])
            out.append(f"MayCastFrom({n[1]}, only_if: Compare(Speed(You), Ge, N(4)))")
        else:
            out.append(f"Named(word: MaxSpeed, ability: {a})")
    return out


def inner_lines(p: Parser, text: str) -> list[str]:
    """The abilities in quotation marks, in which "~" is what has them."""
    if p.itself_quoted:
        raise Refused("this card within quotation marks")
    text = re.sub(r"\b[Tt]his token\b", "~", text)
    # The full stop is left out, or a comma, if the sentence goes on after it.
    return p.inner(re.sub(r"(?<![.,\"]),?$|,$", ".", text))


def predicates(p: Parser, text: str, each: bool = False) -> list[str]:
    """What "gets +1/+1, has reach, and is a Bard in addition to its other types" does.
    `each`: it is said of several creatures."""
    quotes: list[str] = []

    def aside(m: re.Match[str]) -> str:
        quotes.append(m[1])
        return f"<{len(quotes) - 1}>"

    out: list[str] = []
    verb = r"(?:gets?|has|have|is|are) "
    for part in re.split(rf",? and (?={verb})|, (?={verb})", re.sub(r'"([^"]+)"', aside, text)):
        if m := re.fullmatch(rf"gets? {PT}(?: for each (.+))?", part):
            if "X" in (m[2], m[4]) or "other " in (m[5] or "") or (each and m[5]):
                raise Refused(text)
            out.append(boost(m, 1, Text(p).each(m[5]) if m[5] else None))
        elif m := re.fullmatch(r"(?:has|have) (.+)", part):
            gain: list[str] = []
            for k in words(m[1]):
                q = re.fullmatch(r"<(\d+)>", k)
                gain += inner_lines(p, quotes[int(q[1])]) if q else p.keyword(k)
            out.append(f"Gain({listing(gain)})")
        elif m := re.fullmatch(r"is an? ([A-Z]\w+) in addition to its other types", part):
            out.append(f"Subtypes(types: [{Text(p).subtype(m[1])[8:-1]}], keep: true)")
        else:
            raise Refused(f"static {part!r}")
    return out


@line_rule(
    r"As long as ~ is paired with another creature, "
    r"(?:both creatures|each of those creatures) ((?:get|have|has) .+?|gets .+?)\.?"
)
def paired(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        "Static(what: [Among(Each([This, PairedWith(This)]))], only_if: Is(This, [Paired]), "
        f"does: {listing(predicates(p, m[1], each=True))})"
    ]


@line_rule(
    r"Equipped creature ((?:gets|has|is) .*(?:\"| in addition to its other types)[^\"]*?)\.?"
)
def equipped(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Static(what: [Among(Host(This))], does: {listing(predicates(p, m[1]))})"]


@line_rule(r"When ~ enters or the creature it haunts dies, (.+)")
def haunting(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        "Triggered(when: AnyOf([Moves(what: [This], to: Battlefield), "
        "Moves(what: [Among(TiedTo(This))], from: Battlefield, to: Graveyard)]), "
        f"body: {haunted_body(p, m[1])})"
    ]


@line_rule(r"When the creature (?:~|this card) haunts dies, (.+)")
def haunting_spell(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        "Triggered(when: Moves(what: [Among(TiedTo(This))], from: Battlefield, to: Graveyard), "
        f"zone: Exile, body: {haunted_body(p, m[1])})"
    ]


def haunted_body(p: Parser, text: str) -> str:
    # "It" could be either creature, so it stays unknown.
    if "\n" in text:
        head, options = split_modes(text)
        return Text(p).modal(head[:1].upper() + head[1:], options)
    return Text(p).body(text)


@line_rule(r"Fortified land has (.+)\.")
def fortified(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Static(what: [Among(Host(This))], does: [Gain({gained(Text(p), m[1])})])"]


@line_rule(r"Whenever fortified land becomes tapped, (.+)")
def fortified_tapped(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Triggered(when: Tapped(what: [Among(Host(This))]), body: {Text(p).body(m[1])})"]


@line_rule(r"Companion — (.+)\.")
def companion(p: Parser, m: re.Match[str]) -> list[str]:
    only = "Your starting deck contains only cards with "
    fixed = {
        only + "even mana values": ("", "EvenManaValue"),
        only + "odd mana values and land cards": ("Not(Type(Land))", "Not(EvenManaValue)"),
    }
    if m[1] in fixed:
        each, what = fixed[m[1]]
    elif n := re.fullmatch(only + r"mana value (\d+) or greater and land cards", m[1]):
        each, what = "Not(Type(Land))", f"ManaValue(Ge, N({n[1]}))"
    elif n := re.fullmatch(
        r"Each permanent card in your starting deck has mana value (\d+) or less", m[1]
    ):
        each, what = "Not(Type(Instant)), Not(Type(Sorcery))", f"ManaValue(Le, N({n[1]}))"
    elif n := re.fullmatch(r"Each creature card in your starting deck is an? (.+) card", m[1]):
        each, what = "Type(Creature)", one_of([Text(p).subtype(w) for w in words(n[1])])
    elif m[1] == "Each nonland card in your starting deck shares a card type":
        return ["Companion(each: [Not(Type(Land))], together: [ShareCardType])"]
    elif m[1] == "Each nonland card in your starting deck has a different name":
        return ["Companion(each: [Not(Type(Land))], together: [DifferentNames])"]
    else:
        raise Refused(m[0])
    return [f"Companion(each: [{each}], is: [{what}])"]


@line_rule(r"As ~ enters, choose a color\.")
def color_chosen(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        'Replace(would: Enter(), does: [First([ChooseWord(from: Any(Color), slot: "color"), '
        'Link("color")])])'
    ]


@line_rule(r"(Enchanted creature .*protection from .+)\. This effect doesn't remove (~|Auras)\.")
def protection_spares(p: Parser, m: re.Match[str]) -> list[str]:
    spares = "Among(Giver)" if m[2] == "~" else 'Subtype("Aura")'
    return [
        re.sub(
            r"(Named\(word: Protection, what: \[.+?\])\)(?=[,\]])", rf"\1, spares: [{spares}])", a
        )
        for a in p.static(m[1] + ".")
    ]


@line_rule(r"([^\".]+? (?:can't|doesn't) [^\".]+?) unless ([^\".]+)\.")
def cant_unless(p: Parser, m: re.Match[str]) -> list[str]:
    return cant_if(p, m[1], f"Not({Text(p).condition(m[2])})")


@line_rule(r"As long as ([^\".]+?), ([^\".]+? can't [^\".]+)\.")
def cant_as_long(p: Parser, m: re.Match[str]) -> list[str]:
    cond = Text(p).condition(m[1])
    if n := re.fullmatch(r"(?:~|it) (has .+) and (can't be blocked)", m[2]):
        has = f"Static(what: [This], only_if: {cond}, does: {listing(predicates(p, n[1]))})"
        return [has, *cant_if(p, f"~ {n[2]}", cond)]
    return cant_if(p, m[2], cond)


def cant_if(p: Parser, text: str, cond: str) -> list[str]:
    if m := re.fullmatch(r"(.+ you control) can't be blocked", text):
        found = [f"Cant(what: Block(whom: {listing(Text(p).filters(m[1]))}))"]
    else:
        found = p.static(text + ".")
    if any(not f.startswith("Cant(") or "only_if" in f for f in found):
        raise Refused(text)
    return [f"{f[:-1]}, only_if: {cond})" for f in found]


@line_rule(r"Enchanted creature can't attack, block, or crew Vehicles\.")
def cant_crew(p: Parser, m: re.Match[str]) -> list[str]:
    it = "[Among(Host(This))]"
    return [
        f"Cant(what: Attack(what: {it}))",
        f"Cant(what: Block(what: {it}))",
        f"Cant(what: BeUsedFor(what: {it}, act: Crew))",
    ]


@rule(
    r"(.+?) gains? (?:([a-z ,]+?) and )?protection from the color of your choice until end of turn"
)
@rule(
    r"choose a color\. (.+?) gains? (?:([a-z ,]+?) and )?protection from the chosen color until end of turn"
)
def protect(t: Text, m: re.Match[str]) -> list[str]:
    who = m[1]
    if re.match(r"(?:All|Another|Artifact|Creature|Each|Target)", who):
        who = who[0].lower() + who[1:]  # The start of a sentence, not the name of a type.
    what = t.thing(who)
    more = gained(t, m[2])[1:-1] + ", " if m[2] else ""
    return [
        'ChooseWord(from: Any(Color), slot: "color")',
        f"Lasting(what: {what}, does: [Gain([{more}"
        'Named(word: Protection, what: [Chosen("color")])])])',
    ]


@rule(r"you gain protection from everything until your next turn")
def protect_you(t: Text, m: re.Match[str]) -> list[str]:
    return ["Rules(rules: [PlayersHave(have: [Named(word: Protection)])], until: NextTurn(You))"]


@rule(r"you may play the exiled card without paying its mana cost(?: if (.+))?")
def play_hidden(t: Text, m: re.Match[str]) -> list[str]:
    if len(re.findall(r"[Hh]ideaway \d", t.cards.about)) != 1:
        raise Refused("which exiled card")
    play = 'CastFree(what: Linked("exiled"), play: true)'
    return [f"If(cond: {t.condition(m[1])}, then: [{play}])" if m[1] else play]


@rule(r"put the exiled card into its owner's hand")
def take_hidden(t: Text, m: re.Match[str]) -> list[str]:
    if len(re.findall(r"[Hh]ideaway \d", t.cards.about)) != 1:
        raise Refused("which exiled card")
    return ['Move(what: Linked("exiled"), to: Hand)']


@rule(r"(~|it) becomes an artifact creature")
def animate(t: Text, m: re.Match[str]) -> list[str]:
    # For good, so nothing about how long may follow.
    if not re.search(rf"\b{m[1].title()} becomes an artifact creature\.|~ becomes an artifact "
                     r"creature\.", t.cards.about) or t.thing(m[1]) != "This":  # fmt: skip
        raise Refused(m[0])
    return [
        "Lasting(what: This, does: [CardTypes(types: [Artifact, Creature], keep: true)], "
        "until: Forever)"
    ]


@rule(rf"put an? ({COUNTERS}) counter and an? ({COUNTERS}) counter on (.+)")
def put_both(t: Text, m: re.Match[str]) -> list[str]:
    on = t.thing(m[3])
    return [f'PutCounters(kind: "{kind}", on: {on})' for kind in (m[1], m[2])]


@rule(rf"put an? ({COUNTERS}) counter on (.+?) for each (.+)")
def put_for_each(t: Text, m: re.Match[str]) -> list[str]:
    on = t.thing(m[2])
    if "other " in m[3]:
        raise Refused("other than which")
    return [f'PutCounters(kind: "{m[1]}", count: {t.each(m[3])}, on: {on})']


@rule(r"(~|it) fights (.*target creature.*)")
def fights(t: Text, m: re.Match[str]) -> list[str]:
    a = t.thing(m[1])
    return [f"Fight({a}, {t.target(m[2])})"]


@rule(r"(~|it) deals damage equal to its (power|toughness) to (.+)")
def damage_its(t: Text, m: re.Match[str]) -> list[str]:
    if t.it != "This" or t.unclear:
        raise Refused("whose power")
    return [f"Damage(to: {recipient(t, m[3])}, amount: {m[2].title()}(This))"]


@rule(r'(~|it) gains (?:([a-z ,]+) and )?"([^"]+)"')
def gain_for_good(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    keywords = gained(t, m[2])[1:-1] + ", " if m[2] else ""
    given = ", ".join(inner_lines(t.cards, m[3]))
    return [f"Lasting(what: {what}, does: [Gain([{keywords}{given}])], until: Forever)"]


@rule(r'(.*\bcreates? [^"]+? tokens?) with ([a-z, ]*[a-z]+ \d+|(?:[a-z, ]+(?: \d+)? and )?"[^"]+")')
def token_with(t: Text, m: re.Match[str]) -> list[str]:
    made = t.clause(m[1])
    if len(made) != 1:
        raise Refused(m[0])
    [found] = made
    if not found.startswith("Create(") or "token: New(" not in found or "abilities" in found:
        raise Refused(m[0])
    n = re.fullmatch(r'(?:([^"]+?)(?: and |$))?(?:"([^"]+)")?', m[2])
    if not n:
        raise Refused(m[0])
    has = ([gained(t, n[1])[1:-1]] if n[1] else []) + (inner_lines(t.cards, n[2]) if n[2] else [])
    whole = re.sub(
        r"(power: [^,]+, toughness: (?:N\(\d+\)|X))\)", rf"\1, abilities: {listing(has)})", found
    ) if "\\" not in str(has) else found  # fmt: skip
    if whole == found:
        raise Refused(m[0])
    return [whole]


@rule(r"create a number of (.+? tokens(?: with .+)?) equal to (.+)")
@rule(r"create X (.+? tokens(?: with .+)?), where X is (.+)")
def token_count(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\bX\b", m[1]):
        raise Refused("X")
    n = t.value(m[2])
    [found] = t.clause(f"create two {m[1]}")
    if found.count("count: N(2)") != 1:
        raise Refused(m[0])
    return [found.replace("count: N(2)", f"count: {n}")]


@rule(r"creatures in each sector can be blocked this turn only by creatures in the same sector")
def sectors(t: Text, m: re.Match[str]) -> list[str]:
    return ["Rules(rules: [Cant(what: BlockAcrossSectors)])"]


@rule(
    r"(put a \+1/\+1 counter on each creature|destroy all creatures) in the sector of your choice"
)
def in_sector(t: Text, m: re.Match[str]) -> list[str]:
    those = 'All([Type(Creature), InSector("sector")])'
    act = f'PutCounters(kind: "+1/+1", on: {those})' if m[1][0] == "p" else f"Destroy({those})"
    return ['ChooseWord(from: AnySector, slot: "sector")', act]


#: Conditions that belong to the keywords here.
CONDITIONS = {
    "tribute wasn't paid": 'Compare(Stored("tribute"), Eq, N(0))',
    "you have the city's blessing": "Is(You, [Designated(CitysBlessing)])",
    "you have an enduring story": "Is(You, [Designated(EnduringStory)])",
    "it devoured a creature": 'Compare(Count(Linked("devoured")), Ge, N(1))',
    "each player has no cards in hand": "Compare(HandSize(Players), Eq, N(0))",
}


def other_condition(t: Text, p: str) -> str | None:
    if p in CONDITIONS:
        return CONDITIONS[p]
    if m := re.fullmatch(rf"you attacked with ({NUM}) or more creatures this turn", p):
        return f"Compare(AttackedWith(You), Ge, {number(m[1])})"
    if m := re.fullmatch(r"(creatures you control) have total power (\d+) or greater", p):
        return f"Compare(Power(All({listing(t.filters(m[1]))})), Ge, N({m[2]}))"
    return None


# ---- Keyword actions ----


# ---- Keywords that are given ----

#: Creature types that no card is printed with, as only tokens have them. [CR 205.3m]
TOKEN_ONLY = (
    "Army",
    "Balloon",
    "Blinkmoth",
    "Camarid",
    "Caribou",
    "Deserter",
    "Graveborn",
    "Llama",
    "Orb",
    "Pentavite",
    "Pincher",
    "Prism",
    "Scion",
    "Sculpture",
    "Serf",
    "Servo",
    "Splinter",
    "Tentacle",
    "Tetravite",
    "Triskelavite",
)
#: What a card calls itself within an ability that it gives to something else. [CR 201.5a]
GIVER = "the giver"
#: A quoted ability, while the text around it is taken apart.
MARK = "\x02"
QUOTE = re.compile(r'"([^"]*)"')
VERB = (
    r"gets?|gains?|has|have|loses?|isn't|aren't|is|are|becomes?|can't|can|attacks?|blocks?|doesn't|don't|"
    r"must"
)
DURATIONS = {
    "until end of turn": "EndOfTurn", "this turn": "EndOfTurn", "until end of combat": "EndOfCombat",
    "this combat": "EndOfCombat", "until your next turn": "NextTurn(You)",
    "until the end of your next turn": "EndOfNextTurn(You)",
    "for as long as you control ~": "While(Exists([This, ControlledBy(You)]))",
    "for as long as ~ remains on the battlefield": "While(Exists([This]))",
    "for as long as ~ remains tapped": "While(Exists([This, Tapped]))",
    "for as long as you control ~ and ~ remains tapped":
        "While(Exists([This, ControlledBy(You), Tapped]))",
}  # fmt: skip
LASTS = "|".join(sorted(DURATIONS, key=len, reverse=True))
#: How a sentence begins that says first how long all of it lasts.
OPENS = re.compile(rf"(?:{LASTS}), ", re.I)
#: Keywords that a spell needs as it is paid for. The engine settles these as the spell is put on the
#: stack, so that it knows what can be cast. For what triggers then, see `rules/statics_spells.py`.
PAYS = {"Convoke", "Delve", "Improvise"}
AS_CAST = {*PAYS, "Cascade", "Storm", "Conspire", "Demonstrate"}


@dataclass
class Said:
    """What is said about something: "gets +1/+1, has flying, and can't be blocked"."""

    #: What a continuous effect does to it.
    does: list[str] = field(default_factory=list)
    #: Rules about it, with "WHAT" for the filters that describe it.
    rules: list[str] = field(default_factory=list)
    #: Abilities that are rules about other things, for what has them: [This] in them is it.
    own: list[str] = field(default_factory=list)


def hide(text: str) -> tuple[str, list[str]]:
    """The text with marks for what is in quotation marks, and that."""
    if text.count('"') % 2:
        raise Refused(f"quotation marks {text!r}")
    quotes = QUOTE.findall(text)
    # "..., "Ward—Pay 3 life," and ...": the comma belongs to the list.
    shown = QUOTE.sub(lambda m: MARK + ("," if m[1].endswith(",") else ""), text)
    return shown, quotes


def show(text: str, quotes: list[str]) -> str:
    """Undoes `hide`, taking as many quotes as there are marks."""
    while MARK in text:
        text = text.replace(MARK, f'"{quotes.pop(0).removesuffix(",")}"', 1)
    return text


def quoted(t: Text, text: str, own: bool = False) -> list[str]:
    """The ability in quotation marks, for something to have. If `own`, the card itself has it."""
    # One within another has single ones.
    text = re.sub(r"(?<!\w)'([^\"]+?[.,])'(?!\w)", r'"\1"', text.strip())
    if GIVER in text:
        if not own:
            raise Refused(f"the source of {text!r}")
        text = text.replace(GIVER, "~")
    text = re.sub(r"\b[Tt]his token\b", "~", text)
    if not own and re.search(r"\b(?:enchanted|equipped|fortified)\b", text, re.I):
        raise Refused(f"attached to what: {text!r}")
    if "the chosen " in text and "choose " not in text:
        raise Refused("what something else chose")  # What has the ability has chosen nothing.
    # A draft can't have holes in the middle of a line.
    cards = copy(t.cards)
    cards.holes = None
    keyword = text.removesuffix(".")
    try:
        return cards.keywords(keyword)
    except Refused:
        pass
    found = cards.abilities(text if text.endswith((".", '"')) else text + ".", False, False)
    if not found:
        raise Refused(f"ability {text!r}")
    return found


def items(text: str) -> list[str]:
    """The parts of "flying, protection from red and from blue, and haste"."""
    return re.split(r",? and (?!from )|, (?!from |and from )", text)


def abilities_in(t: Text, text: str, own: bool = False) -> list[str]:
    """What "flying, ward {2}, and "[ability]"" is a list of."""
    shown, quotes = hide(text)
    out: list[str] = []
    for item in items(shown):
        if item in (MARK, MARK + ","):
            out += quoted(t, quotes.pop(0).removesuffix(","), own)
        elif MARK in item or re.search(r" or ", item):
            raise Refused(f"abilities {item!r}")
        elif m := re.fullmatch(r"([a-z-]+(?: [a-z]+)?) =(?: plus (.+))?", item):
            word = WITH_COST.get(m[1])
            if not word:
                raise Refused(f"keyword {m[1]!r}")
            more = t.cards.words_cost(m[2][:1].upper() + m[2][1:]) if m[2] else []
            # "Three other cards": it can't be paid for with itself.
            out.append(f"Named(word: {word}, cost: {listing(['ManaCostOf(of: This)', *more])})")
        elif item == "protection from everything":
            out.append("Named(word: Protection)")
        elif item == "protection from the chosen color" and t.chose:
            t.chosen("color")
            out.append(CHOSEN_COLOR)
        elif m := re.fullmatch(r"(protection|hexproof) from that color", item):
            t.chosen("color", that=True)
            word = "Protection" if m[1] == "protection" else "HexproofFrom"
            out.append(CHOSEN_COLOR.replace("Protection", word))
        elif item == "protection from the color of your choice":
            raise Refused(item)  # See `choices`.
        else:
            out += t.cards.keyword(item)
    return out


CHOSEN_COLOR = 'Named(word: Protection, what: [Chosen("color")])'


def defining(ability: str) -> str:
    """What always says its colors or subtypes does so in every zone. [CR 604.3, 604.3a]"""
    does = r"((?:Colors|Subtypes|EverySubtype)\([^()]*\))"
    m = re.fullmatch(rf"Static\(what: \[This\], does: \[{does}\]\)", ability)
    return f"Defines([{m[1]}])" if m else ability


def pieces(text: str) -> list[str]:
    """Each thing that is said: "gets +1/+1 and has flying" are two."""
    return re.split(rf"(?:,? and|,) (?:it |they )?(?:also )?(?=(?:{VERB})\b)", text)


def say(t: Text, text: str, *, own: bool = False, value: str | None = None) -> Said:
    """What the text says about something, beginning with a verb. X is `value`."""
    shown, quotes = hide(text)
    out = Said()
    for piece in pieces(shown):
        one_thing(t, show(piece, quotes), out, own, value)
    # What it loses goes first: "loses all other abilities" isn't about what it gets here.
    out.does.sort(key=lambda d: not d.startswith("Lose"))
    # Only what a card or a token has by itself defines a characteristic. [CR 604.3a]
    out.does = [
        re.sub(
            r"Defines\(\[(?=(?:Base|Colors|Subtypes|EverySubtype)\()",
            "Static(what: [This], does: [",
            d,
        )
        if "Create(" not in d
        else d
        for d in out.does
    ]
    return out


def one_thing(t: Text, p: str, out: Said, own: bool, value: str | None) -> None:
    def number_of(word: str) -> str:
        return value if word == "X" and value is not None else t.amount(word)

    fixed = {
        "can't block": ["Cant(what: Block(what: WHAT))"],
        "can't attack": ["Cant(what: Attack(what: WHAT))"],
        "can't attack or block": ["Cant(what: Attack(what: WHAT))", "Cant(what: Block(what: WHAT))"],
        "can't be blocked": ["Cant(what: Block(whom: WHAT))"],
        "can't be blocked by more than one creature": ["Cant(what: BeBlockedByMoreThan(n: 1, what: WHAT))"],
        "can't be blocked except by two or more creatures": ["Cant(what: BeBlockedByFewerThan(n: 2, what: WHAT))"],
        "can't be blocked except by three or more creatures": ["Cant(what: BeBlockedByFewerThan(n: 3, what: WHAT))"],
        "attacks each combat if able": ["Must(what: Attack(what: WHAT))"],
        "attack each combat if able": ["Must(what: Attack(what: WHAT))"],
        "attacks if able": ["Must(what: Attack(what: WHAT))"],
        "blocks each combat if able": ["Must(what: Block(what: WHAT))"],
        "must be blocked if able": ["Must(what: BeBlocked(what: WHAT))"],
        "doesn't untap during its controller's untap step": ["Cant(what: UntapInStep(WHAT))"],
        "don't untap during their controllers' untap steps": ["Cant(what: UntapInStep(WHAT))"],
    }  # fmt: skip
    if p in fixed:
        out.rules += fixed[p]
    elif re.fullmatch(r"can attack as though (?:it|they) didn't have defender", p):
        out.own.append("AttackAsThough(what: WHAT, lacks: Defender)")
    elif re.fullmatch(r"can block creatures with shadow as though (?:it|they) had shadow", p):
        out.own.append("BlockAsThough(what: WHAT, whom: [Has(Shadow)], keyword: Shadow, has: true)")
    elif m := re.fullmatch(rf"can block an additional (?:({NUM}) )?creatures?(?: each combat)?", p):
        out.own.append(f"MoreBlocks(what: WHAT, n: {NUMBERS[m[1] or 'one']})")
    elif re.fullmatch(r"can block any number of creatures(?: each combat)?", p):
        out.own.append("MoreBlocks(what: WHAT)")
    elif m := re.fullmatch(r"can't block (creatures .+|\w+ creatures(?: .+)?)", p):
        out.rules.append(f"Cant(what: Block(what: WHAT, whom: {listing(against(t, m[1]))}))")
    elif m := re.fullmatch(r"can't be blocked (by|except by) ((?:[^ ]+ )*?creatures?\b.*)", p):
        if m[2].startswith(("more ", "two ", "three ", "four ")):
            raise Refused(p)
        those = against(t, m[2])
        those = those if m[1] == "by" else [f"Not({all_of(those)})"]
        out.rules.append(f"Cant(what: Block(what: {listing(those)}, whom: WHAT))")
    elif m := re.fullmatch(rf"gets? {PT}(?: for each (.+))?", p):
        if "X" in (m[2], m[4]) and m[5]:
            raise Refused("X for each")
        if m[5] and "other " in m[5] and not own and not t.about:
            raise Refused("other than which")
        if m[5] or "X" not in (m[2], m[4]):
            out.does.append(boost(m, 1, t.each(m[5]) if m[5] else None))
            return
        parts = []
        for name, sign, n in (("power", m[1], m[2]), ("toughness", m[3], m[4])):
            if n != "0":
                v = number_of(n)
                parts.append(f"{name}: {v if sign == '+' else negative(v)}")
        out.does.append(f"Boost({', '.join(parts)})")
    elif m := re.fullmatch(r"(gain|lose)s? all creature types", p):
        out.does.append("EverySubtype(Creature)" if m[1] == "gain" else "LoseSubtypes(Creature)")
    elif m := re.fullmatch(r"(?:gains?|has|have) (.+)", p):
        base = re.fullmatch(r"base (.+)", m[1])
        if base:
            out.does.append(base_stats(base[1], number_of))
        else:
            out.does.append(f"Gain({listing(abilities_in(t, m[1], own))})")
    elif re.fullmatch(r"loses? all (?:other )?abilities", p):
        out.does.append("LoseAbilities")
    elif re.fullmatch(r"loses? this ability", p) and own:
        out.does.append("LoseThis")
    elif m := re.fullmatch(r"loses? (.+)", p):
        lost = []
        for word in items(m[1]):
            if word not in PLAIN:
                # Of the kinds of landwalk or ward it couldn't be told which one goes.
                raise Refused(f"loses {word!r}")
            lost.append(PLAIN[word])
        out.does.append(f"Lose({listing(lost)})")
    elif re.fullmatch(r"(?:is|are) goaded", p):
        out.does.append("Goaded")
    elif m := re.fullmatch(r"(?:is|are|becomes?) (.+)", p):
        try:
            out.does += being(t, m[1], own, number_of)
        except Refused:
            if not says_more(t, p, out, own, number_of):
                raise
    elif not says_more(t, p, out, own, number_of):
        raise Refused(f"says {p!r}")


def says_more(t: Text, p: str, out: Said, own: bool, number_of: Callable[[str], str]) -> bool:
    """Whether a module knows what this says. If so, it is in `out`."""
    for m, f in SAYS_FITTING.fits(p):
        tried = deepcopy(out)
        try:
            f(t, m, tried, own, number_of)
        except Refused:
            continue
        out.__dict__.update(tried.__dict__)
        return True
    return False


def negative(v: str) -> str:
    n = re.fullmatch(r"N\((\d+)\)", v)
    return f"N(-{n[1]})" if n else f"Times(-1, {v})"


def base_stats(p: str, number_of: Callable[[str], str]) -> str:
    """ "Power and toughness 1/1"."""
    if m := re.fullmatch(r"power and toughness (\d+|X)/(\d+|X)", p):
        return f"Base(power: {number_of(m[1])}, toughness: {number_of(m[2])})"
    if m := re.fullmatch(r"(power|toughness) (\d+|X)", p):
        return f"Base({m[1]}: {number_of(m[2])})"
    raise Refused(f"base {p!r}")


EVERY_TYPE = r"(?:all creature types|every creature type)"
COLOR_WORDS = r"(?:white|blue|black|red|green)"


def being(t: Text, p: str, own: bool, number_of: Callable[[str], str]) -> list[str]:
    """What "a 3/3 black Zombie artifact creature with menace" makes of something."""
    shown, quotes = hide(p)
    keep = False
    if m := re.fullmatch(r"(.+?) in addition to (?:its|their) other ([a-z ]+)", shown):
        if m[2] not in ("types", "creature types", "land types", "colors and types", "colors"):
            raise Refused(p)
        shown, keep = m[1], True
        also = m[2]
    else:
        also = ""
    if re.fullmatch(EVERY_TYPE, shown):
        return ["EverySubtype(Creature)"]
    if m := re.fullmatch(r"(the chosen|that) ((?:creature |land )?type|color)", shown):
        slot = t.chosen(m[2], m[1] == "that")
        if keep and (also == "colors") != (slot == "color"):
            raise Refused(p)
        return [f'Chosen{slot.title()}(slot: "{slot}"{", keep: true" if keep else ""})']
    if shown == "all colors" and not keep:
        return [f"Colors(colors: {listing(COLORS.values())})"]
    still = re.fullmatch(
        r"(.+?) (?:that's|that is|that are) still (?:an? )?(lands?|artifacts?|planeswalkers?)",
        shown,
    )
    if still:
        shown = still[1]
    if m := re.fullmatch(rf"({COLOR_WORDS}(?:(?:, |,? and ){COLOR_WORDS})*|colorless)", shown):
        colors = [] if m[1] == "colorless" else [COLORS[w] for w in words(m[1])]
        if keep and (also not in ("colors", "colors and types") or not colors):
            raise Refused(p)
        return [f"Colors(colors: {listing(colors)}{', keep: true' if keep else ''})"]
    m = re.fullmatch(
        r"(?:an? )?(legendary )?(?:(\d+|X)/(\d+|X) )?"
        rf"(?:({COLOR_WORDS}(?:(?:, |,? and ){COLOR_WORDS})*|colorless) )?"
        r"((?:[A-Z][\w'-]* ?)*)((?:(?:artifact|enchantment|creature|land)s? ?)*)"
        rf"(?:(?<= )with (.+))?",
        shown,
    )
    if not m or not (m[5] or m[6] or m[4]):
        raise Refused(f"becomes {p!r}")
    out: list[str] = []
    if m[1]:
        out.append("Supertypes(add: [Legendary])")
    types = [w.removesuffix("s").title() for w in m[6].split()]
    held = m[7] or ""
    every = re.fullmatch(r"all creature types(?:,? and (.+))?", held)
    if every:
        held = every[1] or ""
    stats = None
    if m[2]:
        stats = f"Base(power: {number_of(m[2])}, toughness: {number_of(m[3])})"
    if b := re.fullmatch(r"(?:(.+?),? and )?base (power and toughness (?:\d+|X)/(?:\d+|X))(?:,? and (.+)|, (.+))?", held):  # fmt: skip
        if stats:
            raise Refused(p)
        stats = base_stats(b[2], number_of)
        # "With haste, base power 1/1, and flying" isn't written.
        held = " and ".join(x for x in (b[1], b[3] or b[4]) if x)
    if len(types) > 1 or keep or still:
        # An "artifact creature" keeps what it was. [CR 205.1b]
        if types and types[-1] != "Creature" and not keep:
            raise Refused(p)
        kept = ", keep: true"
    else:
        kept = ""
    if types:
        out.append(f"CardTypes(types: {listing(types)}{kept})")
    if m[5].strip():
        names = [k[8:-1] for k in (t.subtype(w) for w in subtypes(t, m[5].strip()))]
        # "Is a Swamp" replaces the other land types, and "an Elf creature" the creature types.
        # "Still a land" keeps all of them, too. [CR 205.1b]
        out.append(f"Subtypes(types: {listing(names)}{', keep: true' if keep or still else ''})")
    if every:
        out.append("EverySubtype(Creature)")
    if m[4]:
        # "A 3/3 black Zombie in addition to its other types" isn't its old colors as well.
        keep_colors = ", keep: true" if keep and also == "colors and types" else ""
        colors = [] if m[4] == "colorless" else [COLORS[w] for w in words(m[4])]
        out.append(f"Colors(colors: {listing(colors)}{keep_colors})")
    if stats:
        out.append(stats)
    if held:
        out.append(f"Gain({listing(abilities_in(t, show(held, quotes), own))})")
    return out


def one_thing_only(p: str) -> bool:
    """Whether this is "creature you control", which isn't all of them unless it says "each"."""
    kinds = rf"(?:{'|'.join(TYPES)}|permanent|token|card|spell)"
    return bool(re.search(rf"\b{kinds}\b", p)) and not re.search(rf"\b{kinds}s\b", p)


def objects(t: Text, p: str) -> str:
    """What an effect is about, which may be several: "creatures you control"."""
    p = re.sub(r" each$", "", p)
    try:
        return t.thing(p)
    except Refused:
        if re.search(r"\btarget\b", p):
            raise
    p = re.sub(r"^(?:each|all) ", "", p) if (each := bool(re.match(r"(?:each|all) ", p))) else p
    if not each and one_thing_only(p):
        raise Refused(f"object {p!r}")
    if re.match(r"(?:~|it|you|they|that|those|enchanted|equipped)\b", p):
        raise Refused(f"object {p!r}")
    return f"All({listing(t.filters(p))})"


def describes(what: str) -> str:
    """The filters for these objects, for a rule about them. It counts for later ones too, unless
    they were targets. [CR 611.2c]"""
    m = re.fullmatch(r"All\((\[.*\])\)", what)
    return m[1] if m else f"[Among({what})]"


def lasting(
    t: Text, who: str, text: str, until: str, value: str | None = None, what: str | None = None
) -> list[str]:
    """An effect that says this about that for a time."""
    what = what or objects(t, who)
    said = say(t, text, own=what == "This", value=value)
    if said.rules and re.match(r"(?:they|those)\b", who, re.I) and what.startswith("All("):
        # A rule would count for later ones too, but these are the ones from before.
        raise Refused(f"rules about {who!r}")
    t.same = what
    end = "" if until == "EndOfTurn" else f", until: {until}"
    out = []
    if said.does:
        out.append(f"Lasting(what: {what}, does: {listing(said.does)}{end})")
    if rules := [rule_about(r, describes(what)) for r in (*said.rules, *said.own)]:
        out.append(f"Rules(rules: {listing(rules)}{end})")
    return out


CLAUSE_LASTS = re.compile(
    rf"(?:({LASTS}), )?(.+?)(?: ({LASTS}))?(?:, where X is ([^.]+))?((?:\.|(?<=\x02)) (?:It's|They're|~ is) still (?:an? )?(?:lands?|artifacts?|planeswalkers?))?",
    re.S,
)


def split_verb(text: str) -> Iterable[tuple[str, str]]:
    """Each way to read this as something and what is said about it."""
    shown, quotes = hide(text)
    for m in re.finditer(rf"(?<!^) (?:also )?(?=(?:{VERB})\b)", shown):
        left = list(quotes)
        yield show(shown[: m.start()], left), show(shown[m.end() :], left)


# It is tried only where there is such a verb, since any text at all could fit.
@rule(rf"(?=(?:(?s:.*)[^\w])?(?:{VERB})\b)((?s:.+))")
def given_for_a_time(t: Text, m: re.Match[str]) -> list[str]:
    """ "[These] gain flying and get +1/+1 until end of turn"."""
    shown, quotes = hide(m[1])
    c = CLAUSE_LASTS.fullmatch(shown)
    if not c or (c[1] and c[3]):
        raise Refused(m[1])
    text, still = show(c[2], quotes), c[5]
    when = c[1] or c[3]
    value = None
    if c[4]:
        if re.search(r"\bother\b", c[4]) and not re.match(r"~ ", text):
            raise Refused("other than which")
        state = t.copy()
        # "Its power" is that of what gets this.
        for who, _ in split_verb(text):
            try:
                objects(state, who)
                break
            except Refused:
                continue
        value = state.value(c[4])
    ways = [*split_verb(text)]
    failed = Refused(f"clause {m[1]!r}")
    if re.match(rf"(?:also )?(?:{VERB})\b", text) and t.same:
        ways = [("", re.sub("^also ", "", text))]
    for who, said in ways:
        # "Gets +3/-1 until end of turn and can attack this turn": each has its own.
        if re.search(rf" (?:{LASTS})\b", hide(said)[0]):
            continue
        if when is None:
            # Without a duration it is for good, and only these are said like that.
            if not re.match(r"(?:gains?|loses?|becomes?|has|have|is|are)\b", said):
                raise failed
            if re.match(r"(?:is|are|has|have)\b", said) and not re.match(
                r"(?:it|they|that token|the token|those tokens)$", who, re.I
            ):
                raise failed
        if still:
            said = still_land(said)
        state = t.copy()
        state.same = t.same if not who else None
        try:
            if not who:
                found = again(state, said, DURATIONS[when or "until end of turn"], value)
            else:
                found = lasting(state, who, said, DURATIONS[when] if when else "Forever", value)
                if when is None:
                    # The rest of a sentence would have a duration that this should have, too.
                    state.same = None
        except Refused as e:
            failed = e
            continue
        t.__dict__.update(state.__dict__)
        return found
    raise failed


def still_land(said: str) -> str:
    """Puts "that's still a land" after everything else about what it becomes."""
    shown, quotes = hide(said)
    parts = re.split(rf"((?:,? and|,) (?=(?:{VERB})\b))", shown)
    for i, part in enumerate(parts):
        if re.match(r"becomes? ", part):
            parts[i] = part + " that's still a land"
            return show("".join(parts), quotes)
    raise Refused(said)


def against(t: Text, p: str) -> list[str]:
    """What would block it, or be blocked by it. "Greater power" is than its own, which is `ITSELF`
    for `rule_about`."""
    if m := re.fullmatch(r"(.+) with (lesser|greater) power", p):
        cmp = "Lt" if m[2] == "lesser" else "Gt"
        return [*against(t, m[1]), f"Power({cmp}, Power(ITSELF))"]
    own = Text(t.cards)
    found = own.filters(p)
    if own.targets or own.players:
        raise Refused(f"targets in {p!r}")
    return found


def rule_about(rule: str, what: str) -> str:
    """The rule about these, which are filters. "Its power" in it is that of the only one."""
    if "ITSELF" in rule:
        one = re.fullmatch(
            r"\[(?:(This)|Among\((Target\(\d+\)|Triggering|Host\(This\)|Slot\(\"[^\"]+\"\))\))\]",
            what,
        )
        if not one:
            raise Refused(f"whose power {rule}")
        rule = rule.replace("ITSELF", one[1] or one[2])
    return rule.replace("WHAT", what)


def again(t: Text, said: str, until: str, value: str | None) -> list[str]:
    """More about what the same sentence began with."""
    what = t.same
    assert what
    found = say(t, said, own=what == "This", value=value)
    end = "" if until == "EndOfTurn" else f", until: {until}"
    rules = [rule_about(r, describes(what)) for r in (*found.rules, *found.own)]
    return [
        *([f"Lasting(what: {what}, does: {listing(found.does)}{end})"] if found.does else []),
        *([f"Rules(rules: {listing(rules)}{end})"] if rules else []),
    ]


@rule(r"(.+?) can attack this turn as though (?:it|they) didn't have defender")
def attack_anyway(t: Text, m: re.Match[str]) -> list[str]:
    what = objects(t, m[1])
    t.same = what
    return [f"Rules(rules: [AttackAsThough(what: {describes(what)}, lacks: Defender)])"]


@rule(r"(can attack) this turn( as though it didn't have defender)")
def attack_anyway_too(t: Text, m: re.Match[str]) -> list[str]:
    if not t.same:
        raise Refused("who can attack")
    return again(t, m[1] + m[2], "EndOfTurn", None)


@rule(
    r"(.+?) (?:(gets? [+-]\d+/[+-]\d+) and )?(gains?|loses?) (?:your choice of ([a-z ,]+)|"
    r"(protection from (?:artifacts or from |colorless or from )?the color of your choice)"
    r"( and [a-z ]+)?) until end of turn"
)
def choices(t: Text, m: re.Match[str]) -> list[str]:
    """One of several keywords, chosen as this happens. [CR 608.2d]"""
    what = objects(t, m[1])
    t.same = what
    out = [f"Lasting(what: {what}, does: {listing(say(t, m[2]).does)})"] if m[2] else []
    slot = f"choice{'' if t.choices == 0 else f' {t.choices + 1}'}"
    t.choices += 1
    if m[5]:
        # It can be only one of these, so one question will do.
        if m[3].startswith("lose"):
            raise Refused(m[0])
        more = abilities_in(t, m[6].removeprefix(" and ")) if m[6] else []
        if " or from " not in m[5]:
            gain = [CHOSEN_COLOR.replace('"color"', f'"{slot}"'), *more]
            return [
                *out,
                f'ChooseWord(from: Any(Color), slot: "{slot}")',
                f"Lasting(what: {what}, does: [Gain({listing(gain)})])",
            ]
        first = "artifacts" if "artifacts" in m[5] else "colorless"
        options = {first: "[Type(Artifact)]" if first == "artifacts" else "[Colorless]"}
        options |= {name: f"[Color({c})]" for name, c in COLORS.items()}
        does = {
            k: f"Gain({listing([f'Named(word: Protection, what: {v})', *more])})"
            for k, v in options.items()
        }
    else:
        does = {}
        for word in re.split(r",? or |, ", m[4]):
            if word not in PLAIN:
                raise Refused(f"choice {word!r}")
            k = PLAIN[word]
            does[word] = f"Lose([{k}])" if m[3].startswith("lose") else f"Gain([Keyword({k})])"
        if len(does) < 2:
            raise Refused(m[0])
    names = listing(f'"{w}"' for w in does)
    return [
        *out,
        f'ChooseWord(from: Named({names}), slot: "{slot}")',
        *(
            f'If(cond: Chose("{slot}", "{w}"), then: [Lasting(what: {what}, does: [{d}])])'
            for w, d in does.items()
        ),
    ]


@rule(r"return it to the battlefield( tapped)? under (its owner's|your) control")
def back_again(t: Text, m: re.Match[str]) -> list[str]:
    """What died comes back."""
    if not t.moved or t.thing("it") != t.it:
        raise Refused(f"where 'it' is: {m[0]!r}")
    under = "Owner" if m[2] != "your" else "You"
    tapped = ", tapped: true" if m[1] else ""
    return [f"Move(what: {t.moving('it')}, to: Battlefield, under: {under}{tapped})"]


@rule(rf"({PLAYER}) gets? an emblem with (\".+\")")
def emblem(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    found = quoted(t, m[2][1:-1])
    w = "" if who == "You" else f"who: {who}, "
    return [f"Emblem({w}abilities: {listing(found)})"]


@rule(r"you may cast (.*?)spells this turn as though they had flash")
def flash_this_turn(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Rules(rules: [AsThoughFlash(of: {your_spells(t, m[1])})])"]


def only_the_last(kinds: list[str], qualities: list[str]) -> list[str]:
    """ "Artifact, enchantment, or creature with flying": only the creature has to fly."""
    if not kinds[0].startswith("OneOf([") or "Type(" not in kinds[0].replace("Subtype(", ""):
        return [*kinds, *qualities]  # "Blue or black creature with flying".
    if kinds[0] == "OneOf([Type(Instant), Type(Sorcery)])":
        return [*kinds, *qualities]  # Both only say what kind of card it is.
    first = kinds[0].removesuffix("])")
    if not first.endswith("Type(Creature)"):
        raise Refused(f"which of them: {kinds[0]}")
    alone = all_of(["Type(Creature)", *qualities])
    return [f"{first.removesuffix('Type(Creature)')}{alone}])", *kinds[1:]]


def your_spells(t: Text, kind: str) -> str:
    kind = kind.strip()
    what = Text(t.cards).noun(kind, card=True) if kind else []
    return f"Spells(cast_by: You{f', what: {listing(what)}' if what else ''})"


# What is the same for all: "tapped", its size, colors, types, and what it has.
TOKEN = re.compile(
    rf"({NUM}) (tapped )?(?:and attacking )?(legendary )?(?:(\d+|X)/(\d+|X) )?"
    rf"(?:({COLOR_WORDS}(?:(?:, |,? and ){COLOR_WORDS})*|colorless) )?((?:[A-Z][\w'-]* )*)"
    r"((?:artifact |enchantment |creature |land )+)tokens?(?: named ([A-Z](?:(?!, then | for each | that's | attached to )[\w' ,-])*?))?( that's all colors)?"
    r"(?: with (.+?))?( (?:that's|that are) tapped and attacking)?"
)


@rule(
    rf"(?:({PLAYER}) )?(creates? (?s:.+?))(?:, where X is ([^.\"]+))?"
    r"(?:\. (?:It has|They have|(?:That|The) token has|Those tokens have) (.+))?"
)
def described_token(t: Text, m: re.Match[str]) -> list[str]:
    who = subject(t, m) if m[1] else subject(t, re.match(r"()(\w+)", m[2]) or m)
    value = t.value(m[3]) if m[3] else None
    text = re.sub(r"^creates? ", "", m[2])
    own_name = None
    if n := re.fullmatch(r"([A-Z][\w' -]+), (an? legendary (?s:.+))", text):
        own_name, text = n[1], n[2]
    shown, quotes = hide(text)
    # "A Treasure token and a 1/1 Pilot token": one after the other.
    several = re.split(
        rf"(?<=token),? and (?=an? )|(?<=token), (?=an? )|(?<=tokens),? and (?={NUM} )", shown
    )
    if len(several) == 1 or m[4]:
        several = [shown]
    out = []
    for part in several:
        if len(several) > 1 and re.fullmatch(rf"({NUM}) (tapped )?(\w+) tokens?", part):
            if who != "You":
                raise Refused(part)
            out += t.clause(f"create {part}")
            continue
        lands = " that is every basic land type"
        n = TOKEN.fullmatch(part.removesuffix(lands))
        if not n:
            raise Refused(f"token {part!r}")
        held = show(n[11], quotes) if n[11] else ""
        name = own_name or n[9]
        if name:
            # "Named Kobolds of Kher Keep", on Kher Keep.
            name = name.replace("~", t.cards.name)
            held = re.sub(rf"\b{re.escape(name)}\b", "~", held)
        has = token_has(t, held, "Equipment" in n[7]) if held else []
        has += token_has(t, m[4], "Equipment" in n[7]) if m[4] else []
        made = new_token(t, n, who, value, name, has)
        if part.endswith(lands):
            if "types: [Land]" not in made or "subtypes" in made:
                raise Refused(f"token {part!r}")
            every = 'subtypes: ["Plains", "Island", "Swamp", "Mountain", "Forest"]'
            made = made.replace("types: [Land]", f"types: [Land], {every}")
        out.append(made)
    return out


def token_has(t: Text, text: str, attaches: bool) -> list[str]:
    if not attaches:
        return abilities_in(t, text.removesuffix("."))
    # It is attached to something itself, so "equipped creature" is clear.
    if GIVER in text:
        raise Refused("the source")
    return abilities_in(t, text.removesuffix("."), own=True)


def new_token(
    t: Text, n: re.Match[str], who: str, value: str | None, name: str | None, has: list[str]
) -> str:
    def size(word: str) -> str:
        return value if word == "X" and value is not None else t.amount(word)

    many = size(n[1])
    types = [w.title() for w in n[8].split()]
    if ("Creature" in types) != bool(n[4]):
        raise Refused(f"token {n[0]!r}")
    if not n[7] and not name:
        raise Refused(f"token {n[0]!r}")
    kinds = [t.subtype(w)[8:-1] for w in subtypes(t, n[7].strip())] if n[7] else []
    parts = [f'name: "{name}"'] if name else []
    if n[6] and n[6] != "colorless":
        parts.append(f"colors: {listing(COLORS[w] for w in words(n[6]))}")
    if n[10]:
        if n[6]:
            raise Refused(f"token {n[0]!r}")
        parts.append(f"colors: {listing(COLORS.values())}")
    if n[3]:
        parts.append("supertypes: [Legendary]")
    parts.append(f"types: {listing(types)}")
    if kinds:
        parts.append(f"subtypes: {listing(kinds)}")
    if n[4]:
        parts.append(f"power: {size(n[4])}, toughness: {size(n[5])}")
    if has:
        parts.append(f"abilities: {listing(has)}")
    c = "" if who == "You" else f"who: {who}, "
    c += "" if many == "N(1)" else f"count: {many}, "
    attacks = bool(n[12]) or "tapped and attacking " in n[0].partition("/")[0]
    end = ", tapped: true" if n[2] or attacks else ""
    end += ", combat: Attacking()" if attacks else ""
    return f"Create({c}token: New({', '.join(parts)}){end})"


#: What the last effect made or moved.
MADE = 'Slot("made")'
#: "Exile ~, then return it": only what this has exiled. A card that was already in a graveyard by
#: then stays there. [CR 400.7]
GONE = 'Slot("gone")'
EXILED = 'Move(what: This, to: Exile, slot: "gone")'


def other_kind(p: str, target: str) -> bool:
    """Whether "that land" can't be this target, as that is a creature."""
    kind = p.removeprefix("that ").capitalize()
    types = re.findall(r"Type\((\w+)\)", re.sub(r"Not\(Type\(\w+\)\)", "", target))
    return kind in ("Land", "Artifact", "Creature") and bool(types) and kind not in types


def refers(refs: str) -> set[str]:
    return set(
        re.findall(r"Target\(\d+\)|\bThis\b|\bTriggering(?:Other)?\b|Slot\(\"[^\"]+\"\)", refs)
    )


#: What is done otherwise, as far as it goes: "If you can't, sacrifice it".
ELSE = re.compile(r"(?:^|\. )If (?:you|they|that player) can't, [^.]*$", re.I)


def about_these(found: list[str]) -> set[str]:
    """What effects are about, except for what they find or choose themselves."""
    return {x for x in refers(str(found)) if not x.startswith("Slot(")}


def rest_first(effects: list[str]) -> list[str]:
    """What is put on top of a library is another object from then on, so "the rest", which is what
    isn't that, has to go first. [CR 400.7]"""
    out = list(effects)
    for i in range(len(out) - 1):
        rest = re.match(
            r"Move\(what: Those\(Slot\(.*, to: (?:Graveyard|Exile|Hand|Library, bottom)", out[i + 1]
        )
        if rest and re.fullmatch(r'Arrange\(Slot\("[^"]+"\)\)', out[i]):
            out[i], out[i + 1] = out[i + 1], out[i]
    return out


def goes_on(t: Text, clause: str, found: list[str], new: bool) -> bool:
    """Remembers what "it" and "they" can be about in what comes next, and tells whether that is
    what the last of these effects made, which `MADE` is then."""
    last = found[-1] if found else ""
    if t.made and refers(str(found)) == {MADE}:
        if t.same is None and last.startswith(f"Lasting(what: {MADE}, "):
            t.same = MADE  # "That token gains haste until end of turn and attacks this turn".
        return False
    t.made = None
    if "slot:" not in last:
        if last.startswith("Create("):
            t.made = "many" if last.startswith(("Create(count:", "Create(who:")) else "one"
            # Not the one that is copied, unless that is only a card.
            card = re.search(r"\bcopy of (?:that|the \w+) card\b", clause)
            if "CopyOf" in last and "Target" not in last and "This" not in last and not card:
                t.made = None
        elif (
            last.startswith(("Move(what: Now(", "Move(what: This, ")) and "to: Battlefield" in last
        ):
            t.made = "one"
        elif last.startswith("Move(what: Target(") and "to: Battlefield" in last:
            n = re.match(r"Move\(what: Target\((\d+)\)", last)
            t.made = "many" if n and "max" in t.targets[int(n[1])] else "one"
    if t.same is None and (n := re.match(r"Lasting\(what: (This|Target\(\d+\)), ", last)):
        t.same = n[1]  # "Gets +3/-1 until end of turn and can attack this turn".
    about = refers(str(found)) | ({"This"} if re.search(r"(?<!\w)~", clause) else set())
    # "It" after "that creature" is that creature, and so it is after one that you gain control of.
    clear = (
        re.search(r"\bthat (?:creature|permanent|artifact|land)\b", clause)
        or "Control(You)" in last
        # A card that was cycled is in the graveyard, and only it was mentioned before.
        or (t.notes.get("cycled") and not re.search(r"(?<!\w)(?:~|[Ii]t\b)", clause))
    )
    if about and not (t.last == about and not new):
        t.last = about if clear or t.last == about else None
    group = re.match(
        r"(?:(?:Untap|Tap|PutCounters|Lasting)\(.*?|Damage\((?:source: [^,]+, )?to: )(All\(\[[^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*\]\))",
        last,
    )
    # Only if it is the same set afterwards.
    settled = group and not re.search(
        r"Tapped|Untapped|Power|Toughness|HasCounter|Has\(|EnteredNow|Modified|Color", group[1]
    )
    if group and "Control(" in last and "ControlledBy(" in group[1]:
        settled = False  # They aren't "artifacts your opponents control" any more.
    t.they = group[1] if group and settled else None
    if group and t.they and "Each([" in last[: group.start(1)]:
        # "Tap this creature and all Goblins you control": not only the Goblins.
        both = f"Each([This, {t.they}])"
        t.they = both if both in last else None
    return t.made is not None


def destroyed(what: str, slot: str = "gone") -> list[str]:
    """Destroy these, and keep those that really were: what can't be, or regenerates, is still there.
    `ThisWay` would find what is tapped as it regenerates, too. [CR 701.19a]"""
    ref = f'Slot("{slot}")'
    return [
        f'Note(what: {what}, slot: "{slot}")',
        f"Destroy({ref})",
        f'Note(what: Those({ref}, [Not(Among(All([Among({ref})])))]), slot: "{slot}")',
    ]


#: What was done to all of them, noting to which, is the only thing here that says "target".
EACH_GONE = re.compile(
    r'\(targets: \[\(what: [^"]+?\]\)\], effects: \[Note\(what: Target\(0\), slot: "gone"\), '
    r"(?:Destroy\(Target\(0\)\)|Move\(what: Target\(0\), to: Exile\)), (?:(?!Target\().)+"
)

#: The player who has what was mentioned.
OF_THAT = (
    r"(?:its|that (?:creature|permanent|land|artifact|spell)'s) (?:controller|owner)|that opponent"
)


#: What an instant or a creature can do with itself later: see `Text.from_graveyard`.
BURIED = re.compile(r"\bthis card from your graveyard\b")


def elsewhere(p: Parser, line: str) -> list[str] | None:
    """An ability of an instant or sorcery that works while the card is in a graveyard, a hand, or exile."""
    if re.match(r"(?:When|Whenever|At) ", line) and (
        BURIED.search(line) or ", if this card is suspended, " in line
    ):
        found = [Text(p).trigger(line)]
    elif re.match(r"[^\".]*\b(?:Exile|Discard) this card\b[^\".]*: ", line) or (
        BURIED.search(line) and re.match(r"[^\".]*?: ", line)
    ):
        found = p.activated(line)
    else:
        return None
    if not all(
        re.search(r"\bzone: (?:Graveyard|Hand|Exile), ", f.partition("body: ")[0]) for f in found
    ):
        raise Refused(line)
    return found


def in_a_row(clause: str, rest: str) -> bool:
    """Whether a comma is between things to do: "remove those counters, untap it, and draw a card".
    What only happens under a condition, or for a time, could be true of all of them."""
    # "Gain control of target creature until end of turn, untap that creature, and ...".
    clause = clause.removesuffix(" until end of turn")
    says = r"\b(?:may|if|when|whenever|unless|instead|until|for|as long|this turn|except|where)\b"
    return (
        re.match(r"(?:.*[^.], )?(?:and|then) |[^.]*, (?:and|then) ", rest) is not None
        and not re.search(says, clause, re.I)
        and not re.search(r"\b(?:unless|instead|if|where)\b", rest.split(". ")[0])
    )


#: Conditions that are asked about something: "it's attacking", "~ has a counter on it".
STATES = {
    "monstrous": "Designated(Monstrous)", "renowned": "Designated(Renowned)",
    "suspected": "Designated(Suspected)", "saddled": "Designated(Saddled)",
    "harnessed": "Designated(Harnessed)", "blocked": "Blocked", "unblocked": "Unblocked",
    "attacking": "Attacking", "blocking": "Blocking", "tapped": "Tapped", "untapped": "Untapped",
    "modified": "Modified", "historic": "Historic", "paired with another creature": "Paired",
    "goaded": "Goaded", "attacking or blocking": "OneOf([Attacking, Blocking])",
    "face down": "FaceDown",
}  # fmt: skip


def asked(t: Text, p: str) -> str | None:
    """What a condition about one object or about you means, if it is one of these."""
    fixed = {
        "you have the city's blessing": "Is(You, [Designated(CitysBlessing)])",
        "you have an enduring story": "Is(You, [Designated(EnduringStory)])",
        "you're the monarch": "Exists([Player, Among(You), Holds(Monarch)])",
        "you have the initiative": "Exists([Player, Among(You), Holds(Initiative)])",
        "you control your commander": "Exists([Commander, OwnedBy(You), ControlledBy(You)])",
        "you control a commander": "Exists([Commander, ControlledBy(You)])",
        "you've committed a crime this turn": "HasDone(You, [CommitCrime])",
        "you've completed a dungeon": "Compare(DungeonsCompleted(You), Ge, N(1))",
        "you descended this turn": "Compare(Descended(You), Ge, N(1))",
        "you have a full party": "Compare(Party(You), Eq, N(4))",
        "it's not your turn": "Not(TurnOf(You))",
        "you control ~": "Exists([This, ControlledBy(You)])",
    }
    if p in fixed:
        return fixed[p]
    if m := re.fullmatch(rf"there are ({NUM}) or more card types among cards in your graveyard", p):
        return f"Compare(TypesAmong(All([In(Graveyard), OwnedBy(You)])), Ge, {number(m[1])})"
    if m := re.fullmatch(rf"there are ({NUM}) or more (.+ cards) in your graveyard", p):
        if "permanent " in m[2]:
            cards = ["Not(Type(Instant))", "Not(Type(Sorcery))"]
            if m[2] != "permanent cards":
                raise Refused(p)
        else:
            cards = Text(t.cards).noun(m[2].removesuffix(" cards"), card=True)
        found = listing([*cards, "In(Graveyard)", "OwnedBy(You)"])
        return f"Compare(Count(All({found})), Ge, {number(m[1])})"
    if m := re.fullmatch(r"there(?:'s| is) an? (.+? card) in your graveyard", p):
        cards = Text(t.cards).noun(m[1].removesuffix(" card"), card=True)
        return f"Exists({listing([*cards, 'In(Graveyard)', 'OwnedBy(You)'])})"
    if m := re.fullmatch(rf"an opponent has ({NUM}) or (less|more) life", p):
        return f"Exists([Opponent, Life({'Le' if m[2] == 'less' else 'Ge'}, {number(m[1])})])"
    if m := re.fullmatch(rf"you have ({NUM}) or fewer cards in hand", p):
        return f"Compare(HandSize(You), Le, {number(m[1])})"
    if m := re.fullmatch(r"an opponent controls an? (.+)", p):
        return f"Exists({listing([*Text(t.cards).filters(m[1]), 'ControlledBy(Opponents)'])})"
    if m := re.fullmatch(rf"your devotion to ({COLOR_WORDS})(?: and ({COLOR_WORDS}))? is less than ({NUM})", p):  # fmt: skip
        colors = listing(COLORS[c] for c in (m[1], m[2]) if c)
        return f"Compare(Devotion(to: {colors}), Lt, {number(m[3])})"
    m = re.fullmatch(
        r"(~|it|that creature|that permanent|(?:enchanted|equipped) (?:creature|permanent|artifact|land))"
        r"(?: (is|isn't|has|doesn't have) |('s) (not )?)(.+)",
        p,
    )
    if not m:
        return None
    ref = t.thing(m[1])
    if ref == "Host(This)" and t.it:
        # "If enchanted creature is red, tap it."
        t.it = ref
    elif m[1] == "~" and (t.it == "Triggering" or not (t.it or t.targets or t.spell)):
        # "If ~ isn't a creature, it becomes one", which isn't about what the event was about.
        t.it = "This"
    negate = m[2] in ("isn't", "doesn't have") or bool(m[4])
    if m[2] in ("has", "doesn't have"):
        if n := re.fullmatch(rf"an? ({COUNTERS}) counter on it", m[5]):
            what = f'HasCounter("{n[1]}")'
        elif n := re.fullmatch(rf"({NUM}) or more ({COUNTERS}) counters on it", m[5]):
            found = f'Compare(Counters("{n[2]}", {ref}), Ge, {number(n[1])})'
            return f"Not({found})" if negate else found
        elif m[5] == "a counter on it":
            what = "HasCounter(None)"
        elif m[5] in PLAIN:
            what = f"Has({PLAIN[m[5]]})"
        else:
            raise Refused(f"condition {p!r}")
    elif m[5] in ("equipped", "enchanted"):
        kind = "Equipment" if m[5] == "equipped" else "Aura"
        found = f'Exists([Subtype("{kind}"), AttachedTo([Among({ref})])])'
        return f"Not({found})" if negate else found
    elif m[5] in STATES:
        what = STATES[m[5]]
    elif m[5] == "on the battlefield" and ref == "This" and not negate:
        return "Exists([This])"
    else:
        phrase = re.sub(r"\b(?:an?|the) ", "", m[5])
        if re.search(r"\b(?:your|you|not|card|token|with|that)\b|, ", phrase):
            raise Refused(f"condition {p!r}")
        alone = t.adjective(phrase) if " " not in phrase else None
        if alone == "Other":
            raise Refused(p)
        what = alone or all_of(Text(t.cards).noun(phrase, card=False))
    found = f"Is({ref}, [{what}])"
    return f"Not({found})" if negate else found


def given_static(cards: Parser, line: str) -> list[str]:
    """ "[These] get +1/+1 and have flying as long as [this is so]", of a permanent."""
    t = Text(cards)
    s = line.removesuffix(".")
    shown, quotes = hide(s)
    cond, subject_of_cond, value = "", None, None
    zone: str | None = None
    if m := re.fullmatch(r"[Aa]s long as ~ isn't on the battlefield, it's ([^.]+)", shown):
        # A card in a library as well as a spell. [CR 113.6c]
        there = given_static(cards, f"~ is {m[1]}.")
        if len(there) != 1 or not there[0].startswith("Static(what: [This], does: ["):
            raise Refused(line)
        return [there[0].replace("Static(", "Static(elsewhere: true, ", 1)]
    if m := re.fullmatch(r"[Aa]s long as (.+?), (.+)", shown):
        if MARK in m[1]:
            raise Refused(line)
        # Where the condition ends isn't marked: it can have commas of its own.
        for comma in re.finditer(", ", shown):
            head = shown[: comma.start()]
            try:
                u = Text(cards, can_say_where=True)
                after = shown[comma.end() :]
                u.it = static_subject(after) or static_subject(head[len("as long as ") :])
                cond, zone = u.condition(head[len("as long as ") :]), u.works_in
            except Refused:
                continue
            shown = shown[comma.end() :]
            subject_of_cond = re.match(
                r"As long as (~|(?:enchanted|equipped) \w+)(?= )", head, re.I
            )
            break
        else:
            Text(cards).condition(m[1])
    elif m := re.fullmatch(r"[Dd]uring your turn, (.+)", shown):
        cond, shown = "TurnOf(You)", m[1]
    elif m := re.fullmatch(r"(.+?) as long as (.+)", shown):
        shown = m[1]
        about = re.match(r"(~|(?:[Ee]nchanted|[Ee]quipped) [a-z]+) ", shown)
        u = Text(cards, can_say_where=True)
        u.it = static_subject(shown)
        if about:
            u.it = "This" if about[1] == "~" else "Host(This)"
        cond, zone = u.condition(m[2]), u.works_in
    if m := re.fullmatch(
        r"[Ii]f you would draw (a card|one or more cards)"
        r"( except the first one you draw in each of your draw steps)?(?: while (.+?))?, (.+)",
        shown,
    ):
        if zone or quotes:
            raise Refused(line)
        return [cards.instead_of_drawing(m, f"only_if: {cond}, " if cond else "")]
    if m := re.fullmatch(r"(.+), where X is (.+)", shown):
        shown = m[1]
        if shown.startswith("~ "):
            t.it = "This"
        elif re.match(r"(?:[Ee]nchanted|[Ee]quipped) ", shown):
            t.it = t.about = "Host(This)"
        else:
            t.it = t.about = "Triggering"  # Each one of them has its own X.
        value = t.value(m[2])
        t.it = t.about = None
    if m := re.fullmatch(r"(.*?)[Ss]pells you cast have (.+)", shown):
        have = abilities_in(t, show(m[2], quotes))
        # Anything else would have to go again if this left while the spell is on the stack.
        if cond or not {k[8:-1] for k in have} <= PAYS:
            raise Refused(line)
        kind = kept(cards, m[1][:1].lower() + m[1][1:], True)
        return [f"AsCast(of: {your_spells(t, kind)}, gain: [Gain({listing(have)})])"]
    if m := re.fullmatch(r"[Yy]ou may cast (.*?)spells as though they had flash", shown):
        only = f", only_if: {cond}" if cond else ""
        return [f"AsThoughFlash(of: {your_spells(t, m[1])}{only})"]
    if shown == "~ has flash" and cond:
        # What it is given counts on the battlefield, but this is about casting it. [CR 702.8a]
        return [f"AsThoughFlash(of: This, only_if: {cond})"]
    if re.match(rf"~ .*\b(?:flash|{'|'.join(AS_CAST).lower()})\b", shown):
        raise Refused(f"while it is cast: {line!r}")
    unless = re.fullmatch(r"(.+ can't (?:attack|block|attack or block)) unless (.+)", shown)
    if unless and not cond:
        u = Text(cards, it=static_subject(unless[1]))
        cond, shown = f"Not({u.condition(unless[2])})", unless[1]
    failed, it = Refused(f"static {line!r}"), t.it
    for who, said in split_verb(show(shown, quotes)):
        try:
            what = those(cards, who, cond, subject_of_cond)
            one = {"[This]": "This", "[Among(Host(This))]": "Host(This)"}
            t.about = one.get(what, "Triggering")  # Or each one of them. [CR 611.2d]
            t.it = it or ("Triggering" if what not in one else None)
            found = say(t, said, own=what == "[This]", value=value)
            if what not in one:
                found.does = [of_each(x) for x in found.does]
        except Refused as e:
            failed = e
            continue
        only = f"only_if: {cond}, " if cond else ""
        only_after = f", only_if: {cond}" if cond else ""
        out = []
        does = list(found.does)
        if cond:
            # These have no condition of their own, so what they are about has them as long as that.
            if found.own and does and does[-1].startswith("Gain(["):
                gained_too = does.pop()[len("Gain([") : -len("])")] + ", "
            else:
                gained_too = ""
            if found.own:
                extra = ", ".join(rule_about(r, "[This]") for r in found.own)
                does.append(f"Gain([{gained_too}{extra}])")
        else:
            out += [rule_about(r, what) for r in found.own]
        if does:
            out.insert(0, f"Static(what: {what}, {only}does: {listing(does)})")
        out += [rule_about(r, what)[:-1] + only_after + ")" for r in found.rules]
        if zone:
            if len(out) != 1 or not out[0].startswith("Static("):
                raise Refused(line)
            out = [out[0].replace(f"{only}does: ", f"{only}zone: {zone}, does: ", 1)]
        return out
    raise failed


def of_each(change: str) -> str:
    """The number that each of those has that a static ability is about. [CR 611.2d]"""
    if "Triggering" not in change or change.startswith("Gain(") and "body: " in change:
        return change  # An ability of theirs, which has a "Triggering" of its own.
    if not change.startswith(("Boost(", "Base(")):
        raise Refused(f"whose: {change}")
    return change.replace("Triggering", 'Slot("it")')


def those(cards: Parser, who: str, cond: str, about: re.Match[str] | None) -> str:
    """What a static ability is about, as filters."""
    try:
        return these(cards, who, cond, about)
    except Refused:
        low = who[:1].lower() + who[1:]
        for m, f in SUBJECTS_FITTING.fits(low):
            try:
                return cast(str, f(Text(cards), m))
            except Refused:
                continue
        raise


def these(cards: Parser, who: str, cond: str, about: re.Match[str] | None) -> str:
    low = who[:1].lower() + who[1:]
    if about and low in ("it", "that creature", "that permanent"):
        low = about[1][:1].lower() + about[1][1:]
    if low == "~" or (cond and low == "it" and about is None and "This" not in cond):
        return "[This]"
    if re.fullmatch(
        rf"(?:enchanted|equipped|fortified) (?:{'|'.join(TYPES)}|permanent|[A-Z]\w+)", low
    ):
        return "[Among(Host(This))]"
    if low in ("both creatures", "each of those creatures") and cond == "Is(This, [Paired])":
        return "[Among(Each([This, PairedWith(This)]))]"
    if re.match(r"(?:it|that|those|they|you|each of|both|players?|this|spells?)\b", low):
        raise Refused(f"static about {who!r}")
    t = Text(cards)
    # "Skeletons you control and other Zombies you control".
    if m := re.fullmatch(r"(.+ you control) and (other .+ you control|.+ you control)", low):
        groups = [t.filters(kept(cards, part, i == 0)) for i, part in enumerate((m[1], m[2]))]
        if any("Other" in g for g in groups[0]):
            raise Refused(who)
        return f"[{one_of([all_of(g) for g in groups])}]"
    phrase = re.sub(r"^(?:all|each) ", "", low)
    if phrase == low and one_thing_only(phrase):
        raise Refused(f"static about {who!r}")
    return listing(t.filters(kept(cards, phrase, phrase == low)))


def kept(cards: Parser, phrase: str, first: bool) -> str:
    """The phrase with a capital again if it begins with a subtype."""
    word = phrase.partition(" ")[0].rstrip(",")
    capital = word[:1].upper() + word[1:]
    try:
        Text(cards).subtype(capital)
    except Refused:
        return phrase
    return capital + phrase[len(word) :] if first and word.lower() not in SPELL_TYPES else phrase


#: "Activate only [during your upkeep]" and the like.
TIMES = {
    "during your turn": "TurnOf(You)", "during an opponent's turn": "TurnOf(Opponents)",
    "during your upkeep": "AllOf([TurnOf(You), During(Upkeep)])",
    "during any upkeep step": "During(Upkeep)",
    "during your draw step": "AllOf([TurnOf(You), During(Draw)])",
    "during your end step": "AllOf([TurnOf(You), During(End)])",
    "during combat": "Combat(during: true)",
    "during combat before blockers are declared":
        "Combat(during: true, before: Some(DeclareBlockers))",
    "during combat after blockers are declared":
        "Combat(during: true, after: Some(DeclareBlockers))",
    "before attackers are declared": "Combat(before: Some(DeclareAttackers))",
    "before blockers are declared": "Combat(before: Some(DeclareBlockers))",
    "during your turn, before attackers are declared":
        "AllOf([TurnOf(You), Combat(before: Some(DeclareAttackers))])",
    "during the declare attackers step": "During(DeclareAttackers)",
    "during the declare blockers step": "During(DeclareBlockers)",
    "during the end of combat step": "During(EndCombat)",
}  # fmt: skip


def count_at_once(t: Text, when: str) -> None:
    """After "one or more creatures attack", "that many" is how many of them did. [CR 603.2c]"""
    each = r"(?:Moves|Attacks|Sacrifices|Discards|Mills|Tapped|Untapped)\((?:(?! \w+\(what:).)*"
    if t.together and t.much is None and re.fullmatch(each, when):
        t.much = "Count(Triggering)"


def limits(t: Text, effect: str) -> tuple[str, str]:
    """Takes what limits an ability from the end of its text: when it can be activated, how often,
    and by whom."""
    flags: dict[str, str] = {}
    conditions: list[str] = []

    def flag(name: str, means: str) -> None:
        if name in flags:
            raise Refused(f"limits {effect!r}")
        flags[name] = means

    while True:
        if effect.endswith(" Any player may activate this ability."):
            effect = effect.removesuffix(" Any player may activate this ability.")
            flag("anybody", "true")
            continue
        m = re.fullmatch(r"(.+[.\"]) Activate (only|no more than) ([^.\"]+)\.", effect, re.S)
        if not m:
            break
        effect = m[1]
        if m[2] != "only":
            n = re.fullmatch(r"(once|twice|three times|four times) each turn", m[3])
            if not n:
                raise Refused(f"limits {m[3]!r}")
            times = ("", "once", "twice", "three times", "four times").index(n[1])
            flag("per_turn", str(times))
            continue
        for part in re.split(r"(?:,? and|,) only (?=as|once|if|during|before)", m[3]):
            if part == "as a sorcery":
                flag("sorcery_speed", "true")
            elif part == "as an instant":
                flag("as_instant", "true")
            elif part == "once each turn":
                flag("per_turn", "1")
            elif part == "once":
                flag("once", "true")
            elif part in TIMES:
                conditions.append(TIMES[part])
            elif part.startswith("if "):
                u = t.copy()
                u.can_say_where = True
                conditions.append(u.condition(part.removeprefix("if ")))
                t.works_in = t.works_in or u.works_in
            else:
                raise Refused(f"limits {part!r}")
    order = ("sorcery_speed", "as_instant", "per_turn", "only_if", "once", "anybody")
    if conditions:
        flags["only_if"] = all_of(conditions)
    return effect, "".join(f"{k}: {flags[k]}, " for k in order if k in flags)


#: What brings up a card.
FINDS = (
    r"(?:Reveal|Exile) (?:cards from the top of your library until you (?:reveal|exile) an? |"
    r"the top card of your library\b)|Search your library for an? [^.]*card|Look at the top card of your library"
)


def clear_it(effect: str) -> bool:
    """Whether "it" is something that the effect names, rather than what the cost was paid with."""
    # Not in "damage that would be dealt", or "creatures that attacked".
    verb = r"would|are|were|was|is|has|have|isn't|aren't|can't|attacked|blocked|entered|died"
    first = re.search(rf"\b(?:its?|that(?! (?:{verb})\b))\b", effect)
    if not first:
        return True
    before = effect[: first.start()]
    if re.fullmatch(r"(?:Transform|Untap|Tap) ~, then \w+ |Put an? \S+ counter on ~\. .*", before):
        return first[0] == "it"
    if first[0] == "that" and re.match(r"that card\b(?!')", effect[first.start() :]):
        # A card that the effect itself has brought up.
        return bool(re.match(FINDS, before))
    named = re.search(
        r"\btarget (?!player|opponent)|^(?:[Cc]reate|[Ss]earch your library for) ", before
    )
    if first[0] == "its" and re.fullmatch(r"Return ~ to ", before):
        return True
    return bool(named) or (
        first[0] == "it" and bool(re.match(r"(?:Until end of turn, )?~ ", before))
    )


def not_paid(effect: str, paid: dict[str, str]) -> str:
    """The effect, with what the cost was paid with called that way: "Sacrifice another creature:
    Draw X cards, where X is that creature's power". Any other "it" is what the effect named."""
    m = re.fullmatch(r"([^\n]*?)\bthat (creature|card|artifact|land|permanent)\b(.+)", effect, re.S)
    if not m or re.search(r"\bits?\b|\btarget\b|~ or\b|\ban? \w+ (?:card|creature)\b", m[1]):
        return effect
    if re.search(
        r"(?i)\b(?:the top|cards? from|chooses?|create|search|reveal|exile|for each)\b", m[1]
    ):
        return effect  # That is one of these.
    if len(paid) != 1 or "that" in m[3]:
        raise Refused("what is it")
    return f"{m[1]}the {next(iter(paid))} {m[2]}{m[3]}"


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
            has: list[str] = []
            for line in inside:
                if e := re.fullmatch(rf"When ~ becomes level {m[2]}, (.+)", line, re.S):
                    now = f"BecomesLevel(what: [This], n: {m[2]})"
                    has += p.attempt(line, lambda e=e, now=now: [when(p, now, e[1])])  # type: ignore[misc]
                else:
                    has += p.abilities(line, False, False)
            level = f"only_if: Compare(Level(This), Ge, N({m[2]}))"
            # The engine takes static abilities that an object gives itself at two levels for the
            # same one, so only the first of these levels is written as giving them.
            given = "Gain([Static(" in str(out)
            itself = [given and a.startswith("Static(") and "only_if: " not in a for a in has]
            out += [
                a.replace("Static(", f"Static({level}, ", 1)
                for a, x in zip(has, itself, strict=True)
                if x
            ]
            if left := [a for a, x in zip(has, itself, strict=True) if not x]:
                out.append(f"Static(what: [This], {level}, does: [Gain({listing(left)})])")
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
        EXILED,
        f"Move(what: {GONE}, to: Battlefield, under: {under}, transformed: true)",
    ]


@rule(r"flip ~")
def flip(t: Text, m: re.Match[str]) -> list[str]:
    return ["Flip(This)"]


@rule(r"(.+) becomes? (un)?prepared")
def prepared(t: Text, m: re.Match[str]) -> list[str]:
    return [f"{'Unprepare' if m[2] else 'Prepare'}({t.thing(m[1])})"]


# ---- What chapters and other lines of these cards often say ----


def gained_text(t: Text, text: str) -> list[str]:
    """`flying and "Whenever this creature attacks, draw a card."`"""
    m = re.fullmatch(r'(?:([a-z ,]+?),? and )?"([^"]+)"(?: and "([^"]+)")?', text)
    if not m:
        raise Refused(f"quotation {text!r}")
    out = [k for w in words(m[1]) for k in t.cards.keyword(w)] if m[1] else []
    return out + [a for q in (m[2], m[3]) if q for a in quoted(t, q)]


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


@rule(
    r"([^.]+?), where X is ([^.]+?)(, (?:and|then) (?:exile|put|reveal|then) (?:them|it|those cards)\b[^.]*)"
)
def where_x_and_then(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[1]}{m[3]}, where X is {m[2]}")


@rule(r"(.+?), where X is ([^.]+)(\. (?:It's still a land|They're still lands))?")
def where_any_x(t: Text, m: re.Match[str]) -> list[str]:
    """Anything with an X that isn't in the cost."""
    if t.has_x or ". " in m[1] or not re.search(r"\bX\b", m[1]):
        raise Refused(m[0])
    value = t.value(m[2])
    before = len(t.targets)
    t.has_x = True
    found = t.effects(f"{m[1]}{m[3] or ''}.")
    if "Delayed(" in str(found):
        raise Refused("when X is worked out")
    t.has_x = t.used_x = False
    t.notes["X of"] = value
    x = r'(?<![\w"{])X(?![\w"}])'
    if value != "X":
        # What is paid as something resolves: "unless its controller pays {X}".
        found = [s.replace('cost: [Mana("{X}")]', f"cost: [Generic({value})]")
                 if s.startswith("MayPay(") else s for s in found]  # fmt: skip
        if "{X}" in str(found) or "{X}" in str(t.targets[before:]):
            raise Refused(m[0])
    t.targets[before:] = [re.sub(x, value, s) for s in t.targets[before:]]
    often = sum(bool(re.search(x, s)) for s in found) > 1
    if (often or "Stored(" in value) and any(
        re.search(r"Reflexive\(|Delayed\(", s) and re.search(x, s) for s in found
    ):
        raise Refused(m[0])  # A number that is kept isn't known to what triggers later.
    if often and not value.startswith("Stored("):
        # The first of these effects could change what is counted.
        slot = t.new_slot()
        return [
            f'Remember(slot: "{slot}", value: {value})',
            *(re.sub(x, f'Stored("{slot}")', s) for s in found),
        ]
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
    r"(?: named ([A-Z](?:(?!, then | that's )[^\".])+?))?"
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
    # "Named Kobolds of Kher Keep", on Kher Keep.
    called = m[10].replace("~", t.cards.name) if m[10] else None
    parts = [f'name: "{called}"'] if called else []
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
    return t.excepted(text)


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
def becomes_creature(t: Text, m: re.Match[str]) -> list[str]:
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
#: Several permanents do something at the same time: "them" are all of these.
AT_ONCE = re.compile(
    r"one or more (?:(?:other|another|attacking|nontoken|tapped) )*(?:[a-z]+s|[A-Z][a-z]+s?)"
    r"(?: (?:you|an opponent|your opponents|a player) controls?)?"
    r" (?:enter(?: the battlefield)?|attack(?: .+)?|deal (?:combat )?damage to a player|(?P<gone>die))"
)
#: What is done to cards and permanents, and how it is said that it was.
DOING = {"discard": "discarded", "sacrifice": "sacrificed", "destroy": "destroyed", "mill": "milled",
         "draw": "drawn"}  # fmt: skip


def done_twice(text: str) -> str:
    """ "Discard a card, then discard a card at random. For each card discarded this way": that is
    about both, but only what the last effect did would be known."""
    parts = re.split(r"\. |, then |,? and ", re.sub(r'"[^"]*"', "", text))
    for word, done in DOING.items():
        does = re.compile(rf"\b{word}s?\b", re.I)
        asks = re.compile(rf"\b(?:{done}|{word}s?)\b.* this way\b", re.I)
        at = next((i for i, p in enumerate(parts) if asks.search(p)), 0)
        # What is done instead of something isn't done after it.
        first = max(
            (i for i, p in enumerate(parts[:at]) if re.search(r"\binstead\b", p)), default=0
        )
        if sum(bool(does.search(p)) for p in parts[first:at] if " this way" not in p) > 1:
            return done
    return ""


REFERS = r"\b(?:it|its|that|those|them|they|this way)\b"


def reflexive(t: Text, text: str) -> str:
    if t.targets or re.search(r"\b(?:those|them|they|this way)\b", text):
        raise Refused(f"what it is about: {text!r}")
    if re.search(REFERS, text) and not clear_it(text[:1].upper() + text[1:]):
        raise Refused(f"what it is about: {text!r}")
    body = Text(t.cards).body(text + ".")
    if not (told := set(re.findall(r'Stored\("([^"]+)"\)', body))):
        return f"Reflexive(body: {body})"
    # Numbers aren't kept for what triggers, but X is.
    slot = told.pop()
    now = f'Stored("{slot}")'
    if told or re.search(r"\bX\b", body) or f'"{slot}"' in body.replace(now, ""):
        raise Refused(f"which number: {text!r}")
    return f"Reflexive(body: {body.replace(now, 'X')}, x: {now})"


def own_cost(t: Text, text: str) -> list[str]:
    paid, zone = t.cost(text[:1].upper() + text[1:])
    if zone != "Battlefield" or re.search(r"\bX\b", str(paid)):
        raise Refused(text)
    return paid


@rule(r"if ([^.]+?), ([^.]+)\. Otherwise, (.+)")
def otherwise(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\. ", m[3]):
        # What comes next is done in either case: "Otherwise, put it into your hand. Then shuffle."
        raise Refused("where the other case ends")
    cond = t.condition(m[1])
    other = t.copy()
    then, or_else = t.effects(m[2] + "."), other.effects(m[3] + ".")
    if t.targets != other.targets:
        raise Refused("targets that depend on something")
    # "You may do this if ... Otherwise, ...": the other is done also by who chooses not to.
    if re.search(r"\b[Yy]ou may [^.]+ if [^.]+\. Otherwise, ", t.cards.about):
        if len(then) != 1 or not (may := re.fullmatch(r"May\((then: \[.+\])\)", then[0])):
            raise Refused(m[0])
        then = [f"May({may[1]}, or_else: {listing(or_else)})"]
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


#: Where milled and discarded cards are found: wherever they went instead, if that is public.
#: [CR 400.7j, 701.17c]
MILLED_TO = "OneOf([In(Graveyard), In(Exile)])"


def about_it(t: Text, sentence: str, slot: str) -> str:
    """What is said of something that an effect has just put onto the battlefield."""
    s = sentence[:1].lower() + sentence[1:]
    it = f'Slot("{slot}")'
    if m := re.fullmatch(rf"(?:{IT}|they) gains? ([a-z ,]+?)( until end of turn)?", s):
        until = "" if m[2] else ", until: Forever"
        return f"Lasting(what: {it}, does: [Gain({gained(t, m[1])})]{until})"
    if m := re.fullmatch(rf"sacrifice ({IT}) at the beginning of the next end step", s):
        # As many as there are, not one of them: "a token" can have become two. [CR 614.1a]
        effect = f"Sacrifice(who: You, what: [Among({it})], count: N(1000))"
        return f"Delayed(ability: ({NEXT_END}, body: (effects: [{effect}])))"
    if re.fullmatch(rf"exile {IT} at the beginning of the next end step", s):
        return f"Delayed(ability: ({NEXT_END}, body: (effects: [Move(what: {it}, to: Exile)])))"
    if m := re.fullmatch(rf"put ({NUM}) ({COUNTERS}) counters? on {IT}", s):
        if m[1] == "X":
            t.x()
        return f'PutCounters(kind: "{m[2]}"{count(m[1])}, on: {it})'
    if m := re.fullmatch(rf"{IT} is an? (.+) in addition to its other types", s):
        return f"Lasting(what: {it}, does: {listing(becoming(t, m[1]))}, until: Forever)"
    if m := re.fullmatch(
        r"(?:(?:it's|(?:that|each of those) \w+ is) (?=an? )|they're )([^\".]+)", s
    ):
        # From now on: "it becomes a Zombie in addition to its other types".
        state = t.copy()
        state.known_as["it"], state.unclear, before = it, False, len(t.targets)
        kind = m[1]
        if s.startswith("they"):
            # "Black Zombies in addition to their other types", said of each of them.
            kind = "a " + re.sub(r"(\w)s(?= in addition |$)", r"\1", kind, count=1)
            kind = kind.replace(" their ", " its ")
        found = state.clause(f"it becomes {kind}")
        if (
            len(found) == 1
            and found[0].startswith(f"Lasting(what: {it}, ")
            and (len(state.targets) == before and found[0].endswith(", until: Forever)"))
        ):
            return found[0]
    raise Refused(f"clause {sentence!r}")


@rule(r"((?:create|return|put|you may put) [^.]+(?:\.\")?[^.]*)\. (.+)")
def then_it(t: Text, m: re.Match[str]) -> list[str]:
    """Something enters, and then more happens to it."""
    first = t.clause(m[1])
    entered = [i for i, e in enumerate(first) if e.startswith("Create(") or "to: Battlefield" in e]
    if entered != [len(first) - 1] or first[-1].startswith(("May(", "If(")):
        raise Refused(m[0])
    later = ""
    if first[-1].startswith("Delayed("):
        # The rest is for then as well: what is done to what will have entered only then.
        inner = re.fullmatch(
            r"(Delayed\(.*body: \(effects: \[)(Move\([^\[\]]*\))(\]\)\)\))", first[-1]
        )
        if not inner:
            raise Refused(m[0])
        later, first[-1], end = inner[1], inner[2], inner[3]
    old = re.search(r', slot: "([^"]+)"\)$', first[-1])
    slot = old[1] if old else t.new_slot()
    if not old:
        first[-1] = slotted(first[-1], slot)
    more = [about_it(t, s, slot) for s in re.split(r"\. ", m[2].rstrip("."))]
    is_a = rf'Lasting\(what: Slot\("{slot}"\), does: (.+), until: Forever\)'
    if "face_down: ()" in first[-1] and (being := re.fullmatch(is_a, more[0])):
        # What it is as long as it is face down, and no longer. [CR 708.2]
        first[-1] = first[-1].replace("face_down: ()", f"face_down: (being: {being[1]})")
        more = more[1:]
    if later:
        return [*first[:-1], f"{later}{', '.join([first[-1], *more])}{end}"]
    return first + more


@rule(
    rf"tap (.*target [^.]+?)(?: and|, then|\. Then|\.) [Pp]ut ({NUM}) stun counters? on (?:it|that creature|each of them|them)"
)
def stun(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    return [f"Tap({what})", f'PutCounters(kind: "stun"{count(m[2])}, on: {what})']


@rule(rf"put ({NUM}) ({COUNTERS}) counters? on each of (.*target .+)")
def counters_on_each(t: Text, m: re.Match[str]) -> list[str]:
    return [f'PutCounters(kind: "{m[2]}"{count(m[1])}, on: {t.thing(m[3])})']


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
def both_draw(t: Text, m: re.Match[str]) -> list[str]:
    who = f"Each([You, {t.target('target opponent')}])"
    if d := re.fullmatch(rf"draw ({NUM}) cards?", m[1]):
        return [f"Draw(who: {who}{count(d[1])})"]
    if (d := re.fullmatch(rf"create ({NUM}) (\w+) tokens?", m[1])) and d[2] in PREDEFINED:
        c = count(d[1]).removeprefix(", ")
        return [f"Create(who: {who}, {c + ', ' if c else ''}token: Named({d[2]}))"]
    raise Refused(m[0])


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
    return [EXILED, f"Move(what: {GONE}, to: Battlefield, under: You)"]


@rule(r"(double) the power and toughness of (.+?) until end of turn")
def double_all(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Lasting(what: {t.thing(m[2])}, does: [Multiply(power: 2, toughness: 2)])"]


LAYOUTS = {"transform": "Back", "modal_dfc": "Modal", "adventure": "Adventure", "split": "Split",
           "flip": "Flip", "prepare": "Prepare"}  # fmt: skip
LETTERS = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green"}


#: Paragraphs that say what happens as cards are drafted. They do nothing in a game: what they had a
#: player note is given with the deck. [CR 905.2, 905.2b, 905.2c]
IN_A_DRAFT = (
    r"(?:Draft this card face up|Reveal this card as you draft it|As you draft a (?:creature )?card, you may|"
    r"During the draft, you may|Instead of drafting a card from a booster pack, you may|"
    r"As long as this card is face up during the draft, you|Immediately after the draft, you may|"
    r"Each player passes the last card from each booster pack)\b"
)


@dataclass
class Draft:
    """A definition with TODO1, TODO2 and so on for what isn't understood."""

    ron: str
    #: Those lines, each with the reason.
    holes: list[tuple[str, str]]


#: Where the short name of a card isn't the card: "a Jace planeswalker", "a token named Ajani's
#: Pridemate", "empower Jace 2".
OTHER_USE = (
    r"(?<!\ba )(?<!\ban )(?<!\bnon-)(?<!named )(?<!reate )(?<!mpower )(?<!other )",
    r"(?! planeswalker)",
)


#: "X can't be 0" is about what is paid, wherever it is said. [CR 107.3a]
NOT_ZERO = re.compile(r"(?<=\.) X can't be 0\.")


#: The cards that are known by one of these, of which only those in exile matter.
STILL_THERE = re.compile(
    r'Those\(((?:Linked|Slot)\("[^"]*"\)|Now\((?:(?:Slot|Linked)\("[^"]*"\)|Target\(\d+\)|This)\)|'
    r"Target\(\d+\)), \[In\(Exile\)"
)


class Parser(Card):
    """Needs to know all subtypes, to tell Elves from Merfolk."""

    subtypes: set[str]

    def __init__(self, subtypes: Iterable[str]) -> None:
        super().__init__()
        self.__dict__["subtypes"] = {*subtypes, *TOKEN_ONLY}
        self.holes: list[tuple[str, str]] | None = None
        #: The text that is being read, for what one ability says about another.
        self.about = ""
        #: The card speaks of itself within quotation marks, where "~" is something else.
        self.itself_quoted = False
        #: Of the card that is being read: its name, and whether there is an X that is announced
        #: as it is cast, or as it is turned face up.
        self.name = ""
        #: The front face has an ability that keeps which cards it exiled.
        self.exiles_first = False
        #: The back face asks for what the front exiled, whether the front does so or not.
        self.back_asks = False
        #: Why the rule for a line that looks like this one didn't take it.
        self.why: Refused | None = None
        #: Of a card that melds: the name of the other one.
        self.melds_with: str | None = None
        self.card_x = self.morph_x = False
        #: Whether a rule for a line has used the X that the card is cast for.
        self.x_said = False

    # ---- Keywords ----

    def keyword(self, text: str) -> list[str]:
        low = text.strip().lower()
        if low in PLAIN:
            return [f"Keyword({PLAIN[low]})"]
        if (m := re.fullmatch(r"([a-z ]+?) (\d+)", low)) and m[1] in WITH_NUMBER:
            return [f"Named(word: {WITH_NUMBER[m[1]]}, n: N({m[2]}))"]
        if m := re.fullmatch(r"([A-Za-z -]+?)(?: ((?:\{[^}]+\})+)|—(.+))", text.strip()):
            word = m[1].lower()
            # An X of a spell or of a morph cost is one that the rest of the card asks for.
            asked = self.card_x and word in OF_SPELLS.split("|") or self.morph_x and word in MORPHS
            if "{X}" in (m[2] or "") and not asked:
                raise Refused(text)
            if m[2] or word in WITH_COST or word in MORPHS:
                many = word == "cumulative upkeep"
                cost = [f'Mana("{m[2]}")'] if m[2] else self.words_cost(m[3], many)
                if word in WITH_COST:
                    return [f"Named(word: {WITH_COST[word]}, cost: {listing(cost)})"]
                if word in MORPHS:
                    return [f"Morph(cost: {listing(cost)}{MORPHS[word]})"]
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
            as_written = re.split(r",? and from |, from ", text.strip().partition(" from ")[2])
            for q, written in zip(re.split(r",? and from |, from ", m[2]), as_written, strict=True):
                if q in COLORS:
                    qualities.append(f"Color({COLORS[q]})")
                elif q.removesuffix("s") in TYPES and word == "Protection":
                    qualities.append(TYPES[q.removesuffix("s")])
                elif q.capitalize().removesuffix("s") in self.subtypes and word == "Protection":
                    qualities.append(f'Subtype("{q.capitalize().removesuffix("s")}")')
                else:
                    qualities += other_quality(written, text, self)
            if qualities == [""]:
                return [f"Named(word: {word})"]
            return [f"Named(word: {word}, what: [{q}])" for q in qualities]
        if low.endswith("walk"):
            kind = low.removesuffix("walk").title()
            if kind in ("Plains", "Island", "Swamp", "Mountain", "Forest", "Desert"):
                return [f'Landwalk([Subtype("{kind}")])']
        if low == "affinity for artifacts":
            return ["Named(word: Affinity, what: [Type(Artifact)])"]
        for m, f in KEYWORDS_FITTING.fits(text.strip()):
            return f(self, m)
        raise Refused(f"keyword {text!r}")

    def words_cost(self, text: str, each_turn: bool = False) -> list[str]:
        """What is written after a dash: "Ward—Pay 2 life"."""
        if each_turn and (once := upkeep_cost(text.rstrip("."))):
            return once
        found, zone = Text(self).cost(text.rstrip("."))
        if zone != "Battlefield" or "Loyalty" in str(found):
            raise Refused(text)
        if "count: X" in str(found) and not self.card_x:
            raise Refused("X means nothing")
        return found

    def keywords(self, line: str) -> list[str]:
        if "—" in line:
            return self.keyword(line)
        out: list[str] = []
        for part in re.split(r"[,;] (?!(?:and )?from)", line):
            out += self.keyword(part)
        return out

    # ---- Lines ----

    def activated(self, line: str) -> list[str]:
        cost, _, effect = line.partition(": ")
        if '"' in cost or not effect:
            raise Refused(line)
        # Wherever it says so, it is about the cost. [CR 107.3a]
        effect, some_x = NOT_ZERO.subn("", effect)
        t = Text(self)
        if modes := re.fullmatch(r"(Choose [^.]+\.) (Activate [^\n]+)\n(.+)", effect, re.S):
            _, extra = limits(t, f"{modes[1]} {modes[2]}")
            effect = f"{modes[1]}\n{modes[3]}"
        else:
            effect, extra = limits(t, effect)
        paid, zone = t.cost(cost)
        if t.works_in:
            if zone not in ("Battlefield", t.works_in):
                raise Refused(line)
            zone = t.works_in
        t.paid_for = paid_things(paid)
        if some_x and not re.search(r"\bX\b", str(paid)):
            raise Refused("X means nothing")
        if some_x:
            paid.append("XIs(Ge, N(1))")
        if there := re.fullmatch(
            r"Put this card from your hand onto the battlefield( tapped)?( and attacking)?\.",
            effect,
        ):
            how = ", tapped: true" if there[1] else ""
            how += ", combat: Some(Attacking())" if there[2] else ""
            effect, zone = f"!(effects: [Move(what: This, to: Battlefield{how})])", "Hand"
        elif effect.startswith("Put this card from exile onto the battlefield"):
            zone = "Exile"
        elif BURIED.search(re.sub(r"\"[^\"]*\"", "", effect)) and zone == "Battlefield":
            if re.search(r"\b(?:Tap|Untap|This)\b", str(paid)):
                raise Refused(effect)  # It would have to be somewhere else for that.
            effect = t.from_graveyard(effect)
            zone = "Graveyard"
        elif (
            effect == "Put ~ onto the battlefield from the command zone." and zone == "Battlefield"
        ):
            effect, zone = "Put ~ onto the battlefield.", "Command"
        from_there = r'[Ss]huffle this card into your library from your graveyard|"[^"]*"'
        # Only this says where it is by then.
        both_ = re.match(
            r"Return this card and [^.]*target [^.]* card from your graveyard ", effect
        )
        # One that is exiled to pay for this is there as this resolves.
        gone = "Exile(what: [This])" in paid and effect.endswith(
            "return this card to the battlefield."
        )
        if (
            zone != "Exile"
            and not gone
            and "until this card is cast from exile" not in effect
            and "this card" in re.sub(from_there, "", effect[both_.end() :] if both_ else effect)
        ):
            raise Refused(effect)
        if both_ and zone == "Battlefield":
            zone = "Graveyard"
        others = re.search(
            r"(?:Sacrifice|Discard|Exile|Tap|Return|Reveal) (?!~|this card|enchanted)", cost
        )
        unnamed = others and not clear_it(effect)
        if unnamed:
            effect = not_paid(effect, t.paid_for)
        itself = "~" in cost or "this card" in cost
        first_named = re.search(r"\b(?:its?|that)\b|~|\n", effect)
        named = first_named and first_named[0] == "~"
        t.it = "This" if "~" in cost or effect.startswith("It ") or (others and named) else None
        if effect.startswith("It ") and not itself:
            raise Refused("what is it")
        if unnamed and not named:
            # It isn't this object, and what it was paid with has a name of its own.
            t.it = None
        # What was sacrificed as a cost isn't there to be moved.
        t.moved = bool(re.search(r"(?:Sacrifice|Exile) ~|sacrifice it|this card", cost))
        if effect.startswith("!"):
            body = effect[1:]
        else:
            body = t.modal(*split_modes(effect)) if "\n" in effect else t.body(effect)
        where = "" if zone == "Battlefield" else f"zone: {zone}, "
        if t.removed and not re.search(r"\bX\b", body):
            if not t.all_removed:
                raise Refused("how many were removed")
        elif t.all_removed:
            extra += f'x: Counters("{t.removed}", This), x_as_paid: true, '
        return [f"Activated(cost: {with_slots(listing(paid), body)}, {where}{extra}body: {body})"]

    @open_to_more
    def static(self, line: str) -> list[str]:
        """Of a permanent."""
        if (found := paid_line(self, line)) is not None:
            return found
        t = Text(self)
        s = line.removesuffix(".") if not line.endswith('."') else line
        if (found := kicked_static(self, s)) is not None:
            return found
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
        if m := re.fullmatch(
            r"(.*?)[Ss]pells(?: you cast)? (of the chosen (?:type|color))(?: you cast)? "
            r"cost (\{\d+\}) (less|more) to cast", s
        ):  # fmt: skip
            these = t.spell_cast(f"a {m[1][:1].lower()}{m[1][1:]}spell {m[2]}")
            yours = "cast_by: You, " if "you cast" in s else ""
            by = f'Less(mana: "{m[3]}")' if m[4] == "less" else f'More([Mana("{m[3]}")])'
            return [f"CostChange(of: Spells({yours}what: {listing(these)}), by: {by})"]
        if m := re.fullmatch(r"(.*?)[Ss]pells you cast cost (\{\d+\}) less to cast", s):
            kind = m[1].strip()
            if kind and kind.partition(" ")[0] not in self.subtypes:
                kind = kind[:1].lower() + kind[1:]
            what = t.noun(kind, card=True) if kind else []
            w = f", what: {listing(what)}" if what else ""
            return [f'CostChange(of: Spells(cast_by: You{w}), by: Less(mana: "{m[2]}"))']
        return given_static(self, line)

    def instead_of_drawing(self, m: re.Match[str], cond: str) -> str:
        """ "If you would draw a card while you have no cards in hand, draw two cards instead"."""
        if m[3]:
            if cond:
                raise Refused(m[0])
            cond = f"only_if: {Text(self).condition(m[3])}, "
        what = m[4].removesuffix(" instead")
        if what == m[4] or (m[2] and m[1] != "a card"):
            raise Refused(m[0])
        if m[1] != "a card":
            if what != "you draw that many cards plus one":
                raise Refused(m[0])
            does = "Draw(who: You, count: Sum([TriggeringAmount, N(1)]))"
            return f"Replace(would: DrawCards(who: You, at_least: 1), {cond}does: [Do([{does}])])"
        may = "may: true, " if what.startswith("you may ") else ""
        effects = Text(self).effects(what.removeprefix("you may ") + ".")
        first = ", but_first: true" if m[2] else ""
        return f"Replace(would: Draw(who: You{first}), {cond}{may}does: [Do({listing(effects)})])"

    def any_kind(self, line: str) -> list[str] | None:
        """What a spell can say as well as a permanent."""
        s = line.removesuffix(".")
        if s == "this spell can't be countered":
            return ["Cant(what: BeCountered([This]))"]
        if (found_forecast := forecast(self, line)) is not None:
            return found_forecast
        # The others are known by what was done rather than by "its additional cost".
        if m := re.fullmatch(r"as an additional cost to cast this spell, you may ([^.]+)", s):
            found, zone = Text(self).cost(m[1][:1].upper() + m[1][1:])
            if zone != "Battlefield" or re.search(r"\bX\b", str(found)):
                raise Refused(line)
            return [f'OptionalCost(name: "extra", cost: {listing(found)})']
        if m := re.fullmatch(
            r"as an additional cost to cast this spell, (?!choose a number )([^.]+)", s
        ):
            found, zone = Text(self, has_x=self.card_x).cost(m[1][:1].upper() + m[1][1:])
            if zone != "Battlefield":
                raise Refused(line)
            self.additional += found
            return [f"AdditionalCost({listing(found)})"]
        if m := re.fullmatch(
            rf"this spell costs ({MANA}) more to cast for each target beyond the first", s
        ):
            return [
                f'CostChange(of: This, by: More([Mana("{m[1]}")]), times: Sum([Targets, N(-1)]))'
            ]
        return None

    # ---- Cards ----

    def card(self, c: Json) -> str:
        """The definition of a card, given as Scryfall has it, in RON."""
        # `Those` asks each one where it was last: what has left exile would still count.
        return STILL_THERE.sub(r"All([In(Exile), Among(\1)", self.whole_card(c))

    def whole_card(self, c: Json) -> str:
        self.exiles_first = False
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
        if c["layout"] == "meld":
            return self.meld(c)
        kind = LAYOUTS.get(c["layout"])
        if kind is None or len(c.get("card_faces", [])) != 2:
            raise Refused(f"layout {c['layout']}")
        first, second = c["card_faces"]
        if second["type_line"].endswith("Omen"):
            kind = "Omen"
        if first["type_line"].endswith("Room"):
            kind = "Room"
        # An ability of one face can be linked to one of the other. [CR 607.1b]
        self.back_asks = kind == "Back" and "exiled with " in second.get("oracle_text", "")
        try:
            front = self.face(first)
        finally:
            self.back_asks = False
        # What the front exiled is still exiled with it when the back is up. [CR 712.15]
        self.exiles_first &= kind == "Back"
        return f"({front}, other: {kind}({self.face(second)}))"

    def meld(self, c: Json) -> str:
        """One of two that meld. The one that says how also says what becomes of them."""
        if "meld" not in c:
            raise Refused("what it melds with isn't known")
        other, result = c["meld"]["with"], c["meld"]["into"]
        self.melds_with = other
        try:
            # The name of what they become can begin like that of this card.
            into = f" into {result['name']}." if result else "."
            text = c["oracle_text"].replace(f"meld them{into}", "meld them.")
            face = self.face(c | {"oracle_text": text})
        finally:
            self.melds_with = None
        into = f", into: ({self.face(result)})" if result else ""
        return f'({face}, other: Meld(with: "{other}"{into}))'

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
        defined: list[tuple[int, str, str]] = []
        stats = (
            ("loyalty",) if "Spacecraft" in names else ("power", "toughness", "loyalty", "defense")
        )
        announced = c.get("loyalty") == "X"
        for stat in stats:
            if (v := c.get(stat)) is not None:
                if announced and stat == "loyalty":
                    v = "0"  # It enters with X counters, see below. [CR 306.5b]
                if not re.fullmatch(r"-?\d+", v):
                    # An ability says what it is. Without that, the asterisk is 0. [CR 208.2]
                    star = stat in ("power", "toughness") and STAR.fullmatch(v)
                    if star:
                        defined.append((len(parts), stat, v))
                        v = star[1] or star[2] or "0"
                    else:
                        v = self.hole(f"{stat} {v}", Refused(f"{stat} {v}"))
                parts.append(f"{stat}: {v}")
        spell = bool({"Instant", "Sorcery"} & set(types))
        text, has_x = self.clean(c), "{X}" in c.get("mana_cost", "")
        if announced:
            text += "\n~ enters with X loyalty counters on it."
        self.about = text
        if re.search(r"^LEVEL \d", text, re.M):
            abilities = leveler(self, text)
        elif FRAMES & set(names):
            abilities = framed(self, c, names, text, has_x)
        else:
            abilities = self.abilities(text, spell, has_x)
        # In a draft, a face without gaps is as it will be.
        if self.holes is None or not any("TODO" in a for a in abilities):
            for f in OF_FACE:
                abilities = f(self, abilities)
        for at, stat, v in defined:
            says = rf"(?:Defines\(|Replace\(would: Enter\().*\bBase\([^\n]*\b{stat}: "
            if not any(re.match(says, a) for a in abilities):
                parts[at] = f"{stat}: {self.hole(f'{stat} {v}', Refused(f'{stat} {v}'))}"
        if abilities:
            parts.append(f"abilities: {listing([not_each(a) for a in abilities])}")
        return ", ".join(parts)

    def short_names(self, name: str, walker: bool) -> list[tuple[str, str]]:
        """What else a legendary card may call itself, the longest first: "Mirri" of "Mirri the
        Cursed", "Captain Archer" of "Captain Jonathan Archer", each with the pattern for where that is what
        it means. [CR 201.5c]"""
        first, comma, _ = name.partition(",")
        said = first.split(" ")
        # As far as it is a name: "Rosie Cotton" of "Rosie Cotton of South Lane".
        n = next((i for i, w in enumerate(said) if w[:1].islower()), len(said))
        out = [" ".join(said[:i]) for i in range(n, 0, -1)]
        if n > 2:
            out.append(f"{said[0]} {said[n - 1]}")
        words = {name, first, "The", "Space", *self.subtypes, *(k.capitalize() for k in PLAIN)}
        # The type of a planeswalker is its name as well.
        words -= {said[0]} & set(self.subtypes) if walker and len(said) > 1 else set()
        # Not the beginning of another name.
        more = r"(?! (?:(?:of|the|and) )?(?:the )?[A-Z])"
        before, after = OTHER_USE
        short = [(x, f"{before}{re.escape(x)}{more}{after}") for x in out if x not in words]
        return [(first, f"{before}{re.escape(first)}{after}"), *short] if comma else short

    def clean(self, c: Json) -> str:
        """Its text without what means nothing, and with "~" for itself."""
        text = re.sub(r" ?\([^)]*\)", "", c["oracle_text"])
        text = "\n".join(x for x in text.split("\n") if not re.match(IN_A_DRAFT, x))
        self.name = c["name"].replace('"', '\\"')
        if c["name"] not in VERB_NAMES:
            text = replace_name(text, c["name"], "~")
        if c["name"].endswith("!"):  # "Exile Blood for the Blood God!" has no full stop.
            text = re.sub(r"~$", "~.", text, flags=re.M)
        names = [(c["name"], "")]
        if "Legendary" in c["type_line"]:
            names += self.short_names(c["name"], "Planeswalker" in c["type_line"])
        for name, called in names:
            # In quotation marks it isn't what has the ability, so that is left as it is.
            if called and name in text:
                text = re.sub(rf'"[^"]*"|(?<![\w-]){called}(?![\w-])',
                              lambda m: m[0] if m[0].startswith('"') else "~", text)  # fmt: skip
            if " and " in name:  # "Whenever Aang and La attack".
                text = re.sub(r"~ (attack|enter|leave|block)\b", r"~ \1s", text)
        if "," not in c["name"] and re.match(r"Legendary .*Creature", c["type_line"]):
            # "Crovax the Cursed" is called "Crovax". [CR 201.5c]
            first = c["name"].partition(" ")[0]
            other = first in self.subtypes or first == "The" or "'" in first
            if first in text and not other:
                called = rf"(?<!named )(?<![\w-]){re.escape(first)}(?![\w-]| the | [A-Z])"
                text = re.sub(rf'"[^"]*"|{called}',
                              lambda m: m[0] if m[0].startswith('"') else "~", text)  # fmt: skip
        text = QUOTE.sub(lambda m: m[0].replace("~", GIVER), text)
        # "The flashback cost is equal to its mana cost."
        text = re.sub(
            r"((?:gains?|has|have) (\w+))( until end of turn)?\. The \2 cost is equal to (?:its|that "
            r"card's|the card's) mana cost( plus [^.]+)?(?=\.)",
            r"\1 =\4\3", text,
        )  # fmt: skip
        kind = r"creature|land|artifact|enchantment|Aura|Equipment|Vehicle|permanent|planeswalker"
        quotes = re.sub(r"\bcards? named ~", "", " ".join(re.findall(r'"([^"]*)"', text)))
        self.itself_quoted = bool(re.search(r"~|this (?:Aura|Equipment|enchantment)\b", quotes))
        kind += r"|Saga|Class|Case|Room|Spacecraft|Planet|Siege|battle"
        text = re.sub(rf"\b[Tt]his (?:{kind})\b", "~", text)
        if "Legendary" in c["type_line"]:
            # He and she are always the card itself.
            text = re.sub(r"\b(?:his|her) (owner|other types)", r"its \1", text)
            text = re.sub(r"\b(?:his|her) (power|toughness|mana value|loyalty)\b", r"~'s \1", text)
            text = re.sub(r"\b(?:his|her) (loyalty abilities)\b", r"~'s \1", text)
            text = re.sub(r"\b(?:[Hh]e|[Ss]he)'s\b", "~ is", text)
            text = re.sub(r"\b(?:[Hh]e|[Ss]he|him|her|himself|herself)\b(?!')", "~", text)
            text = re.sub(r"(~ (?:has|enters with) [^.,]*?counters?) on ~", r"\1 on it", text)
        # Not the spell that made it trigger.
        text = text.replace(
            "if ~ is an enchantment, it becomes", "if ~ is an enchantment, ~ becomes"
        )
        return text.strip()

    def chosen_entering(self) -> list[str]:
        """What the card has somebody choose as it enters, or is turned face up: "color"."""
        found = re.findall(
            r"^(?:~ enters tapped\. )?As (?:~|it) enters(?: or is turned face up)?, "
            r"choose an? ((?:creature |basic land |land )?type|color)\b", self.about, re.M
        )  # fmt: skip
        # "Choose black or red", "choose Island or Swamp": one of those named.
        one = r"^As ~ enters, choose (?:([A-Z]\w+)|(?:white|blue|black|red|green))(?:, [\w, ]+?,)? or \w+\."
        found += ["type" if m[1] else "color" for m in re.finditer(one, self.about, re.M)]
        return found

    def special(self, line: str) -> list[str] | None:
        for m, f in LINES_FITTING.fits(line):
            try:
                return f(self, m)
            except Refused as e:
                # What says less may be read as something that is said more often.
                self.why = self.why or e
        return None

    def inner(self, text: str) -> list[str]:
        """The abilities in a text within the text."""
        before = self.about, self.holes
        self.about, self.holes = text, None
        try:
            return self.abilities(text, spell=False, has_x=False)
        finally:
            self.about, self.holes = before

    def abilities(self, text: str, spell: bool, has_x: bool) -> list[str]:
        lines = lines_of(text)
        out: list[str] = []
        said: list[str] = []
        used_x, at = False, 0
        self.card_x = has_x = has_x or bool(WITH_X.search(text))
        self.morph_x = bool(re.search(r"^(?:Morph|Megamorph|Disguise) \S*\{X\}", text, re.M))
        turned_x = self.x_said = False
        self.additional: list[str] = []
        for line in lines:
            before = len(out)
            self.why = None
            try:
                word, dash, rest = line.partition(" — ")
                if dash and is_name(word) and re.match(r"[A-Z{~+−-]", rest):
                    line = rest
                low = line[:1].lower() + line[1:]
                if (found := self.any_kind(low)) is not None:
                    out += found
                    continue
                if (found := self.special(line)) is not None:
                    out += found
                    continue
                dashed = line.count("—") == 1 and " — " not in line and '"' not in line
                if not line.endswith((".", '"')) or dashed:
                    try:
                        out += self.keywords(line)
                        continue
                    except Refused:
                        if (
                            not line.endswith((".", '."'))
                            and "\n" not in line
                            and not low.startswith("enchant ")
                        ):
                            raise
                if spell and re.match(r"When you (?:cast this spell|cycle this card), ", line):
                    out.append(Text(self).trigger(line))
                elif spell and (found := elsewhere(self, line)) is not None:
                    out += found
                elif spell:
                    if said and re.match(r"(?:If|You may) [^.]+ instead\b", line):
                        said[-1] += " " + line
                        continue
                    line, some_x = NOT_ZERO.subn("", line)
                    if some_x:
                        if not has_x:
                            raise Refused("X means nothing")
                        out.append("AdditionalCost([XIs(Ge, N(1))])")
                    if not said:
                        at = len(out)
                    said.append(line)
                elif re.match(r"(?:When|Whenever|At) ", line):
                    # Only X of a spell or of a cost is known here.
                    # [CR 107.3m, 702.37f]
                    entered = has_x and line.startswith("When ~ enters, ") and "where X" not in line
                    turned = self.morph_x and line.startswith("When ~ is turned face up, ")
                    cast = has_x and re.match(r"When you cast this spell, (?!.*where X)", line)
                    out.append(Text(self, has_x=bool(entered or turned or cast)).trigger(line))
                    if cast:  # That is the spell's. [CR 107.3i]
                        out[-1] = re.sub(r'(?<![\w"{])X(?![\w"}])', "XOf(This)", out[-1])
                    if re.search(r"\bX\b", out[-1]):
                        used_x |= entered
                        turned_x |= turned
                elif re.match(r"[^\".]*?: ", line):
                    out += self.activated(line)
                else:
                    if "enters with X" in line:
                        if not has_x:
                            raise Refused("X")
                        used_x = True
                    out += [defining(a) for a in self.static(line)]
            except Refused as e:
                del out[before:]
                out.append(self.hole(line, self.why or e))
        if said:
            try:
                if "word: Cleave" in str(out):
                    less = [re.sub(r" ?\[[^]]*\]", "", s) for s in said]
                    body, short = (
                        self.spell(x, has_x)[0]
                        for x in ([re.sub(r"[][]", "", s) for s in said], less)
                    )
                    body, more_x = bracketed(body, short), False
                else:
                    body, more_x = self.spell(said, has_x)
                # What is said about all that were noted first is so for many as well.
                sets = re.match(
                    r"\(targets: \[\(what: [^\n]+?\]\)\], effects: \[Note\(what: (?:Those\()?Target\(0\)[^:]*, "
                    r'slot: "(?:every|marked|risen)"\), (?!.*Target\()',
                    body,
                )
                if (
                    "word: Overload" in str(out)
                    and not sets
                    and not EACH_GONE.fullmatch(body)
                    and (
                        body.count("(what: [") != 1
                        or not re.match(r"\(targets: \[\(what: .+?\]\)\], ", body)
                        or re.search(r"\b(?:If|Slot|Controller|Owner|Power|Not\(Among)\(", body)
                    )
                ):
                    raise Refused("what overload changes")
                used_x |= more_x
                out = [with_slots(x, body) if x.startswith("AdditionalCost(") else x for x in out]
                out.insert(at, "Spell" + body)
            except Refused as e:
                out.insert(at, self.hole("\n".join(said), e))
        elif (
            spell
            and self.holes is None
            and "Keyword(Cascade)" not in out
            and not any(x.startswith("Spell(") for x in out)
        ):
            raise Refused("a spell that says nothing")
        if self.holes is not None:
            return [x.replace("OncePaid(", "TimesPaid(") for x in out]
        used_x |= self.x_said
        # What X was says how much mana was spent, or of how many colors. [CR 107.3a, 702.44a]
        used_x |= (
            re.search(
                r"\bColorsSpent\b|\bSpentOn\(This\)|\bManaSpent\([A-Z][a-z]+\)|Keyword\(Sunburst\)",
                str(out),
            )
            is not None
        )
        if has_x and not used_x and "Keyword(Ravenous)" not in out or self.morph_x and not turned_x:
            raise Refused("X means nothing")
        paid_is_there(out)
        out = linked(out)
        for f in TOGETHER:
            out = f(self, out)
        return out

    def spell(self, said: list[str], has_x: bool) -> tuple[str, bool]:
        """What it does, and whether that has to do with X."""
        t = Text(self, has_x=has_x, spell=True, paid_for=paid_things(self.additional))
        if any("\n" in s and ROW.fullmatch(s.split("\n")[1]) for s in said):
            parts = [s.split("\n") for s in said]
            body = t.finish(
                [e for h, *rows in parts for e in (t.results(h, rows) if rows else t.effects(h))]
            )
        elif any("\n" in s for s in said):
            at, *others = [i for i, s in enumerate(said) if "\n" in s]
            head, options = split_modes(said[at])
            if len(said) > 1:
                # With a single mode, what is said around it is done with whichever it is.
                if not re.fullmatch(r"Choose one(?: —|\.)", head) or others:
                    raise Refused("modes and more")
                options = [
                    " ".join([*said[:at], re.sub(MODE_NAME, "", o), *said[at + 1 :]])
                    for o in options
                ]
            body = t.modal(head, options)
        else:
            found: list[str] = []
            for s in said:
                t.subject = t.same = None  # A paragraph begins anew.
                found += t.effects(s)
            body = t.finish(found)
        return body, t.used_x


def split_modes(text: str) -> tuple[str, list[str]]:
    head, *options = text.split("\n")
    return head, [o.removeprefix("• ") for o in options]


def all_subtypes(cards: Iterable[Json]) -> set[str]:
    """Every subtype there is, from the type lines. A few are two words long.

    Give only cards that tournaments know: joke cards have types like "Elves".
    """
    # Only tokens have those, and only what is melded from two cards is an Urza.
    out = {"Blood", "Map", "Junk", "Lander", "Powerstone", "Mutagen", "Urza"}
    for c in cards:
        for line in c.get("type_line", "").split(" // "):
            _, _, back = line.partition(" — ")
            if line.startswith("Plane "):
                continue
            back = back.replace("Time Lord", "Time_Lord")
            out |= {w.replace("_", " ") for w in back.split(" ") if w}
    return out
