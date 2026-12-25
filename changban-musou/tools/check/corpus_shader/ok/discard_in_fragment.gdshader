shader_type spatial;
void fragment() {
	if (UV.x > 0.5) {
		discard;
	}
	ALBEDO = vec3(1.0);
}
