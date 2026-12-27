"""More of what an effect leaves for later, and what a permanent is as it is put onto the battlefield:
"at the beginning of that turn's end step, you lose the game", "return it ... at the beginning of
their next upkeep", "that creature is a black Zombie in addition to its other colors and types"."""

from __future__ import annotations

import re

from ..parse import MANA, Parser, Refused, Text, line_rule, listing, rule
from .library import first_rule
from .triggers_delayed import TIME, do_it_then, done, kept, time

END = "at the beginning of the next end step"


def waits(when: str, effects: list[str], more: str = "") -> str:
    return f"Delayed({more}ability: (when: {when}, body: (effects: {listing(effects)})))"


def in_slot(t: Text, effect: str, name: str = "") -> tuple[str, str]:
    """The same effect, and the slot in which it remembers what it moved."""
    if m := re.search(r', slot: "([^"]+)"\)$', effect):
        return effect, m[1]
    slot = name or t.new_slot()
    return f'{effect[:-1]}, slot: "{slot}")', slot


def moved_to(t: Text, text: str) -> tuple[list[str], str]:
    """These effects, the last of which moves something, and the slot where it is then."""
    found = t.effects(text + ".")
    if not found[-1].startswith("Move("):
        raise Refused(f"what is moved: {text!r}")
    found[-1], slot = in_slot(t, found[-1])
    return found, slot


# ---- What it is as it is put there ----


@first_rule(
    r"([^.\"]+? (?:to|onto) the battlefield[^.\"]*)\. "
    r"(?:(?:It|That (?:creature|artifact)|The creature)(?:'s| is) (an? |[a-z]+ and is an? )|"
    r"(?:They|Those creatures)(?:'re| are) )([^.\",]+?) in addition to (?:its|their) other "
    r"(types|creature types|colors and types)(?:( and has no abilities)|( and they gain [a-z ]+))?"
)
def put_there_as(t: Text, m: re.Match[str]) -> list[str]:
    """It is that as it enters. [CR 611.2e]"""
    if re.search(r"\b(?:as long as|until|if)\b", m[3]):
        raise Refused(m[0])
    kind = f"{m[2]}{m[3]}" if m[2] else "a " + re.sub(r"s\b(?!.*s\b)", "", m[3])
    # What it gains it gains afterwards.
    gained = f" They {m[6].removeprefix(' and they ')}." if m[6] else ""
    found = t.effects(f"{m[1]}.{gained}")
    return being_that(t, found, f"{kind} in addition to its other {m[4]}", bool(m[5]))


@first_rule(
    r"([^.\"]+? (?:to|onto) the battlefield[^.\"]*\.(?: Put an? \w+ counter on it\.)?) "
    r"It's (an? [A-Z][a-z]+(?: [A-Z][a-z]+)*(?: in addition to its other types)?)"
)
def put_there_with(t: Text, m: re.Match[str]) -> list[str]:
    """The same, where it is only that, or gets a counter first."""
    return being_that(t, t.effects(m[1]), m[2])


def being_that(t: Text, found: list[str], kind: str, bare: bool = False) -> list[str]:
    """These effects, of which one puts something onto the battlefield, that is this there."""
    at = [i for i, f in enumerate(found) if "to: Battlefield" in f]
    whole = found[at[0]] if len(at) == 1 else ""
    if whole.count("Move(") != 1 or whole.count("to: Battlefield") != 1 or "being:" in whole:
        raise Refused(f"what is put onto the battlefield as {kind!r}")
    became = Text(t.cards).effects(f"~ becomes {kind}.")
    does = re.fullmatch(r"Lasting\(what: This, does: (\[.+\]), until: Forever\)", became[0])
    if len(became) != 1 or not does or re.search(r"\bThis\b", does[1]):
        raise Refused(f"what it is: {kind!r}")
    being = f"{does[1][:-1]}, LoseAbilities]" if bare else does[1]
    found[at[0]] = whole.replace("to: Battlefield", f"to: Battlefield, being: {being}")
    return found


# ---- Back at some time ----

BACK = r"return that card to the battlefield under its owner's control"


@first_rule(
    rf"(exile (?:up to one )?(?:other )?target [^.]+)\. At ({TIME}), {BACK}\. "
    r"If it entered under your control, ([^.\"]+)"
)
def back_and_yours(t: Text, m: re.Match[str]) -> list[str]:
    found, slot = moved_to(t, m[1])
    when = time(t, m[2])
    u = Text(t.cards, slots=t.slots)
    more = u.effects(m[3] + ".")
    if u.targets:
        raise Refused(m[0])
    t.slots = u.slots
    back = t.new_slot()
    done(t)
    return [
        *found,
        waits(
            when,
            [
                f'Move(what: Slot("{slot}"), to: Battlefield, under: Owner, slot: "{back}")',
                f'If(cond: Is(Slot("{back}"), [ControlledBy(You)]), then: {listing(more)})',
            ],
        ),
    ]


@first_rule(
    rf"(exile (?:up to one )?(?:other )?target [^.]+)\. At ({TIME}), you may pay ({MANA})\. If you don't, {BACK}"
)
def back_unless_paid(t: Text, m: re.Match[str]) -> list[str]:
    found, slot = moved_to(t, m[1])
    when = time(t, m[2])
    done(t)
    back = f'Move(what: Slot("{slot}"), to: Battlefield, under: Owner)'
    return [*found, waits(when, [f'MayPay(cost: [Mana("{m[3]}")], or_else: [{back}])'])]


@first_rule(
    rf"(exile (?:up to one )?(?:other )?target [^.]+)\. {BACK.capitalize()} at the beginning of that player's next end step"
)
def back_at_owners(t: Text, m: re.Match[str]) -> list[str]:
    """ "That player" is its owner."""
    found, slot = moved_to(t, m[1])
    done(t)
    back = f'Move(what: Slot("{slot}"), to: Battlefield, under: Owner)'
    return [*found, waits(f'Step(step: End, whose: Owner(Slot("{slot}")))', [back])]


@first_rule(
    r"(return it to the battlefield (?:tapped )?under its owner's control) at the beginning of their next (upkeep|end step)"
)
def back_at_their(t: Text, m: re.Match[str]) -> list[str]:
    found = t.effects(m[1] + ".")
    who = re.search(r"what: (Now\(\w+\)|\w+(?:\(\"[^\"]+\"\))?),", found[0])
    if len(found) != 1 or not who:
        raise Refused(m[0])
    step = "Upkeep" if m[2] == "upkeep" else "End"
    notes, (when, body) = kept(t, f"Step(step: {step}, whose: Owner({who[1]}))", found[0])
    done(t)
    return [*notes, waits(when, [body])]


@first_rule(
    rf"(you may return (?:it|that card) to the battlefield) ({END}) if ~ is still on the battlefield"
)
def back_if_still_there(t: Text, m: re.Match[str]) -> list[str]:
    """That is asked then, about this same permanent. [CR 400.7]"""
    notes, (body,) = kept(t, listing(t.effects(m[1] + ".")))
    done(t)
    then = f"If(cond: Exists([This]), then: {body})"
    return [*notes, waits("Step(step: End, whose: Players)", [then])]


@first_rule(rf"return it to the battlefield attached to you {END}")
def back_on_you(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 303.4i]"""
    notes, (what,) = kept(t, t.moving("it"))
    done(t)
    body = f"Move(what: {what}, to: Battlefield, attached: You)"
    return [*notes, waits("Step(step: End, whose: Players)", [body])]


@line_rule(
    r"Whenever a creature dies, if another creature is on the battlefield, return the first card (.+)"
)
def the_first_card(p: Parser, m: re.Match[str]) -> list[str]:
    """The one that died isn't there any more."""
    said = f"Whenever a creature dies, if there is a creature on the battlefield, return it {m[1]}"
    return [Text(p).trigger(said)]


rule(rf"(return [^.]+?) at ({TIME})(\. That creature is [^.\"]+ in addition to its other [a-z ]+)")(
    do_it_then
)


# ---- Sacrificed, exiled, or drawn for later ----


@first_rule(rf"(.+)\. (Sacrifice the creature|Its controller sacrifices it) ({END})")
def sacrificed_then(t: Text, m: re.Match[str]) -> list[str]:
    """By you, or by whoever controls it then."""
    found = t.effects(f"{m[1]}. Sacrifice that creature {m[3]}.")
    if m[2][0] == "I":
        late, n = re.subn(
            r"Sacrifice\(who: You, what: \[Among\((Slot\(\"[^\"]+\"\))\)\]\)",
            r"Sacrifice(who: Controller(\1), what: [Among(\1)])",
            found[-1],
        )
        if n != 1:
            raise Refused(m[0])
        found[-1] = late
    done(t)
    return found


@first_rule(
    rf"(return (?:X|any number of) target [^.]+ to the battlefield)\. Sacrifice (?:those creatures|them) at ({TIME})"
)
def sacrifice_those(t: Text, m: re.Match[str]) -> list[str]:
    found, slot = moved_to(t, m[1])
    when = time(t, m[2])
    done(t)
    return [*found, waits(when, [all_sacrificed(slot)])]


def all_sacrificed(slot: str) -> str:
    return f'Sacrifice(who: You, what: [Among(Slot("{slot}"))], count: N(1000))'


@first_rule(
    rf"(any number of target [^.]+ you control become [^.\"]+)\. Sacrifice them at ({TIME})"
)
def changed_and_sacrificed(t: Text, m: re.Match[str]) -> list[str]:
    found = t.effects(m[1] + ".")
    if len(t.targets) != 1:
        raise Refused(m[0])
    when, slot = time(t, m[2]), t.new_slot()
    done(t)
    return [*found, f'Note(what: Target(0), slot: "{slot}")', waits(when, [all_sacrificed(slot)])]


@first_rule(
    rf"you may (create a token that's a copy of [^.\"]+)\. (Exile|Sacrifice) (?:that token|it) at ({TIME})"
)
def may_make_for_a_time(t: Text, m: re.Match[str]) -> list[str]:
    found = t.effects(m[1] + ".")
    if len(found) != 1 or not found[0].startswith("Create(token: "):
        raise Refused(m[0])
    found[0], slot = in_slot(t, found[0])
    when = time(t, m[3])
    done(t)
    one = f'Slot("{slot}")'
    gone = (
        f"Move(what: {one}, to: Exile)"
        if m[2] == "Exile"
        else f"Sacrifice(who: You, what: [Among({one})])"
    )
    return [f"May(then: {listing([found[0], waits(when, [gone])])})"]


@first_rule(
    r"(create a token that's a copy of [^.\"]+)\. It gains ([a-z ]+) and (\"[^\"]+\")"
    rf"(?: Sacrifice it at ({TIME}))?"
)
def copy_that_gains(t: Text, m: re.Match[str]) -> list[str]:
    found = t.effects(f"{m[1]}. That token gains {m[2]} and {m[3]}")
    if len(found) != 2 or not (made := re.search(r'slot: "([^"]+)"\)$', found[0])):
        raise Refused(m[0])
    if m[4]:
        body = f'Sacrifice(who: You, what: [Among(Slot("{made[1]}"))])'
        found.append(waits(time(t, m[4]), [body]))
    done(t)
    return found


@first_rule(r"at the beginning of the next main phase this turn, (.+)")
def next_main_phase(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 505.1]"""
    u = Text(t.cards, slots=t.slots)
    body = u.body(m[1].rstrip(".") + ".")
    t.slots = u.slots
    done(t)
    return [
        f"Delayed(this_turn: true, next: true, ability: (when: {time(t, 'the next main phase this turn')}, body: {body}))"
    ]


@first_rule(r"draw a card for each (player|opponent) who was dealt combat damage this turn")
def draw_for_each_hurt(t: Text, m: re.Match[str]) -> list[str]:
    who = "Player" if m[1] == "player" else "Opponent"
    hurt = f"Happened(when: Damage(source: [], to: [{who}], combat_only: true), to: Player)"
    return [f"Draw(who: You, count: Count(All([{who}, {hurt}])))"]


@first_rule(
    r"each player exiles all cards from their hand face down and draws (\w+) cards\. "
    r"At the beginning of the next end step, each player discards their hand and returns to their hand each card they exiled this way"
)
def jar(t: Text, m: re.Match[str]) -> list[str]:
    found = t.effects(f"each player exiles all cards from their hand face down and draws {m[1]} cards.")  # fmt: skip
    at = [i for i, f in enumerate(found) if f.startswith("Move(") and "to: Exile" in f]
    if len(at) != 1:
        raise Refused(m[0])
    found[at[0]], slot = in_slot(t, found[at[0]])
    done(t)
    then = [
        "Discard(who: Players, these: All([In(Hand)]))",
        f'Move(what: Slot("{slot}"), to: Hand)',
    ]
    return [*found, waits("Step(step: End, whose: Players)", then)]


# ---- What dies this way ----


@first_rule(r"(destroy target creature(?: with [^.]+)?)\. If that creature dies this way, (.+)")
def if_it_dies(t: Text, m: re.Match[str]) -> list[str]:
    """It was destroyed, and nothing put it anywhere else. [CR 700.4]"""
    found = t.effects(m[1] + ".")
    if len(t.targets) != 1:
        raise Refused(m[0])
    then = m[2].rstrip(".")
    if not re.search(r"\bpower\b.*\bpower\b", then):
        then = re.sub(r"\bthe creature's (power|toughness|controller)", r"that creature's \1", then)
    more = t.effects(then + ".")
    if len(t.targets) != 1:
        raise Refused(m[0])
    return [
        *found,
        f"If(cond: Is(Now(Target(0)), [In(Graveyard)]), then: {listing(more)})",
    ]


@first_rule(
    r"create (an? [^.\"]+ creature token)\. Its power is equal to that creature's power and its toughness is equal to "
    r"that creature's toughness"
)
def token_as_big(t: Text, m: re.Match[str]) -> list[str]:
    of = t.pronoun("that creature")
    made = Text(t.cards).effects(f"create {re.sub('^an? ', 'a 0/0 ', m[1])}.")
    if len(made) != 1 or made[0].count("power: N(0), toughness: N(0)") != 1:
        raise Refused(m[0])
    size = f"power: Power({of}), toughness: Toughness({of})"
    return [made[0].replace("power: N(0), toughness: N(0)", size)]
