"""Players by what they did a moment ago, "each opponent who can't", and whose thing it was."""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import AFTER, Refused, Text, last_rule, listing, more, rule
from ..ron import Node, Tree, nodes, read, write
from ..several import THEY, as_well, chosen_and_moved, for_all, offered, slot, still_can
from .persons import as_you, done_by, they_each

# ---- "Each opponent discards a card. Each opponent who can't loses 3 life" ----

#: How it is said that somebody did what a sentence says.
AGAIN = {
    "Draw": r"drew (?:a card|cards)", "Discard": r"discarded (?:a card|cards)",
    "Sacrifice": r"sacrificed (?:a |an )?[a-z ]+", "Shuffle": r"shuffled",
}  # fmt: skip
#: These happen for all of them at the same time, and what became of whose is known after that.
AT_ONCE = {"Discard": "OwnedBy", "Sacrifice": "ControlledBy", "Draw": "OwnedBy"}
WHO = r"[Ee]ach (?:player|opponent|other player)"


def in_turn(who: Tree, do: list[Tree]) -> Node:
    return Node("ForEach", [("what", who), ("slot", Node('"they"')), ("do", do)])


def count_of(what: str, whose: str, least: str = "N(1)") -> str:
    return f"Compare(Count(Those({what}, {whose})), Ge, {least})"


@last_rule(
    rf"({WHO}) ([^.]+?)(?:\. (?:Then )?|, then )({WHO}|[Ff]or each (?:player|opponent)) who "
    r"((?:drew|discarded|sacrificed|didn't discard|didn't sacrifice) [^.]*? this way|"
    r"can't|doesn't|does|didn't|did),? (.+)"
)
def who_did(t: Text, m: re.Match[str]) -> list[str]:
    if m[1].lower() not in (m[3].lower().replace("for each", "each"), "each player"):
        raise Refused(m[0])
    if any(t.players) or " may " in m[2]:
        raise Refused(m[0])
    if t.players == [False] and t.made and re.search(r"copy of that creature", m[2]):
        t.made, t.unclear = None, False  # Not the token that is a copy of it.
    who, may = t.player(m[1]), m[2].startswith("may ")
    those = t.player(m[3].lower().replace("for each", "each"))
    said = as_you(m[2], True, True)
    found = done_by(t, write(THEY), said)
    if any(n.name == "Slot" and n != THEY for e in found for n in nodes(e)) and not may:
        raise Refused(m[0])
    name = t.new_slot()
    did = slot(name)
    mark = as_well(name, THEY)
    out: list[Tree] = []
    chosen = None
    if may:
        steps = found
        if len(steps) == 1 and isinstance(only := steps[0], Node) and only.name == "May":
            # "May return a creature card": who takes none hasn't.
            inside = only.get("then")
            if not only.get("or_else") and isinstance(inside, list) and len(inside) == 2:
                steps = deepcopy(inside)
                if isinstance(first := steps[0], Node) and first.get("min") is None:
                    first.set("min", read("N(0)"))
        chosen = chosen_and_moved(t, steps)
    if chosen:
        picks, after = chosen
        first = picks[0]
        assert isinstance(first, Node)
        if write(first.get("min") or Node("-")) != "N(0)":
            raise Refused(m[0])
        cond = f"Compare(Count(Slot({write(first.get('slot') or [])})), Ge, N(1))"
        out = [
            in_turn(read(who), [*picks, read(f"If(cond: {cond}, then: [{write(mark)}])")]),
            *after,
        ]
    elif may:
        [first] = found if len(found) == 1 else [Node("-")]
        if not isinstance(first, Node) or first.name != "May" or first.get("or_else"):
            raise Refused(m[0])
        does = first.get("then")
        assert isinstance(does, list)
        last = does[-1]
        assert isinstance(last, Node)
        alone = len(does) == 1 and last.name in ("Draw", "GainLife", "LoseLife", "Create")
        about = last.get("who") == THEY
        if len(does) == 1 and last.name == "PutCounters":
            alone = about = Node("ControlledBy", [("", THEY)]) in nodes(last)
        if alone and about and last.get("slot") is None:
            # First everybody decides, and then it happens. [CR 101.4]
            drew = last.name == "Draw" and m[4].startswith("drew ")
            wants = t.new_slot() if drew else name
            want = [as_well(wants, THEY), *still_can([last], wants)]
            out = [in_turn(read(who), [Node("May", [("who", THEY), ("then", want)])])]
            # Whoever wants to draw doesn't always: there may be no card. [CR 121.3]
            out += at_once(t, last, slot(wants), name, []) if drew else [for_all(last, did)]
        elif len(does) == 1 and (all_ := offered(t, who, first, name)):
            out = all_
        else:
            raise Refused(m[0])
    else:
        [only] = found if len(found) == 1 else [Node("-")]
        if not isinstance(only, Node) or only.name not in AT_ONCE:
            raise Refused(m[0])
        kinds = which(t, m[4], only.name)
        # Who has one card can't discard two.
        out = at_once(t, only, read(who), name, kinds, m[4] == "can't")
    if m[4].endswith("this way"):
        what = found[0]
        assert isinstance(what, Node)
        doing = what.get("then")
        first = doing[0] if isinstance(doing, list) else what
        assert isinstance(first, Node)
        word = m[4].removeprefix("didn't ").removesuffix(" this way")
        if may and not re.fullmatch(AGAIN.get(first.name, "-"), word):
            raise Refused(m[0])
    no = m[4] in ("can't", "doesn't") or m[4].startswith("didn't")
    if may if m[4] == "can't" else not may and not m[4].endswith("this way"):
        raise Refused(m[0])
    kind = "Opponent" if those == "Opponents" else "Player"
    others = ["Not(Among(You))"] if "other" in m[3] else []
    if no:
        group = f"All({listing([kind, *others, f'Not(Among({write(did)}))'])})"
    elif those == who:
        group = write(did)
    else:
        group = f"Those({write(did)}, {listing([kind, *others])})"
    # The target is still what "that creature" is, if nothing else was chosen.
    t.unclear = bool(chosen) or not t.targets
    t.made, t.they, t.last = None, None, None
    t.that_player = None
    if m[3].lower().startswith("for each"):
        t.that_player, t.subject = write(THEY), None
        then = t.effects(m[5].removesuffix(".") + ".")
        t.that_player = None
        return [*map(write, out), write(in_turn(read(group), [read(e) for e in then]))]
    return [*map(write, out), *they_each(t, group, as_you(m[5], True, True), False)]


@last_rule(rf"({WHO}) ((?!may )[^.]+)\. If they can't, they ([^.]+)")
def each_who_cant(t: Text, m: re.Match[str]) -> list[str]:
    """ "Each player sacrifices a creature. If they can't, they lose 3 life"."""
    return t.clause(f"{m[1]} {m[2]}. {m[1][:1].upper()}{m[1][1:]} who can't {m[3]}")


def which(t: Text, said: str, name: str) -> list[str]:
    """ "Who didn't discard a nonland card this way": only such a card counts."""
    m = re.fullmatch(
        r"(?:didn't )?(discard|sacrifice|discarded|sacrificed) (?:an? )?(.+) this way", said
    )
    if not m:
        return []
    if m[1][:7] != name.lower()[:7]:
        raise Refused(said)
    noun = m[2]
    if noun in ("card", "permanent"):
        return []
    if name == "Discard":
        return t.noun(noun.removesuffix(" card"), card=True)
    return t.filters(noun)


def at_once(
    t: Text, effect: Node, who: Tree, name: str, kinds: list[str], every: bool = False
) -> list[Tree]:
    """All of them do it, and then it is noted who did."""
    # Perhaps there is a name for it already, which what was read knows.
    named = effect.get("slot")
    done = write(named).strip('"') if named else t.new_slot()
    all_do = for_all(effect, who)
    assert isinstance(all_do, Node)
    all_do.set("slot", Node(f'"{done}"'))
    theirs = listing([*kinds, f"{AT_ONCE[effect.name]}({write(THEY)})"])
    least = write(effect.get("count") or read("N(1)")) if every else "N(1)"
    asked = count_of(f'Slot("{done}")', theirs, least)
    noted = read(f"If(cond: {asked}, then: [{write(as_well(name, THEY))}])")
    return [all_do, in_turn(who, [noted])]


# ---- "That player" ----


#: Somebody else controls something by now, so that who does isn't who did.
CHANGED = "who controls it"


def changed(t: Text, clause: str, found: list[str]) -> None:
    if any("[Control(" in f or f.startswith("Exchange") for f in found):
        t.known_as[CHANGED] = ""


AFTER.append(changed)


@rule(r"gain control of (target [^.]+ an opponent controls)\. That (?:player|opponent) ([^.]+)")
def taken_from(t: Text, m: re.Match[str]) -> list[str]:
    """Who controlled it before that."""
    found = t.clause(f"gain control of {m[1]}")
    if t.that_player or any(t.players) or len(t.targets) != 1 or "max" in t.targets[0]:
        raise Refused(m[0])
    name = t.new_slot()
    note = f'Note(what: Each([Controller(Target(0))]), slot: "{name}")'
    t.that_player = f'Slot("{name}")'
    return [note, *found, *t.clause(f"that player {m[2]}")]


@more("player", r"that (?:player|opponent)|they")
def who_controls_that(t: Text, m: re.Match[str]) -> str:
    """ "Whenever a creature an opponent controls enters, that player loses 1 life", and "destroy target
    creature an opponent controls. That player loses 3 life"."""
    if t.that_player or any(t.players) or CHANGED in t.known_as:
        raise Refused(m[0])
    if t.targets:
        if (
            len(t.targets) > 1
            or "max" in t.targets[0]
            or "ControlledBy(Opponents)" not in t.targets[0]
        ):
            raise Refused(m[0])
        who = "Controller(Target(0))"
    else:
        theirs = re.findall(r"(?:ControlledBy|OwnedBy)\((?:Opponents|Host\(This\)|You)\)", t.when)
        # What the event is about, and nothing else in it.
        if len(theirs) != 1 or "You" in theirs[0] or "OwnedBy" in theirs[0] or not re.match(
            r"(?:Moves|Attacks|Tapped|Untapped)\(what: \[", t.when
        ):  # fmt: skip
            raise Refused(m[0])
        if "Triggering" not in (t.it or "", t.that_other or ""):
            raise Refused(m[0])
        who = "Controller(Triggering)"
    t.subject = who
    return who


# ---- You, too ----


@rule(
    r"you and ((?:permanents|creatures|planeswalkers)) you control gain "
    r"(hexproof|shroud|protection from everything)(?: (until end of turn))"
)
def you_as_well(t: Text, m: re.Match[str]) -> list[str]:
    """What a player gets is a rule for them. [CR 702.11c]"""
    yours = t.clause(f"{m[1]} you control gain {m[2]} {m[3]}")
    if len(yours) != 1 or not (n := re.search(r"does: \[Gain\((\[.+\])\)\]", yours[0])):
        raise Refused(m[0])
    return [f"Rules(rules: [PlayersHave(have: {n[1]})])", *yours]


# ---- "The chosen creature" ----

KIND = r"creature|permanent|card|artifact|land|enchantment|planeswalker"
CHOICE = re.compile(r"(?s:.*\. )?[Cc]hoose (?:up to )?(?:\w+ )?(?:other )?target ([^.]*)")


def chosen_target(t: Text, clause: str, found: list[str]) -> None:
    """What is said of "the chosen creature" is about this target, whatever else there is."""
    if any("Target(0)" in f and re.match(r"Move|Destroy|Sacrifice|May|If", f) for f in found):
        t.known_as = {k: v for k, v in t.known_as.items() if not k.startswith("the chosen ")}
    if found or len(t.targets) != 1 or t.players[0] or not (m := CHOICE.fullmatch(clause)):
        return
    kinds = re.findall(rf"\b({KIND})(s?)\b", re.sub(r" (?:that|with|in|from|you|an) .*", "", m[1]))
    if not kinds:
        return
    kind, s = kinds[-1]
    if bool(s) == ("max" in t.targets[0]):
        # "Artifact, creature, or enchantment": it could be called each of them.
        names = {kind, "permanent"} - ({"permanent"} if kind == "card" else set())
        t.known_as |= {f"the chosen {k}{s}": "Target(0)" for k in sorted(names)}


AFTER.append(chosen_target)
