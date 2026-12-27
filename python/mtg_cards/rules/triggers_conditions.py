"""What has to be so: "if you control at least five other Mountains", "as long as no creatures died
this turn", "activate only if you've put a counter on a creature this turn".

What has happened is asked with the same events that abilities wait for: see `triggers`."""

from __future__ import annotations

import re

from ..parse import (
    COLORS,
    COUNTERS,
    MANY,
    NUM,
    SETTLED,
    Refused,
    Text,
    all_of,
    how_many,
    listing,
    more,
    number,
    one_of,
)
from .triggers import NOT_PAST, spells

CREATURES = "[Type(Creature), ControlledBy(You)]"
#: One object that has been mentioned.
ONE = (
    r"(?:~|it|that (?:creature|permanent|spell|land)|(?:enchanted|equipped) (?:creature|permanent|"
    r"artifact|land|Equipment))"
)
STAT = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}


def settled(t: Text, what: str) -> str:
    """What is a fact about the event itself, which nothing changes later: it isn't asked again as
    the ability resolves."""
    if not t.can_settle:
        raise Refused("what the event was like")
    t.provided.append(what)
    return SETTLED


def not_(cond: str) -> str:
    return f"Not({cond})"


def there(filters: list[str]) -> str:
    return f"Exists({listing(filters)})"


def yours(t: Text, p: str) -> list[str]:
    return [*t.filters(p), "ControlledBy(You)"]


def the_object(t: Text, p: str) -> str:
    return t.the(p) if p != "that spell" else spell_of(t)


def spell_of(t: Text) -> str:
    if t.it != "Triggering":
        raise Refused("which spell")
    return t.it


def others_too(t: Text) -> str:
    if t.it not in (None, "This") or t.spell:
        raise Refused("another than which")
    return "Other"


# ---- Said in other words ----

SAME = [
    # "Eight or more cards are in your graveyard".
    (rf"((?:{NUM}) or more .*?cards) are in (your graveyard|exile)", r"there are \1 in \2"),
    (r"an? (.*?card) is in your graveyard", r"there is a \1 in your graveyard"),
    (r"an? (.*?card) and an? (.*?card) are in your graveyard",
     r"there is a \1 in your graveyard and there is a \2 in your graveyard"),
    (r"you don't control an? (.+)", r"you control no \1s"),
    (r"you control (an? .+?) and (an? .+)", r"you control \1 and you control \2"),
    (r"you control (an?|another) (.+?) or (an? .+)", r"you control \1 \2 or you control \3"),
    (r"you control no permanents other than ~ and have no cards in hand",
     r"you control no other permanents and you have no cards in hand"),
    (r"you have an? card in hand", r"you have one or more cards in hand"),
    (rf"you have ({NUM} or more) cards in your library", r"your library has \1 cards in it"),
    (r"you have exactly (\w+) or (\w+) cards in hand",
     r"you have exactly \1 cards in hand or you have exactly \2 cards in hand"),
    (r"(.+) or if (.+)", r"\1 or \2"),
    (r"you've cast both an? (.+? spell) and an? (.+? spell) this turn",
     r"you cast a \1 this turn and you cast a \2 this turn"),
    (r"you gained and lost life this turn", r"you gained life this turn and you lost life this turn"),
    (r"you attacked with an? (.+?) this turn", r"a \1 you controlled attacked this turn"),
    (r"~ or another (.+?) entered the battlefield under your control this turn",
     r"a \1 entered the battlefield under your control this turn"),
    (r"any player controls an? (.+)", r"there is a \1 on the battlefield"),
    (r"another (.+?) is on the battlefield", r"there are one or more other \1s on the battlefield"),
    (r"it's not attacking", r"it isn't attacking"),
    (r"it(?:'s not| isn't) that player's turn", r"it's not their turn"),
]  # fmt: skip


@more("condition", "|".join(p for p, _ in SAME))
def in_other_words(t: Text, m: re.Match[str]) -> str:
    for pattern, other in SAME:
        if n := re.fullmatch(pattern, m[0]):
            return t.condition(n.expand(other))
    raise Refused(m[0])


# ---- What there is ----


@more("condition", r"you control three or more creatures with different powers")
def coven(t: Text, m: re.Match[str]) -> str:
    # There are three different numbers if one is between the least and the greatest.
    mine = f"All({CREATURES})"
    return (
        f"Exists([Type(Creature), ControlledBy(You), Power(Gt, Lowest(Power, {mine})), "
        f"Power(Lt, Highest(Power, {mine}))])"
    )


@more("condition", rf"you control (?:at least ({NUM})|({NUM}) or more) other (.+)")
def so_many_others(t: Text, m: re.Match[str]) -> str:
    what = [*yours(t, m[3]), others_too(t)]
    return f"Compare(Count(All({listing(what)})), Ge, {number(m[1] or m[2])})"


KINDS = {
    "transformed permanent": ["Transformed"],
    "stickered permanent": ["Stickered(None)"],
    "enchanted creature": ["Type(Creature)", 'Among(Host(All([Subtype("Aura")])))'],
    "equipped creature": ["Type(Creature)", 'Among(Host(All([Subtype("Equipment")])))'],
    "1/1 creature": ["Type(Creature)", "Power(Eq, N(1))", "Toughness(Eq, N(1))"],
    "face-down permanents": ["FaceDown"],
    "suspected Skeletons": ['Subtype("Skeleton")', "Designated(Suspected)"],
    "Ring-bearer": ["Designated(RingBearer)"],
    "outlaw": ["Outlaw"],
}


@more("condition", rf"you (control (?:an?|no|another)|don't control an?) ({'|'.join(KINDS)})")
def one_of_these(t: Text, m: re.Match[str]) -> str:
    what = [*KINDS[m[2]], "ControlledBy(You)"]
    if "another" in m[1]:
        what.append(others_too(t))
    found = there(what)
    return not_(found) if m[1] == "control no" or "don't" in m[1] else found


@more("condition", r"~ is your Ring-bearer")
def is_bearer(t: Text, m: re.Match[str]) -> str:
    return "Is(This, [Designated(RingBearer), ControlledBy(You)])"


@more("condition", rf"you control ({NUM}) or more permanents you don't own")
def not_yours(t: Text, m: re.Match[str]) -> str:
    what = "[ControlledBy(You), Not(OwnedBy(You))]"
    return f"Compare(Count(All({what})), Ge, {number(m[1])})"


@more("condition", rf"you control ({NUM}) or more (tapped )?([A-Z]\w+)s and/or ([A-Z]\w+)s")
def either_kind(t: Text, m: re.Match[str]) -> str:
    kinds = one_of([t.subtype(m[3]), t.subtype(m[4])])
    what = [*(["Tapped"] if m[2] else []), kinds, "ControlledBy(You)"]
    return f"Compare(Count(All({listing(what)})), Ge, {number(m[1])})"


@more(
    "condition",
    rf"you control ({NUM}) or more creatures that each have toughness greater than their power",
)
def tougher(t: Text, m: re.Match[str]) -> str:
    what = "[Type(Creature), TougherThanStrong, ControlledBy(You)]"
    return f"Compare(Count(All({what})), Ge, {number(m[1])})"


@more("condition", r"you control a permanent of each color")
def of_each_color(t: Text, m: re.Match[str]) -> str:
    return f"AllOf({listing(there([f'Color({c})', 'ControlledBy(You)']) for c in COLORS.values())})"


@more("condition", r"you control enchanted creature")
def your_host(t: Text, m: re.Match[str]) -> str:
    return "Is(Host(This), [ControlledBy(You)])"


@more("condition", r"another player controls enchanted creature")
def their_host(t: Text, m: re.Match[str]) -> str:
    return "Is(Host(This), [Not(ControlledBy(You))])"


GREATEST = rf"the greatest ({'|'.join(STAT)})"


@more(
    "condition",
    rf"you control (?:the|an?) ([a-z]+) with {GREATEST}"
    r"(?: or tied for the greatest [a-z ]+| among ([a-z]+)s on the battlefield)",
)
def the_greatest(t: Text, m: re.Match[str]) -> str:
    if m[3] and m[3] != m[1]:
        raise Refused(m[0])
    kind = t.filters(m[1])
    most = f"{STAT[m[2]]}(Ge, Highest({STAT[m[2]]}, All({listing(kind)})))"
    return there([*kind, "ControlledBy(You)", most])


@more("condition", r"all (.+? you control) are (.+)")
def all_are(t: Text, m: re.Match[str]) -> str:
    if m[2] not in COLORS:
        raise Refused(m[0])
    return not_(there([*t.filters(m[1]), f"Not(Color({COLORS[m[2]]}))"]))


@more("condition", r"an? (.+?) has an? (.+? counter) on it")
def one_has_counters(t: Text, m: re.Match[str]) -> str:
    kind = re.fullmatch(rf"({COUNTERS}) counter", m[2])
    if not kind:
        raise Refused(m[0])
    return there([*t.filters(m[1]), f'HasCounter("{kind[1]}")'])


@more(
    "condition",
    rf"there are ({MANY}) (?:({COUNTERS}) )?counters among (.+? you control)",
)
def counters_among(t: Text, m: re.Match[str]) -> str:
    cmp, n = t.how_many(m[1])
    those = f"All({listing(t.filters(m[3]))})"
    value = f'Counters("{m[2]}", {those})' if m[2] else f"AllCounters({those})"
    return f"Compare({value}, {cmp}, {n})"


@more("condition", rf"there are ({MANY}) other (.+) on the battlefield")
def others_there(t: Text, m: re.Match[str]) -> str:
    # The one that an event is about isn't one of the others either.
    other = "Not(Among(Triggering))" if t.it == "Triggering" else others_too(t)
    cmp, n = t.how_many(m[1])
    return f"Compare(Count(All({listing([*t.filters(m[2]), other])})), {cmp}, {n})"


@more("condition", rf"there are ({MANY}) (.*?cards) in (exile|a single graveyard)")
def cards_there(t: Text, m: re.Match[str]) -> str:
    cmp, n = t.how_many(m[1])
    if m[3] != "exile":
        if m[2] != "cards":
            raise Refused(m[0])
        return f"Exists([Player, HasCards(Graveyard, {cmp}, {n})])"
    kind = m[2].removesuffix("cards").strip()
    what = [*(t.noun(kind, card=True) if kind else []), "In(Exile)"]
    return f"Compare(Count(All({listing(what)})), {cmp}, {n})"


@more("condition", r"(you|an opponent) owns? a card in exile( that has an Adventure)?")
def owns_in_exile(t: Text, m: re.Match[str]) -> str:
    who = "You" if m[1] == "you" else "Opponents"
    return there(["In(Exile)", f"OwnedBy({who})", *(["HasAdventure"] if m[2] else [])])


@more("condition", r"your team controls (an?|another) (.+)")
def of_the_team(t: Text, m: re.Match[str]) -> str:
    other = [others_too(t)] if m[1] == "another" else []
    return there([*t.filters(m[2]), "ControlledBy(Team)", *other])


@more("condition", rf"({NUM}) or more (Auras|Equipment) are attached to (~|it)")
def so_many_attached(t: Text, m: re.Match[str]) -> str:
    kind = m[2].removesuffix("s")
    what = f'[Subtype("{kind}"), AttachedTo([Among({t.the(m[3])})])]'
    return f"Compare(Count(All({what})), Ge, {number(m[1])})"


@more("condition", rf"(~|it) is enchanted by (exactly {NUM}|{NUM} or more) Auras?")
def enchanted_by(t: Text, m: re.Match[str]) -> str:
    cmp, n = t.how_many(m[2])
    what = f'[Subtype("Aura"), AttachedTo([Among({t.the(m[1])})])]'
    return f"Compare(Count(All({what})), {cmp}, {n})"


@more("condition", r"another Aura is attached to enchanted creature")
def another_aura(t: Text, m: re.Match[str]) -> str:
    return 'Exists([Subtype("Aura"), Other, AttachedTo([Among(Host(This))])])'


@more("condition", r"an Equipment named ([^,]+) is attached to a creature you control")
def named_attached(t: Text, m: re.Match[str]) -> str:
    return f'Exists([Subtype("Equipment"), Named("{m[1]}"), AttachedTo({CREATURES})])'


@more("condition", rf"({ONE})(?:'s| is) enchanted or equipped")
def with_either(t: Text, m: re.Match[str]) -> str:
    if t.moved:
        raise Refused(m[0])
    kinds = one_of(['Subtype("Aura")', 'Subtype("Equipment")'])
    return f"Exists([{kinds}, AttachedTo([Among({t.the(m[1])})])])"


# ---- Players ----


def that_player(t: Text) -> str:
    return t.player("that player")


@more("condition", r"no opponent has more life than that player")
def most_life_there(t: Text, m: re.Match[str]) -> str:
    return f"Is({that_player(t)}, [Life(Ge, Highest(Life, Opponents))])"


@more("condition", r"a player has more life than each other player")
def one_has_most_life(t: Text, m: re.Match[str]) -> str:
    return "Compare(Count(All([Player, Life(Ge, Highest(Life, Players))])), Eq, N(1))"


@more("condition", rf"each player has ({NUM}) or (less|more) life")
def each_has_life(t: Text, m: re.Match[str]) -> str:
    how = "Gt" if m[2] == "less" else "Lt"
    return f"Not(Exists([Player, Life({how}, {number(m[1])})]))"


@more(
    "condition",
    r"your life total is (greater than or equal to|less than or equal to|greater than|less than) "
    r"your starting life total",
)
def starting_life(t: Text, m: re.Match[str]) -> str:
    how = {"greater than or equal to": "Ge", "less than or equal to": "Le",
           "greater than": "Gt", "less than": "Lt"}[m[1]]  # fmt: skip
    return f"Compare(Life(You), {how}, StartingLife)"


@more("condition", r"that player controls more (.+?) than (you|each other player)")
def they_control_more(t: Text, m: re.Match[str]) -> str:
    kind, who = t.filters(m[1]), that_player(t)
    if m[2] == "you":
        mine = f"Count(All({listing([*kind, 'ControlledBy(You)'])}))"
        return f"Is({who}, [Controls({listing(kind)}, Gt, {mine})])"
    theirs = f"Count(All({listing([*kind, f'ControlledBy({who})'])}))"
    return f"Not(Exists([Player, Not(Among({who})), Controls({listing(kind)}, Ge, {theirs})]))"


@more("condition", rf"an opponent controls at least ({NUM}) more (.+) than you")
def an_opponent_has_more(t: Text, m: re.Match[str]) -> str:
    kind = t.filters(m[2])
    mine = f"Count(All({listing([*kind, 'ControlledBy(You)'])}))"
    return f"Exists([Opponent, Controls({listing(kind)}, Ge, Sum([{mine}, {number(m[1])}]))])"


@more("condition", r"an opponent is poisoned")
def poisoned(t: Text, m: re.Match[str]) -> str:
    return 'Exists([Opponent, CounterCount("poison", Ge, N(1))])'


@more("condition", r"defending player is poisoned")
def defender_poisoned(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Attacks("):
        raise Refused(m[0])  # Before it attacks there is no defending player.
    return 'Is(Defender, [CounterCount("poison", Ge, N(1))])'


@more("condition", r"it's an opponent's turn")
def their_turn(t: Text, m: re.Match[str]) -> str:
    return "TurnOf(Opponents)"


@more("condition", r"you haven't completed (?!a )([A-Z].+)")
def not_completed(t: Text, m: re.Match[str]) -> str:
    return f'Not(Completed(You, "{m[1]}"))'


@more("condition", r"you cast (~|it) from anywhere other than your hand")
def cast_elsewhere(t: Text, m: re.Match[str]) -> str:
    if t.the(m[1]) != "This":
        raise Refused(m[0])
    return "AllOf([WasCast(You), Not(WasCastFrom(Hand))])"


@more("condition", r"you didn't cast (~|it) from your hand")
def not_cast_from_hand(t: Text, m: re.Match[str]) -> str:
    if t.the(m[1]) != "This":
        raise Refused(m[0])
    return "Not(AllOf([WasCast(You), WasCastFrom(Hand)]))"


# ---- One object ----


@more("condition", rf"({ONE}) (is not|isn't|is) a token|({ONE})'s (not )?a token")
def is_token(t: Text, m: re.Match[str]) -> str:
    found = f"Is({t.the(m[1] or m[3])}, [Token])"
    return found if m[2] == "is" or (m[3] and not m[4]) else not_(found)


@more("condition", rf"({ONE}) entered this turn")
def entered_now(t: Text, m: re.Match[str]) -> str:
    if t.moved:
        raise Refused(m[0])
    return f"Is({t.the(m[1])}, [EnteredNow])"


@more("condition", rf"({ONE}) (didn't enter the battlefield) this turn")
def not_entered(t: Text, m: re.Match[str]) -> str:
    if t.moved:
        raise Refused(m[0])
    return f"Not(Is({t.the(m[1])}, [EnteredNow]))"


@more("condition", rf"({ONE}) attacked this turn")
def attacked_now(t: Text, m: re.Match[str]) -> str:
    if t.moved:
        raise Refused(m[0])
    return f"Is({t.the(m[1])}, [Attacked])"


@more("condition", rf"({ONE})(?:'s| is) attacking alone")
def attacking_alone(t: Text, m: re.Match[str]) -> str:
    # [CR 506.5]
    one = t.the(m[1])
    rest = "Other" if one == "This" else f"Not(Among({one}))"
    return f"AllOf([Is({one}, [Attacking]), Not(Exists([Attacking, {rest}]))])"


@more("condition", r"no other creatures are attacking that player")
def nobody_else(t: Text, m: re.Match[str]) -> str:
    one, who = t.the("it"), that_player(t)
    return f"Not(Exists([AttackingWhom({who}), Not(Among({one}))]))"


@more("condition", rf"({ONE}) (has|had) ({NUM}) or more counters on it")
def so_many_counters(t: Text, m: re.Match[str]) -> str:
    if (m[2] == "had") != t.moved:
        raise Refused(m[0])
    return f"Compare(AllCounters({t.the(m[1])}), Ge, {number(m[3])})"


@more("condition", rf"({ONE}) has ({COUNTERS}) counters on it")
def some_counters(t: Text, m: re.Match[str]) -> str:
    return f'Is({t.the(m[1])}, [HasCounter("{m[2]}")])'


@more("condition", rf"({ONE}) has (madness|toxic)")
def with_word(t: Text, m: re.Match[str]) -> str:
    return f"Is({t.the(m[1])}, [Has({m[2].title()})])"


@more("condition", rf"({ONE}) is (\d+)/(\d+)")
def of_size(t: Text, m: re.Match[str]) -> str:
    return f"Is({t.the(m[1])}, [Power(Eq, N({m[2]})), Toughness(Eq, N({m[3]}))])"


@more("condition", rf"({ONE}) is (white|blue|black|red|green) (or|and) (\w+)")
def of_colors(t: Text, m: re.Match[str]) -> str:
    second = f"Color({COLORS[m[4]]})" if m[4] in COLORS else {"untapped": "Untapped"}.get(m[4])
    if not second:
        raise Refused(m[0])
    both = [f"Color({COLORS[m[2]]})", second]
    return f"Is({t.the(m[1])}, {listing(both if m[3] == 'and' else [one_of(both)])})"


@more(
    "condition",
    r"it (?:has|had) (greater (?:power|power or toughness)|power greater)(?: than|) (?:than )?~(?:'s power)?",
)
def stronger(t: Text, m: re.Match[str]) -> str:
    one = t.the("it")
    if one == "This" or ("had" in m[0]) != t.moved:
        raise Refused(m[0])
    each = [f"Compare({s}({one}), Gt, {s}(This))" for s in ("Power", "Toughness")]
    return f"AnyOf({listing(each)})" if "toughness" in m[1] else each[0]


@more(
    "condition",
    r"(?:its|that creature's) (power|toughness) is greater than ~'s(?: \1)?"
    r"(?: or its (toughness) is greater than ~'s toughness)?",
)
def stat_greater(t: Text, m: re.Match[str]) -> str:
    one = t.the("that creature" if m[0].startswith("that") else "it")
    if one == "This":
        raise Refused(m[0])
    each = [f"Compare({STAT[s]}({one}), Gt, {STAT[s]}(This))" for s in (m[1], m[2]) if s]
    return each[0] if len(each) == 1 else f"AnyOf({listing(each)})"


@more("condition", r"(it|~|that spell) (?:targets|has) (?:a single target|only ~)")
def one_target(t: Text, m: re.Match[str]) -> str:
    what = "TargetsOnly([This])" if m[0].endswith("only ~") else "TargetCount(Eq, 1)"
    if m[1] == "~":
        raise Refused(m[0])
    return f"Is({spell_of(t)}, [{what}])"


@more("condition", r"it targets an? (.*?spell)")
def targets_spell(t: Text, m: re.Match[str]) -> str:
    return (
        f"Is({t.the('it')}, [Targets({listing(['In(Stack)', 'Spell', *spells(t, 'a ' + m[1])])})])"
    )


@more("condition", r"it targets one or more other permanents you control")
def targets_yours(t: Text, m: re.Match[str]) -> str:
    if t.it != "Triggering":
        raise Refused(m[0])
    return f"Is({t.it}, [Targets([In(Battlefield), ControlledBy(You), Other])])"


STATES = {"attacking": "Attacking", "blocking": "Blocking", "tapped": "Tapped"}


@more("condition", rf"it targets an? ({'|'.join(STATES)}) or ({'|'.join(STATES)}) creature")
def targets_state(t: Text, m: re.Match[str]) -> str:
    states = one_of([STATES[m[1]], STATES[m[2]]])
    return f"Is({t.the('it')}, [Targets([In(Battlefield), Type(Creature), {states}])])"


@more("condition", rf"(at least ({NUM})|no) mana was spent to cast (it|that spell)")
def spent(t: Text, m: re.Match[str]) -> str:
    if t.it not in (None, "Triggering") or not t.when.startswith("Casts("):
        raise Refused(m[0])
    how = f"Ge, {number(m[2])}" if m[2] else "Eq, N(0)"
    return f"Compare(SpentOn(Triggering), {how})"


@more("condition", r"\{C\} (was|wasn't) spent to cast (?:it|~)")
def colorless_spent(t: Text, m: re.Match[str]) -> str:
    if t.it != "This":
        raise Refused(m[0])
    return f"Compare(ManaSpent(Colorless), {'Ge, N(1)' if m[1] == 'was' else 'Eq, N(0)'})"


# ---- Where this is ----


@more("condition", r"~ is in the command zone")
def in_command(t: Text, m: re.Match[str]) -> str:
    if not t.can_say_where:
        raise Refused(m[0])
    t.works_in, t.it = "Command", "This"
    return "Is(This, [In(Command)])"


@more("condition", r"this card is (suspended|exiled|in your graveyard)")
def it_is_there(t: Text, m: re.Match[str]) -> str:
    if not t.can_say_where:
        raise Refused(m[0])
    t.works_in = "Graveyard" if "graveyard" in m[1] else "Exile"
    t.it, t.moved = "This", False  # "If this card is exiled, put it onto the battlefield".
    if m[1] == "suspended":  # [CR 702.62b]
        return 'Is(This, [In(Exile), Has(Suspend), HasCounter("time")])'
    return f"Is(This, [In({t.works_in})])"


# ---- What the event was like ----


@more("condition", r"it didn't die")
def without_dying(t: Text, m: re.Match[str]) -> str:
    if t.it != "Triggering" or "from: Battlefield" not in t.when:
        raise Refused(m[0])
    return settled(t, "Not(Is(Now(Triggering), [In(Graveyard)]))")


@more("condition", r"you attacked with creatures with total power (\d+) or greater this combat")
def pack_tactics(t: Text, m: re.Match[str]) -> str:
    # Those that were declared, with the power they had then.
    if not t.when.startswith(("Attacks(", "AttacksWith(")):
        raise Refused(m[0])
    return settled(t, f"Compare(Power(All([Attacking, ControlledBy(You)])), Ge, N({m[1]}))")


@more("condition", rf"you attacked with exactly ({NUM}) other creatures? this combat")
def so_many_attacked(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Attacks(what: [This]"):
        raise Refused(m[0])
    others = "Count(All([Attacking, ControlledBy(You), Other]))"
    return settled(t, f"Compare({others}, Eq, {number(m[1])})")


@more("condition", r"you chose a creature other than ~ as your Ring-bearer")
def chose_another(t: Text, m: re.Match[str]) -> str:
    # Whoever controls a creature chooses one each time. [CR 701.54a]
    if t.when != "Does(act: Tempt, who: You)":
        raise Refused(m[0])
    return settled(t, "Exists([Designated(RingBearer), ControlledBy(You), Other])")


FIRST = (
    r"it's the first time (?:(\+1/\+1 )?counters have been put on|that creature has become tapped)"
    r"(?: that (?:creature|permanent))? this turn"
)


@more("condition", FIRST)
def first_time_for_it(t: Text, m: re.Match[str]) -> str:
    if t.it != "Triggering":
        raise Refused(m[0])
    it = "what: [Among(Triggering)]"
    if "tapped" in m[0]:
        event = f"Tapped({it})"
    else:
        kind = 'kind: "+1/+1", ' if m[1] else ""
        event = f"CountersPut({kind}{it})"
    if event.partition("(")[0] != t.when.partition("(")[0]:
        raise Refused(m[0])
    return settled(t, f"Compare(HowOften(when: {event}, during: Earlier), Eq, N(0))")


@more("condition", r"it's the (second|third) (.*?spell) you cast this turn")
def nth_this_turn(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Casts(who: You"):
        raise Refused(m[0])
    what = spells(t, f"a {m[2]}")
    f = f", what: {listing(what)}" if what else ""
    n = 2 if m[1] == "second" else 3
    nth = f"Compare(HowOften(when: Casts(who: You{f})), Eq, N({n}))"
    return settled(t, all_conditions([f"Is(Triggering, {listing(what)})", nth] if what else [nth]))


def all_conditions(each: list[str]) -> str:
    return each[0] if len(each) == 1 else f"AllOf({listing(each)})"


@more("condition", r"they attacked you and/or a planeswalker you control|they aren't attacking you")
def whom_they_attack(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("AttacksWith("):
        raise Refused(m[0])
    if "aren't" in m[0]:
        return settled(t, "Not(Exists([AttackingWhom(You)]))")
    mine = "All([Type(Planeswalker), ControlledBy(You)])"
    whom = one_of(["AttackingWhom(You)", f"AttackingWhom({mine})"])
    return settled(t, f"Exists([Type(Creature), {whom}])")


@more("condition", r"that creature had to attack this combat")
def had_to(t: Text, m: re.Match[str]) -> str:
    return f"Is({t.the('that creature')}, [HadToAttack])"


@more("condition", r"you're attacking two or more opponents")
def attacking_several(t: Text, m: re.Match[str]) -> str:
    return "Compare(Count(All([Opponent, AttackedBy(You)])), Ge, N(2))"


@more(
    "condition", r"that player had another land enter the battlefield under their control this turn"
)
def another_land(t: Text, m: re.Match[str]) -> str:
    # The one that the event is about is one of them.
    if not t.when.startswith("Moves(") or "Type(Land)" not in t.when:
        raise Refused(m[0])
    who = t.that_player or "Controller(Triggering)"
    event = f"Moves(what: [Type(Land), ControlledBy({who})], to: Battlefield)"
    return f"Compare(HowOften(when: {event}), Ge, N(2))"


# ---- What has happened ----

NOW = {
    "died": "dies", "entered": "enters", "left": "leaves", "attacked": "attacks",
    "blocked": "blocks", "transformed": "transforms", "dealt": "deals", "cast": "casts",
    "gained": "gains", "lost": "loses", "discarded": "discards", "sacrificed": "sacrifices",
    "drawn": "draws", "drew": "draws", "rolled": "rolls", "put": "puts", "played": "plays",
    "scried": "scries", "surveilled": "surveils", "created": "creates", "activated": "activates",
    "visited": "visits", "was": "is", "were": "are", "attack": "attacks", "lose": "loses",
    "play": "plays", "activate": "activates",
}  # fmt: skip
VERBS = "|".join(NOW)
FIXED = {
    "you visited an Attraction": "Compare(Visited(You), Ge, N(1))",
    "you faced a dilemma": "Compare(Dilemmas(You), Ge, N(1))",
    "your team gained life": "Happened(when: GainsLife(who: Team))",
    "you attacked with a creature": "Compare(AttackedWith(You), Ge, N(1))",
    "you scried or surveilled": "Happened(when: AnyOf([Does(act: Scry, who: You), "
    "Does(act: Surveil, who: You)]))",
}


def told_now(p: str) -> str:
    """ "A land you controlled was put into a graveyard" as an event: "... is put into ..."."""
    p = re.sub(r"\b(you|an opponent) controlled\b", r"\1 control", p)
    p = p.replace("an opponent control", "an opponent controls")
    p = re.sub(r"\bput into graveyards\b", "put into a graveyard", p)
    p = re.sub(r"\bhas been\b", "was", p)
    for at in re.finditer(rf" ({VERBS})\b", p):
        verb = NOW[at[1]]
        if p[: at.start()] in ("you", "they"):
            verb = {"loses": "lose", "is": "are"}.get(verb, of_you(verb))
        return p[: at.start()] + " " + verb + p[at.end() :]
    raise Refused(p)


def of_you(verb: str) -> str:
    return "scry" if verb == "scries" else verb.removesuffix("s")


@more("condition", r"(.+) this turn")
def has_happened(t: Text, m: re.Match[str]) -> str:
    said = re.sub(r"^you(?:'ve| have) ", "you ", m[1])
    no, count = False, ""
    said, n = re.subn(r"^(you|that player|an opponent) (?:didn't|haven't) ", r"\1 ", said)
    no |= bool(n)
    said, n = re.subn(r"^no (\w+)s\b", r"a \1", said)
    no |= bool(n)
    # Several of them, which can be one after the other.
    several = re.match(rf"(you \w+ )?({NUM}) or more (.+)", said)
    if several and several[2] != "one":
        if no:
            raise Refused(m[0])
        count = number(several[2])
        words = several[3].split(" ")
        at = next((i for i, w in enumerate(words) if re.search(r"(?<!s)s$|^dice$", w)), None)
        if at is None:
            raise Refused(m[0])
        words[at] = "die" if words[at] == "dice" else words[at].removesuffix("s")
        said = f"{several[1] or ''}a {' '.join(words)}"
    they = None
    if said.startswith("that player "):
        they = that_player(t)
        said = said.replace("that player", "a player", 1)
    if re.search(r"\b(?:it|that|they|their|its)\b", said):
        raise Refused(m[0])
    if found := FIXED.get(said):
        if count:
            raise Refused(m[0])
        return not_(found) if no else found
    u = Text(t.cards, it="This" if t.it == "This" else None)
    if t.it not in (None, "This") and re.search(r"~|\bother\b|\banother\b", said):
        raise Refused("other than which")
    event = u.event(told_now(said))
    if u.provided or u.works_in or u.per_turn or NOT_PAST.search(event):
        raise Refused(m[0])
    if "In(Battlefield)" in event or "AttacksWith" in event:
        raise Refused(m[0])  # That isn't asked of it as it was.
    if "Casts(" in event and "Other" in event and not t.spell:
        # A permanent isn't the spell that it was, which would count as another one. [CR 400.7]
        raise Refused("another than which")
    if they:
        event = event.replace("who: Players", f"who: {they}", 1)
        if they not in event:
            raise Refused(m[0])
    if count:
        return f"Compare({how_many(event)}(when: {event}), Ge, {count})"
    found = f"Happened(when: {event})"
    return not_(found) if no else found


@more("condition", rf"({ONE}) dealt (combat )?damage to (a player|another creature|it) this turn")
def it_dealt(t: Text, m: re.Match[str]) -> str:
    one, combat = t.the(m[1]), ", combat_only: true" if m[2] else ""
    if m[3] == "it":
        # "~ dealt damage to it."
        if one != "This" or t.it != "Triggering":
            raise Refused(m[0])
        to = "[Among(Triggering)]"
    else:
        to = "[Player]" if m[3] == "a player" else f"[Type(Creature), Not(Among({one}))]"
    source = "[This]" if one == "This" else f"[Among({one})]"
    return f"Happened(when: Damage(source: {source}, to: {to}{combat}))"


@more("condition", r"you put (?:a|one or more) (?:(.+?) )?counters? on (.+) this turn")
@more("condition", r"you've put (?:a|one or more) (?:(.+?) )?counters? on (.+) this turn")
def you_put_counters(t: Text, m: re.Match[str]) -> str:
    if m[1] and not re.fullmatch(COUNTERS, m[1]):
        raise Refused(m[0])
    kind = f'kind: "{m[1]}", ' if m[1] else ""
    if m[2] == "~":
        what = "[This]"
    elif re.match(r"an? ", m[2]):
        what = listing(t.filters(m[2].partition(" ")[2]))
    else:
        raise Refused(m[0])
    return f"Happened(when: CountersPut({kind}what: {what}, by: Some(You)))"


@more(
    "condition",
    r"an? (?:(.+?) )?counter was put on (~|a (?:permanent|creature) under your control) this turn",
)
def counter_was_put(t: Text, m: re.Match[str]) -> str:
    if m[1] and not re.fullmatch(COUNTERS, m[1]):
        raise Refused(m[0])
    kind = f'kind: "{m[1]}", ' if m[1] else ""
    creature = ["Type(Creature)"] if "creature" in m[2] else []
    what = ["This"] if m[2] == "~" else [*creature, "ControlledBy(You)"]
    return f"Happened(when: CountersPut({kind}what: {listing(what)}))"


@more("condition", r"three or more (.+?) cards were put into graveyards from anywhere this turn")
def many_buried(t: Text, m: re.Match[str]) -> str:
    what = all_of([*t.noun(m[1], card=True), "Not(Token)", "Not(SpellCopy)"])
    return f"Compare(HowOften(when: Moves(what: [{what}], to: Graveyard)), Ge, N(3))"
