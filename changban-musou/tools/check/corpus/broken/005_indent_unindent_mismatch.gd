class_name Cb005Ticker
extends Node

var ticks: int = 0

func step(on: bool) -> void:
    if on:
        ticks += 1
      ticks += 2  # EXPECT: error indent
