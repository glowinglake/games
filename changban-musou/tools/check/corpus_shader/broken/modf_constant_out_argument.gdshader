shader_type spatial;
void fragment() {
	float f = modf(1.5, 2.0); // EXPECT: error function-args
	ALBEDO = vec3(f);
}
