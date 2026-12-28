"""Named mechanics: dungeons, the monarch and the initiative, energy, the Ring, Attractions, day and
night, and keyword actions that `parse.py` knows only the plainest wording of.

What somebody else than you does is said the same way, and read by the rules about persons.
"""

import re

from ..parse import AFTER, NUM, Refused, Text, listing, more, number, rule

ENERGY = r"\{E\}"

# ---- Dungeons, the monarch, the initiative ----


@rule(r"(?:you )?venture into the dungeon")
def venture(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.49]"""
    return ["Venture()"]


@rule(r"(?:you )?take the initiative")
def initiative(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 726.1]"""
    return ["Take(who: You, title: Initiative)"]


@rule(r"(target player|target opponent|that player) becomes the monarch")
def another_monarch(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 725.1]"""
    return [f"Take(who: {t.player(m[1])}, title: Monarch)"]


# ---- Energy ----


@rule(rf"(?:you )?get (?:({NUM}) {ENERGY}|((?:{ENERGY})+))(?: for each (.+))?")
def get_energy(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 107.14]"""
    if t.subject not in (None, "You"):
        raise Refused(m[0])  # "Each player draws a card and gets".
    if m[3]:
        if m[1] or m[2].count("E") != 1:
            raise Refused(m[0])
        n = t.each(m[3])
    else:
        n = t.amount(m[1]) if m[1] else number(str(m[2].count("E")))
    return [energy(n)]


def energy(n: str) -> str:
    return f'PutCounters(kind: "energy"{"" if n == "N(1)" else f", count: {n}"}, on: You)'


@more("value", rf"the (?:amount|number) of {ENERGY} you have")
def energy_there(t: Text, m: re.Match[str]) -> str:
    return 'Counters("energy", You)'


PAID = 'Stored("paid energy")'
#: To pay nothing is the same as not to pay, so that is what it is from the start.
PAY = [
    'Remember(slot: "paid energy", value: N(0))',
    'MayPay(cost: [Energy(X)], choose_x: true, then: [Remember(slot: "paid energy", value: X)])',
]


def paying(t: Text) -> list[str]:
    if "energy" in t.notes:
        raise Refused("another payment")
    t.notes["energy"] = "unclear" if t.unclear else "paid"
    return [*PAY]


@rule(rf"(?:you may )?pay any amount of {ENERGY}")
def pay_energy(t: Text, m: re.Match[str]) -> list[str]:
    """What follows is about how much it was."""
    return paying(t)


def that_much(t: Text, clause: str, found: list[str]) -> None:
    if found == PAY:
        t.much = PAID
        t.unclear = t.notes["energy"] == "unclear"  # It brings up nothing else.


AFTER.append(that_much)


@more("value", rf"(?:the amount of )?{ENERGY} paid this way")
@more("each", rf"{ENERGY} paid this way")
def energy_paid(t: Text, m: re.Match[str]) -> str:
    if "energy" not in t.notes:
        raise Refused(m[0])
    return PAID


@rule(rf"you may pay (?:any amount of|one or more) {ENERGY}\. (If|When) you do, (.+)")
def if_energy(t: Text, m: re.Match[str]) -> list[str]:
    if t.has_x:
        raise Refused(m[0])
    out = paying(t)
    return [*out, f"If(cond: Compare({PAID}, Ge, N(1)), then: {then(t, m[1], m[2])})"]


def then(t: Text, word: str, text: str) -> str:
    """What comes after "if you do" or "when you do". [CR 603.12]"""
    if word == "If":
        t.much = PAID
        return listing(t.effects(text + "."))
    if t.targets:
        raise Refused(f"what it is about: {text!r}")
    own = Text(t.cards, it=t.it, that_player=t.that_player, unclear=t.unclear)
    own.notes, own.much = dict(t.notes), PAID
    return f"[Reflexive(body: {own.body(text + '.')})]"


@rule(rf"you may pay an amount of {ENERGY} equal to ([^.]+)\. If you do, (.+)")
def pay_as_much(t: Text, m: re.Match[str]) -> list[str]:
    cost = f"Energy({t.value(m[1])})"
    return [f"MayPay(cost: [{cost}], then: {listing(t.effects(m[2] + '.'))})"]


# ---- Attractions ----


@rule(rf"open ({NUM}) Attractions?")
def open_attraction(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.51]"""
    n = number(m[1])
    if not re.fullmatch(r"N\([1-3]\)", n):
        raise Refused(m[0])
    return ["Act(act: OpenAttraction)"] * int(n[2])


@rule(r"roll to visit your Attractions")
def roll_to_visit(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.52]"""
    return ["Act(act: RollToVisit)"]


def visits(t: Text, m: re.Match[str]) -> str:
    return "Does(act: Visit, who: You)"


@more("value", r"the number of Attractions you've visited this turn")
def visited(t: Text, m: re.Match[str]) -> str:
    return "Visited(You)"


# ---- The Ring ----


@more("condition", r"(?:~|it) is(n't)? your Ring-bearer")
def is_bearer(t: Text, m: re.Match[str]) -> str:
    """[CR 701.54e]"""
    found = "Is(This, [Designated(RingBearer), ControlledBy(You)])"
    return f"Not({found})" if m[1] else found


@more("thing", r"your Ring-bearer")
def the_bearer(t: Text, m: re.Match[str]) -> str:
    return "All([Designated(RingBearer), ControlledBy(You)])"


@more("condition", rf"the Ring has tempted you ({NUM}) or more times this game")
def times_tempted(t: Text, m: re.Match[str]) -> str:
    return f"Compare(TimesTempted(You), Ge, {number(m[1])})"


@more("event", r"the Ring tempts you")
def tempts(t: Text, m: re.Match[str]) -> str:
    t.notes["bearer"] = "Triggering"
    return "Does(act: Tempt, who: You)"


@more("condition", r"you chose a creature other than ~ as your Ring-bearer")
def chose_another(t: Text, m: re.Match[str]) -> str:
    if "bearer" not in t.notes:
        raise Refused(m[0])
    return "Is(Triggering, [Not(This)])"


# ---- Several times, and as much as something is ----


@rule(rf"(incubate) ({NUM}) (twice|three times)")
@rule(r"(manifest dread|venture into the dungeon)() (twice|three times)")
def again(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[1]} {m[2]}".strip()) * {"twice": 2, "three times": 3}[m[3]]


@rule(r"discover again for the same value")
def discover_again(t: Text, m: re.Match[str]) -> list[str]:
    if "Does(act: Discover, who: You)" not in t.when:
        raise Refused(m[0])
    return ["Act(act: Discover, count: TriggeringAmount)"]


# ---- What becomes of permanents and cards ----


@rule(r"(.+?) (?:is|are) no longer suspected")
def cleared(t: Text, m: re.Match[str]) -> list[str]:
    return [f"NoLonger(what: {t.thing(m[1])}, is: Suspected)"]


@rule(r"(?:it's|(.+?) (?:is|are)) goaded for the rest of the game")
def goaded_for_good(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.15a]"""
    return [f"Lasting(what: {t.thing(m[1] or 'it')}, does: [Goaded], until: Forever)"]


@rule(r"you may (forage|collect evidence \w+)")
def may_do(t: Text, m: re.Match[str]) -> list[str]:
    """What these are is always a cost, and something else triggers from it. [CR 701.59, 701.61]"""
    cost, _ = t.cost(m[1][:1].upper() + m[1][1:])
    if re.search(r"\bX\b", str(cost)):
        raise Refused(m[0])
    return [f"MayPay(cost: {listing(cost)})"]


# ---- Targets that are only chosen, and what is done to them later ----


@rule(rf"choose ((?:up to {NUM} |{NUM} |any number of )?target .+)")
def choose_targets(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or " and target" in m[1]:
        raise Refused(m[0])
    if n := re.fullmatch(rf"(any number of|{NUM}) target (opponent|player)s", m[1]):
        few, most = ("0", "99") if n[1] == "any number of" else (number(n[1])[2:-1],) * 2
        t.targets.append(f"(what: [{n[2].title()}], min: N({few}), max: N({most}))")
        t.players.append(True)
        return []
    t.target(m[1])
    if t.players[0] and re.search(r" or |planeswalker", m[1]):
        raise Refused(m[0])
    t.last = {"Target(0)"}
    t.notes["chosen target"] = m[1]
    return []


@more(
    "thing",
    r"(?:each of )?(?:the (?:chosen )?|those )(creature|permanent|card|spell|artifact|land)(s)?",
)
def the_chosen(t: Text, m: re.Match[str]) -> str:
    said = t.notes.get("chosen target", "")
    if t.gone or len(t.targets) != 1 or not re.search(rf"\b{m[1]}s?\b", said):
        raise Refused(m[0])
    if bool(m[2]) != ("max" in t.targets[0]):
        raise Refused(m[0])
    return "Target(0)"


@more("filters", r"(.+) those (opponent|player)s control")
def of_the_chosen(t: Text, m: re.Match[str]) -> list[str]:
    if len(t.targets) != 1 or f"[{m[2].title()}]" not in t.targets[0] or "max" not in t.targets[0]:
        raise Refused(m[0])
    return [*t.filters(m[1]), "ControlledBy(Target(0))"]


THEIRS = (
    r"that (?:player|opponent) controls|they control|(?:from|in) (?:that player's|their) graveyard"
)


@rule(rf"for each (opponent|player), ([^.]*?\btarget [^.]+?) ({THEIRS})( [^.]+)?")
def one_for_each(t: Text, m: re.Match[str]) -> list[str]:
    """As many targets for each of these players: all of them are the same `Target`. [CR 608.2f]"""
    rest = m[4] or ""
    if t.targets or re.search(r"\b(?:that (?:player|opponent)|they|their|unless)\b", m[2] + rest):
        raise Refused(m[0])
    theirs = "an opponent" if m[1] == "opponent" else "a player"
    if "graveyard" in m[3]:
        whose = f" {m[3][: m[3].index(' ')]} {theirs}'s graveyard" if "opp" in theirs else (
            f" {m[3][: m[3].index(' ')]} a graveyard")  # fmt: skip
    else:
        whose = f" {theirs} controls" if "opp" in theirs else ""
    found = t.clause(f"{m[2]}{whose}{rest}")
    if len(t.targets) != 1 or t.players[0] or "max" in t.targets[0]:
        raise Refused(m[0])
    who = "Opponents" if m[1] == "opponent" else "Players"
    # With a maximum it is known that there can be several of them.
    t.targets[0] = f"{t.targets[0][:-1]}, max: N(1), each: {who})"
    return found
