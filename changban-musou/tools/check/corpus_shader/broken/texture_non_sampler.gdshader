shader_type spatial;
void fragment() {
	vec4 c = texture(vec2(1.0), UV); // EXPECT: error function-args
	ALBEDO = c.rgb;
}
