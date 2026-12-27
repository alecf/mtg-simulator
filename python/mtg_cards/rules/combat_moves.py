"""Attacking, blocking and fighting: who has to, who can't, what it costs, when it is, and what
happens at the end of it. [CR 506-511, 701.14]"""

from __future__ import annotations

import re
from collections.abc import Callable

from ..parse import (
    COUNTERS,
    DURATIONS,
    LASTS,
    MANA,
    NUM,
    TIMES,
    Parser,
    Refused,
    Said,
    Text,
    against,
    all_of,
    describes,
    line_rule,
    listing,
    more,
    number,
    objects,
    rule,
    rule_about,
)
from .combat import aim, dealer

PLANESWALKERS = "All([Type(Planeswalker), ControlledBy(You)])"

# ---- When a spell can be cast ----

CASTING = TIMES | {
    "during the declare attackers step": "During(DeclareAttackers)",
    "during your turn before attackers are declared": TIMES[
        "during your turn, before attackers are declared"
    ],
    "before the combat damage step": "Combat(before: Some(CombatDamage))",
    "after combat": "Combat(after: Some(PostcombatMain))",
    "before combat or during combat before blockers are declared": TIMES[
        "before blockers are declared"
    ],
    "during an opponent's upkeep": "AllOf([TurnOf(Opponents), During(Upkeep)])",
}


@line_rule(
    r"Cast this spell only ([^.\"]+?)( on your turn| on an opponent's turn)?"
    r"(?: and only if ([^.\"]+))?\."
)
def cast_only(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 601.3]"""
    out = []
    if m[1].startswith("if "):
        out.append(Text(p).condition(m[1].removeprefix("if ")))
    elif m[1] in CASTING:
        out.append(CASTING[m[1]])
    else:
        raise Refused(m[0])
    if m[2]:
        out.append("TurnOf(You)" if "your" in m[2] else "TurnOf(Opponents)")
    if m[3]:
        out.append(Text(p).condition(m[3]))
    return [f"CastOnlyIf({c})" for c in out]


# ---- Attackers and blockers, as filters ----


def attacked(t: Text, p: str) -> str:
    """What somebody attacks: "you", "you or a planeswalker you control"."""
    if re.fullmatch(
        r"you (?:or a planeswalker|or planeswalkers|and/or planeswalkers) you control", p
    ):
        return f"Each([You, {PLANESWALKERS}])"
    if p in ("one of your opponents", "your opponents", "an opponent"):
        return "Opponents"
    if p in ("a planeswalker you control", "planeswalkers you control"):
        return PLANESWALKERS
    if p == "your opponents and/or planeswalkers they control":
        return "Each([Opponents, All([Type(Planeswalker), ControlledBy(Opponents)])])"
    if m := re.fullmatch(r"([A-Z][a-z]+)s you control", p):
        return f"All([Type(Planeswalker), {t.subtype(m[1])}, ControlledBy(You)])"
    return t.player(p)


WHOM = (
    r"you(?: (?:or a|or|and/or) planeswalkers? you control)?|one of your opponents|"
    r"your opponents(?: and/or planeswalkers they control)?|an opponent|a planeswalker you control|"
    r"[A-Z][a-z]+s you control|that player|enchanted player"
)


@more("filters", rf"(.+?)(?: (?:that's|that are|that is))? attacking ({WHOM})")
def attacking_whom(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), f"AttackingWhom({attacked(t, m[2])})"]


OBJECT = r"~|it|that creature|them|equipped creature|enchanted creature"


def fighter(t: Text, p: str) -> str:
    """What is blocked or blocks. If it left, that is what it was blocking then. [CR 608.2h]"""
    if p == "it" and t.it is None and not t.targets and not t.group:
        return "This"  # "{T}: ~ deals 1 damage to target creature blocking it."
    return t.thing(p)


@more(
    "filters",
    rf"(.+?) (?:(?:that's|that are|that is) )?(blocking|blocked by|blocking or blocked by|blocking or being blocked by)"
    rf" ({OBJECT})",
)
def blocking_what(t: Text, m: re.Match[str]) -> list[str]:
    it = fighter(t, m[3])
    how = {
        "blocking": f"BlockingWhat({it})",
        "blocked by": f"BlockedByWhat({it})",
        "blocking or blocked by": f"OneOf([BlockingWhat({it}), BlockedByWhat({it})])",
        "blocking or being blocked by": f"OneOf([BlockingWhat({it}), BlockedByWhat({it})])",
    }[m[2]]
    return [*t.filters(m[1]), how]


@more("filters", r"(.+?) (it's|~ is) blocking")
def it_blocks(t: Text, m: re.Match[str]) -> list[str]:
    it = fighter(t, "~" if "~" in m[2] else "it")
    return [*t.filters(m[1]), f"BlockedByWhat({it})"]


@more("filters", r"(?:attacking )?(un)?blocked (?:attacking )?(.+)")
def not_blocked(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[2]), "Unblocked" if m[1] else "Blocked"]


@more("filters", r"(.+?) (?:that|who) (attacked|didn't attack) this turn")
def has_attacked(t: Text, m: re.Match[str]) -> list[str]:
    if "In(" in str(found := t.filters(m[1])):
        raise Refused(m[0])
    return [*found, "Attacked" if m[2] == "attacked" else "Not(Attacked)"]


# ---- What is said about something for a while, or always ----


@more("says", r"can't (attack|block|attack or block) alone")
def not_alone(
    t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]
) -> None:
    """[CR 508.1c]"""
    for word in m[1].split(" or "):
        out.rules.append(f"Cant(what: {word.title()}Without(what: WHAT))")


@more("says", r"(?:can|may) be blocked only by (.+)")
@more("says", r"can't be blocked except by (.+)")
def only_blocked_by(
    t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]
) -> None:
    out.rules.append(f"Cant(what: Block(what: [Not({all_of(blockers(t, m[1]))})], whom: WHAT))")


@more("says", r"can't be blocked by (.+)")
def not_blocked_by(
    t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]
) -> None:
    out.rules.append(f"Cant(what: Block(what: {listing(blockers(t, m[1]))}, whom: WHAT))")


def blockers(t: Text, p: str) -> list[str]:
    if re.match(rf"(?:more|fewer|{NUM}|all|exactly|at|target)\b", p) or " or more " in p:
        raise Refused(f"blockers {p!r}")
    return against(t, re.sub(r" and/or ", " or ", p))


@more("says", r"can block only (.+)")
def blocks_only(
    t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]
) -> None:
    what = all_of(blockers(t, m[1]))
    out.rules.append(f"Cant(what: Block(what: WHAT, whom: [Not({what})]))")


@more("says", r"can't block (~|[A-Z][^.,]*)")
def not_block_these(
    t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]
) -> None:
    whom = "[This]" if m[1] == "~" else listing(blockers(t, m[1]))
    out.rules.append(f"Cant(what: Block(what: WHAT, whom: {whom}))")


@more("says", rf"can't attack ({WHOM}|its owner|its owner or planeswalkers its owner controls)")
def not_attack_whom(
    t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]
) -> None:
    if "owner" in m[1]:
        if not own:
            raise Refused(m[0])
        whom = "Owner(This)"
        if "planeswalkers" in m[1]:
            whom = f"Each([{whom}, All([Type(Planeswalker), ControlledBy({whom})])])"
        out.rules.append(f"Cant(what: Attack(what: WHAT, whom: Some({whom})))")
        return
    out.rules.append(f"Cant(what: Attack(what: WHAT, whom: Some({attacked(t, m[1])})))")


@more("says", rf"attacks? ({WHOM}) (?:each combat )?if able")
def must_attack_whom(
    t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]
) -> None:
    if m[1] != "you" and "planeswalker" in m[1] or "one of" in m[1] or "an " in m[1]:
        raise Refused(m[0])
    out.rules.append(f"Must(what: Attack(what: WHAT, whom: Some({attacked(t, m[1])})))")


@more("says", r"(attacks?|blocks?) (?:each combat )?if able")
def must(t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]) -> None:
    out.rules.append(f"Must(what: {m[1].rstrip('s').title()}(what: WHAT))")


@more("says", r"assigns? (?:its |their )?combat damage equal to (?:its|their) toughness rather than "
              r"(?:its|their) power")  # fmt: skip
def by_toughness(
    t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]
) -> None:
    """[CR 510.1a]"""
    out.own.append("UsesToughness(what: WHAT, to: [AssignDamage])")


@more("static", r"(?:As long as ([^.,]+), |(During your turn), )?(?:[Ee]ach (.+?)|(~|it|[Ee]nchanted creature|"
                r"[Ee]quipped creature)) assigns combat damage equal to its toughness rather than its power\.")  # fmt: skip
def toughness_always(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p, it="This")
    cond = "TurnOf(You)" if m[2] else t.condition(m[1]) if m[1] else ""
    if m[3]:
        what = listing(t.filters(m[3]))
    elif m[4] == "it" and not re.match(r"enchanted creature\b", m[1] or ""):
        raise Refused(m[0])
    else:
        what = "[This]" if m[4] == "~" else "[Among(Host(This))]"
    if cond:
        # The rule itself has no condition: only those for which it is so count.
        raise Refused("only sometimes")
    return [f"UsesToughness(what: {what}, to: [AssignDamage])"]


@more("static", r"You may have (~|(?:enchanted|equipped) creature) assign its combat damage as though it "
                r"weren't blocked\.")  # fmt: skip
def past_blockers(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"AssignsAsUnblocked([{'This' if m[1] == '~' else 'Among(Host(This))'}])"]


@more("static", r"[Cc]reatures with ([a-z]+walk) can be blocked as though they didn't have \1\.")
def no_walking(p: Parser, m: re.Match[str]) -> list[str]:
    """Each kind of landwalk is another ability, and this one is about one of them. [CR 702.14e]"""
    [walk] = p.keyword(m[1])
    if not (land := re.fullmatch(r"Landwalk\((\[.+\])\)", walk)):
        raise Refused(m[0])
    return [
        "BlockAsThough(what: [], whom: [], attackers: true, keyword: Landwalk, has: false, "
        f"land: {land[1]})"
    ]


# ---- This turn if able ----

SPAN = {"this turn": "", "this combat": ", until: EndOfCombat"}


def rules(what: list[str], span: str = "this turn") -> list[str]:
    return [f"Rules(rules: {listing(what)}{SPAN[span]})"]


def subject(t: Text, p: str) -> str:
    """Those that have to do something, as filters: a target of any kind, or others."""
    p = p[:1].lower() + p[1:]
    if re.match(r"(?:they|those)\b", p) and t.thing(p).startswith("All("):
        # A rule would count for later ones too, but these are the ones from before.
        raise Refused(p)
    if re.search(r"^(?!target |up to ).* target (?:player|opponent) controls$", p):
        return listing(t.filters(re.sub(r"^(?:each|all) ", "", p)))
    what = aim(t, p) if re.search(r"\btarget\b", p) and " controls" not in p else objects(t, p)
    if t.players and "target" in p and " controls" not in p and t.players[-1]:
        raise Refused(p)
    return describes(what)


@rule(r"([^.,\"]+?) (attacks?|blocks?|must be blocked|must attack|must block)(?: (target opponent|you|that player))? "
      r"(this turn|this combat) if able")  # fmt: skip
def if_able(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:gets?|gains?|and|has|have|may|if|unless)\b", m[1]):
        raise Refused(m[0])
    what = subject(t, m[1])
    verb = m[2].removeprefix("must ")
    if verb == "be blocked":
        if m[3]:
            raise Refused(m[0])
        return rules([f"Must(what: BeBlocked(what: {what}))"], m[4])
    if m[3]:
        if verb.startswith("block"):
            raise Refused(m[0])
        whom = aim(t, m[3]) if m[3].startswith("target") else t.player(m[3])
        return rules([f"Must(what: Attack(what: {what}, whom: Some({whom})))"], m[4])
    return rules([f"Must(what: {verb.rstrip('s').title()}(what: {what}))"], m[4])


@rule(r"(?:(you may have) )?((?:up to one |another )?target [^.,\"]+?|that creature|it) blocks? ((?:target |another target )[^.,\"]+?|~|it|that [a-z]+|that [A-Z]\w+) "
      r"(this turn|this combat) if able")  # fmt: skip
def blocks_this(t: Text, m: re.Match[str]) -> list[str]:
    known = f"[Among({t.thing('it')})]" if m[3] == "it" else None
    what = subject(t, m[2])
    if m[3] == "~":
        whom = "[This]"
    elif known:
        whom = known
    elif "target" in m[3]:
        whom = subject(t, m[3])
    else:
        raise Refused(m[0])
    found = rules([f"Must(what: Block(what: {what}, whom: {whom}))"], m[4])
    return [f"May(then: {listing(found)})"] if m[1] else found


@rule(
    r"all creatures able to block ([^.,\"]+?)(?: (this turn|this combat))? do so(?: (this turn|this combat))?"
)
def all_block(t: Text, m: re.Match[str]) -> list[str]:
    if bool(m[2]) == bool(m[3]):
        raise Refused(m[0])
    whom = "[This]" if m[1] == "~" else subject(t, m[1])
    return rules([f"Must(what: Block(whom: {whom}))"], m[2] or m[3])


@rule(
    r"((?:up to one )?target [^.,\"]+?|that creature|~) can't (block|be blocked by) (~|target [^.,\"]+?|that creature|it) this turn"
)
def one_not_other(t: Text, m: re.Match[str]) -> list[str]:
    known = f"[Among({t.thing(m[3])})]" if m[3] in ("it", "that creature") else None
    first = "[This]" if m[1] == "~" else subject(t, m[1])
    if m[3] == "~":
        second = "[This]"
    elif known:
        second = known
    else:
        second = subject(t, m[3])
    a, b = (first, second) if m[2] == "block" else (second, first)
    return rules([f"Cant(what: Block(what: {a}, whom: {b}))"])


@rule(r"([^.,\"]+?) can't be blocked this turn except by ([^.,\"]+)")
def except_by(t: Text, m: re.Match[str]) -> list[str]:
    what = "[This]" if m[1] == "~" else subject(t, m[1])
    those = all_of(blockers(t, m[2]))
    return rules([rule_about(f"Cant(what: Block(what: [Not({those})], whom: WHAT))", what)])


@rule(r"([^.,\"]+?) can't be blocked by ([^.,\"]+) this turn")
def not_by(t: Text, m: re.Match[str]) -> list[str]:
    if "target" in m[2]:
        raise Refused(m[0])  # Whose they are would be a target as well.
    what = "[This]" if m[1] == "~" else subject(t, m[1])
    return rules(
        [rule_about(f"Cant(what: Block(what: {listing(blockers(t, m[2]))}, whom: WHAT))", what)]
    )


# ---- What attacking costs ----

EACH = (
    r"for each (?:creature they control that's attacking (?P<whom>you(?: or a planeswalker you control)?|a planeswalker "
    r"you control)|of those creatures|attacking creature they control)"
)
TAX = (
    rf"(?P<what>[^.,\"]*?[Cc]reatures[^.,\"]*?) can't attack(?: (?P<at>{WHOM}))? unless their controller pays "
    rf"(?P<cost>{MANA}|\d+ life) {EACH}(?:, where X is (?P<x>[^.\"]+))?"
)


def tax(t: Text, m: re.Match[str]) -> str:
    """[CR 508.1h]"""
    at, each = m["at"], m["whom"]
    if each and at and attacked(t, each) != attacked(t, at):
        raise Refused(m[0])
    p = m["what"][:1].lower() + m["what"][1:]
    what = t.filters(re.sub(r"^all ", "", p))
    parts = [f"what: {listing(what)}"] if what != ["Type(Creature)"] else []
    if at:
        parts.append(f"whom: {attacked(t, at)}")
    cost = m["cost"]
    if m["x"]:
        if cost != "{X}":
            raise Refused(m[0])
        parts += ['cost: [Mana("{1}")]', f"times: {t.value(m['x'])}"]
    elif "X" in cost:
        raise Refused(m[0])
    elif cost.endswith("life"):
        parts.append(f"cost: [Life(N({cost.split()[0]}))]")
    else:
        parts.append(f'cost: [Mana("{cost}")]')
    return f"AttackCost({', '.join(parts)})"


@more("static", TAX + r"\.")
def attack_cost(p: Parser, m: re.Match[str]) -> list[str]:
    return [tax(Text(p, it="This"), m)]


@rule(rf"(?P<when>{LASTS}), {TAX}")
def attack_cost_now(t: Text, m: re.Match[str]) -> list[str]:
    until = DURATIONS[m["when"]]
    end = "" if until == "EndOfTurn" else f", until: {until}"
    return [f"Rules(rules: [{tax(t, m)}]{end})"]


@more("static", rf"~ can't (attack|block|attack or block) unless you pay ({MANA})\.")
def own_cost_to_fight(p: Parser, m: re.Match[str]) -> list[str]:
    if "X" in m[2]:
        raise Refused(m[0])
    words = m[1].split(" or ")
    return [f'{w.title()}Cost(what: [This], cost: [Mana("{m[2]}")])' for w in words]


# ---- Exerting ----


@more("static", r"You may exert ~ as (?:it|~) attacks\.(?: When you do, (.+))?")
def exerts(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 701.43]"""
    if not m[1]:
        return ["MayAsAttacks(cost: [Exert])"]
    body = m[1] if m[1].endswith((".", '."')) else m[1] + "."
    return [f"MayAsAttacks(cost: [Exert], body: {Text(p, it='This').body(body)})"]


# ---- Fights ----


@rule(r"([^.,\"]+?) (?:each )?fights? ([^.,\"]+)")
def fight(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.14]"""
    if re.search(r"\b(?:may|if|and|gets?|gains?|then|before|unless)\b", m[1] + " " + m[2]):
        raise Refused(m[0])
    first = aim(t, m[1]) if "target" in m[1] else dealer(t, m[1])
    if m[2] == "each other":
        at = re.fullmatch(r"Target\((\d+)\)", first)
        if not at or "max: N(2)" not in t.targets[int(at[1])]:
            raise Refused(m[0])
        raise Refused("which one is the other")
    if first.startswith(("All(", "Each(")) or "max" in str(t.targets) and first != "This":
        raise Refused(f"several fight: {m[0]!r}")
    if "target" in m[2]:
        n = len(t.targets)
        second = aim(t, m[2])
        if t.players[-1]:
            raise Refused(m[0])
        most = re.search(r"max: (N\(\d+\)|[^,)]+)", t.targets[n])
        if most and most[1] != "N(1)":
            raise Refused(f"several fight: {m[0]!r}")
        if re.match(r"(?:another|other|up to one other) ", m[2]) and first != "Target(0)" and n:
            raise Refused("other than which")
        if re.match(r"(?:another|other|up to one other) ", m[2]) and not n and first != "This":
            t.targets[n] = t.targets[n].replace("Other", f"Not(Among({first}))")
    else:
        second = t.thing(m[2])
    if first == second:
        raise Refused(m[0])
    return [f"Fight({first}, {second})"]


# ---- During and after combat ----


@more("condition", r"you've been attacked this step")
def been_attacked(t: Text, m: re.Match[str]) -> str:
    """Only this step has attacks in it, so that is all of this combat. [CR 508.1]"""
    attacks = "Attacks(what: [Type(Creature)], whom: [Among(You)])"
    return f"AllOf([During(DeclareAttackers), Happened(when: {attacks}, during: Combat)])"


@rule(r"remove ([^.,\"]+) from combat")
def out_of_combat(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 506.4]"""
    what = aim(t, m[1]) if "target" in m[1] else t.thing(m[1])
    return [f"RemoveFromCombat({what})"]


@rule(r"([^.,\"]+) becomes? blocked")
def made_blocked(t: Text, m: re.Match[str]) -> list[str]:
    return [f"BecomeBlocked({t.thing(m[1])})"]


@rule(
    r"(?:after this (?:main phase|combat phase|phase|combat), )?there is an additional combat phase"
    r"(?: after this (?:phase|combat phase|main phase|combat))?( followed by an additional main phase)?"
)
def another_combat(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 500.8]"""
    if m[0].count("after this") != 1:
        raise Refused(m[0])
    extra = f"Extra(what: [Combat{', Main' if m[1] else ''}])"
    # In another phase than the one that it names, it does nothing.
    if "this main phase" in m[0]:
        now = "AnyOf([During(PrecombatMain), During(PostcombatMain)])"
    elif re.search(r"this combat\b", m[0]):
        now = "Combat(during: true)"
    else:
        return [extra]
    return [f"If(cond: {now}, then: [{extra}])"]


END_OF_COMBAT = "Step(step: EndCombat, whose: Players)"
KEEPS = (
    r"Now\((?:Triggering|This|Target\(\d+\)|Host\(This\))\)"
    r"|Target\(\d+\)|TriggeringOther|TriggeringPlayer|\bTriggering\b|Host\(This\)"
)


def postponed(t: Text, text: str, when: str) -> list[str]:
    """Does this later. What it is about now is what it will be about then. [CR 603.7]"""
    if re.match(r"(?:if|when|whenever|at|you may|the next) ", text, re.I):
        raise Refused(text)
    told = listing(t.effects(f"{text}."))
    # "Exile it, then return it": where the first of these has put it is known then.
    known = told.replace("Now(This)", "") if ", then " in text else told
    known = re.sub(r'Stored\("flip"\)', "", known) if 'FlipCoin(slot: "flip")' in told else known
    if re.search(r"Triggering(?:Amount|Player)|Stored\(|\bX\b|Paid\(|Defender|Now\(", known):
        raise Refused(f"what it is by then: {text!r}")
    if t.gone and re.search(r"\bThis\b", told):
        # The object that it has become. [CR 400.7]
        if told.count("This") != told.count("Move(what: This,"):
            raise Refused(f"what it is by then: {text!r}")
        told = told.replace("Move(what: This,", "Move(what: Now(This),")
    out = []
    # What has been moved is followed only until this has resolved, so it is noted where it is now.
    moved = dict.fromkeys(re.findall(r'Slot\("(?!made")[^"]+"\)', told))
    others = dict.fromkeys(re.findall(KEEPS, told))
    for ref in [r for r in moved if f"slot: {r[5:-1]}" not in told] + list(others):
        slot = t.new_slot()
        out.append(f'Note(what: {ref}, slot: "{slot}")')
        told = re.sub(rf"{re.escape(ref)}(?!\w)", f'Slot("{slot}")', told)
    if "Now(" in told:
        raise Refused(f"what it is by then: {text!r}")
    return [*out, f"Delayed(ability: (when: {when}, body: (effects: {told})))"]


@rule(r"([^\"]+?) at (?:this turn's next )?end of combat(, then [^.\"]+)?")
def when_combat_ends(t: Text, m: re.Match[str]) -> list[str]:
    if ". " in m[1]:
        raise Refused(m[0])
    return postponed(t, m[1] + (m[2] or ""), END_OF_COMBAT)


@rule(r"flip a coin at end of combat\. (If you (?:win|lose) the flip, [^.\"]+)")
def flipped_as_combat_ends(t: Text, m: re.Match[str]) -> list[str]:
    """What the flip decides happens then, too."""
    return postponed(t, f"flip a coin. {m[1]}", END_OF_COMBAT)


@rule(r"at (?:this turn's next )?end of combat, ([^.\"]+)")
def as_combat_ends(t: Text, m: re.Match[str]) -> list[str]:
    return postponed(t, m[1], END_OF_COMBAT)


@rule(rf"remove ({NUM}) ({COUNTERS}) counters? from (it|that creature)")
def fewer_counters(t: Text, m: re.Match[str]) -> list[str]:
    n = t.x() if m[1] == "X" else number(m[1])
    return [f'RemoveCounters(kind: "{m[2]}", count: {n}, from: {t.thing(m[3])})']


# ---- What was so ----


@more("condition", r"you attacked with (?:a|one or more) (.+?) this turn")
def attacked_with(t: Text, m: re.Match[str]) -> str:
    return f"Happened(when: Attacks(what: {listing([*t.filters(m[1]), 'ControlledBy(You)'])}))"


@more("condition", r"you didn't attack(?: with a creature)? this turn")
def stayed_home(t: Text, m: re.Match[str]) -> str:
    return "Compare(AttackedWith(You), Eq, N(0))"


@more("condition", rf"you attacked with ({NUM}) or more creatures this turn")
def attacked_with_many(t: Text, m: re.Match[str]) -> str:
    return f"Compare(AttackedWith(You), Ge, {number(m[1])})"


@more("condition", r"a creature is attacking")
def some_attack(t: Text, m: re.Match[str]) -> str:
    return "Exists([Type(Creature), Attacking])"


@more("condition", r"it's (?:a|your) combat phase")
def in_combat(t: Text, m: re.Match[str]) -> str:
    return (
        "AllOf([TurnOf(You), Combat(during: true)])" if "your" in m[0] else "Combat(during: true)"
    )
