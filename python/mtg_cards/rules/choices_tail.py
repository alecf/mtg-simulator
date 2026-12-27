"""More about named mechanics: goading, face-down cards, conniving, exerting, plotting, planes, and one
of several counters."""

import re
from copy import deepcopy

from ..parse import COUNTERS, Refused, Text, listing, more, rule
from .choices_chance import reflexive

# ---- Things that only tokens and Attractions are ----


@more("filters", r"(Incubator token|Attraction)(s?)( .+)?")
def of_a_rare_kind(t: Text, m: re.Match[str]) -> list[str]:
    """No card in a deck has these subtypes. [CR 111.10i, 205.3g]"""
    noun = "token" if " " in m[1] else "permanent"
    base = t.filters(f"{noun}{m[2]}{m[3] or ''}")
    return [f'Subtype("{m[1].split()[0]}")', *base]


@rule(r"transform (target .+|up to one target .+|all .+)")
def transforms(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.27]"""
    return [f"Transform({t.thing(m[1])})"]


@rule(r"transform (an? .+ you control)")
def transform_one(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    f = t.filters(re.sub(r"^an? ", "", m[1]))
    return [f'Choose(from: {listing(f)}, slot: "{slot}")', f'Transform(Slot("{slot}"))']


# ---- Goading ----


def goaded(what: str) -> str:
    """[CR 701.15a]"""
    return f"Lasting(what: {what}, does: [Goaded], until: NextTurn(You))"


@rule(r"goad it")
def goad_the_target(t: Text, m: re.Match[str]) -> list[str]:
    """After "tap target creature": it is that one, whatever else there is."""
    objects = [i for i, player in enumerate(t.players) if not player]
    if t.gone or t.unclear or len(objects) != 1 or "max" in t.targets[objects[0]]:
        raise Refused(m[0])
    if not re.search(r"Type\(Creature\)", t.targets[objects[0]]):
        raise Refused(m[0])
    return [goaded(f"Target({objects[0]})")]


@rule(
    r"(tap|untap) (?:and goad (.+)|(up to one target [^.]+?|target [^.]+?) and goad (?:it|that creature))"
)
def tap_and_goad(t: Text, m: re.Match[str]) -> list[str]:
    [found] = t.clause(f"{m[1]} {m[2] or m[3]}")
    n = re.fullmatch(r"(?:Tap|Untap)\((.+)\)", found)
    if not n:
        raise Refused(m[0])
    return [found, goaded(n[1])]


# ---- Face down ----


@rule(
    r"(manifest dread|(?:manifest|cloak) (?:the top card of your library|a card from your hand))"
    r"(?:,? then| and) attach ~ to (?:it|that creature)"
)
def face_down(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.40a, 701.58a, 701.62a]"""
    *before, last = t.clause(m[1])
    n = re.search(r'slot: "([^"]+)"\)$', last)
    slot = n[1] if n else t.new_slot()
    if not n:
        last = f'{last[:-1]}, slot: "{slot}")'
    return [*before, last, f'Attach(what: This, to: Slot("{slot}"))']


@rule(r"it becomes an Aura with enchant creature")
def becomes_an_aura(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or "Moves(what: [This], to: Battlefield)" not in t.when:
        raise Refused(m[0])
    does = 'Subtypes(types: ["Aura"], keep: true), Gain([Enchant([Type(Creature)])])'
    return [f"Lasting(what: This, does: [{does}], until: Forever)"]


@rule(r"turn (~|it|(?:up to one )?target .+) face (down|up)")
def turns(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 708.2]"""
    return [f"TurnFace{m[2].title()}({t.thing(m[1])})"]


# ---- Conniving ----


@rule(r"you may have (it|that creature|target .+) connive")
def may_connive(t: Text, m: re.Match[str]) -> list[str]:
    return [f"May(then: {listing(t.clause(f'{m[1]} connives'))})"]


@rule(r"(.+ connives?)\. When it connives this way, (.+)")
def connived(t: Text, m: re.Match[str]) -> list[str]:
    """It connives even if it has left. [CR 603.12, 701.50c]"""
    found = t.clause(m[1])
    if len(found) != 1 or not found[0].startswith("Act(act: Connive") or t.targets:
        raise Refused(m[0])
    return [*found, f"Reflexive(body: {reflexive(t, m[2].rstrip('.'))})"]


@rule(r"(it|that creature|~) connives X, where X is (.+)")
def connives_so_much(t: Text, m: re.Match[str]) -> list[str]:
    n = t.value(m[2])
    [found] = t.clause(f"{m[1]} connives 2")
    if found.count("N(2)") != 1:
        raise Refused(m[0])
    return [found.replace("N(2)", n)]


# ---- Plotting ----


@rule(r"(exile .+)\. It becomes plotted")
def is_plotted(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 702.170c]"""
    found = t.effects(m[1] + ".")
    n = re.fullmatch(r"Move\(what: (.+), to: Exile(?:, slot: \"([\w ]+)\")?\)", found[-1])
    if not n or "Slot(" not in n[1] and "Target(" not in n[1]:
        raise Refused(m[0])
    slot = n[2] or t.new_slot()
    last = found[-1] if n[2] else f'{found[-1][:-1]}, slot: "{slot}")'
    return [*found[:-1], last, f'Act(act: BecomePlotted, what: Slot("{slot}"))']


# ---- Planes ----


@rule(r"planeswalk|chaos ensues")
def planar(t: Text, m: re.Match[str]) -> list[str]:
    """Nothing happens where there are no planes. [CR 311.7, 701.31]"""
    return [f"Act(act: {'Planeswalk' if m[0] == 'planeswalk' else 'ChaosEnsues'})"]


# ---- One more ----


@rule(r"(draw|put|create) another ([^.]+?) if ([^.]+)")
def one_more(t: Text, m: re.Match[str]) -> list[str]:
    """ "Draw another card if you've completed a dungeon"."""
    if m[1] != "draw" or m[2] != "card":
        raise Refused(m[0])
    return [f"If(cond: {t.condition(m[3])}, then: [Draw(who: You)])"]


# ---- One of several counters ----


@rule(
    rf"put your choice of an? ((?:{COUNTERS})(?:(?: counter)?, (?:an? )?(?:{COUNTERS}))*(?: counter)?,? or (?:an? )?(?:{COUNTERS})) "
    r"counter on (.+)"
)
def one_of_these(t: Text, m: re.Match[str]) -> list[str]:
    """Which one is chosen as it is put there. [CR 608.2d]"""
    kinds = re.split(r"(?: counter)?(?:,? or |, )(?:an? )?", m[1])
    if len(set(kinds)) != len(kinds):
        raise Refused(m[0])
    begun = deepcopy(t)
    [last] = t.clause(f"put a {kinds[-1]} counter on {m[2]}")
    ways = [last.replace(f'kind: "{kinds[-1]}"', f'kind: "{k}"') for k in kinds]
    if len(set(ways)) != len(kinds) or begun.targets and t.targets[: len(begun.targets)] != begun.targets:  # fmt: skip
        raise Refused(m[0])
    out = f"[{ways[-1]}]"
    for k, way in reversed([*zip(kinds, ways, strict=True)][:-1]):
        out = f'[If(cond: Chose("counter", "{k}"), then: [{way}], or_else: {out})]'
    listed = ", ".join(f'"{k}"' for k in kinds)
    return [f'ChooseWord(from: Named([{listed}]), slot: "counter")', out[1:-1]]


# ---- What was so ----


@more("condition", r"you controlled (?:that (?:permanent|creature|artifact|land)|it)")
def was_yours(t: Text, m: re.Match[str]) -> str:
    """As it was last there. [CR 608.2h]"""
    if len(t.targets) != 1 or t.players[0] or "max" in t.targets[0] or re.search(r"In\((?!Battle)", t.targets[0]):  # fmt: skip
        raise Refused(m[0])
    return "Is(Target(0), [ControlledBy(You)])"


@more("condition", r"you won")
def won_that_clash(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Does(act: Clash, who: You"):
        raise Refused(m[0])
    return "Compare(TriggeringAmount, Eq, N(1))"


# ---- Coins ----


@rule(r"each player flips a coin\. Each player whose coin comes up (heads|tails) ([^.]+)")
def everybody_flips(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 705.2]"""
    found = t.clause(f"each player {m[2]}")
    if len(found) != 1 or found[0].count("who: Players") != 1 or "do: [" in found[0]:
        raise Refused(m[0])
    who = 'Slot("flip")' if m[1] == "heads" else 'All([Player, Not(Among(Slot("flip")))])'
    return [
        'FlipCoin(who: Players, uncalled: true, slot: "flip")',
        found[0].replace("who: Players", f"who: {who}"),
    ]


@rule(r"return that spell to its owner's hand")
def take_back(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(") or t.targets or t.it not in ("Triggering", "This", None):
        raise Refused(m[0])
    return ["Move(what: Triggering, to: Hand)"]
