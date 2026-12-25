shader_type spatial;
float f(float a, vec3 b) {
	return a + b.x;
}
void fragment() {
	float r = f(1.0, vec2(1.0)); // EXPECT: error function-args
	ALBEDO = vec3(r);
}
