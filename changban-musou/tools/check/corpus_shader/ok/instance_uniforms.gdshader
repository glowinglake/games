shader_type spatial;
instance uniform vec4 tint : source_color;
instance uniform float amount : hint_range(0, 1) = 0.0;
void fragment() {
	ALBEDO = tint.rgb * amount;
}
