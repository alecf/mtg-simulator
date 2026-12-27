"""Cards between zones: sentences that only a few cards have, but which many decks play."""

from __future__ import annotations

import re

from ..parse import NUM, Parser, Refused, Text, all_of, line_rule, listing, more, one_of, rule
from .library import (
    PLACE,
    Cards,
    first_rule,
    kind_of,
    known,
    pick,
    place,
    put,
    remember,
    seen,
)

# ---- Where this card itself goes ----


@line_rule(
    r"If ~ would be put into a graveyard from anywhere, reveal ~ and shuffle it into its owner's "
    r"library instead\."
)
def never_buried(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 113.6]"""
    return [
        "Replace(would: Move(what: [This], to: Graveyard), "
        "does: [To(zone: Library, reveal: true, shuffle: true)], anywhere: true)"
    ]


@line_rule(r"((?:\{\w+\})+): Put this card from your hand onto the battlefield( tapped)?\.")
def out_of_hand(p: Parser, m: re.Match[str]) -> list[str]:
    """It isn't played, and it works only there. [CR 113.6m]"""
    paid, _ = Text(p).cost(m[1])
    how = ", tapped: true" if m[2] else ""
    body = f"(effects: [Move(what: This, to: Battlefield{how})])"
    return [f"Activated(cost: {listing(paid)}, zone: Hand, body: {body})"]


# ---- Conditions ----


@more(
    "condition", rf"(an opponent|a player) (lost|was dealt) ({NUM}) or more (life|damage) this turn"
)
def hurt_so_much(t: Text, m: re.Match[str]) -> str:
    """One of them by that much, not all of them together."""
    if (m[2] == "lost") != (m[4] == "life"):
        raise Refused(m[0])
    who = "Opponents" if m[1] == "an opponent" else "Players"
    each = "LifeLost" if m[4] == "life" else "DamageTaken"
    return f'Compare(Most(of: {who}, each: {each}(Slot("it"))), Ge, {t.amount(m[3])})'


@more("condition", r"another ([A-Z]\w+) was returned this way")
def another_returned(t: Text, m: re.Match[str]) -> str:
    s = seen(t)
    if not s.one or s.one.many or not s.one.ref.startswith("Slot("):
        raise Refused(m[0])
    return f"Is({s.one.ref}, [{t.filters(m[1])[0]}, Other])"


@more("value", r"the greatest (mana value|power|toughness) among cards in exile")
def greatest_exiled(t: Text, m: re.Match[str]) -> str:
    stat = "".join(x.title() for x in m[1].split())
    return f"Highest({stat}, All([In(Exile)]))"


# ---- Cards of the hand and the library ----


@first_rule(
    r"you may draw two additional cards\. If you do, choose two cards in your hand drawn this turn\. For each of those cards, pay (\d+) life or put "
    r"the card on top of your library"
)
def paid_or_put_back(t: Text, m: re.Match[str]) -> list[str]:
    both, one = t.new_slot(), t.new_slot()
    remember(t, pile=None, one=None, taken=())
    return [
        "May(then: [Draw(who: You, count: N(2)), "
        "Choose(from: [In(Hand), OwnedBy(You), DrawnNow], min: N(2), max: N(2), "
        f'slot: "{both}"), '
        f'ForEach(what: Slot("{both}"), slot: "{one}", do: [MayPay(cost: [Life(N({m[1]}))], '
        f'or_else: [Move(what: Slot("{one}"), to: Library)])])])'
    ]


@rule(
    r"each opponent draws a card, then you draw a card for each opponent who drew a card this way"
)
def as_many_as_they(t: Text, m: re.Match[str]) -> list[str]:
    drawn = t.new_slot()
    remember(t, pile=None, one=None, taken=())
    return [
        f'Draw(who: Opponents, slot: "{drawn}")',
        f'Draw(who: You, count: Count(Owner(Slot("{drawn}"))))',
    ]


@first_rule(
    r"choose two target players\. Each of them searches their library for a card, then shuffles and "
    r"puts that card on top"
)
def both_find_one(t: Text, m: re.Match[str]) -> list[str]:
    t.targets.append("(what: [Player], min: N(2), max: N(2))")
    t.players.append(True)
    who = f"Target({len(t.targets) - 1})"
    one, card = t.new_slot(), t.new_slot()
    remember(t, pile=None, one=None, taken=())
    return [
        f'ForEach(what: {who}, slot: "{one}", do: ['
        f'Search(who: Slot("{one}"), slot: "{card}"), '
        f'Shuffle(who: Slot("{one}"), except: Some(Slot("{card}"))), '
        f'Move(what: Slot("{card}"), to: Library)])'
    ]


@first_rule(
    r"look at the top (\w+) cards of your library\. You may put (an? [^.,]*?) from among them onto the "
    r"battlefield( tapped)?\. If you don't, put a card from among them into your hand\. Put the rest "
    rf"({PLACE})"
)
def there_or_in_hand(t: Text, m: re.Match[str]) -> list[str]:
    seen_, first, second = t.new_slot(), t.new_slot(), t.new_slot()
    kind = kind_of(t, re.sub(r"^an? ", "", m[2]))
    pile = f'Slot("{seen_}")'
    how = ", tapped: true" if m[3] else ""
    rest = Cards(f"Those({pile}, [In(Library)])", True, "Library", "You")
    remember(t, pile=None, one=None, taken=())
    out = [
        f'Note(what: Top(count: {t.amount(m[1])}), slot: "{seen_}")',
        f"Reveal(what: {pile}, to: You)",
        f"Choose(from: {listing(['In(Library)', f'Among({pile})', *kind])}, min: N(0), "
        f'slot: "{first}")',
        f'If(cond: Compare(Count(Slot("{first}")), Ge, N(1)), '
        f'then: [Move(what: Slot("{first}"), to: Battlefield{how})], or_else: ['
        f'Choose(from: [In(Library), Among({pile})], slot: "{second}"), '
        f'Move(what: Slot("{second}"), to: Hand)])',
    ]
    return [*out, *put(t, rest, place(t, m[4], "You"))]


@first_rule(
    r"you may put (an? [^.,]*?card) from among them onto the battlefield\. If that card has mana value "
    r"(\d+) or less, it enters with (\w+) additional (\+1/\+1) counters on it"
)
def with_more_if_small(t: Text, m: re.Match[str]) -> list[str]:
    """The counters are there as it enters. [CR 614.1c]"""
    found, card, _ = pick(t, f"{m[1]} from among them", "You", True)
    more_ = f', counters: [("{m[4]}", {t.amount(m[3])})]'
    return [
        *found,
        f"If(cond: Is({card.ref}, [ManaValue(Le, N({m[2]}))]), "
        f"then: [Move(what: {card.ref}, to: Battlefield{more_})], "
        f"or_else: [Move(what: {card.ref}, to: Battlefield)])",
    ]


@first_rule(r"you may exile (an? [^.,]*?card) from among them")
def exile_one_of_them(t: Text, m: re.Match[str]) -> list[str]:
    found, card, chosen = pick(t, f"{m[1]} from among them", "You", True)
    if not chosen or card.many:
        raise Refused(m[0])
    slot = t.new_slot()
    remember(t, one=Cards(f'Slot("{slot}")', False, "Exile", card.of, "exiled"), chosen=True)
    return [*found, f'Move(what: {card.ref}, to: Exile, slot: "{slot}")']


@first_rule(
    r"put (?:a|the) card exiled with ~ into its owner's (graveyard|hand)\. If it's (an? [^.,]+? card), "
    r"([^.]+)\. If it's (an? [^.,]+? card), (.+)"
)
def out_of_exile(t: Text, m: re.Match[str]) -> list[str]:
    if ". " in m[5] or m[1] != "graveyard":
        raise Refused(m[0])
    slot, there = t.new_slot(), t.new_slot()
    out = [
        f'Choose(from: [In(Exile), Among(Linked("exiled"))], slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Graveyard, slot: "{there}")',
    ]
    for kind, does in ((m[2], m[3]), (m[4], m[5])):
        f = kind_of(t, re.sub(r"^an? ", "", kind))
        remember(t, pile=None, one=None, taken=())
        then = t.effects(does[0].upper() + does[1:] + ".")
        out.append(f'If(cond: Is(Slot("{there}"), {listing(f)}), then: {listing(then)})')
    remember(t, pile=None, one=None, taken=())
    return out


@rule(
    r"you may put any number of land cards that player owns from exile onto the battlefield under "
    r"your control"
)
def lands_from_exile(t: Text, m: re.Match[str]) -> list[str]:
    who, slot = t.player("that player"), t.new_slot()
    remember(t, pile=None, one=None, taken=())
    return [
        f"Choose(from: [In(Exile), Type(Land), OwnedBy({who})], min: N(0), max: N(999), "
        f'slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Battlefield, under: You)',
    ]


@rule(
    r"you may return (target [^.]+? card) from your graveyard to your hand\. If that land is an? "
    r"([A-Z]\w+), you may return that ([a-z ]*?)card to the battlefield instead"
)
def there_instead(t: Text, m: re.Match[str]) -> list[str]:
    if "Moves(" not in t.when or "to: Battlefield" not in t.when:
        raise Refused(m[0])
    ref = t.target(f"{m[1]} from your graveyard")
    hand = f"May(then: [Move(what: {ref}, to: Hand)])"
    return [
        f"If(cond: Is(Triggering, [{t.filters(m[2])[0]}]), "
        f"then: [May(then: [Move(what: {ref}, to: Battlefield)], or_else: [{hand}])], "
        f"or_else: [{hand}])"
    ]


@rule(r"return all creatures to their owners' hands except for ([A-Z][^.]+)")
def all_but_some(t: Text, m: re.Match[str]) -> list[str]:
    kinds = [t.filters(x)[0] for x in re.split(r", and |, | and ", m[1])]
    return [f"Move(what: All([Type(Creature), Not({one_of(kinds)})]), to: Hand)"]


# ---- What an event is about ----


@rule(r"put (them|one of them) onto the battlefield( tapped)?( under your control)?")
def there_they_go(t: Text, m: re.Match[str]) -> list[str]:
    """ "Whenever one or more creature cards are put into your graveyard from your library": as far as
    they are still there."""
    if not t.when.startswith("Moves(") or "to: Graveyard" not in t.when or seen(t).pile:
        raise Refused(m[0])
    if "OwnedBy(You)" not in t.when and not m[3]:
        raise Refused(m[0])
    how = (", tapped: true" if m[2] else "") + (", under: You" if m[3] else "")
    there = "Those(Now(Triggering), [In(Graveyard)])"
    if m[1] == "them":
        return [f"Move(what: {there}, to: Battlefield{how})"]
    slot = t.new_slot()
    return [
        f'Choose(from: [In(Graveyard), Among({there})], slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Battlefield{how})',
    ]


@rule(r"you may put that card from a graveyard onto the battlefield under your control")
def taken_from_there(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith(("AnyOf([Sacrifices(", "Sacrifices(", "Discards(")):
        raise Refused(m[0])
    there = "Those(Now(Triggering), [In(Graveyard)])"
    return [f"May(then: [Move(what: {there}, to: Battlefield, under: You)])"]


# ---- For each of those that something was done to ----


@first_rule(
    r"exile (target creature you don't control|all creatures you don't control)\. For each creature "
    r"exiled this way, its controller searches their library for a basic land card\. Those players put "
    r"those cards onto the battlefield tapped, then shuffle"
)
def land_for_each(t: Text, m: re.Match[str]) -> list[str]:
    """Each of them looks for as many as they have lost."""
    what = t.thing(m[1])
    gone, one, land = "gone", t.new_slot(), t.new_slot()
    theirs = f'Count(Those(Slot("{gone}"), [ControlledBy(Slot("{one}"))]))'
    basic = "[Type(Land), Supertype(Basic)]"
    remember(t, pile=None, one=None, taken=())
    return [
        f'Note(what: {what}, slot: "{gone}")',
        f"Move(what: {what}, to: Exile)",
        f'ForEach(what: Controller(Slot("{gone}")), slot: "{one}", do: ['
        f'Search(who: Slot("{one}"), what: {basic}, max: {theirs}, slot: "{land}"), '
        f'Move(what: Slot("{land}"), to: Battlefield, tapped: true, under: Owner), '
        f'Shuffle(who: Slot("{one}"))])',
    ]


# ---- Spells and what they were ----


@first_rule(
    r"counter target spell\. Choose 1, 2, or 3 at random\. Its controller mills that many cards, then "
    r"exiles cards from the top of their library until they exile a nonland card with a different name "
    r"than that spell\. They may cast that card without paying its mana cost\. Then they put the exiled "
    r"cards on the bottom of their library in a random order"
)
def trickery(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target("target spell")
    who = f"Controller({ref})"
    n, card, all_ = t.new_slot(), t.new_slot(), t.new_slot()
    remember(t, pile=None, one=None, taken=())
    return [
        f"Counter({ref})",
        f'ChooseNumber(min: 1, max: N(3), random: true, slot: "{n}")',
        f'Mill(who: {who}, count: Stored("{n}"))',
        f"ExileUntil(who: {who}, until: [Not(Type(Land)), OtherNameThan({ref})], "
        f'slot: "{card}", all: "{all_}")',
        f'CastFree(who: {who}, what: Slot("{card}"))',
        f'Move(what: Those(Slot("{all_}"), [In(Exile)]), to: Library, bottom: true, random: true)',
    ]


@first_rule(
    r"[Ii]f this spell was cast from your hand and you've cast another spell named ~ this game, you win "
    r"the game\. Otherwise, put ~ into its owner's library seventh from the top and you gain (\d+) "
    r"life"
)
def second_time(t: Text, m: re.Match[str]) -> list[str]:
    """What is counted from the beginning of the game has this spell in it as well."""
    cond = f'AllOf([WasCastFrom(Hand), Compare(SoFar(You, CastsOf("{t.cards.name}")), Ge, N(2))])'
    return [
        f"If(cond: {cond}, then: [WinGame(You)], or_else: ["
        f"Move(what: This, to: Library, nth: 7), GainLife(who: You, amount: N({m[1]}))])"
    ]


@first_rule(
    r"exile an instant or sorcery card at random from your graveyard\. Then copy each card exiled with "
    r"~\. You may cast any number of the copies without paying their mana costs"
)
def bombardment(t: Text, m: re.Match[str]) -> list[str]:
    card, copies = t.new_slot(), t.new_slot()
    kind = "OneOf([Type(Instant), Type(Sorcery)])"
    remember(t, pile=None, one=None, taken=())
    return [
        f'Choose(from: [In(Graveyard), OwnedBy(You), {kind}], random: true, slot: "{card}")',
        f'Move(what: Slot("{card}"), to: Exile, slot: "exiled")',
        'Link("exiled")',
        f'CopyCard(what: Linked("exiled"), slot: "{copies}")',
        f'CastFree(what: Slot("{copies}"), any_number: true)',
    ]


# ---- What was sacrificed ----


@first_rule(
    r"(you may )?sacrifice (an?|another) ([^.,]*?(?:creature|permanent|artifact|enchantment|land))"
    r"( you control)?\. (If you do, )?((?:(?!that player)[^\"])*\bthat (?:creature|permanent|artifact|"
    r"enchantment|land)'s (?:power|toughness|mana value)\b[^\"]*)"
)
def by_what_was_sacrificed(t: Text, m: re.Match[str]) -> list[str]:
    """As it was on the battlefield. [CR 608.2h]"""
    if bool(m[1]) != bool(m[5]) or t.targets or len(re.findall(r"\bIf\b|\bsacrifice", m[0])) > 2:
        raise Refused(m[0])
    kind = t.filters(m[3])
    if m[2] == "another":
        kind.append("Other")
    slot = "sacrificed"
    one = Cards(f'Slot("{slot}")', False, "Battlefield", "You", "sacrificed")
    remember(t, pile=None, taken=(), one=one)
    then_ = t.effects(m[6][0].upper() + m[6][1:].rstrip(".") + ".")
    if f'"{slot}"' not in str(then_) or t.targets:
        raise Refused(m[0])
    if m[1]:
        cost = f'Sacrifice(what: {listing(kind)}, slot: "{slot}")'
        return [f"MayPay(cost: [{cost}], then: {listing(then_)})"]
    return [f'Sacrifice(who: You, what: {listing(kind)}, slot: "{slot}")', *then_]


@more(
    "value", r"that (?:creature|permanent|artifact|enchantment|land)'s (power|toughness|mana value)"
)
def of_the_sacrificed(t: Text, m: re.Match[str]) -> str:
    s = seen(t)
    if not s.one or s.one.how != "sacrificed" or t.targets:
        raise Refused(m[0])
    return f"{''.join(x.title() for x in m[1].split())}({s.one.ref})"


# ---- Others ----


@more("event", r"an? (.*?)card is put into an opponent's graveyard from anywhere")
def buried_there(t: Text, m: re.Match[str]) -> str:
    kind = kind_of(t, f"{m[1]}card")
    t.that_player = "Owner(Triggering)"
    t.it, t.moved = "Triggering", True
    return f"Moves(what: {listing([*kind, 'OwnedBy(Opponents)', 'Not(Token)'])}, to: Graveyard)"


@first_rule(r"you may have that player lose (\d+) life\. If you do, you gain (\d+) life")
def drain_if_you_like(t: Text, m: re.Match[str]) -> list[str]:
    """Nothing is gained if they can't lose life. [CR 119.8]"""
    who, lost = t.player("that player"), t.new_slot()
    return [
        f'May(then: [LoseLife(who: {who}, amount: N({m[1]}), slot: "{lost}"), '
        f'If(cond: Compare(Stored("{lost}"), Ge, N(1)), '
        f"then: [GainLife(who: You, amount: N({m[2]}))])])"
    ]


@first_rule(
    r"[Tt]arget player loses (\d+) life unless they (sacrifice an? [^.]+? of their choice) or (discard a "
    r"card)"
)
def loses_unless(t: Text, m: re.Match[str]) -> list[str]:
    who = t.target("target player")
    kind = t.filters(re.sub(r"^sacrifice an? | of their choice$", "", m[2]))
    costs = f"OneOf([[Sacrifice(what: {listing(kind)})], [Discard(what: [])]])"
    return [
        f"MayPay(who: {who}, cost: [{costs}], or_else: [LoseLife(who: {who}, amount: N({m[1]}))])"
    ]


@more(
    "filters",
    r"((?:[a-z]+, )*[a-z]+),? or ([a-z]+) ([a-z]+)( an opponent controls| you control| you don't control)?",
)
def last_one_only(t: Text, m: re.Match[str]) -> list[str]:
    """ "Artifact, enchantment, or nonbasic land": only the land has to be nonbasic."""
    kinds = m[1].split(", ")
    types = "creature|artifact|enchantment|land|planeswalker|battle"
    if not all(re.fullmatch(types, x) for x in (*kinds, m[3])):
        raise Refused(m[0])
    if m[2] not in ("nonbasic", "tapped", "untapped", "attacking", "blocking", "legendary"):
        raise Refused(m[0])
    each = [f"Type({x.title()})" for x in kinds]
    last = all_of(t.filters(f"{m[2]} {m[3]}"))
    return [one_of([*each, last]), *(t.filters(f"permanent{m[4]}") if m[4] else [])]


@first_rule(
    r"((?:[Pp]ut|[Rr]eturn) [^.]+ battlefield[^.]*)\. (?:That creature is|It's) an? (white|blue|black|red|green) "
    r"([A-Z]\w+) in addition to its other colors and types"
)
def as_a_zombie(t: Text, m: re.Match[str]) -> list[str]:
    """It enters like that. [CR 611.2e]"""
    if re.search(r"at the beginning|\bmay\b", m[1]):
        raise Refused(m[0])
    found = t.clause(m[1])
    if not re.fullmatch(r"Move\(.*to: Battlefield.*\)", found[-1]) or "All(" in found[-1]:
        raise Refused(m[0])
    kind = t.subtype(m[3]).removeprefix("Subtype(").removesuffix(")")
    being = f"[Colors(colors: [{m[2].title()}], keep: true), Subtypes(types: [{kind}], keep: true)]"
    return [*found[:-1], f"{found[-1][:-1]}, being: {being})"]


@first_rule(
    r"([Cc]reate an? [^.\"]+ token[^.\"]*)\. When that token leaves the battlefield, "
    r"(put the exiled card into your hand)"
)
def until_it_leaves(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 603.7a]"""
    card = known(t, "the exiled card")
    if not card or card.many or not card.ref.startswith("Slot("):
        raise Refused(m[0])
    found = t.clause(m[1])
    if not found[-1].startswith("Create(") or "slot:" in found[-1] or "count:" in found[-1]:
        raise Refused(m[0])
    slot = t.new_slot()
    return [
        *found[:-1],
        f'{found[-1][:-1]}, slot: "{slot}")',
        f'Delayed(ability: (when: Moves(what: [Among(Slot("{slot}"))], from: Battlefield), '
        f"body: (effects: [Move(what: {card.ref}, to: Hand)])))",
    ]
