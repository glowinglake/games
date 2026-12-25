shader_type spatial;
void fragment() {
	lowp bool b = true; // EXPECT: error precision
	ALBEDO = vec3(1.0);
}
