shader_type spatial;
void fragment() {
	float c = clamp(1.0, 2.0, 3.0, 4.0, 5.0); // EXPECT: error function-args
	ALBEDO = vec3(c);
}
