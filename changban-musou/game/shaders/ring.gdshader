shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Flat shock ring on the ground. t goes 0 to 1.
uniform float t = 1.0;
uniform vec3 col : source_color = vec3(1.7, 0.9, 0.4);
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a = atan(p.y, p.x) * 0.4774648;
	float n = texture(noise, vec2(a, r * 0.6 - t * 0.5)).r;
	float front = smoothstep(0.78, 0.955, r) * (1.0 - smoothstep(0.955, 1.0, r));
	float wash = smoothstep(0.2, 0.9, r) * (1.0 - smoothstep(0.9, 0.97, r)) * 0.22;
	float rag = 0.35 + 1.1 * n;
	float env = pow(1.0 - t, 1.7);
	ALBEDO = col * (front * front * 1.6 + front * 0.35 + wash * 0.8) * rag * env;
	ALPHA = 1.0;
}
