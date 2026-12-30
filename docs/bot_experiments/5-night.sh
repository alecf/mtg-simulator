#!/bin/bash
# Experiment 5: can self-play learn to respect a trick? One night: 10 hours of training. Three nights, with 1, 2, and 3.
# 1 and 2 begin with a copy of Heuristic, 3 with random weights.
# bash 5-night.sh PYTHON NIGHT OUT, in a copy of the repository that nobody changes meanwhile. The owner has said yes to 10 hours.
export CARGO_BUILD_JOBS=4 RAYON_NUM_THREADS=${RAYON_NUM_THREADS:-8} PYTHONPATH=python
copy="--copy heuristic --copy-rounds 20"
[ "$2" = 3 ] && copy=""
$1 -m mtg_bot.train e5-night$2 --purpose "experiment 5: does self-play learn to respect a trick" \
  --minutes 600 --allow-hours 10 --rounds 1000000 --decks crates/bot/decks/tricks --seed $((50+$2)) --pairs 400 \
  --trace 0.9 --top-rate 0.0003 --magnet 0.1 --exam-every 100 --exam-pairs 200 $copy > $3/night$2.txt 2>&1
