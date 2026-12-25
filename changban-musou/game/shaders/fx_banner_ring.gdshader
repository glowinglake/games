shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Rings of light around a fighter and flames on the ground (family FxStorm: banner_aura, power_up).
// mode 0: an open tube (UV.y 0 at the bottom, 1 at the top). Rings of light rise along it.
// mode 1: a plane (UV 0..1), a ring of flame with small banner marks on the ground.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float t = 0.0;
uniform float age = 0.0;
uniform int mode = 0;
uniform float intensity = 1.0;
uniform float ring_n = 3.0;      // number of rings on the tube (1..4)
uniform float ring_dur = 0.8;    // seconds for one ring to rise along the tube
uniform float ring_gap = 0.2;    // delay between two rings
uniform float loop_rings = 0.0;  // 1: the rings start again and again
uniform float flame = 0.0;       // flame licks at the foot of the tube
uniform vec3 col : source_color = vec3(1.0, 0.3, 0.15);
uniform vec3 col2 : source_color = vec3(1.0, 0.85, 0.4);

varying float vh;

void vertex() {
	vh = UV.y;
	if (mode == 0) {
		float w = texture(noise, vec2(UV.x * 2.0 + age * 0.2, UV.y * 0.6 - age * 0.5)).r;
		VERTEX.xz *= 1.0 + 0.05 * (w - 0.5);
	}
}

void fragment() {
	vec3 c = vec3(0.0);
	float env = smoothstep(0.0, 0.06, t) * (1.0 - smoothstep(0.82, 1.0, t));
	if (mode == 0) {
		float h = vh;
		float rim = pow(1.0 - abs(dot(normalize(NORMAL), normalize(VIEW))), 1.4);
		float n = texture(noise, vec2(UV.x * 4.0 + age * 0.15, h * 1.5 - age * 0.9)).r;
		float v = 0.0;
		float hot = 0.0;
		for (int i = 0; i < 4; i++) {
			if (float(i) >= ring_n) {
				break;
			}
			float tt = (age - float(i) * ring_gap) / max(ring_dur, 0.01);
			float ph = loop_rings > 0.5 ? fract(tt) : clamp(tt, 0.0, 1.0);
			float on = (loop_rings > 0.5 || (tt > 0.0 && tt < 1.0)) ? 1.0 : 0.0;
			float hc = ph * 1.08 - 0.04;
			float dh = (h - hc) + (n - 0.5) * 0.05;
			float band = exp(-dh * dh / 0.0012);
			float trail = dh < 0.0 ? exp(dh * 9.0) * 0.3 : 0.0;
			float life = smoothstep(0.0, 0.08, ph) * (1.0 - smoothstep(0.65, 1.0, ph));
			v += (band + trail) * life * on;
			hot += band * life * on;
		}
		float fl = pow(texture(noise, vec2(UV.x * 7.0, h * 0.8 - age * 1.5)).r, 3.0) * (1.0 - smoothstep(0.0, 0.45, h)) * flame * 2.5;
		float a = (v + fl) * (0.3 + 0.95 * rim);
		c = mix(col, col2, clamp(hot * 0.8 + fl * 0.5, 0.0, 1.0)) * a * 1.6;
	} else {
		vec2 p = UV * 2.0 - 1.0;
		float r = length(p);
		float ang = atan(p.y, p.x);
		float n = texture(noise, vec2(ang * 0.63662 + age * 0.1, r * 2.0 - age * 0.8)).r;
		float n2 = texture(noise, vec2(ang * 1.909859 - age * 0.15, r * 3.5 - age * 1.4)).r;
		float rr = r + (n - 0.5) * 0.07;
		float rg = (rr - 0.9) / 0.032;
		float ring = exp(-rg * rg);
		float tongue = smoothstep(0.42, 0.95, n2 + (rr - 0.5) * 0.7) * smoothstep(0.55, 0.88, rr) * (1.0 - smoothstep(0.9, 0.99, rr));
		float ws = (rr - 0.82) / 0.2;
		float wash = exp(-ws * ws) * 0.14;
		float sect = 6.2831853 / 12.0;
		float a2 = ang + age * 0.25;
		float la = a2 - floor(a2 / sect + 0.5) * sect;
		float mk_x = abs(la) * r;
		float mk_h = 0.034 * (1.0 - clamp((r - 0.66) / 0.14, 0.0, 1.0));
		float mark = smoothstep(0.006, 0.0, mk_x - mk_h) * step(0.66, r) * (1.0 - step(0.8, r));
		float a = ring * 1.2 + tongue * 0.6 + wash + mark * 0.8;
		float edge = 1.0 - smoothstep(0.96, 1.0, r);
		c = mix(col, col2, clamp(ring * 0.6 + mark * 0.5 + tongue * tongue * 0.4, 0.0, 1.0)) * a * edge * 1.4;
		env *= 0.85 + 0.15 * sin(age * 4.0);
	}
	ALBEDO = c * env * intensity;
	ALPHA = 1.0;
}
