"""Casting cards from hands and graveyards: while something resolves, and for the rest of a turn.

"You may cast [which] from [where] [for what]. If that spell would be put into a graveyard, exile it
instead": what is said about the cards can come before or after the place.
"""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, listing, more, number
from .library import compared, first_rule, free_plays, kind_of, remember, seen, source_of, whose
from .library_known import played
from .library_more import EXILED

FREE = r"(?P<free> without paying (?:its|their) mana costs?)?"
WHERE = (
    r"(?P<where>your hand|your graveyard|a graveyard|an opponent's graveyard|"
    r"(?:that player's|their) (?:hand|graveyard)|your graveyard (?:and/or|or) hand|your hand (?:and/or|or) graveyard)"
)
#: The colors of the mana don't matter, or its type.
ANY_MANA = (
    r"(?P<mana>(?:, and |\. )(?:mana of any (?P<type>type|color) can be spent|"
    r"you may spend mana as though it were mana of any (?P<like>type|color)) to cast (?:that spell|it|spells this way))?"
)
INSTEAD = (
    r"(?P<instead>\. If (?:that|those|an?) (?P<kind>[a-z, ]*?)(?:spells?|cards?)"
    r"(?: cast (?:from (?:your|a) graveyard )?this way)? would be put into (?:your|a|an|its owner's|their) graveyard"
    r"(?: this turn)?, exile (?:it|them) instead)?"
)
WITH = r" with [^.]+?"


def where_from(t: Text, p: str) -> list[str]:
    """Filters for the cards that are there."""
    owner, _, zones = p.rpartition(" ")
    if " or " in p or "and/or" in p:
        return ["OneOf([In(Hand), In(Graveyard)])", "OwnedBy(You)"]
    zone = f"In({zones.title()})"
    if owner == "a":
        return [zone]
    if owner == "an opponent's":
        return [zone, "OwnedBy(Opponents)"]
    return [zone, f"OwnedBy({whose(t, owner)})"]


def spell_before(t: Text) -> str:
    """Which spell or permanent others are compared with: the one that this is about."""
    objects = [i for i, player in enumerate(t.players) if not player]
    if len(objects) == 1 and not t.when:
        if "max" in t.targets[objects[0]]:
            raise Refused("compared with which one")
        return f"Target({objects[0]})"
    if not objects and t.when.startswith(("Casts(", "Nth(Casts(")):
        return "Triggering"
    raise Refused("compared with which spell")


def which(t: Text, p: str, *quality: str | None) -> list[str]:
    """What the spells have to be like: "creature", with what is said of them after that."""
    out: list[str] = []
    p = f"{p}card"
    for q in filter(None, quality):
        q = q.removeprefix(" ")
        if m := re.fullmatch(
            r"with (equal or )?lesser mana value( that shares a card type with (?:it|that spell))?",
            q,
        ):
            one = spell_before(t)
            out.append(f"ManaValue({'Le' if m[1] else 'Lt'}, ManaValue({one}))")
            if m[2]:
                out.append(f"SharesCardType({one})")
        elif m := re.fullmatch(r"with mana value (.+)", q):
            out.append(compared(t, "mana value", m[1]))
        else:
            out += kind_of(t, f"card {q}")
    return [*kind_of(t, p), *out]


def exiled_after(t: Text, ref: str, kind: str) -> list[str]:
    """What was cast is exiled on its way from the stack. Nothing if it wasn't cast."""
    f = ["In(Stack)", *(kind_of(t, f"{kind.strip()} card") if kind.strip() else [])]
    slot = t.new_slot()
    return [
        f'Note(what: Those(Now({ref}), {listing(f)}), slot: "{slot}")',
        f"Rules(rules: [{EXILED.format(f'Slot({chr(34)}{slot}{chr(34)})')}], until: Forever)",
    ]


def any_mana(m: re.Match[str], ref: str) -> list[str]:
    """[CR 609.4b]"""
    if not m["mana"]:
        return []
    colors = ", colors_only: true" if "color" in (m["type"], m["like"]) else ""
    return [
        f"Rules(rules: [AnyMana(of: Some(Spells(cast_by: Some(You), what: [Among(Now({ref}))])){colors})])"
    ]


def was_cast(ref: str) -> str:
    return f"Is(Those(Now({ref}), [In(Stack)]), [])"


# ---- At once ----


@first_rule(
    rf"you may cast (?P<n>an?|one|any number of|up to {NUM}) (?P<what>[^.]*?)spells?(?P<q>{WITH})? from {WHERE}(?P<r>{WITH})?"
    rf" without paying (?:its|their) mana costs?(?:{INSTEAD}|\. If you don't, (?P<else>[^.]+))"
)
def cast_some(t: Text, m: re.Match[str]) -> list[str]:
    """One card or several, for nothing. What they are cast as is what counts. [CR 608.2g]"""
    if "total" in m[0] or " or a" in (m["q"] or ""):
        raise Refused(m[0])
    f = which(t, m["what"], m["q"], m["r"])
    cards = f"All({listing(where_from(t, m['where']))})"
    only = f", only: {listing(f)}" if f else ""
    out = []
    if m["instead"] or m["else"] or re.search(r"cast (?:a|that) spell this way", t.cards.about):
        slot = t.new_slot()
        out.append(f'Note(what: {cards}, slot: "{slot}")')
        cards = f'Slot("{slot}")'
    if m["n"].startswith("up to"):
        n = m["n"].removeprefix("up to ")
        if n not in ("two", "three"):
            raise Refused(m[0])
        # One after the other, as they would be anyway.
        out += [f"CastFree(what: {cards}{only})"] * (2 if n == "two" else 3)
    else:
        many = ", any_number: true" if m["n"].startswith("any") else ""
        out.append(f"CastFree(what: {cards}{many}{only})")
    remember(t, pile=None, one=None, taken=())
    if m["instead"]:
        out += exiled_after(t, cards, m["kind"])
    if "Slot(" in cards:
        t.notes["cast some"] = cards
    if m["else"]:
        out.append(f"If(cond: Not({was_cast(cards)}), then: {listing(t.clause(m['else']))})")
    return out


@first_rule(
    rf"you may (?P<verb>cast|play) (?P<what>(?:up to one )?target [^.]*?cards?)(?P<q>{WITH})? from (?P<where>your graveyard|a graveyard|"
    rf"an opponent's graveyard|that player's graveyard)(?P<r>{WITH})?{FREE}{ANY_MANA}{INSTEAD}"
)
def cast_target_now(t: Text, m: re.Match[str]) -> list[str]:
    """Now, and for what it costs unless it says otherwise. [CR 608.2g]"""
    said = f"{m['what']}{m['q'] or ''}{m['r'] or ''}"
    if m["where"] == "that player's graveyard":
        who = t.that_player
        if who != "TriggeringPlayer" and not (
            who == "TriggeringOther" and t.when.startswith("Damage(")
        ):
            raise Refused(m[0])
        ref = t.target(f"{said} from a graveyard")
        last = t.targets[-1]
        if "In(Graveyard)" not in last:
            raise Refused(m[0])
        t.targets[-1] = last.replace("In(Graveyard)", f"In(Graveyard), OwnedBy({who})", 1)
    else:
        ref = t.target(f"{m['what']}{m['q'] or ''} from {m['where']}{m['r'] or ''}")
    play = ", play: true" if m["verb"] == "play" else ""
    out = [
        *any_mana(m, ref),
        f"{'CastFree' if m['free'] else 'CastPaying'}(what: {ref}{play})",
    ]
    remember(t, pile=None, one=None, taken=())
    t.notes["cast some"] = ref
    if m["instead"]:
        out += exiled_after(t, ref, m["kind"])
    return out


@more("condition", r"you (cast|don't cast|didn't cast) (?:a|that) spell this way")
def did_cast(t: Text, m: re.Match[str]) -> str:
    """Right after a permission to cast something at once: whether it is on the stack."""
    ref = t.notes.get("cast some")
    if not ref:
        raise Refused(m[0])
    return was_cast(ref) if m[1] == "cast" else f"Not({was_cast(ref)})"


# ---- For a time ----

THIS_TURN = r"(?P<then> this turn)"
BURIED = (
    r"(?P<buried>(?:\. If|, and if) a card would be put into your graveyard from anywhere this turn, "
    r"(?:instead )?exile (?:that card|it) instead)?"
)
ALL_EXILED = (
    "Replace(would: Move(what: [OwnedBy(You), Not(Token)], to: Graveyard), does: [To(zone: Exile)])"
)


@first_rule(
    rf"(?P<first>until end of turn, )?you may (?P<verb>play|cast) (?P<what>[^.]*?) from (?P<where>your graveyard)(?P<then> this turn)?{BURIED}"
)
def for_a_turn(t: Text, m: re.Match[str]) -> list[str]:
    """Any number of cards like these. [CR 601.3]"""
    kind = m["what"]
    if bool(m["first"]) == bool(m["then"]) or not re.search(r"(?:lands|cards|spells)$", kind):
        raise Refused(m[0])
    if re.match(r"(?:an?|one|target|up to|any number) ", kind) or t.targets:
        raise Refused(m[0])
    if (m["verb"] == "play") != kind.startswith(("lands", "cards")):
        raise Refused(m[0])
    rules = [f"MayPlayFrom(from: Graveyard, what: {listing(played(t, kind))})"]
    if m["buried"]:
        rules.append(ALL_EXILED)
    remember(t, pile=None, one=None, taken=())
    return [f"Rules(rules: {listing(rules)})"]


@first_rule(
    rf"(?P<first>until end of turn, )?you may (?P<verb>play|cast) (?P<what>target [^.]*?cards?)(?P<q>{WITH})? from "
    rf"(?P<where>your graveyard|a graveyard|an opponent's graveyard)(?P<then> this turn)?{FREE}{INSTEAD}"
)
def target_for_a_turn(t: Text, m: re.Match[str]) -> list[str]:
    if bool(m["first"]) == bool(m["then"]):
        raise Refused(m[0])
    ref = t.target(f"{m['what']}{m['q'] or ''} from {m['where']}")
    slot = t.new_slot()
    card = f'Slot("{slot}")'
    if m["verb"] == "play":
        rules = free_plays(card) if m["free"] else [f"MayPlay(what: {card})"]
    else:
        free = ", paying: Some([])" if m["free"] else ""
        rules = [f"MayPlay(what: Those({card}, [Not(Type(Land))]){free})"]
    if m["instead"]:
        if m["kind"].strip():
            raise Refused(m[0])
        rules.append(EXILED.format(card))
    remember(t, pile=None, one=None, taken=())
    return [f'Note(what: {ref}, slot: "{slot}")', f"Rules(rules: {listing(rules)})"]


# ---- From among others ----


@first_rule(
    rf"you may cast (?P<n>(?:an?|one|any number of|up to {NUM}) )?(?P<what>[^.]*?)(?:(?<= )|(?<=cast ))spells?(?P<q>{WITH})? from (?P<where>among .+?)"
    rf"(?P<r>{WITH})? without paying (?:its|their) mana costs?{INSTEAD}"
)
def cast_from_among(t: Text, m: re.Match[str]) -> list[str]:
    """ "You may cast up to two spells from among the other cards exiled this way"."""
    if "total" in m[0]:
        raise Refused(m[0])
    if not m["n"] and not re.search(r"\bspells\b", m[0]):
        raise Refused(m[0])
    s = seen(t)
    _, base, pile = source_of(t, f"card from {m['where']}", "You")
    if not pile or pile is not s.pile:
        raise Refused(m[0])
    if "those nonland cards" in m["where"] and s.one and s.one.many:
        # Without the lands that were exiled on the way: one with an Adventure has a spell too.
        pile = s.one
    f = which(t, m["what"], m["q"], m["r"])
    only = f", only: {listing(f)}" if f else ""
    n = (m["n"] or "any number of").strip()
    one = f"CastFree(what: {pile.ref}{', any_number: true' if n.startswith('any') else ''}{only})"
    times = number(n.removeprefix("up to ")) if n.startswith("up to") else "N(1)"
    if not (k := re.fullmatch(r"N\(([1-3])\)", times)):
        raise Refused(m[0])
    # The rest are those that are still there.
    remember(t, chosen=False, taken=(*s.taken, f"In({pile.zone})"))
    out = [one] * int(k[1])
    if m["instead"]:
        out += exiled_after(t, pile.ref, m["kind"])
    return out
