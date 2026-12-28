"""Cards between zones: what only a few cards say, in the order in which it was found."""

from __future__ import annotations

import re

from ..parse import NUM, Parser, Refused, Text, all_of, listing, more, one_of, rule
from .library import (
    ANY_NUMBER,
    Cards,
    chooses,
    compared,
    first_rule,
    kind_of,
    known,
    remember,
    seen,
)
from .library_known import spells
from .library_search import found_like

#: Into a graveyard, but not from the battlefield.
NOT_FROM_THERE = (
    "AnyOf(["
    + ", ".join(
        f"Moves(from: {zone}, to: Graveyard)"
        for zone in ("Library", "Hand", "Stack", "Exile", "Command")
    )
    + "])"
)


@first_rule(
    r"((?:.+ )?exiles? all )the (cards from (?:your|their|that player's) (?:hand|graveyard))"
)
def all_the_cards(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(m[1] + m[2])


@first_rule(r"exile all (?:the )?cards from your hand, then draw that many cards")
def new_hand(t: Text, m: re.Match[str]) -> list[str]:
    """What is said next is about those that were exiled."""
    slot = t.new_slot()
    old = Cards(f'Slot("{slot}")', True, "Exile", "You", "exiled")
    remember(t, pile=old, one=old, taken=())
    return [
        f'Move(what: All([In(Hand), OwnedBy(You)]), to: Exile, slot: "{slot}")',
        f"Draw(who: You, count: Count({old.ref}))",
    ]


# ---- Spells and permanents alike ----

EITHER = r"target spell or (creature|permanent|nonland permanent)((?: with mana value [^.,]+?)?(?: that's [^.,]+?)?)"


def spell_or(t: Text, m: re.Match[str], at: int) -> str:
    """[CR 115.1, 601.2c]"""
    like = t.filters("permanent" + m[at + 1]) if m[at + 1] else []
    there = {
        "creature": ["Type(Creature)"],
        "permanent": [],
        "nonland permanent": ["Not(Type(Land))"],
    }
    either = [
        f"AllOf([Spell, {', '.join(['In(Stack)', *like])}])",
        f"AllOf({listing(['In(Battlefield)', *there[m[at]], *like])})",
    ]
    t.targets.append(f"(what: [OneOf([{', '.join(either)}])])")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


@first_rule(rf"return {EITHER} to its owner's hand")
def return_either(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Move(what: {spell_or(t, m, 1)}, to: Hand)"]


@first_rule(
    rf"(?:the owner of {EITHER} puts it|choose {EITHER}\. its owner puts it) on their choice of the top or bottom of their library"
)
def owner_puts_either(t: Text, m: re.Match[str]) -> list[str]:
    ref = spell_or(t, m, 1 if m[1] else 3)
    # Kept for the second one, which would find nothing after the first.
    return [
        f"May(who: Owner({ref}), then: [Move(what: {ref}, to: Library)], "
        f"or_else: [Move(what: {ref}, to: Library, bottom: true)])"
    ]


# ---- What was discarded ----


@more("each", r"card discarded this way")
@more("value", r"the number of cards discarded this way")
def those_discarded(t: Text, m: re.Match[str]) -> str:
    """By the event, if nothing was discarded since."""
    if not t.when.startswith("Discards(") or t.seen and t.seen.pile:
        raise Refused(m[0])
    return "Count(Triggering)"


@first_rule(r"you may exile one of them from your graveyard")
def one_that_was_discarded(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Discards(who: You"):
        raise Refused(m[0])
    slot, out = t.new_slot(), t.new_slot()
    remember(
        t,
        pile=None,
        one=Cards(f'Slot("{out}")', False, "Exile", "You", "exiled"),
        taken=(),
        chosen=True,
    )
    return [
        chooses("You", ["In(Graveyard)", "Among(Triggering)"], "N(0)", "N(1)", slot, False, False),
        f'Move(what: Slot("{slot}"), to: Exile, slot: "{out}")',
    ]


# ---- What it was ----


@more("condition", r"an? ([A-Z][a-z]+|[a-z]+) was exiled this way")
def was_exiled(t: Text, m: re.Match[str]) -> str:
    """A permanent, as it was there. [CR 608.2h]"""
    if m[1] == "card" or len(t.targets) != 1 or any(t.players) or "In(" in t.targets[0]:
        raise Refused(m[0])
    if "max" in t.targets[0]:
        raise Refused(m[0])
    return f"Is(Target(0), {listing(t.filters(m[1]))})"


# ---- In another order of words ----


@first_rule(r"return to the battlefield( tapped)?((?: under (?:your|its owner's) control)?) (.+)")
def return_there(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"return {m[3]} to the battlefield{m[1] or ''}{m[2]}")


@more(
    "thing",
    r"all ([^.]+? cards) in your graveyard (that were put there from the battlefield this turn)",
)
def all_that_came(t: Text, m: re.Match[str]) -> str:
    """ "Artifact, creature, and land cards" are those that are any of these."""
    kinds = re.split(r",? and |, ", m[1].removesuffix(" cards"))
    like = one_of([all_of(kind_of(t, f"{k} card")) for k in kinds])
    there = [f"In({z})" for z in ("Graveyard",)] + ["OwnedBy(You)", "Not(Token)"]
    return f"All({listing([like, *there, *t.filters('card ' + m[2])[-1:]])})"


@more(
    "target", r"target ([^.]+? card) in your graveyard with mana value (less than or equal to .+)"
)
def cheap_enough(t: Text, m: re.Match[str]) -> str:
    like = compared(t, "mana value", m[2])
    t.targets.append(
        f"(what: {listing([*kind_of(t, m[1]), 'In(Graveyard)', 'OwnedBy(You)', like])})"
    )
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


# ---- From the graveyard ----


@first_rule(r"(you may )?exile (?:this card|~|it) from your graveyard")
def out_of_the_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    """Of an ability that isn't about this card, it says where that works. [CR 113.6m]"""
    if "it from" in m[0]:
        cards = known(t, "it") or Cards(t.moving("~"))
        if cards.many or cards.zone not in ("", "Graveyard"):
            raise Refused(m[0])
        ref = cards.ref
    elif "This" in t.when:
        ref = t.moving("~")
        if ref == "This":
            raise Refused(m[0])
    elif t.spell or not t.when or t.works_in not in (None, "Graveyard"):
        raise Refused(m[0])
    else:
        ref, t.works_in = "This", "Graveyard"
    slot = t.new_slot()
    one = Cards(f'Slot("{slot}")', False, "Exile", "You", "exiled")
    remember(t, pile=None, taken=(), one=one, chosen=bool(m[1]))
    out = f'Move(what: {ref}, to: Exile, slot: "{slot}")'
    return [f"May(then: [{out}])"] if m[1] else [out]


@rule(r"this card (deals .+)")
def this_card_deals(t: Text, m: re.Match[str]) -> list[str]:
    """It is still what does that, though it isn't where it was."""
    if t.works_in != "Graveyard":
        raise Refused(m[0])
    return t.clause(f"~ {m[1]}")


CAME = {
    "were milled this turn": "Mills(who: Players)",
    "were put there from your library this turn": "Moves(from: Library, to: Graveyard)",
    "were put there from anywhere other than the battlefield this turn": NOT_FROM_THERE,
}


@more(
    "static",
    r"Once during each of your turns, you may (?:(play a land) or )?cast (an? [^.]*?spell(?: with [^.]+?)?) from among "
    rf"cards in your graveyard that ({'|'.join(CAME)})\.",
)
def once_from_those(p: Parser, m: re.Match[str]) -> list[str]:
    like = spells(Text(p, it="This"), m[2])
    if m[1]:
        like = [f"OneOf([Type(Land), AllOf({listing(like)})])"]
    came = f"Happened(when: {CAME[m[3]]}, during: Turn)"
    return [f"MayPlayFrom(from: Graveyard, what: {listing([*like, came])}, once: true)"]


@more(
    "condition",
    rf"({NUM}) or more cards were put into your graveyard from anywhere other than the battlefield this turn",
)
def many_came(t: Text, m: re.Match[str]) -> str:
    when = NOT_FROM_THERE.replace("(from", "(what: [OwnedBy(You), Not(Token)], from")
    return f"Compare(HowOften(when: {when}, during: Turn), Ge, {t.amount(m[1])})"


@first_rule(
    r'([^.]*?cards) in your graveyard gain "You may cast this card from your graveyard" until end of turn'
)
def those_can_be_cast(t: Text, m: re.Match[str]) -> list[str]:
    """Those that are there now. [CR 611.2c]"""
    slot = t.new_slot()
    f = [*kind_of(t, m[1][:1].lower() + m[1][1:]), "In(Graveyard)", "OwnedBy(You)"]
    remember(t, pile=None, taken=(), one=None)
    return [
        f'Note(what: All({listing(f)}), slot: "{slot}")',
        f'Rules(rules: [MayPlay(what: Slot("{slot}"))])',
    ]


@first_rule(
    r"you may cast (target [^.]*?card in (?:a|your) graveyard) this turn"
    r"(?:\. When you cast it this turn, ~ gains all activated abilities of that card until end of turn)?"
)
def cast_target(t: Text, m: re.Match[str]) -> list[str]:
    ref, slot = t.target(m[1]), t.new_slot()
    card = f'Slot("{slot}")'
    remember(t, pile=None, one=None, taken=())
    out = [
        f'Note(what: {ref}, slot: "{slot}")',
        f"Rules(rules: [MayPlay(what: Those({card}, [Not(Type(Land))]))])",
    ]
    if ". When" in m[0]:
        out.append(
            f"Delayed(this_turn: true, ability: (when: Casts(who: You, what: [Among(Now({card}))]), "
            "body: (effects: [Lasting(what: This, does: [GainActivated(Triggering)])])))"
        )
    return out


# ---- What there is of them ----


@more("each", r"card type among (?:those cards|them)")
@more("value", r"the number of card types among (?:those cards|them)")
def types_among(t: Text, m: re.Match[str]) -> str:
    if not re.match(r"(?:Moves|Discards|Mills)\(", t.when) or not t.together or seen(t).pile:
        raise Refused(m[0])
    return "TypesAmong(Triggering)"


@first_rule(r"each player exiles all but the bottom ([a-z]+) cards of their library face down")
def all_but_the_bottom(t: Text, m: re.Match[str]) -> list[str]:
    one = t.new_slot()
    who = f'Slot("{one}")'
    n = f"Max([N(0), Sum([CardsIn(Library, {who}), Times(-1, {t.amount(m[1])})])])"
    remember(t, pile=None, one=None, taken=())
    return [
        f'ForEach(what: Players, slot: "{one}", do: [Move(what: Top(of: {who}, count: {n}), '
        "to: Exile, face_down: ())])"
    ]


@first_rule(
    r"choose a card at random exiled with ~ and put it (onto the battlefield( tapped)?|into its owner's hand)"
)
def one_of_the_exiled(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    remember(t, pile=None, one=None, taken=())
    f = listing(["In(Exile)", f"Among({t.thing('the exiled cards')})"])
    to = (
        "Hand" if "hand" in m[1] else "Battlefield, under: You" + (", tapped: true" if m[2] else "")
    )
    return [
        f'Choose(from: {f}, random: true, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: {to})',
    ]


# ---- What several players do ----


@first_rule(
    r"(each player|each opponent|each other player) may search their library for ([^.]+?) and put (?:it|them|that card|"
    r"those cards) (into their hand|onto the battlefield( tapped)?)\. "
    r"Then each player who searched their library this way shuffles"
)
def all_may_search(t: Text, m: re.Match[str]) -> list[str]:
    """What they find is put there at once. [CR 101.4]"""
    who = {
        "each player": "Players",
        "each opponent": "Opponents",
        "each other player": "Those(Players, [Player, Not(Among(You))])",
    }[m[1]]
    if m[1] == "each other player" and t.that_player:
        raise Refused(m[0])
    ((n, f, _, whole),) = found_like(t, m[2])
    if whole:
        raise Refused(m[0])
    slot, did = t.new_slot(), t.new_slot()
    like = f"what: {listing(f)}, " if f else ""
    like += f"max: {n}, " if n != "N(1)" else ""
    to = "Hand" if "hand" in m[3] else "Battlefield, under: Owner"
    to += ", tapped: true" if m[4] else ""
    remember(t, pile=None, one=None, taken=())
    return [
        f'Search(who: {who}, optional: "{did}", {like}slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: {to})',
        f'Shuffle(who: Slot("{did}"))',
    ]


# ---- Piles that not everybody sees ----

#: Who sees and separates them, and who chooses one.
SEPARATED = (
    r"(?:(?:([Cc]hoose an opponent\. They|[Tt]arget opponent) )?[Ll]ooks? at the top ([a-z]+) cards of your library and separates? them "
    r"into a face-down pile and a face-up pile\. (?:(An opponent) chooses one of (?:those|the) piles\. Put that pile|Put one pile) "
    r"into your hand and the other into your graveyard)"
)


@first_rule(SEPARATED)
def half_hidden(t: Text, m: re.Match[str]) -> list[str]:
    """Everybody sees only one of the piles, and how many cards are in the other. [CR 700.3]"""
    if bool(m[1]) == bool(m[3]):
        raise Refused(m[0])
    cards, up, pile, them = (t.new_slot() for _ in range(4))
    out: list[str] = []
    #: What is done when the piles are there.
    then: list[str] = []
    if m[1] and m[1].endswith("opponent"):
        them_ref = t.player("target opponent")
    else:
        them_ref = f'Slot("{them}")'
        asks = f'Choose(from: [Opponent], slot: "{them}")'
        (then if m[3] else out).append(asks)
    by, chooser = ("You", them_ref) if m[3] else (them_ref, "You")
    top = f'Those(Slot("{cards}"), [Not(Among(Slot("{up}")))])'
    remember(t, pile=None, one=None, taken=())
    t.subject = None
    ways = [
        [f"Move(what: {a}, to: {z})" for a, z in zip((f'Slot("{up}")', top), zones, strict=True)]
        for zones in (("Hand", "Graveyard"), ("Graveyard", "Hand"))
    ]
    return [
        *out,
        f'Note(what: Top(count: {t.amount(m[2])}), slot: "{cards}")',
        f'Reveal(what: Slot("{cards}"), to: {by})',
        f'Choose(who: {by}, from: [In(Library), Among(Slot("{cards}"))], min: N(0), max: {ANY_NUMBER}, slot: "{up}")',
        f'Reveal(what: Slot("{up}"))',
        *then,
        f'ChooseWord(who: {chooser}, from: Named(["face-up pile", "face-down pile"]), slot: "{pile}")',
        f'If(cond: Chose("{pile}", "face-up pile"), then: {listing(ways[0][::-1])}, or_else: {listing(ways[1])})',
    ]


# ---- For each of them, somebody else ----


@first_rule(
    r"((?:destroy(?=.* destroyed this)|exile(?=.* exiled this)) [^.]+)\. "
    r"For each (land|creature|permanent|nonland permanent) (?:destroyed|exiled) this way, "
    r"(?:its controller|that player) ([^.]+(?:\. Then each player who searched their library this way shuffles)?)"
)
def each_controller(t: Text, m: re.Match[str]) -> list[str]:
    """Whoever controlled it, as it left. [CR 608.2h]"""
    first = t.clause(m[1])
    gone = re.fullmatch(r"(?:Destroy(?:ForGood)?\((.+)\)|Move\(what: (.+), to: Exile\))", first[-1])
    if not gone or len(first) > 1:
        raise Refused(m[0])
    what = gone[1] or gone[2]
    kind = [] if m[2] == "permanent" else t.filters(m[2])
    done, one = t.new_slot(), t.new_slot()
    u = t.copy()
    u.that_player = u.subject = f'Controller(Slot("{one}"))'
    u.it, u.moved, u.when = f'Slot("{one}")', False, ""
    u.targets, u.players, u.seen, u.group = [], [], None, None
    does = re.sub(
        r" and (put (?:it|them) onto the battlefield(?: tapped)?)\. Then each player who searched .*",
        r", \1, then shuffle",
        m[3],
    )
    if re.search(r"\b(?:you|your|~|those)\b", does) or "Then each" in does:
        raise Refused(m[3])
    found = u.effects(f"that player {does}.")
    if u.targets:
        raise Refused(m[3])
    t.slots = u.slots
    remember(t, pile=None, one=None, taken=())
    here = f'Not(Exists([In(Battlefield), Among(Slot("{one}"))]))'
    like = f'Those(Slot("{done}"), {listing(kind)})' if kind else f'Slot("{done}")'
    return [
        f'Note(what: {what}, slot: "{done}")',
        *first,
        f'ForEach(what: {like}, slot: "{one}", do: [If(cond: {here}, then: {listing(found)})])',
    ]


# ---- That player's graveyard ----


@more("filters", r"(.+? cards?|cards?) (?:from|in) that player's graveyard(?: with ([^.]+))?")
def in_theirs(t: Text, m: re.Match[str]) -> list[str]:
    like = kind_of(t, m[1] + (f" with {m[2]}" if m[2] else ""))
    return [*like, "In(Graveyard)", f"OwnedBy({t.player('that player')})"]


@more(
    "condition",
    r"(?:at least one|one or more|an?) ([^.,]+? card)s? (?:is|are|was|were) (milled|exiled|discarded|revealed) this way",
)
def some_of_them(t: Text, m: re.Match[str]) -> str:
    pile = seen(t).pile
    if not pile or pile.how != m[2]:
        pile = next((c for c in reversed(seen(t).earlier) if c.how == m[2]), None)
    if not pile:
        raise Refused(m[0])
    return f"Is(Those({pile.ref}, {listing(kind_of(t, m[1]))}), [])"
