# Banners of Han (長坂無雙)

A 3D Three Kingdoms musou action game built with **Godot 4.8** (Forward+ renderer).

- **36 playable heroes** across 4 factions: **Shu (蜀)**, **Wei (魏)**, **Wu (吳)**, and **Other / Qun (群)**
- **10 historical campaigns** with Chinese (default) & English UI, dialogues, and milestones
- **Mounted combat**, distinct hero strike kits & Musou attacks, and unlockable heroes/campaigns
- **Perspective-scaled hero/officer HP bars** and **attacked-only troop HP bars**
- **Tactical minimap** with baked terrain + **`M` full battlefield map**

---

## Quick Start on Any Mac (First-Time Auto-Setup)

Copy this entire folder to any Mac (Apple Silicon `arm64` or Intel `x86_64`) and run:

```bash
cd changban-musou
chmod +x run.sh   # only needed if execute permissions were lost during copy
./run.sh
```

What happens automatically on the **first launch**:
1. Checks for an existing Godot `4.8.x` binary (`$GODOT_BIN`, `./player/Godot.app`, `/Applications/Godot.app`, `godot4`, or `godot` in `PATH`).
2. If not found on macOS, downloads the official **Godot 4.8-stable** app for your CPU (`arm64` or `x86_64`) from GitHub releases into `./player/Godot.app` (~130 MB), verifies its exact **SHA-512 checksum**, extracts it, and clears the macOS quarantine attribute.
3. Runs the one-time headless asset import (`game/.godot/`, log saved to `/tmp/changban_import.log`).
4. Launches the game.

Subsequent launches reuse `./player/Godot.app` and `game/.godot/` and start immediately offline.

---

## Alternative Launch Options

- **Use an existing Godot 4.8 binary**:
  ```bash
  GODOT_BIN=/path/to/godot ./run.sh
  ```
  or directly:
  ```bash
  godot --path game
  ```
- **Open in Godot Editor (macOS / Linux / Windows)**:
  1. Install **Godot 4.8** (`4.8-stable`, standard build with Forward+).
  2. Open `game/project.godot` in the Godot Project Manager.
  3. Wait for the initial import to complete, then press **F5** to play.

> **macOS note:** If you copied the folder via AirDrop, cloud drive, or a zip without preserving permissions, run `chmod +x run.sh` once before `./run.sh`.

---

## Controls

| Action | Keyboard / Mouse | Gamepad (Xbox / PS / Switch) |
| --- | --- | --- |
| Move | `W` `A` `S` `D` | Left Stick |
| Camera / Zoom | `Mouse` / `↑ ↓ ← →` / Mouse Wheel | Right Stick |
| Light Attack | `J` / `LMB` | `X` / `Square` / `Y` |
| Heavy Attack | `K` / `RMB` | `Y` / `Triangle` / `X` |
| Musou (hold when full) | `L` | `B` / `Circle` / `A` |
| Jump | `Space` | `A` / `Cross` / `B` |
| Guard (hold) | `'` (Apostrophe) | `LB` / `L1` / `L` |
| Dodge | `Shift` | `RB` / `R1` / `R` |
| Lock On Officer | `Tab` | `L3` |
| Center Camera / Face | `P` | `R3` |
| Mount / Dismount Horse | `C` | `D-Pad Up` |
| Full Tactical Map | `M` | — |
| Controls Overlay | `H` | — |
| Pause / Settings | `Esc` | `Start` / `Options` / `Plus` |

**In-game Settings (`Esc` → Settings):**
- Language toggle (**Chinese / English**)
- Color style & vibrancy slider
- **Unlock all heroes and campaigns** toggle

---

## Folder Structure

```text
changban-musou/
├── run.sh          # Self-bootstrapping launcher (auto-downloads Godot 4.8 on macOS)
├── README.md       # This guide
├── game/           # Complete Godot 4.8 project (scripts, shaders, data, assets, tests)
├── tools/          # Static checkers, UI test suite, and build/authoring scripts
└── docs/           # Architecture, hero, campaign, and contract documentation
```

No Git metadata, editor import cache (`game/.godot/`), backups, or temporary build artifacts are included.

---

## Verification & Checks

From inside `changban-musou/`:

```bash
# Static GDScript & shader checks (Python 3)
python3 tools/check/gdcheck.py game
python3 tools/check/shadercheck.py game

# Standalone HUD & UI tests (Python 3)
python3 tools/ui/run_tests.py

# Headless Godot tests (requires Godot 4.8 in ./player or PATH)
./player/Godot.app/Contents/MacOS/Godot --headless --path game --script res://tests/load_all.gd
./player/Godot.app/Contents/MacOS/Godot --headless --path game --script res://tests/test_fixes_and_features.gd
```
