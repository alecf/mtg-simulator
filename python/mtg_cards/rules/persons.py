"""Who does it: "its controller", "each opponent", "that player", before anything that "you" can do.

"Target player reveals their hand and loses 1 life" is read as "you reveal your hand and lose 1 life"
by the same rules as everything that you do, and then what it says about `You` is said about that
player. Whoever the text calls "you" in the meantime is "thou" there, and `Me` in a definition.
"""

from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import fields, is_dataclass, replace
from typing import Any

from ..parse import (
    NUM,
    VERBS,
    Refused,
    Text,
    after_you,
    last_rule,
    listing,
    more,
    rule,
    sentences,
)
from ..ron import Node, Tree, nodes, read, write

# ---- Definitions ----

#: Where nobody is named, "you" do it.
BY_YOU = {
    "AddManaOf": "who", "Piles": "chooser", "Get": "who", "Take": "who", "IncreaseSpeed": "who",
    "FlipCoin": "who", "RollDice": "who", "Search": "who", "ExileUntil": "who", "Shuffle": "who",
    "Create": "who", "Emblem": "who", "ChooseNumber": "who", "Copy": "who", "May": "who",
    "MayPay": "who", "Choose": "who", "ChooseWord": "who", "CastFree": "who", "CastFor": "who",
    "CastPaying": "who", "ExtraTurn": "who",
}  # fmt: skip
#: Everything about these is said, or it doesn't matter who does it.
SAID = {
    "AddManaTo", "Damage", "LoseLife", "GainLife", "SetLife", "Draw", "Discard", "Mill", "Reveal",
    "Note", "Sacrifice", "Move", "Lasting", "Destroy", "DestroyForGood", "Regenerate", "Tap",
    "Untap", "Counter", "PutCounters", "RemoveCounters", "MoveCounters", "DoubleCounters", "If",
    "ForEach", "Rules", "Delayed", "Reflexive", "Act", "Attach", "Unattach", "Fight", "Transform",
    "LoseGame", "WinGame", "Arrange", "Remember", "Phase", "RemoveFromCombat", "ExileUntilLeaves",
    "PhaseOutUntilLeaves", "ExchangeControl", "Process", "Table", "BecomeCopy", "Heal", "Flip",
    "ExchangeLife", "TurnFaceDown", "TurnFaceUp", "SameCounters", "BecomeBlocked", "EndTurn",
}  # fmt: skip
#: Keyword actions that permanents do, or that are done to them, whoever says so.
OF_PERMANENTS = {
    "Adapt", "Connive", "Endure", "Explore", "Monstrosity", "Suspect", "Harness", "Transform",
}  # fmt: skip
#: Rules that say everything about whom they are for.
RULES = {"Cant", "Must", "Replace", "PlayersHave", "AttackAsThough", "BlockAsThough", "HandSize"}
#: What these mean depends on who the ability belongs to, without saying so.
ONLY_YOURS = {
    "Team", "Teammate", "Commanders", "StartingLife", "CommanderColors", "CommanderCasts",
    "CommanderIdentity", "CommanderColor", "HasHit", "Goaded", "Given", "Linked", "Circled",
}  # fmt: skip
#: Abilities that something gets: "you" in them is whoever controls that.
INSIDE = {("New", "abilities"), ("Emblem", "abilities"), ("Gain", "")}
YOU, ME = Node("You"), Node("Me")


class Person:
    """Says about somebody what a definition says about you."""

    def __init__(self, who: str, theirs: bool) -> None:
        self.who = read(who)
        #: Whether "opponents" are those of this player.
        self.theirs = theirs
        #: The slots with cards that belong to this player.
        self.own: set[str] = set()

    def effects(self, found: list[str]) -> list[Tree]:
        return [self.effect(read(f)) for f in found]

    def effect(self, e: Tree) -> Tree:
        assert isinstance(e, Node)
        name = e.name
        if name == "AddMana":
            assert e.fields
            return Node("AddManaTo", [("who", self.who), ("mana", e.fields[0][1])])
        if name not in SAID and name not in BY_YOU:
            raise Refused(f"{name} of somebody else")
        if name == "Act" and e.get("who") is None and write(e.fields[0][1]) not in OF_PERMANENTS:  # type: ignore[index]
            e.set("who", YOU)
        if name == "Rules":
            rules = e.get("rules")
            assert isinstance(rules, list)
            for r in rules:
                if not isinstance(r, Node) or r.name not in RULES:
                    raise Refused("a rule for somebody else")
                if r.name == "PlayersHave" and r.get("who") is None:
                    r.set("who", YOU, first=True)
        if name in BY_YOU and e.get(BY_YOU[name]) is None:
            e.set(BY_YOU[name], YOU, first=True)
        if name in ("Move", "CounterTo") and write(e.get("to") or []) == "Battlefield":
            self.under(e)
        self.remember(e)
        for i, (key, v) in enumerate(e.fields or []):
            if key in ("then", "or_else", "do", "does") and name != "Lasting":
                assert isinstance(v, list)
                new: Tree = [self.effect(x) for x in v]
            elif key == "under":
                new = v if v != ME else YOU
            else:
                new = self.said(v, name, key)
            assert e.fields
            e.fields[i] = (key, new)
        return e

    def remember(self, e: Node) -> None:
        slot = e.get("slot")
        if not isinstance(slot, Node):
            return
        if e.name == "Search":
            yours = e.get("of") is None and e.get("zones") is None
        elif e.name == "Choose":
            f = e.get("from")
            yours = isinstance(f, list) and Node("OwnedBy", [("", YOU)]) in f
        elif e.name in ("Mill", "Draw", "Discard"):
            yours = e.get("who") == YOU
        else:
            yours = self.belongs(e.get("what"))
        if yours:
            self.own.add(slot.name)

    def belongs(self, what: Tree | None) -> bool:
        """Whether these cards are this player's own."""
        if not isinstance(what, Node):
            return False
        first = what.fields[0][1] if what.fields else None
        if what.name == "Slot":
            return isinstance(first, Node) and first.name in self.own
        if what.name in ("Now", "Those"):
            return self.belongs(first)
        if what.name == "Top":
            return what.get("of") in (None, YOU)
        if what.name == "All":
            return isinstance(first, list) and Node("OwnedBy", [("", YOU)]) in first
        return False

    def under(self, e: Node) -> None:
        """Under whose control it enters, which can be only "you" or its owner."""
        under = e.get("under")
        if under == ME or (isinstance(under, Node) and under.name == "Owner"):
            return
        if self.who == ME:
            e.set("under", ME)
        elif self.belongs(e.get("what")):
            e.set("under", Node("Owner"))
        else:
            raise Refused("under whose control")

    def said(self, v: Tree, of: str = "", key: str = "") -> Tree:
        if isinstance(v, list):
            return [self.said(x, of, key) for x in v]
        if (of, key) in INSIDE:
            if any(n == ME for n in nodes(v)):
                raise Refused("who that is, in an ability that something gets")
            return v
        if v.fields is None:
            if v.name in ONLY_YOURS:
                raise Refused(f"{v.name} of somebody else")
            if v.name == "You":
                return self.who
            if v.name == "Me":
                return YOU
            if self.theirs and v.name in ("Opponents", "Opponent"):
                those = Node("OpponentsOf", [("", self.who)])
                return those if v.name == "Opponents" else Node("Among", [("", those)])
            return v
        if v.name in ONLY_YOURS:
            raise Refused(f"{v.name} of somebody else")
        if v.name == "Devotion" and v.get("who") is None:
            v.set("who", YOU)
        if v.name in ("Top", "TopUntil") and v.get("of") is None:
            v.set("of", YOU, first=True)
        for i, (k, x) in enumerate(v.fields):
            if k == "effects":
                assert isinstance(x, list)
                v.fields[i] = (k, [self.effect(y) for y in x])
            else:
                v.fields[i] = (k, self.said(x, v.name, k))
        return v


# ---- Sentences ----


def third(v: str) -> str:
    """ "Searches", "copies"."""
    if re.search(r"[^aeiou]y$", v):
        return v[:-1] + "ies"
    return v + ("es" if v.endswith(("ch", "s", "x", "sh")) else "s")


BASE = {third(v): v for v in VERBS} | {"has": "have", "doesn't": "don't", "does": "do"}
MODAL = r"may|can't|can|don't|doesn't|must"
THIRD = "|".join(sorted(BASE, key=len, reverse=True))
PLAIN_VERB = "|".join(sorted([*VERBS, "have"], key=len, reverse=True))
#: After these a sentence goes on with another verb.
JOINT = r"(, then |,? and then |,? and |,? or |, )"
YOUR = (
    r"(?=library|hand|graveyard|life|upkeep|next|turn|end step|draw step|opponents?|mana pool|"
    r"deck|command zone|first|second|combat|starting|discard|own|devotion|untap step)"
)


def as_you(said: str, several: bool, same: bool) -> str:
    """What somebody does, as though you did it. `same`: "that player" is who that is."""
    said = re.sub(r"\b([Yy])ou\b", lambda m: "Thou" if m[1] == "Y" else "thou", said)
    said = re.sub(r"\b([Yy])our\b", lambda m: "Thy" if m[1] == "Y" else "thy", said)
    out = []
    for i, s in enumerate(re.split(r"(?<=\.) ", said)):
        out.append(sentence(s, i == 0, several, same))
    said = " ".join(out)
    whom = r"they|that player|the player" if same or several else "they"
    if m := re.search(rf"\bunless (?:{whom}) ((?:{THIRD}|{PLAIN_VERB})\b[^.]+)", said):
        # "Unless that player pays {2} or discards a card".
        does = re.sub(r" of their choice\b", " of your choice", predicate(m[1], True))
        said = f"{said[: m.start()]}unless you {does}{said[m.end() :]}"
    if same:
        said = re.sub(r"\b(?:that player|the player)'s\b", "your", said)
        said = re.sub(r"\b(?:that player|the player) (controls|owns)\b", "you control", said)
    if several and re.search(r"\bthat player\b", said):
        said = re.sub(r"\bthat player's\b", "your", said)
    said = re.sub(r"\btheir " + YOUR, "your ", said)
    said = re.sub(rf"\b(unless|if|as|that|than|the [a-z]+) they (?=(?:{PLAIN_VERB}|{MODAL}|do|did)\b)",
                  r"\1 you ", said)  # fmt: skip
    if not re.search(r"\b(?:opponent|player|controller|owner)s?\b(?!'s hand)", said):
        # Nobody else is there who could be meant.
        said = re.sub(r"\bthey (control|own)\b", r"you \1", said)
    return re.sub(r"\bthey've\b", "you've", said)


def sentence(s: str, first: bool, several: bool, same: bool) -> str:
    who = r"(?:[Tt]hey|[Tt]hat player|[Tt]he player)" if same else r"[Tt]hey"
    if first:
        return predicate(s, several)
    if m := re.fullmatch(rf"(Then |then )?{who} ((?:{THIRD}|{PLAIN_VERB}|{MODAL})\b.+)", s):
        return f"{m[1] or ''}{'you' if m[1] else 'You'} {predicate(m[2], True)}"
    # Whoever may do something is who is asked about right after that.
    asked = r"(?:[Tt]hey|[Tt]hat player|[Tt]he player)"
    if m := re.fullmatch(rf"If {asked} (do|don't|does|doesn't|can't), (.+)", s):
        did = {"does": "do", "doesn't": "don't"}.get(m[1], m[1])
        return f"If you {did}, {rest(m[2], who)}"
    if m := re.fullmatch(r"(Otherwise|Then), (.+)", s):
        return f"{m[1]}, {rest(m[2], who)}"
    if n := re.fullmatch(rf"(Then )?((?:{PLAIN_VERB})\b.*)", s, re.I):
        return ("Then thou " if n[1] else "Thou ") + n[2][:1].lower() + n[2][1:]
    return s


def rest(s: str, who: str) -> str:
    """What comes after a condition: they do something, or it is you after all."""
    if m := re.fullmatch(rf"{who} ((?:{THIRD}|{PLAIN_VERB}|{MODAL})\b.+)", s):
        return "you " + predicate(m[1], True)
    if re.match(rf"(?:{PLAIN_VERB})\b", s):
        return "thou " + s
    return s


def predicate(s: str, several: bool) -> str:
    """ "Discards a card, then draws a card" without the s."""
    parts = re.split(JOINT, s)
    modal = several
    for i in range(0, len(parts), 2):
        p = parts[i]
        word, _, more_ = p.partition(" ")
        end = word[len(word.rstrip(".")) :]
        bare = word.rstrip(".")
        if re.fullmatch(MODAL, bare):
            modal = True
        if bare in BASE:
            parts[i] = BASE[bare] + end + (" " + more_ if more_ else "")
        elif i and bare in VERBS and not modal and "or" not in parts[i - 1]:
            parts[i] = "thou " + p
    return "".join(parts)


# ---- Reading ----


def renamed(t: Text, you: str, me: str) -> None:
    """In what a text remembers."""

    def change(v: Any) -> Any:
        if isinstance(v, str):
            return re.sub(r"\b(?:You|Me)\b", lambda m: you if m[0] == "You" else me, v)
        if isinstance(v, tuple):
            return tuple(change(x) for x in v)
        if is_dataclass(v) and not isinstance(v, type):
            return replace(v, **{f.name: change(getattr(v, f.name)) for f in fields(v)})
        return {change(x) for x in v} if isinstance(v, set) else v

    for name in ("it", "that_player", "that_other", "subject", "much", "group", "same", "last",
                 "they", "seen"):  # fmt: skip
        setattr(t, name, change(getattr(t, name)))


def done_by(t: Text, who: str, text: str, *, theirs: bool = False) -> list[Tree]:
    """The effects of a text in which somebody else is "you", said about them."""
    before = len(t.targets)
    child = deepcopy(t)
    renamed(child, "Me", "You" if who == "Me" else "Thou")
    child.subject = "You"
    if re.match(rf"(?:{MODAL})\b", text):
        text = "you " + text
    found = child.effects(text + ("" if text.endswith((".", '"')) else "."))
    person = Person(who, theirs)
    out = person.effects(found)
    new = [write(person.said(read(x))) for x in child.targets[before:]]
    renamed(child, who, "You")
    child.targets[before:] = new
    t.__dict__.update(child.__dict__)
    t.subject = who
    return out


#: What everybody can do at the same time.
TOGETHER = {
    "Draw", "Discard", "Sacrifice", "GainLife", "LoseLife", "Mill", "Create", "PutCounters",
    "Shuffle", "SetLife", "LoseGame",
}  # fmt: skip
#: What can happen at the same time to what they have.
TO_THEIRS = {"Move", "Destroy", "Tap", "Untap", "Reveal"}
THEY = Node("Slot", [("", Node('"they"'))])


def theirs_of_all(v: Tree) -> bool:
    """Everything of some kind that this player has: with several players, that is one big group."""
    if not (isinstance(v, Node) and v.name == "All" and v.fields):
        return False
    those = v.fields[0][1]
    assert isinstance(those, list)
    whose = [Node("OwnedBy", [("", THEY)]), Node("ControlledBy", [("", THEY)])]
    rest = [f for f in those if f not in whose]
    return len(rest) < len(those) and not any(n.name == "Slot" for f in rest for n in nodes(f))


def at_once(effects: list[Tree]) -> bool:
    for e in effects:
        assert isinstance(e, Node)
        if e.name not in TOGETHER | TO_THEIRS or e.get("bottom") or e.get("nth"):
            return False
        if e.name in TO_THEIRS and not any(theirs_of_all(v) for _, v in e.fields or []):
            return False
        for k, v in e.fields or []:
            if k == "slot":
                return False
            if k in ("who", "on") and v == THEY or theirs_of_all(v):
                continue
            if any(n in (THEY, Node("TriggeringAmount")) for n in nodes(v)):
                return False
        whose = e.get("on" if e.name == "PutCounters" else "who")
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

    def in_turn(do: Node) -> Node:
        return Node("ForEach", [("what", read(who)), ("slot", Node('"they"')), ("do", [do])])

    first = found[0]
    assert isinstance(first, Node)
    if first.name in ("May", "MayPay") and len(found) == 1 and first.get("who") == THEY:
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
                may.set(key, [as_well(name, THEY)])
                after += [for_all(e, slot(name)) for e in does]
            else:
                return None
        if may.get("then") is None and may.name == "May":
            may.set("then", [])
        return [in_turn(may), *after] if after else None
    if chosen := chosen_and_moved(t, found):
        do, after = chosen
        return [
            Node("ForEach", [("what", read(who)), ("slot", Node('"they"')), ("do", do)]),
            *after,
        ]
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


def chosen_and_discarded(t: Text, who: str, found: list[Tree]) -> list[Tree] | None:
    """ "Discards any number of cards": all of them choose, and then all discard. [CR 101.4]"""
    if len(found) < 3:
        return None
    choose, discard = found[:2]
    assert isinstance(choose, Node) and isinstance(discard, Node)
    if choose.name != "Choose" or discard.name != "Discard" or discard.get("slot") is None:
        return None
    it = Node("Slot", [("", choose.get("slot") or [])])
    if choose.get("who") != THEY or discard.get("who") != THEY or discard.get("these") != it:
        return None
    name = t.new_slot()
    do: Tree = [choose, as_well(name, it)]
    return [
        Node("ForEach", [("what", read(who)), ("slot", Node('"they"')), ("do", do)]),
        Node(
            "Discard",
            [("who", read(who)), ("these", slot(name)), ("slot", discard.get("slot") or [])],
        ),
    ]


def in_steps(t: Text, who: str, found: list[Tree]) -> list[Tree] | None:
    """ "Discards their hand, then draws that many cards": first all discard. [CR 608.2e]"""
    names: list[Tree] = []
    out: list[Tree] = []
    if first := chosen_and_discarded(t, who, found):
        gone = found[1]
        assert isinstance(gone, Node)
        out, found = first, found[2:]
        names.append(gone.get("slot") or [])
    for e in found:
        assert isinstance(e, Node)
        name = e.get("slot")
        alone = Node(e.name, [f for f in e.fields or [] if f[0] != "slot"])
        asks = [n for n in nodes(e) if n.name == "Slot" and n != THEY]
        if name is not None and (e.name not in ("Discard", "Move") or asks or not at_once([alone])):
            return None
        if asks:
            if any(n.fields is None or n.fields[0][1] not in names for n in asks):
                return None
            if e.name not in ("Draw", "Mill", "Create", "GainLife", "LoseLife"):
                return None
            do = each_ones(e, names)
            out.append(
                Node("ForEach", [("what", read(who)), ("slot", Node('"they"')), ("do", [do])])
            )
        elif at_once([alone]):
            out.append(for_all(e, read(who)))
        else:
            return None
        if name is not None:
            names.append(name)
    return out


def each_ones(v: Tree, names: list[Tree]) -> Tree:
    """Of what is in these slots, only that of the player who it is about."""
    if isinstance(v, list):
        return [each_ones(x, names) for x in v]
    if v.name == "Slot" and v.fields and v.fields[0][1] in names:
        return Node("Those", [("", v), ("", [Node("OwnedBy", [("", THEY)])])])
    return Node(v.name, v.fields and [(k, each_ones(x, names)) for k, x in v.fields])


def for_all(v: Tree, who: Tree) -> Tree:
    """The same with all of them in place of one."""
    if isinstance(v, list):
        # What any player has is everything.
        all_ = [Node(o, [("", Node("Players"))]) for o in ("OwnedBy", "ControlledBy")]
        return [y for x in v if (y := for_all(x, who)) not in all_]
    if v == THEY:
        return who
    return Node(v.name, v.fields and [(k, for_all(x, who)) for k, x in v.fields])


def they_each(t: Text, who: str, text: str, theirs: bool) -> list[str]:
    """What each of several players does. [CR 101.4, 608.2e]"""
    if re.search(r"(?:^|\. (?:then )?|, then |,? and )thou (?!control|own)", text, re.I):
        raise Refused(f"you do it once: {text!r}")
    found = done_by(t, write(THEY), text, theirs=theirs)
    t.subject = who
    # Nothing that one of them did is left to talk about.
    t.made = t.they = t.last = None
    if all_search(found) or at_once(found):
        return [write(for_all(e, read(who))) for e in found]
    t.unclear, t.seen = True, None
    if first := decided_first(t, who, found) or in_steps(t, who, found):
        return [write(e) for e in first]
    return [write(Node("ForEach", [("what", read(who)), ("slot", Node('"they"')), ("do", found)]))]


def plural(t: Text, who: str) -> bool:
    """Whether these can be several players."""
    if m := re.fullmatch(r"Target\((\d+)\)", who):
        return bool(re.search(r"\b(?:max|each): ", t.targets[int(m[1])]))
    return bool(re.match(r"(?:Players|Opponents\b|OpponentsOf|All|Each|Those)", who))


SUBJECT = re.compile(
    rf"((?:[Ee]ach|[Tt]hat|[Tt]arget|[Aa]ny number|[Uu]p to|[Ii]ts|[Tt]heir|[Tt]he|[Ee]nchanted|"
    rf"[Ee]quipped|[Yy]our|[Yy]ou and|[Dd]efending|[Tt]hey|[Aa]n? (?:opponent|player)|~'s|"
    rf"{NUM} target)\b[^.\"]*?) (?=(?:each )?(?:{THIRD}|{PLAIN_VERB}|{MODAL})\b)"
)


@last_rule(r"(?s:.+)")
def somebody(t: Text, m: re.Match[str]) -> list[str]:
    """ "Its controller sacrifices it"."""
    failed: Refused | None = None
    text = m[0]
    s = SUBJECT.match(text)
    if not s or goes_without(text):
        raise Refused(f"clause {text!r}")
    # "They may draw a card and lose 1 life": both, or nothing.
    both = re.search(rf"\bmay\b[^.]*?(?:,? and|, then) (?:{PLAIN_VERB})\b", text)
    if len(sentences(text)) > 1 or re.search(JOINT, text) and not both:
        if t.alone:
            raise Refused(f"clause {text!r}")
        # Only what can't be read one by one is taken together.
        state = deepcopy(t)
        state.alone = True
        try:
            found = state.effects(text + ".")
        except Refused:
            pass
        else:
            state.alone = False
            t.__dict__.update(state.__dict__)
            return found
    while s:
        subject, said = s[1], text[s.end() :]
        try:
            state = deepcopy(t)
            found = does(state, subject, said)
        except Refused as e:
            failed = failed or e
        else:
            t.__dict__.update(state.__dict__)
            return found
        # The subject may be longer: "each opponent who controls a creature".
        longer = re.compile(rf".{{{s.end() + 1},}}? (?=(?:{THIRD}|{PLAIN_VERB}|{MODAL})\b)")
        s = None
        if (n := longer.match(text)) and "." not in n[0] and '"' not in n[0]:
            s = re.compile(rf"(.{{{n.end() - 1}}}) ").match(text)
    raise failed or Refused(f"clause {text!r}")


@last_rule(rf"[Yy]ou ((?:{PLAIN_VERB})\b.+)")
def you_yourself(t: Text, m: re.Match[str]) -> list[str]:
    """ "You return a land you control to its owner's hand", which is what "return ..." is, too."""
    t.subject = "You"
    return t.clause(m[1])


#: What only makes sense together with who did something before it.
ABOUT_THEM = re.compile(
    r"\b(?:they|them|their|the player|that player|that much|that many|this way)\b", re.I
)


def goes_without(text: str) -> bool:
    """Whether the last part of a text is about somebody else and can be read by itself."""
    other = r"(?:~|(?:you|this [a-z]+|each (?:player|opponent|other player)|target (?:player|opponent)))(?= )"
    for at in reversed([*re.finditer(rf"(?<=\.) (?:Then )?|(?:,? and |, then )(?={other})", text)]):
        first, rest = text[: at.start()], text[at.end() :]
        if first.count('"') % 2 == 0:
            return not ABOUT_THEM.search(rest) and not rest.startswith("Otherwise")
    return False


def does(t: Text, subject: str, said: str) -> list[str]:
    if not re.search(r"\b(?:players?|opponents?|controllers?|owners?|they)\b", subject, re.I):
        raise Refused(f"clause {subject!r}")
    before: list[str] = []
    first_that = that(t)
    if n := re.fullmatch(r"[Aa]n? (opponent|player)(?: of your choice)?", subject):
        # You choose who, as nothing says otherwise. [CR 608.2d]
        slot = t.new_slot()
        who = f'Slot("{slot}")'
        before = [f'Choose(from: [{n[1].title()}], slot: "{slot}")']
    else:
        who = t.player(subject)
    if who in ("You", "Me"):
        raise Refused(f"clause {said!r}")
    several = plural(t, who)
    each = bool(re.match(r"[Ee]ach ", subject))
    same = first_that in (None, who) or several and each
    text = as_you(said.removeprefix("each "), several and not each or subject == "they", same)
    if "that player" in text and same and first_that is None:
        text = re.sub(r"\bthat player\b", "you", text)
    theirs = bool(re.search(r"\byour opponents?\b", text))
    if theirs and re.search(r"(?<!your )\bopponents?\b", text):
        raise Refused(f"whose opponents: {said!r}")
    if several:
        return they_each(t, who, text, theirs)
    found = done_by(t, who, text, theirs=theirs)
    out = [write(e) for e in found]
    if re.search(r"Delayed\(|Reflexive\(", str(out)) and re.search(r"Target\(|Triggering", who):
        # That is another ability, which knows only what has been put aside.
        out = [f'Note(what: {who}, slot: "who")'] + [x.replace(who, 'Slot("who")') for x in out]
    if t.that_player is None and not any(t.players):
        t.that_player = who
    return before + out


def that(t: Text) -> str | None:
    """Who "that player" is before this."""
    try:
        return deepcopy(t).player("that player")
    except Refused:
        return None if not t.that_player and not any(t.players) else "unclear"


# ---- "You may have target creature get +2/+0 until end of turn" ----

WHOM = r"(?:up to \w+ )?target |enchanted |equipped |that |each |it |~ "


@last_rule(rf"(you may )?have ((?:{WHOM})[^.\"]*)")
def have_them(t: Text, m: re.Match[str]) -> list[str]:
    """It is what they do, and whether they do is up to you."""
    failed = Refused(m[0])
    for n in re.finditer(rf"(?<= )(?:{PLAIN_VERB})\b", m[2]):
        who, does = m[2][: n.start()].strip(), m[2][n.start() :]
        several = re.match(r"(?:up to (?!one)\w+ )?target \w+s\b", who)
        if not several:
            does = re.sub(
                rf"(^|\band |, |\bthen )({PLAIN_VERB})\b", lambda x: x[1] + verb_of_one(x[2]), does
            )
        state = deepcopy(t)
        try:
            found = state.clause(f"{who} {does}")
        except Refused as e:
            failed = e
            continue
        t.__dict__.update(state.__dict__)
        return [f"May(then: {listing(found)})"] if m[1] else found
    raise failed


def verb_of_one(v: str) -> str:
    return {"have": "has", "be": "is"}.get(v) or third(v)


# ---- Which player ----

KINDS = "creature|permanent|spell|land|card|artifact|enchantment|planeswalker|token|source"


@more("player", rf"(?:that (?:{KINDS})|its)'?s? (controller|owner)")
def whose(t: Text, m: re.Match[str]) -> str:
    """ "That land's controller", and "its controller" where it is this object after all."""
    who = t.pronoun("it" if m[0].startswith("its") else "that creature")
    t.subject = f"{m[1].title()}({who})"
    return t.subject


@more("player", rf"(?:(enchanted|equipped) (?:{KINDS})|(target .+))'s (controller|owner)")
def whose_is_that(t: Text, m: re.Match[str]) -> str:
    who = "Host(This)" if m[1] else t.target(m[2])
    if not m[1] and "max: " in t.targets[-1]:
        raise Refused(f"which one's {m[3]}")
    t.subject = f"{m[3].title()}({who})"
    return t.subject


@more("player", r"enchanted opponent")
def enchanted_opponent(t: Text, m: re.Match[str]) -> str:
    t.subject = "Host(This)"
    return t.subject


@more("player", r"the player|(?:the|that) opponent")
def the_player(t: Text, m: re.Match[str]) -> str:
    return t.player("that player")


# ---- More that a player does ----


#: What anybody who wants to can do, so that who doesn't has decided so.
ALWAYS = r"Draw|Create|GainLife|LoseLife|Damage|Shuffle|Take|Act\(act: (?:Scry|Surveil|Investigate)"


@rule(r"reveal your hand")
def reveal_hand(t: Text, m: re.Match[str]) -> list[str]:
    return ["Reveal(what: All([In(Hand), OwnedBy(You)]))"]


@rule(r"you may ([^.]+)\. If you don't, (.+)")
def may_or_else(t: Text, m: re.Match[str]) -> list[str]:
    """Either this, or else that."""
    other = deepcopy(t)
    paid = after_you(m[1])
    try:
        cost, zone = Text(t.cards).cost(paid)
        if zone != "Battlefield" or re.search(r"\bX\b|\bThis\b", str(cost)):
            raise Refused(m[1])
        did = f"MayPay(cost: {listing(cost)}"
    except Refused:
        then = t.effects(m[1] + ".")
        if not re.match(rf"(?:{ALWAYS})\b", then[0]) or len(then) > 1:
            raise Refused(f"it may not be possible: {m[1]!r}") from None
        did = f"May(then: {listing(then)}"
    before = len(t.targets)
    other.targets, other.players = deepcopy(t.targets), list(t.players)
    or_else = other.effects(m[2] + ".")
    t.targets, t.players = other.targets, other.players
    if len(t.targets) > before:
        raise Refused("a target for only one of two")
    t.unclear = True
    return [f"{did}, or_else: {listing(or_else)})"]


# ---- "Thou" ----

THOU = re.compile(r"\b([Tt])h(?:ou|y)\b")


def back(text: str) -> str:
    if re.search(r"\byou(?:r|rs|rself)?\b", text, re.I) or not THOU.search(text):
        raise Refused(f"who is who: {text!r}")
    text = re.sub(r"\b([Tt])hou\b", lambda m: "You" if m[1] == "T" else "you", text)
    return re.sub(r"\b([Tt])hy\b", lambda m: "Your" if m[1] == "T" else "your", text)


@rule(r"(?s:.*\b[Tt]h(?:ou|y)\b.*)")
def original(t: Text, m: re.Match[str]) -> list[str]:
    """What you do after all, while somebody else is "you"."""
    if re.match(rf"(?:{PLAIN_VERB})\b", m[0], re.I):
        raise Refused(f"who does it: {m[0]!r}")
    text = back(m[0])
    if n := re.fullmatch(rf"[Yy]ou ((?:{PLAIN_VERB})\b.+)", text):
        try:
            state = deepcopy(t)
            found = done_by(state, "Me", n[1])
        except Refused:
            pass
        else:
            t.__dict__.update(state.__dict__)
            return [write(e) for e in found]
    return [write(e) for e in done_by(t, "Me", text)]


def in_other_words(method: str) -> None:
    """The same for the other things that a text can say."""

    @more(method, r"(?s:.*\b[Tt]h(?:ou|y)\b.*)")
    def said(t: Text, m: re.Match[str]) -> Any:
        before = len(t.targets)
        text = back(m[0])
        renamed(t, "Me", "You")
        found = getattr(t, method)(text)
        person = Person("Me", False)
        t.targets[before:] = [write(person.said(read(x))) for x in t.targets[before:]]
        renamed(t, "Me", "You")
        if isinstance(found, list):
            return [write(person.said(read(x))) for x in found]
        return write(person.said(read(found)))


for _method in ("filters", "target", "thing", "player", "value", "each", "condition"):
    in_other_words(_method)
