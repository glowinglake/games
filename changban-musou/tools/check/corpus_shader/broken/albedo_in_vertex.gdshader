shader_type spatial;
void vertex() {
	ALBEDO = vec3(1.0); // EXPECT: error wrong-stage
}
