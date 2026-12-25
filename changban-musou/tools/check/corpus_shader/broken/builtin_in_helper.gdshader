shader_type spatial;
float helper() {
	return UV.x; // EXPECT: error wrong-stage
}
void fragment() {
	ALBEDO = vec3(helper());
}
