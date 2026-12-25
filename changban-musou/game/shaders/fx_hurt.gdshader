shader_type canvas_item;
render_mode blend_premul_alpha;
// Hurt and low health screen edge. Dust red vignette, no blood.
uniform float hurt = 0.0;
uniform float low = 0.0;
uniform float pulse = 0.0;
uniform float chroma = 0.0;
float hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}
void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	p.x *= 1.35;
	float r = length(p);
	float vig = smoothstep(0.45, 1.65, r);
	float grain = hash(floor(UV * vec2(640.0, 360.0)) + floor(TIME * 24.0));
	float k = (hurt * hurt * 0.6 + hurt * 0.4) * 0.75;
	float lo = low * (0.45 + 0.55 * pulse);
	float v = vig * (k + lo * 0.8);
	vec3 col = mix(vec3(0.55, 0.05, 0.02), vec3(0.85, 0.2, 0.08), vig) * v * (0.85 + grain * 0.3);
	float dark = v * 0.5;
	float flash = smoothstep(0.85, 1.0, hurt) * (1.0 - smoothstep(0.0, 1.4, r)) * 0.12;
	COLOR = vec4(col + vec3(flash, flash * 0.8, flash * 0.6), clamp(dark + flash, 0.0, 0.9));
}
