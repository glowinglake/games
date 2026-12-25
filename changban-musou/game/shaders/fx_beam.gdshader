shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Sky beam: a tall column of light. The mesh is a unit tube (radius 1, height 1, base on the ground), scaled by the prop.
// t = life 0..1. The front falls from the top during the first `rev` of the life, the beam holds, then it thins and fades during the last `out_t`.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float rev = 0.1;
uniform float out_t = 0.35;
uniform float flare = 0.8;
uniform float intensity = 1.0;
uniform vec3 col_a : source_color = vec3(1.0, 1.0, 1.0);
uniform vec3 col_b : source_color = vec3(0.6, 0.8, 1.0);
varying float vh;
varying float cam_fade;

void vertex() {
	vh = UV.y;
	float grow = smoothstep(0.0, rev * 1.8, t);
	float thin = 1.0 - smoothstep(1.0 - out_t, 1.0, t);
	float w = mix(0.28, 1.0, grow) * mix(0.1, 1.0, sqrt(thin));
	w *= 1.0 + flare * pow(1.0 - UV.y, 7.0);
	VERTEX.xz *= w;
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	cam_fade = smoothstep(0.8, 4.0, distance(wp, CAMERA_POSITION_WORLD));
}

void fragment() {
	float ndv = abs(dot(normalize(NORMAL), normalize(VIEW)));
	float x = sqrt(max(1.0 - ndv * ndv, 0.0));
	float down = clamp(t / max(rev, 0.001), 0.0, 1.0);
	float front_y = (1.0 - down) * 1.05 - 0.05;
	float vis = smoothstep(front_y - 0.002, front_y + 0.05, vh);
	float u = UV.x;
	float n1 = texture(noise, vec2(u * 5.0, vh * 1.5 - age * 1.7)).r;
	float n2 = texture(noise, vec2(u * 11.0 + 0.37, vh * 3.0 - age * 3.4)).r;
	float streak = 0.55 + 0.95 * n1 * (0.4 + n2);
	float helix = pow(0.5 + 0.5 * sin(u * 6.2831853 * 2.0 + vh * 24.0 - age * 13.0), 5.0);
	float core = exp(-x * x * 34.0);
	float body = pow(max(1.0 - x * x, 0.0), 1.1) * 0.75;
	float skirt = smoothstep(1.0, 0.78, x);
	float tops = smoothstep(1.0, 0.8, vh);
	float lz = (vh - front_y) * 12.0;
	float lead = exp(-lz * lz) * (1.0 - smoothstep(0.85, 1.0, down));
	float base_glow = exp(-vh * 8.0);
	float pulse = 0.9 + 0.1 * sin(age * 36.0);
	float env = smoothstep(0.0, 0.03, t) * (1.0 - smoothstep(1.0 - out_t * 0.5, 1.0, t));
	float v = (core * 1.2 + body * (streak + helix * 0.45) + base_glow * (body + core * 0.8) + lead * 1.4) * skirt * tops * vis * pulse;
	vec3 c = mix(col_b, col_a, clamp(core * 1.3 + lead, 0.0, 1.0));
	ALBEDO = c * v * intensity * env * cam_fade;
	ALPHA = 1.0;
}
