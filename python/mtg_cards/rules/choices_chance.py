"""Flipping coins and rolling dice. What later sentences ask about is in `Text.notes`."""

import re

from mtg_cards.parse import NUM, Parser, Refused, Text, line_rule, listing, more, rule

SIDES = {"four": 4, "six": 6, "eight": 8, "ten": 10, "twelve": 12, "twenty": 20}
DIE = r"(?:d(\d+)|(four|six|eight|ten|twelve|twenty)-sided (?:die|dice))"


# ---- Coins ----


@rule(rf"(?:you )?flip (a coin|{NUM} coins)( until you lose a flip)?")
def flip(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 705.1]"""
    if "flip" in t.notes:
        raise Refused("another flip")
    sides = bool(re.search(r"\bcomes? up (?:heads|tails)\b", t.cards.about))
    if sides and re.search(
        r"\b(?:wins?|loses?|won|lost) (?:the|a|both|that|this) flips?\b", t.cards.about
    ):
        raise Refused("whether somebody calls it")
    n = "N(1)" if m[1] == "a coin" else t.amount(m[1].partition(" ")[0])
    many = "" if n == "N(1)" else f"count: {n}, "
    until = "until_lost: true, " if m[2] else ""
    t.notes["flip"] = "many" if m[2] else n
    t.notes["heads" if sides else "called"] = "yes"
    how = "uncalled: true, " if sides else ""
    return [f'FlipCoin({many}{until}{how}slot: "flip")']


@more("condition", r"you (win|lose) the flip")
@more("condition", r"(?:it|the coin) comes up (heads|tails)")
def flipped(t: Text, m: re.Match[str]) -> str:
    kind = "heads" if m[1] in ("heads", "tails") else "called"
    if t.notes.get("flip") != "N(1)" or kind not in t.notes:
        raise Refused("which flip")
    return f'Compare(Stored("flip"), {"Ge, N(1)" if m[1] in ("win", "heads") else "Eq, N(0)"})'


@more(
    "condition", rf"you (?:won|win) ({NUM}|both|all)(?: or more)? (?:of the )?flips(?: this way)?"
)
def flips_won(t: Text, m: re.Match[str]) -> str:
    many = t.notes.get("flip")
    if many is None or "called" not in t.notes or m[1] in ("both", "all"):
        raise Refused("which flips")
    return f'Compare(Stored("flip"), {"Ge" if "or more" in m[0] else "Eq"}, {t.amount(m[1])})'


@more("each", r"(?:flip you (won|win|lost|lose)|(?:coin )?(heads|tails))")
def each_flip(t: Text, m: re.Match[str]) -> str:
    many = t.notes.get("flip")
    if many is None or ("heads" if m[2] else "called") not in t.notes:
        raise Refused("which flips")
    if m[1] in ("won", "win") or m[2] == "heads":
        return 'Stored("flip")'
    if many == "many":
        raise Refused("how many are lost")
    return f'Sum([{many}, Times(-1, Stored("flip"))])'


@rule(r"you may (flip a coin\. .+)")
def may_flip(t: Text, m: re.Match[str]) -> list[str]:
    """All of the rest is about the coin."""
    if any(
        not re.match(r"(?:Flip|If you (?:win|lose) the flip)", s, re.I) for s in sentences(m[1])
    ):
        raise Refused(m[0])
    return [f"May(then: {listing(t.effects(m[1] + '.'))})"]


def sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.\"]) ", text)


@rule(r"when you (win|lose) the flip, (.+)")
def when_won(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 603.12]"""
    if t.targets or ". When you" in m[2]:
        raise Refused(m[0])
    cond = t.condition(f"you {m[1]} the flip")
    body = reflexive(t, m[2])
    return [f"If(cond: {cond}, then: [Reflexive(body: {body})])"]


def reflexive(t: Text, text: str) -> str:
    """What happens in an ability of its own, which knows what this one is about."""
    own = Text(t.cards, it=t.it, that_player=t.that_player, moved=t.moved, unclear=t.unclear)
    own.notes = dict(t.notes)
    return own.body(text + ".")


@rule(r"for each ([^.,]+), ((?:draw|create|put|you (?:draw|gain|lose|create|get)|~ deals) [^.]+)")
def for_each(t: Text, m: re.Match[str]) -> list[str]:
    """ "For each flip you win, draw a card": the other way round it is said more often."""
    if not re.fullmatch(r"flip you (?:won|win|lost|lose)|.+ vote", m[1]) or "where X" in m[2]:
        raise Refused(m[0])
    return t.clause(f"{m[2]} for each {m[1]}")


@line_rule(r"If you would flip a coin, instead flip two coins and ignore one\.")
def two_coins(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Replace(would: FlipCoin(who: You), does: [TwoCoins])"]


@line_rule(
    r"The first time you flip one or more coins each turn, those coins come up heads and you win "
    r"those flips\."
)
def first_heads(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Replace(would: FlipCoin(who: You, first: true), does: [Heads])"]


# ---- Dice ----


@rule(rf"(?:you )?roll (an?|{NUM}) {DIE}(?: and add (.+))?")
def roll(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 706.1, 706.2]"""
    if "roll" in t.notes:
        raise Refused("another roll")
    n = "N(1)" if m[1] in ("a", "an") else t.amount(m[1])
    t.notes["roll"] = "one" if n == "N(1)" else n
    if m[4] and n != "N(1)":
        raise Refused(m[0])
    plus = f"plus: {t.value(m[4])}, " if m[4] else ""
    many = f"count: {n}, " if n != "N(1)" else ""
    return [f'RollDice(sides: {m[2] or SIDES[m[3]]}, {many}{plus}slot: "roll")']


@more("value", r"the (result|total of (?:those|the) results|total)(?: (minus|plus) (\d+))?")
def result(t: Text, m: re.Match[str]) -> str:
    many = t.notes.get("roll")
    if many is None or (many == "one") != (m[1] == "result"):
        raise Refused(m[0])
    if m[2]:
        return f'Sum([Stored("roll"), N({"-" if m[2] == "minus" else ""}{m[3]})])'
    return 'Stored("roll")'


@more("condition", r"the result is (\d+)(?: or (less|lower|greater|higher))?")
@more("condition", r"you roll(?:ed)? an? (\d+)(?: or (less|lower|greater|higher))?")
def result_is(t: Text, m: re.Match[str]) -> str:
    if t.notes.get("roll") != "one":
        raise Refused("which result")
    how = {None: "Eq", "less": "Le", "lower": "Le", "greater": "Ge", "higher": "Ge"}[m[2]]
    return f'Compare(Stored("roll"), {how}, N({m[1]}))'


@more("condition", r"the result is (equal to|less than|greater than|equal to or less than) (.+)")
def result_against(t: Text, m: re.Match[str]) -> str:
    if t.notes.get("roll") != "one":
        raise Refused("which result")
    how = {"equal to": "Eq", "less than": "Lt", "greater than": "Gt"}.get(m[1], "Le")
    return f'Compare(Stored("roll"), {how}, {t.value(m[2])})'


@rule(r"when you do, (.+?)(?:, where X is the result)?")
def when_rolled(t: Text, m: re.Match[str]) -> list[str]:
    """After "roll a d20", which is always done."""
    if t.notes.get("roll") != "one" or t.targets or not t.begun:
        raise Refused("when you do what")
    own = Text(t.cards, it=t.it, that_player=t.that_player, moved=t.moved, unclear=t.unclear)
    x = m[0].endswith(", where X is the result")
    own.has_x, own.notes = x, {} if x else dict(t.notes)
    body = own.body(m[1] + ".")
    if bool(re.search(r"\bX\b", body)) != x:
        raise Refused("X")
    return [f"Reflexive(body: {body}{', x: Stored("roll")' if x else ''})"]


@rule(r"(you create .+)")
def you_create(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(m[1].removeprefix("you "))


@rule(r"(draw|mill|scry|surveil) (?:a number of )?cards equal to (.+)")
def as_many(t: Text, m: re.Match[str]) -> list[str]:
    # First who does it: a player in the amount isn't the one who draws.
    [found] = t.clause(
        f"{m[1]} two{' cards' if m[1] in ('draw', 'mill') else ''}".replace(
            "scry two", "scry 2"
        ).replace("surveil two", "surveil 2")
    )
    if found.count("N(2)") != 1:
        raise Refused(m[0])
    n = t.value(m[2])
    return [found.replace("N(2)", n)]


@more("event", r"you roll (?:a die|(one or more) dice)")
def rolls(t: Text, m: re.Match[str]) -> str:
    t.together, t.much = bool(m[1]), "TriggeringAmount"
    return "Rolls(who: You)"


@more("event", r"you roll an? (\d+)")
def rolls_this(t: Text, m: re.Match[str]) -> str:
    return f"Rolls(who: You, result: {m[1]})"


@line_rule(
    r"If you would roll one or more dice, instead roll that many dice plus one and ignore the "
    r"lowest roll\."
)
def extra_die(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Replace(would: RollDice(who: You), does: [ExtraDie])"]


@line_rule(
    r"After you roll a die, you may ([^.]+)\. If you do, increase or decrease the result by 1\."
    r"( Do this only once each turn\.)?"
)
def after_roll(p: Parser, m: re.Match[str]) -> list[str]:
    paid, zone = Text(p).cost(m[1][:1].upper() + m[1][1:])
    if zone != "Battlefield":
        raise Refused(m[0])
    return [f"AfterRoll(cost: {listing(paid)}{', once: true' if m[2] else ''})"]


#: "Roll two d8 and choose one result", with what is said of that one and of the other.
@rule(rf"roll two {DIE} and choose one result")
def choose_result(t: Text, m: re.Match[str]) -> list[str]:
    if "roll" in t.notes:
        raise Refused("another roll")
    t.notes["roll"] = "chosen"

    def keep(one: int, other: int) -> str:
        return listing(
            f'Remember(slot: "{slot}", value: Stored("roll {n}"))'
            for slot, n in (("that result", one), ("other result", other))
        )

    return [
        f'RollDice(sides: {m[1] or SIDES[m[2]]}, count: N(2), slot: "roll")',
        'ChooseWord(from: Named(["first result", "second result"]), slot: "which")',
        f'If(cond: Chose("which", "first result"), then: {keep(1, 2)}, or_else: {keep(2, 1)})',
    ]


@more("value", r"(that|the other) result")
def one_result(t: Text, m: re.Match[str]) -> str:
    if t.notes.get("roll") != "chosen":
        raise Refused("which result")
    return f'Stored("{m[1].removeprefix("the ")} result")'
