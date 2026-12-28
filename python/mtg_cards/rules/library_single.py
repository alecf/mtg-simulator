"""Cards between zones: more single cards, by what the engine has had words for since."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, line_rule, listing, more, rule
from .library import ANY_NUMBER, chooses, first_rule, kind_of
from .library_left import forget, slots

BURIED = "In(Graveyard), OwnedBy(You)"
INSTANT = "OneOf([Type(Instant), Type(Sorcery)])"
FELL = "Happened(when: Moves(from: Battlefield, to: Graveyard))"


def aim(t: Text, what: str, more_: str = "") -> str:
    """A target, given as filters."""
    t.targets.append(f"(what: [{what}]{more_})")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


def its_word(p: str) -> str:
    """ "Web-slinging" is `WebSlinging`."""
    return "".join(x.title() for x in p.split("-"))


# ---- Cast from a graveyard, or for less ----


def of_the_other_type(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(") or INSTANT not in t.when:
        raise Refused(m[0])
    ref = aim(t, f"{BURIED}, {INSTANT}, Not(SharesCardType(Triggering))", ", min: N(0)")
    forget(t)
    return [f"CastPaying(what: {ref})", *exiled_then(t, ref)]


def exiled_then(t: Text, ref: str, kind: str = "") -> list[str]:
    """What was cast is exiled on its way from the stack. Nothing if it wasn't cast."""
    slot = t.new_slot()
    gone = f'Replace(would: Move(what: [Among(Slot("{slot}"))], from: Stack, to: Graveyard), does: [To(zone: Exile)])'
    return [
        f'Note(what: Those(Now({ref}), [In(Stack){kind}]), slot: "{slot}")',
        f"Rules(rules: [{gone}], until: Forever)",
    ]


@first_rule(
    r"you may cast that card by paying an amount of \{E\} equal to its mana value rather than paying its mana cost"
)
def for_energy(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.thing("that card")
    forget(t)
    return [f"CastFor(what: {ref}, cost: [Energy(ManaValue(This))])"]


# ---- The next spell ----


@rule(r"as you cast spells from your hand this turn, they gain ([a-z]+)")
def as_you_cast_them(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 610.5]"""
    if m[1] not in ("cascade", "storm", "convoke", "delve", "improvise"):
        raise Refused(m[0])
    of = "Spells(cast_by: You, from: [Hand])"
    return [f"Rules(rules: [AsCast(of: {of}, gain: [Gain([Keyword({m[1].title()})])])])"]


FLASH = "AsThoughFlash(of: Next())"


@first_rule(
    r"the next (.*?)spell( of the chosen type)? you cast this turn can be cast as though it had flash"
    r"(\. That spell can't be countered\. That creature enters with an additional \+1/\+1 counter on it)?"
)
def next_with_flash(t: Text, m: re.Match[str]) -> list[str]:
    f = kind_of(t, f"{m[1]}card") if m[1] else []
    if m[2]:
        f.append('Chosen("type")')
    rules = [FLASH]
    if m[3]:
        rules += [
            'Cant(what: BeCountered([Among(Slot("it"))]))',
            'Replace(would: Enter(what: [Among(Slot("it"))]), does: [Counters(kind: "+1/+1")])',
        ]
    what = f"what: {listing(f)}, " if f else ""
    return [f"NextSpell({what}rules: {listing(rules)})"]


# ---- What is said about spells ----


@more("event", r"you cast a spell during your turn other than your first spell that turn")
def not_the_first(t: Text, m: re.Match[str]) -> str:
    t.it = "Triggering"
    t.provided += ["TurnOf(You)", "Compare(EarlierCasts(of: Triggering), Ge, N(1))"]
    return "Casts(who: You)"


ELSEWHERE = "Casts(who: You, what: [Not(CastFrom(Hand))])"


@more("each", r"spell you've cast this turn from anywhere other than your hand")
def cast_elsewhere(t: Text, m: re.Match[str]) -> str:
    return f"HowOften(when: {ELSEWHERE})"


@first_rule(
    r"you get an emblem with \"Whenever you cast a spell that targets one or more permanents, gain control of those permanents\.\""
)
def all_that_it_targets(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 114.2]"""
    those = "Those(TargetsOf(Triggering), [In(Battlefield)])"
    body = f"(effects: [Lasting(what: {those}, does: [Control(You)], until: Forever)])"
    when = "Casts(who: You, what: [Targets([In(Battlefield)])])"
    return [f"Emblem(abilities: [Triggered(when: {when}, body: {body})])"]


# ---- As one casts it ----


@line_rule(
    r"As an additional cost to cast this spell, blight X\. X can't be greater than the greatest toughness among creatures you control\.",
)
def blight_so_much(p: Parser, m: re.Match[str]) -> list[str]:
    most = "Highest(Toughness, All([Type(Creature), ControlledBy(You)]))"
    return [f"AdditionalCost([XIs(Le, {most}), Blight(count: X)])"]


@first_rule(r"you may (add [^.]+\. This mana can't be spent [^.]+)")
def may_have_mana(t: Text, m: re.Match[str]) -> list[str]:
    return [f"May(then: {listing(t.effects(f'{m[1]}.'))})"]


# ---- Libraries ----


@first_rule(
    r"put (target nonland permanent) into its owner's library just beneath the top X cards of that library"
)
def so_far_down(t: Text, m: re.Match[str]) -> list[str]:
    """On the bottom, if there are fewer. [CR 401.7]"""
    ref = t.target(m[1])
    forget(t)
    return [f"Move(what: {ref}, to: Library, beneath: {t.x()})"]


@first_rule(
    r"sacrifice X (Zombies), then reveal cards from the top of your library until you reveal a number of Zombie creature cards equal to the number of Zombies "
    r"sacrificed this way\. Put those cards onto the battlefield and the rest on the bottom of your library in a random order"
)
def new_ones_for_them(t: Text, m: re.Match[str]) -> list[str]:
    gone, pile = slots(t, 2)
    forget(t)
    n = f'Count(Slot("{gone}"))'
    kind = '[Type(Creature), Subtype("Zombie")]'
    those = f'Slot("{pile}")'
    does = [
        f'Note(what: TopUntil(what: {kind}, count: {n}), slot: "{pile}")',
        f"Reveal(what: {those})",
        f"Move(what: Those({those}, {kind}), to: Battlefield)",
        f"Move(what: Those({those}, [In(Library)]), to: Library, bottom: true, random: true)",
    ]
    return [
        f'Sacrifice(who: You, what: [Subtype("Zombie")], count: {t.x()}, slot: "{gone}")',
        f"If(cond: Compare({n}, Ge, N(1)), then: {listing(does)})",
    ]


ALL_THEIRS = "Each([All([In(Hand)]), All([])])"


@first_rule(
    r"each player shuffles all cards from their hand and all permanents they own into their library, then draws that many cards\. Each player may put any number of "
    r"land cards from their hand onto the battlefield"
)
def begin_anew(t: Text, m: re.Match[str]) -> list[str]:
    all_, who, lands = slots(t, 3)
    forget(t)
    n = f'Count(Those(Slot("{all_}"), [OwnedBy(Slot("{who}"))]))'
    f = ["In(Hand)", "OwnedBy(Players)", "Type(Land)"]
    return [
        f'Note(what: {ALL_THEIRS}, slot: "{all_}")',
        f'Move(what: Slot("{all_}"), to: Library)',
        "Shuffle(who: Players)",
        f'ForEach(what: Players, slot: "{who}", do: [Draw(who: Slot("{who}"), count: {n})])',
        chooses("Players", f, "N(0)", ANY_NUMBER, lands, False, False),
        f'Move(what: Slot("{lands}"), to: Battlefield, under: Owner)',
    ]


# ---- Graveyards ----


@first_rule(
    r"return a creature card from your graveyard to the battlefield, then return another creature card from your graveyard to your hand"
)
def one_and_then_another(t: Text, m: re.Match[str]) -> list[str]:
    one, other = slots(t, 2)
    forget(t)
    f = [BURIED, "Type(Creature)"]
    return [
        chooses("You", f, "N(1)", "N(1)", one, False, False),
        f'Move(what: Slot("{one}"), to: Battlefield)',
        chooses("You", [*f, f'Not(Among(Slot("{one}")))'], "N(1)", "N(1)", other, False, False),
        f'Move(what: Slot("{other}"), to: Hand)',
    ]


@first_rule(
    r"return up to two target creature cards each with mana value (\d) or less from your graveyard to the battlefield\. If the gift was promised, instead return up "
    r"to three target creature cards each with mana value \1 or less from your graveyard to the battlefield"
)
def three_for_a_gift(t: Text, m: re.Match[str]) -> list[str]:
    many = ', min: N(0), max: If(Paid("Gift"), N(3), N(2))'
    ref = aim(t, f"Type(Creature), {BURIED}, ManaValue(Le, N({m[1]}))", many)
    forget(t)
    return [f"Move(what: {ref}, to: Battlefield)"]


@first_rule(
    r"choose target creature card in your graveyard with mana value (\d) or less\. If this spell was cast using teamwork, instead choose target creature card in "
    r"your graveyard\. Return the chosen card to the battlefield"
)
def any_with_help(t: Text, m: re.Match[str]) -> list[str]:
    most = f'If(Paid("Teamwork"), N(1000), N({m[1]}))'
    ref = aim(t, f"Type(Creature), {BURIED}, ManaValue(Le, {most})")
    forget(t)
    return [f"Move(what: {ref}, to: Battlefield)"]
