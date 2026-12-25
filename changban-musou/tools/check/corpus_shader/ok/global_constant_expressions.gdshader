shader_type spatial;
const float K = 2.0 * 3.0;
const vec3 AXIS = vec3(1.0, 0.0, 0.0);
const int N = 3;
const float ARR[3] = float[3](1.0, 2.0, 3.0);
void fragment() {
	ALBEDO = AXIS * K + vec3(ARR[N - 1]);
}
