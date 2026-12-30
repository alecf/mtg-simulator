"""The loop that grows the library of how to play (`docs/BOT.md`, 24; `crates/bot/src/playbook.rs`).

    python -m mtg_bot.playbook look --minutes 5     play, and find out what would have been better
    python -m mtg_bot.playbook grow                 a candidate: the written rules, and trees for the rest
    python -m mtg_bot.playbook match                candidate against library. The winner is the library
    python -m mtg_bot.playbook cycle --minutes 50   these three, again and again
    python -m mtg_bot.playbook worst                the most expensive mistakes, for whoever writes rules
    python -m mtg_bot.playbook propose FILE         written rules: which of them does the data agree with?
    python -m mtg_bot.playbook exam                 the library against the heuristic player, also in unseen sets
    python -m mtg_bot.playbook status

What came of a decision doesn't depend on the library, so that all of it is kept and used again. One game of five
is never learned from: those judge. Only real games decide what gets into the library.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import time
from collections import Counter, defaultdict
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from . import games, trees
from .data import DATA
from .exam import NEVER
from .runs import RUNS, Run, run

HERE = RUNS / "playbook"
LOOKS = HERE / "looks"
CANDIDATE = HERE / "candidate.json"
#: What plays. It is in the repository, and so are the written rules, with who wrote them and why.
FOLDER = games.ROOT / "playbook"
LIBRARY, RULES, LOG = FOLDER / "library.json", FOLDER / "rules.jsonl", FOLDER / "log.jsonl"
#: Its decks still make the engine break down now and then (`docs/BOT.md`, Start here).
BROKEN = ("SOS",)
#: How sure a match has to be, in standard errors.
SURE = 2.0
#: For so many turns the real player goes on after each answer, before rules of thumb take over. Without that, they
#: say that attacks win 6 of 100 games more that really lose one (24.3).
REAL = 2
Array = np.ndarray[Any, Any]


def decks(kind: str, sets: Sequence[str] = ()) -> str:
    all_of = sorted(p.name for p in (DATA / "decks").iterdir() if (p / kind).is_dir())
    chosen = sets or [s for s in all_of if s not in (*NEVER, *BROKEN, "NEO")]
    return ",".join(str(DATA / "decks" / s / kind) for s in chosen)


def note(**what: object) -> None:
    FOLDER.mkdir(exist_ok=True)
    line = {"when": f"{datetime.now():%Y-%m-%d %H:%M}", **what}
    print(json.dumps(line), flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")


def library() -> Path:
    if not LIBRARY.exists():
        FOLDER.mkdir(exist_ok=True)
        LIBRARY.write_text(json.dumps({"margin": 0.01, "rules": [], "trees": []}) + "\n")
    return LIBRARY


class Looks:
    """All decisions that were looked into. A row for each answer but the usual one."""

    def __init__(self, files: Sequence[Path] | None = None) -> None:
        x: list[Array] = []
        better: list[Array] = []
        of: list[int] = []
        judges: list[bool] = []
        self.cases: list[dict[str, Any]] = []
        self.facts: list[str] = json.loads(subprocess.check_output([games.PROGRAM, "facts"]))
        for file in files if files is not None else sorted(LOOKS.glob("*.bin")):
            with open(file, "rb") as f:
                head = json.loads(f.readline())
                numbers: Array = np.frombuffer(f.read(), "<f4")
            if head["facts"] != self.facts:
                print(f"{file.name} has other facts, and isn't used")
                continue
            n = sum(c["answers"] for c in head["cases"])
            wide = len(self.facts)
            x.append(numbers[: n * wide].reshape(n, wide))
            better.append(numbers[n * wide :].reshape(n, 2))
            seen: set[bytes] = set()
            ends: Array = np.cumsum([c["answers"] for c in head["cases"]])
            only: Array = np.ones(n, bool)
            for c, end in zip(head["cases"], ends, strict=True):
                # The first collections had each decision twice.
                a = end - c["answers"]
                key = x[-1][a:end].tobytes() + better[-1][a:end].tobytes()
                if key in seen:
                    only[a:end] = False
                    continue
                seen.add(key)
                of += [len(self.cases)] * c["answers"]
                judges += [(c["game"] + int(file.stem)) % 5 == 0] * c["answers"]
                self.cases.append(c)
            x[-1], better[-1] = x[-1][only], better[-1][only]
        if not x:
            raise SystemExit("nothing was looked into yet: `playbook look`")
        self.x, self.halves = np.concatenate(x), np.concatenate(better)
        self.better = self.halves.mean(1)
        self.of, self.judges = np.array(of), np.array(judges)
        self.first = np.flatnonzero(np.diff(self.of, prepend=-1))
        self.names = [n for c in self.cases for n in c["text"]["cards"]]

    def fires(self, rule: dict[str, Any]) -> Array:
        """For which answers all conditions of a rule are true, as `Playbook::judge` has it."""
        out: Array = np.ones(len(self.x), bool)
        for fact, how, number in rule.get("when", []):
            c = self.x[:, self.facts.index(fact)]
            n = np.float32(number)
            out &= c >= n if how == ">=" else c <= n if how == "<=" else c == n
        if card := rule.get("card"):
            out &= np.array([n[0] == card for n in self.names])
        if target := rule.get("target"):
            out &= np.array([target in n[1] for n in self.names])
        return out

    def gain(self, says: Array, margin: float, judges: bool = True) -> tuple[float, float]:
        """How much more often it wins for each decision, if the answers are chosen by this. With its error."""
        ends: Array = np.append(self.first[1:], len(says))
        got = []
        for a, b in zip(self.first, ends, strict=True):
            if self.judges[a] == judges:
                i = a + int(np.argmax(says[a:b]))
                got.append(self.better[i] if says[i] > margin else 0.0)
        return float(np.mean(got)), float(np.std(got) / math.sqrt(len(got)))


def written() -> list[dict[str, Any]]:
    if not RULES.exists():
        return []
    return [json.loads(x) for x in RULES.read_text().splitlines() if x.strip()]


def by_rules(d: Looks, rules: Sequence[dict[str, Any]]) -> Array:
    out = np.zeros(len(d.x))
    for r in rules:
        out[d.fires(r)] += r["add"]
    return out


def grow(
    d: Looks, most: int = 600, leaves: int = 64, fewest: int = 10, calm: float = 50.0,
    step: float = 0.05, share: float = 0.4, seed: int = 1,
) -> dict[str, Any]:  # fmt: skip
    """The written rules, and trees for what those leave. As many as are best for the games that judge."""
    rng, rules = np.random.default_rng(seed), written()
    base = by_rules(d, rules)
    learn = ~d.judges
    at = trees.edges(d.x[learn])
    b = trees.cut(d.x, at)
    mine, theirs = b[learn], b[~learn]
    left = d.better[learn] - base[learn]
    check = d.better[~learn] - base[~learn]
    grown: list[dict[str, Any]] = []
    best, count = float((check**2).mean()), 0
    curve = [best]
    for i in range(most):
        tree, says = trees.grow(mine, left, at, rng, leaves, fewest, calm, step, share)
        left = left - says
        check = check - trees.say(tree, theirs)
        grown.append(tree)
        curve.append(float((check**2).mean()))
        if curve[-1] < best - 1e-7:
            best, count = curve[-1], i + 1
        if i - count > 60:
            break
    grown = grown[:count]
    says = base + sum((trees.say(t, b) for t in grown), np.zeros(len(b)))
    margins = [0.0, 0.005, 0.01, 0.02, 0.03, 0.05]
    # Fixed, and not the best of these, so that the judges stay fair.
    gains = {m: d.gain(says, m) for m in margins}
    margin = 0.01
    about = {
        "decisions": len(d.cases), "answers": len(d.x), "written": len(rules), "trees": count,
        "grown_rules": sum(len(t["leaves"]) for t in grown),
        "error": [round(curve[0], 5), round(best, 5)],
        "gain": {str(m): [round(100 * x, 2) for x in g] for m, g in gains.items()},
    }  # fmt: skip
    named = [
        {"nodes": [[d.facts[n[0]], *n[1:4]] for n in t["nodes"]], "leaves": t["leaves"]}
        for t in grown
    ]
    HERE.mkdir(parents=True, exist_ok=True)
    CANDIDATE.write_text(
        json.dumps({"margin": margin, "about": about, "rules": rules, "trees": named}) + "\n"
    )
    print(json.dumps(about), flush=True)
    return about


def look(this: Run, minutes: float, pairs: int = 60) -> int:
    """Positions from games of the library against itself. Returns how many decisions there are now."""
    LOOKS.mkdir(parents=True, exist_ok=True)
    end = min(this.until, time.time() + 60 * minutes)
    seed = max([int(p.stem) for p in LOOKS.glob("*.bin")], default=10_000)
    took = 0.0
    while time.time() + took < end:
        seed, start = seed + 1, time.time()
        file = LOOKS / f"{seed}.bin"
        games.play(
            a=library(), b=library(), decks=decks("train"), pairs=pairs, seed=seed, look=file, every=4,
            playouts=4, real=REAL, seconds=900,
        )  # fmt: skip
        took = time.time() - start
    return seed


def match(
    a: Path, b: str, where: str, most: int = 4000, seed: int = 0, each: int = 500
) -> dict[str, Any]:
    """Until one is surely better, or `most` pairs are over."""
    seed = seed or int(time.time())
    wins, spread, n = 0.0, 0.0, 0
    while n < most:
        r = games.play(a=a, b=b, decks=where, pairs=each, seed=seed + n)
        wins, n = wins + r["wins"] * each, n + each
        spread += (r["margin"] / 1.96) ** 2 * each * each
        error = math.sqrt(spread) / n
        # It is looked at again and again, so that chance has to be ruled out more strictly before the end.
        if abs(wins / n - 0.5) > (SURE if n >= most else 3.0) * error:
            break
    return {"wins": round(wins / n, 4), "error": round(error, 4), "pairs": n}


def decide(most: int = 4000) -> bool:
    """The candidate becomes the library if it wins against it."""
    r = match(CANDIDATE, str(library()), decks("exam"), most)
    better = r["wins"] - 0.5 > SURE * r["error"]
    about = json.loads(CANDIDATE.read_text())["about"]
    note(match=r, accepted=better, **about)
    if better:
        LIBRARY.write_text(CANDIDATE.read_text())
    return better


def exam(pairs: int = 1500) -> None:
    out = {}
    for what, where in (("known sets", decks("exam")), ("never seen", decks("exam", NEVER))):
        r = games.play(a=library(), b="heuristic", decks=where, pairs=pairs, seed=9)
        out[what] = [round(r["wins"], 4), round(r["margin"] / 1.96, 4)]
    note(exam="heuristic", pairs=pairs, wins=out)


def propose(file: Path) -> None:
    """Rules without `add`: the data says how much they are worth, and whether they are kept.

    A line for each: {"when": [["their_life", "<=", 4], ["cast", "=", 1]], "card": null, "target": null,
    "why": "...", "by": "..."}"""
    d = Looks()
    rules = written()
    says = by_rules(d, rules)
    kept = 0
    for line in file.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if not r.get("why") or not r.get("by"):
            raise SystemExit(f"say why, and who wrote it: {line}")
        if wrong := [w[0] for w in r.get("when", []) if w[0] not in d.facts]:
            raise SystemExit(f"there are no facts {wrong}: `mtg-bot facts` lists them")
        fires = d.fires(r)
        verdict: dict[str, Any] = {"why": r["why"], "times": int(fires.sum())}
        learn, judge = fires & ~d.judges, fires & d.judges
        if learn.sum() < 30 or judge.sum() < 8:
            print(json.dumps({**verdict, "kept": False, "because": "it hardly ever comes up"}))
            continue
        left = d.better - says
        # With few cases, it is moved towards nothing.
        add = float(left[learn].sum() / (learn.sum() + 50))
        there = float(left[judge].mean())
        error = float(left[judge].std() / math.sqrt(judge.sum()))
        verdict |= {"add": round(add, 4), "judges": round(there, 4), "error": round(error, 4)}
        keep = add * there > 0 and abs(there) > error
        # What isn't usual is only done if it is better. So this one can stop another rule, and nothing else.
        verdict["means"] = "do it more" if add > 0 else "the heuristic player is right not to"
        print(json.dumps({**verdict, "kept": keep}), flush=True)
        if keep:
            kept += 1
            r["add"] = round(add, 4)
            r["seen"] = int(fires.sum())
            rules.append(r)
            says[fires] += r["add"]
            FOLDER.mkdir(exist_ok=True)
            with open(RULES, "a", encoding="utf-8") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{kept} kept. Then: grow, match")


def scores(d: Looks, file: Path) -> Array:
    """What a library says about each answer."""
    v = json.loads(file.read_text())
    out = by_rules(d, v["rules"])
    for t in v["trees"]:
        where: Array = np.zeros(len(d.x), np.int64)
        if not t["nodes"]:
            where[:] = -1
        for i, (fact, most, left, right) in enumerate(t["nodes"]):
            here = np.flatnonzero(where == i)
            low = d.x[here, d.facts.index(fact)] <= np.float32(most)
            where[here] = np.where(low, left, right)
        out += np.array(t["leaves"])[-1 - where]
    return out


def worst(count: int) -> None:
    """Where the library loses most: first in sums, then single decisions."""
    d = Looks()
    file = library()
    says, margin = scores(d, file), json.loads(file.read_text())["margin"]
    ends: Array = np.append(d.first[1:], len(says))
    lost: dict[str, float] = defaultdict(float)
    times: Counter[str] = Counter()
    found = []
    for n, (a, b) in enumerate(zip(d.first, ends, strict=True)):
        i = int(np.argmax(says[a:b]))
        chosen = i + 1 if says[a + i] > margin else 0
        halves = np.vstack([np.zeros(2), d.halves[a:b]])
        halves = halves - halves[chosen]
        # The first half says which one would have been best, and the second one how much that is.
        better = int(np.argmax(halves[:, 0]))
        text = d.cases[n]["text"]
        what = f"{text['asked']}, {text['step']}, {'my' if text['my_turn'] else 'their'} turn"
        lost[what] += float(halves[better, 1])
        times[what] += 1
        found.append((float(halves.min(1).max()), n, chosen, int(halves.min(1).argmax())))
    print("lost for each decision, in points of winning, and how often it comes up:")
    for what, x in sorted(lost.items(), key=lambda t: -t[1])[:12]:
        print(f"  {100 * x / times[what]:5.1f}  {times[what]:6}  {what}")
    print("\nsingle decisions, where all games agree:")
    for much, n, chosen, better in sorted(found, reverse=True)[:count]:
        t = dict(d.cases[n]["text"])
        answers = t.pop("answers")
        for not_needed in ("judged", "cards"):
            t.pop(not_needed)
        print(f"\n+{100 * much:.0f}: did [{answers[chosen]}], better [{answers[better]}]")
        print("  " + json.dumps(t, ensure_ascii=False))


def cycle(this: Run, minutes: float) -> None:
    """Looks for a while, grows from everything, and lets games decide. Until the time is over."""
    n = 0
    while not this.is_over():
        n += 1
        look(this, minutes)
        if this.is_over():
            break
        grow(Looks(), seed=n)
        decide()


def main(args: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "what",
        choices=["look", "grow", "match", "cycle", "worst", "propose", "exam", "status"],
    )
    ap.add_argument("file", nargs="?", type=Path)
    ap.add_argument("--minutes", type=float, default=5)
    ap.add_argument("--each", type=float, default=8, help="minutes of looking in each cycle")
    ap.add_argument("--count", type=int, default=20)
    given = ap.parse_args(args)
    games.build()
    if given.what in ("look", "cycle"):
        purpose = "to grow the library of rules for playing"
        with run(f"playbook-{given.what}", purpose, given.minutes, vars(given)) as this:
            if given.what == "look":
                look(this, given.minutes)
            else:
                cycle(this, given.each)
    elif given.what == "grow":
        grow(Looks())
    elif given.what == "match":
        decide()
    elif given.what == "worst":
        worst(given.count)
    elif given.what == "propose":
        propose(given.file)
    elif given.what == "exam":
        exam()
    else:
        v = json.loads(library().read_text())
        print(json.dumps({**v.get("about", {}), "written": len(v["rules"])}))
        if LOG.exists():
            print("\n".join(LOG.read_text().splitlines()[-given.count :]))


if __name__ == "__main__":
    main()
