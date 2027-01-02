"""Serves the page and one game to this computer only."""

from __future__ import annotations

import argparse
import contextlib
import importlib
import json
import random
import secrets
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from typing import Any

from mtg_sim import library

from .bots import BOTS, bots
from .decks import Imported, read, takes_notes
from .images import Fetch, Images, fetch
from .opponents import opponents
from .oracle import Texts
from .session import STOPS, Automations, Session
from .symbols import Symbols
from .translate import add

#: The seat that the browser plays. For two players, a secret link for each seat would say which.
PLAYER = 0
#: What is about the question that the page shows.
ANSWERS = {"pick", "attack_all", "declare", "order_randomly", "undo", "go", "end_turn"}


def from_moxfield(url: str) -> dict[str, Any]:
    """The deck at this address. What asks Moxfield for it isn't in the repository, because it says
    who has been allowed to."""
    try:
        moxfield = importlib.import_module(f"{__package__}.moxfield")
    except ImportError:
        raise ValueError(
            "This copy can't fetch a deck by its address. Use the bookmark below instead."
        ) from None
    deck: dict[str, Any] = moxfield.deck_at(url)
    return deck


class App:
    def __init__(self, texts: Texts | None = None, get: Fetch = fetch) -> None:
        self.texts, self.get = texts, get
        self.symbols = Symbols(get)
        #: Those of the deck being played. They go when another one comes.
        self.images: Images | None = None
        self.session: Session | None = None
        #: They stay for other decks.
        self.automations = Automations()
        self.stops = STOPS
        self.lock = threading.Lock()
        #: Which question is on the page: this changes with everything that is done.
        self.now = secrets.token_hex(8)

    def handle(self, action: str, data: dict[str, Any]) -> dict[str, Any]:
        """Do something, and return what the page should show then."""
        if action == "moxfield":  # It has nothing to do with the game, which needn't wait for it.
            return from_moxfield(str(data["url"]))
        if action == "opponents":
            return {
                "opponents": [
                    {"id": x.id, "name": x.name, "about": x.about, "commander": x.commander}
                    for x in opponents().values()
                ],
                "bots": [{"id": b.id, "name": b.name, "about": b.about} for b in bots()],
            }
        with self.lock:
            # Another tab of the browser still shows an older question, or an older game. What is
            # clicked there would answer this one.
            data = dict(data)
            if data.pop("now", self.now) != self.now and action in ANSWERS:
                action = "state"
            if action == "new":
                two = int(data.get("players", 1)) == 2
                deck, lacking = self.read(str(data["deck"]), "the deck")
                if lacking:
                    return lacking
                other, name, skill = None, "", None
                if two:
                    bot = BOTS.get(str(data.get("bot", bots()[0].id)))
                    if bot is None or not bot.is_here:
                        raise ValueError("this copy doesn't have that bot. Choose another one")
                    other, name, lacking = self.opposing(deck, data)
                    if lacking:
                        return lacking
                    skill = bot.skill()
                images = None
                if data.get("images"):
                    # The opponent's cards are Wastes.
                    pictured = dict.fromkeys([*deck.commanders, *deck.main, *deck.side])
                    printings = deck.printings
                    if other:
                        pictured |= dict.fromkeys([*other.commanders, *other.main, *other.side])
                        printings = {**other.printings, **printings}
                    else:
                        pictured["Wastes"] = None
                    if data.get("oldest"):
                        printings = {}  # Of neither list.
                    images = Images({n: printings.get(n) for n in pictured}, self.get)
                # The page remembers them when this program has ended.
                self.automations = self.automations.but(data.get("automations") or {})
                self.session = Session(
                    deck,
                    seats=("human", "bot" if skill else "random" if two else "idle"),
                    texts=self.texts,
                    images=images,
                    automations=self.automations,
                    opposing=other,
                    first=data.get("first", "random") if two else "me",
                    stops=self.stops,
                    names=(called(deck), name),
                    skill=skill,
                )
                if self.images:
                    self.images.close()
                self.images = images
                if images:
                    images.load_soon()
            s = self.session
            if s is None:
                return {"game": None}
            match action:
                case "new" | "state":
                    pass
                case "pick":
                    s.pick(PLAYER, int(data["index"]))
                case "attack_all":
                    s.attack_all(PLAYER)
                case "declare":
                    s.declare(PLAYER, list(data["pairs"]))
                case "order_randomly":
                    s.order_randomly(PLAYER)
                case "go":
                    s.go(rush=bool(data.get("rush")))
                case "end_turn":
                    s.end_turn(PLAYER)
                case "stop":
                    s.set_stop(bool(data["mine"]), str(data["step"]), bool(data["on"]))
                    self.stops = s.stops
                case "undo":
                    s.undo()
                case "restart":
                    s.restart(same_shuffle=bool(data.get("same_shuffle")))
                case "settings":
                    s.configure(**{k: bool(v) for k, v in data.items()})
                    self.automations = s.automations
                case _:
                    raise ValueError(f"no action {action}")
            made = library.cards.keys() & {*s.deck.main, *s.deck.commanders, *s.deck.side}
            # What is typed to find a name comes with "state".
            shown = s.view(PLAYER, str(data.get("sought", "")))
            if action != "state":
                # Not before: after an error the page still shows the same question.
                self.now = secrets.token_hex(8)
            return {
                "game": shown,
                "translated": sorted(made),
                "now": self.now,
                "remarks": [
                    *remarks(s.deck),
                    *(left_out(s.opposing, "the opponent's") if s.duel else []),
                ],
            }

    def read(self, text: str, what: str) -> tuple[Imported, dict[str, Any] | None]:
        """A deck, and what the page should say if it can't be played."""
        deck, why = read(text), {}
        if (lacking := [*deck.missing, *deck.left_out]) and self.texts:
            why = add(lacking, self.texts)
            deck = read(text)
        if deck.missing:
            return deck, {"missing": deck.missing, "why": why}
        if deck.main.total() < 7:
            raise ValueError(f"{what} needs at least 7 cards")
        return deck, None

    def opposing(
        self, deck: Imported, data: dict[str, Any]
    ) -> tuple[Imported, str, dict[str, Any] | None]:
        """What the opponent plays, and what it is called."""
        wish, problem = str(data.get("opponent", "any")), None
        leads = bool(deck.commanders)
        if wish == "any":
            wish = random.choice([x.id for x in opponents().values() if x.commander == leads])
        if wish == "copy":
            other, name = deck, "A copy of your deck"
        elif wish == "list":
            other, problem = self.read(str(data.get("opponent_deck", "")), "the opponent's deck")
            name = called(other)
        elif wish in opponents():
            other, name = opponents()[wish].deck(), opponents()[wish].name
        else:
            raise ValueError(f"there is no opponent {wish}")
        if problem is None and bool(other.commanders) != leads:
            raise ValueError(
                "Your deck has a commander, and the opponent's doesn't. Choose a Commander deck for them, "
                "a copy of yours, or “Surprise me”."
                if leads
                else "The opponent's deck has a commander, and yours doesn't. Choose another one for them."
            )
        return other, name, problem


def called(deck: Imported) -> str:
    """Something to call a list by that has no name."""
    if deck.commanders:
        return " & ".join(deck.commanders)
    return f"{deck.main.total()} cards"


def left_out(deck: Imported, whose: str) -> list[str]:
    if not deck.left_out:
        return []
    names = ", ".join(deck.left_out)
    return [f"Not in {whose} sideboard, since they can't be played yet: {names}"]


def remarks(deck: Imported) -> list[str]:
    """What isn't as the list may have meant it."""
    out = left_out(deck, "your")
    cards = dict.fromkeys([*deck.main, *deck.side, *deck.commanders])
    if lacking := [n for n in cards if n not in deck.notes and takes_notes(n)]:
        out.append(
            f"Nothing is noted from a draft for {', '.join(lacking)}. To change that, add a line "
            f"“Draft notes” to the decklist, and under it a number, as in “{lacking[0]}: 3”, or "
            f"words, as in “{lacking[0]}: Red; Blue”, or for Cogwork Tracker “opponent”"
        )
    return out


def make_server(port: int, texts: Texts | None = None, get: Fetch = fetch) -> ThreadingHTTPServer:
    app = App(texts, get)
    page = files(__package__).joinpath("index.html").read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def reply(self, status: int, kind: str, body: bytes, keep: str = "no-store") -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", keep)
            self.end_headers()
            self.wfile.write(body)

        def is_local(self) -> bool:
            """Not another site that has its name point to this computer."""
            host = self.headers.get("Host", "").rsplit(":", 1)[0]
            return host in ("localhost", "127.0.0.1")

        def do_GET(self) -> None:
            images = app.images
            image = images.read(self.path) if images and self.is_local() else None
            if image is not None:
                kind = "image/webp" if image[8:12] == b"WEBP" else "image/jpeg"
                return self.reply(200, kind, image)
            symbol = app.symbols.read(self.path) if self.is_local() else None
            if symbol is not None:
                kind = "image/svg+xml" if self.path.endswith(".svg") else "image/jpeg"
                return self.reply(200, kind, symbol, "max-age=86400")
            found = self.is_local() and self.path == "/"
            self.reply(200 if found else 404, "text/html; charset=utf-8", page if found else b"")

        def do_POST(self) -> None:
            # Other sites can't send this type without being allowed to.
            if not self.is_local() or self.headers.get("Content-Type") != "application/json":
                return self.reply(403, "text/plain", b"")
            try:
                data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                if not isinstance(data, dict):
                    raise ValueError("not an object")
                status, out = 200, app.handle(self.path.removeprefix("/api/"), data)
            except ValueError as e:
                status, out = 400, {"error": str(e)}
            except BaseException as e:  # A panic of the engine is no `Exception`.
                traceback.print_exc()
                status, out = 500, {"error": f"Something is wrong here: {type(e).__name__}: {e}"}
            self.reply(status, "application/json", json.dumps(out).encode())

        def log_message(self, format: str, *args: Any) -> None:
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Play a deck by yourself in the browser.")
    parser.add_argument("--port", type=int, default=8642)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    texts = Texts()
    texts.update_soon()
    try:
        server = make_server(args.port, texts)
    except OSError:  # Something else uses it.
        server = make_server(0, texts)
    url = f"http://localhost:{server.server_port}"
    print(f"Playtester at {url} (Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    with contextlib.suppress(KeyboardInterrupt):
        server.serve_forever()
