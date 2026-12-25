#!/bin/zsh
# usage: tools/blend/slot_sheet.sh <slot> [options of slot_sheet.py]   (see tools/blend/slot_sheet.py)
R=~/changban-musou; S=$1; shift
VIEW=three_quarter; OUT=$R/docs/factory/img/slot_$S.jpg; COLS=6; ARGS=(); TAG=""; SR=${SLOT_SHEET_ROOT:-/tmp/slot_sheet}
while [[ $# -gt 0 ]]; do case $1 in --view) VIEW=$2; shift 2;; --out) OUT=$2; shift 2;; --cols) COLS=$2; shift 2;; --tag) TAG=$2; ARGS+=(--tag $2); shift 2;; *) ARGS+=($1); shift;; esac; done
rm -rf $SR/$S$TAG
$R/tools/slot.sh blender --background --factory-startup --python $R/tools/blend/slot_sheet.py -- $S $ARGS 2>&1 | grep -E "Traceback|Error|SHEETFAIL|line [0-9]+|^WARN " | head -20
ITEMS=("${(@f)$(awk -F'\t' -v d=$SR/$S$TAG '{printf "%s=%s/%s\n",$2,d,$1}' $SR/$S$TAG/labels.txt)}")
$R/tools/slot.sh blender --background --factory-startup --python $R/tools/preview/catalog.py -- $OUT --view $VIEW --cols $COLS --size 520 $ITEMS 2>&1 | grep -E "catalog:|Error"
