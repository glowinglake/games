shader_type spatial;
void fragment() {
	int i = 0;
	switch (i) {
		case 0:
			continue; // EXPECT: error loop-control
	}
}
