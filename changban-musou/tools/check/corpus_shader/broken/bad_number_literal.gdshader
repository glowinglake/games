shader_type spatial;
void fragment() {
	float x = 1abc; // EXPECT: error syntax
	ALBEDO = vec3(x);
}
