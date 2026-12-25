shader_type spatial;
render_mode unshaded, blend_add, cull_back, depth_draw_never, shadows_disabled, fog_disabled;
// Afterimage ghost of a fighter: a rim lit shell with a faint fill that dissolves away in noise.
// Used through FxProps (`t` 0..1 and `age` seconds come from the prop). Style parameters:
// flame = upward flow (fire), crisp = hard shards (ice), sparkle = glints (gold), rim_pow = rim width.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform vec3 col : source_color = vec3(0.5, 0.8, 1.0);
uniform vec3 col2 : source_color = vec3(1.0, 1.0, 1.0);
uniform float intensity = 1.0;
uniform float alpha0 = 1.0;
uniform float rim_pow = 2.2;
uniform float fill = 0.16;
uniform float flame = 0.0;
uniform float crisp = 0.0;
uniform float sparkle = 0.0;
uniform float t = 0.0;
uniform float age = 0.0;
varying vec3 vloc;
varying float vy;

void vertex() {
	vloc = VERTEX;
	vy = clamp(VERTEX.y / 1.9, 0.0, 1.0);
	VERTEX += NORMAL * (0.004 + 0.035 * t);
}

void fragment() {
	vec3 n = normalize(NORMAL);
	float fres = pow(1.0 - abs(dot(n, normalize(VIEW))), rim_pow);
	vec2 nuv = vec2(vloc.x * 0.9 + vloc.z * 0.7, vloc.y * 0.8 - age * (0.5 + flame * 1.6));
	float nz = texture(noise, nuv).r;
	float nz2 = texture(noise, nuv * 2.3 + vec2(0.37, 0.11)).r;
	float shard = mix(nz, floor(nz * 5.0) / 5.0 + 0.04, crisp);
	float dv = shard + (1.0 - vy) * 0.15 - t * 1.15;
	if (dv < 0.0) {
		discard;
	}
	float band = 1.0 - smoothstep(0.0, 0.12, dv);
	float fade = pow(1.0 - t, 0.8);
	float facet = mix(1.0, 0.45 + floor(nz2 * 4.0) / 3.0 * 0.9, crisp);
	vec3 c = col * (fres * 1.5 + fill * (0.6 + nz2 * 0.8) * facet);
	c += col2 * (fres * 0.35 + band * 1.6);
	c += col2 * sparkle * step(0.9, nz2) * 1.6;
	ALBEDO = c * fade * alpha0 * intensity;
	ALPHA = 1.0;
}
