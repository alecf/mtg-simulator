"""What a program can find wrong with a card that somebody wrote, without reading it.

- `lint`: words of the text that the definition has no trace of, and references to nothing.
- `mutants`: the definition with one thing left out or changed. Tests that don't notice are too weak.
- `play`: random games through the playtester, with everything the engine checks about itself.
"""

from __future__ import annotations

import json
import random
import re
from collections.abc import Iterator, Sequence
from typing import Any

from mtg_cards.parse import COLORS, NUMBERS
from mtg_sim import _native, simulate

from .decks import Imported
from .oracle import Texts
from .session import Session

Json = Any

# ---- RON, as far as it is needed here ----


def closing(ron: str, start: int) -> int:
    """Where the bracket that opens at `start` closes."""
    depth, i = 0, start
    while i < len(ron):
        c = ron[i]
        if c == '"':
            i += 1
            while ron[i] != '"':
                i += 2 if ron[i] == "\\" else 1
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if not depth:
                return i
        i += 1
    raise ValueError("a bracket never closes")


def elements(ron: str, start: int) -> list[tuple[int, int]]:
    """Where the parts of the list are that opens at `start`."""
    end, out, i = closing(ron, start), [], start + 1
    begin = i
    while i < end:
        if ron[i] in "([{":
            i = closing(ron, i)
        elif ron[i] == '"':
            i = ron.index('"', i + 1)
            while ron[i - 1] == "\\":
                i = ron.index('"', i + 1)
        elif ron[i] == ",":
            out.append((begin, i))
            begin = i + 1
        i += 1
    out.append((begin, end))
    return [(a, b) for a, b in out if ron[a:b].strip()]


def fills(draft: str, ron: str, parts: Sequence[int] = ()) -> list[tuple[int, int]] | None:
    """Where in a definition the parts are that a draft leaves open, if the rest is the same.
    `parts` says how many abilities each of them is, if it isn't one."""
    out: list[tuple[int, int]] = []
    at = 0
    for i, fixed in enumerate(re.split(r"TODO\d+", draft)):
        if i:
            start = at
            for left in range(parts[i - 1] if len(parts) >= i else 1, 0, -1):
                while at < len(ron) and ron[at] not in ",)]}":
                    at = closing(ron, at) + 1 if ron[at] in "([{" else at + 1
                    if at < len(ron) and ron[at - 1] == '"':
                        at = ron.index('"', at) + 1
                if left > 1:
                    at += 1
            out.append((start, at))
        if not ron.startswith(fixed, at):
            return None
        at += len(fixed)
    return out if at == len(ron) else None


def count_of(fill: str) -> int:
    """How many abilities these are."""
    return len(elements(f"[{fill}]", 0))


# ---- Lint ----

KEYWORDS = """deathtouch,defender,double strike,first strike,flash,flying,haste,hexproof,
indestructible,lifelink,menace,reach,trample,vigilance,shroud,infect,wither""".replace("\n", "")
TYPES = ("creature", "artifact", "enchantment", "land", "planeswalker", "instant", "sorcery")


def bare(text: str) -> str:
    """Without reminders, and without what a card gives to others in quotation marks."""
    return re.sub(r"\([^)]*\)", "", text)


def lint(name: str, text: str, ron: str) -> list[str]:
    """What looks forgotten in what was written for a line. Nearly every line of the cards that the
    parser makes passes, so these are worth a look."""
    out = []
    text = bare(text)
    for part in {name, name.partition(",")[0], *name.split(" // ")}:
        text = text.replace(part, "~")
    low = text.lower()

    def lacks(what: str, *traces: str) -> None:
        if not any(t in ron for t in traces):
            out.append(
                f'the text says "{what}", but the definition has no {" or ".join(traces[:4])}'
            )

    if re.search(r"\btargets?\b", low) and not re.search(
        r"(?:becomes?|is) the target|(?:that|only|which|and) targets?\b", low
    ):
        lacks("target", "targets:", "Named(", "Keyword(")
    if re.search(r"\bmay\b", low):
        lacks("may", "May", "min:", "anybody:", "AlternativeCost", "OptionalCost", "MoreLands",
              "ptional", "AsThough", "Named(", "up_to", "Search", "repeat: true",
              "CastFree(")  # fmt: skip
    if re.search(r"\bother\b|(?<!or )\banother\b", low):
        lacks("other", "Other", "Not(", "Named(", "ifferent", "Target(1)")
    if re.search(r"\bopponents?\b", low):
        lacks("opponent", "Opponent", "Defend", "Not(You)", "Named(", "opponent: ")
    if "at random" in low:
        lacks("at random", "andom")
    if "once each turn" in low:
        lacks("once each turn", "per_turn", "do_once", "once")
    if "as a sorcery" in low:
        lacks("as a sorcery", "sorcery_speed", "Named(")
    if m := re.search(r"\bnon(?!e\b|combat)[a-z-]+\b", low):
        lacks(m[0], "Not(")
    if "Lasting(" in ron and "until:" not in ron and not re.search(r"end of turn|this turn", low):
        out.append("`Lasting` ends with the turn, but the text has no such limit")
    if "until end of turn" in low:
        lacks("until end of turn", "Lasting(", "Rules(", "MayPlay", "Permit", "Act(", "Become",
              "Copy", "until", "keep")  # fmt: skip
    for word in KEYWORDS.split(","):
        if re.search(rf"\b{word}\b", low):
            lacks(word, word.title().replace(" ", ""), word)
    for word, color in COLORS.items():
        if re.search(rf"\b{word}\b", low):
            lacks(word, color)
    kinds = re.sub(r"as a sorcery|(?:this|that|the|those|enchanted|equipped) \w+", "", low)
    for word in TYPES:
        if re.search(rf"\b{word}s?\b", kinds):
            lacks(word, word.capitalize(), "Named(", "Token", "AnyTarget", "Act(")
    # Numbers, as digits or words, and the mana that something costs or makes.
    there = {int(n) for n in re.findall(r"\d+", ron)}
    said = {int(n) for n in re.findall(r"(?<![{\w])\d+(?![}\w])", text)}
    said |= {n for w, n in NUMBERS.items() if n > 1 and re.search(rf"\b{w}\b", low)}
    if lost := sorted(n for n in said - there if n > 2):
        out.append(f"the text has {', '.join(map(str, lost))}, but the definition doesn't")
    for cost in set(re.findall(r"(?:\{[^}TQE]+\})+", text)):
        if cost not in ron and "AddMana" not in ron:
            out.append(f"{cost} isn't in the definition")
    return out


#: What a keyword remembers for the other abilities of its card.
KEEPS = {"exiled": "Hideaway", "devoured": "Devour"}
#: What the engine puts there itself: who or what an amount is worked out for, what a lasting
#: effect is about, the opponent who chooses the mode, and who votes.
GIVEN = {"them", "candidate", "#those", "chooser", "voter"}
#: Somebody who is only a target because they have more of something: Oath of Druids.
COMPARED = "Player, Among(OpponentsOf("


def dangling(ron: str) -> list[str]:
    """References to what nothing sets. In a game these are simply empty."""
    out = []
    # Each card that is put there, for who does it.
    ron = re.sub(r'\bput_by: (Owner|Controller)\(Slot\("it"\)\)', "put_by: You", ron)
    for used, made in (
        (
            "Slot",
            r'\b(?:slot|other|into|winners|as|called|dealt|excess|all|optional|opponent): (?:Some\()?"{}"'
            r'|(?:ChooseOpponent|ThisWay)\("{}"\)|Vote\((?:Secret\()?Words\([^)]*"{}"',
        ),
        ("Linked", r'Link(?:Anew|To)?\("{}"[,)]|link: "{}"|remembers: \[[^\]]*"{}"'),
    ):
        for name in set(re.findall(rf'\b{used}\("([^"]+)"\)', ron)):
            if used == "Linked" and f"word: {KEEPS.get(name)}," in ron:
                continue
            if name == "it" and any(
                x in ron for x in ("Rules(each: ", "NextSpell(", "AttackCost(", "if_attacks: ")
            ):
                continue  # Each of them, or that spell, or each attacker, in the rules for it.
            if name in GIVEN:
                continue
            if name == "it" and re.search(r"\b(?:Boost|Base|Most|AttackCost|BlockCost)\(", ron):
                continue  # Each of those that it changes, compares or is paid for.
            if name == "source" and "Damage(source: " in ron:
                continue  # Each of those that deal damage.
            if not re.search(made.replace("{}", re.escape(name)), ron):
                out.append(f'{used}("{name}") is used, but nothing sets it')
    # In the filters for spells and abilities, `targets` says what these target.
    for m in re.finditer(r"\btargets: \[(?=\()", ron):
        # The effects are in the same brackets as the targets.
        depth, start = 0, m.start()
        while start and depth >= 0:
            start -= 1
            depth += {")": 1, "]": 1, "(": -1, "[": -1}.get(ron[start], 0)
        if ron[:start].endswith("Abilities"):
            continue  # What the abilities that something is about have as targets.
        body = ron[start : closing(ron, start) + 1]
        count = len(elements(ron, m.end() - 1))
        for n in sorted({int(n) for n in re.findall(r"\bTarget\((\d+)\)", body)}):
            if n >= count and "modes:" not in body and body.count("targets:") == 1:
                out.append(f"Target({n}) is used, but there are {count} targets")
        if body.count("targets:") == 1 and "modes:" not in body:
            for n in range(count):
                if (
                    f"Target({n})" not in body
                    and "Targets" not in body
                    and "AllTargets" not in body
                    and COMPARED not in body
                    # "Choose target opponent who has more life than you do. You gain 3 life."
                    and "as_chosen: [" not in body
                ):
                    out.append(f"nothing happens to Target({n})")
    if (
        re.search(r"\bTarget\(\d", ron)
        and "targets:" not in ron
        and "Enchant" not in ron
        and "Named" not in ron
    ):
        out.append("Target(..) is used, but there are no targets")
    return out


# ---- Mutants ----

LISTS = re.compile(r"\b(?:effects|then|or_else|does|options|abilities): \[")
FILTERS = re.compile(r"\b(?:what|whom|of|source|to|from): \[")


def mutants(ron: str, spans: Sequence[tuple[int, int]]) -> Iterator[tuple[str, str, bool]]:
    """Within these spans: what was done, the changed definition, and whether a test has to notice.
    Filters are only worth a second look: `you control` may be implied by the rest."""

    def without(a: int, b: int) -> str:
        rest = ron[b:].lstrip(" ")
        return ron[:a] + (rest[1:] if rest.startswith(",") else rest)

    def inside(at: int) -> bool:
        return any(a <= at < b for a, b in spans)

    def short(x: str) -> str:
        x = x.strip()
        return x if len(x) <= 90 else x[:87] + "..."

    seen: set[tuple[int, int]] = set()
    whole = re.search(r"\babilities: \[", ron)
    for pattern, strict in ((LISTS, True), (FILTERS, False)):
        for m in pattern.finditer(ron):
            for a, b in elements(ron, m.end() - 1):
                a += len(ron[a:b]) - len(ron[a:b].lstrip())
                if (a, b) not in seen and inside(a):
                    seen.add((a, b))
                    yield f"without `{short(ron[a:b])}`", without(a, b), strict
    assert whole or not spans
    for m in re.finditer(r"\bonly_if: ", ron):
        if inside(m.start()):
            i = m.end()
            while ron[i] not in ",)":
                i = closing(ron, i) + 1 if ron[i] in "([" else i + 1
            yield f"without `{short(ron[m.start() : i])}`", without(m.start(), i), True
    for m in re.finditer(r"\bN\((\d+)\)", ron):
        if inside(m.start()):
            # 99 is how "any number" is written, so it is another number only if it is few.
            more = f"N({int(m[1]) + 1})" if int(m[1]) < 99 else "N(1)"
            near = short(ron[max(0, m.start() - 25) : m.end()])
            yield (
                f"{more} in the place of `...{near}`",
                ron[: m.start()] + more + ron[m.end() :],
                True,
            )


# ---- Play ----


def play(names: Sequence[str], texts: Texts | None = None, seed: int = 1) -> list[str]:
    """Random games with these cards: some quick ones that check every promise of the engine, and
    some as the page of the playtester has them."""
    lands = {"City of Brass": 14, "Command Tower": 0, "Forest": 2, "Island": 2, "Swamp": 2,
             "Mountain": 2, "Plains": 2, "Hill Giant": 3, "Shock": 2, "Mind Stone": 3}  # fmt: skip
    deck = {n: c for n, c in lands.items() if c} | dict.fromkeys(
        names, max(1, min(4, 40 // max(1, len(names))))
    )
    out = []
    try:
        for o in simulate([deck, deck], games=12 + 4 * len(names), seed=seed, agents="Random",
                          check_invariants=True, decision_limit=3000, starting_life=60):  # fmt: skip
            if o.aborted not in (None, "DecisionLimit"):
                out.append(f"a random game was aborted: {o.aborted}")
    except (ValueError, BaseException) as e:
        if isinstance(e, KeyboardInterrupt):
            raise
        out.append(f"a random game failed: {e}")
        return out
    # Each card in play, in a hand, and in a graveyard, with somebody who clicks on anything.
    from mtg_sim import Position, Side

    rng = random.Random(seed)
    permanent = permanents(names)
    for i in range(0, len(names), 4):
        some = list(names[i : i + 4])
        lands_there = [
            b for b in ("Plains", "Island", "Swamp", "Mountain", "Forest") for _ in "123"
        ]
        side = Side([*lands_there, "Hill Giant", *(n for n in some if n in permanent)],
                    hand=[*some, "Shock"], graveyard=some, library=dict.fromkeys([*some, "Forest"], 9))  # fmt: skip
        s = Session(Imported(), ("human", "human"), seed=seed + i, texts=texts,
                    position=Position([side, side]), stop_always=True)  # fmt: skip
        try:
            for step in range(250):
                d = s._decision()
                if d is None:
                    break
                me = d["decider"]
                options = s.view(me)["question"]["options"]
                # Something rather than nothing, most of the time.
                more = [j for j, o in enumerate(options) if o["text"] != "Pass"]
                chosen = (
                    rng.choice(more) if more and rng.random() < 0.7 else rng.randrange(len(options))
                )
                s.pick(me, chosen)
                if step % 50 == 0:
                    s.view(1 - me)
        except Exception as e:
            out.append(f"the playtester fails with {', '.join(some)}: {type(e).__name__} {e}")
    return out


def permanents(names: Sequence[str]) -> set[str]:
    kinds = {"Artifact", "Creature", "Enchantment", "Land", "Planeswalker", "Battle"}
    wanted = set(names)
    return {
        c["name"]
        for c in json.loads(_native.definitions())
        if c["name"] in wanted and kinds & set(c["types"]) and "Aura" not in c.get("subtypes", [])
    }
