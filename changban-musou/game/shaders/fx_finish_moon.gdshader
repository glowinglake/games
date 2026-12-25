shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// A big moon in the sky: a pale disc with dark seas, a halo, and long rays. A camera facing quad (the prop scale is its size).
// phase 0..1: a thin crescent grows to a full moon. t = life 0..1: fades in, holds, fades out.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float phase = 1.0;
uniform float seed = 0.0;
uniform vec3 col_a : source_color = vec3(0.92, 0.95, 1.0);
uniform vec3 col_b : source_color = vec3(0.45, 0.6, 1.0);
varying float cam_fade;

void vertex() {
	vec3 center = MODEL_MATRIX[3].xyz;
	vec3 fwd = normalize(CAMERA_POSITION_WORLD - center);
	vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), fwd));
	vec3 up = cross(fwd, side);
	float sc = length(MODEL_MATRIX[0].xyz);
	vec3 wp = center + (side * VERTEX.x + up * VERTEX.y) * sc;
	cam_fade = smoothstep(2.0, 8.0, distance(center, CAMERA_POSITION_WORLD));
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
}

void fragment() {
	vec2 p = vec2(UV.x * 2.0 - 1.0, 1.0 - UV.y * 2.0);
	float r = length(p);
	float mr = 0.3;
	float disc = 1.0 - smoothstep(mr - 0.01, mr + 0.004, r);
	float ox = phase * 2.6 * mr;
	float rb = length(p - vec2(ox, ox * 0.25));
	float lit = disc * smoothstep(mr - 0.012, mr + 0.012, rb);
	float sea = texture(noise, p * 0.85 + vec2(0.31, 0.12) + seed).r;
	float pit = texture(noise, p * 3.1 + vec2(0.7, seed)).r;
	float tone = mix(0.55, 1.0, smoothstep(0.38, 0.64, sea)) * (0.88 + 0.2 * pit);
	float limb = 1.0 - 0.3 * smoothstep(0.55, 1.0, r / mr);
	float earth = disc * 0.04;
	float halo = exp(-max(r - mr, 0.0) * 7.0) * (0.25 + 0.75 * phase);
	float wide = exp(-r * r * 3.2) * 0.22 * (0.3 + phase);
	float a01 = atan(p.y, p.x) * 0.15915494;
	float ray = texture(noise, vec2(a01 * 5.0 + seed, age * 0.05)).r;
	float ray2 = texture(noise, vec2(a01 * 13.0 + seed * 2.0, 0.3)).r;
	float rays = pow(ray * (0.4 + ray2), 2.4) * exp(-max(r - mr, 0.0) * 2.8) * step(mr, r) * (0.3 + 0.7 * phase);
	float env = smoothstep(0.0, 0.22, t) * (1.0 - smoothstep(0.75, 1.0, t));
	float edge = 1.0 - smoothstep(0.85, 1.0, r);
	vec3 surf = col_a * (lit * tone * limb * 2.6 + earth);
	vec3 glow = col_b * (halo * 1.1 + wide * 1.3 + rays * 0.8);
	ALBEDO = (surf + glow) * intensity * env * edge * cam_fade;
	ALPHA = 1.0;
}
