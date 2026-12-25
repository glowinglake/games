shader_type spatial;
uniform float k = 1.0 + 2.0; // EXPECT: error const-expr
void fragment() {
	ALBEDO = vec3(k);
}
