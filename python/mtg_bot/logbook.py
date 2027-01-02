"""The referee's log: lines are only ever added, and each has the hash of the one before.

So a line that is changed or taken out later is noticed. What can't be noticed from the file alone is that its last lines are
missing, or that all of it was written anew. For that, note the last hash somewhere else, such as in a commit.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import secrets
from collections.abc import Callable
from pathlib import Path
from typing import Any


class Tampered(Exception):
    """The log isn't what the referee wrote. Nothing is judged until a person has looked at it."""


class SeedUsed(Exception):
    pass


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _text(line: dict[str, Any]) -> str:
    return json.dumps(line, sort_keys=True)


def from_the_system() -> int:
    """Nobody can know it before."""
    return secrets.randbits(62)


class Log:
    def __init__(self, path: Path, draw: Callable[[], int] = from_the_system) -> None:
        self.path = path
        self.draw = draw

    def lines(self) -> list[dict[str, Any]]:
        """All of them, after looking whether they are as they were written."""
        return check(self.path.read_text(encoding="utf-8")) if self.path.exists() else []

    def add(self, what: str, **more: Any) -> str:
        """Writes a line, and gives its hash."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a+", encoding="utf-8") as f:
            # Two referees at the same time would both follow the same line.
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(0)
            before = check(f.read())
            if "seed" in more and more["seed"] in seeds(before):
                raise SeedUsed(f"{more['seed']} was used before")
            line = {"what": what, **more, "before": before[-1]["hash"] if before else ""}
            # As it is read again: a tuple would come back as a list, and a number may be numpy's.
            line = json.loads(json.dumps(line, default=float))
            line["hash"] = digest(_text(line))
            f.write(_text(line) + "\n")
            f.flush()
            os.fsync(f.fileno())
        return str(line["hash"])

    def seed(self, attempt: str, stage: str) -> int:
        """A new one, which is in the log before the first game is played with it."""
        seed = self.draw()
        self.add("seed", attempt=attempt, stage=stage, seed=seed)
        return seed


def seeds(lines: list[dict[str, Any]]) -> set[int]:
    return {line["seed"] for line in lines if "seed" in line}


def check(text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    before = ""
    if text and not text.endswith("\n"):
        raise Tampered("the last line of the log is cut off")
    for n, row in enumerate(text.splitlines(), 1):
        try:
            line = json.loads(row)
            said = line.pop("hash")
        except (ValueError, KeyError, AttributeError, TypeError):
            raise Tampered(f"line {n} of the log can't be read") from None
        if digest(_text(line)) != said:
            raise Tampered(f"line {n} of the log was changed")
        if line["before"] != before:
            raise Tampered(f"before line {n} of the log, something was changed or is missing")
        before = said
        out.append({**line, "hash": said})
    return out
