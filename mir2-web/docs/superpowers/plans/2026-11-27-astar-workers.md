# A* Worker Pool Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax. One task at a time.

**Goal:** Move the bots' far A* searches (`PathSearch.run`, 17% of all CPU with 20 000 bots) off the main thread into a pool of `worker_threads`, so the think time limit (8 ms per tick) covers more thinks and the think lag falls.

**Architecture:** Near searches (at most 24 cells away, at most 2 500 nodes) and path-cache joins stay on the main thread: they are cheap and must answer at once. A far search becomes a job: the brain sends the start, the goal and a map grid, and gets `'wait'` until the result comes back (the `'wait'` path exists today: a far search already spreads over many thinks). Each map has a shared grid (`SharedArrayBuffer`, 1 byte per cell) that all workers read without a copy. The grid is the static walk grid with gate cells, fixed cells (NPCs, guards, statues) and closed castle doors blocked; it is stamped again when the bot manager rebuilds the fixed cells (every 60 s). One bit per cell keeps the plain walk flag, so the one gate a bot walks to can be opened per job.

**Tech Stack:** Node 24 `worker_threads`, `SharedArrayBuffer`, tsx (the worker runs TypeScript with `execArgv: ['--import', 'tsx']`), Vitest.

## Decisions

- Workers: `MIR2_PATH_WORKERS` (default 4; 0 = no pool, the old main-thread search). Tests use 0 except the pool tests.
- A far search in a worker costs no main-thread node budget. At most 4 jobs wait per worker (16 in all with 4 workers); a bot that finds the queue full gets `'wait'` and asks again on a later think.
- A job is keyed like today's `farSearch` (map, start, goal, near). A bot that moves or changes goal drops its job; a late result for a dropped job is thrown away.
- Results equal the main-thread search: the worker runs the same `PathSearch` over the same cells. A grid snapshot is up to 60 s old (fixed cells and doors); the walk code already handles a blocked step.

## Tasks

- [ ] 1. `bots/pathGrid.ts`: `buildBase(env)` (static walk bits, once per map), `stamp(base, gates, fixed, doors)` -> `SharedArrayBuffer`, `GridWalkable` (reads the bytes; `allowed` cell may pass if its plain walk bit is set). Unit test: the grid answers like `brain.walkable()` on a map with a wall, a gate and a fixed cell.
- [ ] 2. `bots/pathWorker.ts` (worker entry) and `bots/pathPool.ts` (`submit`, `poll`, `cancel`, `close`, `idle()` for tests; workers `unref()`). Unit test: a pool with 2 workers returns the same path as `PathSearch` for 20 random start/goal pairs on a maze map, and a cancelled job's result is dropped.
- [ ] 3. `BotManager`: option `pathWorkers`; grid per map cached with the fixed-cell set it was stamped from; `env.farPath(map, sx, sy, tx, ty, near, allowed)` -> `Cell[] | null | 'wait'`; pool closed in `shutdown()`. `brain.plan()` far branch uses it when the pool exists. `Envir.dynamicBlockedKeys()` for the doors.
- [ ] 4. `net/server.ts` passes `MIR2_PATH_WORKERS`; `botBench.ts` gets `--workers`. Bench 5 000 and 20 000 bots with 0 and 4 workers; add rows to `docs/notes/bots-20k-bench.md`.
- [ ] 5. Full gate (`npm run typecheck && npx vitest run`), commit (stage only these files; `net/server.ts` and `botManager.ts` hold another agent's uncommitted hunks: stage only this work's hunks).
