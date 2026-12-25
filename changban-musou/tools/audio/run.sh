#!/bin/zsh
# tools/audio/run.sh <script.py> [args]   runs a tools/audio script with the Python that has numpy, scipy, pedalboard, mido, pyloudnorm.
cd "$(dirname "$0")" || exit 1
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$(pwd)"
exec "$HOME/civ-theme/.venv/bin/python" -B "$@"
