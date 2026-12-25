shader_type spatial;
void fragment() {
	mat2 m = mat2(1.0);
	float f = m[2].x; // EXPECT: error array
	ALBEDO = vec3(f);
}
