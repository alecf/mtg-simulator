"""What several things are like together: "with different names", "with total mana value 6 or less",
"from a single graveyard", "that share a creature type"."""

from __future__ import annotations

import re

from mtg_cards.parse import NUM, Refused, Text, last_rule

STATS = {"mana value": "ManaValue", "power": "Power", "toughness": "Toughness"}

#: What is said, how it is written, and what is left of the sentence without it.
SAID: list[tuple[str, str, str]] = [
    (r" from a single graveyard", "SamePlayer", " from a graveyard"),
    (r" (?:with|that (?:each )?have) different names", "DifferentNames", ""),
    (r" with (?:the same name|a single name)", "SameName", ""),
    (r" (?:controlled by different players|with different controllers)", "DifferentPlayers", ""),
    (r" controlled by the same player", "SamePlayer", ""),
    (r" controlled by the same opponent", "SamePlayer", " your opponents control"),
    (r" that share a creature type", "ShareCreatureType", ""),
    (r" that share a land type", "ShareLandType", ""),
    (r" that share a card type", "ShareCardType", ""),
    (r" that share a color", "ShareColor", ""),
    (r" (?:with|that (?:each )?have) different mana values?", "Different(ManaValue)", ""),
    (r" (?:with|that (?:each )?have) different powers?", "Different(Power)", ""),
    (r" that each have a different (?=mana value \w+ or less)", "Different(ManaValue)", " with "),
]
TOTAL = (
    rf" with total (mana value|power|toughness) (?:({NUM}|\d+) or less"
    r"|less than or equal to ([^.]+?)(?= (?:from|onto|to)\b|$))"
)
ANY = "|".join([TOTAL, *(p for p, _, _ in SAID)])


def several(found: str) -> bool:
    """Whether more than one can be taken: about one alone, nothing of this can be said."""
    most = re.search(r"\bmax: (?:N\((\d+)\))?", found)
    return most is not None and most[1] != "1"


def limited(t: Text, text: str) -> list[str]:
    """The sentence without that, and then what is chosen in it with that. [CR 601.2c]"""
    m = re.search(ANY, text)
    if not m or re.search(ANY, text[m.end() :]):
        raise Refused(text)
    rest = text[m.start() :]
    if total := re.match(TOTAL, rest):
        how, left = (
            f"Total({STATS[total[1]]}, Le, {t.amount(total[2]) if total[2] else t.value(total[3])})",
            "",
        )
    else:
        how, left = next((h, le) for p, h, le in SAID if re.match(p, rest))
    known = len(t.targets)
    out = t.effects(text[: m.start()] + left + text[m.end() :] + ".")
    new = range(known, len(t.targets))
    if len(new) > 1:
        raise Refused(f"which of the targets: {m[0]!r}")
    chosen = [(i, c) for i, e in enumerate(out) for c in re.finditer(r"\b(?:Choose|Search)\(", e)]
    if len(new) + len(chosen) != 1:
        raise Refused(f"which of them are to be so: {m[0]!r}")
    if new:
        # Of "exile A and B with different names", only B may have been given here.
        sentence = next((x for x in re.split(r"[.\n]", t.cards.about) if m[0] in x), "")
        if known and re.search(r"\btarget\b.*\btarget\b", sentence[: sentence.find(m[0])]):
            raise Refused(f"which of the targets: {m[0]!r}")
        target = t.targets[known]
        if not several(target) or "together" in target:
            raise Refused(m[0])
        t.targets[known] = f"{target[:-1]}, together: [{how}])"
        return out
    [(i, at)] = chosen
    before, after = out[i][: at.end()], out[i][at.end() :]
    if not several(after) or "together" in after:
        raise Refused(m[0])
    return [*out[:i], f"{before}together: [{how}], {after}", *out[i + 1 :]]


@last_rule(rf"[^.\"]*?(?:{ANY})[^.\"]*")
def in_one_sentence(t: Text, m: re.Match[str]) -> list[str]:
    return limited(t, m[0])


@last_rule(rf"[^\"]*?(?:{ANY})[^\"]*\. [^\"]+")
def in_several(t: Text, m: re.Match[str]) -> list[str]:
    """Where the next sentences say what happens with them."""
    return limited(t, m[0])
