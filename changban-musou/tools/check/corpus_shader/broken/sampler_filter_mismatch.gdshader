shader_type spatial;
uniform sampler2D a : filter_nearest;
uniform sampler2D b : filter_linear;
vec4 get(sampler2D s) {
	return texture(s, vec2(0.5));
}
void fragment() {
	ALBEDO = get(a).rgb + get(b).rgb; // EXPECT: error function-args
}
