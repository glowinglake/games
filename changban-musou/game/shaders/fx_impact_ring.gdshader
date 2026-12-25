shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Ring for an impact (used through FxProps: the node scale is the diameter, `t` runs 0..1).
// style 0: thin shock ring. 1: splash ring made of droplets. 2: ring with rays (light). 3: frost ring with spikes.
// tilt 0 faces the camera, 1 lies flat on the ground.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int style = 0;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float tilt = 0.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform vec3 col_a : source_color = vec3(1.0, 0.6, 0.25);
uniform vec3 col_b : source_color = vec3(1.0, 0.95, 0.8);
varying vec2 vq;
varying float vcam;

void vertex() {
	vec3 c = MODEL_MATRIX[3].xyz;
	float sc = length(MODEL_MATRIX[0].xyz);
	vec3 up = vec3(0.0, 1.0, 0.0);
	vec3 tc = CAMERA_POSITION_WORLD - c;
	float tl = length(tc);
	tc = tl > 0.0001 ? tc / tl : vec3(0.0, 0.0, 1.0);
	vec3 n = mix(tc, up, tilt);
	float nl = length(n);
	n = nl > 0.0001 ? n / nl : up;
	vec3 ax = cross(up, n);
	float al = length(ax);
	ax = al > 0.0001 ? ax / al : vec3(1.0, 0.0, 0.0);
	vec3 ay = cross(n, ax);
	vec2 q = vec2(UV.x * 2.0 - 1.0, 1.0 - UV.y * 2.0);
	vec3 wp = c + (ax * q.x + ay * q.y) * sc * 0.5;
	vq = q;
	vcam = smoothstep(0.8, 2.6, tl);
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
}

void fragment() {
	vec2 p = vq;
	float r = length(p);
	float th = atan(p.y, p.x);
	float env = pow(1.0 - t, 1.6) * smoothstep(0.0, 0.05, t);
	float wth = 0.07 * (1.0 - 0.4 * t);
	float ring = exp(-pow((r - 0.86) / wth, 2.0));
	float n = texture(noise, vec2(th * 0.4775 + seed, r * 0.6 - t * 0.4)).r;
	float wash = smoothstep(0.3, 0.86, r) * (1.0 - smoothstep(0.86, 0.95, r)) * 0.2;
	vec3 c = vec3(0.0);
	if (style == 0) {
		c = mix(col_a, col_b, ring) * (ring * (0.6 + 0.9 * n) * 1.8 + wash * (0.4 + n));
	} else if (style == 1) {
		float m = pow(0.5 + 0.5 * sin(th * 13.0 + seed * 5.0), 2.0);
		float drops = pow(m, 5.0) * exp(-pow((r - 0.78) / 0.1, 2.0)) * 2.0;
		c = mix(col_a, col_b, 0.4) * (ring * (0.5 + 0.8 * m) * 1.3 + drops) + col_a * wash;
	} else if (style == 2) {
		float rays = pow(abs(cos(th * 6.0 + seed)), 36.0) * smoothstep(0.62, 0.86, r) * (1.0 - smoothstep(0.9, 1.0, r));
		c = mix(col_a, col_b, 0.6) * (ring * 1.5 + rays * 1.8) + col_a * wash;
	} else {
		float sp = pow(abs(cos(th * 4.0 + seed)), 50.0) * smoothstep(0.6, 0.88, r) * (1.0 - smoothstep(0.92, 1.0, r));
		float glint = pow(n, 8.0) * ring * 3.0;
		c = mix(col_a, col_b, 0.55) * (ring * 1.3 + sp * 2.2 + glint) + col_a * wash;
	}
	ALBEDO = c * env * intensity * vcam;
	ALPHA = 1.0;
}
