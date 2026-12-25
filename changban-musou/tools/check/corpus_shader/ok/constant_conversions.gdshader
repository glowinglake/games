shader_type spatial;
uniform float scale = 1;
uniform vec3 axis = vec3(1, 0, 0);
float twice(float x) {
	return x * 2.0;
}
void fragment() {
	float a = max(1, 2.0);
	vec2 v = vec2(1, 2);
	float p = pow(2.0, 3);
	vec3 m = mix(vec3(0.0), vec3(1.0), 1);
	float t = twice(2);
	ALBEDO = vec3(a, p, m.x) * scale + axis * float(v.x) + vec3(t);
}
