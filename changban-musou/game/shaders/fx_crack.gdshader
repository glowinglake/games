shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;
// Ground crack decal. Dark fissures with glowing seams that cool down.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float age = 0.0;
uniform float life = 6.0;
uniform float seed = 0.0;
uniform float grow_t = 0.0;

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
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	if (r > 1.0) {
		discard;
	}
	float ang = atan(p.y, p.x);
	vec2 w1 = texture(noise, p * 0.9 + seed).rg;
	vec2 w2 = texture(noise, p * 2.3 + seed * 1.7).rg;
	vec2 q = p + (w1 - 0.5) * 0.35 + (w2 - 0.5) * 0.08;
	float reach = smoothstep(grow_t - 0.25, grow_t, 1.0 - r);
	float cell = 1.0 - smoothstep(0.0, 0.07 + r * 0.05, edge_dist(q * 3.2));
	float fine = 1.0 - smoothstep(0.0, 0.05, edge_dist(q * 8.0 + 3.0));
	float cut = smoothstep(0.78, 0.2, r + (w1.x - 0.5) * 0.5);
	float main_a = abs(sin(ang * 5.0 + (w1.y - 0.5) * 5.0 + seed * 6.0));
	float main_f = (1.0 - smoothstep(0.0, 0.06 + r * 0.1, main_a)) * smoothstep(1.0, 0.1, r + (w2.x - 0.5) * 0.5);
	float crack = clamp(max(cell * cut, main_f) + fine * cut * cut * 0.8 * (1.0 - r), 0.0, 1.0);
	crack *= reach;
	float heat = exp(-age * 0.85) * (0.4 + 0.6 * (1.0 - r));
	float core = pow(crack, 2.5);
	float scorch = smoothstep(0.55, 0.0, r + (w1.x - 0.5) * 0.4) * 0.45;
	float fadeout = 1.0 - smoothstep(life - 2.0, life, age);
	float fadein = smoothstep(0.0, 0.05, age);
	vec3 glow = mix(vec3(0.9, 0.12, 0.02), vec3(3.2, 1.3, 0.3), heat) * heat * 1.6;
	vec3 dark = vec3(0.012, 0.009, 0.008);
	ALBEDO = mix(dark, glow, core * heat);
	ALPHA = clamp(crack * 0.92 + scorch * smoothstep(0.0, 0.1, age) * 0.7, 0.0, 1.0) * fadeout * fadein;
}
