shader_type spatial;
void fragment() {
	uint a = 0xFFu;
	int b = 0x10;
	float c = 1e3;
	float d = .5;
	float e = 1.0f;
	float f = 1.5e-2;
	uint g = 100u;
	ALBEDO = vec3(float(a) * 0.001, float(b) * 0.01, c * 0.001) + vec3(d, e, f) + vec3(float(g) * 0.001);
}
