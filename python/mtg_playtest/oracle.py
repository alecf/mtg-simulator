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
        ).strip()
        for f in others:
            faces.setdefault(f["name"], f.get("oracle_text", ""))
    return faces | cards


class Texts:
    def __init__(self, path: Path | None = None, index: str = INDEX) -> None:
        self.path, self.index = path or cache_path(), index
        self._texts: dict[str, str] = {}
        with contextlib.suppress(OSError, ValueError):
            self._texts = json.loads(self.path.read_text(encoding="utf-8"))
        self.state: Literal["missing", "loading", "ready", "failed"] = (
            "ready" if self._texts else "missing"
        )

    def of(self, name: str) -> str | None:
        """What a card with this name says, or None if that isn't known."""
        found = self._texts.get(name)
        # The engine has a card once for each version: "Cryptic Spires (W U)".
        return self._texts.get(re.sub(r" \([^)]*\)$", "", name)) if found is None else found

    def update(self, max_age: float = MAX_AGE) -> None:
        """Fetch the texts if there are none, or only old ones, which stay if that fails."""
        if self._texts and time.time() - self.path.stat().st_mtime < max_age:
            return
        if not self._texts:
            self.state = "loading"
        try:
            with self._open(self.index) as r:
                entries = json.load(r)["data"]
            uri = next(e["jsonl_download_uri"] for e in entries if e["type"] == "oracle_cards")
            with self._open(uri) as r, gzip.open(r) as unpacked:
                texts = texts_from(unpacked)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            part = self.path.with_suffix(f".{os.getpid()}")
            part.write_text(json.dumps(texts), encoding="utf-8")
            part.replace(self.path)
            self._texts = texts
        # Whatever went wrong, the game goes on without them.
        except Exception as e:
            print(f"Card texts could not be fetched: {e}")
        self.state = "ready" if self._texts else "failed"

    def update_soon(self) -> None:
        if not self._texts:
            self.state = "loading"
        threading.Thread(target=self.update, daemon=True).start()

    def _open(self, url: str) -> Any:
        return urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30)
