shader_type spatial;
void fragment() {
	vec3 r = mix(vec3(0.0), vec3(1.0)); // EXPECT: error function-args
	ALBEDO = r;
}
