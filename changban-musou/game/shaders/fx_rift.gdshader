shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// A tear of light: a slit in the air that opens fast, burns white-hot with colored jagged edges, and snaps shut.
// A unit quad that turns around the vertical axis to face the camera. The prop scale is the quad size in metres
// (the slit is about 0.8 of the height). `tilt` turns it in the view plane (a claw cut, a slanted cut), `curve` bends it.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform float tilt = 0.0;
uniform float curve = 0.0;
uniform float jag = 0.35;
uniform float slit = 0.16;
uniform float open_t = 0.12;
uniform float close_t = 0.5;
uniform vec3 col_a : source_color = vec3(1.0, 1.0, 1.0);
uniform vec3 col_b : source_color = vec3(0.5, 0.8, 1.0);
varying float cam_fade;

void vertex() {
	vec3 center = MODEL_MATRIX[3].xyz;
	vec3 to_cam = CAMERA_POSITION_WORLD - center;
	to_cam.y = 0.0;
	to_cam = length(to_cam) > 0.001 ? normalize(to_cam) : vec3(0.0, 0.0, 1.0);
	vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), to_cam));
	float sx = length(MODEL_MATRIX[0].xyz);
	float sy = length(MODEL_MATRIX[1].xyz);
	vec2 q = VERTEX.xy * vec2(sx, sy);
	float c = cos(tilt);
	float s = sin(tilt);
	q = vec2(c * q.x - s * q.y, s * q.x + c * q.y);
	vec3 wp = center + side * q.x + vec3(0.0, 1.0, 0.0) * q.y;
	cam_fade = smoothstep(0.8, 3.0, distance(wp, CAMERA_POSITION_WORLD));
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
}

void fragment() {
	vec2 p = vec2(UV.x * 2.0 - 1.0, 1.0 - UV.y * 2.0);
	float k = clamp(t, 0.0, 1.0);
	float open = smoothstep(0.0, open_t, k) * (1.0 - smoothstep(close_t, 1.0, k));
	float yy = clamp(abs(p.y) / 0.82, 0.0, 1.0);
	float prof = pow(max(1.0 - yy * yy, 0.0), 0.8);
	float j1 = texture(noise, vec2(p.y * 1.3 + seed, 0.17 + age * 0.1)).r - 0.5;
	float j2 = texture(noise, vec2(p.y * 2.6 + seed * 2.0, 0.6)).r - 0.5;
	float x = p.x - curve * p.y * p.y + j1 * jag * 0.22 * prof;
	float hw = open * slit * prof * (1.0 + j2 * jag * 1.4);
	float d = abs(x) - hw;
	float inside = smoothstep(0.012, -0.012, d);
	float depth = 1.0 - clamp(abs(x) / max(hw, 0.0001), 0.0, 1.0);
	float core = inside * (0.45 + 0.9 * depth);
	float fz = d / 0.035;
	float fringe = exp(-fz * fz) * open * (0.5 + prof);
	float halo = exp(-max(d, 0.0) * 8.0) * open * (0.15 + 0.45 * prof);
	float hair = exp(-abs(x) * 90.0) * smoothstep(1.0, 0.72, abs(p.y)) * (0.25 + 0.75 * smoothstep(0.0, open_t * 2.0, k));
	float lens = exp(-abs(p.y) * 12.0) * exp(-abs(p.x) * 1.6) * open * 0.55;
	float rays = texture(noise, vec2(p.y * 3.0 + seed, 0.35 + age * 0.3)).r;
	float leak = exp(-max(d, 0.0) * 3.5) * open * pow(rays, 2.0) * 0.5 * prof;
	float burst = exp(-k * 9.0);
	float v = core * 1.8 + fringe * 1.2 + halo + hair * 0.9 + lens + leak + burst * halo * 2.0;
	float hot = clamp(core * 1.1 + burst * 0.5 + hair * 0.5, 0.0, 1.0);
	vec3 c = mix(col_b, col_a, hot);
	float edge = smoothstep(1.0, 0.8, abs(p.x)) * smoothstep(1.0, 0.85, abs(p.y));
	ALBEDO = c * v * intensity * cam_fade * edge;
	ALPHA = 1.0;
}
