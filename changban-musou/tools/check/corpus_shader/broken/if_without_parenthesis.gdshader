shader_type spatial;
void fragment() {
	if 1.0 > 0.0 { // EXPECT: error syntax
		ALBEDO = vec3(1.0);
	}
}
