"""More single cards that are seldom played: what several players choose, cards with the same name, name
stickers, and spells from their whole text."""

from __future__ import annotations

import re

from ..parse import OF_FACE, Parser, Refused, Text, line_rule, rule
from .choices_far import (
    ANY_NUMBER,
    BASIC,
    COLORS,
    HITS,
    KEEP,
    KEPT,
    LAND,
    MY_COMBAT,
    MY_END,
    NONE_KEPT,
    ONE,
    THEIRS,
    THEM,
    as_enters,
    chose,
    modes,
    one_of,
)  # fmt: skip
from .choices_lines import (
    CARDS,
    CREATURE,
    ENTERS,
    HAND,
    IT,
    MINE,
    YARD,
    activated,
    one_more,
    rules,
    some,
    triggered,
)
from .choices_lone import Table, any_of, as_said, when
from .choices_solo import token

ARTIFACT = "Type(Artifact)"
THEY = 'Slot("they")'
ALL = 'Slot("all")'
#: "Starting with you, each player": the others come after you.
YOU_FIRST = ("You", "Opponents")
DIE = "from: Battlefield, to: Graveyard"
FEUD = 'Linked("feud")'
STICKER = 'PutSticker(on: This, kinds: [Name], optional: true, slot: "sticker")'
ADAPTED = (
    "Flying", "FirstStrike", "DoubleStrike", "Deathtouch", "Haste", "Hexproof", "Indestructible", "Lifelink",
    "Menace", "Reach", "Trample", "Vigilance",
)  # fmt: skip


def look(n: str) -> str:
    return f'Note(what: Top(count: {n}), slot: "all"), Reveal(what: {ALL}, to: You)'


def rest_down(random: bool) -> str:
    """What is left of the cards looked at goes under the library."""
    how = ", random: true" if random else ""
    return f"Move(what: Those({ALL}, [In(Library)]), to: Library, bottom: true{how})"


def until_found(what: str, of: str = "You") -> str:
    """Cards are revealed until there is one like this, which is `it`."""
    return (
        f'Note(what: TopUntil(of: {of}, what: [{what}]), slot: "all"), Reveal(what: {ALL}), '
        f'Note(what: Those({ALL}, [{what}]), slot: "it")'
    )


def in_turn(*each: str) -> str:
    """You choose first, and then the others in turn order. [CR 101.4]"""
    return ", ".join(
        f'ForEach(what: {who}, after_you: true, slot: "them", do: [{", ".join(each)}])'
        for who in YOU_FIRST
    )


def of_the_same_name(what: str, there: str) -> str:
    """One card for each of those, and none of them twice."""
    return (
        f'{NONE_KEPT}, ForEach(what: {what}, slot: "one of them", do: ['
        f'Search({there}, NameOf(Slot("one of them")), Not(Among({KEPT}))], slot: "one"), {KEEP}])'
    )


def the_greatest(what: str, who: str, slot: str) -> str:
    return (
        f"Choose(who: {who}, from: [{what}, ControlledBy({who}), "
        f'ManaValue(Eq, Highest(ManaValue, All([{what}, ControlledBy({who})])))], slot: "{slot}")'
    )


def exchanged(what: str) -> str:
    both = 'Each([Slot("own"), Slot("other")])'
    return ", ".join(
        [
            'Note(what: Each([]), slot: "own")',
            'Note(what: Each([]), slot: "other")',
            the_greatest(what, "You", "own"),
            the_greatest(what, "Target(0)", "other"),
            when(some(both, "N(2)"), [f"ExchangeControl(what: {both})"]),
        ]
    )


LINES: dict[str, list[str]] = {
    # Bitter Feud
    "As ~ enters, choose two players.": [
        as_enters('Choose(from: [Player], min: N(2), max: N(2), slot: "feud")', 'Link("feud")')
    ],
    "If a source controlled by one of the chosen players would deal damage to the other chosen player or a permanent that player controls, "
    "that source deals double that damage to that player or permanent instead.": [
        f"Replace(would: Damage(by: [ControlledBy({FEUD})], to: [OneOf([AllOf([Player, Among({FEUD})]), AllOf([Not(Player), ControlledBy({FEUD})])])]), "
        "only_if: AnyOf([Is(TriggeringOther, [Player, Not(Among(Controller(Triggering)))]), "
        "Is(TriggeringOther, [Not(Player), Not(ControlledBy(Controller(Triggering)))])]), does: [Amount(Times(2, TriggeringAmount))])"
    ],
    # Sigardian Zealot
    "At the beginning of combat on your turn, choose any number of creatures with different powers. Each of them gets +X/+X and gains vigilance "
    "until end of turn, where X is ~'s power.": [
        triggered(
            MY_COMBAT,
            f'Choose(from: [{CREATURE}], {ANY_NUMBER}, together: [Different(Power)], slot: "all")',
            f"Lasting(what: {ALL}, does: [Boost(power: Power(This), toughness: Power(This)), Gain([Keyword(Vigilance)])])",
        )
    ],
    # Amber Gristle O'Maul
    "Whenever ~ attacks, you may discard your hand. If you do, draw a card for each player being attacked.": [
        triggered(
            "Attacks(what: [This])",
            f"May(then: [Discard(who: You, these: All([{HAND}])), Draw(who: You, count: Count(Those(WhomAttacked(All([Attacking])), [Player])))])",
        )
    ],
    # Absorbing Man
    "At the beginning of your first main phase, until your next turn, ~ becomes a copy of up to one target artifact, non-Aura enchantment, or "
    "land, except his name is ~, ~ is a legendary 4/4 Human Villain creature in addition to its other types, and ~ has vigilance.": [
        triggered(
            "MainPhase(whose: You, nth: 1)",
            'BecomeCopy(what: This, of: Target(0), except: [Is([Name("Absorbing Man"), Supertypes(add: [Legendary]), '
            'CardTypes(types: [Creature], keep: true), Subtypes(types: ["Human", "Villain"], keep: true), '
            "Base(power: N(4), toughness: N(4)), Gain([Keyword(Vigilance)])])], until: NextTurn(You))",
            targets=f'(what: [OneOf([{ARTIFACT}, AllOf([Type(Enchantment), Not(Subtype("Aura"))]), {LAND}])], min: N(0))',
        )
    ],
    # Jeskai Infiltrator
    "When ~ deals combat damage to a player, exile it and the top card of your library in a face-down pile, shuffle that pile, then manifest "
    "those cards.": [
        triggered(
            HITS,
            'Move(what: Each([This, Top()]), to: Exile, random: true, face_down: (), slot: "it")',
            f"Move(what: {IT}, to: Battlefield, under: You, face_down: (manifest: true))",
        )
    ],
    # Parnesse, the Subtle Brush
    "Whenever you copy a spell, up to one target opponent may also copy that spell. They may choose new targets for that copy.": [
        triggered(
            "Copies(who: You)",
            "May(who: Target(0), then: [Copy(who: Target(0), what: Triggering, new_targets: true)])",
            targets="(what: [Opponent], min: N(0))",
        )
    ],
    # Galion, Elvenking's Butler
    "Whenever ~ attacks, choose up to one other target creature you control. Its base power and toughness become equal to ~'s power and "
    "toughness until end of turn.": [
        triggered(
            "Attacks(what: [This])",
            "Lasting(what: Target(0), does: [Base(power: Power(This), toughness: Toughness(This))])",
            targets=f"(what: [{CREATURE}, Other, {MINE}], min: N(0))",
        )
    ],
    # Sol'Kanar the Tainted
    "At the beginning of your end step, choose one that hasn't been chosen —\n• Draw a card.\n• Each opponent loses 2 life and you gain 2 "
    "life.\n• ~ deals 3 damage to up to one other target creature or planeswalker.\n• Exile ~, then return it to the battlefield under an "
    "opponent's control.": [
        one_of(
            MY_END,
            "(effects: [Draw(who: You)])",
            "(effects: [LoseLife(who: Opponents, amount: N(2)), GainLife(who: You, amount: N(2))])",
            f"(targets: [(what: [OneOf([{CREATURE}, Type(Planeswalker)]), Other], min: N(0))], effects: [Damage(to: Target(0), amount: N(3))])",
            '(effects: [Choose(from: [Opponent], slot: "they"), Move(what: This, to: Exile, slot: "it"), '
            f"Move(what: Those({IT}, [In(Exile)]), to: Battlefield, under: Player({THEY}))])",
            more="fresh: Ever, ",
        )
    ],
    # _____ Bird Gets the Worm
    "When ~ enters, you may put a name sticker on it. You gain X life, where X is the number of unique vowels on that sticker.": [
        triggered(ENTERS, STICKER, 'GainLife(who: You, amount: UniqueVowels("sticker"))')
    ],
    # _____-o-saurus
    "When ~ enters, you may put a name sticker on it. Put a +1/+1 counter on it for each unique vowel on that sticker.": [
        triggered(ENTERS, STICKER, 'PutCounters(kind: "+1/+1", count: UniqueVowels("sticker"), on: This)')
    ],
    # Wizards of the _____
    "When ~ enters, you may put a name sticker on it, then look at the top X cards of your library, where X is the number of unique vowels on "
    "that sticker. Put one of those cards into your hand and the rest on the bottom of your library in any order.": [
        triggered(
            ENTERS,
            STICKER,
            look('UniqueVowels("sticker")'),
            f'Choose(from: [In(Library), Among({ALL})], slot: "it")',
            f"Move(what: {IT}, to: Hand)",
            rest_down(random=False),
        )
    ],
    # Make a _____ Splash and _____ _____ _____ Trespasser
    "When ~ enters, you may put a name sticker on it.": [triggered(ENTERS, STICKER)],
    "Whenever you put a sticker on ~, tap up to X target creatures, where X is the number of u's in name stickers on ~.": [
        triggered(
            "PutsSticker(who: You, on: [This])",
            "Tap(Target(0))",
            targets=f'(what: [{CREATURE}], min: N(0), max: StickerLetters(letters: "u", on: This))',
        )
    ],
    "{3}{U}: ~ gets +1/+0 until end of turn for each name sticker on it. It can't be blocked this turn.": [
        activated(
            'Mana("{3}{U}")',
            "Lasting(what: This, does: [Boost(power: Stickers(kind: Name, on: This))])",
            rules("Cant(what: Block(whom: [This]))"),
        )
    ],
    # Sword-Swallowing Seraph
    "When ~ enters, you may put a name sticker on a nonland permanent you own.": [
        triggered(ENTERS, f"PutSticker(on: All([Not({LAND}), OwnedBy(You)]), kinds: [Name], optional: true)")
    ],
    "{1}{W}, {T}: Put a +1/+1 counter on another target creature with a name sticker on it. Activate only as a sorcery.": [
        activated(
            'Mana("{1}{W}"), Tap',
            'PutCounters(kind: "+1/+1", on: Target(0))',
            targets=f"(what: [{CREATURE}, Other, Stickered(Name)])",
            more="sorcery_speed: true, ",
        )
    ],
    # Robo-Piñata
    "When ~ dies, choose one —\n• You get {TK}{TK}.\n• You may put a sticker on a nonland permanent you own.": [
        one_of(
            f"Moves(what: [This], {DIE})",
            '(effects: [PutCounters(kind: "ticket", count: N(2), on: You)])',
            f"(effects: [PutSticker(on: All([Not({LAND}), OwnedBy(You)]), optional: true)])",
        )
    ],
}  # fmt: skip


@line_rule(r"((?:.|\n)+)")
def whole_line(p: Parser, m: re.Match[str]) -> list[str]:
    if not (does := LINES.get(m[1])):
        raise Refused(m[1])
    p.x_said |= bool(re.search(r"\bX\b", m[1]))
    return does


def sides_kept(parser: Parser, abilities: list[str]) -> list[str]:
    """Who chose war is asked by the other abilities of the card."""
    if 'Linked("war")' not in str(abilities):
        return abilities
    ends = 'slot: "peace")])])])])'
    out = [
        a[:-4] + ', Link("war"), Link("peace")])])' if a.endswith(ends) else a for a in abilities
    ]
    if out == abilities:
        raise Refused("who chose war")
    return out


OF_FACE.append(sides_kept)


def lore(mana: str) -> tuple[str, tuple[str, list[str], list[str]]]:
    """Forgotten Lore and Shrouded Lore."""
    return (
        f"target opponent chooses a card in your graveyard. You may pay {mana}. If you do, repeat this process except that opponent can't "
        "choose a card already chosen for ~. Then put the last chosen card into your hand",
        (
            "",
            ["(what: [Opponent])"],
            [
                NONE_KEPT,
                'Note(what: Each([]), slot: "last")',
                'Process(does: [Note(what: Each([]), slot: "one"), Remember(slot: "again", value: N(0)), '
                f'Choose(who: Target(0), from: [{YARD}, Not(Among({KEPT}))], slot: "one"), '
                + when(some(ONE), [f'Note(what: {ONE}, slot: "last")', KEEP])
                + f', MayPay(cost: [Mana("{mana}")], then: [Remember(slot: "again", value: N(1))])], '
                'again: Compare(Stored("again"), Eq, N(1)))',
                'Move(what: Slot("last"), to: Hand)',
            ],
        ),
    )


def battle(many: str, n: int) -> tuple[str, tuple[str, list[str], list[str]]]:
    """Etched Host Doombringer and Portent Tracker."""
    s = "" if n == 1 else "s"
    return (
        f"choose target battle. If an opponent protects it, remove {many} defense counter{s} from it. Otherwise, put {many} defense "
        f"counter{s} on it",
        (
            "",
            ["(what: [Type(Battle)])"],
            [
                when(
                    "Is(Target(0), [ProtectedBy(Opponents)])",
                    [f'RemoveCounters(kind: "defense", count: N({n}), from: Target(0))'],
                    [f'PutCounters(kind: "defense", count: N({n}), on: Target(0))'],
                )
            ],
        ),
    )


PARTS: Table = {
    # Portent Tracker, Etched Host Doombringer, Forgotten Lore, Shrouded Lore
    **dict([battle("a", 1), battle("three", 3), lore("{G}"), lore("{B}")]),
    # Auditore Ambush
    "target player searches their library and/or graveyard for a card named Ezio, Blade of Vengeance, reveals it, and puts it into their hand. "
    "If they search their library this way, they shuffle": (
        "",
        ["(what: [Player])"],
        [
            'Search(who: Target(0), zones: [Graveyard, Library], what: [Named("Ezio, Blade of Vengeance")], reveal: true, slot: "it")',
            f"Move(what: {IT}, to: Hand)",
            "Shuffle(who: Target(0))",
        ],
    ),
    # Feral Encounter
    "look at the top five cards of your library. You may exile a creature card from among them. Put the rest on the bottom of your library in a "
    "random order. You may cast the exiled card this turn. At the beginning of the next combat phase this turn, target creature you control "
    "deals damage equal to its power to up to one target creature you don't control": (
        "",
        [],
        [
            look("N(5)"),
            f'Choose(from: [In(Library), Among({ALL}), {CREATURE}], min: N(0), slot: "one")',
            f'Move(what: {ONE}, to: Exile, slot: "it")',
            rest_down(random=True),
            rules(f"MayPlay(what: Those({IT}, [Not({LAND})]))"),
            "Delayed(this_turn: true, next: true, ability: (when: Step(step: BeginCombat, whose: Players), body: (targets: ["
            f"(what: [{CREATURE}, {MINE}]), (what: [{CREATURE}, Not({MINE})], min: N(0))], effects: ["
            "Damage(source: Target(0), to: Target(1), amount: Power(Target(0)))])))",
        ],
    ),
    # Mitotic Manipulation
    "look at the top seven cards of your library. You may put one of those cards onto the battlefield if it has the same name as a permanent. "
    "Put the rest on the bottom of your library in any order": (
        "",
        [],
        [
            look("N(7)"),
            f'Choose(from: [In(Library), Among({ALL}), Not({CARDS}), NameOf(All([]))], min: N(0), slot: "it")',
            f"Move(what: {IT}, to: Battlefield)",
            rest_down(random=False),
        ],
    ),
    # Declaration in Stone
    "exile target creature and all other creatures its controller controls with the same name as that creature. That player investigates for each "
    "nontoken creature exiled this way": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            'Note(what: Controller(Target(0)), slot: "they")',
            f"Move(what: Each([Target(0), All([{CREATURE}, ControlledBy({THEY}), NameOf(Target(0))])]), to: Exile)",
            'ThisWay("gone")',
            'Remember(slot: "n", value: Count(Those(Slot("gone"), [Not(Token)])))',
            when('Compare(Stored("n"), Ge, N(1))', [f'Act(act: Investigate, who: {THEY}, count: Stored("n"))']),
        ],
    ),
    # Legion's End
    "exile target creature an opponent controls with mana value 2 or less and all other creatures that player controls with the same name as that "
    "creature. Then that player reveals their hand and exiles all cards with that name from their hand and graveyard": (
        "",
        [f"(what: [{CREATURE}, {THEIRS}, ManaValue(Le, N(2))])"],
        [
            'Note(what: Controller(Target(0)), slot: "they")',
            f"Move(what: Each([Target(0), All([{CREATURE}, ControlledBy({THEY}), NameOf(Target(0))])]), to: Exile)",
            f"Reveal(what: All([In(Hand), OwnedBy({THEY})]))",
            f"Move(what: Each([All([In(Hand), OwnedBy({THEY}), NameOf(Target(0))]), All([In(Graveyard), OwnedBy({THEY}), NameOf(Target(0))])]), to: Exile)",
        ],
    ),
    # Trial of Agony
    "choose two target creatures controlled by the same opponent. That player chooses one of those creatures. ~ deals 5 damage to that creature, "
    "and the other can't block this turn": (
        "",
        [f"(what: [{CREATURE}, {THEIRS}], min: N(2), max: N(2), together: [SamePlayer])"],
        [
            'Choose(who: Controller(Target(0)), from: [Among(Target(0))], slot: "it")',
            f"Damage(to: {IT}, amount: N(5))",
            rules(f"Cant(what: Block(what: [Among(Target(0)), Not(Among({IT}))]))"),
        ],
    ),
    # Stolen Uniform
    "choose target creature you control and target Equipment. Gain control of that Equipment until end of turn. Attach it to the chosen creature. "
    "When you lose control of that Equipment this turn, if it's attached to a creature you control, unattach it": (
        "",
        [f"(what: [{CREATURE}, {MINE}])", '(what: [Subtype("Equipment")])'],
        [
            'Note(what: Target(1), slot: "it")',
            "Lasting(what: Target(1), does: [Control(You)])",
            "Attach(what: Target(1), to: Target(0))",
            # The control ends as "this turn" does, and still this happens.
            f"Delayed(next: true, until: NextStep(Upkeep), ability: (when: LosesControl(who: You, what: [Among({IT})]), "
            f"only_if: Is({IT}, [AttachedTo([{CREATURE}, {MINE}])]), body: (effects: [Unattach({IT})])))",
        ],
    ),
    # Standardize
    "choose a creature type other than Wall. Each creature becomes that type until end of turn": (
        "",
        [],
        [
            'ChooseWord(from: Any(CreatureType), except: [Subtype("Wall")], slot: "type")',
            f'Lasting(what: All([{CREATURE}]), does: [ChosenType(slot: "type")])',
        ],
    ),
    # Expose the Culprit
    "exile any number of face-up creatures you control with disguise in a face-down pile, shuffle that pile, then cloak them": (
        "",
        [],
        [
            f'Choose(from: [{CREATURE}, {MINE}, Not(FaceDown), Has(Disguise)], {ANY_NUMBER}, slot: "all")',
            f'Move(what: {ALL}, to: Exile, random: true, face_down: (), slot: "it")',
            f"Move(what: {IT}, to: Battlefield, under: You, face_down: (cloak: true))",
        ],
    ),
    # Order of Succession
    "choose left or right. Starting with you and proceeding in the chosen direction, each player chooses a creature controlled by the next player "
    "in that direction. Each player gains control of the creature they chose": (
        "",
        [],
        [
            'ChooseWord(from: Named(["left", "right"]), slot: "way")',
            NONE_KEPT,
            'Note(what: You, slot: "them")',
            'Process(does: [Note(what: Each([]), slot: "one"), '
            f'Choose(who: {THEM}, from: [{CREATURE}, ControlledBy(Toward("way", {THEM}))], slot: "one"), {KEEP}, '
            f'Note(what: Toward("way", {THEM}), slot: "them")], again: Is({THEM}, [Player, Not(Among(You))]))',
            # Whoever is before its controller has chosen it.
            chose(
                "way",
                *(
                    (
                        way,
                        f'ForEach(what: {KEPT}, slot: "one of them", do: [Lasting(what: Slot("one of them"), '
                        f'does: [Control({before}(Controller(Slot("one of them"))))], until: Forever)])',
                    )
                    for way, before in (("left", "RightOf"), ("right", "LeftOf"))
                ),
            ),
        ],
    ),
    # Discover the Impossible
    "look at the top five cards of your library. Exile one of them face down and put the rest on the bottom of your library in a random order. You "
    "may cast the exiled card without paying its mana cost if it's an instant spell with mana value 2 or less. If you don't, put that card into "
    "your hand": (
        "",
        [],
        [
            look("N(5)"),
            f'Choose(from: [In(Library), Among({ALL})], slot: "one")',
            f'Move(what: {ONE}, to: Exile, face_down: (), slot: "it")',
            rest_down(random=True),
            f"CastFree(what: {IT}, only: [Type(Instant), ManaValue(Le, N(2))])",
            f"Move(what: Those({IT}, [In(Exile)]), to: Hand)",
        ],
    ),
    # Celestial Judgment
    "for each different power among creatures on the battlefield, choose a creature with that power. Destroy each creature not chosen this way": (
        "",
        [],
        [
            f"Choose(from: [{CREATURE}], min: Different(Power, All([{CREATURE}])), max: Different(Power, All([{CREATURE}])), "
            f'together: [Different(Power)], slot: "kept")',
            f"Destroy(All([{CREATURE}, Not(Among({KEPT}))]))",
        ],
    ),
    # Vision Charm
    "choose a land type and a basic land type. Each land of the first chosen type becomes the second chosen type until end of turn": (
        "",
        [],
        [
            'ChooseWord(from: Any(LandType), slot: "first")',
            'ChooseWord(from: Any(BasicLandType), slot: "second")',
            f'Lasting(what: All([{LAND}, Chosen("first")]), does: [ChosenType(slot: "second")])',
        ],
    ),
    # Doubling Chant
    "for each creature you control, you may search your library for a creature card with the same name as that creature. Put those cards onto the "
    "battlefield, then shuffle": (
        "",
        [],
        [of_the_same_name(f"All([{CREATURE}, {MINE}])", f"what: [{CREATURE}"), f"Move(what: {KEPT}, to: Battlefield)", "Shuffle()"],
    ),
    # Clarion Ultimatum
    "choose five permanents you control. For each of those permanents, you may search your library for a card with the same name as that permanent. "
    "Put those cards onto the battlefield tapped, then shuffle": (
        "",
        [],
        [
            f'Choose(from: [{MINE}], min: N(5), max: N(5), slot: "five")',
            of_the_same_name('Slot("five")', f"what: [Not({CARDS})"),
            f"Move(what: {KEPT}, to: Battlefield, tapped: true)",
            "Shuffle()",
        ],
    ),
    # Dichotomancy
    "for each tapped nonland permanent target opponent controls, search that player's library for a card with the same name as that permanent. Put "
    "those cards onto the battlefield under your control, then that player shuffles": (
        "",
        ["(what: [Opponent])"],
        [
            of_the_same_name(f"All([Tapped, Not({LAND}), ControlledBy(Target(0))])", f"of: Target(0), what: [Not({CARDS})"),
            f"Move(what: {KEPT}, to: Battlefield, under: You)",
            "Shuffle(who: Target(0))",
        ],
    ),
    # Fortunate Few
    "choose a nonland permanent you don't control, then each other player chooses a nonland permanent they don't control that hasn't been chosen "
    "this way. Destroy all other nonland permanents": (
        "",
        [],
        [
            NONE_KEPT,
            in_turn(f'Choose(who: {THEM}, from: [Not({LAND}), Not(ControlledBy({THEM})), Not(Among({KEPT}))], slot: "one")', KEEP),
            f"Destroy(All([Not({LAND}), Not(Among({KEPT}))]))",
        ],
    ),
    # Sift Through Sands
    "if you've cast a spell named Peer Through Depths and a spell named Reach Through Mists this turn, you may search your library for a card named "
    "The Unspeakable, put it onto the battlefield, then shuffle": (
        "",
        [],
        [
            when(
                'AllOf([Happened(when: Casts(who: You, what: [Named("Peer Through Depths")])), '
                'Happened(when: Casts(who: You, what: [Named("Reach Through Mists")]))])',
                [
                    'May(then: [Search(what: [Named("The Unspeakable")], slot: "it"), '
                    f"Move(what: {IT}, to: Battlefield), Shuffle()])"
                ],
            )
        ],
    ),
    # Kaboom!
    "choose any number of target players or planeswalkers. For each of them, reveal cards from the top of your library until you reveal a nonland "
    "card, ~ deals damage equal to that card's mana value to that player or planeswalker, then you put the revealed cards on the bottom of your "
    "library in any order": (
        "",
        [f"(what: [OneOf([Player, Type(Planeswalker)])], {ANY_NUMBER})"],
        [
            f'ForEach(what: Target(0), slot: "one", do: [{until_found(f"Not({LAND})")}, '
            f"Damage(to: {ONE}, amount: ManaValue({IT})), {rest_down(random=False)}])"
        ],
    ),
    # Extirpate
    "choose target card in a graveyard other than a basic land card. Search its owner's graveyard, hand, and library for all cards with the same "
    "name as that card and exile them. Then that player shuffles": (
        "",
        [f"(what: [In(Graveyard), Not(AllOf([{BASIC}]))])"],
        [
            'Note(what: Owner(Target(0)), slot: "they")',
            # Those that everybody can see have to be found.
            f'Note(what: All([In(Graveyard), OwnedBy({THEY}), NameOf(Target(0))]), slot: "all")',
            f"Search(of: {THEY}, zones: [Library, Graveyard, Hand], what: [NameOf(Target(0))], max: N(999), slot: \"it\")",
            f"Move(what: Each([{ALL}, {IT}]), to: Exile)",
            f"Shuffle(who: {THEY})",
        ],
    ),
    # Brilliance Unleashed
    "choose target artifact card in your graveyard. Return it to the battlefield if it's an artifact creature card. Otherwise, return it to the "
    "battlefield and it's a 3/3 Robot artifact creature with flying": (
        "",
        [f"(what: [{YARD}, {ARTIFACT}])"],
        [
            when(
                f"Is(Target(0), [{CREATURE}])",
                ["Move(what: Target(0), to: Battlefield)"],
                [
                    # [CR 205.1b]
                    "Move(what: Target(0), to: Battlefield, being: [CardTypes(types: [Artifact, Creature], keep: true), "
                    'Subtypes(types: ["Robot"], keep: true), Base(power: N(3), toughness: N(3)), Gain([Keyword(Flying)])])'
                ],
            )
        ],
    ),
    # Nissa's Judgment
    "choose up to one target creature an opponent controls. Each creature you control with a +1/+1 counter on it deals damage equal to its power to "
    "that creature": (
        "also",
        [f"(what: [{CREATURE}, {THEIRS}], min: N(0))"],
        [f'Damage(source: All([{CREATURE}, {MINE}, HasCounter("+1/+1")]), to: Target(@0), amount: Power(Slot("source")))'],
    ),
    # Natural Balance
    "each player who controls six or more lands chooses five lands they control and sacrifices the rest. Each player who controls four or fewer "
    "lands may search their library for up to X basic land cards and put them onto the battlefield, where X is five minus the number of lands "
    "they control. Then each player who searched their library this way shuffles": (
        "",
        [],
        [
            f'Note(what: All([Player, Controls([{LAND}], Ge, N(6))]), slot: "many")',
            NONE_KEPT,
            f'ForEach(what: Slot("many"), slot: "them", do: [Choose(who: {THEM}, from: [{LAND}, ControlledBy({THEM})], min: N(5), max: N(5), slot: "one"), {KEEP}])',
            f'Sacrifice(who: Slot("many"), what: [{LAND}, Not(Among({KEPT}))], count: N(1000))',
            NONE_KEPT,
            'Note(what: Each([]), slot: "searched")',
            f'ForEach(what: All([Player, Controls([{LAND}], Le, N(4))]), slot: "them", do: ['
            'Note(what: Each([]), slot: "one"), Note(what: Each([]), slot: "who"), '
            f'Search(who: {THEM}, optional: "who", what: [{BASIC}], max: Sum([N(5), Times(-1, Count(All([{LAND}, ControlledBy({THEM})])))]), slot: "one"), '
            f'{KEEP}, {one_more("searched", "Slot(\"who\")")}])',
            f"Move(what: {KEPT}, to: Battlefield, under: Owner)",
            'Shuffle(who: Slot("searched"))',
        ],
    ),
    # Soul Search
    "target opponent reveals their hand. You choose a nonland card from it. Exile that card. If the card's mana value is 1 or less, create a 1/1 "
    "white and black Spirit creature token with flying": (
        "",
        ["(what: [Opponent])"],
        [
            "Reveal(what: All([In(Hand), OwnedBy(Target(0))]))",
            f'Choose(from: [In(Hand), OwnedBy(Target(0)), Not({LAND})], slot: "one")',
            f'Move(what: {ONE}, to: Exile, slot: "it")',
            when(
                some(f"Those({IT}, [ManaValue(Le, N(1))])"),
                [f"Create(token: {token(1, 1, 'White, Black', 'Spirit', 'Keyword(Flying)')})"],
            ),
        ],
    ),
    # Void
    "choose a number. Destroy all artifacts and creatures with mana value equal to that number. Then target player reveals their hand and discards "
    "all nonland cards with mana value equal to the number": (
        "",
        ["(what: [Player])"],
        [
            'ChooseNumber(max: N(1000000), slot: "n")',
            f'Destroy(All([OneOf([{ARTIFACT}, {CREATURE}]), ManaValue(Eq, Stored("n"))]))',
            "Reveal(what: All([In(Hand), OwnedBy(Target(0))]))",
            f'Discard(who: Target(0), these: All([In(Hand), OwnedBy(Target(0)), Not({LAND}), ManaValue(Eq, Stored("n"))]))',
        ],
    ),
    # Expel the Unworthy
    "choose target creature with mana value 3 or less. If this spell was kicked, instead choose target creature. Exile the chosen creature, then "
    "its controller gains life equal to its mana value": (
        "",
        [
            f'(what: [{CREATURE}, ManaValue(Le, N(3))], min: If(Paid("Kicker"), N(0), N(1)), max: If(Paid("Kicker"), N(0), N(1)))',
            f'(what: [{CREATURE}], min: If(Paid("Kicker"), N(1), N(0)), max: If(Paid("Kicker"), N(1), N(0)))',
        ],
        [
            'Note(what: Each([Target(0), Target(1)]), slot: "it")',
            f'Remember(slot: "n", value: ManaValue({IT}))',
            f'Note(what: Controller({IT}), slot: "they")',
            f"Move(what: {IT}, to: Exile)",
            f'GainLife(who: {THEY}, amount: Stored("n"))',
        ],
    ),
    # Tariff
    "each player sacrifices the creature they control with the greatest mana value unless they pay that creature's mana cost. If two or more "
    "creatures a player controls are tied for greatest, that player chooses one": (
        "",
        [],
        [
            NONE_KEPT,
            f'ForEach(what: All([Player, Controls([{CREATURE}], Ge, N(1))]), slot: "them", do: [{the_greatest(CREATURE, THEM, "one")}, '
            f"MayPay(who: {THEM}, cost: [ManaCostOf(of: {ONE})], or_else: [{KEEP}])])",
            f"Sacrifice(who: Players, what: [Among({KEPT})], count: N(1000))",
        ],
    ),
    # Juxtapose
    "you and target player exchange control of the creature you each control with the greatest mana value. Then exchange control of artifacts the "
    "same way. If two or more permanents a player controls are tied for greatest, their controller chooses one of them": (
        "",
        ["(what: [Player])"],
        [exchanged(CREATURE), exchanged(ARTIFACT)],
    ),
    # Mythos of Vadrok
    "~ deals 5 damage divided as you choose among any number of target creatures and/or planeswalkers. If {W}{U} was spent to cast this spell, "
    "until your next turn, those permanents can't attack or block and their activated abilities can't be activated": (
        "",
        [f"(what: [OneOf([{CREATURE}, Type(Planeswalker)])], min: N(0), max: N(5), divide: N(5))"],
        [
            "Damage(to: Target(0), amount: Divided)",
            when(
                "AllOf([Compare(ManaSpent(White), Ge, N(1)), Compare(ManaSpent(Blue), Ge, N(1))])",
                [
                    rules(
                        "Cant(what: Attack(what: [Among(Target(0))]))",
                        "Cant(what: Block(what: [Among(Target(0))]))",
                        "Cant(what: Use(Abilities(of: [Among(Target(0))])))",
                        more=", until: NextTurn(You)",
                    )
                ],
            ),
        ],
    ),
    # Gaze of Pain
    "until end of turn, whenever a creature you control attacks and isn't blocked, you may choose to have it deal damage equal to its power to a "
    "target creature. If you do, it assigns no combat damage this turn": (
        "",
        [],
        [
            f"Delayed(this_turn: true, ability: (when: Unblocked(what: [{CREATURE}, {MINE}]), body: (targets: [(what: [{CREATURE}])], effects: ["
            "May(then: [Damage(source: Triggering, to: Target(0), amount: Power(Triggering)), "
            f"{rules('Cant(what: AssignCombatDamage([Among(Triggering)]))')}])])))"
        ],
    ),
    # Noxious Vapors
    "each player reveals their hand, chooses one card of each color from it, then discards all other nonland cards": (
        "",
        [],
        [
            "Reveal(what: All([In(Hand)]))",
            NONE_KEPT,
            'ForEach(what: Players, slot: "them", do: ['
            + ", ".join(
                f'Choose(who: {THEM}, from: [In(Hand), OwnedBy({THEM}), Color({c})], slot: "one"), {KEEP}' for c in COLORS
            )
            + "])",
            f"Discard(who: Players, these: All([In(Hand), Not({LAND}), Not(Among({KEPT}))]))",
        ],
    ),
    # Selective Adaptation
    "reveal the top seven cards of your library. Choose from among them a card with flying, a card with first strike, and so on for double strike, "
    "deathtouch, haste, hexproof, indestructible, lifelink, menace, reach, trample, and vigilance. Put one of the chosen cards onto the "
    "battlefield, the other chosen cards into your hand, and the rest into your graveyard": (
        "",
        [],
        [
            f'Note(what: Top(count: N(7)), slot: "all"), Reveal(what: {ALL})',
            NONE_KEPT,
            *(f'Choose(from: [In(Library), Among({ALL}), Has({k})], slot: "one"), {KEEP}' for k in ADAPTED),
            f'Choose(from: [In(Library), Among({KEPT})], slot: "it")',
            f"Move(what: {IT}, to: Battlefield)",
            f"Move(what: Those({KEPT}, [In(Library)]), to: Hand)",
            f"Move(what: Those({ALL}, [In(Library)]), to: Graveyard)",
        ],
    ),
    # Heretic's Punishment
    "choose any target, then mill three cards. ~ deals damage to that permanent or player equal to the greatest mana value among the milled "
    "cards": (
        "",
        ["(what: [AnyTarget])"],
        ['Mill(who: You, count: N(3), slot: "gone")', 'Damage(to: Target(0), amount: Highest(ManaValue, Slot("gone")))'],
    ),
    # Deadly Complication
    "put a +1/+1 counter on target suspected creature you control. You may have it become no longer suspected": (
        "",
        [f"(what: [{CREATURE}, {MINE}, Designated(Suspected)])"],
        ['PutCounters(kind: "+1/+1", on: Target(0))', "May(then: [NoLonger(what: Target(0), is: Suspected)])"],
    ),
    # Dubious Challenge
    "look at the top ten cards of your library, exile up to two creature cards from among them, then shuffle. Target opponent may choose one of the "
    "exiled cards and put it onto the battlefield under their control. Put the rest onto the battlefield under your control": (
        "",
        ["(what: [Opponent])"],
        [
            look("N(10)"),
            f'Choose(from: [In(Library), Among({ALL}), {CREATURE}], min: N(0), max: N(2), slot: "two")',
            'Move(what: Slot("two"), to: Exile, slot: "it")',
            "Shuffle()",
            f'Choose(who: Target(0), from: [In(Exile), Among({IT})], min: N(0), slot: "one")',
            f"Move(what: {ONE}, to: Battlefield, under: Player(Target(0)))",
            f"Move(what: Those({IT}, [In(Exile)]), to: Battlefield, under: You)",
        ],
    ),
    # Coax from the Blind Eternities
    "you may reveal an Eldrazi card you own from outside the game or choose a face-up Eldrazi card you own in exile. Put that card into your "
    "hand": (
        "",
        [],
        [
            'Choose(from: [OneOf([In(Outside), AllOf([In(Exile), Not(FaceDown)])]), OwnedBy(You), Subtype("Eldrazi")], min: N(0), slot: "it")',
            f"Reveal(what: {IT})",
            f"Move(what: {IT}, to: Hand)",
        ],
    ),
    # Extrapolate the Impossible
    "you may reveal exactly two cards you own with different names from outside the game. An opponent chooses one of them. You put that card into "
    "your hand": (
        "",
        [],
        [
            when(
                "Compare(DifferentNames(All([In(Outside), OwnedBy(You)])), Ge, N(2))",
                [
                    'May(then: [Choose(from: [In(Outside), OwnedBy(You)], min: N(2), max: N(2), together: [DifferentNames], slot: "all"), '
                    f'Reveal(what: {ALL}), Choose(from: [Opponent], slot: "they"), '
                    f'Choose(who: {THEY}, from: [In(Outside), Among({ALL})], slot: "it"), Move(what: {IT}, to: Hand)])'
                ],
            )
        ],
    ),
    # Blinding Beam
    "creatures don't untap during target player's next untap step": (
        "",
        ["(what: [Player])"],
        [
            f"Rules(rules: [Cant(what: UntapInStep([{CREATURE}]), only_if: TurnOf(Target(0)))], until: AfterUntap(Target(0)))"
        ],
    ),
    # Rivals' Duel
    "choose two target creatures that share no creature types. Those creatures fight each other": (
        "",
        [f"(what: [{CREATURE}])", f"(what: [{CREATURE}, Not(Among(Target(0))), Not(SharesCreatureType(Target(0)))])"],
        ["Fight(Target(0), Target(1))"],
    ),
    # Grenzo's Rebuttal
    "create a 4/4 red Ogre creature token. Starting with you, each player chooses an artifact, a creature, and a land from among the permanents "
    "controlled by the player to their left. Destroy each permanent chosen this way": (
        "",
        [],
        [
            f"Create(token: {token(4, 4, 'Red', 'Ogre')})",
            NONE_KEPT,
            in_turn(
                *(
                    f'Choose(who: {THEM}, from: [{what}, ControlledBy(LeftOf({THEM}))], slot: "one"), {KEEP}'
                    for what in (ARTIFACT, CREATURE, LAND)
                )
            ),
            f"Destroy({KEPT})",
        ],
    ),
    # Flaming Gambit
    "~ deals X damage to target player or planeswalker. That player or that planeswalker's controller may choose a creature they control and have ~ "
    "deal that damage to it instead": (
        "",
        ["(what: [OneOf([Player, Type(Planeswalker)])])"],
        [
            when(
                "Is(Target(0), [Player])",
                ['Note(what: Target(0), slot: "they")'],
                ['Note(what: Controller(Target(0)), slot: "they")'],
            ),
            f'Choose(who: {THEY}, from: [{CREATURE}, ControlledBy({THEY})], min: N(0), slot: "it")',
            when(some(IT), [f"Damage(to: {IT}, amount: X)"], ["Damage(to: Target(0), amount: X)"]),
        ],
    ),
    # Aether Burst
    "return up to X target creatures to their owners' hands, where X is one plus the number of cards named ~ in all graveyards as you cast this "
    "spell": (
        "",
        [f'(what: [{CREATURE}], min: N(0), max: Sum([N(1), Count(All([In(Graveyard), Named("Aether Burst")]))]))'],
        ["Move(what: Target(0), to: Hand)"],
    ),
    # Sewers of Estark
    "choose target creature. If it's attacking, it can't be blocked this turn. If it's blocking, prevent all combat damage that would be dealt this "
    "combat by it and each creature it's blocking": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            when("Is(Target(0), [Attacking])", [rules("Cant(what: Block(whom: [Among(Target(0))]))")]),
            when(
                "Is(Target(0), [Blocking])",
                [
                    f'Note(what: Each([Target(0), All([{CREATURE}, BlockedByWhat(Target(0))])]), slot: "all")',
                    rules(
                        f"Replace(would: Damage(by: [Among({ALL})], combat: true), does: [Prevent(None)])",
                        more=", until: EndOfCombat",
                    ),
                ],
            ),
        ],
    ),
    # Erratic Mutation
    "choose target creature. Reveal cards from the top of your library until you reveal a nonland card. That creature gets +X/-X until end of turn, "
    "where X is that card's mana value. Put all cards revealed this way on the bottom of your library in any order": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            until_found(f"Not({LAND})"),
            f'Remember(slot: "n", value: ManaValue({IT}))',
            'Lasting(what: Target(0), does: [Boost(power: Stored("n"), toughness: Times(-1, Stored("n")))])',
            rest_down(random=False),
        ],
    ),
    # Stomping Slabs
    "reveal the top seven cards of your library, then put those cards on the bottom of your library in any order. If a card named ~ was revealed "
    "this way, ~ deals 7 damage to any target": (
        "",
        ["(what: [AnyTarget])"],
        [
            f'Note(what: Top(count: N(7)), slot: "all"), Reveal(what: {ALL})',
            f'Remember(slot: "n", value: Count(Those({ALL}, [Named("Stomping Slabs")])))',
            rest_down(random=False),
            when('Compare(Stored("n"), Ge, N(1))', ["Damage(to: Target(0), amount: N(7))"]),
        ],
    ),
}  # fmt: skip


@rule(any_of(PARTS))
def part(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\bX\b", m[1]):
        t.cards.x_said = True
    return as_said(PARTS, t, m)


@line_rule(r"As an additional cost to cast this spell, choose a number between 0 and 5\.")
def number_as_cast(p: Parser, m: re.Match[str]) -> list[str]:
    """Liquid Fire: a number chosen as it is cast is like a mode."""
    if "5 minus X damage" not in p.about:
        raise Refused(m[0])
    return []


@line_rule(
    r"~ deals X damage to target creature and 5 minus X damage to that creature's controller, where X is the "
    r"chosen number\."
)
def liquid_fire(p: Parser, m: re.Match[str]) -> list[str]:
    p.x_said = True
    options = (
        f'(targets: [(what: [{CREATURE}])], effects: [Note(what: Controller(Target(0)), slot: "they"), '
        f"Damage(to: Target(0), amount: N({n})), Damage(to: {THEY}, amount: N({5 - n}))])"
        for n in range(6)
    )
    return [f"Spell({modes(*options)})"]
