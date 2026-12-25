# OfficerAI design notes (owner: ai, worker officer_ai)

File: `next/game/scripts/battle/officer_ai.gd` (class OfficerAI). Test: `tools/check/tests/ai_officer.gd` (gdsim).
`setup(f, kind, battle)` / `think(dt)`. It drives the fighter only through `f.command(move, guard, musou_held)`, `f.press(kind)` and `f.face_dir`
(plus `f.hp` while healing at a base). Fighter and battle are duck typed.

## 1. Frame structure
| Rate | Work |
|---|---|
| every frame | history sample of the threat (ring buffer, 64 samples at <= 60 Hz), delayed picture, reaction events, burst executor (combo presses at the cancel time), movement wish, smoothing, anti-idle watchdog, one `command()` and at most one `press()` |
| 9 Hz (0.11 s +- 10 percent), staggered by `index_in_battle.fighters % 6` | target choice and rotation, threat choice, soldier counts (sim, every 2nd tick), life cycle (retreat, heal), call troops, musou decision, mode and spacing, plan choice, nav path direction |

No allocation in the frame path (scalars and preallocated arrays). Dictionaries are made only by a troop call (every 20 s at most).
The nav flow field is read at 9 Hz (`dir_to`, only when the goal is farther than 7 m), not every frame.

## 2. Move tables (built in setup from `f.data.moves`)
Every move is read into: first hit time `t1`, last hit time, `reach` (arc: range; circle: range + offset; line: range; ring: range with `inner` as the near limit;
cone_far: range with `from` as the near limit; projectile only moves: 0.9 x speed x life), `reach_l` = reach + lunge x min(t1, 0.5) x 0.9, half angle, damage (hits plus
projectiles x count), recovery (`dur - last hit`, and `dur - cancel`), armor, guard break (`break > 0`), ground hit, launch, projectile range, telegraph hold (`tele`, else 0.30 light / 0.45 heavy, times `f.tele_scale`).
The combo graph is walked through the `light` / `heavy` links from L1 and H1 up to three presses: at most 14 plans, each with total damage, duration, first move numbers, heavy ending.
Plan score (`_score_plan`): damage, quick wind-up (`t1` plus hold), reach, armor, lunge when far, heavy ending, projectile when far, guard break and heavy first when the target guards (seen with delay),
ground move when the target is down (others -30: not chosen), launch or ground move when airborne, wide arc against soldiers, plus noise. The plan is kept for 1.2 s so that it does not flip.
The preferred reach (spacing) is the first-move reach of the best neutral plan of the personality; the ranger uses 0.62 x projectile range (7 to 13 m).

## 3. Human-like reaction
* Every frame the threat (target when within 12 m, else the nearest opposing fighter within 9 m) is stored in a ring buffer: phase, move id, move time, `recover_left`, guarding, distance, facing, strike window.
* The AI reads only the entry that is `reaction` seconds old. `reaction` is drawn from the difficulty range plus a personality shift (floor 0.10 s) and re-drawn every 1.5 to 3 s and at every notice. The view time never goes backwards.
* When an attack start is seen (new move, or move time went back): reach and facing are checked with the data of the attacker; time to the next hit and to the last hit is computed from the strike window, the telegraph hold and the age of the picture.
  A mistake roll can drop the reaction. Then: dodge (timed to land 0.10 to 0.15 s before the hit, only when it is not too late), guard (raised after 0.02 to 0.06 s motor delay, held until 0.25 to 0.45 s after the last hit) or nothing (the charger often trades with armored moves).
  Attacks that break the guard, or heavy armored hits, push toward dodge. A guard that is held cancels the chain of the officer's own burst.
* Counter (duelist, guardian, others less): after avoiding, it opens a punish window from the time of the last hit of the attacker to the end of its recovery, closes in at full speed and hits with a plan whose wind-up fits the window (guardian prefers a heavy first move).
* Punish (all): `recover_left() > 0.3` after the last hit (or in hit stun, dodge, down, getup) within reach + 3.5 m, chance `punish` of the difficulty. The duelist also reads a dodge: it holds the attack for the 0.4 s of the dodge and hits the end.
* Never attacks an unreachable target: real-time check at each press and at each chain press (invulnerable, dead, down without ground move, airborne without launch or ground move).

## 4. Fairness rules in the code
* A burst has at most 3 presses (`MAX_CONSEC`, in practice `min(profile cmax, difficulty cmax)`), then a break of 0.4 to 1.0 s (difficulty range) before the next burst. `max_consec` is public for tests.
* A burst ends at once when the officer is hit, dodges, guards (reaction) or the target becomes unreachable.
* No attack press within the motor delay of a guard reaction, during musou, or while a dodge is planned.
* With two or more opposing fighters within 12 m it changes target every 4 to 7 s: the new target is kept for 4 to 7 s (rotation lock). The pairing bonus for officers is 6 m, the bonus for the present target 7 m.
* The break after a burst (0.4 to 1.0 s by difficulty) counts from the end of the move that is still running when the burst is cut short (hit, guard, dodge, target lost).
* Idle watchdog: if the fighter is free, not guarding, speed below 0.4 m/s for 0.45 s, it moves sideways at 0.8 for 0.7 s. Strafe direction switches every `smin` to `smax` seconds (1 to 2.5 s).

## 5. Life cycle
Retreat below the personality threshold (a hunted officer that cannot heal for 16 s turns and fights for 12 s: no endless running) to the nearest owned base (`director.bases`, owner `enemy` for team 1, `player` for team 0, ints also accepted) or to the rally point (spawn position). At the base:
`f.hp += 2.5 percent of hp_max per second` (rally point 1.25 percent), until 85 percent. If an opposing fighter camps within 5 m for 1.5 s: it fights again when hp > 40 percent, else it moves to another base. After healing it returns to the personality behaviour.
Call troops: `sim.notify("call", {team, pos, count 12, target})`, cool down 20 s (tactician, guardian, coward).
Musou: bar full, per-bar roll (`musou` weight x difficulty), then when 3+ enemies are near or the target is in the reach of MU (ranger: 3.5 to 16 m when MU has projectiles). Press, hold 1.0 to 2.2 s with `musou_held`, release: the finisher plays.
Allied officers (team 0): same code. Targets are enemy officers first (pairing within 14 m), enemy soldiers (`sim.nearest_soldier(1 - team, pos, 12)`, `sim.pos[i]`) when no fighter is within 16 m (not charger, coward, tactician), else they stay about 7 m from the player. Enemy officers with no target in range walk toward the player (charger: whole map, nav path).

## 6. Personalities (normal difficulty; `PROFILES` in the file)
| | duelist | charger | guardian | ranger | tactician | coward |
|---|---|---|---|---|---|---|
| reaction shift (s) | -0.02 | +0.04 | -0.01 | 0 | +0.02 | -0.03 |
| attack interval factor | 1.0 | 0.55 | 1.5 | 1.1 | 1.4 | 1.7 |
| preferred distance (x reach) | 0.95 (edge) | 0.55 | 0.75 | 0.62 x projectile range, 7 to 13 m | 0.8, behind soldiers | 0.9, 7.5 m without advantage |
| burst presses | 2 to 3 | 3 | 1 to 2 | 1 to 2 | 1 to 2 | 1 to 2 |
| guard / dodge chance | 0.50 / 0.35 | 0.10 / 0.25 | 0.85 / 0.10 | 0.25 / 0.55 | 0.40 / 0.30 | 0.35 / 0.65 |
| counter chance | 0.85 | 0.20 | 0.90 | 0.15 | 0.40 | 0.30 |
| guard stance chance | 0.35 | 0 | 0.70 | 0.10 | 0.20 | 0.15 |
| retreat below hp | 0.25 | 0.10 | 0.30 | 0.30 | 0.40 | 0.60 (runs below 0.30) |
| plan taste | quick, long reach | lunge, armor, heavy ending | heavy first, guard break | projectile when far | quick, projectile | quickest, hit and run |
| special | reads dodges, punishes | hunts player on whole map (nav), 30 m target bonus for the player | leash = base radius + 9 m, never attacks outside it, calls troops | kites below 6 m (melee 2.5 s when cornered), musou from range | holds behind the nearest own soldier, engages only when target is busy / surrounded / weaker, calls troops, flank side with more allies | attacks only with advantage, calls help, comes back after healing |
Difficulty table (`DIFFS`): reaction easy 0.50 to 0.70, normal 0.32 to 0.48, hard 0.20 to 0.32, nightmare 0.12 to 0.20 s; mistake 0.38 / 0.22 / 0.10 / 0.03 (x personality weight);
attack gap 3.0-5.0 / 1.8-3.2 / 1.0-1.9 / 0.45-1.0 s; longest burst 2 / 2 / 3 / 3; musou weight 0.35 / 0.6 / 0.85 / 1.0; dodge and guard weights 0.35-0.45 / 0.55-0.65 / 0.8-0.85 / 1.0; punish 0.15 / 0.4 / 0.7 / 0.95; approach speed 0.82 / 0.92 / 1 / 1; break 0.8-1.0 / 0.6-0.9 / 0.5-0.8 / 0.4-0.6 s.

## 7. Fighter fields used (compare with the engine Fighter)
Read: `team, player, hp, hp_max, gauge, officer_id, data (stats.speed, moves, id), phase, move_id, move_t, guarding, tele_scale`; methods `pos2(), forward2(), vel2(), alive(), invulnerable(), recover_left(), strike_window()`.
Write: `hp` (healing at a base), `face_dir`; calls `command(Vector3, bool, bool)` and `press(String)`.
Not used: `can_act()` (true during an attack in the engine), `radius`, `yaw`, `move_dur`.
Battle: `player, fighters, sim, nav, director, difficulty`. Sim: `nearest_soldier, count_in_circle, notify, pos[], active[]`. Nav: `clamp_pos, dir_to`. Director: `bases[] {id, pos, radius, owner}`.

## 8. Integration notes for Battle
* `var ai := OfficerAI.new(); ai.setup(fighter, kind, self)` after the fighter has its position, team and difficulty is set (`kind` = `officers[].ai` of the campaign, unknown kinds fall back to duelist).
  `ai.think(dt)` once per frame before `fighter.tick(dt)` for every living or dead officer (a dead one only counts time). Do not call it for the player.
* Setup reads `f.tele_scale` once. A guardian anchors to the nearest owned base within 60 m of its spawn (leash = radius + 9 m) or to the nearest ally within 20 m, else to its spawn (14 m).
  Battle may bind it with `ai.hold_position(Vector2, leash)` or `ai.guard_ally(fighter, leash)` before the first frame.
* The AI never keeps a freed Fighter: references are checked with `is_instance_valid` each frame.
* Telemetry for debug HUD and tests: `mode`, `mode_time[]` (index = `OfficerAI.M_*`, names in `OfficerAI.MODE_NAMES`), `n_attacks, n_bursts, n_guards, n_dodges, n_retreats, n_musou, n_calls, n_punish, n_notice, n_retarget, max_consec`; `log_on = true` fills `notice_log`.

## 8b. Orders: `ai.order(kind, info)`
| kind | info | effect |
|---|---|---|
| `retreat` | `pos`, `radius` (default: nearest owned base), `time` | runs to the point, heals 2.5 percent of hp_max per second there until 85 percent, waits there until the order ends |
| `hold` | `pos` (default here), `radius` (7 m), `time` | leash circle for any personality: it fights only inside and returns when pushed out |
| `escort` | `target` (default the player), `radius` (8 m), `time` | the same leash, but the circle follows the target fighter |
| `attack` | `target` (Fighter) or `pos`, `time` | the named fighter is the target even when others are nearer; with `pos` it goes there and fights what is near |
| `none` | | clears the order |
`time` is in seconds (default 20, 0 = until replaced). One order at a time, a new one replaces the old one; the personality anchor of a guardian is restored afterwards.
Hurt officers still run to heal below their threshold during hold, escort and attack. `ai.ord` (O_NONE..O_ATTACK, names in `OfficerAI.ORDER_NAMES`) is public.

## 9. Proof (see the final report of the worker for the numbers)
`tools/check/tests/ai_officer.gd`: MockFighter (rules of fighter.gd, real MoveSet), scripted bot, 24 runs of 20 simulated minutes (six personalities x four difficulties), rotation scenario, stagger scenario, allied officer scenario.
Knobs at the top of the file: `MINUTES`, `DT`, `ONLY_KIND`, `ONLY_DIFF`. Everything the checks assert is listed in the output tables.
