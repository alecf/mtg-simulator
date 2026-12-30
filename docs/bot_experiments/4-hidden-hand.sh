#!/bin/bash
# Experiment 4: what is the hidden hand worth? The same search with three levels of knowledge, on rung 1 and on the
# comparison decks without tricks. First the entrance exam (4-exam.md), without which a small gap means nothing.
# bash 4-hidden-hand.sh PROGRAM OUT INSIDE [PAIRS] [FIRST SEED]. The program has to stay the same meanwhile.
# INSIDE is what the players inside are like, with a comma in front: ",mixed,late,thrifty", or "".
# The first line is the control: equal bots with their own random numbers. If its margin leaves out 50%, nothing else counts.
# A second round, with 1000 pairs and other seeds, for every margin that contains 2 or 5 points; only that one counts then.
export RAYON_NUM_THREADS=${RAYON_NUM_THREADS:-5}
seed=${5:-400}
fair=search:80,list$3
play() { "$program" play own=1 pairs="$pairs" decks=crates/bot/decks/$1 a=$2 b=$fair seed=$3; }
program=$1; pairs=${4:-500}
{
  echo "tricks list $(play tricks "$fair" "$seed")"
  for decks in tricks plain; do
    for knows in hand all; do
      seed=$((seed+1))
      echo "$decks $knows $(play $decks "search:80,$knows$3" $seed)"
    done
  done
} > "$2/4-hidden-hand-${5:-400}.txt"
