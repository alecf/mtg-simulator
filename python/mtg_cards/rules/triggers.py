"""What triggered abilities wait for: "a creature dealt damage by ~ this turn dies", "you cast a spell
with cascade", "one or more Elves you control attack a player".

An event is taken apart the way it is written: what is so as it happens ("during your turn", "for the
first time each turn"), then who or what it is about, then what that does. What is known afterwards
("that player", "it", "that much") is what the engine says about such an event: see `When` in the
reference and `causes` in `trigger.rs`."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from copy import deepcopy
from dataclasses import dataclass

from ..parse import (
    COLORS,
    COUNTERS,
    NUM,
    TYPES,
    Refused,
    Text,
    all_of,
    listing,
    more,
    number,
    one_of,
)

NTH = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7,
       "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12}  # fmt: skip

KIND = rf"(?:{'|'.join([*TYPES, 'permanent'])}|[A-Z]\w+)"
HOST = rf"(?:enchanted|equipped|fortified) {KIND}"
# A player fits only what says something of players, and "not you" alone does not.
OTHERS = "Those(Players, [Player, Not(Among(You))])"
#: Who can do something.
SOMEBODY = {
    "you": "You", "a player": "Players", "an opponent": "Opponents",
    "one of your opponents": "Opponents", "each player": "Players", "another player": OTHERS,
    "enchanted player": "Host(This)", "enchanted opponent": "Host(This)",
    "one or more players": "Players", "one or more opponents": "Opponents",
    "one or more of your opponents": "Opponents",
}  # fmt: skip
WHO = "|".join(sorted(SOMEBODY, key=len, reverse=True))

#: What the past can't be asked about, or not in the same words.
NOT_PAST = re.compile(r"Step\(|MainPhase\(|State\(|Triggers\(|first:|exactly:|TriggeringAmount")


def n_of(word: str) -> int:
    """A number that is settled, not an X."""
    m = re.fullmatch(r"N\((\d+)\)", number(word))
    if not m:
        raise Refused(f"how many: {word!r}")
    return int(m[1])


@dataclass
class Subject:
    """What an event is about: the filters, and what "it" is afterwards."""

    what: list[str]
    it: str | None = "Triggering"
    #: "Two or more creatures".
    least: int = 1
    #: It is about cards, wherever they are, rather than permanents.
    card: bool = False
    permanent: bool = False

    @property
    def this(self) -> bool:
        return self.what == ["This"]


def is_other(t: Text) -> str:
    if t.it not in (None, "This") or t.spell:
        raise Refused("other than which")
    return "Other"


def one_kind(t: Text, p: str) -> list[str]:
    """What a noun phrase without its article means."""
    if m := re.fullmatch(r"(?:(.+?) )?(source|spell)( you control| an opponent controls)?", p):
        # A source is of any kind, and wherever it is.
        out = [] if m[2] == "source" else ["In(Stack)", "Spell"]
        out += t.noun(m[1], card=True) if m[1] else []
        if m[3]:
            out.append(f"ControlledBy({'You' if 'you' in m[3] else 'Opponents'})")
        return out
    return t.filters(p, "card" if re.search(r"\bcards?\b", p) else None)


def subject(t: Text, p: str) -> Subject:
    """ "~", "enchanted creature", "another Elf you control", "~ or a Dwarf you control"."""
    if p in ("~", "this card"):
        return Subject(["This"], "This", card=p != "~")
    if p == "your commander":
        return Subject(["Commander", "OwnedBy(You)"])
    if re.fullmatch(HOST, p):
        return Subject(["Among(Host(This))"])
    # Either of two, each with an article: "a creature you control or a Wall".
    for at in re.finditer(r" (?:and/)?or ", p):
        first, second = p[: at.start()], p[at.end() :]
        if not re.match(rf"(?:an?|another|one or more(?: other)?) |{HOST}", second):
            continue
        u = deepcopy(t)
        try:
            a, b = subject(u, first), subject(u, second)
        except Refused:
            continue
        if (a.card != b.card and first != "~") or a.least + b.least > 2:
            raise Refused(p)
        t.__dict__.update(u.__dict__)
        # "~ or another": that it is another one goes without saying.
        other = [f for f in b.what if f != "Other"] if first == "~" else b.what
        both = [a.what or ["In(Battlefield)"], other or ["In(Battlefield)"]]
        if any("In(Stack)" in w for w in both):  # Not two kinds of spells.
            both = [w if "In(Stack)" in w else ["In(Battlefield)", *w] for w in both]
        kinds = [all_of(w) for w in both]
        return Subject([one_of(kinds)], card=b.card, permanent=a.permanent or b.permanent)
    m = re.fullmatch(rf"(an?|another|(?:{NUM}) or more(?: other)?) (.+)", p)
    if not m:
        raise Refused(f"what: {p!r}")
    least = 1
    if n := re.match(rf"({NUM}) or more", m[1]):
        t.together, least = True, n_of(n[1])
    what = one_kind(t, m[2])
    if "other" in m[1]:
        what.append(is_other(t))
    card = bool(re.search(r"\bcards?\b", p))
    return Subject(what, least=least, card=card, permanent="permanent" in p)


# ---- Whom or what it is done to ----

RECIPIENTS = {
    "you": "Among(You)", "a player": "Player", "an opponent": "Opponent",
    "one of your opponents": "Opponent", "defending player": "Defending",
    "another player": "Player, Not(Among(You))", "enchanted player": "Among(Host(This))",
    "the monarch": "Player, Holds(Monarch)",
    "the player who has the initiative": "Player, Holds(Initiative)",
    "the player with the most life or tied for most life":
        "Player, Life(Ge, Highest(Life, Players))",
    "a permanent or player": "", "a player or permanent": "",
    "a creature or opponent": "OneOf([Type(Creature), Opponent])",
    "a creature or player": "OneOf([Type(Creature), Player])",
    "a player or planeswalker": "OneOf([Player, Type(Planeswalker)])",
    "an opponent or planeswalker": "OneOf([Opponent, Type(Planeswalker)])",
    "an opponent or battle": "OneOf([Opponent, Type(Battle)])",
    "a player or battle": "OneOf([Player, Type(Battle)])",
    "you or a planeswalker you control":
        "OneOf([Among(You), AllOf([Type(Planeswalker), ControlledBy(You)])])",
    "you or a permanent you control":
        "OneOf([Among(You), AllOf([In(Battlefield), ControlledBy(You)])])",
    "you or a creature you control":
        "OneOf([Among(You), AllOf([Type(Creature), ControlledBy(You)])])",
    "one of your opponents or a planeswalker they control":
        "OneOf([Opponent, AllOf([Type(Planeswalker), ControlledBy(Opponents)])])",
    "one of your opponents or a planeswalker an opponent controls":
        "OneOf([Opponent, AllOf([Type(Planeswalker), ControlledBy(Opponents)])])",
}  # fmt: skip
#: Those of them that have to be a player.
A_PLAYER = re.compile(r"\[(?:Player|Opponent|Defending|Among\(Host\(This\)\))\b")


def recipient(t: Text, p: str, s: Subject) -> str:
    """What is attacked, dealt damage, or targeted, as a list of filters."""
    if (found := RECIPIENTS.get(p)) is not None:
        t.unclear |= "creature" in p or "permanent" in p
        if A_PLAYER.match(f"[{found}"):
            t.that_player = "TriggeringPlayer"
        return f"[{found}]"
    if m := re.fullmatch(r"(a player|an opponent) who (.+)", p):
        t.that_player = "TriggeringPlayer"
        return listing(["Player" if m[1] == "a player" else "Opponent", who_is(t, m[2])])
    if p == "~":
        return "[This]"
    if re.fullmatch(HOST, p):
        return "[Among(Host(This))]"
    if not re.match(r"(?:an?|another) ", p):
        raise Refused(p)
    whole = subject(t, p).what
    if s.this:
        t.that_other = "TriggeringOther"
    else:
        t.unclear = True  # "That creature" could be either.
    return listing(whole or ["In(Battlefield)"])


def who_is(t: Text, p: str) -> str:
    """What is said of a player: "controls more lands than you", "has no cards in hand"."""
    m = re.fullmatch(r"Exists\(\[Opponent, (.+)\]\)", Text(t.cards).condition(f"an opponent {p}"))
    if not m:
        raise Refused(p)
    return m[1]


# ---- What happens to it ----

Predicate = Callable[[Text, Subject, "re.Match[str]"], str]
PREDICATES: list[tuple[re.Pattern[str], Predicate]] = []


def predicate(pattern: str) -> Callable[[Predicate], Predicate]:
    """What something does. The verb is in the singular: "one or more creatures die" is "dies"."""
    compiled = re.compile(pattern)

    def add(f: Predicate) -> Predicate:
        PREDICATES.append((compiled, f))
        return f

    return add


ZONES = {
    "battlefield": "Battlefield", "library": "Library", "graveyard": "Graveyard", "hand": "Hand",
    "exile": "Exile",
}  # fmt: skip
FROM_ANYWHERE = ("Library", "Hand", "Battlefield", "Stack", "Exile", "Graveyard", "Command")


def place(t: Text, p: str) -> tuple[str, list[str]]:
    """ "Your graveyard": a zone, and whose it has to be."""
    m = re.fullmatch(r"(?:(an?|the|your|an opponent's|a player's|its owner's) )?(\w+)", p)
    if not m or m[2] not in ZONES:
        raise Refused(p)
    if m[1] == "an opponent's":
        t.that_player = "Owner(Triggering)"
        return ZONES[m[2]], ["OwnedBy(Opponents)"]
    if m[1] == "a player's":
        t.that_player = "Owner(Triggering)"
    return ZONES[m[2]], ["OwnedBy(You)"] if m[1] == "your" else []


@predicate(r"is (?:put into|returned to) (.+?)(?: from (anywhere other than )?(.+))?")
def put_somewhere(t: Text, s: Subject, m: re.Match[str]) -> str:
    to, whose = place(t, m[1])
    if to not in ("Graveyard", "Hand", "Exile") and not (to == "Library" and s.card and not s.this):
        raise Refused(m[0])
    froms: list[str | None] = [None]
    if m[3] and m[3] != "anywhere":
        sources = [place(t, z) for z in re.split(r" or (?:from )?", m[3])]
        # "From your hand or library": both are yours.
        whose = [*whose, *(x for _, w in sources[:1] for x in w if x not in whose)]
        froms = [z for z, _ in sources]
        if m[2]:
            froms = [z for z in FROM_ANYWHERE if z not in froms and z != to]
    elif to == "Library":
        # What only changes its place in a library was there before.
        froms = [z for z in FROM_ANYWHERE if z != to]
    elif not s.card and not (m[3] and s.this):
        froms = ["Battlefield"]  # A permanent is there. [CR 109.2]
    if s.this and froms != ["Battlefield"]:
        if to != "Graveyard":
            raise Refused(m[0])
        t.works_in = to
    # What has left the battlefield is looked for where it is now.
    t.moved = froms == ["Battlefield"]
    if froms != ["Battlefield"] and s.card and not s.this:
        # Nor is a copy of a spell a card. [CR 108.2, 707.10]
        from_stack = any(z in (None, "Stack") for z in froms)
        whose = [*whose, "Not(Token)", *(["Not(SpellCopy)"] if from_stack else [])]
    w = listing([*s.what, *whose])
    return any_of([f"Moves(what: {w}, {f'from: {z}, ' if z else ''}to: {to})" for z in froms])


@predicate(r"is exiled(?: from the battlefield)?")
def exiled(t: Text, s: Subject, m: re.Match[str]) -> str:
    if s.card:
        raise Refused(m[0])
    t.moved = True
    return f"Moves(what: {listing(s.what)}, from: Battlefield, to: Exile)"


@predicate(r"leaves (your|an opponent's) graveyard")
def leaves_graveyard(t: Text, s: Subject, m: re.Match[str]) -> str:
    _, whose = place(t, f"{m[1]} graveyard")
    t.moved = True
    if s.card and s.this:
        t.works_in = "Graveyard"  # As it was there. [CR 603.10a]
    return f"Moves(what: {listing([*s.what, *whose])}, from: Graveyard)"


@predicate(r"leaves the battlefield without dying")
def left_alive(t: Text, s: Subject, m: re.Match[str]) -> str:
    if s.card:
        raise Refused(m[0])
    t.moved = True
    # Where it went is asked of each of them.
    t.provided.append("Not(Is(Now(Triggering), [In(Graveyard)]))")
    return f"Moves(what: {listing(s.what)}, from: Battlefield)"


@predicate(
    r"enters(?: from (your graveyard|a graveyard|exile|your hand|your library))?"
    r"(?: under (your|an opponent's) control)?(?: (attacking|transformed|attached to an? .+))?"
)
def enters(t: Text, s: Subject, m: re.Match[str]) -> str:
    what, origin = list(s.what), ""
    if m[1]:
        zone, whose = place(t, m[1])
        what += whose
        origin = f"from: {zone}, "
    if m[2]:
        what.append(f"ControlledBy({'You' if m[2] == 'your' else 'Opponents'})")
        if m[2] != "your":
            t.that_player = "Controller(Triggering)"
    if m[3]:
        word, _, to = m[3].partition(" to ")
        state = {"attacking": "Attacking", "transformed": "Transformed"}.get(word)
        what.append(state or f"AttachedTo({listing(t.filters(to.partition(' ')[2]))})")
    return f"Moves(what: {listing(what)}, {origin}to: Battlefield)"


@predicate(r"attacks(?: (you|a player))? and isn't blocked")
def unblocked(t: Text, s: Subject, m: re.Match[str]) -> str:
    whom = {"you": "You", "a player": "Players"}
    what = [*s.what, *([f"AttackingWhom({whom[m[1]]})"] if m[1] else [])]
    t.that_player = None if t.together else "TriggeringPlayer"
    return f"Unblocked(what: {listing(what)})"


SIDES = {"ControlledBy(You)": "You", "ControlledBy(Opponents)": "Opponents"}


# "One or more creatures you control attack a player": once for each such player. [CR 508.3d]
@predicate(r"attacks(?: (?!alone|and |while |or )(.+?))?( alone)?")
def attacks(t: Text, s: Subject, m: re.Match[str]) -> str:
    alone = ", alone: true" if m[2] else ""
    if not t.together:
        whom = f", whom: {recipient(t, m[1], s)}" if m[1] else ""
        t.that_player = "TriggeringPlayer"  # Whoever defends.
        return f"Attacks(what: {listing(s.what)}{whom}{alone})"
    if alone or (m[1] and re.match(r"one or more", m[1])):
        raise Refused(m[0])
    by = [SIDES[f] for f in s.what if f in SIDES]
    if not m[1] and s.least == 1:
        return f"Attacks(what: {listing(s.what)})"
    what = [f for f in s.what if f not in SIDES and f != "Type(Creature)"]
    f = f", what: {listing(what)}" if what else ""
    if m[1]:
        whom = recipient(t, m[1], s)
        f += f", whom: {whom}"
        t.that_player = "TriggeringOther" if A_PLAYER.match(whom) else None
        t.that_other, t.unclear = None, False
    t.together, t.much, t.group = False, "TriggeringAmount", "Triggering"
    least = f", least: {s.least}" if s.least > 1 else ""
    return f"AttacksWith(who: {by[0] if by else 'Players'}{f}{least})"


@predicate(rf"(blocks|becomes blocked by) ({NUM}) or more (.+)")
def blocks_many(t: Text, s: Subject, m: re.Match[str]) -> str:
    if t.together:
        raise Refused(m[0])
    n, those = n_of(m[2]), t.filters(m[3])
    name, whom = ("Blocks", "whom") if m[1] == "blocks" else ("BecomesBlocked", "by")
    f = f", {whom}: {listing(those)}" if those != ["Type(Creature)"] else ""
    return f"{name}(what: {listing(s.what)}{f}{f', least: {n}' if n > 1 else ''})"


@predicate(rf"(blocks|becomes blocked by) (~|{HOST}|an? .+)")
def blocks_one(t: Text, s: Subject, m: re.Match[str]) -> str:
    if t.together:
        raise Refused(m[0])
    whom = recipient(t, m[2], s)
    name, other = ("Blocks", "whom") if m[1] == "blocks" else ("BecomesBlocked", "by")
    return f"{name}(what: {listing(s.what)}, {other}: {whom}, each: true)"


@predicate(r"blocks alone")
def blocks_alone(t: Text, s: Subject, m: re.Match[str]) -> str:
    return f"Blocks(what: {listing(s.what)}, alone: true)"


@predicate(
    rf"deals (?:({NUM}) or more |exactly ({NUM}) )?(combat )?damage(?: to (one or more )?(.+))?"
)
def deals(t: Text, s: Subject, m: re.Match[str]) -> str:
    if t.together and (m[1] or m[2]):
        raise Refused(m[0])  # Together, or one of them?
    if not m[5]:
        raise Refused(m[0])  # Once for all that one source damages at the same time.
    if m[1] or m[2]:
        how, n = ("Ge", m[1]) if m[1] else ("Eq", m[2])
        t.provided.append(f"Compare(TriggeringAmount, {how}, N({n_of(n)}))")
    t.much, to = "TriggeringAmount", ""
    if m[4]:
        # Players would each be a trigger of their own.
        t.together = True
        to = f", to: {listing(t.filters(m[5]))}"
    elif m[5]:
        to = f", to: {recipient(t, m[5], s)}"
    what = s.what
    if s.permanent and not any("In(" in f or "Among(" in f for f in what):
        what = ["In(Battlefield)", *what]  # Not just any source.
    return f"Damage(source: {listing(what)}{to}{', combat_only: true' if m[3] else ''})"


@predicate(rf"is dealt (?:({NUM}) or more )?(combat )?damage(?: by (.+))?")
def is_dealt(t: Text, s: Subject, m: re.Match[str]) -> str:
    if t.together or (m[1] and not m[3]):
        raise Refused(m[0])  # From one source, or from several at once?
    if m[1]:
        t.provided.append(f"Compare(TriggeringAmount, Ge, N({n_of(m[1])}))")
    source = [] if not m[3] or m[3] == "a single source" else subject(t, m[3]).what
    t.much, t.it = "TriggeringAmount", "This" if s.this else "TriggeringOther"
    combat = ", combat_only: true" if m[2] else ""
    return f"Damage(source: {listing(source)}, to: {listing(s.what)}{combat})"


@predicate(r"is dealt excess (combat |noncombat )?damage")
def is_dealt_excess(t: Text, s: Subject, m: re.Match[str]) -> str:
    t.much = None if t.together else "TriggeringAmount"
    kind = "" if not m[1] else f", combat: Some({'false' if m[1][0] == 'n' else 'true'})"
    return f"Excess(what: {listing(s.what)}{kind})"


@predicate(r"becomes the target of (.+)")
def targeted(t: Text, s: Subject, m: re.Match[str]) -> str:
    if t.together or s.card:
        raise Refused(m[0])
    what = list(s.what)
    if not s.this and not any("In(" in f or "Among(Host" in f for f in what):
        what = ["In(Battlefield)", *what]  # Not a creature spell.
    by = by_what(t, m[1])
    return f"Targeted(what: {listing(what)}{f', by: {listing(by)}' if by else ''})"


def by_what(t: Text, p: str) -> list[str]:
    """A spell or ability that targets something."""
    m = re.fullmatch(
        r"(a spell or ability|a spell|an ability|an? .+? spell)"
        r"(?: (you control|an opponent controls))?",
        p,
    )
    if not m:
        raise Refused(p)
    fixed: dict[str, list[str]] = {
        "a spell or ability": [], "a spell": ["Spell"], "an ability": ["Not(Spell)"],
    }  # fmt: skip
    by = fixed.get(m[1])
    if by is None:
        kind = m[1].partition(" ")[2].removesuffix(" spell")
        by = ["Spell", *t.noun(kind, card=True)]
    if m[2] == "you control":
        by.append("ControlledBy(You)")
    elif m[2]:
        by.append("ControlledBy(Opponents)")
        t.that_player = "Controller(TriggeringOther)"
    return by


@predicate(r"becomes unattached from a permanent")
def unattached(t: Text, s: Subject, m: re.Match[str]) -> str:
    t.that_other = "TriggeringOther"
    return f"Unattached(what: {listing(s.what)})"


@predicate(r"transforms into an? (.+)")
def transforms_into(t: Text, s: Subject, m: re.Match[str]) -> str:
    return f"Transforms(what: {listing([*s.what, *t.filters(m[1])])})"


SIMPLE = {
    "phases in": "PhasesIn(what: {})", "phases out": "PhasesOut(what: {})",
    "becomes tapped": "Tapped(what: {})", "becomes untapped": "Untapped(what: {})",
    "is turned face up": "TurnedFaceUp(what: {})", "transforms": "Transforms(what: {})",
    "evolves": "Does(act: Evolve, what: {})", "fights": "Does(act: Fight, what: {})",
    "mentors a creature": "Does(act: Mentor, what: {})",
    "enlists a creature": "Does(act: Enlist, to: {})", "blocks": "Blocks(what: {})",
    "crews a Vehicle": "Does(act: Crew, what: {})", "saddles a Mount": "Does(act: Saddle, what: {})",
    "becomes crewed": "Does(act: BecomeCrewed, what: {})",
    "becomes saddled": "Does(act: BecomeSaddled, what: {})", "becomes blocked": "BecomesBlocked(what: {})",
    "is countered": "Countered(what: {})",
}  # fmt: skip


@predicate("|".join(SIMPLE))
def simple(t: Text, s: Subject, m: re.Match[str]) -> str:
    if s.card:
        raise Refused(m[0])
    t.moved |= m[0] == "is countered"
    return SIMPLE[m[0]].format(listing(s.what))


@predicate(r"becomes plotted")
def plotted(t: Text, s: Subject, m: re.Match[str]) -> str:
    if not s.this:
        raise Refused(m[0])
    t.works_in = "Exile"
    return "Does(act: BecomePlotted, what: [This])"


BEGINS = (
    r"enters?|leaves?|dies?|attacks?|blocks?|becomes?|is|are|deals?|transforms?|exploits?|"
    r"explores?|connives?|mutates?|trains?|crews?|saddles?|evolves?|fights?|mentors?|enlists?|"
    r"phases?"
)


def singular(p: str) -> str:
    word, space, rest = p.partition(" ")
    out = {"are": "is"}.get(word) or (word if word.endswith("s") else word + "s")
    return (out + space + rest).replace(" and aren't blocked", " and isn't blocked")


def one_predicate(t: Text, s: Subject, p: str) -> str:
    """What this one thing means: as `Text.verb` reads it, or as is said here."""
    if s.least == 1 and "In(Stack)" not in str(s.what):
        u = deepcopy(t)
        try:
            found = u.verb(s.what, p, False, s.card, s.permanent)
        except Refused:
            pass
        else:
            t.__dict__.update(u.__dict__)
            return found
    for pattern, f in PREDICATES:
        if m := pattern.fullmatch(p):
            u = deepcopy(t)
            try:
                found = f(u, s, m)
            except Refused:
                continue
            t.__dict__.update(u.__dict__)
            return found
    raise Refused(f"event {p!r}")


def objects_do(t: Text, p: str) -> str | None:
    """An object, and one or several things that it does: "~ or another Elf you control dies"."""
    for at in re.finditer(rf" (?=(?:{BEGINS})\b)", p):
        u = deepcopy(t)
        try:
            s = subject(u, p[: at.start()])
            found = predicates(u, s, singular(p[at.end() :]))
        except Refused:
            continue
        t.__dict__.update(u.__dict__)
        return found
    return None


def agree(t: Text, states: Sequence[Text]) -> None:
    """What is known after any of several events is only what is so after each of them."""
    first = states[0]
    for name in ("provided", "together", "works_in", "per_turn"):
        if any(getattr(s, name) != getattr(first, name) for s in states):
            raise Refused(f"only one of them: {name}")
    for name in ("it", "that_other", "that_player", "much", "group"):
        if any(getattr(s, name) != getattr(first, name) for s in states):
            setattr(first, name, None)
    first.moved = any(s.moved for s in states)
    first.unclear = any(s.unclear for s in states)
    t.__dict__.update(first.__dict__)


def any_of(whens: Sequence[str]) -> str:
    flat = [w[7:-2] if w.startswith("AnyOf([") else w for w in whens]
    return flat[0] if len(flat) == 1 else f"AnyOf({listing(dict.fromkeys(flat))})"


def predicates(t: Text, s: Subject, p: str) -> str:
    t.it, t.that_other, t.much = (None if t.together else s.it), None, None
    whole = deepcopy(t)
    try:
        found = one_predicate(whole, s, p)
    except Refused:
        parts = re.split(rf",? or (?=(?:{BEGINS})\b)", p)
        if by := re.fullmatch(r"blocks or becomes blocked by (.+)", p):
            parts = [f"blocks {by[1]}", f"becomes blocked by {by[1]}"]
        if len(parts) == 1:
            raise
        states = [deepcopy(t) for _ in parts]
        found = any_of(
            [one_predicate(u, s, singular(q)) for u, q in zip(states, parts, strict=True)]
        )
        agree(t, states)
    else:
        t.__dict__.update(whole.__dict__)
    if t.together:
        those_at_once(t, "Moves(" in found or found.startswith("Attacks("))
    return found


def those_at_once(t: Text, count: bool) -> None:
    """After "one or more": "those creatures" are all of them, and "that many" is how many."""
    t.it = t.that_other = None
    t.group = "Now(Triggering)" if t.moved else "Triggering"
    if count:
        t.much = "Count(Triggering)"


# ---- What a player does ----

Doing = Callable[[Text, str, "re.Match[str]"], str]
DOINGS: list[tuple[re.Pattern[str], Doing]] = []


def does(pattern: str) -> Callable[[Doing], Doing]:
    """What a player does, with the verb as after "you"."""
    compiled = re.compile(pattern)

    def add(f: Doing) -> Doing:
        DOINGS.append((compiled, f))
        return f

    return add


def me(who: str) -> str:
    """Whoever has done it, asked as that happens: each player has a first card."""
    return "You" if who == "You" else "TriggeringPlayer"


def nth_time(t: Text, when: str, n: int, how: str = "Eq") -> None:
    t.provided.append(f"Compare(HowOften(when: {when}), {how}, N({n}))")


def with_what(what: list[str]) -> str:
    return f", what: {listing(what)}" if what else ""


OfSpell = Callable[[Text, "re.Match[str]"], list[str]]
OF_SPELL: list[tuple[re.Pattern[str], OfSpell]] = []


def of_spell(pattern: str) -> Callable[[OfSpell], OfSpell]:
    """What is said of a spell after its name: "with cascade", "you don't own"."""
    compiled = re.compile(rf"(?P<spell>.+?) {pattern}")

    def add(f: OfSpell) -> OfSpell:
        OF_SPELL.append((compiled, f))
        return f

    return add


def spell_kind(t: Text, kind: str) -> list[str]:
    """ "Noncreature or Otter", "multicolored instant or sorcery"."""
    try:
        return t.noun(kind, card=True)
    except Refused:
        if m := re.fullmatch(r"(\w+) (instant or sorcery)", kind):
            return [*t.noun(m[1], card=True), *t.noun(m[2], card=True)]
        words = kind.split(" or ")
        if len(words) != 2 or any(" " in w for w in words):
            raise
        return [one_of([all_of(t.noun(w, card=True)) for w in words])]


def spells(t: Text, p: str) -> list[str]:
    """Which spells: "a spell with cascade", "another spell that's both red and white"."""
    article, _, p = p.partition(" ")
    if article not in ("a", "an", "another"):
        raise Refused(p)
    out: list[str] = []
    while not re.fullmatch(r"(?:.+ )?spell", p):
        for pattern, f in OF_SPELL:
            if m := pattern.fullmatch(p):
                u = deepcopy(t)
                try:
                    found = f(u, m)
                except Refused:
                    continue
                t.__dict__.update(u.__dict__)
                p, out = m["spell"], [*found, *out]
                break
        else:
            raise Refused(p)
    kind = p.removesuffix("spell").strip()
    if kind == "permanent":
        out = ["Not(OneOf([Type(Instant), Type(Sorcery)]))", *out]
    elif kind == "outlaw":
        out = ["Outlaw", *out]
    elif kind:
        out = [*spell_kind(t, kind), *out]
    if article == "another":
        # Where it has become a permanent, no other spell is this one.
        out.append(is_other(t))
    return out


@of_spell(r"from (anywhere other than )?(your hand|their hand|your graveyard|a graveyard|exile)")
def cast_from(t: Text, m: re.Match[str]) -> list[str]:
    zone = f"CastFrom({m[3].split(' ')[-1].title()})"
    return [f"Not({zone})" if m[2] else zone]


@of_spell(r"of the chosen (color|type)")
def of_chosen(t: Text, m: re.Match[str]) -> list[str]:
    word = "color" if m[2] == "color" else "creature type"
    if f"choose a {word}" not in t.cards.about:
        raise Refused(m[0])
    return [f'Chosen("{m[2]}")']


@of_spell(r"that has an Adventure")
def of_adventure(t: Text, m: re.Match[str]) -> list[str]:
    return ["HasAdventure"]


@of_spell(r"with (?:\{X\} in its mana cost|a mana cost that contains \{X\})")
def of_x(t: Text, m: re.Match[str]) -> list[str]:
    return ["HasX"]


STATS = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}


@of_spell(rf"with ({'|'.join(STATS)}) (\d+)(?: or (less|greater))?")
def of_stat(t: Text, m: re.Match[str]) -> list[str]:
    how = {"less": "Le", "greater": "Ge", None: "Eq"}[m[4]]
    return [f"{STATS[m[2]]}({how}, N({m[3]}))"]


@of_spell(rf"with ({'|'.join(STATS)}) (\d+), (\d+), or (\d+)")
def of_stats(t: Text, m: re.Match[str]) -> list[str]:
    return [one_of([f"{STATS[m[2]]}(Eq, N({m[i]}))" for i in (3, 4, 5)])]


@of_spell(
    rf"with ({'|'.join(STATS)}) (equal to|less than or equal to|greater than or equal to|less than|"
    r"greater than) (.+)"
)
def of_stat_like(t: Text, m: re.Match[str]) -> list[str]:
    how = {"equal to": "Eq", "less than or equal to": "Le", "greater than or equal to": "Ge",
           "less than": "Lt", "greater than": "Gt"}[m[3]]  # fmt: skip
    if re.search(r"\b(?:its|it|that)\b", m[4]):
        raise Refused(m[0])
    return [f"{STATS[m[2]]}({how}, {t.value(m[4])})"]


@of_spell(r"(?:with|that has) ([a-z ]+)")
def of_keyword(t: Text, m: re.Match[str]) -> list[str]:
    try:
        found = t.cards.keyword(m[2])
    except Refused:
        found = [f"Keyword({m[2].title()})"] if m[2] in ("cascade", "convoke", "infect") else []
    k = re.fullmatch(r"Keyword\((\w+)\)", found[0]) if len(found) == 1 else None
    if not k:
        raise Refused(m[0])
    return [f"Has({k[1]})"]


@of_spell(r"(you|they) don't own")
def not_own(t: Text, m: re.Match[str]) -> list[str]:
    if m[2] == "you":
        return ["Not(OwnedBy(You))"]
    t.provided.append("Is(Triggering, [Not(OwnedBy(TriggeringPlayer))])")
    return []


@of_spell(r"that(?:'s| is) (.+)")
def of_quality(t: Text, m: re.Match[str]) -> list[str]:
    if m[2] == "one or more colors":
        return ["Not(Colorless)"]
    if both := re.fullmatch(r"both (\w+) and (\w+)", m[2]):
        colors = [both[1], both[2]]
    else:
        colors = re.split(r",? or |, ", m[2])
    if not {*colors} <= {*COLORS}:
        raise Refused(m[0])
    found = [f"Color({COLORS[c]})" for c in colors]
    return found if both else [one_of(found)]


@of_spell(r"that shares a (creature type|color) with ~")
def shares(t: Text, m: re.Match[str]) -> list[str]:
    return ["SharesColor(This)" if m[2] == "color" else "SharesCreatureType(This)"]


@of_spell(r"that doesn't share a creature type with (.+)")
def shares_none(t: Text, m: re.Match[str]) -> list[str]:
    those = [subject(t, p).what for p in re.split(r" or (?=an? )", m[2])]
    return [f"Not(SharesCreatureType(All({listing(w)})))" for w in those]


@of_spell(r"(?:with|that has) the same name as (an? .+)")
def same_name(t: Text, m: re.Match[str]) -> list[str]:
    return [f"NameOf(All({listing(subject(t, m[2]).what)}))"]


@of_spell(r"with (a single target|one or more targets)")
def so_many_targets(t: Text, m: re.Match[str]) -> list[str]:
    return ["TargetCount(Eq, 1)" if "single" in m[2] else "TargetCount(Ge, 1)"]


@of_spell(r"that targets (?:one or more )?(only (?:a single )?)?(.+)")
def of_targets(t: Text, m: re.Match[str]) -> list[str]:
    p = m[3]
    if "one or more" in m[0]:
        p = "a " + p
    either = []
    for q in re.split(r" or (?=an? |another )", p) if m[2] != "only a single " else [f"a {p}"]:
        if (found := RECIPIENTS.get(q)) is not None:
            either.append(f"AllOf([{found}])" if ", " in found else found)
            continue
        what = [*subject(t, q).what]
        if what != ["This"] and not any("In(" in f for f in what):
            what = ["In(Battlefield)", *what]  # Not a creature spell.
        either.append(all_of(what))
    return [f"{'TargetsOnly' if m[2] else 'Targets'}([{one_of(either)}])"]


@does(r"cast (?:your|their) (\w+) (.*?spell.*?) (?:each turn|in a turn)")
def nth_spell(t: Text, who: str, m: re.Match[str]) -> str:
    if m[1] not in NTH:
        raise Refused(m[0])
    f = with_what(spells(t, f"a {m[2]}"))
    nth_time(t, f"Casts(who: {me(who)}{f})", NTH[m[1]])
    t.it = "Triggering"
    return f"Casts(who: {who}{f})"


@does(
    r"cast an? (.*?spell) other than (?:your|their|the) first (.*?spell)"
    r"(?: they cast| that player casts)?(?: each turn| that turn)"
)
def later_spell(t: Text, who: str, m: re.Match[str]) -> str:
    if m[1] != m[2]:
        raise Refused(m[0])
    f = with_what(spells(t, f"a {m[1]}"))
    nth_time(t, f"Casts(who: {me(who)}{f})", 2, "Ge")
    t.it = "Triggering"
    return f"Casts(who: {who}{f})"


@does(r"cast (?:~|this spell)( from anywhere other than exile)?")
def cast_this(t: Text, who: str, m: re.Match[str]) -> str:
    if who != "You":
        raise Refused(m[0])
    t.it, t.works_in = "This", "Stack"
    return f"Casts(who: You, what: [This{', Not(CastFrom(Exile))' if m[1] else ''}])"


@does(r"cast ((?:an?|another) .+)")
def casts(t: Text, who: str, m: re.Match[str]) -> str:
    try:
        what = spells(t, m[1])
    except Refused:
        # "An Equipment spell or a spell that targets a creature you control".
        parts = re.split(r" spell or (?:an? )?", m[1])
        if len(parts) != 2:
            raise
        first = f"{parts[0]} spell"
        second = parts[1] if parts[1].startswith("spell") else f"{parts[1]}"
        each = [spells(t, first), spells(t, f"a {second}")]
        if not all(each):
            raise
        what = [one_of([all_of(w) for w in each])]
    t.it = None if any("Targets" in f for f in what) else "Triggering"
    if any(f.startswith(("Targets([", "TargetsOnly([")) and "This" in f for f in what):
        t.it = "This"  # "Whenever you cast a spell that targets ~, put a counter on it."
    return f"Casts(who: {who}{with_what(what)})"


@does(r"draw a card")
def draws(t: Text, who: str, m: re.Match[str]) -> str:
    return f"Draws(who: {who})"


@does(r"cast your commander")
def casts_commander(t: Text, who: str, m: re.Match[str]) -> str:
    t.it = "Triggering"
    return f"Casts(who: {who}, what: [Commander, OwnedBy(You)])"


@does(r"play (a card|another land|an? .+)")
def plays(t: Text, who: str, m: re.Match[str]) -> str:
    if m[1] == "another land":
        other = is_other(t)
        t.it = "Triggering"
        return f"PlaysLand(who: {who}, what: [{other}])"
    t.it = "Triggering"
    if m[1] == "a card":
        return f"AnyOf([PlaysLand(who: {who}), Casts(who: {who})])"
    p = m[1].partition(" ")[2]
    if " from " in p or not re.search(r"\bland$|^(?:Plains|Island|Swamp|Mountain|Forest)$", p):
        raise Refused(m[0])
    return f"PlaysLand(who: {who}{with_what([f for f in t.filters(p) if f != 'Type(Land)'])})"


@does(r"play an? (.*?)land or cast an? (.*?)spell")
def plays_or_casts(t: Text, who: str, m: re.Match[str]) -> str:
    t.it = "Triggering"
    land, spell = (t.noun(x.strip(), card=True) if x else [] for x in (m[1], m[2]))
    whens = [f"PlaysLand(who: {who}{with_what(land)})", f"Casts(who: {who}{with_what(spell)})"]
    return any_of(whens)


@does(r"draw (?:your|their) (\w+)(?: or (\w+))? card (?:each turn|in a turn)")
def nth_card(t: Text, who: str, m: re.Match[str]) -> str:
    nths = [w for w in (m[1], m[2]) if w]
    if not {*nths} <= {*NTH}:
        raise Refused(m[0])
    drawn = f"HowOften(when: Draws(who: {me(who)}))"
    each = [f"Compare({drawn}, Eq, N({NTH[w]}))" for w in nths]
    t.provided.append(each[0] if len(each) == 1 else f"AnyOf({listing(each)})")
    return f"Draws(who: {who})"


@does(r"gain or lose life|(gain|lose) life")
def life(t: Text, who: str, m: re.Match[str]) -> str:
    t.much = "TriggeringAmount"
    names = {"gain": ["GainsLife"], "lose": ["LosesLife"]}.get(m[1], ["GainsLife", "LosesLife"])
    return any_of([f"{name}(who: {who})" for name in names])


@does(r"sacrifice (.+)")
def sacrifices(t: Text, who: str, m: re.Match[str]) -> str:
    s = subject(t, m[1])
    if s.card or s.least > 1:
        raise Refused(m[0])
    t.it, t.moved = s.it, True
    if t.together:
        those_at_once(t, True)
    return f"Sacrifices(who: {who}, what: {listing(s.what)})"


@does(r"(discard|mill) (an?|another|one or more) (.*?cards?)(?: or an? (.*?card)(?: with (\w+))?)?")
def discards(t: Text, who: str, m: re.Match[str]) -> str:
    kinds = []
    for p in (m[3], m[4]):
        if p is not None:
            kind = re.sub(r" ?cards?$", "", p)
            kinds.append(t.noun(kind, card=True) if kind else [])
    if m[5]:
        kinds[-1].append(f"Has({m[5].title()})")
    if len(kinds) > 1 and not all(kinds):
        raise Refused(m[0])
    what = kinds[0] if len(kinds) == 1 else [one_of([all_of(k) for k in kinds])]
    if m[2] == "another":
        what = [*what, is_other(t)]
    t.it = "Triggering"
    if m[2] == "one or more":
        t.together = True
        those_at_once(t, True)
    return f"{'Discards' if m[1] == 'discard' else 'Mills'}(who: {who}{with_what(what)})"


@does(r"create (one or more|an?) (?:(.+) )?tokens?")
def creates(t: Text, who: str, m: re.Match[str]) -> str:
    # Whoever creates a token owns it, and it enters in no other way. [CR 111.2, 111.8]
    kind = t.noun(m[2]) if m[2] else []
    t.it = "Triggering"
    if m[1] == "one or more":
        t.together = True
        those_at_once(t, True)
    if who != "You":
        t.that_player = "Owner(Triggering)"
    return f"Moves(what: {listing([*kind, 'Token', f'OwnedBy({who})'])}, to: Battlefield)"


@does(r"get one or more \{E\}")
def gets_energy(t: Text, who: str, m: re.Match[str]) -> str:
    t.much = "TriggeringAmount"
    return f'CountersPut(kind: "energy", what: [Among({who})])'


@does(rf"put one or more (?:({COUNTERS}) )?counters on (.+)")
def puts_counters(t: Text, who: str, m: re.Match[str]) -> str:
    s = Subject([], None) if m[2] == "a permanent or player" else subject(t, m[2])
    if s.card:
        raise Refused(m[0])
    t.it, t.much = s.it, "TriggeringAmount"
    if t.together:
        those_at_once(t, False)
        t.much = None
    kind = f'kind: "{m[1]}", ' if m[1] else ""
    t.that_player = None
    return f"CountersPut({kind}what: {listing(s.what)}, by: {who})"


@does(r"visit an Attraction")
def visits(t: Text, who: str, m: re.Match[str]) -> str:
    return f"Does(act: Visit, who: {who})"


@does(r"choose a creature as your Ring-bearer")
def chooses_bearer(t: Text, who: str, m: re.Match[str]) -> str:
    t.it = "Triggering"
    return f"Does(act: ChooseRingBearer, who: {who})"


@does(r"roll (?:a (\d+)(?: or (\d+))?|an? (\d+) or higher|your (\w+) die each turn)")
def rolls(t: Text, who: str, m: re.Match[str]) -> str:
    t.much = "TriggeringAmount"
    if m[4]:
        if m[4] not in NTH:
            raise Refused(m[0])
        nth_time(t, f"Rolls(who: {me(who)})", NTH[m[4]])
        return f"Rolls(who: {who})"
    if m[3]:
        t.provided.append(f"Compare(TriggeringAmount, Ge, N({m[3]}))")
        return f"Rolls(who: {who})"
    return any_of([f"Rolls(who: {who}, result: Some({n}))" for n in (m[1], m[2]) if n])


@does(r"lose the game")
def loses(t: Text, who: str, m: re.Match[str]) -> str:
    whom = {"Players": "Player", "Opponents": "Opponent", OTHERS: "Player, Not(Among(You))"}
    return f"Loses(who: [{whom.get(who, f'Among({who})')}])"


MANA_KINDS = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green", "C": "Colorless"}


@does(r"tap (.+) for (?:mana|\{([WUBRGC])\})")
def taps_for_mana(t: Text, who: str, m: re.Match[str]) -> str:
    s = subject(t, m[1])
    if t.together or s.card:
        raise Refused(m[0])
    t.it = s.it
    kind = f", kind: Some({MANA_KINDS[m[2]]})" if m[2] else ""
    return f"TappedForMana(what: {listing([*s.what, f'ControlledBy({who})'])}{kind})"


NOT_MANA = r"( that isn't a mana ability|, if it isn't a mana ability)"


@does(rf"activate an ability(?: of (.+?))?{NOT_MANA}")
def activates(t: Text, who: str, m: re.Match[str]) -> str:
    # Of a card that isn't a permanent it would be, too.
    what = subject(t, m[1]).what if m[1] else []
    if m[1] and not any("Among(" in f for f in what):
        what = ["In(Battlefield)", *what]
    t.it = None
    return f"Activates(who: {who}{with_what(what)})"


@does(r"activate an ability of (an? (?!.*\bmana ability).+)")
def activates_any(t: Text, who: str, m: re.Match[str]) -> str:
    """A mana ability is one, too. [CR 605.1a]"""
    if re.search(r"\b(?:card|source|that targets|activation)\b", m[1]):
        raise Refused(m[0])
    s = subject(t, m[1].removesuffix(" they control"))
    # That it is theirs is what allows them to activate it, but for what anybody may. What the event
    # is about isn't known yet while a trigger event is compared, so this is asked after it.
    if m[1].endswith(" they control"):
        t.provided.append("Is(Triggering, [ControlledBy(TriggeringPlayer)])")
    t.it = None
    return f"Activates(who: {who}, what: {listing(['In(Battlefield)', *s.what])}, mana: true)"


@does(r"activate a loyalty ability of (.+)")
def activates_loyalty(t: Text, who: str, m: re.Match[str]) -> str:
    s = subject(t, m[1])
    t.it = s.it
    return f"Activates(who: {who}{with_what(s.what)}, loyalty: true)"


@does(r"activate (?:a (ninjutsu)|~'s (outlast)) ability")
def activates_word(t: Text, who: str, m: re.Match[str]) -> str:
    word = f", word: Some({(m[1] or m[2]).title()})"
    return f"Activates(who: {who}{', what: [This]' if m[2] else ''}{word})"


@does(r"become the target of (.+)")
def player_targeted(t: Text, who: str, m: re.Match[str]) -> str:
    by = by_what(t, m[1])
    return f"Targeted(what: [Among({who})]{f', by: {listing(by)}' if by else ''})"


@does(rf"are (dealt (?:{NUM} or more )?(?:combat )?damage(?: by .+)?)")
def player_dealt(t: Text, who: str, m: re.Match[str]) -> str:
    whom = {"Players": "Player", "Opponents": "Opponent"}.get(who, f"Among({who})")
    found = one_predicate(t, Subject([whom]), f"is {m[1]}")
    # "It" is what dealt the damage, which is said only if it is named.
    t.it = "Triggering" if " by " in m[1] else None
    return found


ATTACKED = "|".join(
    sorted(
        ("you", "enchanted player", "a player", "an opponent", "one of your opponents",
         "another player", "you or a planeswalker you control", "a player or planeswalker",
         "the player who has the initiative"),
        key=len, reverse=True,
    )
)  # fmt: skip


def attacked(t: Text, who: str, p: str | None) -> str:
    """Of "whenever [who] attacks [p]": the attacking player is the one it is about, and the other
    party what is attacked. [CR 508.3d]"""
    if not p:
        return ""
    whom = recipient(t, p, Subject([]))
    t.unclear, t.that_other = False, None
    if who == "You":
        t.that_player = "TriggeringOther" if A_PLAYER.match(whom) else None
    else:
        # The attacking one, or the attacked one?
        t.that_player = "TriggeringPlayer" if p.startswith("you") else None
    return f", whom: {whom}"


@does(rf"attack(?: ({ATTACKED}))? with (.+)")
def attacks_with(t: Text, who: str, m: re.Match[str]) -> str:
    whom, p, least = attacked(t, who, m[1]), m[2], 1
    what: list[str] = []
    if p == "your commander":
        what, t.it = ["Commander", "OwnedBy(You)"], "Triggering"
    elif n := re.fullmatch(r"creatures with total power (\d+) or greater", p):
        t.provided.append(f"Compare(Power(Triggering), Ge, N({n[1]}))")
    elif n := re.fullmatch(rf"exactly ({NUM}) (.+)", p):
        what = t.filters(n[2])
        t.provided.append(f"Compare(TriggeringAmount, Eq, N({n_of(n[1])}))")
    elif n := re.fullmatch(rf"({NUM}) or more (.+)", p):
        least, what = n_of(n[1]), t.filters(n[2])
    else:
        raise Refused(m[0])
    what = [f for f in what if f not in ("Type(Creature)", "ControlledBy(You)")]
    t.much = "TriggeringAmount"
    if not t.it:
        t.group = "Triggering"
    more_ = f", least: {least}" if least > 1 else ""
    return f"AttacksWith(who: {who}{with_what(what)}{whom}{more_})"


@does(rf"attack ({ATTACKED})")
def attacks_whom(t: Text, who: str, m: re.Match[str]) -> str:
    whom = attacked(t, who, m[1])
    t.much, t.group = "TriggeringAmount", "Triggering"
    return f"AttacksWith(who: {who}{whom})"


@does(r"attack with ~ and another (.+)")
def attacks_along(t: Text, who: str, m: re.Match[str]) -> str:
    t.it = "This"
    return f"Attacks(what: [This], with: {listing(t.filters(m[1]))})"


def of_you(p: str) -> str:
    """ "Discards a card" as it is said of you: "discard a card"."""
    word, space, rest = p.partition(" ")
    if word in ("is", "has"):
        return {"is": "are", "has": "have"}[word] + space + rest
    word = re.sub(r"(?<=[^aeiou])ies$", "y", word)
    word = re.sub(r"(?<=ss|sh|ch|xx)es$|(?<=[^s])s$", "", word)
    return word + space + rest


def players_do(t: Text, p: str) -> str | None:
    """ "An opponent discards a creature card"."""
    m = re.fullmatch(rf"({WHO}) (.+)", re.sub(r"^you're ", "you are ", p))
    if not m:
        return None
    who = SOMEBODY[m[1]]
    rest = m[2] if m[1] == "you" else of_you(m[2])
    for pattern, f in DOINGS:
        n = pattern.fullmatch(rest)
        if not n:
            continue
        u = deepcopy(t)
        if who != "You":
            u.that_player = "TriggeringPlayer"
        try:
            found = f(u, who, n)
        except Refused:
            continue
        several = m[1].startswith("one or more")
        if u.together and not t.together and who in ("Players", "Opponents") and not several:
            if not found.startswith(("Discards(", "Mills(")):
                raise Refused(p)
            u.by_player = True  # Once for each player who does it.
        if several:
            # Which of them isn't settled, and damage is counted for each of them.
            if found.startswith(("Damage(", "AttacksWith(")):
                raise Refused(p)
            u.together, u.that_player, u.it = True, None, None
        t.__dict__.update(u.__dict__)
        return found
    return None


# ---- What is so as it happens ----

DURING = {
    "your turn": "TurnOf(You)", "each of your turns": "TurnOf(You)",
    "an opponent's turn": "TurnOf(Opponents)", "each opponent's turn": "TurnOf(Opponents)",
    "each of your opponents' turns": "TurnOf(Opponents)", "their turn": "TurnOf(TriggeringPlayer)",
    "each of their turns": "TurnOf(TriggeringPlayer)", "combat": "Combat(during: true)",
    "your main phase":
        "AllOf([TurnOf(You), AnyOf([During(PrecombatMain), During(PostcombatMain)])])",
    "your untap step": "AllOf([TurnOf(You), During(Untap)])",
    "your draw step": "AllOf([TurnOf(You), During(Draw)])",
    "your upkeep": "AllOf([TurnOf(You), During(Upkeep)])",
    "your end step": "AllOf([TurnOf(You), During(End)])",
    "the declare attackers step": "During(DeclareAttackers)",
}  # fmt: skip


def during(t: Text, p: str) -> str | None:
    m = re.fullmatch(r"(.+?)( for the first time)? during (.+)", p)
    if not m or m[3] not in DURING:
        return None
    said = DURING[m[3]]
    if m[2] and "TriggeringPlayer" in said:
        when = first_time(t, m[1])
        t.together = True  # It is only one player's turn, and what happens at once is one time.
    else:
        when = t.event(m[1] + (f"{m[2]} each turn" if m[2] else ""))
    if "TriggeringPlayer" in said and t.that_player != "TriggeringPlayer":
        raise Refused(p)
    if NOT_PAST.search(when):
        raise Refused(p)
    t.provided.append(said)
    return when


#: The part of an event that says what it is about.
WHAT = re.compile(r"what: \[(?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])*\]")


def the_first_time(t: Text, p: str) -> str | None:
    """ "For the first time each turn": of one object among several, its own first time."""
    m = re.fullmatch(r"(.+?) for the first time each turn", p)
    if not m:
        return None
    if re.match(r"(?:an?|another) (?:player|opponent) (?:gain|lose)s", m[1]):
        raise Refused(p)  # Several sources at once would be several times.
    return first_time(t, m[1])


def first_time(t: Text, p: str) -> str:
    when = t.event(p)
    if t.provided or t.per_turn or t.works_in or NOT_PAST.search(when):
        raise Refused(p)
    before, each = when, False
    if re.match(r"(?:an?|another) (?:player|opponent) ", p):
        before = re.sub(r"who: (?:Players|Opponents)", "who: TriggeringPlayer", when)
        each = True
    elif re.match(r"(?:an?|another) ", p):
        # It could be dealt damage by several sources at once, and that is one time.
        if when.startswith(("AnyOf(", "Damage(")):
            raise Refused(p)
        before = WHAT.sub("what: [Among(Triggering)]", when, count=1)
        each = True
    if each and before == when:
        raise Refused(p)
    t.provided.append(f"Compare(HowOften(when: {before}, during: Earlier), Eq, N(0))")
    # What happens at once is one time, though each of it would make this trigger.
    t.per_turn = not each and not t.together
    return when


def whiles(t: Text, p: str) -> str | None:
    """ "~ becomes tapped while it's attacking"."""
    m = re.fullmatch(r"(.+?) while (.+)", p)
    if not m:
        return None
    when = t.event(m[1])
    if re.match(r"(?:it|they|that)\b", m[2]) and t.it != "This":
        raise Refused(p)
    t.provided.append(Text(t.cards, it=t.it).condition(m[2]))
    return when


# ---- Either of two events ----


def either(t: Text, p: str) -> str | None:
    """ "You cast a black spell or a Swamp you control enters", "~ enters and whenever it attacks"."""
    for at in re.finditer(r" (?:and|or) (?:whenever|when|at) | or ", p):
        first, second = p[: at.start()], p[at.end() :]
        if second.startswith("it "):
            if not first.startswith("~ "):
                continue
            second = "~" + second[2:]
        elif at[0] == " or " and not re.match(
            r"(?:an?|another|one or more|the|you|your|~|enchanted|equipped) ", second
        ):
            # "An opponent sacrifices a nontoken permanent or discards a permanent card".
            who = re.match(rf"(?:{WHO}) ", first)
            # "Play a land or cast a spell from exile": the land comes from there too.
            if not who or (" from " in second and " from " not in first):
                continue
            second = who[0] + second
        states = [deepcopy(t), deepcopy(t)]
        try:
            whens = [u.event(q) for u, q in zip(states, (first, second), strict=True)]
            if any(w.startswith(("State(", "Triggers(")) for w in whens):
                continue
            agree(t, states)
        except Refused:
            continue
        return any_of(whens)
    return None


# ---- Steps ----

STEPS = {
    "upkeep": "Upkeep", "draw step": "Draw", "end step": "End", "combat": "BeginCombat",
    "declare attackers step": "DeclareAttackers", "declare blockers step": "DeclareBlockers",
    "end of combat step": "EndCombat", "postcombat main phase": "PostcombatMain",
    "precombat main phase": "PrecombatMain",
}  # fmt: skip
STEP = "|".join(STEPS)
WHOSE = {
    "your": "You", "each of your": "You", "each": "Players", "the": "Players",
    "each player's": "Players", "each opponent's": "Opponents", "each of your opponents'": "Opponents",
    "enchanted player's": "Host(This)", "enchanted opponent's": "Host(This)",
    "each of enchanted player's": "Host(This)", "each other player's": OTHERS,
}  # fmt: skip


def step(t: Text, p: str) -> str | None:
    if p in ("end of combat on your turn", "the end of combat on your turn"):
        return "Step(step: EndCombat, whose: You)"
    if not p.startswith("the beginning of "):
        return None
    p = p.removeprefix("the beginning of ")
    first = ""
    if p == "each of your main phases":
        return any_of([f"Step(step: {s}, whose: You)" for s in ("PrecombatMain", "PostcombatMain")])
    if m := re.fullmatch(r"(.+?) (first|second) main phase", p):
        if m[1] not in WHOSE:
            return None
        who = WHOSE[m[1]]
        if who != "You":
            t.that_player = "TriggeringPlayer"
        return f"MainPhase(whose: {who}, nth: {NTH[m[2]]})"
    if m := re.fullmatch(r"combat on (.+?) turn", p):
        name = "BeginCombat"
        whose = WHOSE.get(m[1])
    elif m := re.fullmatch(rf"the ({STEP}) of {HOST}'s controller", p):
        name, whose = STEPS[m[1]], "Controller(Host(This))"
    elif m := re.fullmatch(rf"(.+?) first ({STEP}) each turn", p):
        name, whose, first = STEPS[m[2]], WHOSE.get(m[1]), ", first: true"
    elif m := re.fullmatch(rf"(.+?) ({STEP})s?", p):
        name, whose = STEPS[m[2]], WHOSE.get(m[1])
    else:
        return None
    if whose is None:
        return None
    if whose != "You":
        t.that_player = "TriggeringPlayer"
    return f"Step(step: {name}, whose: {whose}{first})"


# ---- Counters ----


def counters(t: Text, p: str) -> str | None:
    if m := re.fullmatch(rf"one or more (?:({COUNTERS}) )?counters are put on (.+)", p):
        s = subject(t, m[2])
        if s.card:
            raise Refused(p)
        t.it, t.much = s.it, "TriggeringAmount"
        if t.together:
            those_at_once(t, False)
            t.much = None
        kind = f'kind: "{m[1]}", ' if m[1] else ""
        return f"CountersPut({kind}what: {listing(s.what)})"
    if m := re.fullmatch(rf"the (\w+) ({COUNTERS}) counter is put on (~|{HOST})", p):
        if m[1] not in NTH:
            return None
        s = subject(t, m[3])
        t.it = s.it
        return f'CountersPut(kind: "{m[2]}", what: {listing(s.what)}, nth: Some({NTH[m[1]]}))'
    if m := re.fullmatch(
        rf"(you remove )?the last ({COUNTERS}) counter (?:is removed )?from"
        r" (?:~|(this card) while it's exiled)",
        p,
    ):
        t.it = "This"
        if m[3]:
            t.works_in = "Exile"
        by = ", by: Some(You)" if m[1] else ""
        return f'LastCounterRemoved(kind: "{m[2]}", what: [This]{by})'
    return None


# ---- All the rest ----


def others(t: Text, p: str) -> str | None:
    if p == "the Ring tempts you":
        return "Does(act: Tempt, who: You)"
    if m := re.fullmatch(r"(an? .*?spell.*?) is cast", p):
        t.it, t.that_player = "Triggering", "TriggeringPlayer"
        return f"Casts(who: Players{with_what(spells(t, m[1]))})"
    if m := re.fullmatch(r"the (\w+) (.*?spell) (?:of|in) a turn is cast", p):
        if m[1] not in NTH:
            return None
        f = with_what(spells(t, f"a {m[2]}"))
        nth_time(t, f"Casts(who: Players{f})", NTH[m[1]])
        t.it, t.that_player = "Triggering", "TriggeringPlayer"
        return f"Casts(who: Players{f})"
    if m := re.fullmatch(r"you or (an? .+? you control) becomes? the target of (.+)", p):
        what = subject(t, m[1]).what
        if not any("In(" in f for f in what):
            what = ["In(Battlefield)", *what]
        by = by_what(t, m[2])
        t.it = None
        return (
            f"Targeted(what: [OneOf([Among(You), {all_of(what)}])]"
            f"{f', by: {listing(by)}' if by else ''})"
        )
    # "At least one other" of a kind attacks with it.
    if m := re.fullmatch(rf"(~|{HOST}) and (?:at least one other|another) (.+?) attack", p):
        s = subject(t, m[1])
        t.it = s.it
        return f"Attacks(what: {listing(s.what)}, with: {listing(t.filters(m[2]))})"
    if m := re.fullmatch(rf"an ability of ({HOST}|an? .+?) is activated{NOT_MANA}", p):
        t.it, t.that_player = None, "TriggeringPlayer"
        return f"Activates(what: {listing(subject(t, m[1]).what)})"
    return None


STATE = re.compile(
    r"(?:you (?:have|control|don't)|an opponent (?:has|controls)|a player (?:has|controls)|no |there |"
    r"~ (?:has|isn't)|~'s (?:power|toughness)) .+|(?:no|there) .+"
)


def state(t: Text, p: str) -> str | None:
    """It triggers because something is so. [CR 603.8]"""
    if not STATE.fullmatch(p):
        return None
    cond = Text(t.cards, it="This").condition(re.sub(r"^~'s ", "its ", p))
    # Nothing that has happened, or was so once.
    if re.search(r"Happened|How(?:Often|Much)|Paid|Now|Triggering|Cast", cond):
        raise Refused(p)
    t.it = "This" if "~" in p else None
    return f"State({cond})"


@more("event", r".+")
def event(t: Text, m: re.Match[str]) -> str:
    p = m[0]
    if '"' in p or ". " in p:
        raise Refused(p)
    for read in (
        step, the_first_time, during, whiles, counters, others, players_do, objects_do, either, state,
    ):  # fmt: skip
        u = deepcopy(t)
        try:
            found = read(u, p)
        except Refused:
            continue
        if found:
            t.__dict__.update(u.__dict__)
            return found
    raise Refused(f"event {p!r}")
