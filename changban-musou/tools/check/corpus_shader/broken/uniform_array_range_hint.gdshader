shader_type spatial;
uniform float a[2] : hint_range(0.0, 1.0); // EXPECT: error hint
void fragment() {
	ALBEDO = vec3(a[0]);
}
