shader_type spatial;
render_mode skip_vertex_transform;
varying vec3 world_n;
void vertex() {
	VERTEX = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	NORMAL = normalize(MODELVIEW_NORMAL_MATRIX * NORMAL);
	world_n = MODEL_NORMAL_MATRIX * NORMAL;
	UV = UV * 2.0;
	COLOR = vec4(1.0);
	POINT_SIZE = 4.0;
}
void fragment() {
	ALBEDO = world_n * 0.5 + 0.5;
}
