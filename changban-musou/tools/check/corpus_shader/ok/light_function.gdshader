shader_type spatial;
void light() {
	DIFFUSE_LIGHT += ATTENUATION * LIGHT_COLOR * clamp(dot(NORMAL, LIGHT), 0.0, 1.0);
}
