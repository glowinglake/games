shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;
// Dust and smoke puff. A camera facing quad with noise density and a fake sun side light.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform vec3 lit_col : source_color = vec3(0.62, 0.45, 0.31);
uniform vec3 dark_col : source_color = vec3(0.13, 0.105, 0.1);
uniform vec3 sun_dir = vec3(0.35, 0.2, 0.9);
uniform float opacity = 0.5;
uniform float grow = 1.4;
uniform float rise_fade = 0.0;
uniform float soft_ground = 0.35;
varying vec3 vd;
varying float wy;
varying float cam_fade;
varying float rnd;

void vertex() {
	float age = INSTANCE_CUSTOM.x;
	float a01 = clamp(age / max(INSTANCE_CUSTOM.y, 0.001), 0.0, 1.0);
	vec3 center = MODEL_MATRIX[3].xyz;
	vec3 fwd = normalize(CAMERA_POSITION_WORLD - center);
	vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), fwd));
	vec3 up = cross(fwd, side);
	float ang = INSTANCE_CUSTOM.z * 6.2831853 + a01 * (INSTANCE_CUSTOM.z - 0.5) * 1.2;
	vec2 q = vec2(cos(ang) * VERTEX.x - sin(ang) * VERTEX.y, sin(ang) * VERTEX.x + cos(ang) * VERTEX.y);
	float sc = INSTANCE_CUSTOM.w * (0.45 + (1.0 - exp(-a01 * 4.0)) * grow);
	vec3 wp = center + (side * q.x + up * q.y) * sc;
	wy = wp.y;
	float d = distance(wp, CAMERA_POSITION_WORLD);
	cam_fade = smoothstep(0.7, 2.6, d);
	vd = vec3(VERTEX.xy * 2.0, a01);
	rnd = INSTANCE_CUSTOM.z;
	if (age < 0.0) {
		POSITION = vec4(2.0, 2.0, 2.0, 1.0);
	} else {
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
	}
}

void fragment() {
	vec2 p = vd.xy;
	float a01 = vd.z;
	float seed = rnd;
	vec2 uv = p * 0.5 + 0.5;
	float n1 = texture(noise, uv * 0.8 + vec2(seed * 7.0, seed * 3.0)).r;
	float n2 = texture(noise, uv * 1.5 + vec2(seed * 5.0 + a01 * 0.3, 0.5)).r;
	float r = length(p);
	float shape = smoothstep(1.0, 0.25, r + (n1 - 0.5) * 0.65);
	float dens = clamp(shape * (0.45 + n2 * 0.9), 0.0, 1.0);
	float env = smoothstep(0.0, 0.1, a01) * pow(1.0 - a01, 1.4);
	float a = dens * env * opacity * cam_fade * smoothstep(0.0, soft_ground, wy);
	vec3 nrm = normalize(vec3(p, sqrt(max(1.0 - dot(p, p), 0.02))));
	vec3 L = normalize((VIEW_MATRIX * vec4(sun_dir, 0.0)).xyz);
	float lit = clamp(dot(nrm, L) * 0.75 + 0.35 + (n2 - 0.5) * 0.5, 0.0, 1.0);
	ALBEDO = mix(dark_col, lit_col, lit) * COLOR.rgb;
	ALPHA = a;
}
