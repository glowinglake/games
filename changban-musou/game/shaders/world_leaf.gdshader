shader_type spatial;
// Falling leaves for WorldWeather: a small leaf mesh (UV.x along the leaf) that tumbles about a random axis.
// Red, gold and brown come from the particle colour (color_initial_ramp); alpha over life fades them in and out.
// The per-particle random value comes from the particle scale (random between scale_min and scale_max, constant over life).
render_mode cull_disabled, diffuse_burley, depth_draw_opaque;

uniform float tumble = 1.0;
uniform float fade = 1.0;
uniform vec4 range = vec4(0.6, 2.0, 18.0, 26.0);   // near fade in (start, end), far fade out (start, end)

varying float v_a;

float hash11(float n) {
	return fract(sin(n * 127.1 + 11.3) * 43758.5453);
}

mat3 rot_axis(vec3 ax, float a) {
	float c = cos(a);
	float s = sin(a);
	float t = 1.0 - c;
	return mat3(
		vec3(t * ax.x * ax.x + c, t * ax.x * ax.y + s * ax.z, t * ax.x * ax.z - s * ax.y),
		vec3(t * ax.x * ax.y - s * ax.z, t * ax.y * ax.y + c, t * ax.y * ax.z + s * ax.x),
		vec3(t * ax.x * ax.z + s * ax.y, t * ax.y * ax.z - s * ax.x, t * ax.z * ax.z + c));
}

void vertex() {
	vec3 center = MODEL_MATRIX[3].xyz;
	float sz = length(MODEL_MATRIX[0].xyz);
	float r0 = fract(sz * 311.3);
	float r1 = hash11(r0 * 91.7 + 1.0);
	float r2 = hash11(r0 * 57.3 + 4.0);
	float d = distance(center, CAMERA_POSITION_WORLD);
	v_a = smoothstep(range.x, range.y, d) * (1.0 - smoothstep(range.z, range.w, d)) * fade;
	vec3 ax = normalize(vec3(r0 - 0.5, 0.35 + 0.4 * r1, r2 - 0.5) + vec3(0.0001, 0.0, 0.0001));
	float a = TIME * (1.5 + 3.0 * r1) * tumble + r2 * 6.2831853;
	mat3 R = rot_axis(ax, a);
	VERTEX = R * VERTEX;
	NORMAL = R * NORMAL;
}

void fragment() {
	float vein = 1.0 - 0.3 * smoothstep(0.06, 0.0, abs(UV.y - 0.5));
	float edge = smoothstep(0.0, 0.08, UV.x) * smoothstep(1.0, 0.9, UV.x);
	ALBEDO = COLOR.rgb * vein * (0.75 + 0.25 * edge);
	ROUGHNESS = 0.75;
	BACKLIGHT = COLOR.rgb * 0.35;
	ALPHA = clamp(COLOR.a * v_a, 0.0, 1.0);
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
}
