shader_type spatial;
float g = 1.0; // EXPECT: error const-expr
void fragment() {
	ALBEDO = vec3(g);
}
