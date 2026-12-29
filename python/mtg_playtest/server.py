"""Serves the page and one game to this computer only."""

from __future__ import annotations

import argparse
import contextlib
import importlib
import json
import secrets
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from typing import Any

from mtg_sim import library

from .decks import Imported, read, takes_notes
from .images import Fetch, Images, fetch
from .oracle import Texts
from .session import Automations, Session
from .symbols import Symbols
from .translate import add

#: The seat that the browser plays. For two players, a secret link for each seat would say which.
PLAYER = 0
#: What is about the question that the page shows.
ANSWERS = {"pick", "attack_all", "declare", "order_randomly", "undo"}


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
        self.lock = threading.Lock()
        #: Which question is on the page: this changes with everything that is done.
        self.now = secrets.token_hex(8)

    def handle(self, action: str, data: dict[str, Any]) -> dict[str, Any]:
        """Do something, and return what the page should show then."""
        if action == "moxfield":  # It has nothing to do with the game, which needn't wait for it.
            return from_moxfield(str(data["url"]))
        with self.lock:
            # Another tab of the browser still shows an older question, or an older game. What is
            # clicked there would answer this one.
            data = dict(data)
            if data.pop("now", self.now) != self.now and action in ANSWERS:
                action = "state"
            if action == "new":
                deck = read(str(data["deck"]))
                why: dict[str, str] = {}
                if (lacking := [*deck.missing, *deck.left_out]) and self.texts:
                    why = add(lacking, self.texts)
                    deck = read(str(data["deck"]))
                if deck.missing:
                    return {"missing": deck.missing, "why": why}
                if deck.main.total() < 7:
                    raise ValueError("the deck needs at least 7 cards")
                images = None
                if data.get("images"):
                    # The opponent's cards are Wastes.
                    pictured = dict.fromkeys([*deck.commanders, *deck.main, *deck.side, "Wastes"])
                    printings = {} if data.get("oldest") else deck.printings
                    images = Images({n: printings.get(n) for n in pictured}, self.get)
                # The page remembers them when this program has ended.
                self.automations = self.automations.but(data.get("automations") or {})
                self.session = Session(
                    deck, texts=self.texts, images=images, automations=self.automations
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
                "remarks": remarks(s.deck),
            }


def remarks(deck: Imported) -> list[str]:
    """What isn't as the list may have meant it."""
    out = []
    if deck.left_out:
        out.append(
            f"Not in your sideboard, since they can't be played yet: {', '.join(deck.left_out)}"
        )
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
                return self.reply(200, "image/svg+xml", symbol, "max-age=86400")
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
