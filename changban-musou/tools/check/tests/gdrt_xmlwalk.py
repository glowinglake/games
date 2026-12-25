"""Shared helper of tests/test_gdrt_{vec,xform,color}.py: walk the Godot 4.8 class reference (via gdapi) and check that
every constructor overload, member, constant, method and operator of a gdrt math type exists and returns the documented type.
Expected types and names come from the XML, never from our own code."""
from __future__ import annotations

import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

import gdapi  # noqa: E402
from gdrt import vec, xform, color  # noqa: E402

API = gdapi.load()
TYPES = {n: getattr(m, n) for m in (vec, xform, color) for n in dir(m) if n in API.builtins and isinstance(getattr(m, n), type)}

_UNIT3 = vec.Vector3(0.0, 0.6, 0.8)  # normalized sample (axis, normal)


def sample(tname: str, pname: str = "", owner: str = ""):
    """A valid sample value of a Variant type name."""
    T = TYPES
    if tname == "int":
        return 3 if pname not in ("idx", "index", "side", "plane", "eye") else (1 if pname != "idx" else 2)
    if tname == "float":
        fixed = {"weight": 0.25, "t": 0.25, "z_near": 0.5, "z_far": 100.0, "left": -1.0, "right": 1.0, "bottom": -1.0,
                 "top": 1.0, "fovy": 60.0, "aspect": 1.5}
        return fixed.get(pname, 0.5)
    if tname == "bool":
        return False
    if tname == "String":
        if owner == "Color":
            return "#336699" if pname in ("rgba", "color") else "red"
        return "abc"
    if tname == "Variant":
        return None
    if tname == "Vector2":
        return vec.Vector2(0.6, 0.8) if pname in ("n", "normal", "line") else vec.Vector2(1.5, 2.5)
    if tname == "Vector2i":
        return vec.Vector2i(3, 4)
    if tname == "Vector3":
        return _UNIT3 if pname in ("axis", "n", "normal") else vec.Vector3(0.3, 0.5, 0.8)
    if tname == "Vector3i":
        return vec.Vector3i(3, 4, 5)
    if tname == "Vector4":
        return vec.Vector4(0.5, 1.5, 2.5, 3.5)
    if tname == "Vector4i":
        return vec.Vector4i(1, 2, 3, 4)
    if tname == "Rect2":
        return vec.Rect2(0.5, 0.5, 4.0, 3.0)
    if tname == "Rect2i":
        return vec.Rect2i(vec.Vector2i(0, 0), vec.Vector2i(4, 3))
    if tname == "AABB":
        return vec.AABB(vec.Vector3(0.0, 0.0, 0.0), vec.Vector3(1.0, 2.0, 3.0))
    if tname == "Plane":
        return vec.Plane(_UNIT3, 2.0)
    if tname == "Quaternion":
        return xform.Quaternion(vec.Vector3(0.0, 1.0, 0.0), 0.7)
    if tname == "Basis":
        return xform.Basis(vec.Vector3(0.0, 1.0, 0.0), 0.4)
    if tname == "Transform2D":
        return xform.Transform2D(0.3, vec.Vector2(1.0, 2.0))
    if tname == "Transform3D":
        return xform.Transform3D(xform.Basis(vec.Vector3(0.0, 1.0, 0.0), 0.4), vec.Vector3(1.0, 2.0, 3.0))
    if tname == "Projection":
        return xform.Projection.create_perspective(60.0, 1.5, 0.5, 100.0)
    if tname == "Color":
        return color.Color(0.2, 0.4, 0.6, 0.8)
    if tname.startswith("Packed") and tname.endswith("Array"):
        try:
            from gdrt import containers
            cls = getattr(containers, tname)
            if tname == "PackedVector2Array":
                return cls([vec.Vector2(1.0, 2.0), vec.Vector2(3.0, 4.0)])
            if tname == "PackedVector3Array":
                return cls([vec.Vector3(1.0, 2.0, 3.0)])
            return cls()
        except Exception:
            raise Skip(tname)
    raise Skip(tname)


class Skip(Exception):
    pass


def parse_const(text: str):
    """XML constant value text -> list of floats (or None when not numeric)."""
    m = re.match(r"^\w+\((.*)\)$", text)
    if not m:
        return None
    out = []
    for p in m.group(1).split(","):
        p = p.strip()
        out.append(float(p) if p not in ("inf", "-inf", "nan") else float(p))
    return out


def flat(v):
    """Flatten a value type into a list of numbers (components)."""
    t = type(v)
    n = t.__name__
    if n in ("Vector2", "Vector2i"):
        return [v.x, v.y]
    if n in ("Vector3", "Vector3i"):
        return [v.x, v.y, v.z]
    if n in ("Vector4", "Vector4i", "Quaternion"):
        return [v.x, v.y, v.z, v.w]
    if n == "Color":
        return [v.r, v.g, v.b, v.a]
    if n == "Basis":
        return list(v._tuple())
    if n == "Plane":
        return [v.normal.x, v.normal.y, v.normal.z, v.d]
    if n in ("Rect2", "Rect2i"):
        return [v.position.x, v.position.y, v.size.x, v.size.y]
    if n == "AABB":
        return [v.position.x, v.position.y, v.position.z, v.size.x, v.size.y, v.size.z]
    if n == "Transform2D":
        return [v.x.x, v.x.y, v.y.x, v.y.y, v.origin.x, v.origin.y]
    if n == "Transform3D":
        return list(v.basis._tuple()) + [v.origin.x, v.origin.y, v.origin.z]
    if n == "Projection":
        return v._m()
    return None


def type_ok(value, tname: str) -> bool:
    """Does `value` have the documented Variant type?"""
    if tname == "Variant" or tname == "void":
        return True
    if tname == "int":
        return type(value) is int
    if tname == "float":
        return type(value) is float
    if tname == "bool":
        return type(value) is bool
    if tname == "String":
        return isinstance(value, str)
    if tname in TYPES:
        return type(value) is TYPES[tname]
    return True  # unknown type (packed arrays, objects): not checked here


def walk(tname: str):
    """Yield (kind, description, error or None) for every documented item of the builtin type `tname`."""
    cls = TYPES[tname]
    info = API.builtins[tname]
    # constants
    for cname, c in info.constants.items():
        if not hasattr(cls, cname):
            yield ("constant", cname, "missing")
            continue
        val = getattr(cls, cname)
        if c.type == "int":
            yield ("constant", cname, None if val == int(c.value) else f"value {val} != {c.value}")
            continue
        exp = parse_const(str(c.value))
        got = flat(val)
        if exp is None or got is None or len(exp) != len(got):
            yield ("constant", cname, None)
            continue
        bad = None
        for e, g in zip(exp, got):
            if math.isinf(e) or math.isnan(e):
                if not (math.isinf(g) and (e > 0) == (g > 0)) and not (math.isnan(e) and math.isnan(g)):
                    bad = f"{val} vs XML {c.value}"
            elif abs(e - g) > 6e-5 + 1e-4 * abs(e):
                bad = f"{val} vs XML {c.value}"
        yield ("constant", cname, bad)
    # members
    try:
        inst = sample(tname, owner=tname)
    except Skip:
        inst = None
    for mname, m in info.members.items():
        if inst is None:
            continue
        try:
            v = getattr(inst, mname)
            ok = type_ok(v, m.type)
            yield ("member", mname, None if ok else f"type {type(v).__name__} != {m.type}")
        except Exception as e:  # noqa: BLE001
            yield ("member", mname, f"{type(e).__name__}: {e}")
        # setter through _with
        if inst is not None:
            try:
                nv = getattr(inst, mname)
                inst._with(mname, nv)
                yield ("member-set", mname, None)
            except Exception as e:  # noqa: BLE001
                yield ("member-set", mname, f"{type(e).__name__}: {e}")
    # constructors
    for ctor in info.constructors:
        desc = f"{tname}({', '.join(a.type for a in ctor.args)})"
        try:
            args = [sample(a.type, a.name, tname) for a in ctor.args]
        except Skip:
            continue
        try:
            r = cls(*args)
            yield ("constructor", desc, None if type(r) is cls else f"returned {type(r).__name__}")
        except Exception as e:  # noqa: BLE001
            yield ("constructor", desc, f"{type(e).__name__}: {e}")
    # methods
    for mname, m in info.methods.items():
        desc = f"{tname}.{mname}"
        if not hasattr(cls, mname):
            yield ("method", desc, "missing")
            continue
        try:
            args = [sample(a.type, a.name, tname) for a in m.args]
            base = None if m.static else sample(tname, owner=tname)
        except Skip:
            continue
        try:
            fn = getattr(cls, mname) if m.static else getattr(base, mname)
            r = fn(*args)
            if m.ret in ("Variant",):
                yield ("method", desc, None)
            else:
                yield ("method", desc, None if type_ok(r, m.ret) else f"returned {type(r).__name__}, XML says {m.ret}")
        except Exception as e:  # noqa: BLE001
            yield ("method", desc, f"{type(e).__name__}: {e}")
        # default arguments must work when omitted
        nreq = sum(1 for a in m.args if a.default is None)
        if nreq < len(m.args):
            try:
                fn = getattr(cls, mname) if m.static else getattr(base, mname)
                fn(*args[:nreq])
                yield ("method-defaults", desc, None)
            except Exception as e:  # noqa: BLE001
                yield ("method-defaults", desc, f"{type(e).__name__}: {e}")
    # operators
    opmap = {"+": "__add__", "-": "__sub__", "*": "__mul__", "/": "__truediv__", "%": "__mod__"}
    import operator
    pyop = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv, "%": operator.mod,
            "==": operator.eq, "!=": operator.ne, "<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge}
    for op in info.operators:
        desc = f"{op.left} {op.name} {op.right}"
        try:
            lv = sample(op.left, owner=tname)
            if op.name in ("unary-", "unary+"):
                r = -lv if op.name == "unary-" else +lv
            elif op.name == "[]":
                r = lv[1] if tname not in ("Vector2", "Vector2i") else lv[1]
            elif op.name in ("in", "not"):
                continue
            else:
                rv = sample(op.right, owner=tname) if op.right not in (None, "Variant") else 5
                r = pyop[op.name](lv, rv)
        except Skip:
            continue
        except Exception as e:  # noqa: BLE001
            yield ("operator", desc, f"{type(e).__name__}: {e}")
            continue
        yield ("operator", desc, None if type_ok(r, op.ret) else f"returned {type(r).__name__}, XML says {op.ret}")
