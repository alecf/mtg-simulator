"""Who can play against a person: the bots of `docs/BOT.md`, and one that plays at random."""

from __future__ import annotations

import functools
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from mtg_sim import _native

PLAYBOOK = Path(__file__).resolve().parents[2] / "playbook"


@dataclass(frozen=True)
class Bot:
    id: str
    name: str
    about: str
    #: What it plays by, or `None` if it plays at random.
    make: Callable[[bytes], _native.Skill] | None = None
    #: Where that is, if it is in a file.
    file: Path | None = None

    @property
    def is_here(self) -> bool:
        return self.file is None or self.file.is_file()

    def skill(self) -> _native.Skill | None:
        """Only once the decks have been read: it knows the cards that there are by then."""
        if self.make is None:
            return None
        when = self.file.stat().st_mtime_ns if self.file else 0
        return _read(self, when, _native.how_many())


@functools.cache
def _read(bot: Bot, when: int, cards: int) -> _native.Skill:
    """What is read is never given back, so it is read again only if the file or the cards are others."""
    assert bot.make
    return bot.make(bot.file.read_bytes() if bot.file else b"")


#: The strongest first: that is the usual one (`docs/BOT.md`, section 26).
BOTS = {
    b.id: b
    for b in (
        Bot(
            "search",
            "2027",
            "Imagines 80 games for each attack, block, and spell",
            lambda _: _native.Skill.named("search:80,answers,targets"),
        ),
        Bot(
            "both",
            "Network with search",
            "Learned by playing itself, and imagines 80 games for each attack, block, and spell",
            lambda b: _native.Skill.both("80,attacks,blocks,casts,2+0", b),
            PLAYBOOK / "network.bin",
        ),
        Bot(
            "lookahead",
            "Look-ahead",
            "Plays 40 imagined games for each decision",
            lambda _: _native.Skill.named("montecarlo:40"),
        ),
        Bot(
            "library",
            "Library",
            "Plays by thousands of learned rules",
            lambda b: _native.Skill.rules(b.decode()),
            PLAYBOOK / "library.json",
        ),
        Bot(
            "network",
            "Network",
            "Learned by playing against itself",
            _native.Skill.net,
            PLAYBOOK / "network.bin",
        ),
        Bot("random", "Random", "Any legal move"),
    )
}


def bots() -> list[Bot]:
    return [b for b in BOTS.values() if b.is_here]
