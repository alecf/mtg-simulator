"""Cards between zones: more single cards, by what the engine has had words for since."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, line_rule, listing, more, rule
from .library import ANY_NUMBER, EXILED, chooses, first_rule, kind_of
from .library_left import HAND, forget, slots

BURIED = "In(Graveyard), OwnedBy(You)"
INSTANT = "OneOf([Type(Instant), Type(Sorcery)])"
FELL = "Happened(when: Moves(from: Battlefield, to: Graveyard))"


def aim(t: Text, what: str, more_: str = "") -> str:
    """A target, given as filters."""
    t.targets.append(f"(what: [{what}]{more_})")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


def its_word(p: str) -> str:
    """ "Web-slinging" is `WebSlinging`."""
    return "".join(x.title() for x in p.split("-"))


# ---- Cast from a graveyard, or for less ----


@more("static", r"You may cast this card from your graveyard using its ([a-z-]+) ability\.")
def by_its_word(p: Parser, m: re.Match[str]) -> list[str]:
    if m[1] == "warp":
        raise Refused("the engine lets cards be warped only out of the hand, yet")
    return [f"MayCastFrom(zones: [Graveyard], word: {its_word(m[1])})"]


@more(
    "static",
    r"You may cast ([^.]*?)spells from your graveyard using their ([a-z-]+) abilities\.",
)
def by_their_word(p: Parser, m: re.Match[str]) -> list[str]:
    f = kind_of(Text(p, it="This"), f"{m[1]}card")
    return [f"MayPlayFrom(from: Graveyard, what: {listing(f)}, word: {its_word(m[2])})"]


@more(
    "static",
    r"Once during each of your turns, you may cast (an? [^.]*?)spell from your graveyard by exiling (\w+) other cards from your graveyard in addition to "
    r"paying its other costs\.",
)
def by_exiling_others(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p, it="This")
    f = kind_of(t, re.sub(r"^an? ", "", m[1]) + "card")
    # `This` in the cost is the spell.
    cost = f"Exile(what: [{BURIED}, Other], count: {t.amount(m[2])})"
    return [f"MayPlayFrom(from: Graveyard, what: {listing(f)}, once: true, plus: [{cost}])"]


@first_rule(
    r"you may cast up to one target card of the other type from your graveyard\. If a spell cast from your graveyard this way would be put into your graveyard, "
    r"exile it instead"
)
def of_the_other_type(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(") or INSTANT not in t.when:
        raise Refused(m[0])
    ref = aim(t, f"{BURIED}, {INSTANT}, Not(SharesCardType(Triggering))", ", min: N(0)")
    forget(t)
    return [f"CastPaying(what: {ref})", *exiled_then(t, ref)]


def exiled_then(t: Text, ref: str, kind: str = "") -> list[str]:
    """What was cast is exiled on its way from the stack. Nothing if it wasn't cast."""
    slot = t.new_slot()
    gone = f'Replace(would: Move(what: [Among(Slot("{slot}"))], from: Stack, to: Graveyard), does: [To(zone: Exile)])'
    return [
        f'Note(what: Those(Now({ref}), [In(Stack){kind}]), slot: "{slot}")',
        f"Rules(rules: [{gone}], until: Forever)",
    ]


@first_rule(
    r"you may cast an artifact, instant, or sorcery spell from your graveyard\. If an instant or sorcery spell cast this way would be put into your graveyard, "
    r"exile it instead"
)
def one_of_three(t: Text, m: re.Match[str]) -> list[str]:
    those = t.new_slot()
    forget(t)
    f = "OneOf([Type(Artifact), Type(Instant), Type(Sorcery)])"
    ref = f'Slot("{those}")'
    return [
        f'Note(what: All([{BURIED}]), slot: "{those}")',
        f"CastPaying(what: {ref}, only: [{f}])",
        *exiled_then(t, ref, f", {INSTANT}"),
    ]


@first_rule(r"you may cast (an? [^.]*?)spell from among cards you own exiled with ~")
def of_yours_exiled(t: Text, m: re.Match[str]) -> list[str]:
    f = kind_of(t, re.sub(r"^an? ", "", m[1]) + "card")
    forget(t)
    return [f"CastPaying(what: Those({EXILED}, [In(Exile), OwnedBy(You)]), only: {listing(f)})"]


@first_rule(
    r"that player exiles it\. If the player does, they may cast a spell from among other cards exiled with ~ without paying its mana cost"
)
def another_from_the_pool(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts("):
        raise Refused(m[0])
    slot = t.new_slot()
    forget(t)
    others = f'Those({EXILED}, [In(Exile), Not(Among(Slot("{slot}")))])'
    return [
        f'Move(what: Those(Triggering, [In(Stack)]), to: Exile, slot: "{slot}")',
        f'If(cond: Is(Slot("{slot}"), []), then: [CastFree(who: TriggeringPlayer, what: {others})])',
    ]


@first_rule(
    r"counter (target spell)\. If that spell is countered this way, exile it instead of putting it into its owner's graveyard, then you may cast it without "
    r"paying its mana cost"
)
def take_it_over(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target(m[1])
    forget(t)
    gone = f"Those(Now({ref}), [In(Exile)])"
    return [f"CounterTo(what: {ref}, to: Exile)", f"CastFree(what: {gone})"]


@first_rule(
    r"exile (target instant or sorcery card from your graveyard) and (target instant or sorcery card from an opponent's graveyard)\. Copy those cards\. Cast the "
    r"copies if able without paying their mana costs"
)
def one_of_each_side(t: Text, m: re.Match[str]) -> list[str]:
    mine = t.target(m[1])
    theirs = aim(t, f"{INSTANT}, In(Graveyard), OwnedBy(Opponents)")
    gone, copies = slots(t, 2)
    forget(t)
    return [
        f'Move(what: Each([{mine}, {theirs}]), to: Exile, slot: "{gone}")',
        f'CopyCard(what: Slot("{gone}"), slot: "{copies}")',
        f'CastFree(what: Slot("{copies}"), must: true, any_number: true)',
    ]


@first_rule(
    r"you may cast up to one target instant card and/or up to one target sorcery card from your graveyard each with mana value X or less without paying their mana "
    r"costs\. If a spell cast this way would be put into your graveyard, exile it instead\. If X is 10 or more, copy each of those spells twice\. You may choose new "
    r"targets for the copies"
)
def finale(t: Text, m: re.Match[str]) -> list[str]:
    x = t.x()
    both = [
        aim(t, f"Type({kind}), {BURIED}, ManaValue(Le, {x})", ", min: N(0)")
        for kind in ("Instant", "Sorcery")
    ]
    cast = t.new_slot()
    forget(t)
    ref = f"Each({listing(both)})"
    return [
        f'CastFree(what: {ref}, any_number: true, slot: "{cast}")',
        *exiled_then(t, ref),
        f"If(cond: Compare({x}, Ge, N(10)), then: ["
        f'ForEach(what: Slot("{cast}"), slot: "one of {cast}", do: ['
        f'Copy(what: Slot("one of {cast}"), count: N(2), new_targets: true)])])',
    ]


@first_rule(
    r"you may cast that card by paying an amount of \{E\} equal to its mana value rather than paying its mana cost"
)
def for_energy(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.thing("that card")
    forget(t)
    return [f"CastFor(what: {ref}, cost: [Energy(ManaValue({ref}))])"]


@first_rule(r"you may cast it from your graveyard")
def once_discarded(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Discards("):
        raise Refused(m[0])
    forget(t)
    return ["CastPaying(what: Those(Now(Triggering), [In(Graveyard)]))"]


@first_rule(
    r"you may look at that player's hand\. If you do, you may cast a spell from among those cards without paying its mana cost"
)
def out_of_their_hand(t: Text, m: re.Match[str]) -> list[str]:
    hand = HAND.format(t.player("that player"))
    forget(t)
    return [f"May(then: [Reveal(what: {hand}, to: You), CastFree(what: {hand})])"]


@first_rule(
    r"each player mills that many cards\. For each player, you may cast a card that player milled this way without paying its mana cost"
)
def one_of_each_players(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Attacks(") or not t.together:
        raise Refused(m[0])
    n, (milled, who) = "Count(Triggering)", slots(t, 2)
    forget(t)
    theirs = f'Those(Slot("{milled}"), [In(Graveyard), OwnedBy(Slot("{who}"))])'
    return [
        f'Mill(who: Players, count: {n}, slot: "{milled}")',
        f'ForEach(what: Players, slot: "{who}", do: [CastFree(what: {theirs})])',
    ]


# ---- The next spell ----


@rule(r"as you cast spells from your hand this turn, they gain ([a-z]+)")
def as_you_cast_them(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 610.5]"""
    if m[1] not in ("cascade", "storm", "convoke", "delve", "improvise"):
        raise Refused(m[0])
    of = "Spells(cast_by: You, from: [Hand])"
    return [f"Rules(rules: [AsCast(of: {of}, gain: [Gain([Keyword({m[1].title()})])])])"]


FLASH = "AsThoughFlash(of: Next())"


@first_rule(
    r"the next (.*?)spell( of the chosen type)? you cast this turn can be cast as though it had flash"
    r"(\. That spell can't be countered\. That creature enters with an additional \+1/\+1 counter on it)?"
)
def next_with_flash(t: Text, m: re.Match[str]) -> list[str]:
    f = kind_of(t, f"{m[1]}card") if m[1] else []
    if m[2]:
        f.append('Chosen("type")')
    rules = [FLASH]
    if m[3]:
        rules += [
            'Cant(what: BeCountered([Among(Slot("it"))]))',
            'Replace(would: Enter(what: [Among(Slot("it"))]), does: [Counters(kind: "+1/+1")])',
        ]
    what = f"what: {listing(f)}, " if f else ""
    return [f"NextSpell({what}rules: {listing(rules)})"]


@first_rule(
    r"the next time you cast an instant or sorcery spell from your hand this turn, put that card into your hand instead of into your graveyard as it resolves"
)
def back_to_hand(t: Text, m: re.Match[str]) -> list[str]:
    back = (
        'Replace(would: Move(what: [Among(Slot("it"))], to: Graveyard, resolving: true), '
        "does: [To(zone: Hand)])"
    )
    return [f"NextSpell(what: [{INSTANT}, CastFrom(Hand)], rules: [{back}])"]


# ---- What is said about spells ----


@more("event", r"you cast a spell during your turn other than your first spell that turn")
def not_the_first(t: Text, m: re.Match[str]) -> str:
    t.it = "Triggering"
    t.provided += ["TurnOf(You)", "Compare(EarlierCasts(of: Triggering), Ge, N(1))"]
    return "Casts(who: You)"


@more("event", r"you play a land from exile or cast a spell from exile")
def from_exile(t: Text, m: re.Match[str]) -> str:
    casts = "Casts(who: You, what: [CastFrom(Exile)])"
    return f"AnyOf([PlaysLand(who: You, from: [Exile]), {casts}])"


ELSEWHERE = "Casts(who: You, what: [Not(CastFrom(Hand))])"


@more("each", r"spell you've cast this turn from anywhere other than your hand")
def cast_elsewhere(t: Text, m: re.Match[str]) -> str:
    return f"HowOften(when: {ELSEWHERE})"


@more("condition", r"(\w+) or more mana was spent to cast that spell")
def so_much_spent(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Casts("):
        raise Refused(m[0])
    return f"Compare(SpentOn(Triggering), Ge, {t.amount(m[1])})"


@first_rule(
    r"if eight or more mana was spent to cast that spell, sacrifice ~ and it deals that much damage to each opponent"
)
def goes_out_with_a_bang(t: Text, m: re.Match[str]) -> list[str]:
    cond = t.condition("eight or more mana was spent to cast that spell")
    does = [
        "Sacrifice(who: You, what: [This])",
        "Damage(to: Opponents, amount: SpentOn(Triggering))",
    ]
    return [f"If(cond: {cond}, then: {listing(does)})"]


@first_rule(
    r"you get an emblem with \"Whenever you cast a spell that targets one or more permanents, gain control of those permanents\.\""
)
def all_that_it_targets(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 114.2]"""
    those = "Those(TargetsOf(Triggering), [In(Battlefield)])"
    body = f"(effects: [Lasting(what: {those}, does: [Control(You)], until: Forever)])"
    when = "Casts(who: You, what: [Targets([In(Battlefield)])])"
    return [f"Emblem(abilities: [Triggered(when: {when}, body: {body})])"]


# ---- As one casts it ----


@more("cost", r"Behold an? ([A-Z]\w+) and exile it")
def behold_and_exile(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    """One of yours, or a card in your hand. [CR 701.4a]"""
    kind = t.subtype(m[1])
    ways = [
        f'[Exile(what: [{kind}, ControlledBy(You)], slot: "beheld")]',
        f'[Exile(what: [{kind}, In(Hand), OwnedBy(You), Other], slot: "beheld")]',
    ]
    return [f"OneOf([{', '.join(ways)}])"], "Battlefield"


@first_rule(r"return the exiled card to its owner's hand")
def the_beheld(t: Text, m: re.Match[str]) -> list[str]:
    if not re.search(r"behold an? \w+ and exile it", t.cards.about):
        raise Refused(m[0])
    forget(t)
    return ['Move(what: Those(Now(PaidWith("beheld")), [In(Exile)]), to: Hand)']


@more(
    "each",
    r"other ([A-Z]\w+) that entered the battlefield under your control this turn",
)
def others_that_came(t: Text, m: re.Match[str]) -> str:
    """Others than the one that is spoken of."""
    if t.it != "Triggering":
        raise Refused(m[0])
    what = f"{t.subtype(m[1])}, ControlledBy(You), Not(Among(Triggering))"
    return f"HowOften(when: Moves(what: [{what}], to: Battlefield))"


@line_rule(
    r"As an additional cost to cast this spell, blight X\. X can't be greater than the greatest toughness among creatures you control\.",
)
def blight_so_much(p: Parser, m: re.Match[str]) -> list[str]:
    most = "Highest(Toughness, All([Type(Creature), ControlledBy(You)]))"
    return [f"AdditionalCost([XIs(Le, {most}), Blight(count: X)])"]


@more(
    "cost",
    r"Exile (\w+) ([a-z ]*?cards) from a single graveyard",
)
def from_a_single_one(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    f = [*kind_of(t, m[2]), "In(Graveyard)"]
    n = t.amount(m[1])
    return [f"Exile(what: {listing(f)}, count: {n}, together: [SamePlayer])"], "Battlefield"


@first_rule(r"put a \+1/\+1 counter on it for each (other [A-Z]\w+ that entered [^.]+ this turn)")
def grows_by_the_others(t: Text, m: re.Match[str]) -> list[str]:
    return [f'PutCounters(kind: "+1/+1", count: {t.each(m[1])}, on: Triggering)']


@first_rule(r"~ deals (\w+) damage to each opponent and each creature they control")
def all_on_that_side(t: Text, m: re.Match[str]) -> list[str]:
    to = "Each([Opponents, All([Type(Creature), ControlledBy(Opponents)])])"
    return [f"Damage(to: {to}, amount: {t.amount(m[1])})"]


@first_rule(r"you may (add [^.]+\. This mana can't be spent [^.]+)")
def may_have_mana(t: Text, m: re.Match[str]) -> list[str]:
    return [f"May(then: {listing(t.effects(f'{m[1]}.'))})"]


@more(
    "static",
    r"Creatures you control with no abilities can't be blocked by creatures with abilities\.",
)
def plain_ones_get_by(p: Parser, m: re.Match[str]) -> list[str]:
    plain = "[Type(Creature), ControlledBy(You), NoAbilities]"
    return [f"Cant(what: Block(what: [Type(Creature), Not(NoAbilities)], whom: {plain}))"]


# ---- Hands ----


@first_rule(
    r"look at (target opponent)'s hand\. You may exile (an? [^.]*?card) from it until ~ leaves the battlefield"
)
def held_for_now(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 610.3]"""
    ref, slot = t.target(m[1]), t.new_slot()
    f = ["In(Hand)", f"OwnedBy({ref})", *kind_of(t, re.sub(r"^an? ", "", m[2]))]
    forget(t)
    return [
        f"Reveal(what: {HAND.format(ref)}, to: You)",
        chooses("You", f, "N(0)", "N(1)", slot, False, False),
        f'ExileUntilLeaves(what: Slot("{slot}"))',
    ]


@first_rule(r"each opponent exiles a card from their hand until ~ leaves the battlefield")
def each_holds_one(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    f = ["In(Hand)", "OwnedBy(Opponents)"]
    return [
        chooses("Opponents", f, "N(1)", "N(1)", slot, False, False),
        f'ExileUntilLeaves(what: Slot("{slot}"))',
    ]


@first_rule(
    r"draw cards equal to the number of cards in defending player's hand minus the number of cards in your hand\. If you didn't draw cards this way, you may put a "
    r"creature card from your hand onto the battlefield"
)
def catch_up(t: Text, m: re.Match[str]) -> list[str]:
    drawn, one = slots(t, 2)
    forget(t)
    n = "Max([Sum([HandSize(Defender), Times(-1, HandSize(You))]), N(0)])"
    f = ["In(Hand)", "OwnedBy(You)", "Type(Creature)"]
    put = [
        chooses("You", f, "N(0)", "N(1)", one, False, False),
        f'Move(what: Slot("{one}"), to: Battlefield)',
    ]
    return [
        f'Draw(who: You, count: {n}, slot: "{drawn}")',
        f'If(cond: Not(Is(Slot("{drawn}"), [])), then: {listing(put)})',
    ]


@more(
    "static",
    r"If a spell or ability an opponent controls causes you to discard a card, you may reveal that card and put it on top of your library instead of putting it "
    r"anywhere else\.",
)
def saved_on_top(p: Parser, m: re.Match[str]) -> list[str]:
    would = "Move(what: [OwnedBy(You)], discard: true, caused_by: Some(Opponents))"
    return [f"Replace(would: {would}, may: true, does: [To(zone: Library, reveal: true)])"]


@line_rule(
    r"Tap two untapped creatures you control: You may put a creature card from your hand that shares a creature type with each creature tapped this way "
    r"onto the battlefield\."
)
def like_both(p: Parser, m: re.Match[str]) -> list[str]:
    """Each of the two has a name, as each is asked about by itself."""
    both = ("one tapped", "other tapped")
    f = ["In(Hand)", "OwnedBy(You)", "Type(Creature)"]
    f += [f'SharesCreatureType(Slot("{x}"))' for x in both]
    cost = [f'TapUntapped(what: [Type(Creature)], slot: "{x}")' for x in both]
    put = f'{chooses("You", f, "N(0)", "N(1)", "it", False, False)}, Move(what: Slot("it"), to: Battlefield)'
    return [f"Activated(cost: {listing(cost)}, body: (effects: [{put}]))"]


@first_rule(
    r"reveal up to five nonland cards from your hand\. For each of those cards that has the same mana value as another card revealed this way, "
    r"(create a Treasure token)"
)
def pairs_and_more(t: Text, m: re.Match[str]) -> list[str]:
    those, one = slots(t, 2)
    forget(t)
    f = ["In(Hand)", "OwnedBy(You)", "Not(Type(Land))"]
    ref, it = f'Slot("{those}")', f'Slot("{one}")'
    twin = f"Is(Those({ref}, [ManaValue(Eq, ManaValue({it})), Not(Among({it}))]), [])"
    return [
        chooses("You", f, "N(0)", "N(5)", those, False, False),
        f"Reveal(what: {ref})",
        f'ForEach(what: {ref}, slot: "{one}", do: [If(cond: {twin}, then: {listing(t.clause(m[1]))})])',
    ]


@first_rule(
    r"reveal any number of cards with \{X\} in their mana cost in your hand\. Add \{C\}\{C\} for each card revealed this way\. Spend this mana only on costs that "
    r"contain \{X\}"
)
def for_each_x(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    n = f'Times(2, Count(Slot("{slot}")))'
    return [
        chooses(
            "You", ["In(Hand)", "OwnedBy(You)", "HasX"], "N(0)", ANY_NUMBER, slot, False, False
        ),
        f'Reveal(what: Slot("{slot}"))',
        f"AddManaOf(choices: These([Colorless]), count: {n}, only: [ForX])",
    ]


# ---- Libraries ----


@first_rule(
    r"put (target nonland permanent) into its owner's library just beneath the top X cards of that library"
)
def so_far_down(t: Text, m: re.Match[str]) -> list[str]:
    """On the bottom, if there are fewer. [CR 401.7]"""
    ref = t.target(m[1])
    forget(t)
    return [f"Move(what: {ref}, to: Library, beneath: {t.x()})"]


@first_rule(
    r"put the bottom card of your library into your graveyard\. If it's a creature card with power less than or equal to ~'s power, put it onto the battlefield"
)
def from_the_bottom(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    forget(t)
    fits = "[In(Graveyard), Type(Creature), Power(Le, Power(This))]"
    return [
        f'Move(what: Bottom(), to: Graveyard, slot: "{slot}")',
        f'If(cond: Is(Slot("{slot}"), {fits}), then: [Move(what: Slot("{slot}"), to: Battlefield)])',
    ]


@first_rule(
    r"exile cards from the top of your library until you exile a nonland card, then put that card into your hand\. If the card's mana value is (\d+) or greater, "
    r"repeat this process\. ~ deals 1 damage to you for each card put into your hand this way"
)
def until_a_cheap_one(t: Text, m: re.Match[str]) -> list[str]:
    one, all_ = slots(t, 2)
    forget(t)
    n = 'Stored("taken")'
    again = f'Compare(ManaValue(Slot("{one}")), Ge, N({m[1]}))'
    does = [
        f'Note(what: Each([]), slot: "{one}")',
        f'ExileUntil(until: [Not(Type(Land))], slot: "{one}", all: "{all_}")',
        f'If(cond: Is(Slot("{one}"), []), then: [Move(what: Slot("{one}"), to: Hand), '
        f'Remember(slot: "taken", value: Sum([{n}, N(1)]))])',
    ]
    return [
        'Remember(slot: "taken", value: N(0))',
        f"Process(does: {listing(does)}, again: {again})",
        f"Damage(to: You, amount: {n})",
    ]


@first_rule(
    r"sacrifice X (Zombies), then reveal cards from the top of your library until you reveal a number of Zombie creature cards equal to the number of Zombies "
    r"sacrificed this way\. Put those cards onto the battlefield and the rest on the bottom of your library in a random order"
)
def new_ones_for_them(t: Text, m: re.Match[str]) -> list[str]:
    gone, pile = slots(t, 2)
    forget(t)
    n = f'Count(Slot("{gone}"))'
    kind = '[Type(Creature), Subtype("Zombie")]'
    those = f'Slot("{pile}")'
    does = [
        f'Note(what: TopUntil(what: {kind}, count: {n}), slot: "{pile}")',
        f"Reveal(what: {those})",
        f"Move(what: Those({those}, {kind}), to: Battlefield)",
        f"Move(what: Those({those}, [In(Library)]), to: Library, bottom: true, random: true)",
    ]
    return [
        f'Sacrifice(who: You, what: [Subtype("Zombie")], count: {t.x()}, slot: "{gone}")',
        f"If(cond: Compare({n}, Ge, N(1)), then: {listing(does)})",
    ]


@first_rule(
    r"exile the top three cards of your library in a face-down pile, then exile the top three cards of your library in another face-down pile\. Look at the cards "
    r"in each pile, then turn a pile of your choice face up\. An opponent chooses one of those piles\. Put that pile into your hand and the other into your graveyard"
)
def two_piles(t: Text, m: re.Match[str]) -> list[str]:
    first, second, who = slots(t, 3)
    up, taken = f"face up {first}", f"taken {first}"
    names = ("the first pile", "the second pile")
    piles = dict(zip(names, (f'Slot("{first}")', f'Slot("{second}")'), strict=True))
    forget(t)
    choice = 'from: Named(["the first pile", "the second pile"])'

    def by(slot: str, one: str, other: str) -> str:
        return f'If(cond: Chose("{slot}", "{names[0]}"), then: {one}, or_else: {other})'

    def shown(pile: str) -> str:
        return f"[TurnFaceUp({pile}), Reveal(what: {pile})]"

    def dealt(mine: str, other: str) -> str:
        return f"[Move(what: {mine}, to: Hand), Move(what: {other}, to: Graveyard)]"

    a, b = piles.values()
    return [
        f'Move(what: Top(count: N(3)), to: Exile, face_down: (), slot: "{first}")',
        f'Move(what: Top(count: N(3)), to: Exile, face_down: (), slot: "{second}")',
        f"Reveal(what: Each([{a}, {b}]), to: You)",
        f'ChooseWord({choice}, slot: "{up}")',
        by(up, shown(a), shown(b)),
        f'Choose(from: [Opponent], slot: "{who}")',
        f'ChooseWord(who: Slot("{who}"), {choice}, slot: "{taken}")',
        by(taken, dealt(a, b), dealt(b, a)),
    ]


ALL_THEIRS = "Each([All([In(Hand)]), All([])])"


@first_rule(
    r"each player shuffles all cards from their hand and all permanents they own into their library, then draws that many cards\. Each player may put any number of "
    r"land cards from their hand onto the battlefield"
)
def begin_anew(t: Text, m: re.Match[str]) -> list[str]:
    all_, who, lands = slots(t, 3)
    forget(t)
    n = f'Count(Those(Slot("{all_}"), [OwnedBy(Slot("{who}"))]))'
    f = ["In(Hand)", "OwnedBy(Players)", "Type(Land)"]
    return [
        f'Note(what: {ALL_THEIRS}, slot: "{all_}")',
        f'Move(what: Slot("{all_}"), to: Library)',
        "Shuffle(who: Players)",
        f'ForEach(what: Players, slot: "{who}", do: [Draw(who: Slot("{who}"), count: {n})])',
        chooses("Players", f, "N(0)", ANY_NUMBER, lands, False, False),
        f'Move(what: Slot("{lands}"), to: Battlefield, under: Owner)',
    ]


@first_rule(
    r"each player shuffles all permanents they own into their library, then reveals that many cards from the top of their library\. Each player puts all artifact, "
    r"creature, and land cards revealed this way onto the battlefield, then does the same for enchantment cards, then puts all cards revealed this way that weren't "
    r"put onto the battlefield on the bottom of their library"
)
def shaken_up(t: Text, m: re.Match[str]) -> list[str]:
    all_, who, shown, rest = slots(t, 4)
    forget(t)
    p, those = f'Slot("{who}")', f'Slot("{shown}")'
    n = f'Count(Those(Slot("{all_}"), [OwnedBy({p})]))'
    left = f"In(Library), Among({those})"
    count = f"Count(Those({those}, [In(Library), OwnedBy({p})]))"
    back = [
        f'Choose(who: {p}, from: [{left}, OwnedBy({p})], min: {count}, max: {count}, ordered: true, slot: "{rest}")',
        f'Move(what: Slot("{rest}"), to: Library, bottom: true)',
    ]
    return [
        f'Note(what: All([]), slot: "{all_}")',
        f'Move(what: Slot("{all_}"), to: Library)',
        "Shuffle(who: Players)",
        f'Note(what: Each([]), slot: "{shown}")',
        f'ForEach(what: Players, slot: "{who}", do: ['
        f'Note(what: Each([{those}, Top(of: {p}, count: {n})]), slot: "{shown}")])',
        f"Reveal(what: {those})",
        f"Move(what: Those({those}, [OneOf([Type(Artifact), Type(Creature), Type(Land)])]), to: Battlefield, under: Owner)",
        f"Move(what: Those({those}, [In(Library), Type(Enchantment)]), to: Battlefield, under: Owner)",
        f'ForEach(what: Players, slot: "{who}", do: {listing(back)})',
    ]


@first_rule(
    r"two target players each reveal the top card of their library\. They each lose life equal to the mana value of the card revealed by the other player\. Then "
    r"they each put the card they revealed into their hand"
)
def for_the_others(t: Text, m: re.Match[str]) -> list[str]:
    ref = f"Target({len(t.targets)})"
    t.targets.append("(what: [Player], min: N(2), max: N(2))")
    t.players.append(True)
    those, who = slots(t, 2)
    forget(t)
    cards = f'Slot("{those}")'
    other = f'ManaValue(Those({cards}, [Not(OwnedBy(Slot("{who}")))]))'
    return [
        f'Note(what: Top(of: {ref}), slot: "{those}")',
        f"Reveal(what: {cards})",
        f'ForEach(what: {ref}, slot: "{who}", do: [LoseLife(who: Slot("{who}"), amount: {other})])',
        f"Move(what: {cards}, to: Hand)",
    ]


@first_rule(
    r"reveal the top card of your library\. Any opponent may have you put that card into your graveyard\. If a player does, ~ deals damage to that player equal to "
    r"that card's mana value\. Otherwise, put that card into your hand"
)
def unless_somebody_minds(t: Text, m: re.Match[str]) -> list[str]:
    """They are asked in turn order, until one of them does."""
    card, did, who = slots(t, 3)
    forget(t)
    one, them = f'Slot("{card}")', f'Slot("{did}")'
    nobody = f"Not(Is({them}, [Player]))"
    asked = f'May(who: Slot("{who}"), then: [Note(what: Slot("{who}"), slot: "{did}")])'
    buried = f"Move(what: {one}, to: Graveyard), Damage(to: {them}, amount: ManaValue({one}))"
    return [
        f'Note(what: Top(), slot: "{card}")',
        f"Reveal(what: {one})",
        f'Note(what: Each([]), slot: "{did}")',
        f'ForEach(what: Opponents, slot: "{who}", do: [If(cond: {nobody}, then: [{asked}])])',
        f"If(cond: {nobody}, then: [Move(what: {one}, to: Hand)], or_else: [{buried}])",
    ]


@first_rule(
    r"exile cards from the top of your library until you exile two (nonland cards with mana value 4 or less)\. You may cast one of those two cards without paying "
    r"its mana cost\. Put one of them into your hand\. Then put the other cards exiled this way on the bottom of your library in a random order"
)
def one_of_two(t: Text, m: re.Match[str]) -> list[str]:
    two, all_, one = slots(t, 3)
    f = listing(kind_of(t, m[1]))
    forget(t)
    return [
        f'ExileUntil(until: {f}, count: N(2), slot: "{two}", all: "{all_}")',
        f'CastFree(what: Slot("{two}"))',
        f'Choose(from: [In(Exile), Among(Slot("{two}"))], slot: "{one}")',
        f'Move(what: Slot("{one}"), to: Hand)',
        f'Move(what: Those(Slot("{all_}"), [In(Exile)]), to: Library, bottom: true, random: true)',
    ]


@first_rule(
    r"you may search your library for (a creature card) with the same total power and toughness, put it onto the battlefield, then shuffle"
)
def as_big_together(t: Text, m: re.Match[str]) -> list[str]:
    if t.it != "Triggering":
        raise Refused(m[0])
    slot = t.new_slot()
    forget(t)
    size = "Sum([Power(Triggering), Toughness(Triggering)])"
    return [
        f'May(then: [Search(what: [Type(Creature), PowerAndToughness(Eq, {size})], slot: "{slot}"), '
        f'Move(what: Slot("{slot}"), to: Battlefield), Shuffle()])'
    ]


@first_rule(
    r"target opponent exiles cards from the top of their library until they exile an instant, sorcery, or creature card\. You may cast that card without paying its "
    r"mana cost\. If you cast a creature spell this way, it gains haste and \"At the beginning of the end step, sacrifice (?:this creature|~)\.\""
)
def drawn_from_theirs(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target("target opponent")
    one, all_, cast = slots(t, 3)
    forget(t)
    f = "[OneOf([Type(Instant), Type(Sorcery), Type(Creature)])]"
    end = "Triggered(when: Step(step: End, whose: Players), body: (effects: [Sacrifice(who: You, what: [This])]))"
    gain = f'Lasting(what: Slot("{cast}"), does: [Gain([Keyword(Haste), {end}])], until: Forever)'
    return [
        f'ExileUntil(who: {ref}, until: {f}, slot: "{one}", all: "{all_}")',
        f'CastFree(what: Slot("{one}"), slot: "{cast}")',
        f'If(cond: Is(Slot("{cast}"), [Type(Creature)]), then: [{gain}])',
    ]


# ---- Graveyards ----


@first_rule(
    r"exile target creature card from an opponent's graveyard that was put there from the battlefield this turn, then create X Treasure tokens, where X is the "
    r"exiled card's power"
)
def freshly_dead(t: Text, m: re.Match[str]) -> list[str]:
    ref = aim(t, f"Type(Creature), In(Graveyard), OwnedBy(Opponents), {FELL}")
    slot = t.new_slot()
    forget(t)
    return [
        f'Move(what: {ref}, to: Exile, slot: "{slot}")',
        f'Create(token: Named(Treasure), count: Power(Slot("{slot}")))',
    ]


@first_rule(r"return those cards from your graveyard to the battlefield")
def all_the_fallen(t: Text, m: re.Match[str]) -> list[str]:
    said = "creature cards in your graveyard that were put there from the battlefield this turn"
    if said not in t.cards.about:
        raise Refused(m[0])
    return [f"Move(what: All([{BURIED}, Type(Creature), {FELL}]), to: Battlefield)"]


@first_rule(
    r"you may return (?:this card|~) from your graveyard to the battlefield, then attach it to that creature"
)
def back_and_attached(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Moves(") or "to: Battlefield" not in t.when:
        raise Refused(m[0])
    slot = t.new_slot()
    t.works_in = "Graveyard"
    forget(t)
    return [
        f'May(then: [Move(what: This, to: Battlefield, slot: "{slot}"), Attach(what: Slot("{slot}"), to: Triggering)])'
    ]


@more("event", r"an? (\d+)/(\d+) creature you control enters")
def of_that_size(t: Text, m: re.Match[str]) -> str:
    t.it = "Triggering"
    size = f"Power(Eq, N({m[1]})), Toughness(Eq, N({m[2]}))"
    return f"Moves(what: [Type(Creature), {size}, ControlledBy(You)], to: Battlefield)"


@first_rule(
    r"you may return (?:this card|~) from your graveyard to the battlefield face up or face down"
)
def either_side_up(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    t.works_in = "Graveyard"
    forget(t)

    def back(how: str) -> str:
        return f"[Move(what: This, to: Battlefield{how})]"

    return [
        f'May(then: [ChooseWord(from: Named(["face up", "face down"]), slot: "{slot}"), '
        f'If(cond: Chose("{slot}", "face up"), then: {back("")}, or_else: {back(", face_down: ()")})])'
    ]


@first_rule(
    r"return a creature card from your graveyard to the battlefield, then return another creature card from your graveyard to your hand"
)
def one_and_then_another(t: Text, m: re.Match[str]) -> list[str]:
    one, other = slots(t, 2)
    forget(t)
    f = [BURIED, "Type(Creature)"]
    return [
        chooses("You", f, "N(1)", "N(1)", one, False, False),
        f'Move(what: Slot("{one}"), to: Battlefield)',
        chooses("You", [*f, f'Not(Among(Slot("{one}")))'], "N(1)", "N(1)", other, False, False),
        f'Move(what: Slot("{other}"), to: Hand)',
    ]


@first_rule(
    r"mill two cards, then return a nonland card of an opponent's choice from your graveyard to your hand"
)
def of_their_choice(t: Text, m: re.Match[str]) -> list[str]:
    who, one = slots(t, 2)
    forget(t)
    return [
        "Mill(who: You, count: N(2))",
        f'Choose(from: [Opponent], slot: "{who}")',
        f'Choose(who: Slot("{who}"), from: [{BURIED}, Not(Type(Land))], slot: "{one}")',
        f'Move(what: Slot("{one}"), to: Hand)',
    ]


@first_rule(
    r"return (up to two target creature cards from your graveyard) to your hand\. If this spell was bargained, you may put one of those cards with mana value 4 or "
    r"less onto the battlefield instead of putting it into your hand"
)
def one_comes_back_whole(t: Text, m: re.Match[str]) -> list[str]:
    ref, one = t.target(m[1]), t.new_slot()
    forget(t)
    pick = f"[In(Graveyard), Among({ref}), ManaValue(Le, N(4))]"
    return [
        f'Note(what: Each([]), slot: "{one}")',
        f'If(cond: Paid("Bargain"), then: [Choose(from: {pick}, min: N(0), slot: "{one}")])',
        f'Move(what: Slot("{one}"), to: Battlefield)',
        f'Move(what: Those({ref}, [Not(Among(Slot("{one}")))]), to: Hand)',
    ]


@first_rule(
    r"return up to two target creature cards each with mana value (\d) or less from your graveyard to the battlefield\. If the gift was promised, instead return up "
    r"to three target creature cards each with mana value \1 or less from your graveyard to the battlefield"
)
def three_for_a_gift(t: Text, m: re.Match[str]) -> list[str]:
    many = ', min: N(0), max: If(Paid("Gift"), N(3), N(2))'
    ref = aim(t, f"Type(Creature), {BURIED}, ManaValue(Le, N({m[1]}))", many)
    forget(t)
    return [f"Move(what: {ref}, to: Battlefield)"]


@first_rule(
    r"choose target creature card in your graveyard with mana value (\d) or less\. If this spell was cast using teamwork, instead choose target creature card in "
    r"your graveyard\. Return the chosen card to the battlefield"
)
def any_with_help(t: Text, m: re.Match[str]) -> list[str]:
    most = f'If(Paid("Teamwork"), N(1000), N({m[1]}))'
    ref = aim(t, f"Type(Creature), {BURIED}, ManaValue(Le, {most})")
    forget(t)
    return [f"Move(what: {ref}, to: Battlefield)"]


@first_rule(
    r"put up to (\w+) target basic land cards from a player's graveyard on top of their library in any order\. That player (draws a card at the beginning of the "
    r"next turn's upkeep)"
)
def some_lands_on_top(t: Text, m: re.Match[str]) -> list[str]:
    kind = "Type(Land), Supertype(Basic), In(Graveyard)"
    ref = aim(t, kind, f", min: N(0), max: {t.amount(m[1])}, together: [SamePlayer]")
    order, whose = slots(t, 2)
    forget(t)
    n = f"Count({ref})"
    draw = (
        f'(when: Step(step: Upkeep, whose: Players), body: (effects: [Draw(who: Slot("{whose}"))]))'
    )
    return [
        f'Note(what: Owner({ref}), slot: "{whose}")',
        f'Choose(from: [In(Graveyard), Among({ref})], min: {n}, max: {n}, ordered: true, slot: "{order}")',
        f'Move(what: Slot("{order}"), to: Library)',
        f'Arrange(Slot("{order}"))',
        f"Delayed(ability: {draw})",
    ]


@line_rule(r"~ is all colors\.")
def of_all_colors(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 604.3]"""
    return ["Defines([Colors(colors: [White, Blue, Black, Red, Green])])"]
