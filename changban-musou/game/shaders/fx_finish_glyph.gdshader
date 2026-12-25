shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Judgment plate on a 2 x 2 plane, in Han motifs: a taiji in the middle, a ring of eight trigrams (bagua), a band of real characters
// (fx_han.gdshaderinc), an outer ring with ticks. The layers turn against each other.
// stamp 0: the plate falls from the sky (thin, with a scan wedge). stamp 1: it has landed (solid, a flash that cools).
// t = life 0..1 of the prop. Scale the prop to the radius.
#include "res://shaders/fx_han.gdshaderinc"
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float stamp = 0.0;
uniform float seed = 0.0;
uniform vec3 col_a : source_color = vec3(1.0, 0.9, 0.7);
uniform vec3 col_b : source_color = vec3(1.0, 0.8, 0.4);

vec2 rot(vec2 p, float a) {
	float c = cos(a);
	float s = sin(a);
	return vec2(c * p.x - s * p.y, s * p.x + c * p.y);
}

// A soft line from a distance d.
float ln(float d, float w) {
	return smoothstep(w, w * 0.25, d) + 0.25 * exp(-d / (w * 5.0));
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float k = clamp(t, 0.0, 1.0);
	float st = stamp;
	float lw = mix(0.011, 0.02, st);
	float v = 0.0;
	// outer ring and ticks
	v += ln(abs(r - 0.965), lw) * 0.9 + ln(abs(r - 0.9), lw * 0.7) * 0.6;
	float a1 = atan(p.y, p.x);
	vec2 p1 = rot(p, age * 0.07);
	float a1n = atan(p1.y, p1.x);
	v += smoothstep(0.9, 0.96, abs(sin(a1n * 36.0))) * smoothstep(0.03, 0.0, abs(r - 0.935)) * 0.8;
	// a band of real characters, 20 cells, turning the other way
	vec2 p2 = rot(p, -age * 0.1);
	float a2n = atan(p2.y, p2.x) * 0.15915494 + 0.5;
	float band = smoothstep(0.71, 0.715, r) * smoothstep(0.84, 0.835, r);
	float cell = floor(a2n * 20.0);
	vec2 q = vec2(fract(a2n * 20.0) * 2.0 - 1.0, (r - 0.775) / 0.065);
	// the character stands upright toward the centre: its up is the radial direction
	float cv = han_cov(vec2(q.x, q.y), cell * 3.0 + floor(seed));
	v += band * cv * 1.15;
	v += ln(abs(r - 0.705), lw * 0.8) * 0.7 + ln(abs(r - 0.845), lw * 0.8) * 0.7;
	// eight trigrams: three bars each, solid (yang) or broken (yin)
	vec2 p3 = rot(p, age * 0.06);
	float a3 = atan(p3.y, p3.x) * 0.15915494 + 0.5;
	float sec = floor(a3 * 8.0);
	float fa = fract(a3 * 8.0) - 0.5;                       // -0.5..0.5 across the sector
	float arc = fa * r * 6.2831853 / 8.0;                    // metres-like across distance
	float tri = 0.0;
	for (int i = 0; i < 3; i++) {
		float fi = float(i);
		float rr = 0.5 + fi * 0.065;
		float bit = mod(floor((7.0 - sec) / pow(2.0, fi)), 2.0);          // 1: solid line, 0: broken
		float gap = mix(smoothstep(0.012, 0.03, abs(arc)), 1.0, bit);
		float bar = smoothstep(0.022, 0.012, abs(r - rr)) * smoothstep(0.17, 0.15, abs(arc)) * gap;
		tri = max(tri, bar);
	}
	v += tri * 1.1;
	v += ln(abs(r - 0.455), lw * 0.8) * 0.6 + ln(abs(r - 0.66), lw * 0.8) * 0.6;
	// taiji in the middle: two halves, two small circles, one outline
	vec2 t0 = rot(p, -age * 0.25) / 0.36;
	float rr0 = length(t0);
	float d1 = length(t0 - vec2(0.0, 0.5));
	float d2 = length(t0 + vec2(0.0, 0.5));
	float white = step(0.0, t0.x);
	white = d1 < 0.5 ? 1.0 : (d2 < 0.5 ? 0.0 : white);
	white = d1 < 0.14 ? 0.0 : (d2 < 0.14 ? 1.0 : white);
	float disc = step(rr0, 1.0);
	v += disc * (white * 0.95 + 0.12) + ln(abs(rr0 - 1.0) * 0.36, lw) * 0.9;
	// a scan wedge while it falls, a flash when it lands
	float wedge = smoothstep(0.0, 1.0, fract(a1 * 0.15915494 - age * 0.7)) * smoothstep(0.995, 0.97, fract(a1 * 0.15915494 - age * 0.7)) * smoothstep(0.96, 0.7, r) * (1.0 - st) * 0.3;
	float fill = smoothstep(0.97, 0.2, r) * 0.05 + st * smoothstep(0.97, 0.0, r) * 0.07;
	float n = texture(noise, vec2(a1 * 0.4774648, r * 0.7 - age * 0.3)).r;
	float flash = st * exp(-k * 9.0);
	float env = smoothstep(0.0, 0.05, k) * (1.0 - smoothstep(0.62, 1.0, k) * st) * mix(0.7, 1.0, st);
	float edge = 1.0 - smoothstep(0.97, 1.0, r);
	float amount = (v * (0.75 + n * 0.5) + wedge + fill) * (1.0 + flash * 1.2);
	amount = 1.0 - exp(-amount * 0.9);      // soft limit
	vec3 c = mix(col_b, col_a, clamp(0.2 + flash * 0.6 + v * 0.05, 0.0, 1.0));
	ALBEDO = c * amount * env * intensity * edge * 1.4;
	ALPHA = 1.0;
}
