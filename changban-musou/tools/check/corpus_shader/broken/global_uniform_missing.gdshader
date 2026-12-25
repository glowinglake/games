shader_type spatial;
global uniform float nope_not_defined; // EXPECT: error global-uniform
void fragment() {
	ALBEDO = vec3(1.0);
}
