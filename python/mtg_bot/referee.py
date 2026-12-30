"""The referee: a fixed program that decides whether a candidate replaces the champion (`docs/BOT_OUTLINE.md`, 5).

    python -m mtg_bot.referee judge --candidate runs/B/net.bin --champion heuristic --decks FOLDER \\
        --opponents idle montecarlo:40 --purpose "sees tricks" --predicted 2 --refuted-if "no gain"
    python -m mtg_bot.referee copies --number 200 --decks FOLDER --log runs/copies/log.jsonl
    python -m mtg_bot.referee circles
    python -m mtg_bot.referee log

A bot is what `mtg-bot play` calls a pilot: a name, or the file of a network or library. The same program plays both. The
stages come one after the other, the cheapest first, and the first that isn't passed ends it. No decision is a rejection.
What isn't tested, such as puzzles while there are none, is said in the verdict.

Nobody who builds bots changes the limits here. It needs neither PyTorch nor anything else from the training.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import subprocess
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from . import evidence, logbook
from .evidence import FAST, SLOW, Kind, Known
from .logbook import Log, digest

ROOT = Path(__file__).resolve().parents[2]
PROGRAM = ROOT / "target/bot/mtg-bot"
LOG = ROOT / "runs/referee/log.jsonl"
#: These sets are for final exams only (`exam.py`), which are no matter of the referee.
FINAL = ("FRA", "HOB", "MSH")
#: More groups of decks than this would each be tested by too few games.
GROUPS = 6


class Broken(Exception):
    """The program ended with an error or never: a bot broke down, or gave an answer that isn't allowed."""


class Refused(Exception):
    """This can't be judged at all, so it isn't an attempt."""


class Rejected(Exception):
    pass


@dataclass(frozen=True)
class Bot:
    pilot: str
    #: It thinks for long, so that fewer games have to do.
    slow: bool = False

    @staticmethod
    def named(pilot: str) -> Bot:
        return Bot(pilot, pilot.startswith(("montecarlo:", "search:")))

    def id(self) -> str:
        """What it is, whatever its file is called."""
        file = Path(self.pilot)
        what = file.read_bytes() if file.is_file() else self.pilot.encode()
        return hashlib.sha256(what).hexdigest()[:16]

    def about(self) -> dict[str, Any]:
        return {"pilot": self.pilot, "slow": self.slow, "id": self.id()}


def patience(games: int) -> float:
    """Seconds for so many games. No bot within the limit needs as long, but one game that never ends would stop everything."""
    return 600 + 120.0 * games


@dataclass(frozen=True)
class Match:
    #: Of each pair, for the first bot.
    results: Any
    #: The names of the two decks of each pair.
    between: list[Any]
    #: Games that broke down, never ended, or grew too large.
    unfinished: int
    #: For a decision in which there is a choice, for each bot.
    ms: tuple[float, float]


class Table(Protocol):
    """Where the games are played. In tests, nobody plays, and results are drawn."""

    def play(
        self, a: str, b: str, decks: str, pairs: int, seed: int, *,
        own: bool = False, alone: bool = False, seconds: float | None = None,
    ) -> Match: ...  # fmt: skip

    def leaks(self, bot: str, decks: str, pairs: int, seed: int) -> dict[str, Any]: ...

    def version(self) -> str: ...


@dataclass(frozen=True)
class Program:
    path: Path = PROGRAM
    #: Further words for it, about both bots, such as `best=1`.
    options: tuple[str, ...] = ()

    def _run(self, args: Sequence[str], alone: bool, seconds: float | None) -> dict[str, Any]:
        env = {**os.environ, "RAYON_NUM_THREADS": "1"} if alone else None
        try:
            done = subprocess.run(
                [self.path, *args, *self.options],
                capture_output=True,
                text=True,
                timeout=seconds,
                env=env,
            )
        except subprocess.TimeoutExpired:
            raise Broken(f"no end after {seconds:.0f} s: {' '.join(args)}") from None
        if done.returncode:
            raise Broken(f"{' '.join(args)}: {done.stderr.strip()[-500:]}")
        out: dict[str, Any] = json.loads(done.stdout)
        return out

    def play(
        self, a: str, b: str, decks: str, pairs: int, seed: int, *,
        own: bool = False, alone: bool = False, seconds: float | None = None,
    ) -> Match:  # fmt: skip
        args = [f"a={a}", f"b={b}", f"decks={decks}", f"pairs={pairs}", f"seed={seed}", "each=1"]
        r = self._run(["play", *args, f"own={int(own)}"], alone, seconds)
        results = np.array(r["each"], dtype=float)
        if len(results) != pairs:
            raise Broken(f"{len(results)} pairs were played instead of {pairs}")
        # Half a game was given for each. A bot that is about to lose could profit from that, so they count as lost, also
        # when the opponent is to blame: a few games in thousands, and never in favor of the candidate.
        for pair in r["unfinished"]:
            results[pair] -= 0.25
        return Match(results, r["between"], len(r["unfinished"]), (r["ms"][0], r["ms"][1]))

    def leaks(self, bot: str, decks: str, pairs: int, seed: int) -> dict[str, Any]:
        args = [f"decks={decks}", f"pairs={pairs}", f"seed={seed}"]
        return self._run(["leak", bot, *args], False, patience(3 * pairs))

    def version(self) -> str:
        return " ".join([hashlib.sha256(self.path.read_bytes()).hexdigest()[:16], *self.options])


@dataclass(frozen=True)
class Rule:
    """The limits. Only tests make another one than this."""

    fast: Kind = FAST
    slow: Kind = SLOW
    #: Milliseconds for a decision in which there is a choice, on one core.
    ms: float = 150.0
    #: How much longer than a champion that searches as well.
    longer: float = 1.10
    #: What the winning chance lost in puzzles may grow by.
    puzzles: float = 0.01
    small_pairs: int = 100
    small_least: float = 0.45
    #: Of all games of a longer match.
    unfinished: float = 0.001
    guard: float = 0.03
    #: Pairs for looking for leaks, and three times these for measuring time. Slow bots get fewer.
    check_pairs: tuple[int, int] = (10, 3)


@dataclass(frozen=True)
class Setting:
    """What is played with."""

    decks: str
    #: Other ones, where there are enough of them.
    confirm_decks: str = ""
    #: Names of decks. Without any, each deck is a group if there are few.
    groups: Mapping[str, Sequence[str]] = field(default_factory=dict)
    opponents: tuple[Bot, ...] = ()
    #: Random numbers that go with the bot instead of the seat.
    own: bool = False
    #: How much winning chance it loses in puzzles on average, from 0 to 1.
    puzzles: Callable[[Bot], float] | None = None
    #: A command that has to end without an error.
    tests: tuple[str, ...] = ()

    def folders(self) -> list[Path]:
        return [Path(f) for d in (self.decks, self.confirm_decks) if d for f in d.split(",")]


@dataclass
class Trial:
    candidate: Bot
    champion: Bot
    setting: Setting
    table: Table
    log: Log
    rule: Rule
    attempt: str
    #: If it isn't empty: why there are no checks this time.
    unchecked: str = ""
    stages: dict[str, dict[str, Any]] = field(default_factory=dict)
    untested: list[str] = field(default_factory=list)
    _confirmed: Match | None = None

    @property
    def kind(self) -> Kind:
        slow = self.candidate.slow or self.champion.slow
        return self.rule.slow if slow else self.rule.fast

    def seed(self, stage: str) -> int:
        return self.log.seed(self.attempt, stage)

    def play(self, a: Bot, b: Bot, decks: str, seed: int, batch: int, pairs: int) -> Match:
        """The batch with this number. All of a stage come from its one seed."""
        seed = int(digest(f"{seed}/{batch}")[:15], 16)
        own, seconds = self.setting.own, patience(2 * pairs)
        return self.table.play(a.pilot, b.pilot, decks, pairs, seed, own=own, seconds=seconds)

    def whole(self, a: Bot, b: Bot, decks: str, seed: int, pairs: int) -> Match:
        """A match of fixed length."""
        size = self.kind.batch
        sizes = [min(size, pairs - n) for n in range(0, pairs, size)]
        all_ = [self.play(a, b, decks, seed, i, n) for i, n in enumerate(sizes)]
        return Match(
            np.concatenate([m.results for m in all_]),
            [two for m in all_ for two in m.between],
            sum(m.unfinished for m in all_),
            all_[-1].ms,
        )

    # The stages. Each notes what it found, also if it then rejects.

    def checks(self, note: dict[str, Any]) -> None:
        if self.unchecked:
            self.skip(note, "checks", self.unchecked)
            return
        if self.setting.tests:
            done = subprocess.run(self.setting.tests, cwd=ROOT, capture_output=True, text=True)
            note["tests"] = "failed" if done.returncode else "passed"
            if done.returncode:
                raise Rejected(f"the tests fail: {(done.stdout + done.stderr)[-500:]}")
        else:
            self.skip(note, "tests", "no command was given")
        pairs = self.rule.check_pairs[self.kind is self.rule.slow]
        seed, decks = self.seed("checks"), self.setting.decks
        self.time(note, seed, decks, pairs)
        found = self.table.leaks(self.candidate.pilot, decks, pairs, seed)
        note["leaks"] = found
        if found["broken"]:
            raise Rejected("a game broke down")
        if found["leaks"] or not found["decisions"]:
            raise Rejected(
                f"it knows what it can't know: {found['first'] or 'nothing was compared'}"
            )

    def time(self, note: dict[str, Any], seed: int, decks: str, pairs: int) -> None:
        """On one core, in the same games, and the middle one of three, because other programs run as well."""
        # Half a minute for each of the two in a game would be about 200 decisions at the limit.
        seconds = 60 + 2 * pairs * 2 * 200 * self.rule.ms / 1000
        found = []
        # One pair is enough to see that a bot is much too slow, which it would be for a long time in all of them.
        for i, n in enumerate((1, pairs, pairs, pairs)):
            m = self.table.play(
                self.candidate.pilot, self.champion.pilot, decks, n, seed + i, alone=True, seconds=seconds
            )  # fmt: skip
            if m.unfinished:
                raise Rejected("a game wasn't finished")
            if m.ms[0] > 2 * self.rule.ms:
                raise Rejected(f"far too slow: {m.ms[0]:.0f} ms for a decision")
            found.append(m.ms)
        mine, theirs = sorted(found[1:])[1]
        note["ms"] = [round(mine, 3), round(theirs, 3)]
        if mine > self.rule.ms:
            raise Rejected(f"too slow: {mine:.0f} ms for a decision")
        if self.candidate.slow and self.champion.slow and mine > self.rule.longer * theirs:
            raise Rejected(
                f"it thinks for longer than the champion: {mine:.1f} and {theirs:.1f} ms"
            )

    def puzzles(self, note: dict[str, Any]) -> None:
        if self.setting.puzzles is None:
            self.skip(note, "puzzles", "there are none")
            return
        lost = [self.setting.puzzles(b) for b in (self.candidate, self.champion)]
        note["lost"] = lost
        # Written like this, a result that is no number is rejected too.
        if not lost[0] - lost[1] <= self.rule.puzzles:
            raise Rejected(f"{100 * (lost[0] - lost[1]):.1f} points more lost")

    def small(self, note: dict[str, Any]) -> None:
        pairs = self.rule.small_pairs
        m = self.play(self.candidate, self.champion, self.setting.decks, self.seed("small"), 0, pairs)  # fmt: skip
        note |= {"pairs": pairs, "wins": float(m.results.mean()), "unfinished": m.unfinished}
        if m.unfinished:
            raise Rejected(f"{m.unfinished} games weren't finished")
        if note["wins"] < self.rule.small_least:
            raise Rejected(f"only {note['wins']:.1%} in the small match")

    def main(self, note: dict[str, Any]) -> None:
        kind, seed = self.kind, self.seed("main")
        results: Any = np.zeros(0)
        means, variances, unfinished, said = [], [], 0, 0
        for i in range(kind.most // kind.batch):
            m = self.play(self.candidate, self.champion, self.setting.decks, seed, i, kind.batch)
            results = np.concatenate([results, m.results])
            unfinished += m.unfinished
            means.append(results.mean())
            variances.append(results.var())
            said = int(evidence.sequential(np.array(means), np.array(variances), kind)[0])
            if said:
                break
        note |= {"pairs": len(results), "wins": means[-1], "spread": variances[-1] ** 0.5}
        note |= {"unfinished": unfinished, "said": ["open", "better", "no better"][said]}
        self.finished(unfinished, len(results))
        if said != 1:
            raise Rejected("possibly small: the main match is open" if not said else "no better")

    def confirm(self, note: dict[str, Any]) -> None:
        decks = self.setting.confirm_decks or self.setting.decks
        seed = self.seed("confirm")
        m = self.whole(self.candidate, self.champion, decks, seed, self.kind.confirm)
        self._confirmed = m
        note |= self.result(m)
        self.finished(m.unfinished, len(m.results))
        if not evidence.is_better(m.results):
            raise Rejected("the second match doesn't confirm it")

    def guards(self, note: dict[str, Any]) -> None:
        """All of them are played, so that the log has all weaknesses and not only the first."""
        failed = self.deck_guards(note) + self.opponent_guards(note)
        if failed:
            raise Rejected(f"maybe more than 3 points worse: {', '.join(failed)}")

    def deck_guards(self, note: dict[str, Any]) -> list[str]:
        """With the games of the confirmation. Against itself, the champion would win half of them."""
        assert self._confirmed is not None
        m = self._confirmed
        names = sorted({d for two in m.between for d in two})
        groups = self.setting.groups or ({n: [n] for n in names} if len(names) <= GROUPS else {})
        if not groups:
            self.skip(note, "groups of decks", f"there are {len(names)} decks and no groups")
            return []
        note["decks"], failed = {}, []
        for name, results in evidence.by_group(m.between, m.results, groups).items():
            if not self.guard(note["decks"], name, results - 0.5):
                failed.append(f"with {name}")
        return failed

    def opponent_guards(self, note: dict[str, Any]) -> list[str]:
        note["opponents"], failed = {}, []
        # The match against the champion itself is the confirmation.
        others = [o for o in self.setting.opponents if o.id() != self.champion.id()]
        if not others:
            self.skip(note["opponents"], "opponents", "none was given")
        for o in others:
            pairs = self.rule.slow.guard if o.slow else self.kind.guard
            # The same games for both, so that luck counts less.
            seed = self.seed(f"against {o.pilot}")
            both = [
                self.whole(b, o, self.setting.decks, seed, pairs)
                for b in (self.candidate, self.champion)
            ]
            ok = self.guard(note["opponents"], o.pilot, both[0].results - both[1].results)
            about = {"id": o.id(), "candidate": self.result(both[0]), "champion": self.result(both[1])}  # fmt: skip
            note["opponents"][o.pilot] |= about
            if not ok:
                failed.append(f"against {o.pilot}")
        return failed

    def guard(self, note: dict[str, Any], name: str, difference: Any) -> bool:
        ok = evidence.is_surely_no_worse(difference, self.rule.guard)
        mean = float(np.mean(difference)) if len(difference) else 0.0
        error = evidence.error(difference) if len(difference) > 1 else None
        note[name] = {"pairs": len(difference), "difference": mean, "error": error, "ok": ok}
        return ok

    # What they share.

    def result(self, m: Match) -> dict[str, Any]:
        wins, error = float(m.results.mean()), evidence.error(m.results)
        return {"pairs": len(m.results), "wins": wins, "error": error, "unfinished": m.unfinished}

    def finished(self, unfinished: int, pairs: int) -> None:
        # One may always happen: the engine has errors too.
        if unfinished > max(1, self.rule.unfinished * 2 * pairs):
            raise Rejected(f"{unfinished} of {2 * pairs} games weren't finished")

    def skip(self, note: dict[str, Any], what: str, why: str) -> None:
        self.untested.append(what)
        note[what] = f"not tested: {why}"

    def run(self) -> tuple[bool, str]:
        for stage in (self.checks, self.puzzles, self.small, self.main, self.confirm, self.guards):
            note = self.stages[stage.__name__] = {}
            start = time.time()
            try:
                stage(note)
            except Rejected as e:
                return False, f"{stage.__name__}: {e}"
            except Broken as e:
                return False, f"{stage.__name__}: crash: {e}"
            finally:
                note["seconds"] = round(time.time() - start, 1)
        return True, ""


def judge(
    candidate: Bot,
    champion: Bot,
    setting: Setting,
    table: Table,
    log: Log,
    *,
    purpose: str,
    prediction: Mapping[str, Any],
    rule: Rule | None = None,
    copy: int | None = None,
    unchecked: str = "",
) -> dict[str, Any]:
    """All stages for one candidate. The result is the last line that the log gets about it.

    `copy`: it is known to be nothing new, and is there to test the referee.
    """
    rule = rule or Rule()
    if len(purpose.split()) < 3 or not prediction:
        raise Refused("say in a few words what this is for, and what you expect")
    if wrong := {part for f in setting.folders() for part in f.resolve().parts} & set(FINAL):
        raise Refused(f"{', '.join(sorted(wrong))}: only for final exams")
    versions = {
        "program": table.version(), "code": code(), "referee": own_version(), "decks": of_decks(setting),
    }  # fmt: skip
    ids = [candidate.id(), champion.id()]
    key = digest(json.dumps([*ids, versions["program"], versions["decks"], copy]))[:16]
    begun = [x for x in log.lines() if x["what"] == "begun"]
    if copy is None and any(x["key"] == key for x in begun):
        raise Refused("this candidate was handed in before, and nobody gets a second try")
    attempt = f"{len(begun) + 1}-{key[:6]}"
    about = {
        "attempt": attempt, "key": key, "copy": copy, "purpose": purpose, "prediction": dict(prediction),
        "candidate": candidate.about(), "champion": champion.about(), "versions": versions,
        "setting": {
            "decks": setting.decks, "confirm_decks": setting.confirm_decks, "own": setting.own,
            "groups": {k: list(v) for k, v in setting.groups.items()},
            "opponents": [o.about() for o in setting.opponents],
        },
        "rule": asdict(rule),
    }  # fmt: skip
    # First of all, so that an attempt that is stopped in the middle can't disappear: it counts as a rejection.
    log.add("begun", when=now(), **about)
    trial = Trial(candidate, champion, setting, table, log, rule, attempt, unchecked)
    start = time.time()
    promoted, why = False, "not finished"
    try:
        promoted, why = trial.run()
        if [candidate.id(), champion.id()] != ids or table.version() != versions["program"]:
            promoted, why = False, "a bot or the program was changed during the test"
    except BaseException as e:
        why = f"not finished: {type(e).__name__}: {e}"
        raise
    finally:
        seeds = {x["stage"]: x["seed"] for x in log.lines() if x.get("attempt") == attempt and "stage" in x}  # fmt: skip
        verdict = {
            **about, "verdict": "promoted" if promoted else "rejected", "why": why, "stages": trial.stages,
            "not_tested": trial.untested, "seeds": seeds, "minutes": round((time.time() - start) / 60, 2),
        }  # fmt: skip
        verdict["hash"] = log.add("judged", when=now(), **verdict)
    return verdict


def now() -> str:
    return f"{datetime.now():%Y-%m-%d %H:%M:%S}"


def code() -> str:
    """The version of the code, and whether it has been changed since. This covers the cards."""

    def git(*args: str) -> str:
        done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True)
        return done.stdout.strip()

    changed = git("status", "--porcelain", "--", "crates", "python", "Cargo.toml", "Cargo.lock")
    return git("rev-parse", "--short=10", "HEAD") + (" and changes" if changed else "")


def own_version() -> str:
    files = [Path(f) for f in (__file__, evidence.__file__, logbook.__file__)]
    return hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()[:16]


def of_decks(setting: Setting) -> str:
    files = sorted(f for folder in setting.folders() for f in folder.glob("*.txt"))
    return hashlib.sha256(b"\0".join(f.read_bytes() for f in files)).hexdigest()[:16]


def copies(
    number: int, bot: Bot, setting: Setting, table: Table, log: Log, rule: Rule | None = None
) -> dict[str, Any]:
    """The champion against copies of itself that differ only in their random numbers: all of them are useless.

    It goes on where it stopped. One that was stopped in the middle isn't counted, and there is another one for it.
    """
    setting = replace(setting, own=True)
    while True:
        lines = [x for x in log.lines() if x.get("copy") is not None]
        begun = sum(x["what"] == "begun" for x in lines)
        done = [
            x for x in lines if x["what"] == "judged" and not x["why"].startswith("not finished")
        ]
        if len(done) >= number:
            return passed(done, begun)
        r = judge(
            bot, bot, setting, table, log,
            purpose="testing the referee with copies of the champion", prediction={"gain": 0},
            rule=rule, copy=begun + 1, unchecked="as for the first copy" if done else "",
        )  # fmt: skip
        main = r["stages"].get("main", {})
        print(f"{len(done) + 1} of {number}: {r['verdict']}, {r['why']} ({main.get('pairs', 0)} pairs, {r['minutes']} minutes)", flush=True)  # fmt: skip


def passed(done: Sequence[Mapping[str, Any]], begun: int) -> dict[str, Any]:
    main = sum(x["stages"].get("main", {}).get("said") == "better" for x in done)
    promoted = sum(x["verdict"] == "promoted" for x in done)
    reached = sum("main" in x["stages"] for x in done)
    # If most don't get as far as the main match, that it lets few of them pass means nothing.
    ok = main <= 9 and promoted == 0 and reached >= 0.9 * len(done) if len(done) >= 200 else None
    return {
        "copies": len(done), "stopped": begun - len(done), "reached_main": reached,
        "passed_main": main, "promoted": promoted, "ok": ok,
    }  # fmt: skip


def known(lines: Sequence[Mapping[str, Any]]) -> list[Known]:
    """The matches in the log that had a fixed length. A main match stops when it looks good, so it isn't one of them."""
    out = []

    def add(a: Mapping[str, Any], b: Mapping[str, Any], r: Mapping[str, Any]) -> None:
        names = [f"{x['pilot']} {x['id'][:6]}" for x in (a, b)]
        out.append(Known(names[0], names[1], r["wins"], r["error"]))

    for x in lines:
        if x["what"] != "judged" or x["copy"] is not None:
            continue
        if "wins" in (r := x["stages"].get("confirm", {})):
            add(x["candidate"], x["champion"], r)
        for pilot, g in x["stages"].get("guards", {}).get("opponents", {}).items():
            if isinstance(g, dict):
                for who in ("candidate", "champion"):
                    add(x[who], {"pilot": pilot, "id": g["id"]}, g[who])
    return out


def ask(command: str) -> Callable[[Bot], float]:
    """Puzzles as a program: it gets the pilot as its last word, and prints one number."""

    def lost(bot: Bot) -> float:
        words = [*shlex.split(command), bot.pilot]
        done = subprocess.run(words, capture_output=True, text=True)
        try:
            if not done.returncode:
                return float(done.stdout)
        except ValueError:
            pass
        raise Broken(f"{' '.join(words)}: {(done.stderr or done.stdout).strip()[-500:]}")

    return lost


def main(args: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--program", type=Path, default=PROGRAM, help="it isn't built here")
    ap.add_argument("--options", nargs="*", default=[], help="for both bots, such as best=1")
    sub = ap.add_subparsers(dest="command", required=True)
    commands = {name: sub.add_parser(name) for name in ("judge", "copies", "circles", "log")}
    for p in commands.values():
        p.add_argument("--log", type=Path, default=LOG)
    for name in ("judge", "copies"):
        commands[name].add_argument("--decks", required=True, help="folders, with commas")
        commands[name].add_argument("--confirm-decks", default="", help="other ones, if there are")
    p = commands["copies"]
    p.add_argument("--number", type=int, default=200)
    p.add_argument("--bot", default="heuristic")
    p = commands["judge"]
    p.add_argument("--candidate", required=True)
    p.add_argument("--champion", required=True)
    p.add_argument("--slow", action="store_true", help="the candidate searches")
    p.add_argument("--slow-champion", action="store_true")
    p.add_argument("--opponents", nargs="*", default=[])
    p.add_argument("--groups", type=Path, help='JSON: {"fast": ["name of a deck", ...], ...}')
    p.add_argument("--puzzles", help="a command: gets the pilot, prints the chance lost, 0 to 1")
    p.add_argument("--tests", default="cargo test -q --profile bot -p mtg-bot", help="a command")
    p.add_argument("--purpose", required=True, help="in a few words")
    p.add_argument("--predicted", type=float, required=True, help="the gain in points")
    p.add_argument("--refuted-if", required=True)
    given = ap.parse_args(args)
    log = Log(given.log)
    if given.command == "log":
        for x in log.lines():
            if x["what"] == "judged":
                print(f"{x['when']}  {x['attempt']:12} {x['verdict']:9} {x['candidate']['pilot']}: {x['why'] or x['purpose']}")  # fmt: skip
        done = {x["attempt"] for x in log.lines() if x["what"] == "judged"}
        for x in log.lines():
            if x["what"] == "begun" and x["attempt"] not in done:
                print(f"{x['when']}  {x['attempt']:12} rejected  {x['candidate']['pilot']}: never finished")  # fmt: skip
        print(f"in order, last hash {(log.lines() or [{'hash': '-'}])[-1]['hash']}")
        return 0
    if given.command == "circles":
        found = evidence.circles(known(log.lines()))
        for t in found:
            told = ", ".join(f"{a} {w:.1%}" for a, w in zip(t.bots, t.wins, strict=True))
            print(f"{'CIRCLE' if t.is_circle else 'fits  '} {t.index:5.1f} points off: {told}")
        print(f"{sum(t.is_circle for t in found)} circles among {len(found)} times three bots")
        return int(any(t.is_circle for t in found))
    table = Program(given.program, tuple(given.options))
    setting = Setting(given.decks, given.confirm_decks)
    if given.command == "copies":
        result = copies(given.number, Bot.named(given.bot), setting, table, log)
        print(json.dumps(result))
        return int(result["ok"] is False)
    setting = replace(
        setting,
        groups=json.loads(given.groups.read_text()) if given.groups else {},
        opponents=tuple(Bot.named(o) for o in given.opponents),
        puzzles=ask(given.puzzles) if given.puzzles else None,
        tests=tuple(shlex.split(given.tests)),
    )
    candidate, champion = Bot.named(given.candidate), Bot.named(given.champion)
    candidate = replace(candidate, slow=candidate.slow or given.slow)
    champion = replace(champion, slow=champion.slow or given.slow_champion)
    prediction = {"gain": given.predicted, "refuted_if": given.refuted_if}
    try:
        r = judge(
            candidate, champion, setting, table, log, purpose=given.purpose, prediction=prediction
        )
    except Refused as e:
        print(f"REFUSED: {e}")
        return 2
    print(json.dumps(r, indent=2, default=float))
    untested = f" NOT TESTED: {', '.join(r['not_tested'])}." if r["not_tested"] else ""
    print(f"{r['verdict'].upper()}{': ' if r['why'] else ''}{r['why']}.{untested} The log ends with {r['hash'][:16]}")  # fmt: skip
    return int(r["verdict"] != "promoted")


if __name__ == "__main__":
    raise SystemExit(main())
