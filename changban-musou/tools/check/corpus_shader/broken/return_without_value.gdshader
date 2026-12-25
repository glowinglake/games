shader_type spatial;
float f() {
	return; // EXPECT: error return
}
void fragment() {
	ALBEDO = vec3(f());
}
