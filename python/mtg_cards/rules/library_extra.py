"""Cards between zones: still more that one card says."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, line_rule, listing, more, rule
from .choices_lone import Table, any_of, as_said, when
from .choices_single import look, pick
from .choices_solo import token
from .library import first_rule, free_plays
from .library_left import forget
from .library_unique import (
    ALL,
    CREATURE,
    IT,
    LAND,
    MINE,
    NOTHING,
    ONE,
    OPPONENT,
    THEIRS,
    TOP,
    play,
)

ENTERS = "Moves(what: [This], to: Battlefield"
HERS = "TriggeringPlayer"
HOST = "Among(Host(This))"
ENCHANTMENT = "Type(Enchantment)"
AURA = 'Subtype("Aura")'
SPELL = "OneOf([Type(Instant), Type(Sorcery)])"
REST = f"Choose(from: [In(Library), Among({TOP})], min: N(1000), max: N(1000)"
IMPRINTED = 'Linked("exiled")'

#: "If a spell cast this way would be put into a graveyard, exile it instead."
BURIED_THEN = (
    "Replace(would: Move(what: [This], from: Stack, to: Graveyard), zone: Stack, "
    "does: [To(zone: Exile)])"
)


def one_more(slot: str) -> str:
    """This one is remembered with those before it."""
    return f'Note(what: Each([Slot("{slot}"), {IT}]), slot: "{slot}")'


def they_return(what: str) -> list[str]:
    """That player returns one like this to its owner's hand."""
    return [
        f'Choose(who: Target(0), from: [ControlledBy(Target(0)), {what}], slot: "one")',
        f"Move(what: {ONE}, to: Hand)",
    ]


#: "All enchantments you control, all Auras attached to permanents you control, and all Auras
#: attached to attacking creatures your opponents control".
AROUND = (
    f"In(Battlefield), {ENCHANTMENT}, OneOf([ControlledBy(You), AllOf([{AURA}, AttachedTo(["
    f"OneOf([ControlledBy(You), AllOf([{CREATURE}, Attacking, ControlledBy(Opponents)])])])])])"
)

EXTRA: Table = {
    # ---- Hands ----
    "you may have target player reveal their hand. If you do, choose a nonland card from it and exile that card": (
        ENTERS,
        ["(what: [Player])"],
        [
            f"May(then: [Reveal(what: All([{THEIRS}])), "
            f'Choose(from: [{THEIRS}, Not({LAND})], slot: "one"), Move(what: {ONE}, to: Exile)])'
        ],
    ),
    "choose a number greater than 0 and a color. Target opponent reveals their hand. If that opponent reveals exactly the chosen "
    "number of cards of the chosen color, you draw a card": (
        "",
        [OPPONENT],
        [
            # Any number that is greater than their hand comes to the same.
            'ChooseNumber(min: 1, max: Sum([HandSize(Target(0)), N(1)]), slot: "many")',
            'ChooseWord(from: Any(Color), slot: "one")',
            f"Reveal(what: All([{THEIRS}]))",
            when(
                f'Compare(Count(All([{THEIRS}, Chosen("one")])), Eq, Stored("many"))',
                ["Draw(who: You)"],
            ),
        ],
    ),
    "target opponent reveals their hand. That player exiles a card from it, then you exile a card from it. Repeat this process until "
    "all cards in that hand have been exiled. That player returns the cards they exiled this way to their hand and puts the rest "
    "into their graveyard": (
        "",
        [OPPONENT],
        [
            f"Reveal(what: All([{THEIRS}]))",
            NOTHING.format('"all"'),
            NOTHING.format('"mine"'),
            f'Process(does: [Choose(who: Target(0), from: [{THEIRS}], slot: "one"), '
            f'Move(what: {ONE}, to: Exile, slot: "it"), {one_more("all")}, '
            f'Choose(from: [{THEIRS}], slot: "one"), '
            f'Move(what: {ONE}, to: Exile, slot: "it"), {one_more("mine")}], '
            "again: Compare(HandSize(Target(0)), Ge, N(1)))",
            f"Move(what: {ALL}, to: Hand)",
            'Move(what: Slot("mine"), to: Graveyard)',
        ],
    ),
    "you may have it deal 2 damage to another creature you control. If you do, draw a card": (
        ENTERS,
        [],
        [
            f'Choose(from: [{CREATURE}, ControlledBy(You), Other], min: N(0), slot: "one")',
            when(
                f"Compare(Count({ONE}), Ge, N(1))",
                [f"Damage(to: {ONE}, amount: N(2))", "Draw(who: You)"],
            ),
        ],
    ),
    "that player draws an additional card for each growth counter on ~, then ~ deals damage to the player equal to the number of cards "
    "they drew this way": (
        "Step(",
        [],
        [
            f'Draw(who: {HERS}, count: Counters("growth", This), slot: "it")',
            f"Damage(to: {HERS}, amount: Count({IT}))",
        ],
    ),
    "up to one other target creature gets -3/-0 until your next turn. Then draw a card for each creature with power less than 0 on the "
    "battlefield": (
        "Attacks(",
        [f"(what: [{CREATURE}, Other], min: N(0))"],
        [
            "Lasting(what: Target(0), does: [Boost(power: N(-3))], until: NextTurn(You))",
            f"Draw(who: You, count: Count(All([In(Battlefield), {CREATURE}, Power(Lt, N(0))])))",
        ],
    ),
    "counter all other spells. Draw a card for each spell countered this way": (
        "",
        [],
        [
            'Note(what: All([In(Stack), Spell, Other]), slot: "all")',
            f"Counter({ALL})",
            # What can't be countered is a spell still.
            f"Draw(who: You, count: Sum([Count({ALL}), Times(-1, Count(All([In(Stack), Among({ALL})])))]))",
        ],
    ),
    # ---- Libraries ----
    "look at the top eight cards of your library. Exile four of them at random, then put the rest on top of your library in any "
    "order": (
        "",
        [],
        [
            look("N(8)"),
            f'Choose(from: [In(Library), Among({TOP})], random: true, min: N(4), max: N(4), slot: "one")',
            f"Move(what: {ONE}, to: Exile)",
            f'{REST}, ordered: true, slot: "all")',
            f"Arrange({ALL})",
        ],
    ),
    "look at the top four cards of your library. You may exile a creature card from among them. Put the rest on the bottom of your "
    "library in any order. For as long as that card remains exiled, you may cast it. That spell has undaunted": (
        "Attacks(",
        [],
        [
            look("N(4)"),
            pick(CREATURE),
            f'Move(what: {ONE}, to: Exile, slot: "it")',
            f'{REST}, ordered: true, slot: "all")',
            f"Move(what: {ALL}, to: Library, bottom: true)",
            f"Rules(rules: [MayPlay(what: Those({IT}, [Not({LAND})])), "
            f"AsCast(of: Spells(cast_by: You, what: [Among(Now({IT}))]), gain: [Gain([Keyword(Undaunted)])])], "
            "until: Forever)",
        ],
    ),
    "look at the top card of each opponent's library and exile those cards face down": (
        ENTERS,
        [],
        [
            'Note(what: Top(of: Opponents), slot: "top")',
            f"Reveal(what: {TOP}, to: You)",
            f"Move(what: {TOP}, to: Exile, face_down: true)",
        ],
    ),
    "shuffle your library, then exile the top X cards, where X is one plus the number of spells cast this turn. Until end of turn, you "
    "may play lands and cast spells from among cards exiled this way without paying their mana costs": (
        "",
        [],
        [
            "Shuffle()",
            'Move(what: Top(count: Sum([N(1), HowOften(when: Casts(who: Players))])), to: Exile, slot: "it")',
            f"Rules(rules: {listing(free_plays(IT))})",
        ],
    ),
    "put target creature into its owner's library just beneath the top X cards of that library, where X is the number of Plains you "
    "control": (
        ENTERS,
        [f"(what: [{CREATURE}])"],
        [
            'Move(what: Target(0), to: Library, beneath: Some(Count(All([Subtype("Plains"), ControlledBy(You)]))))'
        ],
    ),
    "that player exiles the top four cards of their library. If two or more of those cards have the same name, repeat this process": (
        "Damage(",
        [],
        [
            'Process(does: [Move(what: Top(of: TriggeringOther, count: N(4)), to: Exile, slot: "it")], '
            f"again: Compare(MostOfOneName({IT}), Ge, N(2)))"
        ],
    ),
    "target opponent reveals cards from the top of their library until an artifact card or X cards are revealed, whichever comes first. "
    "If an artifact card is revealed this way, put it onto the battlefield under your control and sacrifice ~. Put the rest of the "
    "revealed cards into that player's graveyard": (
        "",
        [OPPONENT],
        [
            # The first X, and those down to the first artifact: what is in both.
            'Note(what: Top(of: Target(0), count: X), slot: "all")',
            f'Note(what: Those(TopUntil(of: Target(0), what: [Type(Artifact)]), [Among({ALL})]), slot: "top")',
            f"Reveal(what: {TOP})",
            f'Note(what: Those({TOP}, [Type(Artifact)]), slot: "one")',
            when(
                f"Compare(Count({ONE}), Ge, N(1))",
                [
                    f"Move(what: {ONE}, to: Battlefield, under: You)",
                    "Sacrifice(who: You, what: [This])",
                ],
            ),
            f"Move(what: Those({TOP}, [Not(Type(Artifact))]), to: Graveyard)",
        ],
    ),
    # ---- Graveyards and exile ----
    "until end of turn, you may cast instant and sorcery spells from the top of your graveyard. If a spell cast this way would be put "
    "into a graveyard, exile it instead": (
        "",
        [],
        [
            f"Rules(rules: [MayPlayFrom(from: Graveyard, what: [Topmost([]), {SPELL}], "
            f"gains: [Gain([{BURIED_THEN}])])])"
        ],
    ),
    "choose any target, then mill three cards. ~ deals damage to that permanent or player equal to the greatest mana value among the "
    "milled cards": (
        "",
        ["(what: [AnyTarget])"],
        [
            'Mill(who: You, count: N(3), slot: "all")',
            f"Damage(to: Target(0), amount: Highest(ManaValue, {ALL}))",
        ],
    ),
    "each player returns to their hand all cards they own exiled with it": (
        "Moves(what: [This], from: Battlefield",
        [],
        [f"Move(what: Those({IMPRINTED}, [In(Exile)]), to: Hand)"],
    ),
    "choose target creature with mana value 3 or less. If this spell was kicked, instead choose target creature. Exile the chosen "
    "creature, then its controller gains life equal to its mana value": (
        "",
        [f'(what: [{CREATURE}, OneOf([ManaValue(Le, If(Paid("Kicker"), N(1000), N(3)))])])'],
        [
            "Move(what: Target(0), to: Exile)",
            "GainLife(who: Controller(Target(0)), amount: ManaValue(Target(0)))",
        ],
    ),
    # ---- The battlefield ----
    "return to your hand all enchantments you both own and control, all Auras you own attached to permanents you control, and all Auras "
    "you own attached to attacking creatures your opponents control. Then destroy all other enchantments you control, all other Auras "
    "attached to permanents you control, and all other Auras attached to attacking creatures your opponents control": (
        "",
        [],
        [
            f'Note(what: All([{AROUND}, OwnedBy(You)]), slot: "one")',
            f'Note(what: All([{AROUND}, Not(OwnedBy(You))]), slot: "all")',
            f"Move(what: {ONE}, to: Hand)",
            f"Destroy({ALL})",
        ],
    ),
    "return it and ~ to their owners' hands at end of combat": (
        f"Attacks(what: [{HOST}",
        [],
        [
            'Note(what: Each([Triggering, This]), slot: "all")',
            "Delayed(ability: (when: Step(step: EndCombat, whose: Players), body: "
            f"(effects: [Move(what: {ALL}, to: Hand)])))",
        ],
    ),
    "target player returns a creature they control to its owner's hand, then repeats this process for an artifact, an enchantment, and "
    "a land": (
        "",
        ["(what: [Player])"],
        [
            e
            for x in (CREATURE, "Type(Artifact)", ENCHANTMENT, LAND)
            for e in they_return(f"In(Battlefield), {x}")
        ],
    ),
    "create two 2/2 colorless Wizard Soldier creature tokens named Cadet. If this spell was cast from a graveyard, put a +1/+1 counter "
    "on each of them for every three cards in your graveyard": (
        "",
        [],
        [
            "Create(count: N(2), token: "
            + token(2, 2, "", "Wizard Soldier").replace("New(", 'New(name: "Cadet", ')
            + ', slot: "made")',
            when(
                "WasCastFrom(Graveyard)",
                [
                    'PutCounters(kind: "+1/+1", count: Share(of: Count(All([In(Graveyard), OwnedBy(You)])), '
                    'parts: 3), on: Slot("made"))'
                ],
            ),
        ],
    ),
    "for each {U}{U} spent to cast it, draw a card": (
        ENTERS,
        [],
        ["Draw(who: You, count: Half(of: ManaSpent(Blue)))"],
    ),
    "for each {B}{B} spent to cast it, each opponent discards a card": (
        ENTERS,
        [],
        ["Discard(who: Opponents, count: Half(of: ManaSpent(Black)))"],
    ),
    "for each {R}{R} spent to cast it, it gets +1/+0 and gains trample and haste until end of turn": (
        ENTERS,
        [],
        [
            when(
                "Compare(ManaSpent(Red), Ge, N(2))",
                [
                    "Lasting(what: This, does: [Boost(power: Half(of: ManaSpent(Red))), "
                    "Gain([Keyword(Trample), Keyword(Haste)])])"
                ],
            )
        ],
    ),
}


@rule(any_of(EXTRA))
def extra(t: Text, m: re.Match[str]) -> list[str]:
    return as_said(EXTRA, t, m)


@first_rule(
    r"target land gains \"\{T\}: Add ([^\"]+?)\.?\" until this card is cast from exile\. You may cast this card for as long as it remains exiled"
)
def lent_to_a_land(t: Text, m: re.Match[str]) -> list[str]:
    """If it leaves exile in another way, the land keeps the ability. [CR 611.2b]"""
    given = t.clause(f'target land gains "{{T}}: Add {m[1]}" until end of turn')
    if len(given) != 1 or not given[0].startswith("Lasting(") or "until:" in given[0]:
        raise Refused(m[0])
    forget(t)
    return [
        f"{given[0][:-1]}, until: CastFromExile(Now(This)))",
        play("Now(This)", "Forever"),
    ]


# ---- Costs ----


@more("cost", r"Tap two untapped creatures you control that share a creature type")
def two_alike(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    return [
        f"TapUntapped(what: [{CREATURE}], count: N(2), together: [ShareCreatureType])"
    ], "Battlefield"


@more("cost", r"Reveal two cards from your hand that share a color")
def two_of_a_color(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    return [f"Reveal(what: [{MINE}], count: N(2), together: [ShareColor])"], "Battlefield"


@more("cost", r"Exile an instant or sorcery spell you control")
def one_of_my_spells(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    return [f"Exile(what: [In(Stack), Spell, {SPELL}, ControlledBy(You)])"], "Battlefield"


# ---- Which ones ----


@more("filters", r"Aura card with enchant creature")
def enchants_creatures(t: Text, m: re.Match[str]) -> list[str]:
    return [AURA, f"HasExactly(Enchant([{CREATURE}]))"]


@more("filters", r"Spirit, creature with disturb, or enchantment")
def for_an_exorcist(t: Text, m: re.Match[str]) -> list[str]:
    return [f'OneOf([Subtype("Spirit"), AllOf([{CREATURE}, Has(Disturb)]), {ENCHANTMENT}])']


@first_rule(r"put the top card of your library on the bottom of your library")
def next_one(t: Text, m: re.Match[str]) -> list[str]:
    forget(t)
    return ["Move(what: Top(), to: Library, bottom: true)"]


@first_rule(r"return target permanent you both own and control to your hand")
def back_to_me(t: Text, m: re.Match[str]) -> list[str]:
    t.targets.append("(what: [OwnedBy(You), ControlledBy(You)])")
    t.players.append(False)
    forget(t)
    return [f"Move(what: Target({len(t.targets) - 1}), to: Hand)"]


@first_rule(
    r"return up to X target creatures to their owners' hands, where X is one plus the number of cards named ([A-Z][\w' ]+|~) in all graveyards as you cast this spell"
)
def as_many_as_before(t: Text, m: re.Match[str]) -> list[str]:
    """How many targets there are is settled as it is cast. [CR 601.2c]"""
    name = t.cards.name if m[1] == "~" else m[1]
    n = f'Sum([N(1), Count(All([Named("{name}"), In(Graveyard)]))])'
    t.targets.append(f"(what: [{CREATURE}], min: N(0), max: {n})")
    t.players.append(False)
    forget(t)
    return [f"Move(what: Target({len(t.targets) - 1}), to: Hand)"]


# ---- Whole lines ----


@line_rule(
    r"Whenever a player casts a spell that shares a color or mana value with the exiled card, ~ deals (\d+) damage to that player\."
)
def on_ones_mind(p: Parser, m: re.Match[str]) -> list[str]:
    like = f"OneOf([SharesColor({IMPRINTED}), ManaValue(Eq, ManaValue({IMPRINTED}))])"
    return [
        f"Triggered(when: Casts(who: Players, what: [{like}]), "
        # Without a card there is nothing to share.
        f"only_if: Compare(Count({IMPRINTED}), Ge, N(1)), "
        f"body: (effects: [Damage(to: {HERS}, amount: N({m[1]}))]))"
    ]


@line_rule(r"Players can't cast spells with the same name as the exiled card\.")
def that_name_is_out(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Cant(what: Use(Spells(what: [NameOf({IMPRINTED})])))"]


@line_rule(
    r"As long as the top card of your library is a creature card, creatures you control that share a color with that card get \+(\d)/\+(\d)\."
)
def like_the_top_one(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        f"Static(what: [{CREATURE}, ControlledBy(You), SharesColor(Top())], only_if: Is(Top(), [{CREATURE}]), "
        f"does: [Boost(power: N({m[1]}), toughness: N({m[2]}))])"
    ]


@line_rule(r"~ has protection from each of the exiled card's card types\.")
def what_it_swallowed(p: Parser, m: re.Match[str]) -> list[str]:
    kinds = ("Artifact", "Battle", "Creature", "Enchantment", "Instant", "Kindred", "Land",
             "Planeswalker", "Sorcery")  # fmt: skip
    return [
        f"Static(what: [This], only_if: Is({IMPRINTED}, [Type({k})]), "
        f"does: [Gain([Named(word: Protection, what: [Type({k})])])])"
        for k in kinds
    ]


@line_rule(
    r"You may cast ([A-Z]\w+) creature spells from among cards you own exiled with ~\. If you cast a spell this way, that creature enters with a finality counter on it\."
)
def dug_up(p: Parser, m: re.Match[str]) -> list[str]:
    these = f'[Among({IMPRINTED}), OwnedBy(You), {CREATURE}, Subtype("{m[1]}"), Not(Type(Land))]'
    final = 'Replace(would: Enter(), does: [Counters(kind: "finality")])'
    return [f"MayPlayFrom(from: Exile, what: {these}, gains: [Gain([{final}])])"]


@line_rule(
    r"\{2\}\{G\}: Return this card from your graveyard or from exile to the battlefield tapped\."
)
def from_either(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        f'Activated(cost: [Mana("{{2}}{{G}}")], zone: {z}, body: (effects: [Move(what: This, to: Battlefield, tapped: true)]))'
        for z in ("Graveyard", "Exile")
    ]


@line_rule(
    r"Equipped creature has \"\{T\}, Unattach (?:~|[A-Z][\w ]+): It deals 1 damage to any target\. Return (?:~|[A-Z][\w ]+) to its owner's hand\.\""
)
def boomerang(p: Parser, m: re.Match[str]) -> list[str]:
    """The Equipment deals the damage, but the ability is the creature's."""
    ability = (
        "Activated(cost: [Tap, Unattach(Giver)], body: (targets: [(what: [AnyTarget])], effects: ["
        "Damage(source: Giver, to: Target(0), amount: N(1)), Move(what: Giver, to: Hand)]))"
    )
    return [f"Static(what: [{HOST}], does: [Gain([{ability}])])"]
