"""Static abilities that come seldom: "the same is true for" other keywords, what goes on from a
graveyard, what is chosen in secret, and how those enter who enter "this way"."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    COUNTERS,
    NUM,
    Parser,
    Refused,
    Text,
    all_of,
    line_rule,
    listing,
    more,
    number,
    one_of,
    rule,
)

from .library import EXILED, exiled_before
from .statics import clause, one
from .statics_combat import creatures
from .statics_entering import ENTERS, first
from .statics_rare import LIKE
from .statics_replace import WAYS, Event
from .statics_spells import Spells, no_lands

THESE = f"Those({EXILED}, [In(Exile)])"

# ---- The same abilities as others ----

SAME = r"\. The same is true for (?P<words>[^.\"]+)"


def alike(first: str, rest: str) -> str:
    """These keywords. "Hexproof" and "protection" are of every kind that there is. [CR 702.1c]"""
    known = {"flying": "Flying", "skulk": "Skulk", **LIKE}
    said = [first, *re.split(r",? and |, ", rest)]
    if any(w not in known for w in said):
        raise Refused(f"the same is true for {rest!r}")
    return listing(dict.fromkeys(known[w] for w in said))


def those_alike(t: Text, said: str) -> str:
    """Whose keywords it has: "a card exiled with ~", "a creature you control"."""
    said = re.sub(r"\bwith it$", "with ~", said) if t.it == "This" else said
    m = re.fullmatch(r"an? (.+)", said)
    if not m:
        raise Refused(f"alike {said!r}")
    if n := re.fullmatch(r"exiled (.*?card)((?: with .+)?)", m[1]):
        return f"All({listing([*t.filters(n[1] + n[2], 'card'), 'In(Exile)'])})"
    return f"All({listing(t.filters(m[1]))})"


@clause(
    rf"(?P<who>~|equipped creature) has (?P<word>[a-z ]+) as long as (?P<from>an? .+?) has (?P=word){SAME}"
)
@clause(
    r"as long as (?P<from>an? .+?) has (?P<word>[a-z ]+), (?P<who>~|equipped creature) has (?P=word)"
    + SAME
)
def as_they_have(p: Parser, m: re.Match[str]) -> list[str]:
    does = f"GainLike(words: {alike(m['word'], m['words'])}, from: {those_alike(Text(p, it='This'), m['from'])})"
    return [f"Static(what: {listing(creatures(p, m['who']))}, does: [{does}])"]


@rule(
    rf"(?P<who>~|it|creatures you control) gains? (?P<word>[a-z ]+) until end of turn if "
    rf"(?:(?P<from>an? .+?) has (?P=word)|you control (?P<yours>an? .+?) with (?P=word)){SAME}"
)
def gains_theirs(t: Text, m: re.Match[str]) -> list[str]:
    """What they have is found out once, as this resolves. [CR 608.2h]"""
    they = those_alike(t, m["from"] or f"{m['yours']} you control")
    who = t.the("it") if m["who"] == "it" else "This"
    if m["who"].startswith("creatures"):
        who = f"All({listing(t.filters(m['who']))})"
    return [
        f"Lasting(what: {who}, does: [GainLike(words: {alike(m['word'], m['words'])}, from: {they})])"
    ]


# ---- What is enchanted, exiled, or chosen in secret ----


@more("condition", r"(~|it|equipped creature|enchanted creature) is enchanted or equipped")
def dressed(t: Text, m: re.Match[str]) -> str:
    return f"AnyOf([{t.condition(f'{m[1]} is enchanted')}, {t.condition(f'{m[1]} is equipped')}])"


@more("condition", rf"({NUM}) or more colors of mana were spent to cast (?:~|it|this spell)")
def many_colors(t: Text, m: re.Match[str]) -> str:
    return f"Compare(ColorsSpent, Ge, {number(m[1])})"


@more("filters", rf"(.*?cards?) in exile with an? ({COUNTERS}) counter on (?:it|them)")
def marked_in_exile(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1], "card"), "In(Exile)", f'HasCounter("{m[2]}")']


@more("filters", r"(non[a-z]+|artifact|enchantment) or ([A-Z][a-z]+) (spells?|cards?)")
def one_or_the_other(t: Text, m: re.Match[str]) -> list[str]:
    """ "Noncreature or Dragon spell"."""
    if m[2] not in t.cards.subtypes:
        raise Refused(m[0])
    either = one_of([all_of(t.noun(x, True)) for x in (m[1], m[2])])
    return [*(["In(Stack)", "Spell"] if m[3].startswith("spell") else []), either]


@more("filters", r"(.*?cards?) in each player's (hand|graveyard)")
def in_everyones(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1], "card"), f"In({m[2].title()})"]


@more("event", r"(you cast an? [a-z ]*?spell) with the chosen name")
def casts_chosen(t: Text, m: re.Match[str]) -> str:
    """The name that a hidden agenda chose. [CR 702.106]"""
    if not re.search(r"^Hidden agenda", t.cards.about, re.M):
        raise Refused(m[0])
    found = t.event(m[1])
    if not re.fullmatch(r"Casts\(who: You, what: \[.*\]\)", found):
        raise Refused(m[0])
    return found[: -len("])")] + ', Chosen("name")])'


# ---- What is prevented ----


@clause(r"prevent all damage that would be dealt to ~ by spells that target it")
def not_by_those_at_it(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        "Replace(would: Damage(by: [Spell, Targets([This])], to: [This]), does: [Prevent(None)])"
    ]


@clause(
    r"during combat, players can't cast (.*?spells) or activate abilities that aren't mana abilities"
)
def fight_with_hands(p: Parser, m: re.Match[str]) -> list[str]:
    now = "only_if: Combat(during: true)"
    return [
        f"Cant(what: Use({Spells(p, m[1]).affected()}), {now})",
        f"Cant(what: Use(Abilities(mana: false)), {now})",
    ]


# ---- How others enter ----


@line_rule(r"~ escapes with your choice of (.+? counter) on it\.")
def escapes_with_choice(p: Parser, m: re.Match[str]) -> list[str]:
    start = "Replace(would: Enter(), "
    found = one(p, f"~ enters with your choice of {m[1]} on it")
    if len(found) != 1 or not found[0].startswith(start) or "only_if" in found[0]:
        raise Refused(m[0])
    return [found[0].replace(start, f'{start}only_if: Paid("Escape"), ', 1)]


@clause(
    rf"you may play lands and cast (.*?)spells from the top of your library\. If you cast a creature spell this way, "
    rf"(?:that creature|it) enters with an additional ({COUNTERS}) counter on it"
)
def grown_from_top(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 400.7b]"""
    spells = no_lands(Spells(p, m[1] + "spells"))
    grows = f'Replace(would: Enter(), only_if: Is(This, [Type(Creature)]), does: [Counters(kind: "{m[2]}")])'
    return [
        "MayPlayFrom(from: Library, what: [Type(Land)])",
        f"MayPlayFrom(from: Library, what: {listing(spells)}, gains: [Gain([{grows}])])",
    ]


@rule(r"you may copy it\. You may choose new targets for the copy")
def may_copy(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(who: You, ") or t.the("it") != "Triggering":
        raise Refused(m[0])
    return ["May(then: [Copy(what: Triggering, new_targets: true)])"]


def exiled_with_counters(p: Parser, e: Event, said: str) -> str | None:
    """ "Exile that card with a blood counter on it instead". [CR 122.6]"""
    m = re.fullmatch(rf"exile (?:it|that card) with an? ({COUNTERS}) counter on it", said)
    if not m or e.it is None or not e.would.startswith("Move("):
        return None
    return f'To(zone: Exile), Also([PutCounters(kind: "{m[1]}", on: Now(Triggering))])'


WAYS.append(exiled_with_counters)


@clause(
    rf"you may (?:play lands and )?cast (.*?)spells from among cards (?:you own in exile|in exile you own) with ({COUNTERS}) counters on them"
)
def marked_cards(p: Parser, m: re.Match[str]) -> list[str]:
    like = no_lands(Spells(p, m[1] + "spells")) if m[1] or "play lands" not in m[0] else []
    if m[1] and "play lands" in m[0]:
        raise Refused(m[0])
    what = listing(["In(Exile)", "OwnedBy(You)", f'HasCounter("{m[2]}")', *like])
    return [f"MayPlay(what: All({what}))"]


# ---- One of a kind ----


@line_rule(r"Artifact landcycling (\S+)")
def finds_artifact_lands(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.29e]"""
    return [f'Named(word: Typecycling, what: [Type(Artifact), Type(Land)], cost: [Mana("{m[1]}")])']


@more("condition", r"(~|it) is enchanted, equipped, and has a counter on it")
def well_equipped(t: Text, m: re.Match[str]) -> str:
    parts = ("is enchanted", "is equipped", "has a counter on it")
    return f"AllOf([{', '.join(t.condition(f'{m[1]} {x}') for x in parts)}])"


@clause(
    r"spells you cast cost (\{\d\}) less to cast for each card with the same name as that spell in your graveyard"
)
def cheaper_again(p: Parser, m: re.Match[str]) -> list[str]:
    those = "Count(All([In(Graveyard), OwnedBy(You), NameOf(Triggering)]))"
    return [f'CostChange(of: Spells(cast_by: You), by: Less(mana: "{m[1]}"), times: {those})']


@clause(
    r"(?:each opponent|your opponents) can't cast (.*?)spells with mana value greater than the number of "
    r"(\w+) (?:that player controls|they control)"
)
def beyond_their_means(p: Parser, m: re.Match[str]) -> list[str]:
    theirs = listing([*Text(p).filters(m[2]), "ControlledBy(TriggeringPlayer)"])
    spells = Spells(p, m[1] + "spells")
    what = listing([*spells.what, f"ManaValue(Gt, Count(All({theirs})))"])
    return [f"Cant(what: Use(Spells(cast_by: Opponents, what: {what})))"]


@clause(r"~ can't attack unless (an? .+? creature) also attacks")
def not_without(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 508.1c]"""
    others = listing(Text(p).filters(m[1].partition(" ")[2]))
    return [f"Cant(what: AttackWithout(what: [This], others: {others}))"]


@clause(
    r"((?:basic )?lands) each player controls have (\w+) as long as that player controls three or fewer lands"
)
def of_the_poor(p: Parser, m: re.Match[str]) -> list[str]:
    who = "All([Player, Controls([Type(Land)], Le, N(3))])"
    [has] = p.keyword(m[2])
    return [
        f"Static(what: {listing([*Text(p).filters(m[1]), f'ControlledBy({who})'])}, does: [Gain([{has}])])"
    ]


@clause(
    r"you may cast (.*?)spells(.*?) from the top of your library\. If you cast a creature spell this way, it gains haste until end of turn"
)
def hasty_from_top(p: Parser, m: re.Match[str]) -> list[str]:
    """It enters in the turn in which it was cast: "until end of turn" is as long as that is so."""
    spells = Spells(p, m[1] + "spells" + m[2])
    if spells.by or spells.zones or "Type(Creature)" not in spells.what:
        raise Refused(m[0])
    now = "Static(what: [This], only_if: Is(This, [EnteredNow]), does: [Gain([Keyword(Haste)])])"
    return [
        f"MayPlayFrom(from: Library, what: {listing(no_lands(spells))}, gains: [Gain([{now}])])"
    ]


@clause(r"~ has protection from each of the exiled card's card types")
def safe_from_its_types(p: Parser, m: re.Match[str]) -> list[str]:
    """Its own ability, so that it is linked to the one that exiled the card. [CR 607.2a]"""
    if not exiled_before(Text(p), "the exiled card"):
        raise Refused(m[0])
    return [f"Named(word: Protection, what: [SharesCardType({THESE})])"]


@more("quality", r"each color among permanents you control")
def from_your_colors(p: Parser, m: re.Match[str]) -> list[str]:
    """You control what gives it, and perhaps not what has it. [CR 109.5]"""
    return ["SharesColor(All([In(Battlefield), ControlledBy(Controller(Giver))]))"]


@rule(r"(?:you may )?fateseal (\d+)")
def fatesealed(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.29a]"""
    act = f"Act(act: Fateseal, count: N({m[1]}))"
    return [f"May(then: [{act}])"] if m[0].startswith("you may") else [act]


# ---- What is done as it enters ----


@line_rule(
    r"As ~ enters, exile up to X (.*?cards) from your graveyard\. (?:It|~) enters with "
    rf"({NUM}|an?) ({COUNTERS}) counters? on it for each (?:creature )?card exiled this way\."
)
@line_rule(
    r"As ~ enters, you may reveal any number of other (.*?cards) from your hand\. (?:It|~) enters with "
    rf"({NUM}|an?) ({COUNTERS}) counters? on it for each card revealed this way\."
)
def for_each_shown(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 614.1c]"""
    hand = "reveal" in m[0]
    what = [*Text(p).filters(m[1], "card"), "In(Hand)" if hand else "In(Graveyard)", "OwnedBy(You)"]
    most = "" if hand else ", max: X"
    if hand:
        most = f", max: Count(All({listing(what)}))"
    shown = (
        'Reveal(what: Slot("those"))'
        if hand
        else 'Move(what: Slot("those"), to: Exile, slot: "those")'
    )
    n = "" if m[2] in ("a", "an") else number(m[2]).removeprefix("N(").removesuffix(")")
    each = 'Count(Slot("those"))'
    much = f"Times({n}, {each})" if n else each
    return [
        ENTERS.format(
            "",
            listing([first(
                f'Choose(from: {listing(what)}, min: N(0){most}, slot: "those")', shown,
                f'Change([Counters(kind: "{m[3]}", count: {much})])',
            )]),
        )
    ]  # fmt: skip


@more("event", r"(you cast|an opponent casts|a player casts) an? (.+? or [A-Z][a-z]+) spell")
def casts_either(t: Text, m: re.Match[str]) -> str:
    what = Spells(t.cards, m[2] + " spells").what
    casts = t.event(f"{m[1]} a spell")
    if "what: " in casts or not casts.startswith("Casts("):
        raise Refused(m[0])
    return f"{casts[:-1]}, what: {listing(what)})"


@clause(
    r"once during each of your turns, you may cast an? (.+?) spell from your graveyard (with .+)"
)
def once_from_grave(p: Parser, m: re.Match[str]) -> list[str]:
    spells = Spells(p, f"{m[1]} spells {m[2]}")
    if spells.by or spells.zones:
        raise Refused(m[0])
    return [f"MayPlayFrom(from: Graveyard, what: {listing(no_lands(spells))}, once: true)"]
