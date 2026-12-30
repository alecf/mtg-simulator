#!/bin/bash
# Experiment 1: six equal training runs one after the other, then all matches between them.
# bash 1-speed.sh PYTHON OUT, in a copy of the repository that nobody changes meanwhile.
export CARGO_BUILD_JOBS=4 RAYON_NUM_THREADS=5 PYTHONPATH=python
py=$1; out=$2; decks=crates/bot/decks/tricks
for seed in 1 2 3 4 5 6; do
  $py -m mtg_bot.train e1-seed$seed --purpose "experiment 1: how equal are equal runs" --minutes 58 --rounds 240 \
    --decks $decks --seed $seed --pairs 400 --trace 0.9 --top-rate 0.0003 --magnet 0.1 \
    --copy heuristic --copy-rounds 20 --exam-every 40 --exam-pairs 200 > $out/seed$seed.txt 2>&1 || echo "seed $seed failed"
  tail -n 1 $out/seed$seed.txt > $out/net$seed
done
match=100
for a in 1 2 3 4 5; do for b in $(seq $((a+1)) 6); do
  match=$((match+1))
  echo "$a $b $(target/bot/mtg-bot play a=$(cat $out/net$a) b=$(cat $out/net$b) decks=$decks pairs=1000 seed=$match)"
done; done > $out/matches.txt 2>&1
for a in 1 2 3 4 5 6; do
  echo "$a heuristic $(target/bot/mtg-bot play a=$(cat $out/net$a) b=heuristic decks=$decks pairs=1000 seed=200)"
done > $out/heuristic.txt 2>&1
echo finished
