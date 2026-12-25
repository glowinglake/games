# Effect catalog (owner: fx). Version 1, 2026-12-22

Hero authors: put effects in a move's `"fx"` list. Each entry is one JSON object. The engine calls `Fx.play(entry, fighter)` at time `t`.
```json
"fx": [ {"t": 0.12, "type": "trail_flame"},
        {"t": 0.30, "type": "crescent_flame", "reach": 6, "color": "fx", "color2": "#ffe08a"},
        {"t": 0.34, "type": "pillar_fire", "at": "target", "radius": 1.4, "time": 1.2} ]
```
A **type** is either a base type (like `crescent`) with parameters, or a **preset** (like `crescent_flame`), which is a base type with
parameters already filled in. Parameters in the entry override the preset. Unknown parameters are ignored. All numbers are metres, seconds, degrees.

## 1. Common parameters (every type)
| key | default | meaning |
|---|---|---|
| `type` | required | base type or preset name |
| `t` | 0 | start time inside the move (used by the engine, ignored by Fx) |
| `delay` | 0 | extra seconds before Fx starts the effect |
| `lock` | false | with `delay`: freeze the fighter's place, facing and anchor points at `play()` time; the delayed effect lands where the fighter stood then (a mark that detonates later) |
| `color` | `"fx"` | main color. A palette key (`fx fx2 main accent metal trim`), an element name (`fire ice lightning wind water poison light dark gold jade ink earth white red blue green purple pink none`), `"#rrggbb"`, or `[r,g,b]` (linear, can be above 1) |
| `color2` | `"fx2"` | second color (core, highlight) |
| `size` | 1 | overall scale of the effect (radius, width, height) |
| `time` | per type | life in seconds |
| `at` | per type | anchor: `root feet chest head hand_r hand_l tip base target` (`target` = 3 m ahead at chest height) |
| `offset` | [0,0,0] | metres from the anchor, in the fighter frame: x left, y up, z forward |
| `dir` | `"forward"` | `forward back left right up down`, `[x,y,z]` in the fighter frame, or a number = heading in degrees from the facing (0 forward, positive to the left, e.g. `45` for a flame line at 45 degrees) |
| `count` | per type | number of pieces (particles, bolts, weapons). Fx lowers it when the screen is busy |
| `intensity` | 1 | brightness multiplier |
| `seed` | random | integer, for a repeatable shape |
| `follow` | per type | true: the effect follows the anchor while it lives |
| `prio` | 1 | 0 background (dropped first), 1 normal, 2 important (finishers, drops last) |

Colors: `color` is the body, `color2` is the hot core or the highlight. The palette of the hero (`palette.fx`, `palette.fx2`) is the default,
so an entry without colors already matches the hero.

## 2. Types by family
Names in **bold** are presets. "(m)" = metres. Defaults in brackets.

### 2.1 Blade (FxBlade): trails, crescents, thrusts, slashes
- `trail`: the sword ribbon. **The engine handles `trail` entries itself** (INTERFACES section 3): `{"t":0.1,"type":"trail","dur":0.4,"style":"flame","color":"fx","color2":"fx2"}`. The body gives the whole entry to
  `SwordTrail.apply_entry(e, palette)`, which reads `style`, `color` (body), `color2` (core), `width` [1], `life` [1] (tail length), `glow` [1], then turns the ribbon on for `dur`.
  `style`: `blade heavy musou ink flame ice lightning petals water wind dragon dark poison light spirit`. `hand`: `r l both` [r].
  `Fx.play` also accepts `trail` and the presets **trail_blade trail_heavy trail_musou trail_ink trail_flame trail_ice trail_lightning
  trail_petals trail_water trail_wind trail_dragon trail_dark trail_poison trail_light trail_spirit** for fighters with `fx_trails()`; `time` is then the duration [0.8].
  SwordTrail API: `push(base, tip, dt, active, style)` (style is an int 0 blade, 1 heavy, 2 musou, up to 14, or a style name), `set_style(name: String, color: Color)`, `apply_entry(e: Dictionary, palette: Dictionary)`,
  `set_colors(core: Color, mid: Color, tail: Color)`, `clear_style()`. Added by the blade author: `hold(secs) -> int` (forces the ribbon on; the `trail` type uses it), `clear_style(gen)`, `style_name()`.
  For `trail` entries a missing `color` keeps the colors of the style (blade is blue-white, heavy is gold, flame is orange ...); it does not use `palette.fx`. Write `"color": "fx"` to take the hero color.
- `crescent`: a wave of energy that flies out. `mode`: `flat up diag_l diag_r x` [flat]. `style`: `energy flame ice lightning wind ink dark light petals` [energy].
  `reach` (m) [5], `time` [0.4], `size` [1] (width). Presets: **crescent_flat crescent_up crescent_diag crescent_x crescent_flame crescent_ice
  crescent_lightning crescent_wind crescent_ink crescent_dark crescent_light**.
- `thrust`: a spear or lance thrust: a long streak, speed lines, a ring at the tip. `reach` [5], `width` [0.5], `style`: `spear flame ice lightning light wind`,
  `count` [1] (barrage: that many quick thrusts over `time` [0.5]), `spread` deg [6]. Presets: **thrust_spear thrust_flame thrust_ice thrust_light thrust_wind thrust_barrage**.
- `slash`: `mode`: `arc` (a glowing arc around the fighter; `radius` [2.2], `arc` deg [160]), `cross` (an X at the target), `flurry` (many short cuts in a volume;
  `count` [10], `radius` [2]), `claw` (three scratches; with `angles` [degrees in the screen plane, 0 right, counter clockwise] or `dir` as a list of vectors it draws one claw for each angle, all starting at the same point, e.g. `"angles": [90, 210, 330]`), `ring` (flat 360 degree ring at waist height). `style` as for crescent. `arc` and `ring` also take `tilt` deg [18 for arc, 0 for ring]; `cross`, `claw` and `flurry` draw at `target`. Presets: **slash_arc slash_cross slash_flurry slash_claw slash_ring**.

### 2.2 Ground and sky (FxGround)
Default place: `shockwave quake crack_line spikes wave dust` start at `feet`; `pillar tornado wall strike patch` use `target` (3 m ahead, put on the ground). `dir` gives the direction of lines (`wall spikes wave quake crack_line tornado drift`).
**Colors:** for `pillar tornado wall spikes strike wave patch` an entry without `color` gets the natural colors of its element (fire is orange, ice is cyan). With `color` (body) and `color2` (core) the entry is recolored (`"color": "fx"` = the hero palette).
`shockwave quake crack_line dust` have no element: their colors default to the hero palette. Dust of ground effects is earth colored; `dust_color` changes it (the `dust` type takes `color`).
- `shockwave`: `mode`: `ring dome double dust pulse` [ring]; `radius` (m) [5]; `time` [0.5]. Presets: **shock_ring shock_dome shock_double shock_dust shock_pulse**.
- `quake`: cracks spread from the feet and rocks roll. `radius` [6], `reach` [8]. A line quake when `dir` is set or `mode` is `line` (`width` [1.6], `reach` runs along `dir`). `time` [4.5]. Presets: **quake quake_line**.
- `crack_line`: a glowing fissure that runs forward and branches. `reach` [9], `width` [0.7], `time` [3]. Preset: **crack_line**.
- `pillar`: a column that rises. `mode`: `fire light lightning water wind ice dark poison earth gold`; `radius` [1.2], `height` [9], `time` [1.4]; `follow`. Presets: **pillar_fire pillar_light
  pillar_lightning pillar_water pillar_wind pillar_ice pillar_dark pillar_poison pillar_earth pillar_gold**.
- `tornado`: `mode`: `wind fire water dark ice sand lightning`; `radius` [2.2], `height` [7], `time` [3], `drift` (m/s along `dir`) [0]; `follow` keeps it on the anchor. Presets: **tornado_wind tornado_fire tornado_water tornado_dark tornado_ice tornado_sand**.
- `wall`: a wall of effect along a line across `dir` (fire, light, wind, water: upright tongues that face the camera; ice, thorn: spikes). `mode`: `fire ice wind water light thorn`; `length` [9], `height` [2.4], `time` [4]. Presets: **wall_fire wall_ice wall_wind wall_water wall_light**.
- `spikes`: spikes burst out of the ground. `mode`: `ice earth crystal thorn lightning`; `pattern`: `line ring field cone` [line]; `reach` [8] (the length of line and cone, the radius of ring and field), `count` [16] (of the 30 spikes baked in a pattern; fewer = thinner), `height_scale` [1], `time` [2].
  Presets: **spikes_ice** (ice cone) **spikes_earth** (earth line) **spikes_crystal** (crystal field, reach 5.5) **spikes_ring** (thorn ring, reach 4.5) **spikes_line** (lightning line).
- `strike`: bolts or fire from the sky on random spots around the anchor. `mode`: `lightning fire light ice`; `count` [6] (at most 16), `radius` [6], `time` [1.0] (how long the marks stay, times 2.4), `spread_time` [0.6]. Presets: **strike_lightning strike_fire strike_light strike_ice**.
- `leap_shadow`: a soft dark blob on the ground under a jump. `radius` [2], `time` [0.5], `from` [1.25] and `to` [0.75] (the blob shrinks from radius*from to radius*to while it fades), `alpha` [0.55], `color` [`trim`, darkened], `follow` [false], `at` [`feet`]. Use it at take-off and at landing.
- `wave`: a crest of water, lava, sand or ice that rushes forward along `dir`. `mode`: `water lava sand ice`; `reach` [14], `height` [2.2], `width` [7], `time` [1.4]. Presets: **wave_water wave_lava wave_sand**.
- `patch`: a patch on the ground that stays. `mode`: `fire frost poison holy dark water`; `radius` [3], `time` [5]; `follow`. Presets: **patch_fire patch_frost patch_poison patch_holy patch_dark**.
- `dust`: `kind`: `plume wave burst`. `plume`: `height` [6]; `wave`: `radius` [5]; `burst`: `radius` [3]; `size` scales all. Presets: **dust_plume dust_wave**.
- Old calls as types: `hit` (`heavy`), `block`, `slam` (`radius`, `reach`), `launch`, `sweep` (`reach`), `land`, `dodge`, `step`, `hurt`, `ring` (`radius`), `musou_burst`.

### 2.3 Storms, symbols, sound (FxStorm)
- `storm`: a swirl of pieces around a point. `kind`: `petal feather leaf snow ember spark ash paper ink bubble` (and `rune`, glowing glyphs); `radius` [3], `height` [4], `time` [3, at most 5], `count` [60, at most 100], `swirl` (turns per second) [0.6]. `at` [feet]: the base of the column; rising kinds start at the ground, falling kinds (feather snow ash) start at `height`. `follow` [false]. Presets: **storm_petal storm_feather storm_leaf storm_snow storm_ember storm_spark storm_ash storm_paper storm_ink storm_bubble**. The presets set colors and kind numbers (for example snow: swirl 0.25, radius 3.5, height 5, count 80). Without `color` the base type uses the hero palette.
- `sound_wave`: rings that spread in the air. `style`: `drum` (thick golden rings on the ground, dust) `roar` (rings that fly forward from the head) `bell` (thin sparkling rings at the chest) `qi` (soft swirling rings that rise); `count` [3, at most 6], `radius` [8], `time` [0.9]. `at` [drum feet, roar head, others chest]. Presets: **sound_drum sound_roar sound_bell sound_qi**.
- `arrow_rain`: `count` [48, at most 96], `radius` [5], `height` [16], `time` [1.0, the volley lasts 0.8 of it], `style`: `arrow fire ice light`. `at` [`target`]; arrows fall from behind `dir` with a slight angle, stick in the ground for about a second, and raise dust. Presets: **arrow_rain arrow_rain_fire arrow_rain_ice arrow_rain_light**.
- `circle`: a circle or symbol on the ground. `mode`: `talisman bagua magic seal lotus sun moon star`; `radius` [3.2], `time` [2.5, at most 5], `spin` (rad/s) [0.5]. It is upright for a camera behind the fighter, rises 0.3 m while it lives, and sends a few accent pieces up (paper, runes, petals, embers, sparks). Presets: **circle_talisman circle_bagua circle_magic circle_seal circle_lotus circle_sun circle_moon circle_star**.
- `banner_aura`: war banner flames and a rising ring around the fighter: flames on the ground, rings of light that rise again and again, small banners and embers that circle up. `radius` [5], `time` [6, at most 8], `follow` [true]. Presets: **banner_aura banner_aura_gold**.
- `charge`: pieces fly in to a point, a ring shrinks to it, a flash at the end. `time` [0.8], `radius` [2.5], `count` [40, at most 90], `at` [chest], `follow` [true]. Presets: **charge charge_fire charge_light**.
- `power_up`: rings rise around the fighter, sparks climb. `time` [1.2]. Presets: **power_up power_up_gold**.
- `rune_burst`: glyphs fly out in a sphere. `count` [24, at most 60], `at` [chest]. Preset: **rune_burst**.

### 2.4 Phantoms and spirit beasts (FxSpirit)
- `phantom_weapons`: ghost weapons appear on a pattern, hover with a glow, pull back, then fly to the target and plant there with a trail and a flash. `kind`: `auto sword spear halberd arrow fan dagger` [auto = the weapon of the hero:
  `fighter.weapon["type"]`, else the hero `stance` (bow = arrow, fan = fan, fist = dagger), else sword]; `pattern`: `ring` (a halo behind the hero, turning slowly, weapons point outward) `arc` (an arch over the hero) `rain` (weapons fall on a field around the target)
  `fan` (a peacock fan in front, launched from the middle outward) [ring]; `count` [8, at most 16]; `radius` (m) [2.5] (the field radius for `rain`); `reach` (m) [8] (distance of the target ahead; the lock target of the fighter is used when it is ahead and near);
  `time` [1.4]; `size` [1] scales the weapons; `follow` [true, false for rain] (the formation follows the fighter until the first weapon launches). Presets: **phantom_swords phantom_spears phantom_halberds phantom_rain phantom_fan**.
- `afterimage`: ghosts of the fighter stay behind while it moves; each ghost is placed where the fighter is at that moment. `count` [5, at most 8], `gap` (s) [0.05], `time` [0.5] (life of each ghost), `style`: `ghost fire ice dark gold` [ghost]
  (`ghost` uses the hero palette `fx`/`fx2`; the others have their own colors unless `color` is given). Older ghosts start dimmer. The fighter body may give a better ghost with `func fx_ghost_mesh() -> Mesh`
  (a static mesh of the current pose in the fighter frame: feet at the origin, facing +Z, with normals). Presets: **afterimage afterimage_gold afterimage_dark afterimage_fire afterimage_ice**.
- `spirit`: a beast made of light. `beast`: `dragon tiger phoenix wolf crane serpent`; `pattern` (the first is the default): dragon `dive circle rise fly`, tiger `pounce`, phoenix `rise circle dive fly`, wolf `howl pounce`, crane `fly circle rise dive`, serpent `pounce`
  (an unknown pattern gives the default); `size` [1]; `time` [2, presets 2.0 to 2.6]; `reach` (m) [10]. At most 2 beasts live; a third one ends the oldest at once.
  The presets carry the colors of the beast (dragon gold, tiger orange, phoenix red-orange, wolf pale blue, crane white-blue, serpent green); give `"color": "fx"` and `"color2": "fx2"` to use the palette of the hero.
  Presets: **spirit_dragon spirit_tiger spirit_phoenix spirit_wolf spirit_crane spirit_serpent**.

### 2.5 State, warning, world (FxState)
- `status`: a state on a fighter (the effect follows it). `kind` (the engine ids): `burn freeze poison shock stun slow weak atk_up armor fear regen guard_break sleep` (`buff_atk` = `atk_up`, `buff_def` = `armor`); `time` [3]; 0 = until removed.
  At most 10 fighters carry states at the same time (more get none). The same state again only refreshes `time`. The effect fades in and out and goes away when the fighter is freed or dead.
  Presets: **status_burn status_freeze status_poison status_shock status_stun status_slow status_weak status_atk_up status_armor status_fear status_regen status_guard_break status_sleep**.
  Code: `Fx.status(f, kind, time)`, `Fx.status_off(f, kind)`, `Fx.status_clear(f)`. The effect scales with `data.height` of the fighter.
- `warn`: a short wind-up warning on a fighter (the engine `telegraph` event). `kind`: `light heavy unblockable musou`; `time` [0.4]. Presets: **warn_light warn_heavy warn_unblockable warn_musou**. Code: `Fx.warn(f, kind, time)`.
- `telegraph`: a warning on the ground for an enemy attack. `shape`: `circle arc line ring cone cross`; `radius` [3], `arc` deg [90] (full angle), `length` [6], `width` [1.5], `inner` [1.5], `time` [0.8] (fills over this time).
  `color` / `color2` (outline / fill, default red and orange), `follow` [false] (the warning follows the fighter). Origin = `at` [feet] plus `offset`, direction = `dir` [forward].
  Shapes: `circle` disc of `radius`; `arc` pie of `radius` and angle `arc`; `line` rectangle `length` x `width` forward from the origin; `ring` between `inner` and `radius`; `cone` trapezoid from `inner` to `radius` with the angle `arc`; `cross` two bars `length` x `width` centered on the origin. `size` scales all lengths.
  The code form returns an id. It fills by itself and ends 0.2 s after `time`. For a hand driven warning call `telegraph_set(id, pos, dir, fill)` each frame with fill 0..1 (fill < 0 only moves it and keeps the automatic fill); it ends with `telegraph_end(id)`, or 1.5 s after the last `telegraph_set`. Eight at once.
  Presets: **telegraph_circle telegraph_arc telegraph_line telegraph_ring telegraph_cone telegraph_cross** (arc: radius 3.5, arc 100; ring: radius 4, inner 1.8; cone: radius 6, inner 1.2, arc 50; cross: length 7). Code: `Fx.telegraph(e, f) -> id`, `Fx.telegraph_set(id, pos, dir, fill)`, `Fx.telegraph_end(id)`.
- `base_capture`: a flash when a base changes owner. `radius` [9], `team` 0 or 1. Presets: **base_captured base_lost**. Code for the persistent marker: `Fx.base_mark(id, pos, radius, team, progress)`, `Fx.base_clear(id)`.
  `team` 0 is blue, 1 is red, any other value is neutral. `progress` 0..1 is how far the other side has taken the base; the arc is drawn in the other side's color. Call it every frame or on change; the first call with a changed `team` plays the burst. Twelve markers.
- `weather`: `kind`: `rain snow ash leaves embers fog sand`; `intensity` [1] (up to 1.6). Code: `Fx.weather(kind, intensity)`; `"none"` or `"clear"` stops it. The weather fades in and out in 1.6 s and follows the active camera.
  Presets: **weather_rain weather_snow weather_ash weather_leaves weather_embers weather_fog weather_sand**.
- `screen`: a full screen effect. `mode`: `flash vignette tint speed_lines ink_border pulse`; `time` [0.4], `intensity` [1], `color` (default per mode). Up to three at once, one per mode. Code: `Fx.screen(mode, e)` with the same keys in `e`.
  Presets: **screen_flash screen_vignette screen_tint screen_speed_lines screen_ink_border screen_pulse**.

### 2.6 Projectiles and element hits (FxProj)
Used by the engine for the `projectiles` list of a move. The engine moves the projectile; Fx draws it.
`Fx.projectile(p, f) -> id`, `Fx.projectile_move(id, pos, dir)` every frame, `Fx.projectile_end(id, hit)`. `f` may be null (soldier arrows).
`p` keys: `kind` (`arrow wave fireball tornado bolt orb talisman blade ice water petals dart meteor spear boomerang`), `radius` (hit radius; the picture scales with it, see below),
`color` (empty string: the color of `element`, else the default color of the kind), `color2` (hot core; default a lighter `color`), `size` [1], `intensity` [1], `element`, `team`,
optional `pos` and `dir` (Vector3, to show the head at once; else it shows at the first `projectile_move`). `speed` and `life` are ignored (the engine moves it).
Default `radius` of a kind (the picture is made for it, and scales with `radius / default`, limited to 0.6 .. 3): arrow 0.25, wave 1.0, fireball 0.5, tornado 0.9, bolt 0.3, orb 0.5, talisman 0.35, blade 0.5,
ice 0.4, water 0.5, petals 0.5, dart 0.15, meteor 1.0, spear 0.3, boomerang 0.8. Default color: wave and bolt lightning, fireball and meteor fire, tornado wind, orb purple, talisman and boomerang gold,
ice, water, petals (pink), arrow, dart, spear and blade white.
Limits: 24 live projectiles. When all slots are busy the oldest dying slot goes first, then the oldest live slot of the lowest priority (soldier arrow, then a projectile without fighter, then a projectile of a fighter).
A new soldier arrow that only finds better ones is dropped (`projectile` returns -1; `move` and `end` ignore -1). More than 10 live arrows: no trail. Only projectiles of a fighter get a light (3 lights for all).
`Fx.projectile_end(id, true)` plays the impact of the kind (sparks, shards, splash, petals, flame burst, rings, light). `Fx.projectile_end(id, false)` fades the trail (0.26 s).
As an entry type: **proj_arrow proj_wave proj_fireball proj_tornado proj_bolt proj_orb proj_talisman proj_blade proj_ice proj_water proj_petals proj_dart proj_meteor proj_spear proj_boomerang**
(a self moving visual along `dir` for `time`, for effects that need no hit test). Keys: `speed` (m/s, per kind), `time` (s, per kind), `reach` (m; sets `speed = reach / time`),
`count` [1] (a fan of up to 7) with `spread` (deg between two) [9], `radius`, `size`, `color`, `color2`, `element`, `intensity`, `impact` [true] (false: the projectile fades at the end without a burst),
`at` [chest], `offset`, `dir`. Time and speed defaults: arrow 0.7 s 34, wave 0.5 s 22, fireball 0.7 s 20, tornado 1.6 s 9, bolt 0.4 s 40, orb 0.8 s 16, talisman 0.8 s 15, blade 0.8 s 18, ice 0.6 s 24,
water 0.7 s 17, petals 0.9 s 14, dart 0.5 s 44, meteor 0.9 s 24 (use a down slanted `dir`), spear 0.5 s 30, boomerang 1.0 s 14 (it flies straight; the engine bends the path of a real boomerang).
Element hits: small impact bursts on a struck target, in the color of the element. Types **hit_fire hit_ice hit_lightning hit_wind hit_water hit_poison hit_light hit_dark** (keys `pos` (Vector3), `dir` (Vector3 or text), `heavy`, `size`, `intensity`;
without `pos` the anchor `at` [target] is used). Fire: embers and flame licks. Ice: shards and a cold flash. Lightning: arcs, a blue flash and sparks. Wind: leaves and curved streaks. Water: drops and a splash ring.
Poison: green puff and bubbles. Light: a golden flare with rays and floating sparks. Dark: purple smoke and dark red sparks.
Code: `Fx.hit_fx(pos, dir, heavy, element, launch)` = `Fx.hit(...)` plus the element burst. Each is cheap (cost 3): at most 10 per frame, and from the 6th in a frame the second emit is dropped.

### 2.7 Finishers (FxFinish)
`finisher`: a big composite for the MF move. `style` below, `radius` [8], `time` [2.2], `prio` is 2. Presets: **finish_slam finish_nova finish_sky_beam finish_dragon_dive finish_storm_cut finish_meteor_fall
finish_thunder_god finish_ice_age finish_phoenix_rise finish_tiger_pounce finish_war_cry finish_blade_rain finish_lotus_bloom finish_moon_slash finish_whirlwind finish_judgment**.
Style names are the preset names without `finish_` (`{"type": "finisher", "style": "ice_age"}` = `finish_ice_age`). `color` is the body, `color2` the hot core: every style builds its own color roles from the two.
Extra key: `start` [0]: seconds of the 2.2 s timeline to skip, or `"strike"` to begin at the strike (the hero animation already shows the build up). Strike times: slam 0.85, nova 0.95, sky_beam 0.95, dragon_dive 1.0,
storm_cut 0.8, meteor_fall 1.3, thunder_god 0.9, ice_age 0.95, phoenix_rise 0.9, tiger_pounce 0.85, war_cry 1.45 (third beat), blade_rain 0.95, lotus_bloom 1.0, moon_slash 1.1, whirlwind 0.55, judgment 1.15.
`radius` scales all lengths (8 = as designed), `time` stretches the timeline, `size` scales both, `seed` fixes the random shapes. The timeline of every style is data (`TL` in `fx_finish.gd`); the second by second record is `docs/reports/fx_finish.md`.
Own pieces (types of FxFinish, usable alone; all take `color` `color2` `intensity` `at` `offset` `time` `size`):
- `fin_beam` column of light from the sky + ground disc: `radius` [1.6], `height` [24], `time` [1.3], `disc` [true]. `fin_disc` ground glow: `radius` [5], `time` [1.0].
- `fin_nova` expanding sphere shell: `radius` [6], `from`, `time` [0.8], `fill` [0..1], `light` [true]. `fin_orb` solid glow ball that grows or shrinks (charge): `from` [0.2], `to` [1.2] (m), `time` [0.8], `ease`, `follow` [true].
- `fin_ring` glow ring: `radius` [6], `from`, `time` [0.8], `thick` [0.07], `tilt` deg [0 flat, 90 standing], `turn` deg. `fin_rift` tear of light: `height` [6], `width` [1.4], `tilt` deg, `curve`, `jag`, `time` [0.9].
- `fin_moon` moon in the sky: `radius` [6.5], `reach` [24], `height` [15], `time` [2.0], `phase0` [0.12]. `fin_glyph` sigil that falls and stamps the ground: `radius` [8.5], `height` [8], `time` [0.95], `hold` [1.2].
- `fin_meteor` falling fireball with tail: `radius` [0.9], `height` [26], `time` [0.55], `lean` [x,0,z], `impact` [3], `power` [0|1]. `fin_arcs` ground lightning: `count` [8], `radius` [8], `time` [0.6].
- `fin_flash` star flash + light: `radius` [2.5], `time` [0.22]. `fin_sparks` colored spark burst: `count` [40], `radius` [2], `speed` [12], `cone` [1.2], `dir`, `time` [0.9].

## 3. What the fighter must give
Fx works without these (it guesses), but exact anchors make the effects land on the weapon.
```gdscript
func fx_anchor(name: String) -> Vector3     # world position of root feet chest head hand_r hand_l tip base target
func fx_trails() -> Array                   # SwordTrail nodes, [0] right hand weapon, [1] left hand weapon
var data: Dictionary                        # hero json: palette, height, element
var yaw: float
```

## 4. Cost and limits
Every handler calls `Fx.admit(cost, prio)`. When many effects run, `admit` returns less than 1 and the handler uses fewer particles; below 0.15 it skips (not for prio 2).
Pools are fixed. The design budget is 2.5 ms GPU at 1440p in the worst moment. Typical costs: trail 2, crescent 4, pillar 8, tornado 12, storm 8, spirit beast 14, finisher 30.

## 5. For implementers (module authors)
Hard rules: NEVER start Godot (not windowed, not `--headless`, not `--import`, not `--check-only`). No other tool may start it either. Edit only your files.
Code style: GDScript 4.8, static types, tabs, names that do not clash with Node or Object methods. Comments in short plain English.

Files: a module is `scripts/fx/fx_<family>.gd` (`class_name FxBlade|FxGround|FxStorm|FxSpirit|FxState|FxProj|FxFinish`, `extends FxModule`). Shaders are `shaders/fx_*.gdshader`.
The module is created and called by `Fx`. Methods:
```gdscript
func setup(fx_: Fx) -> void                     # call super: fx = fx_. Build ALL pools here (never later; there is no engine run to find a late build hitch).
func register(types: Dictionary, presets: Dictionary) -> void   # types["name"] = _handler ; presets["name"] = {"type": "base", ...params}
func tick(dt: float, real: float) -> void       # dt = game time (hit-stop slows it), real = frame time
func clear() -> void                            # stop and hide everything
func _handler(e: Dictionary, f: Node3D) -> void # f can be null: then use fx.origin and fx.origin_yaw (that is what the warm up does)
```
Helpers in `FxModule`: `col(e, "color", f, "fx")`, `pos(e, f, "target")`, `dir(e, f)`, `size(e)`, `dur(e, 1.0)`, `gain(e)`, `cnt(e, 40, q)`. In `Fx`: `anchor(f, name)`, `to_world(f, local)`, `fwd(f)`, `yaw_of(f)`,
`admit(cost, prio)`, `warm_ready()` (start warm up finished), `after(delay, callable)`, `play(entry, f)` (use it to build composites), `light(pos, color, energy, range, time, prio)` (4 real lights, chosen by priority), `emit(pool, pos, params)` and `pool_new(...)` for GPU particle bursts, `props`, `ribbons`, `quality`.

Ways to draw (use these, do not invent new node types per effect):
1. **GPU particle bursts**: `fx.pool_new("name", slots, amount, life, mesh, defaults, "fx_burst" or "fx_swirl")`, then `fx.emit("name", pos, {uniforms})`. The uniforms of `shaders/fx_burst.gdshader` are the parameters
   (`dir cone speed gravity drag life psize count seed stagger offset ring_r disc_r radial bounce tumble turb grow tint`). Draw shaders that exist: `fx_spark` (streak), `fx_flash` (star), `fx_smoke` (puff), `fx_chunk` (lit mesh pieces).
   New piece shapes (petal, feather, shard, glyph) get their own draw shader with the same conventions as `fx_spark.gdshader` (read `INSTANCE_CUSTOM`: x age, y life, z random, w size; `MODEL_MATRIX[3]` = position, `MODEL_MATRIX[1]` = velocity).
2. **Props** (`fx.props`, `scripts/fx/fx_props.gd`): timed meshes with a shader: rings, pillars, tornados, walls, spikes, ground symbols, telegraphs, ghosts. The shader gets `t` (0..1) and `age`.
3. **Ribbons** (`fx.ribbons`, `scripts/fx/fx_ribbons.gd`, shader `fx_ribbon`/`fx_ribbon_mix`, 11 modes): lightning, beams, dragon bodies, wind and water streams, ink strokes.
4. **SwordTrail** for sword ribbons.
Do not call `set_shader_parameter` on a shared material for effect-specific values; each pool slot has its own material.

Shaders: `shader_type spatial`, effects are `unshaded`, `depth_draw_never`, `cull_disabled`, `shadows_disabled`, `fog_disabled` (or `blend_add`). Colors as `uniform vec3 col : source_color`.
NOTE: `source_color` converts sRGB to linear in the engine, so a color above 1 gets much brighter. Pass HDR gain with a separate `intensity` uniform and give colors in 0..1.
Do not read the screen texture (`hint_screen_texture`) except where the catalog says refraction. One screen read costs a full screen copy per frame.
Ground effects stay at y = 0.03 and use a plane mesh. Camera facing quads must use the billboard code of `fx_spark.gdshader`.
Particle shaders (`shader_type particles`): `return` is not allowed in `start()` and `process()`. Use if/else.

Proof without the engine:
- Preview a shader: `python3 -I tools/fxpreview/fxprev.py spec.json` (see the top of that file). It converts the shader to GLSL, draws it in headless Chrome with WebGL, and writes a PNG. It also shows GLSL compile errors.
  Use `"shape": "quad"` for planes and billboards, `"tube"` for pillars and tornados, `"sphere"` for domes. Set `t`, `age`, `TIME` per frame. LOOK at the images and improve them.
- `python3 tools/check/gdcheck.py next/game` when the checker is ready.
- Never write "works" for something that was only read.
