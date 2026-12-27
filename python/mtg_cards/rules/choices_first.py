"""Targets that are chosen first and named again later."""

from __future__ import annotations

import re

from ..parse import COLORS, NUM, Refused, Text, listing, more, rule
from .library import Cards, first_rule, remember

# ---- As though it said "target" where it is named again ----


@rule(r"choose any target(?:\. |, then )([^\"]+)")
def any_target_first(t: Text, m: re.Match[str]) -> list[str]:
    """The target is chosen before anything is done in any case. [CR 601.2c]"""
    if t.targets or len(re.findall(r"\bthat permanent or player\b", m[1])) != 1:
        raise Refused(m[0])
    if re.search(r"\btarget\b", m[1]):
        raise Refused(m[0])
    said = re.sub(r"\bto that permanent or player\b", "to any target", m[1])
    said = re.sub(r"(to any target) (equal to [^.]+)", r"\2 \1", said)
    if "that permanent" in said:
        raise Refused(m[0])
    return t.effects(said[:1].upper() + said[1:] + ".")


@rule(
    r"choose (target [^.\"]+?)\. (Create (?:a token|\w+ tokens) (?:that's a copy|that are copies) of )(?:it|that [a-z]+)\b((?:.|\n)*)"
)
def copy_of_target(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or "target" in m[3]:
        raise Refused(m[0])
    return t.effects(f"{m[2]}{m[1]}{m[3]}.")


def announced(t: Text, said: str) -> None:
    """What the sentences after it are about."""
    t.last = {"Target(0)"}
    t.notes["chosen target"] = said
    if "In(Graveyard)" in t.targets[0]:
        many = "max: " in t.targets[0]
        remember(t, one=Cards("Target(0)", many, "Graveyard", "", "chosen"), fresh=True)


@first_rule(rf"choose ((?:up to {NUM} )?target [^.\"]*cards? in [^.\"]*graveyard[^.\"]*)")
def choose_card(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or " and " in m[1]:
        raise Refused(m[0])
    t.target(m[1])
    announced(t, m[1])
    return []


@rule(rf"choose target spell or permanent that's ({'|'.join(COLORS)}) or ({'|'.join(COLORS)})")
def choose_colored(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    either = "OneOf([In(Battlefield), AllOf([In(Stack), Spell])])"
    colors = ", ".join(f"Color({COLORS[c]})" for c in m.groups())
    t.targets.append(f"(what: [{either}, OneOf([{colors}])])")
    t.players.append(False)
    announced(t, "spell or permanent")
    return []


@rule(rf"choose ((?:up to (?:one|{NUM}) other|another|up to that many|up to {NUM}) target [^.\"]+)")
def choose_another(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or " and " in m[1] or re.search(r"player|opponent$", m[1]):
        raise Refused(m[0])
    if m[1].startswith("up to that many "):
        if not t.much:
            raise Refused(m[0])
        f, player = t.target_filters(m[1].removeprefix("up to that many target "), True)
        if player:
            raise Refused(m[0])
        t.targets.append(f"(what: {listing(f)}, min: N(0), max: {t.much})")
        t.players.append(False)
    else:
        t.target(m[1])
    announced(t, m[1])
    return []


# ---- Which cards ----


@more(
    "filters", r"(.+? you control) that (?:doesn't|don't) have the same name as a token you control"
)
def no_such_token(t: Text, m: re.Match[str], zone: str | None = None) -> list[str]:
    f = t.filters(m[1])
    if "Not(Token)" not in f:
        raise Refused(m[0])  # It would be one of them.
    return [*f, "Not(NameOf(All([Token, ControlledBy(You)])))"]


# ---- One for each player ----


@rule(
    r"for each opponent, goad up to one target creature that opponent controls\. (.+? where X is the total power of creatures) goaded this way"
)
def goad_each(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    does = t.effects("For each opponent, goad up to one target creature that player controls.")
    own = Text(t.cards, it=t.it, slots=t.slots)
    then = own.effects(m[1] + " you control.")
    mine = "Power(All([Type(Creature), ControlledBy(You)]))"
    if own.targets or str(then).count(mine) != 1:
        raise Refused(m[0])
    return [*does, *(e.replace(mine, "Power(Target(0))") for e in then)]
