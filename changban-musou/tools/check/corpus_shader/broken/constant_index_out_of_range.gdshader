shader_type spatial;
void fragment() {
	float a[3];
	float b = a[3]; // EXPECT: error array
	ALBEDO = vec3(b);
}
