shader_type particles;
uniform float life_boost = 1.0;
void start() {
	if (RESTART_POSITION) {
		TRANSFORM = EMISSION_TRANSFORM;
	}
	VELOCITY = vec3(0.0, 2.0, 0.0);
	CUSTOM = vec4(0.0);
}
void process() {
	CUSTOM.y += DELTA / LIFETIME * life_boost;
	COLOR = vec4(1.0 - CUSTOM.y);
	if (CUSTOM.y > 1.0) {
		ACTIVE = false;
	}
	if (COLLIDED) {
		VELOCITY = reflect(VELOCITY, COLLISION_NORMAL);
	}
}
