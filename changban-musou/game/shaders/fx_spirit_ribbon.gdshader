shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Ribbon for spirit beast bodies. Same vertex stage and uniforms as fx_ribbon (FxRibbons drives it),
// plus `xmode`: 0 = the standard modes of fx_ribbon, 20 tiger streak (stripes), 21 serpent (diamond scales),
// 22 crane feather trail, 23 wolf fur streak, 24 dragon body (scales, bright dorsal ridge, belly glow).
#include "res://shaders/fx_ribbon.gdshaderinc"
uniform int xmode = 0;

vec4 beast_color() {
	float u = vdat.x;
	float v = vdat.y;
	float av = abs(v);
	float ends = smoothstep(0.0, 0.05, u) * smoothstep(1.0, 0.94, u);
	vec3 c = col_b;
	float a = 0.0;
	if (xmode == 20) {
		// Tiger: a thick warm streak with dark slanted stripes and fast streaking fur at the edge.
		float n = nz(vec2(u * 1.2 - age * 1.8, v * 3.0 + seed));
		float n2 = nz(vec2(u * 3.0 - age * 3.4, v * 8.0 + seed * 2.0));
		float body = 1.0 - smoothstep(0.62, 1.0, av + (n2 - 0.5) * 0.35);
		float st = abs(sin(u * 26.0 + v * 3.2 + n * 0.9));
		float stripe = 1.0 - smoothstep(0.28, 0.55, st);
		a = body * (0.5 + 0.7 * n) * (1.0 - 0.8 * stripe);
		float belly = smoothstep(0.7, -0.4, v);
		c = mix(col_c, col_b, (1.0 - av) * 0.8);
		c = mix(c, col_a, belly * 0.4 * (1.0 - stripe) + smoothstep(0.0, 0.15, 1.0 - av) * 0.0);
		a += exp(-v * v * 30.0) * 0.35 * (1.0 - stripe);
	} else if (xmode == 21) {
		// Serpent: diamond scales with a bright rim on each scale, pale belly, glowing eye line near the head.
		float s1 = abs(fract(u * 22.0 + v * 1.7) - 0.5);
		float s2 = abs(fract(u * 22.0 - v * 1.7) - 0.5);
		float dm = max(s1, s2);
		float line = smoothstep(0.38, 0.48, dm);
		float body = 1.0 - smoothstep(0.78, 1.0, av);
		float belly = smoothstep(0.1, -0.7, v);
		a = body * (0.65 + 0.35 * (0.5 - dm) * 2.0);
		c = mix(col_b * (0.6 + 0.8 * (0.5 - dm)), col_a, line * 0.55);
		c = mix(c, col_a * 0.8, belly * 0.5);
		a += line * body * 0.25;
	} else if (xmode == 22) {
		// Crane: airy white feather trail with a fine bright line and drifting wisps.
		float n = nz(vec2(u * 2.2 - age * 1.1, v * 0.9 + seed));
		float n2 = nz(vec2(u * 5.0 - age * 2.0 + 0.4, v * 2.4 + seed * 2.0));
		float core = exp(-v * v * 55.0);
		float halo = pow(max(1.0 - av, 0.0), 1.6) * (0.15 + n * 0.7 + n2 * 0.25);
		a = clamp(core * 0.9 + halo, 0.0, 1.0);
		c = mix(col_b, col_a, core);
	} else if (xmode == 23) {
		// Wolf: ghostly fur streaks that flow along the ribbon.
		float l1 = nz(vec2(u * 2.0 - age * 3.2, v * 5.5 + seed));
		float l2 = nz(vec2(u * 4.5 - age * 5.0 + 0.3, v * 11.0 + seed * 2.0));
		float shape = pow(max(1.0 - av, 0.0), 1.2);
		float fur = smoothstep(0.35, 0.8, l1 * 0.65 + l2 * 0.45);
		a = clamp(shape * (0.15 + fur * 0.95), 0.0, 1.0);
		c = mix(col_c, col_b, shape * fur);
		c = mix(c, col_a, smoothstep(0.7, 1.0, shape * fur));
	} else {
		// Dragon body: the standard scale pattern plus a hot dorsal ridge and a glowing belly line.
		float n = nz(vec2(u * 3.0 - age * 1.5, v * 1.2 + seed));
		vec2 g = vec2(u * 15.0, v * 3.0);
		float row = floor(g.y + 0.5);
		vec2 cell = vec2(fract(g.x + row * 0.5) - 0.5, fract(g.y + 0.5) - 0.5);
		float d = length(cell * vec2(1.0, 1.1));
		float rim = smoothstep(0.26, 0.5, d);
		float body = 1.0 - smoothstep(0.8, 1.0, av);
		float belly = smoothstep(0.5, -0.3, v);
		float ridge = exp(-pow((v - 0.78) * 7.0, 2.0));
		vec3 sc = mix(col_b, col_a, belly * 0.55);
		c = mix(sc * (0.55 + 0.45 * (1.0 - d)), col_a, rim * 0.5);
		c = mix(c, col_a, ridge * 0.8);
		float wisp = n * smoothstep(0.7, 1.0, av);
		a = max(body * 0.95, wisp * 0.55);
		c = mix(c, col_c, wisp * 0.6);
	}
	return vec4(c * intensity, clamp(a * ends, 0.0, 1.0));
}

void fragment() {
	vec4 r = xmode == 0 ? ribbon_color() : beast_color();
	ALBEDO = r.rgb * r.a;
	ALPHA = 1.0;
}
