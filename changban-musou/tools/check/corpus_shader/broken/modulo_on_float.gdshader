shader_type spatial;
void fragment() {
	float m = 5.0 % 2.0; // EXPECT: error operator-types
	ALBEDO = vec3(m);
}
