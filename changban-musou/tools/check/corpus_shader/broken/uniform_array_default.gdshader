shader_type spatial;
uniform float a[2] = float[2](1.0, 2.0); // EXPECT: error array
void fragment() {
	ALBEDO = vec3(a[0]);
}
