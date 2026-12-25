shader_type spatial;
void fragment() {
	float v = UV.x > 0.5 ? (UV.y > 0.5 ? 1.0 : 2.0) : 3.0;
	ALBEDO = vec3(v);
}
