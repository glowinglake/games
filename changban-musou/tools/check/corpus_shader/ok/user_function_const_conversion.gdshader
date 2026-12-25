shader_type spatial;
float k(float x) {
	return x;
}
void fragment() {
	float v = k(2);
	ALBEDO = vec3(v);
}
