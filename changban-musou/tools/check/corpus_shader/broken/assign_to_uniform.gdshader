shader_type spatial;
uniform float k = 1.0;
void fragment() {
	k = 2.0; // EXPECT: error assign-uniform
	ALBEDO = vec3(k);
}
