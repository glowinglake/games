shader_type sky;
uniform vec3 top : source_color = vec3(0.1, 0.2, 0.5);
void sky() {
	float h = clamp(EYEDIR.y, 0.0, 1.0);
	COLOR = mix(vec3(1.0), top, h);
}
