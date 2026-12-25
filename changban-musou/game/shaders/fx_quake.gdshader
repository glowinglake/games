shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Cracks in the ground (a PlaneMesh of 2 x 2 m, scaled by the CPU). Dark fissures with seams of glow that cool down.
// Mode 0: cracks spread from the center (quake). Mode 1: one fissure runs along local +Z (UV.y 0 to 1) and branches.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int mode = 0;
uniform float age = 0.0;
uniform float life = 4.0;
uniform float seed = 0.0;
uniform float run_time = 0.35;    // seconds the cracks need to reach their full size
uniform float glow = 1.0;
uniform vec2 dims = vec2(1.0, 1.0);   // mode 1: width and length in metres (keeps the branches round)
uniform vec3 col_a : source_color = vec3(1.0, 0.85, 0.5);    // hot seam
uniform vec3 col_b : source_color = vec3(0.9, 0.25, 0.05);   // cool seam

vec2 hash2(vec2 p) {
	p = vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)));
	return fract(sin(p) * 43758.5453);
}
float edge_dist(vec2 x) {
	vec2 n = floor(x);
	vec2 f = fract(x);
	float d1 = 8.0;
	float d2 = 8.0;
	for (int j = -1; j <= 1; j++) {
		for (int i = -1; i <= 1; i++) {
			vec2 g = vec2(float(i), float(j));
			vec2 o = hash2(n + g + seed);
			vec2 r = g + o - f;
			float d = dot(r, r);
			if (d < d1) {
				d2 = d1;
				d1 = d;
			} else if (d < d2) {
				d2 = d;
			}
		}
	}
	return sqrt(d2) - sqrt(d1);
}

void fragment() {
	float gro = clamp(age / run_time, 0.0, 1.0);
	gro = 1.0 - pow(1.0 - gro, 2.0);
	float crack = 0.0;
	float seam = 0.0;
	float dist = 0.0;     // 0 at the start of the crack, 1 at the far end
	float scorch = 0.0;
	float gm = 0.0;       // where the seam glows
	if (mode == 0) {
		vec2 p = UV * 2.0 - 1.0;
		float r = length(p);
		if (r > 1.0) {
			discard;
		}
		float ang = atan(p.y, p.x);
		vec2 w1 = texture(noise, p * 0.9 + seed).rg;
		vec2 w2 = texture(noise, p * 2.3 + seed * 1.7).rg;
		vec2 q = p + (w1 - 0.5) * 0.35 + (w2 - 0.5) * 0.08;
		float reach = 1.0 - smoothstep(gro * 1.1 - 0.25, gro * 1.1, r);
		float cell = 1.0 - smoothstep(0.0, 0.07 + r * 0.05, edge_dist(q * 3.2));
		float fine = 1.0 - smoothstep(0.0, 0.05, edge_dist(q * 8.0 + 3.0));
		float cut = smoothstep(0.78, 0.2, r + (w1.x - 0.5) * 0.5);
		float main_a = abs(sin(ang * 5.0 + (w1.y - 0.5) * 5.0 + seed * 6.0));
		float main_f = (1.0 - smoothstep(0.0, 0.06 + r * 0.1, main_a)) * smoothstep(1.0, 0.1, r + (w2.x - 0.5) * 0.5);
		crack = clamp(max(cell * cut, main_f) + fine * cut * cut * 0.8 * (1.0 - r), 0.0, 1.0) * reach;
		dist = r;
		gm = pow(crack, 2.2);
		scorch = smoothstep(0.55, 0.0, r + (w1.x - 0.5) * 0.4) * 0.4;
	} else {
		float y = UV.y;
		float x = (UV.x - 0.5) * dims.x;     // metres from the axis
		float wob = (texture(noise, vec2(y * dims.y * 0.12 + seed, 0.3)).r - 0.5) * 0.9 * dims.x * 0.3;
		float d = abs(x - wob);
		float wm = mix(0.22, 0.05, pow(y, 0.7)) * (0.7 + 0.6 * texture(noise, vec2(y * dims.y * 0.35, 0.7 + seed)).r);
		float main_c = 1.0 - smoothstep(wm * 0.4, wm, d);
		vec2 q = vec2(x, y * dims.y) * 0.9 + (texture(noise, vec2(x * 0.15, y * dims.y * 0.06 + seed)).rg - 0.5) * 0.7;
		float br = 1.0 - smoothstep(0.0, 0.09, edge_dist(q * 0.9));
		float side = smoothstep(dims.x * 0.55, 0.15, d + y * 0.6) * smoothstep(wm * 0.8, wm * 1.6, d);
		crack = clamp(max(main_c, br * side * 0.9), 0.0, 1.0);
		gm = max(1.0 - smoothstep(0.0, wm * 0.45, d), br * side * 0.7);
		float reveal = smoothstep(gro * 1.1 - 0.12, gro * 1.1, y);
		crack *= 1.0 - reveal;
		gm *= 1.0 - reveal;
		dist = y;
		scorch = (1.0 - smoothstep(wm * 1.5, wm * 4.5, d)) * 0.35 * (1.0 - reveal);
		crack *= 1.0 - smoothstep(0.9, 1.0, y);
		gm *= 1.0 - smoothstep(0.85, 1.0, y);
	}
	float since = max(age - dist * run_time, 0.0);
	float heat = exp(-since * 0.9) * glow;
	float fadeout = 1.0 - smoothstep(life - 1.5, life, age);
	float fadein = smoothstep(0.0, 0.05, age);
	vec3 hot = mix(col_b, col_a, clamp(heat * 1.2, 0.0, 1.0)) * heat * 2.0;
	vec3 dark = vec3(0.012, 0.009, 0.008);
	ALBEDO = mix(dark, hot, clamp(gm * heat * 1.4, 0.0, 1.0));
	ALPHA = clamp(crack * 0.92 + scorch * smoothstep(0.0, 0.1, age) * 0.8, 0.0, 1.0) * fadeout * fadein;
}
