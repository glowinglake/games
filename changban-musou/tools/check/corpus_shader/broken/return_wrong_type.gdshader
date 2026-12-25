shader_type spatial;
float f() {
	return vec2(1.0); // EXPECT: error return
}
void fragment() {
	ALBEDO = vec3(f());
}
