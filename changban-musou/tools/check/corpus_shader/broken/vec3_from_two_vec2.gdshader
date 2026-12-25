shader_type spatial;
void fragment() {
	vec3 v = vec3(vec2(1.0), vec2(2.0)); // EXPECT: error function-args
	ALBEDO = v;
}
