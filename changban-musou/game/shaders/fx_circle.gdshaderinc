// Small 2D helpers shared by the storm, circle and banner shaders (family FxStorm).
// Include with: #include "res://shaders/fx_circle.gdshaderinc"
#include "res://shaders/fx_han.gdshaderinc"

float fxh(vec2 v) {
	return fract(sin(dot(v, vec2(12.9898, 78.233))) * 43758.5453);
}

float fxh1(float x) {
	return fract(sin(x * 127.1 + 311.7) * 43758.5453);
}

vec2 fxrot(vec2 p, float a) {
	float c = cos(a);
	float s = sin(a);
	return vec2(c * p.x - s * p.y, s * p.x + c * p.y);
}

// Distance to the segment a-b.
float fxseg(vec2 p, vec2 a, vec2 b) {
	vec2 pa = p - a;
	vec2 ba = b - a;
	float h = clamp(dot(pa, ba) / max(dot(ba, ba), 0.00001), 0.0, 1.0);
	return length(pa - ba * h);
}

// Signed distance to a box with half size h.
float fxbox(vec2 p, vec2 h) {
	vec2 d = abs(p) - h;
	return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0);
}

// Pixel coverage of a shape from its signed distance d (negative inside) and an edge half width in the same unit.
float fxcov(float d) {
	float aa = max(fwidth(d), 0.0004);
	return clamp(0.5 - d / aa, 0.0, 1.0);
}

// The same with the edge width given by the caller (px, in the unit of d). Use it where the shape repeats around
// a center: fwidth() jumps at the seams of a repeat and draws thin lines there.
float fxcovp(float d, float px) {
	return clamp(0.5 - d / px, 0.0, 1.0);
}

