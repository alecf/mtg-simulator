"""One thing or otherwise another, chosen cards, the amassed Army, coins for each of several, and what
is done with cards at random."""

from __future__ import annotations

import re

from ..parse import AFTER, Refused, Text, listing, more, rule
from .choices_chance import reflexive
from .library import first_rule

# ---- If, and otherwise ----


@rule(r"([^.]+?) if ([^.,]+)\. Otherwise, ([^.]+)")
def or_otherwise(t: Text, m: re.Match[str]) -> list[str]:
    """ "Draw a card if it was attacking. Otherwise, each opponent loses 1 life"."""
    if re.search(r"\b(?:only|as though|as|even)$|\binstead\b|\bunless\b", m[1]) or m[2].startswith(
        "able"
    ):
        raise Refused(m[0])
    if m[1][:8].lower() == "you may ":
        raise Refused("what is done by whoever may and doesn't")
    return t.effects(f"If {m[2]}, {m[1]}. Otherwise, {m[3]}.")


@more(
    "condition", r"(?:it|this) is the (first|second|third) time this ability has resolved this turn"
)
@more("condition", r"it's the (first|second|third) time")
def this_often(t: Text, m: re.Match[str]) -> str:
    """[CR 603.7h]"""
    if "time this ability has resolved this turn" not in t.cards.about:
        raise Refused(m[0])
    return f"Compare(TimesResolved, Eq, N({('first', 'second', 'third').index(m[1]) + 1}))"


# ---- As something else ----


@first_rule(r"(return it to the battlefield[^.]*)\. It's an enchantment")
def as_enchantment(t: Text, m: re.Match[str]) -> list[str]:
    """It enters as one, and is nothing else. [CR 205.1a, 611.2e]"""
    found = t.clause(m[1])
    if len(found) != 1 or not re.fullmatch(r"Move\(.*to: Battlefield.*\)", found[0]) or "being: " in found[0]:  # fmt: skip
        raise Refused(m[0])
    return [f"{found[0][:-1]}, being: [CardTypes(types: [Enchantment], keep: false)])"]


# ---- The chosen cards ----


@more(
    "thing", r"the chosen (cards?|creatures?|permanents?|lands?|planeswalkers?|artifacts?|players?)"
)
def chosen_target(t: Text, m: re.Match[str]) -> str:
    """ "Choose target creature card in your graveyard. ... Return the chosen card": the target."""
    if len(t.targets) != 1 or "picked" in t.notes or 'slot: "chosen"' in str(t.notes):
        raise Refused(m[0])
    if not re.search(r"\bchoose (?:up to )?(?:\w+ )?(?:other )?target", t.cards.about, re.I):
        raise Refused(m[0])
    if len(re.findall(r"\bchoose\b", t.cards.about, re.I)) != 1:
        raise Refused("chosen how")
    many = re.search(r"max: (?!N\(1\))", t.targets[0])
    if bool(many) != m[1].endswith("s") or t.players[0] != m[1].startswith("player"):
        raise Refused(m[0])
    # "Choose target creature. ... The chosen land" is something else.
    types = re.findall(r"Type\((\w+)\)", re.sub(r"Not\(Type\(\w+\)\)", "", t.targets[0]))
    kind = m[1].removesuffix("s").capitalize()
    if kind not in ("Card", "Permanent", "Player", *types):
        raise Refused(m[0])
    return "Target(0)"


@rule(r"([^.]*)\bthe chosen (card|creature|permanent)(s?)\b([^.]*)")
def about_the_chosen(t: Text, m: re.Match[str]) -> list[str]:
    """Where "the chosen card" isn't expected, but "that card" is."""
    chosen_target(t, re.match("the chosen (.+)", f"the chosen {m[2]}{m[3]}"))
    if "the chosen" in m[1] + m[4]:
        raise Refused(m[0])
    if m[3]:
        found = t.clause(f"{m[1]}those {m[2]}s{m[4]}")
    elif m[2] == "card" and not m[4].startswith("'"):
        found = t.clause(f"{m[1]}it{m[4]}")
    else:
        found = t.clause(f"{m[1]}that {m[2]}{m[4]}")
    if "Target(0)" not in str(found):
        raise Refused(m[0])
    return found


@rule(
    r"(you may )?sacrifice (an? [^.]+|another [^.]+)\. If you do, ([^.]*\bthe chosen cards?\b[^.]*)"
)
def sacrifice_for_it(t: Text, m: re.Match[str]) -> list[str]:
    [paid] = t.clause(f"sacrifice {m[2]}")
    n = re.fullmatch(r"Sacrifice\(who: You, (what: \[.+\])\)", paid)
    if not n:
        raise Refused(m[0])
    then = t.effects(m[3] + ".")
    must = "" if m[1] else "must: true, "
    return [f"MayPay({must}cost: [Sacrifice({n[1]})], then: {listing(then)})"]


@rule(r"you may cast that card this turn")
def cast_that_target(t: Text, m: re.Match[str]) -> list[str]:
    """From where it is, for what it costs. It need not be a target any more."""
    if len(t.targets) != 1 or t.players[0] or "In(Graveyard)" not in t.targets[0] or t.gone:
        raise Refused(m[0])
    if "max: " in t.targets[0] or "OwnedBy(You)" not in t.targets[0]:
        raise Refused(m[0])
    return [
        "Rules(rules: [MayPlayFrom(from: Graveyard, what: [Among(Target(0)), Not(Type(Land))])])"
    ]


# ---- The amassed Army ----

ARMY = r"the (?:amassed Army|Army you amassed)"


def which_army(t: Text, clause: str, found: list[str]) -> None:
    if len(found) == 1 and found[0].startswith("Act(act: Amass") and re.search(ARMY, t.cards.about):
        t.notes["army"] = "" if "army" in t.notes else "yes"
        found[0] = f'{found[0][:-1]}, slot: "army")'


AFTER.append(which_army)


@more("thing", ARMY)
def the_army(t: Text, m: re.Match[str]) -> str:
    """[CR 701.47b]"""
    if not t.notes.get("army"):
        raise Refused(m[0])
    return 'Slot("army")'


@more("value", rf"{ARMY}'s (power|toughness)")
def its_power(t: Text, m: re.Match[str]) -> str:
    return f"{m[1].title()}({the_army(t, m)})"


@rule(r"when you do, (.*\bthe amassed Army\b.*)")
def when_amassed(t: Text, m: re.Match[str]) -> list[str]:
    if not t.notes.get("army") or t.targets:
        raise Refused(m[0])
    return [f"Reflexive(body: {reflexive(t, m[1].rstrip('.'))})"]


@rule(rf"{ARMY} deals damage equal to its power to (each .+)")
def army_deals(t: Text, m: re.Match[str]) -> list[str]:
    if not t.notes.get("army"):
        raise Refused(m[0])
    return [f'Damage(source: Slot("army"), to: {t.thing(m[1])}, amount: Power(Slot("army")))']


# ---- A coin for each of several ----


@rule(
    r"flip a coin for each (opponent)(?: you have)?\. For each flip you win, ([^.]+)\. For each flip you lose, ([^.]*\bthat player\b[^.]*)"
)
def coin_for_each(t: Text, m: re.Match[str]) -> list[str]:
    """All coins first, and then what comes of them, for the opponents whose coins they are.
    [CR 608.2c, 705.1]"""
    if t.targets or "flip" in t.notes:
        raise Refused(m[0])

    def also(slot: str) -> str:
        return f'Note(what: Each([Slot("{slot}"), Slot("p")]), slot: "{slot}")'

    they = Text(t.cards, it=t.it, that_player='Slot("p")')
    win, lose = they.effects(m[2] + "."), they.effects(m[3] + ".")
    if they.targets or 'Slot("p")' not in str(lose):
        raise Refused(m[0])
    # One source deals it to all of them at the same time. [CR 120.3, 608.2c]
    hit = re.fullmatch(r'Damage\(to: Slot\("p"\), (amount: N\(\d+\))\)', lose[0])
    if len(lose) == 1 and hit:
        lost = f'Damage(to: Slot("lost"), {hit[1]})'
    else:
        lost = f'ForEach(what: Slot("lost"), slot: "p", do: {listing(lose)})'
    return [
        'ForEach(what: Opponents, slot: "p", do: [FlipCoin(slot: "flip"), '
        f'If(cond: Compare(Stored("flip"), Ge, N(1)), then: [{also("won")}], or_else: [{also("lost")}])])',
        f'ForEach(what: Slot("won"), slot: "p", do: {listing(win)})',
        lost,
    ]


@rule(
    r"flip a coin for each (creature [^.]+?|[^.]*?creature|[^.]*?creature [^.]+?)\. "
    r"Destroy each creature whose coin comes up (heads|tails)"
)
def coin_for_each_creature(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 705.3]"""
    those = t.filters(m[1])
    sign = "Ge, N(1)" if m[2] == "heads" else "Eq, N(0)"
    return [
        f'ForEach(what: All({listing(those)}), slot: "c", do: [FlipCoin(uncalled: true, slot: "flip"), '
        f'If(cond: Compare(Stored("flip"), {sign}), then: [Note(what: Each([Slot("doomed"), Slot("c")]), slot: "doomed")])])',
        'Destroy(Slot("doomed"))',
    ]


@rule(
    r"for each (blocking creature|attacking creature), flip a coin\. If you win the flip, prevent all combat damage that would be dealt by that creature this turn"
)
def coin_for_each_blocker(t: Text, m: re.Match[str]) -> list[str]:
    those = t.filters(m[1])
    [prevents] = Text(t.cards, it='Slot("c")', spell=t.spell).clause(
        "prevent all combat damage that would be dealt by it this turn"
    )
    if 'Slot("c")' not in prevents:
        raise Refused(m[0])
    return [
        f'ForEach(what: All({listing(those)}), slot: "c", do: [FlipCoin(slot: "flip"), '
        f'If(cond: Compare(Stored("flip"), Ge, N(1)), then: [{prevents}])])'
    ]


# ---- Somebody at random ----


@rule(r"attach ~ to another one of your opponents chosen at random")
def attach_to_anybody(t: Text, m: re.Match[str]) -> list[str]:
    return [
        'Choose(from: [Opponent, Not(Among(Host(This)))], random: true, slot: "next")',
        'Attach(what: This, to: Slot("next"))',
    ]


@rule(
    r"~ deals (\d+|X) damage to (?:an opponent|target opponent) chosen at random(?: from among your opponents)?"
)
def damage_to_anybody(t: Text, m: re.Match[str]) -> list[str]:
    if m[0].count("target"):
        raise Refused(m[0])
    return [
        'Choose(from: [Opponent], random: true, slot: "victim")',
        f'Damage(to: Slot("victim"), amount: {t.amount(m[1])})',
    ]


# ---- What convoked it ----


@first_rule(r"each creature that convoked (?:~|this spell|it) ([a-z][^.]+)")
def convokers(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 702.51c]"""
    own = Text(t.cards, it='Slot("convoked")', spell=t.spell)
    found = own.clause(f"it {m[1]}")
    if own.targets or 'Slot("convoked")' not in str(found):
        raise Refused(m[0])
    return ['Note(what: PaidWith("Convoke"), slot: "convoked")', *found]
