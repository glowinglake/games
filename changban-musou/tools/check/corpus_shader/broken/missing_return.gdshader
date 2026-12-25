shader_type spatial;
float f(float a) {
	a += 1.0;
} // EXPECT: error return
void fragment() {
	ALBEDO = vec3(f(1.0));
}
