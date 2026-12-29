"""The pictures of cards in mtg_playtest: which printing is shown, and for how long they are kept."""

import http.client
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from email.message import Message
from typing import Any

import pytest

import mtg_sim
from mtg_playtest.decks import Imported, Printing, read
from mtg_playtest.images import LONGEST, Images, match, searches
from mtg_playtest.server import App, make_server
from mtg_playtest.session import Session
from mtg_playtest.token_table import created_by, helpers_by, is_near, wanted_by
from mtg_playtest.tokens import Look, Table, keywords_in, table
from mtg_sim import _native, library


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


@pytest.mark.parametrize(("oldest", "expected"), [(False, "m10/146"), (True, "lea/161")])
def test_the_printings_of_a_list_can_be_ignored(oldest: bool, expected: str) -> None:
    app = App(get=Scryfall())
    app.handle("new", {"deck": "60 Lightning Bolt (M10) 146", "images": True, "oldest": oldest})
    images = app.images
    assert images
    images.load()
    content = images.read(images.path("Lightning Bolt") or "")
    assert content == f"https://img/{expected}".encode()


def test_each_side_has_its_picture() -> None:
    deck: dict[str, Printing | None] = {"Delver of Secrets": None}
    assert shown(deck, "Delver of Secrets") == "isd/51/0"
    assert shown(deck, "Insectile Aberration") == "isd/51/1"


def test_what_meld_cards_are_together_has_its_picture() -> None:
    """From the same set, though no deck names it. [CR 713.1]"""
    whole = printed("Chittering Host", "emn", "96b", id="host")
    part = {"id": "host", "component": "meld_result", "name": "Chittering Host"}
    rats = printed("Graf Rats", "emn", "91a", id="rats", all_parts=[part])

    class WithRats(Scryfall):
        CARDS = [rats, whole]

    images = Images({"Graf Rats": None}, WithRats())
    images.load()
    path = images.path("Chittering Host")
    assert path is not None and images.read(path) == b"https://img/emn/96b"
    assert images.missing == []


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


def test_a_picture_that_is_cut_short() -> None:
    # This is no `OSError`. The page asked again every second, forever.
    def cut(url: str, data: Any) -> bytes:
        if url.startswith("https://img"):
            raise http.client.IncompleteRead(b"RIFF")
        return Scryfall()(url, data)

    images = Images({"Shock": None}, cut)
    images.load()
    before = threading.active_count()
    images._path_of("https://img/of/a/token")
    for _ in range(100):
        if threading.active_count() <= before:
            break
        time.sleep(0.02)
    assert images.state == "failed"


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


# ---- Tokens ----


def token_table() -> Table:
    """Two sets with Soldiers, a promo set with neither, and an old set without token cards."""
    return Table.of(
        {
            "kinds": [
                ["Soldier", "Creature — Soldier", "W", "1/1", "", [["s-new", "tnew"], ["s-other", "tnew"], ["s-com", "tcom"], ["s-old", "told"]]],
                ["Soldier", "Creature — Soldier", "W", "2/2", "Vigilance", [["big", "tnew"]]],
                ["Spirit", "Creature — Spirit", "W", "1/1", "", [["walks", "tnew"]]],
                ["Spirit", "Creature — Spirit", "W", "1/1", "Flying", [["flies", "tnew"]]],
                ["Incubator", "Artifact — Incubator", "", "", "{2}: Transform this token.", [["dfc", "tnew"]]],
                ["Phyrexian", "Artifact Creature — Phyrexian", "", "0/0", "", [["dfc", "tnew", 1]]],
                ["Wurm", "Artifact Creature — Wurm", "", "3/3", "Deathtouch", [["wurm", "tnew"]]],
                ["Ooze", "Creature — Ooze", "G", "*/*", "", [["ooze", "tnew"]]],
                ["Kelp", "Creature — Plant Wall", "U", "0/1", "Defender", [["plant", "tnew"]], "Plant"],
                ["Ajani Emblem", "Emblem — Ajani", "", "", "", [["emblem", "tnew"]]],
                ["Test Dungeon", "Dungeon", "", "", "", [["dungeon", "tnew"]]],
                ["The Monarch", "Card", "", "", "", [["monarch", "tnew"]]],
                ["Grizzly Hero", "Creature — Zombie Bear", "B", "4/4", "", [["embalmed", "tnew"]]],
                ["Copy", "", "", "", "", [["copy", "tnew"]]],
                ["Goat", "Creature — Goat", "W", "0/1", "", [["goat", "told"], ["goat-com", "tcom"]]],
            ],
            "cards": {
                "Maker": [0], "Other Maker": [0, 1], "Spirits": [2, 3], "Incubate": [4, 5],
                "Engine": [6, 7], "Kelp Wall": [8], "Ajani": [9, 10, 11], "Grizzly Hero": [12],
                "Cloner": [13],
            },
            "sets": {
                "new": ["", "2020-01-01"], "tnew": ["new", "2020-01-01"],
                "pnew": ["new", "2020-01-01"], "com": ["new", "2020-01-01"],
                "tcom": ["com", "2020-01-01"], "old": ["", "2000-01-01"],
                "told": ["old", "2000-01-01"], "bare": ["", "2001-01-01"],
                "plst": ["", "2020-09-26"],
            },
        }
    )  # fmt: skip


@pytest.mark.parametrize(
    ("card", "expected"),
    [
        ({"set": "new"}, "s-new"),
        ({"set": "new", "all_parts": [{"id": "s-other"}]}, "s-other"),
        # Scryfall names one of another set, but this set has its own.
        ({"set": "com", "all_parts": [{"id": "s-new"}]}, "s-com"),
        ({"set": "pnew"}, "s-new"),
        ({"set": "bare"}, "s-old"),  # The nearest by date.
        ({"set": "bare", "all_parts": [{"id": "s-com"}]}, "s-old"),
        ({"set": "bare", "released_at": "2019-01-01"}, "s-new"),
        ({"set": "plst", "collector_number": "OLD-12"}, "s-old"),
        ({}, "s-old"),
    ],
)
def test_which_printing_of_a_token_goes_with_a_card(card: dict[str, Any], expected: str) -> None:
    table = token_table()
    assert table.print_for(table.kinds[0], card).id == expected


def test_a_token_as_it_was_called_when_its_set_came_out() -> None:
    table = token_table()
    now = ["Phyrexian Wurm", "Artifact Creature — Phyrexian Wurm", "", "3/3", "Deathtouch",
           [["now", "tcom"]]]  # fmt: skip
    [kind] = Table.of({"kinds": [now], "cards": {}, "sets": {}}).kinds
    table.kinds.append(kind)
    table.sets["tcom"] = table.sets["com"] = ("", "2024-01-01")
    assert table.print_for(kind, {"set": "com"}).id == "now"
    assert table.print_for(kind, {"set": "new"}).id == "wurm"


def in_game(name: str, types: str, size: str = "", colors: str = "White", **more: Any) -> Any:
    kinds, _, subtypes = types.partition(" — ")
    power, toughness = map(int, size.split("/")) if size else (None, None)
    chars = {"name": name, "supertypes": [], "types": kinds.split(), "subtypes": subtypes.split(),
             "colors": colors.split(), "abilities": more.pop("abilities", []),
             "power": power, "toughness": toughness}  # fmt: skip
    return {"chars": chars, "token": True} | more


def tokens_of(*cards: dict[str, Any]) -> Images:
    def get(url: str, data: Any) -> bytes:
        return json.dumps({"data": list(cards)}).encode() if "search" in url else url.encode()

    images = Images({c["name"]: None for c in cards}, get, token_table())
    images.load()
    assert images.state == "ready"
    return images


def picture(images: Images, o: Any) -> str | None:
    path, _ = images.token(o)
    content = images.read(path) if path else None
    return content.decode().rpartition("/")[2].removesuffix(".webp") if content else None


FLYING: Any = {"abilities": [{"Keyword": "Flying"}]}


@pytest.mark.parametrize(
    ("maker", "token", "expected"),
    [
        ("Maker", in_game("Soldier Token", "Creature — Soldier", "1/1"), "s-new"),
        ("Maker", in_game("Soldier Token", "Creature — Soldier", "2/2"), "s-new"),  # Pumped.
        ("Other Maker", in_game("Soldier Token", "Creature — Soldier", "2/2"), "big"),
        ("Spirits", in_game("Spirit Token", "Creature — Spirit", "1/1"), "walks"),
        ("Spirits", in_game("Spirit Token", "Creature — Spirit", "1/1", **FLYING), "flies"),
        ("Incubate", in_game("Incubator Token", "Artifact — Incubator", colors=""), "dfc"),
        # Its types were changed after the card was printed.
        ("Engine", in_game("Phyrexian Wurm Token", "Artifact Creature — Phyrexian Wurm", "3/3", "",
                           abilities=[{"Keyword": "Deathtouch"}]), "wurm"),
        ("Engine", in_game("Ooze Token", "Creature — Ooze", "7/7", "Green"), "ooze"),
        ("Maker", in_game("Nobody Token", "Creature — Elf", "1/1", "Green"), None),
        ("Cloner", in_game("Unheard Of", "Creature — Elf", "1/1", "Green"), "copy"),
    ],
)  # fmt: skip
def test_which_token_is_shown(maker: str, token: Any, expected: str | None) -> None:
    assert picture(tokens_of(printed(maker, "new", "1")), token) == expected


def test_both_sides_of_a_token() -> None:
    images = tokens_of(printed("Incubate", "new", "1"))
    back = in_game("Phyrexian Token", "Artifact Creature — Phyrexian", "2/2", "")
    path, _ = images.token(back)
    assert path and images.read(path) == b"https://cards.scryfall.io/grid/back/d/f/dfc.webp"


def test_the_maker_tells_apart_what_looks_the_same() -> None:
    cards = [printed("Maker", "new", "1"), printed("Other Maker", "old", "1")]
    images = tokens_of(*cards)
    soldier = in_game("Soldier Token", "Creature — Soldier", "1/1")
    assert picture(images, soldier | {"maker": "Maker"}) == "s-new"
    assert picture(images, soldier | {"maker": "Other Maker"}) == "s-old"
    # What it was when it was made counts, not what it has become.
    big = in_game(
        "Soldier Token", "Creature — Soldier", "2/2", abilities=[{"Keyword": "Vigilance"}]
    )
    assert picture(images, big | {"made": soldier["chars"], "maker": "Other Maker"}) == "s-old"


def test_a_token_that_turned_over_since_it_was_made() -> None:
    images = tokens_of(printed("Incubate", "new", "1"))
    front = in_game("Incubator Token", "Artifact — Incubator", colors="")
    back = in_game("Phyrexian Token", "Artifact Creature — Phyrexian", "2/2", "")
    path, _ = images.token(back | {"made": front["chars"], "maker": "Incubate"})
    assert path and b"/back/" in (images.read(path) or b"")


def test_a_copy_looks_like_the_card_unless_a_token_card_is_for_it() -> None:
    hero = printed("Grizzly Hero", "new", "1", type_line="Creature — Bear", colors=["W"],
                   power="2", toughness="2")  # fmt: skip
    images = tokens_of(hero)
    path, _ = images.token(in_game("Grizzly Hero", "Creature — Bear", "2/2"))
    assert path == images.path("Grizzly Hero") is not None
    embalmed = in_game("Grizzly Hero", "Creature — Zombie Bear", "4/4", "Black")
    assert picture(images, embalmed) == "embalmed"


def test_a_stand_in_says_so() -> None:
    images = tokens_of(printed("Kelp Wall", "new", "1"))
    path, stand_in = images.token(in_game("Kelp", "Creature — Plant Wall", "0/1", "Blue"))
    assert path and stand_in


def test_the_card_for_any_copy_does_not_say_of_what() -> None:
    images = tokens_of(printed("Cloner", "new", "1"))
    path, stand_in = images.token(in_game("Unheard Of", "Creature — Elf", "1/1", "Green"))
    assert path and stand_in


def test_a_token_that_nobody_expected_is_fetched_without_waiting() -> None:
    images = tokens_of(printed("Maker", "com", "1"))
    goat = in_game("Goat Token", "Creature — Goat", "0/1")
    images.token(goat)
    while images.state == "loading":
        pass
    assert picture(images, goat) == "goat-com"


def test_a_set_whose_token_card_does_not_say_haste() -> None:
    table = token_table()
    quick = ["Soldier", "Creature — Soldier", "W", "1/1", "Haste", [["quick", "tcom"]]]
    [kind] = Table.of({"kinds": [quick], "cards": {}, "sets": {}}).kinds
    table.kinds.append(kind)
    assert table.print_for(kind, {"set": "old"}).id == "s-old"
    assert table.print_for(kind, {"set": "new"}).id == "quick"  # Its Commander decks have it.
    assert table.print_for(kind, {"set": "bare"}).id == "quick"


def test_landwalk_and_umbra_armor_by_any_name() -> None:
    assert keywords_in("Islandwalk")[0] == {"landwalk"}
    assert keywords_in("Totem armor (Words.)")[0] == keywords_in("Umbra armor")[0]


def test_what_scryfall_leaves_out() -> None:
    def names(card: str) -> set[str]:
        return {k.look.name for k in table().of_card(card)}

    assert "The Monarch" in names("Ginger, Queen of Sweets")
    assert "Camarid" in names("Sarpadian Empires, Vol. VII")
    [emblem] = [k for k in table().of_card("Karn, Living Legacy") if "Emblem" in k.look.types]
    assert emblem.stand_in
    [beast] = [k for k in table().of_card("One Dozen Eyes") if k.look.name == "Beast"]
    assert beast.look.size == ("5", "5") and not beast.look.keywords
    assert helpers_by("Ascend (Words.)") == ["City's Blessing"]
    assert helpers_by("Return it with Ascend from Avernus") == []


def test_emblems_and_helpers() -> None:
    images = tokens_of(printed("Ajani", "new", "1"), printed("Maker", "new", "2"))
    path, stand_in = images.emblem(["Ajani"])
    assert path and not stand_in and images.emblem(["Maker"]) == (None, False)
    assert images.helper("The Monarch") and images.helper("Test Dungeon")
    assert images.helper("The Initiative") is None


def test_a_token_without_a_picture_stops_nobody() -> None:
    def get(url: str, data: Any) -> bytes:
        if "scryfall.io" in url:
            raise urllib.error.URLError("no answer")
        return Scryfall()(url, data)

    table = token_table()
    table.cards["Shock"] = [0]
    images = Images({"Shock": None}, get, table)
    images.load()
    assert images.state == "failed" and images.path("Shock") and images.missing == []
    assert images.token(in_game("Soldier Token", "Creature — Soldier", "1/1")) == (None, False)


def test_the_page_gets_the_picture_of_a_token() -> None:
    side = mtg_sim.Side(
        library={"Wastes": 9}, hand=["Raise the Alarm"], battlefield=["Plains", "Plains"]
    )
    position = mtg_sim.Position([side, mtg_sim.Side(library={"Wastes": 9})])
    alarm = printed("Raise the Alarm", "m20", "34")
    images = Images({"Raise the Alarm": None}, lambda url, _: (
        json.dumps({"data": [alarm]}).encode() if "search" in url else url.encode()
    ))  # fmt: skip
    images.load()
    s = Session(Imported(), seed=1, position=position, images=images)
    for want in ("Cast Raise the Alarm", "Pass"):
        options = s.view(0)["question"]["options"]
        s.pick(0, next(i for i, o in enumerate(options) if o["text"] == want))
    made = [c for c in s.view(0)["battlefield"] if c["token"]]
    assert len(made) == 2
    # Magic 2020 has a Soldier of its own.
    assert images.read(made[0]["image"]) == (
        b"https://cards.scryfall.io/grid/front/a/4/a491d9da-a58d-4423-b565-c5a99ef63132.webp"
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Create two 1/1 white Soldier creature tokens.", ["Soldier 1/1 W Creature Soldier"]),
        ("Create a Food token and a Treasure token.",
         ["Food - - Artifact Food", "Treasure - - Artifact Treasure"]),
        ("You get an emblem with \"At the beginning of your end step, create three 1/1 white Cat "
         "creature tokens with lifelink.\"", ["Cat 1/1 W Cat Creature lifelink"]),
        ("Create Voja, Friend to Elves, a legendary 3/3 green and white Wolf creature token.",
         ["Voja, Friend to Elves 3/3 GW Creature Legendary Wolf"]),
        ("Create a 0/1 blue Plant Wall creature token with defender named Kelp.",
         ["Kelp 0/1 U Creature Plant Wall defender"]),
        ("Create a 3/3 colorless Golem artifact creature token with flying, a 3/3 colorless Golem "
         "artifact creature token with vigilance, and a Clue token.",
         ["Golem 3/3 - Artifact Creature Golem flying",
          "Golem 3/3 - Artifact Creature Golem vigilance", "Clue - - Artifact Clue"]),
        ("Create a token that's a copy of target creature.", []),
        ("Investigate.", ["Clue - - Artifact Clue"]),
        ("Whenever you create a token, draw a card.", []),
    ],
)  # fmt: skip
def test_which_tokens_a_text_creates(text: str, expected: list[str]) -> None:
    def said(look: Look) -> str:
        size, colors = "/".join(look.size or ()) or "-", "".join(sorted(look.colors)) or "-"
        return " ".join([look.name, size, colors, *sorted(look.types), *sorted(look.keywords)])

    assert [said(look) for look in wanted_by(text)] == expected


def test_no_card_that_somebody_wrote_is_without_its_tokens() -> None:
    """`mtg-cards tokens` goes over all others, and over the texts, for which it needs those."""
    known = table()
    whole = {n.split(" // ")[0]: n for n in known.cards}
    lacking = [
        d["name"]
        for d in json.loads(_native.definitions())
        if d["name"] in whole and d["name"] not in library.cards
        for look in created_by(d)
        if not any(is_near(look, k) for k in known.of_card(whole[d["name"]]))
    ]
    assert lacking == []


def test_the_table_is_whole() -> None:
    known = table()
    assert len(known.cards) > 5000
    assert all(k.prints and all(p.set in known.sets for p in k.prints) for k in known.kinds)
    assert all(0 <= n < len(known.kinds) for numbers in known.cards.values() for n in numbers)
