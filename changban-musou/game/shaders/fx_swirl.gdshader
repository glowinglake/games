shader_type particles;
// Analytic spiral around the emitter, for the musou streaks and wind lines.
uniform vec2 radius = vec2(0.9, 1.6);
uniform float radius_end = 1.0;
uniform vec2 height = vec2(0.0, 2.0);
uniform vec2 omega = vec2(4.0, 7.0);
uniform vec2 rise = vec2(0.5, 2.0);
uniform vec2 life = vec2(0.6, 1.2);
uniform vec2 psize = vec2(1.0, 1.0);
uniform vec3 tint = vec3(1.0);

uint hash(uint x) {
	x ^= x >> 16u;
	x *= 0x7feb352du;
	x ^= x >> 15u;
	x *= 0x846ca68bu;
	x ^= x >> 16u;
	return x;
}
float rnd(inout uint s) {
	s = hash(s);
	return float(s & 0xffffffu) / 16777216.0;
}
// Per particle constants are rebuilt from the particle number, so no state is kept.
void frame_state(uint n, float cycle, float age, out vec3 pos, out vec3 vel) {
	uint s = hash(n * 747796405u + uint(cycle) * 2891336453u + 777u);
	float ph = rnd(s) * 6.2831853;
	float r0 = mix(radius.x, radius.y, rnd(s));
	float h0 = mix(height.x, height.y, rnd(s));
	float w = mix(omega.x, omega.y, rnd(s)) * (rnd(s) > 0.5 ? 1.0 : 1.0);
	float rs = mix(rise.x, rise.y, rnd(s));
	float a = ph + w * age;
	float rr = r0 * mix(1.0, radius_end, clamp(age / 1.0, 0.0, 1.0));
	pos = vec3(cos(a) * rr, h0 + rs * age, sin(a) * rr);
	vel = vec3(-sin(a), 0.0, cos(a)) * w * rr + vec3(0.0, rs, 0.0);
}

void start() {
	uint s = hash(NUMBER * 31u + 5u + uint(TIME * 60.0));
	float cyc = float(s & 0xffffu);
	float lf = mix(life.x, life.y, rnd(s));
	CUSTOM = vec4(0.0, lf, cyc, mix(psize.x, psize.y, rnd(s)));
	vec3 p;
	vec3 v;
	frame_state(NUMBER, cyc, 0.0, p, v);
	TRANSFORM = EMISSION_TRANSFORM * mat4(vec4(1.0, 0.0, 0.0, 0.0), vec4(0.0, 1.0, 0.0, 0.0), vec4(0.0, 0.0, 1.0, 0.0), vec4(p, 1.0));
	TRANSFORM[1].xyz = v;
	COLOR = vec4(tint, 1.0);
	ACTIVE = true;
}

void process() {
	CUSTOM.x += DELTA;
	if (CUSTOM.x > CUSTOM.y) {
		ACTIVE = false;
	} else {
		vec3 p;
		vec3 v;
		frame_state(NUMBER, CUSTOM.z, CUSTOM.x, p, v);
		TRANSFORM[3].xyz = (EMISSION_TRANSFORM * vec4(p, 1.0)).xyz;
		TRANSFORM[1].xyz = (EMISSION_TRANSFORM * vec4(v, 0.0)).xyz;
	}
}
