shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Base marker, quiet version. One mesh: a ground plane (COLOR.r = 0) and an open tube for the haze column (COLOR.r = 1).
// Ground: a thin worn ring (0.25 m, soft, alpha 0.35, broken up by noise), a capture arc in the other side's colour,
// and a soft ring that runs out when the owner changes. Column: an 8 % haze that is only visible from far away
// (zero within 25 m of the camera, full from 40 m).
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float radius = 9.0;      // base radius in metres
uniform float col_r = 2.5;       // haze radius
uniform float col_h = 36.0;      // haze height
uniform float progress = 0.0;    // 0..1 capture arc
uniform float flash = 0.0;       // 1..0 after the owner changes
uniform float fade = 1.0;
uniform float ring_alpha = 0.35;
uniform float haze_alpha = 0.08;
uniform float near_dist = 25.0;  // the haze is gone below this camera distance
uniform float far_dist = 40.0;   // and complete from here
uniform vec3 own_col : source_color = vec3(0.25, 0.55, 1.0);
uniform vec3 opp_col : source_color = vec3(1.0, 0.25, 0.18);
varying float part;
varying float vh;

void vertex() {
	part = COLOR.r;
	vh = UV.y;
	if (part > 0.5) {
		// The haze column is switched off for good (lead, 04:03: from 40 m it showed as a red half ellipse above the horizon): collapse it to a point.
		VERTEX = vec3(0.0, -1000.0, 0.0);
	} else {
		VERTEX.xz *= radius * 1.12;
		VERTEX.y += 0.06;
	}
}

// Dusty, not neon: pull the colour toward grey and keep it dark.
vec3 dusty(vec3 c) {
	float l = dot(c, vec3(0.3, 0.59, 0.11));
	return mix(c, vec3(l), 0.35) * 0.85;
}

void fragment() {
	vec3 c = dusty(own_col);
	float a = 0.0;
	if (part < 0.5) {
		vec2 p = UV * 2.0 - 1.0;
		float rn = length(p) * 1.12;
		float dm = (rn - 1.0) * radius;                 // metres from the ring line, inside is negative
		float a01 = fract(atan(p.x, -p.y) / 6.2831853);
		// Wear: gaps and thin spots, about 0.6 m across.
		vec2 wuv = UV * radius * 0.75;
		float w = texture(noise, wuv).r * 0.65 + texture(noise, wuv * 3.1 + 0.37).r * 0.35;
		float wear = smoothstep(0.34, 0.62, w);
		wear = 0.25 + 0.75 * wear;
		float ring = smoothstep(0.125, 0.05, abs(dm));           // 0.25 m wide, soft edge
		float arc_on = step(a01, progress) * step(0.001, progress);
		// The capture arc is a slightly wider line, just inside the ring.
		float arc = smoothstep(0.17, 0.07, abs(dm + 0.3)) * arc_on;
		float arc_end = smoothstep(0.03, 0.0, abs(a01 - progress)) * step(0.001, progress) * smoothstep(0.17, 0.07, abs(dm + 0.3));
		a = ring * wear * ring_alpha;
		a = max(a, (arc + arc_end * 0.5) * wear * min(ring_alpha * 1.3, 0.6));
		c = mix(c, dusty(opp_col), clamp(arc * 1.5 + arc_end, 0.0, 1.0));
		// Owner change: a soft ring runs out over the ground.
		float fr = (1.0 - flash) * 1.05 + 0.02;
		float fring = smoothstep(0.55, 0.0, abs(rn - fr) * radius) * flash;
		float fmask = 1.0 - smoothstep(0.96, 1.1, rn);
		a = max(a, fring * fmask * 0.5);
		c = mix(c, vec3(0.9, 0.85, 0.75), clamp(fring * 0.5, 0.0, 0.6));
		a *= fade;
	} else {
		float y = vh;
		float dens = pow(clamp(abs(dot(normalize(NORMAL), normalize(VIEW))), 0.0, 1.0), 1.4);   // soft at the silhouette
		float n = texture(noise, vec2(UV.x * 2.0, y * 0.25 - TIME * 0.05)).r;
		float env = pow(1.0 - y, 1.3) * smoothstep(0.0, 0.04, y);
		// Camera distance on the ground plane: nothing close by, full far away.
		vec2 d2 = MODEL_MATRIX[3].xz - CAMERA_POSITION_WORLD.xz;
		float far_k = smoothstep(near_dist, far_dist, length(d2));
		a = haze_alpha * env * (0.6 + 0.4 * n) * dens * far_k * (1.0 + flash * 1.5) * fade;
		c = mix(dusty(own_col), vec3(0.9, 0.88, 0.82), 0.3);
	}
	ALBEDO = c;
	ALPHA = clamp(a, 0.0, 1.0);
}
