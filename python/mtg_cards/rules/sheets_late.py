"""Wordings that a few cards of every layout have, after what the other files understand."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    COLORS,
    NUM,
    Parser,
    Refused,
    Text,
    all_of,
    line_rule,
    listing,
    more,
    rule,
)

from .combat_counter import that_one
from .library import kind_of, known
from .library_play import DID, done_to
from .sheets_more import all_of_it

STAT = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}

# ---- "Draw a card if you control a Wizard. Otherwise, ..." ----

ELSE = r"Otherwise|If it (?:doesn't|isn't|wasn't)|If (?:they|you) don't control it"


@rule(rf"([^.\"]+?) if ((?!able\b)[^.\"]+)\. (?:{ELSE}), ([^.\"]+)")
def so_or_not(t: Text, m: re.Match[str]) -> list[str]:
    said = f"{m[1]} if {m[2]}"
    if (
        re.search(r"\b(?:only|even|as|instead|unless|whether|except|may|then|target)\b|,", m[1])
        or re.search(r"\b(?:instead|this way|unless|target)\b", m[2])
        or not all_of_it(t, said)
    ):
        raise Refused(m[0])
    return t.clause(f"if {m[2]}, {m[1]}. Otherwise, {m[3]}")


NTH = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5}


@more("condition", rf"(?:this is|it's) the ({'|'.join(NTH)})( or second)? time(?: this ability has resolved this turn)?")  # fmt: skip
def resolved(t: Text, m: re.Match[str]) -> str:
    """[CR 603.7h]"""
    if "time this ability has resolved this turn" not in t.cards.about or m[2] and m[1] != "first":
        raise Refused(m[0])
    return f"Compare(TimesResolved, {'Le' if m[2] else 'Eq'}, N({2 if m[2] else NTH[m[1]]}))"


# ---- What was done this way ----


@more(
    "value", rf"the greatest (mana value|power|toughness) among (?:the )?(.*?cards) {DID} this way"
)
def most_of_those(t: Text, m: re.Match[str]) -> str:
    return f"Highest({STAT[m[1]]}, {done_to(t, m[2], m[3])})"


@more("each", rf"(card type|color) among (?:the )?(.*?cards) {DID} this way")
def kinds_of_those(t: Text, m: re.Match[str]) -> str:
    among = "TypesAmong" if m[1] == "card type" else "ColorsAmong"
    return f"{among}({done_to(t, m[2], m[3])})"


@rule(
    r"you may reveal (?:that card|it)\. If an? ([^.,]+? card(?: with [^.,]+)?) is revealed this way, "
    r"([^.]+)"
)
def shown(t: Text, m: re.Match[str]) -> list[str]:
    """What becomes of it depends on whether it was shown, and on what it is."""
    card = known(t, "that card")
    if not card or card.many or "target" in m[2]:
        raise Refused(m[0])
    kind = kind_of(t, m[1])
    then = t.clause(m[2])
    return [
        f"May(then: [Reveal(what: {card.ref}), "
        f"If(cond: Is({card.ref}, {listing(kind)}), then: {listing(then)})])"
    ]


# ---- Those who couldn't, or wouldn't ----


@rule(
    rf"(each (player|opponent)) (sacrifices|discards) ({NUM}) ([^.]+?)(?: of their choice)?"
    r"\. Each (player|opponent) who can't ([^.]+)"
)
def who_cannot(t: Text, m: re.Match[str]) -> list[str]:
    if m[2] != m[6] or m[4] != "a" and m[4] != "an" or t.targets:
        raise Refused(m[0])
    *before, last = t.clause(f"{m[1]} {m[3]} {m[4]} {m[5]}")
    if before or not last.startswith(("Sacrifice(", "Discard(")):
        raise Refused(m[0])
    if named := re.search(r', slot: "([^"]+)"\)$', last):
        slot, last = named[1], f"{last[: named.start()]})"
    else:
        slot = t.new_slot()
    who = "Player" if m[2] == "player" else "Opponent"
    # A discarded card has no controller, and what was sacrificed is known as it was.
    did = f'{"Controller" if m[3] == "sacrifices" else "Owner"}(Slot("{slot}"))'
    others = f"All([{who}, Not(Among({did}))])"
    they = Text(t.cards, that_player="\x00", has_x=t.has_x, slots=t.slots)
    found = they.effects(f"that player {m[7]}.")
    t.slots = they.slots
    if they.targets or any("amount: Half" in e or "\x00)" in e for e in found):
        raise Refused(m[0])
    return [f'{last[:-1]}, slot: "{slot}")', *(e.replace("\x00", others) for e in found)]


# ---- What something is like ----

EVASIVE = {
    "flying": "Flying", "first strike": "FirstStrike", "double strike": "DoubleStrike",
    "vigilance": "Vigilance", "haste": "Haste", "defender": "Defender", "reach": "Reach",
    "trample": "Trample", "deathtouch": "Deathtouch", "lifelink": "Lifelink", "menace": "Menace",
    "hexproof": "Hexproof", "indestructible": "Indestructible", "shadow": "Shadow",
}  # fmt: skip
KEYS = "|".join(EVASIVE)


@more("filters", rf"(.+?) that (?:doesn't|don't) have ((?:{KEYS})(?:, (?:{KEYS}))*),? or ({KEYS})")
def without_any(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    keys = [*m[2].split(", "), m[3]]
    return [*t.filters(m[1], zone), *(f"Not(Has({EVASIVE[k]}))" for k in keys)]


@more("filters", r"non-([A-Z][a-z]+) tokens?( you control)?")
def token_but_not(t: Text, m: re.Match[str]) -> list[str]:
    mine = ["ControlledBy(You)"] if m[2] else []
    return ["Token", f"Not({t.subtype(m[1])})", *mine]


KINDS = "artifact|creature|enchantment|land|planeswalker"


@more("filters", r"(tapped|untapped) ([\w ]+?)s? and/or ([\w ]+?)s?( you control)?")
def both_so(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """ "Tapped Pirates and/or Vehicles": tapped, whichever it is."""
    if zone not in (None, "Battlefield"):
        raise Refused(m[0])
    each = [t.filters(k) for k in (m[2], m[3])]
    if any(len(k) != 1 for k in each):
        raise Refused(m[0])
    mine = ["ControlledBy(You)"] if m[4] else []
    return [f"OneOf([{each[0][0]}, {each[1][0]}])", m[1].title(), *mine]


@more("filters", rf"((?:{KINDS})(?:, (?:{KINDS}))*), or (tapped ({KINDS})|token)( [a-z].+)?")
def last_is_so(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """ "Artifact, enchantment, or tapped creature": only the creature has to be tapped."""
    if zone not in (None, "Battlefield"):
        raise Refused(m[0])
    last = "Token" if m[2] == "token" else f"{all_of(['Type(' + m[3].title() + ')', 'Tapped'])}"
    whose = t.filters(f"permanent{m[4]}") if m[4] else []
    return [f"OneOf([{', '.join(f'Type({k.title()})' for k in m[1].split(', '))}, {last}])", *whose]


@more("filters", r"(.+?) that (?:has|have) ([+-]1/[+-]1) counters? on (?:it|them)")
def with_counters(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1], zone), f'HasCounter("{m[2]}")']


@more("filters", r"((?:non[a-z]+ )?creatures?) that blocked this turn")
def blocked_now(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "Happened(when: Blocks(what: []))"]


# ---- Events ----


@more("event", r"(you|an opponent) casts? an? (?:([a-z]+) )?spell with an (odd|even) mana value")
def casts_odd(t: Text, m: re.Match[str]) -> str:
    """Zero is even."""
    even = "EvenManaValue" if m[3] == "even" else "Not(EvenManaValue)"
    kind = t.noun(m[2], card=True) if m[2] else []
    if m[1] != "you":
        t.that_player = "TriggeringPlayer"
    t.it = "Triggering" if t.it is None else t.it
    return f"Casts(who: {'You' if m[1] == 'you' else 'Opponents'}, what: {listing([*kind, even])})"


HUES = "|".join(COLORS)


@line_rule(rf"Whenever you cast a spell that's ((?:(?:{HUES}), )+)or ({HUES}), (.+)")
def list_of_colors(p: Parser, m: re.Match[str]) -> list[str]:
    """The event has commas of its own."""
    colors = f"{m[1].replace(', ', ' or ')}{m[2]}"
    return [Text(p).trigger(f"Whenever you cast a spell that's {colors}, {m[3]}")]


@more("event", rf"you cast a spell that's ((?:{HUES})(?: or (?:{HUES}))+)")
def casts_any_color(t: Text, m: re.Match[str]) -> str:
    colors = m[1].split(" or ")
    return f"Casts(who: You, what: [OneOf([{', '.join(f'Color({COLORS[c]})' for c in colors)}])])"


@more("thing", r"the blocking creature")
def blocker(t: Text, m: re.Match[str]) -> str:
    if t.targets:
        raise Refused(m[0])
    if t.when.startswith("Blocks("):
        return "Triggering"
    if t.when.startswith("BecomesBlocked(") and "each: true" in t.when:
        return "TriggeringOther"
    raise Refused(m[0])


@more("player", r"that spell's controller|target spell's controller")
def who_cast_it(t: Text, m: re.Match[str]) -> str:
    if m[0].startswith("target"):
        t.targets.append("(what: [Spell, In(Stack)])")
        t.players.append(False)
        return f"Controller(Target({len(t.targets) - 1}))"
    return f"Controller({that_one(t, 'that spell')})"


@rule(r"~ deals (\d+) damage to that spell's controller")
def burn_who_cast(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that spell's controller")
    return [f"Damage(to: {who}, amount: N({m[1]}))"]


# ---- Several small things ----


@rule(r"each (.*?creature) deals damage to itself equal to its power")
def hurts_itself(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    one = f'Slot("{slot}")'
    return [
        f'ForEach(what: All({listing(t.filters(m[1]))}), slot: "{slot}", '
        f"do: [Damage(source: {one}, to: {one}, amount: Power({one}))])"
    ]


@rule(r"switch the power and toughness of each of (up to .+? target creatures) until end of turn")
def switch_several(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Lasting(what: {t.thing(m[1])}, does: [Switch])"]


@rule(r"look at the top card of each player's library")
def look_at_all(t: Text, m: re.Match[str]) -> list[str]:
    return ["Reveal(what: Top(of: Players), to: You)"]


@rule(r"[Aa]dd ((?:(?:\{[WUBRGC]\})+, )+)and ((?:\{[WUBRGC]\})+)")
def add_these(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"add {m[1].replace(', ', '')}{m[2]}")


@rule(
    rf"(create (?:{NUM}) (?:tapped )?(?:\d+|X)/(?:\d+|X) [^.\"]+? creature tokens?)( with [a-z, ]+?) "
    r"named ((?:[A-Z][\w'-]*|of|the|and)(?: (?:[A-Z][\w'-]*|of|the))*)( that's tapped and attacking)?"
)
def named_last(t: Text, m: re.Match[str]) -> list[str]:
    """ "With flying named Wasp": the name comes last."""
    return t.clause(f"{m[1]} named {m[3]}{m[2]}{m[4] or ''}")


@rule(r"turn a creature you control face up")
def face_up(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Choose(from: [Type(Creature), FaceDown, ControlledBy(You)], slot: "{slot}")',
        f'TurnFaceUp(Slot("{slot}"))',
    ]


@rule(
    r"([Ee]xile (?:target|a) [^.]*?card (?:[^.]*? )?from (?:your|a|an opponent's) graveyard)\. "
    r"Create a token that's a copy of it((?s:\b.*))"
)
def copy_of_exiled(t: Text, m: re.Match[str]) -> list[str]:
    """ "It" is the card, there being nothing else."""
    return t.effects(f"{m[1]}. Create a token that's a copy of that card{m[2]}.")


@more("target", r"(.*?\btarget (?:[^.]+ )?cards) (?:in|from) graveyards")
def from_any(t: Text, m: re.Match[str]) -> str:
    """Each of them can be in another one."""
    return t.target(f"{m[1]} from a graveyard")


@rule(
    r"the owner of ((?:up to one )?target [a-z ]+) draws (a card|two cards), then shuffles that "
    r"creature into their library"
)
def owner_draws(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    n = "" if m[2] == "a card" else ", count: N(2)"
    return [
        f"Draw(who: Owner({what}){n})",
        *t.clause("shuffle that creature into its owner's library"),
    ]


@more(
    "value", r"the number of opponents (?:who were dealt (combat )?damage|(you) attacked) this turn"
)
def opponents_hit(t: Text, m: re.Match[str]) -> str:
    if m[2]:
        when = "AttacksWith(who: You, whom: [Opponent])"
    else:
        only = ", combat_only: true" if m[1] else ""
        when = f"Damage(source: [], to: [Opponent]{only})"
    party = "Other" if m[2] else "Player"
    return f"Count(All([Opponent, Happened(when: {when}, to: {party})]))"


@more(
    "cost", r"Sacrifice another creature or an artifact|Sacrifice an artifact or another creature"
)
def other_or(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    either = f"OneOf([Type(Artifact), {all_of(['Type(Creature)', 'Other'])}])"
    return [f"Sacrifice(what: [{either}])"], "Battlefield"


@rule(r"(investigate|proliferate|populate) (?:X times|a number of times equal to (.+))")
def as_many_times(t: Text, m: re.Match[str]) -> list[str]:
    # One after the other: each time is an event of its own.
    left = 'Compare(Stored("left"), Ge, N(1))'
    less = 'Remember(slot: "left", value: Sum([Stored("left"), N(-1)]))'
    once = f"Act(act: {m[1].title()}), {less}"
    return [
        f'Remember(slot: "left", value: {t.value(m[2] or "X")})',
        f"If(cond: {left}, then: [Process(does: [{once}], again: {left})])",
    ]


@rule(
    r"return all creatures (blocking or blocked by|blocking|blocked by) (target creature) to their owners?'s?'? hands?"
)
def return_blockers(t: Text, m: re.Match[str]) -> list[str]:
    it = t.thing(m[2])
    ways = [
        w
        for w, said in (("BlockingWhat", "blocking"), ("BlockedByWhat", "blocked by"))
        if said in m[1]
    ]
    either = ", ".join(f"{w}({it})" for w in ways)
    return [f"Move(what: All([Type(Creature), OneOf([{either}])]), to: Hand)"]


@rule(r"~ deals damage to target spell's controller equal to that spell's mana value")
def burn_for_spell(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("target spell's controller")
    return [f"Damage(to: {who}, amount: ManaValue({who[11:-1]}))"]


@rule(r"each (player|opponent) may ([^.]+)\. Each \1 who doesn't ([^.]+)")
def who_did_or_not(t: Text, m: re.Match[str]) -> list[str]:
    """The one or the other, whether those who did are known afterwards or each does all in turn."""
    try:
        first = t.effects(f"Each {m[1]} may {m[2]}.")
        return [*first, *t.effects(f"Each {m[1]} who doesn't {m[3]}.")]
    except Refused:
        if t.targets:
            raise
        t.notes.pop("did", None)
        return t.effects(f"Each {m[1]} may {m[2]}. If they don't, that player {m[3]}.")


@rule(r"each (player|opponent) who doesn't ([^.]+)")
def who_did_not(t: Text, m: re.Match[str]) -> list[str]:
    """After "each player may ...": those who did are known."""
    if t.notes.get("did") != "yes" or f"ach {m[1]} may " not in t.cards.about or t.targets:
        raise Refused(m[0])
    kind = m[1].title()
    they = Text(t.cards, that_player="\x00", has_x=t.has_x, slots=t.slots)
    found = they.effects(f"that player {m[2]}.")
    t.slots = they.slots
    if they.targets or any("Half" in e or "\x00)" in e for e in found):
        raise Refused(m[0])
    others = f'All([{kind}, Not(Among(Slot("did")))])'
    return [e.replace("\x00", others) for e in found]


@rule(r"sacrifice (~|it) and (create that many .+)")
def gone_for_as_many(t: Text, m: re.Match[str]) -> list[str]:
    """As many as the event was: what is sacrificed is one."""
    if not t.much or m[1] == "it" and t.it != "This":
        raise Refused(m[0])
    many = t.clause(m[2])
    return [*t.clause("sacrifice ~"), *many]


@rule(
    r"the next (?:([a-z]+) )?spell you cast this turn has (cascade|convoke|affinity for artifacts|storm)"
)
def next_has(t: Text, m: re.Match[str]) -> list[str]:
    if m[2] not in ("cascade", "storm"):
        raise Refused(m[0])  # It has to be known before it is paid for.
    kind = t.noun(m[1], card=True) if m[1] else []
    what = f"what: {listing(kind)}, " if kind else ""
    return [f"NextSpell({what}does: [Gain([Keyword({m[2].title()})])])"]


@rule(
    r"[Cc]hoose (up to \w+ target cards in graveyards)\. The owners of those cards shuffle them into their libraries"
)
def owners_shuffle(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    slot = t.new_slot()
    return [
        f'Note(what: Owner({what}), slot: "{slot}")',
        f"Move(what: {what}, to: Library)",
        f'Shuffle(who: Slot("{slot}"))',
    ]


@rule(
    r"you may put it onto the battlefield( tapped)? if it's an? ([^.]+? card(?: with [^.]+?)?)\. If you don't(?: put it onto the battlefield)?, put it into your (hand|graveyard)"
)
def onto_or_into(t: Text, m: re.Match[str]) -> list[str]:
    card = known(t, "that card")
    if not card or card.many or card.zone != "Library":
        raise Refused(m[0])
    slot = t.new_slot()
    kind = kind_of(t, m[2])
    tapped = ", tapped: true" if m[1] else ""
    return [
        f'Note(what: {card.ref}, slot: "{slot}")',
        f"If(cond: Is({card.ref}, {listing(kind)}), then: [May(then: "
        f"[Move(what: {card.ref}, to: Battlefield{tapped})])])",
        f'Move(what: Those(Slot("{slot}"), [In(Library)]), to: {m[3].title()})',
    ]
