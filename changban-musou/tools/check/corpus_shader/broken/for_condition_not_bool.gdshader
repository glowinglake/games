shader_type spatial;
void fragment() {
	float s = 0.0;
	for (int i = 0; i; i++) { // EXPECT: error condition
		s += 1.0;
	}
	ALBEDO = vec3(s);
}
