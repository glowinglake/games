shader_type particles;
// Generic burst emitter. One shader drives sparks, dust, scraps, chunks, embers and wind lines.
// CUSTOM = (age, lifetime, random, size). TRANSFORM[1] holds the velocity for streak drawing.
uniform vec3 dir = vec3(0.0, 1.0, 0.0);
uniform float cone = 0.6;
uniform float cone_pow = 1.0;
uniform vec2 speed = vec2(3.0, 9.0);
uniform vec3 gravity = vec3(0.0, -9.8, 0.0);
uniform float drag = 1.0;
uniform vec2 life = vec2(0.3, 0.6);
uniform vec2 psize = vec2(1.0, 1.0);
uniform float count = 24.0;
uniform float seed = 0.0;
uniform float stagger = 0.0;
uniform vec3 offset = vec3(0.0);
uniform float ring_r = 0.0;
uniform float disc_r = 0.0;
uniform float radial = 0.0;
uniform float bounce = 0.0;
uniform float tumble = 0.0;
uniform float turb = 0.0;
uniform float grow = 0.0;
uniform vec3 tint = vec3(1.0);
uniform vec3 tint2 = vec3(-1.0);   // if x >= 0, each piece gets a random mix of tint and tint2
uniform float stick = 0.0;         // above 0: a piece stops on the ground and stays there
uniform float swirl = 0.0;         // sideways acceleration around the vertical axis of the emitter, m/s^2
uniform float pull = 0.0;          // acceleration toward that axis, m/s^2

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
mat3 rotmat(vec3 a, float ang) {
	float c = cos(ang);
	float s = sin(ang);
	float t = 1.0 - c;
	return mat3(
		vec3(t * a.x * a.x + c, t * a.x * a.y + s * a.z, t * a.x * a.z - s * a.y),
		vec3(t * a.x * a.y - s * a.z, t * a.y * a.y + c, t * a.y * a.z + s * a.x),
		vec3(t * a.x * a.z + s * a.y, t * a.y * a.z - s * a.x, t * a.z * a.z + c));
}
vec3 particle_axis(uint n) {
	uint s = hash(n * 2654435761u + uint(seed * 977.0) + 99u);
	float z = rnd(s) * 2.0 - 1.0;
	float a = rnd(s) * 6.2831853;
	float r = sqrt(max(1.0 - z * z, 0.0));
	return vec3(r * cos(a), z, r * sin(a));
}

void start() {
	if (float(NUMBER) >= count) {
		ACTIVE = false;
	} else {
		uint s = hash(NUMBER * 747796405u + uint(seed * 4096.0) + 12345u);
		vec3 d = normalize(dir);
		vec3 t = abs(d.y) < 0.99 ? normalize(cross(d, vec3(0.0, 1.0, 0.0))) : vec3(1.0, 0.0, 0.0);
		vec3 b = cross(d, t);
		float theta = cone * pow(rnd(s), cone_pow);
		float phi = rnd(s) * 6.2831853;
		vec3 vd = d * cos(theta) + (t * cos(phi) + b * sin(phi)) * sin(theta);
		float sp = mix(speed.x, speed.y, rnd(s));
		float ang = (float(NUMBER) + rnd(s) * 0.9) / max(count, 1.0) * 6.2831853;
		vec3 out_dir = vec3(cos(ang), 0.0, sin(ang));
		vec3 p = offset;
		if (ring_r > 0.0) {
			p += out_dir * ring_r * (0.85 + rnd(s) * 0.3);
		}
		if (disc_r > 0.0) {
			float da = rnd(s) * 6.2831853;
			p += vec3(cos(da), 0.0, sin(da)) * sqrt(rnd(s)) * disc_r;
		}
		VELOCITY = vd * sp + out_dir * radial * (0.7 + rnd(s) * 0.6);
		TRANSFORM = EMISSION_TRANSFORM * mat4(vec4(1.0, 0.0, 0.0, 0.0), vec4(0.0, 1.0, 0.0, 0.0), vec4(0.0, 0.0, 1.0, 0.0), vec4(p, 1.0));
		float lf = mix(life.x, life.y, rnd(s));
		float dl = stagger * rnd(s);
		CUSTOM = vec4(-dl, lf, rnd(s), mix(psize.x, psize.y, rnd(s)));
		COLOR = vec4(tint2.x >= 0.0 ? mix(tint, tint2, CUSTOM.z) : tint, 1.0);
		ACTIVE = true;
	}
}

void process() {
	CUSTOM.x += DELTA;
	float age = CUSTOM.x;
	if (age > CUSTOM.y) {
		ACTIVE = false;
	} else if (age >= 0.0) {
		VELOCITY += gravity * DELTA;
		if (turb > 0.0) {
			float k = CUSTOM.z * 40.0;
			VELOCITY += vec3(sin(age * 5.0 + k), sin(age * 4.0 + k * 1.7) * 0.4, cos(age * 5.5 + k * 0.6)) * turb * DELTA;
		}
		if (swirl != 0.0 || pull != 0.0) {
			vec3 ec = EMISSION_TRANSFORM[3].xyz;
			vec3 rr = vec3(TRANSFORM[3].x - ec.x, 0.0, TRANSFORM[3].z - ec.z);
			vec3 rad = rr / max(length(rr), 0.05);
			VELOCITY += (vec3(-rad.z, 0.0, rad.x) * swirl - rad * pull) * DELTA;
		}
		VELOCITY *= exp(-drag * DELTA);
		TRANSFORM[3].xyz += VELOCITY * DELTA;
		if (stick > 0.0 && TRANSFORM[3].y <= 0.03) {
			TRANSFORM[3].y = 0.03;
			VELOCITY = vec3(0.0);
		}
		if (bounce > 0.0 && TRANSFORM[3].y < 0.04 && VELOCITY.y < 0.0) {
			TRANSFORM[3].y = 0.04;
			VELOCITY.y = -VELOCITY.y * bounce;
			VELOCITY.xz *= 0.7;
		}
		if (tumble > 0.0) {
			vec3 ax = particle_axis(NUMBER);
			float k = age / CUSTOM.y;
			float sc = CUSTOM.w * (1.0 - smoothstep(0.7, 1.0, k)) * (1.0 + grow * k);
			mat3 r = rotmat(ax, age * tumble * (0.6 + CUSTOM.z));
			TRANSFORM[0].xyz = r[0] * sc;
			TRANSFORM[1].xyz = r[1] * sc;
			TRANSFORM[2].xyz = r[2] * sc;
		} else if (stick <= 0.0 || length(VELOCITY) > 0.01) {
			TRANSFORM[1].xyz = VELOCITY;
		}
	}
}
