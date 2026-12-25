#!/bin/zsh
# tools/check/all.sh : runs every engine-free check and prints one summary. Never starts Godot.
# Usage: tools/check/all.sh [--quick] [--partial]   (--partial: data authors still writing; --quick: skip unit tests of the tools)
cd "$(dirname "$0")/../.." || exit 2
ROOT=next/game; QUICK=0; PARTIAL=""
for a in "$@"; do [[ $a == --quick ]] && QUICK=1; [[ $a == --partial ]] && PARTIAL="--partial"; done
typeset -A RC; ORDER=()
run() { local name=$1; shift; echo; echo "=== $name"; "$@"; RC[$name]=$?; ORDER+=($name); }
[[ -f tools/check/gdcheck.py ]] && run "gdcheck (scripts)" python3 tools/check/gdcheck.py $ROOT
run "contract (ARCH sec. 7)" python3 tools/check/contract.py $ROOT
run "shadercheck" python3 tools/check/shadercheck.py $ROOT
run "validate_data" python3 tools/check/validate_data.py $PARTIAL --no-warn
if [[ -f tools/check/gdsim.py && -d tools/check/tests/sim ]]; then run "gdsim tests" python3 tools/check/gdsim.py --all; fi
if (( ! QUICK )); then
  run "tool unit tests" python3 -m unittest discover -s tools/check/tests -p 'test_*.py'
fi
echo; echo "================ SUMMARY ================"
bad=0
for n in $ORDER; do
  if [[ ${RC[$n]} == 0 ]]; then printf "  %-22s OK\n" "$n"; else printf "  %-22s FAILED (exit %s)\n" "$n" "${RC[$n]}"; bad=1; fi
done
exit $bad
