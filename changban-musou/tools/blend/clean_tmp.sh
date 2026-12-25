#!/bin/zsh
# Removes scratch builds (ids starting with zz_ or t_) from the game's asset folders and /tmp sheets.
R=~/changban-musou
find $R/next/game/assets/heroes -maxdepth 2 \( -name 'zz_*' -o -name 't_*' -o -name 'v0*' \) -type f -delete
rm -rf /tmp/slot_sheet /tmp/bodies_sheet
echo cleaned
