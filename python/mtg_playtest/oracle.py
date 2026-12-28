"""What cards say, from Scryfall's bulk data, kept on this computer.

The engine knows what a card does, not how it is worded. The whole file is fetched, so nobody
learns which cards are played, and no game waits for it: without texts, cards show what the engine
can say about them.
"""

from __future__ import annotations

import contextlib
import gzip
import json
import os
import re
import threading
import time
import urllib.request
from collections.abc import Iterable
from pathlib import Path
from typing import Any, Literal

INDEX = "https://api.scryfall.com/bulk-data"
HEADERS = {"User-Agent": "mtg-playtest/0.1", "Accept": "application/json;q=0.9,*/*;q=0.8"}
#: Wordings rarely change, and new cards need a new engine anyway.
MAX_AGE = 30 * 24 * 60 * 60
#: They share names with cards, or with each other.
NOT_CARDS = {"token", "double_faced_token", "emblem", "art_series"}


def cache_path() -> Path:
    base = os.environ.get("XDG_CACHE_HOME")
    return (Path(base) if base else Path.home() / ".cache") / "mtg-playtest" / "oracle.json"


#: What a card needs to be translated for the engine.
FRAME = ("name", "layout", "mana_cost", "type_line", "oracle_text", "power", "toughness", "loyalty",
         "defense", "color_indicator", "card_faces", "edhrec_rank")  # fmt: skip


def frame_from(card: dict[str, Any]) -> dict[str, Any] | None:
    """What is printed on a card, if tournaments know it: not on jokes, nor on digital cards."""
    if card["layout"] in NOT_CARDS or card["legalities"]["vintage"] == "not_legal":
        return None
    out = {k: card[k] for k in FRAME if k in card}
    if faces := card.get("card_faces"):
        out["card_faces"] = [{k: f[k] for k in FRAME if k in f} for f in faces]
    return out


def read_bulk(lines: Iterable[bytes]) -> dict[str, Any]:
    """What is kept of Scryfall's file."""
    cards: dict[str, Any] = {}

    def seen() -> Iterable[bytes]:
        for line in lines:
            if line.strip() and (f := frame_from(json.loads(line))):
                cards[f["name"]] = f
            yield line

    return {"texts": texts_from(seen()), "printed": cards, "frame": FRAME}


def texts_from(lines: Iterable[bytes]) -> dict[str, str]:
    """The text for each name, of cards and of their faces. A first face also has the others'."""
    cards: dict[str, str] = {}
    faces: dict[str, str] = {}
    for line in lines:
        if not line.strip():
            continue
        c = json.loads(line)
        if c["layout"] in NOT_CARDS:
            continue
        parts = c.get("card_faces")
        if not parts:
            cards[c["name"]] = c.get("oracle_text", "")
            continue

        def titled(f: dict[str, Any]) -> str:
            title = f"{f['name']} {f.get('mana_cost', '')}".strip()
            return f"{title}\n{f.get('oracle_text', '')}".strip()

        cards[c["name"]] = "\n\n".join(map(titled, parts))
        first, *others = parts
        faces[first["name"]] = "\n\n".join(
            [first.get("oracle_text", ""), *map(titled, others)]
        ).rstrip()
        for f in others:
            faces.setdefault(f["name"], f.get("oracle_text", ""))
    return faces | cards


def pair_up(cards: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Tells each card of a meld pair the name of the other one, and one of them what they are
    together, which is no card of a deck."""
    cards = dict(cards)
    for name, c in list(cards.items()):
        text = c.get("oracle_text", "")
        m = re.search(r"meld them into (.+?)\.(?:\s|$)", text) if c["layout"] == "meld" else None
        if not m:
            continue
        other = next(
            (n for n, d in cards.items() if f"(Melds with {name}.)" in d.get("oracle_text", "")),
            None,
        )
        if other and m[1] in cards:
            cards[name] = c | {"meld": {"with": other, "into": cards.pop(m[1])}}
            cards[other] = cards[other] | {"meld": {"with": name, "into": None}}
    return cards


class Texts:
    def __init__(self, path: Path | None = None, index: str = INDEX) -> None:
        self.path, self.index = path or cache_path(), index
        self._texts: dict[str, str] = {}
        #: By name, as Scryfall has them.
        self.cards: dict[str, dict[str, Any]] = {}
        #: Whether what is kept lacks something that is wanted now.
        self.outdated = False
        # What an older version kept has only texts, and is fetched again.
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
            self._keep(json.loads(self.path.read_text(encoding="utf-8")))
        self.state: Literal["missing", "loading", "ready", "failed"] = (
            "ready" if self._texts else "missing"
        )

    def _keep(self, bulk: dict[str, Any]) -> None:
        texts, cards = dict(bulk["texts"]), dict(bulk["printed"])
        # Theme cards and the like can have the name of a real one.
        real = {n: c for n, c in cards.items() if "card_faces" not in c and "oracle_text" in c}
        self._texts = texts | {n: c["oracle_text"] for n, c in real.items()}
        self.cards = pair_up(cards)
        self.outdated = not set(FRAME) <= set(bulk.get("frame", ()))

    def of(self, name: str) -> str | None:
        """What a card with this name says, or None if that isn't known."""
        found = self._texts.get(name)
        # The engine has a card once for each version: "Cryptic Spires (W U)".
        return self._texts.get(re.sub(r" \([^)]*\)$", "", name)) if found is None else found

    def update(self, max_age: float = MAX_AGE) -> None:
        """Fetch the texts if there are none, or only old ones, which stay if that fails."""
        fresh = self._texts and time.time() - self.path.stat().st_mtime < max_age
        if fresh and not self.outdated:
            return
        if not self._texts:
            self.state = "loading"
        try:
            with self._open(self.index) as r:
                entries = json.load(r)["data"]
            uri = next(e["jsonl_download_uri"] for e in entries if e["type"] == "oracle_cards")
            with self._open(uri) as r, gzip.open(r) as unpacked:
                bulk = read_bulk(unpacked)
            # They are of use also if there is no room for them on the disk.
            self._keep(bulk)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            part = self.path.with_suffix(f".{os.getpid()}")
            try:
                part.write_text(json.dumps(bulk), encoding="utf-8")
                part.replace(self.path)
            finally:
                part.unlink(missing_ok=True)
        # Whatever went wrong, the game goes on without them.
        except Exception as e:
            print(f"Card texts could not be fetched or kept: {e}")
        self.state = "ready" if self._texts else "failed"

    def update_soon(self) -> None:
        if not self._texts:
            self.state = "loading"
        threading.Thread(target=self.update, daemon=True).start()

    def _open(self, url: str) -> Any:
        return urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30)
