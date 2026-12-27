"""More of what abilities wait for, and of what has to be so then: events of rarer kinds."""

from __future__ import annotations

import re

from ..parse import (
    COUNTERS,
    MANY,
    NUM,
    TOGETHER,
    Parser,
    Refused,
    Text,
    all_of,
    line_rule,
    listing,
    more,
    number,
    one_of,
)
from .triggers import FROM_ANYWHERE, Subject, any_of, place, predicate, those_at_once

MINE_TO_ATTACK = "Each([You, All([Type(Planeswalker), ControlledBy(You)])])"


# ---- Kinds of things ----


@more("filters", r"(enchanted|equipped) creatures?(?: (you control))?")
def with_attached(t: Text, m: re.Match[str]) -> list[str]:
    kind = "Aura" if m[1] == "enchanted" else "Equipment"
    mine = ["ControlledBy(You)"] if m[2] else []
    return ["Type(Creature)", f'Among(Host(All([Subtype("{kind}")])))', *mine]


@more("filters", r"creatures? you control with an? (legendary )?(Equipment|Aura) attached to it")
def with_one_attached(t: Text, m: re.Match[str]) -> list[str]:
    kind = [*(["Supertype(Legendary)"] if m[1] else []), f'Subtype("{m[2]}")']
    return ["Type(Creature)", f"Among(Host(All({listing(kind)})))", "ControlledBy(You)"]


def not_as_it_left(parser: object, abilities: list[str]) -> list[str]:
    """What was attached to something that has left isn't found any more."""
    for a in abilities:
        for m in re.finditer(r"Moves\(what: \[(.*?)\], from: Battlefield", a):
            if "Host(All(" in m[1]:
                raise Refused("what was attached to it")
    return abilities


TOGETHER.append(not_as_it_left)


@more("filters", r"(\d+)/(\d+) (creatures?(?: you control| an opponent controls)?)")
def of_this_size(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[3]), f"Power(Eq, N({m[1]}))", f"Toughness(Eq, N({m[2]}))"]


@more("filters", r"(creatures?(?: you control| an opponent controls)?) with base power (\d+)")
def of_base_power(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), f"BasePower(Eq, N({m[2]}))"]


@more("filters", r"([A-Z]\w+(?:, [A-Z]\w+)+,? and/or [A-Z]\w+)( you control)?")
def of_several_types(t: Text, m: re.Match[str]) -> list[str]:
    names = re.sub(r"\bMice\b", "Mouse", m[1])
    kinds = [all_of(t.filters(s)) for s in re.split(r",? and/or |, ", names)]
    return [one_of(kinds), *(["ControlledBy(You)"] if m[2] else [])]


@more("filters", r"outlaws?( you control)?")
def outlaws(t: Text, m: re.Match[str]) -> list[str]:
    return ["Outlaw", *(["ControlledBy(You)"] if m[1] else [])]


@more("filters", r"renowned (creatures?(?: you control)?)")
def renowned(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "Designated(Renowned)"]


@more("filters", r"permanents?( you control)? of the chosen type")
def of_chosen_type(t: Text, m: re.Match[str]) -> list[str]:
    return [f'Chosen("{t.chosen("type")}")', *(["ControlledBy(You)"] if m[1] else [])]


@more("filters", r"nontoken (artifact creatures?) or (Vehicles?) you control")
def machines(t: Text, m: re.Match[str]) -> list[str]:
    kinds = [all_of(t.filters(m[1])), 'Subtype("Vehicle")']
    return ["Not(Token)", one_of(kinds), "ControlledBy(You)"]


# ---- Two events with one effect ----


@line_rule(r"((?:When|Whenever) [^.\"]+?) and ((?:when|whenever) [^.\"]+?), (.+)")
def two_events(p: Parser, m: re.Match[str]) -> list[str]:
    """ "When you cast this spell and whenever ~ attacks": they work in different zones."""
    second = re.sub(
        r"^whenever you sacrifice it$|^when you sacrifice it$", "when you sacrifice ~", m[2]
    )
    if re.search(r" (?:it|that \w+)\b", second):
        raise Refused(m[0])
    made = [Text(p).trigger(f"{w[0].upper()}{w[1:]}, {m[3]}") for w in (m[1], second)]
    bodies = {x.partition("body: ")[2].partition(", zone: ")[0] for x in made}
    if len({re.sub(r"\)+$", "", b) for b in bodies}) > 1 or "Triggering" in str(bodies):
        raise Refused(m[0])
    return made


# ---- What a player does ----


@more("event", r"(an opponent|a player) who controls (an? [^,]+?) ((?:draws|gains|casts) .+)")
def one_who_controls(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"{m[1]} {m[3]}")
    if t.that_player != "TriggeringPlayer":
        raise Refused(m[0])
    what = t.filters(m[2].partition(" ")[2])
    t.provided.append(f"Is(TriggeringPlayer, [Controls({listing(what)}, Ge, N(1))])")
    return when


@more(
    "event",
    r"(a player|an opponent) ((?:draws|casts) their (?:first|second|third) .+) during their turn",
)
def nth_in_own_turn(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"{m[1]} {m[2]} each turn")
    t.provided.append("TurnOf(TriggeringPlayer)")
    return when


@more("event", r"you cast a spell during your turn other than your first spell that turn")
def not_the_first(t: Text, m: re.Match[str]) -> str:
    t.provided += ["TurnOf(You)", "Compare(HowOften(when: Casts(who: You)), Ge, N(2))"]
    t.it = "Triggering"
    return "Casts(who: You)"


@more("event", r"you play a card from exile|you play a land from exile or cast a spell from exile")
def played_from_exile(t: Text, m: re.Match[str]) -> str:
    # A land is asked where it was before it entered.
    moved = "Moves(what: [Among(Triggering)], from: Exile, to: Battlefield)"
    t.provided.append(
        f"AnyOf([Is(Triggering, [In(Stack), CastFrom(Exile)]), Happened(when: {moved})])"
    )
    t.it = "Triggering"
    return "AnyOf([PlaysLand(who: You), Casts(who: You)])"


@more("event", r"an opponent attacks with creatures")
def they_attack(t: Text, m: re.Match[str]) -> str:
    t.that_player, t.group, t.it = "TriggeringPlayer", "Triggering", None
    return "AttacksWith(who: Opponents)"


@more(
    "condition",
    r"two or more of those creatures are attacking you and/or planeswalkers you control",
)
def two_attack_you(t: Text, m: re.Match[str]) -> str:
    if t.when != "AttacksWith(who: Opponents)":
        raise Refused(m[0])
    return f"Compare(Count(All([Type(Creature), AttackingWhom({MINE_TO_ATTACK})])), Ge, N(2))"


@more("event", r"an opponent attacks you and/or one or more planeswalkers you control")
def they_attack_yours(t: Text, m: re.Match[str]) -> str:
    # Once, whatever of yours they attack.
    t.that_player, t.it = "TriggeringPlayer", None
    return f"AttacksWith(who: Opponents, what: [AttackingWhom({MINE_TO_ATTACK})])"


@more("event", r"an opponent attacks another one of your opponents")
def they_attack_another(t: Text, m: re.Match[str]) -> str:
    t.that_player = t.it = None
    return "AttacksWith(who: Opponents, whom: [Opponent])"


@line_rule(
    r"Whenever (a player|an opponent) attacks ((?:one|one or more|another one) of your opponents), "
    r"([^\"]*\b(?:that|the) attacking player\b[^\"]*)"
)
def for_whoever_attacks(p: Parser, m: re.Match[str]) -> list[str]:
    """Here "that player" would be either of them, "that attacking player" isn't."""
    if re.search(r"\bthat (?:player|opponent)\b", m[3].replace("if that opponent has", "")):
        raise Refused(m[0])
    rest = re.sub(r"\b(?:that|the) attacking player\b", "that player", m[3])
    return [Text(p).trigger(f"Whenever {m[1]} as an attacker attacks {m[2]}, {rest}")]


@more("event", r"(a player|an opponent) as an attacker attacks (.+)")
def whoever_attacks(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"{m[1]} attacks {m[2]}")
    if not when.startswith("AttacksWith("):
        raise Refused(m[0])
    t.that_player = "TriggeringPlayer"
    return when


@more("event", r"a player attacks one or more of your opponents")
def opponents_attacked(t: Text, m: re.Match[str]) -> str:
    t.that_player = t.it = None
    return "AttacksWith(who: Players, what: [AttackingWhom(Opponents)])"


@more("player", r"that player")
def controller_of_that(t: Text, m: re.Match[str]) -> str:
    """ "Whenever a land an opponent controls enters, if that player controls more lands"."""
    arrives = re.fullmatch(r"(?:Moves\(.*, to: Battlefield|Tapped\(.*)\)", t.when)
    if not arrives or "ControlledBy(Opponents)" not in t.when or t.it != "Triggering":
        raise Refused(m[0])
    if t.that_player or any(t.players):
        raise Refused(m[0])
    return "Controller(Triggering)"


@more("event", r"you create or sacrifice a token")
def token_comes_or_goes(t: Text, m: re.Match[str]) -> str:
    t.it = None
    return (
        "AnyOf([Moves(what: [Token, OwnedBy(You)], to: Battlefield), "
        "Sacrifices(who: You, what: [Token])])"
    )


@more("event", r"you or another (permanent|creature) you control becomes the target of (.+)")
def you_or_another(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"you or a {m[1]} you control becomes the target of {m[2]}")
    mine = "ControlledBy(You)])"
    if t.it is not None or when.count(mine) != 1:
        raise Refused(m[0])
    return when.replace(mine, "ControlledBy(You), Other])")


@more("event", r"you create an? (Blood|Treasure|Clue|Food|Map|Junk|Powerstone) token")
def creates_known(t: Text, m: re.Match[str]) -> str:
    t.it = "Triggering"
    return f'Moves(what: [Subtype("{m[1]}"), Token, OwnedBy(You)], to: Battlefield)'


@more("event", r"you untap one or more permanents during your untap step")
def untapped_in_step(t: Text, m: re.Match[str]) -> str:
    t.provided.append("AllOf([TurnOf(You), During(Untap)])")
    t.together = True
    those_at_once(t, True)
    return "Untapped(what: [ControlledBy(You)])"


# ---- What happens to things ----


@more("event", r"one or more (.*?)cards are milled")
def cards_milled(t: Text, m: re.Match[str]) -> str:
    what = t.noun(m[1].strip(), card=True) if m[1] else []
    t.together = True
    those_at_once(t, True)
    return f"Mills(who: Players{f', what: {listing(what)}' if what else ''})"


@more("value", r"the number of nonland cards milled this way")
def so_many_milled(t: Text, m: re.Match[str]) -> str:
    if t.when != "Mills(who: Players, what: [Not(Type(Land))])":
        raise Refused(m[0])
    return "Count(Triggering)"


@more(
    "event",
    r"one or more (.*?cards) are put into exile from ((?:your |the )?\w+) and/or ((?:your |the )?\w+)",
)
def exiled_from_either(t: Text, m: re.Match[str]) -> str:
    kind = m[1].removesuffix("cards").strip()
    what = [*(t.noun(kind, card=True) if kind else []), "Not(Token)"]
    moves = []
    for p in (m[2], m[3]):
        zone, whose = place(t, "a graveyard" if p == "graveyards" else p)
        moves.append(f"Moves(what: {listing([*what, *whose])}, from: {zone}, to: Exile)")
    t.together = t.moved = True
    those_at_once(t, True)
    return any_of(moves)


@predicate(r"enters from anywhere other than your hand")
def not_from_hand(t: Text, s: Subject, m: re.Match[str]) -> str:
    zones = [z for z in FROM_ANYWHERE if z not in ("Hand", "Battlefield")]
    w = listing(s.what)
    return any_of([f"Moves(what: {w}, from: {z}, to: Battlefield)" for z in zones])


@predicate(r"is put into the command zone")
def into_command(t: Text, s: Subject, m: re.Match[str]) -> str:
    t.moved = True
    return f"Moves(what: {listing(s.what)}, from: Battlefield, to: Command)"


@more("event", r"a player or permanent becomes the target of an ability you control")
def anything_targeted(t: Text, m: re.Match[str]) -> str:
    t.it = None
    return "Targeted(what: [OneOf([Player, In(Battlefield)])], by: [Not(Spell), ControlledBy(You)])"


@more(
    "event",
    r"an opponent casts an? (.*?spell) with the same name as a card in their graveyard",
)
def same_as_buried(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"an opponent casts a {m[1]}")
    theirs = "All([In(Graveyard), OwnedBy(TriggeringPlayer)])"
    t.provided.append(f"Is(Triggering, [NameOf({theirs})])")
    return when


@line_rule(
    rf"Whenever (?:an? (?:({COUNTERS}) )?counter is put on|you put an? (?:({COUNTERS}) )?counter on) "
    r"([^.,]+), ([^\"\n]+ This ability triggers only once each turn\.)"
)
def one_of_the_counters(p: Parser, m: re.Match[str]) -> list[str]:
    """As it triggers once at most, it doesn't matter that there would be a trigger for each."""
    kind = m[1] or m[2]
    kind = f"{kind} " if kind else ""
    how = (
        "you put one or more {}counters on"
        if "you put" in m[0]
        else "one or more {}counters are put on"
    )
    if re.search(r"\b(?:that many|that much|it|that)\b", m[4].replace("This ability", "")):
        raise Refused(m[0])
    return [Text(p).trigger(f"Whenever {how.format(kind)} {m[3]}, {m[4]}")]


# ---- What has to be so ----


@more(
    "condition",
    r"it doesn't have the same name as another creature you control or a creature card in your graveyard",
)
def new_name(t: Text, m: re.Match[str]) -> str:
    if t.it != "Triggering" or t.moved:
        raise Refused(m[0])
    others = "All([Type(Creature), ControlledBy(You), Not(Among(Triggering))])"
    buried = "All([Type(Creature), In(Graveyard), OwnedBy(You)])"
    return f"Not(Is(Triggering, [NameOf(Each([{others}, {buried}]))]))"


@more("condition", rf"you control at least ({NUM}) other (.+)")
def others_than_that(t: Text, m: re.Match[str]) -> str:
    if t.it != "Triggering":
        raise Refused(m[0])
    what = [*t.filters(m[2]), "ControlledBy(You)", "Not(Among(Triggering))"]
    return f"Compare(Count(All({listing(what)})), Ge, {number(m[1])})"


@more("condition", r"it's attacking the player with the most life or tied for most life")
def attacks_the_richest(t: Text, m: re.Match[str]) -> str:
    most = "All([Player, Life(Ge, Highest(Life, Players))])"
    return f"Is({t.the('it')}, [AttackingWhom({most})])"


@more("condition", r"you have the most life or are tied for most life")
def you_are_richest(t: Text, m: re.Match[str]) -> str:
    return "Is(You, [Life(Ge, Highest(Life, Players))])"


@more("condition", r"that opponent has more life than another of your opponents")
def richer_than_one(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("AttacksWith(") or "whom: [Opponent]" not in t.when:
        raise Refused(m[0])
    that = "TriggeringOther"
    return f"Exists([Opponent, Not(Among({that})), Life(Lt, Life({that}))])"


@more("condition", r"you're the defending player")
def you_defend(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Attacks("):
        raise Refused(m[0])
    return "Is(TriggeringPlayer, [Among(You)])"


@more("condition", rf"it (has|had) no (?:({COUNTERS}) )?counters on it")
def without_counters(t: Text, m: re.Match[str]) -> str:
    if (m[1] == "had") != t.moved:
        raise Refused(m[0])
    one = t.the("it")
    return f"Not(Is({one}, [HasCounter({chr(34) + m[2] + chr(34) if m[2] else 'None'})]))"


@more("condition", r"it didn't have (decayed)")
def without_word(t: Text, m: re.Match[str]) -> str:
    if not t.moved:
        raise Refused(m[0])
    return f"Not(Is({t.the('it')}, [Has({m[1].title()})]))"


@more("condition", r"it has (madness|mutate)")
def that_has_word(t: Text, m: re.Match[str]) -> str:
    one = re.fullmatch(r"(?:Casts|Discards)\(.*\)", t.when) and t.it is None and not t.together
    if t.it != "Triggering" and not one:
        raise Refused(m[0])
    return f"Is(Triggering, [Has({m[1].title()})])"


@more("condition", r"(?:it|that creature) (was|wasn't) cast")
def entered_as_a_spell(t: Text, m: re.Match[str]) -> str:
    # What isn't a token was cast if it came from the stack. [CR 608.3, 608.3f]
    if t.it != "Triggering" or not re.fullmatch(r"Moves\(what: .*, to: Battlefield\)", t.when):
        raise Refused(m[0])
    moved = "Moves(what: [Among(Triggering), Not(Token)], from: Stack, to: Battlefield)"
    found = f"Happened(when: {moved})"
    return found if m[1] == "was" else f"Not({found})"


@more("condition", r"(?:~|they) (was|were|wasn't|weren't) an? (.+)")
def as_it_was(t: Text, m: re.Match[str]) -> str:
    """Of a permanent that has left, as it last was there. [CR 608.2h]"""
    if not t.moved or not t.when.startswith("Moves(what: [This], from: Battlefield"):
        raise Refused(m[0])
    found = f"Is(This, {listing(t.filters(m[2]))})"
    return found if m[1] in ("was", "were") else f"Not({found})"


@more("condition", r"an? (.+?) died under (your|an opponent's) control this turn")
def died_there(t: Text, m: re.Match[str]) -> str:
    what = [*t.filters(m[1]), f"ControlledBy({'You' if m[2] == 'your' else 'Opponents'})"]
    return f"Happened(when: Moves(what: {listing(what)}, from: Battlefield, to: Graveyard))"


@more("condition", rf"~ and at least ({NUM}) other creatures attacked this combat")
def attacked_together(t: Text, m: re.Match[str]) -> str:
    this = "Happened(when: Attacks(what: [This]), during: Combat)"
    rest = "HowOften(when: Attacks(what: [Type(Creature), Other]), during: Combat)"
    return f"AllOf([{this}, Compare({rest}, Ge, {number(m[1])})])"


@more("condition", r"(equipped|enchanted) creature's toughness is greater than its power")
def host_tougher(t: Text, m: re.Match[str]) -> str:
    return "Is(Host(This), [TougherThanStrong])"


@more("condition", r"you've drawn more than one card this turn")
def drew_several(t: Text, m: re.Match[str]) -> str:
    return "Compare(HowOften(when: Draws(who: You)), Ge, N(2))"


@more(
    "condition",
    rf"the number of attacking creatures is greater than the number of ({COUNTERS}) counters on ~",
)
def more_attack(t: Text, m: re.Match[str]) -> str:
    return f'Compare(Count(All([Type(Creature), Attacking])), Gt, Counters("{m[1]}", This))'


@more("condition", rf"there are ({MANY}) (.*?)cards total in all graveyards")
def buried_everywhere(t: Text, m: re.Match[str]) -> str:
    cmp, n = t.how_many(m[1])
    what = [*(t.noun(m[2].strip(), card=True) if m[2] else []), "In(Graveyard)"]
    return f"Compare(Count(All({listing(what)})), {cmp}, {n})"


@more(
    "condition",
    rf"the number of other (\w+)s you control plus the number of \1 cards in your graveyard is "
    rf"({NUM}) or greater",
)
def there_and_buried(t: Text, m: re.Match[str]) -> str:
    kind = t.subtype(m[1])
    each = [f"Count(All([{kind}, {w}]))" for w in
            ("ControlledBy(You), Other", "In(Graveyard), OwnedBy(You)")]  # fmt: skip
    return f"Compare(Sum({listing(each)}), Ge, {number(m[2])})"


@line_rule(
    r"(Each (?:Vehicle|land)(?: you control)? gets \+\d+/\+\d+) as long as it's a creature\."
)
def while_a_creature(p: Parser, m: re.Match[str]) -> list[str]:
    [found] = p.static(f"{m[1]}.")
    if found.count("what: [") != 1 or "only_if" in found:
        raise Refused(m[0])
    return [found.replace("what: [", "what: [Type(Creature), ", 1)]
