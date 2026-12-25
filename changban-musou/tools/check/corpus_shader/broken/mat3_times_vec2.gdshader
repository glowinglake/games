shader_type spatial;
void fragment() {
	vec3 r = mat3(1.0) * vec2(1.0); // EXPECT: error operator-types
	ALBEDO = r;
}
