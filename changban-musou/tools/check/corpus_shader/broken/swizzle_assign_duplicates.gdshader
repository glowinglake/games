shader_type spatial;
void fragment() {
	vec2 v = vec2(0.0);
	v.xx = vec2(1.0); // EXPECT: error assign-readonly
	ALBEDO = vec3(v, 0.0);
}
