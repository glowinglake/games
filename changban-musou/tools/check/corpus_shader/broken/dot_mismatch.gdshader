shader_type spatial;
void fragment() {
	float d = dot(vec3(1.0), vec2(1.0)); // EXPECT: error function-args
	ALBEDO = vec3(d);
}
