shader_type spatial;
void fragment() {
	float f = 1.0;
	float g = f[0]; // EXPECT: error array
	ALBEDO = vec3(g);
}
