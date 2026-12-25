// Real Han characters for effects (the 40 glyph_*.png of assets/world/tex, packed by Fx.glyph_atlas() into one 8 x 5 atlas).
// No made up strokes anywhere: random strokes can form shapes that must never appear in the game.
// The material needs the uniform `glyphs`; without it (default black) no character is drawn.
uniform sampler2D glyphs : filter_linear_mipmap, hint_default_black;

// Coverage 0..1 of one character. p is in -1..1 (+y up). id picks the character (any float).
float han_cov(vec2 p, float id) {
	float k = floor(mod(abs(id) * 7.31 + 0.5, 40.0));
	vec2 cell = vec2(mod(k, 8.0), floor(k / 8.0));
	vec2 q = clamp(vec2(p.x, -p.y) * 0.5 + 0.5, 0.004, 0.996);
	float inside = step(max(abs(p.x), abs(p.y)), 1.0);
	return textureLod(glyphs, (cell + q) / vec2(8.0, 5.0), 0.0).r * inside;
}

// Same contract as the old stroke distance: small inside the strokes of the character, 0.3 away from them.
float fxglyph(vec2 p, float seed) {
	return 0.3 * (1.0 - han_cov(p * 0.82, seed));
}
