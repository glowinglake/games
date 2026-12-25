shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Solid looking funnels: wind, water, dark, ice, sand. See fx_tornado.gdshaderinc.
#include "res://shaders/fx_tornado.gdshaderinc"

void fragment() {
	vec4 r = tornado_color(UV, NORMAL, VIEW);
	ALBEDO = r.rgb;
	ALPHA = r.a;
}
