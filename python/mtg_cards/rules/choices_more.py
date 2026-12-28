"""Piles, two chosen targets, kinds of cards that are chosen by a word, the difference between two
numbers, what somebody else flips or rolls, and cards an opponent chooses among."""

import re
from copy import deepcopy

from ..parse import AFTER, NUM, Refused, Text, listing, more, number, rule
from .library import pick, remember, seen

# ---- Several chosen targets ----


@rule(
    r"choose (target [^.\"]+? (?:you control|you don't control|an opponent controls)) and "
    r"((?:up to one )?target [^.\"]+)"
)
def choose_two(t: Text, m: re.Match[str]) -> list[str]:
    """What is done to them comes later: "the creature you control"."""
    if t.targets or " and " in m[1] or " and " in m[2]:
        raise Refused(m[0])
    t.target(m[1])
    t.target(m[2])
    if any(t.players) or any("Player" in x for x in t.targets):
        raise Refused(m[0])
    t.last = None
    t.notes["two targets"] = "yes"
    return []


WHOSE = {
    "you control": "ControlledBy(You)",
    "you don't control": "Not(ControlledBy(You))",
    "an opponent controls": "ControlledBy(Opponents)",
}


@more("thing", rf"the (creature|permanent|artifact|land) ({'|'.join(WHOSE)})")
def the_one_of(t: Text, m: re.Match[str]) -> str:
    """One of two targets, by whose it is."""
    kind = {"permanent": ""}.get(m[1], f"Type({m[1].title()})")
    mine = [i for i, x in enumerate(t.targets) if re.search(rf"\b{re.escape(WHOSE[m[2]])}", x) and kind in x]  # fmt: skip
    if m[2] == "you control":
        mine = [i for i in mine if "Not(ControlledBy(You))" not in t.targets[i]]
    if t.gone or len(mine) != 1 or len(t.targets) < 2 or "max:" in t.targets[mine[0]]:
        raise Refused(m[0])
    return f"Target({mine[0]})"


#: What brings up another creature that "that creature" could be.
BRINGS = re.compile(r"\b(?:Create|Move|Search|Reveal|ExileUntil|Sacrifice|Choose|Destroy)\(")


def others_since(t: Text, clause: str, found: list[str]) -> None:
    if t.targets and BRINGS.search(str(found)):
        t.notes["others since"] = "yes"


AFTER.append(others_since)


@more("thing", r"that (creature|permanent|artifact|land)")
def still_that(t: Text, m: re.Match[str]) -> str:
    """ "Choose target creature. Mill three cards, then put a counter on that creature"."""
    said = re.search(r"\b[Cc]hoose (target [^.]+?)(?:\.|, then) ", t.cards.about)
    if (
        not said
        or len(re.findall(r"\btarget\b", t.cards.about)) != 1
        or t.gone
        or "others since" in t.notes
        or len(t.targets) != 1
        or "max" in t.targets[0]
        or not re.search(rf"\b{m[1]}\b", said[1])
        or " card" in said[1]
    ):
        raise Refused(m[0])
    return "Target(0)"


# ---- What each other one does ----


@rule(
    r"(?:each other ([^.]+?)|each ([^.]+?) other than the chosen creature) becomes a copy of "
    r"(it|(?:that|target) [^.,]+?)( until end of turn)?"
    r"(, except (?:it isn't|they aren't|those creatures aren't) legendary)?"
)
def others_become(t: Text, m: re.Match[str]) -> list[str]:
    one = t.thing(m[3])
    if not re.fullmatch(r"Target\(\d+\)", one) or "max" in t.targets[-1]:
        raise Refused(m[0])
    what = listing([*t.filters(m[1] or m[2]), f"Not(Among({one}))"])
    said = f"~ becomes a copy of {m[3]}{m[4] or ''}{', except it isn' + chr(39) + 't legendary' if m[5] else ''}"
    u = deepcopy(t)
    if m[3].startswith("target"):
        u.targets, u.players = [], []
    [found] = u.clause(said)
    if not found.startswith("BecomeCopy(of: "):
        raise Refused(m[0])
    return [found.replace("BecomeCopy(", f"BecomeCopy(what: All({what}), ", 1)]


@rule(
    r"(it|that creature|target [^.,]+?) deals damage equal to its power to each other creature"
    r"( and each (player|opponent))?"
)
def hits_the_others(t: Text, m: re.Match[str]) -> list[str]:
    one = t.thing(m[1])
    if not one.startswith("Target("):
        raise Refused(m[0])
    to = f"All([Type(Creature), Not(Among({one}))])"
    if m[2]:
        to = f"Each([{to}, {m[3].title()}s])"
    return [f"Damage(source: {one}, to: {to}, amount: Power({one}))"]


# ---- Kinds ----

PERMANENTS = ["artifact", "battle", "creature", "enchantment", "land", "planeswalker"]
KINDS = {
    "a permanent type": PERMANENTS,
    "a card type": sorted([*PERMANENTS, "instant", "sorcery", "kindred"]),
}


def of_kind(rest: str, kind: str) -> str:
    """The text with the word that was chosen in it."""
    many = {"sorcery": "sorceries"}.get(kind, kind + "s")
    out = re.sub(r"\bpermanents of (?:the chosen type|that type)\b", many, rest)
    out = re.sub(r"\bpermanents ([^.,]+? controls?) of (?:the chosen type|that type)\b", rf"{many} \1", out)  # fmt: skip
    out = re.sub(r"\b(a|the) (card) of (?:the chosen (?:type|kind)|that (?:type|kind))\b",
                 lambda m: f"{'an' if m[1] == 'a' and kind[0] in 'aei' else m[1]} {kind} {m[2]}", out)  # fmt: skip
    return re.sub(r"\bcards of (?:the chosen (?:type|kind)|that (?:type|kind))\b", f"{kind} cards", out)  # fmt: skip


@rule(
    r"choose ((?:[a-z]+, )*[a-z]+,? or [a-z]+|a permanent type|a card type)(?:\. |, then )([^\"]+)"
)
def kind_chosen(t: Text, m: re.Match[str]) -> list[str]:
    """The same for each of the words. [CR 205.2a]"""
    kinds = KINDS.get(m[1]) or re.split(r",? or |, ", m[1])
    if not set(kinds) <= {*PERMANENTS, "instant", "sorcery", "kindred", "nonland", "noncreature"}:
        raise Refused(m[0])
    rest = m[2].rstrip(".") + "."
    if not re.search(r"\bof the chosen (?:type|kind)\b", rest):
        raise Refused("what the kind is for")
    ways, end = [], None
    for k in kinds:
        said = of_kind(rest, k)
        if re.search(r"\bchosen\b|\bthat (?:type|kind)\b", said):
            raise Refused(m[0])
        u = deepcopy(t)
        u.begun = True
        ways.append(listing(u.effects(said[:1].lower() + said[1:])))
        if end and end.targets != u.targets:
            raise Refused("other targets")
        end = end or u
        end.slots = max(end.slots, u.slots)
    assert end
    t.targets, t.players, t.slots = end.targets, end.players, end.slots
    t.unclear = t.gone = True
    found = ways[-1]
    for k, way in reversed([*zip(kinds, ways, strict=True)][:-1]):
        found = f'[If(cond: Chose("kind", "{k}"), then: {way}, or_else: {found})]'
    words = ", ".join(f'"{k}"' for k in kinds)
    return [f'ChooseWord(from: Named([{words}]), slot: "kind")', found[1:-1]]


# ---- The difference ----

HAND = r"cards in (?:hand|(?:your|their) hand)"


@more("value", r"the difference")
def difference(t: Text, m: re.Match[str]) -> str:
    """How much more or less it is than what the condition before compares with."""
    about = t.cards.about
    said = re.findall(
        r"\b[Ii]f ([^.,]+), [^.]*?(?:equal to the difference|X is the difference)", about
    )
    if len(said) != 1 or about.count("the difference") != 1:
        raise Refused(m[0])
    p, subject = said[0], t.subject
    big, small = compared(t, p)
    t.subject = subject  # Whom it is about isn't who draws so many.
    return f"Sum([{big}, Times(-1, {small})])"


def compared(t: Text, p: str) -> tuple[str, str]:
    """What is more and what is less, if this is so."""

    def who(word: str) -> str:
        word = "that player" if re.match(r"target |they$", word) else word
        return t.player(word)

    if n := re.fullmatch(rf"(.+?) (?:has|have) (fewer|more) than ({NUM}) {HAND}", p):
        mine, other = f"HandSize({who(n[1])})", number(n[3])
        return (mine, other) if n[2] == "more" else (other, mine)
    if n := re.fullmatch(rf"(.+?) (?:has|have) (fewer|more) {HAND} than you", p):
        mine, other = f"HandSize({who(n[1])})", "HandSize(You)"
        return (mine, other) if n[2] == "more" else (other, mine)
    if n := re.fullmatch(r"(.+?) controls? (fewer|more) ([a-z]+) than you", p):
        f = t.filters(n[3])
        mine, other = (
            f"Count(All({listing([*f, f'ControlledBy({x})'])}))" for x in (who(n[1]), "You")
        )
        return (mine, other) if n[2] == "more" else (other, mine)
    if p == "your life total is less than your starting life total":
        return "StartingLife", "Life(You)"
    raise Refused(p)


@more(
    "condition",
    rf"(they|that player|target opponent|target player) (?:has|have) more {HAND} than you",
)
def more_in_hand(t: Text, m: re.Match[str]) -> str:
    who = t.player(m[1])
    return f"Compare(HandSize({who}), Gt, HandSize(You))"


@more(
    "condition",
    r"(they|that player|target opponent|target player) controls? (fewer|more) ([a-z]+) than you",
)
def has_more_of(t: Text, m: re.Match[str]) -> str:
    who, f = t.player(m[1]), t.filters(m[3])
    his, mine = (f"Count(All({listing([*f, f'ControlledBy({x})'])}))" for x in (who, "You"))
    return f"Compare({his}, {'Lt' if m[2] == 'fewer' else 'Gt'}, {mine})"


@more("condition", rf"(its controller|you) (?:has|have) (fewer|more) than ({NUM}) {HAND}")
def so_many_in_hand(t: Text, m: re.Match[str]) -> str:
    how = "Lt" if m[2] == "fewer" else "Gt"
    return f"Compare(HandSize({t.player(m[1])}), {how}, {number(m[3])})"


# ---- Coins and dice ----


@rule(r"(that player|target opponent|target player) flips a coin")
def they_flip(t: Text, m: re.Match[str]) -> list[str]:
    if "flip" in t.notes or "comes up" in t.cards.about:
        raise Refused(m[0])
    who = t.player(m[1])
    t.notes["flip"], t.notes["theirs"] = "N(1)", who
    return [f'FlipCoin(who: {who}, slot: "flip")']


@more("condition", r"they (win|lose) the flip")
def they_won(t: Text, m: re.Match[str]) -> str:
    if "theirs" not in t.notes:
        raise Refused(m[0])
    return f'Compare(Stored("flip"), {"Ge, N(1)" if m[1] == "win" else "Eq, N(0)"})'


@more("condition", r"both coins come up (heads|tails)")
def both_alike(t: Text, m: re.Match[str]) -> str:
    if t.notes.get("flip") != "N(2)" or "heads" not in t.notes:
        raise Refused(m[0])
    return f'Compare(Stored("flip"), Eq, N({2 if m[1] == "heads" else 0}))'


@rule(r"flip it")
def flip_it(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 710.4]"""
    if t.targets or t.it not in (None, "This") or "~" not in t.cards.about or "ki counters" not in t.cards.about:  # fmt: skip
        raise Refused(m[0])
    return ["Flip(This)"]


@rule(r"(you lose|~ deals) that much (life|damage)( to you)?")
def as_much_as_rolled(t: Text, m: re.Match[str]) -> list[str]:
    """ "If the result is 3 or less, you lose that much life"."""
    if t.notes.get("roll") != "one" or (m[1] == "you lose") != (m[2] == "life") or bool(m[3]) != (m[2] == "damage"):  # fmt: skip
        raise Refused(m[0])
    if m[3]:
        return ['Damage(to: You, amount: Stored("roll"))']
    return ['LoseLife(who: You, amount: Stored("roll"))']


@more("condition", rf"you've rolled (an?|{NUM} or more dice)(?: (\d+))? this turn")
def rolled_now(t: Text, m: re.Match[str]) -> str:
    if (m[1] in ("a", "an")) != bool(m[2]):
        raise Refused(m[0])
    if m[2]:
        return f"Happened(when: Rolls(who: You, result: {m[2]}))"
    return f"Compare(HowOften(when: Rolls(who: You)), Ge, {number(m[1].split()[0])})"


@more("event", r"you roll an? (\d+) or higher")
def rolls_high(t: Text, m: re.Match[str]) -> str:
    high = f"Compare(TriggeringAmount, Ge, N({m[1]}))"
    if high not in t.provided:
        t.provided.append(high)
    return "Rolls(who: You)"


@more("condition", r"the roll was (\d+) or higher")
def roll_was(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Rolls(") or t.together:
        raise Refused(m[0])
    return f"Compare(TriggeringAmount, Ge, N({m[1]}))"


@more("value", r"the result")
def what_was_rolled(t: Text, m: re.Match[str]) -> str:
    """Of the dice that made it trigger, all together."""
    if "roll" in t.notes or not t.when.startswith("Rolls("):
        raise Refused(m[0])
    return "TriggeringAmount"


@more("event", r"you exert a creature")
def exerts(t: Text, m: re.Match[str]) -> str:
    """[CR 701.43]"""
    t.it = "Triggering"
    return "Does(act: Exert, who: You)"


# ---- Piles ----

A, B = 'Slot("one")', 'Slot("two")'
#: What is done with "that pile" and "the other".
WITH_PILES: list[tuple[str, list[str]]] = [
    (r"put that pile into your hand and the other into your graveyard",
     [f"Move(what: {A}, to: Hand)", f"Move(what: {B}, to: Graveyard)"]),
    (r"put all cards from that pile onto the battlefield under your control and the rest into "
     r"their owners' graveyards",
     [f"Move(what: {A}, to: Battlefield, under: You)", f"Move(what: {B}, to: Graveyard)"]),
    (r"exile that pile and return the other to the battlefield",
     [f"Move(what: {A}, to: Exile)", f"Move(what: {B}, to: Battlefield)"]),
    (r"destroy all [a-z]+ in that pile\. They can't be regenerated", [f"DestroyForGood({A})"]),
    (r"destroy all [a-z]+ in that pile", [f"Destroy({A})"]),
    (r"that player sacrifices all [a-z]+ in that pile",
     [f"Sacrifice(who: WHO, what: [Among({A})], count: N(1000))"]),
    (r"only creatures in that pile can attack this turn",
     [f"Rules(rules: [Cant(what: Attack(what: [Not(Among({A}))]))], until: EndOfTurn)"]),
    (r"put a card from the chosen pile into your hand, then put all other cards revealed this way "
     r"on the bottom of your library in any order",
     [f'Choose(from: [In(Library), Among({A})], slot: "it")', 'Move(what: Slot("it"), to: Hand)',
      f'Move(what: Those(Each([{A}, {B}]), [In(Library)]), to: Library, bottom: true)']),
]  # fmt: skip
CARDS = r"those cards|them"


@rule(
    rf"(.+?)(?:( and separate them)|\. (An opponent) separates (?:{CARDS})) into two piles\. (.+)"
)
@rule(r"(separate all ([^.]+?)) into two piles()\. (.+)")
def piles(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 700.3]"""
    them = m[3] == "An opponent"
    chooser: str | None
    if m[1].lower().startswith("separate"):
        first, what, player = apart(t, m[2])
    else:
        first, what, player = brought(t, m[1]), 'Slot("cards")', None
    rest = m[4][:1].lower() + m[4][1:]
    if n := re.fullmatch(r"an opponent chooses one of (?:those|the) piles\. (.+)", rest):
        chooser, rest = "Opponents", n[1][:1].lower() + n[1][1:]
    elif n := re.search(r"the pile of (that player's|an opponent's|your|their) choice", rest):
        chooser = {"your": "You", "an opponent's": "Opponents"}.get(n[1]) or player
        rest = rest.replace(n[0], "that pile")
    elif rest.startswith("put one pile into"):
        chooser, rest = "You", rest.replace("put one pile", "put that pile", 1)
    else:
        chooser = None
    if not chooser or them != (chooser == "You") or " pile of " in rest:
        raise Refused("who chooses")
    found = [does for pattern, does in WITH_PILES if re.fullmatch(pattern, rest)]
    if not found:
        raise Refused(f"what becomes of the piles: {rest!r}")
    [does] = found
    if "WHO" in str(does):
        if not player:
            raise Refused(rest)
        does = [d.replace("WHO", player) for d in does]
    if "graveyard to" in m[1]:
        raise Refused(m[1])
    by = "by: Opponents, " if them else ""
    who = "" if chooser == "You" else f"chooser: {chooser}, "
    if chooser == "Opponents":
        # You say which one, once there are piles. [CR 608.2c]
        who = "chooser: Opponents, "
    t.unclear = t.gone = True
    return [*first, f'Piles(what: {what}, {by}{who}slot: "one", other: "two")', *does]


def apart(t: Text, p: str) -> tuple[list[str], str, str | None]:
    """All of these, and whose they are if it is somebody else."""
    if n := re.fullmatch(r"([a-z]+) (target player|target opponent|that player) controls", p):
        who = t.player(n[2])
        return [], f"All({listing([*t.filters(n[1]), f'ControlledBy({who})'])})", who
    if n := re.fullmatch(r"([a-z]+ cards) in your graveyard", p):
        return [], f"All({listing(t.filters(p))})", None
    raise Refused(p)


def brought(t: Text, p: str) -> list[str]:
    """The cards that are to be separated, as "cards"."""
    if n := re.fullmatch(
        r"reveal the top (.+?) cards of your library(?:, where X is (.+))?", p, re.I
    ):
        if n[2] and n[1] != "X":
            raise Refused(p)
        many = t.value(n[2]) if n[2] else t.amount(n[1])
        return [f'Note(what: Top(count: {many}), slot: "cards")', 'Reveal(what: Slot("cards"))']
    if n := re.fullmatch(
        r"exile (up to \w+ target [a-z ]+? cards) from (graveyards|your graveyard)", p, re.I
    ):
        # All of them are in exile when they are separated.
        one = t.thing(f"{n[1]} from {n[2]}")
        return [f'Move(what: {one}, to: Exile, slot: "cards")']
    raise Refused(p)


def piles_of_all(who: str, what: str) -> list[str]:
    """Each of these players separates their own into two: all the first piles, and all the others."""
    own = f'Separate(what: All({what}, ControlledBy(Slot("p"))]), by: Slot("p"), slot: "one", other: "two")'
    keep = 'Note(what: Each([Slot("first"), Slot("one")]), slot: "first"), Note(what: Each([Slot("second"), Slot("two")]), slot: "second")'
    return [f'ForEach(what: {who}, slot: "p", do: [{own}, {keep}])']


def pile_of(who: str, chooser: str = "") -> str:
    a, b = (f'Those(Slot("{x}"), [ControlledBy(Slot("{who}"))])' for x in ("first", "second"))
    return f'ChoosePile(of: ({a}, {b}), {chooser}slot: "one", other: "two")'


@rule(
    r"each opponent separates the creatures they control into two piles\. For each opponent, you "
    r"choose one of their piles\. Each opponent sacrifices the creatures in their chosen pile"
)
def piles_of_each(t: Text, m: re.Match[str]) -> list[str]:
    # All have separated theirs before the first pile is chosen. [CR 101.4, 608.2c]
    keep = f'Note(what: Each([Slot("gone"), {A}]), slot: "gone")'
    return [
        *piles_of_all("Opponents", "[Type(Creature)"),
        f'ForEach(what: Opponents, slot: "p", do: [{pile_of("p")}, {keep}])',
        'Sacrifice(who: Opponents, what: [Among(Slot("gone"))], count: N(1000))',
    ]


# ---- Cards that somebody else chooses ----


@rule(r"an opponent chooses (.+)")
def opponent_chooses(t: Text, m: re.Match[str]) -> list[str]:
    """You choose which opponent does."""
    s = seen(t)
    if not s.pile and not s.one or re.search(r"\btarget\b|\bpiles?\b", m[1]):
        raise Refused(m[0])
    found, _, chooses = pick(t, m[1], 'Slot("opponent")')
    if not chooses or not found:
        raise Refused(m[0])
    remember(t, chosen=False)
    return ['Choose(from: [Opponent], slot: "opponent")', *found]
