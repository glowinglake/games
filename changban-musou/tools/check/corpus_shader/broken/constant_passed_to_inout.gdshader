shader_type spatial;
void bump(inout float x) {
	x += 1.0;
}
void fragment() {
	bump(1.0); // EXPECT: error function-args
	ALBEDO = vec3(1.0);
}
