# guan_yu, phase A (moves, poses, effects, sounds), 2026-12-23
File: next/game/data/heroes/guan_yu.json. Sheets: /tmp/hero_guan_yu/sheets/ (quarter + front, every move, guard, idle, run).
Authoring tools (kept in /tmp/hero_guan_yu/gen/, lost on reboot, the json is the product): gen.py builds the json from chest-frame hand fits
(both hands within reach, shaft clear of torso and head, elbow turned so the blade edge leads), gy_an.py (tip speed, floor, body, leg, hand error),
chain.py (end of every move == start of the next), test_guan_yu.gd (gdsim).

## Moves (dur / cancel / hits / dmg), all numbers from the brief
L1 0.90/0.70/0.24/15 | L2 0.88/0.70/0.22/13 | L3 0.90/0.70/0.24/13 | L4 1.12/0.90/0.26+0.58/14+14 | L5 0.92/0.70/0.24/16 + wave 8
H1 1.10/0.84/0.44/34 | H2 0.92/0.66/0.30/20 launcher | H3 1.70/1.50/0.34,0.80,1.26/12,12,18 | H4 1.20/0.90/0.46/32 + wave 14 | H5 1.50/1.15/0.62,0.92/30+15
JL 0.54/0.48/0.18/14 | JH 1.15/0.92/0.52/36 (hang 0.30, dive 24) | DA 0.78/0.54/0.26/16 + wave 8 (lunge 8 m/s)
MU 4.10, loop [0.88, 2.68], hits every 0.30 s (accent ring at 1.18 and 2.08), spin 400 deg/s | MF 2.10/hits 0.70, 1.05, 1.40/22+22+36
Changes against the brief: H3 cancel 1.50 (was 1.40: the butt slam lands at 1.29), L-chain heavy moves end in the guard pose at `cancel`.

## Design
- Every light ends (at `cancel`) in a ready pose that is the first key of the next move (L1->L2->L3->L4->L5->L1, H2/H3/H4/H5 from the same states, DA -> L2/H2); heavies end in the guard pose at `cancel` (chain.py: 0.00 m difference everywhere).
- Gaps between hits: L1->L2 first hits 0.68 s apart when mashed (gdsim t_chain); H3 0.46 s; MF 0.35 s.
- Hips/chest twist, hands wide (reach 0.8-1.05 for long sweeps, 0.5-0.7 for overhead and slams), narrow pivot feet for spins (L4, H3 beat 3, MU), kneel for H5 and MF.
- Strike = one key segment with the hit at its middle (smoothstep: fastest tip at the hit). Tip speed at the hit: L 52-59 m/s, H1 42, H3 31-38, H4 20, spins 23.
- Effects: trail style water on every move, crescent / wave_water / shock_ring / pillar_water / storm_bubble droplets, tidal wave on the third and sixth light hit (L3, L5) and on H3 hit 3, ground waves H4, H5, MF, circle + mist in MU, MF = finisher nova + 3 rings 6/9/12 m + water pillar + waves.

## Checks
validate_data.py --hero guan_yu: 1 error (weapon file data/weapons/guan_yu.json: phase B), 2 warnings (no appearance, no mesh: phase B).
gdsim test_guan_yu.gd: 220 checks, 0 failed (data ranges, hit counts at 3 frame rates, chain, heavy mapping, MU loop seam, MF, PoseMath finite over all keys,
30000-frame battle with 120 soldiers: all 15 moves played, 227 KOs, no invalid numbers).

## Known weak points
- Blade edge: edge-lead (cos between blade +Y and cut direction at the hit) is >= 0.5 for L1-L4, H2, H3, H4, DA and MU except the 1.18 accent (-0.59); negative for L5 (-0.43), H1 (-0.70), H5 (-1.0), JL (-0.19), JH (-0.35), MF hit 1 (-0.6): overhead chops and slams cannot roll the blade (see requests.md, `roll`).
- Butt does not touch the ground in idle / H3 beat 3 (stand-in grip 0.55 m from the butt, see requests.md).
- Feet slide a little during the rear-foot steps of L1/L2 and during the root lunge (foot targets are in root space).
- H1 and L5 wind-ups both raise the blade overhead (H1 leans out to the right, L5 is vertical); H2 crouch is moderate (hip 0.50).
- 1.12 body is 8 percent taller than the stand-in: grips scale with body.scale, not rechecked with the real mesh (phase B).
