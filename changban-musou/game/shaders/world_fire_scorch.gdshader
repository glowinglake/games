shader_type spatial;
// Burnt ground under a fire (WorldFx.start_fire): an irregular disc that MULTIPLIES the ground (never adds light, no emission), so a wet
// ground cannot turn it white. `ash` blends the scorch into black ash that stays after the fire. UV 0..1 over a square quad lying on the
// ground. grow 0..1 = how much of the disc is burnt, alpha = strength of the darkening.
// use_custom = 1: grow, seed, ash, alpha come from the MultiMesh custom data (x, y, z, w): many cells in one draw call.
render_mode unshaded, blend_mul, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

uniform float grow = 1.0;
uniform float ash = 0.0;
uniform float alpha = 0.85;
uniform float seed = 0.0;
uniform float use_custom = 0.0;
uniform float fade_start = 110.0;   // metres: the darkening fades out with distance because fog is off in this mode
uniform float fade_end = 240.0;

varying vec4 v_c;

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}
float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash12(i), hash12(i + vec2(1, 0)), f.x), mix(hash12(i + vec2(0, 1)), hash12(i + vec2(1, 1)), f.x), f.y);
}

void vertex() {
	v_c = mix(vec4(grow, seed, ash, alpha), INSTANCE_CUSTOM, use_custom);
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float sd = v_c.y;
	float n = vnoise(p * 3.1 + sd) * 0.6 + vnoise(p * 7.3 + sd * 2.0) * 0.4;
	float edge = v_c.x * (0.7 + 0.3 * n);
	float body = 1.0 - smoothstep(edge - 0.2, edge, r);
	float cracks = smoothstep(0.55, 0.8, vnoise(p * 11.0 + sd * 3.0));
	// multipliers of the ground colour: charred brown-black with lighter cracks, then near-black ash with a faint grey grain
	vec3 burnt = mix(vec3(0.055, 0.045, 0.038), vec3(0.16, 0.13, 0.10), n) + vec3(0.05, 0.04, 0.03) * cracks;
	vec3 ashc = mix(vec3(0.018, 0.018, 0.02), vec3(0.055, 0.055, 0.06), vnoise(p * 14.0 + sd) * 0.6);
	vec3 tint = mix(burnt, ashc, clamp(v_c.z, 0.0, 1.0));
	float far_k = 1.0 - smoothstep(fade_start, fade_end, length(VERTEX));
	float cover = clamp(body * v_c.w * far_k, 0.0, 1.0);
	ALBEDO = mix(vec3(1.0), tint, cover);
	ALPHA = 1.0;
}
