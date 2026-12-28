""" "For each opponent, ...", "for each creature exiled this way, ...": the same for each of several."""

from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import replace

from ..parse import Refused, Text, last_rule, listing
from ..ron import Node, Tree, read, write
from ..several import everybody
from .library import Cards, Seen, kind_of, name_later, seen
from .library_play import done_to

THEIRS = r"(?:that player|that opponent|they)"
#: What can be done for one after the other, as nothing depends on its happening to all at once.
IN_TURN = {"May", "MayPay", "Draw", "Create", "Search", "Move", "Shuffle", "Reveal", "Choose", "If"}


@last_rule(r"for each (opponent|player), ([^.\"]*?\btarget [^.\"]+)")
def target_for_each(t: Text, m: re.Match[str]) -> list[str]:
    """As many targets for each of them. [CR 608.2f]"""
    several, text = m[1] == "opponent", m[2]
    if t.targets or len(re.findall(r"\btarget\b", text)) != 1:
        raise Refused(m[0])
    any_ = "an opponent" if several else ""
    said = re.sub(rf"(target [^,]*?) {THEIRS} controls?\b", rf"\1{' ' + any_ + ' controls' if any_ else ''}",
                  text, count=1)  # fmt: skip
    if said == text:
        said = re.sub(r"(target [^,]*?) (from|in) that (?:player|opponent)'s graveyard\b",
                      rf"\1 \2 {any_ + chr(39) + 's' if any_ else 'a'} graveyard", text, count=1)  # fmt: skip
    if said == text or re.search(rf"\b{THEIRS}\b|\btheir\b", said):
        raise Refused(m[0])
    found = t.clause(said)
    if len(t.targets) != 1 or t.players[0] or re.search(r"max: (?!N\(1\))|divide", t.targets[0]):
        raise Refused(m[0])
    one = "" if "max:" in t.targets[0] else ", max: N(1)"
    who = "Opponents" if several else "Players"
    t.targets[0] = f"{t.targets[0][:-1]}{one}, each: {who})"
    return found


@last_rule(r"for each (opponent|player), ([^.\"]+)")
def in_turn(t: Text, m: re.Match[str]) -> list[str]:
    """One after the other."""
    if t.players or not re.search(rf"\b{THEIRS}\b|\btheir\b", m[2]) or "target" in m[2]:
        raise Refused(m[0])
    before = t.that_player
    t.that_player = 'Slot("they")'
    does = t.effects(m[2] + ".")
    t.that_player = before
    for e in does:
        node = read(e)
        if not isinstance(node, Node) or node.name not in IN_TURN or 'Slot("they")' not in e:
            raise Refused(m[0])
    who = "Opponents" if m[1] == "opponent" else "Players"
    t.unclear, t.made = True, None
    return [write(e) for e in everybody(t, who, [read(e) for e in does])]


# ---- "For each creature destroyed this way, its controller ..." ----

DID = r"(destroyed|exiled|sacrificed|milled|discarded|revealed)"
#: What a permanent is, and not a card: "for each permanent exiled this way" is about what it was.
BEING = r"(?:creature|permanent|artifact|enchantment|land|planeswalker|token)"


def earlier(t: Text, found: list[str], how: str) -> tuple[list[str], Cards]:
    """The cards that were discarded before others were drawn."""
    name = {"milled": "Mill", "discarded": "Discard"}.get(how)
    at = [i for i, f in enumerate(found) if name and f.startswith(f"{name}(")]
    if len(at) != 1:
        raise Refused(f"cards {how} this way")
    f = found[at[0]]
    if "slot:" in f:
        raise Refused(f)
    pile = Cards('Slot("gone")', many=True, zone="Graveyard", how=how)
    return [*found[: at[0]], f'{f[:-1]}, slot: "gone")', *found[at[0] + 1 :]], pile


def much(was: Tree | None, count: Tree) -> Tree:
    if was is None or was == read("N(1)"):
        return count
    if isinstance(was, Node) and was.name == "N" and was.fields:
        return Node("Times", [("", was.fields[0][1]), ("", count)])
    raise Refused(f"{write(was)} times {write(count)}")


def times(effect: str, those: str) -> str:
    """The same so many times as great: "for each land card exiled this way, create a token"."""
    node, count = read(effect), read(f"Count({those})")
    assert isinstance(node, Node)
    if node.name in ("Draw", "Create", "PutCounters"):
        node.set("count", much(node.get("count"), count))
    elif node.name in ("GainLife", "LoseLife", "Damage"):
        node.set("amount", much(node.get("amount"), count))
    elif m := re.fullmatch(r"AddMana\(\[(\w+)\]\)", effect):
        return f"AddManaOf(choices: These([{m[1]}]), count: Count({those}))"
    elif node.name == "Lasting" and re.search(r"does: \[Boost\([^\[\]]*\)\]", effect):
        [boost] = node.get("does")  # type: ignore[misc]
        assert isinstance(boost, Node)
        none = read("N(0)")
        boost.fields = [(k, v if v == none else much(v, count)) for k, v in boost.fields or []]
    elif node.name == "Act":
        # One after the other, as it says.
        return f'ForEach(what: {those}, slot: "one", do: [{effect}])'
    else:
        raise Refused(effect)
    return write(node)


def those_done(t: Text, found: list[str], kind: str, how: str) -> tuple[list[str], str]:
    """What was done, noting to what, and those of the things that it did happen to."""
    if kind.endswith("card"):
        pile = seen(t).pile
        if not pile or pile.how != how:
            found, pile = earlier(t, found, how)
            t.seen = Seen(pile=pile)
        return found, done_to(t, kind, how)
    if not re.search(rf"\b{BEING}$", kind):
        raise Refused(f"{kind} {how} this way")
    filters = [] if kind == "permanent" else Text(t.cards).filters(kind)
    if any(re.search(r"Controlled|Other|\bIn\(", f) for f in filters):
        raise Refused(f"{kind} {how} this way")
    slot, last = "gone", found[-1]
    here = f'Among(Slot("{slot}"))'
    if how == "sacrificed" and last.startswith("Sacrifice(") and "slot:" not in last:
        found = [*found[:-1], f'{last[:-1]}, slot: "{slot}")']
    elif (
        how == "destroyed"
        and (m := re.fullmatch(r"Destroy(?:ForGood)?\((.+)\)", last))
        or (how == "exiled" and (m := re.fullmatch(r"Move\(what: (.+), to: Exile\)", last)))
    ):
        if re.search(r"\bTop\(|\bIn\(", m[1]):
            raise Refused(f"{kind} {how} this way")
        found = [*found[:-1], f'Note(what: {m[1]}, slot: "{slot}")', last]
        # What is still there wasn't.
        filters = [*filters, f"Not(Among(All([{here}])))"]
    else:
        raise Refused(f"{kind} {how} this way")
    return found, f'Those(Slot("{slot}"), {listing(filters)})' if filters else f'Slot("{slot}")'


@last_rule(rf"((?:[^.\"]+\. )*[^.\"]+)\. (?:Then )?[Ff]or each ([^,.]+?) {DID} this way, (.+)")
def each_done(t: Text, m: re.Match[str]) -> list[str]:
    """One after the other, as each has its own controller. [CR 608.2c]"""
    if re.search(r"\. ", re.sub(r'"[^"]*"', "", m[4])):
        raise Refused(m[0])
    first = t.effects(m[1] + ".")
    if len(first) == 1 and (may := re.fullmatch(r"May\(then: \[(.+)\]\)", first[0])):
        # Without it there is nothing that any of this would be about.
        inner = read(f"[{may[1]}]")
        assert isinstance(inner, list)
        found, those = those_done(t, [write(e) for e in inner], m[2], m[3])
        return [f"May(then: {listing([*found, *for_those(t, those, m[2], m[4])])})"]
    found, those = those_done(t, first, m[2], m[3])
    does = for_those(t, those, m[2], m[4])
    return [*name_later(found, does), *does]


def for_those(t: Text, those: str, kind: str, text: str) -> list[str]:
    """The same for each of those of a kind, one after the other."""
    one = deepcopy(t)
    one.it, one.that_other, one.unclear = 'Slot("one")', None, False
    one.that_player = 'Controller(Slot("one"))' if "controller" in text else None
    one.made = one.much = one.group = None
    for a_kind in ("one", "creature", "permanent", "artifact", "enchantment", "land", "token"):
        one.known_as[f"that {a_kind}"] = 'Slot("one")'
    one.known_as["it"] = 'Slot("one")'
    one.seen = Seen()
    if kind.endswith("card"):
        pile = seen(t).pile
        assert pile is not None
        one.seen = Seen(one=Cards('Slot("one")', zone=pile.zone, how=pile.how), fresh=True)
    does = one.effects(
        re.sub(r"^then |^you (?=investigate|draw|create|put)", "", text).removesuffix(".") + "."
    )
    if len(one.targets) > len(t.targets):
        raise Refused(text)
    t.used_x |= one.used_x
    if 'Slot("one")' not in str(does):
        t.unclear, t.made = True, None
        # The next sentence can be about others of them.
        t.seen = replace(seen(t), new=True) if kind.endswith("card") else Seen()
        return [times(e, those) for e in does]
    for e in does:
        node = read(e)
        if not isinstance(node, Node) or node.name not in IN_TURN | {
            "Damage",
            "LoseLife",
            "GainLife",
            "Attach",
            "PutCounters",
            "ChooseWord",
            "ForEach",
        }:
            raise Refused(text)
    t.slots, t.unclear, t.made = one.slots, True, None
    # What wasn't moved is still there: "then exile the rest".
    pile = seen(t).pile if kind.endswith("card") else None
    there = pile and pile.zone == "Library"
    t.seen = Seen(pile=pile, taken=("In(Library)",), new=True) if there else Seen()
    if 'slot: "paid"' in str(does):
        does = ['Note(what: Each([]), slot: "paid")', *does]  # Whoever paid for the one before.
    if re.search(r'Each\(\[Slot\("(it[^"]*)"\), [^\]]*\]\), slot: "\1"', str(does)):
        raise Refused("what was chosen for the one before")
    role = re.fullmatch(r'(Create\(token: Named\(\w+Role\), attached: )Slot\("one"\)\)', does[0])
    if role and len(does) == 1:
        return [f"{role[1]}{those})"]  # They are all created at once.
    if together := all_at_once(does):
        return [f'ForEach(what: {those}, slot: "one", do: {listing(together[0])})', *together[1]]
    return [f'ForEach(what: {those}, slot: "one", do: {listing(does)})']


@last_rule(
    rf"([^.\"]+)\. For each ([^,.]+?) {DID} this way, its controller searches their library for an? "
    r"([^,.\"]+ card)\. Those players put those cards onto the battlefield( tapped)?, then shuffle"
)
def each_searches(t: Text, m: re.Match[str]) -> list[str]:
    """Winds of Abandon: whoever had two of them searches twice, and shuffles once."""
    found, those = those_done(t, t.effects(m[1] + "."), m[2], m[3])
    if m[2].endswith("card"):
        raise Refused(m[0])
    what = listing([*kind_of(t, m[4]), 'Not(Among(Slot("all found")))'])
    one = 'Controller(Slot("one"))'
    t.unclear, t.made = True, None
    return [
        *found,
        f'ForEach(what: {those}, slot: "one", do: [Search(who: {one}, what: {what}, slot: "found"), '
        'Note(what: Each([Slot("all found"), Slot("found")]), slot: "all found"), '
        f'Note(what: Each([Slot("searched"), {one}]), slot: "searched")])',
        f'Move(what: Slot("all found"), to: Battlefield{", tapped: true" if m[5] else ""}, under: Owner)',
        'Shuffle(who: Slot("searched"))',
    ]


def all_at_once(does: list[str]) -> tuple[list[str], list[str]] | None:
    """Who pays is asked one after the other, but what isn't paid for is sacrificed or destroyed
    together."""
    first, last = does[:-1], does[-1]
    if len(first) > (2 if 'slot: "paid"' in str(first) else 0):
        return None
    one = 'Slot("one")'
    unpaid = f'Note(what: Each([Slot("unpaid"), {one}]), slot: "unpaid")'
    m = re.fullmatch(r"(.*(?:or_else|then): \[)(Sacrifice|Destroy)\((.+)\)\]\)", last)
    if not m or re.search(r"Sacrifice|Destroy", m[1]):
        return None
    if m[2] == "Destroy":
        return ([*first, f"{m[1]}{unpaid}])"], ['Destroy(Slot("unpaid"))']) if m[3] == one else None
    gone = 'Sacrifice(who: Players, what: [Among(Slot("unpaid"))], count: N(1000))'
    if m[3] == f"who: Controller({one}), what: [Among({one})]":
        return [*first, f"{m[1]}{unpaid}])"], [gone]
    if n := re.fullmatch(rf"who: Controller\({re.escape(one)}\), what: \[(.*)\]", m[3]):
        # "A permanent of their choice", and another one for the next of their creatures.
        like = listing(
            [
                x
                for x in (n[1], f"ControlledBy(Controller({one}))", 'Not(Among(Slot("unpaid")))')
                if x
            ]
        )
        chosen = f'Choose(who: Controller({one}), from: {like}, slot: "theirs")'
        noted = unpaid.replace(one, 'Slot("theirs")')
        return [*first, f"{m[1]}{chosen}, {noted}])"], [gone]
    return None


# ---- "For each of them, ...", "for each creature, its controller ..." ----

ABOUT_ONE = re.compile(
    r"\b(?:it|its|itself|that (?:creature|permanent|artifact|enchantment|land|token|card))\b"
)


@last_rule(r"for each (?:of (?:them|those (\w+)s)|(card)), ([^.\"]+)")
def for_each_of_them(t: Text, m: re.Match[str]) -> list[str]:
    """Of the tokens that were made, the targets, or the cards that were looked at."""
    kind, text = m[1] or m[2] or "one", m[3]
    if not ABOUT_ONE.search(text) or "target" in text:
        raise Refused(m[0])
    pile = seen(t).pile
    if kind in ("one", "card") and pile and pile.many and not seen(t).taken and not t.made:
        return for_those(t, pile.ref, "card", text)
    if kind == "card" and not (t.targets and "In(" in t.targets[0]):
        raise Refused(m[0])
    if t.made == "many" and kind in ("one", "token", "creature"):
        return for_those(t, 'Slot("made")', "token", text)
    if len(t.targets) == 1 and "max: " in t.targets[0] and not (t.players[0] or t.gone or t.made):
        if kind not in ("one", "card") and f"type({kind})" not in t.targets[0].lower():
            raise Refused(m[0])
        return for_those(t, "Target(0)", "one", text)
    raise Refused(m[0])


@last_rule(rf"for each ([^,.\"]*\b{BEING}\b[^,.\"]*), ([^.\"]+)")
def for_each_there_is(t: Text, m: re.Match[str]) -> list[str]:
    """ "For each creature, its controller sacrifices it unless they pay X life"."""
    if (
        not ABOUT_ONE.search(m[2])
        or "target" in m[0]
        or re.search(r"\bthis way\b|\bcards?\b", m[1])
    ):
        raise Refused(m[0])
    return for_those(t, t.all_these(m[1].removesuffix(" on the battlefield")), "one", m[2])


@last_rule(
    r"put your choice of (an? \S+ counter(?:, an? \S+ counter)*,? or an? \S+ counter) on ([^.\"]+)"
)
def counter_of_your_choice(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 122.1b]"""
    kinds = re.findall(r"an? (\S+) counter", m[1])
    where, slot = t.thing(m[2]), t.new_slot()
    names = listing(f'"{k}"' for k in kinds)
    return [
        f'ChooseWord(from: Named({names}), slot: "{slot}")',
        *(
            f'If(cond: Chose("{slot}", "{k}"), then: [PutCounters(kind: "{k}", on: {where})])'
            for k in kinds
        ),
    ]
