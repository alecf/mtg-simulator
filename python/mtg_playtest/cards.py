"""`mtg-cards`: writes the cards that the parser refuses, with Claude, in as few words as possible.

mtg-cards next [N]              choose N related cards that nobody has made, and say what is open
mtg-cards brief DECK.txt        the same for what a deck lacks
mtg-cards brief "Goblin Guide" "Fire // Ice"
mtg-cards find WORDS [WORDS...] how the format says something, and cards that do
mtg-cards try FILE              check what was written for the open lines; keep what is right
mtg-cards review                the new cards, a line of text next to its meaning, to be read by somebody else
mtg-cards submit [--dry-run]    a pull request with the new cards, and nothing else
mtg-cards check [NAME... | --changed REF]   every check of new or of these cards
mtg-cards check --all           only the tests of every card, after a change to the engine
mtg-cards status                how many there are, and what needs more from the engine
mtg-cards coverage              try the parser on every card there is
mtg-cards pool [--save | --diff | --why WORDS | --write]   what a change to the parser does to every card
mtg-cards soak [--since REV | NAME...]   really play them at random, and say what broke or did nothing
mtg-cards tokens [CARD [SET]]   the cards with a token that has no picture, or the token cards of one
mtg-cards import                add every card that the parser understands to `library.ron`
"""

from __future__ import annotations

import json
import math
import os
import random
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from mtg_cards import Refused
from mtg_sim import _native, library
from mtg_sim.library import Written

from . import batch, examine, pool, script, soak, token_table
from .batch import Book, Draft
from .decks import read
from .oracle import Texts
from .translate import add, engine_name, make
from .translate import main as coverage

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "crates/cards/data"
#: Where to write the answers to a brief. Git doesn't see it.
WORK = ROOT / "target/cards/batch.txt"


def words(text: str) -> set[str]:
    """The words, and each two next to each other."""
    w = re.findall(r"[a-z]+|[+-]\d|\{t\}", text.lower())
    return {*w, *(f"{a} {b}" for a, b in zip(w, w[1:], strict=False))}


class Similar:
    """Finds the examples whose text is most like another."""

    def __init__(self, examples: Iterable[tuple[str, str]]) -> None:
        self.all = [(words(text), text, shown) for text, shown in examples]
        self.seen = Counter(w for ws, _, _ in self.all for w in ws)

    def all_shown(self) -> list[tuple[str, str]]:
        return [(text, shown) for _, text, shown in self.all]

    def to(self, text: str, n: int) -> list[str]:
        wanted = words(text)

        def score(ws: set[str]) -> float:
            rare = sum(math.log(len(self.all) / self.seen[w]) for w in ws & wanted)
            return rare / math.sqrt(len(ws) + 4)

        best = sorted(
            ((score(ws), text, shown) for ws, text, shown in self.all), key=lambda e: -e[0]
        )
        # Each wording once, whatever its numbers.
        out: dict[str, str] = {}
        for points, text, shown in best[: 8 * n]:
            if points > 1:
                out.setdefault(re.sub(r"\d+|\{[^}]*\}", "#", text), shown)
        return list(out.values())[:n]


def format_rows() -> list[tuple[str, str]]:
    """The tables of CARD_FORMAT.md: a wording, and how to write it."""
    out = []
    for line in (ROOT / "docs/CARD_FORMAT.md").read_text(encoding="utf-8").splitlines():
        cells = line.strip().strip("|").split(" | ", 1)
        if line.lstrip().startswith("| ") and len(cells) == 2 and "`" in cells[1]:
            out.append((cells[0], f"{cells[0].strip()} => {cells[1].strip()}"))
    return out


def definitions() -> dict[str, str]:
    """What was written by hand, each on one line."""
    out = {}
    for path in sorted(DATA.glob("*.ron")):
        text = re.sub(r"^\s*//.*\n", "", path.read_text(encoding="utf-8"), flags=re.M)
        for part in re.split(r"\n    (?=\(name: )", text)[1:]:
            ron = re.sub(r"\s+", " ", part).removesuffix(" ]").strip().rstrip(",")
            if m := re.match(r'\(name: "([^"]+)"', ron):
                out[m[1]] = ron
    return out


def abilities_in(ron: str) -> list[str]:
    m = re.search(r"\babilities: \[", ron)
    return [ron[a:b].strip() for a, b in examine.elements(ron, m.end() - 1)] if m else []


def examples(book: Book) -> list[tuple[str, str]]:
    """Lines of cards with what they mean. Only where it is plain which ability is which line."""
    out = []
    for name, ron in (definitions() | library.cards).items():
        card = book.find(name)
        if card is None or "other: " in ron:
            continue
        lines = book.parser.clean(card).split("\n") if "oracle_text" in card else []
        found = abilities_in(ron)
        if len(lines) == len(found):
            out += [(t, f"{t} => {a}") for t, a in zip(lines, found, strict=True) if len(a) < 420]
    for path in library.files():
        w = library.parse_card(path.read_text(encoding="utf-8"))
        if not w.origin:
            out += [(t, f"{t} => {a}") for t, a in batch.lines_of(w, book).items()]
    return out


def reference() -> list[tuple[str, str]]:
    """Every part of the format, by what it says about itself."""
    out, section = [], ""
    for line in (ROOT / "docs/CARD_REFERENCE.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line[3:]
        elif line.startswith("| `") and " | " in line and section not in ("CardDef", "Keyword"):
            name, _, about = line.strip("| ").partition("` | ")
            # `FirstStrike(during: ..)` in words as well.
            said = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name.strip("`")) + " " + about
            out.append((re.sub(r"\[CR [^]]*\]", "", said), f"{section}: {line.strip('| ')}"))
    return out


# ---- What to do next ----


def lacking(book: Book) -> list[dict[str, Any]]:
    """Cards that nobody has made yet, or found to be impossible. The most played ones first."""
    known = set(_native.names_of_all()) | {w.name for w in all_written()}
    left = [c for c in book.texts.cards.values() if engine_name(c) not in known]
    return sorted(left, key=lambda c: (c.get("edhrec_rank") or 10**6, c["name"]))


def all_written() -> list[Written]:
    return [library.parse_card(p.read_text(encoding="utf-8")) for p in library.files()]


def git(*args: str, **env: str) -> str:
    done = subprocess.run(
        ["git", *args], cwd=ROOT, text=True, capture_output=True, env={**os.environ, **env}
    )
    if done.returncode:
        raise SystemExit(f"git {args[0]}: {done.stderr.strip()}")
    return done.stdout.strip()


def gh(*args: str) -> str:
    done = subprocess.run(["gh", *args], cwd=ROOT, text=True, capture_output=True)
    if done.returncode:
        raise SystemExit(f"gh {args[0]} {args[1]}: {done.stderr.strip()}")
    return done.stdout.strip()


def under_way() -> set[str]:
    """Files of cards in open pull requests, and in branches of this computer. Without GitHub it
    only gets likelier that two people write the same card, and then git says so."""
    out: set[str] = set()
    try:
        found = json.loads(gh("pr", "list", "--state", "open", "--limit", "200", "--json", "files"))
        out |= {f["path"] for pr in found for f in pr["files"]}
    except (SystemExit, OSError, ValueError):
        print("(GitHub can't be asked which cards others are writing)")
    for ref in git("for-each-ref", "--format=%(refname)", "refs/heads/cards").split():
        out |= set(git("ls-tree", "-r", "--name-only", ref, "--", CARDS).splitlines())
    return {Path(p).name for p in out if p.endswith(".card")}


#: As git writes it.
CARDS = library.CARDS.relative_to(ROOT).as_posix() if library.CARDS.is_relative_to(ROOT) else ""


def choose(
    count: int, book: Book, seed: int | None = None, taken: set[str] | None = None
) -> list[str]:
    """Cards that are alike, so that one example serves several: some of the most played ones, by
    chance so that two people get different ones, each with those most like it."""
    rng = random.Random(seed)
    taken = taken or set()
    left = [c for c in lacking(book) if library.path_of(engine_name(c)).name not in taken]
    lines = [(set(words(" ".join(batch.book_lines(c, book)[:-1]))), c) for c in left]
    seen = Counter(w for ws, _ in lines for w in ws)
    out: list[str] = []
    skeletons: set[str] = set()

    def take(card: dict[str, Any]) -> list[tuple[str, str]] | None:
        """Not what gets made anyway once one like it is written, nor what has no draft."""
        try:
            draft = book.draft(card)
        except Refused:
            return None
        open_ = [batch.skeleton(line) for line, _ in draft.holes]
        if not open_ or len(open_) > 3 or set(open_) <= skeletons or engine_name(card) in out:
            return None
        skeletons.update(open_)
        out.append(engine_name(card))
        return draft.holes

    while len(out) < min(count, len(left)):
        before = len(out)
        for _ in range(50):
            seed_card = left[min(int(rng.expovariate(1 / 700)), len(left) - 1)]
            if holes := take(seed_card):
                break
        else:
            break
        wanted = words(" ".join(line for line, _ in holes))

        def like(ws: set[str], wanted: set[str] = wanted) -> float:
            rare = sum(math.log(len(lines) / seen[w]) for w in ws & wanted)
            return rare / math.sqrt(len(ws) + 4)

        near = sorted(((like(ws), i) for i, (ws, _) in enumerate(lines)), reverse=True)
        for _, i in near[:40]:
            if len(out) - before >= 7 or len(out) >= count:
                break
            take(lines[i][1])
    return out


def shorter(text: str, most: int = 420) -> str:
    return text if len(text) <= most else text[: most - 3] + "..."


def brief(names: list[str], book: Book) -> list[str]:
    """Prints all that is needed to write them. Returns those that are to be written."""
    new, why = make(names, book.texts)
    if new:
        print(f"The parser makes {len(new)} of these by itself, when a deck with them is played.")
    rows, done, parts = Similar(format_rows()), Similar(examples(book)), Similar(reference())
    shown: set[str] = set()
    todo = []
    for name, reason in why.items():
        card = book.find(name)
        if card is None or not reason.startswith("not understood"):
            print(f"\n# {name}\n{reason}")
            continue
        print(f"\n# {engine_name(card)}")
        todo.append(engine_name(card))
        try:
            draft = book.draft(card)
        except Refused as e:
            print(f"No draft ({e}): write all of it, as `(name: ...)` on one line.")
            print(f"{card['type_line']}  {card.get('mana_cost', '')}\n{book.text(card)}")
            for own in like_frame(card):
                print(f"  ~ {shorter(own, 1200)}")
            continue
        show(draft, rows, done, parts, shown)
    return todo


def like_frame(card: dict[str, Any]) -> list[str]:
    """A finished card of the same unusual kind."""
    kinds = {"Saga", "Class", "Case", "Room", "Attraction", "Spacecraft", "Planet"}
    front = set(re.split(r"\W+", card["type_line"].split(" // ")[0])) & kinds
    wanted = [f'"{k}"' for k in front] or [
        {"flip": "Flipped", "leveler": "Level", "prototype": "Prototype", "mutate": "Mutate",
         "meld": "Meld", "battle": "Battle"}.get(card["layout"], card["layout"].capitalize())
    ]  # fmt: skip
    found = [r for r in definitions().values() if any(w in r for w in wanted)]
    return sorted(found, key=len)[1:3]


def show(draft: Draft, rows: Similar, done: Similar, parts: Similar, shown: set[str]) -> None:
    # What comes before the abilities is copied from the card, and needs no second look.
    print(re.sub(r'^\(name: "(?:[^"\\]|\\.)*", ', "(", draft.ron))
    for i, (line, _) in enumerate(draft.holes, 1):
        print(f"TODO{i}: {line}")
        for like in [*rows.to(line, 2), *done.to(line, 2)]:
            if like not in shown:
                shown.add(like)
                print(f"  ~ {shorter(like)}")
        for part in parts.to(line, 2):
            if part not in shown:
                shown.add(part)
                print(f"  + {shorter(part, 170)}")


NOTES = """\
Write %s with one part for each card, then run `uv run mtg-cards try`:
  # Card Name
  1: what TODO1 means, in the format of the drafts (several abilities: with commas between them)
  - a test                 (or instead of 1: and tests, `needs: ...` if the format can't say it: no approximations)
Every part of what you write has to matter to a test: each effect, number, and `only_if` gets left out or changed,
and a test must fail then. `untested: why` is for what no test can show,
and `despite: why` for a definition that is right although a word of the text seems to be missing. `~` stands for the card's name in lines.
Without `until:`, `Lasting` ends with the turn. Without the word "target", nothing is a target.
"""


def begin(names: list[str], book: Book) -> None:
    WORK.parent.mkdir(parents=True, exist_ok=True)
    if WORK.exists():
        before = WORK.replace(WORK.with_name("before.txt"))
        print(f"What was in the file of answers is now in {before.relative_to(ROOT)}.")
    print(NOTES % WORK.relative_to(ROOT))
    print(script.GUIDE)
    todo = brief(names, book)
    WORK.with_name("names.json").write_text(json.dumps(todo))


# ---- How the format says something ----


def find(text: str, rows: Similar, done: Similar, parts: Similar) -> None:
    print(f"\n# {text}")
    word = re.compile(rf"\b{re.escape(text)}", re.IGNORECASE)
    # A name that has it, then a description that has it, then those with some of its words.
    hits = [(not word.search(p.split("` |")[0]), p) for _, p in parts.all_shown() if word.search(p)]
    close = [p for _, p in sorted(hits, key=lambda h: h[0])[:8]]
    for part in dict.fromkeys([*close, *parts.to(text, 4)]):
        print(shorter(part, 600))
    for like in [*rows.to(text, 3), *done.to(text, 4)]:
        print(f"  ~ {shorter(like)}")
    named = [r for r in definitions().values() if re.search(rf"\b{re.escape(text)}\b", r)]
    for ron in sorted(named, key=len)[:1]:
        print(f"  = {shorter(ron, 700)}")


# ---- Trying, reading, and sending ----


def attempt(path: Path, book: Book) -> bool:
    text = path.read_text(encoding="utf-8")
    try:
        old = batch.outdated(text, book)
    except ValueError as e:
        sys.exit(str(e))
    if old:
        for p in old:
            p.unlink()
        sys.stdout.flush()
        os.execv(sys.executable, [sys.executable, "-m", "mtg_playtest.cards", *sys.argv[1:]])
    parts = Similar(reference())
    problems, good = batch.attempt(
        text, book, lambda why: [shorter(p, 260) for p in parts.to(why, 6)]
    )
    more = batch.spread([w for w in good if w.ron], lacking(book), book) if good else []
    batch.save(more)
    for name, what in problems.items():
        print(f"\n# {name}", *what[:12], sep="\n  ")
    print(
        f"\n{len(good)} good, {len(problems)} with problems" if problems else f"\n{len(good)} good"
    )
    if more:
        print(f"{len(more)} other cards have only the same lines, and are made too: "
              + shorter(", ".join(w.name for w in more), 300))  # fmt: skip
    asked = WORK.with_name("names.json")
    if path == WORK and asked.exists():
        there = {e.name for e in batch.entries(text)}
        if left := [n for n in json.loads(asked.read_text()) if n not in there]:
            print("Not written yet: " + ", ".join(left))
            return False
    return not problems


def new_files() -> list[Path]:
    """Cards that no commit has yet, or has otherwise."""
    out = git("status", "--porcelain", "--untracked-files=all", "-z", "--", CARDS)
    return [
        ROOT / x[3:] for x in out.split("\0") if x.endswith(".card") and (ROOT / x[3:]).exists()
    ]


def review(book: Book) -> None:
    for path in new_files():
        w = library.parse_card(path.read_text(encoding="utf-8"))
        card = book.find(w.name)
        if w.origin or card is None:
            continue
        print(f"\n# {w.name}  {card['type_line']}")
        if w.needs:
            print(f"{book.text(card)}\n  needs: {w.needs}")
            continue
        lines = batch.lines_of(w, book)
        if len(book.text(card).split("\n")) > len(lines):
            print(f"(all of it: {book.text(card)!r})")
        for line, fill in (lines or {book.text(card): w.ron}).items():
            print(f"{line}\n  => {fill}")


def submit(dry: bool) -> None:
    files = new_files()
    if not files:
        sys.exit("there are no new cards")
    if problems := batch.in_parts(batch.check_files, files):
        report(problems)
        sys.exit("nothing was sent")
    cards = [library.parse_card(p.read_text(encoding="utf-8")) for p in files]
    ours = [w for w in cards if w.ron and not w.origin]
    also = [w for w in cards if w.origin]
    needs = [w for w in cards if w.needs]
    made = len(ours) + len(also)
    title = f"Cards: {', '.join(w.name for w in (ours or cards)[:3])}"
    title += f" and {made - 3} more" if made > 3 else ""
    body = [
        f"{made} cards, each tested in the engine and in the playtester (`mtg-cards check`).",
        "",
    ]
    body += [
        f"- {w.name}"
        + (f" (untested: {w.untested})" if w.untested else "")
        + (f" (despite a missing word: {w.despite})" if w.despite else "")
        for w in ours
    ]
    if also:
        body += [
            "",
            "Made from the same lines: " + ", ".join(f"{w.name} (as {w.origin})" for w in also),
        ]
    if needs:
        body += ["", "Need more from the engine:", *(f"- {w.name}: {w.needs}" for w in needs)]
    body += ["", "🤖 Generated with [Claude Code](https://claude.com/claude-code)"]
    paths = [p.relative_to(ROOT).as_posix() for p in files]
    if dry:
        print(title, *body, "", *paths, sep="\n")
        return
    repo = json.loads(
        gh("repo", "view", "--json", "nameWithOwner,defaultBranchRef,viewerPermission")
    )
    into, main = repo["nameWithOwner"], repo["defaultBranchRef"]["name"]
    git("fetch", "--quiet", f"https://github.com/{into}.git", main)
    base = git("rev-parse", "FETCH_HEAD")
    branch = f"cards/{files[0].stem}-{len(files)}"
    commit = commit_of(paths, base, f"{title}\n\nCo-Authored-By: Claude <noreply@anthropic.com>")
    git("branch", "--force", branch, commit)
    me = gh("api", "user", "--jq", ".login")
    to = into
    if repo["viewerPermission"] not in ("ADMIN", "MAINTAIN", "WRITE"):
        to = gh("repo", "fork", into, "--clone=false") and f"{me}/{into.split('/')[1]}"
        to = f"{me}/{into.split('/')[1]}"
    git("-c", "credential.helper=!gh auth git-credential", "push", "--quiet",
        f"https://github.com/{to}.git", f"{commit}:refs/heads/{branch}")  # fmt: skip
    url = gh("pr", "create", "--repo", into, "--base", main, "--head",
             f"{me}:{branch}" if to != into else branch, "--title", title, "--body", "\n".join(body))  # fmt: skip
    # They are in the branch now. Here they would be in the way of the next `git pull`.
    for p, name in zip(files, paths, strict=True):
        if git("rev-parse", f"{commit}:{name}") == git("hash-object", str(p)):
            tracked = git("ls-files", "--", name)
            git("checkout", "--", name) if tracked else p.unlink()
    print(f"{url}\nThe cards are in the branch {branch} until it is merged.")


def commit_of(paths: Sequence[str], base: str, message: str) -> str:
    """A commit with only these files, without touching what is checked out or staged."""
    index = {"GIT_INDEX_FILE": str(ROOT / "target/cards/index")}
    git("read-tree", base, **index)
    git("add", "--", *paths, **index)
    tree = git("write-tree", **index)
    return git("commit-tree", tree, "-p", base, "-m", message)


def report(problems: dict[str, list[str]]) -> None:
    for name, what in problems.items():
        print(f"\n# {name}", *what, sep="\n  ")


def check(args: list[str]) -> None:
    how = batch.check_files
    if args == ["--all"]:
        paths, how = list(library.files()), batch.check_quickly
    elif args[:1] == ["--changed"] and len(args) == 2:
        names = git(
            "diff", "--name-only", "--diff-filter=d", "-z", f"{args[1]}...HEAD", "--", CARDS
        )
        paths = [ROOT / n for n in names.split("\0") if n.endswith(".card")]
    elif args:
        paths = [library.path_of(n) for n in args]
        if missing := [p.name for p in paths if not p.exists()]:
            sys.exit(f"not there: {', '.join(missing)}")
    else:
        paths = new_files()
    problems = batch.in_parts(how, paths)
    report(problems)
    print(f"{len(paths)} cards checked, {len(problems)} with problems")
    sys.exit(bool(problems))


def status(book: Book) -> None:
    every, left = len(book.texts.cards), len(lacking(book))
    found = all_written()
    needs = [w for w in found if w.needs]
    done = every - left - len(needs)
    print(f"{done} of {every} cards can be played ({done / every:.1%}); {left} are open")
    print(f"{len(found) - len(needs)} were written one by one, or made from such a card")
    print(
        f"{len(needs)} need more from the engine:",
        *(f"  {w.name}: {w.needs}" for w in needs),
        sep="\n",
    )


def main() -> None:
    command, *args = sys.argv[1:] or [""]
    if command == "coverage":
        return coverage()
    if command == "pool":
        return pool.main(args)
    if command == "soak":
        return soak.main(args)
    if command == "tokens":
        return token_table.main(args)
    if command == "check":
        return check(args)
    if command == "submit":
        return submit("--dry-run" in args)
    if command not in ("next", "brief", "find", "try", "review", "status", "import"):
        sys.exit(__doc__)
    texts = Texts()
    # Without it, a version from before doesn't say how much a card is played.
    ranked = any("edhrec_rank" in c for c in texts.cards.values())
    texts.update() if ranked or command != "next" else texts.update(max_age=0)
    book = Book(texts)
    match command, args:
        case "next", _:
            names = choose(int(args[0]) if args else 20, book, taken=under_way())
            begin(names, book)
        case "brief", [_, *_]:
            if len(args) == 1 and Path(args[0]).is_file():
                args = list(read(Path(args[0]).read_text(encoding="utf-8")).missing)
            begin(args, book)
        case "find", [_, *_]:
            rows, done = Similar(format_rows()), Similar(examples(book))
            parts = Similar(reference())
            for text in args:
                find(text, rows, done, parts)
        case "try", _:
            sys.exit(not attempt(Path(args[0]).resolve() if args else WORK, book))
        case "review", _:
            review(book)
        case "status", _:
            status(book)
        case "import", _:
            before = len(library.cards)
            why = add(texts.cards, texts)
            print(f"{len(library.cards) - before} cards added, {len(library.cards)} in the library")
            print(f"{len(why)} are not understood, or need more from the engine")
        case _:
            sys.exit(__doc__)


if __name__ == "__main__":
    main()
