#!/bin/bash
# Experiment 4: what is the hidden hand worth? The same search with three levels of knowledge, on rung 1 and on the
# comparison decks without tricks. First the entrance exam (`mtg-bot exam`), without which a small gap means nothing.
# bash 4-hidden-hand.sh PROGRAM OUT [PAIRS] [FIRST SEED]. The program has to stay the same meanwhile.
# A second round, with 1000 pairs and other seeds, for every margin that contains 2 or 5 points; only that one counts then.
export RAYON_NUM_THREADS=${RAYON_NUM_THREADS:-5}
seed=${4:-400}
for decks in tricks plain; do
  for knows in hand all; do
    seed=$((seed+1))
    echo "$decks $knows $($1 play decks=crates/bot/decks/$decks a=search:80,$knows b=search:80,list pairs=${3:-500} seed=$seed)"
  done
done > $2/4-hidden-hand-$seed.txt
