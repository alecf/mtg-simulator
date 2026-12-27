"""What is chosen as something enters, or as a spell or ability resolves: types and colors."""

import re

from mtg_cards.parse import COLORS, Parser, Refused, Text, line_rule, listing, rule

KINDS = {
    "color": "Any(Color)",
    "creature type": "Any(CreatureType)",
    "land type": "Any(LandType)",
    "basic land type": "Any(BasicLandType)",
}
KIND = "|".join(KINDS)


def among(kind: str, but: str | None) -> str:
    """What there is to choose from: "a color other than blue"."""
    if not but:
        return KINDS[kind]
    if kind != "color" or but not in COLORS:
        raise Refused(f"{kind} other than {but}")
    return f"These({listing(f'Color({c})' for w, c in COLORS.items() if w != but)})"


@line_rule(
    rf"(~ enters tapped\. )?As (?:~|it) enters, choose an? ({KIND})(?: other than (\w+))?\."
    r"( Then you may pay 2 life\. If you don't, it enters tapped\.)?"
)
def word_entering(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 614.12a]"""
    slot = m[2].rpartition(" ")[2]
    first = [f'ChooseWord(from: {among(m[2], m[3])}, slot: "{slot}")', f'Link("{slot}")']
    if m[4]:
        first.append("MayPay(cost: [Life(N(2))], or_else: [Change([Tapped])])")
    return [
        *(["Replace(would: Enter(), does: [Tapped])"] if m[1] else []),
        f"Replace(would: Enter(), does: [First({listing(first)})])",
    ]


@rule(rf"(?:(you|that player|target player|target opponent) )?chooses? an? ({KIND})")
def word_chosen(t: Text, m: re.Match[str]) -> list[str]:
    """What is said of it after this is in `Text.chosen`."""
    slot = m[2].rpartition(" ")[2]
    who = t.player(m[1] or "you")
    if any(c.endswith(slot) for c in t.chose):
        raise Refused(f"another {m[2]}")
    t.chose.append(m[2])
    by = "" if who == "You" else f"who: {who}, "
    return [f'ChooseWord({by}from: {KINDS[m[2]]}, slot: "{slot}")']


@rule(r"add an amount of mana of that color equal to (.+)")
def amount_of_chosen(t: Text, m: re.Match[str]) -> list[str]:
    t.chosen("color", that=True)
    if m[1] == "your devotion to that color":
        return ['AddManaOf(choices: Chosen("color"), count: Devotion(chosen: "color"))']
    return [f'AddManaOf(choices: Chosen("color"), count: {t.value(m[1])})']
