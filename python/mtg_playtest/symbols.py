"""The symbols in costs and texts, such as {T} and {W/U}, from Scryfall.

They are the same for every deck, so unlike the pictures of cards they are kept, beside the texts. Each
is fetched when it is first shown. Without one, the page draws a circle with its letter.
"""

from __future__ import annotations

import contextlib
import http.client
import os
import re
import time
from pathlib import Path

from .images import Fetch, fetch
from .oracle import cache_path

SOURCE = "https://svgs.scryfall.io/card-symbols/"
#: How long to wait before asking again for one that couldn't be had, in seconds.
AGAIN = 60


class Symbols:
    def __init__(self, get: Fetch = fetch, folder: Path | None = None) -> None:
        self._get, self._folder = get, folder or cache_path().parent / "symbols"
        self._here: dict[str, bytes] = {}
        self._failed: dict[str, float] = {}

    def read(self, path: str) -> bytes | None:
        """What is at an address such as /symbols/WU.svg, if there is such a symbol."""
        found = re.fullmatch(r"/symbols/([A-Z0-9]{1,8}\.svg)", path)
        if not found:
            return None
        name = found[1]
        if name not in self._here and time.monotonic() >= self._failed.get(name, 0):
            with contextlib.suppress(OSError):
                self._here[name] = (self._folder / name).read_bytes()
            if name not in self._here:
                self._fetch(name)
        return self._here.get(name)

    def _fetch(self, name: str) -> None:
        try:
            content = self._get(SOURCE + name, None)
            if b"<svg" not in content:
                raise OSError("it is no picture")
        except (OSError, http.client.HTTPException) as e:
            print(f"The symbol {name} could not be fetched: {e}")
            self._failed[name] = time.monotonic() + AGAIN
            return
        self._here[name] = content
        # It is of use also if there is no room for it on the disk.
        with contextlib.suppress(OSError):
            self._folder.mkdir(parents=True, exist_ok=True)
            part = self._folder / f"{name}.{os.getpid()}.{time.monotonic_ns()}"
            try:
                part.write_bytes(content)
                part.replace(self._folder / name)
            finally:
                part.unlink(missing_ok=True)
