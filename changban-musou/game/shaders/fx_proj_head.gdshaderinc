// Shared part of the projectile heads (fx_proj_add, fx_proj_mix): uniforms and the quad placement.
// The node transform gives the position (column 3) and the flight direction (column 0). The quad is a unit QuadMesh.
// bb 0: faces the camera. bb 1: its x axis lies along the flight and it turns toward the camera (tilt moves it toward the ground plane).
// bb 2: an upright column that turns around the Y axis. bb 3: a plane between camera facing and flat on the ground.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int kind = 0;
uniform int bb = 0;
uniform vec2 ext = vec2(0.5, 0.5);   // half size of the quad in metres
uniform float off_d = 0.0;           // shift of the quad centre along the flight (m)
uniform float off_y = 0.0;           // shift of the quad centre upward (m)
uniform float tilt = 0.0;
uniform float age = 0.0;             // seconds since the start
uniform float fade = 1.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform vec3 col_a : source_color = vec3(1.0, 0.5, 0.15);   // body
uniform vec3 col_b : source_color = vec3(1.0, 0.9, 0.6);    // hot core, highlight
varying vec2 vq;      // -1..1 over the quad. For bb 1 x runs along the flight.
varying vec2 vdir;    // flight direction on the screen (bb 0). Its length is the visible part of the motion.
varying float vcam;   // fade when close to the camera

vec3 safe_n(vec3 v, vec3 fb) {
	float l = length(v);
	return l > 0.0001 ? v / l : fb;
}

void vertex() {
	vec3 c = MODEL_MATRIX[3].xyz;
	vec3 d = safe_n(MODEL_MATRIX[0].xyz, vec3(1.0, 0.0, 0.0));
	c += d * off_d + vec3(0.0, off_y, 0.0);
	vec3 tc = safe_n(CAMERA_POSITION_WORLD - c, vec3(0.0, 0.0, 1.0));
	vec3 up = vec3(0.0, 1.0, 0.0);
	vec3 ax = d;
	vec3 ay = up;
	vec2 dl = vec2(1.0, 0.0);
	if (bb == 1) {
		vec3 n1 = safe_n(tc - d * dot(tc, d), up);
		vec3 nu = safe_n(up - d * dot(up, d), n1);
		vec3 n = safe_n(mix(n1, nu, tilt), n1);
		ax = d;
		ay = safe_n(cross(n, d), vec3(0.0, 0.0, 1.0));
	} else if (bb == 2) {
		ax = safe_n(cross(up, vec3(tc.x, 0.0, tc.z)), vec3(1.0, 0.0, 0.0));
		ay = up;
	} else if (bb == 3) {
		vec3 n = safe_n(mix(tc, up, tilt), tc);
		ax = safe_n(cross(up, n), vec3(1.0, 0.0, 0.0));
		ay = cross(n, ax);
	} else {
		ax = safe_n(cross(up, tc), vec3(1.0, 0.0, 0.0));
		ay = cross(tc, ax);
		dl = vec2(dot(d, ax), dot(d, ay));
	}
	vec2 q = vec2(UV.x * 2.0 - 1.0, 1.0 - UV.y * 2.0);
	vec3 wp = c + ax * q.x * ext.x + ay * q.y * ext.y;
	vq = q;
	vdir = dl;
	vcam = smoothstep(0.7, 2.6, distance(wp, CAMERA_POSITION_WORLD));
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
}

float nz(vec2 uv) {
	return texture(noise, uv).r;
}

float h11(float x) {
	return fract(sin(x * 127.1 + seed * 3.7) * 43758.5453);
}

vec2 rot2(vec2 p, float a) {
	float c = cos(a);
	float s = sin(a);
	return vec2(c * p.x + s * p.y, -s * p.x + c * p.y);
}

// Coordinates with x along the flight on the screen (for the camera facing heads). Returns the visible part of the motion in k.
vec2 to_flight(vec2 p, out float k) {
	float l = length(vdir);
	k = clamp(l, 0.0, 1.0);
	vec2 dn = l > 0.001 ? vdir / l : vec2(1.0, 0.0);
	return vec2(dot(p, dn), dot(p, vec2(-dn.y, dn.x)));
}

// Distance from p to the segment a-b.
float seg(vec2 p, vec2 a, vec2 b) {
	vec2 pa = p - a;
	vec2 ba = b - a;
	float h = clamp(dot(pa, ba) / max(dot(ba, ba), 0.00001), 0.0, 1.0);
	return length(pa - ba * h);
}
