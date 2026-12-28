""" "Do this unless somebody does that": who can prevent it, whatever it is and whatever it takes.

What has to be done is read as "you may [that]", as though who is asked said it; so everything that
`if_done.py` can tell the outcome of can stand here.
"""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import MADE, Refused, Text, last_rule, listing, more
from ..ron import Node, Tree, nodes, read, write
from ..several import THEY, as_well, at_once, everybody, for_all, in_turn, offered, still_can
from .combat_counter import price
from .persons import PLAIN_VERB, THIRD, as_you, done_by

#: Stand for what happens if it is done, and if it isn't.
DONE, NOT_DONE = "987654321", "987654322"
KIND = r"(?:creature|permanent|spell|ability|land|source|artifact|enchantment|token|aura)"
WHO = (
    rf"(?P<who>you|they|that player|that opponent|the player|(?:its|their) (?:controller|owner)|that {KIND}'s "
    r"(?:controller|owner)|target (?:opponent|player)|(?:any|a) player|(?:any|an) opponent)"
)
DOES = rf"(?P<price>(?:{THIRD}|{PLAIN_VERB})\b[^.\"]+?)"


@last_rule(
    rf"(?P<what>[^.\"]+?) unless {WHO} {DOES}(?:\. If (?:they|you|that player|the player) do(?:es)?, (?P<then>[^.]+))?"
)
@last_rule(rf"unless {WHO} {DOES}, (?P<what>[^.\"]+)(?P<then>)?")
def unless(t: Text, m: re.Match[str]) -> list[str]:
    what, who = m["what"], m["who"]
    if re.search(r"\b(?:unless|instead|if)\b|^for each\b", what, re.I):
        raise Refused(m[0])  # For each of them there is a choice of its own.
    if not m[0].lower().startswith("unless"):
        if re.search(r"\b(?:and|then)\b", what):
            raise Refused(m[0])  # Of two, which?
        if re.search(r"\bmay\b", what) and (
            who == "you" or not re.fullmatch(r"you may [^,]+", what)
        ):
            raise Refused(m[0])
    payer = "You" if who == "you" else ""
    if who.startswith("target ") and m[0].lower().startswith("unless"):
        payer = t.player(who)  # Whom the rest can be about.
    before = t.copy()
    effects = t.effects(what + ".")
    if re.match(r"(?:any|an?) ", who):
        if m["then"]:
            raise Refused(m[0])
        people = "Players" if who.endswith("player") else "Opponents"
        return [*anyone(t, people, m["price"]), f"If(cond: {NOBODY}, then: {listing(effects)})"]
    payer = payer or person(t, who, str(effects))
    if MADE in payer:  # That is created only if they don't: it is about what was mentioned before.
        payer = person(before, who, "")
    if m["then"]:
        t.subject = payer
        then = t.effects(m["then"] + ".")
    else:
        then = []
    return asks(t, payer, m["price"], then, effects)


NOBODY = 'Compare(Count(Slot("paid")), Eq, N(0))'


def one_thing(does: list[Tree]) -> bool:
    """What was named before is moved, whoever it is that wants it, and noted if it was."""
    move, *rest = does
    return (
        isinstance(move, Node)
        and move.name == "Move"
        and isinstance(what := move.get("what"), Node)
        and what.name == "Slot"
        and what != THEY
        and THEY not in nodes(move)
        and all(isinstance(e, Node) and e.name == "If" for e in rest)
    )


def anyone(t: Text, people: str, said: str, then: list[str] | None = None) -> list[str]:
    """Each of them has the choice in turn, whatever those before did, and it is noted if one does it.

    That every player gets the option is what the rulings on Argothian Wurm and Desecration Demon say.
    What they do happens after all of them have chosen, at the same time, as for Perforating Artist.
    """
    noted = 'Note(what: Slot("they"), slot: "paid")'
    does = [read(e) for e in asks(t, 'Slot("they")', said, [noted], [])]
    first = does[0]
    assert isinstance(first, Node)
    after = [read(e) for e in then or []]
    if len(does) == 1 and first.name in ("May", "MayPay"):
        inside = first.get("then")
        assert isinstance(inside, list)
        first.set("then", [e for e in inside if e != read(noted)] + after)
        if found := offered(t, people, first, "paid"):
            return [write(e) for e in found]
        theirs = first.get("then")
        assert isinstance(theirs, list)
        if first.name == "May" and theirs and at_once(theirs):
            first.set("then", [as_well("paid", THEY), *still_can(theirs, "paid")])
            return [
                write(in_turn(people, [first])),
                *(write(for_all(e, read('Slot("paid")'))) for e in theirs),
            ]
        if first.name == "May" and theirs and one_thing(theirs):
            # "Have you put that card into your hand": once, if anybody wants it.
            first.set("then", [as_well("paid", THEY)])
            some = read('Compare(Count(Slot("paid")), Ge, N(1))')
            once = Node("If", [("cond", some), ("then", theirs[:1])])
            return [write(in_turn(people, [first])), write(once)]
        if (
            first.name == "May"
            and len(theirs) == 1
            and isinstance(draw := theirs[0], Node)
            and draw.name == "Draw"
            and draw.get("who") == Node("You")
        ):
            # "Have you draw a card": you do for each who wants it. Nobody can want it if you can't
            # draw. [CR 121.3a]
            first.set("then", [as_well("paid", THEY), *still_can(theirs, "paid", "You")])
            drawn = Node("ForEach", [("what", read('Slot("paid")')), ("slot", Node('"p"')), ("do", theirs)])  # fmt: skip
            return [write(in_turn(people, [first])), write(drawn)]
        if first.name == "May":
            first.set("then", [*inside, *after])
        if first.name == "MayPay":
            first.set("then", [*([] if then else [read(noted)]), *theirs])
    return [write(e) for e in everybody(t, people, does)]


@last_rule(
    rf"(?P<who>any player|any opponent|each player|each opponent) may (?P<price>(?:{PLAIN_VERB})\b[^.\"]+)\. "
    r"If (?:(?P<one>an?|any|the) (?:player|opponent) does|(?:no one|no player|nobody) does), "
    r"(?P<then>[^.\"]+(?:\. Creatures destroyed this way can't be regenerated)?)(?:\. (?:Otherwise|If (?:no one|no player) does), (?P<other>[^.\"]+))?"
)
def if_anyone_does(t: Text, m: re.Match[str]) -> list[str]:
    """ "Any opponent may sacrifice a creature. If a player does, tap ~"."""
    people = "Players" if m["who"].endswith("player") else "Opponents"
    if t.that_player or any(t.players):
        raise Refused(m[0])
    said = re.sub(r"^have it\b", "have ~", m["price"]) if t.it == "This" else m["price"]
    if m["one"] and re.search(r"\bthat player\b|\bthey\b|\btheir\b", m["then"]):
        # About each who does it, and not about whether anybody did.
        if m["other"]:
            raise Refused(m[0])
        t.that_player = 'Slot("they")'
        then = t.effects(m["then"] + ".")
        found = anyone(t, people, said, then)
        t.that_player = None
        return found
    # Neither is about anything that the players did.
    asked = anyone(deepcopy(t), people, said)
    after = re.sub("destroyed this way|if no one does", "", f"{m['then']} {m['other']}")
    if re.search(r"\b(?:that|those|them|they|their|this way|instead)\b", after):
        raise Refused(m[0])
    then = t.effects(m["then"] + ".")
    other = t.effects(m["other"] + ".") if m["other"] else []
    done = 'Compare(Count(Slot("paid")), Ge, N(1))' if m["one"] else NOBODY
    rest = f", or_else: {listing(other)}" if other else ""
    return [*asked, f"If(cond: {done}, then: {listing(then)}{rest})"]


def person(t: Text, who: str, effects: str) -> str:
    """Who can prevent these effects."""
    if who == "its controller":
        return t.player(who)
    if n := re.fullmatch(rf"(its|their|that {KIND}'s) (controller|owner)", who):
        what = "it" if n[1] in ("its", "their") else n[1][:-2]
        return f"{n[2].title()}({t.thing(what)})"
    if who.startswith("target"):
        return t.player(who)
    try:
        return t.player("that player")
    except Refused:
        # "To that creature's controller unless that player pays", "a spell an opponent controls
        # unless they pay": the only one who was mentioned.
        found = set(re.findall(r"Controller\((?:Target\(\d\)|\w+(?:\(This\))?)\)", effects))
        found |= {
            f"Controller(Target({i}))"
            for i, x in enumerate(t.targets)
            if "ControlledBy(Opponents)" in x
        }
        if len(found) != 1 or t.that_player or any(t.players):
            raise
        return str(found.pop())


def asks(t: Text, who: str, said: str, then: list[str], or_else: list[str]) -> list[str]:
    """Asks this player to do that, and goes on in one of two ways."""
    before = len(t.targets)
    if or_else == ["Counter(Triggering)"]:
        said = re.sub(r"\bits\b", "that spell's", said)
    try:
        if m := re.fullmatch(r"pays? (life|mana) equal to (.+)", said):
            said = f"pay {{X}}, where X is {m[2]}"
            if m[1] == "life":
                return [
                    f"MayPay(who: {who}, cost: [Life({t.value(m[2])})], or_else: {listing(or_else)})"
                ]
        if (
            not re.match(r"pays? ", said)
            or who == "You"
            and re.fullmatch(r"pay (?:\{[^X}]+\})+", said)
        ):
            raise Refused(said)
        cost = price(t, re.sub("^pay ", "pays ", said))
        doing = f", then: {listing(then)}" if then else ""
        whose = "" if who == "You" else f"who: {who}, "
        other = f", or_else: {listing(or_else)}" if or_else else ""
        found = [f"MayPay({whose}cost: {listing(cost)}{doing}{other})"]
    except Refused:
        if re.search(r"\bX\b", said):
            raise
        found = acts(t, who, said, then, or_else)
    if len(t.targets) != before:
        raise Refused(f"a target to prevent it: {said!r}")
    if re.search(r"\b(?:an)?other\b", said):
        found = [another(x, said, str(or_else)) for x in found]
    return found


def another(found: str, said: str, what: str) -> str:
    """ "That creature ... unless they sacrifice another creature": than that one, and not than this
    permanent."""
    about = set(re.findall(r"\b(?:This\b|Host\(This\)|Target\(\d\)|Triggering\b)", what)) - {"This"}
    if re.search(r"(?<!Host\()\bThis\b", what) and not about:
        return found
    if len(about) != 1:
        raise Refused(f"other than what: {said!r}")
    return re.sub(r"\bOther\b", f"Not(Among({about.pop()}))", found)


def acts(t: Text, who: str, said: str, then: list[str], or_else: list[str]) -> list[str]:
    said = said if who == "You" else as_you(said, True, True)
    said = re.sub(r"\bto (?:them|that player)\b", "to you", said) if who != "You" else said
    said = re.sub(r" of (?:your|their) choice\b", "", said)
    text = f"may {said}. If you do, you gain {DONE} life. Otherwise, you lose {NOT_DONE} life."
    mine = who == "You"
    asked = [read(x) for x in t.effects("You " + text)] if mine else done_by(t, who, text)
    out = instead(asked, [read(x) for x in then], [read(x) for x in or_else])
    # What is asked for has to be done in full, as a cost has to be paid. [CR 118.12a]
    many = [n for x in out for n in nodes(x) if n.name == "Choose" and n.get("max")]
    first = out[0]
    alone = len(out) == 1 or isinstance(first, Node) and first.name == "Choose" and len(out) == 3
    if DONE in str(out) or NOT_DONE in str(out) or not alone or many:
        raise Refused(f"what prevents it: {said!r}")
    return [write(x) for x in out]


def instead(does: list[Tree], then: list[Tree], or_else: list[Tree]) -> list[Tree]:
    """Puts what really happens where it was only marked."""
    out: list[Tree] = []
    for e in does:
        assert isinstance(e, Node)
        if e.name in ("GainLife", "LoseLife") and re.search(f"{DONE}|{NOT_DONE}", str(e)):
            out += then if DONE in str(e) else or_else
            continue
        for key in ("then", "or_else"):
            inside = e.get(key)
            if isinstance(inside, list):
                e.set(key, instead(inside, then, or_else))
        if not e.get("or_else"):
            e.fields = [f for f in e.fields or [] if f[0] != "or_else"]
        if e.name in ("MayPay", "If") and not e.get("then"):
            e.fields = [f for f in e.fields or [] if f[0] != "then"]
        if e.name == "If" and not e.get("then"):
            if not e.get("or_else"):
                continue
            e = Node(
                "If",
                [
                    ("cond", Node("Not", [("", e.get("cond") or [])])),
                    ("then", e.get("or_else") or []),
                ],
            )
        out.append(e)
    return out


@more("cost", r"Return another (.+) you control to its owner's hand")
def return_another(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    what = [*t.filters("other " + m[1]), "ControlledBy(You)"]
    return [f"Return(what: {listing(what)})"], "Battlefield"
