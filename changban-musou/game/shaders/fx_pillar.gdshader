shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Glowing columns: fire, light, lightning, wind, gold. See fx_pillar.gdshaderinc.
#include "res://shaders/fx_pillar.gdshaderinc"

void fragment() {
	vec4 r = pillar_color(UV, NORMAL, VIEW);
	ALBEDO = r.rgb * r.a;
	ALPHA = 1.0;
}
