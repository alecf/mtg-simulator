"""What every run has to keep to, so that nobody has to be trusted (`docs/BOT.md`, 18.2).

A run says what it is for and how long it may take. A process of its own stops it at that time, even if
the run hangs. Nothing in `runs/` is overwritten: each run gets a new folder, with the settings that it
really had, the version of the code, and how it ended.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from .games import ROOT

RUNS = ROOT / "runs"
#: More than this needs a yes of the owner, for whom `--allow-hours` is.
MOST_MINUTES = 60.0
#: How much longer the process may take to end by itself.
GRACE = 20.0

WATCH = """
import os, signal, sys, time
pid, until, grace = int(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
def there():
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return os.getppid() == pid
while there() and time.time() < until + grace:
    time.sleep(min(1.0, grace / 4))
if there():
    open(sys.argv[4], "a").write('{"stopped": "it took longer than it said"}\\n')
    os.killpg(pid, signal.SIGKILL) if os.getpgid(pid) == pid else os.kill(pid, signal.SIGKILL)
"""


class Run:
    def __init__(self, folder: Path, minutes: float) -> None:
        self.folder = folder
        self.until = time.time() + 60 * minutes

    def is_over(self) -> bool:
        return time.time() >= self.until

    def note(self, **what: object) -> None:
        with open(self.folder / "log.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(what) + "\n")


def code() -> str:
    """The version of the code, and whether it has been changed since."""

    def git(*args: str) -> str:
        done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True)
        return done.stdout.strip()

    changed = git("status", "--porcelain", "--", "crates", "python", "Cargo.toml", "Cargo.lock")
    return git("rev-parse", "--short=10", "HEAD") + (" and changes" if changed else "")


@contextmanager
def run(
    name: str,
    purpose: str,
    minutes: float,
    settings: Mapping[str, Any],
    allowed: float = MOST_MINUTES,
    where: Path = RUNS,
) -> Iterator[Run]:
    if len(purpose.split()) < 3:
        raise ValueError("say in a few words what this run is for")
    if not 0 < minutes <= allowed:
        raise ValueError(f"{minutes:g} minutes: more than {allowed:g} need the owner's yes")
    folder = where / f"{datetime.now():%Y-%m-%d-%H%M%S}-{name}"
    folder.mkdir(parents=True)  # Fails if it is there.
    about = {"purpose": purpose, "minutes": minutes, "code": code(), "settings": dict(settings)}
    (folder / "about.json").write_text(json.dumps(about, indent=2, default=str) + "\n")
    print(json.dumps(about, default=str), flush=True)
    this = Run(folder, minutes)
    log = str(folder / "log.jsonl")
    watch = [sys.executable, "-c", WATCH, str(os.getpid()), str(this.until), str(GRACE), log]
    watcher = subprocess.Popen(watch, start_new_session=True)
    start, how = time.time(), "failed"
    try:
        yield this
        how = "done"
    except KeyboardInterrupt:
        how = "interrupted"
        raise
    finally:
        this.note(ended=how, minutes=round((time.time() - start) / 60, 2))
        watcher.send_signal(signal.SIGTERM)
        watcher.wait()
