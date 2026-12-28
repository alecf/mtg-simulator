"""What is said about modes besides their number: which can be chosen, by whom, and what is said around
them. [CR 700.2]
"""

import re

from ..parse import (
    HOW_MANY,
    MODAL,
    MODE_NAME,
    NUM,
    Refused,
    Text,
    number,
    rule,
)
from .coins_and_dice import reflexive

AGAIN = " You may choose the same mode more than once."


# ---- How many, and which ----


def which(t: Text, head: str, there: int) -> str | None:
    if m := re.fullmatch(r"You may (choose .+)", head):
        if t.spell:
            raise Refused(head)
        return "optional: true, " + t.how_many_modes(m[1][0].upper() + m[1][1:], there)
    if m := re.fullmatch(r"(.+?[.—]) ?Each mode must target a different player\.", head):
        return "other_players: true, " + t.how_many_modes(m[1], there)
    if m := re.fullmatch(r"Choose one that hasn't been chosen( this turn)?(?: —|\.)", head):
        return f"fresh: {'Turn' if m[1] else 'Ever'}, "
    if re.fullmatch(r"Choose one at random(?: —|\.)", head):
        return "random: true, "
    if m := re.fullmatch(r"Choose up to that many(?: —|\.)", head):
        if "that many" not in t.notes:
            raise Refused(head)
        return f"number: (N(0), {t.notes['that many']}), "
    m = re.fullmatch(r"Choose (up to )?X(?:, where X is (.+?))?(?: —|\.)", head.replace(AGAIN, ""))
    if m:
        most = t.value(m[2]) if m[2] else t.x()
        if most == "X" and not t.when:
            # The modes are chosen before X is, so there would be none.
            raise Refused(head)
        repeat = "repeat: true, " if AGAIN in head else ""
        return f"number: ({'N(0)' if m[1] else most}, {most}), {repeat}"
    return None


def more_if(t: Text, head: str, there: int) -> str | None:
    """It is asked as they are chosen: with the spell, or as the ability goes on the stack.
    [CR 601.2b, 603.3c]"""
    m = re.fullmatch(
        r"Choose one\. If (.+?)(?: as you cast this spell)?, "
        r"(you may choose both|you may choose two|choose both|choose one or more) instead\.",
        head,
    )
    if not m:
        return None
    most = there if m[2].endswith("more") else 2
    if "both" in m[2] and there != 2 or most > there:
        raise Refused(f"modes {head!r}")
    least = "min: 2, " if m[2] == "choose both" else ""
    return f"if_so: (cond: {t.condition(m[1])}, {least}max: {most}), "


HOW_MANY.extend([which, more_if])


# ---- Modes of another ability ----

#: The modes that a clause stands for, which can only be one line.
WAITING: list[tuple[str, list[str]]] = []


@rule(r"choose from modes (\d+)( with that many)?")
def from_modes(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused("modes beside other targets")
    head, options = WAITING[int(m[1])]
    if m[2]:
        t.notes["that many"] = "X"
    return [f"MODES{t.modal(head, options)}SEDOM"]


@rule(
    rf"you may pay ((?:\{{[^}}]+\}})+) up to ({NUM}) times\. "
    r"When (?:you pay this cost one or more times|you do), (choose from modes \d+)"
)
def pays_for_modes(t: Text, m: re.Match[str]) -> list[str]:
    body = reflexive(t, f"{m[3]} with that many")
    return [
        f'MayPay(cost: [Mana("{m[1]}")], any_number: true, max_x: {number(m[2])}, '
        f"then: [Reflexive(body: {body}, x: X)])"
    ]


def modes_later(t: Text, head: str, options: list[str]) -> str | None:
    """ "[Something]. When you do, choose one —": the modes are those of the other ability, chosen as
    it goes on the stack. [CR 603.3c, 603.12]"""
    m = re.fullmatch(r"(.+\. When [^.]+?), (choose [^.]+(?: —|\.)[^—]*)", head)
    if not m:
        return None
    WAITING.append((m[2][0].upper() + m[2][1:], options))
    body = t.body(f"{m[1]}, choose from modes {len(WAITING) - 1}.")
    if body.count("(effects: [MODES(") != 1 or body.count("MODES") != 1:
        raise Refused(head)
    return body.replace("(effects: [MODES", "").replace("SEDOM])", "")


# ---- What is said of each of them ----

ONE = r"(?:one|one that hasn't been chosen(?: this turn)?|one at random)"


def each_also(t: Text, head: str, options: list[str]) -> str | None:
    """ "Choose one and you lose 2 life —": that is done with whichever it is."""
    if not (m := re.fullmatch(rf"(Choose {ONE}) and ([^.]+?)(?: —|\.)", head)):
        return None
    also = m[2][0].upper() + m[2][1:]
    return t.modal(m[1] + " —", [f"{also}. {re.sub(MODE_NAME, '', o)}" for o in options])


SMALL = r"(\d+/\d+) ((?:(?:white|blue|black|red|green|colorless)(?: and )?)*) ?([A-Z][\w ]+?) with (.+?)\.?"


def parts_of_a_token(t: Text, head: str, options: list[str]) -> str | None:
    m = re.fullmatch(
        rf"(Choose {ONE})\. Create an? ([a-z ]+? )?creature token with those characteristics\.",
        head,
    )
    if not m:
        return None
    out = []
    for o in options:
        if not (n := re.fullmatch(SMALL, o)) or bool(m[2]) == bool(n[2]):
            raise Refused(o)
        end = "" if n[4].endswith('"') else "."
        out.append(f"Create a {n[1]} {m[2] or n[2] + ' '}{n[3]} creature token with {n[4]}{end}")
    return t.modal(m[1] + " —", out)


def parts_of_a_sentence(t: Text, head: str, options: list[str]) -> str | None:
    if m := re.fullmatch(r"(Choose [^.]+)\. Return those cards from your graveyard to your hand\.", head):  # fmt: skip
        if not all(re.fullmatch(r"Target [\w ]+ card\.", o) for o in options):
            raise Refused(head)
        mine = [
            f"Return {o[0].lower()}{o[1:-1]} from your graveyard to your hand." for o in options
        ]
        return t.modal(m[1] + " —", mine)
    if head == (
        "Choose one. Until end of turn, target creature you control has that base power and "
        "toughness, becomes that creature type, and gains that ability."
    ):
        out = []
        for o in options:
            if not (n := re.fullmatch(r"(\d+/\d+) ([A-Z]\w+) with ([a-z ]+)\.", o)):
                raise Refused(o)
            out.append(
                "Until end of turn, target creature you control has base power and toughness "
                f"{n[1]}, becomes a {n[2]}, and gains {n[3]}."
            )
        return t.modal("Choose one —", out)
    return None


MODAL.extend([modes_later, each_also, parts_of_a_token, parts_of_a_sentence])
