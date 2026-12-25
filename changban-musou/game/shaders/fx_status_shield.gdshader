shader_type spatial;
render_mode unshaded, blend_add, cull_back, depth_draw_never, shadows_disabled, fog_disabled;
// Armor: a gold hex shield around the fighter. A unit sphere that the node scales to the body.
// Hex cells shimmer one by one, a glint sweeps across, and the rim glows so the body stays readable.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float fade = 1.0;
uniform float intensity = 1.0;
uniform float flash = 0.0;       // 0..1 bright pulse when the status starts
uniform vec3 col_a : source_color = vec3(1.0, 0.93, 0.62);
uniform vec3 col_b : source_color = vec3(1.0, 0.68, 0.16);
varying vec3 mp;

void vertex() {
	mp = VERTEX;
}

vec4 sh_hex(vec2 p) {
	vec2 s = vec2(1.0, 1.7320508);
	vec4 hc = floor(vec4(p, p - vec2(0.5, 1.0)) / s.xyxy) + 0.5;
	vec4 h = vec4(p - hc.xy * s, p - (hc.zw + 0.5) * s);
	return dot(h.xy, h.xy) < dot(h.zw, h.zw) ? vec4(h.xy, hc.xy) : vec4(h.zw, hc.zw + 0.5);
}

void fragment() {
	vec3 d = normalize(mp);
	vec3 n = normalize(NORMAL);
	float fres = pow(1.0 - clamp(dot(n, normalize(VIEW)), 0.0, 1.0), 2.0);
	float lon = atan(d.z, d.x);
	float lat = asin(clamp(d.y, -1.0, 1.0));
	vec2 hp = vec2(lon * 2.1, lat * 3.3);
	vec4 hx = sh_hex(hp);
	vec2 q = abs(hx.xy);
	float hd = max(dot(q, vec2(0.5, 0.8660254)), q.x);
	float edge = smoothstep(0.40, 0.5, hd);
	float rnd = fract(sin(dot(hx.zw, vec2(12.9898, 78.233))) * 43758.5453);
	float shim = pow(0.5 + 0.5 * sin(TIME * (1.6 + rnd * 2.0) + rnd * 40.0), 3.0);
	float sweep = pow(max(0.0, 1.0 - abs(fract(dot(d, vec3(0.62, 0.78, 0.0)) * 0.9 - TIME * 0.45) - 0.5) * 6.0), 2.0);
	float fill = (0.015 + 0.16 * shim) * (1.0 - edge) + sweep * 0.3 * (1.0 - edge * 0.5);
	float v = edge * (0.4 + 0.4 * shim) * (0.45 + 0.75 * fres) + fill + fres * 0.7 + sweep * edge * 0.5;
	v *= 1.0 + flash * 1.6;
	float base = smoothstep(-1.0, -0.7, d.y);
	vec3 c = mix(col_b, col_a, clamp(edge * 0.4 + shim * 0.3 + sweep + fres * 0.3, 0.0, 1.0));
	ALBEDO = c * v * intensity * fade * base;
	ALPHA = 1.0;
}
