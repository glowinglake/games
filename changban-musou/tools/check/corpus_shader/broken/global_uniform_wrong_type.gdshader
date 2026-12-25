shader_type spatial;
global uniform vec3 wind_field; // EXPECT: error global-uniform
void fragment() {
	ALBEDO = vec3(1.0);
}
