"""The pictures of cards in mtg_playtest: which printing is shown, and for how long they are kept."""

import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from email.message import Message
from typing import Any

import pytest

from mtg_playtest.decks import Printing, read
from mtg_playtest.images import LONGEST, Images, match, searches
from mtg_playtest.server import make_server
from mtg_playtest.session import Session


def printed(name: str, set: str, number: str, **more: Any) -> dict[str, Any]:
    uri = {"grid": f"https://img/{set}/{number}"}
    return {"name": name, "set": set, "collector_number": number, "image_uris": uri} | more


def two_sided(name: str, set: str, number: str) -> dict[str, Any]:
    faces = [
        {"name": n, "image_uris": {"grid": f"https://img/{set}/{number}/{i}"}}
        for i, n in enumerate(name.split(" // "))
    ]
    return {"name": name, "set": set, "collector_number": number, "card_faces": faces}


class Scryfall:
    """Answers like the real one. The cards are in the order of their release."""

    CARDS = [
        printed("Lightning Bolt", "lea", "161"),
        printed("Mountain", "lea", "292"),
        printed("Shock", "sth", "98"),
        printed("Lightning Bolt", "m10", "146"),
        printed("Lightning Bolt", "sld", "1", image_status="placeholder"),
        two_sided("Delver of Secrets // Insectile Aberration", "isd", "51"),
        printed(
            "Emeritus of Conflict // Lightning Bolt",
            "sos",
            "332",
            card_faces=[{"name": "Emeritus of Conflict"}, {"name": "Lightning Bolt"}],
        ),
    ]

    def __init__(self) -> None:
        self.asked: list[str] = []

    def __call__(self, url: str, data: Any) -> bytes:
        self.asked.append(url)
        if url.startswith("https://img/"):
            return url.encode()
        if data:
            found = [self.find(i) for i in data["identifiers"]]
            return json.dumps({"data": [c for c in found if c]}).encode()
        [query] = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["q"]
        assert query.endswith(" prefer:oldest")
        oldest: dict[str, Any] = {}
        for c in self.CARDS:
            if any(f'!"{n}"' in query for n in [c["name"], *c["name"].split(" // ")]):
                oldest.setdefault(c["name"], c)
        if not oldest:
            raise urllib.error.HTTPError(url, 404, "Not Found", Message(), None)
        # By name, so not always with the card itself first.
        return json.dumps({"data": sorted(oldest.values(), key=lambda c: c["name"])}).encode()

    def find(self, wants: dict[str, str]) -> dict[str, Any] | None:
        def fits(c: dict[str, Any]) -> bool:
            return all(
                v in (c["name"], *c["name"].split(" // ")) if k == "name" else c[k] == v
                for k, v in wants.items()
            )

        return next(filter(fits, self.CARDS), None)


def shown(wanted: dict[str, Printing | None], name: str) -> str | None:
    images = Images(wanted, Scryfall())
    images.load()
    path = images.path(name)
    content = images.read(path) if path else None
    return content.decode().removeprefix("https://img/") if content else None


def test_printings_in_lists() -> None:
    deck = read(
        "4 Lightning Bolt (M10) 146 *F*\n1 Lightning Bolt (LEA) 161\n1 Shock [STH]\n"
        "1 Hill Giant (PLST) M10-146 [Ramp]\n1 Forest\n1 Counterspell (Some Set!) 12\n"
        "1 Lava Spike ()\n1 Rift Bolt (TSP\n1 Cryptic Spires (W U) (OTJ) 7"
    )
    assert deck.missing == {}
    assert deck.main["Lightning Bolt"] == 5 and deck.main["Counterspell"] == 1
    assert deck.printings == {
        "Lightning Bolt": Printing("m10", "146"),
        "Shock": Printing("sth"),
        "Hill Giant": Printing("plst", "M10-146"),
        "Cryptic Spires (W U)": Printing("otj", "7"),
    }


@pytest.mark.parametrize(
    ("printing", "expected"),
    [
        (None, "lea/161"),
        (Printing("m10", "146"), "m10/146"),
        (Printing("m10"), "m10/146"),
        (Printing("m10", "999"), "m10/146"),  # No such number: the set still counts.
        (Printing("sth", "98"), "lea/161"),  # That number is another card.
        (Printing("ramp"), "lea/161"),
        (Printing("sld", "1"), "lea/161"),  # Known, but without a picture.
    ],
)
def test_which_printing_is_shown(printing: Printing | None, expected: str) -> None:
    assert shown({"Lightning Bolt": printing}, "Lightning Bolt") == expected


def test_each_side_has_its_picture() -> None:
    deck: dict[str, Printing | None] = {"Delver of Secrets": None}
    assert shown(deck, "Delver of Secrets") == "isd/51/0"
    assert shown(deck, "Insectile Aberration") == "isd/51/1"


def test_a_part_of_another_card_comes_last() -> None:
    cards = list(reversed(Scryfall.CARDS))
    found = match("Lightning Bolt", cards)
    assert found is not None and found["name"] == "Lightning Bolt"
    both: dict[str, Printing | None] = {"Emeritus of Conflict": None, "Lightning Bolt": None}
    assert shown(both, "Lightning Bolt") == "lea/161"


def test_searches_are_short_enough() -> None:
    names = [f"A card with quite a long name, number {n}" for n in range(100)]
    found = list(searches([*names, '"Lifetime" Pass Holder', "Cryptic Spires (W U)"]))
    assert len(found) > 1 and all(len(q) <= LONGEST for q in found)
    assert all(sum(f'!"{n}"' in q for q in found) == 1 for n in names)
    assert '!"Lifetime Pass Holder" or !"Cryptic Spires") prefer:oldest' in found[-1]


def test_cards_without_a_picture_are_named() -> None:
    images = Images({"No Such Card": None, "Shock": None}, Scryfall())
    assert images.missing == []  # Not known yet.
    images.load()
    assert (images.state, images.missing) == ("ready", ["No Such Card"])


def test_being_offline() -> None:
    def offline(url: str, data: Any) -> bytes:
        raise urllib.error.URLError("offline")

    images = Images({"Shock": None}, offline)
    images.load()
    assert (images.state, images.missing) == ("failed", ["Shock"])
    view = Session(read("20 Mountain\n20 Shock"), seed=1, images=images).view(0)
    assert view["images"] == "failed"
    assert all(c["image"] is None for c in view["players"][0]["hand"])


def test_closing_forgets_also_what_is_on_its_way() -> None:
    images = Images({"Shock": None}, Scryfall())
    images.load()
    path = images.path("Shock")
    assert path and images.read(path)
    images.close()
    assert images.read(path) is None and images.path("Shock") is None
    images.load()
    assert images.path("Shock") is None


def test_the_server_has_them_for_one_deck_only() -> None:
    scryfall = Scryfall()
    server = make_server(0, get=scryfall)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"

    def post(action: str, **data: object) -> dict[str, Any]:
        headers = {"Content-Type": "application/json"}
        r = urllib.request.Request(f"{url}/api/{action}", json.dumps(data).encode(), headers)
        with urllib.request.urlopen(r) as answer:
            game: dict[str, Any] = json.load(answer)["game"]
            return game

    def get(path: str) -> bytes | None:
        try:
            with urllib.request.urlopen(url + path) as answer:
                content: bytes = answer.read()
                return content
        except urllib.error.HTTPError as e:
            assert e.code == 404
            return None

    try:
        assert post("new", deck="60 Shock")["images"] == "off"
        assert scryfall.asked == []
        post("new", deck="60 Shock", images=True)
        while (game := post("state"))["images"] == "loading":
            pass
        path = game["players"][0]["hand"][0]["image"]
        assert get(path) == b"https://img/sth/98"
        assert get("/images/guess/0") is None and get(path + "9") is None
        assert post("restart")["players"][0]["hand"][0]["image"] == path
        assert post("new", deck="60 Shock")["players"][0]["hand"][0]["image"] is None
        assert get(path) is None
    finally:
        server.shutdown()
        server.server_close()
