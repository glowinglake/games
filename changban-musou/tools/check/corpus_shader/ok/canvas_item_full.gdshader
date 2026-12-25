shader_type canvas_item;
render_mode blend_add, unshaded;
uniform vec4 tint : source_color = vec4(1.0);
uniform float speed = 1.0;
varying vec2 local_pos;
void vertex() {
	local_pos = VERTEX;
	VERTEX += vec2(sin(TIME * speed), 0.0);
}
void fragment() {
	vec4 c = texture(TEXTURE, UV) * tint * COLOR;
	COLOR = vec4(c.rgb, c.a * smoothstep(0.0, 1.0, UV.x) + local_pos.x * 0.0);
}
void light() {
	LIGHT = vec4(LIGHT_COLOR.rgb * COLOR.rgb, LIGHT_COLOR.a);
}
