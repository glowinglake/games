shader_type spatial;
uniform vec3 c : hint_range(0, 1); // EXPECT: error hint
void fragment() {
	ALBEDO = c;
}
