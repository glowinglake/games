shader_type spatial;
void fragment(float x) { // EXPECT: error main-function
	ALBEDO = vec3(1.0);
}
