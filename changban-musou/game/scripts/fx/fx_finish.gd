class_name FxFinish
extends FxModule
## Finishers: the big composite effect of the MF move (about 2 seconds): build up, strike, aftermath.
## A finisher is a timeline of data (TL below): rows of [time, entry]. Each entry is played with Fx.play(), so it can be
## a type of another family (pillar_*, charge, strike_*, spirit, screen_* ...) or one of the own pieces (fin_*).
## The own pieces use shaders fx_beam, fx_beam_disc, fx_nova, fx_nova_ring, fx_rift, fx_finish_moon, fx_finish_glyph.
## See docs/FX_CATALOG.md section 2.7 and docs/reports/fx_finish.md (what happens at which second).

## Scales the brightness of every piece of a finisher. Measured against the real tone mapper (AgX + glow): at 1.0 the white cores burn out.
const FIN_EXPOSURE := 0.7
const LEN := 2.2                  # reference length of every timeline (seconds)
const SCALE_KEYS := ["radius", "reach", "height", "length", "width", "size", "from", "to", "ring_r"]
const RATE_KEYS := ["spin", "swirl"]
const META_KEYS := ["c", "k", "i", "opt", "ring", "ring_r", "ring_a0", "ring_span", "ring_dir", "ring_stag"]

## Time of the strike in each style (seconds of the reference timeline). `start: "strike"` skips the build up.
const STRIKE := {
	"slam": 0.85, "nova": 0.95, "sky_beam": 0.95, "dragon_dive": 1.0, "storm_cut": 0.8, "meteor_fall": 1.3,
	"thunder_god": 0.9, "ice_age": 0.95, "phoenix_rise": 0.9, "tiger_pounce": 0.85, "war_cry": 1.45,
	"blade_rain": 0.95, "lotus_bloom": 1.0, "moon_slash": 1.1, "whirlwind": 0.55, "judgment": 1.15,
}

## Timelines. Row = [time, entry]. Colors: "c" = role of `color`, "k" = role of `color2`, "i" = intensity.
## Roles: 0 body (color), 1 core (color2), 2 mix, 3 body brightened, 4 body darkened, 5 white, 6 core whitened.
## Lengths (radius reach height length width size from to ring_r and offset/lean x z) are for radius 8 and scale with `radius`.
## Times in `time` are for the reference length and scale with `time`. "ring": n makes n copies around a circle
## (ring_r, ring_a0 deg, ring_span deg, ring_dir = `dir` points outward, ring_stag = delay between copies).
const TL := {
	"slam": [
		[0.00, {"type": "charge", "at": "hand_r", "radius": 3.2, "time": 0.8}],
		[0.00, {"type": "power_up", "time": 0.9}],
		[0.05, {"type": "fin_orb", "at": "hand_r", "from": 0.15, "to": 0.9, "time": 0.78, "c": 3, "k": 6}],
		[0.15, {"type": "screen_vignette", "time": 0.7, "i": 0.8}],
		[0.60, {"type": "fin_ring", "at": "feet", "from": 5.5, "radius": 0.8, "time": 0.25, "thick": 0.1, "c": 1, "k": 6}],
		[0.85, {"type": "fin_flash", "at": "feet", "offset": [0.0, 0.7, 1.6], "radius": 3.4, "time": 0.22, "c": 6}],
		[0.85, {"type": "screen_flash", "time": 0.25, "i": 0.8}],
		[0.85, {"type": "slam", "at": "feet", "radius": 8.0, "reach": 1.6}],
		[0.85, {"type": "quake", "at": "feet", "radius": 8.0, "reach": 8.0}],
		[0.85, {"type": "shock_double", "at": "feet", "radius": 8.0}],
		[0.88, {"type": "fin_ring", "at": "feet", "radius": 8.0, "time": 0.7, "c": 3, "k": 6}],
		[0.95, {"opt": true, "type": "fin_ring", "at": "feet", "radius": 11.5, "time": 0.95, "c": 0}],
		[0.88, {"type": "crack_line", "at": "feet", "ring": 6, "ring_dir": true, "ring_stag": 0.03, "reach": 10.0, "width": 0.8, "time": 2.2}],
		[0.90, {"type": "dust_wave", "at": "feet", "radius": 8.0}],
		[0.92, {"type": "spikes", "mode": "earth", "pattern": "ring", "at": "feet", "reach": 6.0, "count": 14, "time": 1.4}],
		[1.00, {"type": "fin_sparks", "at": "feet", "offset": [0.0, 0.3, 1.6], "count": 60, "radius": 5.0, "speed": 14.0, "time": 0.9}],
		[1.10, {"type": "dust_plume", "at": "feet", "offset": [0.0, 0.0, 1.6], "size": 1.3}],
		[1.30, {"type": "storm_ember", "at": "feet", "radius": 6.0, "height": 5.0, "count": 70, "time": 1.4, "swirl": 0.2}],
		[1.30, {"type": "fin_disc", "at": "feet", "radius": 5.0, "time": 1.3, "i": 0.6}],
	],
	"nova": [
		[0.00, {"type": "fin_orb", "at": "chest", "from": 0.25, "to": 1.7, "time": 0.82, "ease": "in", "c": 3, "k": 6, "i": 1.1}],
		[0.00, {"type": "charge", "at": "chest", "radius": 5.0, "time": 0.85}],
		[0.10, {"type": "power_up", "time": 0.8, "c": 3}],
		[0.30, {"type": "screen_vignette", "time": 0.7, "i": 0.9}],
		[0.55, {"type": "fin_ring", "at": "feet", "from": 8.0, "radius": 0.8, "time": 0.3, "thick": 0.09, "c": 1, "k": 6}],
		[0.80, {"type": "fin_orb", "at": "chest", "from": 1.7, "to": 0.3, "time": 0.15, "ease": "in", "c": 6, "k": 5, "i": 1.4}],
		[0.95, {"type": "fin_flash", "at": "chest", "radius": 7.0, "time": 0.3, "c": 6}],
		[0.95, {"type": "screen_flash", "time": 0.4, "i": 1.0}],
		[0.95, {"type": "fin_nova", "at": "chest", "from": 0.6, "radius": 8.5, "time": 0.95, "c": 0, "k": 6, "i": 1.1}],
		[0.97, {"opt": true, "type": "fin_nova", "at": "chest", "from": 0.4, "radius": 5.5, "time": 0.7, "fill": 0.6, "light": false, "c": 6, "k": 5, "i": 0.9}],
		[0.95, {"type": "shock_dome", "at": "feet", "radius": 8.5, "time": 0.7}],
		[0.97, {"type": "fin_ring", "at": "feet", "radius": 9.5, "time": 0.9, "c": 3, "k": 6}],
		[1.00, {"type": "fin_ring", "at": "chest", "tilt": 90.0, "radius": 7.0, "time": 0.8, "c": 6, "k": 5}],
		[1.08, {"opt": true, "type": "fin_ring", "at": "chest", "tilt": 55.0, "turn": 40.0, "radius": 8.0, "time": 0.9, "c": 0}],
		[1.00, {"type": "sound_qi", "at": "chest", "radius": 8.0, "count": 3, "time": 0.9}],
		[1.00, {"type": "fin_sparks", "at": "chest", "count": 64, "radius": 1.0, "speed": 16.0, "cone": 3.1, "time": 1.0}],
		[1.15, {"type": "storm_spark", "at": "feet", "radius": 8.0, "height": 5.0, "count": 80, "time": 1.2, "swirl": 0.3}],
		[1.30, {"type": "fin_disc", "at": "feet", "radius": 6.0, "time": 1.0, "i": 0.7}],
	],
	"sky_beam": [
		[0.00, {"type": "charge", "at": "hand_r", "radius": 3.0, "time": 0.8, "c": 3}],
		[0.00, {"type": "circle_magic", "at": "feet", "radius": 3.6, "time": 1.9, "spin": 0.6}],
		[0.10, {"type": "fin_orb", "at": "feet", "offset": [0.0, 9.5, 4.5], "from": 0.3, "to": 2.4, "time": 0.7, "follow": false, "ease": "in", "c": 3, "k": 6, "i": 1.1}],
		[0.45, {"type": "screen_vignette", "time": 0.7, "i": 1.0}],
		[0.80, {"type": "fin_orb", "at": "feet", "offset": [0.0, 9.5, 4.5], "from": 2.4, "to": 0.5, "time": 0.15, "follow": false, "ease": "in", "c": 6, "k": 5, "i": 1.5}],
		[0.80, {"type": "fin_beam", "at": "feet", "offset": [0.0, 0.0, 4.5], "radius": 0.3, "height": 26.0, "time": 0.25, "disc": false, "c": 6, "k": 5, "i": 0.8}],
		[0.95, {"type": "fin_beam", "at": "feet", "offset": [0.0, 0.0, 4.5], "radius": 2.4, "height": 26.0, "time": 1.3, "c": 3, "k": 6, "i": 1.2}],
		[0.95, {"type": "fin_flash", "at": "feet", "offset": [0.0, 1.0, 4.5], "radius": 5.0, "time": 0.3, "c": 6}],
		[0.95, {"type": "screen_flash", "time": 0.4, "i": 0.9}],
		[0.97, {"type": "shock_dome", "at": "feet", "offset": [0.0, 0.0, 4.5], "radius": 7.0, "time": 0.6}],
		[1.00, {"type": "fin_ring", "at": "feet", "offset": [0.0, 0.0, 4.5], "radius": 9.0, "time": 0.9, "c": 3, "k": 6}],
		[1.12, {"opt": true, "type": "fin_ring", "at": "feet", "offset": [0.0, 0.0, 4.5], "radius": 12.0, "time": 1.0, "c": 0}],
		[1.05, {"type": "fin_sparks", "at": "feet", "offset": [0.0, 0.5, 4.5], "count": 56, "radius": 2.0, "speed": 15.0, "cone": 0.9, "time": 0.9}],
		[1.10, {"type": "strike_light", "at": "feet", "offset": [0.0, 0.0, 4.5], "count": 8, "radius": 8.0, "time": 0.8, "spread_time": 0.5}],
		[1.40, {"type": "storm_spark", "at": "feet", "offset": [0.0, 0.0, 4.5], "radius": 4.5, "height": 8.0, "count": 60, "time": 1.4, "swirl": 0.3}],
		[1.50, {"type": "patch_holy", "at": "feet", "offset": [0.0, 0.0, 4.5], "radius": 4.5, "time": 3.0}],
	],
	"dragon_dive": [
		[0.00, {"type": "charge", "at": "chest", "radius": 4.0, "time": 0.9}],
		[0.00, {"type": "tornado_wind", "at": "feet", "radius": 1.6, "height": 7.0, "time": 1.2, "follow": true}],
		[0.10, {"type": "circle_bagua", "at": "feet", "radius": 4.0, "time": 1.8, "spin": 0.5}],
		[0.15, {"type": "screen_speed_lines", "time": 0.8, "i": 0.8}],
		[0.25, {"type": "fin_ring", "at": "feet", "offset": [0.0, 9.0, 5.0], "from": 2.0, "radius": 5.5, "time": 0.7, "thick": 0.08, "c": 2, "k": 6}],
		[0.30, {"type": "spirit", "beast": "dragon", "pattern": "dive", "at": "feet", "offset": [0.0, 0.0, 5.0], "size": 1.6, "reach": 12.0, "time": 1.4}],
		[0.70, {"type": "sound_roar", "at": "chest", "radius": 6.0, "count": 2, "time": 0.8}],
		[0.98, {"type": "screen_flash", "time": 0.25, "i": 0.9}],
		[1.00, {"type": "fin_nova", "at": "feet", "offset": [0.0, 0.8, 5.0], "from": 0.5, "radius": 5.5, "time": 0.7, "c": 0, "k": 6}],
		[1.00, {"type": "shock_dome", "at": "feet", "offset": [0.0, 0.0, 5.0], "radius": 9.0, "time": 0.6}],
		[1.00, {"type": "fin_ring", "at": "feet", "offset": [0.0, 0.0, 5.0], "radius": 11.0, "time": 0.9, "c": 3, "k": 6}],
		[1.00, {"type": "quake", "at": "feet", "offset": [0.0, 0.0, 5.0], "radius": 6.0, "reach": 8.0}],
		[1.00, {"type": "fin_sparks", "at": "feet", "offset": [0.0, 0.5, 5.0], "count": 50, "radius": 2.0, "speed": 13.0, "cone": 1.2, "time": 0.9}],
		[1.05, {"type": "dust_wave", "at": "feet", "offset": [0.0, 0.0, 5.0], "radius": 7.0}],
		[1.10, {"type": "pillar_wind", "at": "feet", "offset": [0.0, 0.0, 5.0], "radius": 3.0, "height": 10.0, "time": 1.2}],
		[1.20, {"opt": true, "type": "tornado_wind", "at": "feet", "offset": [0.0, 0.0, 5.0], "radius": 3.5, "height": 9.0, "time": 1.2}],
		[1.50, {"type": "storm_leaf", "at": "feet", "offset": [0.0, 0.0, 5.0], "radius": 7.0, "height": 6.0, "count": 60, "time": 1.3, "swirl": 0.6}],
	],
	"storm_cut": [
		[0.00, {"type": "charge", "at": "hand_r", "radius": 3.0, "time": 0.7, "c": 3}],
		[0.00, {"type": "tornado_wind", "at": "feet", "radius": 1.4, "height": 6.0, "time": 0.9, "follow": true}],
		[0.20, {"type": "storm_leaf", "at": "feet", "radius": 5.0, "height": 3.0, "count": 40, "time": 1.3, "swirl": 1.0}],
		[0.35, {"type": "screen_speed_lines", "time": 0.6, "i": 0.7}],
		[0.78, {"type": "fin_rift", "at": "chest", "offset": [0.0, 1.0, 3.5], "height": 8.0, "width": 1.8, "time": 1.0, "c": 3, "k": 6}],
		[0.80, {"type": "fin_rift", "at": "chest", "offset": [0.0, 1.0, 3.5], "height": 7.0, "width": 1.3, "tilt": 52.0, "time": 0.95, "c": 3, "k": 6}],
		[0.82, {"type": "fin_rift", "at": "chest", "offset": [0.0, 1.0, 3.5], "height": 7.0, "width": 1.3, "tilt": -52.0, "time": 0.9, "c": 3, "k": 6}],
		[0.80, {"type": "slash_flurry", "at": "chest", "offset": [0.0, 0.5, 3.5], "count": 12, "radius": 2.6}],
		[0.82, {"type": "crescent_wind", "at": "chest", "reach": 11.0, "size": 2.2, "ring": 3, "ring_a0": -30.0, "ring_span": 60.0, "ring_dir": true}],
		[0.85, {"type": "tornado_wind", "at": "feet", "offset": [3.4, 0.0, 3.5], "radius": 1.6, "height": 7.0, "time": 1.2}],
		[0.85, {"type": "tornado_wind", "at": "feet", "offset": [-3.4, 0.0, 3.5], "radius": 1.6, "height": 7.0, "time": 1.2}],
		[0.78, {"type": "fin_sparks", "at": "chest", "offset": [0.0, 1.0, 3.5], "count": 40, "radius": 0.5, "speed": 14.0, "cone": 1.6, "time": 0.8}],
		[0.90, {"type": "screen_flash", "time": 0.2, "i": 0.7}],
		[0.95, {"type": "shock_pulse", "at": "feet", "offset": [0.0, 0.0, 3.5], "radius": 9.0, "time": 0.6}],
		[1.00, {"type": "wall_wind", "at": "feet", "offset": [0.0, 0.0, 3.5], "length": 8.0, "height": 3.2, "time": 1.1}],
		[1.40, {"type": "storm_leaf", "at": "feet", "offset": [0.0, 0.0, 3.5], "radius": 6.0, "height": 6.0, "count": 60, "time": 1.2, "swirl": 0.8}],
	],
	"meteor_fall": [
		[0.00, {"type": "circle_magic", "at": "feet", "radius": 7.0, "time": 2.0, "spin": 0.8}],
		[0.00, {"type": "charge", "at": "hand_r", "radius": 4.0, "time": 0.9}],
		[0.10, {"type": "screen_tint", "time": 1.3, "i": 0.7}],
		[0.15, {"type": "fin_orb", "at": "feet", "offset": [0.0, 10.0, 9.0], "from": 0.4, "to": 3.0, "time": 0.6, "follow": false, "ease": "in", "c": 0, "k": 6}],
		[0.50, {"type": "fin_meteor", "at": "feet", "offset": [-4.0, 0.0, 3.5], "lean": [-9.0, 0.0, -7.0], "radius": 0.7, "time": 0.5, "impact": 2.5, "c": 0, "k": 6}],
		[0.58, {"type": "fin_meteor", "at": "feet", "offset": [4.0, 0.0, 2.0], "lean": [8.0, 0.0, -6.0], "radius": 0.7, "time": 0.5, "impact": 2.5, "c": 0, "k": 6}],
		[0.66, {"type": "fin_meteor", "at": "feet", "offset": [-2.5, 0.0, 6.5], "lean": [-8.0, 0.0, -6.0], "radius": 0.7, "time": 0.5, "impact": 2.5, "c": 0, "k": 6}],
		[0.74, {"type": "fin_meteor", "at": "feet", "offset": [5.5, 0.0, 5.5], "lean": [9.0, 0.0, -8.0], "radius": 0.7, "time": 0.5, "impact": 2.5, "c": 0, "k": 6}],
		[0.82, {"type": "fin_meteor", "at": "feet", "offset": [-6.0, 0.0, 1.0], "lean": [-9.0, 0.0, -5.0], "radius": 0.7, "time": 0.5, "impact": 2.5, "c": 0, "k": 6}],
		[0.90, {"type": "fin_meteor", "at": "feet", "offset": [2.0, 0.0, 7.5], "lean": [6.0, 0.0, -9.0], "radius": 0.7, "time": 0.5, "impact": 2.5, "c": 0, "k": 6}],
		[0.76, {"type": "fin_meteor", "at": "feet", "offset": [0.0, 0.0, 4.5], "lean": [-4.0, 0.0, -12.0], "radius": 2.2, "time": 0.55, "power": 1.0, "impact": 6.0, "c": 0, "k": 6, "i": 1.3}],
		[1.31, {"type": "fin_flash", "at": "feet", "offset": [0.0, 1.0, 4.5], "radius": 6.0, "time": 0.3, "c": 6}],
		[1.31, {"type": "screen_flash", "time": 0.3, "i": 0.9}],
		[1.31, {"type": "shock_dome", "at": "feet", "offset": [0.0, 0.0, 4.5], "radius": 9.0, "time": 0.7}],
		[1.31, {"type": "quake", "at": "feet", "offset": [0.0, 0.0, 4.5], "radius": 7.0, "reach": 8.0}],
		[1.33, {"type": "fin_ring", "at": "feet", "offset": [0.0, 0.0, 4.5], "radius": 11.0, "time": 0.9, "c": 3, "k": 6}],
		[1.35, {"type": "dust_wave", "at": "feet", "offset": [0.0, 0.0, 4.5], "radius": 8.0}],
		[1.35, {"type": "patch_fire", "at": "feet", "offset": [0.0, 0.0, 4.5], "radius": 4.5, "time": 3.5}],
		[1.40, {"type": "storm_ember", "at": "feet", "offset": [0.0, 0.0, 4.5], "radius": 7.0, "height": 7.0, "count": 90, "time": 1.5, "swirl": 0.2}],
		[1.50, {"type": "strike_fire", "at": "feet", "offset": [0.0, 0.0, 3.0], "count": 8, "radius": 8.0, "time": 0.6, "spread_time": 0.5}],
	],
	"thunder_god": [
		[0.00, {"type": "status_shock", "time": 1.5}],
		[0.00, {"type": "charge", "at": "chest", "radius": 3.5, "time": 0.8, "c": 3}],
		[0.10, {"type": "storm_spark", "at": "chest", "radius": 2.2, "height": 3.0, "count": 40, "time": 0.9, "swirl": 2.0, "follow": true, "c": 3, "k": 6}],
		[0.15, {"type": "screen_flash", "time": 0.12, "i": 0.5, "c": 6}],
		[0.30, {"type": "fin_arcs", "at": "feet", "count": 4, "radius": 3.5, "time": 0.4, "c": 3, "k": 6}],
		[0.35, {"type": "screen_flash", "time": 0.12, "i": 0.6, "c": 6}],
		[0.55, {"type": "strike_lightning", "at": "feet", "radius": 4.0, "count": 5, "time": 0.5, "spread_time": 0.3}],
		[0.70, {"type": "screen_flash", "time": 0.12, "i": 0.7, "c": 6}],
		[0.85, {"type": "screen_flash", "time": 0.3, "i": 1.0, "c": 6}],
		[0.88, {"type": "pillar_lightning", "at": "feet", "radius": 1.5, "height": 14.0, "time": 1.0}],
		[0.90, {"type": "strike_lightning", "at": "feet", "count": 14, "radius": 8.0, "time": 1.0, "spread_time": 0.7}],
		[0.90, {"type": "fin_arcs", "at": "feet", "count": 9, "radius": 8.0, "time": 0.7, "c": 3, "k": 6}],
		[0.90, {"type": "fin_nova", "at": "chest", "from": 0.5, "radius": 4.5, "time": 0.45, "fill": 0.4, "c": 6, "k": 5, "i": 1.3}],
		[0.90, {"type": "fin_flash", "at": "chest", "radius": 6.0, "time": 0.25, "c": 6}],
		[0.92, {"type": "shock_pulse", "at": "feet", "radius": 9.0, "time": 0.6}],
		[1.05, {"opt": true, "type": "strike_lightning", "at": "feet", "count": 9, "radius": 7.0, "time": 0.7, "spread_time": 0.5}],
		[1.10, {"type": "tornado", "mode": "lightning", "at": "feet", "radius": 2.4, "height": 8.0, "time": 1.1}],
		[1.20, {"type": "screen_flash", "time": 0.15, "i": 0.5, "c": 6}],
		[1.30, {"opt": true, "type": "fin_arcs", "at": "feet", "count": 6, "radius": 7.0, "time": 0.5, "c": 3, "k": 6}],
		[1.40, {"type": "storm_spark", "at": "feet", "radius": 7.0, "height": 4.0, "count": 80, "time": 1.4, "swirl": 0.4}],
	],
	"ice_age": [
		[0.00, {"type": "screen_tint", "time": 1.8, "i": 0.8, "c": 3}],
		[0.00, {"type": "storm_snow", "at": "feet", "radius": 6.0, "height": 6.0, "count": 60, "time": 2.2, "swirl": 0.3}],
		[0.00, {"type": "charge", "at": "chest", "radius": 4.0, "time": 0.9, "c": 3}],
		[0.10, {"type": "circle_seal", "at": "feet", "radius": 4.0, "time": 1.6, "spin": 0.5}],
		[0.30, {"type": "patch_frost", "at": "feet", "radius": 2.0, "time": 5.0}],
		[0.55, {"type": "fin_ring", "at": "feet", "from": 0.5, "radius": 3.5, "time": 0.5, "c": 3, "k": 6}],
		[0.70, {"type": "screen_vignette", "time": 0.5, "i": 0.9}],
		[0.95, {"type": "fin_flash", "at": "chest", "radius": 5.0, "time": 0.3, "c": 6}],
		[0.95, {"type": "screen_flash", "time": 0.3, "i": 0.8}],
		[0.95, {"type": "fin_ring", "at": "feet", "radius": 9.5, "time": 1.0, "c": 3, "k": 6, "i": 1.2}],
		[0.95, {"type": "patch_frost", "at": "feet", "radius": 8.5, "time": 5.0}],
		[0.95, {"type": "spikes", "mode": "ice", "pattern": "ring", "at": "feet", "reach": 3.0, "count": 10, "time": 1.5}],
		[1.10, {"type": "spikes", "mode": "crystal", "pattern": "ring", "at": "feet", "reach": 6.0, "count": 16, "time": 1.4}],
		[1.25, {"opt": true, "type": "spikes", "mode": "ice", "pattern": "ring", "at": "feet", "reach": 8.5, "count": 22, "time": 1.3}],
		[1.20, {"type": "pillar_ice", "at": "feet", "ring": 4, "ring_r": 5.5, "ring_a0": 45.0, "ring_stag": 0.1, "radius": 1.2, "height": 7.0, "time": 1.2}],
		[1.00, {"type": "shock_dust", "at": "feet", "radius": 9.0, "time": 0.7}],
		[1.20, {"type": "storm_snow", "at": "feet", "radius": 8.0, "height": 8.0, "count": 100, "time": 1.6, "swirl": 0.8}],
		[1.45, {"type": "fin_disc", "at": "feet", "radius": 7.0, "time": 1.2, "c": 3, "i": 0.6}],
	],
	"phoenix_rise": [
		[0.00, {"type": "power_up", "time": 1.0}],
		[0.00, {"type": "charge", "at": "feet", "radius": 3.5, "time": 0.8}],
		[0.00, {"type": "circle_sun", "at": "feet", "radius": 4.5, "time": 2.0, "spin": 0.4}],
		[0.20, {"type": "pillar_fire", "at": "feet", "radius": 0.8, "height": 5.0, "time": 1.0}],
		[0.30, {"type": "fin_orb", "at": "chest", "from": 0.2, "to": 1.3, "time": 0.6, "c": 0, "k": 6, "i": 1.1}],
		[0.55, {"type": "fin_ring", "at": "feet", "offset": [0.0, 0.5, 0.0], "from": 1.0, "radius": 2.8, "time": 0.55, "c": 3, "k": 6}],
		[0.70, {"type": "fin_ring", "at": "feet", "offset": [0.0, 2.5, 0.0], "from": 1.0, "radius": 2.8, "time": 0.55, "c": 3, "k": 6}],
		[0.85, {"type": "fin_ring", "at": "feet", "offset": [0.0, 4.5, 0.0], "from": 1.0, "radius": 2.8, "time": 0.55, "c": 3, "k": 6}],
		[0.80, {"type": "screen_flash", "time": 0.25, "i": 0.6}],
		[0.90, {"type": "spirit", "beast": "phoenix", "pattern": "rise", "at": "feet", "size": 1.8, "reach": 12.0, "time": 1.5}],
		[0.90, {"type": "pillar_fire", "at": "feet", "radius": 2.2, "height": 12.0, "time": 1.4}],
		[0.90, {"type": "tornado_fire", "at": "feet", "radius": 2.6, "height": 10.0, "time": 1.4}],
		[0.90, {"type": "fin_flash", "at": "chest", "radius": 6.0, "time": 0.3, "c": 6}],
		[0.90, {"type": "shock_dome", "at": "feet", "radius": 7.0, "time": 0.6}],
		[0.95, {"type": "fin_ring", "at": "feet", "radius": 8.0, "time": 0.9, "c": 0}],
		[1.00, {"type": "storm_feather", "at": "feet", "radius": 5.0, "height": 9.0, "count": 70, "time": 1.6, "swirl": 0.4}],
		[1.00, {"type": "storm_ember", "at": "feet", "radius": 4.0, "height": 10.0, "count": 100, "time": 1.8, "swirl": 0.5}],
		[1.60, {"type": "fin_disc", "at": "feet", "radius": 6.0, "time": 1.3, "i": 0.7}],
	],
	"tiger_pounce": [
		[0.00, {"type": "charge", "at": "feet", "radius": 3.0, "time": 0.7}],
		[0.05, {"type": "screen_vignette", "time": 0.8, "i": 0.8}],
		[0.20, {"type": "storm_leaf", "at": "feet", "radius": 2.5, "height": 2.5, "count": 30, "time": 0.9, "swirl": 1.2, "follow": true}],
		[0.35, {"type": "dust_plume", "at": "feet", "size": 0.8}],
		[0.40, {"type": "spirit", "beast": "tiger", "pattern": "pounce", "at": "feet", "size": 1.6, "reach": 12.0, "time": 1.3}],
		[0.85, {"type": "fin_flash", "at": "feet", "offset": [0.0, 1.2, 6.5], "radius": 4.5, "time": 0.25, "c": 6}],
		[0.85, {"type": "screen_flash", "time": 0.22, "i": 0.8}],
		[0.85, {"type": "fin_rift", "at": "chest", "offset": [-1.8, 1.0, 6.5], "height": 6.5, "width": 0.8, "tilt": 62.0, "time": 0.75, "c": 3, "k": 6}],
		[0.90, {"type": "fin_rift", "at": "chest", "offset": [0.0, 1.0, 6.5], "height": 6.5, "width": 0.8, "tilt": 62.0, "time": 0.75, "c": 3, "k": 6}],
		[0.95, {"type": "fin_rift", "at": "chest", "offset": [1.8, 1.0, 6.5], "height": 6.5, "width": 0.8, "tilt": 62.0, "time": 0.75, "c": 3, "k": 6}],
		[0.88, {"type": "slash_claw", "at": "chest", "offset": [0.0, 0.2, 6.5], "size": 2.2}],
		[0.85, {"type": "shock_dust", "at": "feet", "offset": [0.0, 0.0, 6.5], "radius": 7.0, "time": 0.6}],
		[0.87, {"type": "crack_line", "at": "feet", "offset": [0.0, 0.0, 5.0], "reach": 9.0}],
		[0.90, {"type": "quake", "at": "feet", "offset": [0.0, 0.0, 6.5], "radius": 6.0, "reach": 6.0}],
		[0.90, {"type": "sound_roar", "at": "chest", "offset": [0.0, 0.0, 6.5], "radius": 8.0, "count": 3, "time": 0.9}],
		[0.95, {"type": "dust_plume", "at": "feet", "offset": [0.0, 0.0, 6.5], "size": 1.8}],
		[1.00, {"type": "fin_sparks", "at": "feet", "offset": [0.0, 0.5, 6.5], "count": 50, "radius": 2.0, "speed": 13.0, "cone": 1.3, "time": 0.8}],
		[1.20, {"type": "storm_leaf", "at": "feet", "offset": [0.0, 0.0, 6.5], "radius": 6.0, "height": 5.0, "count": 60, "time": 1.2, "swirl": 0.8}],
	],
	"war_cry": [
		[0.00, {"type": "banner_aura", "radius": 6.0, "time": 2.2}],
		[0.00, {"type": "power_up", "time": 1.0, "c": 1}],
		[0.00, {"type": "screen_vignette", "time": 0.6, "i": 0.6}],
		[0.45, {"type": "fin_ring", "at": "feet", "from": 0.5, "radius": 4.5, "time": 0.65, "c": 3, "k": 6, "i": 1.4}],
		[0.45, {"type": "sound_drum", "at": "chest", "radius": 4.0, "count": 1, "time": 0.6}],
		[0.45, {"type": "screen_pulse", "time": 0.35, "i": 0.6}],
		[0.45, {"type": "shock_pulse", "at": "feet", "radius": 4.5, "time": 0.5}],
		[0.95, {"type": "fin_ring", "at": "feet", "from": 0.5, "radius": 7.0, "time": 0.7, "c": 3, "k": 6, "i": 1.4}],
		[0.95, {"type": "sound_drum", "at": "chest", "radius": 6.5, "count": 1, "time": 0.7}],
		[0.95, {"type": "screen_pulse", "time": 0.35, "i": 0.8}],
		[0.95, {"type": "shock_pulse", "at": "feet", "radius": 7.0, "time": 0.55}],
		[1.45, {"type": "fin_ring", "at": "feet", "from": 0.5, "radius": 10.0, "time": 0.8, "c": 3, "k": 6, "i": 1.6}],
		[1.45, {"type": "sound_roar", "at": "chest", "radius": 10.0, "count": 4, "time": 1.0}],
		[1.45, {"type": "screen_flash", "time": 0.3, "i": 0.7}],
		[1.45, {"type": "screen_speed_lines", "time": 0.8, "i": 0.9}],
		[1.45, {"type": "shock_dome", "at": "feet", "radius": 10.0, "time": 0.7}],
		[1.45, {"type": "dust_wave", "at": "feet", "radius": 9.0}],
		[1.45, {"opt": true, "type": "fin_ring", "at": "chest", "tilt": 90.0, "radius": 8.0, "time": 0.9, "c": 6, "k": 5}],
		[1.50, {"type": "fin_flash", "at": "chest", "radius": 4.0, "time": 0.25, "c": 6}],
		[1.55, {"type": "storm_spark", "at": "feet", "radius": 6.0, "height": 6.0, "count": 60, "time": 1.4, "swirl": 0.3}],
		[1.60, {"type": "fin_disc", "at": "feet", "radius": 8.0, "time": 1.0, "i": 0.5}],
	],
	"blade_rain": [
		[0.00, {"type": "circle_magic", "at": "feet", "radius": 5.5, "time": 2.0, "spin": 0.7}],
		[0.00, {"type": "charge", "at": "chest", "radius": 3.0, "time": 0.7, "c": 6}],
		[0.10, {"type": "phantom_weapons", "kind": "sword", "pattern": "ring", "at": "feet", "count": 10, "radius": 3.2, "reach": 9.0, "time": 1.0}],
		[0.55, {"type": "screen_vignette", "time": 0.5, "i": 0.9}],
		[0.95, {"type": "fin_flash", "at": "chest", "radius": 3.0, "time": 0.25, "c": 6}],
		[0.95, {"type": "phantom_weapons", "kind": "sword", "pattern": "rain", "at": "feet", "count": 32, "radius": 8.0, "reach": 14.0, "time": 1.2}],
		[1.05, {"type": "strike_light", "at": "feet", "count": 6, "radius": 7.0, "time": 0.8}],
		[1.10, {"opt": true, "type": "phantom_weapons", "kind": "sword", "pattern": "rain", "at": "feet", "count": 24, "radius": 6.5, "reach": 14.0, "time": 1.0}],
		[1.15, {"type": "slash_flurry", "at": "chest", "count": 14, "radius": 4.0}],
		[1.15, {"type": "screen_flash", "time": 0.2, "i": 0.6}],
		[1.25, {"type": "fin_ring", "at": "feet", "radius": 9.0, "time": 0.9, "c": 3, "k": 6}],
		[1.25, {"type": "shock_ring", "at": "feet", "radius": 8.0, "time": 0.6}],
		[1.60, {"type": "storm_spark", "at": "feet", "radius": 7.0, "height": 5.0, "count": 70, "time": 1.4, "swirl": 0.3}],
		[1.70, {"type": "fin_disc", "at": "feet", "radius": 7.0, "time": 1.0, "i": 0.5}],
	],
	"lotus_bloom": [
		[0.00, {"type": "circle_lotus", "at": "feet", "radius": 8.0, "time": 2.2, "spin": 0.25}],
		[0.00, {"type": "power_up", "time": 1.0, "c": 3}],
		[0.10, {"type": "storm_petal", "at": "feet", "radius": 4.0, "height": 5.0, "count": 50, "time": 2.0, "swirl": 0.5, "follow": true}],
		[0.30, {"type": "fin_orb", "at": "chest", "from": 0.2, "to": 1.0, "time": 0.65, "c": 3, "k": 6, "i": 0.9}],
		[0.70, {"type": "pillar_light", "at": "feet", "ring": 8, "ring_r": 5.2, "ring_stag": 0.07, "radius": 0.7, "height": 6.0, "time": 0.9, "c": 3, "k": 6}],
		[0.75, {"type": "fin_ring", "at": "feet", "from": 0.5, "radius": 4.5, "time": 0.9, "c": 3, "i": 0.8}],
		[1.00, {"type": "fin_flash", "at": "chest", "radius": 5.0, "time": 0.35, "c": 6}],
		[1.00, {"type": "screen_flash", "time": 0.4, "i": 0.55}],
		[1.00, {"type": "fin_disc", "at": "feet", "radius": 8.0, "time": 1.6, "c": 3, "i": 0.8}],
		[1.05, {"type": "storm_petal", "at": "feet", "radius": 8.0, "height": 9.0, "count": 140, "time": 2.0, "swirl": 0.3}],
		[1.10, {"type": "fin_ring", "at": "feet", "radius": 5.0, "time": 1.2, "c": 3}],
		[1.28, {"opt": true, "type": "fin_ring", "at": "feet", "radius": 7.0, "time": 1.2, "c": 3}],
		[1.46, {"opt": true, "type": "fin_ring", "at": "feet", "radius": 9.0, "time": 1.2, "c": 3}],
		[1.15, {"type": "shock_pulse", "at": "feet", "radius": 8.0, "time": 0.8}],
		[1.20, {"type": "patch_holy", "at": "feet", "radius": 5.5, "time": 4.0}],
		[1.50, {"type": "sound_bell", "at": "chest", "radius": 8.0, "count": 2, "time": 1.0}],
	],
	"moon_slash": [
		[0.00, {"type": "screen_tint", "time": 2.0, "i": 0.9, "c": 4}],
		[0.00, {"type": "charge", "at": "hand_r", "radius": 3.0, "time": 0.9, "c": 3}],
		[0.10, {"type": "fin_moon", "at": "feet", "radius": 6.5, "reach": 24.0, "height": 15.0, "time": 2.0, "phase0": 0.12, "c": 3, "k": 6}],
		[0.25, {"type": "circle_moon", "at": "feet", "radius": 5.0, "time": 1.9, "spin": 0.3}],
		[0.40, {"type": "storm_spark", "at": "chest", "radius": 4.0, "height": 6.0, "count": 40, "time": 1.6, "swirl": 0.2, "c": 6}],
		[1.10, {"type": "crescent_light", "at": "chest", "reach": 16.0, "size": 2.8}],
		[1.12, {"type": "fin_flash", "at": "feet", "offset": [0.0, 15.0, 24.0], "radius": 9.0, "time": 0.35, "c": 6, "k": 5}],
		[1.15, {"type": "screen_flash", "time": 0.3, "i": 0.7}],
		[1.20, {"type": "slash_arc", "at": "chest", "radius": 4.0, "arc": 220.0}],
		[1.25, {"type": "fin_ring", "at": "feet", "radius": 10.0, "time": 1.0, "c": 3, "k": 6}],
		[1.30, {"type": "strike_light", "at": "feet", "offset": [0.0, 0.0, 6.0], "count": 6, "radius": 9.0, "time": 0.7}],
		[1.50, {"type": "storm_feather", "at": "feet", "radius": 7.0, "height": 8.0, "count": 50, "time": 1.4, "c": 6}],
	],
	"whirlwind": [
		[0.00, {"type": "charge", "at": "feet", "radius": 3.0, "time": 0.5}],
		[0.20, {"type": "tornado_wind", "at": "feet", "radius": 3.2, "height": 9.0, "time": 1.9, "follow": true}],
		[0.30, {"type": "storm_leaf", "at": "feet", "radius": 5.0, "height": 6.0, "count": 70, "time": 2.0, "swirl": 1.4, "follow": true}],
		[0.30, {"type": "slash_ring", "at": "chest", "radius": 3.0}],
		[0.55, {"type": "slash_ring", "at": "chest", "radius": 4.5}],
		[0.80, {"type": "slash_ring", "at": "chest", "radius": 6.0}],
		[0.45, {"type": "crescent_wind", "at": "chest", "reach": 8.0, "size": 1.8, "ring": 4, "ring_dir": true, "ring_stag": 0.25}],
		[0.55, {"type": "dust_wave", "at": "feet", "radius": 7.0}],
		[0.60, {"type": "fin_ring", "at": "feet", "radius": 6.0, "time": 0.7, "c": 3}],
		[0.90, {"opt": true, "type": "fin_ring", "at": "feet", "radius": 8.0, "time": 0.7, "c": 3}],
		[1.20, {"opt": true, "type": "fin_ring", "at": "feet", "radius": 10.0, "time": 0.7, "c": 3}],
		[1.40, {"type": "tornado_wind", "at": "feet", "radius": 5.0, "height": 12.0, "time": 1.0}],
		[1.45, {"type": "shock_pulse", "at": "feet", "radius": 9.5, "time": 0.6}],
		[1.60, {"type": "storm_leaf", "at": "feet", "radius": 9.0, "height": 8.0, "count": 90, "time": 1.4, "swirl": 0.5}],
	],
	"judgment": [
		[0.00, {"type": "screen_vignette", "time": 2.0, "i": 1.0}],
		[0.00, {"type": "charge", "at": "head", "radius": 3.5, "time": 0.9, "c": 3}],
		[0.10, {"type": "circle_seal", "at": "feet", "radius": 3.0, "time": 1.6, "spin": 0.6}],
		[0.20, {"type": "fin_glyph", "at": "feet", "radius": 8.5, "height": 8.0, "time": 0.95, "hold": 1.1, "c": 0, "k": 6}],
		[0.20, {"type": "sound_bell", "at": "chest", "radius": 6.0, "count": 2, "time": 0.9}],
		[1.15, {"type": "screen_flash", "time": 0.4, "i": 1.0}],
		[1.15, {"type": "strike_light", "at": "feet", "count": 10, "radius": 8.0, "time": 0.8, "spread_time": 0.5}],
		[1.20, {"type": "pillar_light", "at": "feet", "radius": 1.6, "height": 14.0, "time": 1.3, "c": 3, "k": 6}],
		[1.30, {"type": "pillar_light", "at": "feet", "ring": 6, "ring_r": 6.0, "ring_a0": 30.0, "ring_stag": 0.05, "radius": 0.6, "height": 9.0, "time": 0.9}],
		[1.20, {"type": "shock_pulse", "at": "feet", "radius": 9.5, "time": 0.6}],
		[1.60, {"type": "sound_bell", "at": "feet", "radius": 9.0, "count": 3, "time": 1.0}],
		[1.70, {"type": "rune_burst", "at": "chest", "count": 28}],
	],
}

static var _tube_cache: ArrayMesh
var _warm_seen := {}

# ---------------------------------------------------------------- setup and registration

func setup(fx_: Fx) -> void:
	fx = fx_
	var noise := Fx.noise_fbm()
	var plane := PlaneMesh.new()
	plane.size = Vector2(2.0, 2.0)
	plane.custom_aabb = AABB(Vector3(-1.2, -0.3, -1.2), Vector3(2.4, 0.6, 2.4))
	var sph := SphereMesh.new()
	sph.radius = 1.0
	sph.height = 2.0
	sph.radial_segments = 40
	sph.rings = 20
	var quad := QuadMesh.new()
	quad.size = Vector2(1.0, 1.0)
	quad.custom_aabb = AABB(Vector3(-0.8, -0.8, -0.8), Vector3(1.6, 1.6, 1.6))
	var pr := fx.props
	pr.pool("fin_beam", 3, _tube_mesh(32, 10), "fx_beam", {"noise": noise})
	pr.pool("fin_disc", 6, plane, "fx_beam_disc", {"noise": noise})
	pr.pool("fin_nova", 10, sph, "fx_nova", {"noise": noise})
	pr.pool("fin_ring", 16, plane, "fx_nova_ring", {"noise": noise})
	pr.pool("fin_rift", 8, quad, "fx_rift", {"noise": noise})
	pr.pool("fin_moon", 1, quad, "fx_finish_moon", {"noise": noise})
	pr.pool("fin_glyph", 3, plane, "fx_finish_glyph", {"noise": noise})
	fx.ribbons.pool("fin_rib", 10)
	fx.ribbons.pool("fin_arc", 20)
	# Neutral white pieces: the burst tint gives them the color of the hero.
	var spark_mat := fx.sm("fx_spark", {"hot": Color(3.2, 3.0, 2.8), "cold": Color(1.5, 1.4, 1.3), "width": 0.03, "flicker": 0.2})
	fx.pool_new("fin_spark", 8, 64, 1.6, fx.quad_mesh(spark_mat), {"gravity": Vector3(0.0, -12.0, 0.0), "drag": 1.4, "bounce": 0.3})
	var flash_mat := fx.sm("fx_flash", {"hot": Color(3.4, 3.4, 3.4), "edge": Color(1.7, 1.7, 1.7), "rays": 8.0})
	fx.pool_new("fin_flash", 6, 3, 0.45, fx.quad_mesh(flash_mat), {"gravity": Vector3.ZERO, "drag": 4.0, "speed": Vector2(0.0, 0.2)})

func register(types: Dictionary, presets: Dictionary) -> void:
	types["finisher"] = _finisher
	for style in TL:
		presets["finish_" + String(style)] = {"type": "finisher", "style": String(style)}
	types["fin_beam"] = _fin_beam
	types["fin_disc"] = _fin_disc
	types["fin_nova"] = _fin_nova
	types["fin_orb"] = _fin_orb
	types["fin_ring"] = _fin_ring
	types["fin_rift"] = _fin_rift
	types["fin_moon"] = _fin_moon
	types["fin_glyph"] = _fin_glyph
	types["fin_meteor"] = _fin_meteor
	types["fin_arcs"] = _fin_arcs
	types["fin_flash"] = _fin_flash
	types["fin_sparks"] = _fin_sparks

## A unit tube (radius 1, height 1, base at y = 0). UV.x around, UV.y up. The beam shader widens its base.
static func _tube_mesh(seg: int, rows: int) -> ArrayMesh:
	if _tube_cache != null:
		return _tube_cache
	var v := PackedVector3Array()
	var uv := PackedVector2Array()
	var nrm := PackedVector3Array()
	var idx := PackedInt32Array()
	for j in rows + 1:
		var fy := float(j) / float(rows)
		for i in seg + 1:
			var a := float(i) / float(seg) * TAU
			v.append(Vector3(cos(a), fy, sin(a)))
			nrm.append(Vector3(cos(a), 0.0, sin(a)))
			uv.append(Vector2(float(i) / float(seg), fy))
	for j in rows:
		for i in seg:
			var a0 := j * (seg + 1) + i
			var b0 := a0 + seg + 1
			idx.append_array(PackedInt32Array([a0, a0 + 1, b0, a0 + 1, b0 + 1, b0]))
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_NORMAL] = nrm
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.custom_aabb = AABB(Vector3(-2.0, -0.05, -2.0), Vector3(4.0, 1.1, 4.0))
	_tube_cache = m
	return m

# ---------------------------------------------------------------- the finisher

func _finisher(e: Dictionary, f: Node3D) -> void:
	var warm := bool(e.get("warm", false))
	var q := fx.admit(0.0 if warm else 30.0, 2)
	var style := String(e.get("style", "slam"))
	if not TL.has(style):
		push_warning("FxFinish: unknown style '%s'" % style)
		style = "slam"
	var cx := {
		"c1": col(e, "color", f, "fx"), "c2": col(e, "color2", f, "fx2"),
		"rs": clampf(float(e.get("radius", 8.0)) / 8.0, 0.25, 3.0) * size(e),
		"ts": dur(e, LEN) / LEN, "g": gain(e), "q": q, "warm": warm,
		"seed": int(e["seed"]) if e.has("seed") else -1, "seq": 0}
	# `start`: seconds to skip, or "strike" to begin at the strike (the hero animation made the build up).
	var skip := 0.0
	var st: Variant = e.get("start", 0.0)
	if st is String:
		if String(st) == "strike":
			skip = float(STRIKE.get(style, 0.0))
	else:
		skip = float(st)
	var rows: Array = TL[style]
	for row in rows:
		var t0 := float(row[0])
		var src: Dictionary = row[1]
		if bool(src.get("opt", false)) and q < 0.5:
			continue
		var n := maxi(int(src.get("ring", 1)), 1)
		for i in n:
			var rt := t0 + float(i) * float(src.get("ring_stag", 0.0)) - skip
			if rt < -0.001:
				continue
			cx["seq"] = int(cx["seq"]) + 1
			var en := _entry(src, i, n, cx)
			if warm:
				# The warm up only has to draw each variant once, all at the same time.
				var key := _variant(en)
				if _warm_seen.has(key):
					continue
				_warm_seen[key] = true
				fx.play(en, f)
			elif rt <= 0.0:
				fx.play(en, f)
			else:
				var who: Variant = f
				fx.after(rt * float(cx["ts"]), func() -> void: _fire(en, who))

func _fire(en: Dictionary, who: Variant) -> void:
	var tgt: Node3D = who if is_instance_valid(who) else null
	fx.play(en, tgt)

static func _variant(en: Dictionary) -> String:
	var sub := String(en.get("mode", en.get("style", en.get("kind", en.get("beast", en.get("pattern", ""))))))
	return "%s/%s" % [String(en.get("type", "")), sub]

## Color roles: 0 body, 1 core, 2 mix, 3 body brightened, 4 body darkened, 5 white, 6 core whitened.
static func _role(r: int, c1: Color, c2: Color) -> Color:
	match r:
		1:
			return c2
		2:
			return c1.lerp(c2, 0.5)
		3:
			return c1.lerp(Color(1.0, 1.0, 1.0), 0.4)
		4:
			return c1.darkened(0.4)
		5:
			return Color(1.0, 1.0, 1.0)
		6:
			return c2.lerp(Color(1.0, 1.0, 1.0), 0.25)
	return c1

## Builds the entry for Fx.play from a timeline entry: colors, scaled lengths and times, circle copies, budget.
func _entry(src: Dictionary, i: int, n: int, cx: Dictionary) -> Dictionary:
	var en: Dictionary = src.duplicate()
	var c1: Color = cx["c1"]
	var c2: Color = cx["c2"]
	var rs: float = cx["rs"]
	var ts: float = cx["ts"]
	en["color"] = _role(int(src.get("c", 0)), c1, c2)
	en["color2"] = _role(int(src.get("k", 1)), c1, c2)
	for key in SCALE_KEYS:
		if en.has(key):
			en[key] = float(en[key]) * rs
	for key in ["offset", "lean"]:
		if en.has(key):
			var a: Array = en[key]
			en[key] = [float(a[0]) * rs, float(a[1]), float(a[2]) * rs]
	if n > 1 or src.has("ring_r") or src.has("ring_dir"):
		var span := float(src.get("ring_span", 360.0))
		var step := span / float(n) if span >= 359.0 else span / float(maxi(n - 1, 1))
		var ang := deg_to_rad(float(src.get("ring_a0", 0.0)) + step * float(i))
		var rr := float(en.get("ring_r", 0.0))
		if rr > 0.0:
			var o: Array = en.get("offset", [0.0, 0.0, 0.0])
			en["offset"] = [float(o[0]) + sin(ang) * rr, float(o[1]), float(o[2]) + cos(ang) * rr]
		if bool(src.get("ring_dir", false)):
			en["dir"] = [sin(ang), 0.0, cos(ang)]
	if en.has("time"):
		en["time"] = maxf(float(en["time"]) * ts, 0.05)
	for key in RATE_KEYS:
		if en.has(key):
			en[key] = float(en[key]) / clampf(ts, 0.5, 2.0)
	if en.has("count"):
		en["count"] = maxi(1, int(round(float(en["count"]) * lerpf(0.35, 1.0, float(cx["q"])))))
	en["intensity"] = float(src.get("i", 1.0)) * float(cx["g"]) * FIN_EXPOSURE
	match String(en.get("type", "")):
		"screen_flash":
			en["intensity"] = minf(float(en["intensity"]), 0.25)
		"fin_flash":
			en["intensity"] = minf(float(en["intensity"]), 0.45)
			en["radius"] = minf(float(en.get("radius", 2.5)), 2.2)
		"fin_nova":
			en["intensity"] = minf(float(en["intensity"]), 0.35)
			en["fill"] = minf(float(en.get("fill", 0.0)), 0.08)
		"shock_dome":
			en["intensity"] = minf(float(en["intensity"]), 0.45)
	en["prio"] = 2
	if bool(cx["warm"]):
		en["warm"] = true
	var sd: int = cx["seed"]
	if sd >= 0:
		en["seed"] = sd + int(cx["seq"])
	for key in META_KEYS:
		en.erase(key)
	return en

# ---------------------------------------------------------------- helpers shared by the own pieces

## Budget gate for an own piece. Returns the quality 0..1, or -1 when the piece is dropped (never for prio 2).
func _gate(e: Dictionary, cost: float) -> float:
	var prio := int(e.get("prio", 1))
	var q := fx.admit(cost, prio)
	if q < 0.15 and prio < 2 and not bool(e.get("warm", false)):
		return -1.0
	return q

func _seed(e: Dictionary) -> float:
	return float(e.get("seed", randi() % 997)) * 0.37

static func _v3(c: Color) -> Vector3:
	return Vector3(c.r, c.g, c.b)

## Burst tints are plain vectors (no sRGB conversion by the engine), so convert here like a source_color would.
static func _tint(c: Color) -> Vector3:
	return _v3(c.srgb_to_linear())

func _ground(p: Vector3, y: float) -> Vector3:
	return Vector3(p.x, y, p.z)

func _hash(x: int) -> float:
	return fposmod(sin(float(x) * 12.9898 + 4.1414) * 43758.5453, 1.0)

func _flash_at(p: Vector3, radius: float, life: float, c: Color) -> void:
	var l := clampf(life, 0.08, 0.4)
	fx.emit("fin_flash", p, {"dir": Vector3.UP, "cone": 0.2, "count": 2.0, "life": Vector2(l * 0.7, l),
		"psize": Vector2(minf(radius * 1.1, 3.0), minf(radius * 1.35, 3.8)), "tint": _tint(c) * 0.28})

func _sparks_at(p: Vector3, c1: Color, c2: Color, n: int, disc: float, speed: float, cone: float, d: Vector3, life: float) -> void:
	var l := clampf(life, 0.2, 1.3)
	var hot := c2.lerp(Color(1.0, 1.0, 1.0), 0.4)
	fx.emit("fin_spark", p, {"dir": d, "cone": cone, "cone_pow": 0.9, "speed": Vector2(speed * 0.35, speed), "count": float(clampi(n, 1, 64)),
		"life": Vector2(l * 0.4, l), "psize": Vector2(0.8, 1.6), "stagger": 0.06, "disc_r": disc, "radial": disc * 0.5,
		"tint": _tint(c1), "tint2": _tint(hot)})

func _ring_at(p: Vector3, r0: float, r1: float, d: float, c1: Color, c2: Color, inten: float, thick: float, b: Basis) -> void:
	fx.props.add("fin_ring", {"pos": p, "dur": d, "basis": b,
		"s0": Vector3(maxf(r0, 0.05) / 0.9, 1.0, maxf(r0, 0.05) / 0.9), "s1": Vector3(maxf(r1, 0.05) / 0.9, 1.0, maxf(r1, 0.05) / 0.9),
		"s_ease": "in" if r0 > r1 else "out", "u": {"col_a": c2, "col_b": c1, "intensity": inten, "thick": thick, "seed": randf() * 10.0, "reverse": 1.0 if r0 > r1 else 0.0}})

func _disc_at(p: Vector3, radius: float, d: float, c1: Color, c2: Color, inten: float, run: float) -> void:
	fx.props.add("fin_disc", {"pos": _ground(p, 0.05), "dur": d, "s0": Vector3(radius, 1.0, radius), "s1": Vector3(radius, 1.0, radius),
		"u": {"col_a": c2, "col_b": c1, "intensity": inten, "run": run, "seed": randf() * 20.0}})

# ---------------------------------------------------------------- own pieces (types fin_*)

## fin_disc: a glow disc on the ground. radius [5], time [1.0], run [0.3] (share of the life used by the front).
func _fin_disc(e: Dictionary, f: Node3D) -> void:
	if _gate(e, 2.0) < 0.0:
		return
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	_disc_at(pos(e, f, "feet"), float(e.get("radius", 5.0)) * size(e), dur(e, 1.0), c1, c2, gain(e), float(e.get("run", 0.3)))

## fin_ring: a glow ring that grows (or shrinks when `from` > `radius`). radius [6], from [radius * 0.1], time [0.8], thick [0.07],
## tilt deg [0 = flat on the ground, 90 = standing, facing forward], turn deg [0] (extra turn around the vertical axis).
func _fin_ring(e: Dictionary, f: Node3D) -> void:
	if _gate(e, 2.0) < 0.0:
		return
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var p := pos(e, f, "feet")
	var r1 := maxf(float(e.get("radius", 6.0)) * size(e), 0.1)
	var r0 := float(e.get("from", r1 * 0.1)) * size(e)
	var tilt := float(e.get("tilt", 0.0))
	if absf(tilt) < 0.5 and absf(p.y) < 0.01:
		p.y = 0.06
	var yaw := fx.yaw_of(f) + deg_to_rad(float(e.get("turn", 0.0)))
	var b := Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, deg_to_rad(tilt))
	_ring_at(p, r0, r1, dur(e, 0.8), c1, c2, 0.85 * gain(e), float(e.get("thick", 0.07)), b)

## fin_nova: an expanding sphere shell of light. radius [6], from [radius * 0.12], time [0.8], fill [0] (1 = solid ball), light [true].
func _fin_nova(e: Dictionary, f: Node3D) -> void:
	if _gate(e, 4.0) < 0.0:
		return
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var g := gain(e)
	var p := pos(e, f, "chest")
	var r1 := maxf(float(e.get("radius", 6.0)) * size(e), 0.1)
	var r0 := maxf(float(e.get("from", r1 * 0.12)) * size(e), 0.05)
	var d := dur(e, 0.8)
	fx.props.add("fin_nova", {"pos": p, "dur": d, "s0": Vector3.ONE * r0, "s1": Vector3.ONE * r1, "s_ease": "out",
		"u": {"col_a": c2, "col_b": c1, "intensity": 0.36 * g, "fill": minf(float(e.get("fill", 0.0)), 0.12), "fade_in": 0.06, "fade_out": 0.6, "seed": _seed(e)}})
	if bool(e.get("light", true)):
		fx.light(p, c1.lerp(c2, 0.5), 4.5 * g, r1 * 1.4, d * 0.6, 2)

## fin_orb: a solid ball of light that grows or shrinks (the charge). from [0.2], to [1.2] (radius in m), time [0.8], ease ["inout"],
## follow [true] (follows the anchor of the fighter).
func _fin_orb(e: Dictionary, f: Node3D) -> void:
	if _gate(e, 2.0) < 0.0:
		return
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var an := String(e.get("at", "chest"))
	var p := pos(e, f, "chest")
	var r0 := maxf(float(e.get("from", 0.2)) * size(e), 0.02)
	var r1 := maxf(float(e.get("to", 1.2)) * size(e), 0.02)
	var pr := {"pos": p, "dur": dur(e, 0.8), "s0": Vector3.ONE * r0, "s1": Vector3.ONE * r1, "s_ease": String(e.get("ease", "inout")),
		"u": {"col_a": c2, "col_b": c1, "intensity": 0.55 * gain(e), "fill": float(e.get("fill", 1.0)), "fade_in": 0.2, "fade_out": 0.12, "seed": _seed(e)}}
	if f != null and bool(e.get("follow", true)):
		pr["fighter"] = f
		pr["follow_anchor"] = an
		pr["follow_off"] = p - fx.anchor(f, an)
	fx.props.add("fin_nova", pr)

## fin_beam: a column of light from the sky with a ground disc. radius [1.6], height [24], time [1.3], disc [true].
func _fin_beam(e: Dictionary, f: Node3D) -> void:
	if _gate(e, 4.0) < 0.0:
		return
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var g := gain(e)
	var p := _ground(pos(e, f, "feet"), 0.02)
	var r := maxf(float(e.get("radius", 1.6)) * size(e), 0.1)
	var h := float(e.get("height", 24.0))
	var d := dur(e, 1.3)
	fx.props.add("fin_beam", {"pos": p, "dur": d, "s0": Vector3(r, h, r), "s1": Vector3(r, h, r),
		"u": {"col_a": c2, "col_b": c1, "intensity": 0.6 * g, "rev": clampf(0.1 / d, 0.03, 0.4), "out_t": 0.3, "flare": 0.8}})
	if bool(e.get("disc", true)):
		_disc_at(p, r * 3.4, d * 0.9, c1, c2, 1.2 * g, 0.25)
		fx.light(p + Vector3(0.0, 3.0, 0.0), c1.lerp(c2, 0.4), 9.0 * g, 14.0, d * 0.7, 2)

## fin_rift: a tear of light in the air. height [6], width [1.4] (largest opening), tilt deg [0], curve [0], jag [0.35], time [0.9], at [chest].
func _fin_rift(e: Dictionary, f: Node3D) -> void:
	if _gate(e, 3.0) < 0.0:
		return
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var p := pos(e, f, "chest")
	var h := maxf(float(e.get("height", 6.0)) * size(e), 0.5)
	var w := float(e.get("width", 1.4)) * size(e)
	var qs := h / 0.82
	fx.props.add("fin_rift", {"pos": p, "dur": dur(e, 0.9), "s0": Vector3(qs, qs, 1.0), "s1": Vector3(qs, qs, 1.0),
		"u": {"col_a": c2, "col_b": c1, "intensity": 0.5 * gain(e), "tilt": deg_to_rad(float(e.get("tilt", 0.0))), "curve": float(e.get("curve", 0.0)),
			"jag": float(e.get("jag", 0.35)), "slit": clampf(w / qs, 0.02, 0.45), "seed": _seed(e), "open_t": 0.12, "close_t": 0.5}})
	fx.light(p, c1.lerp(c2, 0.5), 4.0 * gain(e), 9.0, 0.35, 2)

## fin_moon: a big moon in the sky that grows from a crescent to a full disc. radius [6.5], reach [24] (forward), height [15], time [2.0], phase0 [0.12].
func _fin_moon(e: Dictionary, f: Node3D) -> void:
	if _gate(e, 3.0) < 0.0:
		return
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var qs := maxf(float(e.get("radius", 6.5)) * size(e), 0.5) * 2.0 / 0.3
	var p := pos(e, f, "feet") + fx.to_world(f, Vector3(0.0, float(e.get("height", 15.0)), float(e.get("reach", 24.0))))
	fx.props.add("fin_moon", {"pos": p, "dur": dur(e, 2.0), "vel": Vector3(0.0, 0.4, 0.0), "s0": Vector3(qs, qs, 1.0), "s1": Vector3(qs * 1.06, qs * 1.06, 1.0),
		"s_ease": "lin", "ease": "inout", "ua": {"phase": [float(e.get("phase0", 0.12)), 1.0]},
		"u": {"col_a": c2, "col_b": c1, "intensity": 0.65 * gain(e), "phase": float(e.get("phase0", 0.12)), "seed": _seed(e)}})

## fin_glyph: a huge sigil falls from the sky and stamps the ground. radius [8.5], height [8], time [0.95] (the fall), hold [1.2] (after the landing).
func _fin_glyph(e: Dictionary, f: Node3D) -> void:
	if _gate(e, 6.0) < 0.0:
		return
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var g := gain(e)
	var g0 := _ground(pos(e, f, "feet"), 0.05)
	var r := maxf(float(e.get("radius", 8.5)) * size(e), 0.5)
	var h := float(e.get("height", 8.0))
	var d := dur(e, 0.95)
	var hold := float(e.get("hold", 1.2))
	if bool(e.get("warm", false)):
		hold = minf(hold, 0.3)
	var yaw := fx.yaw_of(f)
	var sd := _seed(e)
	fx.props.add("fin_glyph", {"pos": g0 + Vector3(0.0, h, 0.0), "to": g0, "ease": "in", "dur": d, "yaw": yaw, "spin": 0.5,
		"s0": Vector3(r, 1.0, r), "s1": Vector3(r, 1.0, r),
		"u": {"col_a": c2, "col_b": c1, "intensity": 0.9 * g, "stamp": 0.0, "seed": sd}})
	fx.after(d, func() -> void: _glyph_land(g0, yaw, r, hold, c1, c2, g, sd))

func _glyph_land(g0: Vector3, yaw: float, r: float, hold: float, c1: Color, c2: Color, g: float, sd: float) -> void:
	fx.props.add("fin_glyph", {"pos": g0, "dur": hold, "yaw": yaw + 0.47, "spin": 0.3, "s0": Vector3(r, 1.0, r), "s1": Vector3(r, 1.0, r),
		"u": {"col_a": c2, "col_b": c1, "intensity": 1.1 * g, "stamp": 1.0, "seed": sd}})
	_disc_at(g0, r * 0.95, hold * 0.9, c1, c2, 1.0 * g, 0.25)
	_ring_at(_ground(g0, 0.07), r * 0.4, r * 1.25, 0.8, c1, c2, 1.3 * g, 0.08, Basis(Vector3.UP, yaw))
	_flash_at(g0 + Vector3(0.0, 1.0, 0.0), r * 0.9, 0.35, c2.lerp(Color(1.0, 1.0, 1.0), 0.6))
	fx.light(g0 + Vector3(0.0, 2.0, 0.0), c1.lerp(c2, 0.5), 10.0 * g, r * 2.0, hold * 0.7, 2)

## fin_meteor: a fireball with a flame tail that falls on the spot (at + offset) and bursts. radius [0.9] (head), height [26], time [0.55] (the fall),
## lean [x, 0, z] metres (where it comes from, fighter frame) [-7, 0, -5], impact [3] (radius of the ring), power [0] (1 = big: a slam too).
func _fin_meteor(e: Dictionary, f: Node3D) -> void:
	var q := _gate(e, 4.0)
	if q < 0.0:
		return
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var g := gain(e)
	var tgt := _ground(pos(e, f, "feet"), 0.0)
	var lean: Array = e.get("lean", [-7.0, 0.0, -5.0])
	var start := tgt + fx.to_world(f, Vector3(float(lean[0]), 0.0, float(lean[2]))) + Vector3(0.0, float(e.get("height", 26.0)), 0.0)
	var d := dur(e, 0.55)
	var r := maxf(float(e.get("radius", 0.9)) * size(e), 0.1)
	var power := float(e.get("power", 0.0))
	var impact := float(e.get("impact", 3.0))
	fx.props.add("fin_nova", {"pos": start, "to": tgt + Vector3(0.0, r * 0.6, 0.0), "ease": "in", "dur": d,
		"s0": Vector3.ONE * r * 0.7, "s1": Vector3.ONE * r * 1.2,
		"u": {"col_a": c2.lerp(Color(1.0, 1.0, 1.0), 0.15), "col_b": c1, "intensity": 0.95 * g, "fill": 0.95, "fade_in": 0.02, "fade_out": 0.02, "seed": _seed(e)}})
	var hot := c2.lerp(Color(1.0, 1.0, 1.0), 0.4)
	var cold := c1.darkened(0.5)
	fx.ribbons.add("fin_rib", {"mode": 3, "dur": d + 0.1, "width": r * 1.3, "intensity": 1.8 * g, "col_a": hot, "col_b": c1, "col_c": cold,
		"update": func(_id: int, age: float, _k: float) -> PackedVector4Array: return _meteor_pts(start, tgt, age, d)})
	fx.after(d, func() -> void: _meteor_land(tgt, c1, c2, g, power, impact))

func _meteor_pts(a: Vector3, b: Vector3, age: float, d: float) -> PackedVector4Array:
	var k := clampf(age / maxf(d, 0.01), 0.0, 1.0)
	var head := a.lerp(b, k * k * k)
	var back := (a - b).normalized()
	var length := maxf(minf(head.distance_to(a), 9.0), 0.6)
	var pts := PackedVector4Array()
	for j in 8:
		var u := float(j) / 7.0
		var pt := head + back * length * pow(u, 1.2)
		pts.append(Vector4(pt.x, pt.y, pt.z, lerpf(1.0, 0.08, u)))
	return pts

func _meteor_land(tgt: Vector3, c1: Color, c2: Color, g: float, power: float, impact: float) -> void:
	var rr := maxf(impact, 1.0)
	_ring_at(_ground(tgt, 0.07), 0.3, rr, 0.6, c1, c2.lerp(Color(1.0, 1.0, 1.0), 0.5), 1.3 * g, 0.09, Basis.IDENTITY)
	_flash_at(tgt + Vector3(0.0, 0.6, 0.0), rr * 0.9, 0.22, c2.lerp(Color(1.0, 1.0, 1.0), 0.6))
	_sparks_at(tgt + Vector3(0.0, 0.2, 0.0), c1, c2, int(10.0 + 20.0 * power), rr * 0.3, 8.0 + 6.0 * power, 1.1, Vector3.UP, 0.7)
	fx.land(tgt, 1.0)
	fx.light(tgt + Vector3(0.0, 1.0, 0.0), c1.lerp(c2, 0.5), 5.0 + 8.0 * power, rr * 2.5, 0.4, 2)
	if power > 0.5:
		fx.slam(tgt, rr)

## fin_arcs: lightning that runs along the ground from the center, flickering. count [8], radius [8], time [0.6].
func _fin_arcs(e: Dictionary, f: Node3D) -> void:
	var q := _gate(e, 5.0)
	if q < 0.0:
		return
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	var g := gain(e)
	var n := cnt(e, 8, q)
	var reach := float(e.get("radius", 8.0)) * size(e)
	var d := dur(e, 0.6)
	var o := _ground(pos(e, f, "feet"), 0.2)
	var base := randf() * TAU
	for i in n:
		var a := base + TAU * float(i) / float(n) + (randf() - 0.5) * 0.4
		var dv := Vector3(sin(a), 0.0, cos(a))
		var sd := i * 17
		fx.ribbons.add("fin_arc", {"mode": 1, "dur": d, "width": 0.17, "intensity": 1.7 * g, "seed": float(i) * 1.7,
			"col_a": c2.lerp(Color(1.0, 1.0, 1.0), 0.5), "col_b": c1, "col_c": c1.darkened(0.3),
			"update": func(_id: int, age: float, _k: float) -> PackedVector4Array: return _arc_pts(o, dv, reach, age, sd)})

func _arc_pts(o: Vector3, dv: Vector3, reach: float, age: float, sd: int) -> PackedVector4Array:
	var grow := clampf(age / 0.12, 0.05, 1.0)
	var side := Vector3(-dv.z, 0.0, dv.x)
	var step := int(age * 18.0)
	var pts := PackedVector4Array()
	for j in 12:
		var u := float(j) / 11.0
		var dist := reach * grow * u
		var jit := (_hash(sd + j * 7 + step * 131) - 0.5) * 1.2 * (0.3 + u)
		var up := _hash(sd + j * 13 + step * 31) * 0.3
		pts.append(Vector4(o.x + dv.x * dist + side.x * jit, o.y + up, o.z + dv.z * dist + side.z * jit, lerpf(1.0, 0.35, u)))
	return pts

## fin_flash: a star flash (camera facing) with a short light. radius [2.5], time [0.22], at [chest].
func _fin_flash(e: Dictionary, f: Node3D) -> void:
	if _gate(e, 2.0) < 0.0:
		return
	var c := col(e, "color", f, "fx")
	var r := float(e.get("radius", 2.5)) * size(e)
	var p := pos(e, f, "chest")
	_flash_at(p, r, dur(e, 0.22), c)
	fx.light(p, c, 5.0 * gain(e), r * 2.5, 0.2, 2)

## fin_sparks: a burst of colored sparks (color = body, color2 = hot). count [40], radius [2] (start disc), speed [12], cone [1.2] (rad),
## dir ["up"], time [0.9], at [chest].
func _fin_sparks(e: Dictionary, f: Node3D) -> void:
	var q := _gate(e, 3.0)
	if q < 0.0:
		return
	var c1 := col(e, "color", f, "fx")
	var c2 := col(e, "color2", f, "fx2")
	_sparks_at(pos(e, f, "chest"), c1, c2, cnt(e, 40, q), float(e.get("radius", 2.0)) * size(e), float(e.get("speed", 12.0)),
		float(e.get("cone", 1.2)), dir(e, f, "up"), dur(e, 0.9))
