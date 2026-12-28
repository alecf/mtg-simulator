"""Cards that move between zones: what few cards say, mostly about several players at once."""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import COUNTERS, NUM, Refused, Text, listing, more, rule
from ..ron import Node, Tree, nodes, read, write
from ..several import at_once, for_all
from .library import (
    Cards,
    first_rule,
    kind_of,
    known,
    remember,
    seen,
)
from .library_casting import INSTEAD
from .library_more import EXILED

# ---- For each opponent like that ----


@more("each", r"opponent who has more cards in (?:their )?hand than you")
def fuller_hands(t: Text, m: re.Match[str]) -> str:
    return "Count(All([Opponent, HasCards(Hand, Gt, HandSize(You))]))"


@more("each", rf"opponent who has ({NUM}) or (more|fewer) cards in (?:their )?(hand|graveyard)")
def such_hands(t: Text, m: re.Match[str]) -> str:
    cmp = "Ge" if m[2] == "more" else "Le"
    return f"Count(All([Opponent, HasCards({m[3].title()}, {cmp}, {t.amount(m[1])})]))"


@rule(
    rf"([^.,]+?) for each opponent who (drew ({NUM}) or more cards|had ({NUM}) or more lands enter the "
    r"battlefield under their control) this turn"
)
def those_who_did(t: Text, m: re.Match[str]) -> list[str]:
    """They are counted one after the other, each with a number of their own."""
    n, who = t.new_slot(), t.new_slot()
    if m[3]:
        did, least = f'Draws(who: Slot("{who}"))', t.amount(m[3])
    else:
        did = f'Moves(what: [Type(Land), ControlledBy(Slot("{who}"))], to: Battlefield)'
        least = t.amount(m[4])
    t.notes["how many did"] = n
    return [
        f'Remember(slot: "{n}", value: N(0))',
        f'ForEach(what: Opponents, slot: "{who}", do: [If(cond: Compare(HowOften(when: {did}), Ge, {least}), '
        f'then: [Remember(slot: "{n}", value: Sum([Stored("{n}"), N(1)]))])])',
        *t.clause(f"{m[1]} for each of those who did"),
    ]


@more("each", r"of those who did")
def that_many_did(t: Text, m: re.Match[str]) -> str:
    if "how many did" not in t.notes:
        raise Refused(m[0])
    return f'Stored("{t.notes["how many did"]}")'


# ---- How it is compared with all others ----


@more(
    "condition",
    r"(that player|you) (?:ha(?:s|ve) more (cards in hand|life)|controls? more ([^.,]+?)) than each other player",
)
def most_of_all(t: Text, m: re.Match[str]) -> str:
    who = "You" if m[1] == "you" else t.player(m[1])
    if m[2] == "life":
        as_much = f"Life(Ge, Life({who}))"
    elif m[2]:
        as_much = f"HasCards(Hand, Ge, HandSize({who}))"
    else:
        f = t.filters(m[3])
        theirs = listing([*f, f"ControlledBy({who})"])
        as_much = f"Controls({listing(f)}, Ge, Count(All({theirs})))"
    return f"Not(Exists([Player, Not(Among({who})), {as_much}]))"


@first_rule(
    r"((?:you )?(?:draw|gain|create) [^.,]+?) if (that player (?:has|controls) more [^.,]+? than each other player)"
)
def if_most_of_all(t: Text, m: re.Match[str]) -> list[str]:
    does = listing(t.clause(m[1].removeprefix("you ")))
    return [f"If(cond: {t.condition(m[2])}, then: {does})"]


@more("condition", r"your life total is greater than your starting life total")
def above_the_start(t: Text, m: re.Match[str]) -> str:
    return "Compare(Life(You), Gt, StartingLife)"


@more("condition", rf"the player is your opponent and has ({NUM}) or more cards in hand")
def opponent_with(t: Text, m: re.Match[str]) -> str:
    if "whose: Players" not in t.when:
        raise Refused(m[0])
    return f"Is(TriggeringPlayer, [Opponent, HasCards(Hand, Ge, {t.amount(m[1])})])"


# ---- Counters on this ----


@more("each", rf"({COUNTERS}) counter on it")
@more("value", rf"the number of ({COUNTERS}) counters on it")
def counters_on_this(t: Text, m: re.Match[str]) -> str:
    """ "Put a charge counter on this artifact, then draw a card for each charge counter on it"."""
    word = re.escape(m[1])
    if t.targets or not re.search(
        rf"[Pp]ut (?:an?|two|three) {word} counters? on ~, then [^.]*{re.escape(m[0])}",
        t.cards.about,
    ):
        raise Refused(m[0])
    return f'Counters("{m[1]}", This)'


# ---- What each player gave up ----


@more("condition", r"you sacrificed an? (creature|permanent|land|artifact|enchantment) this way")
def you_gave_one(t: Text, m: re.Match[str]) -> str:
    before = re.split(rf"(?i)if (?:you|that player|they) {m[0][4:]}", t.cards.about)[0]
    if not re.search(r"(?i)sacrifices? [^.]*(?:\.[^.]*)?$", before) or "discard" in before:
        raise Refused(m[0])
    kind = [] if m[1] == "permanent" else t.filters(m[1])
    return f'Is(Those(Slot("fallen"), {listing([*kind, "ControlledBy(You)"])}), [])'


@first_rule(
    r"if you sacrificed (an? \w+) this way, you may return another ([^.,]*?card) from your graveyard to "
    r"(your hand|the battlefield)"
)
def another_for_it(t: Text, m: re.Match[str]) -> list[str]:
    """Not the one that you sacrificed."""
    cond = t.condition(f"you sacrificed {m[1]} this way")
    slot = t.new_slot()
    mine = 'Not(Among(Now(Those(Slot("fallen"), [ControlledBy(You)]))))'
    f = listing(["In(Graveyard)", "OwnedBy(You)", *kind_of(t, m[2]), mine])
    to = "Hand" if m[3] == "your hand" else "Battlefield"
    remember(t, pile=None, one=None, taken=())
    return [
        f'If(cond: {cond}, then: [Choose(from: {f}, min: N(0), slot: "{slot}"), '
        f'Move(what: Slot("{slot}"), to: {to})])'
    ]


@more("thing", r"all ([^.,]*?cards) from their graveyard that weren't put there this way")
def those_there_before(t: Text, m: re.Match[str]) -> str:
    who = t.player("that player") if t.that_player else "Players"
    f = ["In(Graveyard)", *kind_of(t, m[1]), 'Not(Among(Now(Slot("fallen"))))']
    if who != "Players":
        f.insert(1, f"OwnedBy({who})")
    return f"All({listing(f)})"


@rule(
    r"each player returns (all [^.,]*?cards from their graveyard that weren't put there this way) to the battlefield"
)
def all_return(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    if "OwnedBy" in what:
        raise Refused(m[0])
    return [f"Move(what: {what}, to: Battlefield, under: Owner)"]


# ---- Those that are still exiled ----


@first_rule(
    r"at the beginning of the next end step, if any of those cards remain exiled, "
    r"(return them to their owners' graveyards|put them into your graveyard)"
    r"(, then create .+? for each card put into your graveyard this way(?:\. Those tokens have \"[^\"]+\")?)?"
)
def if_still_exiled(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 603.7, 607.2]"""
    cards = known(t, "those cards")
    if not cards or cards.zone != "Exile" or not cards.ref.startswith("Slot("):
        raise Refused(m[0])
    still = f"Those({cards.ref}, [In(Exile)])"
    slot = t.new_slot()
    does = [f'Move(what: {still}, to: Graveyard, slot: "{slot}")']
    if m[2]:
        u = Text(t.cards, spell=t.spell)
        said = re.sub(
            r" for each card put into your graveyard this way", " for each of those buried", m[2]
        )
        u.notes["those buried"] = f'Count(Those(Slot("{slot}"), [In(Graveyard), OwnedBy(You)]))'
        does += u.effects(said.removeprefix(", then ").rstrip(".") + ".")
        if u.targets:
            raise Refused(m[0])
    return [
        "Delayed(ability: (when: Step(step: End, whose: Players), "
        f"only_if: Is({still}, []), body: (effects: {listing(does)})))"
    ]


@more("each", r"of those buried")
def those_buried(t: Text, m: re.Match[str]) -> str:
    if "those buried" not in t.notes:
        raise Refused(m[0])
    return t.notes["those buried"]


# ---- Several players, each for themselves ----


@first_rule(r"(any number of|up to \w+|two|one or two) (target (?:players|opponents)) each ([^.]+)")
def each_of_the_targets(t: Text, m: re.Match[str]) -> list[str]:
    """ "Any number of target players each mill two cards"."""
    word = m[1].removeprefix("up to ")
    least, most = {"any number of": ("N(0)", "N(99)"), "one or two": ("N(1)", "N(2)")}.get(
        word, (t.amount(word) if word != "any number of" and " or " not in word else "", "")
    )
    most = most or least
    least = "N(0)" if m[1].startswith("up to") else least
    kind = "Player" if m[2] == "target players" else "Opponent"
    if re.search(re.escape(m[0][1:]) + r"(?: and|,)", t.cards.about):
        raise Refused("what else they do")
    done = each_does(t, f"Target({len(t.targets)})", m[3])
    t.targets.append(f"(what: [{kind}], min: {least}, max: {most})")
    t.players.append(True)
    return done


@rule(r"each of those (?:players|opponents) (.+)")
def each_of_them(t: Text, m: re.Match[str]) -> list[str]:
    those = [i for i, player in enumerate(t.players) if player]
    if ". " in m[1] or len(those) != 1 or "max: " not in t.targets[those[0]]:
        raise Refused(m[0])
    return each_does(t, f"Target({those[0]})", re.sub(r"^(\w+?)s\b", r"\1", m[1]))


def unnamed(e: Tree, does: list[Tree]) -> Tree:
    """Without the name of what they discard, if nothing else that they do is about that."""
    name = e.get("slot") if isinstance(e, Node) else None
    if name is None or Node("Slot", [("", name)]) in nodes(does):
        return e
    assert isinstance(e, Node)
    return Node(e.name, [f for f in e.fields or [] if f[0] != "slot"])


def each_does(t: Text, who: str, does: str) -> list[str]:
    """At the same time, if it can be told that way. [CR 101.4]"""
    slot = "they"
    u = deepcopy(t)
    u.that_player, u.subject = f'Slot("{slot}")', None
    u.targets, u.players = [], []
    found = u.effects("That player " + re.sub(r"(^| and )(\w+)", r"\1\2s", does) + ".")
    if u.targets:
        raise Refused(does)
    t.slots, t.used_x = u.slots, u.used_x
    remember(t, pile=None, one=None, taken=())
    theirs = [read(e) for e in found]
    if at_once([unnamed(e, theirs) for e in theirs]):
        return [write(for_all(e, read(who))) for e in theirs]
    return [f'ForEach(what: {who}, slot: "{slot}", do: {listing(found)})']


@rule(
    rf"each (player|opponent) may discard their hand and draw ({NUM}) cards"
    r"(\. Then ~ deals (\d+) damage to each opponent who discarded their hand this way)?"
)
def new_hands(t: Text, m: re.Match[str]) -> list[str]:
    """They say so one after the other, and then all do it at once. [CR 101.4]"""
    who, one = t.new_slot(), t.new_slot()
    those = f'Slot("{who}")'
    remember(t, pile=None, one=None, taken=())
    out = [
        f'ForEach(what: {"Players" if m[1] == "player" else "Opponents"}, slot: "{one}", do: '
        f'[May(who: Slot("{one}"), then: [Note(what: Each([{those}, Slot("{one}")]), slot: "{who}")])])',
        f'ForEach(what: {those}, slot: "{one}", do: [Discard(who: Slot("{one}"), '
        f'these: All([In(Hand), OwnedBy(Slot("{one}"))]))])',
        f"Draw(who: {those}, count: {t.amount(m[2])})",
    ]
    if m[3]:
        out.append(f"Damage(to: Those({those}, [Opponent]), amount: N({m[4]}))")
    return out


@rule(r"each of that player's opponents may (draw a card)")
def their_opponents_may(t: Text, m: re.Match[str]) -> list[str]:
    who, one = t.player("that player"), t.new_slot()
    return [
        f'ForEach(what: OpponentsOf({who}), slot: "{one}", do: [May(who: Slot("{one}"), '
        f'then: [Draw(who: Slot("{one}"))])])'
    ]


@rule(r"(each opponent|that player|target player|target opponent) also ([^.]+)")
def also_does(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[1]} {m[2]}")


@first_rule(
    r"(you may )exile an? ([^.,]*?card)( at random)? from each (graveyard|opponent's graveyard|player's graveyard)"
)
@rule(
    r"(you may )?exile an? ([^.,]*?card)( at random)? from each (graveyard|opponent's graveyard|player's graveyard)"
)
def one_from_each(t: Text, m: re.Match[str]) -> list[str]:
    """You choose, one after the other, and then all go at once. If you may, you may for each of them."""
    who, one, all_ = t.new_slot(), t.new_slot(), t.new_slot()
    f = listing(["In(Graveyard)", f'OwnedBy(Slot("{who}"))', *kind_of(t, m[2])])
    group = "Opponents" if m[4].startswith("opponent") else "Players"
    remember(t, pile=None, one=None, taken=())
    cards = Cards(f'Slot("{all_}")', True, "Exile", "", "exiled")
    remember(t, pile=cards, one=cards, taken=(), chosen=False)
    return [
        f'ForEach(what: {group}, slot: "{who}", do: ['
        f'Choose(from: {f}, {"min: N(0), " if m[1] else ""}{"random: true, " if m[3] else ""}slot: "{one}"), '
        f'Note(what: Each([Slot("{all_}"), Slot("{one}")]), slot: "{all_}")])',
        f'Move(what: Slot("{all_}"), to: Exile, slot: "{all_}")',
    ]


# ---- What can't be cast ----

FOR_HOW_LONG = {"this turn": "", "until your next turn": ", until: NextTurn(You)"}


@rule(
    r"(target player|target opponent|its controller|that player|your opponents|each opponent|"
    r"that (?:creature|permanent|spell)'s (?:owner|controller)) can't cast ([^.]*?)spells"
    r"( with the same name as that \w+)? (this turn|until your next turn)"
)
def cant_cast_now(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 101.2, 601.3]"""
    who = "Opponents" if m[1] in ("your opponents", "each opponent") else t.player(m[1])
    f = kind_of(t, f"{m[2]}card") if m[2] else []
    if m[3]:
        if [i for i, player in enumerate(t.players) if not player] != [0]:
            raise Refused(m[0])
        f.append("NameOf(Target(0))")
    only = f", what: {listing(f)}" if f else ""
    return [f"Rules(rules: [Cant(what: Use(Spells(cast_by: {who}{only})))]{FOR_HOW_LONG[m[4]]})"]


@rule(r"you have no maximum hand size for as long as you control ~")
def no_hand_size_while(t: Text, m: re.Match[str]) -> list[str]:
    return [
        "Rules(rules: [HandSize(who: You, to: Unlimited)], until: While(Exists([This, ControlledBy(You)])))"
    ]


# ---- Compared with what the event was about ----


@first_rule(r"return another (target [^.]*?card with lesser mana value [^.]+)")
def another_lesser_one(t: Text, m: re.Match[str]) -> list[str]:
    """Another than the one that died, which `lesser_than_that` sees to."""
    if t.targets or not t.when.startswith("Moves("):
        raise Refused(m[0])
    return t.clause(f"return {m[1]}")


@more("filters", r"(.+? cards?) with lesser mana value( from your graveyard)?")
@more("filters", r"(.+?)(?: you don't control| an opponent controls)? with (greater|lesser) power")
def lesser_than_that(t: Text, m: re.Match[str]) -> list[str]:
    about = re.match(r"(?:Moves|Sacrifices)\(", t.when or "")
    if not about or "AnyOf(" in t.when or t.targets:
        raise Refused(m[0])
    p = m[0][: m[0].rindex(" with ")]
    if " mana value" in m[0]:
        p += m[2] or ""
        # The other card is meant, whatever its mana value is by now.
        same = [] if "what: [This]" in t.when else ["Not(Among(Now(Triggering)))"]
        return [*t.filters(p), "ManaValue(Lt, ManaValue(Triggering))", *same]
    return [*t.filters(p), f"Power({'Gt' if m[2] == 'greater' else 'Lt'}, Power(Triggering))"]


@first_rule(r"if (that creature|it)(?: is|'s) an? ((?:[A-Z]\w+, )+or [A-Z]\w+), ([^.]+)")
def one_of_those_types(t: Text, m: re.Match[str]) -> list[str]:
    types = [t.subtype(x) for x in re.findall(r"[A-Z]\w+", m[2])]
    cond = f"Is({t.thing(m[1])}, [OneOf({listing(types)})])"
    return [f"If(cond: {cond}, then: {listing(t.clause(m[3]))})"]


@more(
    "filters",
    r"(.+? cards?(?: (?:from|in) (?:a|your|an opponent's) graveyard)?) that (?:was|were) (?:put there (from (?:their|your) library )?(?:from anywhere )?|(milled) )this turn",
)
def put_there_now(t: Text, m: re.Match[str]) -> list[str]:
    if m[3]:
        return [*t.filters(m[1]), "Happened(when: Mills(who: Players), during: Turn)"]
    came = "from: Library, " if m[2] else ""
    return [*t.filters(m[1]), f"Happened(when: Moves({came}to: Graveyard), during: Turn)"]


# ---- Others ----


@first_rule(r"investigate once for each ([^.,]+)")
def investigates_often(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Act(act: Investigate, count: {t.each(m[1])})"]


@first_rule(r"(create a (?:tapped )?token that's a copy of) it(, except [^.]+)?")
def copy_of_the_card(t: Text, m: re.Match[str]) -> list[str]:
    """Of the card that was just exiled."""
    card = known(t, "it")
    if not card or card.many or card.zone != "Exile":
        raise Refused(m[0])
    if any("In(" not in x for x in t.targets):
        raise Refused(m[0])  # A permanent as it was, or the card?
    return t.clause(f"{m[1]} that card{m[2] or ''}")


@rule(r"exile all other ([A-Z][a-z]+) tokens you control")
def all_other_tokens(t: Text, m: re.Match[str]) -> list[str]:
    """Other than the one that was just created, if it is one."""
    if not re.search(r"[Cc]reate a token [^.]*\. Then exile all other ", t.cards.about):
        raise Refused(m[0])
    f = listing([t.subtype(m[1]), "Token", "ControlledBy(You)", 'Not(Among(Slot("made")))'])
    return [f"Move(what: All({f}), to: Exile)"]


@first_rule(r"each player who owns a spell you cast this way loses life equal to its mana value")
def owners_pay(t: Text, m: re.Match[str]) -> list[str]:
    pile = seen(t).pile
    if not pile or pile.how != "exiled" or not pile.ref.startswith("Slot("):
        raise Refused(m[0])
    one = t.new_slot()
    return [
        f'ForEach(what: Those(Now({pile.ref}), [In(Stack)]), slot: "{one}", do: '
        f'[LoseLife(who: Owner(Slot("{one}")), amount: ManaValue(Slot("{one}")))])'
    ]


@first_rule(r"shuffle your library, then reveal cards from the top of it (until .+)")
def shuffled_first(t: Text, m: re.Match[str]) -> list[str]:
    return ["Shuffle()", *t.effects(f"Reveal cards from the top of your library {m[1]}.")]


@first_rule(
    r"(search your library for [^.]+?card)(, reveal it)?, put it into your hand or graveyard, then shuffle"
)
def hand_or_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    found = t.effects(f"{m[1]}{m[2] or ''}, put it into your hand, then shuffle.")
    move = [i for i, x in enumerate(found) if x.startswith("Move(") and "to: Hand" in x]
    if len(move) != 1:
        raise Refused(m[0])
    one = found[move[0]]
    remember(t, pile=None, one=None, taken=())
    return [
        *found[: move[0]],
        f"May(then: [{one}], or_else: [{one.replace('to: Hand', 'to: Graveyard')}])",
        *found[move[0] + 1 :],
    ]


@first_rule(
    rf"choose (an? [^.]*?card[^.]*?) in your graveyard\. You may (cast|play) (?:that card|it) this turn{INSTEAD}"
)
def one_of_yours_this_turn(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    card = f'Slot("{slot}")'
    f = listing(["In(Graveyard)", "OwnedBy(You)", *kind_of(t, re.sub(r"^an? ", "", m[1]))])
    what = card if m[2] == "play" else f"Those({card}, [Not(Type(Land))])"
    rules = [f"MayPlay(what: {what})"]
    if m["instead"]:
        if m["kind"].strip():
            raise Refused(m[0])
        rules.append(EXILED.format(card))
    remember(t, pile=None, one=None, taken=())
    return [f'Choose(from: {f}, slot: "{slot}")', f"Rules(rules: {listing(rules)})"]


@first_rule(
    r"exile any number of (other )?([^.]+? you control) until (?:~|it) leaves the battlefield"
)
def many_until_it_leaves(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 610.3]"""
    f = listing([*t.filters(m[2]), *(["Other"] if m[1] else [])])
    slot = t.new_slot()
    cards = Cards('Slot("done")', True, "Exile", "", "exiled")
    remember(t, pile=cards, one=cards, taken=())
    t.done = ("exiled", False, 'Slot("done")')
    return [
        f'Choose(from: {f}, min: N(0), max: N(999), slot: "{slot}")',
        f'ExileUntilLeaves(what: Slot("{slot}"))',
        f'Note(what: Those(Now(Slot("{slot}")), [In(Exile)]), slot: "done")',
    ]


@first_rule(
    r"if (it's [^.]+?), you may cast it without paying its mana cost\. If you don't cast it, ([^.]+)"
)
@first_rule(
    r"you may cast it without paying its mana cost if (it's a spell with (?:lesser|equal or lesser) mana value)"
    r"\. If you don't cast it, ([^.]+)"
)
def cast_or_else(t: Text, m: re.Match[str]) -> list[str]:
    """What is done with the card if it is still there, for whatever reason."""
    card = known(t, "it")
    if not card or card.many or not card.zone:
        raise Refused(m[0])
    if "spell" in m[1]:
        if not t.when.startswith(("Casts(", "Nth(Casts(")):
            raise Refused(m[0])
        cmp = "Le" if "equal" in m[1] else "Lt"
        cast = f"CastFree(what: {card.ref}, only: [ManaValue({cmp}, ManaValue(Triggering))])"
    else:
        cast = f"If(cond: {t.condition(m[1])}, then: [CastFree(what: {card.ref})])"
    there = f"Exists([In({card.zone}), Among({card.ref})])"
    rest = t.clause(m[2])
    return [cast, f"If(cond: {there}, then: {listing(rest)})"]


@first_rule(
    r"target opponent may have you draw a card\. If that player doesn't, you mill X cards, where X is ([^.]+?), "
    r"and that player loses life equal to the total mana value of those cards"
)
def draw_or_burn(t: Text, m: re.Match[str]) -> list[str]:
    who = t.target("target opponent")
    n, slot = t.value(m[1]), t.new_slot()
    remember(t, pile=None, one=None, taken=())
    return [
        f'May(who: {who}, then: [Draw(who: You)], or_else: [Mill(who: You, count: {n}, slot: "{slot}"), '
        f'LoseLife(who: {who}, amount: ManaValue(Slot("{slot}")))])'
    ]


@more("value", r"the damage dealt to target opponent this turn")
def hurt_already(t: Text, m: re.Match[str]) -> str:
    return f"DamageTaken({t.target('target opponent')})"


@rule(r"look at a card at random in target player's hand")
def peek_at_one(t: Text, m: re.Match[str]) -> list[str]:
    who, slot = t.target("target player"), t.new_slot()
    remember(t, pile=None, one=None, taken=())
    return [
        f'Choose(from: [In(Hand), OwnedBy({who})], random: true, slot: "{slot}")',
        f'Reveal(what: Slot("{slot}"), to: You)',
    ]


@rule(
    r"you may return another (.+? you control) that shares a permanent type with it to its owner's hand"
)
def one_like_it(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Moves(") or t.targets:
        raise Refused(m[0])
    slot = t.new_slot()
    f = [*t.filters(m[1]), "SharesPermanentType(Triggering)", "Not(Among(Triggering))"]
    remember(t, pile=None, one=None, taken=())
    return [
        f'Choose(from: {listing(f)}, min: N(0), slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Hand)',
    ]
