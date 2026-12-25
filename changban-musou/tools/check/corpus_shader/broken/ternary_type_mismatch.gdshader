shader_type spatial;
void fragment() {
	vec3 r = true ? vec3(1.0) : vec4(1.0); // EXPECT: error operator-types
	ALBEDO = r;
}
