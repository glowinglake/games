shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
#include "res://shaders/fx_ribbon.gdshaderinc"
void fragment() {
	vec4 r = ribbon_color();
	ALBEDO = r.rgb * r.a;
	ALPHA = 1.0;
}
