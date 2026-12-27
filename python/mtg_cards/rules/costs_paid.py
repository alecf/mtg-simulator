"""What a cost was paid with: "the sacrificed creature's power", "for each card discarded this way".

`Text.paid_for` knows the costs. What is asked about gets a slot there, called "sacrificed" and the
like, which `with_slots` in `parse.py` adds to the cost once the text is read.
"""

import re

from ..parse import MANY, Refused, Text, listing, more

DONE = r"(sacrificed|discarded|exiled|revealed|tapped|returned)"
NOUN = r"(?:nontoken )?(?:creature|card|permanent|artifact|land|enchantment|planeswalker|[A-Z]\w+)"
STATS = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}


def those(t: Text, done: str, noun: str) -> str:
    """The slot of what was paid with, if that is what this noun is."""
    cost = t.paid_for.get(done)
    if cost is None:
        raise Refused(f"nothing was {done}")
    if noun.rstrip("s") not in ("card", "permanent"):
        if noun == "creature" and "sacrifice enchanted creature:" in t.cards.about.lower():
            return f'Slot("{done}")'
        all_creatures = re.search(r"(?:source|what): \[Type\(Creature\)", t.when or "")
        if noun == "creature" and all_creatures and "[Among(Triggering)]" in cost:
            return f'Slot("{done}")'
        # "The sacrificed creature": every one of them has to be that, whatever else is asked.
        cost = re.sub(r", OneOf\(\[(?:Color\(\w+\)|Type\(\w+\)|, )+\]\)", "", cost)
        wanted = [f for f in t.filters(noun) if f not in ("In(Battlefield)",)]
        if noun == "creature" and re.search(r"\bSubtype\(", cost) and "OneOf(" not in cost:
            wanted = []  # "Sacrifice a Goblin" is a cost of creatures too.
        if any(f not in cost or f"Not({f}" in cost or "OneOf(" in cost for f in wanted):
            raise Refused(f"what was {done}: {noun!r}")
    return f'Slot("{done}")'


def the_one(t: Text, done: str, noun: str) -> str:
    cost = t.paid_for.get(done, "")
    if "count: " in cost or "total: " in cost:
        raise Refused(f"which one was {done}")
    return those(t, done, noun)


@more("thing", rf"the {DONE} ({NOUN})")
def the_paid(t: Text, m: re.Match[str]) -> str:
    return the_one(t, m[1], m[2])


@more("thing", rf"the {DONE} ((?:creature|card|permanent|artifact|land)s)")
def the_paid_ones(t: Text, m: re.Match[str]) -> str:
    return those(t, m[1], m[2])


@more("value", rf"the {DONE} ({NOUN})'s (power|toughness|mana value)")
def stat_of_paid(t: Text, m: re.Match[str]) -> str:
    return f"{STATS[m[3]]}({the_one(t, m[1], m[2])})"


@more("value", rf"the (power|toughness|mana value) of the {DONE} ({NOUN})")
def of_paid(t: Text, m: re.Match[str]) -> str:
    return f"{STATS[m[1]]}({the_one(t, m[2], m[3])})"


@more(
    "value",
    rf"the total (power|toughness|mana value) of the {DONE} ((?:creature|card|permanent|artifact|land)s)",
)
def total_of_paid(t: Text, m: re.Match[str]) -> str:
    return f"{STATS[m[1]]}({those(t, m[2], m[3])})"


@more("value", rf"the number of (.+) {DONE} this way")
@more("each", rf"(.+) {DONE} this way")
def how_many_paid(t: Text, m: re.Match[str]) -> str:
    return f"Count({those(t, m[2], m[1])})"


@more("condition", rf"the {DONE} ({NOUN}) (?:was|is) (not )?(.+)")
@more("condition", rf"the {DONE} ({NOUN}) (?:was|is)(n't) (.+)")
def paid_was(t: Text, m: re.Match[str]) -> str:
    found = f"Is({the_one(t, m[1], m[2])}, {listing(t.is_like(m[4], 'it'))})"
    return f"Not({found})" if m[3] else found


@more("condition", rf"the {DONE} ({NOUN})'s (power|toughness|mana value) (?:was|is) ({MANY})")
def paid_had(t: Text, m: re.Match[str]) -> str:
    cmp, n = t.how_many(m[4])
    return f"Compare({STATS[m[3]]}({the_one(t, m[1], m[2])}), {cmp}, {n})"


@more("condition", rf"(an? .+) was {DONE} this way")
def one_paid_was(t: Text, m: re.Match[str]) -> str:
    """ "If a Goblin was sacrificed this way": one of them, if there are several."""
    if m[2] not in t.paid_for:
        raise Refused(m[0])
    what = t.is_like(m[1], "it")
    return f'Compare(Count(Those(Slot("{m[2]}"), {listing(what)})), Ge, N(1))'
