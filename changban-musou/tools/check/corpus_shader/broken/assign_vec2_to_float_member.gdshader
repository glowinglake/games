shader_type spatial;
void fragment() {
	vec3 v = vec3(0.0);
	v.x = vec2(1.0); // EXPECT: error operator-types
	ALBEDO = v;
}
