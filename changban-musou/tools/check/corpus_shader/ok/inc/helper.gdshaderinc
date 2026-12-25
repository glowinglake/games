float luma(vec3 c) {
	return dot(c, vec3(0.299, 0.587, 0.114));
}
const float HELPER_K = 2.0;
