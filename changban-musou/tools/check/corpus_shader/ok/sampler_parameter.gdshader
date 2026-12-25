shader_type spatial;
uniform sampler2D tex;
vec4 sample_it(sampler2D s, vec2 uv) {
	return texture(s, uv);
}
void fragment() {
	ALBEDO = sample_it(tex, UV).rgb;
}
