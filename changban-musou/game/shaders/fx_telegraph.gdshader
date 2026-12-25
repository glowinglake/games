shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Ground warning of an enemy attack. A plane (size 2) scaled by `ext`; the shape is drawn in metres around its origin.
// The full shape shows as an outline from the start. The inside fills from the origin outward as `fill` goes 0..1,
// with a bright front and a faster edge pulse the closer the strike is.
// shape: 0 circle, 1 arc (pie), 2 line (forward from the origin), 3 ring, 4 cone (trapezoid), 5 cross.
uniform int shape = 0;
uniform float fill = 0.0;
uniform float radius = 3.0;
uniform float inner = 1.5;
uniform float arc = 90.0;        // full angle in degrees (arc, cone)
uniform float len_m = 6.0;       // line and cross length
uniform float wid_m = 1.5;       // line and cross width
uniform float ext = 3.4;         // half size of the plane in metres
uniform vec2 c0 = vec2(0.0);     // plane center, relative to the origin (x lateral, y forward)
uniform float fade = 1.0;
uniform float intensity = 1.0;
uniform vec3 col_a : source_color = vec3(1.0, 0.16, 0.08);   // outline
uniform vec3 col_b : source_color = vec3(1.0, 0.5, 0.12);    // fill
varying vec2 lp;

void vertex() {
	lp = VERTEX.xz * ext + c0;
}

void fragment() {
	float sd = 1.0;
	float prog = 0.0;
	float ln = length(lp);
	float hf = radians(clamp(arc, 5.0, 340.0) * 0.5);
	if (shape == 0) {
		sd = ln - radius;
		prog = ln / radius;
	} else if (shape == 1) {
		float an = abs(atan(lp.x, lp.y));
		sd = max(ln - radius, (an - hf) * ln);
		prog = ln / radius;
	} else if (shape == 2) {
		sd = max(abs(lp.x) - wid_m * 0.5, max(-lp.y, lp.y - len_m));
		prog = lp.y / len_m;
	} else if (shape == 3) {
		sd = max(ln - radius, inner - ln);
		prog = (ln - inner) / max(radius - inner, 0.01);
	} else if (shape == 4) {
		float hh = min(hf, 1.45);
		sd = max(abs(lp.x) * cos(hh) - lp.y * sin(hh), max(inner - lp.y, lp.y - radius));
		prog = (lp.y - inner) / max(radius - inner, 0.01);
	} else {
		vec2 q = abs(lp);
		sd = min(max(q.x - wid_m * 0.5, q.y - len_m * 0.5), max(q.y - wid_m * 0.5, q.x - len_m * 0.5));
		prog = max(q.x, q.y) / (len_m * 0.5);
	}
	float inside = smoothstep(0.05, -0.05, sd);
	float edge = (1.0 - smoothstep(0.0, 0.2, -sd)) * inside;
	float filled = smoothstep(fill + 0.02, fill - 0.02, prog);
	float front = smoothstep(0.07, 0.0, abs(prog - fill)) * step(0.001, fill) * inside;
	float hatch = 0.5 + 0.5 * sin((lp.x + lp.y) * 6.0 - TIME * 2.5);
	float pulse = 0.6 + 0.4 * sin(TIME * (9.0 + 16.0 * fill));
	float strike = smoothstep(0.92, 1.0, fill);
	float a = inside * (0.09 + 0.07 * hatch * (1.0 - filled));
	a += inside * filled * (0.3 + 0.15 * prog + 0.2 * strike);
	a += edge * (0.4 + 0.35 * pulse) * (0.7 + 0.3 * fill);
	a += front * 0.5;
	vec3 c = mix(col_a, col_b, filled * 0.8);
	c = mix(c, vec3(1.0, 0.9, 0.7), front * 0.5 + strike * edge * 0.5);
	ALBEDO = c * intensity;
	ALPHA = clamp(a, 0.0, 0.92) * fade;
}
