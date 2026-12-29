"""Training of the bot, and the checks around it. The plan is in `docs/BOT.md`.

The games are played by the program of `crates/bot`; here is only what learns from them. It needs
PyTorch, which nothing else in this repository does: `uv run --group bot python -m mtg_bot.check`.
"""
