shader_type spatial;
void fragment() {
	uint u = 5u;
	int i = int(u);
	float f = float(i);
	bool b = f > 2.0 && i < 7 || !(u == 5u);
	ivec2 iv = ivec2(1, 2) * 2;
	i += iv.x;
	i = i << 2;
	i = i % 3;
	u = u | 1u;
	vec3 c = b ? vec3(1.0) : vec3(0.0);
	ALBEDO = c * f;
}
