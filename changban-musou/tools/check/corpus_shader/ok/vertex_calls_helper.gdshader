shader_type spatial;
float wobble(float t, vec3 p) {
	return sin(t + p.x) * cos(TIME);
}
void vertex() {
	VERTEX.y += wobble(1.0, VERTEX);
}
void fragment() {
	ALBEDO = vec3(1.0);
}
