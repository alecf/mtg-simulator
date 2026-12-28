"""What each of several players does: first all of them choose, in turn order, and then it happens to
all at the same time, step by step. [CR 101.4, 608.2e, 608.2f]

The effects that are given here are about one of them, `Slot("they")`.
"""

from __future__ import annotations

import re
from collections.abc import Collection

from .parse import OF_FACE, Parser, Refused, Text
from .ron import Node, Tree, nodes, read, write

#: What everybody can do at the same time.
TOGETHER = {
    "Draw", "Discard", "Sacrifice", "GainLife", "LoseLife", "Mill", "Create", "PutCounters",
    "Shuffle", "SetLife", "LoseGame", "Damage",
}  # fmt: skip
#: What can happen at the same time to what they have.
TO_THEIRS = {"Move", "Destroy", "Tap", "Untap", "Reveal"}
THEY = Node("Slot", [("", Node('"they"'))])
#: Their amounts can differ: "each player loses 1 life for each creature they control".
FOR_THEM = {"LoseLife", "GainLife", "SetLife", "Damage"}
#: And so can how many they mill, create, or get. [CR 608.2e]
SO_MANY = {"Mill", "Create", "PutCounters"}
THEM = Node("Slot", [("", Node('"them"'))])


def in_handof_all(v: Tree) -> bool:
    """Everything of some kind that this player has: with several players, that is one big group."""
    if not (isinstance(v, Node) and v.name == "All" and v.fields):
        return False
    those = v.fields[0][1]
    assert isinstance(those, list)
    whose = [Node("OwnedBy", [("", THEY)]), Node("ControlledBy", [("", THEY)])]
    rest = [f for f in those if f not in whose]
    return len(rest) < len(those) and not any(n.name == "Slot" for f in rest for n in nodes(f))


def they_and_theirs(v: Tree | None) -> bool:
    """ "That player and each creature that player controls"."""
    if not (isinstance(v, Node) and v.name == "Each" and v.fields):
        return False
    those = v.fields[0][1]
    assert isinstance(those, list)
    return THEY in those and all(x == THEY or in_handof_all(x) for x in those)


def at_once(effects: list[Tree]) -> bool:
    for e in effects:
        assert isinstance(e, Node)
        if e.name not in TOGETHER | TO_THEIRS or e.get("bottom") or e.get("nth"):
            return False
        if e.name in TO_THEIRS and not any(in_handof_all(v) for _, v in e.fields or []):
            return False
        for k, v in e.fields or []:
            if k == "slot":
                return False
            if k in ("who", "on") and v == THEY or in_handof_all(v):
                continue
            if e.name == "Damage" and k == "to" and (v == THEY or they_and_theirs(v)):
                continue
            own = ("amount", "to") if e.name in FOR_THEM else ("count",)
            if e.name == "Create" and isinstance(v, Node) and v.name == "CopyOf":
                own = ("count", "token")
            if (
                e.name in FOR_THEM | SO_MANY
                and k in own
                and Node("TriggeringAmount") not in nodes(v)
            ):
                continue
            if any(n in (THEY, Node("TriggeringAmount")) for n in nodes(v)):
                return False
        whose = e.get({"PutCounters": "on", "Damage": "to"}.get(e.name, "who"))
        if e.name in ("Damage", "PutCounters") and in_handof_all(whose or []):
            continue
        if e.name == "Damage" and they_and_theirs(whose):
            continue
        if e.name in TOGETHER and whose != THEY:
            return False
    return True


def all_search(effects: list[Tree]) -> bool:
    """Everybody searches at the same time, and perhaps only who wants to."""
    first = effects[0]
    assert isinstance(first, Node)
    may = first.name == "May" and len(effects) == 1 and first.get("who") == THEY
    if may:
        if first.get("or_else"):
            return False
        inside = first.get("then")
        assert isinstance(inside, list)
        effects[:] = inside
        first = effects[0]
        assert isinstance(first, Node)
    slot = first.get("slot")
    ok = first.name == "Search" and first.get("who") == THEY and slot and not first.get("of")
    for e in effects[1:]:
        assert isinstance(e, Node)
        if e.name == "Shuffle":
            ok = ok and e.get("who") == THEY
        else:
            whose = e.get("to") != Node("Battlefield") or e.get("under") == Node("Owner")
            ok = ok and e.name == "Move" and whose and e.get("what") == Node("Slot", [("", slot)])  # type: ignore[list-item]
    if any(n == THEY for k, v in first.fields or [] if k != "who" for n in nodes(v)):
        ok = False
    if may and not ok:
        effects[:] = [Node("May", [("who", THEY), ("then", list(effects))])]
    elif may:
        first.set("optional", Node('"searched"'))
        for e in effects[1:]:
            if isinstance(e, Node) and e.name == "Shuffle":
                e.set("who", Node("Slot", [("", Node('"searched"'))]))
    return bool(ok)


def slot(name: str) -> Node:
    return Node("Slot", [("", Node(f'"{name}"'))])


def as_well(name: str, what: Node) -> Node:
    """Puts these into the slot, with what is there."""
    each = Node("Each", [("", [slot(name), what])])
    return Node("Note", [("what", each), ("slot", Node(f'"{name}"'))])


def decided_first(t: Text, who: str, found: list[Tree]) -> list[Tree] | None:
    """First everybody decides, in turn order, and then it happens for all of them. [CR 101.4]"""
    first = found[0]
    assert isinstance(first, Node)
    if first.name in ("May", "MayPay") and len(found) == 1 and first.get("who") == THEY:
        if together := offered(t, who, first):
            return together
        after: list[Tree] = []
        may = Node(first.name, [f for f in first.fields or [] if f[0] not in ("then", "or_else")])
        for key in ("then", "or_else"):
            does = first.get(key)
            if not does:
                continue
            assert isinstance(does, list)
            if (
                chosen := chosen_and_moved(t, does)
                if key == "then" and first.name == "May"
                else None
            ):
                may.set(key, chosen[0])
                after += chosen[1]
            elif at_once(does):
                name = t.new_slot()
                may.set(key, [as_well(name, THEY), *still_can(does, name)])
                after += [for_all(e, slot(name)) for e in does]
            else:
                return None
        if may.get("then") is None and may.name == "May":
            may.set("then", [])
        return [in_turn(who, [may]), *after] if after else None
    if chosen := chosen_and_moved(t, found):
        do, after = chosen
        return [in_turn(who, do), *after]
    return None


def chosen_and_moved(t: Text, does: list[Tree]) -> tuple[list[Tree], list[Tree]] | None:
    """ "Puts a card from their hand onto the battlefield": the choice, and what comes of it."""
    if len(does) != 2:
        return None
    choose, move = does
    assert isinstance(choose, Node) and isinstance(move, Node)
    if choose.name != "Choose" or move.name != "Move" or choose.get("who") != THEY:
        return None
    it = Node("Slot", [("", choose.get("slot") or [])])
    known = {"what", "to", "tapped", "under"}
    if move.get("what") != it or {k for k, _ in move.fields or []} - known:
        return None
    if move.get("to") == Node("Library"):
        return None
    if move.get("to") == Node("Battlefield") and move.get("under") != Node("Owner"):
        return None
    name = t.new_slot()
    move.set("what", slot(name))
    return [choose, as_well(name, it)], [move]


def in_steps(t: Text, who: str, found: list[Tree]) -> list[Tree] | None:
    """ "Discards their hand, then draws that many cards": first all choose and discard, and then
    all draw. [CR 101.4, 608.2e]"""
    out: list[Tree] = []
    #: What was found or chosen, and what it is called with that of all of them.
    names: dict[str, str] = {}
    #: How each of them notes what they chose as theirs, and what they do in turn.
    chose: dict[str, tuple[Node, list[Tree]]] = {}
    for one in found:
        e = renamed_slots(one, names)
        assert isinstance(e, Node)
        name = e.get("slot")
        alone = Node(e.name, [f for f in e.fields or [] if f[0] != "slot"])
        asks = [n for n in nodes(alone) if n.name == "Slot" and n != THEY]
        if any(n.fields is None or write(n.fields[0][1]) not in names.values() for n in asks):
            return None
        rest = [n for k, v in alone.fields or [] if k != "who" for n in nodes(v)]
        if e.name == "Choose" and e.get("who") == THEY and isinstance(name, Node):
            names[name.name] = f'"{t.new_slot()}"'
            all_ = names[name.name].strip('"')
            one = Node("Slot", [("", name)])
            theirs = Node("Note", [("what", one), ("slot", Node(names[name.name])), ("by", THEY)])
            chose[names[name.name]] = theirs, [e, as_well(all_, one)]
            out.append(in_turn(who, chose[names[name.name]][1]))
            continue
        if e.name == "Note" and isinstance(top := e.get("what"), Node) and top.name == "Top":
            if top.get("of") != THEY or THEY in nodes(top.get("count") or []) or asks:
                return None
            out.append(for_all(e, read(who)))
        elif e.name == "Discard" and e.get("who") == THEY and e.get("these") in asks:
            out.append(for_all(e, read(who)))
        elif not asks:
            if name is not None and e.name not in ("Discard", "Move") or not at_once([alone]):
                return None
            out.append(for_all(e, read(who)))
        elif name is not None:
            return None
        elif e.name in FOR_THEM | SO_MANY and at_once([e]):
            for of, (note, does) in chose.items():
                if Node("Slot", [("", Node(of))]) in asks and note not in does:
                    does.append(note)
            out.append(for_all(each_ones(e, list(names.values()), set(chose)), read(who)))
        elif e.name == "Draw":
            # One player after the other in any case. [CR 121.2c]
            out.append(in_turn(who, [each_ones(e, list(names.values()))]))
        elif THEY not in rest and only_with(e, asks):
            on = e.get("on")
            if e.name == "PutCounters" and isinstance(on, Node) and on.fields:
                # Two of them can choose the same one, which then gets a counter from each.
                of = write(on.fields[0][1])
                if of in chose:
                    note, does = chose[of]
                    if note not in does:
                        does.append(note)
                    e.set("on", Node("ChosenBy", [("", Node(of)), ("", THEM)]))
                    e.set("who", read(who))
            out.append(e)
        else:
            return None
        if isinstance(name, Node):
            names[name.name] = name.name
    return out


def only_with(e: Node, those: list[Node]) -> bool:
    """Something that is done to all of these cards or permanents at the same time."""
    known = {
        "Reveal": {"what"}, "Move": {"what", "to", "tapped", "under"}, "PutCounters": {"on", "kind", "count"},
    }.get(e.name, set())  # fmt: skip
    if {k for k, _ in e.fields or []} - known or e.get("to") == Node("Library"):
        return False
    if e.get("to") == Node("Battlefield") and e.get("under") != Node("Owner"):
        return False
    return e.get("on" if e.name == "PutCounters" else "what") in those


def renamed_slots(v: Tree, names: dict[str, str]) -> Tree:
    if isinstance(v, list):
        return [renamed_slots(x, names) for x in v]
    if v.name == "Slot" and v.fields and write(v.fields[0][1]) in names:
        return Node("Slot", [("", Node(names[write(v.fields[0][1])]))])
    return Node(v.name, v.fields and [(k, renamed_slots(x, names)) for k, x in v.fields])


def each_ones(v: Tree, names: list[str], chose: Collection[str] = ()) -> Tree:
    """Of what is in these slots, only that of the player who it is about."""
    if isinstance(v, list):
        return [each_ones(x, names, chose) for x in v]
    if v.name == "Slot" and v.fields and write(v.fields[0][1]) in chose:
        return Node("ChosenBy", [*v.fields, ("", THEY)])
    if v.name == "Slot" and v.fields and write(v.fields[0][1]) in names:
        return Node("Those", [("", v), ("", [Node("OwnedBy", [("", THEY)])])])
    return Node(v.name, v.fields and [(k, each_ones(x, names, chose)) for k, x in v.fields])


def for_all(v: Tree, who: Tree) -> Tree:
    """The same with all of them in place of one."""
    if isinstance(v, list):
        # What any player has is everything.
        all_ = [Node(o, [("", Node("Players"))]) for o in ("OwnedBy", "ControlledBy")]
        return [y for x in v if (y := for_all(x, who)) not in all_]
    if v == THEY:
        return who
    if v.name in FOR_THEM | SO_MANY and v.fields:
        # What is dealt to a creature is about its controller. [CR 608.2h]
        them = THEM
        own = {"SetLife": ("to",), **dict.fromkeys(SO_MANY, ("count", "token"))}.get(
            v.name, ("amount",)
        )
        if (
            v.name == "Damage"
            and v.get("to") != THEY
            or v.name == "PutCounters"
            and v.get("on") != THEY
        ):
            them = Node("Each", [("", [THEM, Node("Controller", [("", THEM)])])])
        return Node(
            v.name,
            [(k, in_place(x, them) if k in own else for_all(x, who)) for k, x in v.fields],
        )
    return Node(v.name, v.fields and [(k, for_all(x, who)) for k, x in v.fields])


def in_place(v: Tree, of: Tree) -> Tree:
    """The same about somebody else than "they"."""
    if isinstance(v, list):
        return [in_place(x, of) for x in v]
    if v == THEY:
        return of
    return Node(v.name, v.fields and [(k, in_place(x, of)) for k, x in v.fields])


# ---- What everybody may do with something of theirs ----


def in_turn(who: str, do: list[Tree]) -> Node:
    """One player after the other. [CR 101.4]"""
    return Node("ForEach", [("what", read(who)), ("slot", Node('"they"')), ("do", do)])


def still_can(does: list[Tree], name: str, who: str = write(THEY)) -> list[Tree]:
    """Whoever can't draw as many can't choose to, and only what can be chosen is offered: so what
    they decide about has to be there, too. They do it later, together with the others, and so it is
    nothing now that they are in this slot. [CR 121.2b, 121.3]"""
    out: list[Tree] = []
    for e in does:
        assert isinstance(e, Node)
        if e.name == "Mill":
            raise Refused("whether they can mill as many")
        if e.name == "Draw":
            many = write(e.get("count") or read("N(1)"))
            wants = f"Is({write(THEY)}, [Among({write(slot(name))})])"
            out.append(read(f"Draw(who: {who}, count: If({wants}, N(0), {many}))"))
    return out


#: What is done with things that somebody has to choose first.
WITH_THEIRS = {"Sacrifice", "Discard", "Exile", "PutCounters"}


def deed(t: Text, act: Tree) -> tuple[list[Tree], str, list[str], str] | None:
    """What each of them chooses to do this with, all of that, what then happens to it (for `WHO`),
    and how one can tell that one of them did it."""
    if isinstance(act, Node) and act.name == "OneOf" and act.fields:
        ways = act.fields[0][1]
        assert isinstance(ways, list)
        acts = [w[0] if isinstance(w, list) and len(w) == 1 else w for w in ways]
    else:
        acts = [act]
    chosen, out, did, kinds, many = t.new_slot(), [], [], [], set()
    for one in acts:
        if not isinstance(one, Node) or one.name not in WITH_THEIRS:
            return None
        keys = {k for k, _ in one.fields or []}
        n = write(one.get("count") or read("N(1)"))
        if one.name == "PutCounters":
            on = one.get("on")
            if (
                keys - {"kind", "count", "on"}
                or not isinstance(on, Node)
                or on.name
                or len(acts) > 1
            ):
                return None
            kinds.append(on.get("what") or [])
            kind = write(one.get("kind") or [])
            out.append(f'PutCounters(kind: {kind}, count: {n}, on: Slot("{chosen}"))')
            did.append(f'Is(Those(Slot("{chosen}"), [ControlledBy({write(THEY)})]), [])')
            many.add("N(1)")
            continue
        who, what = one.get("who"), one.get("what") or []
        if keys - {"who", "what", "count", "slot"} or who not in (None, THEY) or "Slot" in n:
            return None
        assert isinstance(what, list)
        named = one.get("slot")
        # What it has been called already is for what comes later.
        gone = write(named).strip('"') if named else t.new_slot()
        many.add(n)
        whose = "ControlledBy" if one.name == "Sacrifice" else "OwnedBy"
        mine = read(f"{whose}({write(THEY)})")
        if one.name == "Exile":
            if Node("In", [("", Node("Graveyard"))]) not in what or mine not in what:
                return None
            kinds.append(what)
            out.append(f'Move(what: Slot("{chosen}"), to: Exile)')
            did.append(f'Is(Those(Slot("{chosen}"), [{write(mine)}]), [])')
            continue
        if one.name == "Sacrifice":
            # Where it is has to be said when something in a hand would do, too.
            where = [read("In(Battlefield)")] if len(acts) > 1 else []
            kinds.append([*where, *what, mine])
            out.append(
                f'Sacrifice(who: WHO, what: [Among(Slot("{chosen}"))], count: N(1000), slot: "{gone}")'
            )
        else:
            kinds.append([read("In(Hand)"), mine, *what])
            out.append(f'Discard(who: WHO, these: Slot("{chosen}"), slot: "{gone}")')
        # Who can't do it after all, whatever they chose, hasn't. [CR 101.2]
        did.append(f'Compare(Count(Those(Slot("{gone}"), [{write(mine)}])), Ge, {n})')
    if len(many) != 1 or len(acts) > 1 and any(x.startswith("Move(") for x in out):
        return None
    # What somebody sacrifices is gone when others discard: it doesn't see that, as if it all
    # happened at the same time.
    out.sort(key=lambda x: not x.startswith("Sacrifice("))
    from_: Tree = (
        kinds[0] if len(kinds) == 1 else [Node("OneOf", [("", [all_of(k) for k in kinds])])]
    )
    [n] = many
    theirs = t.new_slot()
    limits: list[tuple[str, Tree]] = [("min", read(n)), ("max", read(n))] if n != "N(1)" else []
    choose = Node(
        "Choose",
        [
            ("who", THEY), ("from", from_), *limits,
            ("slot", Node(f'"{theirs}"')),
        ],
    )  # fmt: skip
    any_ = did[0] if len(did) == 1 else f"AnyOf([{', '.join(did)}])"
    return [choose, as_well(chosen, slot(theirs))], chosen, out, any_


def all_of(what: Tree) -> Tree:
    return Node("AllOf", [("", what)])


def offered(t: Text, who: str, first: Node, yes: str = "") -> list[Tree] | None:
    """Each of them in turn chooses whether to do it and with what, then all who want to do it at
    the same time, and then comes what it means for those who did and those who didn't.
    [CR 101.4, 118.12a]"""
    then, other = first.get("then") or [], first.get("or_else") or []
    assert isinstance(then, list) and isinstance(other, list)
    if first.name == "MayPay":
        costs = first.get("cost")
        if not isinstance(costs, list) or not WITH_THEIRS & {
            n.name for c in costs for n in nodes(c)
        }:
            return None
        if len(costs) != 1 or {k for k, _ in first.fields or []} - {
            "who",
            "cost",
            "then",
            "or_else",
        }:
            raise Refused("what each of them pays")
        act = costs[0]
    elif then:
        act, then = then[0], then[1:]
    else:
        return None
    named = act.get("slot") if isinstance(act, Node) else None
    if named and Node("Slot", [("", named)]) in nodes([*then, *other]):
        return None  # By then that is what all of them did it with.
    found = deed(t, act)
    if not found:
        if first.name == "MayPay":
            raise Refused("what each of them pays")
        return None
    choose, _, does, did = found
    out: list[Tree] = [in_turn(who, [Node("May", [("who", THEY), ("then", choose)])])]
    out += [read(x.replace("WHO", who)) for x in does]
    if not (then or other or yes):
        return out
    yes = yes or t.new_slot()
    noted = Node("If", [("cond", read(did)), ("then", [as_well(yes, THEY)])])
    out.append(in_turn(who, [noted]))
    if then:
        out += after_that(then, write(slot(yes)))
    if other:
        out += after_that(other, f"Those({who}, [Player, Not(Among({write(slot(yes))}))])")
    return out


def after_that(does: list[Tree], who: str) -> list[Tree]:
    """What that means for each of these players."""
    if at_once(does):
        return [for_all(e, read(who)) for e in does]
    [first] = does if len(does) == 1 else [Node("-")]
    assert isinstance(first, Node)
    if first.name == "Create" and THEY not in nodes(first) and not first.get("count"):
        # "For each opponent, you create a token unless ...".
        first.set("count", read(f"Count({who})"), first=True)
        return [first]
    if first.name == "Rules":
        return [in_turn(who, does)]
    raise Refused(f"what each of them does then: {write(first)}")


def moved_last(t: Text, who: str, found: list[Tree]) -> list[Tree] | None:
    """What it takes some steps to find for each of them, and what then becomes of all of it."""
    last = found[-1]
    what = last.get("what") if isinstance(last, Node) and last.name == "Move" else None
    if not isinstance(what, Node) or what.name != "Slot":
        return None
    tail = [e for e in found if isinstance(e, Node) and e.name in ("Reveal", "Move")]
    finding = [e for e in found if e not in tail]
    if not finding or any(n.name in ACTS for e in finding for n in nodes(e)):
        return None
    if not all(only_with(e, [what]) for e in tail):
        return None
    all_ = t.new_slot()
    for e in tail:
        e.set("what", slot(all_))
    return [in_turn(who, [*finding, as_well(all_, what)]), *tail]


#: What several players can't do one after the other, as others would see it happen.
ACTS = (TOGETHER | TO_THEIRS | WITH_THEIRS | {"Search", "Return", "TapUntapped"}) - {
    "Draw", "Shuffle",
}  # fmt: skip


def everybody(t: Text, who: str, found: list[Tree]) -> list[Tree]:
    """What each of these players does, or what is done to them, at once if it can be."""
    if at_once(found):
        return [for_all(e, read(who)) for e in found]
    if (
        steps := decided_first(t, who, found)
        or in_steps(t, who, found)
        or moved_last(t, who, found)
    ):
        return steps
    [first] = found if len(found) == 1 else [Node("-")]
    assert isinstance(first, Node)
    combat = Node("Attacking", [("whom", THEY)])
    if first.name == "Create" and first.get("combat") == combat:
        rest = Node("Create", [f for f in first.fields or [] if f[0] != "combat"])
        if THEY not in nodes(rest):
            first.set("combat", read(f"AttackingPlayers({who})"))
            return [first]
    for e in found:
        if done := next((n for n in nodes(e) if n.name in ACTS), None):
            raise Refused(f"one player after the other: {write(done)}")
    return [in_turn(who, found)]


# ---- What was written for one after the other ----

#: A loop in which each player does one thing, with a number of their own.
ONE_THING = re.compile(
    r'ForEach\(what: (?:(?!do: \[).)*?slot: "([^"]+)", '
    r'do: \[(?:(?:LoseLife|GainLife|SetLife|Discard|Sacrifice|Mill|Create)\(who|Damage\(to): Slot\("\1"\)'
)
GROUPS = ("Players", "Opponents", "Those", "Target", "Slot", "Owner", "Controller", "All", "Team")


def together(loop: Node) -> list[Tree]:
    """The same at once: an amount of life can be another one for each of them, and who discards
    or sacrifices something chooses it first. [CR 101.4, 608.2f]"""
    who, does, name = loop.get("what"), loop.get("do"), loop.get("slot")
    if not (isinstance(who, Node) and who.name in GROUPS and isinstance(does, list)):
        return [loop]
    if len(does) != 1 or not isinstance(name, Node) or loop.get("after_you"):
        return [loop]
    [act], one = does, Node("Slot", [("", name)])
    if not isinstance(act, Node):
        return [loop]
    whose = "to" if act.name == "Damage" else "who"
    if act.get(whose) != one:
        return [loop]
    keys = {k for k, _ in act.fields or []}
    if act.name in FOR_THEM and keys in ({whose, "amount"}, {"who", "to"}):
        same = [(k, who if k == whose else swapped(v, one)) for k, v in act.fields or []]
        return [Node(act.name, same)]
    if act.name in ("Mill", "Create"):
        if any(
            n == one for k, v in act.fields or [] if k not in ("who", "count") for n in nodes(v)
        ):
            return [loop]
        own = {"who": who, "count": swapped(act.get("count") or read("N(1)"), one)}
        return [Node(act.name, [(k, own.get(k, v)) for k, v in act.fields or []])]
    these, in_hand = act.get("these"), Node("OwnedBy", [("", one)])
    if act.name == "Discard" and keys == {"who", "these"} and isinstance(these, Node):
        # "Their hand", or some of it that nobody chooses.
        [(_, those)] = these.fields or [("", [])]
        if these.name != "All" or not isinstance(those, list) or in_hand not in those:
            return [loop]
        others = [f for f in those if f != in_hand]
        if any(one in nodes(f) for f in others):
            return [loop]
        all_theirs = Node("All", [("", [*others, Node("OwnedBy", [("", who)])])])
        return [Node("Discard", [("who", who), ("these", all_theirs)])]
    what = act.get("what") or []
    if act.name not in ("Discard", "Sacrifice") or keys - {"who", "count", "slot", "what"}:
        return [loop]
    if not isinstance(what, list) or act.name == "Discard" and what:
        return [loop]
    n = act.get("count") or read("N(1)")
    if act.name == "Discard":
        those = [read("In(Hand)"), in_hand]
        theirs, all_ = '"to discard"', "all to discard"
    else:
        those = [*what, Node("ControlledBy", [("", one)])]
        theirs, all_ = '"to sacrifice"', "all to sacrifice"
    choose = Node(
        "Choose",
        [("who", one), ("from", those), ("min", n), ("max", n), ("slot", Node(theirs))],
    )
    rest = [("slot", act.get("slot") or [])] if "slot" in keys else []
    return [
        read(f'Note(what: Each([]), slot: "{all_}")'),
        in_turn_of(loop, [choose, as_well(all_, Node("Slot", [("", Node(theirs))]))]),
        Node("Discard", [("who", who), ("these", slot(all_)), *rest])
        if act.name == "Discard"
        else Node(
            "Sacrifice",
            [
                ("who", who),
                ("what", [Node("Among", [("", slot(all_))])]),
                ("count", read("N(1000)")),
                *rest,
            ],
        ),
    ]


#: A loop over players, for each of whom you create tokens that attack them.
AT_EACH = re.compile(r'combat: Attacking\(whom: Slot\("[^"]+"\)\)')


def attacking_at_once(loop: Node) -> list[Tree]:
    """One for each of them, all created at the same time. [CR 508.4, 608.2f]"""
    who, does, name = loop.get("what"), loop.get("do"), loop.get("slot")
    if not (who and isinstance(does, list) and does and isinstance(name, Node)):
        return [loop]
    act, one = does[0], Node("Slot", [("", name)])
    if not isinstance(act, Node) or act.name != "Create" or act.get("count") or act.get("who"):
        return [loop]
    if act.get("combat") != Node("Attacking", [("whom", one)]) or loop.get("after_you"):
        return [loop]
    all_ = collected(act.get("slot"), does[1:])
    rest = [(k, v) for k, v in act.fields or [] if k not in ("combat", "slot")]
    if all_ is None or any(one in nodes(v) for _, v in rest):
        return [loop]
    combat = Node("AttackingPlayers", [("", who)])
    slots: list[tuple[str, Tree]] = [("slot", x) for x in all_]
    return [Node("Create", [*rest, ("combat", combat), *slots])]


def collected(made: Tree | None, after: list[Tree]) -> list[Node] | None:
    """The slot in which all of those are put one by one that are created in a loop, if any, or
    nothing if something else is done with them."""
    if not after:
        return None if made else []
    note = after[0]
    if len(after) > 1 or not (isinstance(note, Node) and note.name == "Note" and made):
        return None
    all_ = note.get("slot")
    if not isinstance(all_, Node):
        return None
    both: list[Tree] = [Node("Slot", [("", all_)]), Node("Slot", [("", made)])]
    same = Node("Note", [("what", Node("Each", [("", both)])), ("slot", all_)])
    return [all_] if note == same else None


#: A loop over things, for each of which its controller creates a token.
CREATES = re.compile(
    r'slot: "([^"]+)", do: \[(?:If\(cond: Not\(Exists\(\[In\(Battlefield\), Among\(Slot\("\1"\)\)\]\)\), '
    r'then: \[)?Create\((?:who: Controller\(Slot\("\1"\)\)|token: CopyOf\(of: Slot\("\1"\)[,)])'
)


def created_at_once(loop: Node) -> list[Tree]:
    """All these tokens are created at the same time: as many for each player as there are of those
    that they control, or last did. [CR 608.2c, 608.2h, 111.2]"""
    those, does, name = loop.get("what"), loop.get("do"), loop.get("slot")
    if not (isinstance(those, Node) and isinstance(does, list) and isinstance(name, Node)):
        return [loop]
    one, still = Node("Slot", [("", name)]), False
    here = read(f"If(cond: Not(Exists([In(Battlefield), Among({write(one)})])), then: [])")
    if (
        len(does) == 1
        and isinstance(does[0], Node)
        and does[0].name == "If"
        and isinstance(here, Node)
    ):
        if does[0].get("cond") != here.get("cond") or does[0].get("or_else"):
            return [loop]
        does, still = does[0].get("then"), True
    if not isinstance(does, list):
        return [loop]
    if not still and (copies := copied_at_once(loop, those, one, does)):
        return copies
    if not (len(does) == 1 and isinstance(does[0], Node)):
        return [loop]
    act = does[0]
    keys = {k for k, _ in act.fields or []}
    if (
        act.name != "Create"
        or act.get("who") != Node("Controller", [("", one)])
        or loop.get("after_you")
    ):
        return [loop]
    if keys - {"who", "token"} or one in nodes(act.get("token") or []):
        return [loop]
    if those.name not in ("Slot", "Target", "Those", "All") or not those.fields:
        return [loop]
    theirs = [read('ControlledBy(Slot("them"))')]
    if still:
        # Those that are still there weren't destroyed.
        of = those.fields[0][1] if those.name == "Those" else those
        theirs = [read(f"Not(Among(All([Among({write(of)})])))"), *theirs]
    if those.name in ("Those", "All"):
        k, filters = those.fields[-1]
        assert isinstance(filters, list)
        those = Node(those.name, [*those.fields[:-1], (k, [*filters, *theirs])])
    else:
        those = Node("Those", [("", those), ("", theirs)])
    count = Node("Count", [("", those)])
    return [
        Node(
            "Create",
            [
                ("who", read("Players")),
                ("count", count),
                *[(k, v) for k, v in act.fields or [] if k != "who"],
            ],
        )
    ]


def copied_at_once(loop: Node, those: Node, one: Node, does: list[Tree]) -> list[Tree]:
    """A token that's a copy of each of them, or none if it isn't that. All of them can be collected
    in a slot one by one. [CR 608.2c, 111.2]"""
    act = does[0]
    if not isinstance(act, Node) or act.name != "Create" or loop.get("after_you"):
        return []
    token, all_ = act.get("token"), collected(act.get("slot"), does[1:])
    if all_ is None:
        return []
    if not isinstance(token, Node) or token.name != "CopyOf" or token.get("of") != one:
        return []
    mine = act.get("who") == Node("Controller", [("", one)])
    rest = [(k, v) for k, v in act.fields or [] if k not in ("who", "token", "slot")]
    but = [(k, v) for k, v in token.fields or [] if k != "of"]
    who = None if mine else act.get("who")
    if any(one in nodes(v) for v in [who or [], *(v for _, v in [*rest, *but])]):
        return []
    if mine:
        theirs = [read('ControlledBy(Slot("them"))')]
        those, who = Node("Those", [("", those), ("", theirs)]), read("Players")
    return [
        Node(
            "Create",
            [
                *([("who", who)] if who else []),
                ("token", Node("CopyOf", [("of", those), *but])),
                *rest,
                *[("slot", x) for x in all_],
            ],
        )
    ]


def in_turn_of(loop: Node, do: list[Tree]) -> Node:
    return Node(loop.name, [(k, do if k == "do" else v) for k, v in loop.fields or []])


def swapped(v: Tree, one: Node) -> Tree:
    """`THEM` instead of the one whose turn it is."""
    if v == one:
        return THEM
    if isinstance(v, list):
        return [swapped(x, one) for x in v]
    return Node(v.name, v.fields and [(k, swapped(x, one)) for k, x in v.fields])


def all_together(v: Tree) -> Tree:
    if isinstance(v, list):
        found: list[Tree] = []
        for x in v:
            y = all_together(x)
            if isinstance(y, Node) and y.name == "ForEach":
                at_once = together(y)
                if at_once == [y]:
                    at_once = attacking_at_once(y)
                if at_once == [y]:
                    at_once = clues_at_once(y)
                found += created_at_once(y) if at_once == [y] else at_once
            else:
                found.append(y)
        return found
    return Node(v.name, v.fields and [(k, all_together(x)) for k, x in v.fields])


CLUES = re.compile(r'slot: "([^"]+)", do: \[Act\(act: Investigate, who: Slot\("\1"\)')


def clues_at_once(loop: Node) -> list[Tree]:
    """Several players who investigate do it at the same time. [CR 608.2f, 701.16a]"""
    does, one = loop.get("do"), Node("Slot", [("", loop.get("slot") or [])])
    if not (isinstance(does, list) and len(does) == 1 and isinstance(act := does[0], Node)):
        return [loop]
    if act.name != "Act" or act.get("act") != Node("Investigate") or act.get("who") != one:
        return [loop]
    rest = [(k, v) for k, v in act.fields or [] if k != "who"]
    if loop.get("after_you") or any(one in nodes(v) for _, v in rest):
        return [loop]
    return [Node("Act", [*rest, ("who", loop.get("what") or [])])]


def not_in_turn(p: Parser, abilities: list[str]) -> list[str]:
    loops = (ONE_THING, AT_EACH, CREATES, CLUES)
    return [
        write(all_together(read(a))) if any(x.search(a) for x in loops) else a for a in abilities
    ]


OF_FACE.append(not_in_turn)
