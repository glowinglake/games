shader_type spatial;
const float KS[3] = float[3](1.0, 2.0, 3.0);
const vec3 DIRS[2] = { vec3(1.0, 0.0, 0.0), vec3(0.0, 1.0, 0.0) };
uniform vec4 cols[4] : source_color;
void fragment() {
	float a[3] = float[3](1.0, 2.0, 3.0);
	float b[] = { 4.0, 5.0 };
	a[1] += b[0];
	float s = 0.0;
	for (int i = 0; i < a.length(); i++) {
		s += a[i] * KS[i];
	}
	vec4 c = cols[2];
	ALBEDO = vec3(s) + DIRS[1] + c.rgb;
}
