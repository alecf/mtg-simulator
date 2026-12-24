#!/usr/bin/env python3
"""The rules ledger: one committed entry per CR rule and subrule.

    ledger.py fetch            download the pinned CR and verify its hash
    ledger.py sync             refresh hashes and the generated code/test links
    ledger.py check            fail if the ledger is stale, incomplete or dishonest
    ledger.py report [-v]      counts by status, overall and per section
    ledger.py show ID...       print rule text and its ledger entry
    ledger.py list STATUS [PREFIX]   list rules having a status
    ledger.py set              read "ID STATUS [note]" lines from stdin, or
                               "ID#N [note]": why that example has no test

Tags. A bracketed tag such as `[CR 704.5a, 601.2f#1]` links a place to rules;
`#1` names the rule's first example. In the comment block directly above a test
function it links the test; anywhere else in crates/*/src it links the code.
`code` and `tests` in the ledger are generated from tags. Only `status` and
`note` are written by people.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import tomllib
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cr_parse  # noqa: E402

REPO = cr_parse.ROOT.parent
LEDGER = cr_parse.ROOT / "ledger"
STATUSES = ("todo", "implemented", "definitional", "not_applicable", "deferred")
NEEDS_NOTE = ("definitional", "not_applicable", "deferred")
# A note shared by more rules than this means they were classified in bulk.
MAX_SHARED_NOTE = 3
MIN_NOTE = 15

RE_TAG = re.compile(r"\[CR ([^\]]+)\]")
RE_REF = re.compile(r"(\d{3}\.\d+[a-z]{0,2})(?:#(\d+))?")
RE_RUST_FN = re.compile(r"^\s*(?:pub(?:\([^)]*\))? )?(?:const )?fn (\w+)")
RE_PY_TEST = re.compile(r"^\s*def (test_\w+)")


class Links:
    def __init__(self) -> None:
        self.code: dict[str, set[str]] = defaultdict(set)
        self.tests: dict[str, set[str]] = defaultdict(set)
        self.problems: list[str] = []


def _refs(comment: str, where: str, links: Links) -> list[str]:
    out = []
    for tag in RE_TAG.findall(comment):
        for part in tag.split(","):
            m = RE_REF.fullmatch(part.strip())
            if not m:
                links.problems.append(f"{where}: malformed CR tag {part.strip()!r}")
                continue
            out.append(part.strip())
    return out


def _scan_rust(path: Path, links: Links) -> None:
    rel = path.relative_to(REPO).as_posix()
    in_tests_dir = "/tests/" in rel
    pending: list[str] = []  # refs from the current comment/attribute block
    is_test = ignored = False
    fn = ""
    for n, line in enumerate(path.read_text().splitlines(), 1):
        s = line.strip()
        where = f"{rel}:{n}"
        if s.startswith("//"):
            pending += _refs(s, where, links)
            continue
        if s.startswith("#["):
            is_test |= s.startswith("#[test]")
            ignored |= s.startswith("#[ignore")
            continue
        if m := RE_RUST_FN.match(line):
            fn = m[1]
            if is_test:
                if ignored:
                    links.problems.append(f"{where}: ignored test {fn}")
                for r in pending:
                    links.tests[r].add(f"{rel}::{fn}")
                pending, is_test, ignored = [], False, False
                continue
        # Trailing comments, and comment blocks above ordinary code.
        pending += _refs(line, where, links)
        if pending and not in_tests_dir:
            for r in pending:
                links.code[r.split("#")[0]].add(f"{rel}::{fn}" if fn else rel)
        if s:
            pending, is_test, ignored = [], False, False


def _scan_python(path: Path, links: Links) -> None:
    rel = path.relative_to(REPO).as_posix()
    pending: list[str] = []
    for n, line in enumerate(path.read_text().splitlines(), 1):
        s = line.strip()
        if s.startswith("#"):
            pending += _refs(s, f"{rel}:{n}", links)
        elif m := RE_PY_TEST.match(line):
            for r in pending:
                links.tests[r].add(f"{rel}::{m[1]}")
            pending = []
        elif s and not s.startswith("@"):
            pending = []


def scan() -> Links:
    links = Links()
    for path in sorted((REPO / "crates").glob("*/**/*.rs")):
        if "target" not in path.parts:
            _scan_rust(path, links)
    for path in sorted((REPO / "crates" / "engine" / "src").glob("*.ron")):
        _scan_rust(path, links)
    for path in sorted((REPO / "python" / "tests").glob("**/*.py")):
        _scan_python(path, links)
    return links


def read_ledger() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for path in sorted(LEDGER.glob("*.toml")):
        for rule_id, entry in tomllib.loads(path.read_text()).items():
            if rule_id in out:
                raise SystemExit(f"{rule_id} appears twice in the ledger")
            out[rule_id] = entry
    return out


def build(doc: cr_parse.Document, old: dict[str, dict], links: Links) -> dict[str, dict]:
    new = {}
    for r in doc.rules:
        prev = old.get(r.id, {})
        new[r.id] = {
            "hash": r.hash,
            "status": prev.get("status", "todo"),
            "note": prev.get("note", ""),
            "code": sorted(links.code.get(r.id, ())),
            "tests": sorted(links.tests.get(r.id, ())),
            "examples": [
                {"hash": h, "tests": sorted(links.tests.get(f"{r.id}#{i}", ()))} | why(prev, h)
                for i, h in enumerate(r.example_hashes, 1)
            ],
        }
    return new


def why(entry: dict, example: str) -> dict[str, str]:
    """The reason recorded for an example without a test, if there is one."""
    notes = (x.get("note") for x in entry.get("examples", []) if x["hash"] == example)
    return next(({"note": n} for n in notes if n), {})


def render(section: str, title: str, entries: dict[str, dict]) -> str:
    q = lambda s: json.dumps(s, ensure_ascii=False)  # noqa: E731
    out = [f"# {section}. {title}"]
    for rule_id, e in entries.items():
        out += ["", f'["{rule_id}"]', f"hash = {q(e['hash'])}", f"status = {q(e['status'])}"]
        if e["note"]:
            out.append(f"note = {q(e['note'])}")
        for key in ("code", "tests"):
            if e[key]:
                out += [f"{key} = [", *(f"  {q(x)}," for x in e[key]), "]"]
        if e["examples"]:
            out.append("examples = [")
            for x in e["examples"]:
                tests = ", ".join(q(t) for t in x["tests"])
                note = f", note = {q(x['note'])}" if x.get("note") else ""
                out.append(f"  {{ hash = {q(x['hash'])}, tests = [{tests}]{note} }},")
            out.append("]")
    return "\n".join(out) + "\n"


def write_ledger(doc: cr_parse.Document, entries: dict[str, dict]) -> None:
    LEDGER.mkdir(exist_ok=True)
    by_section: dict[str, dict] = defaultdict(dict)
    for rule_id, e in entries.items():
        by_section[rule_id[:3]][rule_id] = e
    for section, title in doc.sections.items():
        path = LEDGER / f"{section}.toml"
        text = render(section, title, by_section[section])
        if not path.exists() or path.read_text() != text:
            path.write_text(text)


def problems_in(doc: cr_parse.Document, old: dict[str, dict], links: Links) -> list[str]:
    out = list(links.problems)
    ids = {r.id for r in doc.rules}
    examples = {f"{r.id}#{i}" for r in doc.rules for i in range(1, len(r.examples) + 1)}
    out += [f"missing from ledger: {i}" for i in sorted(ids - old.keys())]
    out += [f"not a CR rule: {i}" for i in sorted(old.keys() - ids)]
    for ref in sorted({*links.code, *links.tests}):
        if ref not in ids and ref not in examples:
            out.append(f"tag refers to unknown rule {ref}")

    fresh = build(doc, old, links)
    notes: dict[str, list[str]] = defaultdict(list)
    for rule_id in sorted(ids & old.keys(), key=cr_parse.sort_key):
        e, f = old[rule_id], fresh[rule_id]
        status, note = e.get("status"), e.get("note", "")
        if e.get("hash") != f["hash"]:
            out.append(f"{rule_id}: text hash changed; re-read the rule")
        for key in ("code", "tests", "examples"):
            if e.get(key, []) != f[key]:
                out.append(f"{rule_id}: {key} links are stale; run ledger.py sync")
        if status not in STATUSES:
            out.append(f"{rule_id}: bad status {status!r}")
        if status == "implemented":
            tested = f["tests"] or any(x["tests"] for x in f["examples"])
            if not tested:
                out.append(f"{rule_id}: implemented without a test")
            if not f["code"]:
                out.append(f"{rule_id}: implemented without a code tag")
        for i, x in enumerate(f["examples"], 1):
            if x["tests"] and x.get("note"):
                out.append(f"{rule_id}#{i}: has a test and a reason for having none")
        if status in NEEDS_NOTE:
            if len(note) < MIN_NOTE:
                out.append(f"{rule_id}: {status} needs a specific note")
            notes[note].append(rule_id)
    for note, users in notes.items():
        if len(users) > MAX_SHARED_NOTE:
            out.append(f"note shared by {len(users)} rules ({users[0]}...): {note!r}")
    return out


def summary(doc: cr_parse.Document, entries: dict[str, dict], verbose: bool) -> str:
    total = Counter(e["status"] for e in entries.values())
    ex = [x for e in entries.values() for x in e.get("examples", [])]
    lines = [
        "ledger: " + "  ".join(f"{s} {total[s]}" for s in STATUSES) + f"  (of {len(entries)})",
        f"examples with a test: {sum(bool(x['tests']) for x in ex)} of {len(ex)}",
    ]
    groups: dict[str, Counter] = defaultdict(Counter)
    for rule_id, e in entries.items():
        groups[rule_id[:3] if verbose else rule_id[0] + "xx"][e["status"]] += 1
    lines.append(f"{'section':<44}" + "".join(f"{s[:8]:>10}" for s in STATUSES))
    for g, c in sorted(groups.items()):
        name = f"{g} {doc.sections.get(g, '')}"[:43]
        lines.append(f"{name:<44}" + "".join(f"{c[s] or '.':>10}" for s in STATUSES))
    return "\n".join(lines)


def fetch() -> None:
    pin = tomllib.loads((cr_parse.ROOT / "PINNED.toml").read_text())
    if not cr_parse.SOURCE.exists():
        req = urllib.request.Request(pin["url"], headers={"User-Agent": "Mozilla/5.0"})
        cr_parse.SOURCE.parent.mkdir(exist_ok=True)
        with urllib.request.urlopen(req) as r:
            cr_parse.SOURCE.write_bytes(r.read())
    got = hashlib.sha256(cr_parse.SOURCE.read_bytes()).hexdigest()
    if got != pin["sha256"]:
        raise SystemExit(f"rules/source/cr.txt is not the pinned CR (sha256 {got})")


def main(argv: list[str]) -> int:
    cmd, args = (argv[0] if argv else "help"), argv[1:]
    if cmd not in ("fetch", "sync", "check", "report", "show", "list", "set") or "--help" in args:
        print(__doc__)
        return 2
    fetch()
    if cmd == "fetch":
        return 0
    doc, raw = cr_parse.load()
    old = read_ledger()

    if cmd == "sync":
        if bad := cr_parse.validate(doc, raw):
            print("\n".join(bad))
            return 1
        write_ledger(doc, build(doc, old, scan()))
    elif cmd == "check":
        bad = cr_parse.validate(doc, raw) + problems_in(doc, old, scan())
        print("\n".join(bad[:60]))
        if len(bad) > 60:
            print(f"... and {len(bad) - 60} more")
        return bool(bad)
    elif cmd == "report":
        print(summary(doc, old, "-v" in args))
    elif cmd == "show":
        for r in doc.rules:
            if any(r.id == a or (a[:3] == r.id[:3] and re.match(re.escape(a) + r"([a-z]|$)", r.id))
                   for a in args):
                e = old.get(r.id, {})
                print(f"{r.id} [{e.get('status')}] {r.text}")
                for i, x in enumerate(r.examples, 1):
                    print(f"  #{i} {x}")
                    if note := e.get("examples", [{}] * i)[i - 1].get("note"):
                        print(f"     no test: {note}")
                if e.get("note"):
                    print(f"  note: {e['note']}")
                if e.get("tests"):
                    print(f"  tests: {', '.join(e['tests'])}")
    elif cmd == "list":
        prefix = args[1] if len(args) > 1 else ""
        for rule_id, e in old.items():
            if e["status"] == args[0] and rule_id.startswith(prefix):
                print(rule_id, e.get("note", ""))
    elif cmd == "set":
        for line in sys.stdin:
            if not line.strip() or line.startswith("#"):
                continue
            if "#" in line.split()[0]:
                name, *note = line.strip().split(None, 1)
                rule_id, n = name.split("#")
                old[rule_id]["examples"][int(n) - 1]["note"] = note[0] if note else ""
                continue
            rule_id, status, *note = line.strip().split(None, 2)
            if rule_id not in old or status not in STATUSES:
                raise SystemExit(f"bad line: {line.strip()}")
            old[rule_id]["status"] = status
            old[rule_id]["note"] = note[0] if note else ""
        write_ledger(doc, build(doc, old, scan()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
