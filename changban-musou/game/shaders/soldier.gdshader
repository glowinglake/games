shader_type spatial;
// Moves limbs in the vertex stage, so one draw call shows the whole army.
// INSTANCE_CUSTOM = state, phase or timer, seed, hit flash. UV2.x = body part.
varying float v_flash;
varying float v_seed;
varying float v_fade;
varying vec3 v_obj;
varying vec3 v_world;
uniform vec3 hero_pos;

mat3 rx(float a) {
	float c = cos(a), s = sin(a);
	return mat3(vec3(1.0, 0.0, 0.0), vec3(0.0, c, s), vec3(0.0, -s, c));
}

void vertex() {
	int st = int(INSTANCE_CUSTOM.x + 0.5);
	float t = INSTANCE_CUSTOM.y;
	v_seed = INSTANCE_CUSTOM.z;
	v_flash = INSTANCE_CUSTOM.w;
	v_fade = st == 10 ? smoothstep(1.4, 2.2, t) : 0.0;
	v_obj = VERTEX;
	int part = int(UV2.x + 0.5);
	float amp = st == 1 ? 0.22 : (st == 0 ? 0.55 : (st == 2 ? 0.8 : 0.0));
	float swing = sin(t) * amp;
	float ang = 0.0;
	vec3 piv = vec3(0.0);
	vec3 move = vec3(0.0);
	float lean = 0.0;
	if (st == 3) { float k = smoothstep(0.0, 0.35, t); lean = -0.18 * k; move.z = -0.32 * k; ang = -0.25 * k; }
	if (st == 4) { float k = smoothstep(0.0, 0.08, t); lean = 0.28 * k; move.z = 0.62 * k; ang = -0.1; }
	if (st == 5) { float k = 1.0 - smoothstep(0.0, 0.5, t); lean = 0.28 * k; move.z = 0.62 * k; }
	bool loose = st >= 6 && st <= 8;
	if (part == 1) { piv = vec3(0.22, 1.42, 0.0); ang = loose ? -1.6 + sin(t * 9.0 + v_seed * 6.0) * 0.4 : ang * 0.6 - swing * 0.35; }
	else if (part == 2) { piv = vec3(-0.22, 1.42, 0.0); ang = loose ? -1.1 + sin(t * 8.0) * 0.4 : ang + swing * 0.18; }
	else if (part == 3) { piv = vec3(0.1, 0.92, 0.0); ang = loose ? -0.5 : swing + (st == 4 ? -0.6 : 0.0); move = vec3(0.0); }
	else if (part == 4) { piv = vec3(-0.1, 0.92, 0.0); ang = loose ? 0.35 : -swing + (st == 4 ? 0.5 : 0.0); move = vec3(0.0); }
	else { move *= 0.0; }
	mat3 r = rx(ang);
	VERTEX = r * (VERTEX - piv) + piv + move;
	NORMAL = r * NORMAL;
	if (part < 3) {
		mat3 l = rx(lean);
		vec3 hip = vec3(0.0, 0.92, 0.0);
		VERTEX = l * (VERTEX - hip) + hip;
		NORMAL = l * NORMAL;
	}
	if (st <= 2) VERTEX.y += abs(cos(t)) * amp * 0.06;
	v_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float hash(vec3 p) { return fract(sin(dot(floor(p * 60.0), vec3(12.99, 78.23, 37.72))) * 43758.5); }

void fragment() {
	if (hash(v_obj) < v_fade) discard;
	// Dissolve soldiers that stand between the camera and the hero. Shadows stay whole.
	if (!IN_SHADOW_PASS) {
		vec3 seg = hero_pos - CAMERA_POSITION_WORLD;
		float len = length(seg);
		float along = dot(v_world - CAMERA_POSITION_WORLD, seg / len);
		float side = length(v_world - CAMERA_POSITION_WORLD - seg / len * along);
		float open = (1.0 - smoothstep(0.55, 1.15, side)) * (1.0 - smoothstep(len - 1.1, len - 0.6, along));
		open = max(open, 1.0 - smoothstep(1.2, 2.2, along));
		float dither = fract(52.9829189 * fract(dot(floor(FRAGCOORD.xy), vec2(0.06711056, 0.00583715))));
		if (dither < open * 0.93) discard;
	}
	ALBEDO = COLOR.rgb * mix(0.7, 1.25, v_seed);
	METALLIC = UV.x;
	ROUGHNESS = UV.y;
	EMISSION = vec3(1.0, 0.55, 0.25) * v_flash * v_flash * 0.16;
}
