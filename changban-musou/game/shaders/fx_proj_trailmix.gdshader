shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Smoke trail of a projectile (alpha blend), for dark smoke behind a meteor. Same ribbon code as fx_proj_trail.
#include "res://shaders/fx_ribbon.gdshaderinc"
uniform float fade = 1.0;
uniform float taper = 1.0;
uniform float opacity = 2.0;

void fragment() {
	vec4 r = ribbon_color();
	float k = pow(clamp(1.0 - vdat.x, 0.0, 1.0), taper);
	ALBEDO = r.rgb;
	ALPHA = clamp(r.a * k * fade * opacity, 0.0, 1.0);
}
