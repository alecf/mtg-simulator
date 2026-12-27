"""Putting, returning, exiling, and shuffling cards, and looking at or revealing them."""

from __future__ import annotations

import re
from dataclasses import replace

from ..parse import NUM, Refused, Text, listing, rule
from .library import (
    PLACE,
    POSS,
    WHO,
    Cards,
    Place,
    by_whom,
    first_rule,
    kind_of,
    known,
    perhaps_taken,
    pick,
    place,
    put,
    remember,
    rest_of,
    seen,
    several,
    whose,
)

SPLIT = re.compile(rf"(.+?) ({PLACE})(?=$|, | and )")


def parts_of(p: str) -> list[tuple[str, str]]:
    """ "One of them into your hand and the rest on the bottom of your library": what goes where."""
    out = []
    while p:
        m = SPLIT.match(p)
        if not m:
            raise Refused(f"what goes where: {p!r}")
        out.append((m[1], m[2]))
        p = re.sub(r"^(?:, and |, | and )", "", p[m.end() :])
    return out


def moved(t: Text, who: str, p: str, may: bool) -> list[str]:
    out: list[str] = []
    chosen = False
    # Whoever searched, if they did, is the one who could have.
    owner = t.notes.get(who, who)
    for i, (what, where) in enumerate(parts_of(p)):
        ordered = bool(re.search(r"\btop\b.* in any order$", where))
        found, cards, chooses = pick(t, what, who, may and i == 0, ordered)
        if may and not chooses:
            perhaps_taken(t, cards)
        own = (
            "graveyard" not in what
            or "your graveyard" in what
            and who == "You"
            or cards.of == owner
        )
        to = place(t, where, who, own and cards.of in ("", owner) or cards.of == owner)
        if ordered and chooses:
            to = Place("Library", order="chosen")
        out += found
        if (
            to.zone == "Library"
            and cards.zone == "Library"
            and not to.bottom
            and chooses
            and ordered
        ):
            # Among those that are in it already, the first chosen is to be on top.
            out.append(f"Arrange({cards.ref})")
        else:
            out += put(t, cards, to, who)
        if i == 0:
            chosen = chooses
        if to.zone == "Hand":
            t.seen = replace(seen(t), kept=True)
        s = seen(t)
        if s.one and (s.one.ref == cards.ref or not known_ref(s.one, s.pile, cards)):
            now = Cards(cards.ref, cards.many, to.zone, cards.of, cards.how)
            remember(t, one=now, chosen=may and chooses)
        elif s.one:
            remember(t, one=s.one)  # What was picked from them is still "that card".
        t.notes[f"put into {to.zone}"] = cards.ref
    # Cards that were put in an order are new objects, so that comes when nothing refers to them any more.
    out.sort(key=lambda e: e.startswith("Arrange("))
    if may and not chosen:
        if several(who):
            raise Refused("what several players may do")
        by = "" if who == "You" else f"who: {who}, "
        return [f"May({by}then: {listing(out)})"]
    return out


def known_ref(one: Cards, pile: Cards | None, cards: Cards) -> bool:
    """Whether these are only what is left of the pile, and not what was picked."""
    return cards.ref.startswith("Those(") and one.ref != cards.ref


@first_rule(r"you may put (.+)")
def may_put(t: Text, m: re.Match[str]) -> list[str]:
    if " counter" in m[1].split(" onto ")[0]:
        raise Refused(m[0])
    return moved(t, "You", m[1], True)


@rule(rf"(?:({WHO}) )?(may )?(?:puts?|returns?) (.+)")
def puts(t: Text, m: re.Match[str]) -> list[str]:
    return moved(t, by_whom(t, m[1], m[0]), m[3], bool(m[2]))


@rule(rf"(?:({WHO}) )?(may )?exiles? (.+?)( face down)?")
def exiles(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    found, cards, chooses = pick(t, m[3], who, bool(m[2]))
    down = ", face_down: ()" if m[4] else ""
    out = [*found, f"Move(what: {cards.ref}, to: Exile{down})"]
    if m[2] and not chooses:
        by = "" if who == "You" else f"who: {who}, "
        return [f"May({by}then: {listing(out)})"]
    s = seen(t)
    if chooses and s.pile and cards.ref in s.taken:
        # The rest of what they were chosen from is still to be spoken of.
        now = Cards(cards.ref, cards.many, "Exile", cards.of, "exiled")
        remember(t, one=now, chosen=bool(m[2]))
    elif chooses or cards.how:
        now = Cards(cards.ref, cards.many, "Exile", cards.of, "exiled")
        remember(t, pile=now, taken=(), one=now, chosen=bool(m[2]))
    return out


@first_rule(rf"exile (that card|it) and put the rest ({PLACE})")
def exile_one_of_those(t: Text, m: re.Match[str]) -> list[str]:
    """Of the cards that were revealed until there was one like that."""
    s, card = seen(t), known(t, "that card")
    if not card or card.many or not s.pile or card.ref not in s.taken or card == s.pile:
        raise Refused(m[0])
    slot = t.new_slot()
    rest = put(t, rest_of(t), place(t, m[2], "You"))
    now = Cards(f'Slot("{slot}")', False, "Exile", card.of, "exiled")
    remember(t, pile=now, one=now, taken=(), chosen=False)
    return [f'Move(what: {card.ref}, to: Exile, slot: "{slot}")', *rest]


# ---- Into a library ----


@rule(rf"(?:({WHO}) )?(may )?shuffles? (.+?) into {POSS} librar(?:y|ies)")
def shuffles_in(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    refs: list[str] = []
    # Everybody whose library something goes into shuffles it.
    owners: list[str] = []
    owner = who
    for x in re.split(
        r",? and (?=(?:your|their|all|~|this|it$|target|hand$|graveyard$))|, (?=(?:hand|graveyard)\b)",
        m[3],
    ):
        x = re.sub(r"^(?:all (?:the )?|the )cards (?:in|from) ", "", x)
        if z := re.fullmatch(rf"({POSS}|a) (hand|graveyard)", x):
            owner = whose(t, z[1], who)
            f = [f"In({z[2].title()})", *([] if owner == "Players" else [f"OwnedBy({owner})"])]
            refs.append(f"All({listing(f)})")
            owners.append(owner)
            continue
        if x == "the rest" or known(t, x):
            found, cards, _ = pick(t, x, who)
            if found:
                raise Refused(x)
            refs.append(cards.ref)
            owner = cards.of
            owners.append(owner)
            continue
        if re.fullmatch(r"(?:hand|graveyard)", x) and refs:
            refs.append(
                f"All([In({x.title()})"
                + ("" if owner == "Players" else f", OwnedBy({owner})")
                + "])"
            )
            continue
        before = len(t.targets)
        found, cards, _ = pick(t, x, who)
        if found:
            raise Refused(x)
        refs.append(cards.ref)
        # Whoever owns it shuffles, and nobody if nothing is there to be shuffled in.
        if (
            len(t.targets) > before
            or cards.ref in ("This", "Now(This)")
            or cards.ref.startswith("Target(")
        ):
            owner = f"Owner({cards.ref})" if "your graveyard" not in x else "You"
        elif cards.ref.startswith("All("):
            owner = f"Owner({cards.ref})"
        owners.append(owner)
    what = refs[0] if len(refs) == 1 else f"Each({listing(refs)})"
    owners = [*dict.fromkeys(owners)]
    owner = owners[0] if len(owners) == 1 else f"Each({listing(owners)})"
    shuffle = "Shuffle()" if owner == "You" else f"Shuffle(who: {owner})"
    out = [f"Move(what: {what}, to: Library)", shuffle]
    if len(refs) == 1 and what.startswith("All([In(") and owner == "You" and not m[2]:
        # "Draw that many cards": as many as were shuffled in.
        t.notes["shuffled in"] = what
    t.subject = who
    if m[2]:
        by = "" if who == "You" else f"who: {who}, "
        return [f"May({by}then: {listing(out)})"]
    return out


@rule(rf"(?:({WHO}) )?(?:shuffles?)(?: ({POSS}|that) librar(?:y|ies))?")
def shuffles(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    if m[2] == "that":
        s = seen(t)
        if not s.pile:
            raise Refused(m[0])
        who = s.pile.of
    elif m[2]:
        who = whose(t, m[2], who)
    if m[0] == "shuffles" and who == "You":
        raise Refused("who shuffles")
    one = seen(t).one
    cast = one and t.notes.get("cast", "").startswith(f"{one.ref}|")
    if (
        one
        and one.how == "found"
        and one.zone == "Library"
        and one.of == who
        and not one.many
        and not cast
    ):
        # What was found is still to be put somewhere, and couldn't be found again. [CR 701.24b]
        return [f"Shuffle({'' if who == 'You' else f'who: {who}, '}except: {one.ref})"]
    return ["Shuffle()" if who == "You" else f"Shuffle(who: {who})"]


@rule(
    rf"(?:({WHO}) )?shuffles?(?: {POSS} library)?(?: and|, then) puts? (that card|it|those cards|them|the card) on top"
    rf"(?: of (?:it|{POSS} library))?( in any order)?"
)
def shuffle_under(t: Text, m: re.Match[str]) -> list[str]:
    """The card is set aside while the rest is shuffled."""
    who = by_whom(t, m[1], m[0])
    cards = known(t, m[2])
    if not cards or cards.zone != "Library" or cards.many != bool(m[3]):
        raise Refused(m[0])
    by = "" if cards.of == "You" else f"who: {cards.of}, "
    out = [f"Shuffle({by}except: {cards.ref})"]
    return [*out, *put(t, cards, Place("Library", order="any"), who)] if cards.many else out


# ---- Seeing cards ----


def tops(t: Text, m: re.Match[str], n: str | None, of: str) -> str:
    whom = "" if of == "You" else f"of: {of}"
    many = f"count: {n}" if n and n != "N(1)" else ""
    return f"Top({', '.join(x for x in (whom, many) if x)})"


def number_of(t: Text, word: str | None) -> str:
    if word and (m := re.fullmatch(rf"({NUM}) plus (\w+)", word)):
        return f"Sum([{t.amount(m[1])}, {t.amount(m[2])}])"
    return t.amount(word) if word else "N(1)"


TOP = (
    rf"(?:the top (?:({NUM}(?: plus one)?) )?cards? of ({POSS}) librar(?:y|ies)|"
    rf"(that many|X|{NUM}|a number of) cards from the top of ({POSS}) library(?: equal to ([^.]+))?|"
    rf"cards equal to ([^.]+?) from the top of ({POSS}) library)"
)


def top_cards(t: Text, m: re.Match[str], at: int, who: str) -> tuple[str, bool, str]:
    """Reads `TOP`: the cards, whether they are several, and whose library it is."""
    word, their, word2, their2, equal, equal2, their3 = (m[at + i] for i in range(7))
    of = whose(t, their or their2 or their3, who)
    if equal2 or equal:
        if (word2 == "a number of") != bool(equal) or (equal2 and equal):
            raise Refused(m[0])
        n = t.value(equal2 or equal)
        if equal2 and not t.has_x:
            t.notes["X of"] = n
    elif word2 == "a number of":
        raise Refused(m[0])
    else:
        n = number_of(t, word or word2)
    several = n != "N(1)" or of in ("Players", "Opponents")
    return tops(t, m, n, of), several, of


@rule(rf"(?:({WHO}) )?(may )?(looks? at|reveals?) {TOP}")
def look_at_top(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    top, several, of = top_cards(t, m, 4, who)
    if of in ("Players", "Opponents") and "look" in m[3]:
        raise Refused(m[0])
    slot = t.new_slot()
    shown = "look" not in m[3]
    cards = Cards(f'Slot("{slot}")', several, "Library", of, "revealed" if shown else "seen")
    remember(t, pile=cards, taken=(), one=cards, chosen=False)
    to = "" if shown else f", to: {who}"
    out = [f'Note(what: {top}, slot: "{slot}")', f'Reveal(what: Slot("{slot}"){to})']
    if m[2]:
        by = "" if who == "You" else f"who: {who}, "
        remember(t, chosen=True)
        return [f"May({by}then: {listing(out)})"]
    return out


@rule(
    rf"(?:({WHO}) )?(may )?reveals? cards from the top of ({POSS}) library until (?:(?:you|they|that player) reveals? (an?|that many|{NUM}) (.+)|"
    rf"({NUM}) (.+) are revealed)"
)
def reveal_until(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    of = whose(t, m[3], who)
    n = t.amount(m[4] or m[6])
    f = kind_of(t, m[5] or m[7])
    if not f:
        raise Refused(m[0])
    all_, slot = t.new_slot(), t.new_slot()
    whom = "" if of == "You" else f"of: {of}, "
    many = "" if n == "N(1)" else f", count: {n}"
    pile = Cards(f'Slot("{all_}")', True, "Library", of, "revealed")
    one = Cards(f'Slot("{slot}")', bool(many), "Library", of, "revealed")
    remember(t, pile=pile, taken=(one.ref,), one=one, chosen=False)
    t.notes["revealed until"] = m[5] or m[7]
    if of.startswith(("Controller(", "Owner(")) and True not in t.players:
        t.that_player = of
    out = [
        f'Note(what: TopUntil({whom}what: {listing(f)}{many}), slot: "{all_}")',
        f'Reveal(what: Slot("{all_}"))',
        f'Note(what: Those(Slot("{all_}"), {listing(f)}), slot: "{slot}")',
    ]
    if m[2]:
        by = "" if who == "You" else f"who: {who}, "
        remember(t, chosen=True, did=pile.ref)
        return [f"May({by}then: {listing(out)})"]
    return out


def each_exiles_until(t: Text, who: str, f: list[str]) -> list[str]:
    """Each player from their own library. What was found is a group, and so is all that was exiled."""
    if who not in ("Players", "Opponents"):
        raise Refused(f"who exiles: {who}")
    all_, found = t.new_slot(), t.new_slot()
    one, mine, last = t.new_slot(), t.new_slot(), t.new_slot()
    pile = Cards(f'Slot("{all_}")', True, "Exile", who, "exiled")
    cards = Cards(f'Slot("{found}")', True, "Exile", who, "exiled")
    remember(t, pile=pile, taken=(cards.ref,), one=cards, chosen=False)
    return [
        f'ForEach(what: {who}, slot: "{one}", do: ['
        f'ExileUntil(who: Slot("{one}"), until: {listing(f)}, slot: "{last}", all: "{mine}"), '
        f'Note(what: Each([Slot("{found}"), Slot("{last}")]), slot: "{found}"), '
        f'Note(what: Each([Slot("{all_}"), Slot("{mine}")]), slot: "{all_}")])'
    ]


@rule(
    rf"(?:({WHO}) )?exiles? cards from the top of ({POSS}) library until (?:you|they|that player) exiles? an? (.+)"
)
def exile_until_found(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    of = whose(t, m[2], who)
    if of != who:
        raise Refused(m[0])
    f = kind_of(t, m[3])
    if not f:
        raise Refused(m[0])
    if several(who):
        return each_exiles_until(t, who, f)
    all_, slot = t.new_slot(), t.new_slot()
    pile = Cards(f'Slot("{all_}")', True, "Exile", of, "exiled")
    one = Cards(f'Slot("{slot}")', False, "Exile", of, "exiled")
    remember(t, pile=pile, taken=(one.ref,), one=one, chosen=False)
    by = "" if who == "You" else f"who: {who}, "
    return [f'ExileUntil({by}until: {listing(f)}, slot: "{slot}", all: "{all_}")']


@rule(rf"(?:({WHO}) )?(may )?exiles? {TOP}( face down)?")
def exile_top(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    top, several, of = top_cards(t, m, 3, who)
    slot = t.new_slot()
    cards = Cards(f'Slot("{slot}")', several, "Exile", of, "exiled")
    remember(t, pile=cards, taken=(), one=cards, chosen=bool(m[2]))
    down = ", face_down: ()" if m[10] else ""
    out = f'Move(what: {top}, to: Exile{down}, slot: "{slot}")'
    if m[2]:
        by = "" if who == "You" else f"who: {who}, "
        return [f"May({by}then: [{out}])"]
    return [out]


@rule(rf"(?:({WHO}) )?(?:puts?) {TOP} into {POSS} (hand|graveyard)s?")
def top_into(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    top, several, of = top_cards(t, m, 2, who)
    slot = t.new_slot()
    cards = Cards(f'Slot("{slot}")', several, m[9].title(), of, "moved")
    remember(t, pile=cards, taken=(), one=cards, chosen=False)
    return [f'Move(what: {top}, to: {m[9].title()}, slot: "{slot}")']


@rule(rf"(?:({WHO}) )?(may )?reveals? (.+)")
def reveals(t: Text, m: re.Match[str]) -> list[str]:
    """ "Reveal it", "you may reveal a creature card from among them"."""
    who = by_whom(t, m[1], m[0])
    if re.search(rf"\b(?:until|library)$|\buntil\b|^{POSS} hands?$", m[3]):
        raise Refused(m[0])
    found, cards, chooses = pick(t, m[3], who, bool(m[2]))
    if not cards.zone and not cards.how:
        raise Refused(m[0])
    out = [*found, f"Reveal(what: {cards.ref})"]
    if m[2] and not chooses:
        by = "" if who == "You" else f"who: {who}, "
        remember(t, one=cards, chosen=True)
        return [f"May({by}then: {listing(out)})"]
    s = seen(t)
    if chooses and not s.pile:
        shown = Cards(cards.ref, cards.many, cards.zone, cards.of, "revealed")
        remember(t, pile=shown, taken=(), one=shown, chosen=bool(m[2]))
    else:
        remember(t, one=cards, chosen=bool(m[2]))
    return out


@rule(rf"(?:({WHO}) )?(may )?(looks? at|reveals?) ({POSS}) hands?")
def look_at_hand(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    of = whose(t, m[4], who)
    hand = "All([In(Hand)])" if of == "Players" else f"All([In(Hand), OwnedBy({of})])"
    shown = "look" not in m[3]
    cards = Cards(hand, True, "Hand", of, "revealed" if shown else "seen")
    remember(t, pile=cards, taken=(), one=None, chosen=bool(m[2]))
    out = f"Reveal(what: {hand}{'' if shown else f', to: {who}'})"
    if m[2]:
        by = "" if who == "You" else f"who: {who}, "
        return [f"May({by}then: [{out}])"]
    return [out]


@rule(rf"(?:({WHO}) )?(may )?chooses? (.+)")
def chooses_card(t: Text, m: re.Match[str]) -> list[str]:
    """ "You choose a nonland card from it"."""
    who = by_whom(t, m[1], m[0])
    s = seen(t)
    if not s.pile and not re.search(r"\b(?:hand|graveyard)\b", m[3]):
        raise Refused(m[0])
    if "target" in m[3]:
        raise Refused(m[0])
    found, _, chooses = pick(t, m[3], who, bool(m[2]))
    if not chooses:
        raise Refused(m[0])
    remember(t, chosen=bool(m[2]))
    return found


@rule(rf"the owner of (target [^.]+?) (shuffles it into their library|puts it {PLACE})")
def its_owner_does(t: Text, m: re.Match[str]) -> list[str]:
    cards = Cards(t.target(m[1]))
    owner = f"Owner({cards.ref})"
    t.subject = owner
    if m[2].startswith("shuffles"):
        return [f"Move(what: {cards.ref}, to: Library)", f"Shuffle(who: {owner})"]
    return put(t, cards, place(t, m[2].removeprefix("puts it "), owner), owner)
