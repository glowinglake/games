shader_type spatial;
struct Hit {
	float t;
	vec3 n;
};
Hit make_hit(float t) {
	Hit h;
	h.t = t;
	h.n = vec3(0.0, 1.0, 0.0);
	return h;
}
float sum_arr(float a[3]) {
	return a[0] + a[1] + a[2];
}
void fragment() {
	Hit h = make_hit(0.5);
	float arr[3] = float[3](h.t, 1.0, 2.0);
	ALBEDO = h.n * sum_arr(arr);
}
