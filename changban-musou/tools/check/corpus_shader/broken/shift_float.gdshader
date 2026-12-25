shader_type spatial;
void fragment() {
	float s = 1.0 << 2; // EXPECT: error operator-types
	ALBEDO = vec3(s);
}
