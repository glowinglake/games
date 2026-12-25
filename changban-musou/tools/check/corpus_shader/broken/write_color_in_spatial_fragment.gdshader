shader_type spatial;
void fragment() {
	COLOR.rgb *= 0.5; // EXPECT: error assign-readonly
	ALBEDO = vec3(1.0);
}
