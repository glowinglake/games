shader_type spatial;
void fragment() {
	float x = 0.5;
	float y = saturate(x); // EXPECT: error function-args
	ALBEDO = vec3(y);
}
