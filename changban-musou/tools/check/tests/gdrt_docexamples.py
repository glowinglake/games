"""Run the `print(...)  # Prints ...` examples of the Godot 4.8 class reference against gdrt.

The documentation is an independent oracle for text formats and results. We translate the tiny GDScript subset used by those
examples (var, assignment, print, calls, operators) to Python and compare the printed text with the documented one.
Blocks that need anything we do not model (signals, arrays of nodes, C# ...) are skipped; `run()` returns what was checked.
"""
from __future__ import annotations

import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)

from gdrt import vec, xform, color  # noqa: E402
import gdrt_xmlwalk  # noqa: E402,F401  (sets sys.path)

XML_DIR = os.path.join(HERE, "..", "data", "xml_src")


def gd_str(v) -> str:
    """str() as GDScript's print does, for the types of this test."""
    if v is None:
        return "<null>"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if type(v) is float:
        return vec.num(v)
    return str(v)


def namespace():
    ns = {}
    for m in (vec, xform, color):
        for n in dir(m):
            o = getattr(m, n)
            if isinstance(o, type) and not n.startswith("_"):
                ns[n] = o
    ns.update(PI=math.pi, TAU=math.tau, INF=math.inf, NAN=math.nan, true=True, false=False, null=None)
    ns.update(sin=math.sin, cos=math.cos, tan=math.tan, sqrt=math.sqrt, deg_to_rad=math.radians, rad_to_deg=math.degrees,
              abs=abs, min=min, max=max, int=int, float=float, str=gd_str)
    return ns


_TYPES = ("Vector2", "Vector2i", "Vector3", "Vector3i", "Vector4", "Vector4i", "Rect2", "Rect2i", "AABB", "Plane",
          "Quaternion", "Basis", "Transform2D", "Transform3D", "Projection", "Color")


def _blocks(text: str):
    """Yield the GDScript code blocks of an XML description."""
    for m in re.finditer(r"\[gdscript[^\]]*\](.*?)\[/gdscript\]", text, re.S):
        yield m.group(1)
    # plain codeblocks (not followed by [gdscript]/[csharp] variants)
    for m in re.finditer(r"\[codeblock[^\]]*\](.*?)\[/codeblock\]", text, re.S):
        yield m.group(1)


def _translate(line: str) -> str:
    line = line.strip()
    line = re.sub(r"^var\s+(\w+)\s*(:\s*\w+)?\s*(:=|=)\s*", r"\1 = ", line)
    line = re.sub(r"\btrue\b", "True", line)
    line = re.sub(r"\bfalse\b", "False", line)
    line = re.sub(r"\bnull\b", "None", line)
    line = re.sub(r"\bnot\b", "not", line)
    return line


def run(types=_TYPES):
    """-> (checked, mismatches, skipped_blocks): mismatches are (type, expression, got, documented)."""
    import xml.etree.ElementTree as ET
    checked = 0
    mism = []
    skipped = 0
    for tname in types:
        path = os.path.join(XML_DIR, f"doc__classes__{tname}.xml")
        root = ET.parse(path).getroot()
        texts = [d.text or "" for d in root.iter("description")]
        for text in texts:
            for blk in _blocks(text):
                ns = namespace()
                try:
                    results = []
                    for raw in blk.splitlines():
                        s = raw.strip()
                        if not s or s.startswith("#") or s.startswith("func ") or s.startswith("if ") or s.startswith("for "):
                            continue
                        m = re.match(r"^print\((.*)\)\s*#\s*(?:Prints|Returns|Output)?\s*(.*)$", s)
                        if m:
                            expr, doc = m.group(1), m.group(2).strip()
                            doc = re.sub(r"\s*\(.*$", "", doc) if doc.endswith(")") is False and "(" in doc and not doc.startswith("(") else doc
                            val = eval(_translate(expr), ns)  # noqa: S307
                            results.append((expr, gd_str(val), doc))
                            continue
                        if s.startswith("print("):
                            eval(_translate(s), ns)  # noqa: S307
                            continue
                        stmt = _translate(s.split("#")[0])
                        if not stmt:
                            continue
                        if re.match(r"^\w+(\.\w+)*\s*(=|\+=|-=|\*=)", stmt):
                            exec(stmt, ns)  # noqa: S102
                        else:
                            eval(stmt, ns)  # noqa: S307
                except Exception:  # noqa: BLE001
                    skipped += 1
                    continue
                for expr, got, doc in results:
                    doc_clean = doc.strip()
                    if not doc_clean:
                        continue
                    checked += 1
                    if got != doc_clean:
                        mism.append((tname, expr, got, doc_clean))
    return checked, mism, skipped


if __name__ == "__main__":
    c, mm, sk = run()
    print(f"checked {c} documented outputs, {len(mm)} differ, {sk} blocks skipped")
    for t, e, g, d in mm:
        print(f"  {t}: {e}  ->  got {g!r}, docs say {d!r}")
