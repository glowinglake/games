shader_type fog;
// Drifting ground mist: dense near the ground, patchy, scrolling with the wind. Fades out towards the sides of its box
// (UVW) so that no straight edge shows. `density`, `albedo_col` and `top` come from the theme (WorldFx).
uniform float density = 0.055;
uniform vec3 albedo_col : source_color = vec3(0.5, 0.54, 0.66);
uniform float top = 2.6;
uniform vec2 drift = vec2(0.5, 0.25);
uniform float edge = 0.1;

float hash13(vec3 p) {
	p = fract(p * 0.1031);
	p += dot(p, p.zyx + 31.32);
	return fract((p.x + p.y) * p.z);
}
float vnoise3(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = mix(mix(hash13(i), hash13(i + vec3(1, 0, 0)), f.x), mix(hash13(i + vec3(0, 1, 0)), hash13(i + vec3(1, 1, 0)), f.x), f.y);
	float b = mix(mix(hash13(i + vec3(0, 0, 1)), hash13(i + vec3(1, 0, 1)), f.x), mix(hash13(i + vec3(0, 1, 1)), hash13(i + vec3(1, 1, 1)), f.x), f.y);
	return mix(a, b, f.z);
}
void fog() {
	vec3 p = WORLD_POSITION;
	float h = clamp(1.0 - p.y / top, 0.0, 1.0);
	vec3 q = vec3(p.x * 0.04 - TIME * drift.x * 0.04, p.y * 0.25, p.z * 0.04 - TIME * drift.y * 0.04);
	float n = vnoise3(q) * 0.65 + vnoise3(q * 2.3 + 5.0) * 0.35;
	float e = smoothstep(0.0, edge, UVW.x) * smoothstep(1.0, 1.0 - edge, UVW.x) * smoothstep(0.0, edge, UVW.z) * smoothstep(1.0, 1.0 - edge, UVW.z);
	DENSITY = density * h * h * smoothstep(0.38, 0.8, n) * e;
	ALBEDO = albedo_col;
}
