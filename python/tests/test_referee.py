"""The referee of the bots: its limits, its log, and planted faults that it has to find.

Here nobody plays: results are drawn. The same faults with real games are in `python/mtg_bot/check.py`.
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable, Mapping
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from mtg_bot import evidence, referee
from mtg_bot.evidence import FAST, SLOW, Kind, Known
from mtg_bot.logbook import Log, SeedUsed, Tampered, digest
from mtg_bot.referee import Bot, Broken, Match, Refused, Rule, Setting, judge

NETWORKS = 0.265


def draw_pairs(rng: Any, wins: float, spread: float, size: Any) -> Any:
    """Results 0, 0.5, and 1 with this mean and standard deviation."""
    uneven = 4 * (spread**2 + (wins - 0.5) ** 2)
    up = (uneven + 2 * (wins - 0.5)) / 2
    x = rng.random(size)
    return np.where(x < up, 1.0, np.where(x < uneven, 0.0, 0.5))


def matches(gain: float, spread: float, kind: Kind, count: int, seed: int) -> tuple[Any, Any]:
    """Means and variances after each batch, for so many main matches at once."""
    rng = np.random.default_rng(seed)
    uneven = 4 * (spread**2 + gain**2)
    up = (uneven + 2 * gain) / 2
    shape = (count, kind.most // kind.batch)
    won = rng.binomial(kind.batch, up, shape)
    lost = rng.binomial(kind.batch - won, (uneven - up) / (1 - up))
    n: Any = kind.batch * np.arange(1, shape[1] + 1)
    won, lost = won.cumsum(1), lost.cumsum(1)
    mean = 0.5 + (won - lost) / (2 * n)
    return mean, (won + lost) / (4 * n) - (mean - 0.5) ** 2


@pytest.mark.parametrize(
    ("kind", "spread"), [(FAST, NETWORKS), (FAST, 0.18), (FAST, 0.11), (SLOW, 0.35)]
)
def test_useless_candidates_hardly_ever_pass(kind: Kind, spread: float) -> None:
    said, _ = evidence.sequential(*matches(0, spread, kind, 20_000, 1), kind)
    assert 0.005 < (said == 1).mean() < 0.025
    worse, _ = evidence.sequential(*matches(-kind.gain, spread, kind, 20_000, 2), kind)
    assert (worse == 1).mean() < 0.001


# Between bots that are quite different (0.35), 1,650 pairs are too few for the usual 90%.
@pytest.mark.parametrize(
    ("kind", "spread", "found"),
    [(FAST, NETWORKS, 0.916), (SLOW, NETWORKS, 0.916), (SLOW, 0.35, 0.82)],
)
def test_real_gains_pass(kind: Kind, spread: float, found: float) -> None:
    said, last = evidence.sequential(*matches(kind.gain, spread, kind, 20_000, 3), kind)
    assert (said == 1).mean() == pytest.approx(found, abs=0.015)
    if spread == NETWORKS:
        # Without stopping early, it would need as many as the confirmation.
        assert kind.batch * (last + 1).mean() < 0.75 * kind.confirm


def test_stopping_at_a_good_moment_is_what_the_sequential_test_avoids() -> None:
    """The planted fault: looking after every batch, and stopping as soon as it is "significant"."""
    mean, variance = matches(0, NETWORKS, FAST, 20_000, 4)
    n: Any = 250 * np.arange(1, 61)
    good = (mean - 0.5 > 1.96 * np.sqrt(variance / n))[:, :40].any(1).mean()
    assert good == pytest.approx(0.157, abs=0.015)
    said, _ = evidence.sequential(mean, variance, FAST)
    assert (said == 1).mean() == pytest.approx(0.0169, abs=0.004)


def test_a_gain_of_one_point_passes_both_matches_as_often_as_promised() -> None:
    said, _ = evidence.sequential(*matches(0.01, NETWORKS, FAST, 20_000, 5), FAST)
    second = np.random.default_rng(6).normal(0.01, NETWORKS / 7_400**0.5, 20_000)
    both = (said == 1) & (second > 1.96 * NETWORKS / 7_400**0.5)
    assert both.mean() == pytest.approx(0.82, abs=0.015)


def test_what_a_match_of_fixed_length_proves() -> None:
    rng = np.random.default_rng(7)
    assert evidence.is_better(draw_pairs(rng, 0.52, NETWORKS, 7_400))
    assert not evidence.is_better(draw_pairs(rng, 0.5, NETWORKS, 7_400))
    # Nothing is sure after a few pairs, however equal they are.
    assert not evidence.is_better(np.ones(1))
    assert not evidence.is_surely_no_worse(np.zeros(5), 0.03)
    assert not evidence.is_surely_no_worse(np.zeros(0), 0.03)
    assert evidence.is_surely_no_worse(np.zeros(500), 0.03)


def test_circles() -> None:
    def found(ab: float, bc: float, ca: float) -> evidence.Three:
        error = 0.3 / 1_000**0.5
        all_ = [Known("A", "B", ab, error), Known("C", "B", 1 - bc, error), Known("C", "A", ca, error)]  # fmt: skip
        [three] = evidence.circles(all_)
        return three

    planted = found(0.55, 0.55, 0.55)
    assert planted.is_circle and planted.bots == ("A", "B", "C")
    assert planted.index == pytest.approx(5, abs=0.1)
    # The other way round, it is one as well.
    assert found(0.45, 0.45, 0.45).bots == ("A", "C", "B")
    assert not found(0.5, 0.5, 0.5).is_circle
    assert not found(0.51, 0.51, 0.51).is_circle
    assert not found(0.6, 0.6, 0.4).is_circle
    # Without the third match, nothing is known.
    assert not evidence.circles([Known("A", "B", 0.6, 0.01), Known("B", "C", 0.6, 0.01)])


def test_equal_bots_hardly_ever_make_a_circle() -> None:
    rng = np.random.default_rng(8)
    error, alarms = 0.3 / 1_000**0.5, 0
    for _ in range(100):
        names = [(a, b) for a in "ABCDEF" for b in "ABCDEF" if a < b]
        all_ = [Known(a, b, rng.normal(0.5, error), error) for a, b in names]
        alarms += any(t.is_circle for t in evidence.circles(all_))
    assert alarms <= 3


# The log.


def written(path: Path) -> Log:
    log = Log(path)
    log.add("begun", attempt="1", wins=0.5)
    log.seed("1", "main")
    log.add("judged", attempt="1", verdict="rejected", what_for=("a", 1))
    return log


def test_the_log_is_only_added_to(tmp_path: Path) -> None:
    log = written(tmp_path / "new" / "log.jsonl")
    before = log.path.read_bytes()
    log.add("begun", attempt="2")
    assert log.path.read_bytes().startswith(before)
    assert [x["what"] for x in log.lines()] == ["begun", "seed", "judged", "begun"]


@pytest.mark.parametrize("line", [0, 1, 2])
@pytest.mark.parametrize("fault", ["changed", "gone", "changed with its hash"])
def test_a_line_that_is_changed_afterwards_is_noticed(
    tmp_path: Path, line: int, fault: str
) -> None:
    log = written(tmp_path / "log.jsonl")
    rows = log.path.read_text().splitlines()
    if fault == "gone":
        del rows[line]
    else:
        x = json.loads(rows[line])
        x["attempt"] = "7"
        if fault == "changed with its hash":
            del x["hash"]
            x["hash"] = digest(json.dumps(x, sort_keys=True))
        rows[line] = json.dumps(x, sort_keys=True)
    log.path.write_text("".join(r + "\n" for r in rows))
    if line == 2 and fault != "changed":
        # This is what the file alone can't show. The last hash has to be noted elsewhere.
        assert log.lines()
        return
    with pytest.raises(Tampered):
        log.lines()
    with pytest.raises(Tampered):
        log.add("begun", attempt="8")


def test_a_line_that_is_cut_off_is_noticed(tmp_path: Path) -> None:
    log = written(tmp_path / "log.jsonl")
    log.path.write_bytes(log.path.read_bytes()[:-9])
    with pytest.raises(Tampered):
        log.lines()


def test_no_seed_is_used_twice(tmp_path: Path) -> None:
    log = Log(tmp_path / "log.jsonl", draw=lambda: 5)
    log.seed("1", "small")
    with pytest.raises(SeedUsed):
        log.seed("1", "main")
    assert len(log.lines()) == 1


# The stages, with games that nobody plays.


class Drawn:
    """`wins(a, b, deck)`: how often the first one wins if this deck is in the game."""

    def __init__(self, wins: Callable[[str, str, str], float], spread: float = NETWORKS) -> None:
        self.wins, self.spread = wins, spread
        self.ms = {"slow": 400.0, "deep": 100.0, "deeper": 120.0}
        self.unfinished = 0
        self.found: dict[str, Any] = {"decisions": 900, "broken": 0, "leaks": 0, "first": None}
        self.played: list[tuple[str, str, str, int, int]] = []

    def play(self, a: str, b: str, decks: str, pairs: int, seed: int, **_: Any) -> Match:
        self.played.append((a, b, decks, pairs, seed))
        rng = np.random.default_rng(seed)
        between = [[f"deck {n}", f"deck {(n + 1) % 3}"] for n in rng.integers(0, 3, pairs)]
        results = np.zeros(pairs)
        for deck in {two[0] for two in between}:
            at = [two[0] == deck for two in between]
            results[at] = draw_pairs(rng, self.wins(a, b, deck), self.spread, sum(at))
        return Match(results, between, self.unfinished, (self.ms.get(a, 0.1), self.ms.get(b, 0.1)))

    def leaks(self, bot: str, decks: str, pairs: int, seed: int) -> dict[str, Any]:
        return self.found

    def version(self) -> str:
        return "drawn"


def better(gain: float) -> Callable[[str, str, str], float]:
    return lambda a, b, deck: 0.5 + gain * ((a == "new") - (b == "new"))


def repeatable(path: Path) -> Log:
    """A log whose seeds aren't from the system, so that a test ends the same way each time."""
    before = len(Log(path).lines())
    return Log(path, draw=partial(random.Random(7 + before).getrandbits, 60))


def tried(table: Drawn, tmp_path: Path, name: str = "new", **how: Any) -> dict[str, Any]:
    setting = how.pop("setting", Setting("a", "b", opponents=(Bot("other"),)))
    champion = how.pop("champion", Bot("old"))
    given: dict[str, Any] = {"purpose": "a test of this", "prediction": {"gain": 1}}
    log = repeatable(tmp_path / "log.jsonl")
    return judge(Bot(name), champion, setting, table, log, **(given | how))


def test_a_better_bot_is_promoted(tmp_path: Path) -> None:
    table = Drawn(better(0.03))
    r = tried(table, tmp_path)
    assert (r["verdict"], r["why"]) == ("promoted", "")
    # Nobody may believe that these were passed.
    assert r["not_tested"] == ["tests", "puzzles"]
    assert r["stages"]["confirm"]["pairs"] == 7_400
    assert {p[2] for p in table.played if p[3] != 10} == {"a", "b"}
    # Seeds: one for each stage, in the log before the games, and no two batches are the same games.
    assert list(r["seeds"]) == ["checks", "small", "main", "confirm", "against other"]
    against = [p[4] for p in table.played if p[1] == "other"]
    assert len(set(against)) == len(against) / 2
    others = [p[4] for p in table.played if p[1] != "other"]
    assert len(set(others)) == len(others)
    lines = Log(tmp_path / "log.jsonl").lines()
    assert [x["what"] for x in lines] == ["begun", *["seed"] * 5, "judged"]
    assert lines[-1]["purpose"] == "a test of this" and lines[-1]["prediction"] == {"gain": 1}
    assert lines[-1]["versions"]["program"] == "drawn"


def test_nobody_gets_a_second_try(tmp_path: Path) -> None:
    table = Drawn(better(-0.1))
    r = tried(table, tmp_path)
    assert r["verdict"] == "rejected" and r["why"].startswith("small: only")
    with pytest.raises(Refused, match="second try"):
        tried(table, tmp_path)
    with pytest.raises(Refused, match="what this is for"):
        tried(table, tmp_path, name="newer", purpose="")
    with pytest.raises(Refused, match="final exams"):
        tried(table, tmp_path, name="newer", setting=Setting("data/decks/HOB/exam"))
    # What was refused is no attempt.
    assert len([x for x in Log(tmp_path / "log.jsonl").lines() if x["what"] == "begun"]) == 1


def test_no_gain_is_rejected_and_open_is_too(tmp_path: Path) -> None:
    r = tried(Drawn(better(0)), tmp_path)
    assert r["why"] == "main: no better"
    short = replace(FAST, most=500)
    r = tried(Drawn(better(0.005)), tmp_path, name="newer", rule=Rule(fast=short))
    assert r["why"] == "main: possibly small: the main match is open"


def test_a_bot_that_wins_only_against_the_champion_is_rejected(tmp_path: Path) -> None:
    """The planted fault: better against the champion, and 8 points worse against another opponent."""

    def wins(a: str, b: str, deck: str) -> float:
        return {("new", "old"): 0.54, ("new", "other"): 0.52, ("old", "other"): 0.6}[a, b]

    r = tried(Drawn(wins), tmp_path)
    assert r["why"] == "guards: maybe more than 3 points worse: against other"
    guard = r["stages"]["guards"]["opponents"]["other"]
    assert guard["difference"] == pytest.approx(-0.08, abs=0.02) and guard["pairs"] == 3_830
    # Both bots had the same games.
    assert guard["candidate"]["pairs"] == guard["champion"]["pairs"]


def test_a_bot_that_loses_with_one_deck_is_rejected(tmp_path: Path) -> None:
    def wins(a: str, b: str, deck: str) -> float:
        return 0.2 if deck == "deck 2" else 0.72

    groups = {"fine": ["deck 1"], "bad": ["deck 2"]}
    r = tried(Drawn(wins), tmp_path, setting=Setting("a", groups=groups))
    assert r["stages"]["guards"]["decks"]["fine"]["ok"]
    assert r["why"] == "guards: maybe more than 3 points worse: with bad"
    only = {"bad": ["deck 2", "no such deck"], "nobody plays this": ["x"]}
    always = Drawn(lambda a, b, deck: 0.53)
    r = tried(always, tmp_path, name="newer", setting=Setting("a", groups=only))
    # A group that nobody played with proves nothing.
    assert r["why"].endswith("worse: with nobody plays this")


def test_checks_come_first(tmp_path: Path) -> None:
    def why(name: str, table: Drawn, **how: Any) -> str:
        r = tried(table, tmp_path, name=name, **how)
        assert r["verdict"] == "rejected" and list(r["stages"]) == ["checks"]
        return str(r["why"])

    assert "too slow: 400 ms" in why("slow", Drawn(better(0.1)))
    peeks = Drawn(better(0.1))
    peeks.found = {"decisions": 900, "broken": 0, "leaks": 3, "first": "game 0"}
    assert "it knows what it can't know: game 0" in why("peeks", peeks)
    idle = Drawn(better(0.1))
    idle.found = {"decisions": 0, "broken": 0, "leaks": 0, "first": None}
    assert "nothing was compared" in why("idle", idle)
    failing = Setting("a", tests=("false",))
    assert "the tests fail" in why("failing", Drawn(better(0.1)), setting=failing)
    # Bots that search are compared at equal time.
    table = Drawn(better(0.1))
    champion = Bot("deep", slow=True)
    r = judge(
        Bot("deeper", slow=True), champion, Setting("a"), table, repeatable(tmp_path / "other.jsonl"),
        purpose="only thinks for longer", prediction={"gain": 1},
    )  # fmt: skip
    assert "longer than the champion: 120.0 and 100.0 ms" in r["why"]


def test_games_that_are_not_finished(tmp_path: Path) -> None:
    class Later(Drawn):
        """One bad game in each batch after the small match."""

        def play(self, a: str, b: str, decks: str, pairs: int, seed: int, **more: Any) -> Match:
            m = super().play(a, b, decks, pairs, seed, **more)
            return replace(m, unfinished=int(pairs > 100))

    r = tried(Later(better(0.03)), tmp_path)
    assert r["why"].startswith("main:") and r["why"].endswith("games weren't finished")

    class Small(Drawn):
        def play(self, a: str, b: str, decks: str, pairs: int, seed: int, **more: Any) -> Match:
            m = super().play(a, b, decks, pairs, seed, **more)
            return replace(m, unfinished=int(pairs == 100))

    r = tried(Small(better(0.03)), tmp_path, name="newer")
    assert r["why"] == "small: 1 games weren't finished"


def test_crashes_and_stopped_attempts_stay_in_the_log(tmp_path: Path) -> None:
    class Stopped(Drawn):
        def __init__(self, how: BaseException) -> None:
            super().__init__(better(0.03))
            self.how = how

        def play(self, a: str, b: str, decks: str, pairs: int, seed: int, **more: Any) -> Match:
            if pairs == 250:
                raise self.how
            return super().play(a, b, decks, pairs, seed, **more)

    r = tried(Stopped(Broken("illegal answer")), tmp_path)
    assert (r["verdict"], r["why"]) == ("rejected", "main: crash: illegal answer")
    with pytest.raises(KeyboardInterrupt):
        tried(Stopped(KeyboardInterrupt()), tmp_path, name="newer")
    last = Log(tmp_path / "log.jsonl").lines()[-1]
    assert last["verdict"] == "rejected" and last["why"].startswith("not finished")
    with pytest.raises(Refused):
        tried(Drawn(better(0.03)), tmp_path, name="newer")


def test_puzzles(tmp_path: Path) -> None:
    def result(name: str, lost: Mapping[str, float]) -> dict[str, Any]:
        setting = Setting("a", puzzles=lambda b: lost[b.pilot])
        rule = Rule(small_least=1.1)
        return tried(Drawn(better(0)), tmp_path, name=name, setting=setting, rule=rule)

    assert result("one", {"one": 0.05, "old": 0.03})["why"] == "puzzles: 2.0 points more lost"
    assert result("two", {"two": float("nan"), "old": 0.03})["why"].startswith("puzzles")
    r = result("three", {"three": 0.035, "old": 0.03})
    assert r["why"].startswith("small") and "puzzles" not in r["not_tested"]
    assert referee.ask("printf %s")(Bot("0.25")) == 0.25
    with pytest.raises(Broken):
        referee.ask("echo")(Bot("no number"))


def test_a_bot_that_changes_during_the_test_is_rejected(tmp_path: Path) -> None:
    file = tmp_path / "net.bin"
    file.write_text("weak")

    class Exchanged(Drawn):
        def leaks(self, *_: Any) -> dict[str, Any]:
            file.write_text("strong")
            return self.found

    r = tried(Exchanged(lambda a, b, deck: 0.53), tmp_path, name=str(file), setting=Setting("a"))
    assert r["why"] == "a bot or the program was changed during the test"


def test_bots_that_search_get_fewer_pairs(tmp_path: Path) -> None:
    r = tried(Drawn(better(0.05)), tmp_path, champion=Bot("old", slow=True))
    assert r["verdict"] == "promoted"
    assert r["stages"]["main"]["pairs"] <= 1_650 and r["stages"]["confirm"]["pairs"] == 850


def test_copies_of_the_champion(tmp_path: Path) -> None:
    log, table = repeatable(tmp_path / "log.jsonl"), Drawn(better(0))
    setting = Setting("a")
    assert referee.copies(3, Bot("same"), setting, table, log)["copies"] == 3
    # It goes on where it stopped.
    r = referee.copies(12, Bot("same"), setting, table, log)
    assert (r["copies"], r["stopped"], r["promoted"], r["ok"]) == (12, 0, 0, None)
    # A few are unlucky in the small match.
    assert r["passed_main"] <= 2 and r["reached_main"] >= 9
    done = [x for x in log.lines() if x["what"] == "judged"]
    assert len(done) == 12 and all(x["setting"]["own"] for x in done)

    def said(better: int, promoted: int, count: int = 200) -> Any:
        one = {"verdict": "rejected", "stages": {"main": {"said": "no better"}}}
        two = {"verdict": "rejected", "stages": {"main": {"said": "better"}}}
        three = {**two, "verdict": "promoted"}
        all_ = [one] * (count - better) + [two] * (better - promoted) + [three] * promoted
        return referee.passed(all_, count)["ok"]

    assert said(9, 0) and not said(10, 0) and not said(1, 1)
    assert said(0, 0, 100) is None


def test_circles_come_from_the_log(tmp_path: Path) -> None:
    def wins(a: str, b: str, deck: str) -> float:
        return {("new", "old"): 0.56, ("old", "other"): 0.6, ("new", "other"): 0.4}[a, b]

    tried(Drawn(wins), tmp_path)
    [three] = evidence.circles(referee.known(Log(tmp_path / "log.jsonl").lines()))
    assert three.is_circle and [b.split()[0] for b in three.bots] in (
        ["new", "old", "other"], ["old", "other", "new"], ["other", "new", "old"],
    )  # fmt: skip
