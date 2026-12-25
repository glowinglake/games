shader_type spatial;
float add(float a, float b) {
	return a + b;
}
void fragment() {
	float r = add(1.0); // EXPECT: error function-args
	ALBEDO = vec3(r);
}
