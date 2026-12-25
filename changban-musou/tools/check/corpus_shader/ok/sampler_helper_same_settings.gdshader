shader_type spatial;
uniform sampler2D a : filter_nearest, repeat_enable;
uniform sampler2D b : filter_nearest, repeat_enable;
vec4 fetch(sampler2D s, vec2 uv) {
	return texture(s, uv);
}
vec4 twice(sampler2D s, vec2 uv) {
	return fetch(s, uv) + fetch(s, uv + 0.1);
}
void fragment() {
	ALBEDO = fetch(a, UV).rgb + twice(b, UV).rgb;
}
