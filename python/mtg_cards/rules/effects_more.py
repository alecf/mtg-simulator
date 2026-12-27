"""What is done to several things at once, and "have" with somebody else as the subject."""

from __future__ import annotations

import re

from ..parse import (
    AFTER,
    COUNTERS,
    NUM,
    Parser,
    Refused,
    Text,
    exceptions,
    listing,
    more,
    refers,
    rule,
)

# ---- "Have" ----

INFINITIVES = (
    "become|gain|get|lose|have|deal|connive|explore|fight|phase out|assign|create|sacrifice|draw|"
    "discard|mill|attack|exchange|return|put|scry|surveil|investigate|proliferate"
)
#: One of them: "it gets", but "they get".
ONE = r"~|it|(?:that|another target|target|an?|enchanted|equipped|its|up to one|your|the) [^.]*"


def singular(verb: str) -> str:
    if verb == "have":
        return "has"
    first, _, more_ = verb.partition(" ")
    if re.search(r"[^aeiou]y$", first):
        first = first[:-1] + "ie"
    elif first.endswith(("ch", "s", "x", "sh")):
        first += "e"
    return f"{first}s" + (f" {more_}" if more_ else "")


def they_do(t: Text, who: str, verb: str, rest: str) -> list[str]:
    if not re.match(
        rf"(?:{ONE})$|(?:each|all|other|two|three|up to|any number of|those|they|them|[A-Z]?[\w'-]+)\b", who
    ) or re.match(r"(?:base|flying|haste|trample|your choice)\b", who):  # fmt: skip
        raise Refused(who)
    if re.match(r"the base (?:power|toughness)", who):
        raise Refused(who)
    one = re.fullmatch(ONE, who) and not re.search(r"\band\b", who.split(" control")[0])
    if re.match(r"them\b", who):
        who = "they"
    return t.clause(f"{who} {singular(verb) if one or who.startswith('each ') else verb}{rest}")


def split_infinitive(t: Text, said: str) -> list[str]:
    """ "Target creature get +2/+0": each way to see where the verb is."""
    failed = Refused(said)
    for m in re.finditer(rf" (?=(?:{INFINITIVES})\b)", said):
        who = said[: m.start()]
        n = re.match(rf"({INFINITIVES})\b(.*)", said[m.end() :], re.S)
        assert n
        rest = n[2]
        if re.fullmatch(ONE, who):
            # What else it does is an infinitive, too: "and gain haste".
            rest = re.sub(
                rf"((?:,? and|,) )({INFINITIVES})\b", lambda v: v[1] + singular(v[2]), rest
            )
        try:
            return they_do(t, who, n[1], rest)
        except Refused as e:
            failed = e
    raise failed


@rule(r"you may have ([^.]+)")
def may_have(t: Text, m: re.Match[str]) -> list[str]:
    """ "You may have target creature get +2/+0 until end of turn"."""
    if re.search(r"(?:, then|,? and) you may ", m[1]):
        raise Refused(m[0])
    return [f"May(then: {listing(split_infinitive(t, m[1]))})"]


@rule(r"have ([^.]+)")
def have(t: Text, m: re.Match[str]) -> list[str]:
    """What is left of that where it is read without "you may"."""
    if t.same:
        raise Refused(m[0])  # "They [...] and have".
    return split_infinitive(t, m[1])


# ---- One and others like it ----


@more(
    "thing",
    r"(target .+?) and (?:all|each) other (.+?)(?: (?:that player|its controller) (controls))? "
    r"(?:with the same name as that \w+|that shares? (a color|a creature type) with it)",
)
def and_others(t: Text, m: re.Match[str]) -> str:
    """ "Target creature and all other creatures with the same name as that creature"."""
    first = t.thing(m[1])
    if not re.fullmatch(r"Target\(\d+\)", first) or "max" in t.targets[-1]:
        raise Refused(m[0])
    kind = {None: "NameOf", "a color": "SharesColor", "a creature type": "SharesCreatureType"}[m[4]]
    others = [*Text(t.cards).filters(m[2]), f"{kind}({first})", f"Not(Among({first}))"]
    if m[3]:
        others.append(f"ControlledBy(Controller({first}))")
    return f"Each([{first}, All({listing(others)})])"


@more(
    "thing",
    r"(target .+?|enchanted \w+|~) and all (?:the )?(.+?)(?: that player controls with the same "
    r"name as that (?:permanent|creature)|( attached to (?:it|that \w+)))",
)
def and_what_goes(t: Text, m: re.Match[str]) -> str:
    first = t.thing(m[1])
    if "max" in str(t.targets):
        raise Refused(m[0])
    others = Text(t.cards).filters(m[2])
    if m[3]:
        others.append(f"AttachedTo([Among({first})])")
    else:
        others += [f"NameOf({first})", f"ControlledBy(Controller({first}))", f"Not(Among({first}))"]
    return f"Each([{first}, All({listing(others)})])"


# ---- What "it" is ----


def one_target(t: Text, clause: str, found: list[str]) -> None:
    """After "put a counter on target creature", "it" is that creature and not the source."""
    about = refers(str(found))
    m = re.fullmatch(r"Target\((\d+)\)", next(iter(about))) if len(about) == 1 else None
    if any(f.startswith(("Move(", "Destroy", "Counter", "Sacrifice(")) for f in found):
        return  # Where it is then is another question.
    if (
        m
        and int(m[1]) < len(t.players)  # Not a target of what comes later: "when you do".
        and len(re.findall(r"\btarget\b", clause)) == 1
        and not re.search(r"(?<!\w)~|\b(?:it|its|that|another card|tokens?)\b", clause)
        and not t.players[int(m[1])]
    ):
        t.last = about


def settled(t: Text, clause: str, found: list[str]) -> None:
    """A rule for a time would ask again and again which others there are, and count for all of
    them together: "prevent the next 1 damage to target creature and each other ..."."""
    # With `each`, it is settled at once.
    if any(
        f.startswith("Rules(rules") and re.search(r"Each\(\[Target\(\d+\), All\(", f) for f in found
    ):
        raise Refused(clause)


AFTER.extend([one_target, settled])


@rule(r"(put [^.\"]+ on ~|untap ~|tap ~),? and (it (?:gains?|gets?|becomes?|can't|fights|connives) [^.]+|untap it|tap it)")  # fmt: skip
def and_it_does(t: Text, m: re.Match[str]) -> list[str]:
    """What was named last is what "it" is, unless the event was about a permanent as well."""
    if t.it == "Triggering" and not t.when.startswith("Casts("):
        raise Refused(m[0])
    second = re.sub(r"^it ", "~ ", m[2]).replace("tap it", "tap ~")
    if re.search(r"\b(?:its?|that)\b", second + m[1]):
        raise Refused(m[0])
    return [*t.clause(m[1]), *t.clause(second)]


# ---- The creature type of your choice ----


@rule(r"((?:all )?(?:other )?creatures?|target [^.]+? becomes) (?:of )?the creature type of your choice (.+)")  # fmt: skip
def of_your_choice(t: Text, m: re.Match[str]) -> list[str]:
    if "target" in m[1] or t.chose:
        raise Refused(m[0])
    t.chose.append("creature type")
    first = 'ChooseWord(from: Any(CreatureType), slot: "type")'
    return [first, *t.clause(f"{m[1]} of the chosen type {m[2]}")]


# ---- Copies ----


@rule(r"each other ([^.]+?) becomes a copy of (that \w+|it|target [^.]+?)( until end of turn)?(?:, except ([^.\"]+))?")  # fmt: skip
def all_become(t: Text, m: re.Match[str]) -> list[str]:
    """ "Each other creature you control becomes a copy of that creature until end of turn"."""
    of = t.thing(m[2])
    if not re.fullmatch(r"Target\(\d+\)", of) or "max" in str(t.targets):
        raise Refused(m[0])
    what = listing([*Text(t.cards).filters(m[1]), f"Not(Among({of}))"])
    but = f", except: {exceptions(t, m[4])}" if m[4] else ""
    until = "EndOfTurn" if m[3] else "Forever"
    return [f"BecomeCopy(what: All({what}), of: {of}{but}, until: {until})"]


# ---- Attached ----


@rule(r"manifest dread, then attach ~ to that creature")
def manifest_and_attach(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [f'Act(act: ManifestDread, slot: "{slot}")', f'Attach(what: This, to: Slot("{slot}"))']


@rule(r"(?:you may )?attach (.*\btarget .*?) to (~|it|that creature|enchanted creature|target .+)")
def attach_target(t: Text, m: re.Match[str]) -> list[str]:
    """ "Attach up to one target Equipment you control to that creature"."""
    to = None if "target" in m[2] else t.thing(m[2])
    what = t.thing(m[1])
    if t.players[-1]:
        raise Refused(m[0])
    to = to or t.thing(m[2])
    found = f"Attach(what: {what}, to: {to})"
    return [f"May(then: [{found}])" if m[0].startswith("you") else found]


@rule(r"you may attach that (Equipment|Aura) to (target .+)")
def attach_that(t: Text, m: re.Match[str]) -> list[str]:
    if t.it != "Triggering" or f'Subtype("{m[1]}")' not in t.when:
        raise Refused(m[0])
    return [f"May(then: [Attach(what: Triggering, to: {t.thing(m[2])})])"]


@rule(r"~ loses this ability and becomes an Aura enchantment with enchant creature\. Attach it to target creature\. You may pay ((?:\{[^}]+\})+) to end this effect")  # fmt: skip
def licid(t: Text, m: re.Match[str]) -> list[str]:
    """Until its controller pays for it to end. [CR 116.2c]"""
    to = t.target("target creature")
    does = [
        "LoseThis", "CardTypes(types: [Enchantment])", 'Subtypes(types: ["Aura"])',
        "Gain([Enchant([Type(Creature)])])",
    ]  # fmt: skip
    return [
        f'Lasting(what: This, does: {listing(does)}, until: Forever, end: [Mana("{m[1]}")])',
        f"Attach(what: This, to: {to})",
    ]


# ---- For a time ----


BASED = r"(.+?)'s base (power and toughness|power|toughness) becomes? (?:equal to )?"
STATS = r"(.+?)'s power and toughness|the power and toughness of (.+)"


@rule(rf"until end of turn, (){BASED}([^.]+)")
@rule(rf"(you may have )?{BASED}([^.]+?)( until end of turn)?")
def base_becomes(t: Text, m: re.Match[str]) -> list[str]:
    """It stays like that if no time is said. [CR 611.2a, 613.4b]"""
    lasts = m[0].lower().startswith("until") or m[5]
    what, first = t.thing(m[2]), list[str]()
    if n := re.fullmatch(r"(\d+|X)/(\d+|X)( or (\d+)/(\d+))?", m[4]):
        if " and " not in m[3]:
            raise Refused(m[0])
        power, tough = t.amount(n[1]), t.amount(n[2])
        if n[3]:
            slot = t.new_slot()
            a, b = f"{n[1]}/{n[2]}", f"{n[4]}/{n[5]}"
            first = [f'ChooseWord(from: Named(["{a}", "{b}"]), slot: "{slot}")']
            end = "" if lasts else ", until: Forever"
            one, two = (
                f"Lasting(what: {what}, does: [Base(power: N({p}), toughness: N({q}))]{end})"
                for p, q in (n.group(1, 2), n.group(4, 5))
            )
            does = [*first, f'If(cond: Chose("{slot}", "{a}"), then: [{one}], or_else: [{two}])']
            return [f"May(then: {listing(does)})"] if m[1] else does
        size = f"power: {power}, toughness: {tough}"
    elif n := re.fullmatch(STATS, m[4]):
        if " and " not in m[3]:
            raise Refused(m[0])
        of = t.thing(n[1] or n[2])
        if of.startswith("All("):
            raise Refused(m[0])
        size = f"power: Power({of}), toughness: Toughness({of})"
    else:
        if " and " in m[3]:
            raise Refused(m[0])
        plus = 0
        if n := re.fullmatch(r"(\d+) plus (.+)", m[4]):
            plus = int(n[1])
        of = n[2] if n else m[4]
        if n2 := re.fullmatch(
            r"the (power|toughness) of (target .+)|(target .+)'s (power|toughness)", of
        ):
            number = f"{(n2[1] or n2[4]).title()}({t.thing(n2[2] or n2[3])})"
        else:
            number = t.amount(of) if re.fullmatch(NUM, of) else t.value(of)
        size = f"{m[3]}: {f'Sum([N({plus}), {number}])' if plus else number}"
    end = "" if lasts else ", until: Forever"
    does = [f"Lasting(what: {what}, does: [Base({size})]{end})"]
    return [f"May(then: {listing(does)})"] if m[1] else does


# ---- Another target ----


@rule(r"[Aa]nother target (player|creature|artifact|permanent|land)\b((?s:.+))")
def second_target(t: Text, m: re.Match[str]) -> list[str]:
    """Another than the one before. [CR 601.2c]"""
    if len(t.targets) != 1 or "max" in t.targets[0] or m[2].startswith("'"):
        raise Refused(m[0])
    kind = "Player" if m[1] == "player" else f"Type({m[1].title()})"
    if m[1] != "permanent" and kind not in t.targets[0]:
        raise Refused(m[0])
    found = t.clause(f"target {m[1]}{m[2]}")
    if len(t.targets) != 2 or not t.targets[1].startswith("(what: ["):
        raise Refused(m[0])
    t.targets[1] = re.sub(r"^\(what: \[(.*?)\](?=[,)][^\]]*$)", r"(what: [\1, Not(Among(Target(0)))]",
                          t.targets[1])  # fmt: skip
    if "Not(Among(Target(0)))" not in t.targets[1]:
        raise Refused(m[0])
    return found


# ---- Auras that move ----


@rule(
    r"attach (target Aura) (?:that's )?attached to a (creature|permanent) to another \2(?: it can enchant)?"
)
@rule(
    r"attach (target Aura) (?:that's )?attached to a (creature or land) to another permanent of that type"
)
def move_aura(t: Text, m: re.Match[str]) -> list[str]:
    """It has to be able to enchant that. [CR 303.4j]"""
    of_type = "of that type" in m[0]
    what = t.target(m[1])
    [n] = re.findall(r"\d+", what)
    kinds = {"permanent": [], "creature": ["Type(Creature)"]}.get(
        m[2], ["OneOf([Type(Creature), Type(Land)])"]
    )
    t.targets[int(n)] = f'(what: [Subtype("Aura"), AttachedTo({listing(kinds)})])'
    slot = t.new_slot()

    def onto(kinds: list[str]) -> str:
        where = listing([*kinds, f"HostFor({what})", f"Not(Among(Host({what})))"])
        return f'Choose(from: {where}, slot: "{slot}")'

    if not of_type:
        choose = [onto(kinds)]
    else:
        # One that is a creature and a land can go to either.
        both = "Is(Host({0}), [Type({1})])"
        choose = [
            f"If(cond: AllOf([{both.format(what, 'Creature')}, {both.format(what, 'Land')}]), "
            f"then: [{onto(['OneOf([Type(Creature), Type(Land)])'])}], or_else: ["
            f"If(cond: {both.format(what, 'Creature')}, then: [{onto(['Type(Creature)'])}], "
            f"or_else: [{onto(['Type(Land)'])}])])"
        ]
    return [*choose, f'Attach(what: {what}, to: Slot("{slot}"))']


# ---- Who chooses ----


@rule(
    r"(target creature gains protection from the color of) its controller's (choice until end of turn)"
)
def color_of_theirs(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(f"{m[1]} your {m[2]}")
    if not found[0].startswith("ChooseWord(from: ") or len(t.targets) != 1:
        raise Refused(m[0])
    return [found[0].replace("(", "(who: Controller(Target(0)), ", 1), *found[1:]]


@rule(r"target player other than ~'s owner gains control of (?:it|~)")
def not_its_owner(t: Text, m: re.Match[str]) -> list[str]:
    who = t.target("target player")
    if t.targets != ["(what: [Player])"]:
        raise Refused(m[0])
    t.targets = ["(what: [Player, Not(Among(Owner(This)))])"]
    return [f"Lasting(what: This, does: [Control({who})], until: Forever)"]


@rule(rf"(tap|untap|put (?:an?|{NUM}) (?:{COUNTERS}) counters? on each of) up to X (target [^.]+?), where X is ([^.]+)")  # fmt: skip
def up_to_so_many(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:it|its|this way|that)\b", m[3]):
        raise Refused(m[0])
    n = t.value(m[3])
    found = t.clause(f"{m[1]} up to two {m[2]}")
    if len(t.targets) != 1 or t.targets[0].count(", max: N(2)") != 1:
        raise Refused(m[0])
    t.targets[0] = t.targets[0].replace(", max: N(2)", f", max: {n}")
    return found


@more(
    "static", r'As long as enchanted permanent is an Equipment, it has "(Equipped creature [^"]+)"'
)
def for_equipment(p: Parser, m: re.Match[str]) -> list[str]:
    """In what the Equipment gets, "equipped creature" is that of the Equipment."""
    host = "Host(This)"
    has = p.static(m[1])
    return [
        f'Static(what: [Among({host})], only_if: Is({host}, [Subtype("Equipment")]), '
        f"does: [Gain({listing(has)})])"
    ]


@more("static", r"As long as you control exactly one creature, that creature (gets? .+)\.")
def the_only_one(p: Parser, m: re.Match[str]) -> list[str]:
    yours = "[Type(Creature), ControlledBy(You)]"
    found = p.static(
        f"Creatures you control {m[1].replace('gets ', 'get ').replace(' has ', ' have ')}."
    )
    if len(found) != 1 or not found[0].startswith(f"Static(what: {yours}, does: "):
        raise Refused(m[0])
    only = f"what: {yours}, only_if: Compare(Count(All({yours})), Eq, N(1)), "
    return [found[0].replace(f"what: {yours}, ", only, 1)]


# ---- Distributed ----

HOW_MANY_OF = {
    "any number of": (0, None), "one or two": (1, 2), "one, two, or three": (1, 3),
    "up to two": (0, 2), "up to three": (0, 3), "up to four": (0, 4),
}  # fmt: skip


@rule(
    rf"distribute ({NUM}) ({COUNTERS}) counters among ({'|'.join(HOW_MANY_OF)}) (other )?target ([^.]+?)"
    r"(?:, where X is ([^.]+))?"
)
def distribute(t: Text, m: re.Match[str]) -> list[str]:
    """Each of them gets one at least. [CR 601.2d]"""
    if m[4] and (t.targets or t.spell or not t.other_is_this()):
        raise Refused("other than which")
    if m[6] and m[1] != "X":
        raise Refused(m[0])
    n = t.value(m[6]) if m[6] else t.amount(m[1])
    least, most = HOW_MANY_OF[m[3]]
    what = [*t.filters(m[5]), *(["Other"] if m[4] else [])]
    limit = f"N({most})" if most else n
    t.targets.append(f"(what: {listing(what)}, min: N({least}), max: {limit}, divide: {n})")
    t.players.append(False)
    return [f'PutCounters(kind: "{m[2]}", count: Divided, on: Target({len(t.targets) - 1}))']


# ---- One more of each ----


@rule(r"for each kind of counter on (target [^,]+), give that \w+(?: or player)? another counter of that kind")  # fmt: skip
def one_more_of_each(t: Text, m: re.Match[str]) -> list[str]:
    if m[1].endswith(" or player"):
        t.targets.append(
            f"(what: [OneOf([Player, AllOf([In(Battlefield), {', '.join(t.filters(m[1][7:-10]))}])])])".replace(
                ", ])", "])"
            )
        )
        t.players.append(False)
        return ["OneMoreOfEach(Target(0))"] if len(t.targets) == 1 else no(m[0])
    return [f"OneMoreOfEach({t.thing(m[1])})"]


def no(why: str) -> list[str]:
    raise Refused(why)
