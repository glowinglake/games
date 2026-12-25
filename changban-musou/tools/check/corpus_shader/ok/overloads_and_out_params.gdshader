shader_type spatial;
float f(float a) {
	return a * 2.0;
}
float f(vec2 a) {
	return a.x + a.y;
}
void split(vec3 v, out float x, inout float y, const float z) {
	x = v.x;
	y += v.y + z;
}
vec3 tint(in vec3 c, float k) {
	return c * k;
}
void fragment() {
	float x;
	float y = 1.0;
	split(vec3(1.0, 2.0, 3.0), x, y, 0.5);
	ALBEDO = tint(vec3(f(1.0), f(vec2(1.0, 2.0)), x + y), 0.5);
}
