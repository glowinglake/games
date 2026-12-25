shader_type spatial;
const vec2 OFFS[4] = vec2[4](vec2(1.0, 0.0), vec2(-1.0, 0.0), vec2(0.0, 1.0), vec2(0.0, -1.0));
void fragment() {
	vec3 acc = vec3(0.0);
	float w[4];
	for (int i = 0; i < 4; i++) {
		w[i] = float(i) * 0.25;
		acc += vec3(OFFS[i], 0.0) * w[i];
	}
	w[2] += 1.0;
	ALBEDO = acc + vec3(w[2]);
}
