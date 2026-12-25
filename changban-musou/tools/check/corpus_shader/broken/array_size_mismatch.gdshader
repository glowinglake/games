shader_type spatial;
void fragment() {
	float a[2] = float[2](1.0, 2.0, 3.0); // EXPECT: error array
	ALBEDO = vec3(a[0]);
}
