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


def spent_on(t: Text, text: str) -> str:
    """What mana may be spent on: "cast a creature spell or activate an ability of an Elf"."""
    out = []
    for part in re.split(r" or (?=activate |cast )", text):
        if m := re.fullmatch(r"cast (?:an? )?(.*?)spells?( of the chosen (?:type|color))?", part):
            out.append(f"Cast({listing(t.spell_cast(f'a {m[1]}spell{m[2] or ""}'))})")
        elif m := re.fullmatch(
            r"activate (?:an ability|abilities) of (?:an? )?(.*?)sources?"
            r"( of the chosen (?:type|color))?",
            part,
        ):
            out.append(f"Activate({listing(source(t, m[1].strip(), m[2]))})")
        elif part in ("activate abilities", "activate an ability"):
            out.append("Activate([])")
        else:
            raise Refused(f"mana to {part!r}")
    return listing(out)


def source(t: Text, kind: str, chosen: str | None) -> list[str]:
    what = t.noun(kind, card=True) if kind else []
    if chosen:
        what.append(f'Chosen("{t.chosen(chosen.rpartition(" ")[2])}")')
    if not what:
        raise Refused("any source")
    return what


@rule(
    r"(add .+?)\. Spend this mana only to ((?:cast|activate) [^.\"]+?)"
    r"(, and that spell can't be countered)?"
)
def mana_only_for(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 106.6]"""
    made = t.clause(m[1])
    if len(made) != 1 or not re.match(r"AddMana(Of)?\(", made[0]) or "only:" in made[0]:
        raise Refused(m[0])
    one = made[0]
    if same := re.fullmatch(r"AddMana\(\[(.+)\]\)", one):
        colors = same[1].split(", ")
        if len(set(colors)) > 1:
            raise Refused(m[0])
        n = f", count: N({len(colors)})" if len(colors) > 1 else ""
        one = f"AddManaOf(choices: These([{colors[0]}]){n})"
    only = spent_on(t, m[2])
    extra = ""
    if m[3]:
        if not only.startswith("[Cast(") or "Activate" in only:
            raise Refused(m[0])
        extra = f", when_spent: ({COUNTERLESS})"
    return [f"{one[:-1]}, only: {only}{extra})"]


COUNTERLESS = (
    "at_once: true, on: Cast([]), body: (effects: "
    "[Rules(rules: [Cant(what: BeCountered([Among(Triggering)]))], until: Forever)])"
)
