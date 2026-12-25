shader_type spatial;
void fragment() {
	float x = 2.0;
	float y = x * 2; // EXPECT: error operator-types
	ALBEDO = vec3(y);
}
