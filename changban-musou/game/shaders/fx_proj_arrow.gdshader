shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Arrow and dart heads. Very cheap: no texture, no loop. A thin shaft that stays visible at any distance,
// a bright tip and a short streak behind. The node position is the middle of the shaft, the node x axis is the flight.
uniform int style = 0;                 // 0 arrow with feathers, 1 dart
uniform vec2 ext = vec2(1.0, 0.1);     // half size of the quad (m)
uniform float off_d = 0.0;             // shift of the quad centre along the flight (m)
uniform float len = 0.9;               // shaft length (m)
uniform float wid = 0.013;             // shaft half width (m)
uniform float streak = 1.0;            // streak length behind the shaft (m)
uniform float intensity = 1.0;
uniform float fade = 1.0;
uniform vec3 shaft_col : source_color = vec3(0.55, 0.38, 0.2);
uniform vec3 tip_col : source_color = vec3(1.0, 0.92, 0.72);
uniform vec3 glow_col : source_color = vec3(1.0, 0.8, 0.5);
varying vec2 vm;       // metres along the flight and across, from the node position
varying float vmw;     // half width the shaft must have at this distance (about one pixel and a half)

void vertex() {
	vec3 c = MODEL_MATRIX[3].xyz;
	vec3 d = MODEL_MATRIX[0].xyz;
	float dl = length(d);
	d = dl > 0.0001 ? d / dl : vec3(1.0, 0.0, 0.0);
	c += d * off_d;
	vec3 tc = CAMERA_POSITION_WORLD - c;
	float dist = max(length(tc), 0.01);
	tc /= dist;
	vec3 n = tc - d * dot(tc, d);
	float nl = length(n);
	n = nl > 0.0001 ? n / nl : vec3(0.0, 1.0, 0.0);
	vec3 ay = cross(n, d);
	float mw = max(wid, dist * 0.0011);
	float hy = max(ext.y, mw * 4.0);
	vec2 q = vec2(UV.x * 2.0 - 1.0, 1.0 - UV.y * 2.0);
	vec3 wp = c + d * q.x * ext.x + ay * q.y * hy;
	vm = vec2(q.x * ext.x + off_d, q.y * hy);
	vmw = mw;
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
}

void fragment() {
	float m = vm.x;
	float w = abs(vm.y);
	float mw = vmw;
	float h = len * 0.5;
	float aa = mw * 0.5;
	float in_s = step(-h, m) * step(m, h);
	float shaft = smoothstep(mw + aa, mw - aa * 0.5, w) * in_s;
	vec3 c = shaft_col * (0.8 + 0.5 * smoothstep(mw * 0.6, 0.0, w));
	float a = shaft;
	if (style == 0) {
		float fe = step(-h, m) * step(m, -h + 0.2);
		float fw = max(0.03, mw * 2.6) * (0.55 + 0.45 * (m + h) / 0.2);
		float feather = smoothstep(fw, fw * 0.55, w) * fe;
		c = mix(c, vec3(0.9, 0.9, 0.85), feather);
		a = max(a, feather * 0.9);
		// steel head
		float hd = step(h - 0.08, m) * step(m, h) * smoothstep(mw * 2.2, mw * 0.6, w);
		c = mix(c, vec3(0.8, 0.85, 0.9), hd);
		a = max(a, hd);
	}
	// bright glint at the tip
	float tipd = length(vec2((m - h) / (0.05 + mw * 2.0), vm.y / (mw * 2.5 + 0.01)));
	float tip = exp(-tipd * tipd);
	c = mix(c, tip_col * 2.2, clamp(tip * 1.1, 0.0, 1.0));
	a = max(a, tip);
	// soft streak behind
	float sb = clamp((-h - m) / max(streak, 0.01), 0.0, 1.0);
	float st = step(m, -h) * pow(1.0 - sb, 1.6) * smoothstep(mw * 2.2, 0.0, w) * 0.34;
	c = mix(glow_col * 1.1, c, clamp(a, 0.0, 1.0));
	a = max(a, st);
	ALBEDO = c * intensity;
	ALPHA = clamp(a * fade, 0.0, 1.0);
}
