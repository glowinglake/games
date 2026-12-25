shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// A ring of sound that spreads in the air (family FxStorm). A flat plane: the ring front sits at a fixed radius
// of the plane and the prop scale makes it spread. Additive, no screen texture, so nothing is distorted.
// style: 0 drum (thick, with echoes) 1 roar (ragged arcs) 2 bell (thin, sparkling) 3 qi (soft, swirling)
// rev above 0.5: the ring contracts, so the tail is outside (used by charge).
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float t = 0.0;
uniform float age = 0.0;
uniform int style = 0;
uniform float rev = 0.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform vec3 col : source_color = vec3(1.0, 0.7, 0.3);
uniform vec3 col2 : source_color = vec3(1.0, 0.95, 0.8);

void vertex() {
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float ang = atan(p.y, p.x);
	float rf = 0.88;
	float th = 0.07;
	float tail_len = 0.45;
	float tail_amp = 0.3;
	float m = 1.0;
	float echo = 0.0;
	float spk = 0.0;
	float n1 = texture(noise, vec2(ang * 0.477465 + seed, age * 0.35)).r;
	if (style == 0) {
		th = 0.075;
		m = 0.84 + 0.16 * sin(ang * 3.0 + seed * 6.0);
		echo = 0.45;
		tail_amp = 0.38;
	} else if (style == 1) {
		th = 0.045;
		float jag = 0.5 + 0.5 * sin(ang * 22.0 + seed * 9.0 + age * 5.0);
		m = 0.55 + 0.45 * jag * (0.6 + 0.8 * n1);
		rf += (n1 - 0.5) * 0.05;
		tail_len = 0.7;
		tail_amp = 0.5;
	} else if (style == 2) {
		th = 0.028;
		tail_len = 0.25;
		tail_amp = 0.22;
		echo = 0.55;
		spk = pow(max(sin(ang * 36.0 + age * 2.5 + seed * 20.0), 0.0), 24.0) * (0.6 + 0.4 * sin(age * 18.0 + ang * 5.0));
	} else {
		th = 0.07;
		float sw = texture(noise, vec2(ang * 0.795775 + age * 0.45 + seed, r * 1.6 - age * 0.3)).r;
		rf += (n1 - 0.5) * 0.07;
		m = 0.45 + 1.1 * sw;
		tail_len = 0.6;
		tail_amp = 0.5;
	}
	float d = r - rf;
	if (rev > 0.5) {
		d = -d;
	}
	float edge = d > 0.0 ? th * 0.55 : th;
	float front = exp(-(d / edge) * (d / edge));
	float tail = d < 0.0 ? exp(d / tail_len * 3.0) * tail_amp : 0.0;
	float e2 = d + 0.17;
	float ech = echo * exp(-(e2 / (th * 1.3)) * (e2 / (th * 1.3))) * (rev > 0.5 ? 0.0 : 1.0);
	float body = front + tail * 0.8 * smoothstep(-0.85, 0.0, d) + ech + spk * front * 2.0;
	float outer = 1.0 - smoothstep(0.93, 1.0, r);
	float env = smoothstep(0.0, 0.07, t) * pow(1.0 - t, 1.5);
	vec3 c = mix(col, col2, clamp(front * front * 0.9 + spk * 0.6, 0.0, 1.0));
	ALBEDO = c * body * m * outer * env * intensity * 1.5;
	ALPHA = 1.0;
}
