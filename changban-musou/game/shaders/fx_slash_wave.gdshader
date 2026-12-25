shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Slash strokes that add light: crescent wave, sweeping arc, cut lines. Styles: energy flame ice lightning wind light petals.
const bool MIXED = false;
#include "res://shaders/fx_slash_style.gdshaderinc"
#include "res://shaders/fx_slash_core.gdshaderinc"

void fragment() {
	vec4 r = slash_color(UV);
	ALBEDO = r.rgb;
	ALPHA = 1.0;
}
