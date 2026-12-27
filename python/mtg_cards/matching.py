"""Which of thousands of patterns fit a text, without trying each of them.

Nearly every pattern has a word that a text must have to fit it: "deals", "sacrifices", one of "creature" and
"creatures". Each pattern is kept under such a word, and only those of the words in a text are tried.
What was found for a text is kept as well, because the same clauses come again and again.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Collection, Sequence
from itertools import product
from typing import Any, ClassVar

# Python keeps only the 512 patterns used last, and compiles the others again each time.
for _limit in ("_MAXCACHE", "_MAXCACHE2"):
    if hasattr(re, _limit):
        setattr(re, _limit, 1 << 16)

#: What to remember at most, for programs that run for long.
KEPT = 400_000
#: How many ways to say something are written out: "creatures?" has two.
WAYS = 64

#: Not what could be a piece of a longer word.
WORD = re.compile(r"(?<![a-z\0])[a-z]+(?![a-z\0])")
PARSER: Any = getattr(re, "_parser")  # noqa: B009  (mypy doesn't know it.)

#: Stands for any text, or none, in a way to fit a pattern: "creature" is a word of "target creature \0",
#: but not of "creature\0".
ANY = "\0"
#: Stands for nothing, but the word next to it ends there.
EDGE = "\1"


def _ways(tree: Any) -> list[str]:
    """Every text that a part of a pattern can stand for."""
    return _parts(tree)[0]  # If it was cut, that is how it begins, with `ANY` after it.


def _parts(tree: Any) -> list[list[str]]:
    """The same, cut where there would be too many. A text has to have one way of each part."""
    out = [[""]]
    for op, arg in tree:
        ways = _ways_of(str(op), arg)
        if len(ways) > WAYS:
            ways = [ANY]
        if len(out[-1]) * len(ways) <= WAYS:
            out[-1] = [a + b for a, b in product(out[-1], ways)]
        else:
            out[-1] = [a + ANY for a in out[-1]]
            out.append([ANY + b for b in ways])
    return out


def _ways_of(op: str, arg: Any) -> list[str]:
    match op:
        case "LITERAL":
            return [chr(arg)]
        case "IN" if all(str(o) == "LITERAL" for o, _ in arg):
            return [chr(c) for _, c in arg]
        case "AT" if str(arg) == "AT_BOUNDARY":
            return [EDGE]
        case "AT" | "ASSERT" | "ASSERT_NOT":
            return [""]  # They take up nothing.
        case "SUBPATTERN" if not arg[1] and not arg[2]:  # No other flags within it.
            return _ways(arg[3])
        case "BRANCH":
            return [way for branch in arg[1] for way in _ways(branch)]
        case "MAX_REPEAT" | "MIN_REPEAT":
            low, high, inner = arg
            if low <= 1 and int(high) == 1:
                return [""] * (low == 0) + _ways(inner)
            if low:
                return [way + ANY for way in _ways(inner)]
    return [ANY]


def needed(pattern: re.Pattern[str]) -> list[list[set[str]]]:
    """What a text that fits has to have. Each item: one of these sets, of words in lower case."""
    tree = PARSER.parse(pattern.pattern, pattern.flags)
    parts = _parts(tree)
    # What it looks ahead for has to be there, too.
    ahead = [arg[1] for op, arg in tree if str(op) == "ASSERT" and arg[0] > 0]
    parts += [[ANY + way + ANY for way in ways] for inner in ahead for ways in _parts(inner)]
    words = [[set(WORD.findall(way.lower())) for way in ways] for ways in parts]
    return [part for part in words if all(part)]


class Finder[Meaning]:
    """The rules in a list that fit a text, in their order. The list may still grow."""

    def __init__(
        self,
        rules: Sequence[tuple[Any, Meaning]],
        compiled: Callable[[Any], re.Pattern[str]] = lambda pattern: pattern,
    ) -> None:
        self.rules, self.compiled = rules, compiled
        self.size = -1
        self.patterns: list[re.Pattern[str]] = []
        self.under: dict[str, list[int]] = {}
        self.always: list[int] = []
        self.found: dict[str, Sequence[tuple[re.Match[str], Meaning]]] = {}

    def _arrange(self) -> None:
        self.size = len(self.rules)
        self.patterns = [self.compiled(pattern) for pattern, _ in self.rules]
        self.under, self.always, self.found = {}, [], {}
        needs = [needed(pattern) for pattern in self.patterns]
        # The words of few patterns tell the most.
        often = Counter(
            w for need in needs for w in {w for part in need for ws in part for w in ws}
        )
        for i, need in enumerate(needs):
            choices = []
            for part in need:
                every = set.intersection(*part)  # Better than another word for each of the ways.
                some = [every] if every else part
                choices.append({min(words, key=lambda w: (often[w], w)) for words in some})
            if not choices:
                self.always.append(i)
                continue
            for word in min(choices, key=lambda c: sum(often[w] for w in c)):
                self.under.setdefault(word, []).append(i)

    def fits(self, text: str) -> Sequence[tuple[re.Match[str], Meaning]]:
        if self.size != len(self.rules):
            self._arrange()
        found = self.found.get(text)
        if found is None:
            some = set(self.always)
            for word in set(WORD.findall(text.lower())):
                if word in self.under:
                    some.update(self.under[word])
            found = [
                (m, self.rules[i][1])
                for i in sorted(some)
                if (m := self.patterns[i].fullmatch(text))
            ]
            if len(self.found) >= KEPT:
                self.found.clear()
            self.found[text] = found or ()
        return found


# ---- Not working the same thing out again ----


#: The number and name of each attribute that can be changed itself, by the types of all of them.
CHANGEABLE: dict[tuple[Any, ...], list[tuple[int, str]]] = {}


def _fixed(value: Any) -> Any:
    """Something that can be looked up and stands for this."""
    if isinstance(value, dict):
        return tuple(value.items())
    if isinstance(value, set):
        return frozenset(value)
    return tuple(value) if isinstance(value, list) else value


class State:
    """An object whose attributes are copied, and looked up, again and again. Those that can be changed are
    lists, sets, and dictionaries of things that can't."""

    def __init_subclass__(cls) -> None:
        cls.own = cls.__annotations__.keys()

    #: The attributes that all of them have. A rule may add others.
    own: ClassVar[Collection[str]]

    def _changeable(self) -> list[tuple[int, str]]:
        now = self.__dict__
        shape: tuple[Any, ...] = (*map(type, now.values()),)
        if len(now) != len(self.own):
            shape += (*now,)
        found = CHANGEABLE.get(shape)
        if found is None:
            found = [
                (i, k) for i, (k, v) in enumerate(now.items()) if isinstance(v, list | set | dict)
            ]
            lists = {k for _, k in found}
            for k, v in now.items():
                # Of an object that can be changed, those who tried something else would see the changes.
                if k not in lists and not isinstance(v, Card) and type(v).__hash__ is None:
                    raise TypeError(
                        f"{k}: a {type(v).__name__} can be changed, and isn't a list, set, or dict"
                    )
            CHANGEABLE[shape] = found
        return found

    def state(self) -> dict[str, Any]:
        """Its attributes, which stay as they are now."""
        now = self.__dict__.copy()
        for _, k in self._changeable():
            now[k] = now[k].copy()
        return now

    def key(self) -> tuple[Any, ...]:
        """The same as something to look up. The first attribute, the card, isn't part of it."""
        values = [*self.__dict__.values()]
        for i, _ in self._changeable():
            values[i] = _fixed(values[i])
        values[0] = None
        return tuple(values)


def replace_name(text: str, name: str, by: str) -> str:
    """Wherever it is a word of its own, but not in quotation marks."""
    out, done, at = "", 0, 0
    while (found := text.find(name, at)) >= 0:
        quote = text.find('"', at)
        if 0 <= quote <= found and (end := text.find('"', quote + 1)) >= 0:
            at = end + 1
            continue
        end = found + len(name)
        around = text[found - 1 : found] + text[end : end + 1]
        if any(c.isalnum() or c in "_-" for c in around):
            at = found + 1
            continue
        out += text[done:found] + by
        done = at = end
    return out + text[done:]


class Card:
    """Keeps count of what is asked about the card that is being read, and of what is set, so that `remembered`
    can tell what depends on the card. All attributes of a `Parser` but `subtypes` are of the card."""

    #: How often something of a card was asked for, by anybody.
    asked = 0

    def __init__(self) -> None:
        self.__dict__["now"] = {}
        self.__dict__["changes"] = 0
        #: What `remembered` keeps. Copies share it.
        self.__dict__["memory"] = {}

    def __getattr__(self, name: str) -> Any:
        now = self.__dict__.get("now", {})
        if name not in now:
            raise AttributeError(name)
        Card.asked += 1
        return now[name]

    def __setattr__(self, name: str, value: Any) -> None:
        self.__dict__["changes"] += 1
        self.__dict__["now"][name] = value

    def key(self) -> tuple[Any, ...]:
        """Stands for the card, as something to look up."""
        return tuple([_fixed(v) for v in self.__dict__["now"].values()])

    def __copy__(self) -> Card:
        new = object.__new__(type(self))
        new.__dict__.update(self.__dict__, now=dict(self.__dict__["now"]))
        return new

    def __deepcopy__(self, memo: object) -> Card:
        # Each `Text` that is tried has one, and all of them are of the same card.
        return self
