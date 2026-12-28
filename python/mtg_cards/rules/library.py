"""Cards that move between zones: what the rules about libraries, hands, graveyards, and exile share.

- `Cards` and `Seen`: which cards the text has brought up, so that "it", "them", "the rest", and "one of
  those cards" mean something in the sentences after that.
- `pick`: "up to two creature cards from among them", "a card at random from their hand": which cards.
- `Place`: "on the bottom of its owner's library in a random order": where cards go. Everything that is
  put into a library is read by this.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from ..parse import (
    AFTER,
    COUNTERS,
    EFFECTS,
    MILLED_TO,
    NAMED_LATER,
    NUM,
    OF_FACE,
    TOGETHER,
    Parser,
    Refused,
    Rule,
    Text,
    all_of,
    as_a_whole,
    listing,
    more,
    one_of,
    refers,
)
from ..words import BASIC_LANDS, NTH

#: Who does something, at the beginning of a clause.
WHO = (
    r"(?:you|target player|target opponent|each player|each opponent|each other player|that player|they|"
    r"its controller|its owner|that (?:creature|permanent|land|artifact|spell|card)'s (?:controller|owner)|"
    r"defending player|that opponent|the player|the owner)"
)
POSS = (
    r"(?:your|their|his or her|its owner's|their owner's|their owners'|that card's owner's|that player's|"
    r"its controller's|that library's owner's|target player's|target opponent's|an opponent's|"
    r"each player's|each opponent's|defending player's|the player's|the owner's)"
)
ANY_NUMBER = "N(999)"
#: What the source has exiled with its other abilities. Those are in exile only for now.
EXILED = 'Linked("exiled")'
WITH_THIS = r"(?: from among(?: the)?(?: other)? cards(?: you own)?)? exiled with (?:~|it)"
SEVERAL = ("Players", "Opponents")


@dataclass(frozen=True)
class Cards:
    ref: str
    many: bool = False
    #: Where they are, if that is known.
    zone: str = ""
    #: Whose library or hand they were in.
    of: str = "You"
    #: What was done to them: "the milled cards", "cards exiled this way".
    how: str = ""
    #: One for each of several players, so that "it" is right.
    each: bool = False
    #: What it was on the battlefield, if it has just left that: "its power" is what it was there.
    was: str = ""


@dataclass(frozen=True)
class Seen:
    """The cards that the text has brought up."""

    #: All that were looked at, revealed, milled, exiled, or found.
    pile: Cards | None = None
    #: What has been taken out of the pile, so that "the rest" is known.
    taken: tuple[str, ...] = ()
    #: What "that card", "it", "them" are.
    one: Cards | None = None
    #: Nothing else was mentioned since, which "it" could be.
    fresh: bool = False
    #: Whether there is one depends on a choice: "if you do".
    chosen: bool = False
    #: What shows that it was done, if that isn't the card: "you may reveal cards until you reveal a land".
    did: str = ""
    #: Something was put into a hand: "if you didn't put a card into your hand this way".
    kept: bool = False
    #: What was done before that: "for each card discarded this way", after others were drawn.
    earlier: tuple[Cards, ...] = ()
    #: A library of yours may have been searched: "if you search your library this way, shuffle".
    searched: bool = False
    #: Set by the rule that has just been applied.
    new: bool = False
    n: int = 0


def seen(t: Text) -> Seen:
    return t.seen or Seen()


def remember(t: Text, **what: object) -> None:
    s = seen(t)
    t.seen = replace(s, **{"new": True, "did": "", "earlier": before(s), **what})  # type: ignore[arg-type]


def forget(t: Text) -> None:
    """No cards are spoken of any more."""
    remember(t, pile=None, taken=(), one=None)


def before(s: Seen) -> tuple[Cards, ...]:
    """Only what has a name of its own: the others are named when that is needed, one after another."""
    named = s.pile and not s.did and s.pile.ref.startswith("Slot(") and "then " not in s.pile.ref
    return (*s.earlier, s.pile) if named and s.pile and s.pile not in s.earlier else s.earlier


def first_rule(pattern: str) -> Callable[[Rule], Rule]:
    """Like `rule`, but tried before all others."""
    compiled = re.compile(pattern)

    def add(f: Rule) -> Rule:
        EFFECTS.insert(0, (compiled, f))
        return f

    return add


# ---- What the next sentence can refer to ----

DONE = {"Mill": "milled", "Discard": "discarded", "Draw": "drawn"}


def innermost(effect: str) -> tuple[str, str]:
    """`May(then: [Mill(..)])` as the effect in it and what closes it. The same for `If`."""
    if effect.startswith(("May(", "If(")) and "or_else" not in effect and effect.endswith(")])"):
        inner = effect[effect.index("then: [") + 7 : -2]
        depth, parts = 0, [0]
        for i, c in enumerate(inner):
            depth += (c in "([") - (c in ")]")
            if depth == 0 and inner[i : i + 2] == ", ":
                parts.append(i + 2)
        last, end = innermost(inner[parts[-1] :])
        return last, end + "])"
    return effect, ""


def after(t: Text, clause: str, found: list[str]) -> None:
    bring_up(t, clause, found)
    if (what := t.notes.get("shuffled in")) and f"Move(what: {what}, to: Library)" in found[-2:]:
        t.much = SHUFFLED  # "Draw that many cards".
        return
    one = seen(t).one
    if not one or not one.many or one.how not in COUNTED or several(one.of):
        return  # Each of several players has a number of their own, which `draws` knows.
    if t.much and re.search(r"\bdiscards? that many cards$", clause):
        return  # "Draw that many cards, then discard that many. You gain that much": still that.
    last = str(found[-1:])
    name = one.ref.removeprefix('Slot("').removesuffix('")')
    if one.ref in last or f'slot: "{name}"' in last or name.startswith("then "):
        t.much = f"Count({one.ref})"  # "Then draw that many cards."


#: What cards were done so that "that many" is how many of them.
COUNTED = ("discarded", "moved", "exiled", "milled", "chosen")


def bring_up(t: Text, clause: str, found: list[str]) -> None:
    s = seen(t)
    if found and found[-1].startswith("Delayed("):
        # It isn't done yet, so nothing can depend on whether it was.
        t.seen = replace(s, new=False, chosen=False)
        return
    if s.new:
        t.seen = replace(s, new=False, fresh=True)
        # What it was about before is no longer what "it" is.
        t.unclear = True
        return
    last = innermost(found[-1])[0] if found else ""
    word = last.partition("(")[0]
    if word in ("Move", *DONE) and "slot:" not in last:
        ref, m = f'Slot("then {s.n + 1}")', None
        if word == "Move":
            m = re.match(r"Move\(what: (.+?), to: (\w+)", last)
            if not m:
                return
            target = re.fullmatch(r"(?:Now\()?Target\((\d+)\)\)?", m[1])
            many = (
                "max: " in t.targets[int(target[1])]
                if target
                else not re.fullmatch(r"(?:Now\()?(?:This|Triggering|Host\(This\))\)?", m[1])
            )
            if s.one and m[1] == s.one.ref:
                many = s.one.many
            zone, how = m[2], "exiled" if m[2] == "Exile" else "moved"
        else:
            many, zone, how = "count: " in last or "these: " in last, "", DONE[word]
            zone = {"Mill": "Graveyard", "Draw": "Hand", "Discard": "Graveyard"}[word]
        who = re.search(r"who: ((?:\w+\()?\w+\)?)", last)
        was = ""
        if word == "Move" and m and zone != "Battlefield" and not many:
            left = (
                "In(" not in t.targets[int(target[1])]
                if target
                else m[1] == "Triggering" and t.when.startswith("Attacks(")
            )
            was = m[1] if left else ""
        cards = Cards(ref, many, zone, who[1] if who else "You", how, was=was)
        if (
            found[-1] != last
            and s.one
            and s.one.ref.startswith("Slot(")
            and f"what: {s.one.ref}," in last
        ):
            # It may not have been moved, and "it" is the same card all the same: "Otherwise, put it ...".
            cards = replace(cards, ref=s.one.ref)
            t.seen = Seen(
                cards,
                (),
                cards,
                fresh=True,
                chosen=True,
                did=ref,
                kept=s.kept,
                searched=s.searched,
                n=s.n + 1,
                earlier=before(s),
            )
            return
        t.seen = Seen(
            cards,
            (),
            cards,
            fresh=True,
            chosen=found[-1] != last,
            kept=s.kept,
            searched=s.searched,
            n=s.n + 1,
            earlier=before(s),
        )
        return
    if t.seen:
        if (
            found
            and last != found[-1]
            and s.one
            and s.one.ref.replace("Slot(", "slot: ")[:-1] in last
        ):
            s = replace(s, chosen=True)  # "You may discard a card. If you do".
            t.seen = s
            if s.fresh and word == "Discard" and found[-1].startswith("If("):
                return  # "If ..., you may discard a card. If you do": nothing else was done since.
        mine = {s.one.ref if s.one else "", s.pile.ref if s.pile else ""}
        if last.startswith("Create(") or refers(str(found)) - mine:
            t.seen = replace(s, fresh=False)


#: A card in a hand can't be followed there, so what was put there is asked for. [CR 400.7]
KEPT = 'Slot("kept")'


#: Whether you searched your library, whatever was found.
SEARCHED = 'Stored("searched")'
DID_SEARCH = 'Remember(slot: "searched", value: N(1))'


#: "Each card exiled from their hand this way", which are noted before that.
FROM_HAND = 'Slot("from hand")'


#: How many cards were shuffled into a library, where they can't be counted any more.
SHUFFLED = 'Stored("shuffled")'


def name_later(found: list[str], more_: list[str]) -> list[str]:
    """Slots for what later effects refer to, and "reveal it" as a part of the search."""
    text = str(more_)
    last = found[-1] if found else ""
    if (
        last.startswith(("May(", "If("))
        and "Search(" in last
        and "Shuffle(" not in last
        and "Shuffle(" in text
        and SEARCHED not in text
        and "or_else: " not in last
    ):
        raise Refused("who shuffles, if nobody searched")
    for name in dict.fromkeys(re.findall(r'Slot\("(then \d+)"\)', text)):
        if f'"{name}"' in str(found) or f'slot: "{name}"' in text or not found:
            continue
        inner, end = innermost(found[-1])
        if inner.startswith(("Move(", "Mill(", "Discard(", "Draw(")) and "slot: " not in inner:
            whole = found[-1][: len(found[-1]) - len(end)]
            found = [*found[:-1], f'{whole[:-1]}, slot: "{name}"){end}']
    if SEARCHED in text and SEARCHED.replace("Stored(", "slot: ")[:-1] not in str(found) + text:
        for i in reversed(range(len(found))):
            head, there, tail = found[i].rpartition("Search(")
            if there:
                found = [*found[:i], f"{head}{DID_SEARCH}, {there}{tail}", *found[i + 1 :]]
                break
    if SHUFFLED in text and SHUFFLED not in str(found):
        for i in reversed(range(len(found))):
            if m := re.fullmatch(r"Move\(what: (All\(.+\)), to: Library\)", found[i]):
                count = f'Remember(slot: "shuffled", value: Count({m[1]}))'
                found = [*found[:i], count, *found[i:]]
                break
    if FROM_HAND in text and 'slot: "from hand"' not in str(found) + text:
        for i in reversed(range(len(found))):
            if m := re.match(r"Move\(what: (.+), to: Exile", found[i]):
                note = f'Note(what: Those({m[1]}, [In(Hand)]), slot: "from hand")'
                found = [*found[:i], note, *found[i:]]
                break
    if 'Slot("made")' in text and last.startswith("Create(") and 'slot: "' not in last:
        # What several sentences did together is only known here.
        found = [*found[:-1], f'{found[-1][:-1]}, slot: "made")']
    if KEPT in text and 'slot: "kept"' not in text:
        for i in reversed(range(len(found))):
            head, there, tail = found[i].rpartition("to: Hand")
            if there and tail.startswith(")"):
                found = [*found[:i], f'{head}{there}, slot: "kept"{tail}', *found[i + 1 :]]
                break
    if more_ and "Arrange(" in str(found):
        # Cards that are put back in an order can't be followed any more, so the others go first.
        arranged, end = innermost(found[-1])
        if (
            not end
            and arranged.startswith("Arrange(")
            and re.match(r"Move\(what: Those\(", more_[0])
        ):
            found, more_[0] = [*found[:-1], more_[0]], arranged
        rest = str(more_[1:] if more_[0] == arranged else more_)
        if refers(rest) & refers(str(found)):
            raise Refused("cards that were put back in an order")
    m = re.fullmatch(r'Search\(.*slot: "([^"]+)"\)', found[-1]) if found else None
    if m and more_ and more_[0] == f'Reveal(what: Slot("{m[1]}"))' and "reveal: " not in found[-1]:
        end = f'slot: "{m[1]}")'
        found = [*found[:-1], found[-1].removesuffix(end) + "reveal: true, " + end]
        del more_[0]
    return found


ASKS_ALL = re.compile(
    r"\b(?:May|MayPay|Choose|ChooseNumber|ChooseWord|ExileUntil|CastFree|CastPaying|CastFor)"
    r"\((?:must: true, )?who: (?:Players|Opponents|Each|Those|All)\b"
)


def pieces(text: str) -> list[str]:
    """What is listed here, up to the bracket that closes it."""
    depth, at = 0, 0
    out: list[str] = []
    for i, c in enumerate(text):
        depth += (c in "([") - (c in ")]")
        if depth < 0:
            return [*out, text[at:i]]
        if depth == 0 and text.startswith(", ", i):
            out.append(text[at:i])
            at = i + 2
    return [*out, text[at:]]


def either_way(text: str) -> None:
    """What is spoken of after "if ..., instead ..." has to have been brought up in either case."""
    for m in re.finditer(r"If\(cond: ", text):
        inside = pieces(text[m.end() :])
        ways = [
            {x for x in re.findall(r'slot: "([^"]+)"', p)}
            for p in inside
            if p.startswith(("then: ", "or_else: "))
        ]
        after_ = ", ".join(pieces(text[m.end() + len(", ".join(inside)) + 1 :].removeprefix(", ")))
        if len(ways) == 2 and (ways[0] ^ ways[1]) & {
            x for x in re.findall(r'(?:Slot|Stored)\("([^"]+)"\)', after_)
        }:
            raise Refused("what was brought up only in one case")


def moved_for_later(found: list[str], more_: list[str]) -> list[str]:
    """What waits for a later time has to know the cards as what they became where they were put:
    "Put it onto the battlefield. Sacrifice it at the beginning of the next end step". [CR 400.7]"""
    later = [i for i, x in enumerate(more_) if x.startswith("Delayed(")]
    for name in dict.fromkeys(re.findall(r'Slot\("([^"]+)"\)', str([more_[i] for i in later]))):
        moving = f'Move(what: Slot("{name}"), '
        for n, text in enumerate(found):
            at = text.find(moving)
            while at >= 0:
                end = closing(text, at + len("Move("))
                move = text[at:end]
                if m := re.search(r', slot: "([^"]+)"$', move):
                    for i in later:
                        more_[i] = more_[i].replace(f'Slot("{name}")', f'Slot("{m[1]}")')
                else:
                    text = f'{move}, slot: "{name}"'.join((text[:at], text[end:]))
                at = text.find(moving, at + 1)
            found = [*found[:n], text, *found[n + 1 :]]
    return found


def closing(text: str, at: int) -> int:
    """Where the bracket that is open at `at` closes."""
    depth = 1
    while depth:
        depth += {"(": 1, ")": -1}.get(text[at], 0)
        at += 1
    return at - 1


def all_named(parser: object, abilities: list[str]) -> list[str]:
    """No card may speak of something that wasn't noted before, nor ask several players as one."""
    for text in abilities:
        either_way(text)
        if m := ASKS_ALL.search(text):
            raise Refused(f"several players at once: {m[0]}")
        # A group that each player's choice is added to begins as nothing.
        text = re.sub(r'Each\(\[Slot\("[^"]+"\), Slot\("theirs"\)\]\)', "", text)
        for m in re.finditer(
            r'Slot\("((?:it|then|top|kept|from hand|fallen|made|gone)(?: \d+)?)"\)', text
        ):
            before = text[: m.start()]
            # In what a static ability does to several things, it is each of them.
            within = before[before.rfind("Static(what: ") :] if "Static(what: " in before else ""
            if text.startswith("AttackCost("):
                continue  # Each creature that attacks.
            if m[1] == "it" and "NextSpell(" in before:
                continue  # The spell, once it is cast.
            if m[1] == "it" and within and not re.search(r"\b(?:body|effects): ", within):
                continue
            # In what `NextSpell` gives, it is that spell.
            next_one = before[before.rfind("NextSpell(") :] if "NextSpell(" in before else ""
            if m[1] == "it" and next_one.count("(") > next_one.count(")"):
                continue
            # `slot: "it"`, `dealt: "it"`; and `each: ..` goes through them as "it".
            if before.endswith("Note(what: Each(["):
                continue  # One player's after the other's.
            each = m[1] == "it" and re.search(
                r"each: |Static\(what: .+, does: \[(?:Boost|Base)\((?:(?!Gain\(|does: ).)*$", before
            )  # Each of those that a static ability is about, too.
            # Or what is added to it, one player after the other.
            added = re.match(
                r'(Slot\("[^"]+"\)), Slot\("[^"]+"\)\]\), slot: "([^"]+)"', text[m.start() :]
            )
            if added and added[2] == m[1]:
                continue
            # In the rules for it, that is the next spell itself.
            of_next = m[1] == "it" and (at := before.rfind("NextSpell(")) >= 0
            if of_next and closing(text, at + len("NextSpell")) > m.start():
                continue
            if not re.search(rf'(?:: |ThisWay\(|Some\()"{m[1]}"', before) and not each:
                raise Refused(f"what {m[1]!r} is")
    return abilities


#: What only one player is asked for: with several, the engine takes the first.
ASKED = re.compile(
    r"\b(?:Choose|ChooseNumber|ChooseWord|May|MayPay|AddManaOf|ActivateMana|ExileUntil|CastFree|"
    r"CastFor|CastPaying|Copy)\((?!secret: true)[^()]*?who: (?:Players|Opponents|Each\(|All\()"
)


def one_is_asked(parser: object, abilities: list[str]) -> list[str]:
    """ "Each player may" has to go through the players one by one."""
    if m := ASKED.search(str(abilities)):
        raise Refused(f"only one player: {m[0]!r}")
    return abilities


AFTER.append(after)
NAMED_LATER.append(name_later)
NAMED_LATER.append(moved_for_later)
TOGETHER.append(all_named)
TOGETHER.append(one_is_asked)


def apart_from(taken: tuple[str, ...]) -> list[str]:
    return [x if x.startswith(("In(", "OneOf(")) else f"Not(Among({x}))" for x in taken]


def place_of(cards: Cards) -> str:
    """Where they are now, as a filter."""
    if cards.how in ("milled", "discarded") and cards.zone == "Graveyard":
        return MILLED_TO
    return f"In({cards.zone})"


def perhaps_taken(t: Text, cards: Cards) -> None:
    """The card that was found may stay where it is, and is one of "the rest" then: "you may cast
    that card. Put all revealed cards not cast this way on the bottom"."""
    s = seen(t)
    if s.pile and s.pile.zone and cards.ref in s.taken:
        t.seen = replace(s, taken=tuple(place_of(s.pile) if x == cards.ref else x for x in s.taken))


def only_used(parser: object, abilities: list[str]) -> list[str]:
    """Without the slots that nothing refers to."""
    out = []
    for text in abilities:
        for slot in dict.fromkeys(re.findall(r', slot: ("it(?: \d+)?")\)', text)):
            if text.count(slot) == 1:
                at = text.index(f", slot: {slot})")
                depth, i = 1, at
                while depth:
                    i -= 1
                    depth += (text[i] in ")]") - (text[i] in "([")
                if re.search(r"\b(?:Discard|Draw|Mill|Move)$", text[:i]):
                    text = text[:at] + text[at + len(f", slot: {slot}") :]
        out.append(text)
    return out


TOGETHER.append(only_used)


def rest_of(t: Text) -> Cards:
    s = seen(t)
    if not s.pile:
        raise Refused("the rest of what")
    if not s.taken:
        raise Refused("the rest, but nothing was taken")
    apart = listing(apart_from(s.taken))
    return replace(s.pile, ref=f"Those({s.pile.ref}, {apart})", many=True)


ONE = re.compile(
    r"it|the card|that card|(?:that|the) (?:[a-z]+ )?(?:card|creature|land|permanent|artifact|"
    r"enchantment|planeswalker|Aura|Equipment)|"
    r"the (milled|exiled|revealed|discarded|drawn|chosen|found) card|"
    r"the card (milled|exiled|revealed|discarded|chosen) this way|the last card"
)
THEM = re.compile(
    r"they|them|(?:those|the) (?:[a-z]+ )?(?:cards|creatures|lands|permanents)|both(?: cards| of them)?|"
    r"all of them|each of them|"
    r"(?:the|all the|all) (milled|exiled|revealed|discarded|drawn|chosen) cards|"
    r"(?:the|all|all the) cards (milled|exiled|revealed|discarded|chosen) this way"
)
REST = re.compile(
    r"the rest(?: of (?:them|those cards|the cards(?: revealed this way)?|the revealed cards|the milled cards))?|the others?|"
    r"the other cards?|the remaining cards?|"
    r"(?:all |any |the )?other cards (?:revealed|exiled|milled) this way|"
    r"(?:all |any )?(?:cards|the cards|(?:the )?revealed cards|(?:the )?exiled cards) (?:revealed this way |exiled this way )?(?:that weren't|not) (?:put|cast) "
    r"(?:onto the battlefield|into your hand|this way|into your hand this way|onto the battlefield this way)|"
    r"all cards revealed this way that weren't put (?:onto the battlefield|into your hand)"
)


def same_doing(cards: Cards, word: str | None) -> bool:
    return word in (None, "chosen", "found", cards.how) or word == "revealed" == cards.how


def known(t: Text, p: str) -> Cards | None:
    """Cards that have been brought up: "that card", "those cards", "the rest"."""
    return brought_up(t, p) or exiled_before(t, p)


def exiled_before(t: Text, p: str) -> Cards | None:
    """ "The exiled card", if another ability of the same object exiled it. [CR 607.2a, 607.3]"""
    m = re.fullmatch(r"(?:the |all the )?exiled (cards?)", p)
    here = [line for line in t.cards.about.split("\n") if re.search(r"\bexiled cards?\b", line)]
    if (
        not m
        or "exiled" in t.paid_for
        or seen(t).pile
        or any(re.search(r"\b[Ee]xiles?\b.*\bexiled card", x) for x in here)
    ):
        return None
    return Cards(f"Those({EXILED}, [In(Exile)])", m[1] == "cards", "Exile", "", "exiled")


def brought_up(t: Text, p: str) -> Cards | None:
    s = seen(t)
    all_of_them = re.fullmatch(r"(?:all (?:the )?|the )(.+ cards) revealed this way", p)
    if all_of_them and t.notes.get("revealed until") == all_of_them[1]:
        # "Until you reveal two creature cards": those are all there are among them.
        return s.one
    if REST.fullmatch(p):
        return rest_of(t)
    if m := ONE.fullmatch(p):
        how = m[1] or m[2]
        one = s.one
        if not one or (one.many and not one.each) or not same_doing(one, how):
            return None
        if p == "it" and not s.fresh:
            return None
        if re.fullmatch(r"(?:that|the) (?:creature|land|permanent|artifact|enchantment)", p):
            return one if one.zone == "Battlefield" else None
        return one
    if m := THEM.fullmatch(p):
        how = m[1] or m[2]
        both = s.one if s.one and s.one.many else s.pile
        if how and how != "chosen" and s.pile and s.pile.how == how:
            both = s.pile
        if not both or not both.many or not same_doing(both, how):
            return None
        if p in ("they", "them") and not s.fresh:
            return None
        if re.fullmatch(r"(?:those|the) (?:creatures|lands|permanents)", p):
            return both if both.zone == "Battlefield" else None
        return both
    return None


@more("thing", f"(?:{ONE.pattern}|{THEM.pattern})")
def thing_seen(t: Text, m: re.Match[str]) -> str:
    cards = known(t, m[0])
    if not cards:
        raise Refused(f"object {m[0]!r}")
    if m[0] in ("it", "they", "them") and cards.zone not in ("", "Battlefield"):
        # "Exile target creature. Untap it" can't be about that creature.
        raise Refused(f"what {m[0]!r} is, if not the card")
    return cards.ref


def cards_or_thing(t: Text, p: str) -> Cards:
    """What is to be moved, whatever says so."""
    p = re.sub(r"\b[Tt]his card$", "~", p)
    # "It" is a card found since, or what the text was about before that.
    if found := known(t, p):
        return found
    # "That card": whatever the event was about.
    if p == "that card" and t.it == "Triggering" and not t.unclear and not t.targets:
        p = "it"
    ref = t.moving(p)
    target = re.fullmatch(r"Target\((\d+)\)", ref)
    many = "max: " in t.targets[int(target[1])] if target else ref.startswith("All(")
    return Cards(ref, many)


# ---- Whose ----


def by_whom(t: Text, word: str | None, said: str = "") -> str:
    """Who does it. Without a word it is whoever did the thing before, or you."""
    if word is None:
        verb = said.removeprefix("may ").partition(" ")[0]
        if verb.endswith("s") and (t.subject or "You") == "You":
            raise Refused(f"who {verb}")
        return t.subject or "You"
    return t.player(word)


def whose(t: Text, p: str, who: str = "You") -> str:
    """ "Your", "their", "target player's"."""
    before = t.subject
    try:
        if p == "your":
            return "You"
        if p in ("their", "his or her"):
            if who not in ("You", ""):
                return who
            return t.player("that player")
        if p == "each player's":
            return "Players"
        if p == "each opponent's":
            return "Opponents"
        if p == "an opponent's":
            raise Refused("which opponent")
        return t.player(p.removesuffix("'s"))
    finally:
        t.subject = before


@more(
    "player",
    r"(that card|the exiled card|that spell|that permanent|that land|that artifact)'s (owner|controller)",
)
def owner_of(t: Text, m: re.Match[str]) -> str:
    what = "that creature" if m[1] in ("that permanent", "that land", "that artifact") else m[1]
    if m[1] == "that spell":
        objects = [i for i, player in enumerate(t.players) if not player]
        if (
            len(objects) != 1
            or "In(Stack)" not in t.targets[objects[0]]
            or "max: " in t.targets[objects[0]]
        ):
            raise Refused(m[0])
        ref = f"Target({objects[0]})"
    else:
        ref = cards_or_thing(t, what).ref
        if m[2] == "controller":
            # Who controlled it as it left: a card in a graveyard has no controller.
            ref = re.sub(r"^Now\((.+)\)$", r"\1", ref)
    t.subject = f"{m[2].title()}({ref})"
    return t.subject


@more("player", r"the player|(?:the|that) opponent")
def the_player(t: Text, m: re.Match[str]) -> str:
    return t.player("that player")


# ---- Where to ----

IN_ORDER = r"(?: in (?:any|a random) order)?"
ON_IT = (
    rf" with (?:an additional |an? |{NUM} (?:additional )?)(?:{COUNTERS}) counters?"
    rf"(?: and an? (?:{COUNTERS}) counter)? on (?:it|them|each of them)"
)
ENTERS = (
    rf"(?:,? (?:tapped|attacking|transformed|face down|under {POSS} control|"
    rf"attached to (?:~|it|that creature|that player|target player|enchanted creature|(?:up to one )?(?:another )?target creature(?: you control)?|"
    rf"an? [a-z ]+ you control)|"
    rf"and(?= attacking| under| attached))|{ON_IT})*"
)
PLACE = (
    rf"(?:(?:in)?to {POSS} (?:hand|graveyard)s?|onto the battlefield{ENTERS}|to the battlefield{ENTERS}|"
    rf"(?:back )?(?:on|to)(?: the)? (?:top|bottom)(?: of (?:{POSS}|that) librar(?:y|ies))?{IN_ORDER}|"
    rf"on (?:your|their|its owner's) choice of the top or(?: the)? bottom of (?:{POSS}|that) library|"
    rf"(?:back )?into {POSS} library (?:just )?(?:\w+ from the top(?: or on the bottom)?|"
    rf"beneath the top (?:card|(?:{NUM}) cards)(?: of that library)?)|"
    rf"back{IN_ORDER}|into exile)"
)


@dataclass(frozen=True)
class Place:
    zone: str
    #: Of a library: at the bottom, so many from the top, or whichever somebody wants.
    bottom: bool = False
    nth: int = 0
    #: Beneath so many cards, where that isn't known before.
    beneath: str = ""
    either: bool = False
    #: "any" or "random": how several cards are put there.
    order: str = ""
    #: Whatever else a `Move` says about what enters the battlefield.
    more: str = ""


def place(t: Text, p: str, who: str, own: bool = True) -> Place:
    """Reads a `PLACE`. `own`: whether the cards belong to `who`, who puts them there."""
    p = p.strip()
    m = re.search(r" in (any|a random) order$", p)
    order = {"any": "any", "a random": "random"}[m[1]] if m else ""
    if m:
        p = p[: m.start()]
    p = p.removeprefix("back ")
    if p == "back" or p == "":
        return Place("Library", order=order)
    if p == "into exile":
        return Place("Exile")
    if re.fullmatch(rf"(?:in)?to {POSS} hands?", p):
        return Place("Hand")
    if re.fullmatch(rf"(?:in)?to {POSS} graveyards?", p):
        return Place("Graveyard")
    if "choice of the top or" in p:
        return Place("Library", either=True)
    if m := re.search(r"library (?:just )?beneath the top (.+) cards", p):
        return Place("Library", beneath=t.amount(m[1]))
    if m := re.search(r"library (?:just )?(?:(\w+) from the top( or)?|beneath the top card)", p):
        if m[1] and m[1] not in NTH:
            raise Refused(p)
        return Place("Library", nth=NTH[m[1]] if m[1] else 2, either=bool(m[2]))
    if m := re.match(r"(?:on|to)(?: the)? (top|bottom)\b", p):
        return Place("Library", bottom=m[1] == "bottom", order=order)
    if m := re.fullmatch(r"(?:on)?to the battlefield(.*)", p):
        return Place("Battlefield", more=entering(t, m[1], who, own))
    raise Refused(f"where to: {p!r}")


def entering(t: Text, p: str, who: str, own: bool) -> str:
    """ "Tapped and attacking under your control with a +1/+1 counter on it"."""
    out, under = "", ""
    while p:
        if m := re.match(r",? and(?= )", p):
            pass
        elif m := re.match(rf",? under ({POSS}) control", p):
            theirs = m[1] not in ("your",) or who != "You"
            if m[1] == "your":
                under = "You"
            elif m[1].startswith(("target ", "an opponent", "each ", "defending ")):
                # Somebody else than who puts it there: a `Move` can't say so.
                raise Refused(f"under whose control: {p!r}")
            elif "owner" in m[1] or (theirs and own):
                under = "Owner"
            else:
                raise Refused(f"under whose control: {p!r}")
        elif m := re.match(r",? (tapped|transformed)", p):
            out += f", {m[1]}: true"
        elif m := re.match(r",? attacking", p):
            out += ", combat: Some(Attacking())"
        elif m := re.match(r",? face down", p):
            out += ", face_down: ()"
        elif m := re.match(
            rf" with (an additional |an? |{NUM} (?:additional )?)({COUNTERS}) counters?"
            rf"(?: and an? ({COUNTERS}) counter)? on (?:it|them|each of them)",
            p,
        ):
            n = t.amount(m[1].replace("additional", "").strip())
            also = f', ("{m[3]}", N(1))' if m[3] else ""
            out += f', counters: [("{m[2]}", {n}){also}]'
        elif m := re.match(r",? attached to (.+?)(?=$| tapped| under| with)", p):
            before = t.subject
            if m[1] == "that player" and "enchanted player" in t.cards.about:
                whom = "Host(This)"
            else:
                whom = t.player(m[1]) if m[1].endswith(" player") else t.thing(m[1])
            t.subject = before  # It is still "you" who shuffles.
            out += f", attached: Some({whom})"
        else:
            raise Refused(f"how it enters: {p!r}")
        p = p[m.end() :]
    if not under and who != "You":
        if not own:
            raise Refused("under whose control")
        under = "Owner"
    return out + (f", under: {under}" if under else "")


def put(t: Text, cards: Cards, to: Place, who: str = "You") -> list[str]:
    """Puts these cards there. Everything that goes into a library goes through here."""
    what = cards.ref
    if to.zone != "Library":
        return [f"Move(what: {what}, to: {to.zone}{to.more})"]
    if to.either:
        if cards.many:
            raise Refused("each of them on the top or the bottom")
        chooser = "" if who == "You" else f"who: {who}, "
        top = put(t, cards, Place("Library", nth=to.nth), who)
        return [
            f"May({chooser}then: {listing(top)}, or_else: [Move(what: {what}, to: Library, bottom: true)])"
        ]
    if to.nth or to.beneath:
        if cards.many:
            raise Refused("which one first")
        # With fewer cards there, it goes to the bottom. [CR 401.7]
        deep = f"beneath: {to.beneath}" if to.beneath else f"nth: {to.nth}"
        return [f"Move(what: {what}, to: Library, {deep})"]
    if to.bottom:
        # The order of cards at the bottom isn't asked for.
        order = ", random: true" if to.order == "random" else ""
        return [f"Move(what: {what}, to: Library, bottom: true{order})"]
    if to.order == "random":
        return [f"Move(what: {what}, to: Library, random: true)"]
    there = cards.zone == "Library"
    if cards.many and to.order != "chosen":
        # First to last, and so the last one ends up on top, or as `Arrange` has it, the first.
        slot, n = t.new_slot(), f"Count({what})"
        place_ = f"In({cards.zone})" if cards.zone else zone_of(t, what)
        by = "" if who == "You" else f"who: {who}, "
        if not to.order and place_ == "In(Battlefield)":
            # They may belong to several players, and each arranges their own. [CR 401.4]
            theirs, own = t.new_slot(), 'OwnedBy(Slot("each"))'
            n = f"Count(Those({what}, [{own}]))"
            return [
                f'ForEach(what: Owner({what}), slot: "each", do: [Choose(who: Slot("each"), '
                f"from: [{place_}, Among({what}), {own}], min: {n}, max: {n}, ordered: true, "
                f'slot: "{theirs}"), Note(what: Each([Slot("{slot}"), Slot("{theirs}")]), slot: "{slot}")])',
                f'Move(what: Slot("{slot}"), to: Library)',
            ]
        return [
            f"Choose({by}from: [{place_}, Among({what})], min: {n}, max: {n}, ordered: true, "
            f'slot: "{slot}")',
            f'Arrange(Slot("{slot}"))' if there else f'Move(what: Slot("{slot}"), to: Library)',
        ]
    return [f"Arrange({what})" if there else f"Move(what: {what}, to: Library)"]


def zone_of(t: Text, ref: str) -> str:
    """Where a target or a set is, as a filter. On the battlefield nothing says so."""
    m = re.fullmatch(r"Target\((\d+)\)", ref)
    said = t.targets[int(m[1])] if m else ref
    zones = set(re.findall(r"In\(\w+\)", said))
    if len(zones) > 1 or not (m or ref.startswith("All(")):
        raise Refused(f"where {ref} is")
    return zones.pop() if zones else "In(Battlefield)"


# ---- What a card is like ----

STAT = r"(mana value|power|toughness)"


def compared(t: Text, stat: str, how: str) -> str:
    """ "3 or less", "less than or equal to the number of lands you control"."""
    name = {"mana value": "ManaValue", "power": "Power", "toughness": "Toughness"}[stat]
    if m := re.fullmatch(r"(X|\d+)(?: or (less|greater))?", how):
        cmp = {"less": "Le", "greater": "Ge", None: "Eq"}[m[2]]
        return f"{name}({cmp}, {t.amount(m[1])})"
    if m := re.fullmatch(
        r"(less than or equal to|less than|greater than or equal to|greater than|equal to) (.+)",
        how,
    ):
        cmp = {"less than or equal to": "Le", "less than": "Lt", "greater than": "Gt",
               "equal to": "Eq", "greater than or equal to": "Ge"}[m[1]]  # fmt: skip
        return f"{name}({cmp}, {t.value(m[2])})"
    raise Refused(f"{stat} {how!r}")


def named(t: Text, p: str) -> str:
    """The names in "Ajani, Valiant Protector" and "Dragonstorm Globe or Boulderborn Dragon"."""

    def one(n: str) -> str:
        n = t.cards.name if n == "~" else n
        if not re.fullmatch(r"[A-Z][\w'’!,./ -]*", n) or re.search(r"\bcards?\b|,$|\. ", n):
            raise Refused(f"name {n!r}")
        return f'Named("{n}")'

    if m := re.fullmatch(r"(.+) or an? (.+ card)", p):
        # "A card named Halvar, God of Battle or an Equipment card".
        return one_of([one(m[1]), all_of(kind_of(t, m[2]))])
    m = re.fullmatch(r"(.+) or ([A-Z~].*)", p)
    return one_of([one(m[1]), one(m[2])]) if m else one(p)


def kind_of(t: Text, p: str) -> list[str]:
    """What "green creature cards with mana value X or less" are like. Without an article."""
    # In "a land card or a card with {X} in its mana cost", only the second one is with that.
    parts = re.split(
        r"(?<= card)(?:,? or an? |,? or (?=(?:[A-Z]\S+|nonland permanent) card)|, an? (?=[^,]* card, ))|(?<= cards)(?:,? and/or )",
        p,
    )
    if len(parts) > 1:
        return [one_of([all_of(kind_of(t, x)) for x in parts])]
    out: list[str] = []
    while True:
        if m := re.fullmatch(
            rf"(.+? cards?|cards?) (?:that (?:each )?(?:has|have)|with) {STAT} ((?:X|\d+)(?: or (?:less|greater))?|(?:less|greater|equal)[^,]+?)",
            p,
        ):
            out.insert(0, compared(t, m[2], m[3]))
        elif m := re.fullmatch(r"(.*?cards?) named (.+)", p):
            out.insert(0, named(t, m[2]))
        elif m := re.fullmatch(r"(.*?cards?) with (?:that name|the chosen name)", p):
            out.insert(0, name_chosen(t, "chosen" in p))
        elif m := re.fullmatch(r"(.*?cards?) with the same name as (.+)", p):
            if its := re.fullmatch(r"an? (.*?card) in your graveyard", m[2]):
                names = f"All({listing(['In(Graveyard)', 'OwnedBy(You)', *kind_of(t, its[1])])})"
            elif its := re.fullmatch(r"an(?:other|) ([a-z]+ you control)", m[2]):
                other = ["Other"] if m[2].startswith("another") else []
                names = f"All({listing([*t.filters(its[1]), *other])})"
            else:
                names = named_like(t, m[2])
            out.insert(0, f"NameOf({names})")
        elif m := re.fullmatch(r"(.*?cards?) of that (?:type|color)", p):
            raise Refused(p)
        elif m := re.fullmatch(
            r"(.*?cards?) that shares? a (color|creature type|name) with (.+)", p
        ):
            like = {"color": "SharesColor", "creature type": "SharesCreatureType", "name": "NameOf"}
            out.insert(0, f"{like[m[2]]}({one_like(t, m[3])})")
        elif m := re.fullmatch(r"(.*?cards?) that shares? a card type with (.+)", p):
            out.insert(0, f"SharesCardType({one_like(t, m[2])})")
        elif m := re.fullmatch(r"(.*?cards?) with (?:a )?different names? (?:than|from) (.+)", p):
            out.insert(0, f"Not(NameOf({named_like(t, m[2])}))")
        elif m := re.fullmatch(
            r"(.*?cards?) that (?:doesn't|don't) have the same name as an? ([^.,]+)", p
        ):
            kind, there, _ = m[2].partition(" attached to enchanted player")
            others = [*t.filters(kind), *(["AttachedTo([Among(Host(This))])"] if there else [])]
            out.insert(0, f"OtherNameThan(All({listing(others)}))")
        elif m := re.fullmatch(
            r"(.*?cards?) with (lesser|greater) (mana value|power|toughness)", p
        ):
            name = {"mana value": "ManaValue", "power": "Power"}.get(m[3], "Toughness")
            cmp = "Lt" if m[2] == "lesser" else "Gt"
            out.insert(0, f"{name}({cmp}, {name}({just_gone(t)}))")
        elif m := re.fullmatch(
            r"(.*?cards?) with the same (mana value|power|toughness) as (that \w+)", p
        ):
            name = {"mana value": "ManaValue", "power": "Power"}.get(m[2], "Toughness")
            out.insert(0, f"{name}(Eq, {name}({named_like(t, m[3])}))")
        elif m := re.fullmatch(r"(.*?creature cards?) with the same total power and toughness", p):
            if not re.match(r"Moves\(.*to: Battlefield", t.when) or t.together or t.targets:
                raise Refused(p)
            out.insert(0, "PowerAndToughness(Eq, Sum([Power(Triggering), Toughness(Triggering)]))")
        elif m := re.fullmatch(r"(.*?cards?) (?:with|that each have) a basic land type", p):
            out.insert(0, BASIC_TYPES)
        elif m := re.fullmatch(r"(.*?cards?) with a mana ability", p):
            out.insert(0, "HasManaAbility")
        elif m := re.fullmatch(r"(.*?cards?) with (flashback|eternalize) or (disturb|embalm)", p):
            out.insert(0, f"OneOf([Has({m[2].title()}), Has({m[3].title()})])")
        elif m := re.fullmatch(r"(.*?cards?) with \{X\} in its mana cost", p):
            out.insert(0, "HasX")
        elif m := re.fullmatch(r"(.*?cards?) (?:that has an Adventure|that have an Adventure)", p):
            out.insert(0, "HasAdventure")
        elif m := re.fullmatch(r"(.*?cards?) other than a basic land card", p):
            out.insert(0, "Not(AllOf([Type(Land), Supertype(Basic)]))")
        elif m := re.fullmatch(r"(.*?cards?) of the chosen (creature type|type|color)", p):
            word = "color" if m[2] == "color" else "type"
            what = "color" if word == "color" else "creature type"
            # By this spell, or as this permanent entered.
            if f"{'C' if t.spell else 'enters, c'}hoose a {what}" not in t.cards.about:
                raise Refused(p)
            out.insert(0, f'Chosen("{word}")')
        elif m := re.fullmatch(r"(.*?cards?) with mana cost (\{\S+?\})(?: or (\{\S+\}))?", p):
            out.insert(
                0, f"CostIs({listing(f'{chr(34)}{c}{chr(34)}' for c in m.groups()[1:] if c)})"
            )
        elif m := re.fullmatch(r"(.*?cards?) other than (?:~|this card)", p):
            out.insert(0, "Other")
        elif m := re.fullmatch(r"(.*?cards?) that's exactly two colors", p):
            out[:0] = t.filters("card that's exactly two colors")
        elif m := re.fullmatch(r"(.*?cards?) you own", p):
            out.insert(0, "OwnedBy(You)")
        elif m := re.fullmatch(r"(.*?creature cards?) with no abilities", p):
            out.insert(0, "NoAbilities")
        else:
            break
        p = m[1]
    return [*plain_kind(t, p), *out]


def just_gone(t: Text) -> str:
    """The creature that others are compared with: what was sacrificed or exiled just before."""
    if ref := t.notes.get("compared with"):
        return ref
    if (one := seen(t).one) and one.was and one.how in ("exiled", "moved"):
        return one.was  # As it was on the battlefield: it may have been a copy. [CR 608.2h]
    try:
        return t.thing("the sacrificed creature")
    except Refused:
        s = seen(t)
        if s.one and not s.one.many and s.one.how in ("exiled", "moved"):
            return s.one.ref
        if len(t.targets) == 1 and not t.players[0] and not s.one and "max" not in t.targets[0]:
            return "Target(0)"
        if t.when.startswith("Casts(") and not (t.targets or t.unclear):
            return "Triggering"
        if t.when == "Attacks(what: [This])" and not (s.one or t.targets or t.unclear):
            return "This"
        raise


def one_like(t: Text, p: str) -> str:
    """What it shares something with: "that permanent", or any "legendary creature you control"."""
    if m := re.fullmatch(r"an? ([^.,]+ you control)", p):
        return f"All({listing(t.filters(m[1]))})"
    if p == "it" and t.when.startswith("Moves(what: [This], to: Battlefield") and not t.targets:
        # The card isn't the one that is like it: "a card that shares a creature type with it".
        return "This"
    return named_like(t, p)


def named_like(t: Text, p: str) -> str:
    """What has the name that others are to have. It has that name wherever it is by now."""
    if (cards := known(t, p)) and not cards.many:
        return cards.ref
    if re.fullmatch(r"that (?:spell|card|creature|land|artifact|enchantment|permanent)", p):
        objects = [i for i, player in enumerate(t.players) if not player]
        if not objects and p == "that spell" and t.when.startswith("Casts("):
            return "Triggering"
        if not objects:
            return t.thing(p)
        if len(objects) != 1 or "max" in t.targets[objects[0]]:
            raise Refused(f"which one is {p!r}")
        return f"Target({objects[0]})"
    return t.thing(p)


BASIC_TYPES = "OneOf([" + ", ".join(f'Subtype("{b}")' for b in BASIC_LANDS) + "])"


def name_chosen(t: Text, chosen: bool) -> str:
    """The name that was chosen: just now, or as this entered."""
    if "card name" not in t.cards.about:
        raise Refused("which name")
    return 'Chosen("name")'


def plain_kind(t: Text, p: str) -> list[str]:
    if p in ("card", "cards"):
        return []
    if m := re.fullmatch(r"basic ([A-Z]\w+)((?:, [A-Z]\w+)*),? or ([A-Z]\w+) (cards?)", p):
        names = [m[1], *re.findall(r"[A-Z]\w+", m[2]), m[3]]
        return ["Supertype(Basic)", one_of([t.subtype(n) for n in names])]
    if m := re.fullmatch(r"basic ([A-Z]\w+) cards?", p):
        return ["Supertype(Basic)", t.subtype(m[1])]
    p = re.sub(r",? and/or ", " or ", p)
    if m := re.fullmatch(r"(legendary) or ([a-z]+ cards?)", p):
        return [one_of(["Supertype(Legendary)", *t.filters(m[2], "card")])]
    if m := re.fullmatch(r"([A-Z]\w+) (permanent cards?)", p):
        return [t.subtype(m[1]), *t.filters(m[2], "card")]
    if re.fullmatch(r"land or double-faced cards?", p):
        return [one_of(["Type(Land)", "DoubleFaced"])]
    if m := re.fullmatch(r"monocolored (cards?|.+ cards?)", p):
        return ["Not(Multicolored)", "Not(Colorless)", *plain_kind(t, m[1])]
    return t.filters(p, "card")


# ---- Which cards ----

SOURCE = (
    r"(?: from)? among (?:them|those cards|(?:the )?(milled|revealed|exiled|discarded) cards|"
    r"(?:the )?cards (milled|revealed|exiled|discarded) this way|those \w+ cards|the cards)"
    r"| of (?:them|those cards|the (?:milled|revealed|exiled) cards)"
    r"| (milled|revealed|exiled|discarded) this way| from it"
)
ZONE = (
    r" (?:from|in) (?P<whose>your|their|that player's|target player's|target opponent's|a|its owner's) "
    r"(?P<zone>hand or graveyard|graveyard or hand|hand|graveyard)"
)
MANY = rf"(?:(up to )({NUM})|({NUM})|(any number of)|(all|each)|(another))"


#: What was put into graveyards by what was done just now. `name_fallen` notes it.
FALLEN = 'Those(Now(Slot("fallen")), [In(Graveyard)])'
FELL = r" (?:that (?:was|were) )?put into (a|your|their) graveyards? this way"


def fallen_from(t: Text, whose_: str) -> list[str]:
    if whose_ in ("a", "its owner's") or whose_.startswith("their owner"):
        return []
    return [f"OwnedBy({'You' if whose_ == 'your' else t.player('that player')})"]


def source_of(t: Text, p: str, who: str) -> tuple[str, list[str], Cards | None]:
    """Takes where they are chosen from off the end: the rest, filters, and the pile if there is one."""
    s = seen(t)
    if (m := re.search(r" of those [a-z]+ cards$", p)) and s.one and s.one.many and s.pile:
        # Those that the others were revealed for: the rest is all that isn't taken now.
        if s.taken != (s.one.ref,) or not s.one.zone:
            raise Refused(p)
        t.seen = replace(s, taken=())
        few = p[: m.start()]
        few += " of" if few == "any number" else ""
        return few, [f"In({s.one.zone})", f"Among({s.one.ref})"], s.pile
    if m := re.search(rf"{WITH_THIS}(?= with |$)", p):
        if m[0].endswith("it") and t.it not in (None, "This") or " other " in m[0]:
            raise Refused(p)
        own = ["OwnedBy(You)"] if "you own" in m[0] else []
        return p[: m.start()] + p[m.end() :], ["In(Exile)", f"Among({EXILED})", *own], None
    if m := re.search(rf"(?:{SOURCE})(?= with |$)", p):
        how = m[1] or m[2] or m[3]
        pile = s.pile
        if m[0].endswith(("them", "those cards")) and s.one and s.one.many and s.one != pile:
            pile = s.one
        if not pile or not same_doing(pile, how):
            raise Refused(f"from among which: {p!r}")
        if m[0] == " from it" and pile.zone != "Hand":
            raise Refused(p)
        zone = pile.zone
        if not zone:
            raise Refused(f"where they are: {p!r}")
        # A hand is looked at as a whole.
        base = [
            place_of(pile),
            *([f"OwnedBy({pile.of})"] if pile.ref.startswith("All(") else [f"Among({pile.ref})"]),
        ]
        found = s.one and s.taken == (s.one.ref,) and s.one.how == how == "revealed"
        if found and p.startswith("all "):
            # "Until you reveal two land cards. Put all land cards revealed this way": what was found.
            t.seen = replace(s, taken=())
        elif pile is s.pile:
            base += apart_from(s.taken)
        return p[: m.start()] + p[m.end() :], base, pile
    if m := re.search(FELL + r"(?= with |$)", p):
        base = ["In(Graveyard)", *fallen_from(t, m[1]), f"Among({FALLEN})", "Not(Token)"]
        return p[: m.start()] + p[m.end() :], base, None
    if m := re.search(ZONE + r"(?= with |$)", p):
        zone = m["zone"].title()
        if " " in m["zone"]:
            if m["whose"] == "a":
                raise Refused(p)
            zone = "Hand"
        rest = p[: m.start()] + p[m.end() :]
        if m["whose"] == "a":
            return rest, [f"In({zone})"], None
        where = "OneOf([In(Hand), In(Graveyard)])" if " " in m["zone"] else f"In({zone})"
        return rest, [where, f"OwnedBy({whose(t, m['whose'], who)})"], None
    raise Refused(f"which cards: {p!r}")


def pick(
    t: Text, p: str, who: str = "You", may: bool = False, ordered: bool = False
) -> tuple[list[str], Cards, bool]:
    """Which cards: what has to be done to know, the cards, and whether somebody chooses them now."""
    if re.search(r"\btarget\b(?! player's| opponent's)", p):
        return [], several_targets(t, p), False
    p = re.sub(r"^all of them (with (?:that|the chosen) name)$", r"all cards \1 from among them", p)
    p, whole = as_a_whole(t, p)
    if whole and (known(t, p) or re.match(r"(?:an?|one|all|each|the|another|up to one) ", p)):
        raise Refused(f"what they are together: {p!r}")
    if found := known(t, p):
        return [], found, False
    if m := re.fullmatch(
        r"(?:all )?(?:of )?(?:the )?cards (?:in|from) (your|their) (hand|graveyard)", p
    ):
        of, zone = whose(t, m[1], who), m[2].title()
        owned = [] if of == "Players" else [f"OwnedBy({of})"]
        return [], Cards(f"All({listing([f'In({zone})', *owned])})", True, zone, of), False
    s = seen(t)
    if (m := re.fullmatch(rf"({NUM}|up to {NUM})", p)) and (s.one or s.pile):
        p += " of them"
    if (
        re.fullmatch(
            r"(?:~|this card|it|them|that card|those cards|that creature|that permanent|the chosen \w+|the exiled cards?|all .+|each .+)",
            p,
        )
        and not re.search(rf"{SOURCE}|{WITH_THIS}", p)
        and (not re.search(ZONE, p) or p.startswith("this") or p.endswith(" this turn"))
    ):
        return [], cards_or_thing(t, p), False
    if m := YOURS.fullmatch(p):
        return on_battlefield(t, m, who, may, whole)
    rest, base, pile = source_of(t, p, who)
    random = " at random" in rest
    rest = rest.replace(" at random", "")
    # "A creature card and/or a land card": one after the other.
    two = re.split(r",? and/or (?=an? )|,? and (?=an? )", rest)
    if len(two) > 1:
        two = [x for part in two for x in re.split(r", (?=an? )", part)]
    if whole and len(two) > 1:
        raise Refused(p)
    if len(two) > 1 and all(re.match(r"an? ", x) for x in two):
        few = may or " and/or " in rest
        effects: list[str] = []
        refs: list[str] = []
        for x in two:
            f = kind_of(t, re.sub(r"^an? ", "", x))
            slot = t.new_slot()
            apart = [f"Not(Among({r}))" for r in refs]
            effects.append(
                chooses(
                    who, [*base, *f, *apart], "N(0)" if few else "N(1)", "N(1)", slot, random, False
                )
            )
            refs.append(f'Slot("{slot}")')
        cards = Cards(
            f"Each({listing(refs)})",
            True,
            pile.zone if pile else zone_in(base),
            whose_in(base, pile),
            "chosen",
        )
        take(t, pile, refs, cards)
        return effects, cards, True
    m = re.fullmatch(rf"{MANY}(?: (.+))?", rest)
    if not m:
        raise Refused(f"which cards: {p!r}")
    kind = m[7]
    if kind and kind.startswith("other "):
        raise Refused(p)
    f = kind_of(t, kind) if kind else []
    zone, of = pile.zone if pile else zone_in(base), whose_in(base, pile)
    slot = t.new_slot()
    if m[5]:
        if random:
            raise Refused(p)
        ref = f'Slot("{slot}")'
        cards = Cards(ref, True, zone, of, "chosen")
        # Nobody chooses here, but "the rest" has to be known.
        effects = [f'Note(what: All({listing([*base, *f])}), slot: "{slot}")']
        take(t, pile, [ref], cards)
        return effects, cards, False
    if m[6]:
        raise Refused(p)
    if m[4]:
        least, most, many = "N(0)", ANY_NUMBER, True
    else:
        most = t.amount(m[2] or m[3])
        many = most != "N(1)"
        if may and many and not m[1]:
            # "You may put two cards": both or neither, and not one of them. [CR 608.2d]
            raise Refused(f"all of them or none: {p!r}")
        least = "N(0)" if m[1] or may else most
    cards = Cards(f'Slot("{slot}")', many, zone, of, "chosen")
    take(t, pile, [cards.ref], cards)
    if ordered and not many:
        ordered = False
    return [chooses(who, [*base, *f], least, most, slot, random, ordered, whole)], cards, True


#: "Another creature you control", which nobody has targeted.
YOURS = re.compile(
    rf"(an?|{NUM}|up to {NUM}|any number of) (.+? (?:you control|they control|you own))|(another .+? (?:you control|they control))"
)


def on_battlefield(
    t: Text, m: re.Match[str], who: str, may: bool, whole: list[str]
) -> tuple[list[str], Cards, bool]:
    """Permanents that whoever does it controls."""
    kind = m[2] or m[3]
    theirs = kind.endswith("they control")
    kind = kind.replace("they control", "you control")
    most = re.fullmatch(
        r"(.+? you control) with the greatest (mana value|power|toughness) among (.+ you control)",
        kind,
    )
    if theirs == (who == "You") or re.search(
        r"\b(?:target|from|among|with total)\b", most[1] if most else kind
    ):
        raise Refused(m[0])
    f = t.filters(most[1] if most else kind)
    if most:
        stat = {"mana value": "ManaValue", "power": "Power", "toughness": "Toughness"}[most[2]]
        among = listing(t.filters(most[3])).replace("(You)", f"({who})")
        f.append(f"{stat}(Eq, Highest({stat}, All({among})))")
    if theirs:
        if "ControlledBy(You)" not in f:
            raise Refused(m[0])
        f = [f"ControlledBy({who})" if x == "ControlledBy(You)" else x for x in f]
    word = m[1] or "a"
    n = ANY_NUMBER if word.startswith("any") else t.amount(word.removeprefix("up to "))
    slot = t.new_slot()
    cards = Cards(f'Slot("{slot}")', n != "N(1)" or several(who), "Battlefield", who, "chosen")
    remember(t, pile=None, taken=(), one=cards)
    least = "N(0)" if may or word.startswith(("up to", "any")) else n
    return [chooses(who, f, least, n, slot, False, False, whole)], cards, True


def take(t: Text, pile: Cards | None, refs: list[str], cards: Cards) -> None:
    s = seen(t)
    if pile and pile == s.pile:
        remember(t, taken=(*s.taken, *refs), one=cards)
    elif pile:
        # Out of what was chosen before: that is what "the rest" is about now.
        remember(t, pile=pile, taken=tuple(refs), one=cards)
    else:
        remember(t, pile=None, taken=(), one=cards)


def zone_in(base: list[str]) -> str:
    m = re.match(r"In\((\w+)\)", base[0])
    return m[1] if m else ""


def whose_in(base: list[str], pile: Cards | None) -> str:
    if pile:
        return pile.of
    m = re.fullmatch(r"OwnedBy\((.+)\)", base[1]) if len(base) > 1 else None
    return m[1] if m else ""


def chooses(
    who: str,
    f: list[str],
    least: str,
    most: str,
    slot: str,
    random: bool,
    ordered: bool,
    together: Sequence[str] = (),
) -> str:
    n = "" if least == "N(1)" else f"min: {least}, "
    n += "" if most == "N(1)" else f"max: {most}, "
    how = ("random: true, " if random else "") + ("ordered: true, " if ordered else "")
    if together:
        if most == "N(1)":
            raise Refused("a single one, and what several are together")
        how += f"together: {listing(together)}, "
    if several(who):
        # Each of them chooses, and then it is done to all of the cards at once. [CR 101.4]
        one, chooser = f"one of {slot}", f'Slot("chooser of {slot}")'
        mine = rf"\b(OwnedBy|ControlledBy)\({re.escape(who)}\)"
        if ordered or any(who in re.sub(mine, "", x) for x in f):
            raise Refused("an order of cards of several players")
        from_ = [re.sub(mine, rf"\1({chooser})", x) for x in f]
        return (
            f'ForEach(what: {who}, slot: "chooser of {slot}", do: ['
            f'Choose(who: {chooser}, from: {listing(from_)}, {n}{how}slot: "{one}"), '
            f'Note(what: Each([Slot("{slot}"), Slot("{one}")]), slot: "{slot}")])'
        )
    by = "" if who == "You" else f"who: {who}, "
    return f'Choose({by}from: {listing(f)}, {n}{how}slot: "{slot}")'


def free_plays(ref: str, like: Sequence[str] = ()) -> list[str]:
    """What lets cards be played without paying. The mana cost is what isn't paid, and a land has
    none, so it needs a permission of its own. [CR 118.9]"""
    lands, spells = listing([*like, "Type(Land)"]), listing([*like, "Not(Type(Land))"])
    return [
        f"MayPlay(what: Those({ref}, {lands}))",
        f"MayPlay(what: Those({ref}, {spells}), paying: Some([]))",
    ]


def several(who: str) -> bool:
    """Whether these are several players, who have to be asked one after the other."""
    return who.startswith(("Players", "Opponents", "Each(", "Those(", "All("))


def several_targets(t: Text, p: str) -> Cards:
    """ "Up to one target creature card and up to one target land card from your graveyard"."""
    parts = re.split(r",? and (?=(?:up to \w+ |another )?target )", p)
    if len(parts) == 1:
        ref = t.target(p)
        if t.players[-1]:
            raise Refused(p)
        return Cards(ref, "max: " in t.targets[-1], of="")
    zone = re.search(r" (?:from|in) (?:your|a) graveyard$", p)
    refs: list[str] = []
    for x in parts:
        refs.append(t.target(x if not zone or x.endswith(zone[0]) else x + zone[0]))
        if t.players[-1]:
            raise Refused(p)
    return Cards(f"Each({listing(refs)})", True, of="")


# ---- Cards that are played out of a graveyard ----

#: What puts something into a slot, up to that slot.
INTO = re.compile(
    r"\b(Move|Mill|Discard|Note|Choose|Search|ExileUntil|ExileUntilLeaves)\((?:(?!\b(?:Move|Mill|Discard|Note|Choose|Search|ExileUntil|ExileUntilLeaves)\().)*?"
    r'\b(?:slot|all): "([^"]+)"',
    re.S,
)


def is_buried(what: str, before: str) -> str:
    """What says that these cards are in a graveyard, if what was done with them before does."""
    if "In(Exile)" in what or "Linked(" in what:
        return ""
    if "In(Graveyard)" in what:
        return what
    if what == "This":
        ability = before[max(before.rfind("Triggered("), before.rfind("Activated(")) :]
        there = "zone: Graveyard" in ability and "to: Exile" not in ability
        return "OwnedBy(You)" if there else ""
    slot = re.search(r'Slot\("([^"]+)"\)', what)
    done = [m for m in INTO.finditer(before) if slot and m[2] == slot[1]]
    if not done:
        return ""
    if done[-1][1] == "Mill":
        return "OwnedBy(You)" if "who: You" in done[-1][0] else "Mill"
    if done[-1][1] == "Note" and (target := re.search(r"\bwhat: Target\((\d+)\)", done[-1][0])):
        targets = before[before.rfind("targets: [") :].partition("effects: [")[0]
        said = targets.split("(what: ")[int(target[1]) + 1]
    else:
        said = done[-1][0] if done[-1][1] in ("Note", "Choose") else ""
    return said if "In(Graveyard)" in said else ""


def out_of_graveyards(parser: Parser, abilities: list[str]) -> list[str]:
    """`MayPlay` is about cards in exile. For those in your graveyard there is `MayPlayFrom`; other
    players' can't be played yet."""
    out = []
    for text in abilities:
        for m in [*re.finditer(r"\bMayPlay\(what: ", text)][::-1]:
            end = depth = 0
            for end in range(m.end(), len(text)):
                depth += (text[end] in "([") - (text[end] in ")]")
                if depth < 0 or depth == 0 and text[end] == ",":
                    break
            what = text[m.end() : end]
            if text[end:].startswith((", milled: true", ", from: ")):
                continue
            if not (said := is_buried(what, text[: m.start()])):
                continue
            by = re.search(r"\bRules\((who: )?(?:(?!\bRules\().)*$", text[: m.start()], re.S)
            how = re.match(r"(?:, paying: Some\(\[\]\)|, any_mana: true)*\)", text[end:])
            if "OwnedBy(You)" not in said or not by or by[1] or not how:
                raise Refused("the engine lets no other cards be played out of graveyards, yet")
            like = f"Among({what})"
            if those := re.fullmatch(r'Those\((Slot\("[^"]+"\)), \[(.+)\]\)', what):
                like = f"{those[2]}, Among({those[1]})"
            rule = f"MayPlayFrom(from: Graveyard, what: [{like}]{how[0]}"
            if said == "OwnedBy(You)" and what != "This":
                # What was milled is found in exile as well, if it went there instead. [CR 701.17c]
                rule += f", MayPlay(what: {what}{how[0]}"
            text = f"{text[: m.start()]}{rule}{text[end + how.end() :]}"
        out.append(text)
    return out


OF_FACE.append(out_of_graveyards)
