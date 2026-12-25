shader_type particles;
uniform float spread = 1.0;
void start() {
	VELOCITY = vec3(0.0, 1.0, 0.0) * spread;
	COLOR = vec4(1.0);
	TRANSFORM[3].xyz = vec3(0.0);
}
void process() {
	VELOCITY.y -= 9.8 * DELTA;
	if (LIFETIME > 2.0) {
		ACTIVE = false;
	}
}
