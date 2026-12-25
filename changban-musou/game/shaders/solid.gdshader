shader_type spatial;
uniform float flash = 0.0;
void fragment() {
	ALBEDO = COLOR.rgb;
	METALLIC = UV.x;
	ROUGHNESS = UV.y;
	EMISSION = vec3(1.0, 0.2, 0.1) * flash;
}
