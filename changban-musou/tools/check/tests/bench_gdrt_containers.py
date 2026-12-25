"""Micro-benchmarks of the hot container operations (operations per second).  Run: python3 tools/check/tests/bench_gdrt_containers.py

The 300 soldier battle (3600 frames) does roughly 10-50 million of these operations, so every one of them must stay near the
speed of the plain Python list / dict operation; the table prints the ratio to the plain Python type."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from gdrt import containers as C

N = 200000


def bench(name, fn, base=None):
    t = time.perf_counter()
    fn()
    dt = time.perf_counter() - t
    rate = N / dt
    extra = ""
    if base is not None:
        t = time.perf_counter()
        base()
        db = time.perf_counter() - t
        extra = "   x%.2f of plain Python" % (dt / db)
    print("%-44s %12.0f ops/s%s" % (name, rate, extra))


def array_append():
    a = C.Array()
    ap = a.append
    for i in range(N):
        ap(i)


def list_append():
    a = []
    ap = a.append
    for i in range(N):
        ap(i)


def array_getitem():
    a = C.Array(range(1000))
    for i in range(N):
        a[i % 1000]


def list_getitem():
    a = list(range(1000))
    for i in range(N):
        a[i % 1000]


def array_setitem():
    a = C.Array(range(1000))
    for i in range(N):
        a[i % 1000] = i


def list_setitem():
    a = list(range(1000))
    for i in range(N):
        a[i % 1000] = i


def array_iter():
    a = C.Array(range(N))
    s = 0
    for x in a:
        s += x


def list_iter():
    a = list(range(N))
    s = 0
    for x in a:
        s += x


def array_len():
    a = C.Array(range(10))
    for i in range(N):
        len(a)


def list_len():
    a = list(range(10))
    for i in range(N):
        len(a)


def typed_append():
    a = C.Array.typed(C.T_INT)
    for i in range(N):
        a.append(i)


def array_has():
    a = C.Array(range(20))
    for i in range(N):
        a.has(i % 30)


def array_in():
    a = C.Array(range(20))
    for i in range(N):
        (i % 30) in a


def list_in():
    a = list(range(20))
    for i in range(N):
        (i % 30) in a


def dict_get():
    d = C.Dictionary({i: i for i in range(100)})
    for i in range(N):
        d[i % 100]


def plain_dict_get():
    d = {i: i for i in range(100)}
    for i in range(N):
        d[i % 100]


def dict_set():
    d = C.Dictionary()
    for i in range(N):
        d[i % 100] = i


def plain_dict_set():
    d = {}
    for i in range(N):
        d[i % 100] = i


def dict_get_method():
    d = C.Dictionary({i: i for i in range(100)})
    for i in range(N):
        d.get(i % 200, 0)


def plain_dict_get_method():
    d = {i: i for i in range(100)}
    for i in range(N):
        d.get(i % 200, 0)


def dict_has():
    d = C.Dictionary({i: i for i in range(100)})
    for i in range(N):
        d.has(i % 200)


def dict_in():
    d = C.Dictionary({i: i for i in range(100)})
    for i in range(N):
        (i % 200) in d


def typed_dict_set():
    d = C.Dictionary.typed(C.T_INT, C.T_INT)
    for i in range(N):
        d[i % 100] = i


def packed_getitem():
    a = C.PackedFloat32Array([0.0] * 1000)
    for i in range(N):
        a[i % 1000]


def packed_setitem():
    a = C.PackedFloat32Array([0.0] * 1000)
    for i in range(N):
        a[i % 1000] = 1.5


def packed_setitem_checked():
    C.set_checked(True)
    try:
        a = C.PackedFloat32Array([0.0] * 1000)
        for i in range(N):
            a[i % 1000] = 1.5
    finally:
        C.set_checked(False)


def packed_push_back():
    a = C.PackedFloat32Array()
    for i in range(N):
        a.push_back(1.5)


def packed_set_method():
    a = C.PackedFloat32Array([0.0] * 1000)
    for i in range(N):
        a.set(i % 1000, 1.5)


def array_new_empty():
    for i in range(N):
        C.Array()


def list_new_empty():
    for i in range(N):
        list()


if __name__ == "__main__":
    print("N = %d operations per row (Python %s)" % (N, sys.version.split()[0]))
    bench("Array.append", array_append, list_append)
    bench("Array[i]", array_getitem, list_getitem)
    bench("Array[i] = v", array_setitem, list_setitem)
    bench("for x in Array", array_iter, list_iter)
    bench("len(Array)", array_len, list_len)
    bench("Array[int].append (typed, validated)", typed_append, list_append)
    bench("Array.has(v)  (20 elements, strict compare)", array_has, list_in)
    bench("v in Array    (20 elements, strict compare)", array_in, list_in)
    bench("Dictionary[k]", dict_get, plain_dict_get)
    bench("Dictionary[k] = v", dict_set, plain_dict_set)
    bench("Dictionary.get(k, default)", dict_get_method, plain_dict_get_method)
    bench("Dictionary.has(k)", dict_has, plain_dict_get_method)
    bench("k in Dictionary", dict_in, plain_dict_get_method)
    bench("Dictionary[int, int][k] = v (typed, validated)", typed_dict_set, plain_dict_set)
    bench("PackedFloat32Array[i]", packed_getitem, list_getitem)
    bench("PackedFloat32Array[i] = v (unchecked)", packed_setitem, list_setitem)
    bench("PackedFloat32Array[i] = v (set_checked)", packed_setitem_checked, list_setitem)
    bench("PackedFloat32Array.set(i, v)", packed_set_method, list_setitem)
    bench("PackedFloat32Array.push_back(v)", packed_push_back, list_append)
    bench("Array()", array_new_empty, list_new_empty)
