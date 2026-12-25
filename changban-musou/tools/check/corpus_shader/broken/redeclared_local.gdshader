shader_type spatial;
void fragment() {
	float a = 1.0;
	float a = 2.0; // EXPECT: error redefinition
	ALBEDO = vec3(a);
}
