shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// A half sphere of energy that swells out of the ground. Use a SphereMesh of radius 1; the CPU scales it.
// Bright rim, moving cells, a hot band where it meets the ground. t goes 0 to 1.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform vec3 col_a : source_color = vec3(1.0, 0.95, 0.85);
uniform vec3 col_b : source_color = vec3(0.4, 0.7, 1.0);
varying float hy;

void vertex() {
	hy = VERTEX.y;
}

void fragment() {
	if (hy < -0.02) {
		discard;
	}
	vec3 n = normalize(NORMAL);
	float f = 1.0 - clamp(abs(dot(n, normalize(VIEW))), 0.0, 1.0);
	float rim = pow(f, 1.8);
	float band = 1.0 - smoothstep(0.0, 0.22, hy);
	float cell = texture(noise, vec2(UV.x * 4.0 + seed, UV.y * 2.0 - age * 0.5)).r;
	float cell2 = texture(noise, vec2(UV.x * 9.0, UV.y * 4.5 + age * 0.8)).r;
	float web = smoothstep(0.55, 0.62, cell * 0.6 + cell2 * 0.5) - smoothstep(0.62, 0.7, cell * 0.6 + cell2 * 0.5);
	float env = pow(1.0 - t, 1.5) * smoothstep(0.0, 0.05, t);
	float v = rim * 0.9 + band * (0.5 + rim) + web * 0.5 * (0.3 + rim) + 0.05;
	vec3 c = mix(col_b, col_a, clamp(band * 0.8 + rim * 0.5 + web * 0.5, 0.0, 1.0));
	ALBEDO = c * v * env * intensity;
	ALPHA = 1.0;
}
