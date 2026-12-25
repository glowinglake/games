shader_type spatial;
void fragment() {
	foo x = 1.0; // EXPECT: error undefined-identifier
	ALBEDO = vec3(1.0);
}
