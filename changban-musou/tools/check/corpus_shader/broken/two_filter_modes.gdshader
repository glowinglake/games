shader_type spatial;
uniform sampler2D t : filter_nearest, filter_linear; // EXPECT: error hint
void fragment() {
	ALBEDO = texture(t, UV).rgb;
}
