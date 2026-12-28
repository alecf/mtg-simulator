"""Who puts a card onto the battlefield, if that isn't "you" [CR 110.2a].

"Each player puts a card from their hand onto the battlefield" looks like a card that you put there
under its owner's control. It only matters to cards that ask who did it, so it is added at the end.
"""

import re

from ..parse import OF_FACE, Parser, ends_at

VERB = (
    r"(?:(?:may|then|can|simultaneously|each) )*(?:puts?|returns?|cloaks?|search(?:es)?|reveals?|"
    r"chooses?|exiles?|looks?|do(?:es)?|draws?|sacrifices?|shuffles?|gains?|turns?)\b"
)
OTHER = r"(?:players?|opponents?|owners?|controllers?|they|who (?:does|do|did|didn't))"
SUBJECT = re.compile(rf"\b(?:({OTHER})(?: (?:who|whose|of) [^,.]*?)?|you) {VERB}")
PUT = re.compile(
    r"\b(?<!no one )(?:puts?|returns?|does the same)\b[^.]*?\b(?:on)?to the battlefield|\bcloaks\b",
    re.I,
)
#: Whoever is in a condition doesn't do it.
CONDITION = re.compile(r"\b(?:When|Whenever|At|If|For each)\b[^,]*, ", re.I)
MOVE = re.compile(r"\bMove\(")


def by_others(text: str) -> list[bool]:
    """For each time that something is put onto the battlefield, whether another player does it."""
    out = []
    for sentence in re.split(r"(?<=[.])\s+|\n", re.sub(r"\([^)]*\)", "", text)):
        said = CONDITION.sub("", sentence)
        for m in PUT.finditer(said):
            who = list(SUBJECT.finditer(said, 0, m.end()))
            out.append(bool(who and who[-1][1]))
    return out


def moves(text: str) -> list[tuple[int, int]]:
    """Where the instructions are that put something onto the battlefield."""
    found = [(m.start(), ends_at(text, m.end() - 1)) for m in MOVE.finditer(text)]
    return [(a, b) for a, b in found if re.search(r"\bto: Battlefield\b", text[a:b])]


def putter(move: str, text: str) -> str | None:
    """Who does it, if it isn't you: whoever has it then, unless something else is said."""
    under = re.search(r"\bunder: (Owner\b|Player\()", move)
    if not under:
        # Under your control nonetheless.
        return "Target(0)" if text.startswith("Target opponent puts ") else None
    if under[1] == "Owner":
        return 'Owner(Slot("it"))'
    return move[under.end() : ends_at(move, under.end() - 1)]


def put_by(p: Parser, abilities: list[str]) -> list[str]:
    says = by_others(p.about)
    found = [moves(a) for a in abilities]
    count = sum(map(len, found))
    if not any(says) or len(says) != count and not all(says):
        return abilities
    others = iter(says if len(says) == count else [True] * count)
    out = []
    for ability, there in zip(abilities, found, strict=True):
        parts, at = [], 0
        for start, end in there:
            who = putter(ability[start:end], p.about) if next(others) else None
            parts += [ability[at:end], f", put_by: {who}" if who else ""]
            at = end
        out.append("".join(parts) + ability[at:])
    return out


OF_FACE.append(put_by)
