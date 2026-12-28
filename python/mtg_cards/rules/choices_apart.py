"""Effects of one card each, from their whole text, that act on what a cost or a choice has left."""

from __future__ import annotations

import re

from ..parse import Refused, Text, listing, more, rule
from .choices_single import announce

CREATURE = "Type(Creature)"
MINE = "[In(Graveyard), OwnedBy(You), "
NEXT_END, NEXT_UPKEEP = "Step(step: End, whose: Players)", "Step(step: Upkeep, whose: You)"
HASTE = "does: [Gain([Keyword(Haste)])], until: Forever"
GONE = "Replace(would: Move(what: [This], from: Battlefield), does: [To(zone: Exile)])"


def later(when: str, *does: str) -> str:
    return f"Delayed(ability: (when: {when}, body: (effects: {listing(does)})))"


#: The text, how the event has to begin that it is about, the targets, and what it does. "also": it
#: comes after something with a target, and isn't about that.
APART: dict[str, tuple[str, list[str], list[str]]] = {
    "choose up to three target creature cards with total mana value 8 or less in your graveyard. Return each of them to the "
    "battlefield with a necrodermis counter on it. They're artifacts in addition to their other types": (
        "",
        [
            f"(what: {MINE}{CREATURE}], min: N(0), max: N(3), together: [Total(ManaValue, Le, N(8))])"
        ],
        [
            # They are that as they enter. [CR 611.2e]
            'Move(what: Target(0), to: Battlefield, counters: [("necrodermis", N(1))], '
            "being: [CardTypes(types: [Artifact], keep: true)])",
        ],
    ),
    "exile all creature cards from target player's graveyard in a face-down pile, shuffle that pile, then manifest those "
    "cards": (
        "",
        ["(what: [Player])"],
        [
            f'Move(what: All([In(Graveyard), OwnedBy(Target(0)), {CREATURE}]), to: Exile, face_down: (), slot: "it")',
            'Move(what: Slot("it"), to: Battlefield, under: You, face_down: (manifest: true))',
        ],
    ),
    "you may put a creature card from your hand onto the battlefield. That creature gains haste. Its controller sacrifices it at "
    "the beginning of the next end step": (
        "also",
        [],
        [
            f'Choose(from: [In(Hand), OwnedBy(You), {CREATURE}], min: N(0), slot: "one")',
            'Move(what: Slot("one"), to: Battlefield, slot: "second")',
            f'Lasting(what: Slot("second"), {HASTE})',
            later(
                NEXT_END,
                'Sacrifice(who: Controller(Slot("second")), what: [Among(Slot("second"))])',
            ),
        ],
    ),
    "each player sacrifices all artifacts, enchantments, and nonbasic lands they control. For each land sacrificed this way, "
    "its controller may search their library for a basic land card and put it onto the battlefield tapped. Then each player who "
    "searched their library this way shuffles": (
        "",
        [],
        [
            "Sacrifice(who: Players, what: [OneOf([Type(Artifact), Type(Enchantment), "
            'AllOf([Type(Land), Not(Supertype(Basic))])])], count: N(1000), slot: "gone")',
            'ForEach(what: Those(Slot("gone"), [Type(Land)]), slot: "one", do: [May(who: Controller(Slot("one")), then: ['
            'Note(what: Each([Slot("searched"), Controller(Slot("one"))]), slot: "searched"), '
            'Search(who: Controller(Slot("one")), what: [Type(Land), Supertype(Basic)], slot: "it"), '
            'Move(what: Slot("it"), to: Battlefield, tapped: true, under: Owner)])])',
            'Shuffle(who: Slot("searched"))',
        ],
    ),
    "choose target creature card in your graveyard. Return that card and the sacrificed card to the battlefield under your "
    "control at the beginning of your next upkeep. Exile ~": (
        "",
        [f"(what: {MINE}{CREATURE}])"],
        [
            'Note(what: Those(Each([Target(0), Now(Slot("sacrificed"))]), [In(Graveyard)]), slot: "both")',
            later(NEXT_UPKEEP, 'Move(what: Slot("both"), to: Battlefield, under: You)'),
            "Move(what: This, to: Exile)",
        ],
    ),
    "choose target opponent. That player puts this card from its owner's graveyard onto the battlefield under their control at "
    "the beginning of the next end step": (
        "Moves(",
        ["(what: [Opponent])"],
        [
            'Note(what: Those(Now(Triggering), [In(Graveyard)]), slot: "it")',
            'Note(what: Target(0), slot: "whose")',
            later(
                NEXT_END, 'Move(what: Slot("it"), to: Battlefield, under: Player(Slot("whose")))'
            ),
        ],
    ),
    "an opponent chooses one of the exiled cards. You put that card on the bottom of your library and return the other to the "
    "battlefield tapped. You become the monarch": (
        "",
        [],
        [
            'Note(what: Those(Now(Slot("exiled")), [In(Exile)]), slot: "two")',
            'Choose(from: [Opponent], slot: "player")',
            'Choose(who: Slot("player"), from: [In(Exile), Among(Slot("two"))], slot: "one")',
            'Move(what: Slot("one"), to: Library, bottom: true)',
            'Move(what: Those(Slot("two"), [In(Exile)]), to: Battlefield, tapped: true)',
            "Take(title: Monarch)",
        ],
    ),
    "exile an instant or sorcery card with mana value 3 or less from your graveyard at random. You may cast it without paying its "
    "mana cost. If that spell would be put into a graveyard, exile it instead": (
        "",
        [],
        [
            f"Choose(from: {MINE}OneOf([Type(Instant), Type(Sorcery)]), ManaValue(Le, N(3))], random: true, "
            'slot: "one")',
            'Move(what: Slot("one"), to: Exile, slot: "it")',
            'CastFree(what: Slot("it"))',
            'Note(what: Those(Now(Slot("it")), [In(Stack)]), slot: "spell")',
            'Rules(rules: [Replace(would: Move(what: [Among(Slot("spell"))], from: Stack, to: Graveyard), '
            "does: [To(zone: Exile)])], until: Forever)",
        ],
    ),
    "choose target permanent card in your graveyard. You may sacrifice a permanent that shares a card type with the chosen card. "
    'If you do, return the chosen card from your graveyard to the battlefield and it gains "If ~ would leave the '
    'battlefield, exile it instead of putting it anywhere else."': (
        "",
        [f"(what: {MINE}Not(OneOf([Type(Instant), Type(Sorcery)]))])"],
        [
            "MayPay(cost: [Sacrifice(what: [SharesCardType(Target(0))])], then: ["
            'Move(what: Target(0), to: Battlefield, slot: "it"), '
            f'Lasting(what: Slot("it"), does: [Gain([{GONE}])], until: Forever)])'
        ],
    ),
    "for each opponent, choose up to one target creature they control with a rejection counter on it. That creature's owner puts "
    "it on their choice of the top or bottom of their library": (
        "",
        [
            f'(what: [{CREATURE}, CounterCount("rejection", Ge, N(1))], min: N(0), max: N(1), each: Opponents)'
        ],
        [
            'ForEach(what: Target(0), slot: "one", do: [May(who: Owner(Slot("one")), '
            'then: [Move(what: Slot("one"), to: Library)], or_else: [Move(what: Slot("one"), to: Library, bottom: true)])])'
        ],
    ),
    "sacrifice any number of lands. Reveal the top X cards of your library, where X is the number of lands sacrificed this way. "
    "Choose any number of artifact and/or land cards revealed this way. Put all nonland cards chosen this way onto the "
    "battlefield, then put all land cards chosen this way onto the battlefield tapped, then put the rest on the bottom of your "
    "library in a random order": (
        "",
        [],
        [
            'Choose(from: [Type(Land), ControlledBy(You)], min: N(0), max: N(1000), slot: "lands")',
            'Sacrifice(who: You, what: [Among(Slot("lands"))], count: N(1000), slot: "gone")',
            'Note(what: Top(count: Count(Slot("gone"))), slot: "top"), Reveal(what: Slot("top"))',
            'Choose(from: [In(Library), Among(Slot("top")), OneOf([Type(Artifact), Type(Land)])], min: N(0), max: N(1000), '
            'slot: "many")',
            'Move(what: Those(Slot("many"), [Not(Type(Land))]), to: Battlefield)',
            'Move(what: Those(Slot("many"), [Type(Land), In(Library)]), to: Battlefield, tapped: true)',
            'Move(what: Those(Slot("top"), [In(Library)]), to: Library, bottom: true, random: true)',
        ],
    ),
    "search your library and graveyard for up to four creature cards with different names that each have mana value X or less "
    "and reveal them. An opponent chooses two of those cards. Shuffle the chosen cards into your library and put the rest onto "
    "the battlefield. Exile ~": (
        "",
        [],
        [
            f"Search(zones: [Library, Graveyard], what: [{CREATURE}, ManaValue(Le, X)], max: N(4), "
            'together: [DifferentNames], up_to: true, reveal: true, slot: "found")',
            'Choose(from: [Opponent], slot: "player")',
            'Choose(who: Slot("player"), from: [OneOf([In(Library), In(Graveyard)]), Among(Slot("found"))], min: N(2), '
            'max: N(2), slot: "two")',
            'Move(what: Those(Slot("found"), [Not(Among(Slot("two")))]), to: Battlefield)',
            'Move(what: Slot("two"), to: Library)',
            "Shuffle()",
            "Move(what: This, to: Exile)",
        ],
    ),
}


@rule(
    "("
    + "|".join(
        f"(?i:{said[0]}){re.escape(said[1:])}" for said in sorted(APART, key=len, reverse=True)
    )
    + ")"
)
def apart(t: Text, m: re.Match[str]) -> list[str]:
    when, targets, does = APART[m[1][0].lower() + m[1][1:]]
    if when != "also" and (t.targets or not (t.when or "").startswith(when)):
        raise Refused(m[0])
    if "Le, X" in str(does):
        does = [d.replace("Le, X", f"Le, {t.x()}") for d in does]
    announce(t, targets)
    t.unclear = t.gone = True
    return list(does)


@more("condition", r"you control (an? [^,.]+?) and (an? [^,.]+)")
def one_and_another(t: Text, m: re.Match[str]) -> str:
    """ "You control an artifact and an enchantment": one that is both will do."""
    return f"AllOf([{', '.join(t.condition(f'you control {x}') for x in m.groups())}])"
