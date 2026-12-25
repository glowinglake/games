shader_type spatial;
// Heat haze above a fire: refracts the screen behind it.
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
uniform sampler2D screen : hint_screen_texture, filter_linear_mipmap, repeat_disable;
uniform float strength = 0.014;
// 0: the quad width ignores the node scale (camp fire look); 1: the width follows the node scale (fire_at)
uniform float scale_x = 0.0;

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}
float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash12(i), hash12(i + vec2(1, 0)), f.x), mix(hash12(i + vec2(0, 1)), hash12(i + vec2(1, 1)), f.x), f.y);
}
void vertex() {
	float sx = mix(1.0, length(MODEL_MATRIX[0].xyz), scale_x);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0] * sx, MODEL_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
}
void fragment() {
	vec2 uv = UV;
	float h = 1.0 - uv.y;
	float mask = smoothstep(0.5, 0.0, abs(uv.x - 0.5)) * smoothstep(0.0, 0.25, h) * smoothstep(1.0, 0.4, h);
	vec2 p = vec2(uv.x * 4.0, h * 5.0 - TIME * 1.6);
	vec2 d = vec2(vnoise(p) - 0.5, vnoise(p + 11.3) - 0.5) * strength * mask;
	ALBEDO = textureLod(screen, SCREEN_UV + d, 0.0).rgb;
	ALPHA = clamp(mask * 4.0, 0.0, 1.0);
}
