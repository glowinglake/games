shader_type spatial;
void fragment() {
	vec3 a = vec4(1.0); // EXPECT: error type-mismatch
	ALBEDO = a;
}
