shader_type spatial;
#define SQUARE(x) ((x) * (x))
#define STEPS 4
#define USE_TINT
#ifdef USE_TINT
uniform vec3 tint : source_color = vec3(1.0);
#else
uniform vec3 tint2;
#endif
#if STEPS > 2 && defined(USE_TINT)
const float EXTRA = 1.0;
#elif STEPS > 1
const float EXTRA = 2.0;
#else
const float EXTRA = 3.0;
#endif
#ifndef MISSING
#define LOCAL_SCALE 0.5
#endif
void fragment() {
	float s = 0.0;
	for (int i = 0; i < STEPS; i++) {
		s += SQUARE(float(i));
	}
	ALBEDO = tint * (s + EXTRA) * LOCAL_SCALE;
}
#undef USE_TINT
