"""Votes, clashes, piles, villainous choices, and what every player may add to."""

import re

from mtg_cards.parse import Refused, Text, more, rule
from mtg_cards.ron import Node, read, write
from mtg_cards.several import THEY, offered, still_can

from .choices_players import PAYS_IN, from_you

# ---- Votes ----


@rule(
    r"(?:starting with you, )?each player votes for ((?:[A-Za-z ]+, )*[A-Za-z ]+,? or [A-Za-z ]+)"
)
def vote(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.38]"""
    names = [w.strip() for w in re.split(r",? or |, ", m[1])]
    if any(re.match(r"an? |the ", n) for n in names) or "votes" in t.notes:
        raise Refused(m[0])
    t.notes["votes"] = str(len(names))
    t.notes |= {f"vote {n}": "yes" for n in names}
    listed = ", ".join(f'"{n}"' for n in names)
    return [f"Vote(Words([{listed}]))"]


@rule(r"(?:starting with you, )?each player votes for an? ([^.]+)")
def vote_for(t: Text, m: re.Match[str]) -> list[str]:
    card = "card" in m[1]
    if " or " in m[1] and not card or "votes" in t.notes:
        raise Refused(m[0])
    t.notes["most"] = "yes"
    what = ", ".join(t.filters(m[1], "card" if card else None))
    return [f'Vote(Objects(what: [{what}], slot: "most"))']


@more("thing", r"each (?:permanent|card|creature) with the most votes or tied for most votes")
def with_most(t: Text, m: re.Match[str]) -> str:
    if "most" not in t.notes:
        raise Refused(m[0])
    return 'Slot("most")'


@more("condition", r"([A-Za-z ]+?) gets more votes( or the vote is tied)?")
def more_votes(t: Text, m: re.Match[str]) -> str:
    names = [k.removeprefix("vote ") for k in t.notes if k.startswith("vote ")]
    if len(names) != 2 or m[1] not in names:
        raise Refused(m[0])
    other = next(n for n in names if n != m[1])
    return f'Compare(Stored("{m[1]}"), {"Ge" if m[2] else "Gt"}, Stored("{other}"))'


@more("each", r"([A-Za-z ]+?) vote")
@more("value", r"(?:the number of )?([A-Za-z ]+?) votes")
def votes(t: Text, m: re.Match[str]) -> str:
    if f"vote {m[1]}" not in t.notes:
        raise Refused(m[0])
    return f'Stored("{m[1]}")'


@more("value", r"twice (the number of .+)")
def twice(t: Text, m: re.Match[str]) -> str:
    return f"Times(2, {t.value(m[1])})"


# ---- Clashes ----


@rule(r"clash with an opponent")
def clash(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.30]"""
    if "clash" in t.notes:
        raise Refused("another clash")
    t.notes["clash"] = "yes"
    if not any(t.players):
        t.that_player = 'Slot("opponent")'
    return [
        'Choose(from: [Opponent], slot: "opponent")',
        'Act(act: Clash, who: Each([You, Slot("opponent")]), slot: "won")',
    ]


@more("condition", r"you win")
def clash_won(t: Text, m: re.Match[str]) -> str:
    if "clash" not in t.notes:
        raise Refused("win what")
    return 'Is(You, [Among(Slot("won"))])'


@more("event", r"you clash( and win)?")
def clashes(t: Text, m: re.Match[str]) -> str:
    if m[1]:
        # The amount is 1 for whoever won.
        t.provided.append("Compare(TriggeringAmount, Eq, N(1))")
    return "Does(act: Clash, who: You)"


# ---- Piles ----


@rule(
    r"(reveal|look at) the top (.+?) cards of your library( and separate them|\. An opponent separates those cards)"
    r" into two piles\. (Put one pile|An opponent chooses one of (?:those|the) piles\. Put that pile)"
    r" into your hand and the other into your graveyard"
)
def two_piles(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 700.3]"""
    theirs, chosen = m[3].startswith("."), m[4].startswith("An")
    if theirs == chosen or (m[1] != "reveal"):
        raise Refused(m[0])
    n = "Sum([X, N(1)])" if m[2] == "X plus one" and t.x() else t.amount(m[2])
    who = "by: Opponents" if theirs else 'chooser: Slot("whose pile")'
    return [
        f'Note(what: Top(count: {n}), slot: "cards")',
        'Reveal(what: Slot("cards"))',
        # You say which opponent: before the piles, as in `piles` (choices_more.py).
        *([] if theirs else ['Choose(from: [Opponent], slot: "whose pile")']),
        f'Piles(what: Slot("cards"), {who}, slot: "one", other: "two")',
        'Move(what: Slot("one"), to: Hand)',
        'Move(what: Slot("two"), to: Graveyard)',
    ]


# ---- Villainous choices ----


@rule(
    r"(each opponent|target opponent|that player|defending player) faces a villainous choice — "
    r"(.+)"
)
def villainous(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.55]"""
    who = t.player(m[1])
    failed = Refused(m[0])
    for middle in re.finditer(r", or ", m[2]):
        try:
            options = []
            for said in (m[2][: middle.start()], m[2][middle.end() :]):
                own = Text(t.cards, that_player='Slot("they")')
                own.it = t.it
                said = re.sub(r"^[Tt]hat opponent\b", "that player", said)
                said = said[:1].lower() + said[1:]
                options.append(f"[{', '.join(own.effects(said + '.'))}]")
                if own.targets:
                    raise Refused("targets of a choice")
        except Refused as e:
            failed = e
            continue
        return [f'VillainousChoice(who: {who}, slot: "they", options: [{", ".join(options)}])']
    raise failed


# ---- What every player may add to ----


@rule(
    r"starting with you, each player may pay any amount of (mana|life)\. (.+?), where X is the "
    r"total amount of (?:mana|life) paid this way"
)
def joined(t: Text, m: re.Match[str]) -> list[str]:
    """ "Join forces"."""
    if t.has_x or m[1] != "mana":
        raise Refused(m[0])
    then = Text(t.cards, has_x=True, spell=t.spell)
    found = then.effects(m[2] + ".")
    if then.targets or not then.used_x:
        raise Refused(m[0])
    x = r'(?<![\w"{])X(?![\w"}])'
    return [
        *from_you(PAYS_IN),
        *(re.sub(x, 'Stored("paid")', s) for s in found),
    ]


@rule(r"(.+?)\. (?:then )?each opponent may (.+?)\. For each opponent who does, (.+)")
def tempting(t: Text, m: re.Match[str]) -> list[str]:
    """A tempting offer: "[do this]. Each opponent may [do this]"."""
    first = t.effects(m[1] + ".")
    return [*first, *tempted(t, m[2], m[3])]


@rule(r"each opponent may (.+?)\. For each opponent who does, (.+)")
def offer(t: Text, m: re.Match[str]) -> list[str]:
    return tempted(t, m[1], m[2])


#: What several players can do at once, if it says `who`.
AT_ONCE = r'(?:Draw|Create|Mill|GainLife|LoseLife|Discard)\(who: Slot\("p"\)'


@rule(r"(each player|each opponent|each other player) may ([^.]+)")
def each_may(t: Text, m: re.Match[str]) -> list[str]:
    """ "Each player may discard their hand and draw seven cards"."""
    return all_who_want(t, t.player(m[1]), m[2])


def tempted(t: Text, theirs: str, yours: str) -> list[str]:
    """What everybody is offered, and then you do yours as often. [CR 101.4]"""
    found = all_who_want(t, "Opponents", theirs)
    you = Text(t.cards, has_x=t.has_x)
    then = you.effects(yours + ".")
    if you.targets:
        raise Refused("targets of an offer")
    t.used_x |= you.used_x
    return [*found, f'ForEach(what: Slot("did"), slot: "p", do: [{", ".join(then)}])']


def all_who_want(t: Text, who: str, does: str) -> list[str]:
    """Everybody decides in turn, and then all who want to do it at once. [CR 101.4]"""
    if "did" in t.notes:
        raise Refused("another offer")
    they = Text(t.cards, that_player='Slot("p")', has_x=t.has_x, slots=t.slots)
    does = re.sub(r" and (?=create |draw |gain |lose |mill )", " and that player ", does)
    found = they.effects(f"that player {does}.")
    if not all(re.match(AT_ONCE, e) for e in found):
        raise Refused(f"not at once: {does!r}")
    drawing = [e for e in found if e.startswith(("Draw(", "Mill("))]
    for i, e in enumerate(found):
        # Theirs is what they discard. Any other number is another one for each of them.
        whole_hand = 'these: All([In(Hand), OwnedBy(Slot("p"))])'
        if e.replace(whole_hand, "").count('Slot("p")') > 1:
            if not e.startswith("Draw("):
                raise Refused(f"another number for each: {does!r}")
            # One player draws after the other in any case. [CR 121.2c]
            one = e.replace('Slot("p")', 'Slot("one")')
            found[i] = f'ForEach(what: Slot("did"), slot: "one", do: [{one}])'
    if they.targets or t.targets:
        raise Refused("targets of an offer")
    draws = [read(e.replace('Slot("p")', 'Slot("they")')) for e in drawing]
    can = "".join(
        ", " + write(e).replace('Slot("they")', 'Slot("p")') for e in still_can(draws, "did")
    )
    want = (
        f'May(who: Slot("p"), then: [Note(what: Each([Slot("did"), Slot("p")]), slot: "did"){can}])'
    )
    if any(e.startswith("Discard(") and "these: All(" not in e for e in found):
        # Which card is chosen together with whether they do it.
        inside = [read(e.replace('Slot("p")', 'Slot("they")')) for e in found]
        t.slots, t.used_x = they.slots, t.used_x | they.used_x
        t.notes["did"] = "yes"
        may = Node("May", [("who", THEY), ("then", inside)])
        if not (all_ := offered(t, who, may, "did")):
            raise Refused(f"which of theirs: {does!r}")
        return [write(e) for e in all_]
    t.notes["did"] = "yes"
    t.used_x |= they.used_x
    t.slots = they.slots
    return [
        f'ForEach(what: {who}, slot: "p", do: [{want}])',
        *(e.replace('Slot("p")', 'Slot("did")') for e in found),
    ]
