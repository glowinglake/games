"""Tests for stubs added late by the lead: primitive mesh arrays, AudioStreamOggVorbis.load_from_file, binary .res, packed append_array(Array)."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from gdrt import engine as E  # noqa: E402
from gdrt import containers as C  # noqa: E402


class TestPrimitiveMeshes(unittest.TestCase):
    def setUp(self):
        E.new_tree()

    def test_cylinder_counts(self):
        # Godot's CylinderMesh: side (rings + 2) * (radial + 1) vertices, each cap 1 + (radial + 1); side rings + 1 rows of radial quads
        m = E.cls("CylinderMesh")()
        m.top_radius = 0.01
        m.bottom_radius = 0.02
        m.height = 1.0
        m.radial_segments = 4
        m.rings = 1
        a = m.get_mesh_arrays()
        self.assertEqual(len(a), 13)
        self.assertEqual(len(a[0]), 3 * 5 + 2 * (1 + 5))
        self.assertEqual(len(a[12]), 2 * 4 * 6 + 2 * 4 * 3)
        self.assertEqual(len(a[0]), len(a[1]))
        self.assertEqual(len(a[4]), len(a[0]))
        self.assertEqual(len(a[2]), 4 * len(a[0]))
        self.assertTrue(all(0 <= i < len(a[0]) for i in a[12]))

    def test_box_default(self):
        m = E.cls("BoxMesh")()
        a = m.get_mesh_arrays()
        self.assertEqual((len(a[0]), len(a[12])), (24, 36))
        sz = m.get_aabb().size
        self.assertEqual((sz.x, sz.y, sz.z), (1.0, 1.0, 1.0))

    def test_plane_and_quad(self):
        self.assertEqual(len(E.cls("PlaneMesh")().get_mesh_arrays()[0]), 4)
        q = E.cls("QuadMesh")()
        self.assertEqual(len(q.get_faces()), 6)

    def test_sphere_aabb(self):
        m = E.cls("SphereMesh")()
        m.radial_segments = 8
        m.rings = 4
        bb = m.get_aabb()
        self.assertAlmostEqual(bb.size.y, 1.0, places=5)
        self.assertAlmostEqual(bb.size.x, 1.0, places=2)


class TestFiles(unittest.TestCase):
    def setUp(self):
        E.new_tree()

    def test_ogg_load_from_file(self):
        path = "res://assets/audio/music/battle_01_calm.ogg"
        from gdrt import config
        if not os.path.exists(os.path.join(config.res_root, path[6:])):
            self.skipTest("music asset not present")
        s = E.cls("AudioStreamOggVorbis").load_from_file(path)
        self.assertGreater(s.get_length(), 1.0)
        from gdrt.errors import GDError
        with self.assertRaises(GDError):   # Godot prints the error and returns null; the strict sim raises
            E.cls("AudioStreamOggVorbis").load_from_file("res://assets/audio/music/none.ogg")

    def test_packed_append_array_accepts_array(self):
        p = C.PackedFloat32Array()
        p.append_array(C.Array([1.0, 2.5]))
        self.assertEqual(list(p), [1.0, 2.5])


if __name__ == "__main__":
    unittest.main()
