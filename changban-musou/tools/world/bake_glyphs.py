#!/usr/bin/env python3
"""bake_glyphs.py: banner glyph textures (owner: weather). White character on transparent ground, 512 px, glyph about 60 percent of the
image and centred (the size of tex/glyph_cao.png). Only the PNGs are shipped, the font is never copied.

  python3 -I tools/world/bake_glyphs.py [--out next/game/assets/world/tex] [--sheet /tmp/glyphs.png] [--force]
Then:  python3 -I tools/world/make_import.py next/game/assets/world/tex --match 'glyph_*.png'
Existing files are kept unless --force (glyph_cao.png and glyph_wei.png are the approved ones).
Font: macOS Songti TC Bold (/System/Library/Fonts/Songti.ttc, index 2). Set GLYPH_FONT to use another font file.
"""
import argparse
import os

from PIL import Image, ImageDraw, ImageFont

GLYPHS = {
    "cao": "曹", "wei": "魏", "liu": "劉", "shu": "蜀", "zhao": "趙", "guan": "關", "zhang": "張", "ma": "馬", "zhuge": "諸",
    "sun": "孫", "wu": "吳", "zhou": "周", "huang": "黃", "tian": "天", "dong": "董", "yuan": "袁", "lu": "呂", "han": "漢",
    "xu": "許", "xiahou": "夏",
}
FONT = os.environ.get("GLYPH_FONT", "/System/Library/Fonts/Songti.ttc")
N = 512
TARGET = 318          # height or width of the glyph box in pixels


def render(ch):
    font = ImageFont.truetype(FONT, 400, index=2)
    probe = Image.new("L", (900, 900), 0)
    d = ImageDraw.Draw(probe)
    d.text((100, 100), ch, font=font, fill=255)
    bb = probe.getbbox()
    if bb is None:
        raise SystemExit("glyph %s is missing in %s" % (ch, FONT))
    g = probe.crop(bb)
    k = TARGET / max(g.size)
    g = g.resize((max(1, round(g.size[0] * k)), max(1, round(g.size[1] * k))), Image.LANCZOS)
    mask = Image.new("L", (N, N), 0)
    mask.paste(g, ((N - g.size[0]) // 2, (N - g.size[1]) // 2))
    out = Image.new("RGBA", (N, N), (255, 255, 255, 0))
    out.putalpha(mask)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.abspath(os.path.join(here, "..", ".."))
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(root, "next", "game", "assets", "world", "tex"))
    ap.add_argument("--sheet", default="")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    done = []
    for name, ch in GLYPHS.items():
        path = os.path.join(a.out, "glyph_%s.png" % name)
        if os.path.exists(path) and not a.force:
            done.append((name, path, False))
            continue
        render(ch).save(path, optimize=True)
        done.append((name, path, True))
    print(", ".join("%s%s" % (n, "" if w else " (kept)") for n, _, w in done))
    if a.sheet:
        cols = 5
        cell = 160
        rows = (len(done) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * cell, rows * cell), (150, 40, 30))
        for i, (n, path, _) in enumerate(done):
            g = Image.open(path).convert("RGBA").resize((cell, cell), Image.LANCZOS)
            sheet.paste(g, ((i % cols) * cell, (i // cols) * cell), g)
        sheet.save(a.sheet)


if __name__ == "__main__":
    main()
