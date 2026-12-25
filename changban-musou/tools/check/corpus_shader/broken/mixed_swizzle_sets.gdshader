shader_type spatial;
void fragment() {
	vec2 p = UV.xr; // EXPECT: error member
	ALBEDO = vec3(p, 0.0);
}
