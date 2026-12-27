"""Effects that prevent, change or redirect damage. [CR 609.7, 614.9, 615]

What would happen is read by `would` whatever order it is told in: "combat damage that would be
dealt this turn to you by creatures" and "all combat damage creatures would deal to you this turn"
are the same event. What happens instead is read by `instead`.
"""

from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import dataclass, field

from mtg_cards.parse import (
    COLORS,
    NUM,
    Parser,
    Refused,
    Text,
    all_of,
    both,
    listing,
    more,
    number,
    one_of,
    rule,
)

from .combat import aim, either_quality, whom

PREVENTED = 'Stored("prevented")'


@dataclass
class Event:
    """Damage that would be dealt, as filters for what deals it and what it is dealt to."""

    by: list[str] = field(default_factory=list)
    to: list[str] = field(default_factory=list)
    combat: bool | None = None
    #: What has to be chosen first.
    before: list[str] = field(default_factory=list)
    #: How long this counts, if it says so.
    until: str | None = None
    #: All that is dealt at once is one event: "if damage would be dealt to".
    whole: bool = False
    #: Told by an ability that works for as long as its permanent is there.
    static: bool = False
    #: How much it has to be for this: "would deal 4 or more damage".
    limit: str = ""
    #: Whether what deals it is the subject: "it" is that, then.
    active: bool = False

    def ron(self) -> str:
        parts = []
        if self.by:
            parts.append(f"by: {listing(self.by)}")
        if self.to:
            parts.append(f"to: {listing(self.to)}")
        if self.combat is not None:
            parts.append(f"combat: {str(self.combat).lower()}")
        if self.whole:
            parts.append("whole: true")
        return f"Damage({', '.join(parts)})"


# ---- What deals it, and what it is dealt to ----

HOST = r"(?:enchanted|equipped) creature"


def adjectives(t: Text, p: str) -> list[str]:
    """ "Red", "artifact", "black or red", "instant or sorcery", of a source."""
    if not p:
        return []
    if re.search(r"\b(?:attacking|blocking|tapped|other|another|token)\b", p):
        raise Refused(f"source {p!r}")
    try:
        return t.noun(p, card=True)
    except Refused:
        pass
    # "Red instant or sorcery", "red or artifact".
    m = re.fullmatch(rf"({'|'.join(COLORS)}) ((?!or\b)[a-z]+(?: or [a-z]+)*)", p)
    if m:
        return [f"Color({COLORS[m[1]]})", *t.noun(m[2], card=True)]
    return either_quality(t, p)


def source(t: Text, p: str, e: Event) -> list[str]:
    """What deals damage, as filters."""
    if p in ("a source", "any source", "sources"):
        return []
    if m := re.fullmatch(r"(~|itself)", p):
        return ["This"]
    if re.fullmatch(HOST, p):
        return host(t, e)
    if re.fullmatch(r"it|that (?:creature|permanent)", p):
        return [f"Among({t.thing(p)})"]
    if m := re.fullmatch(
        r"an? (?:(.+) )?source of your choice"
        r"(?: of (the chosen color)| that shares a color with (the exiled card))?",
        p,
    ):
        what = adjectives(t, m[1]) if m[1] else []
        if m[2]:
            what.append(chosen_color(t))
        if m[3]:
            what.append(f"SharesColor({t.thing(m[3])})")
        slot = t.new_slot()
        only = f"what: {listing(what)}, " if what else ""
        e.before.append(f'ChooseSource({only}slot: "{slot}")')
        # It has to be like that still as it deals the damage. [CR 609.7b]
        return [f'Among(Slot("{slot}"))', *what]
    if m := re.fullmatch(r"an? ([^,]*?creature) of your choice( with [a-z]+)?", p):
        what, slot = t.filters(m[1] + (m[2] or "")), t.new_slot()
        e.before.append(f'ChooseSource(what: {listing(what)}, slot: "{slot}")')
        return [f'Among(Slot("{slot}"))', *what]
    if m := re.fullmatch(r"sources of the color of your choice", p):
        slot = "color"
        e.before.append(f'ChooseWord(from: Any(Color), slot: "{slot}")')
        return [f'Chosen("{slot}")']
    if m := re.fullmatch(
        r"(?:an? |any )?(another |other )?(?:(.+?) )?sources?"
        r"(?: (you control|you don't control|an opponent controls|your opponents control))?"
        r"(?: of (the (?:last )?chosen (?:color|type)))?",
        p,
    ):
        what = adjectives(t, m[2]) if m[2] else []
        if m[1]:
            what.append("Other")
        what += {
            "you control": ["ControlledBy(You)"], "you don't control": ["Not(ControlledBy(You))"],
            "an opponent controls": ["ControlledBy(Opponents)"],
            "your opponents control": ["ControlledBy(Opponents)"],
        }.get(m[3], [])  # fmt: skip
        if m[4] and m[4].endswith("type"):
            if not re.search(r"\bchoose a creature type\b", t.cards.about, re.I):
                raise Refused("which type")
            what.append('Chosen("type")')
        elif m[4]:
            what.append(chosen_color(t))
        return what
    m = re.fullmatch(
        r"(?:an? )?(?:(.+) )?spells?(?: (you control|an opponent controls))?"
        r"(?: of (the chosen color)| that targets? (~|it))?",
        p,
    )
    if m and not p.startswith("target"):
        what = adjectives(t, m[1]) if m[1] else []
        if m[3]:
            what.append(chosen_color(t))
        if m[4]:
            if m[4] == "it" and e.to != ["This"]:
                raise Refused(p)
            what.append("Targets([This])")
        whose = {
            "you control": ["ControlledBy(You)"],
            "an opponent controls": ["ControlledBy(Opponents)"],
        }
        return ["In(Stack)", "Spell", *what, *whose.get(m[2], [])]
    if re.search(r"\btarget (?:player|opponent) controls$", p):
        return t.filters(p)
    two = re.split(r" or (?=an? )", p)
    if len(two) == 2 and "target" not in p:
        # "A red instant or sorcery spell you control or a red planeswalker you control".
        return [one_of([all_of(source(t, x, e)) for x in two])]
    if m := re.fullmatch(r"(.+) other than (target .+)", p):
        return [*t.filters(m[1]), f"Not(Among({aim(t, m[2])}))"]
    if re.search(r"\btarget\b", p):
        return [f"Among({aim(t, p)})"]
    p = re.sub(r"^(?:an?|each|all) ", "", p)
    if re.match(r"(?:another|other) ", p) and (t.spell or t.it not in (None, "This") or t.targets):
        raise Refused("other than which")
    return t.filters(p)


def chosen_color(t: Text) -> str:
    if not re.search(r"\bchoose a color\b", t.cards.about, re.I):
        raise Refused("which color")
    return 'Chosen("color")'


ANYBODY = {
    "a player": ["Player"], "players": ["Player"], "player": ["Player"], "opponent": ["Opponent"], "one or more players": ["Player"],
    "an opponent": ["Opponent"], "opponents": ["Opponent"], "each opponent": ["Opponent"],
}  # fmt: skip


def host(t: Text, e: Event) -> list[str]:
    """What this is attached to as this resolves, though it may have been sacrificed for it."""
    if e.static:
        return ["Among(Host(This))"]
    slot = t.new_slot()
    e.before.append(f'Note(what: Host(This), slot: "{slot}")')
    return [f'Among(Slot("{slot}"))']


def victim(t: Text, p: str, e: Event) -> list[str]:
    """What damage would be dealt to, as filters."""
    p = re.sub(r"^(?:to )", "", p.strip())
    if p in ("a permanent or player", "a player or permanent", "any target or player"):
        return []
    if found := ANYBODY.get(p):
        return list(found)
    if p in ("~", "itself"):
        return ["This"]
    if m := re.fullmatch(r"the chosen player( or a permanent they control)?", p):
        who = t.player("the chosen player")
        theirs = f"Among(All([ControlledBy({who})]))"
        return [one_of([f"Among({who})", theirs]) if m[1] else f"Among({who})"]
    if re.search(r"\btarget\b", p):
        return [f"Among({whom(t, p)})"]
    if re.fullmatch(HOST, p):
        return host(t, e)
    if p in ("you", "it", "that creature", "that permanent", "that player", "them", "enchanted player",
             "those creatures", "that permanent or player"):  # fmt: skip
        return [f"Among({whom(t, p)})"]
    parts = re.split(r", and/or | and/or |, and |, or | and | or |, ", p)
    if len(parts) > 1 and any(x in ANYBODY or x in ("you", "~", "that player") for x in parts):
        out = []
        for part in parts:
            f = victim(t, part, e)
            if not f:
                raise Refused(p)
            # A player is nothing that "you control" could be said of.
            person = f[0] in ("Player", "Opponent", "This") or f[0].startswith("Among(")
            out.append(f[0] if person and len(f) == 1 else f"Among(All({listing(f)}))")
        return [one_of(out)]
    p = re.sub(r"^(?:an?|each|all) ", "", p)
    if re.match(r"(?:another|other) ", p) and (t.spell or t.it not in (None, "This") or t.targets):
        raise Refused("other than which")
    return t.filters(p)


NOW = {"this turn": "EndOfTurn", "this combat": "EndOfCombat"}


def would(t: Text, p: str, static: bool = False) -> Event:
    """ "[Combat] damage that would be dealt [to] [by]", or "[what] would deal"."""
    e = Event(static=static)
    times = re.findall(r" this (?:turn|combat)\b", p)
    past = re.search(
        r"\b(?:dealt damage|entered|attacked|(?<!target )blocked|died)\b[^,]* this turn", p
    )
    # Of what is always so, the turn belongs to "that entered this turn".
    if len(times) > 1 or past and not static:
        raise Refused(f"when: {p!r}")
    if times and not past:
        e.until = NOW[times[0].strip()]
        p = p.replace(times[0], "", 1)
    if re.search(r"\bduring\b", p):
        raise Refused(p)

    if m := re.search(r" would deal (\d+) or (more|less) (?=damage\b)", p):
        e.limit = f"Compare(TriggeringAmount, {'Ge' if m[2] == 'more' else 'Le'}, N({m[1]}))"
        p = p.replace(m[0], " would deal ", 1)

    def kind(word: str | None) -> None:
        e.combat = {"combat ": True, "noncombat ": False}.get(word or "")

    ways: list[tuple[str | None, str | None]] = []
    if m := re.fullmatch(r"(combat |noncombat )?damage (that )?would be dealt(?: (.+))?", p):
        kind(m[1])
        # "If damage would be dealt to" is about all that is dealt at once.
        e.whole = not m[2]
        rest = m[3] or ""
        if not rest:
            return e
        if rest.startswith("by "):
            whole = rest.removeprefix("by ")
            ways = [(whole, None)]
            ways += [(whole[: x.start()], whole[x.end() :]) for x in re.finditer(" to ", whole)]
        elif rest.startswith("to "):
            whole = rest.removeprefix("to ")
            ways = [(None, whole)]
            ways += [(whole[x.end() :], whole[: x.start()]) for x in re.finditer(" by ", whole)]
    elif m := re.fullmatch(r"(combat |noncombat )?damage (that )?(.+?) would deal(?: to (.+))?", p):
        kind(m[1])
        # "Damage that creatures would deal" is about any, "damage that creature would deal" isn't.
        one = m[2] and re.fullmatch(r"(?:creature|permanent|source|spell|artifact)", m[3])
        ways = [(f"that {m[3]}" if one else m[3], m[4])]
    elif m := re.fullmatch(
        r"(.+?) would (?:deal|be dealt) (combat |noncombat )?damage(?: to (.+))?", p
    ):
        kind(m[2])
        if "would be dealt" in p:
            if m[3]:
                raise Refused(p)
            ways, e.whole = [(None, m[1])], True
        else:
            ways, e.active = [(m[1], m[3])], True
    failed = Refused(f"damage {p!r}")
    for by, to in ways:
        state, event = deepcopy(t), deepcopy(e)
        try:
            # What is a target is announced in the order of the text.
            first = p.find(by or "\0") < p.find(to or "\0")
            if by and first:
                event.by = source(state, by, event)
            if to:
                event.to = victim(state, to, event)
            if by and not first:
                event.by = source(state, by, event)
            if re.fullmatch(HOST, to or "") and re.match(r"another ", by or ""):
                # Another than the one that this is attached to.
                event.by = [f"Not({event.to[0]})" if f == "Other" else f for f in event.by]
        except Refused as why:
            failed = why
            continue
        t.__dict__.update(state.__dict__)
        return event
    raise failed


# ---- What happens instead ----


def instead(t: Text, p: str) -> list[str]:
    """What happens to the damage: "prevent that damage", "it deals double that damage instead"."""
    much = "TriggeringAmount"
    if p in ("prevent that damage", "that damage is prevented"):
        return ["Prevent(None)"]
    if m := re.fullmatch(rf"prevent ({NUM}) of that damage", p):
        return [f"Prevent({number(m[1]) if m[1] != 'X' else t.x()})"]
    if m := re.fullmatch(rf"prevent all but ({NUM}) of that damage", p):
        return [f"Prevent(Sum([{much}, N(-{number(m[1])[2:-1]})]))"]
    if m := re.fullmatch(r"prevent half that damage, rounded (up|down)", p):
        return [f"Prevent(Half(of: {much}{', up: true' if m[1] == 'up' else ''}))"]
    if m := re.fullmatch(
        rf"prevent ({NUM}) damage that (?:spell|source|creature) would deal to that permanent or player",
        p,
    ):
        return [f"Prevent({number(m[1])})"]
    p = re.sub(r"^instead ([^.]+)$", r"\1 instead", p)
    if "damage's source" in t.notes and re.fullmatch(
        r"(?:it|that (?:source|spell|creature)) deals that damage to its controller instead", p
    ):
        return ["Redirect(Controller(Triggering))"]
    whom_ = (
        r"(?: to (?:that|the) (?:\w+)(?: or (?:that )?\w+)?| to you| to it| to ~|"
        r" to (?:equipped|enchanted) creature)?"
    )
    who = r"(?:it|that source|that creature|~|the source)"
    if m := re.fullmatch(
        rf"{who} deals (double|triple|twice) that(?: much)? damage{whom_} instead", p
    ):
        return [f"Amount(Times({3 if m[1] == 'triple' else 2}, {much}))"]
    if m := re.fullmatch(rf"{who} deals (\d+) damage{whom_} instead", p):
        return [f"Amount(N({m[1]}))"]
    if m := re.fullmatch(
        r"that source deals that much damage to you and ~ deals that much damage to that source's controller instead",
        p,
    ):
        return ["Also([Damage(to: Controller(Triggering), amount: TriggeringAmount)])"]
    if m := re.fullmatch(rf"{who} deals that much damage (plus|minus) ({NUM}){whom_} instead", p):
        n = t.x() if m[2] == "X" else number(m[2])
        if m[1] == "minus":
            n = f"N(-{n[2:-1]})" if n != "X" else "Times(-1, X)"
        return [f"Amount(Sum([{much}, {n}]))"]
    if m := re.fullmatch(
        rf"{who} deals that much damage plus an amount of damage equal to ([^.]+?) instead", p
    ):
        return [f"Amount(Sum([{much}, {t.value(m[1])}]))"]
    if m := re.fullmatch(rf"{who} deals half that damage, rounded (up|down),{whom_} instead", p):
        return [f"Amount(Half(of: {much}{', up: true' if m[1] == 'up' else ''}))"]
    if m := re.fullmatch(
        r"(?:that damage is dealt to|is dealt to|(?:it|that source|that creature|~) deals that damage to) (.+?) instead",
        p,
    ):
        return [f"Redirect({elsewhere(t, m[1], True)})"]
    raise Refused(f"instead {p!r}")


def elsewhere(t: Text, p: str, caused: bool = False) -> str:
    """What it is dealt to instead. `caused` if this is told after the event."""
    if caused:
        if p == "that source's controller":
            return "Controller(Triggering)"
        if p == "itself":
            return "Triggering"
        if re.search(r"\bits\b", p):
            raise Refused("whose")
    if p == "its owner" and t.it in (None, "This"):
        return "Owner(This)"
    return whom(t, p)


def also(t: Text, p: str) -> list[str]:
    """What happens with the damage that was prevented: "you gain that much life". [CR 615.5]"""
    state = deepcopy(t)
    state.much = PREVENTED
    state.begun = True
    state.notes["damage"] = "prevented"
    p = p[:1].lower() + p[1:]
    if m := re.fullmatch(r"when damage is prevented this way, (.+)", p):
        # It triggers as that is done, and has targets of its own. [CR 603.12]
        own = Text(t.cards, it="This" if "~" in m[1] else None)
        own.much, own.notes = PREVENTED, {"damage": "prevented"}
        body = own.body(m[1] + ".")
        if re.search(r"\bX\b", body):
            raise Refused(p)
        # Numbers that are kept don't go along, but X does. If none is prevented, it isn't done.
        # [CR 615.12]
        body = body.replace(PREVENTED, "X")
        does = f"Reflexive(body: {body}, x: {PREVENTED})"
        return [f"If(cond: Compare({PREVENTED}, Ge, N(1)), then: [{does}])"]
    p = re.sub(r"^if damage is prevented this way, ", "", p)
    if re.match(r"(?:when|if|at) (?!damage from )", p):
        raise Refused(p)
    if m := re.fullmatch(
        r"(?:if|whenever) damage from an? ([^.,]+?) is prevented this way(?: this turn)?, ([^.]+)",
        p,
    ):
        what = source(t, f"a {m[1]}", Event())
        if not what or "Target" in str(what):
            raise Refused(p)
        then = also(t, m[2])
        return [f"If(cond: Is(Triggering, {listing(what)}), then: {listing(then)})"]
    p = p.replace("life equal to the damage prevented this way", "that much life")
    p = re.sub(r"\bcards equal to the damage prevented this way", "that many cards", p)
    p = re.sub(
        r"\bcards from the top of your library equal to the damage prevented this way",
        "that many cards from the top of your library",
        p,
    )
    p = re.sub(
        r"^exile a card from your graveyard for each 1 damage prevented this way$",
        "exile that many cards from your graveyard",
        p,
    )
    p = re.sub(r"^for each 1 damage prevented this way, (create an? .+)", r"\1 for each of it", p)
    p = re.sub(r"^(create an? .+) for each 1 damage prevented this way$", r"\1 for each of it", p)
    if m := re.fullmatch(
        r"for each 1 damage prevented this way, put an? ([^ ]+) counter on (.+)", p
    ) or re.fullmatch(r"put an? ([^ ]+) counter on (.+) for each 1 damage prevented this way", p):
        p = f"put that many {m[1]} counters on {m[2]}"
    if "this way" in p:
        raise Refused(p)
    found = state.effects(p + ".")
    t.targets, t.players, t.slots = state.targets, state.players, state.slots
    t.used_x |= state.used_x
    return found


@more("each", r"of it")
def each_of_it(t: Text, m: re.Match[str]) -> str:
    """Of the damage that was prevented."""
    if t.much != PREVENTED:
        raise Refused(m[0])
    return PREVENTED


@more("player", r"(?:that|the) source's controller")
def whose_source(t: Text, m: re.Match[str]) -> str:
    if "damage" not in t.notes:
        raise Refused(m[0])
    return "Controller(Triggering)"


@rule(r"mill twice that many cards")
def mill_twice(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Mill(who: You, count: Times(2, {t.amount('that many')}))"]


def cause(t: Text, e: Event) -> Text:
    """What "it" and "that player" are in what happens instead: they are about the event."""
    out = deepcopy(t)
    # For damage, `Triggering` is its source.
    out.it = "This" if e.to == ["This"] else "TriggeringOther" if e.to else None
    out.that_other, out.unclear = None, False
    if out.it == "TriggeringOther" and out.targets and out.known_as.get("it", "") != "This":
        out.known_as = {**out.known_as, "it": out.it}
    if e.to and e.to[0] in ("Player", "Opponent"):
        out.that_player = "TriggeringPlayer"
    if e.active:
        out.notes["damage's source"] = "said"
    return out


def shield(e: Event, does: list[str], next_: str = "", only: str = "") -> list[str]:
    if e.limit:
        if only or next_:
            raise Refused("how much")
        only = f", only_if: {e.limit}"
    return [
        *e.before,
        f"Rules(rules: [Replace(would: {e.ron()}{only}{next_}, does: {listing(does)})]"
        f"{'' if e.until == 'EndOfTurn' else f', until: {e.until}'})",
    ]


# ---- For a time ----

TAIL = (
    r"(?:\. ((?:You gain life|(?:If|When) damage is prevented this way|For each 1 damage|Put an?|Exile cards from|"
    r"(?:If|Whenever) damage from an? [^.,]+? is prevented this way|"
    r"(?:The|That) source's controller)\b[^.]+))?"
)


def lasting(t: Text, e: Event, until: str | None) -> None:
    """Settles how long it is, which has to be said exactly once."""
    if until:
        if e.until:
            raise Refused("how long")
        e.until = until
    if not e.until:
        raise Refused("how long")


UNTIL = {
    "until end of turn": "EndOfTurn", "until your next turn": "NextTurn(You)",
    "until end of combat": "EndOfCombat",
}  # fmt: skip
WHILE = "|".join(UNTIL)


def both_ways(p: str) -> list[str]:
    """ "To and dealt by that creature" is about two kinds of events."""
    if m := re.fullmatch(r"(.*\bdealt) (?:to and dealt by|by and dealt to|to and) (.+)", p):
        return [f"{m[1]} to {m[2]}", f"{m[1]} by {m[2]}"]
    return [p]


@rule(rf"(?:({WHILE}), )?prevent all ([^.]*?damage [^.]+?)(?: ({WHILE}))?{TAIL}")
def prevent_all(t: Text, m: re.Match[str]) -> list[str]:
    ways = both_ways(m[2])
    if len(ways) > 1 and m[4]:
        raise Refused(m[0])
    out = []
    for i, p in enumerate(ways):
        if i and "target" in p:
            # It is the same one, not another.
            p = re.sub(r"\bby (?:up to \w+ )?target .*?(?= this turn|$)", "by it", p)
            e = would(same_target(t), p)
        else:
            e = would(t, p)
        lasting(t, e, UNTIL.get(m[1] or m[3]))
        does = ["Prevent(None)"]
        if m[4]:
            does.append(f"Also({listing(also(t, m[4]))})")
        out += shield(e, does)
    if len(out) == 2 and all(x.startswith("Rules(rules: [") for x in out):
        # One effect with two rules.
        end = "" if "], until: " not in out[0] else out[0][out[0].rindex("], until: ") + 1 : -1]
        first, second = (x.removeprefix("Rules(rules: [")[: -len(end) - 2] for x in out)
        return [f"Rules(rules: [{first}, {second}]{end})"]
    return out


def same_target(t: Text) -> Text:
    """In what follows, "it" is the last target."""
    n = len(t.targets) - 1
    out = deepcopy(t)
    out.it, out.targets, out.players, out.unclear = f"Target({n})", [], [], False
    return out


@rule(rf"prevent the next ({NUM}) ([^.]*?damage [^.]+?){TAIL}")
def prevent_next(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[1])
    if " divided " in m[2] or " and each " in m[2]:
        raise Refused(m[0])  # Each of them has its own, too.
    e = would(t, m[2])
    lasting(t, e, None)
    does = ["Prevent(None)"]
    if m[3]:
        does.append(f"Also({listing(also(t, m[3]))})")
    if " to each " in m[2] or " and each other " in m[2]:
        # Each has its own. [CR 615.7]
        what, e.to = f"All({listing(e.to)})", ['Among(Slot("it"))']
        if any(x in str(does) + str(e.before) for x in ('Slot("it")', 'slot: "it"')):
            raise Refused("two kinds of it")
        return [
            shield(e, does, f", next: Damage({n})")[0].replace("Rules(", f"Rules(each: {what}, ", 1)
        ]
    return shield(e, does, f", next: Damage({n})")


@rule(rf"the next time ([^.,]+ would [^.,]+), ([^.,]+(?:, rounded (?:up|down))?){TAIL}")
def next_time(t: Text, m: re.Match[str]) -> list[str]:
    e = would(t, m[1])
    lasting(t, e, None)
    c = cause(t, e)
    c.targets, c.players = t.targets, t.players
    found = instead(c, m[2])
    t.targets, t.players = c.targets, c.players
    if m[3]:
        if not found[0].startswith("Prevent("):
            raise Refused(m[0])
        found.append(f"Also({listing(also(t, m[3]))})")
    return shield(e, found, ", next: Time")


@rule(
    rf"(?:({WHILE}), )?(?:the next ({NUM})|all) ([^.]*?damage [^.]+?) (is dealt to [^.]+? instead)"
)
def redirected(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount(m[2]) if m[2] else None
    e = would(t, m[3])
    lasting(t, e, UNTIL.get(m[1]))
    if e.to == ["This"] and "its owner" in m[4]:
        return shield(e, ["Redirect(Owner(This))"], f", next: Damage({n})" if n else "")
    does = [f"Redirect({elsewhere(t, m[4][len('is dealt to ') : -len(' instead')])})"]
    return shield(e, does, f", next: Damage({n})" if n else "")


@rule(rf"(?:({WHILE}), )?if ([^.,]+ would (?:deal|be dealt)\b[^.,]*), ([^.]+)")
def changed(t: Text, m: re.Match[str]) -> list[str]:
    e = would(t, m[2])
    lasting(t, e, UNTIL.get(m[1]))
    return shield(e, whatever(t, e, m[3]))


def whatever(t: Text, e: Event, p: str) -> list[str]:
    """What happens instead, and what else: "prevent that damage and draw that many cards"."""
    c = cause(t, e)
    try:
        return instead(c, p)
    except Refused:
        if m := re.fullmatch(r"(prevent that damage)(?:, then |,? and |, |\. )(.+)", p):
            found = [*instead(c, m[1]), f"Also({listing(also(c, m[2]))})"]
        elif m := re.fullmatch(
            r"((?!it |that (?!player ))[a-z][^.]+) instead|instead (?!it )([^.]+)", p
        ):
            c.much = "TriggeringAmount"
            found = [f"Do({listing(c.effects((m[1] or m[2]) + '.'))})"]
        else:
            raise
        if c.targets != t.targets:
            raise Refused("a target of something that isn't announced") from None
        return found


# ---- As long as it is there ----


def only_if(p: Parser, said: str | None) -> str:
    return f", only_if: {Text(p, it='This').condition(said)}" if said else ""


COND = r"(?:As long as ([^.,]+), |(During your turn), )?"


def condition(p: Parser, m: re.Match[str]) -> str:
    return ", only_if: TurnOf(You)" if m[2] else only_if(p, m[1])


@more("static", rf"{COND}[Pp]revent all ([^.]*?damage [^.]+?)( during your turn)?\.")
def always_prevented(p: Parser, m: re.Match[str]) -> list[str]:
    out = []
    only = condition(p, m)
    if m[4]:
        if only:
            raise Refused(m[0])
        only = ", only_if: TurnOf(You)"
    for way in both_ways(m[3]):
        t = Text(p, it="This")
        e = would(t, way, static=True)
        settled(t, e)
        out.append(f"Replace(would: {e.ron()}{only}, does: [Prevent(None)])")
    return out


def settled(t: Text, e: Event) -> None:
    if t.targets or e.before or e.until:
        raise Refused("only for a time")


@more("static", rf"{COND}[Aa]ll ([^.]*?damage [^.]+?) is dealt to ([^.]+?) instead\.")
def always_redirected(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p, it="This")
    e = would(t, m[3], static=True)
    settled(t, e)
    if re.search(r"\bits\b", m[4]) and "~" not in m[3]:
        # "Its controller" is that of what it would be dealt to.
        if not re.search(r"\bto (?:enchanted|equipped) \w+$", m[3]):
            raise Refused(f"whose: {m[4]!r}")
        t.it = "Host(This)"
    to = elsewhere(t, m[4])
    settled(t, e)
    return [f"Replace(would: {e.ron()}{condition(p, m)}, does: [Redirect({to})])"]


@more(
    "static",
    r"If ([^.]+? would (?:deal|be dealt)\b[^.,]*?)(?: while ([^.,]+))?, ([^.]+(?:\. [^.]+)?)\.",
)
def always_changed(p: Parser, m: re.Match[str]) -> list[str]:
    return changes(p, m[1], only_if(p, m[2]), m[3])


@more(
    "static",
    r"As long as ([^.,]+), if ([^.]+? would (?:deal|be dealt)\b[^.,]*?), ([^.]+(?:\. [^.]+)?)\.",
)
def changed_as_long(p: Parser, m: re.Match[str]) -> list[str]:
    return changes(p, m[2], only_if(p, m[1]), m[3])


def changes(p: Parser, event: str, only: str, does: str) -> list[str]:
    t = Text(p, it="This")
    e = would(t, event, static=True)
    settled(t, e)
    may = ""
    if does.startswith("you may "):
        may, does = ", may: true", does.removeprefix("you may ")
    value = None
    if m := re.fullmatch(r"(.+), where X is ([^.]+)", does):
        does, value = m[1], Text(p, it="This").value(m[2])
        t.has_x = True
    found = whatever(t, e, does)
    if e.limit:
        only = (
            f", only_if: {both([only.removeprefix(', only_if: '), e.limit]) if only else e.limit}"
        )
    if value:
        found = [re.sub(r'(?<![\w"{])X(?![\w"}])', value, f) for f in found]
    return [f"Replace(would: {e.ron()}{only}{may}, does: {listing(found)})"]


@more("static", r"Double all damage (?:that )?([^.]+?) would deal\.")
def doubled(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p, it="This")
    e = Event(static=True)
    e.by = source(t, m[1], e)
    settled(t, e)
    return [f"Replace(would: {e.ron()}, does: [Amount(Times(2, TriggeringAmount))])"]


@more(
    "static",
    r"(?:As long as ([^.,]+), |If ([^.,]+), )?[Dd]amage that would reduce your life total to less than (\d+) "
    r"reduces it to \3 instead\.",
)
def last_life(p: Parser, m: re.Match[str]) -> list[str]:
    said = m[1] or m[2]
    n = int(m[3])
    few = f"Compare(Sum([LifeOtherwise, Times(-1, TriggeringAmount)]), Le, N({n - 1}))"
    if said:
        few = both([Text(p, it="This").condition(said), few])
    return [
        f"Replace(would: LoseLife(who: You, from_damage: true), only_if: {few}, "
        f"does: [Amount(Sum([LifeOtherwise, N({-n})]))])"
    ]


@more("static", r"(Combat d|D)amage(?: that would be dealt by ([^.]+))? can't be prevented\.")
def unpreventable(p: Parser, m: re.Match[str]) -> list[str]:
    e, t = Event(static=True), Text(p, it="This")
    parts = []
    if m[2]:
        e.by = source(t, m[2], e)
        settled(t, e)
        parts.append(f"by: {listing(e.by)}")
    if m[1].startswith("Combat"):
        parts.append("combat: true")
    return [f"Cant(what: PreventDamage({', '.join(parts)}))"]


# ---- What dies of it ----


@more(
    "filters",
    r"(.+?) (?:that was )?dealt damage by (~|equipped creature|enchanted creature) this turn",
)
def hurt_by(t: Text, m: re.Match[str]) -> list[str]:
    by = "This" if m[2] == "~" else "Among(Host(This))"
    return [*t.filters(m[1]), f"Happened(when: Damage(source: [{by}]), to: Other)"]


@more("static", r"If (an? [^.]+?) would (?:die|be put into a graveyard), exile it instead\.")
def exiled_instead(p: Parser, m: re.Match[str]) -> list[str]:
    what = Text(p, it="This").filters(m[1].partition(" ")[2])
    if re.search(r"\bcard\b", m[1]) or "In(" in str(what):
        raise Refused(m[0])
    return [
        f"Replace(would: Move(what: {listing(what)}, from: Battlefield, to: Graveyard), "
        "does: [To(zone: Exile)])"
    ]


# ---- In other words ----


@rule(
    r"each time ([^.,]+ would deal [^.,]*damage[^.,]*) this turn, (it deals (?:double|triple) that damage[^.,]*instead)"
)
def every_time(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"if {m[1]} this turn, {m[2]}")


@rule(
    r"prevent all combat damage that would be dealt this turn except combat damage that would be dealt by ([^.\"]+?) and ([^.\"]+)"
)
def all_but_theirs(t: Text, m: re.Match[str]) -> list[str]:
    kinds = one_of([all_of(t.filters(m[1])), all_of(t.filters(m[2]))])
    return [
        f"Rules(rules: [Replace(would: Damage(by: [Not({kinds})], combat: true), does: [Prevent(None)])])"
    ]


@more(
    "static", r"(As long as [^.,]+), prevent all combat damage it would deal and it has ([a-z ]+)\."
)
def harmless_and(p: Parser, m: re.Match[str]) -> list[str]:
    if "~" not in m[1]:
        raise Refused(m[0])
    one = p.static(f"{m[1]}, prevent all combat damage that would be dealt by ~.")
    return [*one, *p.static(f"{m[1]}, ~ has {m[2]}.")]


@rule(
    r"prevent all damage that would be dealt by (up to one target creature) for as long as ~ remains on the battlefield"
)
def as_long_as_this(t: Text, m: re.Match[str]) -> list[str]:
    ref = aim(t, m[1])
    return [
        f"Rules(rules: [Replace(would: Damage(by: [Among({ref})]), does: [Prevent(None)])], "
        "until: While(Exists([This])))"
    ]


@more("target", r"target player, planeswalker, or ([A-Z][a-z]+ creature|creature)")
def one_of_three(t: Text, m: re.Match[str]) -> str:
    kind = all_of(t.filters(m[1]))
    t.targets.append(f"(what: [OneOf([Player, Type(Planeswalker), {kind}])])")
    t.players.append(True)
    return f"Target({len(t.targets) - 1})"
