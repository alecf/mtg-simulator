"""Objects that are chosen without being targets, one or more for each player, players who are chosen,
also at random, words and numbers that players choose, and what happens to what was chosen or not."""

import re
from copy import deepcopy

from ..parse import AFTER, NUM, Refused, Text, about_it, listing, more, number, rule

#: Where the rules here keep what was chosen, and the players that something was chosen for.
CHOSEN = 'Slot("chosen")'
EACH = 'Slot("p")'
SEVERAL = rf"up to {NUM}|{NUM}|any number of"

#: Abilities that can be chosen from.
GAINED = ("flying", "first strike", "double strike", "deathtouch", "haste", "hexproof", "indestructible",
          "lifelink", "menace", "reach", "trample", "vigilance", "shroud", "fear", "intimidate")  # fmt: skip

# ---- Objects ----


def how_many(said: str, random: bool) -> tuple[str, bool]:
    """The numbers of `Choose`, and whether it can be several."""
    if said in ("a", "an", "one"):
        return "", False
    if said == "any number of":
        if random:
            raise Refused("any number at random")
        return "min: N(0), max: N(1000), ", True
    n = number(said.removeprefix("up to "))
    if said.startswith("up to "):
        return "min: N(0), " + ("" if n == "N(1)" else f"max: {n}, "), n != "N(1)"
    return f"min: {n}, max: {n}, ", n != "N(1)"


def singular(what: str) -> str:
    return re.sub(
        r"\b(creature|permanent|land|artifact|enchantment|planeswalker|token)s\b", r"\1", what
    )


def pick(t: Text, said: str, what: str, whose: str = "", who: str = "You") -> tuple[str, str]:
    """`Choose` for something on the battlefield, and what kind of thing it is."""
    if "picked" in t.notes or re.search(r"\b(?:target|cards?|spells?|that|this way|them|those|hand|graveyard)\b", what):  # fmt: skip
        raise Refused(f"choose {what!r}")
    random = " at random" in what
    what = singular(what.replace(" at random", "")).removeprefix("other ")
    if re.search(r"\b(?:different|total|same)\b", what):
        raise Refused(f"choose {what!r}")
    n, several = how_many(said, random)
    most = GREATEST.fullmatch(what)
    if most:
        what = most[1]
    found = t.filters(what)
    if not re.search(r"Type\(|Permanent|Token|Subtype\(", str(found)):
        raise Refused(f"choose {what!r}")
    by = "" if who == "You" else f"who: {who}, "
    mine = [f"ControlledBy({whose})"] if whose else []
    if most:
        # Among those that the same player controls.
        if not whose or random:
            raise Refused(f"choose {what!r}")
        stat = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}[most[2]]
        among = f"All({listing([*t.filters(singular(most[3])), *mine])})"
        found = [*found, f"{stat}(Ge, Highest({stat}, {among}))"]
    t.notes |= {"picked": what, "picked many": "yes" if several else ""}
    chance = "random: true, " if random else ""
    return f"Choose({by}from: {listing([*found, *mine])}, {n}{chance}", what


GREATEST = re.compile(
    r"(.+?) with the greatest (power|toughness|mana value) among (.+?)(?: they control| that player controls)?"
)


def from_you(does: str) -> list[str]:
    """ "Starting with you, each player": in turn order from there, whoever's turn it is."""
    others = 'ForEach(what: Those(Players, [Player, Not(Among(You))]), slot: "p", after_you: true'
    return [f'ForEach(what: You, slot: "p", do: [{does}])', f"{others}, do: [{does}])"]


#: How each player pays into "the total amount of mana paid this way".
PAYS_IN = (
    f'MayPay(who: {EACH}, cost: [Mana("{{X}}")], choose_x: true, '
    'then: [Remember(slot: "paid", value: Sum([Stored("paid"), X]))])'
)


def for_each(who: str, choose: str) -> str:
    """Each of these players' things are chosen, one player after the other. [CR 101.4]"""
    return f'ForEach(what: {who}, slot: "p", do: [{keeps(choose)}])'


def keeps(choose: str) -> str:
    return f'{choose}slot: "theirs"), Note(what: Each([{CHOSEN}, Slot("theirs")]), slot: "chosen")'


def for_each_said(said: str, who: str, choose: str) -> list[str]:
    """The same, for "each player" or "starting with you, each player"."""
    return from_you(keeps(choose)) if said.startswith("starting") else [for_each(who, choose)]


WHAT = r"[^.,]+?"


@rule(rf"(?:you )?(may )?choose (an?|{SEVERAL}) ({WHAT})")
def choose_one(t: Text, m: re.Match[str]) -> list[str]:
    said = m[2]
    if m[1]:
        if m[2] not in ("a", "an"):
            raise Refused(m[0])
        said = "up to one"
    choose, _ = pick(t, said, m[3])
    # From here on it is what was chosen.
    t.it, t.moved, t.unclear = CHOSEN, False, False
    if t.targets:
        t.unclear = True
    return [f'{choose}slot: "chosen")']


@rule(
    rf"((?:starting with you, )?each player|each opponent|target opponent|target player|that player|defending player) "
    rf"chooses (an?|{SEVERAL}) ({WHAT}) (?:they control|that player controls)"
    r"((?:, then |\. Then each player |\. Then each opponent |\. Then that player )sacrifices (?:the rest|all other (.+?) they control))?"
)
def they_choose(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1].removeprefix("starting with you, "))
    if m[4] and " Then " in m[4] and not m[1].endswith(m[4].split()[3]):
        raise Refused(m[0])
    choose, what = pick(t, m[2], m[3], EACH, EACH)
    t.notes["picked many"] = t.notes["picked many"] or ("yes" if "each" in m[1] else "")
    t.notes["picked for"] = who
    out = for_each_said(m[1], who, choose)
    if m[4]:
        rest = t.filters(singular(m[5]) if m[5] else what)
        out.append(
            f"Sacrifice(who: {who}, what: {listing([*rest, f'Not(Among({CHOSEN}))'])}, count: N(1000))"
        )
    if t.targets or "each" in m[1]:
        t.unclear = True
    else:
        t.it = CHOSEN
    return out


@rule(
    rf"((?:starting with you, )?each player|each opponent) (may choose|chooses) (an?|{SEVERAL}) ({WHAT})"
)
def they_choose_any(t: Text, m: re.Match[str]) -> list[str]:
    """What needn't be theirs, or the greatest of theirs."""
    theirs = EACH if (best := GREATEST.fullmatch(m[4])) else ""
    if re.search(r"\b(?:they|that player) controls?$", m[4]) and not best:
        raise Refused(m[0])
    if m[2] == "may choose" and m[3] not in ("a", "an"):
        raise Refused(m[0])
    who = t.player(m[1].removeprefix("starting with you, "))
    choose, _ = pick(t, "up to one" if "may" in m[2] else m[3], m[4], theirs, EACH)
    t.notes |= {"picked many": "yes", "picked for": who}
    t.unclear = True
    return for_each_said(m[1], who, choose)


@rule(rf"(an opponent|target opponent|target player|that player|defending player) chooses (an?|{SEVERAL}) ({WHAT}) you control")  # fmt: skip
def they_choose_yours(t: Text, m: re.Match[str]) -> list[str]:
    out = []
    if m[1] == "an opponent":
        out, who = ['Choose(from: [Opponent], slot: "opponent")'], 'Slot("opponent")'
    else:
        who = t.player(m[1])
    choose, _ = pick(t, m[2], m[3] + " you control", "", who)
    t.it, t.moved, t.unclear = CHOSEN, False, bool(t.targets and not all(t.players))
    return [*out, f'{choose}slot: "chosen")']


@rule(rf"for each (opponent|player), (?:you )?choose (an?|{SEVERAL}) ({WHAT}) that player controls")
def choose_for_each(t: Text, m: re.Match[str]) -> list[str]:
    choose, _ = pick(t, m[2], m[3], EACH)
    who = "Opponents" if m[1] == "opponent" else "Players"
    t.notes |= {"picked many": "yes", "picked for": who}
    t.unclear = True
    return [for_each(who, choose)]


def the_picked(t: Text, noun: str, several: bool) -> str:
    """What was chosen, if it can be called this, one or several."""
    kinds = r"(?:permanent)" if noun == "permanent" else rf"\b{re.escape(noun)}\b"
    if "picked" not in t.notes or bool(t.notes["picked many"]) != several:
        raise Refused(f"which {noun}")
    if noun != "permanent" and not re.search(kinds, t.notes["picked"]):
        raise Refused(f"which {noun}")
    return CHOSEN


NOUN = "creature|permanent|artifact|enchantment|land|planeswalker|token"


@more("thing", rf"(?:each of )?(?:the chosen |those |that )({NOUN})(s)?")
@more("thing", rf"the ({NOUN})(s)? chosen this way")
@more("thing", rf"each ({NOUN})(s)? chosen this way")
def those_picked(t: Text, m: re.Match[str]) -> str:
    several = bool(m[2]) or m[0].startswith("each ")
    if m[0].startswith("that ") and t.targets:
        raise Refused(m[0])
    return the_picked(t, m[1], several)


@more("each", rf"({NOUN}) chosen this way")
def each_picked(t: Text, m: re.Match[str]) -> str:
    return f"Count({the_picked(t, m[1], True)})"


@more("thing", r"them|each of them")
def them_picked(t: Text, m: re.Match[str]) -> str:
    if t.targets or t.group or not t.notes.get("picked many") or "Slot(" not in str(t.last):
        raise Refused(m[0])
    return CHOSEN


@more("thing", r"the rest|the others")
def the_rest(t: Text, m: re.Match[str]) -> str:
    """The others that could have been chosen."""
    if "picked" not in t.notes or t.targets or "you control" in t.notes["picked"]:
        raise Refused(m[0])
    return f"All({listing([*t.filters(t.notes['picked']), f'Not(Among({CHOSEN}))'])})"


@more("filters", rf"(?:all )?other ({NOUN})s?")
@more(
    "filters",
    rf"(.*?\b(?:{NOUN})s?) (?:not chosen this way|that weren't chosen this way|that wasn't chosen this way)",
)
@more("filters", rf"(.*?\b(?:{NOUN})s?) other than the chosen (?:{NOUN})s?")
def not_picked(t: Text, m: re.Match[str], zone: str | None = None) -> list[str]:
    if "picked" not in t.notes or zone == "card" or t.targets:
        raise Refused(m[0])
    if m[0].startswith(("other", "all")) and t.it != CHOSEN:
        raise Refused(m[0])
    return [*t.filters(m[1]), f"Not(Among({CHOSEN}))"]


@rule(r"(destroy|exile) one of (?:them|those \w+)(?: chosen)? at random")
def one_of_them(t: Text, m: re.Match[str]) -> list[str]:
    if not t.notes.get("picked many"):
        raise Refused(m[0])
    t.unclear = True
    one = 'Slot("one of them")'
    return [
        f'Choose(from: [Among({CHOSEN})], random: true, slot: "one of them")',
        f"Destroy({one})" if m[1] == "destroy" else f"Move(what: {one}, to: Exile)",
    ]


KINDS = "an? \\w+(?:, an? \\w+)*,? and an? \\w+"


@rule(
    rf"for each player, you choose from among the ([a-z ]+) that player controls ({KINDS})\. "
    r"Then each player sacrifices all other (.+?) they control"
)
def one_of_each_kind(t: Text, m: re.Match[str]) -> list[str]:
    """One permanent can be chosen for several of its types."""
    among = t.filters(singular(m[1]))
    out = []
    for i, kind in enumerate(re.split(r",? and an? |, an? ", re.sub(r"^an? ", "", m[2])), 1):
        what = [*among, *t.filters(kind), f"ControlledBy({EACH})"]
        out.append(f'Choose(from: {listing(what)}, slot: "kept {i}")')
    kept = ", ".join(f'Slot("kept {i}")' for i in range(1, len(out) + 1))
    noted = f'Note(what: Each([{CHOSEN}, {kept}]), slot: "chosen")'
    rest = [*t.filters(singular(m[3])), f"Not(Among({CHOSEN}))"]
    t.unclear = True
    return [
        f'ForEach(what: Players, slot: "p", do: {listing([*out, noted])})',
        f"Sacrifice(who: Players, what: {listing(rest)}, count: N(1000))",
    ]


@rule(
    r"for each (?:of (?:them|those \w+)|(?:\w+) chosen this way|chosen \w+), "
    r"(?:you )?(create an? .+)"
)
def for_each_picked(t: Text, m: re.Match[str]) -> list[str]:
    """What is done for each of the targets, or of what was chosen."""
    if t.targets:
        if len(t.targets) != 1 or t.players[0] or t.gone or t.group or "max" not in t.targets[0]:
            raise Refused(m[0])
        what = "Target(0)"
    elif t.notes.get("picked many"):
        what = CHOSEN
    else:
        raise Refused(m[0])
    own = deepcopy(t)
    own.it, own.targets, own.players, own.unclear, own.moved = 'Slot("one")', [], [], False, False
    own.notes, own.last, own.group = {}, None, None
    found = own.effects(m[1] + ".")
    if own.targets or len(found) != 1 or t.used_x != own.used_x:
        raise Refused(m[0])
    # All of them are made at once: a copy of each, or as many as there are.
    copies = 'Create(token: CopyOf(of: Slot("one")'
    if found[0].startswith(copies) and found[0].count("Slot(") == 1:
        out = found[0].replace('Slot("one")', what)
    elif found[0].startswith("Create(token: ") and "Slot(" not in found[0]:
        out = found[0].replace("Create(", f"Create(count: Count({what}), ", 1)
    else:
        raise Refused(m[0])
    t.unclear = True
    return [f'{out[:-1]}, slot: "made")']


@rule(
    r"for each opponent, (?:you )?create an? ([^.]+? creature token(?: with [^.]+?)?) that's tapped and attacking "
    r"that player or a planeswalker they control"
)
def attack_each(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(f"create a {m[1]}")
    if len(found) != 1 or not found[0].startswith("Create(token: "):
        raise Refused(m[0])
    t.unclear = True
    return [f"{found[0][:-1]}, tapped: true, combat: AttackingEach(Opponents))"]


@rule(r"(?:exile|sacrifice) (?:those tokens|them) at the beginning of the next end step")
def tokens_leave(t: Text, m: re.Match[str]) -> list[str]:
    if t.made != "many":
        raise Refused(m[0])
    return [about_it(t, m[0], "made")]


# ---- Players ----


#: What several players do at once if they are its `who`.
AT_ONCE = r"(?:Draw|Create|Mill|GainLife|LoseLife|Discard|Sacrifice)\("


def together(t: Text, who: str, does: str) -> list[str]:
    """What all of these players do, at the same time."""
    own = deepcopy(t)
    own.that_player, own.notes, own.subject = 'Slot("those")', {}, None
    own.targets, own.players = [], []
    found = own.effects(f"that player {does}.")
    for f in found:
        if (
            own.targets
            or not re.match(AT_ONCE + r'who: Slot\("those"\)', f)
            or f.count("those") != 1
        ):
            raise Refused(does)
    t.used_x |= own.used_x
    t.unclear = True
    return [f.replace('Slot("those")', who) for f in found]


THIRD = {"draw": "draws", "create": "creates", "gain": "gains", "lose": "loses", "mill": "mills",
         "discard": "discards", "sacrifice": "sacrifices"}  # fmt: skip


@rule(
    rf"you and (that player|target opponent|target player|defending player) each ({'|'.join(THIRD)}) (.+)"
)
def you_and_they(t: Text, m: re.Match[str]) -> list[str]:
    rest = re.sub(rf"(?:(?<=, then )|(?<= and ))({'|'.join(THIRD)})\b", lambda v: THIRD[v[1]], m[3])
    who = f"Each([You, {t.player(m[1])}])"
    return together(t, who, f"{THIRD[m[2]]} {rest}")


@rule(r"choose a (second|third) player to (.+)")
def another_player(t: Text, m: re.Match[str]) -> list[str]:
    """Somebody who wasn't chosen before."""
    before = int(t.notes.get("player picked", "0"))
    if before != ("second", "third").index(m[1]) + 1:
        raise Refused(m[0])
    slots = ["player", "player 2", "player 3"]
    others = ", ".join(f'Not(Among(Slot("{s}")))' for s in slots[:before])
    verb, _, rest = m[2].partition(" ")
    if verb not in THIRD:
        raise Refused(m[0])
    does = together(t, f'Slot("{slots[before]}")', f"{THIRD[verb]} {rest}")
    t.notes["player picked"] = str(before + 1)
    t.that_player = None
    return [f'Choose(from: [Player, {others}], slot: "{slots[before]}")', *does]


# What every player chooses a word for.


@rule(
    r"each player chooses a creature type\. Each player returns all creature cards of a type chosen this way "
    r"from their graveyard to the battlefield"
)
def all_of_these_types(t: Text, m: re.Match[str]) -> list[str]:
    """Of any of the types, whoever chose it. Everybody returns their own [CR 110.2a]."""
    return [
        'ForEach(what: Players, slot: "p", do: [ChooseWord(who: Slot("p"), from: Any(CreatureType), slot: "type"), '
        f'Note(what: Each([{CHOSEN}, All([Type(Creature), In(Graveyard), Chosen("type")])]), slot: "chosen")])',
        f"Move(what: {CHOSEN}, to: Battlefield, under: Owner)",
    ]


@rule(
    r"each player chooses a color\. Then exile each permanent unless it's colorless or it's only the color its "
    r"controller chose"
)
def only_this_color(t: Text, m: re.Match[str]) -> list[str]:
    of_it = 'AllOf([Chosen("color"), Not(Multicolored)])'
    return [
        'ForEach(what: Players, slot: "p", do: [ChooseWord(who: Slot("p"), from: Any(Color), slot: "color"), '
        f"Note(what: Each([{CHOSEN}, All([ControlledBy({EACH}), Not(Colorless), Not({of_it})])]), "
        'slot: "chosen")])',
        f"Move(what: {CHOSEN}, to: Exile)",
    ]


@rule(
    rf"choose ((?:{'|'.join(GAINED)})(?:, (?:{'|'.join(GAINED)}))*,? or (?:{'|'.join(GAINED)}))\. "
    r"([^.]+?) gains? that ability( [^.]+)?"
)
def one_of_these_abilities(t: Text, m: re.Match[str]) -> list[str]:
    words = re.split(r",? or |, ", m[1])
    out = []
    for word in words:
        own = deepcopy(t)
        several = "gain" if re.search(r" gain that ability", m[0]) else "gains"
        found = own.effects(f"{m[2]} {several} {word}{m[3] or ''}.")
        if own.targets != t.targets:
            raise Refused(m[0])
        out.append(f'If(cond: Chose("ability", "{word}"), then: {listing(found)})')
    listed = ", ".join(f'"{w}"' for w in words)
    return [f'ChooseWord(from: Named([{listed}]), slot: "ability")', *out]


# Players who are chosen.


@rule(r"(?:you )?choose (an opponent|a player|another player)( at random)?")
def choose_player(t: Text, m: re.Match[str]) -> list[str]:
    """In another sentence or paragraph it can be somebody else, or the same player."""
    before = int(t.notes.get("player picked", "0"))
    if any(t.players) or t.that_player not in (None, 'Slot("player")') or before > 1:
        raise Refused(m[0])
    slot = "player 2" if before else "player"
    t.that_player = f'Slot("{slot}")'
    t.notes["player picked"] = str(before + 1)
    kind = {"a": "Player", "an": "Opponent", "another": "Player, Not(Among(You))"}[m[1].split()[0]]
    return [f'Choose(from: [{kind}], {"random: true, " if m[2] else ""}slot: "{slot}")']


@more("player", r"the chosen player|(?:the )?chosen opponent")
def the_player(t: Text, m: re.Match[str]) -> str:
    if t.notes.get("player picked") != "1":
        raise Refused(m[0])
    return 'Slot("player")'


@rule(r"(.+) to an opponent chosen at random")
def to_one_at_random(t: Text, m: re.Match[str]) -> list[str]:
    if any(t.players) or t.that_player:
        raise Refused(m[0])
    t.that_player = 'Slot("player")'
    does = t.clause(m[1] + " to that player")
    if len(does) != 1 or does[0].startswith(("May", "If")):
        raise Refused(m[0])
    return ['Choose(from: [Opponent], random: true, slot: "player")', *does]


# ---- Words that each player chooses ----


@rule(
    r"(each player|each opponent|target opponent|that player) (?:secretly )?chooses ((?:[a-z]+, )*[a-z]+,? or [a-z]+)"
)
def words_of_players(t: Text, m: re.Match[str]) -> list[str]:
    if "secretly" in m[0]:
        raise Refused(m[0])
    return choose_words(t, t.player(m[1]), EACH, m[2])


@rule(r"for each (player|opponent), (?:you )?choose (friend or foe)")
def friend_or_foe(t: Text, m: re.Match[str]) -> list[str]:
    return choose_words(t, "Players" if m[1] == "player" else "Opponents", "You", m[2])


#: These have a meaning of their own.
OTHER_WORDS = re.compile(
    r"\b(?:odd|even|white|blue|black|red|green|artifact|creature|land|enchantment|planeswalker|instant|sorcery"
    r"|draw|main|combat|untap|upkeep|a|an|the|left|right|plains|islands?|swamps?|mountains?|forests?)\b"
)


def choose_words(t: Text, who: str, by: str, said: str) -> list[str]:
    """Everybody who chose the same word is in one slot."""
    names = re.split(r",? or |, ", said)
    if OTHER_WORDS.search(said) or "words" in t.notes or t.targets and not all(t.players):
        raise Refused(said)
    t.notes["words"] = " ".join(names)
    asked = "" if by == "You" else f"who: {by}, "
    listed = ", ".join(f'"{n}"' for n in names)
    noted = ", ".join(
        f'If(cond: Chose("word", "{n}"), then: [Note(what: Each([Slot("{n}"), {EACH}]), slot: "{n}")])'
        for n in names
    )
    return [
        f'ForEach(what: {who}, slot: "p", do: [ChooseWord({asked}from: Named([{listed}]), slot: "word"), {noted}])'
    ]


def who_chose(t: Text, word: str) -> str:
    if word not in t.notes.get("words", "").split():
        raise Refused(f"who chose {word!r}")
    return f'Slot("{word}")'


@rule(r"for each (?:player|opponent) who chose ([a-z]+), (.+)")
def for_those_who_chose(t: Text, m: re.Match[str]) -> list[str]:
    own = deepcopy(t)
    own.that_player, own.notes, own.subject = EACH, {}, None
    own.targets, own.players = [], []
    found = own.effects(m[2] + ".")
    if own.targets or t.targets:
        raise Refused(m[0])
    t.used_x |= own.used_x
    t.unclear = True
    return [f'ForEach(what: {who_chose(t, m[1])}, slot: "p", do: {listing(found)})']


@rule(r"each (?:(friend|foe)|(?:player|opponent) who chose ([a-z]+)) (.+)")
def each_who_chose(t: Text, m: re.Match[str]) -> list[str]:
    who = who_chose(t, m[1] or m[2])
    if t.targets:
        raise Refused(m[0])
    return together(t, who, m[3])


# ---- Odd or even, and numbers ----

QUALITY = re.compile(r"\b(mana value|power|toughness) of (?:the chosen|that) quality")


@rule(r"choose odd or even\. ((?:.|\n)+)")
def odd_or_even(t: Text, m: re.Match[str]) -> list[str]:
    """Both are read, with the word in it. Zero is even."""
    if t.targets or not QUALITY.search(m[1]):
        raise Refused(m[0])
    ways = []
    for word in ("odd", "even"):
        own = deepcopy(t)
        ways.append(own.effects(QUALITY.sub(rf"an {word} \1", m[1]).rstrip(".") + "."))
        if own.targets:
            raise Refused(m[0])
        t.used_x |= own.used_x
    t.unclear = True
    return [
        'ChooseWord(from: Named(["odd", "even"]), slot: "quality")',
        f'If(cond: Chose("quality", "odd"), then: {listing(ways[0])}, or_else: {listing(ways[1])})',
    ]


@more("filters", r"(.+?) with an (odd|even) mana value")
def even(t: Text, m: re.Match[str], zone: str | None = None) -> list[str]:
    return [*t.filters(m[1], zone), "EvenManaValue" if m[2] == "even" else "Not(EvenManaValue)"]


@rule(
    r"(target opponent chooses|that player chooses|(?:you )?choose) a number between (\d+) and (\d+)"
)
def choose_number(t: Text, m: re.Match[str]) -> list[str]:
    if "number" in t.notes:
        raise Refused(m[0])
    who = "" if m[1].endswith("choose") else f"who: {t.player(m[1].removesuffix(' chooses'))}, "
    t.notes["number"] = "yes"
    return [f'ChooseNumber({who}min: {m[2]}, max: N({m[3]}), slot: "number")']


@more("value", r"the chosen number|that number|that many")
def the_number(t: Text, m: re.Match[str]) -> str:
    if "number" not in t.notes:
        raise Refused(m[0])
    return 'Stored("number")'


def still_there(t: Text, clause: str, found: list[str]) -> None:
    """After something was chosen, the others are the others than that. What was chosen can't be found
    any more once it has moved."""
    if "number" in t.notes and re.search(r"\bchooses? a number\b", clause, re.I):
        t.much = 'Stored("number")'
    if re.match("for each ", clause, re.I) and found[-1:] and found[-1].endswith('slot: "made")'):
        t.made = "many"
    if "picked" in t.notes and re.search(r"\b(?:all|each) other\b", clause, re.I):
        found[:] = [re.sub(r"\bOther\b", f"Not(Among({CHOSEN}))", f) for f in found]
    for f in found:
        if re.search(
            r'(?:Destroy|DestroyForGood|ExileUntilLeaves|Move)\((?:what: )?Slot\("chosen"\)', f
        ):
            t.notes.pop("picked", None)
            t.notes.pop("picked many", None)
            t.gone = True


AFTER.append(still_there)
