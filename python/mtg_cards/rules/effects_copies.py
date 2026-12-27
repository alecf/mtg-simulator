"""Copies: what "except" says, becoming and entering as a copy, and copying spells and abilities.
[CR 707]"""

from __future__ import annotations

import re

from ..parse import (
    COLOR_WORDS,
    COLORS,
    COUNTERS,
    DURATIONS,
    GIVER,
    LASTS,
    NUM,
    TYPES,
    Parser,
    Refused,
    Text,
    abilities_in,
    hide,
    line_rule,
    listing,
    more,
    rule,
    show,
    subtypes,
    words,
)

IT = (
    r"(?:it|he|she|they|the tokens?|that token|those tokens|the cop(?:y|ies)|those creatures|"
    r"the creatures?)"
)
#: Where the next thing is said: "it isn't legendary, is an artifact ..., and has myriad".
SAYS = (
    rf"(?:{IT}(?:'s|'re| (?:is|are|has|have|isn't|aren't|enters?|loses?|doesn't|don't))\b|"
    r"(?:its|his|her|their) (?:name|power|toughness|starting)\b|"
    r"(?:is|are|isn't|aren't|has|have|loses?|enters?) |if )"
)
BE = rf"(?:{IT}(?:'s|'re| is| are)|is|are)"
HAVE = rf"(?:(?:{IT} )?(?:has|have))"


class Exceptions:
    """What comes after "except", as `Except`s."""

    def __init__(self, t: Text, *, enters: bool) -> None:
        #: `enters`: it enters the battlefield as a copy, so it can enter with counters, too.
        self.t, self.enters = t, enters
        self.does: list[str] = []
        self.others: list[str] = []
        self.counters: list[str] = []

    def read(self, text: str) -> None:
        shown, quotes = hide(text.strip())
        shown = re.sub(r"~(?:'s)? name is\b", "its name is", shown)
        shown = re.sub(r"~ (?=(?:is|has)\b)", "it ", shown)
        for part in re.split(rf",? and,? (?={SAYS})|, (?={SAYS})", shown):
            self.part(part, quotes)

    def part(self, p: str, quotes: list[str]) -> None:
        if re.fullmatch(rf"(?:{IT} (?:isn't|aren't)|{BE} not|isn't|aren't) legendary", p):
            self.does.append("Supertypes(lose: [Legendary])")
        elif m := re.fullmatch(rf"{BE} ((?:legendary|snow)(?: and snow)?) in addition to (?:its|his|her|their) other types", p):  # fmt: skip
            self.does.append(f"Supertypes(add: {listing(w.title() for w in m[1].split(' and '))})")
        elif re.fullmatch(rf"{BE} legendary", p):
            self.does.append("Supertypes(add: [Legendary])")
        elif m := re.fullmatch(r"(?:its|his|her|their) name is (~|[A-Z][\w' ,-]+)", p):
            self.does.append(f'Name("{self.t.cards.name if m[1] == "~" else m[1]}")')
        elif p == "its power and toughness are equal to ~'s power and toughness":
            self.does.append("Base(power: Power(This), toughness: Toughness(This))")
        elif m := re.fullmatch(rf"{HAVE} (.+)", p):
            self.has(m[1], quotes)
        elif m := re.fullmatch(
            rf"(?:{IT} )?enters? with (an|{NUM}) additional ({COUNTERS}) counters? on (?:it|them)"
            r"(?: if (?:it's|he's|she's) an? (creature|planeswalker))?",
            p,
        ):
            kind, n = m[2], "N(1)" if m[1] == "an" else self.t.amount(m[1])
            self.counted(kind, n, m[3])
        elif m := re.fullmatch(r"if it's an? (creature|planeswalker), (.+)", p):
            self.if_is(m[1], m[2], quotes)
        elif re.fullmatch(rf"{IT} (?:has|have) no mana cost", p):
            self.others.append("NoManaCost")
        elif re.fullmatch(r"it doesn't copy that creature's color", p):
            self.others.append("KeepsColor")
        elif m := re.fullmatch(rf"(?:{IT} )?loses? ([a-z ]+)", p):
            if m[1] == "all other card types":
                # Which types those are has been said before, without "in addition".
                if not any(re.match(r"CardTypes\((?!.*keep)", d) for d in self.does):
                    raise Refused(p)
            else:
                [ability] = abilities_in(self.t, m[1])
                if not (k := re.fullmatch(r"Keyword\((\w+)\)", ability)):
                    raise Refused(p)
                self.does.append(f"Lose([{k[1]}])")
        elif m := re.fullmatch(rf"{BE} (?:an? )?(.+)", p):
            self.being(show(m[1], quotes))
        else:
            raise Refused(f"except {p!r}")

    def has(self, text: str, quotes: list[str]) -> None:
        if re.search(r"\bno mana cost\b", text):
            self.others.append("NoManaCost")
            return
        this = re.fullmatch(r"(?:(.+?),? and )?this ability(?: and (.+))?", text)
        for said in (this[1], this[2]) if this else (text,):
            if said:
                self.gain(show(said, quotes))
        if this:
            self.others.append("ThisAbility")

    def gain(self, text: str) -> None:
        # In it, "this creature" is the copy, which this is, or is as well.
        found = abilities_in(self.t, text.replace(GIVER, "~"))
        self.does.append(f"Gain({listing(found)})")

    def counted(self, kind: str, n: str, only: str | None) -> None:
        c = "" if n == "N(1)" else f", count: {n}"
        if self.enters:
            found = f'Counters(kind: "{kind}"{c})'
            if only:
                found = f"IfIs(what: [{TYPES[only]}], then: [{found}])"
            self.others.append(found)
        elif only:
            raise Refused(f"counters if it's a {only}")
        else:
            self.counters.append(f'("{kind}", {n})')

    def if_is(self, kind: str, said: str, quotes: list[str]) -> None:
        if not self.enters:
            raise Refused(f"if it's a {kind}")
        then = Exceptions(self.t, enters=True)
        then.part(said, quotes)
        self.others.append(f"IfIs(what: [{TYPES[kind]}], then: {then.all()})")

    def being(self, text: str) -> None:
        """ "1/1 green Frog", "4/4 Dragon creature with flying in addition to its other types"."""
        m = re.fullmatch(
            r"(?P<legend>legendary )?(?:(?P<p>\d+)/(?P<t>\d+) ?)?"
            rf"(?P<colors>(?:{COLOR_WORDS}(?:(?:, |,? and ){COLOR_WORDS})*|colorless)\b ?)?"
            r"(?P<names>(?:[A-Z][\w'-]* ?)*)(?P<types>(?:(?:artifact|enchantment|creature|land)s?\b ?)*)"
            r"(?:named (?P<name>[A-Z][\w' -]*?) ?)?(?:with (?P<has>.+?) ?)?"
            r"(?:in addition to (?:its|his|her|their) other (?P<kept>colors and types|creature types|types))?"
            r"(?P<has2> with .+)?",
            text,
        )
        if not m or not re.sub(r"in addition.*", "", text).strip():
            raise Refused(f"except it's {text!r}")
        kept, names = m["kept"], m["names"].strip()
        types = [w.removesuffix("s").title() for w in m["types"].split()]
        if m["legend"]:
            self.does.append("Supertypes(add: [Legendary])")
        if types:
            # Something that becomes an "artifact creature" keeps its other types. [CR 205.1b]
            keep = kept or types == ["Artifact", "Creature"]
            self.does.append(f"CardTypes(types: {listing(types)}{', keep: true' if keep else ''})")
        if names:
            kinds = listing(f'"{k}"' for k in subtypes(self.t, names))
            self.does.append(f"Subtypes(types: {kinds}{', keep: true' if kept else ''})")
        if colors := (m["colors"] or "").strip():
            these = [] if colors == "colorless" else [COLORS[w] for w in words(colors)]
            keep = kept == "colors and types"
            self.does.append(f"Colors(colors: {listing(these)}{', keep: true' if keep else ''})")
        if m["p"]:
            self.does.append(f"Base(power: N({m['p']}), toughness: N({m['t']}))")
        if m["name"]:
            self.does.append(f'Name("{m["name"]}")')
        for has in (m["has"], m["has2"]):
            if has:
                self.gain(has.removeprefix(" with "))

    def all(self) -> str:
        return listing([*([f"Is({listing(self.does)})"] if self.does else []), *self.others])


@more("excepted", r"((?s:.+))")
def excepted(t: Text, m: re.Match[str]) -> str:
    """For a copy that doesn't enter that way: it becomes one, or it is a token or a spell."""
    return excepting(t, m[1])


@line_rule(
    r"[Yy]ou may have ~ enter (tapped )?as a copy of (?:any|an?|another) ([^.]+?)( on the battlefield)?"
    r"(?:, except ((?:[^\"]|\"[^\"]+\")+?))?(?:\. When you do, (.+))?\.?"
)
def enter_as(p: Parser, m: re.Match[str]) -> list[str]:
    """ "You may have this creature enter as a copy of any creature on the battlefield"."""
    t = Text(p, it="This")
    what = t.filters(m[2])
    if t.used_x:
        raise Refused(m[2])
    if "mana spent to cast" in m[2]:
        p.x_said = True  # Whatever X was, it was paid.
    but = ""
    if m[4]:
        found = Exceptions(Text(p, it="This", has_x=True), enters=True)
        found.read(m[4].removesuffix("."))
        p.x_said |= found.t.used_x
        but = f", except: {found.all()}"
    then = ""
    if m[5]:
        after = Text(p, it="This", that_other='Slot("it")')
        then = f", then: [Reflexive(body: {after.body(re.sub(r'the copied creature', 'that creature', m[5]) + '.')})]"
    copy = f'CopyOf(of: Slot("it"){but}{then})'
    change = f"Change([{copy}])"
    if m[1]:
        # Only if it does so.
        there = [f for f in what if f.startswith("In(")]
        cond = f"Exists({listing([*there, 'Among(Slot("it"))'])})"
        change = f"If(cond: {cond}, then: [Change([Tapped, {copy}])])"
    return [
        f'Replace(would: Enter(), does: [First([Choose(from: {listing(what)}, min: N(0), slot: "it"),'
        f" {change}])])"
    ]


# ---- Becoming a copy ----


@rule(
    rf"(?:({LASTS}), )?(.+?) becomes? (?:a cop(?:y|ies)) of (.+?)(?: ({LASTS}))?"
    r"(?:,? except ((?:[^\"]|\"[^\"]+\")+?))?"
)
def becomes_copy(t: Text, m: re.Match[str]) -> list[str]:
    if m[1] and m[4]:
        raise Refused(m[0])
    what = t.thing(m[2])
    first = len(t.targets)
    said, first_ = m[3], []
    if re.search(r"\b(?:another|a second) target\b", said) and first:
        # Other than the one that becomes a copy.
        if what != "Target(0)" or first != 1 or "max" in t.targets[0]:
            raise Refused("other than which")
        of = t.thing(re.sub(r"\b(?:another|a second) target\b", "target", said))
        t.targets[-1] = re.sub(r"^\(what: \[(.+?)\](?=[,)][^\]]*$)", r"(what: [\1, Not(Among(Target(0)))]", t.targets[-1])  # fmt: skip
        if "Not(Among(Target(0)))" not in t.targets[-1]:
            raise Refused("other than which")
    elif what == "This" and (o := re.fullmatch(r"(up to one )?(?:an)?other target (.+)", said)):
        # Other than this, whatever the event was about.
        of = t.target(f"{o[1] or ''}target {o[2]}")
        t.targets[-1] = t.targets[-1].replace("(what: [", "(what: [Other, ", 1).replace(", ]", "]")
    elif what == "This" and (o := re.fullmatch(r"another (.+? you control)", said)):
        slot = t.new_slot()
        first_ = [f'Choose(from: {listing([*t.filters(o[1]), "Other"])}, slot: "{slot}")']
        of = f'Slot("{slot}")'
    elif said == "that card" and re.match(r"Moves\(.*to: Graveyard\)$", t.when):
        if t.it != "Triggering" or t.together or t.targets:
            raise Refused(said)
        of = "Now(Triggering)"
    else:
        of = t.thing(said)
    if (
        of == what == "Target(0)"
        and said == "that creature"
        and not t.notes.get("picked many", "yes")
    ):
        of = 'Slot("chosen")'  # "Choose a creature. Target creature becomes a copy of that creature."
    if of.startswith("All(") or of == what:  # "It" is something else than what is changed.
        raise Refused(said)
    but_ = m[5]
    if what == "This":
        # "He" is the one that becomes the copy.
        but_ = but_ and re.sub(r"(?<!\w)~ (?=(?:has|is|isn't|loses|enters)\b)", "it ", but_)
        but_ = but_ and re.sub(r"(?<!\w)~ name is", "its name is", but_)
        t.unclear |= bool(t.targets) or t.it not in (None, "This")  # What "it" is from here on.
    but = f", except: {excepting(t, but_)}" if but_ else ""
    lasts = m[1] or m[4]
    until = f", until: {DURATIONS[lasts]}" if lasts else ""
    who = "" if what == "This" else f"what: {what}, "
    return [*first_, f"BecomeCopy({who}of: {of}{but}{until})"]


def excepting(t: Text, text: str) -> str:
    found = Exceptions(t, enters=False)
    found.read(text)
    if found.counters:
        raise Refused("counters")
    return found.all()


@rule(r"(?:(until [^,]+), )?you may have (~|it) become a copy of (.+)")
def may_become_copy(t: Text, m: re.Match[str]) -> list[str]:
    when = f"{m[1]}, " if m[1] else ""
    return [f"May(then: {listing(t.clause(f'{when}{m[2]} becomes a copy of {m[3]}'))})"]


# ---- Copying spells and abilities ----

NEW = (
    r"(?P<new>(?:\. You may choose|,? and (?:you )?may choose) (?:new targets for the cop(?:y|ies)|"
    r"a new target for (?:the|that) copy))?"
)
TIMES = rf"(?P<times> (?:twice|{NUM} times)| for each [^.]+?)?"


KINDS = {
    "artifact": "Type(Artifact)", "creature": "Type(Creature)", "land": "Type(Land)",
    "enchantment": "Type(Enchantment)",
}  # fmt: skip


def on_stack(t: Text, p: str) -> list[str]:
    """ "Instant or sorcery spell you control", "activated or triggered ability"."""
    if m := re.fullmatch(
        r"(activated or triggered|triggered or activated|triggered|activated) ability( you control)?",
        p,
    ):
        kinds = {"triggered": "TriggeredAbility", "activated": "ActivatedAbility"}
        what = kinds.get(m[1]) or "OneOf([ActivatedAbility, TriggeredAbility])"
        return ["In(Stack)", what, *(["ControlledBy(You)"] if m[2] else [])]
    if p == "spell you control that wasn't cast":
        return ["In(Stack)", "Spell", "ControlledBy(You)", "Not(WasCast(Players))"]
    if m := re.fullmatch(r"(.+ ability(?: you control)?) from an? ([a-z]+) source", p):
        kind = t.adjective(m[2]) or t.kind(m[2], dict(KINDS), False)
        if not kind or ";" in kind:
            raise Refused(p)
        return [*on_stack(t, m[1]), f"SourceIs([{kind}])"]
    if p == "instant spell, sorcery spell, activated ability, or triggered ability":
        return ["In(Stack)", "OneOf([AllOf([Spell, OneOf([Type(Instant), Type(Sorcery)])]), ActivatedAbility, TriggeredAbility])"]  # fmt: skip
    m = re.fullmatch(
        r"(?:(.+?) )?spell( you control| an opponent controls| you don't control)?"
        r"(?: with mana value (?:(\d+) or (less|greater)|(X)))?( with a single target)?( that targets you)?",
        p,
    )
    if not m:
        raise Refused(f"spell {p!r}")
    out = ["In(Stack)", "Spell", *(t.noun(m[1], card=True) if m[1] else [])]
    if m[2]:
        out.append({"y": "ControlledBy(You)", "a": "ControlledBy(Opponents)"}[m[2][1]]
                   if "don't" not in m[2] else "Not(ControlledBy(You))")  # fmt: skip
    if m[3]:
        out.append(f"ManaValue({'Le' if m[4] == 'less' else 'Ge'}, N({m[3]}))")
    if m[5]:
        out.append(f"ManaValue(Eq, {t.x()})")
    if m[6]:
        out.append("TargetCount(Eq, 1)")
    if m[7]:
        out.append("Targets([Among(You)])")
    return out


@rule(
    r"(?P<may>you may )?(?:you )?copy (?P<what>it|that spell|that ability|that spell or ability|this spell|~|"
    rf"(?:up to one )?target [^.\"]+?){TIMES}(?:,? except (?:that )?(?P<but>(?:[^.\"]|\"[^\"]+\")+?))?{NEW}"
)
def copy_spell(t: Text, m: re.Match[str]) -> list[str]:
    p = m["what"]
    if "target " in p:
        few = p.startswith("up to one ")
        what = on_stack(t, p.removeprefix("up to one ").removeprefix("target "))
        t.targets.append(f"(what: {listing(what)}{', min: N(0)' if few else ''})")
        t.players.append(False)
        of = f"Target({len(t.targets) - 1})"
    elif p in ("this spell", "~"):
        if not t.spell:
            raise Refused(m[0])
        of = "This"
    else:
        of = the_copied(t, p)
    n, times = "", (m["times"] or "").strip()
    if times.startswith("for each "):
        if "could target" in times:
            raise Refused(times)
        n = t.each(times.removeprefix("for each "))
    elif times:
        n = "N(2)" if times == "twice" else t.amount(times.removesuffix(" times"))
    but = ""
    if m["but"]:
        said = re.sub(
            r"^it isn't legendary if the spell is legendary$", "it isn't legendary", m["but"]
        )
        but = f", except: {excepting(t, said)}"
    found = (
        f"Copy(what: {of}{f', count: {n}' if n and n != 'N(1)' else ''}"
        f"{', new_targets: true' if m['new'] else ''}{but})"
    )
    return [f"May(then: [{found}])"] if m["may"] else [found]


def the_copied(t: Text, p: str) -> str:
    """What "it" or "that spell" is: the spell that was cast, or one that was targeted."""
    spells = [i for i, x in enumerate(t.targets) if "In(Stack)" in x]
    if spells:
        if len(spells) > 1 or (p == "it" and len(t.targets) > 1) or "max" in t.targets[spells[0]]:
            raise Refused(f"which one is {p!r}")
        return f"Target({spells[0]})"
    if re.match(r"Casts\(", t.when) and (p == "that spell" or (p == "it" and not t.targets)):
        if t.together or p == "it" and (t.it not in (None, "Triggering") or t.unclear):
            raise Refused(f"which one is {p!r}")
        return "Triggering"
    if p == "it" and t.spell and "when you cast this spell" in t.cards.about.lower():
        return "This"
    raise Refused(f"what is {p!r}")


@rule(r"copy (?:it|that spell) for each other (creature) (.+?) that the spell could target\. Each copy targets a different one of those creatures")  # fmt: skip
def copy_for_each(t: Text, m: re.Match[str]) -> list[str]:
    if not re.match(r"Casts\(", t.when) or t.targets:
        raise Refused(m[0])
    those = t.filters(f"{m[1]} {m[2]}")
    if "TargetsOnly([This])" not in t.when:
        raise Refused("other than which")
    return [f"Copy(what: Triggering, each: All({listing([*those, 'Other'])}))"]
