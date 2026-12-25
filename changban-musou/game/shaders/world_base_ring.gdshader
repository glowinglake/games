shader_type spatial;
// Ground ring of a base (WorldBanners): a thin glowing ring at the base radius, a faint filled disc inside, a slow pulse.
// UV 0..1 over a square quad lying on the ground; the quad is (radius / ring_r) * 2 wide so that the ring lies on the radius.
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

uniform vec3 col : source_color = vec3(0.3, 0.75, 1.0);
uniform float energy = 1.5;
uniform float ring_r = 0.94;       // radius of the ring in quad units (1 = quad edge)
uniform float half_width = 0.012;  // half thickness of the bright line in quad units (code sets it for about 0.12 m)
uniform float fill = 0.05;         // brightness of the disc inside the ring
uniform float pulse = 0.18;
uniform float flash = 0.0;         // 0..1 flash when the owner changes
uniform float seed = 0.0;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float ang = atan(p.y, p.x);
	float d = abs(r - ring_r);
	float hw = half_width * (1.0 + flash * 2.5);
	float line = 1.0 - smoothstep(hw * 0.35, hw, d);
	float halo = exp(-d / (hw * 5.0)) * 0.35;
	float inner = smoothstep(ring_r - 0.22, ring_r, r) * step(r, ring_r) * 0.55;
	float disc = step(r, ring_r) * fill;
	float shimmer = 0.85 + 0.15 * sin(ang * 6.0 - TIME * 0.7 + seed);
	float pul = 1.0 + pulse * sin(TIME * 1.8 + seed);
	float a = (line + halo + inner * 0.5 + disc) * shimmer * pul;
	a *= 1.0 - smoothstep(0.97, 1.0, r);
	vec3 c = col * energy * (1.0 + flash * 3.0);
	ALBEDO = c * a;
	ALPHA = clamp(a, 0.0, 1.0);
}
