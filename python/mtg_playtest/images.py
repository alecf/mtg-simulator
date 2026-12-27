"""Pictures of the cards of one deck, from Scryfall, kept in memory only while it is played.

The printing that the list names is shown, or else the oldest one. The game doesn't wait: a card
without a picture, or whose picture hasn't arrived, is drawn from what the engine and `oracle.py` know.
"""

from __future__ import annotations

import json
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Literal

from .decks import Printing
from .oracle import HEADERS

API = "https://api.scryfall.com/cards"
#: The API allows two requests a second. The pictures themselves have no limit.
PAUSE = 0.55
#: How many cards one request may name, and how long a search may be.
MOST, LONGEST = 75, 1000

Card = dict[str, Any]
#: Gets an address, or sends it some JSON.
Fetch = Callable[[str, Any], bytes]

_turn = threading.Lock()
_last = 0.0


def fetch(url: str, data: Any = None) -> bytes:
    global _last
    if url.startswith(API):
        with _turn:
            time.sleep(max(0.0, _last + PAUSE - time.monotonic()))
            _last = time.monotonic()
    body = None if data is None else json.dumps(data).encode()
    headers = HEADERS if body is None else {**HEADERS, "Content-Type": "application/json"}
    with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=30) as r:
        content: bytes = r.read()
        return content


def plain(name: str) -> str:
    """Without the version that the engine adds: "Cryptic Spires (W U)"."""
    return re.sub(r" \([WUBRG ]+\)$", "", name)


def names_of(card: Card) -> list[str]:
    """Its whole name, and those of its faces, the first one first."""
    return [card["name"], *(f["name"] for f in card.get("card_faces", []))]


def pictures(card: Card) -> dict[str, str]:
    """The address of the picture for each name that the card can have in a game."""
    if card.get("image_status") in ("missing", "placeholder"):
        return {}

    def best(uris: Mapping[str, str]) -> str | None:
        return uris.get("grid") or uris.get("normal")

    faces = card.get("card_faces", [])
    whole = best(card.get("image_uris", {}))
    if whole:
        return dict.fromkeys(names_of(card), whole)
    found = {f["name"]: url for f in faces if (url := best(f.get("image_uris", {})))}
    if faces and faces[0]["name"] in found:
        found[card["name"]] = found[faces[0]["name"]]
    return found


def match(name: str, cards: Iterable[Card]) -> Card | None:
    """The card with this name. A part of another card can have the same one, but comes last."""
    want = plain(name).lower()
    found = [(names.index(want), c) for c in cards if want in (names := lowered(c))]
    return min(found, key=lambda f: f[0])[1] if found else None


def lowered(card: Card) -> list[str]:
    return [n.lower() for n in names_of(card)]


def searches(names: Iterable[str]) -> Iterator[str]:
    """Searches for the oldest printing of each card, none of them too long."""
    end = ") prefer:oldest"
    query = ""
    for name in names:
        term = '!"{}"'.format(plain(name).replace('"', ""))
        if query and len(query) + len(" or ") + len(term) + len(end) > LONGEST:
            yield query + end
            query = ""
        query = f"{query} or {term}" if query else f"({term}"
    if query:
        yield query + end


def look_up(wanted: Mapping[str, Printing | None], get: Fetch) -> dict[str, Card]:
    """The printing to show for each name. Those that can't be found are left out."""
    found: dict[str, Card] = {}

    def collect(ids: dict[str, dict[str, str]]) -> None:
        for start in range(0, len(ids), MOST):
            part = dict(list(ids.items())[start : start + MOST])
            answer = json.loads(get(f"{API}/collection", {"identifiers": list(part.values())}))
            for name, wants in part.items():
                keys = [k for k in ("set", "collector_number") if k in wants]
                fitting = [
                    c
                    for c in answer["data"]
                    if all(str(c[k]).lower() == wants[k].lower() for k in keys)
                ]
                card = match(name, fitting)
                if card and pictures(card):
                    found[name] = card

    # A number can be wrong, or a set: then it is the set alone, or the oldest printing.
    named = {n: p for n, p in wanted.items() if p}
    collect({n: {"set": p.set, "collector_number": p.number} for n, p in named.items() if p.number})
    collect({n: {"set": p.set, "name": plain(n)} for n, p in named.items() if n not in found})
    for query in searches(n for n in wanted if n not in found):
        url: str | None = f"{API}/search?" + urllib.parse.urlencode({"q": query})
        cards: list[Card] = []
        while url:
            try:
                answer = json.loads(get(url, None))
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise
                break  # None of them exists.
            cards += answer["data"]
            url = answer.get("next_page")
        for name in wanted:
            if name not in found and f'!"{plain(name).replace(chr(34), "")}"' in query:
                card = match(name, cards)
                if card and pictures(card):
                    found[name] = card
    return found


class Images:
    """The pictures for one deck. After `close`, there are none."""

    def __init__(self, wanted: Mapping[str, Printing | None], get: Fetch = fetch) -> None:
        self.wanted, self._get = wanted, get
        self.state: Literal["loading", "ready", "failed"] = "loading"
        #: Nobody can guess the addresses, and a new deck has others.
        self._secret = secrets.token_urlsafe(16)
        self._addresses: list[str] = []
        self._numbers: dict[str, int] = {}
        self._content: dict[int, bytes] = {}
        self._lock = threading.Lock()
        self._closed = False

    def path(self, name: str) -> str | None:
        """Where the page gets the picture for a name, if it is here."""
        n = self._numbers.get(name, self._numbers.get(plain(name)))
        return f"/images/{self._secret}/{n}" if n in self._content else None

    def read(self, path: str) -> bytes | None:
        start = f"/images/{self._secret}/"
        number = path.removeprefix(start)
        if not path.startswith(start) or not re.fullmatch(r"[0-9]{1,6}", number):
            return None
        return self._content.get(int(number))

    @property
    def missing(self) -> list[str]:
        """The cards of the deck without a picture, once it is known which."""
        if self.state == "loading":
            return []
        return [n for n in self.wanted if self.path(n) is None]

    def load(self) -> None:
        try:
            cards = look_up(self.wanted, self._get)
            chosen: dict[str, str] = {}
            # What is in the deck comes before the other parts of its cards.
            for card in cards.values():
                for name, url in pictures(card).items():
                    chosen.setdefault(name, url)
            for name, card in cards.items():
                urls = pictures(card)
                chosen[name] = urls.get(plain(name)) or urls[names_of(card)[0]]
            self._addresses = list(dict.fromkeys(chosen.values()))
            self._numbers = {name: self._addresses.index(url) for name, url in chosen.items()}
            with ThreadPoolExecutor(8) as pool:
                complete = all(list(pool.map(self._load_one, range(len(self._addresses)))))
        # Whatever went wrong, the game goes on without them.
        except Exception as e:
            print(f"Card images could not be fetched: {e}")
            complete = False
        self.state = "ready" if complete else "failed"

    def _load_one(self, number: int) -> bool:
        if self._closed:
            return False
        try:
            content = self._get(self._addresses[number], None)
        except OSError as e:
            print(f"A card image could not be fetched: {e}")
            return False
        with self._lock:
            if not self._closed:
                self._content[number] = content
        return True

    def load_soon(self) -> None:
        threading.Thread(target=self.load, daemon=True).start()

    def close(self) -> None:
        """Forget them all, also those still on their way."""
        with self._lock:
            self._closed = True
            self._content.clear()
