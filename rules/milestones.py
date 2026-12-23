"""Exit criteria per milestone, as commands that must succeed."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable

# Section 4.9 of the project brief: each needs a design answer.
HARD_CASES = [
    "Humility and Opalescence", "Blood Moon and Urborg", "Clone copying",
    "Several replacements on one event", "Panglacial Wurm",
    "mana ability that reveals or draws", "Mindslaver", "Subgames", "Restarting",
    "Merged and melded", "Phasing with attachments", "Oblivion Ring",
    "source acting after it left", "leaves a four-player game",
]


def hard_cases() -> int:
    text = re.sub(r"\s+", " ", (ROOT / "docs/ARCHITECTURE.md").read_text())
    missing = [c for c in HARD_CASES if c not in text]
    print("missing from ARCHITECTURE.md:", missing)
    return bool(missing)


def section_done(*prefixes: str) -> int:
    """No rule in these sections may still be `todo`."""
    sys.path.insert(0, str(ROOT / "rules"))
    import ledger

    left = [i for i, e in ledger.read_ledger().items()
            if e["status"] == "todo" and i.startswith(prefixes)]
    print(f"{len(left)} todo:", " ".join(left[:40]))
    return bool(left)


def later(n: str, *prefixes: str) -> int:
    """A rule in these sections that is still `todo` has a note naming a milestone after
    this one, such as "M5: ..."."""
    sys.path.insert(0, str(ROOT / "rules"))
    import ledger

    def is_later(note: str) -> bool:
        m = re.match(r"M(\d+): ", note)
        return bool(m) and int(m[1]) > int(n)

    left = [i for i, e in ledger.read_ledger().items()
            if e["status"] == "todo" and i.startswith(prefixes)
            and not is_later(e.get("note", ""))]
    print(f"{len(left)} left:", " ".join(left[:40]))
    return bool(left)


def criteria(n: int) -> list[tuple[str, list[str]]]:
    me = [PY, str(Path(__file__).resolve())]
    return {
        0: [("hard cases designed", [*me, "hard_cases"])],
        1: [("10,000 random games", ["uv", "run", "--quiet", "python", "python/examples/random_games.py",
                                      "--games", "10000", "--check"])],
        2: [("sections 1 and 6 done or for later", [*me, "later", "2", "1", "60", "610"])],
        3: [("sections 5 and 310 done or for later", [*me, "later", "3", "50", "51", "310"])],
        4: [("continuous effects, copying, and face-down objects done or for later",
             [*me, "later", "4", "604", "611", "612", "613", "707", "708", "701.12", "208"]),
            ("sections 1, 5, and 6 and battles done or for later",
             [*me, "later", "4", "1", "5", "60", "310"])],
        5: [("replacement and prevention effects done or for later",
             [*me, "later", "5", "1", "5", "6", "701.19", "701.40", "707", "708"])],
    }.get(n, [("criteria not written yet", ["false"])])


if __name__ == "__main__":
    raise SystemExit(globals()[sys.argv[1]](*sys.argv[2:]))
