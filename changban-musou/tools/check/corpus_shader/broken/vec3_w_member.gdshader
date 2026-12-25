shader_type spatial;
void fragment() {
	vec3 v = vec3(1.0);
	float w = v.w; // EXPECT: error member
	ALBEDO = vec3(w);
}
