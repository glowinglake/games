shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Trail of a projectile (additive). The ribbon code is shared with fx_ribbon (modes 0..10). Point 0 is the head and
// gets the full brightness, the last point fades out. `t` stays at 0.3, so the ribbon envelope is full all the time.
#include "res://shaders/fx_ribbon.gdshaderinc"
uniform float fade = 1.0;
uniform float taper = 1.0;
uniform float glint = 0.0;

void fragment() {
	vec4 r = ribbon_color();
	float u = vdat.x;
	float k = pow(clamp(1.0 - u, 0.0, 1.0), taper);
	vec3 c = r.rgb * r.a;
	float g = pow(texture(noise, vec2(u * 9.0 - age * 0.6, vdat.y * 1.5 + seed)).r, 9.0) * glint * (1.0 - abs(vdat.y));
	c += col_b * g * 5.0 * intensity;
	ALBEDO = c * k * fade;
	ALPHA = 1.0;
}
