shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// The same strokes with alpha blend, for the dark styles: ink (dry brush) and dark (smoke with a glowing edge).
const bool MIXED = true;
#include "res://shaders/fx_slash_style.gdshaderinc"
#include "res://shaders/fx_slash_core.gdshaderinc"

void fragment() {
	vec4 r = slash_color(UV);
	ALBEDO = r.rgb;
	ALPHA = r.a;
}
