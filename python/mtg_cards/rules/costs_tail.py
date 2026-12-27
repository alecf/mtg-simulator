"""What is left of costs and of what players and their permanents have: "you gain hexproof until end
of turn", "untap all artifacts you control during each other player's untap step", what an opponent
did to be trapped, and paying something else for spells that something lets somebody cast."""

from __future__ import annotations

import re

from ..parse import (
    LASTS,
    MANA,
    NUM,
    Parser,
    Refused,
    Text,
    abilities_in,
    line_rule,
    listing,
    more,
    number,
    rule,
)
from .costs import HERE, Costs

# ---- What players have for a time ----

FROM = r"(hexproof|shroud|protection)(?: [^.]+?)?"


def forever(until: str) -> str:
    from ..parse import DURATIONS

    end = DURATIONS[until.lower()]
    return "" if end == "EndOfTurn" else f", until: {end}"


def those_have(t: Text, what: str) -> str:
    if " of your choice" in what or "that " in what:
        raise Refused(f"which: {what!r}")
    return listing(abilities_in(t, what))


@rule(rf"(?:[Yy]ou) gain ({FROM}) ({LASTS})")
@rule(rf"({LASTS}), (?:you) gain ({FROM})")
def you_have(t: Text, m: re.Match[str]) -> list[str]:
    what, until = (m[1], m[3]) if re.match(r"hexproof|shroud|protection", m[1]) else (m[2], m[1])
    return [f"Rules(rules: [PlayersHave(have: {those_have(t, what)})]{forever(until)})"]


@rule(rf"[Yy]ou and (permanents|creatures|planeswalkers) you control gain ({FROM}) ({LASTS})")
def you_and_yours_have(t: Text, m: re.Match[str]) -> list[str]:
    """Those that are there now, and you."""
    has, until = those_have(t, m[2]), forever(m[4])
    kind = "" if m[1] == "permanents" else f"Type({m[1][:-1].title()}), "
    return [
        f"Rules(rules: [PlayersHave(have: {has})]{until})",
        f"Lasting(what: All([{kind}ControlledBy(You)]), does: [Gain({has})]{until})",
    ]


# ---- Untapping more often ----


@line_rule(r"Untap (.+) during each other player's untap step\.")
def also_untaps(p: Parser, m: re.Match[str]) -> list[str]:
    if m[1] == "~":
        return ["AlsoUntaps([This])"]
    what = re.fullmatch(r"(?:all|each) (.+? you control(?: .+)?)", m[1])
    if not what:
        raise Refused(m[0])
    return [f"AlsoUntaps({listing(Text(p).filters(what[1]))})"]


# ---- What was paid with ----


@more("filters", r"(?:other )?creatures? that convoked (?:~|this spell|it)")
def convoked(t: Text, m: re.Match[str]) -> list[str]:
    if m[0].startswith("other ") or m[0].endswith("it") and t.the("it") != "This":
        raise Refused(m[0])
    return ['Among(PaidWith("Convoke"))']


@more("filters", r"(.+?) that(?:'s| is| are) one or more colors")
def colorful(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1], zone), "Not(Colorless)"]


@more("filters", rf"(.+?) with mana cost ({MANA}(?: or {MANA})*)")
def of_cost(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    costs = [f'"{c}"' for c in m[2].split(" or ")]
    if "X" in m[2]:
        raise Refused(m[0])
    return [*t.filters(m[1], zone), f"CostIs({listing(costs)})"]


# ---- Costs ----


@more("cost", r"Pay life equal to the number of colors in your commanders?'s? color identity")
def life_for_colors(t: Text, m: re.Match[str]) -> Costs:
    return ["Life(CommanderColors)"], HERE


@line_rule(
    r"(Dash|Blitz|Flashback|Evoke|Warp|Escape|Spectacle) costs you pay cost ((?:\{\w+\})+) (less|more)(?: for each (.+))?\."
)
def costs_you_pay(p: Parser, m: re.Match[str]) -> list[str]:
    by = f'Less(mana: "{m[2]}")' if m[3] == "less" else f'More([Mana("{m[2]}")])'
    times = f", times: {Text(p, it='This').each(m[4])}" if m[4] else ""
    return [f'CostChange(of: Spells(cast_by: You, paid: "{m[1]}"), by: {by}{times})']


@line_rule(
    rf"Flashback ((?:{MANA})+)\. This spell costs \{{X\}} (less|more) to cast this way, where X is (.+)\."
)
def flashback_for_less(p: Parser, m: re.Match[str]) -> list[str]:
    by = 'Less(mana: "{1}")' if m[2] == "less" else 'More([Mana("{1}")])'
    return [
        *p.abilities(f"Flashback {m[1]}", False, False),
        f'CostChange(of: This, by: {by}, times: {Text(p, it="This").value(m[3])}, only_if: Paid("Flashback"))',
    ]


# ---- What an opponent did ----

COUNT = rf"({NUM}) or more"


def of_one(event: str, n: str) -> str:
    """One of them alone did it so often."""
    return f"Compare(Most(of: Opponents, each: HowOften(when: {event})), Ge, {number(n)})"


@more(
    "condition",
    rf"an opponent had (?:an? (.+?)|{COUNT} (.+?)) enter(?: the battlefield)? under their control this turn",
)
def they_had_enter(t: Text, m: re.Match[str]) -> str:
    what = t.filters(m[1] or m[3])
    if m[1]:
        return f"Happened(when: Moves(what: {listing([*what, 'ControlledBy(Opponents)'])}, to: Battlefield))"
    return of_one(
        f"Moves(what: {listing([*what, 'ControlledBy(Slot("it"))'])}, to: Battlefield)", m[2]
    )


@more(
    "condition", rf"an opponent had {COUNT} cards put into their graveyard from anywhere this turn"
)
def they_had_buried(t: Text, m: re.Match[str]) -> str:
    return of_one('Moves(what: [OwnedBy(Slot("it")), Not(Token)], to: Graveyard)', m[1])


@more("condition", rf"an opponent drew {COUNT} cards this turn")
def they_drew(t: Text, m: re.Match[str]) -> str:
    return of_one('Draws(who: Slot("it"))', m[1])


@more("condition", r"an opponent (?:has )?cast an? (.+?) spell this turn")
def they_cast(t: Text, m: re.Match[str]) -> str:
    from .costs_change import spell_kind

    return f"Happened(when: Casts(who: Opponents, what: {listing(spell_kind(t, m[1]))}))"


# ---- Something else for the mana cost ----


def other_cost(p: Parser, how: str) -> list[str]:
    """ "By paying life equal to its mana value": `This` in it is the spell."""
    if re.fullmatch(
        r"(?:paying|pay) life equal to (?:its|that spell's|the spell's) mana value", how
    ):
        return ["Life(ManaValue(This))"]
    if m := re.fullmatch(rf"paying ({MANA})", how):
        if "X" in m[1]:
            raise Refused(how)
        return [f'Mana("{m[1]}")']
    if how == "discarding a card":
        return ["Discard(what: [])"]
    raise Refused(f"by {how!r}")


@line_rule(
    r"You may play lands and cast spells from the top of your library\. If you cast a spell this way, "
    r"(pay life equal to its mana value) rather than pay(?:ing)? its mana cost\."
)
def from_the_top_for(p: Parser, m: re.Match[str]) -> list[str]:
    paid = listing(other_cost(p, m[1]))
    return [f"MayPlayFrom(from: Library, what: [], paying: Some({paid}))"]


@rule(
    r"(you may cast (?:it|that card|the exiled card|the copy)) by "
    r"(.+?) rather than paying its mana cost"
)
def cast_for(t: Text, m: re.Match[str]) -> list[str]:
    paid = other_cost(t.cards, m[2])
    found = t.clause(f"{m[1]} without paying its mana cost")
    if len(found) != 1 or not (free := re.fullmatch(r"CastFree\((what: .+)\)", found[0])):
        raise Refused(m[0])
    if re.search(r", [a-z_]+: ", free[1]):
        raise Refused(m[0])
    return [f"CastFor({free[1]}, cost: {listing(paid)})"]


@line_rule(r"Players may spend mana as though it were mana of any color\.")
def anybody_any_color(p: Parser, m: re.Match[str]) -> list[str]:
    return ["PlayersHave(who: Players, have: [AnyMana(colors_only: true)])"]


@more("player", r"~'s controller")
def its_controller(t: Text, m: re.Match[str]) -> str:
    return "Controller(This)"


# ---- With a number that the text gives ----


@rule(r"destroy all other creatures")
def but_those_made(t: Text, m: re.Match[str]) -> list[str]:
    """Other than the tokens that were just made."""
    if t.made != 'Slot("made")':
        raise Refused(m[0])
    return ['Destroy(All([Type(Creature), Not(Among(Slot("made")))]))']


# ---- What protection can be from ----


@more("quality", r"spells that are one or more colors")
def colored_spells(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Spell, Not(Colorless)"]


@more("quality", r"(instant|sorcery) spells")
def spells_of_type(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Spell, Type({m[1].title()})"]


@more("quality", r"([a-z]+s) your opponents control")
def theirs(p: Parser, m: re.Match[str]) -> list[str]:
    return [", ".join(Text(p).filters(m[0]))]


@more("quality", r"each color among (.+ you control)")
def colors_among(p: Parser, m: re.Match[str]) -> list[str]:
    """From whatever has one of those colors. Of a permanent that has this from something else, "you"
    would be another player."""
    if "nchanted creature" in p.about or "quipped creature" in p.about:
        raise Refused(m[0])
    return [f"SharesColor(All({listing(Text(p).filters(m[1]))}))"]


@rule(r"(.+?) gains? protection from the (color|card type) of your choice (until end of turn)")
def of_your_choice(t: Text, m: re.Match[str]) -> list[str]:
    kind = "Color" if m[2] == "color" else "CardType"
    slot = t.new_slot()
    has = f'[Named(word: Protection, what: [Chosen("{slot}")])]'
    first = f'ChooseWord(from: Any({kind}), slot: "{slot}")'
    if m[1].lower() == "you":
        return [first, f"Rules(rules: [PlayersHave(have: {has})])"]
    if kind == "Color":
        raise Refused(m[0])  # `choices` knows that.
    return [first, f"Lasting(what: {t.thing(m[1])}, does: [Gain({has})])"]
