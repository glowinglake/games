shader_type spatial;
uniform sampler2D t : hint_range(0.0, 1.0); // EXPECT: error hint
void fragment() {
	ALBEDO = texture(t, UV).rgb;
}
