shader_type spatial;
const int K = 2;
void fragment() {
	int i = int(UV.x * 3.0);
	float v = 0.0;
	switch (i) {
		case 0:
			v = 1.0;
			break;
		case K:
			v = 2.0;
			break;
		default:
			v = 3.0;
			break;
	}
	ALBEDO = vec3(v);
}
