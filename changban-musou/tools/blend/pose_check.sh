#!/bin/zsh
# Builds a scratch hero with the given appearance and renders move sheets, to check for clipping in real poses.
#   tools/blend/pose_check.sh <name> '<appearance json>' [moves...]       e.g. pose_check.sh me '{"torso":"lamellar_cuirass"}' L1 H3 JH MU
# Uses the moves of Guan Yu (two-handed polearm, big swings) and his weapon.  Output: /tmp/pose_check_<name>/sheets/*.jpg  (look at them!)
R=~/changban-musou; N=zz_$1; APP=$2; shift 2; MOVES=("$@"); [[ ${#MOVES} -eq 0 ]] && MOVES=(L1 H3 JH)
D=/tmp/pose_check_$N; rm -rf $D; mkdir -p $D/data/heroes $D/data/weapons $D/assets/heroes $D/assets/weapons
ln -s $R/next/game/assets/char $D/assets/char; ln -s $R/next/game/assets/heroes/tex $D/assets/heroes/tex
python3 - <<PY
import json
h=json.load(open("$R/next/game/data/heroes/guan_yu.json")); h["id"]="$N"; h["appearance"]=json.loads('''$APP'''); h["weapon"]="$N"; h.pop("name_cn",None)
json.dump(h,open("$D/data/heroes/$N.json","w"))
w=json.load(open("$R/next/game/data/weapons/guan_yu.json")); w["id"]="$N"; w["hero"]="$N"; json.dump(w,open("$D/data/weapons/$N.json","w"))
PY
cp $R/next/game/assets/weapons/guan_yu.bin $D/assets/weapons/$N.bin; cp $R/next/game/assets/weapons/guan_yu.json $D/assets/weapons/$N.json
$R/tools/slot.sh blender --background --factory-startup --python $R/tools/blend/hero_factory.py -- $N --data $D/data --out $D/assets/heroes --hero-json $D/data/heroes/$N.json --fast 2>&1 | grep -E "Traceback|Error|line [0-9]+|^WARN |BUILD"
$R/tools/slot.sh blender --background --factory-startup --python $R/tools/preview/pose_sheet.py -- $N $MOVES --data $D --out $D/sheets 2>&1 | grep -E "Traceback|Error|\.jpg"
