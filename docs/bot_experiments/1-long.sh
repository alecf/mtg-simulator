#!/bin/bash
# Experiment 1 again with runs of about two hours: six with an equal number of decisions, one after the other, then all matches.
# bash 1-long.sh PYTHON OUT, in a copy of the repository that nobody changes meanwhile. The owner has said yes to long runs.
export CARGO_BUILD_JOBS=4 RAYON_NUM_THREADS=${RAYON_NUM_THREADS:-8} PYTHONPATH=python
py=$1; out=$2; decks=crates/bot/decks/tricks
for seed in 11 12 13 14 15 16; do
  $py -m mtg_bot.train e1b-seed$seed --purpose "experiment 1 again: how equal are 2-hour runs" --minutes 180 --allow-hours 3 \
    --decisions 130000000 --decks $decks --seed $seed --pairs 400 --trace 0.9 --top-rate 0.0003 --magnet 0.1 \
    --copy heuristic --copy-rounds 20 --exam-every 100 --exam-pairs 200 > $out/seed$seed.txt 2>&1 || echo "seed $seed failed"
  tail -n 1 $out/seed$seed.txt > $out/net$seed
done
match=600
for a in 11 12 13 14 15; do for b in $(seq $((a+1)) 16); do
  match=$((match+1))
  echo "$a $b $(target/bot/mtg-bot play a=$(cat $out/net$a) b=$(cat $out/net$b) decks=$decks pairs=1000 seed=$match)"
done; done > $out/matches.txt 2>&1
for a in 11 12 13 14 15 16; do
  echo "$a heuristic $(target/bot/mtg-bot play a=$(cat $out/net$a) b=heuristic decks=$decks pairs=1000 seed=700)"
done > $out/heuristic.txt 2>&1
echo finished
