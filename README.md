# CCZ — Legend of Cao Cao (三国志曹操传)

Unified repository for the *Legend of Cao Cao* (KOEI, 1998) tactical SRPG remake.

## Repository Layout

- **`web/` (Active)** — Browser-based remake built with TypeScript, React 19, Vite, and Canvas 2D (Chapter 1 / 6 playable stages, decoupled core engine, armory, procedural 64px tiles & 64×80 units). All future development happens here. See [`web/README.md`](web/README.md) for full details.
- **`python/` (Legacy)** — Original Python + Pygame prototype preserved for reference. See [`python/README.md`](python/README.md).
- **`docs/research/`** — Deep-dive research notes on the 1998 KOEI original (*Sangokushi Sōsōden*): overview, gameplay formulas, story/routes, and historical context.

### Archived Prototype Branch

- **`archive/web-phaser`** (tagged `archive/web-phaser-2026-05`) — Earlier React + Phaser 3 + Zustand web port with Playwright E2E/visual test setup, preserved off `main` for reference.

## Quick Start

### Browser Remake (Active)

```bash
cd web
pnpm install
pnpm dev
```

Run checks:

```bash
cd web
pnpm typecheck
pnpm test
pnpm build
```

### Legacy Python Prototype

```bash
cd python
python3 -m venv .venv
source .venv/bin/activate
pip install pygame
python3 main.py
```
