shader_type spatial;
render_mode cull_disabled, shadows_disabled;
// Dirt chunks and cloth scraps. Lit by the scene lights. The color comes from the particle random value.
uniform vec3 col_a : source_color = vec3(0.12, 0.085, 0.055);
uniform vec3 col_b : source_color = vec3(0.2, 0.15, 0.09);
uniform vec3 col_c : source_color = vec3(0.07, 0.055, 0.04);
uniform float rough = 0.95;
varying float rnd;

void vertex() {
	rnd = INSTANCE_CUSTOM.z;
	if (INSTANCE_CUSTOM.x < 0.0) {
		VERTEX = vec3(0.0);
	}
}

void fragment() {
	vec3 c = rnd < 0.5 ? mix(col_a, col_b, rnd * 2.0) : mix(col_b, col_c, rnd * 2.0 - 1.0);
	ALBEDO = c * COLOR.rgb;
	ROUGHNESS = rough;
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
}
