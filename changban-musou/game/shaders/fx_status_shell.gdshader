shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Ice shell of a frozen fighter. part 0: a unit sphere (the node scales it to the body) cut into crystal facets by a
// spherical Voronoi of 26 directions, with bright facet edges, rim light and frost at the feet. part 1: flat shaded crystal shards.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int part = 0;
uniform float fade = 1.0;
uniform float intensity = 1.0;
uniform vec3 inv_rad = vec3(1.6, 1.02, 1.6);      // 1 / ellipsoid radii, for the normal
uniform vec3 col_a : source_color = vec3(0.92, 0.99, 1.0);
uniform vec3 col_b : source_color = vec3(0.45, 0.78, 1.0);
uniform vec3 col_c : source_color = vec3(0.1, 0.3, 0.62);
uniform vec3 sun_dir = vec3(0.35, 0.22, 0.9);
varying vec3 mp;
varying float shard_id;

void vertex() {
	mp = VERTEX;
	shard_id = UV.x;
}

void fragment() {
	vec3 L = normalize((VIEW_MATRIX * vec4(sun_dir, 0.0)).xyz);
	vec3 V = normalize(VIEW);
	vec3 rgb = col_b;
	float a = 0.0;
	if (part == 0) {
		if (!FRONT_FACING) {
			discard;
		}
		vec3 d = normalize(mp);
		float best = -2.0;
		float second = -2.0;
		vec3 bc = vec3(0.0, 1.0, 0.0);
		float bid = 0.0;
		for (int i = 0; i < 26; i++) {
			float fi = float(i);
			float z = 1.0 - (fi + 0.5) * 0.0769231;
			float rr = sqrt(max(1.0 - z * z, 0.0));
			float ph = fi * 2.399963;
			vec3 c = vec3(cos(ph) * rr, z, sin(ph) * rr);
			float dd = dot(d, c);
			if (dd > best) {
				second = best;
				best = dd;
				bc = c;
				bid = fi;
			} else if (dd > second) {
				second = dd;
			}
		}
		float edge = 1.0 - smoothstep(0.0, 0.05, best - second);
		vec3 nw = normalize(normalize(mix(d, bc, 0.75)) * inv_rad);
		vec3 nv = normalize((VIEW_MATRIX * vec4(nw, 0.0)).xyz);
		float fres = pow(1.0 - clamp(dot(nv, V), 0.0, 1.0), 2.2);
		float nl = clamp(dot(nv, L), 0.0, 1.0);
		float spec = pow(clamp(dot(reflect(-L, nv), V), 0.0, 1.0), 22.0);
		float cr = fract(sin(bid * 12.9898) * 43758.5453);
		float hy = d.y * 0.5 + 0.5;
		float frost = smoothstep(0.8, 0.05, hy);
		float n = texture(noise, mp.xz * 0.9 + mp.y * 0.6 + 0.5).r;
		rgb = mix(col_c, col_b, 0.25 + 0.45 * nl + 0.35 * cr);
		rgb = mix(rgb, col_a, clamp(fres * 0.9 + spec + edge * 0.8 + frost * 0.3 * n, 0.0, 1.0));
		a = 0.05 + 0.16 * cr * (0.4 + nl) + 0.32 * fres + 0.5 * edge + 0.6 * spec + frost * 0.22 * (0.4 + n);
	} else {
		vec3 nv = normalize(NORMAL);
		float nl = clamp(dot(nv, L), 0.0, 1.0);
		float fres = pow(1.0 - clamp(abs(dot(nv, V)), 0.0, 1.0), 1.6);
		float spec = pow(clamp(dot(reflect(-L, nv), V), 0.0, 1.0), 18.0);
		float cr = fract(sin(shard_id * 91.7) * 43758.5453);
		rgb = mix(col_c, col_b, 0.3 + 0.55 * nl + 0.15 * cr);
		rgb = mix(rgb, col_a, clamp(fres * 0.8 + spec * 1.2, 0.0, 1.0));
		a = 0.62 + 0.25 * fres + 0.3 * spec;
	}
	ALBEDO = rgb * intensity;
	ALPHA = clamp(a, 0.0, 0.95) * fade;
}
