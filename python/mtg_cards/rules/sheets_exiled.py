"""Cards "exiled with" an object, which its other abilities are about. [CR 607.2a, 607.2b, 607.3]

What is said of them finds them as `Linked("exiled")`. Afterwards everything that this card exiles is linked, by
`link_up`; if nothing is, the card is refused.
"""

from __future__ import annotations

import re

from mtg_cards.parse import (
    COUNTERS,
    NUM,
    OF_FACE,
    Parser,
    Refused,
    Text,
    line_rule,
    listing,
    more,
    number,
    rule,
)

from .library import EXILED, exiled_before, kind_of

THESE = f"Those({EXILED}, [In(Exile)])"


# ---- What exiles them ----


def closing(text: str, start: int) -> int:
    """The index after the parenthesis that closes the first one from here on."""
    depth, quoted = 0, False
    for i in range(start, len(text)):
        c = text[i]
        if c == '"' and text[i - 1] != "\\":
            quoted = not quoted
        elif not quoted:
            depth += (c in "([") - (c in ")]")
            if depth == 0 and c in ")]":
                return i + 1
    raise Refused(text)


#: These have links of their own that are called the same.
OWN_LINK = re.compile(r'word: (?:Hideaway|Imprint)|Link\("exiled"\)')


#: What is asked of them besides being there. A card that is exiled face down is like nothing. [CR 406.3a]
KIND = r"\b(?:Type|Subtype|Supertype|Color|Colorless|Multicolored|ManaValue|Power|NameOf|HasX)\b"
OF_A_KIND = re.compile(
    rf'{KIND}[^\]]*Among\(Linked\("exiled"\)|Among\(Linked\("exiled"\)\)[^\]]*{KIND}'
    rf'|Linked\("exiled"\), \[In\(Exile\)[^\]]*{KIND}'
    r'|(?:ManaValue|Power|ColorsOf|NameOf|CopyOf|GainActivated)\([^)]*Linked\("exiled"\)'
)


#: "You may exile a card. If you do": what is paid like this is another object afterwards.
PAID = re.compile(r"(MayPay\(cost: \[Exile\(what: \[[^\[\]]*\])(\)\], then: \[)")
PAID_AND_LINKED = (
    r'\1, slot: "paid"\2Note(what: Now(Slot("paid")), slot: "exiled"), Link("exiled"), '
)


def link_one(text: str) -> str:
    """All cards that this ability exiles are linked."""
    out, at = "", 0
    for m in re.finditer(r"\b(?:Move|ExileUntilLeaves|ExileUntil|To)\(", text):
        if m.start() < at:
            raise Refused("one exiles within the other")
        end = closing(text, m.start())
        whole = text[m.start() : end]
        out, at = out + text[at : m.start()], end
        if m[0] == "To(":
            # What would have been put elsewhere. [CR 607.2b]
            then = ', Also([Note(what: Now(Triggering), slot: "exiled"), Link("exiled")])'
            out += whole + (then if whole.startswith("To(zone: Exile") else "")
            continue
        what = re.match(r"\w+\(what: ", whole)
        first = whole[what.end() : closing(whole + ")", what.end())] if what else ""
        if m[0] == "Move(" and (not what or ", to: Exile" not in whole[len("Move(what: ") :]):
            out += whole  # Also the events that are called so.
        elif re.match(r"(?:Now\()?This\b", first):
            out += whole
        elif m[0] == "ExileUntilLeaves(":
            if first.startswith("All("):
                # All of them, as they were chosen before anything moved.
                every = closing(first, 0)
                out += f'Note(what: {first[:every]}, slot: "leaving"), '
                whole = whole.replace(first[:every], 'Slot("leaving")', 1)
                first = 'Slot("leaving")'
            if not (one := re.match(r'(Target\(\d+\)|Triggering|Slot\("[^"]+"\))\)?$', first)):
                raise Refused(f"what is exiled: {first}")
            slot = f'Note(what: Those(Now({one[1]}), [In(Exile)]), slot: "exiled")'
            out += f'{whole}, {slot}, Link("exiled")'
        elif m[0] == "ExileUntil(":
            raise Refused("which of them are exiled with it")
        else:
            if not (slot_ := re.search(r', slot: "([^"]+)"\)$', whole)):
                whole = whole[:-1] + ', slot: "exiled")'
            name = slot_[1] if slot_ else "exiled"
            link = (
                f'Link("{name}")'
                if name == "exiled"
                else (f'Note(what: Slot("{name}"), slot: "exiled"), Link("exiled")')
            )
            out += f"{whole}, {link}"
    return out + text[at:]


def given_away(text: str) -> list[str]:
    """The abilities of other objects in this one. An emblem knows what its maker has exiled."""
    out, emblem = [], 0
    for m in re.finditer(r"\b(?:Gain|Emblem|AddText)\(|\babilities: \[", text):
        if m.start() < emblem:
            continue
        if m[0] == "Emblem(":
            emblem = closing(text, m.end() - 1)
            continue
        out.append(text[m.start() : closing(text, m.end() - 1)])
    return out


def to_others(ability: str) -> list[str]:
    """What it gives to other objects. What it gives to itself is as if it were printed there."""
    if ability.startswith("Static(what: [This], "):
        return [x for g in given_away(ability) for x in given_away(g[g.index("(") + 1 :])]
    return given_away(ability)


def link_up(parser: Parser, abilities: list[str]) -> list[str]:
    text = "\n".join(abilities)
    asked = EXILED in text
    if not asked and not parser.back_asks:
        return abilities
    if "exiled with this emblem" in parser.about or any(
        EXILED in x for a in abilities for x in to_others(a)
    ):
        raise Refused("which object exiled it")
    if re.search(r"to: Exile(?:, \w+: [^,()]+)*, face_down: ", text) and OF_A_KIND.search(text):
        raise Refused("what a face-down card is like")
    if own := OWN_LINK.findall(text):
        # Hideaway twice is the same link twice, unless only one of the two cards is meant.
        twice = "Hideaway" in own[0] and "the exiled card" not in parser.about
        # What says so itself, however often, keeps all of them in one place.
        same = {*own} == {'Link("exiled")'} or twice and len({*own}) == 1
        if len(own) > 1 and not same:
            raise Refused("which of them exiled it")
        return abilities
    if re.search(
        r"\b(?:Exile|ExileTop)\((?!what: \[This\])", re.sub(r"what: \[[^\n]*?In\(Exile\)", "", text)
    ) and (re.search(r"\bcost: \[[^\n]*\bExile\(what: \[(?!This\])", PAID.sub("", text))):
        raise Refused("what is exiled as a cost")
    if re.search(r"\bAdditionalCost\(\[[^\n]*\bExile\(", text):
        raise Refused("what is exiled as a cost")
    out = [PAID.sub(PAID_AND_LINKED, link_one(a)) for a in abilities]
    if 'Link("exiled")' in str(out):
        parser.exiles_first = True
    elif asked and not parser.exiles_first:
        raise Refused("nothing is exiled with it")
    return out


OF_FACE.append(link_up)


# ---- What is said of them ----


def mine(t: Text, it: str) -> None:
    if it == "it" and t.it not in (None, "This"):
        raise Refused("exiled with what")


@more("filters", r"(.*?\bcards?)( you own)? exiled with (~|it)( with [^.]+)?")
def exiled_with(t: Text, m: re.Match[str]) -> list[str]:
    mine(t, m[3])
    own = ["OwnedBy(You)"] if m[2] else []
    return [*kind_of(t, m[1] + (m[4] or "")), "In(Exile)", f"Among({EXILED})", *own]


@more(
    "condition",
    rf"(an?|{NUM} or more|no) (.*?cards?) (?:is|are|has been|have been) exiled with (~|it)",
)
@more("condition", rf"there (?:is|are) (an?|{NUM} or more|no) (.*?cards?) exiled with (~|it)")
@more("condition", r"there (?:is|are) ()(cards) exiled with (~|it)")
def any_exiled(t: Text, m: re.Match[str]) -> str:
    mine(t, m[3])
    what = listing([*kind_of(t, m[2]), "In(Exile)", f"Among({EXILED})"])
    if m[1] in ("a", "an", ""):
        return f"Exists({what})"
    if m[1] == "no":
        return f"Not(Exists({what}))"
    return f"Compare(Count(All({what})), Ge, {number(m[1].split(' ')[0])})"


@more("condition", r"a card exiled with ~ is an? (.+? card)")
@more("condition", r"the exiled card is an? (.+? card)")
def one_is(t: Text, m: re.Match[str]) -> str:
    if not exiled_before(t, "exiled card") and "exiled with" not in m[0]:
        raise Refused(m[0])
    return f"Exists({listing([*kind_of(t, m[1]), 'In(Exile)', f'Among({EXILED})'])})"


@more("condition", rf"there are ({NUM}) or more (card types|colors) among cards exiled with ~")
def kinds_among(t: Text, m: re.Match[str]) -> str:
    what = "TypesAmong" if m[2] == "card types" else "ColorsAmong"
    return f"Compare({what}({THESE}), Ge, {number(m[1])})"


# ---- What is done with them ----

ONE = r"(the exiled card|an? [^.]*?cards?(?: you own)? exiled with ~)"


def one_of_them(t: Text, p: str) -> tuple[list[str], str]:
    """How it is chosen, if it is, and the card."""
    if p == "the exiled card":
        if not exiled_before(t, p):
            raise Refused(p)
        return [], THESE
    slot = t.new_slot()
    f = t.filters(re.sub(r"^an? ", "", p))
    return [f'Choose(from: {listing(f)}, slot: "{slot}")'], f'Slot("{slot}")'


@rule(rf"copy {ONE}\. You may cast the copy without paying its mana cost")
@rule(rf"you may copy {ONE}\. If you do, you may cast the copy without paying its mana cost")
def copy_and_cast(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 707.12]"""
    chosen, what = one_of_them(t, m[1])
    done = [
        *chosen, f'CopyCard(what: {what}, slot: "copy")', 'CastFree(what: Slot("copy"))'
    ]  # fmt: skip
    return [f"May(then: {listing(done)})"] if m[0].startswith("you may") else done


@rule(
    rf"(you may )?cast (a spell|{ONE[1:-1]}) from among cards exiled with ~ without paying its mana cost"
)
def cast_one(t: Text, m: re.Match[str]) -> list[str]:
    if not m[1] or m[2] != "a spell":
        raise Refused(m[0])
    return [f"CastFree(what: {THESE})"]


MANA = (
    r"(?:(?:,? and |\. If you cast a spell this way, |\. )(?:you may spend mana as though it were mana of any (color|type)|[Mm]ana of any (type) can be spent) "
    r"to cast (?:it|that spell|those spells|spells this way|them))?"
)


def as_spells(like: list[str]) -> str:
    """Those cards while they are paid for: they are on the stack by then, not in exile. The engine knows
    them by the link alone, so that nothing is put around it. [CR 400.7h, 601.2a, 601.2h]"""
    return listing([f"Among({EXILED})", *like])


@more(
    "static",
    r"((?:During your turn(?:, (?:if|as long as) [^,]+)?|As long as [^,]+), )?[Yy]ou may (play lands and cast spells|play cards|cast (.*?)spells) "
    rf"from among (cards(?: you own)?) exiled with ~{MANA}\.",
)
@more(
    "static",
    r"((?:During your turn(?:, (?:if|as long as) [^,]+)?|As long as [^,]+), )?[Yy]ou may (play|cast) ()(the exiled card|cards(?: you own)? exiled "
    rf"with ~){MANA}\.",
)
def may_play_them(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p)
    like = kind_of(t, m[3] + "cards") if m[3] else []
    if m[4] == "the exiled card" and not exiled_before(t, m[4]):
        raise Refused(m[0])
    if "you own" in m[4]:
        like.append("OwnedBy(You)")
    if "play" not in m[2]:
        like.append("Not(Type(Land))")
    f = listing(["In(Exile)", *like])
    these = f"Those({EXILED}, {f})"
    when = ""
    if before := m[1]:
        # With the player who would play it as "you", who is the same one.
        said = re.fullmatch(
            r"(During your turn)?(?:(?:, |^)(?:if|as long as) (.+))?, ",
            before[:1].replace("A", "a") + before[1:],
        )
        assert said
        conditions = ["TurnOf(You)"] if said[1] else []
        if said[2]:
            conditions.append(t.condition(said[2]))
        when = f", only_if: {conditions[0] if len(conditions) == 1 else f'AllOf({listing(conditions)})'}"
    out = [f"MayPlay(what: {these}{when})"]
    if color := m[5] or m[6]:
        only = ", colors_only: true" if color == "color" else ""
        out.append(f"AnyMana(of: Some(Spells(cast_by: Some(You), what: {as_spells(like)})){only})")
    return out


@rule(r"add one mana of any of the exiled cards?'s? colors")
@rule(r"add one mana of any color among the exiled cards")
def their_colors(t: Text, m: re.Match[str]) -> list[str]:
    if not exiled_before(t, "exiled card"):
        raise Refused(m[0])
    return [f"AddManaOf(choices: ColorsOf({THESE}))"]


@more(
    "filters", r"([^,]+) with the same name as (the exiled card|an? (?:[a-z]+ )*card exiled with ~)"
)
def same_name(t: Text, m: re.Match[str]) -> list[str]:
    [*_, what] = (
        [THESE]
        if exiled_before(t, m[2])
        else [f"All({listing(t.filters(re.sub('^an? ', '', m[2])))})"]
    )
    return [*t.filters(m[1]), f"NameOf({what})"]


@rule(r"its controller adds one mana of any type that land produced")
def same_type(t: Text, m: re.Match[str]) -> list[str]:
    if "TapsForMana" not in t.when and "ForMana" not in t.when:
        raise Refused(m[0])
    return ["AddManaOf(who: Controller(Triggering), choices: Triggering)"]


@more(
    "filters", r"([^,]*?\bcards? with mana value (?:X|\d+)(?: or (?:less|greater))?) exiled with ~"
)
def so_much_exiled(t: Text, m: re.Match[str]) -> list[str]:
    return [*kind_of(t, m[1]), "In(Exile)", f"Among({EXILED})"]


#: What nothing can be done with but what is said here: not "choose a card exiled with ~", which lasts.
VERBS = r"create|return|put|~ becomes|have ~ become"


@rule(rf"((?:{VERBS}) .*?)(?<!target )\ban? ((?:(?!target|of)\w+ )*card exiled with ~)(,? .+)?")
def with_one(t: Text, m: re.Match[str]) -> list[str]:
    """ "Create a token that's a copy of a card exiled with ~": which one is chosen now."""
    slot, there = t.new_slot(), "the exiled card"
    f = listing(t.filters(m[2]))
    if not exiled_before(t, there) or "exiled card" in m[0]:
        raise Refused(m[0])
    done = t.clause(f"{m[1]}{there}{m[3] or ''}")
    if THESE not in str(done):
        raise Refused(m[0])
    return [
        f'Choose(from: {f}, slot: "{slot}")',
        *(e.replace(THESE, f'Slot("{slot}")') for e in done),
    ]


@line_rule(
    r"([^,.\"]+) (?:have|has) all activated abilities of (?:all (.*?cards) exiled with ~|the exiled card)\."
)
def their_abilities(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 607.5]"""
    t = Text(p)
    if m[2]:
        of = f"All({listing(t.filters(m[2] + ' exiled with ~'))})"
    elif exiled_before(t, "the exiled card"):
        of = THESE
    else:
        raise Refused(m[0])
    what = (
        ["This"]
        if m[1] == "~"
        else t.filters(
            m[1] if m[1].split(" ")[0][:-1] in p.subtypes else m[1][:1].lower() + m[1][1:]
        )
    )
    return [f"Static(what: {listing(what)}, does: [GainActivated({of})])"]


@rule(r"return ~ and the exiled card to their owner's hand")
def both_return(t: Text, m: re.Match[str]) -> list[str]:
    if not exiled_before(t, "the exiled card"):
        raise Refused(m[0])
    return [f"Move(what: Each([This, {THESE}]), to: Hand)"]


@rule(
    r"put (?:them|all cards exiled with ~) into their owner'?s'? (graveyard|hand)s?(?:, then|\. Then|\.) ~ deals that much damage to (.+)"
)
def put_and_burn(t: Text, m: re.Match[str]) -> list[str]:
    """ "If there are cards exiled with ~, put them into …": as much as were put there."""
    if "them" in m[0][:9] and not re.search(
        r"if there are (?:one or more )?cards exiled with ~, put them", t.cards.about
    ):
        raise Refused(m[0])
    slot, [who] = t.new_slot(), [t.player(m[2])]
    return [
        f'Move(what: {THESE}, to: {m[1].title()}, slot: "{slot}")',
        f'Damage(source: This, to: {who}, amount: Count(Slot("{slot}")))',
    ]


@rule(r"return all cards exiled with ~ to their owner's hand and you lose that much life")
def back_for_life(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Note(what: {THESE}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Hand)',
        f'LoseLife(who: You, amount: Count(Slot("{slot}")))',
    ]


@rule(
    r"return (an? .*?card exiled with ~ to the battlefield under your control)\. "
    r"Return each other card exiled with ~ to its owner's (hand|graveyard)"
)
def one_and_others(t: Text, m: re.Match[str]) -> list[str]:
    done = t.clause(f"return {m[1]}")
    slots = re.findall(r'slot: "([^"]+)"', str(done))
    if not slots:
        raise Refused(m[0])
    others = listing(["In(Exile)", f'Not(Among(Slot("{slots[0]}")))'])
    return [*done, f"Move(what: Those({EXILED}, {others}), to: {m[2].title()})"]


@rule(
    r"restart the game, leaving in exile all non-Aura permanent cards exiled with ~\. "
    r"Then put those cards onto the battlefield under your control"
)
def restart(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 728.4, 728.5]"""
    slot = t.new_slot()
    f = listing(
        [*kind_of(t, "permanent cards"), 'Not(Subtype("Aura"))', "In(Exile)", f"Among({EXILED})"]
    )
    return [
        f'Note(what: All({f}), slot: "{slot}")',
        f'Restart(leaving: Slot("{slot}"))',
        f'Move(what: Slot("{slot}"), to: Battlefield, under: You)',
    ]


@rule(
    rf"until end of turn, you may (play lands and cast spells|play cards|cast (.*?)spells) (?:from among cards )?exiled with ~{MANA}"
)
def for_this_turn(t: Text, m: re.Match[str]) -> list[str]:
    like = kind_of(t, m[2] + "cards") if m[2] else []
    if "play" not in m[1]:
        like.append("Not(Type(Land))")
    these = f"Those({EXILED}, {listing(['In(Exile)', *like])})"
    rules = [f"MayPlay(what: {these})"]
    if color := m[3] or m[4]:
        only = ", colors_only: true" if color == "color" else ""
        rules.append(
            f"AnyMana(of: Some(Spells(cast_by: Some(You), what: {as_spells(like)})){only})"
        )
    return [f"Rules(rules: {listing(rules)})"]


@rule(
    r"you may cast (an?|any number of) (.*?)spells? from among cards exiled with ~ without paying (?:its|their) mana costs?"
)
def cast_some(t: Text, m: re.Match[str]) -> list[str]:
    kind = kind_of(t, f"{m[2]}card")
    only = f", only: {listing(kind)}" if kind else ""
    many = ", any_number: true" if m[1].startswith("any") else ""
    return [f"CastFree(what: {THESE}{many}{only})"]


@rule(r"(.*\b)the exiled (cards?)\b(.*)")
def in_the_same(t: Text, m: re.Match[str]) -> list[str]:
    """ "Exile target creature. Return the exiled card …": the same as "that card"."""
    lines = [x for x in t.cards.about.split("\n") if f"the exiled {m[2]}" in x]
    if (
        len(lines) != 1
        or len(re.findall(r"\b[Ee]xiles?\b", lines[0])) != 1
        or re.search(r"\bth(?:at|ose) (?:cards?|creatures?)\b|\bexiled card.*\bexile", lines[0])
    ):
        raise Refused(m[0])
    said = f"{m[1]}{'those' if m[2] == 'cards' else 'that'} {m[2]}{m[3]}"
    return t.effects(said[:1].upper() + said[1:] + ".")


@rule(r"the exiled card's owner (creates|manifests|draws|gains|loses) (.+)")
def its_owner(t: Text, m: re.Match[str]) -> list[str]:
    if not exiled_before(t, "the exiled card") or t.targets:
        raise Refused(m[0])
    before, t.it = t.it, THESE
    try:
        done = t.clause(f"its controller {m[1]} {m[2]}")
    finally:
        t.it = before
    if f"Controller({THESE})" not in str(done):
        raise Refused(m[0])
    # A card in exile has only an owner.
    return [e.replace(f"Controller({THESE})", f"Owner({THESE})") for e in done]


@rule(r"the exiled card's owner may cast that card without paying its mana cost")
def owner_casts(t: Text, m: re.Match[str]) -> list[str]:
    if not exiled_before(t, "the exiled card"):
        raise Refused(m[0])
    return [f"CastFree(who: Owner({THESE}), what: {THESE})"]


@more(
    "value",
    r"(?:the )?(mana value|power|toughness) of (the exiled card|that card|that spell|that creature|~|it)",
)
def stat_of_it(t: Text, m: re.Match[str]) -> str:
    return t.value(f"{m[2]}'s {m[1]}")


@more("static", r"[Yy]ou may look at (?:the )?cards exiled with ~\.")
def may_look(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Shows(what: {THESE}, to: You)"]


@more(
    "static",
    r"[Yy]ou may look at (?:the )?cards exiled with ~, and you may play lands and cast spells from among those cards\.",
)
def may_look_and_play(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Shows(what: {THESE}, to: You)", f"MayPlay(what: {THESE})"]


@more(
    "static",
    r"[Yy]ou may (play cards|play lands from among cards) exiled with ~(?: as long as ([^,]+))?\.",
)
def may_play_if(p: Parser, m: re.Match[str]) -> list[str]:
    these = THESE if m[1] == "play cards" else f"Those({EXILED}, [In(Exile), Type(Land)])"
    when = f", only_if: {Text(p).condition(m[2])}" if m[2] else ""
    return [f"MayPlay(what: {these}{when})"]


@rule(
    r"choose a card at random (?:that was )?exiled with ~(?: and |\. )(?:[Pp]ut (?:it|that card)) (.+)"
)
@rule(r"return a card exiled with (?:~|it) at random (to its owner's hand)")
def one_at_random(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    if not exiled_before(t, "the exiled card") or "exiled card" in m[1]:
        raise Refused(m[0])
    done = t.clause(f"put the exiled card {re.sub('^to its', 'into its', m[1])}")
    if THESE not in str(done):
        raise Refused(m[0])
    return [
        f'Choose(from: [In(Exile), Among({EXILED})], random: true, slot: "{slot}")',
        *(e.replace(THESE, f'Slot("{slot}")') for e in done),
    ]


@rule(r"cast any number of cards exiled with ~ without paying their mana costs")
def cast_all(t: Text, m: re.Match[str]) -> list[str]:
    return [f"CastFree(what: {THESE}, any_number: true)"]


@rule(rf"if there are ({NUM}) or more cards exiled with ~, transform it")
def enough_exiled(t: Text, m: re.Match[str]) -> list[str]:
    """What is transformed is ~, whatever was exiled."""
    enough = f"Compare(Count({THESE}), Ge, {number(m[1])})"
    return [f"If(cond: {enough}, then: [Transform(This)])"]


@rule(rf"exile (an? [^.,]*?you control) and put an? ({COUNTERS}) counter on it")
def exile_marked(t: Text, m: re.Match[str]) -> list[str]:
    """On what was exiled, whatever else "it" could be."""
    slot = t.new_slot()
    choose, move = t.clause(f"exile {m[1]}")
    return [
        choose,
        f'{move[:-1]}, slot: "{slot}")',
        f'PutCounters(kind: "{m[2]}", on: Slot("{slot}"))',
    ]


@rule(r"exile (an? [^.,]*?you control(?: other than ~)?)")
def exile_yours(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'Choose(from: {listing(t.filters(re.sub("^an? ", "", m[1])))}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Exile)',
    ]


@line_rule(
    r"(\{X\}[^\".]*?: (?:[^\".]*the exiled card(?:[^\".]*|\. You may cast the copy without paying its mana cost))"
    r"(?:\. (?:It|That token) gains haste\. Exile it at the beginning of the next end step)?)"
    r"\. X is the mana value of (?:that card|the exiled card)\."
)
def x_is_known(p: Parser, m: re.Match[str]) -> list[str]:
    """X isn't chosen then. [CR 107.3c]"""
    if re.search(r"\bX\b", m[1].partition(": ")[2]) or m[1].count("{X}") != 1:
        raise Refused(m[0])
    [one] = p.activated(m[1].replace("{X}", "{9}") + ".")
    if one.count("{9}") != 1:
        raise Refused(m[0])
    return [f"{one[:-1]}, x: Some(ManaValue({THESE})))".replace("{9}", "{X}")]


@more(
    "filters",
    r"(other )?(?:target )?creatures? from the battlefield (?:and/)?or creature cards? from (?:a graveyard|graveyards)",
)
def there_or_dead(t: Text, m: re.Match[str]) -> list[str]:
    other = ["Other"] if m[1] else []
    return [
        "OneOf([AllOf([Type(Creature), In(Battlefield)]), AllOf([Type(Creature), In(Graveyard)])])",
        *other,
    ]
