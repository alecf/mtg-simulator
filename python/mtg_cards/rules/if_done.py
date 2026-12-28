"""Whether something was done: "if you do", "when you do", "if you don't", "if ... this way".

What is asked about is the instruction right before it. What was paid as a cost is known to have
been paid, and of what was moved, a slot says what it was. Where nothing can tell, it is refused.
"""

from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import replace

from ..parse import (
    MADE,
    Refused,
    Text,
    after_you,
    listing,
    more,
    one_condition,
    paid_things,
    rule,
    with_slots,
)
from ..ron import Node, read, write

#: What anybody can do who wants to.
ALWAYS = re.compile(
    r"Draw|Create|AddMana|Get|GainLife|LoseLife|Damage|Shuffle|Take|Search|Note|"
    r"Act\(act: (?:Scry|Surveil|Investigate|Proliferate|Incubate|Amass|ManifestDread)"
)
#: Of these a slot says what it happened to.
KNOWN = ("Move", "Sacrifice", "Mill", "Discard")
KIND = r"(?:creature|card|permanent|artifact|land|enchantment|planeswalker|token)"


def paid_with(t: Text, text: str, rest: str) -> tuple[list[str], bool]:
    """A cost to pay while this resolves, and whether X is chosen for it."""
    c = Text(t.cards)
    c.it, c.much = "This" if t.it == "This" else None, t.much
    c.group = t.group if not (t.targets or t.unclear) else None
    said = text
    gone = re.search(
        r"Moves\(what: .*\bThis\b.*\b(?:to: (?!Batt)|from: Batt)", t.when
    )  # Another object by now. [CR 400.7]
    if not gone and (t.it == "This" or t.it is None and not about_another(t)):
        said = re.sub(
            r"\b(sacrifice|exert|exile|tap|from|on) (?:it|h[ie][mr]|this [a-z]+)$", r"\1 ~", said
        )
    if said == "tap ~":
        return ["TapUntapped(what: [This])"], False
    if m := re.fullmatch(r"pay (life|an amount of \{E\}) equal to ([^,.]+)", said):
        value = deepcopy(t).value(m[2])
        if "Target(" in value:
            raise Refused(f"cost {text!r}")
        t.much = value  # "That much" is as much as was paid.
        return [f"{'Life' if m[1] == 'life' else 'Energy'}({value})"], False
    if (
        (m := re.fullmatch(r"(?:(.+) and )?exile (?:it|that card)", said))
        and (t.it, t.moved, t.that_other) == ("Triggering", True, None)
        and not (t.targets or t.unclear)
        and re.match(r"Moves\(.*, to: Graveyard\)", t.when)
    ):
        # Where it is as this resolves, if it is still there.
        first, x = paid_with(t, m[1], "") if m[1] else ([], False)
        gone_there = "Exile(what: [In(Graveyard), Among(Now(Triggering))])"
        t.paid_for = {"exiled": gone_there}
        return [*first, gone_there], x
    cost, zone = c.cost(after_you(said))
    if zone != "Battlefield" or c.removed:
        raise Refused(f"cost {text!r}")
    x = bool(re.search(r"\bX\b", str(cost)))
    if x and (t.has_x or not re.fullmatch(r"pay (?:\{[^}]+\})+", text)):
        raise Refused(f"X in {text!r}")
    t.paid_for = paid_things(cost)
    if t.seen and {"exiled", "discarded", "revealed"} & {*t.paid_for}:
        t.seen = replace(t.seen, one=None, fresh=False)  # "That card" is what was paid with.
    if t.paid_for and (words := set(re.findall(rf"\b(?:that ({KIND})|its)\b", rest))):
        # "That creature" is what was paid with, if that is one, and nothing else can be meant.
        [(done, one)] = t.paid_for.items() if len(t.paid_for) == 1 else [("", "count: ")]
        same = all(
            w and re.search(rf"\b(?:{w}|{w.title()})\b", f"{text} {one}") for w in words - {""}
        )
        if about_another(t) or not same or "count: " in one or "total: " in one:
            if re.search(rf"\bthat {KIND}\b", rest) and same:
                raise Refused(f"which one: {rest!r}")
        else:
            t.that_other = f'Slot("{done}")'
            call(t, rest, f'Slot("{done}")')
    return cost, x


def call(t: Text, rest: str, what: str) -> None:
    """ "That creature" is this, whatever has happened since then, if nothing else can be meant."""
    for m in re.finditer(rf"\bthat {KIND}\b", rest):
        if m[0] != "that card" and not re.search(
            r"\b(?:target|chooses?|creates?|reveals?|search(?:es)?|puts? an?|(?:an?|another|each|enchanted|"
            rf"equipped) (?:[\w-]+ )*{KIND})\b",
            rest[: m.start()],
        ):
            t.known_as[m[0]] = what


def about_another(t: Text) -> bool:
    """Whether this has been about something else than this object itself."""
    if t.it not in (None, "This") or t.that_other or t.group or not all(t.players):
        return True
    return bool(re.search(r"\b(?:what|source|whom): |Host\(", re.sub(r"\w+: \[This\]", "", t.when)))


def done(t: Text, text: str) -> tuple[list[str], str | None]:
    """What this does, and how to ask whether that was done, if it may not have been."""
    found = t.effects(text + ".")
    return found, witness(t, found, text)


def named(t: Text) -> str:
    """The name that `rules/library.py` has for what was just moved, or a new one."""
    ref = (t.seen.did or t.seen.one.ref) if t.seen and t.seen.one else ""
    return ref[6:-2] if ref.startswith('Slot("then ') else t.new_slot()


def witness(t: Text, found: list[str], text: str) -> str | None:
    if all(ALWAYS.match(f) for f in found) or found[0].startswith("Search("):
        return None
    if len(found) == 1 and re.fullmatch(
        r"exiles? (?:(?:your|their) hand|all cards from (?:your|their) (?:hand|graveyard))", text
    ):
        return None  # That can be done with an empty hand or graveyard, too. [CR 118.12]
    last = found[-1]
    of = re.search(r"\bTarget\((\d+)\)", last)
    if len(found) == 1 and of and "max" not in t.targets[int(of[1])]:
        # What follows can have a target that is still there when this one isn't. [CR 608.2b]
        if text.startswith("gain control of ") and last.startswith(f"Lasting(what: {of[0]}, "):
            return f"Is({of[0]}, [ControlledBy(You)])"
        if text.startswith("have ") and last.startswith(f"Lasting(what: {of[0]}, "):
            return f"Compare(Count({of[0]}), Ge, N(1))"  # It is still there.
        if m := re.match(r"(un)?tap (?:another )?target ", text):
            # It has to be the other way for the target to be legal.
            was, now = ("Tapped", "Untapped") if m[1] else ("Untapped", "Tapped")
            if re.search(rf"\b{was}\b", t.targets[int(of[1])]):
                return f"Is({of[0]}, [{now}])"
    if last.startswith("PutCounters(") and len(found) == 1:
        # None at all, if that is gone or can't have any.
        slot = t.new_slot()
        found[-1] = f'{last[:-1]}, slot: "{slot}")'
        return f'Compare(Stored("{slot}"), Ge, N(1))'
    if not last.startswith(KNOWN) or any(f.startswith(("If(", "May", "ForEach(")) for f in found):
        raise Refused(f"whether it was done: {text!r}")
    if t.made and "slot:" not in last:
        last = found[-1] = f'{last[:-1]}, slot: "made")'
    if m := re.search(r', slot: "([^"]+)"\)$', last):
        slot = m[1]
    elif m := re.fullmatch(r'Count\(Slot\("(gone \d+)"\)\)', t.much or ""):
        slot = m[1]  # "That many" is already how many of these there are: see `that_many.py`.
        t.slots += 1
        found[-1] = f'{last[:-1]}, slot: "{slot}")'
    else:
        slot = named(t)
        found[-1] = f'{last[:-1]}, slot: "{slot}")'
        if (t.much or "").startswith('Count(Slot("gone '):
            t.much = f'Count(Slot("{slot}"))'  # "Draw that many cards": see `that_many.py`.
    return f'Compare(Count(Slot("{slot}")), Ge, N(1))'


LIFE = re.compile(r"(Gain|Lose)sLife\(who: You\)")


@more("each", r"1 (life you (gained|lost))")
@more("value", r"the amount of (life you (gained|lost))")
def life_just_now(t: Text, m: re.Match[str]) -> str:
    """What this is about, not what happened this turn."""
    same = LIFE.match(t.when)
    if m[1].replace("gained", "gain").replace("lost", "lose") in t.known_as or (
        same and same[1] == {"gained": "Gain", "lost": "Lose"}[m[2]]
    ):
        return "TriggeringAmount"
    raise Refused(m[0])


def reflexive(t: Text, text: str) -> list[str]:
    """ "When you do": another ability, for which the slots are kept, but no targets."""
    u = Text(t.cards)
    kept = keep(t, u)
    u.slots, u.has_x = t.slots, t.has_x
    u.made = t.made if not u.known_as else None
    if t.it == "This" and not t.made:  # What an effect has just made is what "it" is now.
        u.it = "This"
        if t.made or t.unclear:
            u.unclear = True  # "It" can be the token that was made.
    u.paid_for = t.paid_for
    if t.much == "TriggeringAmount":
        u.much = t.much
    if m := LIFE.match(t.when):
        u.known_as[f"life you {m[1].lower()}"] = "TriggeringAmount"
    if (t.that_other or "").startswith("Slot("):
        u.that_other = t.that_other
    now = ""
    if m := re.match(r"if ([^,]+), ", text):
        # Without that, it doesn't trigger. [CR 603.4]
        now = deepcopy(u).condition(m[1])
        if re.search(r"Target|Triggering", now):
            raise Refused(m[0])
        # And it has to be so for all of it as it resolves.
        does = u.effects(text[m.end() :] + ".")
        body = u.finish([f"If(cond: {now}, then: {listing(does)})"])
    else:
        body = u.body(text + ".")
    amount = ""
    if t.much == "TriggeringAmount" and "TriggeringAmount" in body:
        # What it was as the first one triggered.
        if t.has_x or re.search(r"\bX\b", body):
            raise Refused("which X")
        amount, body = "x: TriggeringAmount, ", body.replace("TriggeringAmount", "X")
    if "Triggering" in body or "Defender" in body and "Attacks(what: [This])" not in t.when:
        raise Refused("what it was about")
    t.slots = u.slots
    again = f"Reflexive({amount}body: {body})"
    notes = [
        f'Note(what: {of}, slot: "{slot}")'
        for slot, of in kept.items()
        if f'"{slot}"' in body + now
    ]
    return [*notes, f"If(cond: {now}, then: [{again}])" if now else again]


def keep(t: Text, u: Text) -> dict[str, str]:
    """Lets the ability that triggers now mean what the first one was about, and gives what is to be
    noted for that: neither the event nor the targets of the first one are its own."""
    kept: dict[str, str] = {}

    def slot(of: str) -> str:
        if not re.match(r"Target\(|Triggering", of):
            return of
        name = next((n for n, o in kept.items() if o == of), f"kept {len(kept) + 1}")
        kept[name] = of
        return f'Slot("{name}")'

    people = [i for i, player in enumerate(t.players) if player]
    if t.that_player and not people:
        u.that_player = slot(t.that_player)
    elif (
        len(people) == 1
        and not t.that_player
        and not re.search(r"Any|OneOf|max", t.targets[people[0]])
    ):
        u.that_player = slot(f"Target({people[0]})")
    things = [i for i, player in enumerate(t.players) if not player]
    if len(things) == 1 and not t.that_other and "max" not in t.targets[things[0]] and not t.gone:
        words = (
            re.findall(r"Type\((\w+)\)", t.targets[things[0]])
            if "OneOf" not in t.targets[things[0]]
            else []
        )
        for word in [w.lower() for w in words[:1]]:
            u.known_as[f"that {word}"] = slot(f"Target({things[0]})")
    elif not things and (t.that_other or "").startswith("Triggering"):
        u.that_other = slot(t.that_other or "")
    elif (
        not t.targets
        and (t.it or "").startswith("Triggering")
        and not (t.made or t.unclear or t.that_other)
        and not re.search(r"from: Battlefield|to: (?!Battlefield)|Casts|Discards", t.when)
    ):
        # Where it is now is where it was as this triggered.
        u.it = slot(t.it or "")
    if len(things) == 1 and re.search(r"In\(Graveyard\)(?!.*max)", t.targets[things[0]]):
        # As it was there, and not what the other ability targets.
        u.known_as["that card"] = slot(f"Target({things[0]})")
    for word, of in t.known_as.items():
        u.known_as[word] = slot(of)
    return kept


def then_do(t: Text, when: str, text: str) -> list[str]:
    text = text.removesuffix(".")
    if when == "When":
        return reflexive(t, text)
    one_condition(text)
    # Who did it isn't who does the rest: "If you do, ~ ..." names its own.
    t.subject = t.same = None
    return t.effects(text + ".")


DO = r"\. (If|When) you (?:do|pay), "


@rule(rf"you may ([^.]+){DO}(.+)")
@rule(rf"((?!you may|[^.]*\bmay\b)[^.]+){DO}(.+)")
def if_you_do(t: Text, m: re.Match[str]) -> list[str]:
    may = m[0].startswith("you may ")
    done_, text, or_else = m[1][:1].lower() + m[1][1:], m[3], ""
    if (n := re.fullmatch(r"(.+?)\. (?:If you don't|(Otherwise)), (.+)", text)) and not (
        # "If it's a Goblin card, put it onto the battlefield. Otherwise, ..." is about the card.
        n[2] and re.search(r"\. If [^.]+$", n[1])
    ):
        text, or_else = n[1], n[3]
    failed = None
    for way in (as_a_cost, as_an_action, as_two_sentences):
        state = deepcopy(t)
        try:
            found = way(state, may, done_, m[2], text, or_else)
        except Refused as e:
            failed = e
            continue
        state.unclear, state.paid_for, state.known_as = True, t.paid_for, t.known_as
        t.__dict__.update(state.__dict__)
        return found
    assert failed
    raise failed


def other(t: Text, text: str, then: str = "") -> str:
    if not text:
        return ""
    before = len(t.targets)
    one_condition(text)
    if (
        "~" in then
        and not about_another(t)
        and not re.search(rf"\b(?:target|token|{KIND})\b", then)
    ):
        # "Put a counter on this creature. Otherwise, sacrifice it".
        text = re.sub(r"\bit\b", "~", text)
    found = t.effects(text.removesuffix(".") + ".")
    if len(t.targets) > before:
        raise Refused("a target for only one of two")
    return f", or_else: {listing(found)}"


def both(before: Text, t: Text, when: str, then: str, or_else: str) -> str:
    """What is done otherwise, given how things were before, and after what is done if so."""
    new = len(t.targets) - len(before.targets)
    if not or_else or not new:
        return other(before, or_else, then)
    # The target is chosen before it is known which it will be, so that both have to be about it.
    word = re.search(rf"\btarget (?:[\w-]+ )*?({KIND})\b", then)
    if new != 1 or when == "When" or not word or not or_else.startswith(f"that {word[1]} "):
        raise Refused("a target for only one of two")
    before.targets, before.players = [*t.targets], [*t.players]
    before.last = None
    return other(before, or_else)


def as_a_cost(t: Text, may: bool, text: str, when: str, then: str, or_else: str) -> list[str]:
    if not may and not re.match(r"(?:sacrifice|discard|pay|exile|remove) ", text):
        raise Refused(f"clause {text!r}")
    other_t = deepcopy(t)
    cost, x = paid_with(t, text, then)
    if x:
        t.has_x, used = True, t.used_x
        t.much = None
    does = then_do(t, when, then)
    if x:
        t.has_x, t.used_x = False, used
        if "X" not in re.findall(r"\bX\b", str(does)):
            raise Refused("what X is for")
    other_t.slots = t.slots
    not_done = both(other_t, t, when, then, or_else)
    must = "" if may else "must: true, "
    choose = "choose_x: true, " if x else ""
    paid = with_slots(listing(cost), str(does))
    return [f"MayPay({must}cost: {paid}, {choose}then: {listing(does)}{not_done})"]


def as_an_action(t: Text, may: bool, text: str, when: str, then: str, or_else: str) -> list[str]:
    if re.match(
        r"(?:pay|have (?!(?:~|it) deal |target )|cast|play|look|reveal|choose|copy) ", text
    ):
        raise Refused(f"clause {text!r}")
    found = t.effects(f"{'you may ' if may else ''}{text}.")
    inner = found
    only = read(found[0])
    assert isinstance(only, Node)
    if len(found) == 1 and only.name == "May":
        if only.get("or_else") or only.get("who") not in (None, Node("You")):
            raise Refused(text)
        does = only.get("then")
        assert isinstance(does, list)
        inner = [write(e) for e in does]
    elif may and "Choose(" not in found[0]:
        raise Refused(f"clause {text!r}")
    asked = witness(t, inner, text)
    # It is no longer unclear what "it" is: what was just done was done by them alone.
    state = deepcopy(t)
    if n := re.search(r"(?:what|on): (?:Now\()?(Triggering|Target\(\d\))\b", inner[-1]):
        # As it was before it left.
        call(t, then, n[1])
    more_ = then_do(t, when, then)
    if MADE in str(more_) and inner[-1].startswith("Create(") and "slot: " not in inner[-1]:
        inner[-1] = f'{inner[-1][:-1]}, slot: "made")'
    if MADE in str(more_) and '"made"' not in str(inner):
        raise Refused("what was made")
    not_done = both(state, t, when, then, or_else)
    if asked:
        more_ = [f"If(cond: {asked}, then: {listing(more_)}{not_done})"]
    elif or_else and (len(found) != 1 or not may):
        raise Refused(text)
    out = [*inner, *more_]
    if inner is found:
        return out
    return [f"May(then: {listing(out)}{not_done})"]


def without_slot(effect: str) -> str:
    return re.sub(r', slot: "[^"]+"\)$', ")", effect)


def as_two_sentences(
    t: Text, may: bool, text: str, when: str, then: str, or_else: str
) -> list[str]:
    """ "Exile it. If you do, return that card": what is meant there is the same without the "if"."""
    if when == "When" or re.match(r"(?:pay|have|cast|play|look|reveal|copy) ", text):
        raise Refused(f"clause {text!r}")
    state = deepcopy(t)
    first = state.effects(f"{text}.")
    one_condition(then)
    joint = t.effects(f"{text}. {then[:1].upper()}{then[1:].removesuffix('.')}.")
    if len(first) != 1 or len(joint) < 2 or without_slot(first[0]) != without_slot(joint[0]):
        raise Refused(f"clause {text!r}")
    found = joint[:1]
    asked = witness(t, found, text)
    not_done = both(state, t, when, then, or_else)
    does = joint[1:]
    if asked:
        does = [f"If(cond: {asked}, then: {listing(does)}{not_done})"]
    elif or_else and not may:
        raise Refused(text)
    out = [*found, *does]
    return [f"May(then: {listing(out)}{not_done})"] if may else out


# ---- "This way" ----

DONE_TO = {"destroyed": "Destroy", "exiled": "Move", "sacrificed": "Sacrifice", "milled": "Mill",
           "returned": "Move", "discarded": "Discard"}  # fmt: skip


@rule(r"((?:[^.]+\. )*[^.]+)\. If (?:you )?(?:(an?|one or more|at least one) )?(.+?) (?:is|are|was|were) "
      r"(exiled|sacrificed|milled) this way, (.+)")  # fmt: skip
def this_way(t: Text, m: re.Match[str]) -> list[str]:
    """ "If a creature card was milled this way"."""
    if not m[2]:
        raise Refused(m[0])
    found = t.effects(m[1] + ".")
    at = [i for i, f in enumerate(found) if re.match(rf"{DONE_TO[m[4]]}\(", f)]
    if len(at) != 1 or m[4] == "exiled" and "to: Exile" not in found[at[0]]:
        raise Refused(f"what was {m[4]}")
    f = found[at[0]]
    if n := re.search(r', slot: "([^"]+)"\)$', f):
        slot = n[1]
    else:
        slot = named(t) if at[0] == len(found) - 1 else t.new_slot()
        found[at[0]] = f'{f[:-1]}, slot: "{slot}")'
    noun = m[3].removesuffix("s") if m[2] == "one or more" else m[3]
    card = noun.endswith("card")
    what = t.noun(noun.removesuffix(" card"), card=True) if card and noun != "card" else (
        [] if card else t.filters(noun))  # fmt: skip
    those = f'Those(Slot("{slot}"), {listing(what)})' if what else f'Slot("{slot}")'
    one_condition(m[5])
    then = t.effects(m[5].removesuffix(".") + ".")
    return [*found, f"If(cond: Compare(Count({those}), Ge, N(1)), then: {listing(then)})"]


# ---- What can't be done ----


@rule(r"((?!.*\bmay\b)[^.]+)\. If (you|they|the player|that player|that opponent) can't, (.+)")
def if_impossible(t: Text, m: re.Match[str]) -> list[str]:
    """ "Sacrifice a creature. If you can't, ..." [CR 609.3]"""
    said, who = m[1], m[2]
    before = deepcopy(t)
    if who == "you" and re.match(r"(?:pay|remove) ", said):
        cost, x = paid_with(t, said, "")
        if x or not re.search(r"^Energy|^RemoveCounters\(kind: [^,]+\)", str(cost[0])):
            raise Refused(m[0])
        return [f"MayPay(must: true, cost: {listing(cost)}{other(before, m[3], said)})"]
    found = t.effects(said + ".")
    last = read(found[-1])
    assert isinstance(last, Node)
    if last.name == "Move" and len(found) > 1 and found[-2].startswith("Choose("):
        chosen = read(found[-2])
        assert isinstance(chosen, Node)
        # "Put a land card from among them into your hand": there may be none.
        if chosen.get("min") or chosen.get("max") or chosen.get("who") or who != "you":
            raise Refused(m[0])
        slot = str(write(chosen.get("slot") or [])).strip('"')
        if last.get("what") != read(f'Slot("{slot}")'):
            raise Refused(m[0])
    elif last.name in ("Sacrifice", "Discard"):
        # Of several, as many as possible, and it isn't said what happens then.
        doer = write(last.get("who") or Node("You"))
        if (
            last.get("count")
            or (doer == "You") != (who == "you")
            or doer in ("Players", "Opponents")
        ):
            raise Refused(m[0])
        slot = "cannot"
        if last.get("slot"):
            raise Refused(m[0])
        last.set("slot", Node(f'"{slot}"'))
        found[-1] = write(last)
    else:
        raise Refused(m[0])
    if re.search(r"\bthis way\b|\. ", m[3].removesuffix(".")):
        raise Refused(m[0])
    then = t.effects(m[3].removesuffix(".") + ".")
    return [*found, f'If(cond: Compare(Count(Slot("{slot}")), Eq, N(0)), then: {listing(then)})']
