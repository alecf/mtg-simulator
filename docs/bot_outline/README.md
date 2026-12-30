Notes for the outline (`docs/BOT_OUTLINE.md`, once it is written), one file for each step of the board in [BOT_STATUS.md](../BOT_STATUS.md). They
may be longer than the outline: sources, numbers, and arithmetic stay here, so that nobody has to look them up twice.

`scripts/` has the throwaway scripts behind the numbers of steps 5, 6, and 8, as text, so that nobody runs or checks them as
part of the project. `5-base.py.txt` was `base.py` in a folder of its own, and so on: they import each other by those names, and run
with `PYTHONPATH=python:<that folder>`.
