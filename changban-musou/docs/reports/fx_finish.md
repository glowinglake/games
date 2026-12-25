# FxFinish: finishers (fx team, 2026-12-22)

Files (all in `next/game/`):
- `scripts/fx/fx_finish.gd` (class `FxFinish`): the type `finisher`, 16 presets `finish_*`, 12 own pieces `fin_*`, and the timelines as data (`TL`).
- `shaders/fx_beam.gdshader` (sky column), `fx_beam_disc.gdshader` (ground impact disc), `fx_nova.gdshader` (sphere shell / glow ball), `fx_nova_ring.gdshader` (glow ring, flat or standing),
  `fx_rift.gdshader` (tear of light), `fx_finish_moon.gdshader` (moon), `fx_finish_glyph.gdshader` (judgment sigil).
- Catalog: section 2.7 of `docs/FX_CATALOG.md` (own pieces and the `start` key added).
- Previews: `docs/reports/fx_finish_previews/*.png` (copy of `/tmp/fx_prev/finish/`), made with `tools/fxpreview/fxprev.py` (`mk.py` there is the small helper that wrote the specs).

## How it works
`finisher` reads `style`, builds `color` / `color2` roles, and walks the table `TL[style]` = rows `[time, entry]` (times in the 2.2 s reference timeline).
Each row becomes one `Fx.play(entry, f)`: at once when its time is 0, else through `fx.after(time * time_scale, ...)`. So the timeline is data and the other families do the work.
- `radius` / 8 scales every length (radius, reach, height, length, width, size, from, to, offset x z), `time` / 2.2 scales every time and the `spin`/`swirl` rates, `size` multiplies both.
- Colors: `c` / `k` in a row choose the role of `color` / `color2` of the child: 0 body, 1 core, 2 mix, 3 body brightened, 4 body darkened, 5 white, 6 core whitened. The hero palette (`fx`, `fx2`) is the default; entry `color`/`color2` override.
- Every child gets `prio` 2 and the `count` is scaled with the quality of `admit(30, 2)` (never below 35 %). Rows marked `opt` (rings, second waves) are dropped when the quality is below 0.5.
- `{"ring": n, "ring_r": m, "ring_a0": deg, "ring_span": deg, "ring_dir": true, "ring_stag": s}` makes n copies around a circle (pillars, crack lines, crescents).
- `start: "strike"` (or seconds) skips the build up, when the hero animation already shows it. `f` may be null (world effect, warm up): everything uses `fx.origin`.
- Warm up (`warm: true`): all rows are played at once and each variant (`type/mode`) only once, with no budget cost, so each shader and pool is drawn once under the black fade.

## Own pieces (all registered, usable alone)
| type | what | shader |
|---|---|---|
| `fin_beam` | column of light from the sky: falls from the top in 0.1 s, holds, thins and fades; hot core, helix and streaks; + disc + light | fx_beam, fx_beam_disc |
| `fin_disc` | ground glow: hot core, bright front that runs out, streaks, fading pool | fx_beam_disc |
| `fin_nova` | expanding sphere shell: bright rim, plasma body, thins out (no screen read) | fx_nova |
| `fin_orb` | solid glow ball that grows or shrinks, follows the anchor (the charge) | fx_nova (fill 1) |
| `fin_ring` | glow ring, grows or collapses, flat or standing / tilted | fx_nova_ring |
| `fin_rift` | vertical tear: opens in 0.1 s, white-hot with jagged colored edges and light leaks, snaps shut; tilt makes claw marks | fx_rift |
| `fin_moon` | big moon in the sky, crescent grows to full, halo and rays | fx_finish_moon |
| `fin_glyph` | sigil (rings, rune band, star of eight, eye) that falls and stamps the ground, flash, ring, disc | fx_finish_glyph |
| `fin_meteor` | fireball + flame ribbon that falls on a spot and bursts (ring, flash, sparks, light; `power` 1 adds a `slam`) | fx_nova + fx_ribbon |
| `fin_arcs` | ground lightning that runs out from the center and flickers | fx_ribbon (mode 1) |
| `fin_flash`, `fin_sparks` | star flash and spark burst in the hero color (neutral white pieces, `tint` gives the color) | fx_flash, fx_spark |

## The 16 styles: signature and timeline
All times are seconds of the 2.2 s reference timeline (`time` stretches them). "S" = the strike. `(c3)` = color role. Offsets are in the fighter frame (forward z). Other-family types are the preset names of the catalog.
The "pause" before S is the moment with no new effect (the orb squeezed, the ring collapsed, or the silence between two beats).

### slam (Zhao Yun style, ground slam). S 0.85. Signature: radial: cracks, dust ring, rocks, earth.
- 0.00 `charge` into the right hand, `power_up` rings rise; 0.05 `fin_orb` grows on the weapon (c3, core white) to 0.9 m; 0.15 `screen_vignette`.
- 0.60 a ring collapses from 5.5 m to 0.8 m in 0.25 s (the pause), then nothing.
- 0.85 S: `fin_flash`, `screen_flash`, `slam` (old effect: crack, rocks, shock) r 8, `quake` r 8, `shock_double` r 8; 0.88 `fin_ring` r 8; 0.88 to 1.03 six `crack_line` (60 degrees apart, outward);
  0.90 `dust_wave` r 8; 0.92 `spikes` earth ring (14 rocks); 0.95 `fin_ring` r 11.5 (opt).
- 1.00 `fin_sparks` 60; 1.10 `dust_plume`; 1.30 `storm_ember` rising (1.4 s), `fin_disc` glow in the cracks (1.3 s).

### nova. S 0.95. Signature: sphere. A ball of light gathers, squeezes, then a shell blows out in all directions.
- 0.00 `fin_orb` grows from 0.25 to 1.7 m at the chest (ease in), `charge` pieces fly in; 0.10 `power_up`; 0.30 `screen_vignette`.
- 0.55 a ring collapses from 8 m (0.3 s); 0.80 the orb squeezes from 1.7 m to 0.3 m, white (the pause, 0.15 s).
- 0.95 S: `fin_flash` r 7, `screen_flash`, `fin_nova` r 8.5 (0.95 s) + inner shell r 5.5 (opt), `shock_dome` r 8.5; 0.97 `fin_ring` flat r 9.5; 1.00 standing ring r 7, `sound_qi`, `fin_sparks` 64 in all directions; 1.08 leaning ring (opt).
- 1.15 `storm_spark` (1.2 s); 1.30 `fin_disc` glow (1.0 s).

### sky_beam. S 0.95. Signature: one very tall column, 4.5 m ahead, with ground disc and light bolts around it.
- 0.00 `charge` to the hand, `circle_magic` r 3.6 under the hero; 0.10 `fin_orb` in the sky (9.5 m up, 4.5 m ahead) grows to 2.4 m; 0.45 `screen_vignette`.
- 0.80 the sky orb squeezes (0.15 s) and a thin tracer beam (r 0.3, 0.25 s) drops: the pause.
- 0.95 S: `fin_beam` r 2.4, 26 m high, 1.3 s (falls in 0.1 s) + disc r 8.2 + light, `fin_flash`, `screen_flash`; 0.97 `shock_dome` r 7; 1.00 `fin_ring` r 9; 1.05 `fin_sparks`; 1.10 `strike_light` x8 around; 1.12 `fin_ring` r 12 (opt).
- 1.40 `storm_spark` rising (1.4 s); 1.50 `patch_holy` r 4.5 stays 3 s. The beam thins and fades by 2.25.

### dragon_dive. S 1.0. Signature: a beast and wind: a ring in the sky, a dragon dives through it onto the spot 5 m ahead.
- 0.00 `charge`, small `tornado_wind` follows the hero; 0.10 `circle_bagua`; 0.15 `screen_speed_lines`; 0.25 a flat `fin_ring` in the sky (9 m up, 5 m ahead) grows from 2 to 5.5 m: the gate the dragon dives through (color role 2, mix).
- 0.30 `spirit` dragon, pattern dive, size 1.6, 1.4 s, ends at the spot; 0.70 `sound_roar`.
- 0.98 `screen_flash`; 1.00 S: `fin_nova` r 5.5, `shock_dome` r 9, `fin_ring` r 11, `quake`, `fin_sparks`; 1.05 `dust_wave`; 1.10 `pillar_wind` r 3, 10 m; 1.20 `tornado_wind` r 3.5 (opt); 1.50 `storm_leaf`.

### storm_cut. S 0.8. Signature: cuts in the air. Three rifts (one vertical, two slanted: an asterisk of tears) 3.5 m ahead, with wind blades.
- 0.00 `charge`, small `tornado_wind`; 0.20 `storm_leaf` swirl; 0.35 `screen_speed_lines`.
- 0.78 S: `fin_rift` 8 m tall vertical, 0.80 `fin_rift` tilt +52, 0.82 tilt -52 (1 s each), `fin_sparks` along the cut, `slash_flurry`; 0.82 three `crescent_wind` (reach 11) in a 60 degree fan; 0.85 two `tornado_wind` at the sides (+-3.4 m).
- 0.90 `screen_flash`; 0.95 `shock_pulse` r 9; 1.00 `wall_wind` 8 m; 1.40 `storm_leaf` falls.

### meteor_fall. S 1.3. Signature: fire from the sky. Six small meteors, then one big one; the sky orb and seal are the warning.
- 0.00 `circle_magic` r 7, `charge`; 0.10 `screen_tint`; 0.15 `fin_orb` in the sky (10 m up, 9 m ahead) grows to 3 m.
- 0.50 to 0.90 six `fin_meteor` (every 0.08 s, 0.5 s fall, each with a ring, flash, sparks, light); 0.76 the big meteor (head 2.2 m, 0.55 s fall) starts: it lands at 1.31.
- 1.31 S: `fin_flash`, `screen_flash`, `shock_dome` r 9, `quake`, `slam` (inside the meteor), `fin_ring` r 11 (1.33); 1.35 `dust_wave`, `patch_fire` r 4.5 (3.5 s); 1.40 `storm_ember` 90; 1.50 `strike_fire` x8 (aftershocks).

### thunder_god. S 0.9. Signature: strobe. Three white flashes of rising strength, bolts from the sky, lightning crawls on the ground.
- 0.00 `status_shock` on the hero, `charge`; 0.10 `storm_spark` swirls fast around the chest; flashes at 0.15 (0.5), 0.35 (0.6), 0.70 (0.7); 0.30 `fin_arcs` x4 small; 0.55 `strike_lightning` x5 close (warning).
- 0.85 `screen_flash` (1.0) (the pause is the dark between the flashes); 0.88 `pillar_lightning` r 1.5, 14 m.
- 0.90 S: `strike_lightning` x14 over r 8, `fin_arcs` x9 (r 8), white `fin_nova` r 4.5, `fin_flash`; 0.92 `shock_pulse`; 1.05 second volley x9 (opt); 1.10 `tornado` lightning r 2.4; 1.20 last flash; 1.30 `fin_arcs` (opt); 1.40 `storm_spark` 80.

### ice_age. S 0.95. Signature: spreading cold. Blue tint, snow, a frost patch that grows, three rings of ice that spring up one after the other.
- 0.00 `screen_tint` (cold), `storm_snow`, `charge`; 0.10 `circle_seal`; 0.30 small `patch_frost` r 2; 0.55 `fin_ring` r 3.5; 0.70 `screen_vignette`.
- 0.95 S: `fin_flash`, `screen_flash`, `fin_ring` r 9.5, `patch_frost` r 8.5 (5 s), `spikes` ice ring reach 3; 1.00 `shock_dust` (frost mist); 1.10 `spikes` crystal ring reach 6; 1.25 `spikes` ice ring reach 8.5 (opt).
- 1.20 four `pillar_ice` at the corners (r 5.5, one every 0.1 s); 1.20 `storm_snow` blizzard; 1.45 `fin_disc` frost glow.

### phoenix_rise. S 0.9. Signature: upward. Rings climb the body, a firebird rises on a pillar and a fire tornado, feathers and embers drift up.
- 0.00 `power_up`, `charge` from the ground, `circle_sun`; 0.20 thin `pillar_fire`; 0.30 `fin_orb` grows at the heart; rings at 0.55 (0.5 m), 0.70 (2.5 m), 0.85 (4.5 m) climb; 0.80 `screen_flash`.
- 0.90 S: `spirit` phoenix, pattern rise, size 1.8 (1.5 s), `pillar_fire` r 2.2 / 12 m, `tornado_fire` r 2.6, `fin_flash`, `shock_dome`; 0.95 `fin_ring` r 8; 1.00 `storm_feather`, `storm_ember` 100; 1.60 `fin_disc` glow.

### tiger_pounce. S 0.85. Signature: forward and low. Crouch, a tiger leaps 6.5 m, three claw tears of light and a claw mark.
- 0.00 `charge` from the ground, `screen_vignette`; 0.20 `storm_leaf` kicked up; 0.35 small `dust_plume`; 0.40 `spirit` tiger, pattern pounce (1.3 s).
- 0.85 S: `fin_flash`, `screen_flash`, `shock_dust`, `fin_rift` tilt 62 at x -1.8 (0.85), 0 (0.90), +1.8 (0.95): three slanted tears; 0.87 `crack_line` forward; 0.88 `slash_claw`; 0.90 `quake`, `sound_roar`; 0.95 `dust_plume`; 1.00 `fin_sparks`; 1.20 `storm_leaf`.

### war_cry. S 1.45 (third beat). Signature: rhythm. Three drum beats with rings 4.5, 7, 10 m, then a roar.
- 0.00 `banner_aura` (2.2 s), `power_up`, `screen_vignette`.
- Beat 1 at 0.45 and beat 2 at 0.95: `fin_ring` (r 4.5, 7), `sound_drum`, `screen_pulse`, `shock_pulse`. The 0.5 s of calm between the beats is the build up.
- Beat 3 and roar at 1.45: `fin_ring` r 10, `sound_roar` x4, `screen_flash`, `screen_speed_lines`, `shock_dome` r 10, `dust_wave`, standing `fin_ring` r 8 (opt), `fin_flash`; 1.55 `storm_spark`; 1.60 `fin_disc`.

### blade_rain. S 0.95. Signature: many ghost swords. Ten hover in a ring around the hero, then 32 and 24 fall from the sky.
- 0.00 `circle_magic`, `charge`; 0.10 `phantom_weapons` sword ring (10, r 3.2, 1.0 s); 0.55 `screen_vignette`.
- 0.95 S: `fin_flash`, `phantom_weapons` rain x32 over r 8; 1.05 `strike_light` x6; 1.10 rain x24 (opt); 1.15 `slash_flurry` at the chest, `screen_flash`; 1.25 `fin_ring` r 9, `shock_ring`.
- 1.60 `storm_spark`; 1.70 `fin_disc`.

### lotus_bloom. S 1.0. Signature: soft and round. A lotus seal r 8, petals, eight small pillars of light open around the hero one after another, then the petals burst.
- 0.00 `circle_lotus` r 8, `power_up`; 0.10 `storm_petal` swirl follows the hero; 0.30 `fin_orb` (heart light) grows to 1 m.
- 0.70 to 1.19 eight `pillar_light` on a circle of 5.2 m (one every 0.07 s); 0.75 `fin_ring` r 4.5.
- 1.00 S: `fin_flash`, soft `screen_flash`, `fin_disc` r 8 (1.6 s), 1.05 `storm_petal` 140 burst; 1.10 / 1.28 / 1.46 three slow rings r 5, 7, 9; 1.15 `shock_pulse`; 1.20 `patch_holy`; 1.50 `sound_bell`.

### moon_slash. S 1.1. Signature: night. The screen tints dark, a moon grows from a crescent to a full disc in the sky ahead, then an upright crescent of light flies out.
- 0.00 `screen_tint` (c4), `charge`; 0.10 `fin_moon` r 6.5 (24 m ahead, 15 m up, 2 s, phase 0.12 to 1); 0.25 `circle_moon`; 0.40 `storm_spark` motes.
- 1.10 S: `crescent_light` reach 16 size 2.8 (upright); 1.12 `fin_flash` on the moon; 1.15 `screen_flash`; 1.20 `slash_arc` 220 degrees; 1.25 `fin_ring` r 10; 1.30 `strike_light` x6 (moon beams); 1.50 `storm_feather`.

### whirlwind. S 0.55. Signature: orbit. Tornado around the hero that follows him, flat slash rings, four crescents that turn around, rings at 6, 8, 10 m.
- 0.00 `charge` from the ground; 0.20 `tornado_wind` r 3.2 (1.9 s, follows); 0.30 `storm_leaf` swirl (2 s); slash rings at 0.30 / 0.55 / 0.80 (r 3, 4.5, 6).
- 0.45, 0.70, 0.95, 1.20 four `crescent_wind` (forward, left, back, right: the spin); 0.55 `dust_wave`; rings 0.60 / 0.90 (opt) / 1.20 (opt).
- 1.40 big `tornado_wind` r 5 / 12 m; 1.45 `shock_pulse` r 9.5; 1.60 `storm_leaf` 90 outward.

### judgment. S 1.15. Signature: a huge sigil lowers from above and stamps the ground; heavy, slow, bells. Colors: body for the lines, core white for the stamp.
- 0.00 `screen_vignette` (2 s); `charge` at the head; 0.10 `circle_seal` r 3; 0.20 `fin_glyph` r 8.5 falls from 8 m (0.95 s, ease in, turns) + `sound_bell`.
- 1.15 S: the glyph lands (stamp: white flash that cools, `fin_disc`, `fin_ring` r 10, `fin_flash`, light), `screen_flash`, `strike_light` x10; 1.20 `pillar_light` r 1.6 / 14 m, `shock_pulse`.
- 1.30 to 1.55 six `pillar_light` on a circle of 6 m; 1.60 `sound_bell` x3; 1.70 `rune_burst` 28. The glyph stays 1.1 s after landing.

## Verified, only read, not verified
Verified by a tool:
- `python3 -I tools/check/shadercheck.py` (port of the Godot 4.8 shader compiler) on the 7 new shaders: 0 errors, 0 warnings. The whole project run shows 4 errors, none in my files.
- Every new shader rendered with `fxprev.py` in 5 to 6 time frames (tube for the beam, sphere for nova and orb, quads for the rest) and looked at; also the palettes of Shu (blue), Wei (purple), Wu (red) for glyph, nova, ring, beam.
  The preview runs `fragment()` but not the vertex shaping (beam width envelope, rift billboard and tilt, moon billboard), so those are read, not seen.
- `tlcheck.py`: all 16 timelines parse, every `type` is in the catalog or an own piece (0 unknown). `tlprint.py` expands the circle copies (angles checked by eye).
- I compared names and keys with the code that exists now: `fx_ground.gd` (pillar, tornado, strike, patch, spikes, quake, crack_line, dust, shockwave, wall: modes, presets, `color`/`color2` recolor, `pos(e, f, ...)`, `dir`) and `fx_blade.gd` (crescent presets and modes, slash modes).
Only read (no tool could run it): all GDScript (`gdcheck` and `gdsim` do not exist yet), the use of `FxProps` / `FxRibbons` keys, `PrimitiveMesh.custom_aabb`, lambdas in `fx.after` and ribbon `update`.
I read the file twice as a compiler (types of `:=`, argument counts, uniform names against the shaders, dictionary keys, pool names).
Not verified: anything in the engine (GPU cost, how the beam, nova and glyph look with the real camera and bloom, Metal compile); `fx_spirit.gd`, `fx_storm.gd`, `fx_state.gd` were still stubs when I wrote this, so the use of `spirit`, `storm_*`, `circle_*`, `charge`, `power_up`, `banner_aura`, `sound_*`, `phantom_weapons`, `screen_*`, `status_shock`, `rune_burst` follows the catalog only.

## Known problems and risks
- The big spheres (nova 8.5 m and its inner shell, meteor head) are the costly part: additive, both faces, up to a full screen layer for about 1 s. The inner shell is `opt`. If the frame time is too high, set `cull_back` in `fx_nova.gdshader` and accept that the nova disappears when the camera is inside it.
- `spirit` dragon dive: I assume the beast ends at `at + offset` (5 m ahead) and that `reach` is the length of its path. If FxSpirit places the impact elsewhere, move the impact rows of `dragon_dive` (1.00 to 1.20) or the `offset` of the spirit row. Same for the tiger (6.5 m) and phoenix.
- Many `screen_*` rows (vignette, tint, flash, pulse): if FxState has one screen layer, the later one wins; the flash rows are the important ones.
- The sky orb, ring and glyph are placed 8 to 10 m up so that a normal chase camera sees them. A camera that looks more down hides them (the beam and meteors still show).
- Costs: a finisher is 30 points plus its children (about 150 to 250 points in 2 s). The load decays with 0.7 s, so prio 2 children get a quality of 0.4 to 0.7 at the strike. Counts go down, nothing is dropped except `opt` rows.
- `fin_glyph` and `fin_meteor` use `fx.after` for the landing; `fx.stop_all()` (end of battle) clears the timers, so a landing may not happen, which is fine.

## Requests to the lead
1. Warm up: `Fx._warm_one` plays each type with prio 1, and `admit()` load adds up over the many calls, so later handlers return early when `q < 0.15` and their shaders are not compiled. Suggest `_load = 0.0` before each `_warm_one`, or make `admit` return 1 for `warm`. My own types ignore the budget in warm mode.
2. Engine: play `{"type": "finish_*", ...}` at the `t` of the start of MF; for a longer MF move use `time`, for an animation that shows its own build up use `start: "strike"` with the strike time of the style (list in the catalog).
3. Engine (optional): a short `slowmo` or hit-stop at the strike time makes the beat stronger; the strike times are in `FxFinish.STRIKE`.
4. If `PrimitiveMesh.custom_aabb` is not accepted by the real engine for `PlaneMesh` / `QuadMesh`, remove those 2 lines in `FxFinish.setup` (they only prevent culling of scaled billboards).
