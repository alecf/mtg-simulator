"""What abilities and options are called: as the card says it where that is certain, and otherwise
from what the engine knows about them."""

from __future__ import annotations

import json
import re
from dataclasses import InitVar, dataclass, field
from typing import Any

from mtg_sim import _native

Json = Any
LETTERS = {"White": "W", "Blue": "U", "Black": "B", "Red": "R", "Green": "G", "Colorless": "C"}
#: How cards write keywords that differ from the engine's names for them.
WRITTEN = {
    "Typecycling": r"[\w ]+cycling",
    "Landwalk": r"[\w ]+walk",
    "Protection": "protection from",
    "JumpStart": "jump-start",
    "WebSlinging": "web-slinging",
    "PowerUp": "power-up",
    "DoctorsCompanion": "doctor's companion",
    "ChooseABackground": "choose a background",
    "MayhemFree": "mayhem",
    "DevourQuality": "devour",
    "Offering": r"[\w ]+ offering",
    "Infinity": "∞",
    "HexproofFrom": "hexproof from",
    "CharacterSelect": "partner—character select",
    "FatherAndSon": "partner—father & son",
    "FriendsForever": "partner—friends forever",
    "Survivors": "partner—survivors",
}
SYMBOL = re.compile(r"\{[^}]+\}")
MINUS = "\N{MINUS SIGN}"
#: The cost of a loyalty ability, which older data has in brackets.
LOYALTY = re.compile(rf"\[?([+{MINUS}-]?(?:\d+|X))\]?")
#: How cards say what these abilities do.
SAID = {
    "AlternativeCost": r"rather than pay|cast this spell without paying|may pay .+ to cast this spell",
    "OptionalCost": r"^As an additional cost to cast this spell, you may|may pay an additional",
    "AdditionalCost": r"^As an additional cost to cast this spell, (?!you may)",
    "Special": r"\bany time you\b",
    "MayCastFrom": r"you may (?:cast|play) this card from",
    "MayPlayFrom": r"may (?:play|cast) .+ from (?:the top of your library|your graveyard)",
    "AsThoughFlash": r"as though (?:it|they) had flash|\bhas flash as long as",
    "Companion": r"^Companion — ",
    "CastOnlyIf": r"^Cast this spell only",
    "Cant": r"\b(?:can't|don't|doesn't|cannot|only|no more than)\b",
    "Must": r"\bif able\b|\bable to block\b|\bmust be\b",
    "Replace": r"\b(?:enters?|instead|prevent|would|rather|doubled?|twice|additional|protection|choose|face up|cascade|escapes|skip|first time|exile each)\b",
    "OpeningHand": r"\bopening hand\b",
    "CouldMulligan": r"could mulligan",
    "AfterRoll": r"After you roll|reroll",
    "CostChange": r"\bcosts? .*\b(?:less|more|additional)\b",
}


ROMAN = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]


def pattern_of(word: str) -> str:
    end = "" if word == "Infinity" else r"\b(?! abilit)"
    return f"(?:{WRITTEN.get(word) or re.escape(words(word))}){end}"


def words(name: str) -> str:
    """ "FirstStrike" as "First strike"."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).capitalize()


def variant(j: Json) -> tuple[str, Json]:
    """An enum as serde writes it: its name, and what is in it."""
    if isinstance(j, str):
        return j, None
    [(name, value)] = j.items()
    return name, value


def only_makes_mana(ability: Json) -> bool:
    kind, a = variant(ability)
    if kind != "Activated" or a["cost"] != ["Tap"] or a["body"].get("targets"):
        return False
    effects = a["body"].get("effects", [])
    return bool(effects) and all(variant(e)[0].startswith("AddMana") for e in effects)


def makes_mana(ability: Json) -> bool:
    """Whether this is an activated mana ability. [CR 605.1a]"""
    kind, a = variant(ability)
    effects = [variant(e)[0] for e in a["body"].get("effects", [])] if kind == "Activated" else []
    return any(n.startswith("AddMana") for n in effects) and not a["body"].get("targets")


def is_just_mana(ability: Json) -> bool:
    """Whether nobody would use it but to pay for something, as with Treasures and lands that hurt.
    Giving up something else for mana, or drawing a card with it, can be worth it by itself. So can
    one that says "Activate only as an instant" (Lion's Eye Diamond): it can't be used while paying,
    so one has to be asked for it."""
    if not makes_mana(ability):
        return False
    a = variant(ability)[1]

    def plain(cost: Json) -> bool:
        name, value = variant(cost)
        this = name in ("Sacrifice", "Exile") and "This" in value["what"]
        itself = this or (name == "RemoveCounters" and value["from"] == ["This"])
        return itself or name in ("Tap", "Mana", "Life", "TapUntapped")

    def drawback(name: str, value: Json) -> bool:
        if name == "If":
            return all(drawback(*variant(e)) for e in value["then"] + value["or_else"])
        if name == "Sacrifice":
            return bool(value["what"] == ["This"])
        return name in ("Damage", "LoseLife") and "You" in (value.get("to"), value.get("who"))

    effects = [variant(e) for e in a["body"]["effects"]]
    others = [(n, v) for n, v in effects if not n.startswith("AddMana")]
    return (
        not a.get("as_instant")
        and all(map(plain, a["cost"]))
        and all(drawback(n, v) for n, v in others)
    )


# ---- From the engine's data ----


def kinds_text(what: Json) -> str:
    """What is asked for, as far as it is a type, a subtype, or a color: "Merfolk", else "card"."""
    said = [str(v) for k, v in map(variant, what or []) if k in ("Color", "Type", "Subtype")]
    return " ".join(said) or "card"


def loyalty_text(n: Json) -> str:
    """How much loyalty an ability adds or costs, as cards write it: "+1", "0", "−X"."""
    kind, v = variant(n)
    if kind == "N":
        return "0" if v == 0 else f"{'+' if v > 0 else MINUS}{abs(v)}"
    if kind == "Times" and v[0] == -1:
        return f"{MINUS}{v[1] if isinstance(v[1], str) else 'X'}"
    return "+X"


def cost_text(cost: list[Json]) -> str:
    def one(part: Json) -> str:
        kind, v = variant(part)
        if kind == "Loyalty":
            return loyalty_text(v)
        if kind == "Mana":
            return str(v)
        if kind in ("Tap", "Untap") and v is None:
            return "{T}" if kind == "Tap" else "{Q}"
        if kind == "Life" and isinstance(v, dict) and "N" in v:
            return f"Pay {v['N']} life"
        if isinstance(v, dict) and v.get("what") == ["This"]:
            return f"{words(kind)} this"
        if isinstance(v, dict) and "what" in v:
            n = v.get("count")
            count = n["N"] if isinstance(n, dict) and "N" in n else 1
            return f"{words(kind)} {count if count != 1 else 'a'} {kinds_text(v['what'])}"
        return words(kind)

    return ", ".join(map(one, cost))


def effects_text(body: Json) -> str:
    does = []
    for effect in body.get("effects", []):
        name, value = variant(effect)
        if name == "AddMana" and isinstance(value, list):
            does.append("add " + "".join(f"{{{LETTERS[m]}}}" for m in value))
        elif name == "AddManaOf":
            of = variant(value["choices"])
            these = [f"{{{LETTERS[m]}}}" for m in of[1]] if of[0] == "These" else []
            does.append("add " + (" or ".join(these) or "mana of a color you choose"))
        elif name == "Act":
            does.append(words(value["act"]).lower())
        else:
            does.append("temporary effect" if name == "Lasting" else words(name).lower())
    return ", ".join(does)


def keyword_of(ability: Json) -> str | None:
    """Which keyword ability this is, if it is one."""
    kind, v = variant(ability)
    match kind:
        case "Keyword":
            return str(v)
        case "Named":
            return str(v["word"])
        case "Morph":
            return "Disguise" if v.get("disguise") else "Megamorph" if v.get("mega") else "Morph"
        case "Landwalk" | "Enchant":
            return kind
    return None


def given(abilities: list[Json], text: str) -> list[str]:
    """The keywords among them that the card doesn't have by its own text."""
    out = []
    for a in abilities:
        word = keyword_of(a)
        # The parts of a Saga and of a Class have no names.
        if not word or word in ("Chapter", "ClassLevel") or re.search(pattern_of(word), text, re.I):
            continue
        out.append(from_data(a) if word == "Landwalk" else words(word))
    return out


def named(word: str, what: Json) -> str:
    """The keyword with its quality, if that is a single word: "Protection from red"."""
    if word not in ("Protection", "HexproofFrom", "Landwalk", "Typecycling"):
        return words(word)
    kind, v = variant(what[0]) if isinstance(what, list) and len(what) == 1 else ("", None)
    if kind not in ("Color", "Type", "Subtype"):
        return words(word)
    if word in ("Landwalk", "Typecycling"):
        return f"{v}{'walk' if word == 'Landwalk' else 'cycling'}".capitalize()
    quality = v if kind == "Subtype" else str(v).lower() + ("s" if kind == "Type" else "")
    return f"{'Hexproof' if word == 'HexproofFrom' else word} from {quality}"


def from_data(ability: Json) -> str:
    kind, v = variant(ability)
    if word := keyword_of(ability):
        v = v if isinstance(v, dict) else {}
        n = v.get("n")
        number = "" if n is None else f" {n['N']}" if isinstance(n, dict) and "N" in n else " X"
        cost = cost_text(v.get("cost") or [])
        dash = "" if not cost else "—" if number or not cost.startswith("{") else " "
        what = v.get("what") or (variant(ability)[1] if kind == "Landwalk" else None)
        return named(word, what) + number + dash + cost
    if kind == "Activated":
        does = effects_text(v["body"])
        return f"{cost_text(v['cost']) or 'Free'}: {(does or 'ability').capitalize() if does[:4] != 'add ' else 'Add ' + does[4:]}"
    if kind in ("AlternativeCost", "OptionalCost", "MayCastFrom") and isinstance(v, dict):
        cost = cost_text(v.get("cost") or v.get("paying") or [])
        return words(kind) + (f": {cost}" if cost else "")
    if kind == "Triggered":
        does = effects_text(v["body"])
        return "Triggered ability" + (f": {does}" if does else "")
    return "Special action" if kind == "Special" else words(kind)


# ---- From what the card says ----


#: Printed as the loyalty "X".
LOYALTY_X = "This planeswalker enters with X loyalty counters on it."
#: What a Siege does is only said in its reminder text.
DEFEATED = "When it's defeated, exile it, then cast it transformed."


def plain(text: str) -> str:
    """Without reminder text, and without another half or face of the card."""
    text = re.sub(r" ?\([^()]*\)", "", text.split("\n\n")[0])
    return "\n".join(line.strip() for line in text.split("\n") if line.strip())


def paragraphs(text: str) -> list[str]:
    """What stands for one ability each: modes belong to what is before them."""
    out: list[str] = []
    striped = False
    for line in text.split("\n"):
        # A level of a leveler or a Spacecraft goes on until the next one.
        begins = re.match(STRIPE, line) is not None
        if out and (re.match(r"(?:[•+]|(?:\{P\})+ —) ", line) or (striped and not begins)):
            out[-1] += "\n" + line
        else:
            out.append(line)
        striped |= begins
    return out


#: Where the text begins that something has only at a level, or with so many charge counters.
STRIPE = r"LEVEL \d+(?:-\d+|\+)$|\d+\+ \| "


def in_stripe(paragraph: str) -> str:
    """The abilities that such a part of the text gives."""
    text = re.sub(r"^\d+\+ \| ", "", paragraph)
    return re.sub(r"^LEVEL [^\n]+\n(?:\d+/\d+(?:\n|$))?", "", text)


def mana_in(cost: list[Json]) -> list[str]:
    paid = [str(v) for k, v in map(variant, cost) if k in ("Mana", "Waterbend")]
    paid += ["{E}" * v["N"] for k, v in map(variant, cost) if k == "Energy" and "N" in v]
    ways = [way for k, v in map(variant, cost) if k == "OneOf" for way in v]
    return sorted(SYMBOL.findall("".join(paid)) + [m for way in ways for m in mana_in(way)])


NUMBERS = {
    n: w for n, w in enumerate(["six", "seven", "eight", "nine", "ten", "eleven", "twelve"], 6)
}
NUMBERS[50] = "fifty"


def symbols(text: str) -> list[str]:
    """What is paid according to a text: also "eight {E}", but not "X {E}"."""
    for n, word in NUMBERS.items():
        text = text.replace(f"{word} {{E}}", "{E}" * n)
    return SYMBOL.findall(re.sub(r"\bX \{E\}", "", text))


def keyword_line(ability: Json, nth: int, of: int, text: str, others: str) -> str | None:
    """How the card writes this keyword ability, the nth `of` those with the same word."""
    word = keyword_of(ability) or ""
    v = variant(ability)[1]
    cost = (v.get("cost") or []) if isinstance(v, dict) else []
    if word == "Chapter":
        numeral = ROMAN[v["n"]["N"]]
        lines = [p for p in text.split("\n") if numeral in p.split(" — ")[0].split(", ")]
        return lines[0] if len(lines) == 1 else None
    if word == "Solved":
        # All that comes after it, which can be several abilities.
        lines = [p for p in text.split("\n") if p.startswith("Solved — ")]
        return lines[0] if len(lines) == 1 else None
    if word in ("Protection", "HexproofFrom"):
        every = re.search(r"(?:protection|hexproof) from (?:each color|all colors)", text, re.I)
        if every and "Color" in str(v):
            return every[0][:1].upper() + every[0][1:]
        # "Protection from black and from red" is two abilities.
        more = re.compile(r"((?:protection|hexproof) from )([^\n,;]+?),? (?:and )?from ", re.I)
        while more.search(text):
            text = more.sub(r"\1\2, \1", text)
    # "Kicker {W} and/or {U}" is two abilities.
    text = re.sub(r"^(Kicker )(\S+) and/or ", r"\1\2, \1", text, flags=re.M)
    if word == "ClassLevel":
        line = f"{cost_text(cost)}: Level {v['n']['N']}"
        return line if line in text.split("\n") else None
    whole = cost or word in ("Enchant", "PartnerWith") or (isinstance(v, dict) and "ability" in v)
    # A line can go on with other keywords: "Ward {2}, haste".
    until = rf"(?:[^\n,;]|[,;](?! ?(?:{others})))*" if whole else r"[^\n,;]*"
    found = re.findall(
        rf"(?:^|[\n,;] ?|(?:^|\n)[^\n—]+ — )({pattern_of(word)}{until})", text, re.IGNORECASE
    )
    if len(found) != of:
        # Several of them can have different costs.
        found = [f for f in found if cost and sorted(symbols(f.split(":")[0])) == mana_in(cost)]
        if len(found) != 1:
            return None
        nth = 0
    line = str(found[nth]).strip(" .")
    said = SYMBOL.findall(line.split(":")[0])
    if any(s not in said for s in mana_in(cost)):
        return None
    return line[:1].upper() + line[1:]


def cost_said(line: str) -> str | None:
    """The cost of an activated ability, without what is quoted and an ability word."""
    unquoted = re.sub(r'"[^"]*"', "", line.split("\n")[0])
    if ":" not in unquoted:
        return None
    return unquoted.split(":")[0].rsplit(" — ", 1)[-1]


def loyalty_in(cost: list[Json]) -> str | None:
    return next((loyalty_text(v) for k, v in map(variant, cost) if k == "Loyalty"), None)


def suits(ability: Json, line: str) -> bool:
    """Whether this can be what the card says about the ability."""
    kind, v = variant(ability)
    if re.match(STRIPE, line):
        return kind in ("Static", "Activated") if line[0].isdigit() else kind == "Static"
    cost = cost_said(line)
    starts = re.match(r"(?:[^\n—]+ — )?(?:When|Whenever|At)\b|To solve — ", line) is not None
    if kind == "Activated":
        if cost is None or starts:
            return False
        # "{3}, {T} or {R}, {T}: ..." is two abilities.
        ways = [cost, *cost.split(" or ")]
        said = [sorted(s for s in symbols(w) if s not in ("{T}", "{Q}")) for w in ways]
        loyalty = LOYALTY.fullmatch(cost)
        written = loyalty and loyalty[1].replace("-", MINUS)
        return written == loyalty_in(v["cost"]) and mana_in(v["cost"]) in said
    if kind == "Triggered":
        return starts
    if kind == "Static" and any(suits(a, line) for a in given_by(ability)):
        return True  # At a level of a Class.
    if word := keyword_of(ability):
        return re.search(pattern_of(word), line, re.I) is not None
    if kind in SAID:
        return cost is None and not starts and re.search(SAID[kind], line, re.I) is not None
    return cost is None and not starts


def is_choice(ability: Json, line: str) -> bool:
    """What is chosen as it enters, or before the game, is no static ability."""
    if variant(ability)[0] == "Replace":
        return False
    return re.match(r"As [^,]+ enters?\b|If this card is in your opening hand", line) is not None


def could_be(ability: Json, line: str) -> bool:
    """Whether it is at least the same kind of ability, if perhaps in unusual words."""
    kind, v = variant(ability)
    asked = [str(v[k]) for k in ("name", "provided") if isinstance(v, dict) and v.get(k)]
    if any(w in str(asked) for w in re.findall(r"^[A-Z][a-z]+", line)):
        return True  # "Casualty X" is a cost, and what it does if that was paid.
    starts = re.match(r"(?:[^\n—]+ — )?(?:When|Whenever|At)\b", line) is not None
    if kind in ("Activated", "Triggered"):
        return starts if kind == "Triggered" else cost_said(line) is not None and not starts
    return not starts and cost_said(line) is None


def says_loyalty_x(ability: Json) -> bool:
    kind, v = variant(ability)
    return kind == "Replace" and {"Counters": {"kind": "loyalty", "count": "X"}} in v["does"]


#: What cards call some things that the engine has other names for.
CALLED = {
    "Host": "enchanted equipped", "This": "", "You": "", "Base": "power toughness equal",
    "CastAtOwnTime": "sorcery cleanup", "HasCounter": "counter", "Counters": "counter enter",
    "Shows": "look", "MayPlay": "play cast", "PlayersHave": "you have", "OwnedBy": "own",
    "ControlledBy": "control", "Defines": "each equal", "CastOnlyIf": "cast", "TurnOf": "during turn",
    "Paid": "",
}  # fmt: skip


def stem(word: str) -> str:
    word = re.sub(r"(?<=[a-z]{3})(?:ed|ing|es|s)$", "", word)
    return re.sub(r"(.)\1$", r"\1", word)


def words_of(ability: Json) -> set[str]:
    """What an ability is about, as words that a card can say it with."""
    out: set[str] = set()

    def look(j: Json) -> None:
        if isinstance(j, list):
            for x in j:
                look(x)
        elif isinstance(j, dict):
            if set(j) == {"power", "toughness"} and all("N" in x for x in j.values()):
                size = [j[k]["N"] for k in ("power", "toughness")]
                out.add("/".join(f"{n:+d}" for n in size))
            for k, x in j.items():
                if x not in (None, False, []):
                    if k[0].isupper():
                        look(k)
                    look(x)
        elif isinstance(j, str):
            said = CALLED.get(j, re.sub(r"(?<=[a-z])(?=[A-Z])", " ", j))
            out.update(map(stem, WORD.findall(said.lower())))

    look(ability)
    return out


WORD = re.compile(r"[a-z]+|\{[^}]+\}|[+-]\d+/[+-]\d+")


def most_alike(ability: Json, lines: list[str]) -> str | None:
    """The line that shares the most words with it that the others don't have, if one does."""
    if not lines:
        return None
    about = words_of(ability)
    said = [set(map(stem, WORD.findall(line.lower().replace("−", "-")))) for line in lines]
    everywhere = set.intersection(*said) if len(said) > 1 else set()
    scores = [len((about & w) - everywhere) for w in said]
    best = max(scores)
    return lines[scores.index(best)] if best and scores.count(best) == 1 else None


def given_by(ability: Json) -> list[Json]:
    """What a static ability gives to nothing but the object itself."""
    kind, v = variant(ability)
    if kind != "Static" or v["what"] != ["This"]:
        return []
    return [a for m in v["does"] if isinstance(m, dict) for a in m.get("Gain", [])]


def identity(ability: Json) -> str:
    """The same for an ability in play as on the card, where the engine doesn't tell several
    with the same word apart."""
    kind, v = variant(ability)
    if kind == "Named":
        v = {k: x for k, x in v.items() if k not in ("name", "below")}
        # The number and the cost still tell most of them apart.
    return json.dumps([kind, v], sort_keys=True)


def same_event(a: Json, b: Json) -> bool:
    """Whether a card can say both with one sentence, "if it's here or there"."""
    both = [variant(x) for x in (a, b)]
    return all(k == "Triggered" for k, _ in both) and both[0][1]["when"] == both[1][1]["when"]


def in_order(abilities: list[Json], lines: list[str]) -> dict[int, str]:
    """The line of each ability for which there is no doubt, if they are in the order in which they
    are printed. One line can be about several abilities, "gets +1/+1 and can't be blocked", and
    what a spell does can take several lines."""
    kinds = [variant(a)[0] for a in abilities]
    count, size = len(abilities), len(lines)
    if not count or not size:
        return {}
    fits = [
        [k == "Spell" or suits(a, p) for p in lines] for k, a in zip(kinds, abilities, strict=True)
    ]
    alone = ("Activated", "Triggered", "Spell")

    def after(i: int, p: int) -> list[tuple[int, int]]:
        steps = [(i + 1, p + 1)]
        if kinds[i] == "Spell":
            steps.append((i, p + 1))
        if i + 1 < count and (
            {kinds[i], kinds[i + 1]}.isdisjoint(alone) or same_event(abilities[i], abilities[i + 1])
        ):
            steps.append((i + 1, p))
        return [(j, q) for j, q in steps if j < count and q < size and fits[j][q]]

    reached = {(0, 0)} if fits[0][0] else set()
    for p in range(size):
        for i in range(count):
            if (i, p) in reached:
                reached.update(after(i, p))
    # Only those from which the last ability can get the last line.
    good = {(count - 1, size - 1)} & reached
    for p in reversed(range(size)):
        for i in reversed(range(count)):
            if (i, p) in reached and good.intersection(after(i, p)):
                good.add((i, p))
    places = [[p for p in range(size) if (i, p) in good] for i in range(count)]
    return {
        i: lines[found[0]]
        for i, found in enumerate(places)
        if len(found) == 1 or (found and kinds[i] == "Spell")
    }


@dataclass
class Told:
    """The abilities of an object, in words."""

    abilities: list[Json]
    #: What the card says, unless that isn't known.
    text: str | None = None
    #: For each ability, the keyword ability that it is a part of the meaning of.
    parents: list[int | None] = field(init=False)
    #: What is printed on it, if effects may have changed its abilities since. The text is only
    #: about those.
    printed: InitVar[list[Json] | None] = None
    lines: list[str | None] = field(init=False)

    def __post_init__(self, printed: list[Json] | None) -> None:
        self.parents = _native.keywords_behind(json.dumps(self.abilities))
        self.lines = [None] * len(self.abilities)
        if not self.text:
            return
        if printed is None:
            self._read(plain(self.text))
            return
        known = Told(printed, self.text)
        lines = dict(zip(map(identity, printed), known.lines, strict=True))
        for ability, line in zip(printed, known.lines, strict=True):
            if line and (given := given_by(ability)):
                own = Told(given, in_stripe(line)).lines
                lines |= {k: x for k, x in zip(map(identity, given), own, strict=True) if x}
        for i in self.own():
            self.lines[i] = lines.get(identity(self.abilities[i]))
            if not self.lines[i] and DEFEATED in self.text and "CastFree" in str(self.abilities[i]):
                self.lines[i] = DEFEATED

    def own(self) -> list[int]:
        """Those that are written on it, without what keywords mean."""
        return [i for i, p in enumerate(self.parents) if p is None]

    def _read(self, text: str) -> None:
        same: dict[str, list[int]] = {}
        rest = []
        for i in self.own():
            if word := keyword_of(self.abilities[i]):
                same.setdefault(word, []).append(i)
            else:
                rest.append(i)
        others = "|".join(map(pattern_of, same))
        begins = re.compile(rf"(?:[^\n—]+ — )?(?:{others})", re.IGNORECASE)

        def of_keywords(p: str) -> bool:
            """Not "Flying creatures can't block"."""
            m = begins.match(p) if same else None
            return m is not None and (p[-1] not in '."' or p[m.end() :].lstrip()[:1] in ("—", "{"))

        parts = paragraphs(text)
        for word, these in same.items():
            for nth, i in enumerate(these):
                # What it gives to others can have the same words, so these come last.
                for where in ("\n".join(filter(of_keywords, parts)), text):
                    self.lines[i] = self.lines[i] or keyword_line(
                        self.abilities[i], nth, len(these), where, others
                    )
            if word == "ClassLevel":
                parts = [p for p in parts if p not in [self.lines[i] for i in these]]
        left = [p for p in parts if not of_keywords(p)]
        # "This creature has protection from the chosen color."
        rest = sorted(rest + [i for w in same.values() for i in w if self.lines[i] is None])
        # A room of a dungeon is a paragraph that begins with its name.
        for i in list(rest):
            kind, v = variant(self.abilities[i])
            if kind == "Triggered" and isinstance(v["when"], dict) and "Room" in v["when"]:
                room = f"{v['when']['Room']['name']} — "
                self.lines[i] = next((p for p in left if p.startswith(room)), None)
                rest.remove(i)
        for i, p in in_order([self.abilities[i] for i in rest], left).items():
            self.lines[rest[i]] = p
        rest = [i for i in rest if self.lines[i] is None]
        left = [p for p in left if p not in self.lines]
        for i in rest:
            ability = self.abilities[i]
            kind = variant(ability)[0]
            if kind not in ("Activated", "Triggered", *SAID):
                continue
            fitting = [p for p in left if suits(ability, p)]
            alike = [
                j
                for j in rest
                if variant(self.abilities[j])[0] == kind
                and any(suits(self.abilities[j], p) for p in fitting)
            ]
            if i in alike and len(fitting) == len(alike):
                self.lines[i] = fitting[alike.index(i)]
        whole = paragraphs(text)
        levels = [self.lines[i] for i in same.get("ClassLevel", [])]
        self._read_between([p for p in whole if p in levels or not of_keywords(p)])

    def _read_between(self, parts: list[str]) -> None:
        """One sentence can be several abilities, and what is unusual fits nowhere. Those are found by
        what is around them, and by the words that they have in common with a line."""
        own, known = self.own(), [*self.lines]
        for at, i in enumerate(own):
            if known[i] is not None:
                continue
            near = [
                parts.index(line) if (line := known[j]) in parts else None
                for j in own[:at][::-1] + own[at + 1 :]
            ]
            before = next((p for p in near[:at] if p is not None), 0)
            after = next((p for p in near[at:] if p is not None), len(parts) - 1)
            ability = self.abilities[i]
            for where in (parts[before : after + 1], parts):
                fitting = [p for p in where if suits(ability, p) and not is_choice(ability, p)]
                left = [p for p in fitting if p not in known]
                if 1 < len(left) == len(given_by(ability)):
                    self.lines[i] = "\n".join(left)
                elif len(left) == 1 and len(fitting) == 1:
                    self.lines[i] = left[0]
                else:
                    self.lines[i] = most_alike(ability, fitting)
                if self.lines[i]:
                    break
            else:
                self.lines[i] = (
                    LOYALTY_X
                    if says_loyalty_x(ability)
                    else most_alike(
                        ability,
                        [p for p in parts if could_be(ability, p) and not is_choice(ability, p)],
                    )
                )

    def say(self, i: int) -> str:
        """The ability at this position. What is part of a keyword's meaning is that keyword."""
        if not 0 <= i < len(self.abilities):
            return "Another cost"
        parent = self.parents[i]
        i = i if parent is None else parent
        ability = self.abilities[i]
        return (self.lines[i] or from_data(ability)).split("\n")[0]

    def own_words(self, *keywords: str) -> list[str]:
        """Those of its abilities that are one of these keywords, in words."""
        return [self.say(i) for i in self.own() if keyword_of(self.abilities[i]) in keywords]

    def find(self, ability: Json) -> int | None:
        return self.abilities.index(ability) if ability in self.abilities else None

    def within(self, ability: Json) -> int | None:
        """The only one that makes this ability, to trigger later."""
        what = json.dumps(variant(ability)[1], sort_keys=True)
        if not what.startswith("{"):
            return None
        found = [
            i
            for i, a in enumerate(self.abilities)
            if self.lines[i] and what in json.dumps(a, sort_keys=True)
        ]
        return found[0] if len(found) == 1 else None


def gained(j: Json) -> list[list[Json]]:
    """Each list of abilities that these abilities give to something."""
    if isinstance(j, list):
        return [g for x in j for g in gained(x)]
    if not isinstance(j, dict):
        return []
    own = [j["Gain"]] if isinstance(j.get("Gain"), list) else []
    return own + [g for x in j.values() for g in gained(x)]


def emblems(j: Json) -> list[Json]:
    """The abilities of each emblem that these abilities can create."""
    if isinstance(j, list):
        return [e for x in j for e in emblems(x)]
    if not isinstance(j, dict):
        return []
    own = [j["Emblem"]["abilities"]] if isinstance(j.get("Emblem"), dict) else []
    return own + [e for x in j.values() for e in emblems(x)]


def emblem_text(abilities: list[Json], printed: list[Json], text: str | None) -> str:
    """What an emblem with these abilities says, if a card with this text has made it."""
    made = emblems(printed)
    said = re.findall(r'emblems? with ("[^"]+"(?:(?:,|,? and) "[^"]+")*)', plain(text or ""))
    if abilities in made and len(made) == len(said):
        lines = re.findall(r'"([^"]+)"', said[made.index(abilities)])
        # What is quoted within that is in quotation marks of the other kind.
        lines = [re.sub(r"(?<!\w)'|'(?!\w)", '"', x) for x in lines]
        return "\n".join(x if x.endswith((".", '."')) else x + "." for x in lines)
    told = Told(abilities)
    return "\n".join(told.say(i) for i in told.own())


def emblem_told(abilities: list[Json], text: str) -> Told:
    """The abilities of an emblem, each with its line of what `emblem_text` says."""
    told, lines = Told(abilities), text.split("\n")
    own = told.own()
    if len(lines) != len(own):
        return Told(abilities, text)
    for i, line in zip(own, lines, strict=True):
        told.lines[i] = line
    return told


def modes(abilities: list[Json], text: str | None) -> list[str]:
    """The modes of the only modal ability among these, in words."""

    def modal(j: Json) -> list[Json]:
        if isinstance(j, list):
            return [m for x in j for m in modal(x)]
        if not isinstance(j, dict):
            return []
        here = j.get("modes")
        own = [here["options"]] if isinstance(here, dict) and "options" in here else []
        return own + [m for x in j.values() for m in modal(x)]

    all_of_them = modal(abilities)
    if len(all_of_them) != 1:
        return []
    [options] = all_of_them
    said = [p.split("\n")[1:] for p in paragraphs(plain(text or ""))]
    fitting = [s for s in said if len(s) == len(options)]
    if len(fitting) == 1:
        return [re.sub(r"^[•+] ", "", line) for line in fitting[0]]
    return [f"Mode {n}: {effects_text(o)}" for n, o in enumerate(options, 1)]


def how_many_modes(ability: Json, text: str | None) -> str | None:
    """How the card says how many modes are chosen, unless it is one: "two", "one or both"."""
    n = r"(?:one|two|three|four|five|X|any number)"
    said = rf"\b[Cc]hoose ((?:up to )?{n}(?: or (?:more|both|two))?)(?= —|\.| that| of)"
    found = {
        m[1] for p in paragraphs(plain(text or "")) if "\n" in p for m in [re.search(said, p)] if m
    }
    if len(found) != 1 or "options" not in str(ability):
        return None
    [only] = found
    return None if only == "one" else str(only)


#: How cards say how many targets there are, and that it is another one.
_COUNT = (
    r"(?:(?:up to |exactly )?(?:one|two|three|four|five|six|seven|eight|nine|ten|\w+teen|X|that many|twice X)"
    r"|any number of|one or two|one, two, or three|one or more|up to X)"
)
#: What a target can be called: "nonland permanent", "Zombie or Vampire card", "attacking creature".
_NOUN = (
    r"(?:non-?\w+|\d+/\d+|white|blue|black|red|green|colorless|multicolored|monocolored|historic|modified|outlaw"
    r"|attacking|blocking|blocked|unblocked|tapped|untapped|enchanted|equipped|face-down|face-up|transformed"
    r"|legendary|basic|snow|token|other|activated|triggered|loyalty|commander"
    r"|(?:artifact|creature|enchantment|land|planeswalker|battle|instant|sorcery|kindred|permanent|spell"
    r"|abilit|card|player|opponent|token|source|commander|outlaw)(?:s|y|ies)?|sorceries|[A-Z][\w'-]*)"
)
_JOIN = r"(?:,? (?:and/or|or) |, | )"
#: What comes after it and is still about what it can be.
_MORE = (
    r"(?: (?:you|they|an opponent|your opponents|that player|defending player|target player|target opponent)"
    r" (?:both )?(?:own|controls?|don't control|doesn't control|owns)\b(?: and (?:own|control))?"
    r"| (?:from|in) (?:your|a|an opponent's|that player's|their|a single|each) (?:graveyard|hand)s?"
    r"| with (?:power|toughness|mana value|total power|total mana value)(?: (?:or toughness|and toughness))?"
    r"(?: (?:X|\d+)(?: or (?:less|greater))?| (?:less|greater) than(?: or equal to)? [^.,;]+)?"
    r"| with(?:out)? (?:flying|reach|defender|trample|menace|haste|vigilance|deathtouch|lifelink|first strike)"
    r"| with (?:a|an|one or more) [+\w/-]+ counters? on (?:it|them)"
    r"| other than [^.,;]+?(?=[.,;]| gets| gains| until|$)"
    r"| (?:attached to|blocking|blocked by|attacking) (?:a|an|this|you)\b(?: \w+)?"
    r")*"
)
_TARGET = re.compile(
    rf"\b(?i:(?:{_COUNT} )?(?:any other |another |other |a second |any )?targets?)\b"
    rf"(?:(?: {_NOUN})(?:{_JOIN}{_NOUN})*{_MORE})?"
)
#: Before and after the word if nothing is targeted by it: "the target of", "new targets for".
_NO_TARGET = re.compile(
    r"\b(?:both|it|the|that|those|new|its|their|single|could|can|can't|must|may|be|same|more) $",
    re.I,
)
_VERB = re.compile(r"targets? (?:of|only|a|an|you|this|it|them|one or more)\b", re.I)


def targets_said(text: str) -> list[tuple[int, int]]:
    """Where a text says what is targeted, once for each instance of the word "target" that somebody
    chooses something for: "Up to two target creatures you control". [CR 115.1]"""
    # What is quoted is another ability, and keeps its length here.
    bare = re.sub(r'"[^"]*"', lambda m: "_" * len(m[0]), text)
    return [
        m.span()
        for m in _TARGET.finditer(bare)
        if not _NO_TARGET.search(bare[: m.start()]) and not _VERB.match(bare[m.start() :])
    ]


def wanted_text(target: Json) -> str:
    """What can be targeted, from what the engine knows: "target creature you control". What it
    has no words for here is left out, as the options show it."""
    before: list[str] = []
    nouns: list[str] = []
    after: list[str] = []

    def kind_of(f: Json) -> str | None:
        kind, v = variant(f)
        if kind in ("Type", "Color", "Supertype"):
            return str(v).lower()
        if kind == "Subtype":
            return str(v)
        if kind in ("Player", "Opponent", "Spell", "Token", "Attacking", "Blocking", "Tapped"):
            return kind.lower()
        return {
            "ActivatedAbility": "activated ability",
            "TriggeredAbility": "triggered ability",
        }.get(kind)

    where = None
    for f in target["what"]:
        kind, v = variant(f)
        if kind == "AnyTarget":
            return "any target"
        if kind == "In":
            where = v
        elif kind == "Other":
            before.insert(0, "other")
        elif kind == "ControlledBy" and v in ("You", "Opponents"):
            after.append("you control" if v == "You" else "an opponent controls")
        elif kind == "Not" and v == {"ControlledBy": "You"}:
            after.append("you don't control")
        elif kind == "Not" and isinstance(v, dict) and (word := kind_of(v)):
            before.append(f"non{'-' if 'Subtype' in v else ''}{word}")
        elif kind == "OneOf" and all(map(kind_of, v)):
            nouns.append(" or ".join(str(kind_of(x)) for x in v))
        elif word := kind_of(f):
            (
                before
                if kind in ("Color", "Supertype", "Attacking", "Blocking", "Tapped")
                else nouns
            ).append(word)
    if where == "Graveyard":
        nouns.append("card")
        after.append(
            "in your graveyard" if {"OwnedBy": "You"} in target["what"] else "in a graveyard"
        )
    elif where == "Exile":
        nouns.append("card in exile")
    elif not nouns:
        nouns.append("spell or ability" if where == "Stack" else "permanent")
    return " ".join(["target", *before, *nouns, *after])


def is_about(said: str, target: Json) -> bool:
    """Whether these words can be about this target: they have the types that it must have."""
    must = [str(v).lower() for k, v in map(variant, target["what"]) if k in ("Type", "Subtype")]
    return all(word in said.lower() for word in must)


def named_options(ability: Json) -> list[str]:
    """What a vote is about if that is words of the card's own."""

    def found(j: Json) -> list[list[str]]:
        if isinstance(j, list):
            return [x for y in j for x in found(y)]
        if not isinstance(j, dict):
            return []
        vote = j.get("Vote")
        if isinstance(vote, dict) and "Secret" in vote:
            vote = vote["Secret"]
        own = [vote["Words"]] if isinstance(vote, dict) and "Words" in vote else []
        return own + [x for v in j.values() for x in found(v)]

    f = found(ability)
    return f[0] if f and all(x == f[0] for x in f) else []


def ways_to_pay(abilities: list[Json]) -> list[str]:
    """The options of the only cost among these that can be paid in several ways."""

    def found(j: Json) -> list[Json]:
        if isinstance(j, list):
            return [x for y in j for x in found(y)]
        if not isinstance(j, dict):
            return []
        own = [j["OneOf"]] if isinstance(j.get("OneOf"), list) else []
        return own + [x for y in j.values() for x in found(y)]

    costs = [v for k, v in map(variant, abilities) if k in ("AdditionalCost", "Activated")]
    all_of_them = found([v["cost"] if isinstance(v, dict) else v for v in costs])
    return [cost_text(c) for c in all_of_them[0]] if len(all_of_them) == 1 else []
