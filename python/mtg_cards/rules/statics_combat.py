"""Static abilities about attacking and blocking: what can't, what must, what it costs, and how
damage is assigned."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    MANA,
    NUM,
    NUMBERS,
    Parser,
    Refused,
    Said,
    Text,
    all_of,
    kept,
    listing,
    more,
)

from .statics import clause
from .statics_spells import player

BASICS = ("Plains", "Island", "Swamp", "Mountain", "Forest")
WALKERS = "All([Type(Planeswalker), ControlledBy(You)])"
#: Whom creatures attack, as it is said and as it is written.
WHOM = {
    "you": "You",
    "you or planeswalkers you control": f"Each([You, {WALKERS}])",
    "planeswalkers you control": WALKERS,
    "you or a planeswalker you control": f"Each([You, {WALKERS}])",
    "~": "This",
}
YOU = r"(you or planeswalkers you control|planeswalkers you control|you|~)"


def creatures(p: Parser, phrase: str) -> list[str]:
    """ "Creatures with flying", "~", "enchanted creature"."""
    phrase = re.sub(r"^(?:all|each) ", "", phrase)
    if phrase == "~":
        return ["This"]
    if re.fullmatch(r"(?:enchanted|equipped) creature", phrase):
        return ["Among(Host(This))"]
    if re.search(r"\b(?:it|its|their|they)\b", phrase):
        raise Refused(f"creatures {phrase!r}")
    return Text(p).filters(kept(p, phrase, True))


# ---- Who can't block what ----


@clause(r"creatures with power (less|greater) than (.+) can't block (~|it)")
def too_weak_to_block(p: Parser, m: re.Match[str]) -> list[str]:
    if m[3] == "it" and m[2] != "~'s power":
        raise Refused(m[0])
    cmp = "Lt" if m[1] == "less" else "Gt"
    value = Text(p).value(m[2])
    return [f"Cant(what: Block(what: [Type(Creature), Power({cmp}, {value})], whom: [This]))"]


@clause(r"~ can't be blocked by creatures with (greater|lesser|lower|equal or greater) power")
def blocked_by_greater(p: Parser, m: re.Match[str]) -> list[str]:
    cmp = {"greater": "Gt", "lesser": "Lt", "lower": "Lt"}.get(m[1], "Ge")
    power = f"Power({cmp}, Power(This))"
    return [f"Cant(what: Block(what: [Type(Creature), {power}], whom: [This]))"]


@clause(r"(.+?) can block only (creatures? .+)")
def blocks_only(p: Parser, m: re.Match[str]) -> list[str]:
    what = creatures(p, m[1])
    return [f"Cant(what: Block(what: {listing(what)}, whom: [Not({all_of(creatures(p, m[2]))})]))"]


@clause(
    r"((?:.+ )?creatures?(?: .+?)?|~|[A-Z]\w+s) can't block ((?:.+ )?creatures?(?: .+)?|[A-Z]\w+s)"
)
def cant_block_those(p: Parser, m: re.Match[str]) -> list[str]:
    what, whom = creatures(p, m[1]), creatures(p, m[2])
    return [f"Cant(what: Block(what: {listing(what)}, whom: {listing(whom)}))"]


@clause(
    r"((?:.+ )?creatures?(?: .+?)?|[A-Z]\w+s) can't be blocked by ((?:.+ )?creatures?(?: .+)?|[A-Z]\w+s)"
)
def cant_be_blocked_by_those(p: Parser, m: re.Match[str]) -> list[str]:
    if re.search(r" with (?:lesser|greater) power$", m[2]):
        raise Refused("whose power")  # That of each of them, for which there is no filter.
    what, whom = creatures(p, m[2]), creatures(p, m[1])
    return [f"Cant(what: Block(what: {listing(what)}, whom: {listing(whom)}))"]


@clause(
    rf"creatures with (landwalk abilities|nonbasic landwalk|{'|'.join(b.lower() for b in BASICS)}walk|"
    r"(?:plains|island|swamp|mountain|forest)walk) can be blocked as though they didn't have "
    r"(?:\1|those abilities)"
)
def walk_ignored(p: Parser, m: re.Match[str]) -> list[str]:
    """Each kind of landwalk is another ability, and this one is about one of them."""
    if m[1] != "landwalk abilities":
        raise Refused(m[0])
    return ["BlockAsThough(what: [], whom: [], attackers: true, keyword: Landwalk, has: false)"]


# ---- Who has to block or attack ----


@clause(
    r"all ((?:.+ )?creatures(?: .+?)?|[A-Z]\w+s) able to block (~|(?:enchanted|equipped) creature) do so"
)
def lured(p: Parser, m: re.Match[str]) -> list[str]:
    what, whom = creatures(p, m[1]), creatures(p, m[2])
    only = "" if what == ["Type(Creature)"] else f"what: {listing(what)}, "
    return [f"Must(what: Block({only}whom: {listing(whom)}))"]


@clause(r"all creatures able to block ~ or enchanted creature do so")
def both_lured(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Must(what: Block(whom: [Among(Each([This, Host(This)]))]))"]


@clause(r"(.+) (attack|block)s? each combat if able")
def all_must(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Must(what: {m[2].title()}(what: {listing(creatures(p, m[1]))}))"]


@clause(
    r"(each opponent|enchanted player) must attack(?: (you or a planeswalker you control|you))? with at least one"
    r" creature each combat if able"
)
def must_attack_with_one(p: Parser, m: re.Match[str]) -> list[str]:
    whom = f", whom: {WHOM[m[2]]}" if m[2] else ""
    return [f"Must(what: AttackWithOne(who: {player(p, m[1])}{whom}))"]


# ---- Attacking you ----


@clause(rf"((?:.+ )?creatures?(?: .+?)?) can't attack {YOU}")
def cant_attack_you(p: Parser, m: re.Match[str]) -> list[str]:
    what = creatures(p, m[1])
    only = "" if what == ["Type(Creature)"] else f"what: {listing(what)}, "
    return [f"Cant(what: Attack({only}whom: {WHOM[m[2]]}))"]


@clause(
    rf"((?:.+ )?creatures(?: .+?)?) can't attack {YOU} unless their controller pays ({MANA}|\{{X\}}) for each "
    r"(of those creatures|creature they control that's attacking (you|a planeswalker you control))"
    r"(?:, where X is (.+))?"
)
def attack_tax(p: Parser, m: re.Match[str]) -> list[str]:
    if m[5] and WHOM.get(m[2]) != {"you": "You"}.get(m[5], WALKERS):
        raise Refused(m[0])
    if (m[3] == "{X}") != bool(m[6]):
        raise Refused(m[0])
    cost = f"Generic({Text(p, it='This').value(m[6])})" if m[6] else f'Mana("{m[3]}")'
    what = creatures(p, m[1])
    only = "" if what == ["Type(Creature)"] else f"what: {listing(what)}, "
    return [f"AttackCost({only}whom: {WHOM[m[2]]}, cost: [{cost}])"]


@clause(rf"no more than ({NUM}) creatures? can attack(?: {YOU})? each (combat|turn)")
def few_attack(p: Parser, m: re.Match[str]) -> list[str]:
    whom = f", whom: {WHOM[m[2]]}" if m[2] else ""
    turn = ", each_turn: true" if m[3] == "turn" else ""
    return [f"Cant(what: AttackMoreThan(n: {NUMBERS[m[1]]}{whom}{turn}))"]


@clause(rf"no more than ({NUM}) creatures? can block each combat")
def few_block(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Cant(what: BlockMoreThan(n: {NUMBERS[m[1]]}))"]


ALONE = {"attack": "AttackWithout", "block": "BlockWithout"}


@more("says", r"can't (attack|block|attack or block) alone")
def not_alone(t: Text, m: re.Match[str], out: Said, own: bool, number_of: object) -> None:
    """Something else has to attack, or block, as well."""
    for verb in m[1].split(" or "):
        out.rules.append(f"Cant(what: {ALONE[verb]}(what: WHAT))")


@more(
    "says",
    rf"can't (attack|block|attack or block) unless at least ({NUM}) (?:other creatures?|others?) also "
    r"(attacks?|blocks?|attacks? or blocks?)",
)
def only_with_others(t: Text, m: re.Match[str], out: Said, own: bool, number_of: object) -> None:
    for verb in m[1].split(" or "):
        out.rules.append(f"Cant(what: {ALONE[verb]}(what: WHAT, n: {NUMBERS[m[2]]}))")


# ---- How damage is assigned ----


@clause(
    r"you may have (~|(?:enchanted|equipped) creature) assign its combat damage as though it weren't blocked"
)
def assigns_as_unblocked(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"AssignsAsUnblocked({listing(creatures(p, m[1]))})"]


@clause(
    r"(.+?) assigns? combat damage equal to (?:its|their) toughness rather than (?:its|their) power"
)
def by_toughness(p: Parser, m: re.Match[str]) -> list[str]:
    if m[1] == "it":
        raise Refused(m[0])
    return [f"UsesToughness(what: {listing(creatures(p, m[1]))}, to: [AssignDamage])"]


@clause(
    r"((?:.+ )?creatures?(?: .+?)?|[A-Z]\w+s(?: you control)?) can attack as though (?:they|it) didn't have defender"
)
def attack_with_defender(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"AttackAsThough(what: {listing(creatures(p, m[1]))}, lacks: Defender)"]
