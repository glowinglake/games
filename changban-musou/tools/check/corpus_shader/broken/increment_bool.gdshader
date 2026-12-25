shader_type spatial;
void fragment() {
	bool b = true;
	b++; // EXPECT: error operator-types
	ALBEDO = vec3(1.0);
}
