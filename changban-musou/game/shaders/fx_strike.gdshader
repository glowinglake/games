shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// The mark that a strike from the sky leaves on the ground (a PlaneMesh of 2 x 2 m, scaled by the CPU). t goes 0 to 1.
// Modes: 0 lightning (burnt star with glowing veins), 1 fire (crater with a molten rim), 2 light (golden glow and a ring
// that runs out), 3 ice (a frost star).
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int mode = 0;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform vec3 col_a : source_color = vec3(1.0, 1.0, 1.0);     // hot
uniform vec3 col_b : source_color = vec3(0.6, 0.7, 1.0);     // glow
uniform vec3 col_c : source_color = vec3(0.03, 0.03, 0.05);  // burnt ground

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	if (r > 1.0) {
		discard;
	}
	float ang = atan(p.y, p.x);
	float n1 = texture(noise, p * 1.3 + seed).r;
	float n2 = texture(noise, p * 3.1 + seed * 1.7).r;
	float fadein = smoothstep(0.0, 0.03, t);
	float fadeout = 1.0 - smoothstep(0.55, 1.0, t);
	float heat = exp(-age * 2.0);
	vec3 c = col_c;
	float a = 0.0;
	float gl = 0.0;
	if (mode == 0) {
		float burn = smoothstep(0.95, 0.05, r + (n1 - 0.5) * 0.5);
		float spokes = pow(abs(sin(ang * 7.0 + n2 * 6.0 + seed * 5.0)), 16.0) * smoothstep(1.0, 0.1, r + (n1 - 0.5) * 0.4);
		float dot_ = exp(-r * r * 40.0);
		gl = clamp(spokes * 0.9 + dot_, 0.0, 1.0) * heat;
		a = clamp(burn * 0.65 + spokes * 0.5, 0.0, 1.0);
		c = mix(col_c, mix(col_b, col_a, dot_ + spokes * 0.4) * 2.0, gl);
	} else if (mode == 1) {
		float pit = smoothstep(0.85, 0.2, r + (n1 - 0.5) * 0.35);
		float rimr = 0.62 + (n1 - 0.5) * 0.2;
		float rim = exp(-pow((r - rimr) / 0.09, 2.0));
		float cells = smoothstep(0.45, 0.65, n2 + (1.0 - r) * 0.2);
		gl = clamp(rim * (0.5 + n2) + cells * smoothstep(0.55, 0.0, r) * 0.7, 0.0, 1.0) * heat;
		a = clamp(pit * 0.75 + rim * 0.6, 0.0, 1.0) * smoothstep(1.0, 0.8, r);
		c = mix(col_c, mix(col_b, col_a, clamp(rim + cells * 0.5, 0.0, 1.0)) * 2.0, gl);
	} else if (mode == 2) {
		float rr = 1.0 - pow(1.0 - clamp(t * 2.2, 0.0, 1.0), 2.5);
		float ring = exp(-pow((r - rr * 0.95) / 0.05, 2.0)) * (1.0 - clamp(t * 1.4, 0.0, 1.0));
		float disc = exp(-r * r * 4.0) * (1.0 - clamp(t * 1.1, 0.0, 1.0));
		float cross_ = (exp(-abs(p.x) * 30.0) + exp(-abs(p.y) * 30.0)) * smoothstep(1.0, 0.0, r) * 0.5 * (1.0 - clamp(t * 1.3, 0.0, 1.0));
		gl = clamp(ring + disc * 0.7 + cross_, 0.0, 1.0);
		a = clamp(gl, 0.0, 1.0);
		c = mix(col_b, col_a, clamp(disc + ring * 0.6, 0.0, 1.0)) * 2.0;
		fadeout = 1.0;
	} else {
		float st = pow(abs(sin(ang * 3.0 + 0.2)), 12.0) * smoothstep(1.0, 0.0, r) + pow(abs(sin(ang * 6.0 + n2 * 2.0)), 24.0) * smoothstep(0.8, 0.0, r) * 0.6;
		float disc = smoothstep(0.9, 0.2, r + (n1 - 0.5) * 0.5);
		float sparkle = pow(texture(noise, p * 7.0 + floor(age * 3.0) * 0.37).r, 12.0) * 10.0;
		a = clamp(disc * 0.6 + st * 0.7, 0.0, 1.0);
		gl = clamp(st + sparkle * disc, 0.0, 1.0);
		c = mix(col_b, col_a, gl) * (1.0 + sparkle * 0.5);
		c = mix(col_c, c, 0.9);
	}
	ALBEDO = c * intensity;
	ALPHA = a * fadein * fadeout;
}
