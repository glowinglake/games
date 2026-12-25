#!/bin/zsh
# The only permitted way to start Godot for checks. Time-lock lifted by user approval on 2026-12-23.
# tools/godot.sh <project folder> <Godot arguments...>
# Refuses on the user's own copy, backups, and while the user plays.
R=~/changban-musou
P=$(cd "$1" 2>/dev/null && pwd -P); shift
[[ -z "$P" || "$P" == "$R/game" || "$P" == "$R/backups"* ]] && { echo "BLOCKED: use next/game or a copy of it." >&2; exit 97; }
if pgrep -f '^[^ ]*/player/Godot[.]app/Contents/MacOS/Godot --path game' >/dev/null; then echo "BLOCKED: the user is playing now." >&2; exit 97; fi
# Slots: headless script runs 5 at the same time; window runs 1; imports 1 for each project. A run is stopped after 12 minutes (import: 30).
D=/tmp/changban_godot; mkdir -p $D; K=win; N=1; T=720
[[ " $* " == *" --headless "* ]] && { K=headless; N=5; }
[[ " $* " == *" --import "* ]] && { K=import_${P//\//_}; N=1; T=1800; }
L=""
for i in {1..1200}; do
  for n in {1..$N}; do
    c=$D/$K.$n
    if mkdir $c 2>/dev/null; then L=$c; break; fi
    p=$(cat $c/pid 2>/dev/null); [[ -n "$p" ]] && ! kill -0 $p 2>/dev/null && rm -rf $c
  done
  [[ -n "$L" ]] && break; sleep 1
done
[[ -z "$L" ]] && { echo "Timeout: no free Godot slot ($K)." >&2; exit 98; }
echo $$ > $L/pid; trap 'rm -rf $L' EXIT INT TERM
echo "$(date +%H:%M:%S) $P $*" >> $R/docs/reports/godot_runs.log
export CHANGBAN_TEST=1      # Profile must use a separate test save file
# Always silent: the user sleeps near this Mac.
"$R/player/Godot.app/Contents/MacOS/Godot" --audio-driver Dummy --path "$P" "$@" > >(head -c 200000000) 2>&1 & G=$!   # output limit 200 MB
( sleep $T; kill $G ) >/dev/null 2>&1 & W=$!
wait $G; E=$?; pkill -P $W 2>/dev/null; kill $W 2>/dev/null
exit $E
