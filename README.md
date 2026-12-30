# Game Development Monorepo

Personal repository for game development projects across engines, genres, and platforms.

## Projects

| Folder | Game | Genre / Engine | Status |
| --- | --- | --- | --- |
| [`ccz/`](ccz/README.md) | **Legend of Cao Cao (三国志曹操传)** | Tactical SRPG remake — TypeScript, React 19, Vite, Canvas 2D (+ legacy Python/Pygame prototype) | Active |
| [`changban-musou/`](changban-musou/README.md) | **Banners of Han (長坂無雙)** | 3D Three Kingdoms musou action — Godot 4.8 (Forward+) | Active |
| [`mir2-web/`](mir2-web/README.md) | **Legend of Mir 2 (热血传奇 1.76)** | Browser MMORPG client & server remake — TypeScript, Node 24+, Vite, SQLite | Active |
| [`war3/`](war3/README.md) | **Emberfall (烬落)** | 3D browser fantasy RTS — TypeScript, Three.js WebGL, Vite | Playable skirmish |

## Repository Structure

```text
.
├── ccz/                # Legend of Cao Cao (SRPG remake: web/, python/, docs/)
├── changban-musou/     # Banners of Han (Godot 4.8 3D musou: game/, tools/, docs/, run.sh)
├── mir2-web/           # Legend of Mir 2 v1.76 browser client & server (packages/, data/, e2e/)
├── war3/               # Emberfall browser RTS (src/, public/, tests/)
├── AGENTS.md           # Agent & verification guidelines per project
└── README.md           # This overview
```

Each game lives in its own top-level subfolder with its own README, build/run scripts, assets, and tests.

## Quick Start

### Legend of Cao Cao (`ccz/`)

```bash
cd ccz/web
pnpm install
pnpm dev
```

Checks:

```bash
cd ccz/web
pnpm typecheck && pnpm test && pnpm build
```

See [`ccz/README.md`](ccz/README.md) and [`ccz/web/README.md`](ccz/web/README.md) for full details.

### Banners of Han (`changban-musou/`)

```bash
cd changban-musou
./run.sh
```

On macOS, `run.sh` automatically detects Godot 4.8 or downloads and verifies the official Godot `4.8-stable` app into `changban-musou/player/Godot.app` on first launch.

Checks:

```bash
cd changban-musou
python3 tools/check/gdcheck.py game
python3 tools/check/shadercheck.py game
python3 tools/ui/run_tests.py
```

See [`changban-musou/README.md`](changban-musou/README.md) for controls, editor setup, and headless Godot tests.

### Legend of Mir 2 (`mir2-web/`)

All converted game assets and a pre-populated `data/mir2.sqlite` are bundled in the repo:

```bash
cd mir2-web
npm install
npm start
```

Then open `http://localhost:7000` in your browser.

Checks:

```bash
cd mir2-web
npm run typecheck && npm test && npm run build && npm run data:check && npm run scripts:check
```

See [`mir2-web/README.md`](mir2-web/README.md) for controls, world regions, settings, and developer notes.

### Emberfall (`war3/`)

```bash
cd war3
npm ci
npm run dev
```

Open the local Vite URL and choose **遭遇战** or switch to **English** and choose **Skirmish**. See [war3/README.md](war3/README.md) for controls and verification.

## Archived Branches

- **`archive/web-phaser`** (tagged `archive/web-phaser-2026-05`) — Earlier React + Phaser 3 + Zustand prototype for `ccz`, preserved off `main` for reference.
