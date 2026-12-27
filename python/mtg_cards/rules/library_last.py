"""Cards between zones: other words for what the rest already reads, and what one or two cards say."""

from __future__ import annotations

import re

from ..parse import NUM, Parser, Refused, Text, last_rule, line_rule, listing, more, rule
from .library import (
    ANY_NUMBER,
    Cards,
    Place,
    chooses,
    compared,
    first_rule,
    kind_of,
    known,
    named_like,
    place,
    put,
    remember,
    rest_of,
    seen,
)

# ---- In another order of words ----


@first_rule(
    r"(return|put) (to your hand|onto the battlefield(?: tapped)?(?: under your control)?) (all .+)"
)
def where_first(t: Text, m: re.Match[str]) -> list[str]:
    if m[3].endswith(" this turn"):
        raise Refused(m[0])  # effects_dead turns these to this order.
    return t.clause(f"{m[1]} {m[3]} {m[2]}")


@first_rule(r"(.+) onto the battlefield under the control of that card's owner")
def under_that_control(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[1]} onto the battlefield under its owner's control")


@first_rule(r"(you may )play that card from exile (this turn|until .+)")
def from_there(t: Text, m: re.Match[str]) -> list[str]:
    """It can't be anywhere else."""
    card = known(t, "that card")
    if not card or card.zone != "Exile":
        raise Refused(m[0])
    return t.clause(f"{m[1]}play that card {m[2]}")


@first_rule(
    r"you may reveal your hand and put (all [^.]+? cards) from it (onto the battlefield(?: tapped)?)"
)
def hand_and_all(t: Text, m: re.Match[str]) -> list[str]:
    """Both or neither: "if you do" is about all of it."""
    f = listing([*kind_of(t, m[1].removeprefix("all ")), "In(Hand)", "OwnedBy(You)"])
    to = place(t, m[2], "You")
    slot = t.new_slot()
    shown = Cards(f'Slot("{slot}")', True, "Hand")
    # If there were none, what happens "if you do" doesn't matter either.
    remember(t, pile=None, taken=(), one=shown, chosen=True)
    what = put(t, Cards(f"All({f})", True, "Hand"), to)
    hand = "All([In(Hand), OwnedBy(You)])"
    out = [f'Note(what: {hand}, slot: "{slot}")', f"Reveal(what: {hand})", *what]
    return [f"May(then: {listing(out)})"]


@first_rule(r"exile target spell\. You may cast the exiled card (.+)")
def cast_what_was_exiled(t: Text, m: re.Match[str]) -> list[str]:
    return t.effects(f"Exile target spell. You may cast that card {m[1]}.")


# ---- What there is ----


@more("target", r"target face-up exiled card")
def face_up_exiled(t: Text, m: re.Match[str]) -> str:
    t.targets.append("(what: [In(Exile), Not(FaceDown)])")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


@more(
    "target",
    r"(up to one )?target (cards? (?:that has an Adventure|with [a-z]+)|[A-Z][a-z]+ card or card with [a-z]+) (from your graveyard|you own from exile)",
)
def that_is_like(t: Text, m: re.Match[str]) -> str:
    where = "Graveyard" if "graveyard" in m[3] else "Exile"
    if word := re.fullmatch(
        r"(?:(\w+) card or )?card with (flashback|freerunning|cycling|escape|disturb)", m[2]
    ):
        like = [f"Has({word[2].title()})"]
        if word[1]:
            like = [f"OneOf([{t.subtype(word[1])}, {like[0]}])"]
    elif "Adventure" in m[2]:
        like = kind_of(t, m[2])
    else:
        raise Refused(m[0])
    t.targets.append(
        f"(what: {listing([*like, f'In({where})', 'OwnedBy(You)'])}{', min: N(0)' if m[1] else ''})"
    )
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


@more(
    "target",
    r"(up to one )?target ([^.]*?cards?) in a graveyard that was discarded or put there from a library this turn",
)
def came_somehow(t: Text, m: re.Match[str]) -> str:
    came = "Happened(when: Moves(from: Library, to: Graveyard), during: Turn)"
    f = [*kind_of(t, m[2]), "In(Graveyard)", f"OneOf([DiscardedNow, {came}])"]
    t.targets.append(f"(what: {listing(f)}{', min: N(0)' if m[1] else ''})")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


@more(
    "thing",
    r"all ([^.]*?cards) in (your graveyard|all graveyards|your opponents' graveyards) that (?:were put there "
    r"from (anywhere|the battlefield) this turn|(you cycled or discarded this turn))",
)
def all_since(t: Text, m: re.Match[str]) -> str:
    whose_ = {"your graveyard": ["OwnedBy(You)"], "all graveyards": []}.get(
        m[2], ["OwnedBy(Opponents)"]
    )
    if m[4]:
        if whose_ != ["OwnedBy(You)"]:
            raise Refused(m[0])
        came = "DiscardedNow"  # Cycling a card is discarding it. [CR 702.29a]
    else:
        there = "" if m[3] == "anywhere" else "from: Battlefield, "
        came = f"Happened(when: Moves({there}to: Graveyard), during: Turn)"
    return f"All({listing([*kind_of(t, m[1]), 'In(Graveyard)', *whose_, came, 'Not(Token)'])})"


@more("each", r"card you've discarded this turn")
@more("value", r"the number of cards you've discarded this turn")
def discarded_now(t: Text, m: re.Match[str]) -> str:
    return "HowOften(when: Discards(who: You), during: Turn)"


@more("value", r"their total power")
def total_power(t: Text, m: re.Match[str]) -> str:
    """Of the creatures that attack. [CR 508.3a]"""
    if not t.together or not re.match(r"Attacks\(", t.when) or any(t.players):
        raise Refused(m[0])
    return "Power(Triggering)"


@more("condition", r"(?:that card|it) is snow|that card is a snow card")
def is_snow(t: Text, m: re.Match[str]) -> str:
    card = known(t, "that card")
    if not card:
        raise Refused(m[0])
    return f"Is({card.ref}, [Supertype(Snow)])"


@more("condition", r"(?:it|that card) shares (a card type|a color|a creature type) with (that .+)")
def shares_with(t: Text, m: re.Match[str]) -> str:
    card = known(t, "that card")
    if not card or t.targets:
        raise Refused(m[0])
    word = {"a card type": "SharesCardType", "a color": "SharesColor"}.get(
        m[1], "SharesCreatureType"
    )
    if re.match(r"Moves\(", t.when) and "what: [This]" not in t.when and not t.together:
        like = "Triggering"  # What the event was about, and not the card.
    else:
        other = t.copy()
        other.seen = None
        like = named_like(other, m[2])
    return f"Is({card.ref}, [{word}({like})])"


@more("condition", r"~ entered from your library or was cast from your library")
@more("condition", r"it entered from your library or was cast from your library")
def came_from_library(t: Text, m: re.Match[str]) -> str:
    if "what: [This]" not in t.when:
        raise Refused(m[0])
    came = "Happened(when: Moves(from: Library, to: Battlefield), during: Turn)"
    return f"AnyOf([WasCastFrom(Library), Is(This, [{came}])])"


# ---- What it becomes ----


@rule(r"(?:it|that card|the exiled card) becomes plotted")
def is_plotted(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 702.170c]"""
    card = known(t, "that card")
    if not card or card.zone != "Exile" or card.many:
        raise Refused(m[0])
    # As what it is in exile, if it was moved there.
    return [f"Act(act: BecomePlotted, what: {seen(t).did or card.ref})"]


@first_rule(
    r"put (two) cards from your hand both on top of your library or both on the bottom of your library"
)
def both_there(t: Text, m: re.Match[str]) -> list[str]:
    slot, which = t.new_slot(), t.new_slot()
    cards = Cards(f'Slot("{slot}")', True, "Hand")
    remember(t, pile=None, taken=(), one=None)
    top = listing(put(t, cards, Place("Library", order="chosen"), "You"))
    under = listing(put(t, cards, Place("Library", bottom=True), "You"))
    return [
        chooses("You", ["In(Hand)", "OwnedBy(You)"], "N(2)", "N(2)", slot, False, True),
        f'ChooseWord(from: Named(["top", "bottom"]), slot: "{which}")',
        f'If(cond: Chose("{which}", "top"), then: {top}, or_else: {under})',
    ]


@first_rule(rf"choose ({NUM}) cards in your hand and discard the rest")
def all_but_some(t: Text, m: re.Match[str]) -> list[str]:
    slot, n = t.new_slot(), t.amount(m[1])
    hand = ["In(Hand)", "OwnedBy(You)"]
    remember(t, pile=None, taken=(), one=None)
    rest = listing([*hand, f'Not(Among(Slot("{slot}")))'])
    return [
        chooses("You", hand, n, n, slot, False, False),
        f"Discard(who: You, these: All({rest}))",
    ]


@first_rule(
    r"if its controller has more than four cards in hand, they exile cards from their hand equal to the difference"
)
def down_to_four(t: Text, m: re.Match[str]) -> list[str]:
    if len(t.targets) != 1 or any(t.players):
        raise Refused(m[0])
    them, n, slot = "Controller(Target(0))", t.new_slot(), t.new_slot()
    remember(t, pile=None, taken=(), one=None)
    return [
        f'Remember(slot: "{n}", value: Max([N(0), Sum([HandSize({them}), N(-4)])]))',
        chooses(
            them,
            ["In(Hand)", f"OwnedBy({them})"],
            f'Stored("{n}")',
            f'Stored("{n}")',
            slot,
            False,
            False,
        ),
        f'Move(what: Slot("{slot}"), to: Exile)',
    ]


@first_rule(
    r"(target opponent|target player|each opponent|each player) exiles an? ([a-z]+) they control and their graveyard"
)
def one_and_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    """All at once, after it was chosen."""
    who, slot = t.player(m[1]), t.new_slot()
    if m[1].startswith("each"):
        raise Refused(m[0])
    f = [f"ControlledBy({who})", *t.filters(m[2])]
    remember(t, pile=None, taken=(), one=None)
    return [
        chooses(who, f, "N(1)", "N(1)", slot, False, False),
        f'Move(what: Each([Slot("{slot}"), All([In(Graveyard), OwnedBy({who})])]), to: Exile)',
    ]


@first_rule(r"for each card drawn this way, discard a card unless you sacrifice a permanent")
def or_a_permanent(t: Text, m: re.Match[str]) -> list[str]:
    """One after the other, so that a choice can depend on the one before."""
    s = seen(t)
    if not s.one or s.one.how != "drawn" or s.one.of != "You":
        raise Refused(m[0])
    ref, one = s.one.ref, t.new_slot()
    remember(t, pile=None, taken=(), one=None)
    return [
        f'ForEach(what: {ref}, slot: "{one}", do: [MayPay(cost: [Sacrifice(what: [])], '
        "or_else: [Discard(who: You)])])"
    ]


@first_rule(
    r"each player with fewer cards in hand than the player with the most cards in hand draws cards equal to the difference"
)
def up_to_the_most(t: Text, m: re.Match[str]) -> list[str]:
    most, one = t.new_slot(), t.new_slot()
    remember(t, pile=None, taken=(), one=None)
    n = f'Sum([Stored("{most}"), Times(-1, HandSize(Slot("{one}")))])'
    return [
        f'Remember(slot: "{most}", value: Most(of: Players, each: HandSize(Slot("it"))))',
        f'ForEach(what: Players, slot: "{one}", do: [Draw(who: Slot("{one}"), count: {n})])',
    ]


@first_rule(
    r"counter (target .*?spell[^.]*)\. If that spell is countered this way, put that card on your choice of the top or "
    r"bottom of its owner's library instead of into that player's graveyard"
)
def countered_to_either(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target(m[1])
    return [
        f"May(then: [CounterTo(what: {ref}, to: Library)], "
        f"or_else: [CounterTo(what: {ref}, to: Library, bottom: true)])"
    ]


@first_rule(r"return all ([a-z]+) target player owns to their hand")
def all_they_own(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("target player")
    return [f"Move(what: All({listing([*t.filters(m[1]), f'OwnedBy({who})'])}), to: Hand)"]


@first_rule(r"count the number of cards in your library\. Your life total becomes that number")
def life_like_library(t: Text, m: re.Match[str]) -> list[str]:
    return ["SetLife(who: You, to: CardsIn(Library, You))"]


@first_rule(
    r"you may draw (?:(X) cards, where X is ([^.]+)|cards equal to ([^.]+))\. If you do, (discard that many cards|you lose X life)"
)
def draw_and_then(t: Text, m: re.Match[str]) -> list[str]:
    """As many as it was when they drew."""
    if ("X" in m[4]) != bool(m[1]):
        raise Refused(m[0])
    n, k = t.value(m[2] or m[3]), t.new_slot()
    many = f'Stored("{k}")'
    then = (
        f"Discard(who: You, count: {many})"
        if "discard" in m[4]
        else f"LoseLife(who: You, amount: {many})"
    )
    remember(t, pile=None, taken=(), one=None)
    return [
        f'Remember(slot: "{k}", value: {n})',
        f"May(then: [Draw(who: You, count: {many}), {then}])",
    ]


@first_rule(
    r"(target opponent|target player|each opponent|each player) sacrifices (an? [a-z ]+?) of their choice\. If (?:they|that player) can't, "
    r"((?:they|that player) [^.]+)(?:\. Then repeat this process for (an? [a-z]+) and (an? [a-z]+))?"
)
def or_if_they_cannot(t: Text, m: re.Match[str]) -> list[str]:
    """One process after the other. [CR 608.2c]"""
    if m[1].startswith("each"):
        raise Refused(m[0])
    who = t.player(m[1])
    out: list[str] = []
    for kind in [m[2], *(x for x in (m[4], m[5]) if x)]:
        slot = t.new_slot()
        f = listing(t.filters(re.sub(r"^an? ", "", kind)))
        if not who.startswith("Target("):
            t.that_player = who
        t.subject = who
        otherwise = t.effects(re.sub(r"^(?:they|that player)\b", "that player", m[3]) + ".")
        out += [
            f'Sacrifice(who: {who}, what: {f}, slot: "{slot}")',
            f'If(cond: Compare(Count(Slot("{slot}")), Eq, N(0)), then: {listing(otherwise)})',
        ]
    remember(t, pile=None, taken=(), one=None)
    return out


@first_rule(
    r"~ deals damage equal to (the number of [^.]+? revealed this way) to any target\. If the revealed ([a-z]+) card was an? "
    r"([A-Z][a-z]+), ~ deals double that damage instead"
)
def double_for_a(t: Text, m: re.Match[str]) -> list[str]:
    card = known(t, "that card")
    if not card or card.many:
        raise Refused(m[0])
    if t.targets:
        raise Refused(m[0])
    n = t.value(m[1])
    t.targets.append("(what: [AnyTarget])")
    t.players.append(True)
    ref = f"Target({len(t.targets) - 1})"
    twice = f"If(Is({card.ref}, [{t.subtype(m[3])}]), Times(2, {n}), {n})"
    return [f"Damage(to: {ref}, amount: {twice})"]


@first_rule(
    r"return this card and ((?:up to one )?(?:other )?target [^.]*?card) from your graveyard (to the battlefield(?: tapped)?|to your hand)"
)
def with_another(t: Text, m: re.Match[str]) -> list[str]:
    """Only while this card is in the graveyard. [CR 113.6m]"""
    if t.targets or t.when or t.spell:
        raise Refused(m[0])
    ref = t.target(m[1].replace("other target", "target") + " from your graveyard")
    if "other " in m[1]:
        t.targets[-1] = t.targets[-1].replace("what: [", "what: [Other, ", 1)
    remember(t, pile=None, taken=(), one=None)
    to = place(t, m[2], "You")
    return [f"Move(what: Each([This, {ref}]), to: {to.zone}{to.more})"]


@first_rule(
    r"you may put this card from your graveyard (on (?:the )?(?:top|bottom) of your library)"
)
def from_there_to_the_top(t: Text, m: re.Match[str]) -> list[str]:
    if "This" in t.when or t.spell or not t.when or t.works_in not in (None, "Graveyard"):
        raise Refused(m[0])
    t.works_in = "Graveyard"
    remember(t, pile=None, taken=(), one=None)
    return [f"May(then: {listing(put(t, Cards('This', zone='Graveyard'), place(t, m[1], 'You')))})"]


@first_rule(
    r"you may put (it|that card) onto the battlefield( tapped)?(?: if ([^.]+))?\. If you don't put (?:it|that card|the card) onto the "
    r"battlefield, put it (into your hand|on the bottom of your library)(\. Put the rest on the bottom of your library in a random order)?"
)
def there_or_else(t: Text, m: re.Match[str]) -> list[str]:
    card = known(t, "that card")
    if not card:
        raise Refused(m[0])
    does = f"Move(what: {card.ref}, to: Battlefield{', tapped: true' if m[2] else ''})"
    other = listing(put(t, card, place(t, m[4], "You")))
    out = f"May(then: [{does}], or_else: {other})"
    if m[3]:
        out = f"If(cond: {t.condition(m[3])}, then: [{out}], or_else: {other})"
    rest = put(t, rest_of(t), Place("Library", bottom=True, order="random")) if m[5] else []
    remember(t, pile=None, taken=(), one=None)
    return [out, *rest]


@first_rule(
    r"you may cast (?:a card|a spell from among (?:the )?cards) exiled with ~ without paying (?:its|their) mana costs?"
)
def one_with_this(t: Text, m: re.Match[str]) -> list[str]:
    remember(t, pile=None, taken=(), one=None)
    return [f"CastFree(what: {t.thing('the exiled cards')})"]


@last_rule(r"the creature (gets [^.]+)")
def the_equipped(t: Text, m: re.Match[str]) -> list[str]:
    if "Host(This)" not in t.when or t.targets:
        raise Refused(m[0])
    if t.when.startswith("Attacks(what: [Among(Host(This))"):
        # What attacked stays that, whatever this is attached to by then.
        t.known_as = {**t.known_as, "that creature": "Triggering"}
        return t.clause(f"that creature {m[1]}")
    return t.clause(f"equipped creature {m[1]}")


@first_rule(
    r"during any turn you attacked with an? ([A-Z][a-z]+), you may cast that card(?: and you may spend mana as though it were mana of any color to cast that spell)?"
)
def while_you_attacked(t: Text, m: re.Match[str]) -> list[str]:
    card = known(t, "that card")
    if not card or card.many or card.zone != "Exile":
        raise Refused(m[0])
    attack = f"Attacks(what: [{t.subtype(m[1])}, ControlledBy(You)])"
    cond = f"Happened(when: {attack}, during: Turn)"
    spell = f"Those({card.ref}, [Not(Type(Land))])"
    rules = [f"MayPlay(what: {spell}, only_if: Some({cond}))"]
    if "spend mana" in m[0]:
        spells = f"Spells(cast_by: Some(You), what: [Among(Now({card.ref}))])"
        rules.append(f"AnyMana(of: Some({spells}), colors_only: true)")
    return [f"Rules(rules: {listing(rules)}, until: Forever)"]


@more("player", r"that player")
def whose_graveyard(t: Text, m: re.Match[str]) -> str:
    """ "Put target card from an opponent's graveyard onto the battlefield. That player mills X cards"."""
    if (
        t.that_player
        or len(t.targets) != 1
        or "In(Graveyard), OwnedBy(Opponents)" not in t.targets[0]
    ):
        raise Refused(m[0])
    t.subject = "Owner(Target(0))"
    return t.subject


@more("target", r"target ([^.]*?cards?(?: with [^.]+?)?) from an opponent's graveyard")
def out_of_theirs(t: Text, m: re.Match[str]) -> str:
    t.targets.append(
        f"(what: {listing([*kind_of(t, m[1]), 'In(Graveyard)', 'OwnedBy(Opponents)'])})"
    )
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


@more("value", r"the amount of damage ~ dealt to that player")
def dealt_to_them(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Damage(source: [This]") or t.together:
        raise Refused(m[0])
    return "TriggeringAmount"


@first_rule(r"([^.]+)\. If (you [^.,]+), you may ([^.]+) instead")
def may_rather(t: Text, m: re.Match[str]) -> list[str]:
    """Whoever could and doesn't does the usual."""
    cond = t.condition(m[2])
    usual = t.clause(m[1])
    n = len(t.targets)
    other = t.clause(m[3])
    if len(t.targets) != n or re.search(r'slot: "', str(usual) + str(other)):
        raise Refused(m[0])
    remember(t, pile=None, taken=(), one=None)
    out = listing(usual)
    return [
        f"If(cond: {cond}, then: [May(then: {listing(other)}, or_else: {out})], or_else: {out})"
    ]


@more("cost", r"Put a card from your hand on top of your library")
def one_on_top(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    return ["OnTop(what: [In(Hand), OwnedBy(You)])"], "Battlefield"


@first_rule(r"you may (return (?:that card|it) to the battlefield[^.]*)\. If you don't, ([^.]+)")
def now_or_later(t: Text, m: re.Match[str]) -> list[str]:
    """What waits for later is about the card in exile, and not about what it would have become."""
    first, second = t.copy(), t.copy()
    now, later = first.effects(f"{m[1]}."), second.effects(f"{m[2]}.")
    t.slots = max(first.slots, second.slots)
    remember(t, pile=None, taken=(), one=None)
    return [f"May(then: {listing(now)}, or_else: {listing(later)})"]


@first_rule(
    r"you may discard one or more ([a-z]+ cards)\. When you do, return up to that many (target [^.]+? cards from your graveyard) to your hand"
)
def as_many_back(t: Text, m: re.Match[str]) -> list[str]:
    """As many targets as were discarded, chosen after that. [CR 603.12]"""
    slot = t.new_slot()
    f = [*kind_of(t, m[1]), "In(Hand)", "OwnedBy(You)"]
    u = Text(t.cards, it=t.it)
    ref = u.target(m[2].replace("cards", "card"))
    if t.targets or ref != "Target(0)":
        raise Refused(m[0])
    target = u.targets[0].removesuffix(")") + ", min: N(0), max: X)"
    remember(t, pile=None, taken=(), one=None)
    these = f'Slot("{slot}")'
    body = f"(targets: [{target}], effects: [Move(what: Target(0), to: Hand)])"
    return [
        chooses("You", f, "N(0)", ANY_NUMBER, slot, False, False),
        f"Discard(who: You, these: {these})",
        f"If(cond: Is({these}, []), then: [Reflexive(body: {body}, x: Some(Count({these})))])",
    ]


@first_rule(
    r"return up to that many (target permanents) that player controls to their owner's hand"
)
def as_many_as_dealt(t: Text, m: re.Match[str]) -> list[str]:
    if not re.match(r"Damage\(source: \[This\], to: \[Player\]", t.when) or t.targets:
        raise Refused(m[0])
    t.targets.append("(what: [ControlledBy(TriggeringPlayer)], min: N(0), max: TriggeringAmount)")
    t.players.append(False)
    return ["Move(what: Target(0), to: Hand)"]


@first_rule(
    r"you may sacrifice (another [a-z]+|an? [a-z]+)\. If you do, (.+ with (?:lesser|greater) (?:mana value|power|toughness).+)"
)
def more_or_less(t: Text, m: re.Match[str]) -> list[str]:
    paid, zone = t.cost(f"Sacrifice {m[1]}")
    if zone != "Battlefield" or len(paid) != 1 or t.targets:
        raise Refused(m[0])
    slot = t.new_slot()
    t.notes["compared with"] = f'Slot("{slot}")'
    then = t.effects(m[2] + ".")
    del t.notes["compared with"]
    cost = paid[0].replace(', slot: "sacrificed"', "").removesuffix(")") + f', slot: "{slot}")'
    return [f"MayPay(cost: [{cost}], then: {listing(then)})"]


@more("condition", r"you put no cards into your hand this way")
def put_none(t: Text, m: re.Match[str]) -> str:
    return t.condition("you didn't put a card into your hand this way")


@rule(
    r"return (target [^.]*?card from your graveyard) to the battlefield if its mana value is (less than or equal to [^.]+)"
)
def if_cheap(t: Text, m: re.Match[str]) -> list[str]:
    """It can be a target all the same."""
    like = compared(t, "mana value", m[2])
    ref = t.target(m[1])
    return [f"If(cond: Is({ref}, [{like}]), then: [Move(what: {ref}, to: Battlefield)])"]


@more("player", r"that player")
def who_defends(t: Text, m: re.Match[str]) -> str:
    """ "If defending player has more cards in hand than you, exile the top card of their library"."""
    if t.targets or t.that_player or not t.when.startswith("Attacks(") or t.together:
        raise Refused(m[0])
    if (pile := seen(t).pile) and pile.of == "Defender":
        return "Defender"
    if not re.search(r"attacks, if defending player [^.,]+, [^.]*\btheir\b", t.cards.about):
        raise Refused(m[0])
    return "Defender"


@line_rule(
    r"If this spell is the first spell you've cast this game, you may cast it without paying its mana cost\."
)
def first_of_the_game(p: Parser, m: re.Match[str]) -> list[str]:
    """It isn't one of those that were cast while it is being cast."""
    return ["AlternativeCost(cost: [], only_if: Compare(SoFar(You, Casts), Eq, N(0)))"]


@first_rule(
    r"counter (target [^.]*?spell[^.]*)\. If that spell is countered this way, exile it instead of putting it into its owner's "
    r"graveyard\. You may (cast|play) (?:that card|it) without paying its mana cost for as long as it remains exiled"
)
def countered_to_cast(t: Text, m: re.Match[str]) -> list[str]:
    ref, slot = t.target(m[1]), t.new_slot()
    card = f'Slot("{slot}")'
    # What is countered is a spell, so it is no land.
    what = f"Those({card}, [Not(Type(Land))])"
    remember(t, pile=None, one=None, taken=())
    return [
        f"CounterTo(what: {ref}, to: Exile)",
        f'Note(what: Those(Now({ref}), [In(Exile)]), slot: "{slot}")',
        f"Rules(rules: [MayPlay(what: {what}, paying: Some([]))], until: Forever)",
    ]


@first_rule(
    r'([A-Z][a-z]+) cards exiled this way gain "You may cast this card from exile as long as (you control [^."]+)\."'
)
def castable_while(t: Text, m: re.Match[str]) -> list[str]:
    s = seen(t)
    if not s.pile or s.pile.zone != "Exile":
        raise Refused(m[0])
    f = listing([*kind_of(t, f"{m[1].lower()} card"), "Not(Type(Land))"])
    cond = Text(t.cards).condition(m[2])
    return [
        f"Rules(rules: [MayPlay(what: Those({s.pile.ref}, {f}), only_if: Some({cond}))], until: Forever)"
    ]


@first_rule(r"for each card you've discarded this turn, (create a token that's a copy of ~[^.]*)")
def as_many_copies(t: Text, m: re.Match[str]) -> list[str]:
    (made,) = t.clause(m[1])
    if "count:" in made or not made.startswith("Create("):
        raise Refused(m[0])
    return [
        made.replace(
            "Create(", "Create(count: HowOften(when: Discards(who: You), during: Turn), ", 1
        )
    ]


@first_rule(r"choose (up to one target [^.]*? in a graveyard[^.]*)\. (Put|Return) that card (.+)")
def chosen_and_put(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[2].lower()} {m[1]} {m[3]}")
