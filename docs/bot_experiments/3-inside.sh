#!/bin/bash
# Before experiment 3: do the repairs from the entrance exam help in games? Each alone and all together, on rung 1.
# bash 3-inside.sh PROGRAM OUT [PAIRS]. The program has to stay the same meanwhile.
export RAYON_NUM_THREADS=${RAYON_NUM_THREADS:-5}
say() { echo "$1 against $2: $("$program" play decks=crates/bot/decks/tricks a=$1 b=$2 own=1 pairs=$3 seed=$4)"; }
program=$1
{
  say thrifty doubles 1300 301
  say search:80,thrifty search:80 ${3:-300} 302
  say search:80,late search:80 ${3:-300} 303
  say search:80,mixed search:80 ${3:-300} 304
  say search:80,mixed,late,thrifty search:80 ${3:-300} 305
} > $2/3-inside.txt
