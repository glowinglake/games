shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Impact disc on the ground (a 2 x 2 plane): a hot core, a bright front that runs outward, radial streaks, then a glow that fades.
// t = life 0..1. `run` is the part of the life used by the front.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform float run = 0.3;
uniform vec3 col_a : source_color = vec3(1.0, 1.0, 1.0);
uniform vec3 col_b : source_color = vec3(0.6, 0.8, 1.0);

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a01 = atan(p.y, p.x) * 0.15915494;
	float k = clamp(t, 0.0, 1.0);
	float go = clamp(k / max(run, 0.001), 0.0, 1.0);
	float fr = (1.0 - pow(1.0 - go, 3.0)) * 0.94;
	float ringw = mix(0.12, 0.04, k);
	float fz = (r - fr) / ringw;
	float front = exp(-fz * fz) * (1.0 - smoothstep(0.4, 1.0, k));
	float inside = smoothstep(fr + 0.02, fr - 0.35, r);
	float ra = texture(noise, vec2(a01 * 6.0 + seed, r * 0.6 - age * 0.35)).r;
	float rb = texture(noise, vec2(a01 * 15.0 + seed * 2.0, r * 1.1)).r;
	float streak = pow(clamp(ra * rb * 3.2, 0.0, 1.5), 2.0);
	float core = exp(-r * r * 16.0);
	float pool = pow(max(1.0 - r, 0.0), 2.2);
	float decay = pow(1.0 - k, 1.7);
	float attack = smoothstep(0.0, 0.03, k);
	float edge = 1.0 - smoothstep(0.86, 1.0, r);
	float v = core * 2.2 + pool * (0.45 + streak * 0.9) * inside + front * 2.0 * (0.6 + 0.6 * ra) + inside * streak * 0.35 * (1.0 - r);
	vec3 c = mix(col_b, col_a, clamp(core * 1.4 + front * 0.6, 0.0, 1.0));
	ALBEDO = c * v * decay * attack * edge * intensity;
	ALPHA = 1.0;
}
