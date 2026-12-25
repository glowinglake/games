shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Solid looking columns: water, ice, dark, poison, earth. See fx_pillar.gdshaderinc.
#include "res://shaders/fx_pillar.gdshaderinc"

void fragment() {
	vec4 r = pillar_color(UV, NORMAL, VIEW);
	ALBEDO = r.rgb;
	ALPHA = r.a;
}
