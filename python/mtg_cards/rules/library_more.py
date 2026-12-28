"""More that is done with cards in graveyards, hands, and exile, a sentence at a time."""

from __future__ import annotations

import re
from contextlib import suppress
from copy import deepcopy
from dataclasses import replace

from ..parse import COUNTERS, NUM, Parser, Refused, Text, line_rule, listing, more, rule
from ..ron import nodes, read
from ..several import ACTS
from .choices_votes import all_who_want
from .library import (
    KEPT,
    PLACE,
    WHO,
    Cards,
    before,
    by_whom,
    first_rule,
    kind_of,
    known,
    place,
    plain_kind,
    put,
    remember,
    seen,
    whose,
)
from .library_hand import by
from .library_play import done_to

# ---- Whole graveyards ----

ALL_OF = {
    "all graveyards": "", "each player's graveyard": "", "all opponents' graveyards": "Opponents",
    "each opponent's graveyard": "Opponents", "your graveyard": "You",
}  # fmt: skip


@rule(
    rf"(?:({WHO}) )?exiles? ({'|'.join(ALL_OF)}|target (?:player|opponent)'s graveyard|(?:their|that player's) (?:graveyard|hand)|your hand|"
    r"(?:your|their) hand and graveyard)"
)
def exile_all_of(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    if m[2] in ALL_OF:
        of, zones = ALL_OF[m[2]], ["Graveyard"]
    else:
        owner, _, zone = m[2].partition("hand" if " hand" in m[2] else "graveyard")
        of = whose(t, owner.strip(), who)
        zones = [z for z in ("Hand", "Graveyard") if z.lower() in m[2]]
    owned = [f"OwnedBy({of})"] if of else []
    refs = [f"All({listing([f'In({z})', *owned])})" for z in zones]
    what = refs[0] if len(refs) == 1 else f"Each({listing(refs)})"
    slot = t.new_slot()
    cards = Cards(f'Slot("{slot}")', True, "Exile", of or "Players", "exiled")
    remember(t, pile=cards, taken=(), one=cards)
    return [f'Move(what: {what}, to: Exile, slot: "{slot}")']


@more("filters", r"(cards?) in a graveyard (other than a basic land card)")
def not_a_basic_land(t: Text, m: re.Match[str]) -> list[str]:
    return ["In(Graveyard)", *kind_of(t, f"{m[1]} {m[2]}")]


@more("filters", r"(.+?cards?) (?:from|in) (?:graveyards|a graveyard|all graveyards)")
def in_any_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    return [*plain_kind(t, m[1]), "In(Graveyard)"]


@more("filters", r"(.+?cards?|card) (?:from|in) an opponent's graveyard")
def in_their_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    return [*plain_kind(t, m[1]), "In(Graveyard)", "OwnedBy(Opponents)"]


# ---- Whose they are ----


@rule(rf"(~|(?:up to one )?target [^.]+?)'s owner (shuffles it into their library|puts it {PLACE})")
def owner_does(t: Text, m: re.Match[str]) -> list[str]:
    ref = "This" if m[1] == "~" else t.target(m[1])
    if t.moved and ref == t.it:
        ref = f"Now({ref})"
    owner = f"Owner({ref})"
    if m[1] != "~" and t.players[-1]:
        raise Refused(m[0])
    t.subject = owner
    if m[2].startswith("shuffles"):
        return [f"Move(what: {ref}, to: Library)", f"Shuffle(who: {owner})"]
    return put(t, Cards(ref), place(t, m[2].removeprefix("puts it "), owner), owner)


@rule(
    rf"(target player|target opponent) shuffles? (up to {NUM}|any number of|{NUM}) target (.*?cards?) from their graveyard into their library"
)
def shuffles_their_targets(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    ref = t.target(f"{m[2]} target {m[3]} from your graveyard")
    # From the graveyard of that player, and no other.
    t.targets[-1] = t.targets[-1].replace("OwnedBy(You)", f"OwnedBy({who})")
    if f"OwnedBy({who})" not in t.targets[-1]:
        raise Refused(m[0])
    t.subject = who
    return [f"Move(what: {ref}, to: Library)", f"Shuffle(who: {who})"]


@rule(
    rf"(?:({WHO}) )?(may )?puts? (an?|{NUM}) cards? (an opponent owns|your opponents own) from exile into (?:that player's|their owners'|its owner's) graveyards?"
)
def processes(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    if who != "You":
        raise Refused(m[0])
    slot = t.new_slot()
    n = t.amount(m[3])
    count = "" if n == "N(1)" else f"min: {n}, max: {n}, "
    if n != "N(1)" and m[2]:
        raise Refused(m[0])  # All of them or none.
    count = "min: N(0), " if m[2] else count
    cards = Cards(f'Slot("{slot}")', n != "N(1)", "Graveyard", "Opponents", "moved")
    remember(t, pile=None, taken=(), one=cards, chosen=bool(m[2]))
    return [
        f'Choose(from: [In(Exile), OwnedBy(Opponents)], {count}slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Graveyard)',
    ]


# ---- What somebody may have a player do ----

VERBS = {"mill": "mills", "discard": "discards", "draw": "draws", "lose": "loses", "gain": "gains"}


@rule(
    rf"(you|target opponent|target player|that player|they|an opponent) may have (you|target player|target opponent|that player|each opponent|each player) ({'|'.join(VERBS)}) (.+)"
)
def may_have(t: Text, m: re.Match[str]) -> list[str]:
    if m[1] == "an opponent" or ". " in m[4]:
        raise Refused(m[0])
    who = t.player(m[1])
    verb = m[3] if m[2] == "you" else VERBS[m[3]]
    found = t.effects(f"{m[2]} {verb} {m[4]}.")
    remember(t, pile=None, one=None, taken=())
    return [f"May({by(who)}then: {listing(found)})"]


VERB = r"(?:^|(?<= and )|(?<=, then )|(?<=, ))([a-z]+)(?= )"
IN_TURN = (
    r"(discard|draw|search|sacrifice|return|pay|create|have|mill|destroy|shuffle|scry|lose|gain|untap|tap|"
    r"attach|exchange|exile the top|exile cards|reveal the top)\b[^.]*"
)


#: What a player does, not an object.
THEY_DO = "Scry|Surveil|Investigate|Proliferate"
#: What stands before that in the same parentheses.
REST = r"(?:[^()]|\([^()]*\))*?\b"


@first_rule(
    rf"(each player|each opponent|each other player) may ({IN_TURN})(?:\. If (?:they|that player|a player|the player) (do|does|don't|doesn't), ([^.]+))?"
)
def each_may(t: Text, m: re.Match[str]) -> list[str]:
    """One after the other decides, and does what others can't see happen."""
    if "at once" in t.notes:
        raise Refused(m[0])
    if not m[4] and m[2].startswith(("return ", "search ")):
        # There are words for all of them doing it at the same time. [CR 101.4]
        u = deepcopy(t)
        u.notes["at once"] = "yes"
        with suppress(Refused):
            found = u.clause(m[0])
            t.__dict__.update(u.__dict__)
            del t.notes["at once"]
            return found
    if m[4] and m[0].lower() not in t.cards.about.lower():
        raise Refused(m[0])  # That was "each player who doesn't": all of them at the same time.
    who, before = t.player(m[1]), (t.that_player, t.players)
    if m[2].startswith("pay ") or re.search(r"\btarget\b", m[0]):
        raise Refused(m[0])
    if not m[4]:
        # What all of them can do at once is done after everybody has decided. [CR 101.4]
        with suppress(Refused):
            return all_who_want(t, who, m[2])
    slot = t.new_slot()
    one = f'Slot("{slot}")'
    t.that_player, t.players, t.subject = one, [False] * len(t.players), None
    verb = re.sub(VERB, lambda v: v[1] + ("es" if v[1].endswith(("ch", "sh")) else "s"), m[2])
    for said in (verb, m[2]):
        u = deepcopy(t)
        try:
            found = u.effects(f"that player {said}.")
            break
        except Refused as e:
            failed = e
    else:
        raise failed
    or_else = ""
    if m[4]:
        rest = u.effects(f"{m[5]}.")
        if "n't" in m[4]:
            or_else = f", or_else: {listing(rest)}"
        else:
            found += rest
    # "Scry 2" says nothing of who does it, which would be you.
    found = [
        re.sub(rf"Act\(act: ({THEY_DO})(?=[,)])(?!{REST}who: )", rf"Act(act: \1, who: {one}", f)
        for f in found
    ]
    if re.search(rf"Act\(act: \w+(?=[,)])(?!{REST}(?:who|what): )", str(found)):
        raise Refused(f"who does {m[0]!r}")
    if "who: You" in str(found) and " you " not in f" {m[0]} ":
        raise Refused(f"who does {m[0]!r}")
    if any(n.name in ACTS for f in found for n in nodes(read(f))):
        raise Refused(f"one player after the other: {m[0]!r}")  # [CR 101.4]
    t.slots, t.used_x = u.slots, u.used_x
    t.that_player, t.players = before
    t.subject = None
    remember(t, pile=None, one=None, taken=())
    asked = f"May(who: {one}, then: {listing(found)}{or_else})"
    if or_else and re.match(rf"(?:Sacrifice|Discard)\(who: {re.escape(one)}, ", found[0]):
        # Who has nothing to give up doesn't do it.
        given = re.fullmatch(rf"(Sacrifice)\(who: {re.escape(one)}, (what: \[[^\"]+\])\)", found[0])
        if len(found) > 1 or not given:
            raise Refused(m[0])
        asked = f"MayPay(who: {one}, cost: [{given[1]}({given[2]})]{or_else})"
    return [f'ForEach(what: {who}, slot: "{slot}", do: [{asked}])']


@first_rule(r"you may ((?:reveal (?:it|that card) and|look at the top [^.]+, then put) [^.]+)")
def may_show_and(t: Text, m: re.Match[str]) -> list[str]:
    t.subject = None
    found = t.effects(f"{m[1]}.")
    if one := seen(t).one:
        # What was looked at in any case doesn't show that it was done: only that it was moved does.
        shows = f"slot: {one.ref[5:-1]}" in str(found)
        remember(t, one=one, chosen=True, did="" if shows else KEPT)
    return [f"May(then: {listing(found)})"]


# ---- For each of the cards ----

COUNTABLE = re.compile(
    r"(?:(?:you |each opponent |each player )?(?:creates? an? |gains? \d+ life|loses? \d+ life|draws? an? card|put an? [+-])"
    r"|(?:creatures you control|~) gets? [+-]\d+/[+-]\d+ until end of turn$)"
)


@rule(
    r"for each ([^,]*?cards?|creature|permanent) (milled|discarded|exiled|revealed) this way, ([^.]+)"
)
def each_done(t: Text, m: re.Match[str]) -> list[str]:
    """The same as "... for each of them" at the end of the sentence."""
    out: list[str] = []
    for part in re.split(r" and (?=you |each |~ )", m[3]):
        if not COUNTABLE.match(part) or re.search(r"\b(?:its?|that|those|for each)\b", part):
            raise Refused(m[0])
        out += t.clause(f"{part} for each {m[1]} {m[2]} this way")
    return out


# ---- Casting them at once ----


#: Only on its way from the stack: a creature that it becomes can die as usual.
EXILED = "Replace(would: Move(what: [Among(Now({}))], from: Stack, to: Graveyard), does: [To(zone: Exile)])"


# ---- Afterwards ----


@rule(
    r"when you (?:do|(discard|exile|mill|reveal) (an?|one or more) ([^.,]*?cards?) this way), (.+)"
)
def when_done(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 603.12]"""
    s = seen(t)
    if m[1]:
        done = {"discard": "discarded", "exile": "exiled", "mill": "milled", "reveal": "revealed"}
        cond = t.condition(
            f"{'a' if m[2] != 'an' else 'an'} {m[3].removesuffix('s') if m[2] == 'one or more' else m[3]} was {done[m[1]]} this way"
        )
    else:
        # Even what you have to do can be impossible: to discard a card.
        if not s.one or not (s.chosen or s.one.how == "discarded") or not s.fresh:
            raise Refused(m[0])
        cond = f"Is({s.did or s.one.ref}, [])"
    if t.targets or ". " in m[4]:
        raise Refused(m[0])
    u = Text(t.cards, it=t.it, that_player=t.that_player, that_other=t.that_other, spell=t.spell)
    u.has_x, u.slots, u.seen, u.begun = t.has_x, t.slots, t.seen, True
    if m[1] and (did := next((c for c in reversed(before(s)) if c.how == done[m[1]]), None)):
        # "That card" is what this is about, whatever was done since.
        u.seen = replace(s, pile=did, one=did, taken=(), fresh=True, new=False, did="")
        u.much = f"Count({done_to(t, m[3] if m[3].endswith('s') else m[3], done[m[1]])})"
    body = u.body(m[4] + ".")
    t.slots, t.used_x = u.slots, t.used_x or u.used_x
    return [f"If(cond: {cond}, then: [Reflexive(body: {body})])"]


@more("condition", r"you (didn't|don't) put (?:a|the|that|any) cards? into your hand(?: this way)?")
def none_in_hand(t: Text, m: re.Match[str]) -> str:
    s = seen(t)
    if not s.kept:
        raise Refused(m[0])
    return f"Not(Is({KEPT}, []))"


@more(
    "condition",
    r"(it|that card|the (?:\w+ )?card)(?:'s| is| was| isn't| wasn't) (?:an? )?(.*?card(?: (?:of|that|with|named) [^.,]+)?)",
)
def like_that(t: Text, m: re.Match[str]) -> str:
    """ "If it's a creature card", about a card that was just revealed or moved."""
    cards = known(t, m[1])
    if not cards or cards.many or not (f := kind_of(t, m[2])):
        raise Refused(m[0])
    if seen(t).did.startswith('Slot("then'):
        raise Refused("whether that is asked of a card that may have been moved")
    found = f"Is({cards.ref}, {listing(f)})"
    return f"Not({found})" if "n't" in m[0] else found


@line_rule(
    r"((?:When|Whenever|At) (?:you cycle this card\b|[^\"]*\b(?:return|exile) this card from your graveyard\b|"
    r"(?:~|this card) is put into your graveyard from your library, )[^\"]*)"
)
def triggers_of_a_spell(p: Parser, m: re.Match[str]) -> list[str]:
    """What works in a graveyard, or as it is cycled, isn't what an instant does as it resolves."""
    return [Text(p).trigger(re.sub(r"^When this card is put", "When ~ is put", m[1]))]


# ---- Numbers ----


@more("value", r"the greatest number of cards a player (discarded|milled) this way")
def most_of_all(t: Text, m: re.Match[str]) -> str:
    raise Refused(m[0])


@more("value", r"half (?:their|that player's|your) library, rounded (up|down)")
def half_library(t: Text, m: re.Match[str]) -> str:
    raise Refused(m[0])


@rule(
    rf"(?:({WHO}) )?(may )?(mills?|exiles?) half (?:(?:their|your) library|the top half of (?:their|your) library), rounded (up|down)"
)
def mills_half(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    if who in ("Players", "Opponents") or m[2] or m[3].startswith("exile"):
        raise Refused(m[0])
    up = ", up: true" if m[4] == "up" else ""
    return [f"Mill(who: {who}, count: Half(of: CardsIn(Library, {who}){up}))"]


# ---- Face down ----


@rule(r"(manifest|cloak) the top (?:(\w+) cards|card) of your library")
def manifests(t: Text, m: re.Match[str]) -> list[str]:
    # [CR 701.40a, 701.40e] Several are put there one at a time.
    if m[1] == "cloak":
        raise Refused(m[0])
    n = t.amount(m[2]) if m[2] else "N(1)"
    if n != "N(1)":
        raise Refused(m[0])
    slot = t.new_slot()
    cards = Cards(f'Slot("{slot}")', False, "Battlefield", "You", "manifested")
    remember(t, pile=cards, taken=(), one=cards)
    return [f'Move(what: Top(), to: Battlefield, face_down: (manifest: true), slot: "{slot}")']


# ---- Commanders ----


@rule(r"put your commander into your hand from the command zone")
def commander_to_hand(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Choose(from: [In(Command), Commander, OwnedBy(You)], slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Hand)',
    ]


# ---- From the graveyard by itself ----


@rule(
    r"(you may )?(return|put) (?:this card|~) from your graveyard ((?:to|onto) (?:your hand|the battlefield)[^.]*?)"
)
def returns_itself(t: Text, m: re.Match[str]) -> list[str]:
    """An ability that says so works only in the graveyard, unless it triggers as the card goes there.
    [CR 113.6m]"""
    if t.spell or "This" in t.when or not t.when or t.works_in not in (None, "Graveyard"):
        raise Refused(m[0])
    if not re.fullmatch(
        rf"(?:to|onto) (?:your hand|the battlefield(?: tapped)?(?: with (?:an? |{NUM} )(?:{COUNTERS}) counters? on it)?(?: attached to that creature)?)",
        m[3],
    ):
        raise Refused(m[0])
    t.works_in = "Graveyard"
    where = m[3].replace("to your hand", "to your hand")
    out = put(t, Cards("This"), place(t, where, "You"))
    slot = t.new_slot()
    out[-1] = f'{out[-1][:-1]}, slot: "{slot}")'
    zone = "Hand" if "hand" in where else "Battlefield"
    cards = Cards(f'Slot("{slot}")', False, zone, "You", "moved")
    remember(t, pile=None, taken=(), one=cards, chosen=bool(m[1]))
    return [f"May(then: {listing(out)})"] if m[1] else out


@more("filters", r"(?:(.*?) )?cards (?:from|in) (?:all )?graveyards")
def cards_in_graveyards(t: Text, m: re.Match[str]) -> list[str]:
    return [*(kind_of(t, f"{m[1]} card") if m[1] else []), "In(Graveyard)"]


@more("condition", r"you (?:don't|didn't) put (?:the|that) card onto the battlefield(?: this way)?")
def not_put_there(t: Text, m: re.Match[str]) -> str:
    """Of a card that you may have put there just before."""
    s = seen(t)
    if not s.one or s.one.many or not s.did.startswith('Slot("then') or not s.chosen:
        raise Refused(m[0])
    return f"Not(Is({s.did}, []))"
