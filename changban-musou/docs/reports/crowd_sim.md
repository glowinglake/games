# CrowdSim and NavMap: design notes (owner: ai). Files: scripts/battle/crowd_sim.gd (2.8k lines), nav_map.gd (770 lines)

## Data layout
Flat typed arrays per soldier (px pz vx vz y vy yaw hp state act timer dur sq tgt cool ring cdir commit slot_f ...). A slot has a fixed team, kind and look (group = team, look, kind; the view builds one set of MultiMeshes per group). Dead soldiers lie 3 s, then the slot returns to its group's free list; `spawn_wave` takes free slots (else the oldest corpse).
States: IDLE MOVE ENGAGE WINDUP STRIKE RECOVER BLOCK DRAW SHOOT HIT STAGGER AIR DOWN GETUP DEAD PANIC CHEER (see ai.md 7).

## Frame (step)
1. cache fighters (positions, velocity, team, phase); 2. `nav.pump(200)` (flow-field slices); 3. grids: 1 m separation grid every frame, 6 m per-team target grid every 4th frame; 4. count attack slots per fighter, per sector;
5. squads (rollover of centroid and counts from the last frame, think every 0.25 s); 6. soldiers: cheap pass for all (timer, flash, position += velocity x dt, squad sums), full update for the soldiers scheduled this frame
(distance class from the player: every frame under 40 m, every 3rd under 75 m, every 6th beyond), think (target, behaviour) 4 to 8 times a second per soldier; 7. arrows, volleys; 8. morale, heat, telemetry.

## Squads, orders, tactics
Orders: HOLD (garrison, leash, reacts to intruders within hold radius + 14 m + heat), PATROL, ADVANCE, HUNT (player first), BASE, FOLLOW (officer id or "player"), RETREAT (leave the map, soldiers despawn at the edge), REGROUP, CHEER. Mode now: HOLD MARCH ENGAGE RETREAT CHEER.
While engaged with a fighter the squad picks a tactic every 5 to 10 s: SURROUND (soldiers spread on a circle that turns slowly), LINE (a line across the approach, 2 to 3 s later everybody goes in; the sector cap is +1 for 3 s), FLANK (half of the squad goes round to the back, `warn` fires),
WALL (sword and shield: shields up, creep forward, heavy hit or musou breaks a shield, 1.1 s stagger), THRUST (2 or 3 spears strike on the same beat, wind-ups end together), VOLLEY (3 or more archers: ground circle for 1.25 to 1.6 s, then arrows land; the player must leave the circle).
Feints (a quick step in and back), blocks of swordsmen against a visible blow, captains that lead (a captain's wind-up makes its squad bold for 4 s), panic (musou in 20 m, an officer's defeat in 30 m, a captain's death, low individual courage), morale per team (rout below 0.25), heat (every KO near the player adds noise; holding squads within a larger radius join).
Marching squads keep a line or wedge formation; soldiers walk a flow field when a wall blocks the straight way (squad level) or when their own target is behind a wall (soldier level).

## Fairness rules (checked by tools/check/tests/ai_sim.gd)
Attack slots 3/6/9/12 by difficulty; wind-up >= 0.45 s always (measured minimum 0.55 s); attackers from at least 3 of 8 sectors; an attacker outside the camera view emits `warn` and winds up >= 0.7 s, at most 1/2/2/3 at once;
a minimum gap between attack starts on one fighter; nobody stays still near the player (shuffle step every 1.0 to 1.8 s in IDLE, ring soldiers circle at >= 0.55 m/s).

## Numbers (gdsim, python interpreter; the real Godot engine was not started by me)
See the final report of the ai lead and `tools/check/tests/ai_{sim,compare,battle}.gd`, `tools/check/tests/sim/ai_perf.py`.
