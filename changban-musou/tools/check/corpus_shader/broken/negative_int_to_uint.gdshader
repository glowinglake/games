shader_type spatial;
void fragment() {
	uint u = -1; // EXPECT: error type-mismatch
	ALBEDO = vec3(1.0);
}
