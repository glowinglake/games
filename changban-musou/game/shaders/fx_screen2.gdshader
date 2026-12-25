shader_type canvas_item;
render_mode blend_premul_alpha;
// Full screen effects: flash, vignette, tint, speed lines, ink border, pulse. One ColorRect each. Reads no screen texture.
// `col` has no source_color hint on purpose: canvas items work in sRGB values.
#include "res://shaders/fx_screen2.gdshaderinc"
uniform int mode = 0;
uniform float t = 0.0;
uniform float intensity = 1.0;
uniform float aspect = 1.7778;
uniform vec3 col = vec3(1.0, 1.0, 1.0);

void fragment() {
	COLOR = s2_color(mode, UV, aspect, t, intensity, col, TIME);
}
