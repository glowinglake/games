#!/bin/zsh
# tools/slot.sh blender <args>   runs Blender with at most 7 jobs in parallel on this Mac.
# tools/slot.sh run <command>    same limit for other heavy commands.
D=/tmp/changban_slots; mkdir -p $D
while true; do
  for i in 1 2 3 4 5 6 7; do
    if mkdir $D/$i 2>/dev/null; then echo $$ > $D/$i/pid; S=$D/$i; break 2; fi
    p=$(cat $D/$i/pid 2>/dev/null); [[ -n "$p" ]] && ! kill -0 $p 2>/dev/null && rm -rf $D/$i
  done; sleep 1
done
trap 'rm -rf $S' EXIT INT TERM
k=$1; shift
if [[ $k == blender ]]; then /Applications/Blender.app/Contents/MacOS/Blender "$@"; else "$@"; fi
