shader_type spatial;
uniform vec3 n : hint_normal; // EXPECT: error hint
void fragment() {
	ALBEDO = n;
}
