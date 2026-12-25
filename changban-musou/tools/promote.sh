#!/bin/zsh
# Lead only: copies the tested staging tree next/game to the user's game/ (with prepared imports, so that the first start is fast).
set -e
cd ~/changban-musou
pgrep -f "Contents/MacOS/Godot --path game" >/dev/null && { echo "The user is playing."; exit 1; }
b=backups/before-$(date +%m%d-%H%M); mkdir -p $b; rsync -a --exclude .godot game/ $b/
rsync -a --delete next/game/ game/
touch game/.godot/prepared
diff -rq next/game game -x .godot | head; echo "Promoted. Old copy: $b"
