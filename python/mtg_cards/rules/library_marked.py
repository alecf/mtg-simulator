"""Cards in exile with counters on them: "exile it with a hit counter on it", "for each card you own in
exile with a hit counter on it", and cards that something gives suspend.

A counter on a card in exile stays there until the card goes elsewhere. [CR 122.1, 122.2]
"""

from __future__ import annotations

import re
from dataclasses import replace

from ..parse import NUM, TOGETHER, Parser, Refused, Text, listing, more, number, rule
from .library import WHO, Cards, after, first_rule, kind_of, known, pieces, remember, seen

KIND = r"([a-z]+)"
#: "With a hit counter on it", said of cards.
MARKED = rf"with (?:an? )?{KIND} counters? on (?:it|them)"
OWNER = {
    "you own": "OwnedBy(You)",
    "your opponents own": "OwnedBy(Opponents)",
    "an opponent owns": "OwnedBy(Opponents)",
    "you don't own": "Not(OwnedBy(You))",
}
OWNED = rf"(?: ({'|'.join(OWNER)}|they own|that player owns))?"
CARDS = rf"(exiled )?([^.,]*?cards?){OWNED}( in exile)?{OWNED} {MARKED}( from exile)?"
MOVED = re.compile(r'Move\(what: ([^:]+), to: Exile(, face_down: \(\))?(?:, slot: "([^"]+)")?\)')


# ---- With counters ----


@first_rule(
    rf"((?:{WHO} )?(?:may )?exiles? [^.]+?) (?:with|and puts?) (an?|{NUM}) {KIND} counters? on (?:it|them|each of them)"
)
def exile_with(t: Text, m: re.Match[str]) -> list[str]:
    if " until " in m[1] or " instead" in m[0]:
        raise Refused(m[0])
    clause = m[1]
    if t.when.startswith("Discards(") and re.fullmatch(
        r"exile it from (?:their|your) graveyard", clause
    ):
        # If it was put there, and still is.
        slot = t.new_slot()
        one = Cards(f'Slot("{slot}")', False, "Exile", "", "exiled")
        remember(t, pile=one, one=one, taken=())
        return [
            f'Move(what: Those(Triggering, [In(Graveyard)]), to: Exile, slot: "{slot}")',
            f'PutCounters(kind: "{m[3]}", count: {number(m[2])}, on: {one.ref})',
        ]
    out = t.clause(clause)
    found = list(MOVED.finditer(str(out)))
    if len(found) != 1:
        raise Refused(m[0])
    after(t, clause, out)
    s, move = seen(t), found[0]
    if not s.one or s.one.zone != "Exile":
        raise Refused(m[0])
    slot = move[3] or t.new_slot()
    put = (
        f'Move(what: {move[1]}, to: Exile{move[2] or ""}, slot: "{slot}"), '
        f'PutCounters(kind: "{m[3]}", count: {number(m[2])}, on: Slot("{slot}"))'
    )
    one = replace(s.one, ref=f'Slot("{slot}")')
    remember(t, pile=one, one=one, taken=(), chosen=s.chosen)
    return [x.replace(move[0], put) for x in out]


def owner(t: Text, said: str) -> str:
    if said == "they own" and t.subject and t.subject != "You":
        return f"OwnedBy({t.subject})"
    return OWNER.get(said) or f"OwnedBy({t.player('that player')})"


def marked(t: Text, m: re.Match[str], at: int = 0) -> list[str]:
    was, kind, one, there, other, counter, away = (m[at + i] for i in range(1, 8))
    if not (was or there or away) or one and other or kind.startswith(("a ", "an ", "target ")):
        raise Refused(m[0])
    own = [owner(t, x) for x in (one, other) if x]
    return [*kind_of(t, kind), "In(Exile)", *own, f'HasCounter(Some("{counter}"))']


@more("filters", CARDS)
def marked_filters(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return marked(t, m)


@more("thing", rf"(?:(?:all|each)(?: of)? (?:the )?){CARDS}")
def marked_cards(t: Text, m: re.Match[str]) -> str:
    return f"All({listing(marked(t, m))})"


# ---- Playing them ----


@more(
    "static",
    rf"(?:(During your turn), )?[Yy]ou may (play lands and cast spells|play cards|cast spells|play) (?:from among )?{CARDS}\.",
)
def play_marked(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p)
    f = marked(t, m, 2)
    if "play" not in m[2]:
        f.append("Not(Type(Land))")
    when = ", only_if: Some(TurnOf(You))" if m[1] else ""
    return [f"MayPlay(what: All({listing(f)}){when})"]


@rule(
    rf"you may cast (an?|any number of) (?:(.+?) )?spells? from among {CARDS} without paying (?:its|their) mana costs?"
)
def cast_marked(t: Text, m: re.Match[str]) -> list[str]:
    f = marked(t, m, 2)
    many = ", any_number: true" if m[1].startswith("any") else ""
    only = f", only: {listing(kind_of(t, m[2] + ' card'))}" if m[2] else ""
    remember(t, pile=None, one=None, taken=())
    return [f"CastFree(what: All({listing(f)}){many}{only})"]


# ---- Instead of the graveyard ----


def also(kind: str, n: str) -> str:
    """`Counters` is only for what enters the battlefield."""
    return f'Also([PutCounters(kind: "{kind}", count: {number(n)}, on: Now(Triggering))])'


@more(
    "static",
    rf"If (an?|another) ([^,]+?) would die, (?:instead exile it|exile (?:it|that card) instead|exile (?:it|that card)) "
    rf"(?:with|and put) (an?|{NUM}) {KIND} counters? on it(?: instead)?\.",
)
def dies_marked(p: Parser, m: re.Match[str]) -> list[str]:
    if ("instead exile" in m[0]) == m[0].endswith("instead."):
        raise Refused(m[0])
    f = [*Text(p).filters(m[2]), *(["Other"] if m[1] == "another" else [])]
    return [
        f"Replace(would: Move(what: {listing(f)}, from: Battlefield, to: Graveyard), does: "
        f"[To(zone: Exile), {also(m[4], m[3])}])"
    ]


@first_rule(
    rf"exile (?:that card|it) (?:with (an?|{NUM}) {KIND} counters? on it )?instead of putting it into (?:your|its owner's|a) graveyard as it resolves"
)
def as_it_resolves(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 608.2n]"""
    if not t.when.startswith("Casts(") or t.targets:
        raise Refused(m[0])
    f = t.when
    if "Not(CastFrom" in f or not ("Type(Instant)" in f or "Type(Sorcery)" in f):
        raise Refused(m[0])
    put = f", {also(m[2], m[1])}" if m[2] else ""
    remember(t, pile=None, one=None, taken=())
    return [
        "Rules(rules: [Replace(would: Move(what: [Among(Triggering)], to: Graveyard, resolving: true), "
        f"does: [To(zone: Exile){put}])], until: Forever)"
    ]


# ---- Suspend ----

SUSPENDED = (
    "If(cond: Not(Is({card}, [Has(Suspend)])), then: "
    "[Lasting(what: {card}, does: [Gain([Keyword(SuspendOnly)])], until: Forever)])"
)


@rule(r"if (it|that card|the exiled card) doesn't have suspend, (?:it|that card) gains suspend")
def gains_suspend(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 702.62a]"""
    card = known(t, "that card")
    if not card or card.many or card.zone != "Exile" or not card.ref.startswith("Slot("):
        raise Refused(m[0])
    return [SUSPENDED.format(card=card.ref)]


@rule(rf"put (an?|{NUM}) {KIND} counters? on (?:it|that card)")
def put_there(t: Text, m: re.Match[str]) -> list[str]:
    card = known(t, "that card")
    if not card or card.many or card.zone != "Exile" or not card.ref.startswith("Slot("):
        raise Refused(m[0])
    remember(t)
    return [f'PutCounters(kind: "{m[2]}", count: {t.amount(m[1])}, on: {card.ref})']


@rule(
    rf"counter (target [^.]+?)\. If (?:the|that) spell is countered this way, exile it with (an?|{NUM}) time counters on it "
    r"instead of putting it into its owner's graveyard\. If it doesn't have suspend, it gains suspend"
)
def delay(t: Text, m: re.Match[str]) -> list[str]:
    """A spell that can't be countered goes on. A copy ceases to exist. [CR 701.6a, 707.10a]"""
    ref = t.target(m[1])
    slot = t.new_slot()
    card = f'Slot("{slot}")'
    remember(t, pile=None, one=None, taken=())
    return [
        f"CounterTo(what: {ref}, to: Exile)",
        f'Note(what: Those(Now({ref}), [In(Exile)]), slot: "{slot}")',
        f'PutCounters(kind: "time", count: {number(m[2])}, on: {card})',
        SUSPENDED.format(card=card),
    ]


@more("thing", r"the spell you cast")
def spell_cast(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Casts(who: You") or t.targets:
        raise Refused(m[0])
    return "Triggering"


@rule(r"time travel (twice|three times)")
def travels(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause("time travel") * (2 if m[1] == "twice" else 3)


# ---- What few cards do with them ----


@more("static", r"~ has all activated abilities of all (.+)\.")
def has_abilities_of(p: Parser, m: re.Match[str]) -> list[str]:
    n = re.fullmatch(CARDS, m[1])
    if not n:
        raise Refused(m[0])
    return [f"Static(what: [This], does: [GainActivated(All({listing(marked(Text(p), n))}))])"]


@first_rule(
    rf"choose (another )?target creature\. Its controller may exile it with an? {KIND} counter on it"
)
def its_controller_exiles(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target(f"{m[1] or ''}target creature")
    slot = t.new_slot()
    return [
        f'May(who: Controller({ref}), then: [Move(what: {ref}, to: Exile, slot: "{slot}"), '
        f'PutCounters(kind: "{m[2]}", count: N(1), on: Slot("{slot}"))])'
    ]


@first_rule(
    rf"you may remove an? {KIND} counter from a card that player owns in exile\. If you do, (.+)"
)
def off_one_of_theirs(t: Text, m: re.Match[str]) -> list[str]:
    if ". " in m[2]:
        raise Refused(m[0])
    who, slot = t.player("that player"), t.new_slot()
    t.subject = "You"  # It is you who has done it.
    card = f'Slot("{slot}")'
    done = t.effects(m[2] + ".")
    return [
        f'Choose(from: [In(Exile), OwnedBy({who}), HasCounter(Some("{m[1]}"))], min: N(0), slot: "{slot}")',
        f'If(cond: Is({card}, []), then: [RemoveCounters(kind: Some("{m[1]}"), count: Some(N(1)), from: {card}), '
        f"{listing(done)[1:]})",
    ]


@first_rule(rf"copy each {CARDS}\. You may cast the copies")
def copy_marked(t: Text, m: re.Match[str]) -> list[str]:
    """They are paid for. [CR 707.12a]"""
    slot, one = t.new_slot(), t.new_slot()
    return [
        f'CopyCard(what: All({listing(marked(t, m))}), slot: "{slot}")',
        f'ForEach(what: Slot("{slot}"), slot: "{one}", do: [CastPaying(what: Slot("{one}"))])',
    ]


# ---- "You may ... and put a counter on it" ----


def counters_can_come(parser: object, abilities: list[str]) -> list[str]:
    """Whether somebody may do something is asked before it is done, and counters on what is only
    found then would seem to go on nothing: they are put there if it was found."""
    out = []
    for text in abilities:
        at = 0
        while (at := text.find("May(", at)) >= 0:
            at += len("May(")
            then = next((p for p in pieces(text[at:]) if p.startswith("then: [")), "")
            effects, made = pieces(then.removeprefix("then: [")), set[str]()
            for i, e in enumerate(effects):
                on = re.search(r'\bon: (Slot\("([^"]+)"\))', e)
                if e.startswith("PutCounters(") and on and on[2] in made:
                    effects[i] = f"If(cond: Is({on[1]}, []), then: [{e}])"
                made |= set(re.findall(r'\b(?:slot|all|other): "([^"]+)"', e))
            text = text[:at] + text[at:].replace(then, f"then: [{', '.join(effects)}]", 1)
        out.append(text)
    return out


TOGETHER.append(counters_can_come)
