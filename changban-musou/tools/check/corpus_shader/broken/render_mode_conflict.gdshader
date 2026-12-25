shader_type spatial;
render_mode blend_add, blend_mix; // EXPECT: error render-mode
void fragment() {
	ALBEDO = vec3(1.0);
}
