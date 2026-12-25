#!/bin/zsh
# Launches Banners of Han (長坂無雙).
# On macOS, if Godot 4.8 is not found locally, this script downloads and
# SHA-512-verifies the official Godot 4.8-stable macOS app into ./player/.
set -euo pipefail

cd "$(dirname "$0")"

GODOT_TAG="4.8-stable"
REQUIRED_PREFIX="4.8."

is_godot_48() {
  local bin="$1"
  [[ -n "$bin" && -x "$bin" ]] || return 1
  local ver
  ver="$("$bin" --version 2>/dev/null || true)"
  [[ "$ver" == ${REQUIRED_PREFIX}* ]]
}

download_godot_macos() {
  local arch url sha tmp_zip tmp_dir
  arch="$(uname -m)"
  case "$arch" in
    arm64)
      url="https://github.com/godotengine/godot/releases/download/${GODOT_TAG}/Godot_v${GODOT_TAG}_macos.arm64.zip"
      sha="3df1db4f3b3ecfaf9d759166e3129881a3cf88e3c2ad9190cbd6d7831c42826aa13aa468e71d83c27368c6fabd0f5689b6902ce3ce350e60a04ac081ae8991b5"
      ;;
    x86_64)
      url="https://github.com/godotengine/godot/releases/download/${GODOT_TAG}/Godot_v${GODOT_TAG}_macos.x86_64.zip"
      sha="17bfb243272f764d2b29e3748f102ea9a4115b8f2dd40d88b951415b996d158b70dd79f9df3236bab06084ae06123e5374b098a4f84e6b070904f17c9e9eb5f8"
      ;;
    *)
      echo "Error: Unsupported macOS architecture '${arch}'." >&2
      echo "Install Godot ${GODOT_TAG} manually or pass GODOT_BIN=/path/to/godot." >&2
      exit 1
      ;;
  esac

  echo "Godot 4.8 not found. Downloading official Godot ${GODOT_TAG} (${arch})..."
  tmp_dir="$(mktemp -d "${TMPDIR:-/tmp}/changban_godot.XXXXXX")"
  tmp_zip="${tmp_dir}/godot.zip"
  trap 'rm -rf "$tmp_dir"' EXIT INT TERM

  curl -fL --progress-bar "$url" -o "$tmp_zip"

  echo "Verifying SHA-512 checksum..."
  local actual_sha
  actual_sha="$(shasum -a 512 "$tmp_zip" | awk '{print $1}')"
  if [[ "$actual_sha" != "$sha" ]]; then
    echo "Error: SHA-512 checksum mismatch for Godot ${GODOT_TAG}!" >&2
    echo "  Expected: $sha" >&2
    echo "  Actual:   $actual_sha" >&2
    exit 1
  fi

  echo "Extracting Godot.app to ./player/..."
  rm -rf "$PWD/player/Godot.app"
  mkdir -p "$PWD/player"
  if command -v ditto >/dev/null 2>&1; then
    ditto -xk "$tmp_zip" "$tmp_dir/out"
  else
    unzip -q "$tmp_zip" -d "$tmp_dir/out"
  fi
  mv "$tmp_dir/out/Godot.app" "$PWD/player/Godot.app"
  xattr -dr com.apple.quarantine "$PWD/player/Godot.app" 2>/dev/null || true

  rm -rf "$tmp_dir"
  trap - EXIT INT TERM
  echo "Godot ${GODOT_TAG} installed into ./player/Godot.app."
}

G=""
if [[ -n "${GODOT_BIN:-}" ]]; then
  if [[ ! -x "$GODOT_BIN" ]]; then
    echo "Error: GODOT_BIN='${GODOT_BIN}' is not executable." >&2
    exit 1
  fi
  G="$GODOT_BIN"
elif [[ -x "$PWD/player/Godot.app/Contents/MacOS/Godot" ]]; then
  G="$PWD/player/Godot.app/Contents/MacOS/Godot"
elif is_godot_48 "/Applications/Godot.app/Contents/MacOS/Godot"; then
  G="/Applications/Godot.app/Contents/MacOS/Godot"
elif command -v godot4 >/dev/null 2>&1 && is_godot_48 "$(command -v godot4)"; then
  G="$(command -v godot4)"
elif command -v godot >/dev/null 2>&1 && is_godot_48 "$(command -v godot)"; then
  G="$(command -v godot)"
elif [[ "$(uname -s)" == "Darwin" ]]; then
  download_godot_macos
  G="$PWD/player/Godot.app/Contents/MacOS/Godot"
else
  echo "Error: Godot ${GODOT_TAG} not found." >&2
  echo "Install Godot ${GODOT_TAG} (https://godotengine.org/download/archive/4.8-stable/)" >&2
  echo "and either add it to PATH or run: GODOT_BIN=/path/to/godot ./run.sh" >&2
  exit 1
fi

# One-time asset import (and re-import if files in game/ changed since last start).
if [[ ! -e game/.godot/prepared || -n "$(find game -newer game/.godot/prepared -type f -not -path '*/.godot/*' -print -quit)" ]]; then
  echo "Preparing game assets (first run takes ~15-60 seconds)..."
  mkdir -p game/.godot
  "$G" --headless --path game --import > /tmp/changban_import.log 2>&1
  touch game/.godot/prepared
fi

echo "Launching Banners of Han..."
exec "$G" --path game
