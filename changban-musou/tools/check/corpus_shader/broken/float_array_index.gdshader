shader_type spatial;
void fragment() {
	float a[2];
	float b = a[1.0]; // EXPECT: error array
	ALBEDO = vec3(b);
}
