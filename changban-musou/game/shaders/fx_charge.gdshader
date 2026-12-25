shader_type particles;
// Pieces that fly in to a point (family FxStorm, charge). Each piece starts on a shell around the emitter and
// falls to the center on a spiral, faster and faster. The path is rebuilt from the piece number and its age, so no state is kept.
// CUSTOM = (age, lifetime, random, size). TRANSFORM[1] holds the velocity for streak drawing.
uniform vec3 offset = vec3(0.0);
uniform float radius = 2.5;
uniform float squash = 0.8;           // vertical size of the shell, 1 = a sphere
uniform float count = 40.0;
uniform float seed = 0.0;
uniform vec2 life = vec2(0.4, 0.6);
uniform float stagger = 0.2;
uniform float swirl = 1.6;            // radians turned on the way in
uniform vec2 psize = vec2(1.0, 1.0);
uniform vec3 tint = vec3(1.0);
uniform vec3 tint2 = vec3(-1.0);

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

vec3 place(uint n, float k) {
	uint s = hash(n * 2654435761u + uint(seed * 977.0) + 4242u);
	float z = rnd(s) * 2.0 - 1.0;
	float a0 = rnd(s) * 6.2831853;
	float shell = radius * (0.7 + 0.3 * rnd(s));
	float rr = sqrt(max(1.0 - z * z, 0.0));
	float e = pow(clamp(k, 0.0, 1.0), 2.2);
	float a = a0 + swirl * e;
	vec3 d = vec3(rr * cos(a), z * squash, rr * sin(a));
	return offset + d * shell * (1.0 - e);
}

void start() {
	if (float(NUMBER) >= count) {
		ACTIVE = false;
	} else {
		uint s = hash(NUMBER * 747796405u + uint(seed * 4096.0) + 999u);
		float lf = mix(life.x, life.y, rnd(s));
		float dl = stagger * rnd(s);
		float rz = rnd(s);
		CUSTOM = vec4(-dl, lf, rz, mix(psize.x, psize.y, rnd(s)));
		COLOR = vec4(tint2.x >= 0.0 ? mix(tint, tint2, rz) : tint, 1.0);
		vec3 p = place(NUMBER, 0.0);
		TRANSFORM = EMISSION_TRANSFORM * mat4(vec4(1.0, 0.0, 0.0, 0.0), vec4(0.0, 1.0, 0.0, 0.0), vec4(0.0, 0.0, 1.0, 0.0), vec4(p, 1.0));
		TRANSFORM[1].xyz = -p;
		ACTIVE = true;
	}
}

void process() {
	CUSTOM.x += DELTA;
	float age = CUSTOM.x;
	if (age > CUSTOM.y) {
		ACTIVE = false;
	} else if (age >= 0.0) {
		float k = age / CUSTOM.y;
		vec3 p = place(NUMBER, k);
		vec3 p2 = place(NUMBER, k + 0.03);
		vec3 v = (p2 - p) / (0.03 * CUSTOM.y);
		TRANSFORM[3].xyz = (EMISSION_TRANSFORM * vec4(p, 1.0)).xyz;
		TRANSFORM[1].xyz = (EMISSION_TRANSFORM * vec4(v, 0.0)).xyz;
	}
}
