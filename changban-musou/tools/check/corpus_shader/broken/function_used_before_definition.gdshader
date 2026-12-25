shader_type spatial;
void fragment() {
	ALBEDO = vec3(later()); // EXPECT: error function-args
}
float later() {
	return 1.0;
}
