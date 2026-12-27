"""What is waited for until the end of the turn, whose creatures are meant, and who attacks alone or
didn't attack. [CR 603.7, 506.5]"""

from __future__ import annotations

import re
from collections.abc import Callable

from ..parse import (
    Parser,
    Refused,
    Said,
    Text,
    all_of,
    describes,
    listing,
    more,
    one_of,
    rule,
)
from .combat import aim, deal, dealer
from .combat_moves import SPAN, subject

# ---- "When that creature dies this turn" ----

#: The object that a delayed ability waits for something to happen to, whichever it was.
WATCHED = "watched-for"
HAPPENS = r"(?:dies|deals|is|attacks|blocks|becomes|leaves)\b"


@more("filters", rf"{WATCHED} creature")
def the_watched(t: Text, m: re.Match[str]) -> list[str]:
    return ['Among(Slot("watched"))']


@rule(
    r"(when|whenever) ((?:that|the (?:chosen|targeted)) creature|it|(?:up to one )?(?:other )?target [^.,\"]+?) "
    rf"({HAPPENS}[^.,\"]*?) this turn, (.+)"
)
def when_it_does(t: Text, m: re.Match[str]) -> list[str]:
    """What to wait for is that one creature, even after it has left. [CR 603.7c]"""
    if "watched" in t.notes or " under your control" in m[3]:
        raise Refused(m[0])
    for s in re.split(r"(?<=\.) ", m[4])[1:]:
        # Does this still belong to it? Only if it refers to the event.
        if not re.search(r"\b(?:it|its|that|them|they|those)\b", s, re.I):
            raise Refused(f"when to do this: {s!r}")
    p = "that creature" if m[2].startswith(("the ", "that ")) else m[2]
    what = aim(t, p) if "target " in p else t.thing(p)
    if what in ("This", "Triggering") or t.targets and "max: " in t.targets[-1]:
        raise Refused(f"which one: {p!r}")
    ability = Text(t.cards).trigger(f"Whenever a {WATCHED} creature {m[3]}, {m[4].rstrip('.')}.")
    if "per_turn" in ability or "do_once" in ability:
        raise Refused(m[0])
    t.notes["watched"] = "yes"
    return [
        f'Note(what: {what}, slot: "watched")',
        f"Delayed(this_turn: true, ability: {ability.removeprefix('Triggered')})",
    ]


# ---- Whose, and what they are like ----


@more(
    "thing",
    r"(?:each|all) ([^.\"]* (?:target (?:player|opponent) controls|than target [^.\"]+'s [a-z ]+))",
)
def all_of_theirs(t: Text, m: re.Match[str]) -> str:
    """The player is the target, or the creature that they are compared with, but not these."""
    return f"All({listing(t.filters(m[1]))})"


@more("filters", r"(?:(.+) )?(non-)?(monocolored|outlaw)(?: (.+))?")
def plain_words(t: Text, m: re.Match[str]) -> list[str]:
    left = " ".join(x for x in (m[1], m[4]) if x)
    if not left and m[3] == "monocolored":
        raise Refused(m[0])
    kind = ["Outlaw"] if m[3] == "outlaw" else ["Not(Colorless)", "Not(Multicolored)"]
    if m[2]:
        if len(kind) > 1:
            raise Refused(m[0])
        kind = [f"Not({kind[0]})"]
    return [*(t.filters(left) if left else []), *kind]


ON_IT = {"enchanted": "Aura", "equipped": "Equipment"}


def has_on_it(words_: str) -> str:
    """What an Aura or an Equipment is attached to. [CR 303.4b, 301.5a]"""
    found = [f'Among(Host(All([Subtype("{ON_IT[w]}")])))' for w in words_.split(" or ")]
    return one_of(found)


ATTACHED = r"enchanted or equipped|enchanted|equipped"


@more("filters", rf"(.+?) that(?:'s| is|'re| are) ({ATTACHED})")
def that_has_one(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), has_on_it(m[2])]


@more("filters", rf"(.+?) that (?:isn't|aren't) ({ATTACHED})")
def that_has_none(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), f"Not({has_on_it(m[2])})"]


@more("filters", rf"((?:[a-z]+ )*)({ATTACHED}) ((?:creature|permanent|land|artifact)(s)?\b.*)")
def with_one(t: Text, m: re.Match[str]) -> list[str]:
    # What this is attached to itself is called "enchanted creature", too.
    if not m[4] and re.search(r"^(?:Enchant|Equip)\b", t.cards.about, re.M):
        raise Refused(m[0])
    if both := re.fullmatch(
        r"(\w+) (?:or|and) ([\w ]+?)( you control| an opponent controls)?", m[3]
    ):
        # "Enchanted creatures or enchantment creatures you control".
        one, other = t.filters(both[1]), t.filters(both[2])
        whose = t.filters(f"permanent{both[3]}") if both[3] else []
        return [
            *(t.filters(m[1] + "permanent") if m[1] else []),
            one_of([all_of([*one, has_on_it(m[2])]), all_of(other)]),
            *whose,
        ]
    if re.search(r"\b(?:and|or)\b", m[3]):
        raise Refused(m[0])
    return [*t.filters(m[1] + m[3]), has_on_it(m[2])]


@more("filters", r"(.+?) attached to (an? (?!creature\b|permanent\b)[a-z]+)")
def on_a(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), f"AttachedTo({listing(t.filters(m[2].partition(' ')[2]))})"]


@more("filters", r"((?!non)[a-z]+) or (non[a-z]+ [a-z]+)")
def either_of(t: Text, m: re.Match[str]) -> list[str]:
    """ "Land or nonblack creature": what is said of the last is about that one alone."""
    return [one_of([all_of(t.filters(m[1])), all_of(t.filters(m[2]))])]


@more("filters", r"(.+?) that dealt (combat )?damage to you this turn")
def hurt_you(t: Text, m: re.Match[str]) -> list[str]:
    combat = ", combat_only: true" if m[2] else ""
    return [
        *t.filters(m[1]),
        f"Happened(when: Damage(source: [], to: [Among(You)]{combat}))",
    ]


@more("filters", r"(.+?) with (power|toughness|mana value) (greater|less) than (target .+)'s \2")
def beyond(t: Text, m: re.Match[str]) -> list[str]:
    what = aim(t, m[4])
    if t.players[-1]:
        raise Refused(m[0])
    stat = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}[m[2]]
    return [*t.filters(m[1]), f"{stat}({'Gt' if m[3] == 'greater' else 'Lt'}, {stat}({what}))"]


@rule(r"(destroy|exile|tap|untap) (target [^.,\"]+(?:, target [^.,\"]+)+,? and target [^.,\"]+)")
def one_of_each(t: Text, m: re.Match[str]) -> list[str]:
    """ "Destroy target artifact, target creature, and target land": all of them at once."""
    refs = [aim(t, p) for p in re.split(r",? and (?=target )|, (?=target )", m[2])]
    if any(t.players):
        raise Refused(m[0])
    what = f"Each({listing(refs)})"
    if m[1] == "exile":
        return [f"Move(what: {what}, to: Exile)"]
    return [f"{m[1].title()}({what})"]


@rule(
    r"([^.\"]*\btarget\b[^.\"]+?) deals? damage equal to (its|their) power to each other creature( and each (?:player|opponent))?"
)
def all_but_it(t: Text, m: re.Match[str]) -> list[str]:
    """Other than what deals the damage."""
    source = dealer(t, m[1])
    if m[2] != "its" or t.players[-1] or "max" in t.targets[-1]:
        raise Refused(m[0])
    return others_too(source, m[3])


@rule(r"it deals damage equal to its power to each other creature( and each (?:player|opponent))?")
def all_but_that(t: Text, m: re.Match[str]) -> list[str]:
    source = t.thing("it")
    if source == "This" and t.it != "This":
        raise Refused(m[0])
    return others_too(source, m[1])


def others_too(source: str, players: str | None) -> list[str]:
    to = f"All([Type(Creature), Not(Among({source}))])"
    if players:
        to = f"Each([{to}, {'Players' if players.endswith('player') else 'Opponents'}])"
    return [f"Damage(source: {source}, to: {to}, amount: Power({source}))"]


@rule(r"(put [^.\"]+ on ~),? and it (deals? [^.\"]+)")
def then_deals(t: Text, m: re.Match[str]) -> list[str]:
    """ "It" is what the sentence has just named."""
    first = t.clause(m[1])
    if not re.fullmatch(r"PutCounters\(.*on: This\)", first[-1]):
        raise Refused(m[0])
    return [*first, *deal(t, "This", re.sub(r"^deals? ", "", m[2]))]


# ---- What is so in combat ----


@more("condition", r"(~|it)(?: is|'s) attacking alone")
def by_itself(t: Text, m: re.Match[str]) -> str:
    """[CR 506.5]"""
    it = "This" if m[1] == "~" else t.thing("it")
    return f"AllOf([Is({it}, [Attacking]), Not(Exists([Attacking, Not(Among({it}))]))])"


@more("condition", r"no creatures attacked this turn")
def quiet(t: Text, m: re.Match[str]) -> str:
    return "Compare(AttackedWith(Players), Eq, N(0))"


@more("condition", r"(~|it|that creature) (attacked|didn't attack|did not attack) this turn")
def did_attack(t: Text, m: re.Match[str]) -> str:
    it = "This" if m[1] == "~" else t.thing(m[1])
    found = f"Is({it}, [Attacked])"
    return found if m[2] == "attacked" else f"Not({found})"


@more("says", r"assigns? no combat damage")
def harmless(
    t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]
) -> None:
    """What it doesn't assign isn't dealt, and nothing is prevented. [CR 510.1c]"""
    out.rules.append("Replace(would: Damage(by: WHAT, combat: true), does: [Do([])])")


@rule(
    r"((?:~|it|that creature|enchanted creature|equipped creature)) assigns no combat damage (this turn|this combat)"
)
def harmless_now(t: Text, m: re.Match[str]) -> list[str]:
    what = subject(t, m[1]) if m[1] != "~" else "[This]"
    found = f"Replace(would: Damage(by: {what}, combat: true), does: [Do([])])"
    return [f"Rules(rules: [{found}]{SPAN[m[2]]})"]


@rule(r"assigns no combat damage (this turn|this combat)")
def and_harmless(t: Text, m: re.Match[str]) -> list[str]:
    if not t.same:
        raise Refused("who")
    found = f"Replace(would: Damage(by: {describes(t.same)}, combat: true), does: [Do([])])"
    return [f"Rules(rules: [{found}]{SPAN[m[1]]})"]


@more("static", r"(~|[Ee]nchanted creature|[Ee]quipped creature) (gets? [+-]\d+/[+-]\d+(?: and has [a-z, ]+)?),? and assigns combat damage "
                r"equal to its toughness rather than its power\.")  # fmt: skip
def bigger_and_tougher(p: Parser, m: re.Match[str]) -> list[str]:
    what = "[This]" if m[1] == "~" else "[Among(Host(This))]"
    first = p.static(f"{m[1]} {m[2]}.")
    if not first:
        raise Refused(m[0])
    return [*first, f"UsesToughness(what: {what}, to: [AssignDamage])"]
