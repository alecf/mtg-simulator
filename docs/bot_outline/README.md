Notes for the outline ([`docs/BOT_OUTLINE.md`](../BOT_OUTLINE.md)), one file for each step of the board in [BOT_STATUS.md](../BOT_STATUS.md). They
may be longer than the outline: sources, numbers, and arithmetic stay here, so that nobody has to look them up twice.

`scripts/` has the throwaway scripts behind the numbers of steps 5, 6, and 8, as text, so that nobody runs or checks them as
part of the project. `5-base.py.txt` was `base.py` in a folder of its own, and so on: they import each other by those names, and run
with `PYTHONPATH=python:<that folder>`.

**Where a note and the outline differ, the outline decides.** What the two reviews and the last step changed:
- Note 8's test with 200 copies of the champion can't fail: identical bots play both games of a pair the same way, so every pair is
  exactly 50%. The copies need their own random numbers.
- An exploiter's limit is 60% everywhere (note 6: 55%). Puzzles are scored by winning chance lost everywhere (note 8: solved or not).
- The time limit is about 150 ms per unforced decision, set finally when bot 4 is measured (note 8: 50 ms).
- Note 7's "agreement with real games" (0.43, 0.58, 0.65) is defined nowhere. The learned judge has to pass note 8's check instead.
- Bot 4 draws from the network's probabilities, and overrules them only for a clear gain (note 7: takes the best).
