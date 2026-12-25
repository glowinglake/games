shader_type spatial;
void vertex() {
	float d = dFdx(VERTEX.x); // EXPECT: error stage-restricted
	VERTEX.y += d;
}
