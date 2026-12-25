"""The transpiler language tests (tools/check/tests/test_gdsim_lang.py)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import test_gdsim_lang  # noqa: E402

suite = unittest.defaultTestLoader.loadTestsFromModule(test_gdsim_lang)
res = unittest.TextTestRunner(verbosity=1).run(suite)
sys.exit(0 if res.wasSuccessful() else 1)
