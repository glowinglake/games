shader_type spatial;
void fragment() {
	if (1.0) { // EXPECT: error condition
		ALBEDO = vec3(1.0);
	}
}
