"""Play random games between two simple decks and summarize them.

uv run python python/examples/random_games.py --games 1000
"""

import argparse
import time
from collections import Counter

from mtg_sim import simulate

GREEN = """
17 Forest
10 Runeclaw Bear
7 Centaur Courser
6 Rumbling Baloth
"""
RED = """
17 Mountain
4 Mons's Goblin Raiders
8 Goblin Piker
6 Gray Ogre
5 Hill Giant
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--games", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--check", action="store_true", help="verify the engine while playing")
    args = ap.parse_args()

    start = time.perf_counter()
    results = simulate(
        [GREEN, RED], games=args.games, seed=args.seed, check=50 if args.check else 0
    )
    elapsed = time.perf_counter() - start

    aborted = sum(r.aborted is not None for r in results)
    print(f"{len(results)} games in {elapsed:.1f}s ({len(results) / elapsed:.0f} per second)")
    print(
        f"green {sum(r.winner == 0 for r in results)}, red {sum(r.winner == 1 for r in results)},"
    )
    print(f"drawn {sum(r.draw for r in results)}, aborted {aborted}")
    print("losses:", dict(Counter(why for r in results for why in r.lost if why)))
    print(f"average length: {sum(r.turns for r in results) / len(results):.1f} turns")
    if aborted:
        raise SystemExit("some games did not finish")


if __name__ == "__main__":
    main()
