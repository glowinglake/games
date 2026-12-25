shader_type spatial;
render_mode blend_add, depth_draw_never, depth_test_disabled, cull_disabled, unshaded, shadows_disabled, ambient_light_disabled, fog_disabled, vertex_lighting, world_vertex_coords;
void fragment() {
	ALBEDO = vec3(1.0);
}
