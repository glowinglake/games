// Slash strokes: a crescent wave, a sweeping arc or ring, and cut lines (X, claws, flurry).
// Shared by fx_slash_wave.gdshader (adds light) and fx_slash_wave_mix.gdshader (alpha blend: ink, dark smoke).
// The shader that includes this file must declare `const bool MIXED` and include fx_slash_style.gdshaderinc first. The mesh is a 2 x 2 plane (UV 0..1).
// kind 0: crescent. Local +x is the travel direction.
// kind 1: arc band around the center. Local +x is the middle of the arc. The head runs from one end to the other.
// kind 2: cut lines (nl = 1 one cut, 2 an X, 3 three claw scratches). Meant for the camera facing mode.
uniform int kind = 0;
uniform float t = 0.0;
uniform float age = 0.0;
uniform vec3 col_hot : source_color = vec3(3.0, 2.6, 1.9);
uniform vec3 col_body : source_color = vec3(0.9, 1.5, 3.0);
uniform float intensity = 1.0;
uniform float cut = 0.3;        // crescent: depth of the cut
uniform float arc_h = 1.4;      // arc: half angle in radians
uniform float taper = 1.0;      // arc: 1 = the ends get thin, 0 = a ring
uniform float flip = 0.0;       // arc: 1 = the head runs the other way
uniform float draw = 0.35;      // arc, cuts: part of the life the head needs to run
uniform int nl = 1;             // cuts: number of lines
uniform float bend = 0.1;       // cuts: curve
uniform float stag = 0.12;      // cuts: delay between lines
uniform float face_cam = 0.0;   // 1: the quad turns to the camera
uniform float roll = 0.0;       // camera facing quad: turn in the plane
varying float cam_fade;

void vertex() {
	vec3 c = MODEL_MATRIX[3].xyz;
	cam_fade = smoothstep(0.8, 3.0, distance(CAMERA_POSITION_WORLD, c));
	if (face_cam > 0.5) {
		float sx = length(MODEL_MATRIX[0].xyz);
		float sz = length(MODEL_MATRIX[2].xyz);
		vec3 to_cam = normalize(CAMERA_POSITION_WORLD - c);
		vec3 side = cross(vec3(0.0, 1.0, 0.0), to_cam);
		side = length(side) > 0.001 ? normalize(side) : vec3(1.0, 0.0, 0.0);
		vec3 up = cross(to_cam, side);
		vec2 q = vec2(VERTEX.x * sx, VERTEX.z * sz);
		float cr = cos(roll);
		float sr = sin(roll);
		q = vec2(cr * q.x - sr * q.y, sr * q.x + cr * q.y);
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(c + side * q.x + up * q.y, 1.0);
	} else {
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * MODEL_MATRIX * vec4(VERTEX, 1.0);
	}
}

// One cut: a leaf shaped stroke along local x. The head runs from -1 to 1. Returns the coverage.
float cut_line(vec2 p, float ang, float off, float L, float hw, float bd, float delay, out float x, out float b, out float lead) {
	float ca = cos(ang);
	float sa = sin(ang);
	vec2 q = vec2(ca * p.x + sa * p.y, -sa * p.x + ca * p.y);
	q.y -= off;
	float s = q.x / L;
	q.y -= bd * (1.0 - s * s);
	float w = hw * pow(max(1.0 - s * s, 0.0), 0.6);
	b = clamp(q.y / max(w, 0.0001), -1.2, 1.2);
	float cov = (1.0 - smoothstep(0.75, 1.0, abs(b))) * step(abs(s), 1.0);
	float tt = clamp((t - delay) / max(draw, 0.01), 0.0, 1.0);
	tt = 1.0 - pow(1.0 - tt, 2.0);
	float head = mix(-1.0, 1.0, tt);
	float behind = head - s;
	float vis = smoothstep(-0.03, 0.0, behind) * step(delay, t);
	lead = exp(-abs(behind) * 22.0) * step(delay, t) * (1.0 - smoothstep(0.7, 1.0, tt));
	x = s * L / max(hw, 0.01) * 0.6;
	return cov * vis * mix(0.3, 1.0, exp(-max(behind, 0.0) * 1.1));
}

// rgb = color, a = alpha (alpha blend) or 1 (additive).
vec4 slash_color(vec2 uv) {
	vec2 p = uv * 2.0 - 1.0;
	float shape = 0.0;
	float x = 0.0;
	float b = 0.0;
	float rim = 0.0;
	float env = 1.0;
	float mot = 1.0;
	if (kind == 0) {
		float r = length(p);
		float rc = length(p + vec2(cut, 0.0));
		float dout = 0.97 - r;
		float din = rc - 0.92;
		shape = smoothstep(0.0, 0.05, dout) * smoothstep(0.0, 0.07, din);
		float thick = max(dout + din, 0.001);
		b = clamp(din / thick * 2.0 - 1.0, -1.0, 1.0);
		x = atan(p.y, p.x) * 2.4;
		rim = smoothstep(0.55, 0.99, r);
		float tipfade = 1.0 - smoothstep(0.6, 1.0, abs(p.y));
		env = pow(1.0 - t, 1.5) * smoothstep(0.0, 0.05, t) * (0.35 + tipfade * 0.65);
		float st = sn(vec2(p.x * 0.5 - t * 1.6, p.y * 5.0));
		float st2 = sn(vec2(p.x * 0.9 - t * 2.4, p.y * 11.0 + 3.0));
		mot = 0.3 + 1.8 * st * st2;
	} else if (kind == 1) {
		float r = length(p);
		float th = atan(p.y, p.x);
		float u = th / max(arc_h, 0.1) * (1.0 - 2.0 * flip);
		float rb = (r - 0.72) / 0.28;
		float wu = max(1.0 - taper * pow(abs(u), 2.5), 0.06);
		float rbn = (rb - 0.5) / wu + 0.5;
		float band = smoothstep(0.0, 0.3, rbn) * smoothstep(1.0, 0.7, rbn);
		float inside = arc_h > 3.0 ? 1.0 : 1.0 - smoothstep(0.96, 1.0, abs(u));
		float tt = clamp(t / max(draw, 0.01), 0.0, 1.0);
		tt = 1.0 - pow(1.0 - tt, 2.0);
		float head = mix(-1.0, 1.0, tt);
		float behind = (head - u) * arc_h;
		float vis = smoothstep(-0.03, 0.0, behind);
		float k = exp(-max(behind, 0.0) * 1.3);
		shape = band * inside * vis * mix(0.25, 1.0, k);
		b = clamp((rb - 0.5) / wu * 2.0, -1.0, 1.0);
		x = th * r * 4.5;
		rim = exp(-abs(behind) * 14.0) * (1.0 - smoothstep(0.85, 1.0, tt)) + smoothstep(0.3, 1.0, rbn) * 0.6;
		env = (1.0 - smoothstep(draw * 0.8, 1.0, t)) * smoothstep(0.0, 0.04, t);
	} else {
		float lead = 0.0;
		float x0 = 0.0;
		float b0 = 0.0;
		float l0 = 0.0;
		float cv = 0.0;
		if (nl == 1) {
			cv = cut_line(p, 0.7854, 0.0, 0.94, 0.11, bend, 0.0, x0, b0, l0);
		} else if (nl == 2) {
			cv = cut_line(p, 0.7854, 0.0, 0.94, 0.1, bend, 0.0, x0, b0, l0);
			float x1 = 0.0;
			float b1 = 0.0;
			float l1 = 0.0;
			float c1 = cut_line(p, -0.7854, 0.0, 0.94, 0.1, -bend, stag, x1, b1, l1);
			if (c1 > cv) {
				cv = c1;
				x0 = x1;
				b0 = b1;
				l0 = l1;
			}
			l0 = max(l0, l1 * step(0.001, c1));
		} else {
			cv = cut_line(p, 1.0, -0.42, 0.78, 0.07, bend, 0.0, x0, b0, l0);
			float x1 = 0.0;
			float b1 = 0.0;
			float l1 = 0.0;
			float c1 = cut_line(p, 1.0, 0.0, 0.94, 0.075, bend, stag * 0.5, x1, b1, l1);
			if (c1 > cv) {
				cv = c1;
				x0 = x1;
				b0 = b1;
				l0 = l1;
			}
			float x2 = 0.0;
			float b2 = 0.0;
			float l2 = 0.0;
			float c2 = cut_line(p, 1.0, 0.42, 0.78, 0.07, bend, stag, x2, b2, l2);
			if (c2 > cv) {
				cv = c2;
				x0 = x2;
				b0 = b2;
				l0 = l2;
			}
		}
		shape = cv;
		x = x0;
		b = b0;
		lead = l0;
		rim = lead * 1.2;
		env = (1.0 - smoothstep(0.4, 1.0, t)) * smoothstep(0.0, 0.03, t);
	}
	vec4 sf = stroke_style(x, b, t);
	float cf = cam_fade * env * intensity;
	float bodyv = shape * sf.x * sf.y * mot;
	float hotv = shape * sf.x * (sf.z + rim * rim * 0.9 * (0.5 + 0.5 * sf.x));
	if (MIXED) {
		float rim6 = pow(clamp(rim, 0.0, 1.0), 6.0);
		float cov = clamp(shape * sf.x * sf.w * env * cam_fade, 0.0, 1.0);
		float hv = clamp(shape * sf.x * (sf.z + rim6 * 0.15) * cf, 0.0, 1.0);
		vec3 c = mix(col_body, col_hot, hv);
		return vec4(c, max(cov, hv));
	}
	vec3 c = col_body * bodyv * 0.35 + col_hot * hotv * 0.22;
	return vec4(c * cf, 1.0);
}
