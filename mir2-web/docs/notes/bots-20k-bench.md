# 20 000 bots: bench results

Plan: `docs/superpowers/plans/2026-11-27-bots-20k.md`. Machine: Apple M3 Max, Node 24.

How to run (copies only; never `data/mir2.sqlite`):

```bash
mkdir -p /tmp/mir2-bench
sqlite3 -readonly data/mir2.sqlite ".backup /tmp/mir2-bench/live.sqlite"
npm run bots:clone -- --from /tmp/mir2-bench/live.sqlite --to /tmp/mir2-bench/live20k.sqlite --times 4
cp /tmp/mir2-bench/live.sqlite /tmp/mir2-bench/run5k.sqlite
npm run bots:bench -- --db /tmp/mir2-bench/run5k.sqlite --bots 5000 --warm 70 --secs 30
cp /tmp/mir2-bench/live20k.sqlite /tmp/mir2-bench/run20k.sqlite
npm run bots:bench -- --db /tmp/mir2-bench/run20k.sqlite --bots 20000 --warm 230 --secs 30
```

- Warm-up: open loop, 20 ms of game time per tick, while the bots log in (100 per second).
- Measure: closed loop, game time moves by the real tick length (like `setInterval` in `net/server.ts`).
  `realTimeRatio` > 1 means the run is faster than real time.
- "20k warm tick" = the tick time printed at the end of the warm-up (all 20 000 bots online, 20 ms steps).

## Results

| Task | 5k meanTickMs | 5k worstMs | 20k warm tick | 20k meanTickMs | 20k realTimeRatio | 20k heap MB |
|---|---|---|---|---|---|---|
| Baseline (after `deefd59`) | 9.17 | 38.7 | not measured | 4 363 (from the earlier scratch bench) | 1.0 | 696 |
| Scratch test: findPlayer with a name map | - | - | 60-80 | 1 275 | 1.0 | 650 |
| Task 2: findPlayer name map | 8.88 | 34.2 | 73.5 | 1 103 (spiral) | 1.0 | 736 |
| Task 3: guild lookups, foe scan every 500 ms | 8.93 | 39.1 | (see Task 5) | | | |
| Task 4: objectsInRange order field | 8.63 | 26.5 | | | | |
| Task 5: World.tick and monster loop without closures | 7.86 | 34.1 | ~40 | 309 (spiral) | 1.0 | 839 |
| Task 6: bag memo, door and shop index, pickSpot flags and liking without new strings, world.humans | 6.93 | 31.3 | | | | |
| Task 7: no think while the last queued action waits (about one think per step) | 6.71 | 32.5 | | | | |
| Task 8: think time limit 8 ms per tick, monster buckets by time, think lag in the panel | 6.53 (lag 20) | 21.8 | 14-17 | 15.73 (lag 1 457) | 1.29 | 647 |
| Task 9 + Player.nameKey (final) | 6.65 (lag 40) | 37.7 | 15-17 | 15.22 (lag 1 739) | 1.33 | 621 |

## Result (Task 10 gate, 2026-11-27)

- **Tick:** met. 20 000 bots: mean tick 15.2 ms (bots 8.6 ms, world 6.6 ms), worst 58.8 ms, 1.33 x faster than real
  time; heap 621 MB. Before: 4 363 ms (closed loop).
- **Think lag:** not met. Bots need more than the 8 ms think limit, so a bot thinks about 1.7 s late (a walking bot
  queues one step per think, so it walks slower). 5 000 bots: 6.65 ms per tick, lag 40 ms (one or two ticks).
- **What is left** (final 20k profile, share of all CPU): A* (`plan` + `path.run`) 22%, `World.tick` player loop
  13.6% self, guild facts of guildless bots 9% (`isChief` for every bot near them), monster AI 10%, `objectsInRange` 7%.
- **Next lever:** a far-bot mode (bots that no person sees skip cell steps and A*), which needs a user decision
  (plan Task 10). Smaller levers: guild join scans less often, A* budget per tick, a bigger think limit (10 ms).

## A* worker pool (plan `docs/superpowers/plans/2026-11-27-astar-workers.md`)

| Run | meanTickMs | botMs | worldMs | worstMs | thinkLagMs |
|---|---|---|---|---|---|
| 5k, 0 workers | 6.46 | 3.36 | 3.11 | 22.5 | 20 |
| 5k, 4 workers | 5.99 | 2.91 | 3.07 | 33.9 | 34 |
| 20k, 0 workers (final row above) | 15.22 | 8.63 | 6.59 | 58.8 | 1 739 |
| 20k, 4 workers | 16.88 | 8.30 | 8.58 | 39.1 | 652 |

With the far searches in workers the 8 ms think limit covers more thinks: the lag falls to about a third. The world part
grows (more bots walk and fight, so the world has more actions to run).
