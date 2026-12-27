"""Cards that move between zones: what the rules about libraries, hands, graveyards, and exile share.

- `Cards` and `Seen`: which cards the text has brought up, so that "it", "them", "the rest", and "one of
  those cards" mean something in the sentences after that.
- `pick`: "up to two creature cards from among them", "a card at random from their hand": which cards.
- `Place`: "on the bottom of its owner's library in a random order": where cards go. Everything that is
  put into a library is read by this.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, replace

from ..parse import (
    AFTER,
    COUNTERS,
    EFFECTS,
    MILLED_TO,
    NAMED_LATER,
    NUM,
    TOGETHER,
    Refused,
    Rule,
    Text,
    all_of,
    listing,
    more,
    one_of,
    refers,
)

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
    #: Set by the rule that has just been applied.
    new: bool = False
    n: int = 0


def seen(t: Text) -> Seen:
    return t.seen or Seen()


def remember(t: Text, **what: object) -> None:
    t.seen = replace(seen(t), **{"new": True, "did": "", **what})  # type: ignore[arg-type]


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
    s = seen(t)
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
        cards = Cards(ref, many, zone, who[1] if who else "You", how, was)
        t.seen = Seen(cards, (), cards, fresh=True, chosen=found[-1] != last, n=s.n + 1)
        return
    if t.seen:
        mine = {s.one.ref if s.one else "", s.pile.ref if s.pile else ""}
        if last.startswith("Create(") or refers(str(found)) - mine:
            t.seen = replace(s, fresh=False)


def name_later(found: list[str], more_: list[str]) -> list[str]:
    """Slots for what later effects refer to, and "reveal it" as a part of the search."""
    text = str(more_)
    for name in dict.fromkeys(re.findall(r'Slot\("(then \d+)"\)', text)):
        if f'"{name}"' in str(found) or f'slot: "{name}"' in text or not found:
            continue
        inner, end = innermost(found[-1])
        if inner.startswith(("Move(", "Mill(", "Discard(", "Draw(")) and "slot: " not in inner:
            whole = found[-1][: len(found[-1]) - len(end)]
            found = [*found[:-1], f'{whole[:-1]}, slot: "{name}"){end}']
    m = re.fullmatch(r'Search\(.*slot: "([^"]+)"\)', found[-1]) if found else None
    if m and more_ and more_[0] == f'Reveal(what: Slot("{m[1]}"))' and "reveal: " not in found[-1]:
        end = f'slot: "{m[1]}")'
        found = [*found[:-1], found[-1].removesuffix(end) + "reveal: true, " + end]
        del more_[0]
    return found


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
    """No card may speak of something that wasn't noted before."""
    for text in abilities:
        # A group that each player's choice is added to begins as nothing.
        text = re.sub(r'Each\(\[Slot\("[^"]+"\), Slot\("theirs"\)\]\)', "", text)
        for m in re.finditer(r'Slot\("((?:it|then|top|gone)(?: \d+)?)"\)', text):
            before = text[: m.start()]
            # In what a static ability does to several things, it is each of them.
            within = before[before.rfind("Static(what: ") :] if "Static(what: " in before else ""
            if text.startswith("AttackCost("):
                continue  # Each creature that attacks.
            if m[1] == "it" and "NextSpell(" in before:
                continue  # The spell, once it is cast.
            if m[1] == "it" and within and not re.search(r"\b(?:body|effects): ", within):
                continue
            # `slot: "it"`, `dealt: "it"`; and `each: ..` goes through them as "it".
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
            noted = any(f'{x}"{m[1]}"' in before for x in (": ", "dealt: Some(", "ThisWay("))
            if not noted and not each:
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
    r"the rest(?: of (?:them|those cards|the cards|the revealed cards|the milled cards))?|the others?|"
    r"the other cards?|the remaining cards?|"
    r"(?:all |any |the )?other cards (?:revealed|exiled|milled) this way|"
    r"(?:all |any )?(?:cards|the cards|revealed cards) (?:revealed this way )?(?:that weren't|not) (?:put|cast) "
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
    if not m or seen(t).pile or any(re.search(r"\b[Ee]xiles?\b.*\bexiled card", x) for x in here):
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
        if not one or one.many or not same_doing(one, how):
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


def by_whom(t: Text, word: str | None) -> str:
    """Who does it. Without a word it is whoever did the thing before, or you."""
    if word is None:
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

NTH = {"second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7}
IN_ORDER = r"(?: in (?:any|a random) order)?"
ON_IT = rf" with (?:an additional |an? |{NUM} (?:additional )?)(?:{COUNTERS}) counters? on (?:it|them|each of them)"
ENTERS = (
    rf"(?:,? (?:tapped|attacking|transformed|face down|under {POSS} control|"
    rf"attached to (?:~|it|that creature|enchanted creature|(?:up to one )?(?:another )?target creature(?: you control)?|"
    rf"an? [a-z ]+ you control)|"
    rf"and(?= attacking| under| attached))|{ON_IT})*"
)
PLACE = (
    rf"(?:(?:in)?to {POSS} (?:hand|graveyard)s?|onto the battlefield{ENTERS}|to the battlefield{ENTERS}|"
    rf"(?:back )?(?:on|to)(?: the)? (?:top|bottom)(?: of (?:{POSS}|that) librar(?:y|ies))?{IN_ORDER}|"
    rf"on (?:your|their|its owner's) choice of the top or(?: the)? bottom of (?:{POSS}|that) library|"
    rf"(?:back )?into {POSS} library (?:just )?(?:\w+ from the top|beneath the top card(?: of that library)?)|"
    rf"back{IN_ORDER}|into exile)"
)


@dataclass(frozen=True)
class Place:
    zone: str
    #: Of a library: at the bottom, so many from the top, or whichever somebody wants.
    bottom: bool = False
    nth: int = 0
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
    if m := re.search(r"library (?:just )?(?:(\w+) from the top|beneath the top card)", p):
        if m[1] and m[1] not in NTH:
            raise Refused(p)
        return Place("Library", nth=NTH[m[1]] if m[1] else 2)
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
            rf" with (an additional |an? |{NUM} (?:additional )?)({COUNTERS}) counters? on (?:it|them|each of them)",
            p,
        ):
            n = t.amount(m[1].replace("additional", "").strip())
            out += f', counters: [("{m[2]}", {n})]'
        elif m := re.match(r",? attached to (.+?)(?=$| tapped| under| with)", p):
            out += f", attached: Some({t.thing(m[1])})"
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
        top = put(t, cards, Place("Library"), who)
        return [
            f"May({chooser}then: {listing(top)}, or_else: [Move(what: {what}, to: Library, bottom: true)])"
        ]
    if to.nth:
        if cards.many:
            raise Refused("which one first")
        return [f"Move(what: {what}, to: Library, nth: {to.nth})"]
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
    parts = re.split(r"(?<= card)(?:,? or an? | or (?=[A-Z]\S+ card))|(?<= cards)(?:,? and/or )", p)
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
            out.insert(0, f"NameOf({t.thing(m[2])})")
        elif m := re.fullmatch(
            r"(.*?cards?) (?:of the chosen (?:type|color)|of that (?:type|color))", p
        ):
            raise Refused(p)
        elif m := re.fullmatch(
            r"(.*?cards?) that shares? a (color|creature type|name) with (.+)", p
        ):
            like = {"color": "SharesColor", "creature type": "SharesCreatureType", "name": "NameOf"}
            out.insert(0, f"{like[m[2]]}({t.thing(m[3])})")
        elif m := re.fullmatch(r"(.*?cards?) with a basic land type", p):
            out.insert(0, BASIC_TYPES)
        elif m := re.fullmatch(r"(.*?cards?) with \{X\} in its mana cost", p):
            out.insert(0, "HasX")
        elif m := re.fullmatch(r"(.*?cards?) (?:that has an Adventure|that have an Adventure)", p):
            out.insert(0, "HasAdventure")
        elif m := re.fullmatch(r"(.*?cards?) with mana cost (\{\S+\}) or (\{\S+\})", p):
            out.insert(0, f'CostIs(["{m[2]}", "{m[3]}"])')
        elif m := re.fullmatch(r"(.*?cards?) that's exactly two colors", p):
            out[:0] = t.filters("card that's exactly two colors")
        elif m := re.fullmatch(r"(.*?cards?) you own", p):
            out.insert(0, "OwnedBy(You)")
        else:
            break
        p = m[1]
    return [*plain_kind(t, p), *out]


BASIC = ("Plains", "Island", "Swamp", "Mountain", "Forest")
BASIC_TYPES = "OneOf([" + ", ".join(f'Subtype("{b}")' for b in BASIC) + "])"


def name_chosen(t: Text, chosen: bool) -> str:
    raise Refused("which name")


def plain_kind(t: Text, p: str) -> list[str]:
    if p in ("card", "cards"):
        return []
    if m := re.fullmatch(r"basic ([A-Z]\w+)((?:, [A-Z]\w+)*),? or ([A-Z]\w+) (cards?)", p):
        names = [m[1], *re.findall(r"[A-Z]\w+", m[2]), m[3]]
        return ["Supertype(Basic)", one_of([t.subtype(n) for n in names])]
    if m := re.fullmatch(r"basic ([A-Z]\w+) cards?", p):
        return ["Supertype(Basic)", t.subtype(m[1])]
    p = re.sub(r",? and/or ", " or ", p)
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
    r"(?P<zone>hand|graveyard)"
)
MANY = rf"(?:(up to )({NUM})|({NUM})|(any number of)|(all|each)|(another))"


def source_of(t: Text, p: str, who: str) -> tuple[str, list[str], Cards | None]:
    """Takes where they are chosen from off the end: the rest, filters, and the pile if there is one."""
    s = seen(t)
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
        base += apart_from(s.taken) if pile is s.pile else []
        return p[: m.start()] + p[m.end() :], base, pile
    if m := re.search(ZONE + r"(?= with |$)", p):
        zone = m["zone"].title()
        rest = p[: m.start()] + p[m.end() :]
        if m["whose"] == "a":
            return rest, [f"In({zone})"], None
        return rest, [f"In({zone})", f"OwnedBy({whose(t, m['whose'], who)})"], None
    raise Refused(f"which cards: {p!r}")


def pick(
    t: Text, p: str, who: str = "You", may: bool = False, ordered: bool = False
) -> tuple[list[str], Cards, bool]:
    """Which cards: what has to be done to know, the cards, and whether somebody chooses them now."""
    if re.search(r"\btarget\b(?! player's| opponent's)", p):
        return [], several_targets(t, p), False
    if found := known(t, p):
        return [], found, False
    s = seen(t)
    if (m := re.fullmatch(r"(.+) of those (.+ cards)", p)) and t.notes.get("revealed until") == m[
        2
    ]:
        # "The rest of the revealed cards" is about all that were turned over.
        p = f"{m[1]} {m[2]} from among the revealed cards"
    if (m := re.fullmatch(rf"({NUM}|up to {NUM})", p)) and (s.one or s.pile):
        p += " of them"
    if (
        re.fullmatch(
            r"(?:~|this card|it|them|that card|those cards|that creature|the chosen \w+|all .+|each .+)",
            p,
        )
        and not re.search(rf"{SOURCE}|{WITH_THIS}", p)
        and (not re.search(ZONE, p) or p.startswith("this"))
    ):
        return [], cards_or_thing(t, p), False
    rest, base, pile = source_of(t, p, who)
    random = " at random" in rest
    rest = rest.replace(" at random", "")
    # "A creature card and/or a land card": one after the other.
    two = re.split(r" and/or (?=an? )| and (?=an? )", rest)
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
    return [chooses(who, [*base, *f], least, most, slot, random, ordered)], cards, True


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
    who: str, f: list[str], least: str, most: str, slot: str, random: bool, ordered: bool
) -> str:
    n = "" if least == "N(1)" else f"min: {least}, "
    n += "" if most == "N(1)" else f"max: {most}, "
    how = ("random: true, " if random else "") + ("ordered: true, " if ordered else "")
    if who in SEVERAL or who.startswith("All("):
        # `Choose` asks one player. Each has their own cards, and all that is chosen is one group.
        # [CR 101.4]
        if f"OwnedBy({who})" not in f or ordered:
            raise Refused("which of them each player chooses")
        f = [x.replace(f"OwnedBy({who})", 'OwnedBy(Slot("each"))') for x in f]
        return (
            f'ForEach(what: {who}, slot: "each", do: [Choose(who: Slot("each"), from: {listing(f)}, '
            f'{n}{how}slot: "theirs"), '
            f'Note(what: Each([Slot("{slot}"), Slot("theirs")]), slot: "{slot}")])'
        )
    by = "" if who == "You" else f"who: {who}, "
    return f'Choose({by}from: {listing(f)}, {n}{how}slot: "{slot}")'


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
