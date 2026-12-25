shader_type spatial;
void fragment() {
	bool b = !1.0; // EXPECT: error operator-types
	ALBEDO = vec3(1.0);
}
