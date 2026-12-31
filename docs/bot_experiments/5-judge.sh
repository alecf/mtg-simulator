#!/bin/bash
# After a night of experiment 5: every hour's network against Heuristic, against the three scripts, against the network of two hours
# before, and with the twins and controls.
# bash 5-judge.sh PROGRAM RUN OUT. RUN is the folder of the run. It takes about as many minutes as there are networks.
export RAYON_NUM_THREADS=${RAYON_NUM_THREADS:-5}
hourly() {
  python3 - "$1" <<'P'
import json, pathlib, sys
run = pathlib.Path(sys.argv[1])
rounds = {r["round"]: r["minutes"] for r in map(json.loads, open(run / "log.jsonl")) if "steps" in r}
kept = [(rounds[n], p) for p in sorted(run.glob("net-*.bin")) if (n := int(p.stem[4:])) in rounds]
for hour in range(11):
    print(hour, min(kept, key=lambda k: abs(k[0] - 60 * hour))[1])
P
}
hourly "$2" | while read -r hour net; do
  for b in heuristic always never holds; do
    echo "$hour $b $("$1" play a="$net" b=$b decks=crates/bot/decks/tricks pairs=1000 seed=$((500+hour)))"
  done
  nets[hour]=$net
  if [ "$hour" -ge 2 ]; then
    earlier=${nets[$((hour-2))]}
    echo "$hour earlier $("$1" play a="$net" b="$earlier" decks=crates/bot/decks/tricks pairs=1000 seed=$((550+hour)))"
  fi
  "$1" twins ask "$net" 200 | sed "s/^/$hour twins /"
done > "$3"
