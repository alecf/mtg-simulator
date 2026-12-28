"""Makes `tokens.json`, and checks that every card that creates a token has a picture for it.

mtg-cards tokens                 the cards with a token that has no picture, by text and definition
mtg-cards tokens CARD [SET]      which token cards are shown for a card, for its printing in a set
mtg-cards tokens --build         make `tokens.json` anew, from Scryfall's bulk data

What Scryfall doesn't say, and which token stands in for one that was never printed, is in
`tokens_by_hand.json`: for a card, [name, type line, colors, size, text] of its token, and the
set and number of the token card to show.
"""

from __future__ import annotations

import gzip
import json
import re
import shutil
import urllib.request
from collections import defaultdict
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from mtg_sim import _native

from .images import fetch
from .oracle import HEADERS, INDEX, Texts
from .tokens import APART, Kind, Look, Table, named, table, type_words
from .wording import LETTERS, keyword_of, words

Json = Any
HERE = Path(__file__).resolve().parent
BULK = HERE.parents[1] / "target/tokens"
SETS = "https://api.scryfall.com/sets"
#: Cards with these layouts are tokens and emblems, or things that nobody plays with.
SIDE_LAYOUTS = ("token", "double_faced_token", "emblem")
#: What helps to play, but is neither a token nor an emblem.
HELPERS = (
    "The Monarch", "The Initiative", "Day", "Night", "City's Blessing", "The Ring",
    "The Ring Tempts You", "Energy Reserve", "Radiation", "Start Your Engines!", "Max Speed",
    "On an Adventure", "Morph", "Manifest", "A Mysterious Creature", "Foretell", "Plot",
)  # fmt: skip

# ---- What a card creates, by its text ----

COLORS = {"white": "W", "blue": "U", "black": "B", "red": "R", "green": "G"}
KINDS = ("artifact", "enchantment", "creature", "land", "planeswalker")
NOUN = re.compile(
    r"(?:(?P<own>[A-Z][\w'\-]+(?:[ ,]+(?:[A-Z][\w'\-]+|the|of|and|to))*), an? )?"
    r"(?P<before>(?:(?:[\dX*]+/[\dX*]+|tapped|attacking|legendary|snow|white|blue|black|red|green|"
    r"colorless|and|that's|all|colors),? )*)"
    r"(?P<subtypes>(?:[A-Z][\w'\-]* )*)"
    r"(?P<types>(?:(?:artifact|enchantment|creature|land|planeswalker|Aura|Equipment|Vehicle) )*)"
    r"tokens?\b"
)
#: Those of the rules, which need no more than their names. [CR 111.10]
PREDEFINED = ("Treasure", "Food", "Gold", "Walker", "Shard", "Clue", "Blood", "Powerstone",
              "Incubator", "Map", "Junk", "Lander", "Mutagen", "Vibranium", "Heartwood")  # fmt: skip
GIVEN = re.compile(
    r"\b(flying|first strike|double strike|deathtouch|haste|hexproof|indestructible|lifelink|menace|"
    r"reach|trample|vigilance|defender|banding|changeling|prowess|infect|decayed|shroud|fear|"
    r"intimidate|flanking|horsemanship|shadow|devoid|\w+walk|toxic|crew|ward|protection|persist|"
    r"undying|wither|exalted|myriad|equip|afterlife|firebending|landfall|cumulative upkeep|training|vanishing|riot|dethrone|haunt|evolve|squad)\b"
)
#: What a card needs that its text says, whether Scryfall knows it or not.
BY_TEXT = {
    r"\bbecomes? the monarch\b": ("The Monarch",),
    r"\btakes? the initiative\b": ("The Initiative", "Undercity"),
    r"\bget the city's blessing\b|^Ascend(?: \(|$)": ("City's Blessing",),
    r"\bthe Ring tempts you\b": ("The Ring",),
    r"\bStart your engines!": ("Start Your Engines!", "Max Speed"),
    r"\bbecomes (?:day|night)\b|\b(?:Day|Night)bound\b": ("Day", "Night"),
}
#: Keywords that create tokens, in case the card doesn't explain them.
BY_KEYWORD = {
    r"\binvestigates?\b": ("Clue", "Artifact Clue", "", ""),
    r"\bincubates? ": ("Incubator", "Artifact Incubator", "", ""),
    r"\bfabricate \d": ("Servo", "Artifact Creature Servo", "", "1/1"),
    r"\bafterlife \d": ("Spirit", "Creature Spirit", "WB", "1/1", "flying"),
    r"^living weapon": ("Phyrexian Germ", "Creature Phyrexian Germ", "B", "0/0"),
    r"^for mirrodin!": ("Rebel", "Creature Rebel", "R", "2/2"),
    r"^job select": ("Hero", "Creature Hero", "", "1/1"),
    r"\bmobilize ": ("Warrior", "Creature Warrior", "R", "1/1"),
}


def wanted_by(text: str, card: str = "") -> list[Look]:
    """The tokens that a text says are created. Copies of something are not among them."""
    out: list[Look] = []
    plain = text.replace("’", "'")
    for m in re.finditer(r"(?i)\b(?:creates?|creating)\b", plain):
        # Up to the end of the paragraph: "a Food token, a 1/1 white Cat creature token, and ...".
        rest = plain[m.end() :].split("\n")[0]
        clause = re.split(r"\. (?!(?:It|They|They each|Each|Those tokens|That token) ha)", rest)[0]
        # What a token says itself is only a sign that it says something.
        clause = re.sub(r"\"[^\"]*\"", '""', clause)
        found = list(NOUN.finditer(clause))
        ends = [n.start() for n in found[1:]] + [len(clause)]
        for n, end in zip(found, ends, strict=False):
            if look := _look_of(n, clause[n.end() : end]):
                out.append(look)
    for pattern, (name, line, colors, size, *given) in BY_KEYWORD.items():
        if re.search(pattern, plain, re.I | re.M):
            shape = (size[0], size[-1]) if size else None
            out.append(Look(name, type_words(line), frozenset(colors), shape, frozenset(given)))
    return list(dict.fromkeys(out))


def helpers_by(text: str) -> list[str]:
    """The names of the helper cards, and the dungeon, that a text needs."""
    plain = text.replace("’", "'")
    return [
        n for pattern, names in BY_TEXT.items() if re.search(pattern, plain, re.M) for n in names
    ]


def _look_of(n: re.Match[str], after: str) -> Look | None:
    before, subtypes = n["before"], n["subtypes"].split()
    called = re.match(
        r"(?: with [\w ,]+?)? named ([A-Z].*?)(?= with | that| to the | at the | equal |\"|$|\.|,| for each| attached)",
        after,
    )
    if re.match(r" (?:that's a copy|that are copies|copy|copies)", after):
        return None
    kinds = [w.capitalize() for w in n["types"].split()]
    while subtypes and subtypes[0] in (
        "A",
        "An",
        "X",
        "The",
        "One",
        "That",
        "Those",
        "This",
        "Colorless",
    ):
        subtypes = subtypes[1:]
    if not subtypes and not n["own"] and not called:
        return None
    joined = " ".join(subtypes)
    if (joined in PREDEFINED or subtypes[-1:] == ["Role"]) and not kinds:
        return _predefined(joined)
    own = called[1] if called else n["own"]
    size = re.search(r"([\dX*]+)/([\dX*]+)", before)
    # What stands in quotation marks is an ability, and so is no keyword that it has.
    said = re.sub(r"\"[^\"]*\"?", " ", after)
    parts = re.split(r"\bwith\b|\bhas\b|\bhave\b", said, maxsplit=1)
    given = (
        GIVEN.findall(re.split(r"\bwhere\b|\bfor each\b|, then|\bthat's\b", parts[1])[0])
        if len(parts) > 1
        else []
    )
    if joined == "Saga":  # "A copy of target non-Saga token".
        return None
    if not kinds and not own:  # "A Tarmogoyf token": that is a card.
        return Look(joined)
    types = {*kinds, *subtypes, *(w.capitalize() for w in ("legendary", "snow") if w in before)}
    if "Vehicle" in types or "Equipment" in types or "Aura" in types:
        types.add("Artifact" if "Aura" not in types else "Enchantment")
    hue = "".join(re.findall(r"^ that's (?:\w+, )*\w+,? and \w+", after))
    colors = (
        frozenset(COLORS.values())
        if "all colors" in before + after
        else frozenset(c for w, c in COLORS.items() if re.search(rf"\b{w}\b", before + hue))
    )
    return Look(
        own or joined, frozenset(types), colors,
        (size[1], size[2]) if size else ("*", "*") if "Creature" in types else None,
        frozenset(given), '"' in after,
    )  # fmt: skip


# ---- What a card creates, by its definition ----


def created_by(definition: Json) -> Iterator[Look]:
    """The tokens in a card as the engine has it, wherever they are."""
    if isinstance(definition, list):
        for x in definition:
            yield from created_by(x)
    if not isinstance(definition, dict):
        return
    for key, value in definition.items():
        if key in ("New", "Tokens") and isinstance(value, dict) and "types" in value:
            yield from _defined(value)
        elif key == "token" and isinstance(value, dict) and "Named" in value:
            yield _predefined(words(value["Named"]).title())
        yield from created_by(value)


def _predefined(name: str) -> Look:
    if name.endswith(" Role"):
        return Look(name.removesuffix(" Role"), frozenset({"Enchantment", "Aura", "Role"}))
    if name == "Walker":
        return Look(name, frozenset({"Creature", "Zombie"}), frozenset("B"), ("2", "2"))
    return Look(name, frozenset({"Enchantment" if name == "Shard" else "Artifact", name}))


def _defined(d: Json) -> Iterator[Look]:
    def size(v: Json) -> str:
        return str(v["N"]) if isinstance(v, dict) and "N" in v else "X"

    names = [*d.get("supertypes", []), *d["types"], *d.get("subtypes", [])]
    kinds = [keyword_of(a) for a in d.get("abilities", [])]
    shape = (size(d["power"]), size(d["toughness"])) if d.get("power") is not None else None
    yield Look(
        d.get("name") or " ".join(d.get("subtypes", [])),
        frozenset(w for n in names for w in n.split()),
        frozenset(LETTERS[c] for c in d.get("colors", [])),
        shape,
        frozenset(words(k).lower() for k in kinds if k),
        None in kinds,
    )


def best(look: Look, kinds: Iterable[Kind]) -> tuple[int, Kind] | None:
    """The one that comes nearest, of those with this name."""
    # A token of a chosen type can have any name.
    same = [k for k in kinds if named(k.look.name) == named(look.name) or k.look.name == "Any"]
    found = [(k.look.distance(look), i, k) for i, k in enumerate(same)]
    return min(found)[::2] if found else None


# ---- The table ----


def bulk() -> Iterator[Json]:
    """All cards with all their printings, from a file that is fetched once."""
    BULK.mkdir(parents=True, exist_ok=True)
    path = BULK / "default_cards.jsonl.gz"
    if not path.exists():
        entries = json.loads(fetch(INDEX))["data"]
        uri = next(e["jsonl_download_uri"] for e in entries if e["type"] == "default_cards")
        part = path.with_suffix(".part")
        request = urllib.request.Request(uri, headers=HEADERS)
        with urllib.request.urlopen(request, timeout=60) as r, part.open("wb") as f:
            shutil.copyfileobj(r, f)
        part.replace(path)
    with gzip.open(path) as lines:
        for line in lines:
            if line.strip():
                yield json.loads(line)


def all_sets() -> list[Json]:
    path = BULK / "sets.json"
    if not path.exists():
        path.write_bytes(fetch(SETS))
    found: list[Json] = json.loads(path.read_bytes())["data"]
    return found


def plain_text(name: str, text: str) -> str:
    """The same for tokens that say the same: they were worded in different ways over the years."""
    text = re.sub(r"\([^)]*\)", "", text).replace(name, "~")
    text = re.sub(r"\b[Tt]his (?:creature|token|artifact|enchantment|land|permanent)\b", "~", text)
    return " ".join(text.replace("enters the battlefield", "enters").lower().split())


def text_of(card: Json) -> str:
    parts = [card.get("oracle_text", "")]
    return "\n".join(parts + [f.get("oracle_text", "") for f in card.get("card_faces", [])])


def is_near(look: Look, kind: Kind) -> bool:
    """The kind can be the token that this card is said to make."""
    if kind.look.name == "Any" and not look.name:
        return True  # The type is chosen in the game.
    d = kind.look.distance(look)
    if named(kind.look.name) != named(look.name):
        return kind.look.is_old(look)
    # Some are only named, "a Treasure token", and Everywhere doesn't say that it is a Forest.
    types, printed = look.types, kind.look.types
    return d <= APART or look.size is None and (types <= printed or printed <= types)


def build() -> Json:
    rows: list[Json] = []
    numbers: dict[Any, int] = {}
    sides: dict[str, list[int]] = {}
    where: dict[str, tuple[str, int]] = {}
    printed: dict[int, list[Json]] = {}
    related: dict[str, dict[str, None]] = defaultdict(dict)
    melded: dict[str, set[str]] = defaultdict(set)
    texts: dict[str, str] = {}
    hand = json.loads((HERE / "tokens_by_hand.json").read_text(encoding="utf-8"))
    shown = {t[5] for tokens in hand.values() for t in tokens}

    def row(name: str, line: str, colors: str, size: str, text: str, *more: str) -> int:
        key = (name, line, colors, size, plain_text(name, text), *more)
        if key not in numbers:
            numbers[key] = len(rows)
            rows.append([name, line, colors, size, text, [], *more])
        return numbers[key]

    for c in sorted(bulk(), key=lambda c: (c["released_at"], c["set"], c["collector_number"])):
        place = f"{c['set']}/{c['collector_number']}"
        lines = c.get("type_line", "")
        is_side = c["layout"] in SIDE_LAYOUTS or lines.startswith(("Token", "Dungeon"))
        if c["layout"] == "art_series":
            continue
        if not is_side or lines.startswith("Dungeon"):
            parts = [p for p in c.get("all_parts", []) if p["id"] != c["id"]]
            # "Undercity // The Initiative" is a dungeon with something else on its back.
            name = c["name"].split(" // ")[0] if is_side else c["name"]
            related[name] |= dict.fromkeys(p["id"] for p in parts)
            texts.setdefault(name, text_of(c))
            melded[name] |= {p["name"] for p in parts if p["component"] == "meld_result"}
        if not is_side:
            if place in shown:
                where[place] = (c["id"], -1)
            continue
        if c.get("image_status") in ("missing", "placeholder"):
            continue
        for side, f in enumerate(c.get("card_faces") or [c]):
            line = f.get("type_line", lines)
            fits = line.startswith(("Token", "Emblem", "Dungeon")) or f["name"] in HELPERS
            if not fits or line == "Token" and f["name"] != "Copy":
                continue
            size = f"{f['power']}/{f['toughness']}" if "power" in f else ""
            n = row(
                f["name"],
                line.removeprefix("Token").strip(),
                "".join(f.get("colors", c.get("colors", []))),
                size,
                f.get("oracle_text", ""),
            )
            printed.setdefault(n, []).append(
                {"id": c["id"], "set": c["set"], "side": side if "image_uris" in f else 0,
                 "plain": c["lang"] == "en" and not c["digital"] and not c["oversized"]}
            )  # fmt: skip
            sides.setdefault(c["id"], []).append(n)
            where.setdefault(place + "ab"[side], (c["id"], n))
            where.setdefault(place, (c["id"], n))
    for n, prints in printed.items():
        best_ones = [p for p in prints if p["plain"]] or prints
        rows[n][5] = [[p["id"], p["set"], *([p["side"]] if p["side"] else [])] for p in best_ones]

    def kinds() -> list[Kind]:
        return Table.of({"kinds": rows, "cards": {}, "sets": {}}).kinds

    every = kinds()
    by_name: dict[str, list[int]] = defaultdict(list)
    for i, k in enumerate(every):
        by_name[named(k.look.name)].append(i)
    cards: dict[str, list[int]] = {}
    for name, ids in related.items():
        wants = wanted_by(texts[name])
        found: dict[int, None] = {}
        for id in ids:
            both = sides.get(id, [])
            # The other side can be a token that this card has nothing to do with.
            its = [n for n in both if any(is_near(w, every[n]) for w in wants)]
            its = its if len(both) > 1 and its and every[both[0]].look.name != "Incubator" else both
            found |= dict.fromkeys(its)
        for w in wants:
            if name in hand or any(is_near(w, every[n]) for n in found):
                continue
            others = [n for n in by_name[named(w.name)] if is_near(w, every[n])]
            if others:
                found[min(others, key=lambda n: every[n].look.distance(w))] = None
        for helper in helpers_by(texts[name]):
            if not any(every[n].look.name == helper for n in found):
                found[by_name[named(helper)][0]] = None
        if found:
            cards[name] = list(found)
    for name in list(cards.keys() | melded.keys()):
        # What two cards become together makes tokens of its own, and so do dungeons.
        rooms = {
            every[n].look.name for n in cards.get(name, []) if "Dungeon" in every[n].look.types
        }
        more = [n for other in sorted(melded[name] | rooms - {name}) for n in cards.get(other, [])]
        if more:
            cards[name] = list(dict.fromkeys([*cards.get(name, []), *more]))
    for name, tokens in hand.items():
        for *token, place in tokens:
            id, n = where[place]
            made = row(*token, rows[n][0] if n >= 0 else token[0])
            rows[made][5] = rows[n][5] if n >= 0 else [[id, place.split("/")[0]]]
            cards.setdefault(name, []).append(made)
    sets = {s["code"]: [s.get("parent_set_code", ""), s["released_at"]] for s in all_sets()}
    return {"kinds": rows, "cards": dict(sorted(cards.items())), "sets": dict(sorted(sets.items()))}


def write(data: Json) -> None:
    """One line for each entry, so that changes can be read."""

    def line(x: Json) -> str:
        return json.dumps(x, ensure_ascii=False, separators=(",", ":"))

    def object_of(entries: dict[str, Json]) -> str:
        return "{\n" + ",\n".join(f"{line(k)}:{line(v)}" for k, v in entries.items()) + "\n}"

    kinds = "[\n" + ",\n".join(map(line, data["kinds"])) + "\n]"
    out = f'{{"kinds":{kinds},\n"cards":{object_of(data["cards"])},\n"sets":{object_of(data["sets"])}}}\n'
    (HERE / "tokens.json").write_text(out, encoding="utf-8")
    table.cache_clear()


# ---- Whether every token has its picture ----


def missing(texts: Texts) -> dict[str, list[str]]:
    """The tokens without a picture, for each card that makes them."""
    wanted: dict[str, list[Look]] = {n: wanted_by(text_of(c)) for n, c in texts.cards.items()}
    whole = {n.split(" // ")[0]: n for n in texts.cards}
    for d in json.loads(_native.definitions()):
        name = whole.get(d["name"], d["name"])
        wanted[name] = [*wanted.get(name, []), *created_by(d)]
    out: dict[str, list[str]] = {}
    for name, looks in wanted.items():
        kinds = table().of_card(name)
        for look in dict.fromkeys(looks):
            if not any(is_near(look, k) for k in kinds):
                out.setdefault(name, []).append(told(look))
        if re.search(r"\bemblem with\b", text_of(texts.cards.get(name, {}))) and not any(
            "Emblem" in k.look.types for k in kinds
        ):
            out.setdefault(name, []).append("emblem")
        for helper in helpers_by(text_of(texts.cards.get(name, {}))):
            if not any(helper == k.look.name for k in kinds):
                out.setdefault(name, []).append(helper)
    return out


def told(look: Look) -> str:
    size = "/".join(look.size or ())
    return " ".join([look.name + ":", size, "".join(sorted(look.colors)), *sorted(look.types),
                     *(f"[{k}]" for k in sorted(look.keywords))])  # fmt: skip


def main(args: list[str]) -> None:
    if args[:1] == ["--build"]:
        write(build())
    if args[:1] in ([], ["--build"]):
        texts = Texts()
        texts.update()
        found = missing(texts)
        for name, tokens in found.items():
            print(f"{name}: {'; '.join(tokens)}")
        t = table()
        print(f"{len(t.kinds)} tokens, {len(t.cards)} cards with some, {len(found)} without all")
        return
    name, code = args[0], (args[1:] or [""])[0]
    for kind in table().of_card(name):
        p = table().print_for(kind, {"set": code})
        stands = f" (a stand-in: {kind.stand_in})" if kind.stand_in else ""
        print(f"{told(kind.look)} {p.set} {p.url}{stands}")
