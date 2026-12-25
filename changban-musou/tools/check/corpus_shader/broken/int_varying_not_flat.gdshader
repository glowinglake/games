shader_type spatial;
varying int idx; // EXPECT: error varying
void vertex() {
	idx = 3;
}
void fragment() {
	ALBEDO = vec3(1.0);
}
