"""More effects that only one card has, from their whole text, one instruction after the other."""

from __future__ import annotations

import re

from ..parse import Refused, Text, rule
from .choices_single import announce, look

CREATURE = "Type(Creature)"
END_STEP = "Step(step: End, whose: Players)"
KINDS = ("flying", "first strike", "deathtouch", "hexproof", "lifelink", "menace", "reach", "trample", "vigilance", "+1/+1")  # fmt: skip


def lacks(kind: str) -> str:
    return f'Compare(Counters("{kind}", This), Eq, N(0))'


def any_kind_it_lacks() -> list[str]:
    """One of all of them at random, again and again until it is one that it doesn't have: each of
    those is as likely as the others then."""
    tries = [
        'Remember(slot: "done", value: N(0))',
        f'ChooseNumber(min: 1, max: N({len(KINDS)}), random: true, slot: "kind")',
        *(
            f'If(cond: AllOf([Compare(Stored("kind"), Eq, N({n})), {lacks(kind)}]), '
            f'then: [Remember(slot: "done", value: N(1)), PutCounters(kind: "{kind}", on: This)])'
            for n, kind in enumerate(KINDS, 1)
        ),
    ]
    again = f'Process(does: [{", ".join(tries)}], again: Compare(Stored("done"), Eq, N(0)))'
    return [f"If(cond: AnyOf([{', '.join(map(lacks, KINDS))}]), then: [{again}])"]


def saddled(slot: str) -> list[str]:
    return [
        f'Choose(from: [{CREATURE}, Not(Supertype(Legendary)), TappedFor(Saddle, This)], slot: "{slot}")',
        f'Create(token: CopyOf(of: Slot("{slot}")), tapped: true, combat: Attacking(), slot: "{slot} made")',
        f'Delayed(ability: (when: {END_STEP}, body: (effects: [Sacrifice(who: You, what: [Among(Slot("{slot} made"))], count: N(1000))])))',
    ]


def skips(chosen: str, *would: str) -> str:
    rules = ", ".join(f"Replace(would: {w}, does: [Do([])])" for w in would)
    return f'If(cond: Chose("skipped", "{chosen}"), then: [Rules(rules: [{rules}])])'


#: The text, how the event has to begin that it is about, the targets, and what it does.
ALONE: dict[str, tuple[str, list[str], list[str]]] = {
    "search your library for up to five Dragon cards not named ~ that each have different names, reveal them, put them into "
    "your hand, then shuffle": (
        "",
        [],
        [
            'Search(what: [Subtype("Dragon"), Not(Named("Tiamat"))], max: N(5), together: [DifferentNames], reveal: true, '
            'slot: "it")',
            'Move(what: Slot("it"), to: Hand)',
            "Shuffle()",
        ],
    ),
    "choose any number of target creatures with equal toughness. Destroy the chosen creatures": (
        "",
        [f"(what: [{CREATURE}], min: N(0), max: N(1000), together: [Same(Toughness)])"],
        ["Destroy(Target(0))"],
    ),
    "exile all creatures. Each player creates a 0/0 green and blue Fractal creature token and puts a number of +1/+1 "
    "counters on it equal to the total power of creatures they controlled that were exiled this way": (
        "",
        [],
        [
            f'Note(what: All([{CREATURE}]), slot: "gone")',
            'Move(what: Slot("gone"), to: Exile)',
            'ThisWay("gone")',
            # All of them at once. [CR 101.4]
            'Create(who: Players, token: New(colors: [Green, Blue], types: [Creature], subtypes: ["Fractal"], power: N(0), '
            'toughness: N(0)), slot: "made")',
            'ForEach(what: Players, slot: "p", do: ['
            'PutCounters(kind: "+1/+1", count: Power(Those(Slot("gone"), [ControlledBy(Slot("p"))])), '
            'on: Those(Slot("made"), [ControlledBy(Slot("p"))]))])',
        ],
    ),
    "create a 0/0 green Ooze creature token with trample. Put X +1/+1 counters on it, where X is two plus the total number of "
    "cards you own in exile and in your graveyard that are Oozes or are named ~": (
        "",
        [],
        [
            'Create(token: New(colors: [Green], types: [Creature], subtypes: ["Ooze"], power: N(0), toughness: N(0), '
            'abilities: [Keyword(Trample)]), slot: "made")',
            'PutCounters(kind: "+1/+1", count: Sum([N(2), '
            + ", ".join(
                f"Count(All([In({zone}), OwnedBy(You), "
                'OneOf([Subtype("Ooze"), Named("Slime Against Humanity")])]))'
                for zone in ("Exile", "Graveyard")
            )
            + ']), on: Slot("made"))',
        ],
    ),
    "look at the top nine cards of target opponent's library, exile two of them face down, then put the rest on the bottom of "
    "their library in a random order. You may play the exiled cards for as long as they remain exiled. Mana of any type can be "
    "spent to cast spells this way": (
        "",
        ["(what: [Opponent])"],
        [
            look("N(9)", "Target(0)"),
            'Choose(from: [In(Library), Among(Slot("top"))], min: N(2), max: N(2), slot: "two")',
            'Move(what: Slot("two"), to: Exile, face_down: (), slot: "it")',
            'Move(what: Those(Slot("top"), [In(Library)]), to: Library, bottom: true, random: true)',
            'Rules(rules: [MayPlay(what: Slot("it")), '
            'AnyMana(of: Some(Spells(cast_by: Some(You), what: [Among(Slot("it"))])))], until: Forever)',
        ],
    ),
    "tap all creatures target player controls. You may pay any amount of {E}. If you do, choose up to that many creatures "
    "tapped this way. Put a stun counter on each of them": (
        "",
        ["(what: [Player])"],
        [
            f'Note(what: All([{CREATURE}, Untapped, ControlledBy(Target(0))]), slot: "tapped")',
            'Tap(Slot("tapped"))',
            'MayPay(cost: [Energy(X)], choose_x: true, then: [Choose(from: [Among(Slot("tapped"))], min: N(0), max: X, '
            'slot: "few"), PutCounters(kind: "stun", on: Slot("few"))])',
        ],
    ),
    "its controller chooses target permanent another player controls that shares a card type with it. Exchange control of those "
    "permanents": (
        "Moves(",
        [
            "(what: [Not(ControlledBy(Controller(Triggering))), SharesCardType(Triggering)], by: Controller(Triggering))"
        ],
        ["ExchangeControl(what: Each([Triggering, Target(0)]))"],
    ),
    "you choose target creature an opponent controls, and that opponent chooses target creature. Flip a coin. If you win the "
    "flip, destroy the creature you chose. If you lose the flip, destroy the creature your opponent chose": (
        "",
        [
            f"(what: [{CREATURE}, ControlledBy(Opponents)])",
            f"(what: [{CREATURE}], by: Controller(Target(0)))",
        ],
        [
            'FlipCoin(slot: "flip")',
            'If(cond: Compare(Stored("flip"), Ge, N(1)), then: [Destroy(Target(0))], or_else: [Destroy(Target(1))])',
        ],
    ),
    "choose a kind of counter at random that ~ doesn't have on it from among flying, first strike, deathtouch, hexproof, "
    "lifelink, menace, reach, trample, vigilance, and +1/+1. Put a counter of that kind on ~": (
        "",
        [],
        any_kind_it_lacks(),
    ),
    "choose a nonlegendary creature that saddled it this turn and create a tapped and attacking token that's a copy of it. "
    "Sacrifice that token at the beginning of the next end step. Repeat this process once": (
        "Attacks(",
        [],
        [*saddled("first"), *saddled("second")],
    ),
    "destroy all creatures. If this spell's additional cost was paid, exile a card from an opponent's graveyard. Then search "
    "its owner's graveyard, hand, and library for any number of cards with that name and exile them. That player shuffles, "
    "then draws a card for each card exiled from their hand this way": (
        "",
        [],
        [
            f"Destroy(All([{CREATURE}]))",
            'If(cond: Paid("extra"), then: [Choose(from: [In(Graveyard), OwnedBy(Opponents)], slot: "one"), '
            'Note(what: Owner(Slot("one")), slot: "whose"), Move(what: Slot("one"), to: Exile), '
            'Search(of: Slot("whose"), zones: [Graveyard, Hand, Library], what: [NameOf(Slot("one"))], max: N(1000), up_to: true, '
            'slot: "them"), Remember(slot: "held", value: Count(Those(Slot("them"), [In(Hand)]))), '
            'Move(what: Slot("them"), to: Exile), Shuffle(who: Slot("whose")), '
            'Draw(who: Slot("whose"), count: Stored("held"))])',
        ],
    ),
    "return target Aura or Equipment card from your graveyard to the battlefield attached to a creature you control": (
        "",
        ['(what: [In(Graveyard), OwnedBy(You), OneOf([Subtype("Aura"), Subtype("Equipment")])])'],
        [
            f'Choose(from: [{CREATURE}, ControlledBy(You), HostFor(Target(0))], slot: "host")',
            # Without one, an Aura stays where it is. [CR 303.4g]
            'If(cond: Is(Slot("host"), []), then: [Move(what: Target(0), to: Battlefield, attached: Slot("host"))], '
            'or_else: [Move(what: Those(Target(0), [Not(Subtype("Aura"))]), to: Battlefield)])',
        ],
    ),
    "~ deals 3 damage to each opponent. You may exile this spell and four cards named ~ from your graveyard. If you do, search your "
    "library for a Dragon creature card, put it onto the battlefield, then shuffle": (
        "",
        [],
        [
            "Damage(to: Opponents, amount: N(3))",
            'MayPay(cost: [Exile(what: [In(Graveyard), OwnedBy(You), Named("Dragon\'s Approach")], count: N(4))], '
            'then: [Move(what: This, to: Exile), Search(what: [Subtype("Dragon"), Type(Creature)], slot: "it"), '
            'Move(what: Slot("it"), to: Battlefield), Shuffle()])',
        ],
    ),
    "return target nonland permanent and each other nonland permanent with the same mana value as that permanent to their "
    "owners' hands": (
        "",
        ["(what: [Not(Type(Land))])"],
        [
            "Move(what: Each([Target(0), All([Not(Type(Land)), ManaValue(Eq, ManaValue(Target(0)))])]), to: Hand)"
        ],
    ),
    "search that player's library for a card, then that player chooses a card name. If you searched for a creature card that "
    "doesn't have that name, you may put it onto the battlefield under your control. Then that player shuffles": (
        "Damage(source: [This]",
        [],
        [
            'Search(of: TriggeringPlayer, slot: "it")',
            'ChooseWord(who: TriggeringPlayer, from: CardNames([]), slot: "name")',
            f'If(cond: Is(Slot("it"), [{CREATURE}, Not(Chosen("name"))]), '
            'then: [May(then: [Move(what: Slot("it"), to: Battlefield, under: You)])])',
            "Shuffle(who: TriggeringPlayer)",
        ],
    ),
    "for each opponent, you mill a card, then return that card from your graveyard to your hand unless that player pays 3 life": (
        "",
        [],
        [
            'ForEach(what: Opponents, slot: "p", do: [Mill(who: You, slot: "it"), '
            'MayPay(who: Slot("p"), cost: [Life(N(3))], then: [], '
            'or_else: [Move(what: Those(Slot("it"), [In(Graveyard)]), to: Hand)])])'
        ],
    ),
    "for each of up to X target creatures, create a red Aura enchantment token named Smoke Blessing attached to that creature. "
    'Those tokens have enchant creature and "When enchanted creature dies, it deals 1 damage to its controller and you create a '
    'Treasure token."': (
        "",
        [f"(what: [{CREATURE}], min: N(0), max: X)"],
        [
            'Create(token: New(name: "Smoke Blessing", colors: [Red], types: [Enchantment], subtypes: ["Aura"], abilities: ['
            f"Enchant([{CREATURE}]), Triggered(when: Moves(what: [Among(Host(This))], from: Battlefield, to: Graveyard), body: "
            "(effects: [Damage(source: Triggering, to: Controller(Triggering), amount: N(1)), "
            "Create(token: Named(Treasure))]))]), attached: Target(0))",
        ],
    ),
    "that player exiles it, then exiles cards from the top of their library until they exile a card that shares a card type "
    "with it. That player may cast that card without paying its mana cost. Then they put all cards exiled with ~ on the bottom "
    "of their library in a random order": (
        "Casts(who: Players",
        [],
        [
            'Move(what: Triggering, to: Exile, slot: "first")',
            'ExileUntil(who: TriggeringPlayer, until: [SharesCardType(Triggering)], slot: "one", all: "all")',
            'CastFree(who: TriggeringPlayer, what: Slot("one"))',
            'Move(what: Those(Each([Slot("first"), Slot("all")]), [In(Exile)]), to: Library, bottom: true, random: true)',
        ],
    ),
    "that player chooses draw step, main phase, or combat phase. The player skips each instance of the chosen step or phase "
    "this turn": (
        "Step(",
        [],
        [
            'ChooseWord(who: TriggeringPlayer, from: Named(["draw step", "main phase", "combat phase"]), slot: "skipped")',
            skips("draw step", "Step(step: Draw, whose: TriggeringPlayer)"),
            skips("main phase", "Phase(phase: Main, whose: TriggeringPlayer)"),
            skips("combat phase", "Phase(phase: Combat, whose: TriggeringPlayer)"),
        ],
    ),
    "choose a color. Target player adds three mana of the chosen color for each artifact sacrificed this way": (
        "",
        ["(what: [Player])"],
        [
            'ChooseWord(from: Any(Color), slot: "color")',
            'AddManaOf(who: Target(0), choices: Chosen("color"), count: Times(3, Count(Slot("sacrificed"))))',
        ],
    ),
}


@rule(
    "(?:[Tt]hen )?("
    + "|".join(
        f"(?i:{said[0]}){re.escape(said[1:])}" for said in sorted(ALONE, key=len, reverse=True)
    )
    + ")"
)
def alone(t: Text, m: re.Match[str]) -> list[str]:
    when, targets, does = ALONE[m[1][0].lower() + m[1][1:]]
    if t.targets or (when and not (t.when or "").startswith(when)):
        raise Refused(m[0])
    announce(t, [x.replace("max: X", f"max: {t.x()}") if "max: X" in x else x for x in targets])
    t.unclear = t.gone = True
    return list(does)


# ---- What an Aura says about what it is attached to, or was ----


@rule(r"enchanted (?:creature|permanent)'s owner shuffles it into their library")
def host_shuffled_away(t: Text, m: re.Match[str]) -> list[str]:
    return ["Move(what: Host(This), to: Library)", "Shuffle(who: Owner(Host(This)))"]


@rule(r"enchanted (?:creature|permanent)'s controller sacrifices it")
def host_sacrificed(t: Text, m: re.Match[str]) -> list[str]:
    return ["Sacrifice(who: Controller(Host(This)), what: [Among(Host(This))])"]
