shader_type spatial;
void fragment() {
	sampler2D s; // EXPECT: error syntax
	ALBEDO = vec3(1.0);
}
