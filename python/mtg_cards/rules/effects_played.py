"""What became of the things that were destroyed, what "you and" others gain, manifesting, and more
that is said right after something else."""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import LASTS, NUM, Refused, Text, describes, listing, more, number, rule
from ..ron import Node, read, write
from .effects_values import STATS

# ---- Destroyed this way ----

GONE = 'Slot("gone")'


def certainly(found: list[str]) -> tuple[list[str], bool]:
    """What is done, and whether it is only done if they want to."""
    if len(found) != 1 or not found[0].startswith("May("):
        return found, False
    only = read(found[0])
    assert isinstance(only, Node)
    does = only.get("then")
    if only.get("who") or only.get("or_else") or not isinstance(does, list):
        raise Refused(found[0])
    return [write(e) for e in does], True


@rule(
    r"((?:you may )?destroy (?:up to one )?(?:another )?target [^.\"]+?)"
    r"\. If (an?|that) ([a-z]+) is (destroyed|put into a graveyard) this way, (.+)"
)
def if_it_was(t: Text, m: re.Match[str]) -> list[str]:
    """ "Destroy target artifact or land. If an artifact is destroyed this way, ..."."""
    n = len(t.targets)
    found, may = certainly(t.effects(m[1] + "."))
    it = f"Target({n})"
    if len(t.targets) != n + 1 or found != [f"Destroy({it})"] or re.search(r"\. ", m[5]):
        raise Refused(m[0])
    was = [] if m[3] == "permanent" else [f"Is({it}, {listing(Text(t.cards).filters(m[3]))})"]
    if m[4] == "destroyed":
        # What is still there wasn't. [CR 701.8b]
        was.append(f"Not(Exists([Among({it})]))")
    else:
        was.append(f"Is(Now({it}), [In(Graveyard)])")
    cond = was[0] if len(was) == 1 else f"AllOf({listing(was)})"
    after = deepcopy(t)
    after.it, after.that_other, after.unclear, after.moved = it, None, False, False
    after.known_as = {**t.known_as, "it": it, f"that {m[3]}": it}
    then = after.effects(m[5].removesuffix(".") + ".")
    t.__dict__.update(after.__dict__)
    t.unclear, t.known_as = True, {}
    out = [*found, f"If(cond: {cond}, then: {listing(then)})"]
    return [f"May(then: {listing(out)})"] if may else out


BURIED = r"put into (?:a|their|their owners?'s?) graveyards? this way"


@rule(rf"((?:you may )?destroy [^.\"]+?)(?:\. |, then )([^\"]*?\b{BURIED}\b.*)")
def and_buried(t: Text, m: re.Match[str]) -> list[str]:
    """ "Destroy all creatures, then return a creature card put into a graveyard this way ..."."""
    if re.match(r"If (?:an?|that) ", m[2]):
        raise Refused(m[0])
    n = len(t.targets)
    found, may = certainly(t.effects(m[1] + "."))
    e = re.fullmatch(r"Destroy(?:ForGood)?\((.+)\)", found[-1])
    if len(found) != 1 or not e:
        raise Refused(m[0])
    after = deepcopy(t)
    after.notes["buried"] = GONE
    said = re.sub(r"^Then ", "", m[2]).removesuffix(".")
    rest = after.effects(f"{said[:1].upper()}{said[1:]}.")
    if GONE not in str(rest) or len(after.targets) != max(n, len(t.targets)):
        raise Refused(m[0])
    t.__dict__.update(after.__dict__)
    t.notes = {k: v for k, v in t.notes.items() if k != "buried"}
    out = [f'Note(what: {e[1]}, slot: "gone")', *found, *rest]
    return [f"May(then: {listing(out)})"] if may else out


def buried(t: Text, kind: str) -> str:
    """Those of them that are in a graveyard now, tokens as well until this has resolved."""
    if "buried" not in t.notes:
        raise Refused(f"{kind} put into a graveyard")
    return f"Those(Now({GONE}), {listing(['In(Graveyard)', *what_kind(t, kind)])})"


def what_kind(t: Text, kind: str) -> list[str]:
    alone = Text(t.cards)
    if kind in ("card", "cards"):
        return ["Not(Token)"]
    if n := re.fullmatch(r"(.+) cards?", kind):
        return [*alone.noun(n[1], card=True), "Not(Token)"]
    if kind in ("permanent", "permanents"):
        return []
    found = alone.filters(kind)
    if any(re.search(r"Controlled|Other|In\(", f) for f in found):
        raise Refused(kind)
    return found


@more("value", rf"the number of (.+?) (?:that were )?{BURIED}")
@more("each", rf"(.+?) (?:that was )?{BURIED}")
def how_many_buried(t: Text, m: re.Match[str]) -> str:
    return f"Count({buried(t, m[1])})"


@rule(
    rf"return (an?|each|up to (?:one|two|three)) (.*?cards?) {BURIED} to the battlefield under your control"
)
def return_buried(t: Text, m: re.Match[str]) -> list[str]:
    those, slot = buried(t, m[2]), t.new_slot()
    if m[1] == "each":
        return [f'Move(what: {those}, to: Battlefield, under: You, slot: "{slot}")']
    least = f", min: N(0), max: {number(m[1][6:])}" if m[1].startswith("up") else ""
    return [
        # They are looked for on the battlefield if no zone is named. [CR 109.2]
        f'Choose(from: [In(Graveyard), {describes(those)[1:]}{least}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Battlefield, under: You, slot: "{slot}")',
    ]


@rule(rf"for each (.+?) {BURIED}, its controller (.+)")
def each_buried(t: Text, m: re.Match[str]) -> list[str]:
    """ "Its controller creates a 3/3 green Elephant creature token"."""
    if "buried" not in t.notes:
        raise Refused(m[0])
    one = Text(t.cards, that_player='Controller(Slot("one"))', slots=t.slots)
    found = one.effects(f"That player {m[2].removesuffix('.')}.")
    if one.targets or 'Controller(Slot("one"))' not in str(found):
        raise Refused(m[0])
    t.slots, t.unclear, t.made = one.slots, True, None
    was = f'Is(Now(Slot("one")), {listing(["In(Graveyard)", *what_kind(t, m[1])])})'
    return [f'ForEach(what: {GONE}, slot: "one", do: [If(cond: {was}, then: {listing(found)})])']


# ---- All others ----


@rule(r"destroy all other ([^.\"]+)")
def but_those(t: Text, m: re.Match[str]) -> list[str]:
    """Other than the tokens that were just created."""
    if not t.made or t.targets:
        raise Refused(m[0])
    return [f"Destroy(All({listing([*t.filters(m[1]), 'Not(Among(Slot("made")))'])}))"]


# ---- You and yours ----


@rule(
    rf"((?:you|each player|players|target player|target opponent)) (?:gains?|have|has) (.+?) ({LASTS})"
)
def player_gains(t: Text, m: re.Match[str]) -> list[str]:
    """ "You gain hexproof until end of turn". [CR 702.11c]"""
    if not re.match(r"(?:hexproof|protection|shroud)\b", m[2]) or re.search(
        r"\band (?!from)", m[2]
    ):
        raise Refused(m[0])
    who = {"each player": "Players", "players": "Players"}.get(m[1]) or t.player(m[1])
    [had] = t.cards.static(f"You have {m[2]}.")
    if not had.startswith("PlayersHave(have: "):
        raise Refused(had)
    if who != "You":
        had = had.replace("PlayersHave(", f"PlayersHave(who: {who}, ", 1)
    found = t.effects(f"{m[3][:1].upper()}{m[3][1:]}, damage can't be prevented.")
    return [found[0].replace("Cant(what: PreventDamage())", had)]


@rule(rf"you and ([^.,\"]+? you control) gain ([^.]+?) ({LASTS})")
def you_and_yours(t: Text, m: re.Match[str]) -> list[str]:
    those = re.sub(r"^each (\w+)", r"\1s", m[1])
    yours = t.effects(f"You gain {m[2]} {m[3]}.")
    others = t.effects(f"{those[:1].upper()}{those[1:]} gain {m[2]} {m[3]}.")
    if "of your choice" in m[2]:
        # It is chosen once, for all of them.
        first, again = (
            re.fullmatch(r'(ChooseWord\(from: .+, slot: )"([^"]+)"\)', e[0])
            for e in (yours, others)
        )
        if not first or not again or first[1] != again[1]:
            raise Refused(m[0])
        others = [e.replace(f'"{again[2]}"', f'"{first[2]}"') for e in others[1:]]
    return [*yours, *others]


# ---- Of the same as before ----


@rule(r"attacks? (this turn|this combat) if able")
def attacks_too(t: Text, m: re.Match[str]) -> list[str]:
    """ "That token gains haste until end of turn and attacks this combat if able"."""
    if not t.same or t.same.startswith("All("):
        raise Refused(m[0])
    end = ", until: EndOfCombat" if m[1] == "this combat" else ""
    return [f"Rules(rules: [Must(what: Attack(what: {describes(t.same)}))]{end})"]


@rule(r"(~ [^.\"]+?) and doesn't untap during your next untap step")
def and_stays(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 502.3]"""
    return [
        *t.effects(m[1] + "."),
        "Rules(rules: [Cant(what: UntapInStep([This]))], until: AfterUntap(You))",
    ]


# ---- Face down ----


@rule(rf"(manifest|cloak) the top (card|{NUM} cards) of your library")
def manifests(t: Text, m: re.Match[str]) -> list[str]:
    """One at a time. [CR 701.40a, 701.40e, 701.58a]"""
    n = 1 if m[2] == "card" else int(number(m[2].split()[0])[2:-1])
    slot = t.new_slot()
    one = f"Move(what: Top(), to: Battlefield, face_down: ({m[1]}: true)"
    if n == 1:
        t.unclear = True
        return [f'{one}, slot: "{slot}")']
    return [f"{one})"] * n


# ---- Values and descriptions ----


@more("value", r"the (power|toughness|mana value) of (target [^,.\"]+)")
def of_a_target(t: Text, m: re.Match[str]) -> str:
    """ "Draw cards equal to the power of target creature you control"."""
    if t.targets:
        raise Refused(m[0])
    what = t.target(m[2])
    if t.players != [False]:
        raise Refused(m[0])
    return f"{STATS[m[1]]}({what})"


@more("filters", r"((?:[a-z-]+ )*)([A-Z][a-z]+) permanent (cards?(?: .+)?)")
def of_a_kind(t: Text, m: re.Match[str]) -> list[str]:
    """ "Dragon permanent card from your graveyard"."""
    return [*t.filters(f"{m[1]}permanent {m[3]}"), t.subtype(m[2])]


@more(
    "filters",
    r"(.+?) with (?:(equal) or )?(lesser|greater) (power|toughness|mana value)"
    r"(?P<rest> (?:in|from) (?:your|a) graveyard)?",
)
def beside_it(t: Text, m: re.Match[str]) -> list[str]:
    """Than what the ability is about: the one creature that did something."""
    if t.targets or t.unclear or t.together or t.spell or t.it not in ("This", "Triggering"):
        raise Refused(f"than which: {m[0]}")
    if t.that_other or not re.match(r"(?:Moves|Attacks|Sacrifices)\(", t.when):
        raise Refused(f"than which: {m[0]}")
    how = {"lesser": "L", "greater": "G"}[m[3]] + ("e" if m[2] else "t")
    stat = STATS[m[4]]
    return [*t.filters(m[1] + (m["rest"] or "")), f"{stat}({how}, {stat}({t.it}))"]


# ---- As it became monstrous ----


@rule(r"([^\"]*(?<![\w{])X(?![\w}])[^\"]*)")
def monstrous_x(t: Text, m: re.Match[str]) -> list[str]:
    """X is what it was as this became monstrous. [CR 701.37c]"""
    if t.when != "Does(act: Monstrosity, what: [This])" or t.has_x:
        raise Refused(m[0])
    state = deepcopy(t)
    state.has_x = True
    found = state.effects(m[1] + ".")
    if not state.used_x:
        raise Refused(m[0])
    n = len(t.targets)
    t.__dict__.update(state.__dict__)
    t.has_x, t.used_x = False, False
    t.targets = [*t.targets[:n], *(re.sub(r"\bX\b", "TriggeringAmount", x) for x in t.targets[n:])]
    return [re.sub(r"\bX\b", "TriggeringAmount", f) for f in found]


# ---- Little words ----


@rule(
    r"((?:each opponent|each player|that player|you|target player|~|it|that creature) )?also (.+)"
)
def also(t: Text, m: re.Match[str]) -> list[str]:
    """What is done besides, as if it were said by itself."""
    if re.search(r"\. |\binstead\b", m[2]) or not t.begun and not m[1]:
        raise Refused(m[0])
    return t.effects(f"{m[1] or ''}{m[2]}.")


@rule(r"return (target [^.\"]+?) from the battlefield (to [^.\"]+)")
def from_there(t: Text, m: re.Match[str]) -> list[str]:
    if "card" in m[1]:
        raise Refused(m[0])
    return t.effects(f"return {m[1]} {m[2]}.")


@rule(
    r"(create (?:a|a tapped) token that's a copy of )(an?|another) ([^,.\"]+? you control)(, except .+)?"
)
def copy_of_one(t: Text, m: re.Match[str]) -> list[str]:
    """One that is chosen as this happens. [CR 608.2d]"""
    if re.search(r"\btarget\b|\bcards?\b", m[3]):
        raise Refused(m[0])
    slot = t.new_slot()
    what = t.filters(m[3]) + (["Other"] if m[2] == "another" else [])
    if m[2] == "another" and (t.targets or not t.other_is_this()):
        raise Refused("other than which")
    state = deepcopy(t)
    state.known_as = {"that permanent": f'Slot("{slot}")'}
    made = state.effects(f"{m[1]}that permanent{m[4] or ''}.")
    t.made, t.unclear, t.slots = state.made, True, state.slots
    return [f'Choose(from: {listing(what)}, slot: "{slot}")', *made]


@rule(r"sacrifice (?:them|those \w+)( at the beginning of the next end step)?")
def sacrifice_targets(t: Text, m: re.Match[str]) -> list[str]:
    """All the targets, which are yours."""
    if (
        len(t.targets) != 1
        or t.players != [False]
        or t.unclear
        or t.made
        or not re.search(r"\bmax: ", t.targets[0])
        or "ControlledBy(You)" not in t.targets[0]
    ):
        raise Refused(m[0])
    if not m[1]:
        return ["Sacrifice(who: You, what: [Among(Target(0))], count: N(1000))"]
    return [
        'Note(what: Target(0), slot: "later")',
        "Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: "
        '[Sacrifice(who: You, what: [Among(Slot("later"))], count: N(1000))])))',
    ]


@rule(r"if (it's|that \w+ (?:is|was)) an? ((?:\w+, ){2,}or \w+), ([^.\"]+)")
def one_of_these(t: Text, m: re.Match[str]) -> list[str]:
    """ "If it's a Bird, Frog, Otter, or Rat, draw a card"."""
    first, *others = re.split(r", (?:or )?", m[2])
    conds = [
        t.condition(f"{m[1]} {'an' if w[0] in 'AEIOUaeiou' else 'a'} {w}") for w in (first, *others)
    ]
    one = re.fullmatch(r"Is\((.+), \[([^\[\]]+)\]\)", conds[0])
    if not one or not all(c.startswith(f"Is({one[1]}, [") for c in conds):
        raise Refused(m[0])
    kinds = [c[len(f"Is({one[1]}, [") : -2] for c in conds]
    then = t.effects(m[3] + ".")
    return [f"If(cond: Is({one[1]}, [OneOf({listing(kinds)})]), then: {listing(then)})"]


@rule(r"([^.,\"]+?) enter tapped this turn")
def enter_tapped_now(t: Text, m: re.Match[str]) -> list[str]:
    what = Text(t.cards).filters(m[1][:1].lower() + m[1][1:])
    return [f"Rules(rules: [Replace(would: Enter(what: {listing(what)}), does: [Tapped])])"]
