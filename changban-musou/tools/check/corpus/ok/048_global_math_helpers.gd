class_name Ok048Math
extends RefCounted

func run(a: float, b: float, t: float) -> float:
	var r := lerpf(a, b, t)
	r = clampf(r, 0.0, 1.0)
	r = fposmod(r, 1.0)
	r = wrapf(r, 0.0, 1.0)
	r = smoothstep(0.0, 1.0, r)
	r = remap(r, 0.0, 1.0, -1.0, 1.0)
	r = snappedf(r, 0.01)
	r += randf() + float(randi_range(0, 3))
	return r
