"""What the abilities of planeswalkers do that is written much the same on other cards: everything
that a player controls, life totals, turns, players who lose, permanents that phase out."""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import (
    COUNTERS,
    NUM,
    PLAYER,
    Refused,
    Text,
    all_of,
    count,
    listing,
    more,
    number,
    one_of,
    own_cost,
    rule,
    words,
)

# ---- What things are ----


@more("filters", r"(.+?) that(?:'s|'re| is| are) one or more colors( .+)?")
def colored(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1] + (m[2] or ""), zone), "Not(Colorless)"]


@more("filters", r"(.+?) except for (.+)")
def except_for(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """ "Lands and tokens", "tokens you control"."""
    spared = re.split(r",? and ", m[2])
    if len(spared) > 1 and " " in "".join(spared):
        raise Refused(f"what goes with what: {m[2]!r}")
    return [*t.filters(m[1], zone), f"Not({one_of([all_of(t.filters(s, zone)) for s in spared])})"]


@more("filters", r"([a-z ]+), ((?:un)?tapped [a-z]+), or ((?:un)?tapped [a-z]+)")
def each_its_own(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """ "Enchantment, tapped artifact, or tapped creature": it is said which of them are tapped."""
    return [one_of([all_of(t.filters(p, zone)) for p in m.groups()])]


@more("filters", r"(.+?) without ([a-z ]+(?:, [a-z ]+)*,? or [a-z ]+)")
def without_any(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """Without any of these."""
    has = [f"Has({k[8:-1]})" for w in words(m[2]) for k in t.cards.keyword(w)]
    return [*t.filters(m[1], zone), f"Not({one_of(has)})"]


@more("thing", r"(?:all|each) (.+?) target (player|opponent) controls")
def all_of_theirs(t: Text, m: re.Match[str]) -> str:
    those = t.filters(m[1])
    who = t.target(f"target {m[2]}")
    t.group = None
    return f"All({listing([*those, f'ControlledBy({who})'])})"


@more("thing", r"~ and (?:all|each) (.+)")
def this_and_all(t: Text, m: re.Match[str]) -> str:
    return f"Each([This, All({listing(t.filters(m[1]))})])"


@more("thing", r"(?:all|each) enchanted (.+)")
def all_enchanted(t: Text, m: re.Match[str]) -> str:
    return f'Those(Host(All([Subtype("Aura")])), {listing(t.filters(m[1]))})'


@more(
    "thing",
    r"(target (?:player|opponent) or planeswalker) and each (.+?) that player or that planeswalker's "
    r"controller controls",
)
def with_their_creatures(t: Text, m: re.Match[str]) -> str:
    those = t.filters(m[2])
    who = t.target(m[1])
    theirs = f"ControlledBy(Each([{who}, Controller({who})]))"
    return f"Each([{who}, All({listing([*those, theirs])})])"


@more("target", r"target opponent, (.+? an opponent controls), or (.+? an opponent controls)")
def opponent_or_theirs(t: Text, m: re.Match[str]) -> str:
    kinds = ["Opponent", *(all_of(t.filters(p)) for p in m.groups())]
    t.targets.append(f"(what: [{one_of(kinds)}])")
    t.players.append(True)
    return f"Target({len(t.targets) - 1})"


@more("thing", r"((?:up to \w+ |\w+ )?target [^,]+?) and (up to \w+ target [^,]+)")
def two_kinds(t: Text, m: re.Match[str]) -> str:
    both = []
    for p in m.groups():
        both.append(t.target(p))
        if t.players[-1]:
            raise Refused(m[0])
    return f"Each({listing(both)})"


# ---- Counters ----


@rule(
    rf"put ({NUM}) ({COUNTERS}) counters? on (each [^.]+?) and ({NUM}) ({COUNTERS}) counters? on (each [^.]+)"
)
def on_each_and_on_each(t: Text, m: re.Match[str]) -> list[str]:
    return [
        f'PutCounters(kind: "{kind}"{count(n)}, on: {t.thing(what)})'
        for n, kind, what in ((m[1], m[2], m[3]), (m[4], m[5], m[6]))
    ]


ON_ONE = r"(it|them|that creature|~|up to one target [^.]+|target [^.]+)"


@rule(rf"put your choice of an? ({COUNTERS}) counter((?:, an? (?:{COUNTERS}) counter)*),? or an? ({COUNTERS}) counter on {ON_ONE}")  # fmt: skip
def counter_of_choice(t: Text, m: re.Match[str]) -> list[str]:
    kinds = [m[1], *re.findall(rf"an? ({COUNTERS}) counter", m[2]), m[3]]
    return choose_counter(t, kinds, t.thing(m[4]))


@rule(
    rf"put (?:an? ({COUNTERS}) counter and )?a counter from among ([a-z ]+(?:, [a-z ]+)*,? (?:and|or) [a-z ]+) on {ON_ONE}"
)
def counter_from_among(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[3])
    first = [f'PutCounters(kind: "{m[1]}", on: {what})'] if m[1] else []
    return first + choose_counter(t, words(m[2]), what)


def choose_counter(t: Text, kinds: list[str], what: str) -> list[str]:
    for k in kinds:
        if not re.fullmatch(r"[+-]1/[+-]1|loyalty", k):
            t.cards.keyword(k)  # Another word would be a counter that means nothing.
    slot = t.new_slot()
    return [
        f'ChooseWord(from: Named({listing(f"{chr(34)}{k}{chr(34)}" for k in kinds)}), slot: "{slot}")',
        *(
            f'If(cond: Chose("{slot}", "{k}"), then: [PutCounters(kind: "{k}", on: {what})])'
            for k in kinds
        ),
    ]


@rule(rf"for each (.+? in your graveyard), put an? ({COUNTERS}) counter on (each [^.]+)")
def one_on_each_for_each(t: Text, m: re.Match[str]) -> list[str]:
    return [f'PutCounters(kind: "{m[2]}", count: {t.each(m[1])}, on: {t.thing(m[3])})']


# ---- Players: life, turns, winning and losing ----


@rule(rf"({PLAYER}) (wins?|loses?) the game")
def wins(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    if m[2].startswith("w"):
        if who in ("Players", "Opponents"):
            raise Refused("several winners")
        return [f"WinGame({who})"]
    return [f"LoseGame({who})"]


@rule(r"each (opponent|player) who (controls|doesn't control) an? (.+?) loses the game")
def without_it_they_lose(t: Text, m: re.Match[str]) -> list[str]:
    who = "Opponent" if m[1] == "opponent" else "Player"
    how = "Ge, N(1)" if m[2] == "controls" else "Eq, N(0)"
    return [f"LoseGame(All([{who}, Controls({listing(t.filters(m[3]))}, {how})]))"]


@rule(rf"(your|(?:{PLAYER})'s) life total becomes (\d+|.+)")
def life_total(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("you" if m[1] == "your" else m[1].removesuffix("'s"))
    return [f"SetLife(who: {who}, to: {number(m[2]) if m[2].isdigit() else t.value(m[2])})"]


@rule(r"(?:you )?control (target (?:player|opponent)) during that player's next turn")
def their_next_turn(t: Text, m: re.Match[str]) -> list[str]:
    return [f"ControlNextTurn(who: {t.target(m[1])})"]


@rule(rf"(?:({PLAYER}) )?takes? (an|two|three) extra turns? after this one(?: for each (.+))?")
def more_turns(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1]) if m[1] else "You"
    if m[3] and m[2] != "an":
        raise Refused(m[0])
    n = f", count: {t.each(m[3])}" if m[3] else count(m[2])
    inside = f"{'' if who == 'You' else f'who: {who}'}{n}".removeprefix(", ")
    return [f"ExtraTurn({inside})"]


@rule(rf"({PLAYER}) skips? (?:your|their) next (untap|draw|upkeep) step")
def skips_step(t: Text, m: re.Match[str]) -> list[str]:
    would = f"Step(step: {m[2].title()}, whose: {t.player(m[1])})"
    return [f"Rules(rules: [Replace(would: {would}, next: Time, does: [Do([])])], until: Forever)"]


@rule(r"((?:any number of|up to \w+|two) target (?:players|opponents)) each (.+)")
def each_target_player(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or t.that_player:
        raise Refused(m[0])
    t.target(m[1])
    return t.clause(f"that player {m[2]}")


@rule(
    r"each player discards (a card|two cards|\w+ cards)\. Each opponent who can't loses (\d+) life"
)
def who_cannot_discard(t: Text, m: re.Match[str]) -> list[str]:
    n = number(m[1].split()[0])
    slot = t.new_slot()
    return [
        f'Note(what: All([Opponent, HasCards(Hand, Lt, {n})]), slot: "{slot}")',
        f"Discard(who: Players{count(m[1].split()[0])})",
        f'LoseLife(who: Slot("{slot}"), amount: N({m[2]}))',
    ]


@rule(
    rf"exile (?:all cards from )?(your|(?:{PLAYER})'s|all|all opponents') (graveyards?|hands?|librar(?:y|ies))"
)
def all_their_cards(t: Text, m: re.Match[str]) -> list[str]:
    zone = {"g": "Graveyard", "h": "Hand", "l": "Library"}[m[2][0]]
    if m[1] in ("all", "all opponents'"):
        whose = [] if m[1] == "all" else ["OwnedBy(Opponents)"]
    else:
        whose = [
            f"OwnedBy({t.player('you' if m[1] == 'your' else m[1].removesuffix(chr(39) + 's'))})"
        ]
    return [f"Move(what: All({listing([f'In({zone})', *whose])}), to: Exile)"]


@rule(r"exile all cards from all opponents' hands and graveyards")
def hands_and_graveyards(t: Text, m: re.Match[str]) -> list[str]:
    return ["Move(what: All([OneOf([In(Hand), In(Graveyard)]), OwnedBy(Opponents)]), to: Exile)"]


# ---- What happens to permanents ----


@rule(
    r"((?:up to \w+ )?(?:other |two other )?target .+? you control) phase out at the beginning of the next end step"
)
def phase_out_later(t: Text, m: re.Match[str]) -> list[str]:
    what, slot = t.target(m[1]), t.new_slot()
    return [
        f'Note(what: {what}, slot: "{slot}")',
        "Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: "
        f'[Phase(out: Slot("{slot}"))])))',
    ]


@rule(r"(each .+? you control) deals damage equal to its power to (.+)")
def each_deals(t: Text, m: re.Match[str]) -> list[str]:
    those = t.thing(m[1])
    if m[2] == "each opponent":
        to = "Opponents"
    elif re.match(r"target ", m[2]):
        to = t.target(m[2])
    else:
        raise Refused(m[0])
    return [f'Damage(source: {those}, to: {to}, amount: Power(Slot("source")))']


@rule(r"(target .+?) gets \+X/\+X or -X/-X until end of turn, where X is (.+)")
def more_or_less(t: Text, m: re.Match[str]) -> list[str]:
    what, n, slot = t.target(m[1]), t.value(m[2]), t.new_slot()
    ways = (("+X/+X", n), ("-X/-X", f"Times(-1, {n})"))
    return [
        f'ChooseWord(from: Named(["+X/+X", "-X/-X"]), slot: "{slot}")',
        *(
            f'If(cond: Chose("{slot}", "{w}"), then: [Lasting(what: {what},'
            f" does: [Boost(power: {v}, toughness: {v})])])"
            for w, v in ways
        ),
    ]


@rule(r"(target .+?) doesn't untap during its controller's next untap step")
def stays_as_it_is(t: Text, m: re.Match[str]) -> list[str]:
    what = t.target(m[1])
    return [
        f"Rules(rules: [Cant(what: UntapInStep([Among({what})]))], until: AfterUntap(Controller({what})))"
    ]


@rule(
    r"(destroy all .+? target opponent controls)\. ~ deals damage to that player equal to their total power"
)
def and_their_power(t: Text, m: re.Match[str]) -> list[str]:
    """What isn't destroyed counts as well. [CR 608.2h]"""
    does = t.clause(m[1])
    those = re.fullmatch(r"Destroy\((.+)\)", does[0])
    if not those or len(does) != 1:
        raise Refused(m[0])
    return [
        f'Remember(slot: "power", value: Power({those[1]}))',
        *does,
        'Damage(to: Target(0), amount: Stored("power"))',
    ]


@rule(r"((?:draw|create|sacrifice|discard|mill) [^.]+)\. When you do, (?:if ([^,.]+), )?(.+)")
def when_you_do(t: Text, m: re.Match[str]) -> list[str]:
    """What is done first is no choice, but if it is impossible nothing triggers. [CR 603.12]"""
    if t.targets:
        raise Refused(m[0])
    then = deepcopy(t)
    then.it, then.targets, then.players = "This", [], []
    if re.search(r"\b(?:it|its|that|those|them|they|this way)\b", m[3]):
        raise Refused(f"what it is about: {m[3]!r}")
    if not m[2]:
        body = then.body(m[3].rstrip(".") + ".")
        does = f"Reflexive(body: {body})"
    else:
        # Asked as it triggers, and again as it resolves. [CR 603.4]
        cond = then.condition(m[2])
        effects = then.effects(m[3].rstrip(".") + ".")
        body = then.finish([f"If(cond: {cond}, then: {listing(effects)})"])
        does = f"If(cond: {cond}, then: [Reflexive(body: {body})])"
    if re.match(r"(?:draw|create|mill) ", m[1]):
        return [*t.effects(m[1] + "."), does]
    paid = own_cost(t, m[1])
    return [f"MayPay(must: true, cost: {listing(paid)}, then: [{does}])"]


@rule(r"each (opponent|player) chooses (?:from among the (.+?) they control )?(an? \w+(?:, an? \w+)*,? and an? \w+)(?: from among the (.+?) they control)?, then sacrifices the rest")  # fmt: skip
def keeps_one_of_each(t: Text, m: re.Match[str]) -> list[str]:
    """One permanent can be chosen for several of its types."""
    if bool(m[2]) == bool(m[4]):
        raise Refused(m[0])
    who = "Opponents" if m[1] == "opponent" else "Players"
    among = t.filters(m[2] or m[4])
    kinds = [t.filters(re.sub("^an? ", "", w))[0] for w in words(m[3])]
    theirs = 'ControlledBy(Slot("p"))'
    chosen = [
        f'Choose(who: Slot("p"), from: {listing([*among, k, theirs])}, slot: "kept {i}")'
        for i, k in enumerate(kinds, 1)
    ]
    kept = listing(['Slot("kept")', *(f'Slot("kept {i}")' for i in range(1, len(kinds) + 1))])
    return [
        f'ForEach(what: {who}, slot: "p", do: {listing([*chosen, f"Note(what: Each({kept}), slot: {chr(34)}kept{chr(34)})"])})',
        f"Sacrifice(who: {who}, what: {listing([*among, 'Not(Among(Slot(' + chr(34) + 'kept' + chr(34) + ')))'])}, count: N(1000))",
    ]


@rule(r"(each opponent|each player|target opponent|target player) sacrifices an? (.+?) with the greatest (power|toughness|mana value) among (.+?) (?:that player controls|they control)(?: of their choice)?")  # fmt: skip
def sacrifices_greatest(t: Text, m: re.Match[str]) -> list[str]:
    who, what, among = t.player(m[1]), t.filters(m[2]), t.filters(m[4])
    stat = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}[m[3]]
    theirs = 'ControlledBy(Slot("p"))'
    most = f"{stat}(Ge, Highest({stat}, All({listing([*among, theirs])})))"
    return [
        f'ForEach(what: {who}, slot: "p", do: [Choose(who: Slot("p"), from: {listing([*what, theirs, most])}, slot: "one"),'
        ' Note(what: Each([Slot("those"), Slot("one")]), slot: "those")])',
        f'Sacrifice(who: {who}, what: [Among(Slot("those"))], count: N(1000))',
    ]


@more("filters", r"(.+?) with lesser (mana value|power|toughness)")
def lesser(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """Than the spell that was just cast."""
    if not t.when.startswith("Casts(") or t.unclear or t.targets:
        raise Refused(m[0])
    stat = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}[m[2]]
    return [*t.filters(m[1], zone), f"{stat}(Lt, {stat}(Triggering))"]
