"""Effects that only one card has, from their whole text, where no two cards share a sentence that could
be read by itself. Everything here is as the text says it, one instruction after the other."""

from __future__ import annotations

import re

from ..parse import MILLED_TO, Refused, Text, listing, rule
from .choices_players import from_you

ONE, IT, TOP, ALL = 'Slot("one")', 'Slot("it")', 'Slot("top")', 'Slot("all")'
MANY, REST = "N(1000)", 'Slot("rest")'
AWAY = f"Move(what: Those({TOP}, [In(Library)]), to: Library, bottom: true, random: true)"
ALL_AWAY = AWAY.replace(TOP, ALL)
MINE = "OwnedBy(You)"
OPPONENT = 'Choose(from: [Opponent], slot: "player")'
PLAYER = 'Slot("player")'
#: The six types of permanents, and the others.
TYPES = ("Artifact", "Battle", "Creature", "Enchantment", "Instant", "Land", "Planeswalker", "Sorcery")  # fmt: skip
COLORS = ("White", "Blue", "Black", "Red", "Green")


def look(n: str, who: str = "You", shown: str = ", to: You") -> str:
    return f'Note(what: Top(of: {who}, count: {n}), slot: "top"), Reveal(what: {TOP}{shown})'


def pick(*what: str, slot: str = "one", least: int = 0, most: str = "", who: str = "") -> str:
    """Choose one of the cards that were looked at."""
    by = f"who: {who}, " if who else ""
    n = f", min: N({least})" if least != 1 or most else ""
    many = f", max: {most}" if most else ""
    return f'Choose({by}from: [{", ".join(["In(Library)", f"Among({TOP})", *what])}]{n}{many}, slot: "{slot}")'


def pairs() -> str:
    """A card that's exactly these two colors, for each pair."""
    out = []
    for i, a in enumerate(COLORS):
        for b in COLORS[i + 1 :]:
            others = ", ".join(f"Not(Color({c}))" for c in COLORS if c not in (a, b))
            out.append(pick(f"Color({a}), Color({b}), {others}"))
            out.append(f'Note(what: Each([Slot("chosen"), {ONE}]), slot: "chosen")')
    return ", ".join(out)


EVERY = (*TYPES, "Kindred")
ARTIFACTS = "Count(All([Type(Artifact), ControlledBy(You)]))"
CLOWN = (
    'Create(token: New(colors: [White], types: [Artifact, Creature], subtypes: ["Clown", "Robot"], '
    "power: N(1), toughness: N(1)))"
)
FLIP = 'FlipCoin(slot: "flip")'
WON, LOST = 'Compare(Stored("flip"), Ge, N(1))', 'Compare(Stored("flip"), Eq, N(0))'
#: The one that is chosen is "much"; only if they are different is there a choice.
TWO_RESULTS = (
    'RollDice(sides: 4, count: N(2), slot: "roll"), '
    'Remember(slot: "much", value: Stored("roll 1")), Remember(slot: "other", value: Stored("roll 2")), '
    'If(cond: Not(Compare(Stored("much"), Eq, Stored("other"))), then: ['
    'ChooseWord(from: Named(["the first result", "the second result"]), slot: "kind"), '
    'If(cond: Chose("kind", "the second result"), then: ['
    'Remember(slot: "much", value: Stored("roll 2")), Remember(slot: "other", value: Stored("roll 1"))])])'
)
SPELLS = "OneOf([Type(Instant), Type(Sorcery)])"

#: The text, the targets (those that are players start with "Player" or "Opponent"), and what it does.
SINGLE: dict[str, tuple[list[str], list[str]]] = {
    # ---- The cards of a library ----
    "reveal the top ten cards of your library. For each card type, you may put a card of that type from among the "
    "revealed cards into your hand. Put the rest on the bottom of your library in a random order": (
        [],
        [
            look("N(10)", shown=""),
            *(f"{pick(f'Type({x})')}, Move(what: {ONE}, to: Hand)" for x in TYPES),
            AWAY,
        ],
    ),
    "reveal the top ten cards of your library. For each color pair, choose a card that's exactly those colors from "
    "among them. Put the chosen cards into your hand and the rest on the bottom of your library in a random order": (
        [],
        [
            look("N(10)", shown=""),
            pairs().replace("min: N(0)", "min: N(1)"),
            'Move(what: Slot("chosen"), to: Hand)',
            AWAY,
        ],
    ),
    "reveal cards from the top of your library until you reveal an Aura card. You may put that card onto the "
    "battlefield. If you don't, put it into your hand. Put the rest on the bottom of your library in a random order": (
        [],
        [
            'Note(what: TopUntil(what: [Subtype("Aura")]), slot: "all"), '
            f'Reveal(what: {ALL}), Note(what: Those({ALL}, [Subtype("Aura")]), slot: "it")',
            f"May(then: [Move(what: {IT}, to: Battlefield)])",
            f'Move(what: Those({ALL}, [Subtype("Aura"), In(Library)]), to: Hand)',
            ALL_AWAY,
        ],
    ),
    "each player looks at the top five cards of their library and may reveal a land card and/or an instant or sorcery "
    "card from among them. Each player puts the cards they revealed this way into their hand and the rest on the "
    "bottom of their library in a random order. Each player gains 3 life": (
        [],
        [
            'ForEach(what: Players, slot: "p", do: ['
            + look("N(5)", 'Slot("p")', ', to: Slot("p")')
            + f", {pick('Type(Land)', who='Slot("p")')}, {pick(SPELLS, slot='it', who='Slot("p")')}, "
            f'Note(what: Each([{ALL}, {ONE}, {IT}]), slot: "all"), Note(what: Each([{REST}, {TOP}]), slot: "rest")])',
            f"Reveal(what: {ALL}), Move(what: {ALL}, to: Hand)",
            f"Move(what: Those({REST}, [In(Library)]), to: Library, bottom: true, random: true)",
            "GainLife(who: Players, amount: N(3))",
        ],
    ),
    "shuffle your library. As many times as you choose, you may exile the top card of your library. If the total mana "
    "value of the cards exiled this way is 13 or less, you may cast any number of spells from among those cards "
    "without paying their mana costs": (
        [],
        [
            "Shuffle()",
            'Process(does: [Remember(slot: "again", value: N(0)), May(then: [Move(what: Top(), to: Exile, slot: "one"), '
            f'Note(what: Each([{ALL}, {ONE}]), slot: "all"), Remember(slot: "again", value: CardsIn(Library, You))])], '
            'again: Compare(Stored("again"), Gt, N(0)))',
            f"If(cond: Compare(ManaValue({ALL}), Le, N(13)), then: [CastFree(what: {ALL}, any_number: true)])",
        ],
    ),
    "look at the top five cards of your library. As many times as you choose, you may pay 1 life, put those cards on "
    "the bottom of your library in any order, then look at the top five cards of your library. Then shuffle and put "
    "the last cards you looked at this way on top in any order": (
        [],
        [
            look("N(5)"),
            'Process(does: [Remember(slot: "again", value: N(0)), MayPay(cost: [Life(N(1))], then: ['
            f"Move(what: {TOP}, to: Library, bottom: true), {look('N(5)')}, "
            'Remember(slot: "again", value: N(1))])], again: Compare(Stored("again"), Gt, N(0)))',
            f"Shuffle(except: {TOP})",
            pick(slot="it", most=f"Count({TOP})")
            .replace("min: N(0)", f"min: Count({TOP})")
            .replace(", slot", ", ordered: true, slot"),
            f"Arrange({IT})",
        ],
    ),
    "search your library and graveyard for five cards and exile the rest. Put the chosen cards on top of your library "
    "in any order": (
        [],
        [
            'Search(zones: [Library, Graveyard], max: N(5), slot: "it")',
            f"Move(what: All([OneOf([In(Library), In(Graveyard)]), {MINE}, Not(Among({IT}))]), to: Exile)",
            f'Move(what: Those({IT}, [In(Graveyard)]), to: Library, slot: "one"), '
            f'Note(what: Each([Those({IT}, [In(Library)]), {ONE}]), slot: "top")',
            pick(slot="all", most=f"Count({TOP})")
            .replace("min: N(0)", f"min: Count({TOP})")
            .replace(", slot", ", ordered: true, slot"),
            f"Arrange({ALL})",
        ],
    ),
    "look at the top seven cards of your library. Then you may sacrifice a creature. If you do, you may put a creature "
    "card with mana value X or less from among those cards onto the battlefield, where X is 1 plus the sacrificed "
    "creature's mana value. Put the rest on the bottom of your library in a random order": (
        [],
        [
            look("N(7)"),
            'MayPay(cost: [Sacrifice(what: [Type(Creature)], slot: "gone")], then: ['
            + pick("Type(Creature)", 'ManaValue(Le, Sum([N(1), ManaValue(Slot("gone"))]))')
            + f", Move(what: {ONE}, to: Battlefield)])",
            AWAY,
        ],
    ),
    "look at the top six cards of your library. Put up to two land cards from among them onto the battlefield tapped "
    "and the rest on the bottom of your library in a random order. If you put fewer than two lands onto the "
    "battlefield this way, proliferate a number of times equal to the difference": (
        [],
        [
            look("N(6)"),
            pick("Type(Land)", most="N(2)"),
            f'Move(what: {ONE}, to: Battlefield, tapped: true, slot: "it")',
            AWAY,
            *(
                f"If(cond: Compare(Count(Those({IT}, [Type(Land)])), Le, N({n})), then: [Act(act: Proliferate)])"
                for n in (1, 0)
            ),
        ],
    ),
    "reveal the cards in your library. An opponent chooses from among them a creature card, a land card, and a "
    "noncreature, nonland card. You put the chosen cards into your hand. Then shuffle": (
        [],
        [
            f'Note(what: All([In(Library), {MINE}]), slot: "top"), Reveal(what: {TOP})',
            OPPONENT,
            pick("Type(Creature)", least=1, who=PLAYER, slot="one"),
            pick("Type(Land)", least=1, who=PLAYER, slot="it"),
            pick("Not(Type(Creature))", "Not(Type(Land))", least=1, who=PLAYER, slot="all"),
            f"Move(what: Each([{ONE}, {IT}, {ALL}]), to: Hand)",
            "Shuffle()",
        ],
    ),
    "search your library for three creature cards and reveal them. If you reveal three cards with different names, "
    "choose one of them at random and put that card into your hand. Shuffle the rest into your library": (
        [],
        [
            'Search(what: [Type(Creature)], max: N(3), reveal: true, slot: "top")',
            f"If(cond: Compare(DifferentNames({TOP}), Eq, N(3)), then: ["
            f'Choose(from: [In(Library), Among({TOP})], random: true, slot: "one"), Move(what: {ONE}, to: Hand)])',
            "Shuffle()",
        ],
    ),
    "you may search your library for exactly two cards not named ~ that have different names. If you do, reveal those "
    "cards. An opponent chooses one of them. Put the chosen card into your hand and the other into your graveyard, "
    "then shuffle": (
        [],
        [
            'May(then: [Search(what: [Not(NameOf(This))], max: N(2), together: [DifferentNames], slot: "top"), '
            # Either two are found or none.
            f"If(cond: Compare(Count({TOP}), Eq, N(2)), then: [Reveal(what: {TOP}), {OPPONENT}, "
            f"{pick(least=1, who=PLAYER)}, Move(what: {ONE}, to: Hand), "
            f"Move(what: Those({TOP}, [In(Library)]), to: Graveyard)]), Shuffle()])"
        ],
    ),
    # ---- Cards that were elsewhere ----
    "if it has mana value 3 or less, you may put it onto the battlefield. If you don't put it onto the battlefield, "
    "put it into your hand": (
        ["chosen target"],
        [
            "If(cond: Is(Target(0), [ManaValue(Le, N(3))]), then: [May(then: [Move(what: Target(0), to: Battlefield)])])",
            "Move(what: Those(Target(0), [In(Graveyard)]), to: Hand)",
        ],
    ),
    "choose target face-up exiled card. Its owner shuffles it into their library": (
        ["(what: [In(Exile), Not(FaceDown)])"],
        [
            'Note(what: Owner(Target(0)), slot: "player"), Move(what: Target(0), to: Library), Shuffle(who: Slot("player"))'
        ],
    ),
    "choose a creature card at random from target opponent's graveyard. Put that card onto the battlefield under your "
    "control": (
        ["(what: [Opponent])"],
        [
            'Choose(from: [In(Graveyard), OwnedBy(Target(0)), Type(Creature)], random: true, slot: "it")',
            f"Move(what: {IT}, to: Battlefield, under: You)",
        ],
    ),
    "choose three target creature cards in your graveyard. Return two of them at random to the battlefield and put the "
    "other on the bottom of your library": (
        [f"(what: [Type(Creature), In(Graveyard), {MINE}], min: N(3), max: N(3))"],
        [
            'Choose(from: [In(Graveyard), Among(Target(0))], min: N(2), max: N(2), random: true, slot: "one")',
            f'Note(what: Those(Target(0), [Not(Among({ONE}))]), slot: "it")',
            f"Move(what: {ONE}, to: Battlefield)",
            f"Move(what: {IT}, to: Library, bottom: true)",
        ],
    ),
    "target opponent chooses X cards from their hand. Look at those cards. You may cast a spell from among them without "
    "paying its mana cost": (
        ["(what: [Opponent])"],
        [
            'Choose(who: Target(0), from: [In(Hand), OwnedBy(Target(0))], min: X, max: X, slot: "it")',
            f"Reveal(what: {IT}, to: You)",
            f"CastFree(what: {IT})",
        ],
    ),
    "exile all nontoken permanents. Starting with you, each player chooses one of the exiled cards and puts it onto the "
    "battlefield tapped under their control. Repeat this process until all cards exiled this way have been chosen": (
        [],
        [
            'Move(what: All([Not(Token)]), to: Exile, slot: "all")',
            "Process(does: ["
            + ", ".join(
                from_you(
                    f'Choose(who: Slot("p"), from: [In(Exile), Among({ALL})], slot: "one"), '
                    # Whatever can't be put there has been chosen even so.
                    f'Note(what: Those({ALL}, [Not(Among({ONE}))]), slot: "all"), '
                    f'Move(what: {ONE}, to: Battlefield, tapped: true, under: Player(Slot("p")))'
                )
            )
            + "], "
            f"again: Compare(Count({ALL}), Gt, N(0)))",
        ],
    ),
    # ---- Permanents and players ----
    "choose up to one target nonland permanent. Its controller may sacrifice it. If they don't, ~ deals 5 damage to "
    "that player": (
        ["(what: [Not(Type(Land))], min: N(0))"],
        [
            'Note(what: Controller(Target(0)), slot: "player")',
            f"May(who: {PLAYER}, then: [Sacrifice(who: {PLAYER}, what: [Among(Target(0))])], "
            f"or_else: [Damage(to: {PLAYER}, amount: N(5))])",
        ],
    ),
    "the owner of target artifact or creature with mana value 1 or greater shuffles it into their library. Then that "
    "player discovers X, where X is its mana value": (
        ["(what: [OneOf([Type(Artifact), Type(Creature)]), ManaValue(Ge, N(1))])"],
        [
            'Note(what: Owner(Target(0)), slot: "player"), Remember(slot: "much", value: ManaValue(Target(0)))',
            f"Move(what: Target(0), to: Library), Shuffle(who: {PLAYER})",
            f'Act(act: Discover, who: {PLAYER}, count: Stored("much"))',
        ],
    ),
    "for each player, choose target permanent that player controls. Those players sacrifice those permanents. Each "
    "player who sacrificed a permanent this way reveals the top card of their library, then puts it onto the "
    "battlefield if it's a permanent card": (
        ["(what: [], each: Players)"],
        [
            f'Sacrifice(who: Players, what: [Among(Target(0))], count: {MANY}, slot: "all")',
            # All of them reveal theirs, and then all of it enters. [CR 608.2f]
            f'Note(what: Top(of: Controller({ALL})), slot: "one"), Reveal(what: {ONE})',
            f"Move(what: Those({ONE}, [Not({SPELLS})]), to: Battlefield, under: Owner)",
        ],
    ),
    "for each nonland permanent, choose a player at random. Then each player gains control of each permanent for which "
    "they were chosen. Untap those permanents": (
        [],
        [
            'Note(what: All([Not(Type(Land))]), slot: "all")',
            f'ForEach(what: {ALL}, slot: "one", do: [Choose(from: [Player], random: true, slot: "player"), '
            f"Lasting(what: {ONE}, does: [Control({PLAYER})], until: Forever)])",
            f"Untap({ALL})",
        ],
    ),
    "choose a creature type. If you control more creatures of that type than each other player, you gain control of all "
    "creatures of that type": (
        [],
        [
            'ChooseWord(from: Any(CreatureType), slot: "type")',
            'If(cond: Not(Exists([Player, Not(Among(You)), Controls([Type(Creature), Chosen("type")], Ge, '
            'Count(All([Type(Creature), Chosen("type"), ControlledBy(You)])))])), then: ['
            'Lasting(what: All([Type(Creature), Chosen("type")]), does: [Control(You)], until: Forever)])',
        ],
    ),
    "target opponent chooses a permanent they control at random and sacrifices it. If a nonland permanent is sacrificed "
    "this way, repeat this process": (
        ["(what: [Opponent])"],
        [
            'Process(does: [Note(what: Each([]), slot: "it"), '
            'Choose(from: [ControlledBy(Target(0))], random: true, slot: "one"), '
            f'Sacrifice(who: Target(0), what: [Among({ONE})], slot: "it")], again: Is({IT}, [Not(Type(Land))]))'
        ],
    ),
    "choose exactly two creatures you control. You draw X cards and the chosen creatures get +X/+X and gain trample "
    "until end of turn, where X is the difference between the chosen creatures' powers": (
        [],
        [
            'Choose(from: [Type(Creature), ControlledBy(You)], min: N(2), max: N(2), slot: "all")',
            f"If(cond: Compare(Count({ALL}), Eq, N(2)), then: ["
            f'Remember(slot: "much", value: Sum([Highest(Power, {ALL}), Times(-1, Lowest(Power, {ALL}))])), '
            'Draw(who: You, count: Stored("much")), '
            f'Lasting(what: {ALL}, does: [Boost(power: Stored("much"), toughness: Stored("much")), Gain([Keyword(Trample)])])])',
        ],
    ),
    "choose an opponent who controls more lands than you. Search your library for a number of Plains cards equal to the "
    "difference, reveal those cards, put one of them onto the battlefield tapped and the rest into your hand, then "
    "shuffle": (
        [],
        [
            'Remember(slot: "mine", value: Count(All([Type(Land), ControlledBy(You)])))',
            'Choose(from: [Opponent, Controls([Type(Land)], Gt, Stored("mine"))], slot: "player")',
            f"If(cond: Is({PLAYER}, [Player]), then: ["
            f'Search(what: [Subtype("Plains")], max: Sum([Count(All([Type(Land), ControlledBy({PLAYER})])), '
            f'Times(-1, Stored("mine"))]), reveal: true, slot: "top"), {pick(least=1)}, '
            f"Move(what: {ONE}, to: Battlefield, tapped: true), Move(what: Those({TOP}, [In(Library)]), to: Hand), "
            "Shuffle()])",
        ],
    ),
    "choose an opponent. At the beginning of that player's next end step, you draw a card if they didn't attack you that "
    "turn. Otherwise, create three 1/1 white Human Soldier creature tokens": (
        [],
        [
            OPPONENT,
            f"Delayed(next: true, ability: (when: Step(step: End, whose: {PLAYER}), body: (effects: ["
            f"If(cond: Happened(when: Attacks(what: [ControlledBy({PLAYER})], whom: [Among(You)])), then: ["
            'Create(count: N(3), token: New(colors: [White], types: [Creature], subtypes: ["Human", "Soldier"], '
            "power: N(1), toughness: N(1)))], or_else: [Draw(who: You)])])))",
        ],
    ),
    "that opponent may pay {X}, where X is the number of cards in their hand. If they don't, they can't attack you this "
    "combat": (
        ["that player"],
        [
            'MayPay(who: TriggeringPlayer, cost: [Repeat(HandSize(TriggeringPlayer), [Mana("{1}")])], then: [], or_else: ['
            "Rules(rules: [Cant(what: Attack(what: [Type(Creature), ControlledBy(TriggeringPlayer)], whom: You))], "
            "until: EndOfCombat)])"
        ],
    ),
    # ---- Coins, numbers, and guesses ----
    "choose a number between 1 and 5. Flip that many coins. For each flip you win, draw a card. For each flip you lose, ~ "
    "deals 2 damage to you. If you won five flips this way, you may cast spells from your hand this turn without paying "
    "their mana costs": (
        [],
        [
            'ChooseNumber(min: 1, max: N(5), slot: "number"), FlipCoin(count: Stored("number"), slot: "flip")',
            'Draw(who: You, count: Stored("flip"))',
            'Remember(slot: "lost", value: Sum([Stored("number"), Times(-1, Stored("flip"))]))',
            'If(cond: Compare(Stored("lost"), Ge, N(1)), then: [Damage(to: You, amount: Times(2, Stored("lost")))])',
            'If(cond: Compare(Stored("flip"), Ge, N(5)), then: [Rules(rules: [AsCast(of: Spells(cast_by: You, from: [Hand]), '
            "gain: [Gain([AlternativeCost(cost: [])])])], until: EndOfTurn)])",
        ],
    ),
    "choose a number. Flip a coin that many times or until you lose a flip, whichever comes first. If you win all the "
    "flips, draw two cards for each flip": (
        [],
        [
            f'ChooseNumber(max: {MANY}, slot: "number"), Remember(slot: "won", value: N(0))',
            f'If(cond: Compare(Stored("number"), Ge, N(1)), then: [Process(does: [{FLIP}, '
            'Remember(slot: "won", value: Sum([Stored("won"), Stored("flip")]))], '
            f'again: AllOf([{WON}, Compare(Stored("won"), Lt, Stored("number"))]))])',
            'If(cond: Compare(Stored("won"), Eq, Stored("number")), then: [Draw(who: You, count: Times(2, Stored("won")))])',
        ],
    ),
    "flip a coin until you lose a flip or choose to stop flipping. If you lose a flip, ~ has no effect. If you win one or "
    "more flips, ~ deals 3 damage to target creature. If you win two or more flips, ~ deals 6 damage to each opponent. If "
    "you win three or more flips, draw nine cards and untap all lands you control": (
        ["(what: [Type(Creature)])"],
        [
            'Remember(slot: "won", value: N(0))',
            f'Process(does: [Remember(slot: "again", value: N(0)), {FLIP}, If(cond: {LOST}, '
            'then: [Remember(slot: "won", value: N(0))], or_else: ['
            'Remember(slot: "won", value: Sum([Stored("won"), N(1)])), '
            'May(then: [Remember(slot: "again", value: N(1))])])], again: Compare(Stored("again"), Ge, N(1)))',
            'If(cond: Compare(Stored("won"), Ge, N(1)), then: [Damage(to: Target(0), amount: N(3))])',
            'If(cond: Compare(Stored("won"), Ge, N(2)), then: [Damage(to: Opponents, amount: N(6))])',
            'If(cond: Compare(Stored("won"), Ge, N(3)), then: [Draw(who: You, count: N(9)), '
            "Untap(All([Type(Land), ControlledBy(You)]))])",
        ],
    ),
    "you and target opponent each flip a coin. ~ deals 1 damage to each player whose coin comes up tails. Repeat this "
    "process until both players' coins come up heads on the same flip": (
        ["(what: [Opponent])"],
        [
            'Process(does: [FlipCoin(who: Each([You, Target(0)]), uncalled: true, slot: "flip"), '
            'Damage(to: Those(Each([You, Target(0)]), [Player, Not(Among(Slot("flip")))]), amount: N(1))], '
            # Somebody has died long before a thousand are missing.
            'again: Compare(Count(Those(Each([You, Target(0)]), [Player, Not(Among(Slot("flip")))])), Gt, N(0)))'
        ],
    ),
    "target opponent chooses a number. You may have that player lose that much life. If you don't, that player sacrifices "
    "all but that many permanents of their choice": (
        ["(what: [Opponent])"],
        [
            f'ChooseNumber(who: Target(0), max: {MANY}, slot: "number")',
            'May(then: [LoseLife(who: Target(0), amount: Stored("number"))], or_else: ['
            'If(cond: Compare(Count(All([ControlledBy(Target(0))])), Gt, Stored("number")), then: ['
            "Sacrifice(who: Target(0), what: [], count: Sum([Count(All([ControlledBy(Target(0))])), "
            'Times(-1, Stored("number"))]))])])',
        ],
    ),
    "choose a card in your hand. That player guesses whether the card's mana value is greater than 4. If the player "
    "guessed wrong, you may cast the card without paying its mana cost": (
        ["that player"],
        [
            f'Choose(from: [In(Hand), {MINE}], slot: "it")',
            f"If(cond: Is({IT}, []), then: ["
            'ChooseWord(who: TriggeringPlayer, from: Named(["greater than 4", "not greater than 4"]), slot: "guess"), '
            f'If(cond: AnyOf([AllOf([Chose("guess", "greater than 4"), Is({IT}, [ManaValue(Le, N(4))])]), '
            f'AllOf([Chose("guess", "not greater than 4"), Is({IT}, [ManaValue(Gt, N(4))])])]), '
            f"then: [CastFree(what: {IT})])])",
        ],
    ),
    # ---- Spells ----
    "choose target instant or sorcery spell. Each opponent may copy that spell and may choose new targets for the copy they "
    "control. You copy that spell once plus an additional time for each opponent who copied the spell this way. You may "
    "choose new targets for the copies you control": (
        [f"(what: [In(Stack), Spell, {SPELLS}])"],
        [
            'Remember(slot: "times", value: N(1)), ForEach(what: Opponents, slot: "p", do: [May(who: Slot("p"), then: ['
            'Copy(who: Slot("p"), what: Target(0), new_targets: true), '
            'Remember(slot: "times", value: Sum([Stored("times"), N(1)]))])])',
            'Copy(what: Target(0), count: Stored("times"), new_targets: true)',
        ],
    ),
    "choose target spell. Surveil 2, then counter the chosen spell unless its controller pays {1} for each card in your "
    "graveyard": (
        ["(what: [In(Stack), Spell])"],
        [
            "Act(act: Surveil, count: N(2))",
            'MayPay(who: Controller(Target(0)), cost: [Repeat(CardsIn(Graveyard, You), [Mana("{1}")])], then: [], '
            "or_else: [Counter(Target(0))])",
        ],
    ),
    # ---- More of them ----
    "choose another target creature. Put a number of +1/+1 counters on it equal to the amount of life you gained this turn or "
    "the amount of life you lost this turn, whichever is greater": (
        ["(what: [Type(Creature), Other])"],
        [
            'Remember(slot: "won", value: HowMuch(when: GainsLife(who: You))), Remember(slot: "lost", value: LifeLost(You))',
            'If(cond: Compare(Stored("won"), Gt, Stored("lost")), '
            'then: [PutCounters(kind: "+1/+1", count: Stored("won"), on: Target(0))], '
            'or_else: [PutCounters(kind: "+1/+1", count: Stored("lost"), on: Target(0))])',
        ],
    ),
    "choose a card type, then reveal the top two cards of your library. Put all cards of the chosen type revealed this way into "
    "your hand and the rest on the bottom of your library in any order": (
        [],
        [
            f'ChooseWord(from: Named([{", ".join(f"{chr(34)}{x.lower()}{chr(34)}" for x in EVERY)}]), slot: "kind")',
            look("N(2)", shown=""),
            *(
                f'If(cond: Chose("kind", "{x.lower()}"), then: [Move(what: Those({TOP}, [Type({x})]), to: Hand)])'
                for x in EVERY
            ),
            AWAY.replace(", random: true", ""),
        ],
    ),
    "choose creatures you control one at a time until each creature you control has been chosen. Each of those creatures gets "
    "+1/+1 until end of turn for each creature chosen before it": (
        [],
        [
            'Remember(slot: "much", value: Count(All([Type(Creature), ControlledBy(You)]))), '
            'Choose(from: [Type(Creature), ControlledBy(You)], min: Stored("much"), max: Stored("much"), ordered: true, slot: "all")',
            'Remember(slot: "much", value: N(0)), '
            f'ForEach(what: {ALL}, slot: "one", do: ['
            f'Lasting(what: {ONE}, does: [Boost(power: Stored("much"), toughness: Stored("much"))]), '
            'Remember(slot: "much", value: Sum([Stored("much"), N(1)]))])',
        ],
    ),
    "choose a creature card in an opponent's graveyard, then that player chooses a creature card in your graveyard. You may "
    "return those cards to the battlefield under their owners' control": (
        [],
        [
            'Choose(from: [In(Graveyard), Type(Creature), OwnedBy(Opponents)], slot: "one")',
            f'Choose(who: Owner({ONE}), from: [In(Graveyard), Type(Creature), OwnedBy(You)], slot: "it")',
            f"May(then: [Move(what: Each([{ONE}, {IT}]), to: Battlefield, under: Owner)])",
        ],
    ),
    "exile the top five cards of your library. An opponent separates those cards into two piles. You may play lands and cast "
    "spells from one of those piles. If you cast a spell this way, you cast it without paying its mana cost": (
        [],
        [
            f'Move(what: Top(count: N(5)), to: Exile, slot: "top"), {OPPONENT}',
            f'Piles(what: {TOP}, by: {PLAYER}, chooser: You, slot: "one", other: "it")',
            f"CastFree(what: {ONE}, any_number: true, play: true)",
        ],
    ),
    "choose target opponent. Create two 1/1 colorless Thopter artifact creature tokens with flying. Then the chosen player loses "
    "X life and you gain X life, where X is the number of artifacts you control": (
        ["(what: [Opponent])"],
        [
            'Create(count: N(2), token: New(types: [Artifact, Creature], subtypes: ["Thopter"], power: N(1), toughness: N(1), '
            "abilities: [Keyword(Flying)]))",
            'Remember(slot: "much", value: Count(All([Type(Artifact), ControlledBy(You)])))',
            'LoseLife(who: Target(0), amount: Stored("much")), GainLife(who: You, amount: Stored("much"))',
        ],
    ),
    "search your library and/or outside the game for exactly four legendary creature cards you own with different names, then "
    "reveal those cards. An opponent chooses two of them. Put the chosen cards into your hand and shuffle the rest into your "
    "library": (
        [],
        [
            f"Search(zones: [Library, Outside], what: [Supertype(Legendary), Type(Creature), {MINE}], max: N(4), "
            'together: [DifferentNames], slot: "all")',
            f"If(cond: Compare(Count({ALL}), Eq, N(4)), then: [Reveal(what: {ALL}), {OPPONENT}, "
            f"Choose(who: {PLAYER}, from: [OneOf([In(Library), In(Outside)]), Among({ALL})], min: N(2), max: N(2), "
            f'slot: "one"), Move(what: {ONE}, to: Hand), Move(what: Those({ALL}, [In(Outside)]), to: Library)])',
            "Shuffle()",
        ],
    ),
    "choose an opponent. You and that player each sacrifice a creature. Each player who sacrificed a creature this way draws two "
    "cards": (
        [],
        [
            f'{OPPONENT}, Sacrifice(who: Each([You, {PLAYER}]), what: [Type(Creature)], slot: "gone")',
            'Draw(who: Controller(Slot("gone")), count: N(2))',
        ],
    ),
    "choose an opponent. Return a creature card from your graveyard to the battlefield, then that player returns a creature card "
    "from their graveyard to the battlefield": (
        [],
        [
            f"{OPPONENT}, "
            + ", ".join(
                f'Choose(who: {who}, from: [In(Graveyard), Type(Creature), OwnedBy({who})], slot: "{slot}"), '
                f'Move(what: Slot("{slot}"), to: Battlefield, under: {under})'
                for who, under, slot in (("You", "You", "one"), (PLAYER, f"Player({PLAYER})", "it"))
            ),
        ],
    ),
    "look at the top five cards of your library. You may reveal up to two creature and/or land cards from among them, then put the "
    "rest on the bottom of your library in a random order. Put all land cards revealed this way onto the battlefield tapped and "
    "put all creature cards revealed this way into your hand": (
        [],
        [
            look("N(5)"),
            pick("OneOf([Type(Creature), Type(Land)])", most="N(2)") + f", Reveal(what: {ONE})",
            AWAY.replace("[In(Library)]", f"[In(Library), Not(Among({ONE}))]"),
            # A land that is a creature is on the battlefield by then.
            f"Move(what: Those({ONE}, [Type(Land)]), to: Battlefield, tapped: true)",
            f"Move(what: Those({ONE}, [Type(Creature), In(Library)]), to: Hand)",
        ],
    ),
    "choose target creature. Exile the top card of your library. You may have ~ deal damage to that creature equal to the exiled "
    "card's mana value. If you don't, you may play that card until end of turn": (
        ["(what: [Type(Creature)])"],
        [
            'Move(what: Top(), to: Exile, slot: "it")',
            f"May(then: [Damage(to: Target(0), amount: ManaValue({IT}))], or_else: [Rules(rules: [MayPlay(what: {IT})])])",
        ],
    ),
    "discard all the cards in your hand, then draw that many cards. You may choose an artifact or creature card with mana value 1 "
    "you discarded this way, then do the same for artifact or creature cards with mana values 2 and 3. Return those cards to the "
    "battlefield": (
        [],
        [
            f'Discard(who: You, these: All([In(Hand), {MINE}]), slot: "gone")',
            'Draw(who: You, count: Count(Slot("gone")))',
            *(
                f'Choose(from: [{MILLED_TO}, Among(Slot("gone")), OneOf([Type(Artifact), Type(Creature)]), '
                f'ManaValue(Eq, N({n}))], min: N(0), slot: "one"), Note(what: Each([{ALL}, {ONE}]), slot: "all")'
                for n in (1, 2, 3)
            ),
            f"Move(what: {ALL}, to: Battlefield)",
        ],
    ),
    "each opponent reveals the top card of their library. If any of those cards shares a card type with that spell, copy that "
    "spell, you may choose new targets for the copy, and each opponent draws a card. Otherwise, you draw a card": (
        ["that spell"],
        [
            f'Note(what: Top(of: Opponents), slot: "all"), Reveal(what: {ALL})',
            f"If(cond: Compare(Count(Those({ALL}, [SharesCardType(Triggering)])), Ge, N(1)), "
            "then: [Copy(what: Triggering, new_targets: true), Draw(who: Opponents)], or_else: [Draw(who: You)])",
        ],
    ),
    "choose a card in your hand. Defending player guesses whether that card's mana value is greater than the number of artifacts "
    "you control. If they guessed wrong, you may cast it without paying its mana cost. If you don't cast a spell this way, "
    "investigate": (
        ["attacks"],
        [
            f'Choose(from: [In(Hand), {MINE}], slot: "it"), Remember(slot: "much", value: {ARTIFACTS})',
            f"If(cond: Is({IT}, []), then: ["
            'ChooseWord(who: Defender, from: Named(["greater", "not greater"]), slot: "guess"), '
            f'If(cond: AnyOf([AllOf([Chose("guess", "greater"), Is({IT}, [ManaValue(Le, Stored("much"))])]), '
            f'AllOf([Chose("guess", "not greater"), Is({IT}, [ManaValue(Gt, Stored("much"))])])]), '
            f"then: [CastFree(what: {IT})])])",
            f"If(cond: Not(Is(Now({IT}), [In(Stack)])), then: [Act(act: Investigate)])",
        ],
    ),
    "look at the top two cards of your library, put them back in any order, then choose land or nonland. An opponent guesses "
    "whether the top card of your library is the chosen kind. Reveal that card. If they guessed right, remove ~ from combat. "
    "Otherwise, you draw a card and ~ can't be blocked this turn": (
        ["attacks"],
        [
            look("N(2)"),
            f"Choose(from: [In(Library), Among({TOP})], min: Count({TOP}), max: Count({TOP}), ordered: true, "
            f'slot: "all"), Arrange({ALL})',
            f'ChooseWord(from: Named(["land", "nonland"]), slot: "kind"), {OPPONENT}, '
            f'ChooseWord(who: {PLAYER}, from: Named(["it is", "it is not"]), slot: "guess")',
            f'Note(what: Top(), slot: "it"), Reveal(what: {IT})',
            "If(cond: AnyOf(["
            + ", ".join(
                f'AllOf([Chose("kind", "{kind}"), Chose("guess", "{guess}"), {is_so}])'
                for kind, guess, is_so in (
                    ("land", "it is", f"Is({IT}, [Type(Land)])"),
                    ("land", "it is not", f"Not(Is({IT}, [Type(Land)]))"),
                    ("nonland", "it is", f"Is({IT}, [Not(Type(Land))])"),
                    ("nonland", "it is not", f"Not(Is({IT}, [Not(Type(Land))]))"),
                )
            )
            + "]), then: [RemoveFromCombat(This)], or_else: [Draw(who: You), "
            "Rules(rules: [Cant(what: Block(whom: [Among(This)]))])])",
        ],
    ),
    "choose target creature, planeswalker, or Vehicle. Mill two cards, then destroy the chosen permanent if its mana value is less "
    "than or equal to the number of cards in your graveyard": (
        ['(what: [OneOf([Type(Creature), Type(Planeswalker), Subtype("Vehicle")])])'],
        [
            "Mill(who: You, count: N(2))",
            "If(cond: Is(Target(0), [ManaValue(Le, CardsIn(Graveyard, You))]), then: [Destroy(Target(0))])",
        ],
    ),
    "choose up to four target cards in your graveyard. If you control a Bolas planeswalker, return those cards to your hand. "
    "Otherwise, an opponent chooses two of them. Leave the chosen cards in your graveyard and put the rest into your hand": (
        [f"(what: [In(Graveyard), {MINE}], min: N(0), max: N(4))"],
        [
            'If(cond: Exists([Type(Planeswalker), Subtype("Bolas"), ControlledBy(You)]), then: [Move(what: Target(0), to: Hand)], '
            f"or_else: [{OPPONENT}, Choose(who: {PLAYER}, from: [In(Graveyard), Among(Target(0))], min: N(2), max: N(2), "
            f'slot: "one"), Move(what: Those(Target(0), [Not(Among({ONE}))]), to: Hand)])',
        ],
    ),
    "the owner of target nonenchantment permanent shuffles it into their library, then exiles the top card of their library. If "
    "it's a land card, they put it onto the battlefield. Otherwise, they may cast it without paying its mana cost": (
        ["(what: [Not(Type(Enchantment))])"],
        [
            f'Note(what: Owner(Target(0)), slot: "player"), Move(what: Target(0), to: Library), Shuffle(who: {PLAYER})',
            f'Move(what: Top(of: {PLAYER}), to: Exile, slot: "it")',
            f"If(cond: Is({IT}, [Type(Land)]), then: [Move(what: {IT}, to: Battlefield, under: Player({PLAYER}))], "
            f"or_else: [CastFree(who: {PLAYER}, what: {IT})])",
        ],
    ),
    "choose a creature you control, then each opponent chooses a creature they control with equal or lesser power. If you chose a "
    "creature this way, exile each creature not chosen by any player this way": (
        [],
        [
            'Choose(from: [Type(Creature), ControlledBy(You)], slot: "one"), '
            f'Note(what: {ONE}, slot: "all")',
            f"If(cond: Is({ONE}, []), then: ["
            'ForEach(what: Opponents, slot: "p", do: [Choose(who: Slot("p"), from: [Type(Creature), '
            f'ControlledBy(Slot("p")), Power(Le, Power({ONE}))], slot: "it"), Note(what: Each([{ALL}, {IT}]), slot: "all")]), '
            f"Move(what: All([Type(Creature), Not(Among({ALL}))]), to: Exile)])",
        ],
    ),
    "reveal the top ten cards of your library. Starting with the next opponent in turn order, each opponent chooses a different "
    "nonland card from among them. Put the chosen cards into your hand and the rest on the bottom of your library in a random "
    "order": (
        [],
        [
            look("N(10)", shown=""),
            'ForEach(what: Opponents, slot: "p", after_you: true, do: ['
            + pick("Not(Type(Land))", f"Not(Among({ALL}))", least=1, who='Slot("p")')
            + f', Note(what: Each([{ALL}, {ONE}]), slot: "all")])',
            f"Move(what: {ALL}, to: Hand)",
            AWAY,
        ],
    ),
    "shuffle all permanents you own into your library, then reveal that many cards from the top of your library. Put all non-Aura "
    "permanent cards revealed this way onto the battlefield, then do the same for Aura cards, then put the rest on the bottom of "
    "your library in a random order": (
        [],
        [
            # Tokens are shuffled in as well, and cease to exist there. [CR 111.7]
            f'Remember(slot: "much", value: Count(All([{MINE}]))), Move(what: All([{MINE}]), to: Library), Shuffle()',
            look('Stored("much")', shown=""),
            f'Move(what: Those({TOP}, [Not({SPELLS}), Not(Subtype("Aura"))]), to: Battlefield)',
            f'Move(what: Those({TOP}, [In(Library), Subtype("Aura")]), to: Battlefield)',
            AWAY,
        ],
    ),
    "roll two d4 and choose one result. Create a number of 3/3 green Beast creature tokens equal to that result. Then search your "
    "library for a number of basic land cards equal to the other result, put them onto the battlefield tapped, then shuffle": (
        [],
        [
            TWO_RESULTS,
            'Create(count: Stored("much"), token: New(colors: [Green], types: [Creature], subtypes: ["Beast"], power: N(3), '
            "toughness: N(3)))",
            'Search(what: [Supertype(Basic), Type(Land)], max: Stored("other"), slot: "it"), '
            f"Move(what: {IT}, to: Battlefield, tapped: true), Shuffle()",
        ],
    ),
    # ---- And more ----
    "that source's controller exiles a card from their hand at random. If it's a land card, you may put it onto the battlefield "
    "under your control. Otherwise, you may cast it without paying its mana cost": (
        ["when Damage(source: "],
        [
            "Choose(who: Controller(Triggering), from: [In(Hand), OwnedBy(Controller(Triggering))], random: true, "
            f'slot: "one"), Move(what: {ONE}, to: Exile, slot: "it")',
            f"If(cond: Is({IT}, [Type(Land)]), then: [May(then: [Move(what: {IT}, to: Battlefield)])], "
            f"or_else: [CastFree(what: {IT})])",
        ],
    ),
    "for each player, choose target nonenchantment, nonland permanent that player controls. Those permanents' owners shuffle "
    "them into their libraries. Each player who controlled one of those permanents exiles cards from the top of their library "
    "until they exile a nonland card, then puts the rest on the bottom of their library in a random order. Each player may cast "
    "the nonland card they exiled without paying its mana cost": (
        ["(what: [Not(Type(Enchantment)), Not(Type(Land))], each: Players)"],
        [
            'Note(what: Controller(Target(0)), slot: "player"), Note(what: Owner(Target(0)), slot: "owner")',
            'Move(what: Target(0), to: Library), Shuffle(who: Slot("owner"))',
            f'ForEach(what: {PLAYER}, slot: "p", do: [ExileUntil(who: Slot("p"), until: [Not(Type(Land))], slot: "it", '
            f'all: "top"), Note(what: Each([{ALL}, {IT}]), slot: "all"), Note(what: Each([{REST}, {TOP}]), slot: "rest")])',
            f"Move(what: Those({REST}, [In(Exile), Not(Among({ALL}))]), to: Library, bottom: true, random: true)",
            f'ForEach(what: {PLAYER}, slot: "p", do: [CastFree(who: Slot("p"), what: Those({ALL}, [OwnedBy(Slot("p"))]))])',
        ],
    ),
    "choose a color. Target opponent exiles the top X cards of their library. For each card of the chosen color exiled this way, "
    "create a 1/1 blue and black Faerie Rogue creature token with flying": (
        ["(what: [Opponent])"],
        [
            'ChooseWord(from: Any(Color), slot: "color"), Move(what: Top(of: Target(0), count: X), to: Exile, slot: "it")',
            f'Create(count: Count(Those({IT}, [Chosen("color")])), token: New(colors: [Blue, Black], types: [Creature], '
            'subtypes: ["Faerie", "Rogue"], power: N(1), toughness: N(1), abilities: [Keyword(Flying)]))',
        ],
    ),
    "roll a d12. If the result is greater than the damage dealt or the result is 12, double the number of +1/+1 counters on that "
    "creature": (
        ["when Damage(source: [Among(Host(This))]"],
        [
            'RollDice(sides: 12, slot: "roll"), If(cond: AnyOf([Compare(Stored("roll"), Gt, TriggeringAmount), '
            'Compare(Stored("roll"), Eq, N(12))]), then: [DoubleCounters(on: Triggering, kind: "+1/+1")])',
        ],
    ),
    "each of its controller's opponents draws a card and gains 2 life": (
        ["when Moves("],
        [
            'Note(what: OpponentsOf(Controller(Triggering)), slot: "player")',
            f"Draw(who: {PLAYER}), GainLife(who: {PLAYER}, amount: N(2))",
        ],
    ),
    "choose a creature type. For each creature you control of the chosen type, create a token that's a copy of that creature. "
    "Those tokens gain haste. Exile them at the beginning of the next end step": (
        [],
        [
            'ChooseWord(from: Any(CreatureType), slot: "kind")',
            'Create(token: CopyOf(of: All([Type(Creature), Chosen("kind"), ControlledBy(You)])), slot: "it")',
            f"Lasting(what: {IT}, does: [Gain([Keyword(Haste)])])",
            f"Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [Move(what: {IT}, to: Exile)])), next: true)",
        ],
    ),
    "exile each opponent's graveyard. When you do, choose up to one target creature card exiled this way. Create a token that's a "
    "copy of that card, except it's an artifact and it loses all other card types": (
        [],
        [
            'Move(what: All([In(Graveyard), OwnedBy(Opponents)]), to: Exile, slot: "it")',
            f"Reflexive(body: (targets: [(what: [In(Exile), Among({IT}), Type(Creature)], min: N(0))], effects: ["
            "Create(token: CopyOf(of: Target(0), except: [Is([CardTypes(types: [Artifact])])]))]))",
        ],
    ),
    "target opponent exiles the top card of their library, a card at random from their graveyard, and a card at random from their "
    "hand. You may cast a spell from among cards exiled this way without paying its mana cost": (
        ["(what: [Opponent])"],
        [
            'Choose(from: [In(Graveyard), OwnedBy(Target(0))], random: true, slot: "one")',
            'Choose(from: [In(Hand), OwnedBy(Target(0))], random: true, slot: "two")',
            f'Move(what: Each([Top(of: Target(0)), {ONE}, Slot("two")]), to: Exile, slot: "it"), CastFree(what: {IT})',
        ],
    ),
    # First all of them choose, then you draw, and then the creatures are returned together, as its ruling says. [CR 101.4]
    # Nobody can have you draw if you can't. [CR 121.3a]
    "for each opponent, choose up to one target creature that player controls, then return that creature to its owner's hand "
    "unless its controller has you draw a card": (
        ["(what: [Type(Creature)], min: N(0), each: Opponents)"],
        [
            'ForEach(what: Opponents, slot: "they", do: [If(cond: Exists([Among(Target(0)), ControlledBy(Slot("they"))]), then: '
            '[May(who: Slot("they"), then: [Note(what: Each([Slot("paid"), Slot("they")]), slot: "paid"), '
            'Draw(who: You, count: If(Is(Slot("they"), [Among(Slot("paid"))]), N(0), N(1)))])])])',
            'Draw(who: You, count: Count(Slot("paid")))',
            'Move(what: Those(Target(0), [Not(ControlledBy(Slot("paid")))]), to: Hand)',
        ],
    ),
    "for each opponent, choose up to one target artifact or enchantment that player controls. For each permanent chosen this way, "
    "its controller may exile it. Then if one or more of the chosen permanents are still on the battlefield, you search your "
    "library for up to that many land cards, put them onto the battlefield tapped, then shuffle": (
        ["(what: [OneOf([Type(Artifact), Type(Enchantment)])], min: N(0), each: Opponents)"],
        [
            f'ForEach(what: Target(0), slot: "one", do: [May(who: Controller({ONE}), then: [Move(what: {ONE}, to: Exile)])])',
            'Remember(slot: "much", value: Count(All([Among(Target(0))])))',
            'If(cond: Compare(Stored("much"), Ge, N(1)), then: [Search(what: [Type(Land)], max: Stored("much"), slot: "it"), '
            f"Move(what: {IT}, to: Battlefield, tapped: true), Shuffle()])",
        ],
    ),
    "choose up to one target artifact or creature card in your graveyard. You get {E}{E}. Then you may pay an amount of {E} equal "
    "to that card's mana value. If you do, return it from your graveyard to the battlefield": (
        [
            "(what: [In(Graveyard), OwnedBy(You), OneOf([Type(Artifact), Type(Creature)])], min: N(0))"
        ],
        [
            'PutCounters(kind: "energy", count: N(2), on: You)',
            "If(cond: Is(Target(0), []), then: [MayPay(cost: [Energy(ManaValue(Target(0)))], "
            "then: [Move(what: Target(0), to: Battlefield)])])",
        ],
    ),
    "choose any number of target creature and/or planeswalker cards in graveyards. ~ deals damage to you equal to the total mana "
    "value of those cards. Put them onto the battlefield under your control": (
        [
            "(what: [In(Graveyard), OneOf([Type(Creature), Type(Planeswalker)])], min: N(0), max: N(1000))"
        ],
        ["Damage(to: You, amount: ManaValue(Target(0)))", "Move(what: Target(0), to: Battlefield)"],
    ),
    "each player chooses an artifact, a creature, an enchantment, and a planeswalker from among the nonland permanents they "
    "control, then sacrifices the rest. If {B}{R} was spent to cast this spell, you choose the permanents for each player "
    "instead": (
        [],
        [
            'ForEach(what: Players, slot: "p", do: [Note(what: Slot("p"), slot: "player"), '
            "If(cond: AllOf([Compare(ManaSpent(Black), Ge, N(1)), Compare(ManaSpent(Red), Ge, N(1))]), "
            'then: [Note(what: You, slot: "player")]), '
            + ", ".join(
                f'Choose(who: {PLAYER}, from: [Type({x}), Not(Type(Land)), ControlledBy(Slot("p"))], slot: "one"), '
                f'Note(what: Each([{ALL}, {ONE}]), slot: "all")'
                for x in ("Artifact", "Creature", "Enchantment", "Planeswalker")
            )
            + "])",
            f"Sacrifice(who: Players, what: [Not(Type(Land)), Not(Among({ALL}))], count: {MANY})",
        ],
    ),
    "you may pay {3} and sacrifice it. If you do, choose a land you control. Then search your library for up to two basic land "
    "cards which have the same name as the chosen land, put them onto the battlefield tapped, then shuffle": (
        ["when Damage(source: [This]"],
        [
            'MayPay(cost: [Mana("{3}"), Sacrifice(what: [This])], then: [Choose(from: [Type(Land), ControlledBy(You)], '
            f'slot: "one"), Search(what: [Supertype(Basic), Type(Land), NameOf({ONE})], max: N(2), slot: "it"), '
            f"Move(what: {IT}, to: Battlefield, tapped: true), Shuffle()])",
        ],
    ),
    "search your library for up to three monocolored cards with different names and exile them. An opponent chooses one of those "
    "cards. Shuffle that card into your library. You may cast the other cards without paying their mana costs": (
        [],
        [
            'Search(what: [Not(Multicolored), Not(Colorless)], max: N(3), together: [DifferentNames], slot: "one"), '
            f'Move(what: {ONE}, to: Exile, slot: "all")',
            f"{OPPONENT}, Choose(who: {PLAYER}, from: [In(Exile), Among({ALL})], slot: "
            f'"it"), Move(what: {IT}, to: Library), Shuffle()',
            f"CastFree(what: Those({ALL}, [In(Exile)]), any_number: true)",
        ],
    ),
    "flip a coin. If you win the flip, you gain 1 life and target opponent loses 1 life, and you decide whether to flip again. If "
    "you lose the flip, you lose 1 life and that opponent gains 1 life, and that player decides whether to flip again. Double "
    "the life stakes with each flip": (
        ["(what: [Opponent])"],
        [
            'Remember(slot: "much", value: N(1)), Process(does: [Remember(slot: "again", value: N(0)), '
            + FLIP
            + f', If(cond: {WON}, then: [GainLife(who: You, amount: Stored("much")), LoseLife(who: Target(0), '
            'amount: Stored("much")), May(then: [Remember(slot: "again", value: N(1))])], or_else: ['
            'LoseLife(who: You, amount: Stored("much")), GainLife(who: Target(0), amount: Stored("much")), '
            'May(who: Target(0), then: [Remember(slot: "again", value: N(1))])]), '
            'Remember(slot: "much", value: Times(2, Stored("much")))], again: Compare(Stored("again"), Eq, N(1)))',
        ],
    ),
    "if this spell was cast from exile, for each opponent, choose an artifact or land that player controls. Destroy the chosen "
    "permanents": (
        [],
        [
            'If(cond: WasCastFrom(Exile), then: [ForEach(what: Opponents, slot: "p", do: [Choose(from: [OneOf([Type(Artifact), Type(Land)]), '
            f'ControlledBy(Slot("p"))], slot: "one"), Note(what: Each([{ALL}, {ONE}]), slot: "all")]), Destroy({ALL})])',
        ],
    ),
    "look at the top six cards of your library. You may put any number of Equipment cards from among them onto the battlefield. "
    "Put the rest on the bottom of your library in a random order. When you put one or more Equipment onto the battlefield this "
    "way, you may attach one of them to a Samurai you control": (
        [],
        [
            look("N(6)"),
            pick('Subtype("Equipment")', most=MANY),
            f'Move(what: {ONE}, to: Battlefield, slot: "it"), {AWAY}',
            f"If(cond: Compare(Count(Those({IT}, [In(Battlefield)])), Ge, N(1)), then: [Reflexive(body: (effects: ["
            f'Choose(from: [Among({IT})], min: N(0), slot: "mine"), If(cond: Is(Slot("mine"), []), then: ['
            f'Choose(from: [Subtype("Samurai"), ControlledBy(You)], slot: "two"), Attach(what: Slot("mine"), to: Slot("two"))])]))])',
        ],
    ),
    "look at the top six cards of your library. You may put an Aura or Equipment card from among them onto the battlefield. If an "
    "Equipment is put onto the battlefield this way, you may attach it to a creature you control. Put the rest of those cards on "
    "the bottom of your library in a random order": (
        [],
        [
            look("N(6)"),
            pick('OneOf([Subtype("Aura"), Subtype("Equipment")])'),
            f'Move(what: {ONE}, to: Battlefield, slot: "it")',
            f'If(cond: Is({IT}, [In(Battlefield), Subtype("Equipment")]), then: [Choose(from: [Type(Creature), '
            f'ControlledBy(You)], min: N(0), slot: "two"), Attach(what: {IT}, to: Slot("two"))])',
            AWAY,
        ],
    ),
    "exile target nonland permanent. Each player other than its controller creates a token that's a copy of it": (
        ["(what: [Not(Type(Land))])"],
        [
            'Note(what: Those(Players, [Player, Not(Among(Controller(Target(0))))]), slot: "player")',
            f"Move(what: Target(0), to: Exile), Create(who: {PLAYER}, token: CopyOf(of: Target(0)))",
        ],
    ),
    "each opponent exiles cards from the top of their library until they exile an instant or sorcery card, then shuffles the rest "
    "into their library. You may cast up to X instant and/or sorcery spells from among cards exiled this way without paying their "
    "mana costs": (  # The rows of the table say how many.
        [],
        [
            f'ForEach(what: Opponents, slot: "p", do: [ExileUntil(who: Slot("p"), until: [{SPELLS}], slot: "it", all: "top"), '
            f'Note(what: Each([{ALL}, {IT}]), slot: "all"), Note(what: Each([{REST}, {TOP}]), slot: "rest")])',
            f"Move(what: Those({REST}, [In(Exile), Not(Among({ALL}))]), to: Library), Shuffle(who: Opponents)",
        ],
    ),
    "each of X target creatures you control connive. You may have any number of them phase out": (
        ["(what: [Type(Creature), ControlledBy(You)], min: X, max: X)"],
        [
            "Act(act: Connive, what: Target(0))",
            f'Choose(from: [Among(Target(0))], min: N(0), max: {MANY}, slot: "one"), Phase(out: {ONE})',
        ],
    ),
    "exile the top X cards of target opponent's library. You may play lands and cast spells from among cards exiled this way "
    "without paying their mana costs": (
        ["(what: [Opponent])"],
        [
            f'Move(what: Top(of: Target(0), count: X), to: Exile, slot: "it"), CastFree(what: {IT}, any_number: true, play: true)'
        ],
    ),
    "its controller may pay 1 life. If they do, they draw a card": (
        ["when Damage(source: "],
        [
            "MayPay(who: Controller(Triggering), cost: [Life(N(1))], then: [Draw(who: Controller(Triggering))])"
        ],
    ),
    "put a creature card from any graveyard onto the battlefield under your control. When that creature dies, its owner loses the "
    "game": (
        [],
        [
            'Choose(from: [In(Graveyard), Type(Creature)], slot: "one"), '
            f'Move(what: {ONE}, to: Battlefield, slot: "it")',
            f"Delayed(ability: (when: Moves(what: [Among({IT})], from: Battlefield, to: Graveyard), "
            "body: (effects: [LoseGame(Owner(Triggering))])))",
        ],
    ),
    # ---- Still more ----
    "choose any number of artifact tokens and/or creature tokens you control with different names. For each of them, create a "
    "token that's a copy of it": (
        [],
        [
            f"Choose(from: [Token, OneOf([Type(Artifact), Type(Creature)]), ControlledBy(You)], min: N(0), max: {MANY}, "
            f'together: [DifferentNames], slot: "one"), Create(token: CopyOf(of: {ONE}))',
        ],
    ),
    "look at the top X cards of your library, where X is that creature's mana value. You may reveal a creature card that doesn't "
    "share a creature type with a creature you control from among those cards and put it into your hand. Put the rest on the "
    "bottom of your library in a random order": (
        ["when "],
        [
            look("ManaValue(Triggering)"),
            pick(
                "Type(Creature)",
                "Not(SharesCreatureType(All([Type(Creature), ControlledBy(You)])))",
            ),
            f"Reveal(what: {ONE}), Move(what: {ONE}, to: Hand), {AWAY}",
        ],
    ),
    "exile two target creatures. For each of those creatures, its controller reveals cards from the top of their library until "
    "they reveal a creature card, puts that card onto the battlefield, then shuffles the rest into their library": (
        ["(what: [Type(Creature)], min: N(2), max: N(2))"],
        [
            f'Move(what: Target(0), to: Exile), ForEach(what: Target(0), slot: "one", do: ['
            f'Note(what: Controller({ONE}), slot: "player"), '
            f'Note(what: TopUntil(of: {PLAYER}, what: [Type(Creature)]), slot: "top"), Reveal(what: {TOP}), '
            f"Move(what: Those({TOP}, [Type(Creature)]), to: Battlefield, under: Player({PLAYER})), Shuffle(who: {PLAYER})])",
        ],
    ),
    "target attacking creature can't be blocked this turn. It connives. Then choose another attacking creature with lesser power. "
    "That creature gains double strike until end of turn": (
        ["(what: [Type(Creature), Attacking])"],
        [
            "Rules(rules: [Cant(what: Block(whom: [Among(Target(0))]))]), Act(act: Connive, what: Target(0))",
            "Choose(from: [Type(Creature), Attacking, Not(Among(Target(0))), Power(Lt, Power(Target(0)))], "
            f'slot: "one"), Lasting(what: {ONE}, does: [Gain([Keyword(DoubleStrike)])])',
        ],
    ),
    "choose target creature you don't control. Each creature you control deals damage equal to its power to that creature": (
        ["(what: [Type(Creature), Not(ControlledBy(You))])"],
        [
            'Damage(source: All([Type(Creature), ControlledBy(You)]), to: Target(0), amount: Power(Slot("source")))'
        ],
    ),
    "starting with the next opponent in turn order, each opponent chooses a creature card in your graveyard that hasn't been "
    "chosen. Return each card chosen this way to the battlefield under your control": (
        [],
        [
            'ForEach(what: Opponents, slot: "p", after_you: true, do: [Choose(who: Slot("p"), from: [In(Graveyard), '
            f'Type(Creature), OwnedBy(You), Not(Among({ALL}))], slot: "one"), Note(what: Each([{ALL}, {ONE}]), slot: "all")]), '
            f"Move(what: {ALL}, to: Battlefield)",
        ],
    ),
    "choose a Dwarf you control. Attach any number of Equipment you control to it": (
        [],
        [
            'Choose(from: [Subtype("Dwarf"), ControlledBy(You)], slot: "two"), If(cond: Is(Slot("two"), []), then: ['
            f'Choose(from: [Subtype("Equipment"), ControlledBy(You)], min: N(0), max: {MANY}, slot: "one"), '
            f'Attach(what: {ONE}, to: Slot("two"))])',
        ],
    ),
    "exile a card from your graveyard at random. You may play the exiled card this turn": (
        [],
        [
            f'Choose(from: [In(Graveyard), {MINE}], random: true, slot: "one"), Move(what: {ONE}, to: Exile, slot: "it"), '
            f"Rules(rules: [MayPlay(what: {IT})])",
        ],
    ),
    "look at the top six cards of your library. You may reveal a card that shares a creature type with that creature from among "
    "them and put it into your hand. Put the rest on the bottom of your library in a random order": (
        ["when Attacks("],
        [
            look("N(6)"),
            pick("SharesCreatureType(Triggering)"),
            f"Reveal(what: {ONE}), Move(what: {ONE}, to: Hand), {AWAY}",
        ],
    ),
    "you may choose a color. If you do, Allies you control gain protection from the chosen color until end of turn": (
        [],
        [
            'May(then: [ChooseWord(from: Any(Color), slot: "color"), Lasting(what: All([Subtype("Ally"), ControlledBy(You)]), '
            'does: [Gain([Named(word: Protection, what: [Chosen("color")])])])])',
        ],
    ),
    "roll three six-sided dice. For each different result, create a 1/1 white Clown Robot artifact creature token": (
        [],
        [
            'RollDice(sides: 6, count: N(3), slot: "roll"), Remember(slot: "much", value: N(1))',
            'If(cond: Not(Compare(Stored("roll 2"), Eq, Stored("roll 1"))), '
            'then: [Remember(slot: "much", value: Sum([Stored("much"), N(1)]))])',
            'If(cond: Not(AnyOf([Compare(Stored("roll 3"), Eq, Stored("roll 1")), '
            'Compare(Stored("roll 3"), Eq, Stored("roll 2"))])), '
            'then: [Remember(slot: "much", value: Sum([Stored("much"), N(1)]))])',
            CLOWN.replace("token: ", 'count: Stored("much"), token: '),
        ],
    ),
    "reveal any number of Dragon cards from your hand. When you do, ~ deals X plus 2 damage to any other target, where X is the "
    "number of cards revealed this way": (
        [],
        [
            f'Choose(from: [In(Hand), {MINE}, Subtype("Dragon")], min: N(0), max: {MANY}, slot: "one"), Reveal(what: {ONE}), '
            f"Reflexive(body: (targets: [(what: [AnyTarget, Not(This)])], effects: [Damage(to: Target(0), "
            f"amount: Sum([Count({ONE}), N(2)]))]))",
        ],
    ),
    "you may pay {E}{E}{E}{E}. When you do, destroy target nonbasic land defending player controls, and creatures that player "
    "controls without flying can't block this turn": (
        ["attacks"],
        [
            'Note(what: Defender, slot: "player"), MayPay(cost: [Energy(N(4))], then: [Reflexive(body: (targets: ['
            f"(what: [Type(Land), Not(Supertype(Basic)), ControlledBy({PLAYER})])], effects: [Destroy(Target(0)), "
            f"Rules(rules: [Cant(what: Block(what: [Type(Creature), Not(Has(Flying)), ControlledBy({PLAYER})]))])]))])",
        ],
    ),
    "you may sacrifice an artifact. If you do, flip a coin. When you win the flip, copy that spell. You may choose new targets "
    "for the copy. When you lose the flip, ~ deals damage equal to that spell's mana value to any target": (
        ["when Casts("],
        [
            f"MayPay(cost: [Sacrifice(what: [Type(Artifact)])], then: [{FLIP}, If(cond: {WON}, "
            "then: [Reflexive(body: (effects: [Copy(what: Triggering, new_targets: true)]))], "
            "or_else: [Reflexive(body: (targets: [(what: [AnyTarget])], effects: ["
            "Damage(to: Target(0), amount: ManaValue(Triggering))]))])])",
        ],
    ),
    "you may put it on the bottom of its owner's library. If you do, reveal cards from the top of your library until you reveal a "
    "nonland card. You may cast that card without paying its mana cost. Then put all revealed cards not cast this way on the "
    "bottom of your library in a random order": (
        ["that spell"],
        [
            # Only while it's still on the stack can they do that.
            "If(cond: Exists([In(Stack), Among(Triggering)]), then: [May(then: ["
            "Move(what: Triggering, to: Library, bottom: true), "
            f'Note(what: TopUntil(what: [Not(Type(Land))]), slot: "top"), Reveal(what: {TOP}), '
            f"CastFree(what: Those({TOP}, [Not(Type(Land))])), {AWAY}])])",
        ],
    ),
    "target opponent loses life equal to the life that player lost this turn. If no life is lost this way, convert ~": (
        ["(what: [Opponent])"],
        [
            'Remember(slot: "gone", value: N(0)), LoseLife(who: Target(0), amount: LifeLost(Target(0)), slot: "gone"), '
            'If(cond: Compare(Stored("gone"), Eq, N(0)), then: [Transform(This)])',
        ],
    ),
    "choose flying or indestructible at random. ~ gains that ability until end of turn": (
        [],
        [
            'ChooseNumber(min: 1, max: N(2), random: true, slot: "much"), If(cond: Compare(Stored("much"), Eq, N(1)), '
            "then: [Lasting(what: This, does: [Gain([Keyword(Flying)])])], "
            "or_else: [Lasting(what: This, does: [Gain([Keyword(Indestructible)])])])",
        ],
    ),
    "choose up to one target creature you control. Until end of turn, that creature gets +2/+0, gains trample if it's red, and "
    "gains vigilance if it's white": (
        ["(what: [Type(Creature), ControlledBy(You)], min: N(0))"],
        [
            "Lasting(what: Target(0), does: [Boost(power: N(2), toughness: N(0))]), "
            "If(cond: Is(Target(0), [Color(Red)]), then: [Lasting(what: Target(0), does: [Gain([Keyword(Trample)])])]), "
            "If(cond: Is(Target(0), [Color(White)]), then: [Lasting(what: Target(0), does: [Gain([Keyword(Vigilance)])])])",
        ],
    ),
    "return all creatures to their owners' hands. For each opponent who controlled a creature returned this way, you create two "
    '1/1 blue Faerie creature tokens with flying and "This token can block only creatures with flying."': (
        [],
        [
            'Note(what: Those(Controller(All([Type(Creature)])), [Opponent]), slot: "player")',
            "Move(what: All([Type(Creature)]), to: Hand)",
            f'Create(count: Times(2, Count({PLAYER})), token: New(colors: [Blue], types: [Creature], subtypes: ["Faerie"], '
            "power: N(1), toughness: N(1), abilities: [Keyword(Flying), "
            "Cant(what: Block(what: [This], whom: [Not(Has(Flying))]))]))",
        ],
    ),
    "draw a card, then exile a card from your hand. If cards with five or more different mana values are exiled with ~, you gain "
    "5 life, untap ~, and transform it": (
        [],
        [
            f'Draw(who: You), Choose(from: [In(Hand), {MINE}], slot: "one"), Move(what: {ONE}, to: Exile, slot: "exiled"), '
            'Link("exiled")',
            'If(cond: Compare(Different(ManaValue, Those(Linked("exiled"), [In(Exile)])), Ge, N(5)), '
            "then: [GainLife(who: You, amount: N(5)), Untap(This), Transform(This)])",
        ],
    ),
    "search your library for up to four creature cards with different powers and reveal them. An opponent chooses two of those "
    "cards. Shuffle the chosen cards into your library and put the rest into your hand": (
        [],
        [
            'Search(what: [Type(Creature)], max: N(4), reveal: true, together: [Different(Power)], slot: "all")',
            f"{OPPONENT}, Choose(who: {PLAYER}, from: [In(Library), Among({ALL})], min: N(2), max: N(2), "
            f'slot: "one"), Move(what: Those({ALL}, [Not(Among({ONE}))]), to: Hand), Shuffle()',
        ],
    ),
    "choose any number of creatures with different powers. Those creatures gain double strike until end of turn": (
        [],
        [
            f'Choose(from: [Type(Creature)], min: N(0), max: {MANY}, together: [Different(Power)], slot: "one"), '
            f"Lasting(what: {ONE}, does: [Gain([Keyword(DoubleStrike)])])",
        ],
    ),
    "roll two d10 and choose one result. Return a creature card from your graveyard to the battlefield with a number of +1/+1 "
    "counters on it equal to that result. Then each opponent loses X life and you gain X life, where X is the other result": (
        [],
        [
            TWO_RESULTS.replace("sides: 4", "sides: 10"),
            f'Choose(from: [In(Graveyard), Type(Creature), {MINE}], slot: "one"), '
            f'Move(what: {ONE}, to: Battlefield, counters: [("+1/+1", Stored("much"))])',
            'LoseLife(who: Opponents, amount: Stored("other")), GainLife(who: You, amount: Stored("other"))',
        ],
    ),
    "you may pay {E}. If you do, untap equipped creature, then put your choice of a menace, trample, or lifelink counter on it": (
        [],
        [
            "MayPay(cost: [Energy(N(1))], then: [Untap(Host(This)), If(cond: Is(Host(This), []), then: ["
            'ChooseWord(from: Named(["menace", "trample", "lifelink"]), slot: "kind"), '
            + ", ".join(
                f'If(cond: Chose("kind", "{x}"), then: [PutCounters(kind: "{x}", on: Host(This))])'
                for x in ("menace", "trample", "lifelink")
            )
            + "])])",
        ],
    ),
    "choose target creature. When that creature dies this turn, search your library for a creature card with lesser mana value, "
    "put it onto the battlefield tapped, then shuffle": (
        ["(what: [Type(Creature)])"],
        [
            'Note(what: Target(0), slot: "one")',
            f"Delayed(ability: (when: Moves(what: [Among({ONE})], from: Battlefield, to: Graveyard), body: (effects: ["
            'Search(what: [Type(Creature), ManaValue(Lt, ManaValue(Triggering))], slot: "it"), '
            f"Move(what: {IT}, to: Battlefield, tapped: true), Shuffle()])), this_turn: true, next: true)",
        ],
    ),
    "target opponent chooses a creature they control. You gain control of it": (
        ["(what: [Opponent])"],
        [
            'Choose(who: Target(0), from: [Type(Creature), ControlledBy(Target(0))], slot: "it"), '
            f"Lasting(what: {IT}, does: [Control(You)], until: Forever)",
        ],
    ),
    "choose a creature you control. Each other creature you control becomes a copy of that creature until end of turn": (
        [],
        [
            'Choose(from: [Type(Creature), ControlledBy(You)], slot: "it"), BecomeCopy(what: All([Type(Creature), '
            f"ControlledBy(You), Not(Among({IT}))]), of: {IT}, until: EndOfTurn)",
        ],
    ),
    "exile a permanent card from your graveyard at random, then create a tapped token that's a copy of that card. If the exiled "
    "card is a land card, repeat this process": (
        [],
        [
            f'Process(does: [Choose(from: [In(Graveyard), {MINE}, Not({SPELLS})], random: true, slot: "one"), '
            f'Move(what: {ONE}, to: Exile, slot: "it"), Create(token: CopyOf(of: {IT}), tapped: true)], '
            f"again: Is({IT}, [Type(Land)]))",
        ],
    ),
    "you may reveal your hand. If cards with at least six different mana values are revealed this way, that player loses the "
    "game": (
        ["when Damage(source: [This], to: [Opponent]"],
        [
            f"May(then: [Reveal(what: All([In(Hand), {MINE}])), "
            f"If(cond: Compare(Different(ManaValue, All([In(Hand), {MINE}])), Ge, N(6)), then: [LoseGame(TriggeringPlayer)])])",
        ],
    ),
    # ---- The fifth part ----
    "choose up to four target creatures you don't control. For each of them, that creature's controller faces a villainous choice "
    "— That creature becomes a 1/1 white Human creature and loses all abilities, or you create a token that's a copy of it": (
        ["(what: [Type(Creature), Not(ControlledBy(You))], min: N(0), max: N(4))"],
        [
            f'ForEach(what: Target(0), slot: "one", do: [VillainousChoice(who: Controller({ONE}), slot: "they", options: ['
            f'[Lasting(what: {ONE}, does: [LoseAbilities, CardTypes(types: [Creature]), Subtypes(types: ["Human"]), '
            f"Colors(colors: [White]), Base(power: N(1), toughness: N(1))], until: Forever)], "
            f"[Create(token: CopyOf(of: {ONE}))]])])",
        ],
    ),
    "you may cast the exiled card without paying its mana cost. If you do, return ~ to its owner's hand": (
        [],
        [
            f'Note(what: Those(Linked("exiled"), [In(Exile)]), slot: "it"), CastFree(what: {IT}), '
            f"If(cond: Exists([In(Stack), Among(Now({IT}))]), then: [Move(what: This, to: Hand)])",
        ],
    ),
    "reveal the top X cards of your library, where X is its power. Put any number of creature and/or Vehicle cards with different "
    "powers from among them into your hand. Put the rest on the bottom of your library in a random order": (
        [],
        [
            look("Power(This)", shown=""),
            f'Choose(from: [In(Library), Among({TOP}), OneOf([Type(Creature), Subtype("Vehicle")])], min: N(0), max: {MANY}, '
            f'together: [Different(Power)], slot: "one"), Move(what: {ONE}, to: Hand)',
            AWAY,
        ],
    ),
    "reveal a card in your hand, then put that card onto the battlefield if it has the same name as a permanent": (
        [],
        [
            f'Choose(from: [In(Hand), {MINE}], slot: "one"), Reveal(what: {ONE}), '
            f"If(cond: Exists([NameOf({ONE})]), then: [Move(what: {ONE}, to: Battlefield)])",
        ],
    ),
    "it deals X damage to any target, target player draws X cards, and you gain X life, where X is the number of different color "
    "pairs among permanents you control that are exactly two colors": (
        ["when Damage(source: [This]", "(what: [AnyTarget])", "(what: [Player])"],
        [
            'Remember(slot: "much", value: N(0))',
            *(
                f"If(cond: Exists([Color({a}), Color({b}), "
                + ", ".join(f"Not(Color({c}))" for c in COLORS if c not in (a, b))
                + ', ControlledBy(You)]), then: [Remember(slot: "much", value: Sum([Stored("much"), N(1)]))])'
                for i, a in enumerate(COLORS)
                for b in COLORS[i + 1 :]
            ),
            'Damage(to: Target(0), amount: Stored("much")), Draw(who: Target(1), count: Stored("much")), '
            'GainLife(who: You, amount: Stored("much"))',
        ],
    ),
    "choose target permanent you control. Draw a card, then another player of your choice may gain control of that permanent": (
        ["(what: [ControlledBy(You)])"],
        [
            'Draw(who: You), Choose(from: [Player, Not(Among(You))], slot: "player")',
            f"If(cond: Is(Target(0), []), then: [May(who: {PLAYER}, then: ["
            f"Lasting(what: Target(0), does: [Control({PLAYER})], until: Forever)])])",
        ],
    ),
    "create two tokens that are copies of target permanent an opponent controls. They gain haste. At the beginning of the next "
    "end step, sacrifice them": (
        ["(what: [ControlledBy(Opponents)])"],
        [
            'Create(count: N(2), token: CopyOf(of: Target(0)), slot: "it")',
            f"Lasting(what: {IT}, does: [Gain([Keyword(Haste)])], until: Forever)",
            f"Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: ["
            f"Sacrifice(who: You, what: [Among({IT})], count: {MANY})])), next: true)",
        ],
    ),
    "for each player, destroy up to one nonbasic land that player controls. For each land destroyed this way, its controller may "
    "search their library for a basic land card, put it onto the battlefield tapped, then shuffle": (
        [],
        [
            'ForEach(what: Players, slot: "p", do: [Choose(from: [Type(Land), Not(Supertype(Basic)), ControlledBy(Slot("p"))], '
            f'min: N(0), slot: "one"), Note(what: Each([{ALL}, {ONE}]), slot: "all")]), Destroy({ALL})',
            # What is there still wasn't destroyed.
            f'ForEach(what: {ALL}, slot: "two", do: [If(cond: Not(Is(Now(Slot("two")), [In(Battlefield)])), then: [Note(what: Controller(Slot("two")), '
            f'slot: "player"), May(who: {PLAYER}, then: [Search(who: {PLAYER}, what: [Supertype(Basic), Type(Land)], '
            f'slot: "it"), Move(what: {IT}, to: Battlefield, tapped: true, under: Player({PLAYER})), Shuffle(who: {PLAYER})])])])',
        ],
    ),
    "destroy X target artifacts and/or creatures. For each permanent destroyed this way, its controller reveals cards from the "
    "top of their library until an artifact or creature card is revealed and exiles that card. Those players put the exiled "
    "cards onto the battlefield, then shuffle": (
        ["(what: [OneOf([Type(Artifact), Type(Creature)])], min: X, max: X)"],
        [
            "Destroy(Target(0))",
            'ForEach(what: Target(0), slot: "two", do: [If(cond: Not(Is(Now(Slot("two")), [In(Battlefield)])), then: [Note(what: Controller(Slot("two")), '
            f'slot: "p"), Note(what: Each([{PLAYER}, Slot("p")]), slot: "player"), '
            'Note(what: TopUntil(of: Slot("p"), what: [OneOf([Type(Artifact), Type(Creature)])]), slot: "top"), '
            f"Reveal(what: {TOP}), Move(what: Those({TOP}, [OneOf([Type(Artifact), Type(Creature)])]), to: Exile, "
            f'slot: "it"), Note(what: Each([{ALL}, {IT}]), slot: "all")])])',
            f"Move(what: {ALL}, to: Battlefield, under: Owner), Shuffle(who: {PLAYER})",
        ],
    ),
    "destroy target artifact or creature you don't control. If that permanent is destroyed this way, its controller exiles cards "
    "from the top of their library until they exile a nonland card, then they may cast that card without paying its mana cost": (
        ["(what: [OneOf([Type(Artifact), Type(Creature)]), Not(ControlledBy(You))])"],
        [
            f'Note(what: Controller(Target(0)), slot: "player"), Note(what: Target(0), slot: "one"), Destroy({ONE})',
            f"If(cond: Not(Is(Now({ONE}), [In(Battlefield)])), then: [ExileUntil(who: {PLAYER}, until: [Not(Type(Land))], "
            f'slot: "it", all: "top"), CastFree(who: {PLAYER}, what: {IT})])',
        ],
    ),
    "exile up to one target artifact, up to one target creature, up to one target enchantment, up to one target planeswalker, "
    "and/or up to one target land. For each permanent exiled this way, its controller reveals cards from the top of their library "
    "until they reveal a card that shares a card type with it, puts that card onto the battlefield, then shuffles": (
        [
            f"(what: [Type({x})], min: N(0))"
            for x in ("Artifact", "Creature", "Enchantment", "Planeswalker", "Land")
        ],
        [
            f'Note(what: Each([{", ".join(f"Target({i})" for i in range(5))}]), slot: "all")',
            # As they were on the battlefield, by who controlled them there. [CR 608.2h]
            f'Note(what: {ALL}, slot: "were"), Move(what: {ALL}, to: Exile)',
            f'ForEach(what: Slot("were"), slot: "two", do: [If(cond: Not(Is(Now(Slot("two")), [In(Battlefield)])), then: ['
            f'Note(what: Controller(Slot("two")), slot: "player"), '
            f'Note(what: TopUntil(of: {PLAYER}, what: [SharesCardType(Slot("two"))]), slot: "top"), Reveal(what: {TOP}), '
            f'Move(what: Those({TOP}, [SharesCardType(Slot("two"))]), to: Battlefield, under: Player({PLAYER})), '
            f"Shuffle(who: {PLAYER})])])",
        ],
    ),
    "tap it and up to one target creature an opponent controls. They don't untap during their controllers' next untap steps": (
        [
            "when Moves(what: [This], to: Battlefield",
            "(what: [Type(Creature), ControlledBy(Opponents)], min: N(0))",
        ],
        [
            'Note(what: Each([This, Target(0)]), slot: "all")',
            f'Tap({ALL}), ForEach(what: {ALL}, slot: "one", do: [Rules(rules: [Cant(what: UntapInStep([Among({ONE})]))], '
            f"until: AfterUntap(Controller({ONE})))])",
        ],
    ),
    "exile the top six cards of your library. You may cast a Vehicle or artifact creature spell from among them. Then put the "
    "rest on the bottom of your library in a random order": (
        [],
        [
            'Move(what: Top(count: N(6)), to: Exile, slot: "top")',
            f'Choose(from: [In(Exile), Among({TOP}), OneOf([Subtype("Vehicle"), AllOf([Type(Artifact), Type(Creature)])])], '
            f'min: N(0), slot: "one"), CastPaying(what: {ONE})',
            f"Move(what: Those({TOP}, [In(Exile)]), to: Library, bottom: true, random: true)",
        ],
    ),
    "each other player may copy that spell and may choose new targets for the copy they control": (
        ["that spell"],
        [
            'ForEach(what: Those(Players, [Player, Not(Among(TriggeringPlayer))]), slot: "p", '
            'do: [May(who: Slot("p"), then: [Copy(who: Slot("p"), what: Triggering, new_targets: true)])])',
        ],
    ),
}


def announce(t: Text, targets: list[str]) -> None:
    t.targets += targets
    t.players += [x.startswith(("(what: [Player]", "(what: [Opponent]")) for x in targets]


@rule(
    "(?:[Tt]hen )?("
    + "|".join(
        f"(?i:{said[0]}){re.escape(said[1:])}" for said in sorted(SINGLE, key=len, reverse=True)
    )
    + ")"
)
def single(t: Text, m: re.Match[str]) -> list[str]:
    targets, does = SINGLE[m[1][0].lower() + m[1][1:]]
    if targets == ["chosen target"]:
        if len(t.targets) != 1 or "chosen target" not in t.notes or "max: " in t.targets[0]:
            raise Refused(m[0])
    elif targets == ["that player"]:
        if t.targets or not t.that_player:
            raise Refused(m[0])
        does = [d.replace("TriggeringPlayer", t.that_player) for d in does]
    elif targets and targets[0].startswith("when "):
        if t.targets or not t.when or not t.when.startswith(targets[0][5:]):
            raise Refused(m[0])
        announce(t, targets[1:])
    elif targets in (["that spell"], ["attacks"]):
        kind = "Casts(" if targets == ["that spell"] else "Attacks(what: [This]"
        if t.targets or not t.when.startswith(kind):
            raise Refused(m[0])
    elif t.targets:
        raise Refused(m[0])
    else:
        announce(t, targets)
    if re.search(r"\b(?:chooses?|[Ee]ach of|[Dd]estroy) X\b", m[0]):
        does = [d.replace("min: X, max: X", f"min: {t.x()}, max: {t.x()}") for d in does]
    if "cast up to X instant" in m[0]:
        t.notes["casts"] = "X"
    t.unclear = t.gone = True
    return list(does)


@rule(
    r"roll a d20 and subtract the number of cards in your hand\. If the result is 0 or less, (discard your hand)"
)
def less_than_nothing(t: Text, m: re.Match[str]) -> list[str]:
    t.notes["roll"] = "one"
    return [
        'RollDice(sides: 20, plus: Times(-1, HandSize(You)), slot: "roll")',
        f'If(cond: Compare(Stored("roll"), Le, N(0)), then: {listing(t.effects(m[1] + "."))})',
    ]


@rule(
    r"return target (creature) card and all other cards with the same name as that card from your graveyard to "
    r"(your hand|the battlefield)( tapped)?"
)
def all_of_that_name(t: Text, m: re.Match[str]) -> list[str]:
    n = len(t.targets)
    t.targets.append("(what: [In(Graveyard), OwnedBy(You), Type(Creature)])")
    t.players.append(False)
    to = "Hand" if "hand" in m[2] else "Battlefield"
    if (to == "Hand") and m[3]:
        raise Refused(m[0])
    these = f"All([In(Graveyard), OwnedBy(You), NameOf(Target({n}))])"
    t.unclear = True
    return [f"Move(what: Each([Target({n}), {these}]), to: {to}{', tapped: true' if m[3] else ''})"]


@rule(r"X is (one|two|three)")
def so_many_spells(t: Text, m: re.Match[str]) -> list[str]:
    """What the head of the table says about X, for this row."""
    if t.notes.get("casts") != "X":
        raise Refused(m[0])
    n = ("one", "two", "three").index(m[1]) + 1
    return [f"CastFree(what: Those({ALL}, [In(Exile)]))"] * n


@rule(r"exile all nontoken creatures you control, then roll a d20")
def exiled_before_a_roll(t: Text, m: re.Match[str]) -> list[str]:
    """The rows of the table are about those cards."""
    t.notes["roll"], t.notes["exiled before"] = "one", "yes"
    return [
        'Move(what: All([Type(Creature), Not(Token), ControlledBy(You)]), to: Exile, slot: "it")',
        'RollDice(sides: 20, slot: "roll")',
    ]


@rule(
    r"(return those cards to the battlefield under their owner's control, then exile them again\. )?[Rr]eturn those cards to "
    r"the battlefield under their owner's control at the beginning of the next end step"
)
def back_later(t: Text, m: re.Match[str]) -> list[str]:
    if "exiled before" not in t.notes:
        raise Refused(m[0])
    now = [
        f'Move(what: {IT}, to: Battlefield, under: Owner, slot: "it")',
        f'Move(what: {IT}, to: Exile, slot: "it")',
    ]
    back = f"Move(what: {IT}, to: Battlefield, under: Owner)"
    later = f"Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [{back}])), next: true)"
    return [*(now if m[1] else []), later]


@rule(r"roll a d20 and add the toughness of the creature you sacrificed this way")
def its_toughness(t: Text, m: re.Match[str]) -> list[str]:
    """After "each player sacrifices a nontoken creature of their choice"."""
    if t.targets or "died" not in t.notes:
        raise Refused(m[0])
    t.notes["roll"] = "one"
    mine = 'Those(Slot("gone"), [ControlledBy(You)])'
    return [f'RollDice(sides: 20, plus: Toughness({mine}), slot: "roll")']


@rule(r"each player sacrifices a nontoken creature of their choice\. (Roll a d20 and add [^.]+)")
def danse(t: Text, m: re.Match[str]) -> list[str]:
    t.notes["died"] = "gone"
    return [
        'Sacrifice(who: Players, what: [Type(Creature), Not(Token)], slot: "gone")',
        *t.effects(m[1][0].lower() + m[1][1:] + "."),
    ]


@rule(
    r"return (a|up to two) creature cards? put into (?:a graveyard|graveyards) this way to the battlefield under your control"
)
def one_that_died(t: Text, m: re.Match[str]) -> list[str]:
    if "died" not in t.notes:
        raise Refused(m[0])
    many, slot = (", min: N(0), max: N(2)", "two") if m[1] != "a" else ("", "one")
    return [
        f'Choose(from: [In(Graveyard), Type(Creature), Among(Now(Slot("gone")))]{many}, slot: "{slot}"), '
        f'Move(what: Slot("{slot}"), to: Battlefield)'
    ]
