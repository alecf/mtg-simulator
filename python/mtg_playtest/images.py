"""Pictures of the cards of one deck, from Scryfall, kept in memory only while it is played.

The printing that the list names is shown, or else the oldest one. The game doesn't wait: a card
without a picture, or whose picture hasn't arrived, is drawn from what the engine and `oracle.py` know.
The tokens that a deck can make come with its cards; `tokens.py` says which ones.
"""

from __future__ import annotations

import http.client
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
from dataclasses import dataclass
from typing import Any, Literal

from .decks import Printing
from .oracle import HEADERS
from .tokens import APART, SAME, Look, Table, named, object_look, printed_look, table

API = "https://api.scryfall.com/cards"
#: The API allows two requests a second. The pictures themselves have no limit.
PAUSE = 0.55
#: How many cards one request may name, and how long a search may be.
MOST, LONGEST = 75, 1000

Card = dict[str, Any]
Json = Any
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


def melded(cards: Iterable[Card], get: Fetch) -> list[Card]:
    """What the meld cards among these are together, from the same set. No deck names those."""
    ids = {
        part["id"]
        for card in cards
        for part in card.get("all_parts", [])
        if part["component"] == "meld_result" and part["name"] != card["name"]
    }
    found: list[Card] = []
    for start in range(0, len(ids), MOST):
        some = [{"id": i} for i in sorted(ids)[start : start + MOST]]
        found += json.loads(get(f"{API}/collection", {"identifiers": some}))["data"]
    return [c for c in found if pictures(c)]


@dataclass(frozen=True)
class Shown:
    """A token, emblem or helper card that goes with a card of the deck, and its picture."""

    look: Look
    #: The names of that card and of its faces.
    makers: frozenset[str]
    url: str
    #: The picture is of another token: this one was never printed.
    stand_in: bool = False


class Images:
    """The pictures for one deck. After `close`, there are none."""

    def __init__(
        self,
        wanted: Mapping[str, Printing | None],
        get: Fetch = fetch,
        tokens: Table | None = None,
    ) -> None:
        self.wanted, self._get, self._table = wanted, get, tokens
        self._result: Literal["ready", "failed"] = "ready"
        #: How many loads are under way: that of the deck, and of tokens that nobody expected.
        self._busy = 1
        #: Nobody can guess the addresses, and a new deck has others.
        self._secret = secrets.token_urlsafe(16)
        self._addresses: list[str] = []
        self._numbers: dict[str, int] = {}
        self._content: dict[int, bytes] = {}
        #: By name of a card or face: its printing, and what it looks like.
        self._cards: dict[str, tuple[Card, Look]] = {}
        self._tokens: list[Shown] = []
        self._lock = threading.Lock()
        self._closed = False

    @property
    def state(self) -> Literal["loading", "ready", "failed"]:
        return "loading" if self._busy else self._result

    @property
    def progress(self) -> tuple[int, int]:
        """How many pictures are here, and how many there will be: 0 until that is known."""
        return len(self._content), len(self._addresses)

    def path(self, name: str) -> str | None:
        """Where the page gets the picture for a name, if it is here."""
        return self._path(self._numbers.get(name, self._numbers.get(plain(name))))

    def _path(self, n: int | None) -> str | None:
        return f"/images/{self._secret}/{n}" if n in self._content else None

    def token(self, o: Json) -> tuple[str | None, bool]:
        """The picture of a token, and whether it only stands in for one that was never printed.

        `made` is what it was when it was created, and `maker` the name of what created it. Without
        them, it is the token that comes nearest to what is there now.
        """
        now, made = o["chars"], o.get("made")
        # With another name it has turned over, or become a copy of something else.
        look = object_look(made if made and made["name"] == now["name"] else now)
        if not look.name:
            return None, False
        maker = plain(o.get("maker") or "").lower()
        found = self._nearest(look, maker)
        card = self._cards.get(look.name.lower())
        # A copy of a card looks like the card, unless there is a token card for it: "Embalm".
        if card and (found is None or card[1].distance(look) <= found.look.distance(look)):
            return self.path(look.name), False
        if found is None:
            # Of a type that was chosen, or a copy of something without a picture. That card
            # doesn't say which.
            spare = [s for n in ("Any", "Copy") for s in self._tokens if s.look.name == n]
            return (self._path_of(spare[0].url), True) if spare else (None, False)
        return self._path_of(found.url), found.stand_in

    def _nearest(self, look: Look, maker: str) -> Shown | None:
        def far(s: Shown) -> tuple[bool, bool, bool, int]:
            d = s.look.distance(look)
            # Only the maker tells tokens apart that look the same.
            return named(s.look.name) != named(look.name), d > SAME, maker not in s.makers, d

        def possible(s: Shown) -> bool:
            if s.look.types & {"Emblem", "Dungeon", "Card"}:
                return False
            return named(s.look.name) == named(look.name) or s.look.is_old(look)

        found = min(filter(possible, self._tokens), key=far, default=None)
        if found and found.look.distance(look) <= APART:
            return found
        # Not one that the deck makes, as far as anybody knows.
        kind = self._table.find(look) if self._table else None
        if (
            self._table
            and kind
            and (found is None or kind.look.distance(look) < found.look.distance(look))
        ):
            home = self._cards.get(maker) or next(iter(self._cards.values()), ({}, look))
            url = self._table.print_for(kind, home[0]).url
            found = Shown(kind.look, frozenset({maker}), url, bool(kind.stand_in))
            self._tokens.append(found)
        return found

    def faces(self, name: str) -> list[str]:
        """The names of all faces of a card, if it is known."""
        card, _ = self._cards.get(plain(name).lower(), (None, None))
        return [name, *names_of(card)] if card else [name]

    def emblem(self, owners: Iterable[str]) -> tuple[str | None, bool]:
        """The picture of an emblem, if only one of these cards can have made it, and whether it
        only stands in for one that was never printed."""
        names = {plain(n).lower() for n in owners}
        found = {
            (s.url, s.stand_in)
            for s in self._tokens
            if "Emblem" in s.look.types and s.makers & names
        }
        if len(found) != 1:
            return None, False
        url, stand_in = found.pop()
        return self._path_of(url), stand_in

    def helper(self, name: str) -> str | None:
        """The picture of what helps to play, and is no token: "The Monarch", or a dungeon."""
        return next((self._path_of(s.url) for s in self._tokens if s.look.name == name), None)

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
            for card in melded(list(cards.values()), self._get):
                cards.setdefault(card["name"], card)
            chosen: dict[str, str] = {}
            # What is in the deck comes before the other parts of its cards.
            for card in cards.values():
                for name, url in pictures(card).items():
                    chosen.setdefault(name, url)
            for name, card in cards.items():
                urls = pictures(card)
                chosen[name] = urls.get(plain(name)) or urls[names_of(card)[0]]
            self._tokens = self._tokens_of(cards)
            for name, url in chosen.items():
                self._numbers[name] = self._number(url)
            for s in self._tokens:
                self._number(s.url)
            with ThreadPoolExecutor(8) as pool:
                complete = all(list(pool.map(self._load_one, range(len(self._addresses)))))
        # Whatever went wrong, the game goes on without them.
        except Exception as e:
            print(f"Card images could not be fetched: {e}")
            complete = False
        self._done(complete)

    def _tokens_of(self, cards: Mapping[str, Card]) -> list[Shown]:
        """What the cards of the deck can make, each as it goes with the printing of its card."""
        if self._table is None:
            self._table = table()
        out: dict[Shown, None] = {}
        for card in cards.values():
            for face in [card, *card.get("card_faces", [])]:
                self._cards.setdefault(face["name"].lower(), (card, printed_look(face, card)))
            makers = frozenset(lowered(card))
            for kind in self._table.of_card(card["name"]):
                url = self._table.print_for(kind, card).url
                out[Shown(kind.look, makers, url, bool(kind.stand_in))] = None
        return list(out)

    def _number(self, url: str) -> int:
        with self._lock:
            if url not in self._addresses:
                self._addresses.append(url)
            return self._addresses.index(url)

    def _path_of(self, url: str) -> str | None:
        """Where the page gets this picture. If nobody expected it, it is fetched now."""
        if url not in self._addresses and not self._closed:
            n = self._number(url)
            with self._lock:
                self._busy += 1
            threading.Thread(target=lambda: self._done(self._load_one(n)), daemon=True).start()
        return self._path(self._addresses.index(url)) if url in self._addresses else None

    def _done(self, complete: bool) -> None:
        with self._lock:
            self._busy -= 1
            if not complete:
                self._result = "failed"

    def _load_one(self, number: int) -> bool:
        if self._closed:
            return False
        try:
            content = self._get(self._addresses[number], None)
        except (OSError, http.client.HTTPException) as e:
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
