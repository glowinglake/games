#!/usr/bin/env python3
"""Re-saves the preview sheets as 8 bit RGB PNG with optimisation (smaller files). Run after build_all.py (system python, needs Pillow)."""
import glob, os
from PIL import Image
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "docs", "reports", "world_previews", "buildings")
for f in sorted(glob.glob(os.path.join(d, "*.png"))):
    im = Image.open(f).convert("RGB")
    im.save(f, optimize=True, compress_level=9)
print("done", len(glob.glob(os.path.join(d, "*.png"))))
