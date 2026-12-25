shader_type spatial;
uniform float k = 1.0;
void fragment() {
	const float c = k; // EXPECT: error const-expr
	ALBEDO = vec3(c);
}
