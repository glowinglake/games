shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Musou ground seal. Rings and ticks turn under the hero.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float intensity = 0.0;
uniform vec3 col : source_color = vec3(2.6, 1.5, 0.45);
void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a = atan(p.y, p.x);
	float ring1 = smoothstep(0.03, 0.0, abs(r - 0.92));
	float ring2 = smoothstep(0.02, 0.0, abs(r - 0.62)) * 0.8;
	float ring3 = smoothstep(0.015, 0.0, abs(r - 0.35)) * 0.6;
	float ticks = smoothstep(0.93, 0.95, sin(a * 48.0 + TIME * 1.5)) * smoothstep(0.045, 0.03, abs(r - 0.8)) * 0.8;
	float ticks2 = smoothstep(0.9, 0.93, sin(a * 8.0 - TIME * 2.2)) * smoothstep(0.05, 0.035, abs(r - 0.5)) * 0.7;
	float n = texture(noise, vec2(a * 0.477 + TIME * 0.2, r * 0.8 - TIME * 0.5)).r;
	float haze = smoothstep(1.0, 0.0, r) * (0.015 + n * 0.05);
	float edge = 1.0 - smoothstep(0.9, 1.0, r);
	float v = (ring1 + ring2 + ring3 + ticks + ticks2) * edge + haze * edge;
	ALBEDO = col * v * intensity * 0.46;
	ALPHA = 1.0;
}
