"""Players by what is so of them, "for each opponent who has less life than you", what is done to
each of several targets and their players, and what attacks "that player"."""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import MADE, NUM, Refused, Text, last_rule, listing, more, number, rule
from ..ron import Node, nodes, read, write
from ..several import THEY, everybody
from .choices_players import who_chose
from .for_each import DID, IN_TURN, THEIRS, those_done, times
from .library import Cards, Seen, first_rule, name_later
from .persons import ABOUT_THEM, as_you, they_each

# ---- "Each opponent who controls more lands than you" ----

#: What is said of one, in the singular.
SINGULAR = {
    "control": "controls", "have": "has", "do not": "does not", "don't": "doesn't", "own": "owns",
    "were": "was",
}  # fmt: skip
ZONES = r"(?:their )?(hand|graveyard)"


def who_are(t: Text, kind: str, said: str) -> list[str]:
    """What a player is like of whom this is said, in the present or of this turn."""
    if re.search(r"\b(?:as you|do(?:es)? this|than they|is their|way|if)\b", said):
        raise Refused(f"which players {said!r}")
    said = re.sub(r"^\w+(?: not)?", lambda m: SINGULAR.get(m[0], m[0]), said)
    start = {
        "opponent": ["Opponent"], "player": ["Player"], "other player": ["Player", "Not(Among(You))"],
        "other opponent": ["Opponent", f"Not(Among({who_else(t)}))"] if "other opp" in kind else [],
    }[kind]  # fmt: skip
    return [*start, *(compared(t, said) or in_the_past(said) or as_condition(t, said))]


def who_else(t: Text) -> str:
    who = deepcopy(t).player("that player")
    if not who.startswith("Triggering"):
        raise Refused("other than who")
    return who


def compared(t: Text, said: str) -> list[str] | None:
    """More or fewer than you."""
    said = re.sub(r"(than you) do$", r"\1", said)
    if m := re.fullmatch(r"has (more|less) life than you", said):
        return [f"Life({'Gt' if m[1] == 'more' else 'Lt'}, Life(You))"]
    if m := re.fullmatch(rf"has (more|fewer) cards in {ZONES} than you", said):
        zone = m[2].title()
        mine = "HandSize(You)" if zone == "Hand" else f"CardsIn({zone}, You)"
        return [f"HasCards({zone}, {'Gt' if m[1] == 'more' else 'Lt'}, {mine})"]
    many = rf"(more|fewer|at least ({NUM}) (more|fewer))"
    if m := re.fullmatch(rf"controls {many} ([^,]+?) than you", said):
        what = Text(t.cards).filters(m[4])
        if any(re.search(r"Controlled|Other", f) for f in what):
            raise Refused(said)
        yours = f"Count(All({listing([*what, 'ControlledBy(You)'])}))"
        if not m[2]:
            return [f"Controls({listing(what)}, {'Gt' if m[1] == 'more' else 'Lt'}, {yours})"]
        if m[3] == "fewer":
            raise Refused(said)
        return [f"Controls({listing(what)}, Ge, Sum([{yours}, {number(m[2])}]))"]
    return None


#: What a player did this turn, or what happened to them, and which part they had in it.
THIS_TURN = {
    "lost life": ("LosesLife(who: Players)", "Player"),
    "gained life": ("GainsLife(who: Players)", "Player"),
    "cast a spell": ("Casts(who: Players)", "Player"),
    "drew a card": ("Draws(who: Players)", "Player"),
    "discarded a card": ("Discards(who: Players)", "Player"),
    "was dealt damage": ("Damage(source: [], to: [Player])", "Other"),
    "was dealt combat damage": ("Damage(source: [], to: [Player], combat_only: true)", "Other"),
    "was dealt damage by ~": ("Damage(source: [This], to: [Player])", "Other"),
    "was dealt combat damage by ~": (
        "Damage(source: [This], to: [Player], combat_only: true)",
        "Other",
    ),
}


def in_the_past(said: str) -> list[str] | None:
    m = re.fullmatch(r"(.+) this turn", said)
    if not m or m[1] not in THIS_TURN:
        return None
    when, part = THIS_TURN[m[1]]
    return [f"Happened(when: {when}, to: {part})"]


def as_condition(t: Text, said: str) -> list[str]:
    """What can be asked about "that player" as a condition."""
    if ABOUT_THEM.search(re.sub(r"their (?:graveyard|hand)|this turn", "", said)):
        raise Refused(f"which players {said!r}")
    asked = Text(t.cards)
    asked.that_player = write(THEY)
    no = re.match(r"doesn't (control|have|own) an? ", said)
    if no:
        said = SINGULAR[no[1]] + said[no.end(1) :]
    found = read(asked.condition("that player " + said))
    assert isinstance(found, Node) and found.fields is not None
    first = found.fields[0][1]
    theirs = Node("ControlledBy", [("", THEY)])
    if found.name == "Is" and first == THEY:
        those = found.fields[1][1]
        assert isinstance(those, list)
        if no:
            those = [Node("Not", [("", x)]) for x in those]
            if len(those) != 1:
                raise Refused(f"which players {said!r}")
    elif found.name == "Exists" and isinstance(first, list) and theirs in first:
        what = [f for f in first if f != theirs]
        many = (
            [("", Node("Eq")), ("", read("N(0)"))] if no else [("", Node("Ge")), ("", read("N(1)"))]
        )
        those = [Node("Controls", [("", what), *many])]
    else:
        raise Refused(f"which players {said!r}")
    if any(n == THEY or n.name == "Other" for n in nodes(those)):
        raise Refused(f"which players {said!r}")
    return [write(x) for x in those]


KIND = r"(opponents?|players?|other players?)"


@more("each", rf"(?:of your )?{KIND} (?:who|that) (.+)")
@more("value", rf"the number of (?:your )?{KIND} (?:who|that) (.+)")
def how_many_players(t: Text, m: re.Match[str]) -> str:
    return f"Count(All({listing(who_are(t, m[1].removesuffix('s'), m[2]))}))"


@more("player", r"each (opponent|player|other player) (who .+|with .+)")
def each_like_that(t: Text, m: re.Match[str]) -> str:
    said = re.sub(r"^with ", "who has ", m[2]).removeprefix("who ")
    t.subject = f"All({listing(who_are(t, m[1], said))})"
    return t.subject


@more("target", r"target (opponent|player) who (.+)")
def target_like_that(t: Text, m: re.Match[str]) -> str:
    t.targets.append(f"(what: {listing(who_are(t, m[1], m[2]))})")
    t.players.append(True)
    return f"Target({len(t.targets) - 1})"


@last_rule(
    r"for each ((?:other )?(?:opponent|player))( who [^,.]+| with [^,.]+| you attacked this turn)?, ([^.\"]+)"
)
def for_each_of_these(t: Text, m: re.Match[str]) -> list[str]:
    """One after the other, or all at once if nothing is about "that player"."""
    if any(t.players) or re.search(r"\btarget\b", m[3]):
        raise Refused(m[0])
    if m[2] and "you attacked" in m[2]:
        kind = "Opponent" if "opponent" in m[1] else "Player"
        who = f"All([{kind}, Happened(when: Attacks(what: [ControlledBy(You)]), to: Other)])"
    elif m[2]:
        said = re.sub(r"^ with ", " who has ", m[2]).removeprefix(" who ")
        who = f"All({listing(who_are(t, m[1], said))})"
    elif m[1] == "other opponent":
        who = f"All([Opponent, Not(Among({who_else(t)}))])"
    else:
        who = {"opponent": "Opponents", "player": "Players"}.get(m[1], "")
        who = who or "All([Player, Not(Among(You))])"
    said = re.sub(r"^you (?=\w+\b)(?!may|can|don't)", "", m[3])
    one = deepcopy(t)
    one.that_player = write(THEY)
    does = one.effects(said + ".")
    if len(one.targets) > len(t.targets):
        raise Refused(m[0])
    t.slots, t.used_x = one.slots, one.used_x
    t.unclear, t.made = True, None
    if write(THEY) not in str(does):
        if re.search(rf"\b{THEIRS}\b", said):
            raise Refused(m[0])
        made = len(does) == 1 and does[0].startswith("Create(")
        out = [times(e, who) for e in does]
        if made and "slot:" in out[0]:
            t.made = "many"
        return out
    for e in does:
        node = read(e)
        if not isinstance(node, Node) or node.name not in IN_TURN | {
            "LoseLife",
            "GainLife",
            "Damage",
        }:
            raise Refused(m[0])
    return [write(e) for e in everybody(t, who, [read(e) for e in does])]


# ---- "... that's tapped and attacking that player" ----

AT = r"(that player|that opponent|the player)( or a planeswalker they control)?"


def attacking(t: Text, said: str, whom: str, or_theirs: bool) -> list[str]:
    who = deepcopy(t).player("that player" if whom == "the player" else whom)
    found = t.effects(said + ".")
    end = f"AttackingEach({who})" if or_theirs else f"Attacking(whom: {who})"
    if or_theirs or str(found).count("Attacking()") != 1:
        raise Refused(f"what attacks: {said!r}")
    return [f.replace("Attacking()", end) for f in found]


@first_rule(rf"([^\"]*\btapped and attacking) {AT}(, except [^.]+|\. .+)?")
def attacks_that_player(t: Text, m: re.Match[str]) -> list[str]:
    rest = m[4] or ""
    if re.match(r"for each (?:other )?(?:player|opponent)\b", m[1], re.I):
        raise Refused("another player for each")
    if rest.startswith(". "):
        first = attacking(t, m[1], m[2], bool(m[3]))
        then = t.effects(rest[2:].removesuffix(".") + ".")
        if MADE in str(then) and 'slot: "made"' not in str(first):
            if not first[-1].startswith("Create(") or "slot: " in first[-1]:
                raise Refused(m[0])
            first[-1] = first[-1][:-1] + ', slot: "made")'
        return [*first, *then]
    return attacking(t, m[1] + rest, m[2], bool(m[3]))


@rule(
    rf"([^\"]+)\. (?:it|that token|the token|those tokens|the tokens|they) enters? "
    rf"(tapped and attacking)(?: {AT})?"
)
def enters_attacking(t: Text, m: re.Match[str]) -> list[str]:
    """How what the sentence before says enters."""
    whom = deepcopy(t).player("that player" if m[3] == "the player" else m[3]) if m[3] else ""
    found = t.effects(m[1] + ".")
    if m[4]:
        raise Refused(m[0])
    last = read(found[-1])
    assert isinstance(last, Node)
    where = last
    if last.name in ("May", "MayPay") and isinstance(does := last.get("then"), list):
        where = does[-1]  # type: ignore[assignment]
    fight = f"Attacking({f'whom: {whom}' if whom else ''})"
    if where.name == "Create" and not where.get("combat"):
        where.set("combat", read(fight))
    elif (
        where.name == "Move" and where.get("to") == Node("Battlefield") and not where.get("combat")
    ):
        where.set("combat", read(f"Some({fight})"))
    else:
        raise Refused(m[0])
    where.set("tapped", Node("true"))
    return [*found[:-1], write(last)]


# ---- "For each opponent, tap up to one target creature that player controls and goad it" ----

A_TARGET = re.compile(
    rf"(up to one )?(target (?:non[a-z]+, )?[^,]*?) (?:{THEIRS} controls?|(from|in) {THEIRS}'s? graveyard)\b"
)


@last_rule(r"for each (opponent|player), ([^.\"]*?\btarget [^.\"]+)")
def each_with_its_player(t: Text, m: re.Match[str]) -> list[str]:
    """What is done to one target is done to each, one after the other."""
    several, text = m[1] == "opponent", m[2]
    if t.targets or len(re.findall(r"\btarget\b", text)) != 1 or not (n := A_TARGET.search(text)):
        raise Refused(m[0])
    if n[3]:
        whose = f"{n[2]} {n[3]} {'an opponent' if several else 'a player'}'s graveyard"
        whose = whose.replace("a player's graveyard", "a graveyard")
    else:
        whose = n[2] + (" an opponent controls" if several else "")
    one = deepcopy(t)
    one.unclear = False
    found = one.effects(text[: n.start()] + whose + text[n.end() :] + ".")
    if len(one.targets) != 1 or one.players[0] or re.search(r"min|max|divide", one.targets[0]):
        raise Refused(m[0])
    who = "Opponents" if several else "Players"
    least = "min: N(0), " if n[1] else ""
    t.targets.append(f"{one.targets[0][:-1]}, {least}max: N(1), each: {who})")
    t.players.append(False)
    t.slots, t.used_x, t.gone = one.slots, one.used_x, one.gone
    t.last = {"Target(0)"}
    if len(found) == 1 and not re.search(r"\b(?:May|MayPay|Choose\w*)\(", found[0]):
        return found  # A choice is made for each of them.
    for e in found:
        node = read(e)
        if not isinstance(node, Node) or re.search(r"Delayed|Reflexive", e):
            raise Refused(m[0])
        if not re.search(r"(?<!Controller\()(?<!Owner\()Target\(0\)", e):
            # "And that player gains 1 life": they do even if nothing of theirs was a target.
            raise Refused(m[0])
    does = [e.replace("Target(0)", 'Slot("one")') for e in found]
    return [f'ForEach(what: Target(0), slot: "one", do: {listing(does)})']


@more("thing", r"each of (those (?:creatures|permanents|lands|artifacts|tokens))")
def each_of_those(t: Text, m: re.Match[str]) -> str:
    return t.thing(m[1])


@more("thing", r"those (permanents|lands|artifacts|enchantments)")
def those_targets(t: Text, m: re.Match[str]) -> str:
    """The targets, if they can be called this."""
    if len(t.targets) != 1 or t.players[0] or "max" not in t.targets[0] or t.gone or t.unclear:
        raise Refused(m[0])
    if m[1] != "permanents" and f"Type({m[1][:-1].title()})" not in t.targets[0]:
        raise Refused(m[0])
    if "In(" in t.targets[0]:
        raise Refused(m[0])
    return "Target(0)"


# ---- "For each player, choose a creature card in that player's graveyard" ----


@rule(r"for each (opponent|player), (?:you )?choose an? ([a-z, ]+ card) in that player's graveyard")
def from_each_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    who = "Opponents" if m[1] == "opponent" else "Players"
    what = ["In(Graveyard)", 'OwnedBy(Slot("p"))', *t.noun(m[2].removesuffix(" card"), card=True)]
    if "picked" in t.notes or t.targets:
        raise Refused(m[0])
    t.seen = Seen(pile=Cards('Slot("chosen")', many=True, zone="Graveyard", how="chosen"), new=True)
    t.unclear = True
    return [
        f'ForEach(what: {who}, slot: "p", do: [Choose(from: {listing(what)}, slot: "theirs"), '
        'Note(what: Each([Slot("chosen"), Slot("theirs")]), slot: "chosen")])'
    ]


@more("filters", r"(.+?) except (?:creature|permanent|artifact|enchantment|land)s chosen this way")
def except_the_chosen(t: Text, m: re.Match[str], zone: str | None = None) -> list[str]:
    return t.filters(f"{m[1]} not chosen this way", zone)


# ---- Friends and foes ----


@last_rule(r"each (?:(friend|foe)|(?:player|opponent) who chose ([a-z]+)) ([^\"]+)")
def each_of_them_does(t: Text, m: re.Match[str]) -> list[str]:
    who = who_chose(t, m[1] or m[2])
    if t.targets or ". " in m[3]:
        raise Refused(m[0])
    return they_each(t, who, as_you(m[3], False, True), False)


# ---- What is said of the targets and their players ----


@more("filters", r"(.+?) with (lesser|greater) power")
def than_this(t: Text, m: re.Match[str], zone: str | None = None) -> list[str]:
    """Than the creature with the ability."""
    if t.spell or t.targets or t.it not in (None, "This"):
        raise Refused(m[0])
    return [*t.filters(m[1], zone), f"Power({'Lt' if m[2] == 'lesser' else 'Gt'}, Power(This))"]


@rule(r"those permanents' owners shuffle them into their libraries")
def owners_shuffle(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause("shuffle those permanents into their owners' libraries")


@rule(r"those players sacrifice those (permanents|creatures)")
def players_sacrifice(t: Text, m: re.Match[str]) -> list[str]:
    """Whoever controls one of them. Nobody can sacrifice what they don't control. [CR 701.21a]"""
    those = t.thing(f"those {m[1]}")
    if those != "Target(0)" or not re.search(r"each: (?:Players|Opponents)\)", t.targets[0]):
        raise Refused(m[0])
    one = 'Slot("one")'
    return [
        f'ForEach(what: {those}, slot: "one", do: [Sacrifice(who: Controller({one}), what: [Among({one})])])'
    ]


@last_rule(
    r"((?:[^.\"]+\. )*[^.\"]+)\. If (?:an? |(at least one |one or more ))([^,.]+?)( (?:you|an opponent) controlled)? "
    rf"(?:was|were) {DID} this way, (.+)"
)
def if_one_was(t: Text, m: re.Match[str]) -> list[str]:
    """ "If a creature you controlled was destroyed this way"."""
    if re.search(r"\. ", re.sub(r'"[^"]*"', "", m[6])) or re.search(r"\binstead\b", m[6]):
        raise Refused(m[0])
    kind = re.sub(r"s$", "", m[3]) if m[2] else m[3]
    found, those = those_done(t, t.effects(m[1] + "."), kind, m[5])
    if m[4]:
        whose = "You" if "you" in m[4] else "Opponents"
        those = f"Those({those}, [ControlledBy({whose})])"
    one = deepcopy(t)
    one.it = one.made = one.much = one.that_other = None
    does = one.effects(m[6].removesuffix(".") + ".")
    if len(one.targets) != len(t.targets):
        raise Refused(m[0])
    t.slots, t.unclear, t.made = one.slots, True, None
    then = f"If(cond: Compare(Count({those}), Ge, N(1)), then: {listing(does)})"
    found = name_later(found, [then])
    if any(f'slot: "{x}"' not in str(found) for x in re.findall(r'Slot\("([^"]+)"\)', those)):
        raise Refused(m[0])  # Nothing has been kept of it.
    return [*found, then]


# ---- "Tempting offer — Search your library for a land card" ----


@first_rule(
    r"[Ss]earch your library for (an? [^.]+? card) and put it onto the battlefield((?: tapped)?)\. Each opponent may "
    r"search their library for \1 and put it onto the battlefield\2\. For each opponent who searches a library "
    r"this way, search your library for \1 and put it onto the battlefield\2\. Then each player who searched a "
    r"library this way shuffles"
)
def all_may_search(t: Text, m: re.Match[str]) -> list[str]:
    """They shuffle only once, at the end."""
    if t.targets:
        raise Refused(m[0])

    def one(state: Text, who: str) -> list[str]:
        text = f"search their library for {m[1]}, put it onto the battlefield{m[2]}, then shuffle."
        said = text.replace("their", "your") if who == "You" else f"each opponent may {text}"
        state.subject = None
        found = state.effects(said)
        if (
            len(found) != 3
            or not found[0].startswith("Search(")
            or not found[2].startswith("Shuffle(")
        ):
            raise Refused(m[0])
        return found

    first = one(t, "You")
    offer = one(t, "Opponents")
    if not (who := re.search(r'optional: ("[^"]+")', offer[0])):
        raise Refused(m[0])
    again = one(t, "You")
    t.unclear = True
    return [
        *first[:2],
        *offer[:2],
        f'ForEach(what: Slot({who[1]}), slot: "they", do: {listing(again[:2])})',
        f"Shuffle(who: Each([You, Slot({who[1]})]))",
    ]


# ---- "Any target. If it's a creature, ..." ----


@more("condition", r"it's an? (creature|planeswalker|permanent)")
def it_can_be(t: Text, m: re.Match[str]) -> str:
    """The target, which could have been a player. From here on that is "it"."""
    if len(t.targets) != 1 or not re.search(
        r"AnyTarget|OneOf\(\[(?:Player|Opponent)", t.targets[0]
    ):
        raise Refused(m[0])
    t.known_as["it"] = "Target(0)"
    kind = "Not(Player)" if m[1] == "permanent" else f"Type({m[1].title()})"
    return f"Is(Target(0), [{kind}])"


@first_rule(r"([Ii]f it's a creature), ([^.]+?), and (if it would die this turn, [^.]+)")
def if_it_can_die(t: Text, m: re.Match[str]) -> list[str]:
    """A planeswalker without loyalty doesn't die: all of this is only for a creature. [CR 700.4]"""
    cond = t.condition(m[1][3:])
    does = [*t.clause(m[2]), *t.clause(m[3])]
    return [f"If(cond: {cond}, then: {listing(does)})"]


# ---- "That card", where nothing was found or moved since ----


@more("thing", r"that card|the (exiled|sacrificed|discarded|revealed) card")
def the_card(t: Text, m: re.Match[str]) -> str:
    """What was paid with, or else what the event was about, which is a card somewhere by now."""
    if t.unclear or not all(t.players):
        raise Refused(f"object {m[0]!r}")
    slot = re.fullmatch(r'Slot\("([a-z]+)"\)', t.that_other or "")
    if slot and slot[1] in t.paid_for and m[1] in (None, slot[1]):
        return slot[0]
    if m[1] in (None, "exiled") and "Triggering" in t.paid_for.get("exiled", ""):
        return 'Slot("exiled")'  # "You may exile it": it isn't in the graveyard any more.
    if m[1] or not (t.it == "Triggering" and t.moved) or t.that_other:
        raise Refused(f"object {m[0]!r}")
    return "Now(Triggering)"
