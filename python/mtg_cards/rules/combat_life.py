"""Life totals, winning and losing the game, turns and steps that are added or skipped, and what
would be destroyed. [CR 104, 119, 500.7, 614.10, 701.19]"""

from __future__ import annotations

import re

from ..parse import DURATIONS, LASTS, NUM, Parser, Refused, Text, line_rule, listing, more, rule
from .combat import QUANTITY, quantity

#: Refs that can be more than one player, for each of whom it can be another number.
SEVERAL = re.compile(r"(?:Players|Opponents|Each\(|All\()")
THEIRS = re.compile(r"\b(?:they|their|that player|that player's)\b")
WHO = r"(?:[^.,\"]*?\b)?(?:you|they|players?|opponents?|controller|owner)"


def one(t: Text, p: str) -> str:
    """A single player."""
    who = t.player(p)
    if SEVERAL.match(who) or who.startswith("Target(") and "max" in t.targets[int(who[7:-1])]:
        raise Refused(f"one player: {p!r}")
    return who


def of_whom(t: Text, p: str) -> str:
    """The player of "your", "target opponent's"."""
    if p == "your":
        return "You"
    if p == "their":
        return t.player("that player")
    if not p.endswith(("'s", "s'")):
        raise Refused(f"whose {p!r}")
    return t.player(p[:-2] if p.endswith("'s") else p[:-1])


WHOSE = r"(?:your|their|[^.,\"]*?(?:player|opponent|controller|owner)'s)"


# ---- Gaining and losing life ----


@rule(rf"({WHO}) (gain|lose)s? ({QUANTITY}|two times X) life")
def some_life(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    n = quantity(t, m[3].replace("two times", "twice"))
    return [f"{m[2].title()}Life(who: {who}, amount: {n})"]


@rule(rf"({WHO}) loses? half (?:your|their) life, rounded (up|down)")
def half_life(t: Text, m: re.Match[str]) -> list[str]:
    who = one(t, m[1])
    up = ", up: true" if m[2] == "up" else ""
    return [f"LoseLife(who: {who}, amount: Half(of: Life({who}){up}))"]


@rule(r"((?s:.+?))(?:\. |, then | and )([^.\"]*\b(?:the|1) life lost this way[^.\"]*)")
def life_lost(t: Text, m: re.Match[str]) -> list[str]:
    """Something about how much it was, all together."""
    *before, last = t.clause(m[1])
    if not last.startswith("LoseLife(") or "slot:" in last or any("Life(" in e for e in before):
        raise Refused(m[0])
    slot = t.new_slot()
    t.much = f'Stored("{slot}")'
    rest = re.sub(r"\blife equal to the life lost this way", "that much life", m[2])
    rest = re.sub(
        r"\ba (\S+ counter) on (.+) for each 1 life lost this way", r"that many \1s on \2", rest
    )
    if "lost this way" in rest:
        raise Refused(m[0])
    return [*before, f'{last[:-1]}, slot: "{slot}")', *t.clause(rest)]


# ---- Life totals ----


def total(t: Text, p: str, who: str) -> str:
    """What a life total becomes."""
    if re.fullmatch(NUM, p):
        return t.amount(p)
    p = p.removeprefix("equal to ")
    if m := re.fullmatch(r"(half )?(your|their) starting life total(?:, rounded (up|down))?", p):
        if bool(m[1]) != bool(m[3]) or m[2] == "your" and who != "You":
            raise Refused(p)
        # All players of a game start with the same.
        return (
            f"Half(of: StartingLife{', up: true' if m[3] == 'up' else ''})"
            if m[1]
            else "StartingLife"
        )
    if m := re.fullmatch(r"the (highest|lowest) life total among all players", p):
        return f"{m[1].title().replace('Lowest', 'Lowest')}(Life, Players)"
    if SEVERAL.match(who) and THEIRS.search(p):
        raise Refused(f"another number for each player: {p!r}")
    return t.value(p)


@rule(rf"({WHOSE}) life total becomes ([^.\"]+)")
@rule(r"have (your) life total become ([^.\"]+)")
def new_total(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 119.5]"""
    who = of_whom(t, m[1])
    return [f"SetLife(who: {who}, to: {total(t, m[2], who)})"]


@rule(rf"double ({WHOSE}) life total")
def twice_the_total(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.10d]"""
    who = of_whom(t, m[1])
    if SEVERAL.match(who):
        raise Refused(m[0])
    return [f"SetLife(who: {who}, to: Times(2, Life({who})))"]


@rule(r"exchange life totals with (target opponent|target player|that player)")
def swap_totals(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 119.7, 119.8]"""
    return [f"ExchangeLife(Each([You, {t.player(m[1])}]))"]


@rule(r"(?:have )?two target players exchange life totals")
def others_swap(t: Text, m: re.Match[str]) -> list[str]:
    return [f"ExchangeLife({t.target('two target players')})"]


@rule(rf"exchange ({WHOSE}) life total with (~|its|this creature)(?:'s)? (power|toughness)")
def swap_numbers(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.12g]"""
    if m[2] == "its" and t.it != "This":
        raise Refused(m[0])
    return [f"ExchangeNumbers(Life({of_whom(t, m[1])}), {m[3].title()}(This))"]


# ---- What players can't do, or have happen ----

CANT = {
    "gain life": ["GainLife"],
    "lose life": ["LoseLife"],
    "lose the game": ["LoseGame"],
    "win the game": ["WinGame"],
    "lose the game or win the game": ["LoseGame", "WinGame"],
    "win or lose the game": ["LoseGame", "WinGame"],
}
SAY = (
    rf"(?:{WHO} can't (?:{'|'.join(CANT)})|{WHOSE} life total can't change|"
    rf"{WHO} don't lose the game for having 0 or less life)"
)


def cannot(t: Text, p: str) -> list[str]:
    p = p[:1].lower() + p[1:]
    if m := re.fullmatch(rf"({WHOSE}) life total can't change", p):
        who = of_whom(t, m[1])
        # It can be neither gained nor lost. [CR 119.7, 119.8]
        return [f"Cant(what: GainLife({who}))", f"Cant(what: LoseLife({who}))"]
    if m := re.fullmatch(r"(.+) don't lose the game for having 0 or less life", p):
        return [f"Cant(what: LoseForLife({t.player(m[1])}))"]
    m = re.fullmatch(rf"(.+) can't ({'|'.join(CANT)})", p)
    if not m:
        raise Refused(p)
    who = t.player(m[1])
    return [f"Cant(what: {what}({who}))" for what in CANT[m[2]]]


@more("static", rf"((?i:{SAY}))(?: and ({SAY}))?\.")
def always_cannot(p: Parser, m: re.Match[str]) -> list[str]:
    said = [e for part in (m[1], m[2]) if part for e in cannot(Text(p, it="This"), part)]
    if "Target(" in str(said) or "Triggering" in str(said):
        raise Refused(m[0])
    return said


@rule(rf"({SAY}) (this turn|for the rest of the game)")
def cannot_for_now(t: Text, m: re.Match[str]) -> list[str]:
    end = "" if m[2] == "this turn" else ", until: Forever"
    return [f"Rules(rules: {listing(cannot(t, m[1]))}{end})"]


@rule(rf"({LASTS}), ({SAY})(?:,? and ([^\"]+))?")
def cannot_until(t: Text, m: re.Match[str]) -> list[str]:
    if not m[3] and re.search(rf"{re.escape(m[2])},? and ", t.cards.about):
        raise Refused("what comes after it is for that time as well")
    until = DURATIONS[m[1].lower()]
    end = "" if until == "EndOfTurn" else f", until: {until}"
    now = f"Rules(rules: {listing(cannot(t, m[2]))}{end})"
    return [now, *(t.clause(f"{m[1]}, {m[3]}") if m[3] else [])]


# ---- What happens to life instead ----


@more(
    "static",
    rf"If ({WHO}) would (gain|lose) life(?: (during your turn)| while ([^.,]+))?, (?:instead )?(?:that player|you|they) "
    r"(gain|lose|draw)s? (that much|twice that much|that much life plus \d+|no|that many)(?: (?:life|cards))?"
    r"(?: instead)?\.",
)
def other_life(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 614.1a]"""
    return life_instead(p, m[1], m[2], "TurnOf(You)" if m[3] else m[4], m[5], m[6])


@more("static", r"If (you) would (gain) life, draw that many cards instead\.")
def cards_for_life(p: Parser, m: re.Match[str]) -> list[str]:
    return life_instead(p, m[1], m[2], None, "draw", "that many")


def life_instead(p: Parser, who: str, what: str, cond: str | None, then: str, n: str) -> list[str]:
    t = Text(p, it="This")
    ref = t.player({"a player": "each player", "an opponent": "each opponent"}.get(who, who))
    only = ""
    if cond:
        only = f", only_if: {cond if cond == 'TurnOf(You)' else t.condition(cond)}"
    if then == what:
        if n == "no":
            does = "Do([])"
        elif plus := re.fullmatch(r"that much life plus (\d+)", n):
            does = f"Amount(Sum([TriggeringAmount, N({plus[1]})]))"
        elif n == "twice that much":
            does = "Amount(Times(2, TriggeringAmount))"
        else:
            raise Refused(n)
    else:
        whom = "You" if ref == "You" else "TriggeringPlayer"
        if then == "draw" and n == "that many":
            does = f"Do([Draw(who: {whom}, count: TriggeringAmount)])"
        elif n == "that much" and then != "draw":
            does = f"Do([{then.title()}Life(who: {whom}, amount: TriggeringAmount)])"
        else:
            raise Refused(n)
    return [f"Replace(would: {what.title()}Life(who: {ref}){only}, does: [{does}])"]


# ---- The end of the game ----


@rule(rf"({WHO}) (win|lose)s? the game")
def game_over(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 104.2b, 104.3e]"""
    who = t.player(m[1])
    if m[2] == "win" and SEVERAL.match(who):
        raise Refused(m[0])
    return [f"{m[2].title()}Game({who})"]


@more("static", r"If you would lose the game, instead ([^\"]+)\.")
def not_over(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 614.1a, 704.7]"""
    t = Text(p, it="This")
    effects = t.effects(m[1])
    if t.targets:
        raise Refused(m[0])
    return [f"Replace(would: LoseGame(who: You), does: [Do({listing(effects)})])"]


# ---- More turns, and fewer ----


@rule(
    rf"(?:({WHO}) )?takes? (?:an extra turn|({NUM}) extra turns) after this one(?:\. Skip the (untap|upkeep|draw) step of that turn)?"
)
def extra_turn(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 500.7]"""
    if m[2] == "X":
        raise Refused(m[0])
    parts = []
    who = t.player(m[1]) if m[1] else "You"
    if SEVERAL.match(who):
        raise Refused(m[0])
    if who != "You":
        parts.append(f"who: {who}")
    if m[2]:
        parts.append(f"count: {t.amount(m[2])}")
    if m[3]:
        parts.append(f"skips: [{m[3].title()}]")
    return [f"ExtraTurn({', '.join(parts)})"]


PART = r"(?:(?:untap|upkeep|draw|end) step|combat phase|turn)"


def begins(part: str, who: str) -> str:
    """This part of a turn of theirs, as something that would happen."""
    if part == "turn":
        return f"Turn(who: {who})"
    word, kind = part.split()
    return f"{kind.title()}({kind}: {word.title()}, whose: {who})"


@line_rule(
    rf"(?:Skip your|(Players|Each player|Your opponents|Each opponent) skips? their) ({PART})s?\."
)
def never_begins(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 614.10]"""
    if m[2] == "turn":
        raise Refused(m[0])
    who = "You" if not m[1] else Text(p).player(m[1])
    return [f"Replace(would: {begins(m[2], who)}, does: [Do([])])"]


@rule(rf"(?:({WHO}) )?skips? (?:your|their) next (?:(two|three) )?({PART})s?( this turn)?")
def skips_next(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 614.10a]"""
    who = t.player(m[1]) if m[1] else "You"
    # Each player skips one of their own.
    refs = {"Players": None, "Opponents": None}.keys() & {who}
    if refs or SEVERAL.match(who):
        each, who, much = f"each: {who}, ", 'Slot("it")', ""
    else:
        each, much = "", ""
    skip = f"Replace(would: {begins(m[3], who)}, next: Time, does: [Do([])])"
    times = {None: 1, "two": 2, "three": 3}[m[2]]
    end = "" if m[4] else ", until: Forever"
    return [f"Rules({each}{much}rules: {listing([skip] * times)}{end})"]


# ---- What would be destroyed ----


@more("static", r"If ~ would be destroyed, regenerate it\.")
def always_back(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 701.19c]"""
    return ["Replace(would: Destroy(what: [This]), does: [Regenerate])"]


@more("static", r"~ can't be regenerated\.")
def never_back(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Cant(what: BeRegenerated([This]))"]
