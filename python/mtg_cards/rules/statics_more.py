"""Static abilities about the rules themselves: the "legend rule", what makes abilities trigger, when
spells can be cast and what for, unspent mana, what can't be sacrificed or paid with; and how things
were as a spell was cast."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    COUNTERS,
    MANA,
    NUM,
    TOGETHER,
    Parser,
    Refused,
    Text,
    all_of,
    count,
    line_rule,
    listing,
    more,
    number,
    one_of,
    rule,
)

from .costs_spent import spell as the_spell
from .statics import clause, one, whole
from .statics_combat import creatures
from .statics_entering import ENTERS, first
from .statics_players import whose
from .statics_spells import OWN, WHO, Spells, gerunds, no_lands, player

HERE = "Battlefield"
COLORED = "white|blue|black|red|green|colorless"

# ---- What the rules would do ----


@clause(r'the "legend rule" doesn\'t apply(?: to (.+))?')
def no_legend_rule(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 704.5j]"""
    return [f"Cant(what: LegendRule({listing(Text(p).filters(m[1]) if m[1] else [])}))"]


@clause(
    r"(.+?) entering(?: the battlefield)?( or dying)? don't cause abilities(?: of (.+?))? to trigger"
)
def nothing_happened(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 603.2f]"""
    what = listing(Text(p).filters(m[1]))
    of = f", of: {listing(Text(p).filters(m[3]))}" if m[3] else ""
    moves = [f"Moves(what: {what}, to: Battlefield)"]
    if m[2]:
        moves.append(f"Moves(what: {what}, from: Battlefield, to: Graveyard)")
    return [f"Cant(what: Trigger(when: {when}{of}))" for when in moves]


@clause(rf"({WHO}) can cast (.*?spells(?: .+)?) only any time they could cast a sorcery")
def only_as_sorceries(p: Parser, m: re.Match[str]) -> list[str]:
    spells = Spells(p, m[2])
    if spells.by is not None or m[1] == "you":
        raise Refused(m[0])
    spells.by = whose(p, m[1])
    of = spells.affected()
    return [f"Cant(what: UseUnless(of: {of}, unless: SorceryTime(TriggeringPlayer)))"]


@clause(r"(.+?) can't be (sacrificed|turned face up)")
def cant_be(p: Parser, m: re.Match[str]) -> list[str]:
    what = "BeSacrificed" if m[2] == "sacrificed" else "TurnFaceUp"
    return [f"Cant(what: {what}({listing(creatures(p, m[1]))}))"]


@clause(r"you can't sacrifice (.+)")
def you_cant_sacrifice(p: Parser, m: re.Match[str]) -> list[str]:
    what = [*Text(p).filters(m[1]), "ControlledBy(You)"]
    return [f"Cant(what: BeSacrificed({listing(what)}))"]


@clause(r"damage isn't removed from (.+?) during cleanup steps")
def damage_stays(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 514.2]"""
    return [f"Cant(what: HealInCleanup({listing(creatures(p, m[1]))}))"]


@clause(rf"(.+?) can't have ({COUNTERS}) counters put on them")
def without_counters(p: Parser, m: re.Match[str]) -> list[str]:
    return [f'Cant(what: PutCountersOf(kind: "{m[2]}", on: {listing(Text(p).filters(m[1]))}))']


@clause(
    r"players can't (?:(pay life)|sacrifice (.+?)|pay life or sacrifice (.+?)) to cast spells or activate abilities"
)
def cant_pay_with(p: Parser, m: re.Match[str]) -> list[str]:
    what = m[2] or m[3]
    parts = ["life: true"] if not m[2] else []
    if what:
        parts.append(f"sacrifice: {listing(Text(p).filters(what))}")
    return [f"Cant(what: PayWith({', '.join(parts)}))"]


# ---- Mana that isn't spent ----


@clause(rf"(you|players) don't lose unspent (?:({COLORED}) )?mana as steps and phases end")
def keeps_mana(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 106.4, 500.5]"""
    kinds = f", kinds: [{m[2].title()}]" if m[2] else ""
    return [f"KeepsMana(who: {'You' if m[1] == 'you' else 'Players'}{kinds})"]


@clause(rf"if you would lose unspent mana, that mana becomes ({COLORED}) instead")
def mana_becomes(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"KeepsMana(who: You, becomes: {m[1].title()})"]


# ---- For another cost, once ----

ONCE = r"(once each turn|once during each of your turns), "


def only_once(said: str) -> str:
    return ", once: true, any_turn: true" if said == "once each turn" else ", once: true"


def may_pay(p: Parser, spells: Spells, cost: list[str], once: str) -> str:
    if spells.by not in (None, "You") or spells.controlled:
        raise Refused("who casts them")
    what = f", what: {listing(spells.what)}" if spells.what else ""
    zones = f", from: {listing(spells.zones)}" if spells.zones else ""
    return f"MayPayFor(who: You{what}{zones}, cost: {listing(cost)}{once})"


@clause(
    rf"{ONCE}you may pay ({MANA}|\{{0\}}) rather than pay the mana cost for (an? .*?spell you cast(?: .+?)??)"
    r"(?: with mana value X or less, where X is (.+))?"
)
def pays_once(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 118.9]"""
    spells = Spells(p, m[3].partition(" ")[2])
    if m[4]:
        spells.what.append(f"ManaValue(Le, {Text(p).value(m[4])})")
    return [may_pay(p, spells, [f'Mana("{m[2]}")'], only_once(m[1]))]


@clause(
    rf"{ONCE}you may cast (an? .*?spell(?: .+?)?) from your hand( or the top of your library)? "
    r"(?:without paying its mana cost|by paying (life equal to its mana value) rather than paying its mana cost)"
)
def free_once(p: Parser, m: re.Match[str]) -> list[str]:
    if m[3]:
        # Once for both, so they can't be two abilities.
        raise Refused(m[0])
    spells = Spells(p, m[2].partition(" ")[2])
    if spells.zones:
        raise Refused(m[0])
    spells.zones = ["Hand"]
    cost = ["Life(ManaValue(This))"] if m[4] else []
    return [may_pay(p, spells, cost, only_once(m[1]))]


@clause(
    rf"{ONCE}you may cast (an? .*?spell(?: .+?)?) by paying life equal to its mana value rather than paying its mana cost"
)
def for_life_once(p: Parser, m: re.Match[str]) -> list[str]:
    spells = Spells(p, m[2].partition(" ")[2])
    return [may_pay(p, spells, ["Life(ManaValue(This))"], only_once(m[1]))]


@clause(r"you may (?:cast (.*?spells(?: .+?)?) from your hand without paying their mana costs?)")
def free_from_hand(p: Parser, m: re.Match[str]) -> list[str]:
    spells = Spells(p, m[1])
    if spells.zones:
        raise Refused(m[0])
    spells.zones = ["Hand"]
    return [may_pay(p, spells, [], "")]


@clause(
    rf"(?:{ONCE})?you may (?:(play a )(.+?) or )?cast (.*?spells?(?: .+?)?) from (your graveyard|the top of your library)"
    r"(?: by (.+?) in addition to(?: paying)? (?:its|their) other costs)?"
)
def from_elsewhere(p: Parser, m: re.Match[str]) -> list[str]:
    """ "Once each turn, you may play a historic land or cast a historic spell from the top of your library"."""
    said = m[4]
    # What costs more isn't used up by being cast.
    if bool(m[1]) != said.startswith(("a ", "an ")) or bool(m[1]) == bool(m[6]):
        raise Refused(m[0])
    spells = Spells(p, said.partition(" ")[2] if m[1] else said)
    if spells.by or spells.zones:
        raise Refused(m[0])
    what = no_lands(spells)
    if m[2]:
        if m[6]:
            raise Refused(m[0])
        lands = Text(p).filters(m[3])
        what = [one_of([all_of(lands), all_of(what)])]
    plus = f", plus: {listing(gerunds(p, m[6]))}" if m[6] else ""
    once = only_once(m[1]) if m[1] else ""
    return [f"MayPlayFrom(from: {OWN[m[5]]}, what: {listing(what)}{once}{plus})"]


# ---- How others enter, and what is put on them ----


@line_rule(r"([^\".]+?) enters? untapped\.")
def enter_untapped(p: Parser, m: re.Match[str]) -> list[str]:
    if "~" in m[1] or "," in m[1]:
        raise Refused(m[0])
    return [f"Replace(would: Enter(what: {listing(those_who_enter(p, m[1]))}), does: [Untapped])"]


@clause(r"([^\".,]+?) enters? untapped")
def enters_untapped(p: Parser, m: re.Match[str]) -> list[str]:
    return enter_untapped(p, m)


def those_who_enter(p: Parser, said: str) -> list[str]:
    said = re.sub(r"^each ", "", said[:1].lower() + said[1:])
    try:
        return Text(p).filters(said)
    except Refused:
        return Text(p).filters(said[:1].upper() + said[1:])  # A subtype.


MUCH = {
    "half that many": "Half(of: TriggeringAmount)", "twice that many": "Times(2, TriggeringAmount)",
    "that many plus one": "Sum([TriggeringAmount, N(1)])",
}  # fmt: skip


@clause(
    rf"if (you|an opponent) would put one or more (?:({COUNTERS}) )?counters on (.+?), "
    rf"(?:they )?put ({'|'.join(MUCH)})(?: of (?:each of )?those kinds of counters| (?:{COUNTERS}) counters) on "
    r"(?:that|it)[^,.]*? instead(, rounded down)?"
)
def puts_otherwise(p: Parser, m: re.Match[str]) -> list[str]:
    if bool(m[5]) != m[4].startswith("half"):
        raise Refused(m[0])
    kind = f', kind: "{m[2]}"' if m[2] else ""
    on = listing(can_have_counters(p, m[3]))
    by = player(p, m[1].replace("an opponent", "your opponents")) if m[1] != "you" else "You"
    return [f"Replace(would: PutCounters(on: {on}{kind}, by: {by}), does: [Amount({MUCH[m[4]]})])"]


def can_have_counters(p: Parser, said: str) -> list[str]:
    if said == "a permanent or player":
        return []
    if m := re.fullmatch(r"(an? .+?) or on yourself", said):
        return [one_of([all_of(can_have_counters(p, m[1])), "Among(You)"])]
    if not re.match(r"an? ", said):
        raise Refused(said)
    return Text(p).filters(said.partition(" ")[2])


@line_rule(
    rf"([^\".~]+?) enters? with an additional ({COUNTERS}) counter on (?:it|them) for each (mana from .+? spent to cast (?:it|them))\."
)
def counters_for_mana(p: Parser, m: re.Match[str]) -> list[str]:
    what = those_who_enter(p, m[1])
    t = Text(p)
    t.it = "Triggering"
    n = t.each(m[3].replace("cast them", "cast it"))
    return [
        f'Replace(would: Enter(what: {listing(what)}), does: [Counters(kind: "{m[2]}", count: {n})])'
    ]


@line_rule(
    r"([^\".~]+?) enters with a number of additional ([^ ]+) counters on it equal to ~'s power and as an? ([A-Z]\w+) in addition to its other types\."
)
def as_a_mutant(p: Parser, m: re.Match[str]) -> list[str]:
    """Another permanent says what type it is, so that isn't copied. [CR 707.2]"""
    t = Text(p)
    what = listing(those_who_enter(p, m[1]))
    kind = t.subtype(m[3])[len("Subtype(") : -1]
    return [
        f'Replace(would: Enter(what: {what}), does: [Counters(kind: "{m[2]}", count: Power(This)), '
        f"Gains([Subtypes(types: [{kind}], keep: true)])])"
    ]


# ---- Tokens that are something else ----


@clause(
    r"(?:the first time )?(?:if )?you would create one or more tokens( each turn)?, you may instead create that many tokens that are copies of "
    r"(enchanted permanent|equipped creature|~)"
)
def other_tokens(p: Parser, m: re.Match[str]) -> list[str]:
    of = "This" if m[2] == "~" else "Host(This)"
    only = ""
    if bool(m[1]) != m[0].startswith("the first time"):
        raise Refused(m[0])
    if m[1]:
        made = "Moves(what: [Token, OwnedBy(You)], to: Battlefield)"
        only = f", only_if: Not(Happened(when: {made}))"
    return [
        f"Replace(would: CreateTokens(who: You){only}, may: true, does: [TokensLike(CopyOf(of: {of}))])"
    ]


# ---- What the mana came from ----

SOURCE = r"(?:(?:an? )?([A-Z][a-z]+?)s?|(?:an )?(artifact)(?: sources?)?|(?:a )?(creature)s?)"


def spent_from(t: Text, m: re.Match[str], at: int, spell: str) -> str:
    """ "Mana from a Treasure": how much of it was spent on that. [CR 106.3]"""
    kind = t.subtype(m[at]) if m[at] else f"Type({(m[at + 1] or m[at + 2]).title()})"
    return f"SpentFrom(of: {the_spell(t, spell)}, from: [{kind}])"


@more("each", rf"mana from {SOURCE} (?:that was )?spent to cast (it|~|this spell|that spell)")
def mana_from(t: Text, m: re.Match[str]) -> str:
    return spent_from(t, m, 1, m[4])


@more(
    "condition",
    rf"(?:({NUM}) or more )?mana from {SOURCE} was spent to cast (it|~|this spell|that spell)",
)
def came_from(t: Text, m: re.Match[str]) -> str:
    n = number(m[1]) if m[1] else "N(1)"
    return f"Compare({spent_from(t, m, 2, m[5])}, Ge, {n})"


# ---- Costs ----


@more("cost", r"Unattach ([A-Z][^\",]+|~)")
def comes_off(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    """[CR 701.3d]"""
    from .statics_worn import giver

    # "It deals 3 damage to any target": what was named last.
    t.it = "This" if m[1] == "~" else giver(t, m[1])
    return [f"Unattach({t.it})"], HERE


@more("cost", rf"Untap ({NUM}) tapped (.+)")
def untaps_others(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    return [f"UntapTapped(what: {listing(t.filters(m[2]))}{count(m[1])})"], HERE


@more(
    "cost", rf"Put ({NUM}) (.+? from your (?:hand|graveyard)) on (top|the bottom) of your library"
)
def puts_back(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    where = "OnTop" if m[3] == "top" else "OnBottom"
    return [f"{where}(what: {listing(t.filters(m[2]))}{count(m[1])})"], HERE


# ---- What has happened ----


@more("condition", r"(it|~|he|she) hasn't dealt damage yet")
def harmless(t: Text, m: re.Match[str]) -> str:
    return f"Is({t.the(m[1])}, [Not(HasDealtDamage)])"


@more("condition", rf"(an opponent|a player) lost (?:({NUM}) or more )?life this turn")
def one_lost_life(t: Text, m: re.Match[str]) -> str:
    who = "Opponent" if m[1] == "an opponent" else "Player"
    return f"Exists([{who}, LostLife(Ge, {number(m[2]) if m[2] else 'N(1)'})])"


@more("condition", r"a player other than you lost life this turn")
def other_lost_life(t: Text, m: re.Match[str]) -> str:
    return "Exists([Player, Not(Among(You)), LostLife(Ge, N(1))])"


@more("condition", r"you gained (and|or) lost life this turn")
def both_ways(t: Text, m: re.Match[str]) -> str:
    many = "AllOf" if m[1] == "and" else "AnyOf"
    return f"{many}([Happened(when: GainsLife(who: You)), Compare(LifeLost(You), Ge, N(1))])"


@more("each", rf"(opponent|of your opponents) who lost (?:({NUM}) or more )?life this turn")
def losers(t: Text, m: re.Match[str]) -> str:
    return f"Count(All([Opponent, LostLife(Ge, {number(m[2]) if m[2] else 'N(1)'})]))"


@more("condition", r"it wasn't cast")
def came_otherwise(t: Text, m: re.Match[str]) -> str:
    return f"Is({t.the('it')}, [Not(WasCast(Players))])"


@more("condition", rf"there are ({NUM}) or more permanent types among (.+)")
def many_permanent_types(t: Text, m: re.Match[str]) -> str:
    return f"Compare({t.value(f'the number of permanent types among {m[2]}')}, Ge, {number(m[1])})"


@more("value", r"the number of permanent types among (.+)")
def permanent_types(t: Text, m: re.Match[str]) -> str:
    return f"PermanentTypesAmong(All({listing(t.filters(m[1]))}))"


# ---- Colors ----

SO_MANY = r"(?:exactly )(two|three|four) colors"


@more("filters", rf"(.+?) (?:(that's|that are|with)|that (?:isn't|aren't)) {SO_MANY}")
def of_colors(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    fits = f"ColorCount(Eq, {number(m[3])})"
    return [*t.filters(m[1], zone), fits if m[2] else f"Not({fits})"]


@line_rule(r"As ~ enters, choose two colors\.")
def two_colors(p: Parser, m: re.Match[str]) -> list[str]:
    does = first(
        'ChooseWord(from: Any(Color), slot: "a")',
        'ChooseWord(from: Any(Color), other_than: ["a"], slot: "b")',
        'Link("a")',
        'Link("b")',
    )
    return [ENTERS.format("", listing([does]))]


COLORS_CHOSEN = r"As ~ enters, choose two colors\."


def both_colors(t: Text) -> None:
    if not re.search(COLORS_CHOSEN, t.cards.about):
        raise Refused("which colors")


@more("condition", r"it's at least one of the chosen colors")
def one_of_them(t: Text, m: re.Match[str]) -> str:
    both_colors(t)
    return f'Is({the_spell(t, "it")}, [OneOf([Chosen("a"), Chosen("b")])])'


@more("each", r"of the chosen colors it is")
def so_many_of_them(t: Text, m: re.Match[str]) -> str:
    both_colors(t)
    it = the_spell(t, "it")
    each = (f'If(Is({it}, [Chosen("{x}")]), N(1), N(0))' for x in "ab")
    return f"Sum({listing(each)})"


@clause(
    rf"(each spell you cast) costs ({MANA}) (more|less) to cast for each of the chosen colors it is"
)
def by_two_colors(p: Parser, m: re.Match[str]) -> list[str]:
    both_colors(Text(p))
    for_one = one(p, f"{m[1].replace('each spell', 'spells')} cost {m[2]} {m[3]} to cast")
    if len(for_one) != 1 or not for_one[0].startswith("CostChange(of: Spells(cast_by: You)"):
        raise Refused(m[0])
    return [
        for_one[0].replace("cast_by: You", f'cast_by: You, what: [Chosen("{x}")]') for x in "ab"
    ]


# ---- Life that is paid ----


@line_rule(r"As ~ enters, pay any amount of life\.")
def pays_any(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 119.4]"""
    does = first(
        'ChooseNumber(max: Life(You), slot: "paid")',
        'MayPay(must: true, cost: [Life(Stored("paid"))])',
        'Link("paid")',
    )
    return [ENTERS.format("", listing([does]))]


@more("value", r"the life paid as (?:~|it) entered")
def was_paid(t: Text, m: re.Match[str]) -> str:
    if "As ~ enters, pay any amount of life." not in t.cards.about:
        raise Refused(m[0])
    return 'Stored("paid")'


# ---- Discarded because of an opponent ----

FORCED = r"a spell or ability an opponent controls causes you to discard"


@more("event", rf"{FORCED} (this card|a card)")
def forced_discard(t: Text, m: re.Match[str]) -> str:
    this = m[1] == "this card"
    t.it, t.moved = "This" if this else "Triggering", True
    if this:
        return "Discards(what: [This], caused_by: Opponents)"
    return "Discards(who: You, caused_by: Opponents)"


@line_rule(
    rf"If {FORCED} this card, put it onto the battlefield(?: with ({NUM}) ({COUNTERS}) counters? on it)? "
    r"instead of putting it into your graveyard\."
)
def comes_instead(p: Parser, m: re.Match[str]) -> list[str]:
    put = ""
    if m[1]:
        put = f', as_: [Counters(kind: "{m[2]}"{count(m[1])})]'
        raise Refused(put)
    return [
        "Replace(would: Move(what: [This], to: Graveyard, discard: true, caused_by: Opponents), "
        "zone: Hand, does: [To(zone: Battlefield)])"
    ]


# ---- As the spell was cast ----


@more("condition", r"you controlled (an? [^,]+?) as you cast this spell")
def controlled_then(t: Text, m: re.Match[str]) -> str:
    what = listing([*t.filters(m[1].partition(" ")[2]), "ControlledBy(You)"])
    return noted(t, m[1], f"Exists({what})")


def noted(t: Text, name: str, cond: str) -> str:
    """The card itself has to note that as it is cast; `with_notes` adds what does."""
    t.cards.__dict__.setdefault("notes", {})[name] = cond
    return f'SoAsCast("{name}")'


def with_notes(p: Parser, found: list[str]) -> list[str]:
    said = dict.fromkeys(re.findall(r'SoAsCast\("([^"]+)"\)', " ".join(found)))
    notes = p.__dict__.get("notes", {})
    return [*(f'NotesAsCast(name: "{n}", only_if: {notes[n]})' for n in said if n in notes), *found]


TOGETHER.append(with_notes)


# ---- What an attacker doesn't do ----


@rule(r"(~|[Ii]t|that creature|enchanted creature) assigns no combat damage this turn")
def deals_none(t: Text, m: re.Match[str]) -> list[str]:
    """That isn't prevention. [CR 510.1a]"""
    who = t.the(m[1].lower())
    what = "This" if who == "This" else f"Among({who})"
    return [f"Rules(rules: [Cant(what: AssignCombatDamage([{what}]))])"]


@rule(r"add two mana of different colors")
def two_different(t: Text, m: re.Match[str]) -> list[str]:
    return ["AddManaOf(choices: AnyColor, count: N(2), different: true)"]


# ---- The same for a time ----

#: Rules that go for whatever comes later, too, and don't change what anything is. [CR 611.2c]
FOR_ALL = (
    "Cant(", "AsThoughFlash(", "MayPlayFrom(", "KeepsMana(", "Replace(", "CostChange(", "Shows(",
    "MayPayFor(", "AsThoughOwn(",
)  # fmt: skip
UNTIL = {
    "this turn": "", "until end of turn": "", "until your next turn": ", until: NextTurn(You)",
    "until the end of your next turn": ", until: EndOfNextTurn(You)",
}  # fmt: skip
#: What the rest of the text has to say; and what has to be looked at as it is now.
ABOUT = re.compile(
    r"\b(?:that|those|it|its|they|them|he|she|his|her|target|chosen|this way|X)\b(?! would)|~|[Ee]nchanted|[Ee]quipped"
)


@rule(
    r"(?P<until>[Uu]ntil (?:end of turn|your next turn|the end of your next turn)), (?P<what>[^\"]+)"
)
@rule(r"(?P<what>[^\"]+) (?P<until>this turn|until your next turn)")
def for_a_time(t: Text, m: re.Match[str]) -> list[str]:
    """ "Your opponents can't cast spells this turn"."""
    said, until = m["what"], UNTIL[m["until"].lower()]
    if m["until"] == "this turn" and said.count(" this turn") == 1:
        said = said.replace(" this turn", "")  # "You can't A this turn and B this turn".
    before = re.sub(r"\bif (?:it|that \w+) would\b", "", said)
    if ABOUT.search(before.partition(" would ")[0]) or "this turn" in said:
        raise Refused(f"what is it about: {said!r}")
    found = whole(t.cards, said[:1].upper() + said[1:])
    if not all(a.startswith(FOR_ALL) for a in found) or re.search(
        r"\b(?:This|Other)\b", str(found)
    ):
        raise Refused(f"for a time: {found}")
    return [f"Rules(rules: {listing(found)}{until})"]


@more("cost", rf"[Rr]emove ({NUM}|X) (?:({COUNTERS}) )?counters from among (.+)")
def counters_among(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    """They can be on any of these, and of any kinds if none is said."""
    kinds = f'kinds: ["{m[2]}"], ' if m[2] else ""
    what = listing(t.filters(m[3]))
    if "In(" in what or not re.search(r"ControlledBy\(You\)", what):
        raise Refused(m[0])
    return [
        f"RemoveCounters({kinds}count: {number(m[1])}, from: {what}, among: true)"
    ], "Battlefield"


@more("event", r"you cast or copy (an? .+? spell)")
def cast_or_copy(t: Text, m: re.Match[str]) -> str:
    """Once for each copy. [CR 707.10]"""
    casts = t.event(f"you cast {m[1]}")
    if not re.fullmatch(r"Casts\(who: You, what: \[.*\]\)", casts):
        raise Refused(m[0])
    return f"AnyOf([{casts}, Copies{casts.removeprefix('Casts')}])"


@line_rule(r"((?:Crew|Equip) \S+)\. Activate only once each turn\.")
def once_a_turn(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 602.5b]"""
    found = p.keyword(m[1])
    if len(found) != 1 or not found[0].startswith("Named("):
        raise Refused(m[0])
    return [f"{found[0][:-1]}, per_turn: 1)"]


@clause(
    r"rather than pay the mana cost for a spell, its controller may discard a card that shares a color with that spell"
)
def dreamed(p: Parser, m: re.Match[str]) -> list[str]:
    return ["MayPayFor(who: Players, cost: [Discard(what: [SharesColor(This)])])"]
