"""Wordings that few cards share, most of them on cards with two faces, Sagas, Rooms, and Vehicles."""

from __future__ import annotations

import re

from mtg_cards.parse import NUM, Refused, Text, listing, more, number, rule

from .library import Cards, kind_of, known, perhaps_taken, remember
from .library_play import LONG, THESE, exiled, may_play
from .triggers_delayed import later

IT = r"(?:it|that card|that creature|the card)"

# ---- What is played for a time ----


@rule(
    rf"(.+)\. (?:(?:If you cast a spell this way, )?(you may spend mana as though it were|mana of any)|"
    rf"(Mana of any|You may spend mana as though it were)) ([^.]+ to cast (?:{THESE}|that spell|those spells|spells this way))"
)
def and_mana(t: Text, m: re.Match[str]) -> list[str]:
    """The same in two sentences as in one."""
    how = m[2] or m[3][:1].lower() + m[3][1:]
    return t.effects(f"{m[1]}, and {how} {m[4]}.")


@rule(
    rf"you may cast (?:(.+?) )?spells from among (?:{THESE}) ({LONG}) without paying their mana costs"
)
def free_for_a_time(t: Text, m: re.Match[str]) -> list[str]:
    cards = exiled(t, "those cards")
    return may_play(t, cards, False, m[2], None, True, kind_of(t, f"{m[1]} cards") if m[1] else [])


@rule(rf"you may play lands from among (?:{THESE}) ({LONG})")
def lands_for_a_time(t: Text, m: re.Match[str]) -> list[str]:
    return may_play(t, exiled(t, "those cards"), True, m[1], None, False, ["Type(Land)"])


@rule(rf"you may (play|cast) ({THESE}) for as long as you control ~")
@rule(rf"for as long as you control ~, you may (play|cast) ({THESE})")
def while_you_have_this(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 611.2b]: it lasts as long as that is so."""
    if t.this_left:
        raise Refused(m[0])
    [rules] = may_play(t, exiled(t, m[2]), m[1] == "play", "this turn", None, False, [])
    return [rules.removesuffix(")") + ", until: While(Exists([This, ControlledBy(You)])))"]


@rule(r"(you may cast .+? from among) (?:the|those) nonland cards(?: exiled this way)?( .+)?")
def from_among_nonland(t: Text, m: re.Match[str]) -> list[str]:
    """A land card can't be cast. [CR 305.9]"""
    return t.effects(f"{m[1]} them{m[2] or ''}.")


@rule(
    r"(each player|each opponent) exiles cards from the top of their library until they exile a nonland card"
)
def each_until_nonland(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    each, one, all_ = t.new_slot(), t.new_slot(), t.new_slot()
    pile = Cards(f'Slot("{all_}")', True, "Exile", who, "exiled")
    remember(t, pile=pile, taken=(), one=pile, chosen=False)
    return [
        f'ForEach(what: {who}, slot: "{each}", do: [ExileUntil(who: Slot("{each}"), '
        f'until: [Not(Type(Land))], slot: "{one}", all: "{one} all"), '
        f'Note(what: Each([Slot("{all_}"), Slot("{one} all")]), slot: "{all_}")])'
    ]


# ---- Cards taken from somewhere ----


@rule(
    r"(that player|its controller|that (?:creature|source)'s controller|defending player) exiles a "
    r"card from their hand at random"
)
def random_card(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    slot = t.new_slot()
    one = Cards(f'Slot("{slot}")', False, "Exile", who, "exiled")
    remember(t, pile=one, taken=(), one=one, chosen=False)
    return [
        f'Choose(from: [In(Hand), OwnedBy({who})], random: true, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Exile, slot: "{slot}")',
    ]


@rule(r"exile (an? (?:\w+ )?card) from your graveyard at random")
def random_grave(t: Text, m: re.Match[str]) -> list[str]:
    return t.effects(f"Exile {m[1]} at random from your graveyard.")


@rule(r"you may put any number of (?:them|those cards) (into your hand|onto the battlefield)( .+)?")
@rule(r"put any number of (?:them|those cards) (into your hand|onto the battlefield)( .+)?")
def any_of_them(t: Text, m: re.Match[str]) -> list[str]:
    return t.effects(f"You may put any number of cards from among them {m[1]}{m[2] or ''}.")


def with_counters(t: Text, before: str, cond: str, n: str, kind: str) -> list[str]:
    """What was put onto the battlefield by the sentence before, with counters if it is like that.
    [CR 614.1c]"""
    found = t.effects(f"{before}.")
    at = [i for i, f in enumerate(found) if "to: Battlefield" in f]
    if not at or "counters:" in found[at[-1]] or found[at[-1]].count("to: Battlefield") != 1:
        raise Refused(before)
    one = found[at[-1]]
    move = re.search(r'Move\(what: (Slot\("[^"]+"\)), to: Battlefield[^()]*\)', one)
    if not move or t.targets:
        raise Refused(before)
    if m := re.fullmatch(r"(?:its|that card's) mana cost contains \{X\}", cond):
        like = ["HasX"]
    elif m := re.fullmatch(r"(?:it|that card) (?:has|is|was) (.+)|it's (.+)", cond):
        said = (m[1] or m[2]).removesuffix(" card")
        has = " has " in cond
        like = kind_of(t, f"card with {said}" if has else f"{re.sub('^an? ', '', said)} card")
    else:
        raise Refused(cond)
    more_ = move[0][:-1] + f', counters: [("{kind}", {n})])'
    either = f"If(cond: Is({move[1]}, {listing(like)}), then: [{more_}], or_else: [{move[0]}])"
    found[at[-1]] = one.replace(move[0], either)
    return found


@rule(
    rf"([^\"]*put [^\"]* onto the battlefield)\. If ((?:it|that card|its)\b[^,]+), it enters with "
    rf"(?:({NUM}) (?:additional )?|an? (?:additional )?)([+-]\d/[+-]\d|[a-z]+) counters? on it"
)
def enters_with(t: Text, m: re.Match[str]) -> list[str]:
    return with_counters(t, m[1], m[2], number(m[3]) if m[3] else "N(1)", m[4])


@rule(
    r"([^\"]*put [^\"]* onto the battlefield)\. If ((?:it|that card|its)\b[^,]+), it enters with "
    r"a number of (?:additional )?([+-]\d/[+-]\d|[a-z]+) counters on it equal to ([^.]+)"
)
def enters_with_many(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:it|its|that|those|them)\b", m[4]):
        raise Refused(m[4])
    return with_counters(t, m[1], m[2], t.value(m[4]), m[3])


@rule(r"if (?:it|that card)'s (an? .+?) card, you may reveal it and put it into your hand")
def reveal_and_take(t: Text, m: re.Match[str]) -> list[str]:
    """With what is asked after it: whether that was done."""
    cards = known(t, "that card")
    if not cards or cards.zone != "Library":
        raise Refused(m[0])
    like = kind_of(t, re.sub("^an? ", "", m[1]) + " card")
    slot = t.new_slot()
    hand = Cards(f'Slot("{slot}")', False, "Hand", "You", "put")
    t.notes["taken"] = slot
    remember(t, one=hand, pile=hand, chosen=True)
    return [
        f"If(cond: Is({cards.ref}, {listing(like)}), then: [May(then: [Reveal(what: {cards.ref}), "
        f'Move(what: {cards.ref}, to: Hand, slot: "{slot}")])])'
    ]


@more(
    "condition",
    r"you put a card into your hand this way|you (do|did)n't put it onto the battlefield",
)
def was_taken(t: Text, m: re.Match[str]) -> str:
    if "taken" not in t.notes or bool(m[1]) != ("Battlefield" in t.notes):
        raise Refused(m[0])
    there = f'Is(Slot("{t.notes["taken"]}"), [])'
    return f"Not({there})" if m[1] else there


@rule(
    r"if (?:it|that card)'s (an? .+?) card, you may put it onto the battlefield( tapped)?\. If you "
    r"don't put it onto the battlefield, (put it into your hand)"
)
def field_or_hand(t: Text, m: re.Match[str]) -> list[str]:
    """Whatever it is, it goes to one place or the other."""
    cards = known(t, "that card")
    if not cards or cards.zone != "Library" or cards.many:
        raise Refused(m[0])
    like = kind_of(t, re.sub("^an? ", "", m[1]) + " card")
    hand = f"Move(what: {cards.ref}, to: Hand)"
    tapped = ", tapped: true" if m[2] else ""
    remember(t, pile=None, one=None, chosen=False)
    may = f"May(then: [Move(what: {cards.ref}, to: Battlefield{tapped})], or_else: [{hand}])"
    return [f"If(cond: Is({cards.ref}, {listing(like)}), then: [{may}], or_else: [{hand}])"]


@rule(r"put that card onto the battlefield or into your hand")
def there_or_in_hand(t: Text, m: re.Match[str]) -> list[str]:
    cards = known(t, "that card")
    if not cards or cards.many or cards.zone not in ("Library", "Exile"):
        raise Refused(m[0])
    perhaps_taken(t, cards)
    move = f"Move(what: {cards.ref}, to: "
    return [f"May(then: [{move}Battlefield)], or_else: [{move}Hand)])"]


@rule(
    r"put it onto the battlefield( tapped)? if (its mana value is [^.]+)\. Otherwise, put it into your hand"
)
def field_if(t: Text, m: re.Match[str]) -> list[str]:
    cards = known(t, "that card")
    if not cards or cards.many or cards.zone not in ("Library", "Exile"):
        raise Refused(m[0])
    [like] = kind_of(t, "card with mana value " + m[2].removeprefix("its mana value is "))
    move, tapped = f"Move(what: {cards.ref}, to: ", ", tapped: true" if m[1] else ""
    remember(t, one=None)
    return [
        f"If(cond: Is({cards.ref}, [{like}]), then: [{move}Battlefield{tapped})], or_else: [{move}Hand)])"
    ]


@rule(
    r"choose a card type, then reveal the top (\w+) cards of your library\. Put all cards of the chosen "
    r"type revealed this way into your hand and the rest (.+)"
)
def of_the_chosen_type(t: Text, m: re.Match[str]) -> list[str]:
    top, word = t.new_slot(), t.new_slot()
    if "bottom" not in m[2]:
        raise Refused(m[2])
    random = ", random: true" if "random" in m[2] else ""
    return [
        f'ChooseWord(from: Any(CardType), slot: "{word}")',
        f'Note(what: Top(count: {number(m[1])}), slot: "{top}")',
        f'Reveal(what: Slot("{top}"))',
        f'Move(what: Those(Slot("{top}"), [Chosen("{word}")]), to: Hand)',
        f'Move(what: Those(Slot("{top}"), [Not(Chosen("{word}"))]), to: Library, bottom: true{random})',
    ]


# ---- Counters, copies, and control ----


@rule(
    r"create a (tapped |tapped and attacking )?token that's a copy of (an? (?!card)[^.,]+ you control)"
)
def copy_of_one(t: Text, m: re.Match[str]) -> list[str]:
    """Without a target, which one it is a copy of is chosen now. [CR 608.2d]"""
    like = t.filters(re.sub("^an? ", "", m[2]))
    slot = t.new_slot()
    how = ", tapped: true" if m[1] else ""
    how += ", combat: Some(Attacking())" if "attacking" in (m[1] or "") else ""
    return [
        f'Choose(from: {listing(like)}, slot: "{slot}")',
        f'Create(token: CopyOf(of: Slot("{slot}")){how})',
    ]


@rule(
    r"choose any number of (.+? you control) with different names\. For each of them, create a token "
    r"that's a copy of it"
)
def copies_of_different(t: Text, m: re.Match[str]) -> list[str]:
    slot, each = t.new_slot(), t.new_slot()
    return [
        f'Choose(from: {listing(t.filters(m[1]))}, min: N(0), max: N(99), together: [DifferentNames], slot: "{slot}")',
        f'ForEach(what: Slot("{slot}"), slot: "{each}", do: [Create(token: CopyOf(of: Slot("{each}")))])',
    ]


@rule(
    r"(create a (?:tapped and attacking )?token that's a copy of [^.]*\btarget [^.]+)\. If that creature is "
    r"(an? [^.]+), create two of those tokens instead"
)
def two_copies(t: Text, m: re.Match[str]) -> list[str]:
    [one] = t.effects(f"{m[1]}.")
    if len(t.targets) != 1 or "count:" in one or not one.startswith("Create("):
        raise Refused(m[1])
    like = t.filters(re.sub("^an? ", "", m[2]))
    two = one.replace("Create(", "Create(count: N(2), ", 1)
    return [f"If(cond: Is(Target(0), {listing(like)}), then: [{two}], or_else: [{one}])"]


@rule(rf"put up to ({NUM}) ([+-]\d/[+-]\d|[a-z]+) counters on (it|~|that \w+)")
def up_to_so_many(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'ChooseNumber(min: 0, max: {number(m[1])}, slot: "{slot}")',
        f'PutCounters(kind: "{m[2]}", count: Stored("{slot}"), on: {t.thing(m[3])})',
    ]


@rule(r"(?:then )?transform any number of ((?!target).+ you control)")
def transform_any(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Choose(from: {listing(t.filters(m[1]))}, min: N(0), max: N(99), slot: "{slot}")',
        f'Transform(Slot("{slot}"))',
    ]


@rule(
    r"(?:until end of turn, )?double (target .+?|its|~'s) power and toughness and it gains ([a-z ]+)"
)
def double_and_gain(t: Text, m: re.Match[str]) -> list[str]:
    whose = m[1] if m[1] in ("its", "~'s") else m[1].removesuffix("'s") + "'s"
    out = t.effects(f"Double {whose} power and toughness until end of turn.")
    who = "~" if m[1] == "~'s" else "it"
    return out + t.effects(f"{who} gains {m[2]} until end of turn.")


@rule(r"exile any number of target players' graveyards")
def their_graveyards(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    t.targets.append("(what: [Player], min: N(0), max: N(99))")
    return ["Move(what: All([In(Graveyard), OwnedBy(Target(0))]), to: Exile)"]


@rule(r"(whenever|when) ([^.]+?) this combat, (.+)")
def this_combat(t: Text, m: re.Match[str]) -> list[str]:
    return later(t, m[1].title(), m[2], m[3], "until: EndOfCombat")


@rule(
    r"(it|that (?:creature|permanent)|they|those \w+) can't phase in for as long as you control ~"
)
def stays_out(t: Text, m: re.Match[str]) -> list[str]:
    what = "Target(0)" if len(t.targets) == 1 and "max" not in t.targets[0] else t.thing(m[1])
    return [
        f"Rules(rules: [Cant(what: PhaseIn([Among({what})]))], "
        "until: While(Exists([This, ControlledBy(You)])))"
    ]


@rule(
    r"your opponents can't cast spells with the same mana value as that spell until your next turn"
)
def none_like_it(t: Text, m: re.Match[str]) -> list[str]:
    """How much that was is known from here on, wherever the spell is then."""
    if not t.when.startswith("Casts("):
        raise Refused(m[0])
    slot = t.new_slot()
    return [
        f'Remember(slot: "{slot}", value: ManaValue(Triggering))',
        "Rules(rules: [Cant(what: Use(Spells(cast_by: Opponents, "
        f'what: [ManaValue(Eq, Stored("{slot}"))])))], until: NextTurn(You))',
    ]


@rule(
    r"it deals (\d+) damage to (target opponent or planeswalker) and (\d+) damage to up to one target "
    r"creature that player or that planeswalker's controller controls"
)
def both_of_theirs(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    source = t.thing("it")
    if source != "This" and t.when != "Transforms(what: [This])":
        raise Refused(source)
    t.target(m[2])
    t.targets.append(
        "(what: [Type(Creature), ControlledBy(Each([Target(0), Controller(Target(0))]))], min: N(0), max: N(1))"
    )
    t.players.append(False)
    return [
        f"Damage(to: Target(0), amount: N({m[1]}))",
        f"Damage(to: Target(1), amount: N({m[3]}))",
    ]


@rule(
    r"~ deals damage equal to the excess to (any target|target [^.]+?)( other than that permanent)?"
)
def excess_goes_on(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Excess(") or t.targets:
        raise Refused(m[0])
    ref = t.target(m[1])
    if m[2]:
        t.targets[-1] = t.targets[-1].replace("(what: [", "(what: [Not(Among(Triggering)), ", 1)
    return [f"Damage(to: {ref}, amount: TriggeringAmount)"]


@rule(
    r"each opponent returns (an? .+? they control) with the greatest mana value among (permanents|creatures) they control to its owner's hand"
)
def greatest_back(t: Text, m: re.Match[str]) -> list[str]:
    like = t.filters(re.sub("^an? ", "", m[1]).removesuffix(" they control"))
    among = [] if m[2] == "permanents" else ["Type(Creature)"]
    each, one, all_ = t.new_slot(), t.new_slot(), t.new_slot()
    theirs = f'ControlledBy(Slot("{each}"))'
    most = f"Highest(ManaValue, All({listing([*among, theirs])}))"
    return [
        f'ForEach(what: Opponents, slot: "{each}", do: [Choose(who: Slot("{each}"), '
        f'from: {listing([*like, theirs, f"ManaValue(Eq, {most})"])}, slot: "{one}"), '
        f'Note(what: Each([Slot("{all_}"), Slot("{one}")]), slot: "{all_}")])',
        f'Move(what: Slot("{all_}"), to: Hand)',
    ]


@rule(r"choose ([a-z ]+) or ([a-z ]+) at random\. ~ gains that ability until end of turn")
def one_at_random(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    [one], [other] = (t.effects(f"~ gains {w} until end of turn.") for w in (m[1], m[2]))
    return [
        f'ChooseNumber(min: 1, max: N(2), random: true, slot: "{slot}")',
        f'If(cond: Compare(Stored("{slot}"), Eq, N(1)), then: [{one}], or_else: [{other}])',
    ]


@rule(r"until end of turn, (target [^.\"]+? gains \"[^\"]+\")\.?")
def gains_quoted(t: Text, m: re.Match[str]) -> list[str]:
    return t.effects(f"{m[1][:1].upper()}{m[1][1:]} until end of turn.")


@rule(r"convert ~")
def convert_this(t: Text, m: re.Match[str]) -> list[str]:
    """It is still there, whatever else has moved."""
    if not t.moved or "This" in t.when or t.this_left:
        raise Refused(m[0])
    return ["Transform(This)"]


@rule(r"return each of them to the battlefield( with .+? counters? on )it( [^.]+)?")
def return_each(t: Text, m: re.Match[str]) -> list[str]:
    return t.effects(f"Return them to the battlefield{m[1]}each of them{m[2] or ''}.")


@more("player", r"that source's controller")
def controller_of_source(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Damage(source: ") or t.it != "Triggering":
        raise Refused(m[0])
    return "Controller(Triggering)"


@more("each", r"other (attacking creature|creature you control)")
def other_than_target(t: Text, m: re.Match[str]) -> str:
    """Other than what gets it. [CR 109.5]"""
    if len(t.targets) != 1 or "max" in t.targets[0] or t.players[0] or "This" in t.when:
        raise Refused(m[0])
    return f"Count(All([{', '.join(t.filters(m[1]))}, Not(Among(Target(0)))]))"


# ---- What things are like ----


@more("filters", r"(.+?) (?:that doesn't|that don't) have the same name as (an? .+)")
def not_named_like(t: Text, m: re.Match[str]) -> list[str]:
    those = listing(t.filters(re.sub("^an? ", "", m[2])))
    return [*t.filters(m[1]), f"OtherNameThan(All({those}))"]


@more(
    "filters",
    r"(.+? cards?) with (mutate|cycling|flashback|morph|disguise|unearth|foretell|suspend)( (?:in|from) .+)?",
)
def with_that_word(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1] + (m[3] or "")), f"Has({m[2].title()})"]


@more("target", r"target (activated|triggered|activated or triggered) ability from an? (.+) source")
def from_a_source(t: Text, m: re.Match[str]) -> str:
    """[CR 113.7]"""
    kind = {"activated": "ActivatedAbility", "triggered": "TriggeredAbility"}.get(
        m[1], "OneOf([ActivatedAbility, TriggeredAbility])"
    )
    t.targets.append(
        f"(what: [In(Stack), {kind}, SourceIs({listing(kind_of(t, m[2] + ' card'))})])"
    )
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


@rule(
    r"(search your library for an? \w+ card) that doesn't have the same name as (an? [^,]+)(, .+)"
)
def find_unlike(t: Text, m: re.Match[str]) -> list[str]:
    those = listing(t.filters(re.sub("^an? ", "", m[2])))
    found = t.effects(m[1] + m[3] + ".")
    if str(found).count("Search(what: [") != 1:
        raise Refused(m[0])
    return [
        f.replace("Search(what: [", f"Search(what: [OtherNameThan(All({those})), ") for f in found
    ]


@more("thing", r"your ring-bearer|your Ring-bearer")
def ring_bearer(t: Text, m: re.Match[str]) -> str:
    return "All([Designated(RingBearer), ControlledBy(You)])"


@more("value", r"your [Rr]ing-bearer's (power|toughness)")
def ring_bearers(t: Text, m: re.Match[str]) -> str:
    return f"{m[1].title()}({ring_bearer(t, m)})"


@more("each", r"card type among those cards")
def types_of_those(t: Text, m: re.Match[str]) -> str:
    if known(t, "those cards"):
        raise Refused(m[0])
    if not (t.together and re.fullmatch(r"Moves\(.*to: Graveyard\)", t.when)):
        raise Refused(m[0])
    return "TypesAmong(Triggering)"


@more("condition", rf"cards with ({NUM}) or more different mana values are exiled with ~")
def different_values(t: Text, m: re.Match[str]) -> str:
    return (
        f'Compare(Different(ManaValue, Those(Linked("exiled"), [In(Exile)])), Ge, {number(m[1])})'
    )


@more(
    "static",
    r"~ has ([a-z ]+) as long as an exiled card used to craft it has \1\. The same is true for (.+)\.",
)
def like_what_it_is_made_of(p: object, m: re.Match[str]) -> list[str]:
    words = [m[1], *re.split(r", and |, ", m[2])]
    if not all(re.fullmatch(r"[a-z ]+", w) for w in words):
        raise Refused(m[0])
    names = ", ".join(w.title().replace(" ", "") for w in words)
    return [f"Static(does: [GainLike(words: [{names}], from: CraftedWith)])"]
