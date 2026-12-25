shader_type canvas_item;
uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap;
uniform float strength : hint_range(0.0, 0.1) = 0.01;
void fragment() {
	vec2 offset = vec2(sin(TIME + UV.y * 10.0), 0.0) * strength;
	vec4 scr = textureLod(screen_tex, SCREEN_UV + offset, 0.0);
	COLOR = vec4(scr.rgb, 1.0) * COLOR;
}
