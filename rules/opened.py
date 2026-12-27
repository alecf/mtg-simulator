"""For pytest: fails a run that reads a file of this project not listed in MTG_INPUTS.

`./verify` doesn't repeat Python tests while those files are the same, so nothing else may matter."""

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
INPUTS = {Path(p) for p in os.environ.get("MTG_INPUTS", "").split(os.pathsep) if p}
# Tools' own, and what is installed, whose versions are looked at.
IGNORED = [ROOT / d for d in (".venv", ".pytest_cache", ".git")]
surprises: set[str] = set()


def source(path: Path) -> Path:
    """Of compiled Python, what it was compiled from."""
    if path.parent.name == "__pycache__":
        return path.parent.parent / (path.name.split(".")[0] + ".py")
    return path


def hook(event: str, args: tuple[object, ...]) -> None:
    if event in ("subprocess.Popen", "os.posix_spawn", "os.exec", "os.system"):
        # git in a folder outside the project reads nothing of it.
        at = args[2] if event == "subprocess.Popen" and args[0] == "git" else None
        # Node with its whole program on the command line: ./verify looks at Node's version.
        if event == "subprocess.Popen" and Path(str(args[0])).name == "node" and list(args[1])[1:2] == ["-e"]:
            return
        if at is None or Path(str(at)).resolve().is_relative_to(ROOT):
            surprises.add(f"started a program: {args[0]!r}")
    if event != "open" or not isinstance(args[0], str | bytes):
        return
    path = source(Path(os.path.abspath(os.fsdecode(args[0]))))
    if path.is_relative_to(ROOT) and path not in INPUTS and path.is_file():
        if not any(path.is_relative_to(d) for d in IGNORED):
            surprises.add(f"read {path.relative_to(ROOT)}")


if INPUTS:
    sys.addaudithook(hook)


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session: pytest.Session) -> None:
    if surprises:
        print("\nnot known to ./verify (python_tests):", *sorted(surprises), sep="\n  ")
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
