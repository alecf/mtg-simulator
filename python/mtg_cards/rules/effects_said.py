"""What is said in another order or in more words than it has to be, about tokens above all: "a token
with flying named Wasp", "The token enters tapped and attacking", "Draw a card if ..."."""

from __future__ import annotations

import re

from ..parse import COUNTERS, NUM, Refused, Text, hide, listing, more, rule
from .effects_tokens import HOW_MANY, attacked, ordered

NAME = r"(?:~'s |~ |[A-Z])[\w' -]*?"


# ---- Order ----


@rule(
    rf"((?:[^\".]+ )?creates? (?:{HOW_MANY}) [^\".]*?tokens?) (with [^\".]+?) named ({NAME})"
    r"( (?:for each|that's|equal to|where|at the beginning) .+)?"
)
def name_last(t: Text, m: re.Match[str]) -> list[str]:
    if " named " in m[1]:
        raise Refused(m[0])
    return t.clause(f"{m[1]} named {m[3]} {m[2]}{m[4] or ''}")


@rule(rf"creates? ({NAME}(?:, [\w' -]+)?), (a legendary (?s:.+))")
def called(t: Text, m: re.Match[str]) -> list[str]:
    """ "Create Voja, Friend to Elves, a legendary 3/3 ..."."""
    # "With "[one thing]," "[another]," and equip {2}".
    text = re.sub(r',"(?= (?:"|and ))', '",', m[2])
    shown, quotes = hide(text)
    if ". " in shown or len(re.findall(r"\btokens?\b", shown)) != 1:
        raise Refused(m[0])
    name = m[1]
    if name.startswith("~ "):  # "Stangg Twin", of Stangg.
        name = t.cards.name.partition(",")[0] + name[1:]
    if "~" in name:
        raise Refused(m[0])
    return [ordered(t, "You", shown, quotes, name, None)]


#: What makes "A if B" something else than "if B, A".
NOT_LATER = re.compile(
    r"\b(?:if|unless|instead|may|when|whenever|where|then|until your next|as long|at the beginning|at end)\b|\"|: "
)


LATER = re.compile(r"(.*)Delayed\(ability: \((when: .*?), body: \(effects: (\[.*\])\)\)\)")


@rule(
    r"((?:sacrifice|destroy|exile) it at the beginning of the next end step) if it (has|had|is) ([^.,]+)"
)
def like_that_then(t: Text, m: re.Match[str]) -> list[str]:
    """ "Sacrifice it at the beginning of the next end step if it has mana value 3 or less": it is asked
    at that time."""
    found = t.clause(m[1])
    last = LATER.fullmatch(found[-1])
    kept = re.fullmatch(r'Note\(what: (.+), slot: "later"\)', found[0])
    if len(found) != 2 or not last or not kept:
        raise Refused(m[0])
    cond = t.condition(f"it {m[2]} {m[3]}")
    if (
        not re.match(rf"(?:Is|Compare\(\w+)\({re.escape(kept[1])}[,)]", cond)
        or cond.count(kept[1]) != 1
    ):
        raise Refused(m[0])
    cond = cond.replace(kept[1], 'Slot("later")')
    then = f"[If(cond: {cond}, then: {last[3]})]"
    return [found[0], f"{last[1]}Delayed(ability: ({last[2]}, body: (effects: {then})))"]


@rule(r"([^.]+?) if ([^.]+?)(?:\. Otherwise, ([^.]+))?")
def condition_last(t: Text, m: re.Match[str]) -> list[str]:
    """ "Draw a card if you control a Wizard"."""
    if NOT_LATER.search(m[1]) or re.match(r"(?:able|possible|you do|they do)\b", m[2]):
        raise Refused(m[0])
    if re.search(r"\bof (?:them|those)\b|\bthe rest\b", m[1]):
        raise Refused(m[0])
    if re.search(r", |\b(?:where|instead|then|and it)\b", m[2]):
        raise Refused(m[0])
    # "Gain 2 life and draw a card if ...": is that said of both?
    if re.search(r",| and (?!(?:gains?|gets?|has|have|loses?|can't|becomes?|is|are)\b)", m[1]) and (
        not re.match(r"creates? |(?:put|untap|tap|destroy|return) ", m[1])
        or re.search(r"(?:,|,? and) (?:you|draw|put|create|it|untap|tap|~|each|target)\b", m[1])
    ):
        raise Refused(m[0])
    if re.search(r"\bat (?:the beginning|the end|end) of\b", m[1]):
        raise Refused(m[0])  # "Sacrifice it at end of turn if it's red" is asked at that time.
    if re.search(r"\btarget\b", m[1]) and re.search(r"\b(?:it|its|that)\b", m[2]):
        raise Refused(m[0])  # What it is about has to come first.
    from .sheets_more import all_of_it  # Later, so that the order of the files stays.

    if not all_of_it(t, m[0]):
        raise Refused(m[0])  # "Draw a card if you control a Wizard and you gain 2 life".
    does = m[1][:1].lower() + m[1][1:]
    # "Put a counter on equipped creature if it's black".
    if (host := re.search(r"\b((?:equipped|enchanted) creature)$", m[1])) and "~" not in m[0]:
        cond = re.sub(r"^it's ", f"{host[1]} is ", re.sub(r"^it (?=has )", f"{host[1]} ", m[2]))
        if cond == m[2] or " it" in cond:
            raise Refused(m[0])
        return t.clause(f"if {cond}, {does}")
    return t.clause(f"if {m[2]}, {does}" + (f". Otherwise, {m[3]}" if m[3] else ""))


# ---- How a token enters ----


@rule(
    rf"((?s:[Cc]reate .+?))\. (?:It|The tokens?|That token|Those tokens|The copy|({NAME})) enters? "
    rf"(?:(tapped and attacking(?: that player)?|tapped|attacking)|with ({NUM}|X) (?:additional )?({COUNTERS}) counters? on it)"
)
def token_enters(t: Text, m: re.Match[str]) -> list[str]:
    if m[2] and not m[1].startswith(f"create {m[2]}, a legendary"):
        raise Refused(m[0])
    found = t.clause(m[1])
    if len(found) != 1 or not found[0].startswith("Create(") or "slot: " in found[0]:
        raise Refused(m[0])
    more_ = ""
    if m[3]:
        if "tapped: " in found[0] or "combat: " in found[0]:
            raise Refused(m[0])
        more_ += ", tapped: true" if "tapped" in m[3] else ""
        whom = attacked(t, "that player") if m[3].endswith("player") else ""
        more_ += f", combat: Attacking({whom})" if "attacking" in m[3] else ""
    else:
        if re.search(r"\]\)?, counters: ", found[0]):
            raise Refused(m[0])
        more_ = f', counters: [("{m[5]}", {t.amount(m[4])})]'
    return [f"{found[0][:-1]}{more_})"]


@rule(
    r"(create an? )([^\".]*?creature token[^\".]*)\. Its power is equal to ([^.]+?)'s power and its "
    r"toughness is equal to \3's toughness"
)
def as_big_as(t: Text, m: re.Match[str]) -> list[str]:
    size = [t.value(f"{m[3]}'s {stat}") for stat in ("power", "toughness")]
    found = t.clause(f"{m[1]}0/0 {m[2]}")
    none = "power: N(0), toughness: N(0)"
    if len(found) != 1 or found[0].count(none) != 1:
        raise Refused(m[0])
    return [found[0].replace(none, f"power: {size[0]}, toughness: {size[1]}")]


@rule(r"create your choice of ((?:an? [^,.\"]+ tokens?(?:, or |, | or )?){2,})")
def your_choice(t: Text, m: re.Match[str]) -> list[str]:
    kinds = re.split(r", or |, | or ", m[1])
    names = [re.sub(r"^an? | tokens?$", "", k) for k in kinds]
    slot = t.new_slot()
    return [
        f'ChooseWord(from: Named({listing(chr(34) + n + chr(34) for n in names)}), slot: "{slot}")',
        *(
            f'If(cond: Chose("{slot}", "{n}"), then: {listing(t.clause(f"create {k}"))})'
            for n, k in zip(names, kinds, strict=True)
        ),
    ]


# ---- Descriptions ----


@more("filters", r"(.+?)(,?) and/or (.+)")
def and_or(t: Text, m: re.Match[str]) -> list[str]:
    """ "Artifacts and/or creatures you control": whatever is one of them."""
    if so := re.match(r"(tapped|untapped|nontoken) ", m[1]):
        # "Tapped Assassin, Pirate, and/or Vehicle": each of these.
        rest = t.filters(f"{m[1][so.end() :]}{m[2]} or {m[3]}")
        return [str(t.adjective(so[1])), *rest]
    return t.filters(f"{m[1]}{m[2]} or {m[3]}")


# ---- What it was ----


OBJECT = r"it|that (?:creature|permanent|artifact|land|enchantment|planeswalker)|the creature"


def what_left(t: Text, p: str) -> str:
    """The target that isn't there any more. How it last was is known. [CR 608.2h]"""
    objects = [i for i, player in enumerate(t.players) if not player]
    if not t.gone or len(objects) != 1 or "max" in t.targets[objects[0]] or t.together:
        raise Refused(p)
    if p != "it":
        kind = p.split(" ")[1].title()
        if kind != "Permanent" and f"Type({kind})" not in t.targets[objects[0]]:
            raise Refused(p)
    if "In(" in t.targets[objects[0]]:
        raise Refused(p)
    return f"Target({objects[0]})"


@more("condition", rf"({OBJECT}) was(n't| not)? ([^,]+)")
def it_was(t: Text, m: re.Match[str]) -> str:
    if m[3].endswith((" card", " spell", " this way", " this turn", "destroyed", "exiled")):
        raise Refused(m[0])
    found = f"Is({what_left(t, m[1])}, {listing(t.is_like(m[3], m[1]))})"
    return f"Not({found})" if m[2] else found
