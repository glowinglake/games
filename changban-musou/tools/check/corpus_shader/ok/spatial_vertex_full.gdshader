shader_type spatial;
render_mode cull_disabled, depth_draw_always;
uniform float amplitude = 0.2;
uniform vec3 wind_dir = vec3(1.0, 0.0, 0.0);
void vertex() {
	float sway = sin(TIME + VERTEX.y) * amplitude * clamp(VERTEX.y, 0.0, 1.0);
	vec3 world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX += (inverse(MODEL_MATRIX) * vec4(wind_dir * sway, 0.0)).xyz;
	NORMAL = normalize(NORMAL + vec3(0.0, sway * 0.0, 0.0) + world_pos * 0.0);
	TANGENT = normalize(TANGENT);
	BINORMAL = cross(NORMAL, TANGENT);
	UV2 = UV;
}
void fragment() {
	ALBEDO = vec3(0.2, 0.6, 0.2);
	ROUGHNESS = 0.9;
	SPECULAR = 0.1;
	METALLIC = 0.0;
	RIM = 0.2;
	AO = 1.0;
	EMISSION = vec3(0.0);
	NORMAL = normalize(NORMAL);
	ALPHA_SCISSOR_THRESHOLD = 0.5;
}
