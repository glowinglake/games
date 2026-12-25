shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Glow ring on a 2 x 2 plane. The ring sits at 0.9 of the plane half size: scale the prop to radius / 0.9.
// Flat on the ground, or standing up when the prop has a tilted basis. t = life 0..1: the ring thins and fades.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float thick = 0.07;
uniform float seed = 0.0;
uniform float reverse = 0.0;   // 1: the ring shrinks (a collapse), so it stays bright until the end
uniform vec3 col_a : source_color = vec3(1.0, 1.0, 1.0);
uniform vec3 col_b : source_color = vec3(1.0, 0.6, 0.3);

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a01 = atan(p.y, p.x) * 0.15915494;
	float d = r - 0.9;
	float w = thick * mix(1.0, 0.4, clamp(t, 0.0, 1.0));
	float rz = d / w;
	float rim = exp(-rz * rz);
	float outer = exp(-max(d, 0.0) * 24.0) * step(0.0, d) * 0.45;
	float wash = smoothstep(-0.6, 0.0, d) * step(d, 0.0) * 0.3;
	float n = texture(noise, vec2(a01 * 3.0 + seed, r * 0.9 - age * 0.5)).r;
	float rag = 0.7 + n * 0.6;
	float env_out = smoothstep(0.0, 0.04, t) * pow(1.0 - clamp(t, 0.0, 1.0), 1.5);
	float env_in = smoothstep(0.0, 0.25, t) * (1.0 - smoothstep(0.9, 1.0, t));
	float env = mix(env_out, env_in, reverse);
	float lim = 1.0 - smoothstep(0.97, 1.0, r);
	float v = rim * 2.2 + outer + wash * rag;
	ALBEDO = mix(col_b, col_a, clamp(rim * 1.1, 0.0, 1.0)) * v * rag * env * intensity * lim;
	ALPHA = 1.0;
}
