shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Nova shell: a sphere of light (unit sphere, scaled by the prop). A bright rim, a soft plasma body, no screen reads.
// fill 1 = a solid glow ball (charge orb). fill 0 = a thin hollow shell (the front of an explosion).
// t = life 0..1: fades in during `fade_in`, fades out during the last `fade_out`; the body thins out as t grows.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float fill = 0.0;
uniform float fade_in = 0.08;
uniform float fade_out = 0.55;
uniform float seed = 0.0;
uniform vec3 col_a : source_color = vec3(1.0, 0.95, 0.85);
uniform vec3 col_b : source_color = vec3(1.0, 0.55, 0.2);
varying float cam_fade;

void vertex() {
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	cam_fade = smoothstep(0.7, 3.5, distance(wp, CAMERA_POSITION_WORLD));
}

void fragment() {
	float ndv = clamp(abs(dot(normalize(NORMAL), normalize(VIEW))), 0.0, 1.0);
	float rim = 1.0 - ndv;
	float thin = pow(rim, 4.0);
	float edge = pow(rim, 1.8);
	vec2 uv = vec2(UV.x * 4.0 + seed, UV.y * 2.0);
	float n1 = texture(noise, uv + vec2(age * 0.25, -age * 0.9)).r;
	float n2 = texture(noise, uv * 2.3 + vec2(0.4 - age * 0.4, age * 0.6)).r;
	float plasma = clamp(n1 * 1.0 + n2 * 0.7 - 0.2, 0.0, 1.6);
	// A hollow shell (fill 0) keeps its body faint: seen from inside, the far side must not wash the whole screen white.
	float body = pow(ndv, 1.1) * (0.25 + plasma * 1.1) * mix(0.12, 1.0, fill);
	float env = smoothstep(0.0, fade_in, t) * (1.0 - smoothstep(1.0 - fade_out, 1.0, t));
	float solid = mix(0.3, 1.0, fill) * mix(1.0, 0.3, smoothstep(0.0, 0.6, t) * (1.0 - fill));
	float v = thin * 3.0 + edge * 1.0 * (0.4 + plasma * 0.9) + body * solid * (0.7 + 0.9 * fill) + fill * ndv * ndv * ndv * 1.6;
	float hot = clamp(thin * 1.4 + pow(ndv, 4.0) * (0.1 + fill * 1.3), 0.0, 1.0);
	vec3 c = mix(col_b, col_a, hot);
	v = 1.0 - exp(-v * 0.9);        // soft limit: overlapping layers must not burn out to flat white
	ALBEDO = c * v * intensity * env * cam_fade;
	ALPHA = 1.0;
}
