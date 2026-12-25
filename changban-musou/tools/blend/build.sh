#!/bin/zsh
# Rebuilds the character meshes from the Rocketbox bodies.
R=~/changban-musou; BL=/Applications/Blender.app/Contents/MacOS/Blender; A=$R/assets-src/rocketbox/av; O=$R/build/char
run(){ $BL --background --factory-startup --python-exit-code 1 --python $R/tools/blend/build_char.py -- $1 $2 $O > /tmp/bc_$1.log 2>&1; echo "$1 exit $?"; grep -E "EXPORT|Error|error|line [0-9]+" /tmp/bc_$1.log | tail -8 | cut -c1-600; }
run hero $A/Male_Adult_09/Male_Adult_09.fbx & run soldier_a $A/Business_Male_02/Business_Male_02.fbx & run soldier_b $A/Male_Adult_10/Male_Adult_10.fbx & wait
