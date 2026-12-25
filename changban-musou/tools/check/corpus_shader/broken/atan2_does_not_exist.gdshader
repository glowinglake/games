shader_type spatial;
void fragment() {
	float a = atan2(1.0, 2.0); // EXPECT: error function-args
	ALBEDO = vec3(a);
}
