shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;
// A crest of water, lava, sand or ice that rushes forward. The mesh is a flat grid of 1 x 1 m (x across, z along the travel
// direction, UV.x 0..1 across, UV.y 0 at the back and 1 at the front). The vertex stage lifts it into a wave:
// a slow rise at the back, a crest, a steep face with a lip. The CPU moves the node and sets t.
// Modes: 0 water, 1 lava, 2 sand, 3 ice.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int mode = 0;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform vec3 dims = vec3(7.0, 2.2, 3.0);     // width, height and depth in metres
uniform vec3 sun_dir = vec3(0.35, 0.22, 0.9);
uniform vec3 col_a : source_color = vec3(0.95, 1.0, 1.0);    // foam, hot
uniform vec3 col_b : source_color = vec3(0.25, 0.65, 0.95);  // body
uniform vec3 col_c : source_color = vec3(0.03, 0.15, 0.35);  // deep
varying float vh;
varying float vs;
varying float vx;
varying float cfade;

float nz(vec2 p) {
	return texture(noise, p).r;
}

void vertex() {
	float s = UV.y;
	float xw = UV.x;
	float env = 1.0 - pow(abs(xw * 2.0 - 1.0), 3.0);
	float sp_ = 0.72;
	float h = s < sp_ ? pow(s / sp_, 1.7) : 1.0 - pow((s - sp_) / (1.0 - sp_), 1.4);
	float gr = smoothstep(0.0, 0.1, t) * (1.0 - 0.6 * smoothstep(0.8, 1.0, t));
	float rough = (nz(vec2(xw * 5.0 + seed, s * 2.0 - age * 1.2)) - 0.5);
	float ridge = 1.0 + 0.15 * sin(xw * 17.0 + age * 5.0 + seed) + rough * 0.5;
	float hh = h * env * gr * ridge;
	float y = dims.y * hh;
	float lip = s > sp_ ? pow(1.0 - (s - sp_) / (1.0 - sp_), 2.0) * 0.5 * dims.y * env * gr : 0.0;
	vec3 base = vec3((xw - 0.5) * dims.x, 0.0, (s - 0.5) * dims.z + lip);
	if (mode == 3) {
		y *= 0.8 + 0.4 * step(0.5, fract(xw * 14.0 + seed));      // ice: ragged saw teeth
	}
	VERTEX = base + vec3(0.0, y + 0.03, 0.0);
	vh = hh;
	vs = s;
	vx = xw;
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	cfade = smoothstep(0.8, 3.5, distance(wp, CAMERA_POSITION_WORLD));
}

void fragment() {
	vec3 n = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
	vec3 vw = normalize(VIEW);
	if (dot(n, vw) < 0.0) {
		n = -n;
	}
	vec3 L = normalize((VIEW_MATRIX * vec4(sun_dir, 0.0)).xyz);
	float diff = clamp(dot(n, L) * 0.5 + 0.5, 0.0, 1.0);
	float fres = pow(1.0 - clamp(dot(n, vw), 0.0, 1.0), 2.5);
	float s = vs;
	float h = vh;
	float life = 1.0 - smoothstep(0.82, 1.0, t);
	float n1 = nz(vec2(vx * 6.0 + seed, s * 2.5 - age * 1.6));
	float n2 = nz(vec2(vx * 13.0, s * 6.0 - age * 3.0 + 0.4));
	vec3 c = col_b;
	float a = 0.9;
	if (mode == 0) {
		// Water: deep color at the back, light at the face, foam on the lip and in streaks.
		float foam = smoothstep(0.62, 0.9, h * 0.85 + n2 * 0.4 + (s > 0.9 ? 0.2 : 0.0)) + (1.0 - smoothstep(0.0, 0.08, s)) * smoothstep(0.35, 0.6, n1);
		float streak = smoothstep(0.55, 0.9, n1 * 0.6 + n2 * 0.55);
		c = mix(col_c, col_b, clamp(h * 1.1 + diff * 0.4 + streak * 0.2, 0.0, 1.0));
		c = mix(c, col_a, clamp(foam + fres * 0.45 + streak * 0.15, 0.0, 1.0));
		a = clamp(0.46 + fres * 0.3 + foam * 0.4, 0.0, 1.0);
	} else if (mode == 1) {
		// Lava: dark crust, cracks of glow that run with the flow, a molten lip.
		float v1 = abs(nz(vec2(vx * 4.0 + seed, s * 1.6 - age * 0.8)) - 0.5);
		float v2 = abs(nz(vec2(vx * 9.0, s * 3.5 - age * 1.5 + 0.3)) - 0.5);
		float crack = clamp((1.0 - smoothstep(0.0, 0.05, v1)) + (1.0 - smoothstep(0.0, 0.04, v2)) * 0.7, 0.0, 1.0);
		float lipg = smoothstep(0.7, 1.0, h) * (0.6 + 0.4 * n2);
		float glow = clamp(crack * 0.9 + lipg, 0.0, 1.0);
		c = mix(col_c * (0.5 + diff), mix(col_b, col_a, clamp(lipg + crack * 0.3, 0.0, 1.0)) * 2.2, glow);
		a = 0.96;
	} else if (mode == 2) {
		// Sand: a rolling bank of dust and grit. Soft on top.
		float streak = smoothstep(0.35, 0.8, n1 * 0.6 + n2 * 0.5);
		c = mix(col_c, col_b, clamp(diff * 0.7 + streak * 0.4 + h * 0.2, 0.0, 1.0));
		c = mix(c, col_a, smoothstep(0.55, 0.95, h + n2 * 0.3) * 0.5);
		a = (0.42 + 0.25 * streak) * (1.0 - smoothstep(0.7, 1.0, h + (n2 - 0.5) * 0.3) * 0.6) * smoothstep(0.1, 0.5, n1 * 0.6 + n2 * 0.5 + 0.12);   // airy: dust with gaps, not a solid block
	} else {
		// Ice: pale facets with white edges and glitter.
		float facet = fract(vx * 14.0 + seed);
		float edge_l = 1.0 - smoothstep(0.0, 0.08, min(facet, 1.0 - facet));
		float gl = pow(nz(vec2(vx * 21.0, s * 9.0 + floor(age * 3.0) * 0.37)), 14.0) * 9.0;
		c = mix(col_c, col_b, clamp(diff * 1.2 + n1 * 0.3, 0.0, 1.0));
		c = mix(c, col_a, clamp(edge_l * 0.35 + fres * 0.5 + gl + smoothstep(0.75, 1.0, h) * 0.5, 0.0, 1.0));
		a = 0.9;
	}
	ALBEDO = c * intensity;
	ALPHA = clamp(a, 0.0, 1.0) * life * cfade;
}
