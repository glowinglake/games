shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Glowing funnels: fire and lightning. See fx_tornado.gdshaderinc.
#include "res://shaders/fx_tornado.gdshaderinc"

void fragment() {
	vec4 r = tornado_color(UV, NORMAL, VIEW);
	ALBEDO = r.rgb * r.a;
	ALPHA = 1.0;
}
