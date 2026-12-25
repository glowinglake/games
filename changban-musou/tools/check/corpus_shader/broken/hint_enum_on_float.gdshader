shader_type spatial;
uniform float e : hint_enum("a", "b"); // EXPECT: error hint
void fragment() {
	ALBEDO = vec3(e);
}
