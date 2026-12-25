shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Impact flash: a star burst with a hot core. Camera facing.
uniform float size = 0.5;
uniform vec3 hot : source_color = vec3(3.2, 2.4, 1.3);
uniform vec3 edge : source_color = vec3(2.2, 0.8, 0.25);
uniform float rays = 6.0;
varying vec3 vd;

void vertex() {
	float age = INSTANCE_CUSTOM.x;
	float a01 = clamp(age / max(INSTANCE_CUSTOM.y, 0.001), 0.0, 1.0);
	vec3 center = MODEL_MATRIX[3].xyz;
	vec3 fwd = normalize(CAMERA_POSITION_WORLD - center);
	vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), fwd));
	vec3 up = cross(fwd, side);
	float ang = INSTANCE_CUSTOM.z * 6.2831853;
	vec2 q = vec2(cos(ang) * VERTEX.x - sin(ang) * VERTEX.y, sin(ang) * VERTEX.x + cos(ang) * VERTEX.y);
	float grow = 0.35 + 0.65 * (1.0 - pow(1.0 - a01, 3.0));
	float sc = size * INSTANCE_CUSTOM.w * grow;
	vec3 wp = center + (side * q.x + up * q.y) * sc * 2.0 + fwd * 0.15;
	vd = vec3(VERTEX.xy * 2.0, a01);
	if (age < 0.0) {
		POSITION = vec4(2.0, 2.0, 2.0, 1.0);
	} else {
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
	}
}

void fragment() {
	vec2 p = vd.xy;
	float r = length(p);
	float a = atan(p.y, p.x);
	float a01 = vd.z;
	float core = exp(-r * r * 60.0);
	float spikes = pow(abs(cos(a * rays * 0.5)), 30.0) * exp(-r * 4.5) * smoothstep(1.0, 0.0, r);
	float spikes2 = pow(abs(cos(a * rays * 0.5 + 0.8)), 90.0) * exp(-r * 2.6) * smoothstep(1.0, 0.0, r) * 0.6;
	float halo = exp(-r * r * 9.0) * 0.1;
	float anam = exp(-abs(p.y) * 38.0) * exp(-abs(p.x) * 3.2) * 0.45;
	float v = core * 1.3 + spikes * 1.2 + spikes2 + halo + anam;
	float fade = pow(1.0 - a01, 2.0);
	ALBEDO = mix(edge, hot, clamp(core * 1.2, 0.0, 1.0)) * v * 0.55 * fade * COLOR.rgb;
	ALPHA = 1.0;
}
