"""Cards that one ability of a card has exiled, and that another one speaks of. [CR 607.2a]"""

from __future__ import annotations

import re

from ..parse import OF_FACE, Parser, Refused, Text, listing, more
from .library import Cards, kind_of, seen

LINKED = 'Those(Linked("exiled"), [In(Exile)])'
WITH = r"exiled with (?:~|it)"


def with_this(kind: list[str]) -> str:
    return f'Those(Linked("exiled"), {listing(["In(Exile)", *kind])})'


def linked_cards(t: Text, p: str) -> Cards | None:
    """ "The exiled card", if nothing in this ability was exiled, and "cards exiled with this"."""
    if m := re.fullmatch(r"the exiled card(s)?", p):
        if "exiled" in t.paid_for:
            return None  # The one that this ability was paid with.
        if (s := seen(t)).pile and s.pile and s.pile.how == "exiled":
            return None
        return Cards(LINKED, bool(m[1]), "Exile", "", "linked")
    if m := re.fullmatch(rf"(?:(all|the|each) )?(?:other )?(.*?cards?)( you own)? {WITH}", p):
        if "other" in p or (m[1] is None and not m[2].endswith("cards")):
            return None
        kind = kind_of(t, m[2]) + (["OwnedBy(You)"] if m[3] else [])
        return Cards(with_this(kind), m[2].endswith("cards"), "Exile", "", "linked")
    return None


@more("thing", rf"the exiled cards?|(?:(?:all|the|each) )?[^.]*?cards?(?: you own)? {WITH}")
def linked_thing(t: Text, m: re.Match[str]) -> str:
    cards = linked_cards(t, m[0])
    if not cards:
        raise Refused(f"object {m[0]!r}")
    return cards.ref


@more("filters", rf"(.+? cards?|cards?)( you own)? {WITH}")
def exiled_with(t: Text, m: re.Match[str]) -> list[str]:
    own = ["OwnedBy(You)"] if m[2] else []
    return [*kind_of(t, m[1]), "In(Exile)", 'Among(Linked("exiled"))', *own]


@more("condition", rf"(?:there (?:is|are) (?:a )?cards?|an? (.*?)card is) {WITH}")
def something_exiled(t: Text, m: re.Match[str]) -> str:
    f = kind_of(t, f"{m[1]}card") if m[1] else []
    return f"Is({with_this(f)}, [])"


@more("static", rf"You may look at (?:the )?cards {WITH}\.")
def look_at_linked(p: Parser, m: re.Match[str]) -> list[str]:
    return ['Shows(what: Linked("exiled"), to: You)']


@more(
    "static",
    rf"(You may look at (?:the )?cards {WITH}, and you may|(?:(During your turn|As long as [^,.]+), )?[Yy]ou may) "
    rf"(play lands and cast spells|cast spells|cast [^.]+? spells|play lands|play cards|play) (?:from among )?"
    rf"(?:those cards|cards( you own)? {WITH}|the exiled cards?)( as long as [^.,]+)?"
    r"(,? and you may spend mana as though it were mana of any (?:color|type) to cast (?:those spells|them|that spell))?\.",
)
def play_linked(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p, it="This")
    said = m[3]
    if said == "play lands":
        f = ["Type(Land)"]
    elif said.startswith("play"):
        f = []
    elif said == "cast spells":
        f = ["Not(Type(Land))"]
    else:
        f = [*kind_of(t, said[5:].removesuffix(" spells") + " card"), "Not(Type(Land))"]
    if m[4]:
        f.append("OwnedBy(You)")
    if m[2] and m[5]:
        raise Refused(m[0])
    word = m[2] or (m[5] or "").strip()
    only = ""
    if word:
        cond = (
            "TurnOf(You)"
            if word.startswith("During")
            else t.condition(re.sub(r"^[Aa]s long as ", "", word))
        )
        only = f", only_if: {cond}"
    what = f'Those(Linked("exiled"), {listing(f)})' if f else 'Linked("exiled")'
    out = [f"MayPlay(what: {what}{only})"]
    if m[1].startswith("You may look"):
        out.insert(0, 'Shows(what: Linked("exiled"), to: You)')
    if m[6]:
        colors = ", colors_only: true" if "color" in m[6] else ""
        out.append(
            f'AnyMana(of: Some(Spells(cast_by: Some(You), what: [Among(Now(Linked("exiled")))])){colors})'
        )
    return out


@more("static", rf"~ has all activated abilities of (?:all (.*?cards) {WITH}|the exiled card)\.")
def abilities_of_exiled(p: Parser, m: re.Match[str]) -> list[str]:
    f = kind_of(Text(p), m[1]) if m[1] else []
    return [f"Static(what: [This], does: [GainActivated({with_this(f)})])"]


# ---- What makes the link ----


def closing(text: str, at: int) -> int:
    """Where the parenthesis that opens at `at` is closed."""
    depth, quoted = 0, False
    for i in range(at, len(text)):
        c = text[i]
        if c == '"' and text[i - 1] != "\\":
            quoted = not quoted
        elif not quoted:
            depth += (c in "([") - (c in ")]")
            if not depth:
                return i
    raise Refused("parentheses")


#: The cards exiled with it are put there again, to turn them face up.
AGAIN = 'Move(what: Those(Linked("exiled"), [In(Exile)]), to: Exile'


def link(parser: Parser, abilities: list[str]) -> list[str]:
    whole = "\n".join(abilities)
    if 'Linked("exiled")' not in whole or 'Link("exiled")' in whole or "Hideaway" in whole:
        return abilities
    # What was exiled before is only turned face up by that.
    first = [a.replace(AGAIN, "") for a in abilities]
    ways = [a for a in first if re.search(r"ExileUntil|(?:to|zone): Exile\b", a)]
    if len(ways) > 1 and re.search(r"the exiled card\b", parser.about):
        raise Refused("which one is the exiled card")
    if "ExileUntil(" not in whole:
        return abilities  # `link_up` does the others.
    if re.search(r"ExileUntilLeaves|zone: Exile|Exile\((?!what: \[This\]\))", whole):
        raise Refused("which of them are the exiled cards")
    out, n = [], 0
    for text in abilities:
        at = 0
        while m := re.compile(r"(Move|ExileUntil)\(").search(text, at):
            end = closing(text, m.end() - 1)
            effect = text[m.start() : end + 1]
            at = m.end()
            if effect.startswith(AGAIN):
                continue
            if m[1] == "ExileUntil":
                slot = re.search(r'all: "([^"]+)"', effect)
            else:
                if not re.search(r"^Move\(what: .*, to: Exile", effect) or "Move(" in effect[5:]:
                    continue
                slot = re.search(r'slot: "([^"]+)"', effect)
            n += 1
            if not slot:
                effect = f'{effect[:-1]}, slot: "exiled"), Link("exiled")'
            else:
                effect += f', Note(what: Slot("{slot[1]}"), slot: "exiled"), Link("exiled")'
            text = text[: m.start()] + effect + text[end + 1 :]
            at = m.start() + len(effect)
        out.append(text)
    if not n:
        raise Refused("nothing is exiled")
    # "The exiled card" of two abilities that exile one could be either.
    if n > 1 and re.search(r"the exiled card\b", parser.about):
        raise Refused("which one is the exiled card")
    return out


OF_FACE.append(link)
