shader_type spatial;
uniform vec4 col : hint_color; // EXPECT: error hint
void fragment() {
	ALBEDO = col.rgb;
}
