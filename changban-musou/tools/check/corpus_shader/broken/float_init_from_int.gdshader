shader_type spatial;
void fragment() {
	float x = 1; // EXPECT: error type-mismatch
	ALBEDO = vec3(x);
}
