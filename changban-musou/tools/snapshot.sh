#!/bin/zsh
# Lead only: keeps a copy of next/game when all scripts compile (APFS clone: nearly no extra disk space).
cd ~/changban-musou; r=$(tools/godot.sh next/game --headless --script res://tests/load_all.gd 2>&1 | grep -a "load_all:")
[[ "$r" == *" 0 bad"* ]] || { echo "not saved: $r"; exit 1; }
d=backups/next-$(date +%H%M); cp -Rc next/game $d && rm -rf $d/.godot && echo "saved $d ($r)"
