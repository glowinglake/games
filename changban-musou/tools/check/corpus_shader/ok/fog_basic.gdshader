shader_type fog;
uniform float dens = 0.5;
void fog() {
	DENSITY = dens * clamp(1.0 - WORLD_POSITION.y * 0.1, 0.0, 1.0);
	ALBEDO = vec3(0.8, 0.9, 1.0);
}
