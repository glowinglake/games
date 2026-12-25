#!/bin/zsh
# usage: tools/blend/limbs_sheet.sh <variants.json> <out.jpg> [--view V] [--cols N] [--ao]     (see limbs_sheet.py; builds and renders in ONE Blender job)
R=~/changban-musou; J=$1; OUT=$2; shift 2
TAG=$(basename $OUT .jpg); rm -rf /tmp/limbs_sheet/$TAG
$R/tools/slot.sh blender --background --factory-startup --python $R/tools/blend/limbs_sheet.py -- $J $TAG $OUT "$@" 2>&1 | grep -E "Traceback|Error|SHEETFAIL|BUILT|line [0-9]+|^WARN |catalog:" | head -80
