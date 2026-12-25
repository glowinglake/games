shader_type canvas_item;
render_mode blend_premul_alpha;
// Full screen overlay for the musou state and the final burst. Does not read the screen, so it is cheap.
uniform float musou = 0.0;
uniform float burst = 0.0;
uniform float flash = 0.0;
uniform vec3 tint : source_color = vec3(1.0, 0.62, 0.18);

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}
void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	p.x *= 1.7;
	float r = length(p);
	float vig = smoothstep(0.55, 1.9, r);
	float a = atan(p.y, p.x);
	float rays = pow(abs(sin(a * 22.0 + TIME * 0.7)), 18.0) * pow(abs(sin(a * 9.0 - TIME * 0.4 + 1.3)), 2.0);
	rays *= smoothstep(0.45, 1.5, r);
	float pulse = 0.85 + 0.15 * sin(TIME * 6.0);
	vec3 add = tint * (vig * 0.28 + rays * 0.14) * musou * pulse;
	float dark = vig * 0.32 * musou;
	// Burst: restrained tinted flash from the center and crisp speed lines so the hero and spirit beast stay readable.
	float lines = pow(abs(sin(a * 40.0 + hash(vec2(floor(a * 6.0), 1.0)) * 6.0)), 30.0) * smoothstep(0.3, 1.2, r);
	add += mix(vec3(1.0, 0.95, 0.85), tint, 0.45) * (flash * smoothstep(1.8, 0.0, r) * 0.24 + lines * burst * 0.35);
	float alpha = clamp(dark + burst * 0.08, 0.0, 0.85);
	COLOR = vec4(add, alpha);
}
