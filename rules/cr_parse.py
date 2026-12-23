"""Parse the Comprehensive Rules TXT into one entry per rule and subrule.

The parser is strict: every non-blank line of the rules body must be accounted
for, and anything unexpected raises. Known typographical irregularities in the
pinned text are handled by the grammar, not by a list of exceptions, except for
UNNUMBERED_OK which lists rules that legitimately own continuation paragraphs.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "source" / "cr.txt"

# 119.1d is printed "119.1d." and 704.5 runs past "z" into "aa", so both a
# trailing period and two-letter suffixes are accepted.
RE_CHAPTER = re.compile(r"^(\d)\. (.+)$")
RE_SECTION = re.compile(r"^(\d{3})\. (.+)$")
RE_RULE = re.compile(r"^(\d{3}\.\d+)([a-z]{0,2})\.? (.+)$")
LETTERS = "abcdefghijkmnpqrstuvwxyz"  # the CR skips "l" and "o"


class ParseError(Exception):
    pass


@dataclass
class Rule:
    id: str
    text: str
    examples: list[str] = field(default_factory=list)

    @property
    def section(self) -> str:
        return self.id[:3]

    @property
    def hash(self) -> str:
        return digest(self.text)

    @property
    def example_hashes(self) -> list[str]:
        return [digest(e) for e in self.examples]


@dataclass
class Document:
    effective: str
    sections: dict[str, str]
    rules: list[Rule]
    glossary: dict[str, str]


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def suffix_index(suffix: str) -> int:
    """a=0 ... z=23, aa=24, bb=25 or ab=25 (the CR has only used 'aa' so far)."""
    if len(suffix) == 1:
        return LETTERS.index(suffix)
    if suffix[0] == suffix[1]:
        return len(LETTERS) + LETTERS.index(suffix[0])
    raise ParseError(f"unknown suffix form {suffix!r}")


def sort_key(rule_id: str) -> tuple[int, int, int]:
    m = re.fullmatch(r"(\d{3})\.(\d+)([a-z]{0,2})", rule_id)
    if not m:
        raise ParseError(f"bad rule id {rule_id!r}")
    return int(m[1]), int(m[2]), suffix_index(m[3]) + 1 if m[3] else 0


def parse(raw: str) -> Document:
    lines = [line.rstrip() for line in raw.replace("\r\n", "\n").split("\n")]
    m = re.search(r"effective as of (.+?)\.", raw)
    if not m:
        raise ParseError("no effective date")
    # Headings appear once in the table of contents and once in the body.
    start = _nth(lines, "1. Game Concepts", 2)
    gloss = _nth(lines, "Glossary", 2)
    credits_ = _nth(lines, "Credits", 2)

    toc = {}
    for line in lines[:start]:
        if s := RE_SECTION.match(line):
            toc[s[1]] = s[2]

    sections: dict[str, str] = {}
    rules: list[Rule] = []
    for n, line in enumerate(lines[start:gloss], start + 1):
        if not line.strip():
            continue
        if line.startswith("Example:"):
            rules[-1].examples.append(line)
        elif r := RE_RULE.match(line):
            rules.append(Rule(r[1] + r[2], r[3]))
        elif s := RE_SECTION.match(line):
            sections[s[1]] = s[2]
        elif RE_CHAPTER.match(line):
            continue
        elif line.startswith("  "):  # indented continuation paragraph
            rules[-1].text += "\n" + line.strip()
        else:
            raise ParseError(f"line {n}: unrecognised: {line[:80]!r}")

    if sections != toc:
        raise ParseError(f"sections differ from contents: {set(sections) ^ set(toc)}")
    return Document(m[1], sections, rules, _glossary(lines[gloss + 1 : credits_]))


def validate(doc: Document, raw: str) -> list[str]:
    """Cross-check the parse independently of how it was produced."""
    problems: list[str] = []
    ids = [r.id for r in doc.rules]
    seen: set[str] = set()
    for i in ids:
        if i in seen:
            problems.append(f"duplicate id {i}")
        seen.add(i)

    # Nothing lost: a deliberately sloppier scan of the raw body must agree.
    body = raw[raw.index("\n100. General", raw.index("\nCredits")) :]
    body = body[: body.index("\nGlossary")]
    loose = set(re.findall(r"^\s*(\d{3}\.\d+[a-z]*)", body, re.M))
    problems += [f"lost or invented id {i}" for i in sorted(loose ^ seen)]
    # A rule glued to the end of another line would otherwise vanish silently.
    for m in re.finditer(r"[.)”] (\d{3}\.\d+[a-z]{0,2})\.? [A-Z]", body):
        problems.append(f"rule {m[1]} is embedded in another line")
    if body.count("Example:") != sum(len(r.examples) for r in doc.rules):
        problems.append("example count mismatch")

    if ids != sorted(ids, key=sort_key):
        problems.append("ids are not in order")
    # Numbering is contiguous; the only letter gaps are the documented l and o.
    prev = (0, 0, 0)
    for i in ids:
        s, n, k = sort_key(i)
        if s != prev[0]:
            ok = n == 1 and k == 0
        elif k == 0:
            ok = n == prev[1] + 1
        else:
            ok = n == prev[1] and k == prev[2] + 1
        if not ok:
            problems.append(f"unexplained numbering gap before {i}")
        prev = (s, n, k)

    # Every cross-reference must land on something that exists.
    for r in doc.rules:
        for ref in re.findall(r"\brules? (\d{3}(?:\.\d+[a-z]{0,2})?)", r.text):
            if ref not in seen and ref not in doc.sections:
                problems.append(f"{r.id} refers to missing rule {ref}")
    return problems


def load() -> tuple[Document, str]:
    raw = SOURCE.read_text(encoding="utf-8-sig")
    return parse(raw), raw


def _nth(lines: list[str], value: str, n: int) -> int:
    for i, line in enumerate(lines):
        if line == value:
            n -= 1
            if n == 0:
                return i
    raise ParseError(f"heading {value!r} not found")


def _glossary(lines: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    block: list[str] = []
    for line in [*lines, ""]:
        if line.strip():
            block.append(line.strip())
        elif block:
            out[block[0]] = "\n".join(block[1:])
            block = []
    return out
