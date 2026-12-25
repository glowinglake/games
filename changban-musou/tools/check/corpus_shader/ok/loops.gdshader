shader_type spatial;
void fragment() {
	float s = 0.0;
	for (int i = 0; i < 4; i++) {
		if (i == 2) {
			continue;
		}
		s += float(i);
	}
	int n = 0;
	while (n < 3) {
		n++;
		if (n > 10) break;
	}
	do {
		s += 1.0;
		n--;
	} while (n > 0);
	for (int a = 0, b = 10; a < b; a += 3, b--) {
		s += 1.0;
	}
	ALBEDO = vec3(s);
}
