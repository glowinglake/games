class_name Cb126Names
extends RefCounted

func run(nums: Array[int]) -> void:
	for s: String in nums:  # EXPECT: error iterate
		print(s)
