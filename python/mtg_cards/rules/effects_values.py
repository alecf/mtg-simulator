"""Numbers that a text describes, and things described by a player: "twice the number of creatures
that player controls"."""

from __future__ import annotations

import re

from ..parse import (
    COLORS,
    COUNTERS,
    Refused,
    Text,
    listing,
    more,
    number,
)

STATS = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}
STAT = "(" + "|".join(STATS) + ")"
#: Whose something is. "Their" is about the player that was mentioned last.
WHOSE = (
    r"that player's|their|its controller's|its owner's|that (?:creature|permanent|spell)'s controller's|"
    r"defending player's|target player's|target opponent's|enchanted player's|that opponent's"
)
CONTROLS = (
    r"that player controls|they control|its controller controls|defending player controls|"
    r"that (?:creature|permanent|spell)'s controller controls|that opponent controls|"
    r"target player controls|target opponent controls|enchanted player controls|"
    r"each player controls|each opponent controls"
)


def someone(t: Text, who: str) -> str:
    """The player in "that player controls" or "their hand"."""
    who = re.sub(r" controls?$", "", who)
    who = {"their": "they"}.get(who, who.removesuffix("'s"))
    if who.startswith("each "):
        # Of each of them by themselves, or of all together?
        raise Refused(f"whose: {who!r}")
    if who == "defending player":
        if "Attacks(" not in t.when and "Unblocked(" not in t.when:
            raise Refused("who defends")
        return "Defender"
    if who == "enchanted player":
        return "Host(This)"
    if m := re.fullmatch(r"(?:that (\w+)|(its))'?s? (controller|owner)", who):
        what = one(t, f"that {m[1]}" if m[1] else "it")
        return f"{m[3].title()}({what})"
    if who in ("they", "that player") and t.subject in ("Players", "Opponents"):
        raise Refused(f"each of them: {who!r}")
    before = t.subject
    found = t.player("that player" if who == "that opponent" else who)
    t.subject = before
    return found


#: What kind of target is a spell, a card, or neither.
def sort_of(target: str) -> str:
    if "In(Stack)" in target:
        return "spell"
    return "card" if re.search(r"In\((?:Graveyard|Exile|Hand|Library)\)", target) else "permanent"


def one(t: Text, p: str) -> str:
    """The object in "that spell's mana value" or "counters on that creature"."""
    if p in t.notes:
        return t.notes[p]
    if p in ("~", "this spell", "this card"):
        return "This"
    if re.fullmatch(r"(?:enchanted|equipped) (?:creature|permanent|land|artifact)", p):
        return "Host(This)"
    if p in ("that spell", "that card", "the spell", "the creature"):
        kind = "card" if p == "that card" else "spell" if "spell" in p else "permanent"
        found = [
            f"Target({i})"
            for i, player in enumerate(t.players)
            if not player and sort_of(t.targets[i]) == kind and "max" not in t.targets[i]
        ]
        casts = bool(re.match(r"Casts\(", t.when))
        card = bool(re.match(r"(?:Discards|Moves|Sacrifices|Does\(act: Cycle)", t.when))
        if casts if kind == "spell" else (t.it == "Triggering" and card and kind == "card"):
            found.append("Triggering")
        if len(found) != 1 or (t.unclear and kind != "spell"):
            raise Refused(f"which one is {p!r}")
        return found[0]
    if p == "it" and t.it == "This" and not t.unclear and all(t.players):
        return "This"
    found_ = t.pronoun(p)
    if p != "it" and found_ == "Triggering" and re.match(r"Casts\(", t.when):
        raise Refused(f"what is {p!r}")
    if found_.startswith("Target(") and p != "it":
        i = int(found_[7:-1])
        if sort_of(t.targets[i]) != "permanent":
            raise Refused(f"which one is {p!r}")
    return found_


ONES = (
    r"~|its?|this spell|that (?:creature|permanent|artifact|land|spell|card|planeswalker|enchantment)|"
    r"(?:enchanted|equipped) (?:creature|permanent|land|artifact)"
)


@more("value", r"(.+)")
def described(t: Text, m: re.Match[str]) -> str:
    p = m[1]
    fixed = {
        "your life total": "Life(You)", "your starting life total": "StartingLife",
        "the number of opponents you have": "Count(Opponents)", "your speed": "Speed(You)",
        "the number of creatures in your party": "Party(You)",
        "the number of colors of mana spent to cast this spell": "ColorsSpent",
        "the number of colors of mana spent to cast ~": "ColorsSpent",
        "the number of cards in your library": "CardsIn(Library, You)",
        "the number of cards in all graveyards": "CardsIn(Graveyard, Players)",
        "the total number of cards in all players' hands": "HandSize(Players)",
        "the number of cards in all players' hands": "HandSize(Players)",
        "the number of poison counters your opponents have": 'Counters("poison", Opponents)',
        "the total number of poison counters your opponents have": 'Counters("poison", Opponents)',
        "the number of card types among cards in all graveyards": "TypesAmong(All([In(Graveyard)]))",
        "the number of times you've cast your commander from the command zone this game":
            "CommanderCasts",
    }  # fmt: skip
    if found := fixed.get(p):
        return found
    # Sums and the like.
    for word, times in (("twice ", 2), ("two times ", 2), ("three times ", 3), ("four times ", 4)):
        if p.startswith(word):
            return f"Times({times}, {t.value(p.removeprefix(word))})"
    if n := re.fullmatch(r"half (.+?)(?:, | )rounded (up|down)", p):
        return f"Half(of: {t.value(n[1])}{', up: true' if n[2] == 'up' else ''})"
    if " minus " in p and re.search(r"-X\b", t.cards.about):
        # Less than nothing counts as nothing, also for "gets -X/-X". [CR 107.1b]
        raise Refused(p)
    if n := re.fullmatch(r"(\w+) (plus|minus) (.+)", p):
        rest = t.value(n[3])
        return f"Sum([{number(n[1])}, {rest if n[2] == 'plus' else f'Times(-1, {rest})'}])"
    if n := re.fullmatch(r"(.+) minus (\w+)", p):
        less = re.fullmatch(r"N\((\d+)\)", number(n[2]))
        if not less:
            raise Refused(p)
        return f"Sum([{t.value(n[1])}, N(-{less[1]})])"
    if n := re.fullmatch(r"(the number of .+?) plus (the number of .+|\w+)", p):
        other = t.value(n[2]) if " " in n[2] else number(n[2])
        return f"Sum([{t.value(n[1])}, {other}])"
    # One number of one thing, or of a player.
    if n := re.fullmatch(rf"({ONES}|target creature|target creature you control)(?:'s)? {STAT}", p):
        if n[1].startswith("target "):
            return f"{STATS[n[2]]}({t.target(n[1])})"
        return f"{STATS[n[2]]}({one(t, 'it' if n[1] == 'its' else n[1])})"
    if n := re.fullmatch(rf"the {STAT} of ({ONES})", p):
        return f"{STATS[n[1]]}({one(t, n[2])})"
    if n := re.fullmatch(rf"({WHOSE}) life total", p):
        return f"Life({someone(t, n[1])})"
    if n := re.fullmatch(rf"the number of cards in ({WHOSE}) (hand|graveyard|library)", p):
        who = someone(t, n[1])
        return f"HandSize({who})" if n[2] == "hand" else f"CardsIn({n[2].title()}, {who})"
    if n := re.fullmatch(rf"the number of (?:({COUNTERS}) )?counters on ({ONES})", p):
        what = one(t, n[2])
        return f'Counters("{n[1]}", {what})' if n[1] else f"AllCounters({what})"
    if n := re.fullmatch(rf"the number of ({COUNTERS}) counters (you have|that player has|they have)", p):  # fmt: skip
        who = "You" if n[2] == "you have" else someone(t, "that player")
        return f'Counters("{n[1]}", {who})'
    if n := re.fullmatch(
        r"the (?:total )?amount of mana spent to cast (~|it|this spell|that spell)", p
    ):
        return f"SpentOn({one(t, n[1])})"
    if n := re.fullmatch(r"the number of colors (?:of )?(~|it|that (?:creature|permanent|spell|card)) (?:is|was)", p):  # fmt: skip
        return f"ColorCount({one(t, n[1])})"
    if n := re.fullmatch(r"your devotion to (\w+)(?: and (\w+))?", p):
        colors = [COLORS[c] for c in (n[1], n[2]) if c in COLORS]
        if len(colors) != (2 if n[2] else 1):
            raise Refused(p)
        return f"Devotion(to: {listing(colors)})"
    # What several things have together.
    if n := re.fullmatch(rf"the (?:total|combined) {STAT} of (.+)", p):
        return f"{STATS[n[1]]}({all_like(t, n[2])})"
    if n := re.fullmatch(rf"the (greatest|highest|least|lowest) {STAT} among (.+)", p):
        how = "Highest" if n[1] in ("greatest", "highest") else "Lowest"
        return f"{how}({STATS[n[2]]}, {all_like(t, n[3])})"
    if n := re.fullmatch(r"the number of (colors|card types) among (.+)", p):
        kind = "ColorsAmong" if n[1] == "colors" else "TypesAmong"
        return f"{kind}({all_like(t, n[2])})"
    if n := re.fullmatch(r"the number of differently named (.+)", p):
        return f"DifferentNames({all_like(t, n[1])})"
    if n := re.fullmatch(rf"the number of ({COUNTERS}) counters (?:on|among) (.+)", p):
        return f'Counters("{n[1]}", {all_like(t, n[2])})'
    if n := re.fullmatch(r"the number of counters (?:on|among) (.+)", p):
        return f"AllCounters({all_like(t, n[1])})"
    if n := re.fullmatch(r"(?:the total number of|the number of) (?:other )?(.+)", p):
        if " of other " in p and t.about in ("Triggering", "Host(This)"):
            return f"Count(All({listing(t.filters('other ' + n[1]))}))"
        if "other " in p and (t.spell or t.targets or t.it not in (None, "This")):
            raise Refused("other than which")
        kinds = t.filters(n[1].removesuffix(" on the battlefield"))
        return f"Count(All({listing([*kinds, *(['Other'] if ' of other ' in p else [])])}))"
    if n := re.fullmatch(r"the (?:total )?amount of life (that player|they|target opponent|your opponents) (?:have |has )?lost this turn", p):  # fmt: skip
        who = "Opponents" if n[1] == "your opponents" else someone(t, n[1])
        return f"LifeLost({who})"
    raise Refused(f"value {p!r}")


def all_like(t: Text, p: str) -> str:
    if (
        p.startswith("other ")
        and not t.about
        and (t.spell or t.targets or t.it not in (None, "This"))
    ):
        raise Refused("other than which")
    p = re.sub(r"^(?:all |the )", "", p)
    if p in ("those creatures", "them", "they"):
        # Numbers are asked of them as they last were on the battlefield. [CR 608.2h]
        return "Triggering" if t.group == "Now(Triggering)" else t.thing("those creatures")
    return f"All({listing(t.filters(p.removesuffix(' on the battlefield')))})"


@more("filters", rf"(.+?) ({CONTROLS})(?P<rest> .+)?")
def of_someone(t: Text, m: re.Match[str]) -> list[str]:
    """ "Creature that player controls": the same as "you control", with somebody else."""
    phrase = f"{m[1]} you control{m['rest'] or ''}"
    if len(re.findall(r"\bcontrols?\b", phrase)) != 1 or " or " in m[1] and "with" in phrase:
        raise Refused(m[0])
    # The description goes first, so that a target in it isn't this player.
    found = t.filters(phrase)
    who = someone(t, m[2])
    if found.count("ControlledBy(You)") != 1:
        raise Refused(m[0])
    return [f"ControlledBy({who})" if f == "ControlledBy(You)" else f for f in found]


@more("filters", rf"(.+?cards?) (?:in|from) ({WHOSE}) graveyard(?P<rest> .+)?")
def in_their_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    found = t.filters(f"{m[1]} in your graveyard{m['rest'] or ''}")
    if found.count("OwnedBy(You)") != 1:
        raise Refused(m[0])
    who = someone(t, m[2])
    return [f"OwnedBy({who})" if f == "OwnedBy(You)" else f for f in found]


@more("filters", r"(.+?cards?) (?:in|from) all graveyards")
def in_all_graveyards(t: Text, m: re.Match[str]) -> list[str]:
    return t.filters(f"{m[1]} in a graveyard")


@more("each", r"(.+)")
def for_each(t: Text, m: re.Match[str]) -> str:
    """ "For each [one of them]" is the number of them."""
    p = m[1]
    fixed = {
        "opponent you have": "Count(Opponents)", "opponent": "Count(Opponents)",
        "creature in your party": "Party(You)", "card in all graveyards": "CardsIn(Graveyard, Players)",
        "color of mana spent to cast this spell": "ColorsSpent",
        "color of mana spent to cast ~": "ColorsSpent",
        "poison counter your opponents have": 'Counters("poison", Opponents)',
        "time you've cast your commander from the command zone this game": "CommanderCasts",
    }  # fmt: skip
    if found := fixed.get(p):
        return found
    if (
        re.match(r"(?:card|player|opponent|time|of)\b", p)
        and "graveyard" not in p
        and "hand" not in p
    ):
        raise Refused(f"each {p!r}")
    if n := re.fullmatch(rf"({COUNTERS} )?counter (.+)", p):
        return t.value(f"the number of {n[1] or ''}counters {n[2]}")
    if n := re.fullmatch(r"(color|card type) among (.+)", p):
        return t.value(f"the number of {n[1]}s among {n[2]}")
    if n := re.fullmatch(r"differently named (.+)", p):
        return t.value(f"the number of differently named {n[1]}")
    if n := re.fullmatch(rf"card in ({WHOSE}) (hand|graveyard)", p):
        return t.value(f"the number of cards in {n[1]} {n[2]}")
    raise Refused(f"each {p!r}")
