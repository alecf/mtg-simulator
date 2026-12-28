"""The last single cards of what is chosen: piles of lands and of blockers, and copies made on the way."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, line_rule, rule
from .lines_counters_and_attached import CREATURE, IT, MINE, activated, one_more, rules, triggered
from .lines_votes_and_choices import ANY_NUMBER, ONE, THEM
from .piles_and_kinds import pile_of, piles_of_all
from .single_revealed_and_exiled import Table, any_of, as_said, when

NONTOKEN = f"{CREATURE}, Not(Token)"
TWO = 'Slot("two")'
COPIES = 'Linked("copies")'
FLIES = "Has(Flying)"


def of_the_pile(side: str) -> str:
    """Only what flies and this pile may block that attacker."""
    blockers = f'Not({FLIES}), Not(Among(Slot("{side}")))'
    return when(
        f'Chose("side", "{side}")',
        [
            rules(
                f"Cant(what: Block(what: [{blockers}], whom: [Among({IT})]))",
                more=", until: EndOfCombat",
            )
        ],
    )


LINES: dict[str, list[str]] = {
    # Mistform Mutant
    "{1}{U}: Choose a creature type other than Wall. Target creature becomes that type until end of turn.": [
        activated(
            'Mana("{1}{U}")',
            'ChooseWord(from: Any(CreatureType), except: [Subtype("Wall")], slot: "type")',
            'Lasting(what: Target(0), does: [ChosenType(slot: "type")])',
            targets=f"(what: [{CREATURE}])",
        )
    ],
    # Dual Nature
    "Whenever a nontoken creature enters, its controller creates a token that's a copy of that creature.": [
        triggered(
            f"Moves(what: [{NONTOKEN}], to: Battlefield)",
            'Create(who: Controller(Triggering), token: CopyOf(of: Triggering), slot: "copies")',
            'Link("copies")',
        )
    ],
    "Whenever a nontoken creature leaves the battlefield, exile all tokens with the same name as that creature.": [
        triggered(
            f"Moves(what: [{NONTOKEN}], from: Battlefield)",
            "Move(what: All([Token, NameOf(Triggering)]), to: Exile)",
        )
    ],
    "When ~ leaves the battlefield, exile all tokens created with ~.": [
        triggered(
            "Moves(what: [This], from: Battlefield)",
            f"Move(what: Those({COPIES}, [In(Battlefield)]), to: Exile)",
        )
    ],
    # Beamsplitter Mage
    "Whenever you cast an instant or sorcery spell that targets only ~, if you control one or more other creatures that spell could target, "
    "choose one of those creatures. Copy that spell. The copy targets the chosen creature.": [
        triggered(
            "Casts(who: You, what: [OneOf([Type(Instant), Type(Sorcery)]), TargetsOnly([This])])",
            f"Copy(what: Triggering, at: All([{CREATURE}, Other, {MINE}]))",
            more=f"only_if: Exists([{CREATURE}, Other, {MINE}, CouldTarget(Triggering)]), ",
        )
    ],
    # Raging River
    'Whenever one or more creatures you control attack, each defending player divides all creatures without flying they control into a "left" '
    'pile and a "right" pile. Then, for each attacking creature you control, choose "left" or "right." That creature can\'t be blocked this '
    "combat except by creatures with flying and creatures in a pile with the chosen label.": [
        triggered(
            f"Attacks(what: [{CREATURE}, {MINE}])",
            f"ForEach(what: All([Defending]), slot: \"them\", do: [Choose(who: {THEM}, from: [{CREATURE}, Not({FLIES}), "
            f'ControlledBy({THEM})], {ANY_NUMBER}, slot: "one"), {one_more("left", ONE)}])',
            f'Note(what: All([{CREATURE}, Not({FLIES}), ControlledBy(All([Defending])), Not(Among(Slot("left")))]), slot: "right")',
            'Did(act: Pile, who: You)',
            f'ForEach(what: All([{CREATURE}, Attacking, {MINE}]), slot: "it", do: [ChooseWord(from: Named(["left", "right"]), slot: "side"), '
            f"{of_the_pile('left')}, {of_the_pile('right')}])",
            more="together: true, ",
        )
    ],
    # Oracle en-Vec
    "{T}: Target opponent chooses any number of creatures they control. During that player's next turn, the chosen creatures attack if able, "
    "and other creatures can't attack. At the beginning of that turn's end step, destroy each of the chosen creatures that didn't attack this "
    "turn. Activate only during your turn.": [
        activated(
            "Tap",
            f'Choose(who: Target(0), from: [{CREATURE}, ControlledBy(Target(0))], {ANY_NUMBER}, slot: "all")',
            # It is your turn until then, and in a turn between nothing of this holds.
            rules(
                'Must(what: Attack(what: [Among(Slot("all"))]), only_if: TurnOf(Target(0)))',
                'Cant(what: Attack(what: [Not(Among(Slot("all")))]), only_if: TurnOf(Target(0)))',
                more=", until: EndOfNextTurn(Target(0))",
            ),
            'Note(what: Target(0), slot: "they")',
            'Delayed(next: true, until: EndOfNextTurn(Target(0)), ability: (when: Step(step: End, whose: Slot("they")), '
            'body: (effects: [Destroy(Those(Slot("all"), [In(Battlefield), Not(Attacked)]))])))',
            targets="(what: [Opponent])",
            more="only_if: TurnOf(You), ",
        )
    ],
}  # fmt: skip


@line_rule(r"((?:.|\n)+)")
def whole_line(p: Parser, m: re.Match[str]) -> list[str]:
    if not (does := LINES.get(m[1])):
        raise Refused(m[1])
    return does


PARTS: Table = {
    # Bend or Break
    "each player separates all nontoken lands they control into two piles. For each player, one of their piles is chosen by one of their opponents "
    "of their choice. Destroy all lands in the chosen piles. Tap all lands in the other piles": (
        "",
        [],
        [
            *piles_of_all("Players", "[Type(Land), Not(Token)"),
            f'ForEach(what: Players, slot: "them", do: [Choose(who: {THEM}, from: [Player, Among(OpponentsOf({THEM}))], slot: "they"), '
            f'{pile_of("them", 'chooser: Slot("they"), ')}, '
            f'{one_more("gone", ONE)}, {one_more("rest", TWO)}])',
            'Destroy(Slot("gone"))',
            'Tap(Slot("rest"))',
        ],
    ),
}  # fmt: skip


@rule(any_of(PARTS))
def part(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\bX\b", m[1]):
        t.cards.x_said = True
    return as_said(PARTS, t, m)
