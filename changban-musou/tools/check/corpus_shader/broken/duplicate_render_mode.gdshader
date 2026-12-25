shader_type spatial;
render_mode unshaded, cull_disabled, unshaded; // EXPECT: error render-mode
void fragment() {
	ALBEDO = vec3(1.0);
}
