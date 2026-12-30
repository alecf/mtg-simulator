"""Tiny problems whose answers can be worked out without the engine and without the bot."""

from __future__ import annotations

import random


def burn(
    turns: int, lands: int = 17, bolts: int = 23, life: int = 20, tries: int = 40_000
) -> float:
    """How often somebody who plays perfectly wins by that turn of the game with Mountains and Lightning Bolts
    against someone who does nothing, if each begins half of the games.

    Playing perfectly is simple here: a land in each turn and every Bolt at the opponent. Only the mulligan takes
    thought: a hand is put back if a new one, of which a card more goes to the bottom, wins more often. How many lands
    to keep of seven cards is tried out as well."""
    rng = random.Random(1)
    need = -(-life // 3)
    deck = [1] * lands + [0] * bolts

    def wins(hand_lands: int, hand_bolts: int, first: bool) -> float:
        """How often this hand wins."""
        left = [1] * (lands - hand_lands) + [0] * (bolts - hand_bolts)
        own = (turns + 1) // 2 if first else turns // 2
        won, n = 0, 1500
        for _ in range(n):
            draws = rng.sample(left, own)
            have, spells, board, cast = hand_lands, hand_bolts, 0, 0
            for t in range(own):
                if t or not first:
                    have, spells = have + draws[t], spells + 1 - draws[t]
                if have:
                    have, board = have - 1, board + 1
                now = min(board, spells)
                spells, cast = spells - now, cast + now
            won += cast >= need
        return won / n

    total = 0.0
    for first in (True, False):
        known: dict[tuple[int, int], float] = {}

        def of(
            hand: tuple[int, int], first: bool = first, known: dict[tuple[int, int], float] = known
        ) -> float:
            if hand not in known:
                known[hand] = wins(*hand, first)
            return known[hand]

        then = 0.0
        for size in (4, 5, 6, 7):
            each = []
            for _ in range(tries // 8):
                n = sum(rng.sample(deck, 7))
                best = max(
                    of((k, size - k)) for k in range(size + 1) if k <= n and size - k <= 7 - n
                )
                each.append(max(best, then))
            then = sum(each) / len(each)
        total += then / 2
    return total
