shader_type spatial;
void fragment() {
	UV = vec2(0.0); // EXPECT: error assign-readonly
	ALBEDO = vec3(1.0);
}
