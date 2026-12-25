shader_type spatial;
void fragment() {
	int i = TIME; // EXPECT: error type-mismatch
	ALBEDO = vec3(float(i));
}
