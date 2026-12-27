"""What each of several players does, where it isn't the same for all of them: "each player loses 1 life
for each creature they control", "each opponent with no cards in hand", "two target players each"."""

from __future__ import annotations

import re

from ..parse import AFTER, NUM, PLAYER, Refused, Text, listing, more, rule

#: Players that are meant one by one.
GROUPS = {
    "each player": "Players", "each opponent": "Opponents",
    "each other player": "Those(Players, [Player, Not(Among(You))])",  # Without `Player` nobody fits.
}  # fmt: skip
GROUP = r"each (?:other )?player|each opponent"
#: What can be done by one after the other as if they all did it at once, as nothing that one of them does
#: changes how much the next one does, or lets them see what the others chose.
ALONE = ("GainLife(", "LoseLife(", "Create(", "Draw(", "Mill(", "SetLife(")
EACH = 'Slot("each")'


def one_by_one(t: Text, group: str, text: str) -> str:
    """The same for each of them, with their own numbers. `text` is about "that player"."""
    if t.targets or re.search(r"\btarget\b", text):
        raise Refused(text)
    before = t.that_player, t.unclear
    t.that_player = EACH
    does = t.effects(f"that player {text}.")
    t.that_player, t.unclear = before
    if not all(e.startswith(ALONE) and f"who: {EACH}" in e for e in does):
        raise Refused(text)
    # Tokens of one player could be counted for the next.
    if any(e.startswith("Create(") for e in does) and len(does) > 1:
        raise Refused(text)
    return f'ForEach(what: {group}, slot: "each", do: {listing(does)})'


@rule(r"([Ee]ach player|[Ee]ach opponent)'s life total becomes (.+)")
def life_becomes(t: Text, m: re.Match[str]) -> list[str]:
    before = t.that_player
    t.that_player = EACH
    n = t.value(m[2])
    t.that_player = before
    if EACH not in n:
        raise Refused(m[0])
    who = GROUPS[m[1].lower()]
    return [f'ForEach(what: {who}, slot: "each", do: [SetLife(who: {EACH}, to: {n})])']


# ---- Those of them that ... ----


def such(t: Text, words: str) -> list[str]:
    """ "With no cards in hand", "who controls an artifact"."""
    if m := re.fullmatch(r"with no cards in hand", words):
        return ["HasCards(Hand, Eq, N(0))"]
    if m := re.fullmatch(rf"with ({NUM}) or (more|fewer) cards in hand", words):
        return [f"HasCards(Hand, {'Ge' if m[2] == 'more' else 'Le'}, {t.amount(m[1])})"]
    if m := re.fullmatch(r"with exactly (\d+) life", words):
        return [f"Life(Eq, N({m[1]}))"]
    if m := re.fullmatch(r"with (\d+) or (more|less) life", words):
        return [f"Life({'Ge' if m[2] == 'more' else 'Le'}, N({m[1]}))"]
    if m := re.fullmatch(r"who doesn't control an? ([^.]+)", words):
        return [f"Controls({listing(t.filters(m[1]))}, Eq, N(0))"]
    if m := re.fullmatch(r"who controls an? ([^.]+)", words):
        return [f"Controls({listing(t.filters(m[1]))}, Ge, N(1))"]
    if m := re.fullmatch(rf"who controls ({NUM}) or (more|fewer) ([^.]+)", words):
        cmp = "Ge" if m[2] == "more" else "Le"
        return [f"Controls({listing(t.filters(m[3]))}, {cmp}, {t.amount(m[1])})"]
    if words == "who lost life this turn":
        return ["Happened(when: LosesLife(who: Players), to: Player)"]
    if m := re.fullmatch(
        r"other than (its controller|its owner|target player|target opponent)", words
    ):
        return ["Player", f"Not(Among({t.player(m[1])}))"]
    raise Refused(f"players {words!r}")


WHO_ARE = (
    r"(?:with|who|other than) (?:(?:no|exactly|\w+) (?:or \w+ )?(?:cards in hand|life)|(?:doesn't control|controls) .+?|"
    r"lost life this turn|its controller|its owner|target player|target opponent)"
)


@rule(
    rf"([Ee]ach (?:player|opponent)) ({WHO_ARE}) "
    r"((?:loses|gains|draws|creates|discards|sacrifices|mills) [^.\"]+)"
)
def those_like(t: Text, m: re.Match[str]) -> list[str]:
    are = such(t, m[2])
    all_ = GROUPS[m[1].lower()]
    if m[3] == "loses the game":
        return [f"LoseGame(Those({all_}, {listing(are)}))"]
    if "who controls" in m[2] and re.search(r"\bthey control\b", m[3]):
        raise Refused(m[0])
    found = t.effects(f"each {m[1][5:]} {m[3]}.")
    if len(found) != 1 or found[0].count(f"who: {all_},") != 1 or found[0].count(all_) != 1:
        raise Refused(m[0])
    return [found[0].replace(f"who: {all_},", f"who: Those({all_}, {listing(are)}),")]


# ---- Several targets ----

SO_MANY = {"any number of": ("0", ""), "two": ("2", "2"), "up to two": ("0", "2"),
           "one or two": ("1", "2"), "up to three": ("0", "3")}  # fmt: skip


@rule(
    rf"({'|'.join(SO_MANY)}) target (player|opponent)s( other than that player)? each ([a-z]+) ([^.\"]+)"
)
def several_targets(t: Text, m: re.Match[str]) -> list[str]:
    verb = {"have": "has"}.get(m[4], m[4] + "s")
    least, most = SO_MANY[m[1]]
    if t.targets:
        raise Refused(m[0])
    what = "Player" if m[2] == "player" else "Opponent"
    but = f", Not(Among({t.player('that player')}))" if m[3] else ""
    # Nobody has more targets than there are players.
    limit = f"max: N({most})" if most else "max: Count(Players)"
    rest = re.sub(r"\btheir hands\b", "their hand", m[5])
    found = t.effects(f"each player {verb} {rest}.")
    if t.targets or len(found) != 1:
        raise Refused(m[0])
    out = re.sub(r"\b(who|ForEach\(what): Players\b", r"\1: Target(0)", found[0])
    if out == found[0] or "Players" in out:
        raise Refused(m[0])
    t.targets.append(f"(what: [{what}{but}], min: N({least}), {limit})")
    t.players.append(True)
    t.subject = t.notes["each of them"] = "Target(0)"
    return [out]


def they_do(t: Text, clause: str, found: list[str]) -> None:
    """ "And sacrifice a creature": what follows is what each of them does, too."""
    if not t.subject or t.subject != t.notes.get("each of them"):
        return
    itself = re.match(r"(?:[Tt]hey|[Aa]ny|[Tt]wo|[Uu]p to|[Oo]ne or) ", clause)
    if not itself and f"who: {t.subject}" not in str(found):
        raise Refused(clause)


AFTER.append(they_do)


@rule(r"[Tt]wo target players exchange life totals")
def exchange_life(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    t.targets.append("(what: [Player], min: N(2), max: N(2))")
    t.players.append(True)
    return ["ExchangeLife(Target(0))"]


# ---- Sacrifices ----


@rule(rf"((?:(?:{PLAYER}) )?sacrifices? an? ([^.]+?)) of their choice for each ([^.\"]+)")
def sacrifice_for_each(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:they|their|that player)\b", m[3]) or m[1].lower().startswith("each other"):
        raise Refused(m[0])  # Not the same number for each of them.
    found = t.clause(m[1])
    if len(found) != 1 or not re.match(r"Sacrifice\(who: .+\]\)$", found[0]):
        raise Refused(m[0])
    return [f"{found[0][:-1]}, count: {t.each(m[3])})"]


@rule(
    rf"((?:{PLAYER}) sacrifices? (?:an?|{NUM}) [^.]+?) of their choice ((?:with|that's|that) [^.\"]+)"
)
def choice_within(t: Text, m: re.Match[str]) -> list[str]:
    """ "A creature of their choice with flying"."""
    if " for each " in m[2] or "sacrifice" in m[2]:
        raise Refused(m[0])
    return t.clause(f"{m[1]} {m[2]} of their choice")


@rule(r"each player sacrifices all (\w+) they control that are one or more colors")
def colored_ones(t: Text, m: re.Match[str]) -> list[str]:
    what = listing([*t.filters(m[1]), "Not(Colorless)"])
    return [f"Sacrifice(who: Players, what: {what}, count: N(1000))"]


# ---- What they lost ----


@more(
    "value",
    r"the (?:amount of )?life (you|they|that player|that opponent)(?:'ve| have)? lost this turn",
)
def life_lost(t: Text, m: re.Match[str]) -> str:
    if m[1] != "you" and t.subject in ("Players", "Opponents"):
        raise Refused(m[0])  # That of each of them.
    who = "You" if m[1] == "you" else t.player("they" if m[1] == "they" else "that player")
    return f"LifeLost({who})"
