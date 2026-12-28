"""Effects that one card has, most of them with an "if" about what has just been revealed, exiled, or
sacrificed. From their whole text, one instruction after the other."""

from __future__ import annotations

import re

from ..parse import Refused, Text, listing, rule
from .choices_apart import later
from .choices_single import EVERY, announce, look

CREATURE, LAND = "Type(Creature)", "Type(Land)"
END, HERS = "Step(step: End, whose: Players)", "TriggeringPlayer"
IT, TOP = 'Slot("it")', 'Slot("top")'
ANY = "min: N(0), max: N(1000)"
STAYS = "until: Forever"
OPPONENT = 'Choose(from: [Opponent], slot: "player")'
THREE = 'Note(what: Top(), slot: "it"), Reveal(what: Slot("it"))'


def when(cond: str, then: list[str], other: list[str] | None = None) -> str:
    rest = f", or_else: {listing(other)}" if other is not None else ""
    return f"If(cond: {cond}, then: {listing(then)}{rest})"


def one_stun(slot: str) -> str:
    """Counters that are removed one by one, each from any permanent."""
    return (
        f'Choose(from: [HasCounter("stun")], min: N(0), slot: "{slot}"), '
        f'RemoveCounters(kind: "stun", count: N(1), from: Slot("{slot}"))'
    )


def dealt_out(*kind: str) -> str:
    """Each opponent in turn gets one of these tokens to be attacked by, until none is left: as many
    for each of them, whatever was created instead or in addition."""
    left = listing(['Among(Slot("all"))', *kind, 'Not(Among(Slot("used")))'])
    one = [
        f'Choose(from: {left}, random: true, slot: "one")',
        'Rules(rules: [Must(what: Attack(what: [Among(Slot("one"))], whom: Slot("p")))])',
        'Note(what: Each([Slot("used"), Slot("one")]), slot: "used")',
    ]
    return (
        f'Process(does: [ForEach(what: Opponents, slot: "p", do: [{when(f"Exists({left})", one)}])], '
        f"again: Exists({left}))"
    )


Table = dict[str, tuple[str, list[str], list[str]]]

#: The text; how the event has to begin that it is about, or "also" if something with a target can come
#: before; the targets; what it does. `@0` is the number of its own first target, `<<...>>` a number in words.
#: `{?...?}` is a condition in words.
LONE: Table = {
    # ---- Libraries and hands ----
    "search your library for a Plains card. If target opponent controls more lands than you, you may search your library for an "
    "additional Plains card. Reveal those cards, put them into your hand, then shuffle": (
        "",
        ["(what: [Opponent])"],
        [
            'Search(what: [Subtype("Plains")], reveal: true, slot: "one")',
            when(
                f"Compare(Count(All([{LAND}, ControlledBy(Target(0))])), Gt, Count(All([{LAND}, ControlledBy(You)])))",
                [
                    'May(then: [Search(what: [Subtype("Plains"), Not(Among(Slot("one")))], reveal: true, slot: "two")])'
                ],
            ),
            'Move(what: Each([Slot("one"), Slot("two")]), to: Hand)',
            "Shuffle()",
        ],
    ),
    "sacrifice it. If you do, exile the top four cards of your library. You may cast any number of spells from among them "
    "without paying their mana costs. Put the rest into your hand": (
        "",
        [],
        [
            'MayPay(must: true, cost: [Sacrifice(what: [This])], then: [Move(what: Top(count: N(4)), to: Exile, slot: "it"), '
            f"CastFree(what: {IT}, any_number: true), Move(what: Those({IT}, [In(Exile)]), to: Hand)])"
        ],
    ),
    "exile the top card of your library. You may get {E}{E}. If you don't, you may play that card this turn": (
        "",
        [],
        [
            'Move(what: Top(), to: Exile, slot: "it")',
            'May(then: [PutCounters(kind: "energy", count: N(2), on: You)], '
            f"or_else: [Rules(rules: [MayPlay(what: {IT})])])",
        ],
    ),
    "you may search your library for an artifact card and reveal it. Put it onto the battlefield if its mana value is 2 or less. "
    "Otherwise, put it into your hand. If you search your library this way, shuffle": (
        "",
        [],
        [
            'May(then: [Search(what: [Type(Artifact)], reveal: true, slot: "it"), '
            + when(
                f"Is({IT}, [ManaValue(Le, N(2))])",
                [f"Move(what: {IT}, to: Battlefield)"],
                [f"Move(what: {IT}, to: Hand)"],
            )
            + ", Shuffle()])"
        ],
    ),
    "that player exiles the top card of their library. If it's a land card, the player puts it onto the battlefield. Otherwise, "
    "the player casts it without paying its mana cost if able": (
        "Step(",
        [],
        [
            f'Move(what: Top(of: {HERS}), to: Exile, slot: "it")',
            when(
                f"Is({IT}, [{LAND}])",
                [f"Move(what: {IT}, to: Battlefield, under: Player({HERS}))"],
                [f"CastFree(who: {HERS}, what: {IT}, must: true)"],
            ),
        ],
    ),
    "that player reveals the top card of their library. If it's an artifact, creature, enchantment, or land card, the player may "
    "put it onto the battlefield": (
        "Step(",
        [],
        [
            f'Note(what: Top(of: {HERS}), slot: "it")',
            f"Reveal(what: {IT})",
            when(
                f"Is({IT}, [OneOf([Type(Artifact), {CREATURE}, Type(Enchantment), {LAND}])])",
                [
                    f"May(who: {HERS}, then: [Move(what: {IT}, to: Battlefield, under: Player({HERS}))])"
                ],
            ),
        ],
    ),
    "reveal the top card of your library. If it's a creature card, create a 1/1 green Saproling creature token. If it's a land "
    "card, put that card onto the battlefield under your control. If it's a noncreature, nonland card, you gain 2 life": (
        "",
        [],
        [
            THREE,
            when(
                f"Is({IT}, [{CREATURE}])",
                [
                    'Create(token: New(colors: [Green], types: [Creature], subtypes: ["Saproling"], power: N(1), toughness: N(1)))'
                ],
            ),
            when(f"Is({IT}, [Not({CREATURE}), Not({LAND})])", ["GainLife(who: You, amount: N(2))"]),
            when(f"Is({IT}, [{LAND}])", [f"Move(what: {IT}, to: Battlefield, under: You)"]),
        ],
    ),
    "reveal the top card of your library. If a creature card is revealed this way, you may have creatures you control other than ~ "
    "become copies of that card until end of turn. You may put that card on the bottom of your library": (
        "",
        [],
        [
            THREE,
            when(
                f"Is({IT}, [{CREATURE}])",
                [
                    f"May(then: [BecomeCopy(what: All([{CREATURE}, ControlledBy(You), Other]), of: {IT}, until: EndOfTurn)])"
                ],
            ),
            f"May(then: [Move(what: {IT}, to: Library, bottom: true)])",
        ],
    ),
    "reveal the top X cards of your library. For each card type, you may exile a card of that type from among them. Put the rest "
    "into your graveyard. You may cast a spell from among the exiled cards without paying its mana cost if you exiled four or "
    "more cards this way. Then put the rest of the exiled cards into your hand": (
        "",
        [],
        [
            look("{X}", shown=""),
            *(
                f'Choose(from: [In(Library), Among({TOP}), Type({x}), Not(Among(Slot("chosen")))], min: N(0), slot: "one"), '
                'Note(what: Each([Slot("chosen"), Slot("one")]), slot: "chosen")'
                for x in EVERY
            ),
            'Move(what: Slot("chosen"), to: Exile, slot: "gone")',
            f"Move(what: Those({TOP}, [In(Library)]), to: Graveyard)",
            when('Compare(Count(Slot("gone")), Ge, N(4))', ['CastFree(what: Slot("gone"))']),
            'Move(what: Those(Slot("gone"), [In(Exile)]), to: Hand)',
        ],
    ),
    "reveal cards from the top of your library until you reveal a land card. ~ deals damage equal to the number of nonland cards "
    "revealed this way to any target. If the revealed land card was a Mountain, ~ deals double that damage instead. Put the "
    "revealed cards on the bottom of your library in any order": (
        "",
        ["(what: [AnyTarget])"],
        [
            f'Note(what: TopUntil(what: [{LAND}]), slot: "top"), Reveal(what: {TOP})',
            f'Remember(slot: "much", value: Count(Those({TOP}, [Not({LAND})])))',
            when(
                f'Compare(Count(Those({TOP}, [Subtype("Mountain")])), Ge, N(1))',
                ['Damage(to: Target(0), amount: Times(2, Stored("much")))'],
                ['Damage(to: Target(0), amount: Stored("much"))'],
            ),
            f"Move(what: {TOP}, to: Library, bottom: true)",
        ],
    ),
    "if an opponent has more cards in hand than you, draw two cards. Draw three cards instead if an opponent has at least four "
    "more cards in hand than you": (
        "",
        [],
        [
            when(
                "Exists([Opponent, HasCards(Hand, Ge, Sum([HandSize(You), N(4)]))])",
                ["Draw(who: You, count: N(3))"],
                [
                    when(
                        "Exists([Opponent, HasCards(Hand, Gt, HandSize(You))])",
                        ["Draw(who: You, count: N(2))"],
                    )
                ],
            )
        ],
    ),
    "any number of target opponents each discard a card. For each of those opponents who didn't discard a card with mana value 4 "
    "or greater, draw a card": (
        "",
        [f"(what: [Opponent], {ANY})"],
        [
            'Discard(who: Target(0), slot: "gone")',
            'Draw(who: You, count: Count(Those(Target(0), [Player, Not(Among(Owner(Those(Slot("gone"), [ManaValue(Ge, N(4))]))))])))',
        ],
    ),
    "each opponent faces a villainous choice — That opponent discards all the cards in their hand, then draws that many cards "
    "minus one, or ~ deals damage to that player equal to the number of cards in their hand": (
        "",
        [],
        [
            'VillainousChoice(who: Opponents, slot: "p", options: [[Discard(who: Slot("p"), count: HandSize(Slot("p")), slot: "gone"), '
            'If(cond: Compare(Count(Slot("gone")), Gt, N(1)), then: [Draw(who: Slot("p"), count: Sum([Count(Slot("gone")), N(-1)]))])], '
            '[Damage(to: Slot("p"), amount: HandSize(Slot("p")))]])'
        ],
    ),
    "draw a card, then discard a card. If the discarded card was an artifact card, exile it from your graveyard. If you do, create "
    "a token that's a copy of it, except it's a 0/2 Thopter artifact creature with flying in addition to its other types": (
        "",
        [],
        [
            'Draw(who: You), Discard(who: You, slot: "thrown")',
            'Move(what: Those(Slot("thrown"), [Type(Artifact), In(Graveyard)]), to: Exile, slot: "gone")',
            'Create(token: CopyOf(of: Slot("gone"), except: [Is([CardTypes(types: [Artifact, Creature], keep: true), '
            'Subtypes(types: ["Thopter"], keep: true), Base(power: N(0), toughness: N(2)), Gain([Keyword(Flying)])])]))',
        ],
    ),
    # ---- Spells ----
    "exile all other spells and counter all abilities": (
        "",
        [],
        [
            "Move(what: All([In(Stack), Spell, Other]), to: Exile)",
            "Counter(All([In(Stack), Not(Spell)]))",
        ],
    ),
    "it gains bloodthirst 3": (
        "Casts(",
        [],
        [f"Lasting(what: Triggering, does: [Gain([Named(word: Bloodthirst, n: N(3))])], {STAYS})"],
    ),
    "counter up to four target spells and/or abilities": (
        "",
        ["(what: [In(Stack)], min: N(0), max: N(4))"],
        ["Counter(Target(0))"],
    ),
    # ---- What becomes of permanents ----
    "put a flood counter on another target creature or land. If it's a creature, it becomes a copy of ~. If it's a land, it "
    "becomes an Island in addition to its other types": (
        "",
        [f"(what: [OneOf([{CREATURE}, {LAND}]), Other])"],
        [
            'PutCounters(kind: "flood", on: Target(0))',
            when(
                f"Is(Target(0), [{CREATURE}])",
                [f"BecomeCopy(what: Target(0), of: This, {STAYS})"],
            ),
            when(
                f"Is(Target(0), [{LAND}])",
                [
                    f'Lasting(what: Target(0), does: [Subtypes(types: ["Island"], keep: true)], {STAYS})'
                ],
            ),
        ],
    ),
    "you may return that card to the battlefield at the beginning of the next end step if ~ is still on the battlefield": (
        "Moves(",
        [],
        [
            'Note(what: Those(Now(Triggering), [In(Graveyard)]), slot: "it")',
            "May(then: ["
            + later(
                END, when("Is(This, [In(Battlefield)])", [f"Move(what: {IT}, to: Battlefield)"])
            )
            + "])",
        ],
    ),
    "return it to the battlefield tapped under its owner's control at the beginning of their next upkeep": (
        "Moves(what: [This], from: Battlefield, to: Graveyard",
        [],
        [
            'Note(what: Those(Now(Triggering), [In(Graveyard)]), slot: "it")',
            f'Note(what: Owner({IT}), slot: "whose")',
            later(
                'Step(step: Upkeep, whose: Slot("whose"))',
                f"Move(what: {IT}, to: Battlefield, under: Owner, tapped: true)",
            ),
        ],
    ),
    "you may exchange control of target nonland permanent you control and target nonland permanent an opponent controls with equal "
    "or lesser mana value": (
        "",
        [
            f"(what: [Not({LAND}), ControlledBy(You)])",
            f"(what: [Not({LAND}), ControlledBy(Opponents), ManaValue(Le, ManaValue(Target(0)))])",
        ],
        ["May(then: [ExchangeControl(what: Each([Target(0), Target(1)]))])"],
    ),
    "draw a card for each verse counter on ~. If it had seven or more verse counters on it, take an extra turn after this one": (
        "",
        [],
        [
            'Remember(slot: "many", value: Counters("verse", This))',
            'Draw(who: You, count: Stored("many"))',
            when('Compare(Stored("many"), Ge, N(7))', ["ExtraTurn()"]),
        ],
    ),
    "for each opponent, create two 3/3 blue and red Elemental creature tokens with flying that attack that opponent this turn if "
    "able. They gain haste until end of turn": (
        "",
        [],
        [
            # All of them at once, however many it is then for each opponent. [CR 608.2f]
            "Create(count: Times(2, Count(Opponents)), token: New(colors: [Blue, Red], types: [Creature], "
            'subtypes: ["Elemental"], power: N(3), toughness: N(3), abilities: [Keyword(Flying)]), slot: "all")',
            dealt_out('Subtype("Elemental")'),
            dealt_out(),
            'Lasting(what: Slot("all"), does: [Gain([Keyword(Haste)])])',
        ],
    ),
    "target opponent gains control of any number of target permanents you control. Draw a card for each one they gained control of "
    "this way": (
        "",
        ["(what: [Opponent])", f"(what: [ControlledBy(You)], {ANY})"],
        [
            f"Lasting(what: Target(1), does: [Control(Target(0))], {STAYS})",
            "Draw(who: You, count: Count(Those(Target(1), [ControlledBy(Target(0))])))",
        ],
    ),
    "tap target creature defending player controls and put a stun counter on it. Then you may remove up to three stun counters from "
    "among all permanents. Draw cards equal to the number of stun counters removed this way": (
        "Attacks(",
        [f"(what: [{CREATURE}, ControlledBy(Defender)])"],
        [
            "Tap(Target(0))",
            'PutCounters(kind: "stun", on: Target(0))',
            one_stun("one"),
            one_stun("two"),
            one_stun("three"),
            'Draw(who: You, count: Sum([Count(Slot("one")), Count(Slot("two")), Count(Slot("three"))]))',
        ],
    ),
    "for each opponent who has three or more poison counters as you cast this spell, put up to one target creature card from that "
    "player's graveyard onto the battlefield under your control": (
        "also",
        [
            f'(what: [{CREATURE}, In(Graveyard)], min: N(0), max: N(1), each: Those(Opponents, [CounterCount("poison", Ge, N(3))]))'
        ],
        ["Move(what: Target(@0), to: Battlefield, under: You)"],
    ),
    "gain control of target creature an opponent controls until end of turn. Untap that creature. It gains flying and haste until "
    "end of turn. At the beginning of the next end step, target land deals 3 damage to that creature": (
        "",
        [f"(what: [{CREATURE}, ControlledBy(Opponents)])"],
        [
            "Lasting(what: Target(0), does: [Control(You)])",
            "Untap(Target(0))",
            "Lasting(what: Target(0), does: [Gain([Keyword(Flying), Keyword(Haste)])])",
            'Note(what: Target(0), slot: "it")',
            f"Delayed(ability: (when: {END}, body: (targets: [(what: [{LAND}])], "
            f"effects: [Damage(source: Target(0), to: {IT}, amount: N(3))])))",
        ],
    ),
    "draw cards equal to the mana value of target artifact or creature you control. An opponent gains control of that permanent": (
        "",
        [f"(what: [OneOf([Type(Artifact), {CREATURE}]), ControlledBy(You)])"],
        [
            "Draw(who: You, count: ManaValue(Target(0)))",
            OPPONENT,
            f'Lasting(what: Target(0), does: [Control(Slot("player"))], {STAYS})',
        ],
    ),
    "until end of turn, creatures you control have base power and toughness X/X, where X is the number of cards you own in exile and "
    "in your graveyard that are instant cards, are sorcery cards, and/or have an Adventure": (
        "",
        [],
        [
            'Remember(slot: "many", value: Sum(['
            + ", ".join(
                f"Count(All([In({z}), OwnedBy(You), OneOf([Type(Instant), Type(Sorcery), HasAdventure])]))"
                for z in ("Exile", "Graveyard")
            )
            + "]))",
            f"Lasting(what: All([{CREATURE}, ControlledBy(You)]), "
            'does: [Base(power: Stored("many"), toughness: Stored("many"))])',
        ],
    ),
    "if there were three or more card types among the sacrificed permanents, each opponent loses 3 life, you gain 3 life, and you "
    "draw three cards": (
        "",
        [],
        [
            when(
                'Compare(TypesAmong(Slot("sacrificed")), Ge, N(3))',
                [
                    "LoseLife(who: Opponents, amount: N(3))",
                    "GainLife(who: You, amount: N(3))",
                    "Draw(who: You, count: N(3))",
                ],
            )
        ],
    ),
    "exile enchanted creature and all Auras attached to it. At the beginning of the next end step, return that card to the "
    "battlefield under its owner's control. If you do, return the other cards exiled this way to the battlefield under their "
    "owners' control attached to that creature": (
        "",
        [],
        [
            'Note(what: Host(This), slot: "host")',
            'Note(what: All([Subtype("Aura"), AttachedTo([Among(Host(This))])]), slot: "auras")',
            'Move(what: Each([Slot("host"), Slot("auras")]), to: Exile)',
            'Note(what: Those(Now(Slot("host")), [In(Exile)]), slot: "it")',
            'Note(what: Those(Now(Slot("auras")), [In(Exile)]), slot: "others")',
            later(
                END,
                f'Move(what: {IT}, to: Battlefield, under: Owner, slot: "back")',
                when(
                    'Compare(Count(Slot("back")), Ge, N(1))',
                    [
                        'Move(what: Slot("others"), to: Battlefield, under: Owner, attached: Slot("back"))'
                    ],
                ),
            ),
        ],
    ),
    "you may exile another target nontoken creature. If you do, ~ becomes a copy of that creature until end of turn. Return the "
    "exiled card to the battlefield under its owner's control at the beginning of the next end step": (
        "",
        [f"(what: [{CREATURE}, Not(Token), Other])"],
        [
            'May(then: [Move(what: Target(0), to: Exile, slot: "gone"), BecomeCopy(of: Target(0), until: EndOfTurn), '
            + later(END, 'Move(what: Slot("gone"), to: Battlefield, under: Owner)')
            + "])"
        ],
    ),
    "you may remove all of them. If you do, exile each other nonland permanent with mana value less than or equal to the number of "
    "counters removed this way": (
        "Step(",
        [],
        [
            'May(then: [Remember(slot: "many", value: Counters("+1/+1", This)), RemoveCounters(kind: "+1/+1", from: This), '
            f'Move(what: All([Not({LAND}), Other, ManaValue(Le, Stored("many"))]), to: Exile)])'
        ],
    ),
    "for each card you've discarded this turn, create a token that's a copy of ~, except the token isn't legendary. The tokens enter "
    "tapped and attacking. Exile the tokens at the beginning of the next end step": (
        "",
        [],
        [
            "Create(count: <<the number of cards you've discarded this turn>>, token: CopyOf(of: This, "
            'except: [Is([Supertypes(lose: [Legendary])])]), tapped: true, combat: Attacking(), slot: "made")',
            later(END, 'Move(what: Slot("made"), to: Exile)'),
        ],
    ),
    "you may sacrifice it. If you do, that player discards a card for each poison counter they have": (
        "Damage(source: [This]",
        [],
        [
            f"MayPay(cost: [Sacrifice(what: [This])], then: [Discard(who: {HERS}, "
            f'count: Counters("poison", {HERS}))])'
        ],
    ),
    "exile X target creature cards from graveyards. For each creature card exiled this way, create a token that's a copy of it. At "
    "the beginning of your next end step, sacrifice those tokens": (
        "",
        [f"(what: [{CREATURE}, In(Graveyard)], min: {{X}}, max: {{X}})"],
        [
            'Move(what: Target(0), to: Exile, slot: "gone")',
            f'Create(token: CopyOf(of: Those(Slot("gone"), [{CREATURE}])), slot: "made")',
            later(
                "Step(step: End, whose: You)",
                'Sacrifice(who: You, what: [Among(Slot("made"))], count: N(1000))',
            ),
        ],
    ),
    "target creature you control and up to one other target legendary creature you control each deal damage equal to their power to "
    "target creature you don't control": (
        "",
        [
            f"(what: [{CREATURE}, ControlledBy(You)])",
            f"(what: [{CREATURE}, Supertype(Legendary), ControlledBy(You), Not(Among(Target(0)))], min: N(0))",
            f"(what: [{CREATURE}, Not(ControlledBy(You))])",
        ],
        [
            'Damage(source: Each([Target(0), Target(1)]), to: Target(2), amount: Power(Slot("source")))'
        ],
    ),
    "the owner of up to one other target nonland permanent puts it on their choice of the top or bottom of their library": (
        "",
        [f"(what: [Not({LAND}), Other], min: N(0))"],
        [
            when(
                "Is(Target(0), [])",
                [
                    "May(who: Owner(Target(0)), then: [Move(what: Target(0), to: Library)], "
                    "or_else: [Move(what: Target(0), to: Library, bottom: true)])"
                ],
            )
        ],
    ),
    "the next time you would lose the game this turn, instead draw seven cards and your life total becomes 1": (
        "",
        [],
        [
            "Rules(rules: [Replace(would: LoseGame(who: You), next: Time, "
            "does: [Do([Draw(who: You, count: N(7)), SetLife(who: You, to: N(1))])])])"
        ],
    ),
    "put a +1/+1 counter on each other creature you control. You gain 1 life for each of those creatures": (
        "",
        [],
        [
            f'Note(what: All([{CREATURE}, ControlledBy(You), Other]), slot: "all")',
            'PutCounters(kind: "+1/+1", on: Slot("all"))',
            'GainLife(who: You, amount: Count(Slot("all")))',
        ],
    ),
    "target creature deals damage to itself equal to its power. If that creature has flying, it deals twice that much damage to "
    "itself instead": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            when(
                "Is(Target(0), [Has(Flying)])",
                ["Damage(source: Target(0), to: Target(0), amount: Times(2, Power(Target(0))))"],
                ["Damage(source: Target(0), to: Target(0), amount: Power(Target(0)))"],
            )
        ],
    ),
    "it connives X, where X is the amount of damage it dealt to that player": (
        "Damage(source: [Among(Host(This))]",
        [],
        ["Act(act: Connive, what: Triggering, count: TriggeringAmount)"],
    ),
    "return target creature to its owner's hand. Gain control of all Auras and Equipment that were attached to it, then attach them "
    "to another creature": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            'Note(what: All([OneOf([Subtype("Aura"), Subtype("Equipment")]), AttachedTo([Among(Target(0))])]), slot: "all")',
            "Move(what: Target(0), to: Hand)",
            f'Lasting(what: Slot("all"), does: [Control(You)], {STAYS})',
            when(
                'Compare(Count(Slot("all")), Ge, N(1))',
                [
                    f'Choose(from: [{CREATURE}], slot: "host")',
                    'Attach(what: Slot("all"), to: Slot("host"))',
                ],
            ),
        ],
    ),
    "exile a creature with the greatest power among creatures target opponent controls": (
        "",
        ["(what: [Opponent])"],
        [
            f"Choose(from: [{CREATURE}, ControlledBy(Target(0)), "
            f'Power(Ge, Highest(Power, All([{CREATURE}, ControlledBy(Target(0))])))], slot: "one")',
            'Move(what: Slot("one"), to: Exile)',
        ],
    ),
    "you may tap two untapped creatures you control. When you do, target creature that player controls gets +2/+2 and gains trample "
    "until end of turn. Goad that creature": (
        "Step(",
        [],
        [
            f'Note(what: {HERS}, slot: "whose")',
            f"MayPay(cost: [TapUntapped(what: [{CREATURE}], count: N(2))], then: [Reflexive(body: ("
            f'targets: [(what: [{CREATURE}, ControlledBy(Slot("whose"))])], effects: ['
            "Lasting(what: Target(0), does: [Boost(power: N(2), toughness: N(2)), Gain([Keyword(Trample)])]), "
            "Lasting(what: Target(0), does: [Goaded], until: NextTurn(You))]))])",
        ],
    ),
}


def any_of(table: Table) -> str:
    """The pattern for all texts of such a table, the longest first."""
    texts = sorted(table, key=len, reverse=True)
    return f"({'|'.join(f'(?i:{x[0]}){re.escape(x[1:])}' for x in texts)})"


def as_said(table: Table, t: Text, m: re.Match[str]) -> list[str]:
    about, targets, does = table[m[1][0].lower() + m[1][1:]]
    if about != "also" and (t.targets or not (t.when or "").startswith(about)):
        raise Refused(m[0])
    first = len(t.targets)

    def said(ron: str) -> str:
        ron = ron.replace("@0", str(first))
        ron = re.sub(r"<<(.+?)>>", lambda v: t.value(v[1]), ron)
        ron = re.sub(r"{\?(.+?)\?}", lambda v: t.condition(v[1]), ron)
        return ron.replace("{X}", t.x()) if "{X}" in ron else ron

    announce(t, [said(x) for x in targets])
    t.unclear = t.gone = True
    return [said(x) for x in does]


@rule(any_of(LONE))
def lone(t: Text, m: re.Match[str]) -> list[str]:
    return as_said(LONE, t, m)


@rule(r"draw another card")
def another_card(t: Text, m: re.Match[str]) -> list[str]:
    return ["Draw(who: You)"]
