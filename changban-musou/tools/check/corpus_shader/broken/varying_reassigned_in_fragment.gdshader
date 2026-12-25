shader_type spatial;
varying float v;
void vertex() {
	v = 1.0;
}
void fragment() {
	v = 2.0; // EXPECT: error varying
	ALBEDO = vec3(v);
}
