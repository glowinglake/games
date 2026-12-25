shader_type spatial;
float f(float x) {
	return f(x); // EXPECT: error recursion
}
void fragment() {
	ALBEDO = vec3(f(1.0));
}
