"""Damage: what deals how much to whom, how it is divided, and what is said about it afterwards.

The other files of this family use the helpers here: `whom` for what something is done to, be it
objects, players or several of both, and `aim` for targets of every kind.
"""

from __future__ import annotations

import re
from copy import deepcopy

from mtg_cards.parse import (
    COUNTERS,
    NUM,
    SURELY,
    Refused,
    Text,
    all_of,
    listing,
    more,
    number,
    one_of,
    rule,
)

#: What a word for a number of targets means: the least, and the most.
SEVERAL = {
    "any number of": ("N(0)", "N(99)"),
    "one or two": ("N(1)", "N(2)"),
    "one, two, or three": ("N(1)", "N(3)"),
    "one or more": ("N(1)", "N(99)"),
}
HOW_MANY = rf"any number of|one or two|one, two, or three|one or more|up to {NUM}|{NUM}"
#: The players and objects that "target" can be about without naming a noun of its own.
SPECIAL = {
    "": (["AnyTarget"], True),
    "player": (["Player"], True),
    "players": (["Player"], True),
    "opponent": (["Opponent"], True),
    "opponents": (["Opponent"], True),
    "player or planeswalker": (["OneOf([Player, Type(Planeswalker)])"], True),
    "players or planeswalkers": (["OneOf([Player, Type(Planeswalker)])"], True),
    "players and/or planeswalkers": (["OneOf([Player, Type(Planeswalker)])"], True),
    "opponent or planeswalker": (["OneOf([Opponent, Type(Planeswalker)])"], True),
    "player or battle": (["OneOf([Player, Type(Battle)])"], True),
    "opponent or battle": (["OneOf([Opponent, Type(Battle)])"], True),
    "creature or player": (["OneOf([Type(Creature), Player])"], True),
    "creature, player, or planeswalker": (
        ["OneOf([Type(Creature), Player, Type(Planeswalker)])"],
        True,
    ),
    "creature or opponent": (["OneOf([Type(Creature), Opponent])"], True),
}
#: What the source of damage is called in its amount, if there may be several.
SOURCE = 'Slot("source")'


def optional(p: str) -> bool:
    return bool(re.search(r"\b(?:may|unless|instead|if|then|would)\b", p))


def either_quality(t: Text, p: str) -> list[str]:
    """ "Red or artifact": one word for each."""
    both = re.fullmatch(r"([a-z]+) (instant or sorcery)", p)
    if both and (color := t.adjective(both[1])):
        return [color, *t.noun(both[2], card=True)]  # It is said of both.
    if re.search(r"(?<!,)(?<! or) (?!or )", p):
        raise Refused(p)
    kinds = [t.adjective(w) or all_of(t.noun(w, card=True)) for w in re.split(r",? or |, ", p)]
    if len(kinds) < 2 or any(k in ("Other", "Token") for k in kinds):
        raise Refused(p)
    return [one_of(kinds)]


# ---- To whom ----


def aim(t: Text, phrase: str, divide: str | None = None) -> str:
    """Announces a target of any kind: "any other target", "up to two target creatures"."""
    p = phrase.strip()
    if m := re.fullmatch(r"any target that isn't (?:an? )?([\w-]+)", p):
        kind = "Commander" if m[1] == "commander" else all_of(t.noun(m[1]))
        t.targets.append(f"(what: [AnyTarget, Not({kind})])")
        t.players.append(True)
        return f"Target({len(t.targets) - 1})"
    p = re.sub(r"^any (other )?target$", r"\1target", p)
    p = re.sub(r"^(?:each of )", "", p)
    m = re.fullmatch(
        rf"(?:({HOW_MANY}) )?(another |other )?(?:targets?)(?: (.+))?|({HOW_MANY}) (other )?targets",
        p,
    )
    if not m:
        raise Refused(f"target {phrase!r}")
    many, other, noun = m[1] or m[4], m[2] or m[5], m[3] or ""
    if noun in SPECIAL:
        what, player = [*SPECIAL[noun][0]], SPECIAL[noun][1]
    else:
        what, player = t.target_filters(noun, plural=bool(many) and many != "one")
    if other:
        if t.targets:
            # Another than those before it. [CR 115.3]
            if len(t.targets) > 1:
                raise Refused("other than which")
            what.append("Not(Among(Target(0)))")
        elif t.it == "Host(This)":
            what.append("Not(Among(Host(This)))")
        elif t.spell or t.it not in (None, "This"):
            raise Refused("other than which")
        else:
            # No player is another object: `Other` would leave them out.
            what.append("Not(This)" if player else "Other")
    limits = ""
    if many in SEVERAL:
        least, most = SEVERAL[many]
        limits = f", min: {least}, max: {divide if divide and most == 'N(99)' else most}"
    elif many and many.startswith("up to "):
        most = t.amount(many.removeprefix("up to "))
        limits = ", min: N(0)" + (f", max: {most}" if most != "N(1)" else "")
    elif many and (n := t.amount(many)) != "N(1)":
        limits = f", min: {n}, max: {n}"
    if divide:
        limits += f", divide: {divide}"
    t.targets.append(f"(what: {listing(what)}{limits})")
    t.players.append(player)
    return f"Target({len(t.targets) - 1})"


def whom(t: Text, p: str, source: str = "This") -> str:
    """What something is dealt or done to: players, objects, or both."""
    p = p.strip()
    if p == "itself":
        if source.startswith(("All(", "Each(")):
            return SOURCE
        return source
    for read in (one_kind, both_kinds):
        before = dict(t.__dict__), [*t.targets], [*t.players]
        try:
            return read(t, p, source)
        except Refused as e:
            t.__dict__.update(before[0])
            t.targets, t.players = before[1], before[2]
            failed = e
    raise failed


def one_kind(t: Text, p: str, source: str) -> str:
    if (
        re.search(r"\btargets?$|\btarget ", p)
        and " and " not in p
        and not re.match(r"(?:each|all|every) (?!of )", p)
    ) and not re.search(r"\btarget (?:player|opponent) controls", p):
        return aim(t, p)
    if p in ("them", "they"):
        # Who they are depends on what has been said.
        found = []
        for read in (t.player, t.thing):
            try:
                found.append(read(p if read == t.thing else "that player"))
            except Refused:
                continue
        if len(found) != 1:
            raise Refused(f"who are {p!r}")
        return found[0]
    if p in ("each creature and each player", "each player and each creature"):
        return "Each([All([Type(Creature)]), Players])"
    try:
        return t.player(p)
    except Refused:
        return t.thing(p)


def both_kinds(t: Text, p: str, source: str) -> str:
    """ "Each creature and each planeswalker", "target player and each creature they control"."""
    parts = re.split(
        r",? and (?=each |all |you\b|target |up to |its |that |any )|, (?=each |all |you\b|target )",
        p,
    )
    if len(parts) < 2:
        raise Refused(f"to whom: {p!r}")
    subject = t.subject
    refs = [whom(t, part, source) for part in parts]
    t.subject = subject
    return f"Each({listing(refs)})"


@more("player", r"each other player")
def others(t: Text, m: re.Match[str]) -> str:
    """Other than you, or than the player who did what this is about."""
    try:
        who = deepcopy(t).player("that player")
    except Refused:
        if t.that_player or any(t.players):
            raise
        who = "You"
    if who not in ("You", "TriggeringPlayer"):
        raise Refused(f"other than who: {m[0]!r}")
    t.subject = f"All([Player, Not(Among({who}))])"
    return t.subject


@more("player", r"each of your opponents")
def each_opponent(t: Text, m: re.Match[str]) -> str:
    return "Opponents"


@more("player", r"each other opponent")
def other_opponents(t: Text, m: re.Match[str]) -> str:
    """Other than the opponent that this has been about."""
    return f"All([Opponent, Not(Among({t.player('that player')}))])"


@more("player", r"defending player")
def defending(t: Text, m: re.Match[str]) -> str:
    """Whom the creature that this is about attacks. [CR 508.5]"""
    about = r"attack|block|combat|ninjutsu|annihilator"
    if not re.search(about, t.cards.about, re.I):
        raise Refused("who is attacked")
    return "Defender"


@more("player", r"the attacking player|attacking player")
def attacking(t: Text, m: re.Match[str]) -> str:
    return "All([Player, ActivePlayer])"


@more("player", r"enchanted player")
def enchanted(t: Text, m: re.Match[str]) -> str:
    return "Host(This)"


@more(
    "player",
    r"(?:that|the) (creature|land|permanent|artifact|enchantment|planeswalker|spell|token|aura|equipment)'s "
    r"(controller|owner)",
)
def whose(t: Text, m: re.Match[str]) -> str:
    of = t.pronoun(f"that {m[1].lower()}")
    return f"{m[2].title()}({of})"


@more("player", r"(?:enchanted|equipped) (creature|land|permanent|artifact)'s (controller|owner)")
def whose_host(t: Text, m: re.Match[str]) -> str:
    return f"{m[2].title()}(Host(This))"


@more("player", r"that player or that planeswalker's controller")
def either_player(t: Text, m: re.Match[str]) -> str:
    """The controller of a player is that player."""
    found = [i for i, x in enumerate(t.targets) if "Player" in x or "Opponent" in x]
    if len(found) != 1 or "Planeswalker" not in t.targets[found[0]] or "max" in t.targets[found[0]]:
        raise Refused(m[0])
    return f"Controller(Target({found[0]}))"


@more("thing", r"that player or (?:that )?(?:planeswalker|permanent)|that (?:permanent or player)")
def that_either(t: Text, m: re.Match[str]) -> str:
    found = [i for i, player in enumerate(t.players) if player]
    if len(found) != 1 or len(t.targets) != 1 or "max" in t.targets[0]:
        raise Refused(m[0])
    return f"Target({found[0]})"


@more(
    "thing",
    r"(?:the )?(?:player or planeswalker|player, planeswalker, or battle) (?:it's|~ is|that creature is) attacking",
)
def what_it_attacks(t: Text, m: re.Match[str]) -> str:
    whom = f"WhomAttacked({t.pronoun('it') if '~' not in m[0] else 'This'})"
    # It can attack a battle, which is neither.
    return whom if "battle" in m[0] else f"Those({whom}, [OneOf([Player, Type(Planeswalker)])])"


@more("thing", r"(.*\btarget [^.]+?),? and ((?:up to one )?(?:other |another )?target [^.]+)")
def two_targets(t: Text, m: re.Match[str]) -> str:
    """ "Target artifact and target enchantment", for whatever is done to both."""
    refs = [t.thing(m[1]), aim(t, m[2])]
    if any(t.players):
        raise Refused(f"object {m[0]!r}")
    return f"Each({listing(refs)})"


@more(
    "filters",
    r"(.+?) (that player|target player|target opponent|defending player|its controller|they) controls?",
)
def controlled_by(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that player" if m[2] == "they" else m[2])
    return [*t.filters(m[1]), f"ControlledBy({who})"]


# ---- How much ----


def worth(t: Text, p: str, source: str) -> str:
    """The value of "its power", where "it" is what deals the damage."""
    several = source.startswith(("All(", "Each(")) or "max" in str(t.targets) and source != "This"
    it = SOURCE if several else source
    m = re.fullmatch(
        r"(?:(twice|three times|half) )?(its|their|his|her) (power|toughness|mana value)(, rounded (?:up|down))?",
        p,
    )
    if m:
        if (m[2] == "their") != several:
            raise Refused(f"whose power: {p!r}")
        if source == "This" and (t.it not in (None, "This") or t.unclear):
            raise Refused("whose power")
        v = f"{ {'power': 'Power', 'toughness': 'Toughness', 'mana value': 'ManaValue'}[m[3]] }({it})"
        if (m[1] == "half") != bool(m[4]):
            raise Refused(p)
        if m[1] == "half":
            return f"Half(of: {v}{', up: true' if m[4].endswith('up') else ''})"
        return f"Times({2 if m[1] == 'twice' else 3}, {v})" if m[1] else v
    if m := re.fullmatch(rf"the number of ({COUNTERS}) counters on it", p):
        if source == "This" and t.it not in (None, "This") or several:
            raise Refused("on what")
        return f'Counters("{m[1]}", {it})'
    if source != "This" and re.search(r"\b(?:it|its|their|them)\b", p):
        raise Refused(f"whose: {p!r}")
    if source == "This" and re.search(r"\bits? ", p) and t.it != "This":
        # "It" could be this as well as what the ability is about.
        raise Refused("whose power")
    return t.value(p)


def quantity(t: Text, p: str) -> str:
    """The number before "damage"."""
    if m := re.fullmatch(r"(twice|three times) (that much|X)", p):
        return f"Times({2 if m[1] == 'twice' else 3}, {t.amount(m[2])})"
    if m := re.fullmatch(r"half (that much|X)(?:, rounded (up|down))", p):
        return f"Half(of: {t.amount(m[1])}{', up: true' if m[2] == 'up' else ''})"
    if m := re.fullmatch(rf"({NUM}) times X", p):
        return f"Times({number(m[1])[2:-1]}, {t.x()})"
    if m := re.fullmatch(r"X plus (\d+)|(\d+) plus X", p):
        return f"Sum([{t.x()}, N({m[1] or m[2]})])"
    return t.amount(p)


QUANTITY = (
    r"(?:(?:twice|three times) (?:that much|X)|(?:four|five|six|ten) times X|X plus \d+|\d+ plus X|"
    rf"{NUM})"
)


def dealer(t: Text, p: str) -> str:
    """What deals the damage."""
    if p == "~" or p == "it" and t.it == "This" and not any(not x for x in t.players):
        return "This"
    if re.search(r"\btarget\b", p):
        found = (
            aim(t, re.sub(r"^each of ", "", p))
            if not re.match("(?:each|all) (?!of)", p)
            else t.thing(p)
        )
        if t.players and t.players[-1]:
            raise Refused(f"what deals damage: {p!r}")
        return found
    return t.thing(p)


def deal(t: Text, source: str, rest: str) -> list[str]:
    """What comes after "deals"."""
    by = "" if source == "This" else f"source: {source}, "

    def out(to: str, amount: str) -> str:
        return f"Damage({by}to: {to}, amount: {amount})"

    if m := re.fullmatch(rf"({QUANTITY}) damage divided as you choose among (.+)", rest):
        n = quantity(t, m[1])
        return [out(aim(t, m[2], divide=n), "Divided")]
    if m := re.fullmatch(
        rf"({QUANTITY}) damage divided evenly, rounded down, among (any number of targets)", rest
    ):
        # Among those that are still legal as it resolves: nobody divides it. [CR 107.1a, 608.2b]
        n, to = quantity(t, m[1]), aim(t, m[2])
        return [out(to, f"Quotient({n}, Count({to}))")]
    if m := re.fullmatch(
        r"X damage divided evenly, rounded down, among (all creatures target opponent controls)",
        rest,
    ):
        n, to = quantity(t, "X"), whom(t, m[1].replace("all creatures", "each creature"), source)
        return [out(to, f"Quotient({n}, Count({to}))")]
    if m := re.fullmatch(rf"({QUANTITY}) damage to (.+?) for each (.+)", rest):
        if m[1] in ("X", "that much"):
            raise Refused(rest)
        to = whom(t, m[2], source)
        if "other " in m[3] and (t.targets or t.it not in (None, "This")):
            raise Refused("other than which")
        each, n = t.each(m[3]), quantity(t, m[1])
        return [out(to, each if n == "N(1)" else f"Times({n[2:-1]}, {each})")]
    # Several of these: "3 damage to any target and 1 damage to you".
    parts = re.split(rf",? and (?={QUANTITY} damage to )|, (?={QUANTITY} damage to )", rest)
    if len(parts) > 1:
        return [e for part in parts for e in deal(t, source, part)]
    if m := re.fullmatch(rf"({QUANTITY}) damage to (.+)", rest):
        n = quantity(t, m[1])
        return [out(whom(t, m[2], source), n)]
    if m := re.fullmatch(r"damage to (.+?) equal to (.+)", rest):
        to = whom(t, m[1], source)
        return [out(to, worth(t, m[2], source))]
    if rest.startswith("damage equal to "):
        value = rest.removeprefix("damage equal to ")
        failed = Refused(f"damage {rest!r}")
        for at in re.finditer(r" to (?!be )", value):
            before = dict(t.__dict__), [*t.targets], [*t.players]
            try:
                amount = worth(t, value[: at.start()], source)
                return [out(whom(t, value[at.end() :], source), amount)]
            except Refused as e:
                failed = e
                t.__dict__.update(before[0])
                t.targets, t.players = before[1], before[2]
        raise failed
    raise Refused(f"damage {rest!r}")


@rule(r"([^.\"]+?) deals? ([^.\"]*\bdamage\b[^.\"]*)")
def deals(t: Text, m: re.Match[str]) -> list[str]:
    if optional(m[0]):
        raise Refused(m[0])
    source = dealer(t, m[1])
    return deal(t, source, m[2])


@rule(r"you may have ([^.\"]+?) (deal|fight) ([^.\"]+)")
def may_have(t: Text, m: re.Match[str]) -> list[str]:
    return [f"May(then: {listing(t.clause(f'{m[1]} {m[2]}s {m[3]}'))})"]


# ---- What is said about it afterwards ----


def noted(t: Text, effects: list[str]) -> tuple[list[str], str]:
    """These effects, remembering what they dealt damage to, and the filter for that."""
    if not effects[-1].startswith("Damage("):
        raise Refused("what was dealt damage")
    out, slots = [], []
    for f in effects:
        if f.startswith("Damage("):
            if "dealt:" in f:
                raise Refused("what was dealt damage")
            slots.append(t.new_slot())
            f = f'{f[:-1]}, dealt: "{slots[-1]}")'
        elif "Damage(" in f:
            raise Refused("what was dealt damage")
        out.append(f)
    return out, one_of([f'Among(Slot("{s}"))' for s in slots])


def exile_instead(what: list[str]) -> str:
    return (
        f"Rules(rules: [Replace(would: Move(what: {listing(what)}, from: Battlefield, "
        "to: Graveyard), does: [To(zone: Exile)])])"
    )


KIND = {"creature": ["Type(Creature)"], "permanent": [], "planeswalker": ["Type(Planeswalker)"],
        "creature or planeswalker": ["OneOf([Type(Creature), Type(Planeswalker)])"]}  # fmt: skip
KINDS = "|".join(sorted(KIND, key=len, reverse=True))


@rule(
    rf"((?s:.+))\. If (?:a|that|the) ({KINDS}) dealt damage this way would (?:die|be put into a graveyard) this turn, exile (?:it|that \w+) instead"
)
def burnt(t: Text, m: re.Match[str]) -> list[str]:
    first, these = noted(t, t.clause(m[1]))
    return [*first, exile_instead([*KIND[m[2]], these])]


@rule(rf"((?s:.+))\. A ({KINDS}) dealt damage this way can't be regenerated this turn")
def burnt_for_good(t: Text, m: re.Match[str]) -> list[str]:
    first, these = noted(t, t.clause(m[1]))
    what = listing([*KIND[m[2]], these])
    return [*first, f"Rules(rules: [Cant(what: BeRegenerated({what}))])"]


@rule(
    r"if (that creature|that permanent|it|that planeswalker|that creature or planeswalker) "
    r"would die this turn, exile it instead"
)
def dies_now(t: Text, m: re.Match[str]) -> list[str]:
    p = "that creature" if " or " in m[1] or "planeswalker" in m[1] else m[1]
    return [exile_instead([f"Among({t.thing(p)})"])]


@rule(r"(.+?) can't be regenerated this turn")
def not_again(t: Text, m: re.Match[str]) -> list[str]:
    what = whom(t, m[1])
    found = re.fullmatch(r"All\((\[.*\])\)", what)
    return [
        f"Rules(rules: [Cant(what: BeRegenerated({found[1] if found else f'[Among({what})]'}))])"
    ]


@rule(
    r"((?s:.+))\. (?:It|They|That \w+|Those \w+|The creature|A \w+ destroyed this way|(?:Creatures|Permanents) destroyed this way) can't be regenerated"
)
def for_good(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(m[1])
    if len(re.findall(r"\bDestroy\(", str(found))) != 1 or "Delayed(" in str(found):
        raise Refused(m[0])
    # Perhaps it is done only if something is so, or not paid.
    return [f.replace("Destroy(", "DestroyForGood(", 1) for f in found]


@rule(r"([^.]+) and the damage can't be prevented")
@rule(r"((?s:.+))\. (?:The|This) damage can't be prevented")
def sure(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(m[1])
    if not t.spell or not found[-1].startswith("Damage(to: "):
        raise Refused(m[0])
    return [SURELY, *found]


@rule(r"damage can't be prevented this turn")
def sure_now(t: Text, m: re.Match[str]) -> list[str]:
    return ["Rules(rules: [Cant(what: PreventDamage())])"]


@rule(
    r"((?s:.+))\. Excess damage is dealt to that (?:creature|permanent|planeswalker)'s controller instead"
)
def excess(t: Text, m: re.Match[str]) -> list[str]:
    *before, last = t.clause(m[1])
    to = re.search(r"\bto: (Target\(\d+\)), amount", last)
    if not last.startswith("Damage(") or not to:
        raise Refused(m[0])
    return [*before, f"{last[:-1]}, excess_to: Some(Controller({to[1]})))"]
