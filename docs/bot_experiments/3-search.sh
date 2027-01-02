#!/bin/bash
# Experiment 3: where does the search gain its points? Each part of it against the player inside, on rung 1.
# bash 3-search.sh PROGRAM OUT [PAIRS]. The program has to stay the same meanwhile.
export RAYON_NUM_THREADS=${RAYON_NUM_THREADS:-5}
seed=310
for what in attacks blocks attacks,blocks casts attacks,blocks,casts; do
  seed=$((seed+1))
  echo "$what $($1 play decks=crates/bot/decks/tricks a=search:80,$what b=doubles pairs=${3:-400} seed=$seed)"
done > $2/3-search.txt
