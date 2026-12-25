shader_type spatial;
void fragment() {
	float x = 1.0
	float y = 2.0; // EXPECT: error syntax
	ALBEDO = vec3(x + y);
}
