shader_type spatial;
void fragment() {
	const float c = 1.0;
	c = 2.0; // EXPECT: error assign-readonly
	ALBEDO = vec3(c);
}
