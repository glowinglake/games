shader_type spatial;
void fragment() {
	const int a = 1 / 0; // EXPECT: error division-by-zero
	ALBEDO = vec3(float(a));
}
