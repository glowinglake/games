shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Camera facing warning sprite on a unit quad, drawn by FxProps (t = 0..1 life). The CPU sets the scale (metres).
// mode 0 flare: a star flash at the weapon hand that grows toward the strike. mode 1 exclamation: a pulsing "!" over the head.
uniform int mode = 0;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float pulses = 3.0;      // pulses over the life (mode 1)
uniform vec3 col_a : source_color = vec3(1.0, 0.95, 0.8);
uniform vec3 col_b : source_color = vec3(1.0, 0.45, 0.1);
varying vec2 vd;

void vertex() {
	vec3 center = MODEL_MATRIX[3].xyz;
	float sc = length(MODEL_MATRIX[0].xyz);
	vec3 f = normalize(CAMERA_POSITION_WORLD - center);
	vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), f));
	vec3 up = cross(f, side);
	vd = VERTEX.xy * 2.0;
	vec3 wp = center + (side * VERTEX.x + up * VERTEX.y) * sc + f * 0.2;
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
}

float wg_seg(vec2 p, vec2 a, vec2 b) {
	vec2 pa = p - a;
	vec2 ba = b - a;
	float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
	return length(pa - ba * h);
}

void fragment() {
	vec2 p = vd;
	float r = length(p);
	float env = smoothstep(0.0, 0.1, t) * (1.0 - smoothstep(0.88, 1.0, t));
	vec3 c = col_b;
	float v = 0.0;
	if (mode == 0) {
		float an = atan(p.y, p.x);
		float core = exp(-r * r * 40.0);
		float halo = exp(-r * r * 6.0) * 0.4;
		float rays = pow(abs(cos(an * 3.0 + age * 3.0)), 24.0) * exp(-r * 3.2) * smoothstep(1.0, 0.3, r);
		float rays2 = pow(abs(cos(an * 4.0 - age * 2.0 + 0.5)), 60.0) * exp(-r * 2.0) * smoothstep(1.0, 0.2, r) * 0.7;
		float grow = 0.35 + 0.65 * t * t;
		v = (core * 1.6 + halo + rays * 1.0 + rays2) * grow * (0.85 + 0.15 * sin(age * 40.0));
		c = mix(col_b, col_a, clamp(core * 1.5, 0.0, 1.0));
	} else {
		float pls = pow(0.5 + 0.5 * sin(t * 6.2831853 * pulses - 1.5708), 2.0);
		vec2 q = p * 1.35 + vec2(0.0, -0.05);
		float wbar = mix(0.07, 0.17, smoothstep(-0.2, 0.62, q.y));
		float bar = smoothstep(0.03, -0.03, max(abs(q.x) - wbar, max(q.y - 0.62, -0.18 - q.y)));
		float dot_d = length(q - vec2(0.0, -0.4)) - 0.115;
		float dotm = smoothstep(0.03, -0.03, dot_d);
		float glyph = max(bar, dotm);
		float dd = min(max(abs(q.x) - wbar, max(q.y - 0.62, -0.18 - q.y)), dot_d);
		float outline = smoothstep(0.1, 0.02, dd) * (1.0 - glyph);
		float halo = exp(-r * r * 3.5) * (0.25 + 0.5 * pls);
		float ringp = fract(t * pulses);
		float ring = smoothstep(0.06, 0.0, abs(r - (0.3 + ringp * 0.7))) * (1.0 - ringp) * 0.8;
		v = glyph * (1.2 + 0.9 * pls) + outline * (0.8 + 0.6 * pls) + halo + ring;
		c = mix(col_b, col_a, glyph * 0.85);
	}
	ALBEDO = c * v * env * intensity;
	ALPHA = 1.0;
}
