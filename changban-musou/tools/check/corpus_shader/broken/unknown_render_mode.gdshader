shader_type spatial;
render_mode flurb; // EXPECT: error render-mode
void fragment() {
	ALBEDO = vec3(1.0);
}
