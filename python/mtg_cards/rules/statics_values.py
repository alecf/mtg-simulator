"""Numbers, descriptions, and choices that static abilities speak of, and powers and toughnesses that
an ability defines."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    COLORS,
    COUNTERS,
    NUM,
    Parser,
    Refused,
    Text,
    all_of,
    line_rule,
    listing,
    more,
    number,
    one_of,
    words,
)

# ---- What was chosen as this entered ----

#: What a card says it chooses, and the slot for that.
CHOICES = {
    "a color": "color",
    "a creature type": "type",
    "a land type": "type",
    "a basic land type": "type",
    "a nonbasic land type": "type",
    "a player": "player",
    "an opponent": "player",
}


def chosen_as_entered(p: Parser, *kinds: str) -> str:
    """The slot of the one choice of this kind that the card asks for, which has to be as it enters:
    nothing else is still known later. [CR 607.2d]"""
    about = p.about
    found = [
        kind for kind in kinds for _ in re.finditer(rf"\bchooses? {kind}(?! card)\b", about, re.I)
    ]
    entering = re.findall(
        r"^(?:~ enters tapped\. )?As (?:~|it) enters, (?:you may )?choose (an? [a-z ]+?)"
        r"(?: other than [a-z]+)?(?:\.| and )",
        about, re.M,
    ) + re.findall(r"^~ enters tapped\. As it enters, choose (an? [a-z ]+?)(?: other than [a-z]+)?\.", about, re.M)  # fmt: skip
    if len(found) != 1 or found[0] not in entering or re.search(r"\bchosen by\b", about):
        raise Refused(f"which {kinds[0]} was chosen")
    return CHOICES[found[0]]


CARD_TYPE = r"(?:artifact|creature|enchantment|instant|land|planeswalker|sorcery)"
CARD_TYPES = rf"(?:a card type(?: other than {CARD_TYPE}(?: or {CARD_TYPE})?)?|(?:{CARD_TYPE}, )+or {CARD_TYPE})"


def chosen_kind(p: Parser) -> str:
    """The slot of the one creature type, or card type, that is chosen as this enters."""
    if re.findall(
        rf"^As ~ enters, (?:look at an opponent's hand, then )?choose {CARD_TYPES}\.$",
        p.about,
        re.M,
    ):
        if len(re.findall(r"\bchooses?\b", p.about)) != 1:
            raise Refused("which type was chosen")
        return "type"
    return chosen_as_entered(p, "a creature type")


def chosen_player(p: Parser) -> str:
    chosen_as_entered(p, "a player", "an opponent")
    return 'Linked("player")'


@more("player", r"the chosen (?:player|opponent)")
def the_chosen_player(t: Text, m: re.Match[str]) -> str:
    return chosen_player(t.cards)


# ---- Descriptions ----


@more("filters", r"(.+?) of the chosen (color|type)((?: .+)?)")
def of_the_chosen(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    kinds = {
        "color": ("a color",),
        "type": ("a creature type", "a land type", "a basic land type", "a nonbasic land type"),
    }
    slot = chosen_as_entered(t.cards, *kinds[m[2]])
    if m[2] == "type":
        land = "land type" in t.cards.about
        if land != bool(re.search(r"\blands?\b", m[1])):
            raise Refused(m[0])
    return [*t.filters(m[1] + m[3], zone), f'Chosen("{slot}")']


@more("filters", r"(.+?) the chosen (?:player|opponent) controls")
def the_chosen_controls(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1], zone), f"ControlledBy({chosen_player(t.cards)})"]


@more("filters", r"(.+?) in the chosen player's (graveyard|hand)")
def the_chosen_has(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    who = chosen_player(t.cards)
    return [*t.filters(m[1], "card"), f"In({m[2].title()})", f"OwnedBy({who})"]


@more("filters", r"(.+?cards?|cards?) in (all|your opponents') graveyards")
def in_graveyards(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    whose = [] if m[2] == "all" else ["OwnedBy(Opponents)"]
    return [*t.filters(m[1], "card"), "In(Graveyard)", *whose]


@more("filters", r"(.+?cards?|cards?) you own in exile")
def in_exile(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1], "card"), "In(Exile)", "OwnedBy(You)"]


@more("filters", r"(.+?) defending player controls")
def defending_controls(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    if t.spell:
        raise Refused("which one is defending")
    return [*t.filters(m[1], zone), f"ControlledBy({t.player('defending player')})"]


@more("filters", r"(.+?) on the battlefield(?: (with .+))?")
def on_the_battlefield(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """Where permanents are anyway. [CR 109.2]"""
    if re.search(r"\bcards?\b", m[1]):
        raise Refused(m[0])
    return t.filters(m[1] + (f" {m[2]}" if m[2] else ""), zone)


@more("filters", r"((?:[a-z]+ )*?)face-down (.+)")
def face_down(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1] + m[2], zone), "FaceDown"]


def quality(t: Text, word: str) -> str:
    """What one is that is "a Pirate", "Spirits", or "enchantments"."""
    word = re.sub(r"^an? ", "", word)
    word = {"Fungi": "Fungus"}.get(word, word)
    if " " in word:
        raise Refused(f"quality {word!r}")
    return t.adjective(word) or all_of(t.noun(word))


@more("filters", r"(.+?) (?:that are|that's|that is) ([^.]+)")
def that_are(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """ "Creatures you control that are Fungi and/or Saprolings"."""
    if zone == "card" or re.search(r"\band\b(?!/or)", m[2]):
        raise Refused(m[0])
    kinds = [quality(t, w) for w in words(m[2])]
    if "Other" in kinds:
        raise Refused(m[0])
    return [*t.filters(m[1], zone), one_of(kinds)]


@more("filters", r"creatures? named (~|[A-Z][\w', -]+?)((?: you control)?)")
def creature_named(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    name = t.cards.name if m[1] == "~" else m[1]
    if re.search(r", (?!the )[a-z]", m[1]):
        raise Refused(m[0])  # The sentence goes on: "named Kobolds of Kher Keep, then ...".
    return ["Type(Creature)", f'Named("{name}")', *(["ControlledBy(You)"] if m[2] else [])]


# ---- Numbers ----


@more("value", r"the total number of (.+)")
def total_number(t: Text, m: re.Match[str]) -> str:
    if n := re.fullmatch(r"(.+? cards) you own in exile and in your graveyard", m[1]):
        kinds = t.filters(n[1], "card")
        zones = (listing([*kinds, f"In({z})", "OwnedBy(You)"]) for z in ("Exile", "Graveyard"))
        return f"Sum({listing(f'Count(All({z}))' for z in zones)})"
    return t.value(f"the number of {m[1]}")


@more("value", r"(\d+|one|two|three) plus (.+)")
def plus(t: Text, m: re.Match[str]) -> str:
    return f"Sum([{number(m[1])}, {t.value(m[2])}])"


@more("value", r"(.+?) plus (\d+|one|two|the .+)")
def plus_after(t: Text, m: re.Match[str]) -> str:
    rest = number(m[2]) if not m[2].startswith("the ") else t.value(m[2])
    return f"Sum([{t.value(m[1])}, {rest}])"


@more("value", r"your life total")
def your_life(t: Text, m: re.Match[str]) -> str:
    return "Life(You)"


@more("value", r"the highest life total among (your opponents|players)|the life total of an opponent with the most life")  # fmt: skip
def highest_life(t: Text, m: re.Match[str]) -> str:
    return f"Highest(Life, {'Players' if m[1] == 'players' else 'Opponents'})"


@more("value", rf"your devotion to ({'|'.join(COLORS)})(?: and ({'|'.join(COLORS)}))?")
def devotion(t: Text, m: re.Match[str]) -> str:
    return f"Devotion(to: {listing(COLORS[c] for c in m.groups() if c)})"


@more("value", r"the number of creatures in your party")
def party(t: Text, m: re.Match[str]) -> str:
    return "Party(You)"


@more("each", r"creature in your party")
def party_each(t: Text, m: re.Match[str]) -> str:
    return "Party(You)"


@more("value", r"the number of cards in (all|your opponents'|the chosen player's) (graveyards?)")
@more(
    "value", r"the number of cards in (all players'|your opponents'|the chosen player's) (hands?)"
)
def cards_in(t: Text, m: re.Match[str]) -> str:
    if (m[1] == "the chosen player's") == m[2].endswith("s"):
        raise Refused(m[0])
    who = {"all": "Players", "all players'": "Players", "your opponents'": "Opponents"}.get(m[1])
    who = who or chosen_player(t.cards)
    return f"HandSize({who})" if "hand" in m[2] else f"CardsIn(Graveyard, {who})"


@more("each", r"card in (all graveyards|your opponents' graveyards|your opponents' hands)")
def cards_in_each(t: Text, m: re.Match[str]) -> str:
    return t.value(f"the number of cards in {m[1]}")


@more("value", rf"the number of ({COUNTERS}) counters on (it|.+)")
def counters_on(t: Text, m: re.Match[str]) -> str:
    what = t.thing(m[2]) if m[2] == "it" else f"All({listing(t.filters(m[2]))})"
    return f'Counters("{m[1]}", {what})'


@more("each", rf"({COUNTERS}) counter on (it|.+)")
def each_counter_on(t: Text, m: re.Match[str]) -> str:
    return t.value(f"the number of {m[1]} counters on {m[2]}")


@more("value", r"the number of differently named (.+)")
def different_names(t: Text, m: re.Match[str]) -> str:
    return f"DifferentNames(All({listing(t.filters(m[1]))}))"


@more("each", r"differently named (.+)")
def each_different_name(t: Text, m: re.Match[str]) -> str:
    return f"DifferentNames(All({listing(t.filters(m[1]))}))"


def these(t: Text, p: str) -> str:
    """Objects that a number is about, perhaps of two kinds: "noncreature permanents you control and
    noncreature cards in your graveyard"."""
    if p == "the exiled cards used to craft it" and "Craft with" in t.cards.about:
        return "CraftedWith"
    try:
        return f"All({listing(t.filters(p))})"
    except Refused:
        one, both, other = p.partition(" and ")
        if not both or not re.search(r"control$|graveyard$|exile$", one):
            raise
        return f"Each([{these(t, one)}, {these(t, other)}])"


@more("value", r"the number of (card types|colors) among (.+)")
def kinds_among(t: Text, m: re.Match[str]) -> str:
    return f"{'TypesAmong' if m[1] == 'card types' else 'ColorsAmong'}({these(t, m[2])})"


@more("each", r"(card type|color) among (.+)")
def each_kind_among(t: Text, m: re.Match[str]) -> str:
    return t.value(f"the number of {m[1]}s among {m[2]}")


@more("value", r"the (greatest|least|total) (power|toughness|mana value) (among|of) (.+)")
def stat_of(t: Text, m: re.Match[str]) -> str:
    stat = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}[m[2]]
    if (m[1] == "total") != (m[3] == "of"):
        raise Refused(m[0])
    what = these(t, m[4])
    if m[1] == "total":
        return f"{stat}({what})"
    return f"{'Highest' if m[1] == 'greatest' else 'Lowest'}({stat}, {what})"


@more("value", rf"({NUM}) for each (.+)")
def so_many_each(t: Text, m: re.Match[str]) -> str:
    n = number(m[1])
    if n == "X":
        raise Refused(m[0])
    return f"Times({n[2:-1]}, {t.each(m[2])})"


# ---- Power and toughness that an ability defines ----


@line_rule(
    r"~'s (power|toughness)( and toughness are each| is) equal to (.+?)"
    r"(?: and its toughness is equal to (.+?))?\."
)
def defines(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 208.2a, 604.3]"""
    t = Text(p, it="This")
    if '"' in m[0] or ". " in m[0] or (m[2] != " is") == bool(m[4]) and m[4]:
        raise Refused(m[0])
    value = t.value(m[3])
    if m[2] != " is":
        if m[1] != "power":
            raise Refused(m[0])
        return [f"Defines([Base(power: {value}, toughness: {value})])"]
    if not m[4]:
        return [f"Defines([Base({m[1]}: {value})])"]
    if n := re.fullmatch(r"that number plus (\d+)", m[4]):
        other = f"Sum([{value}, N({n[1]})])"
    elif n := re.fullmatch(r"(\d+) minus that number", m[4]):
        other = f"Sum([N({n[1]}), Times(-1, {value})])"
    else:
        other = t.value(m[4])
    return [f"Defines([Base(power: {value}, toughness: {other})])"]
