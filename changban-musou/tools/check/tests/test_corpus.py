"""unittest wrapper for the corpus (one subTest per file). Run:
   python3 -m unittest discover -s tools/check/tests -p 'test_corpus.py' -v
The lint test always runs; the checker tests are skipped while tools/check/gdcheck.py does not exist."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_corpus as rc  # noqa: E402


class CorpusLint(unittest.TestCase):
    def test_corpus_files_are_well_formed(self):
        problems = rc.lint()
        self.assertEqual(problems, [], "\n".join(problems))

    def test_corpus_size(self):
        self.assertGreaterEqual(len(rc.read_corpus("broken")), 90)
        self.assertGreaterEqual(len(rc.read_corpus("ok")), 60)


class CorpusAgainstChecker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gdcheck, why = rc.load_checker()
        if cls.gdcheck is None:
            raise unittest.SkipTest("gdcheck not available: " + why)

    def test_broken_scripts_are_found(self):
        for path in rc.read_corpus("broken"):
            rel = os.path.relpath(path, rc.CORPUS)
            with self.subTest(rel):
                _, markers, allow, diags, crashed = rc.run_file(self.gdcheck, path)
                self.assertIsNone(crashed, crashed)
                hits, misses, wrong, extras_error, _ = rc.judge_broken(path, markers, allow, diags)
                msg = []
                msg += [f"missed {m.severity} {m.tag} at line {m.line}" for m in misses]
                msg += [f"wrong tag at line {m.line}: expected {m.tag}, got {t}" for m, t in wrong]
                msg += [f"unexpected error line {d[0]} {d[2]}: {d[3]}" for d in extras_error]
                self.assertEqual(msg, [], "\n".join(msg))

    def test_ok_scripts_have_no_errors(self):
        for path in rc.read_corpus("ok"):
            rel = os.path.relpath(path, rc.CORPUS)
            with self.subTest(rel):
                _, markers, allow, diags, crashed = rc.run_file(self.gdcheck, path)
                self.assertIsNone(crashed, crashed)
                errors = [f"line {d[0]} {d[2]}: {d[3]}" for d in diags if d[1] == "error"]
                self.assertEqual(errors, [], "\n".join(errors))


if __name__ == "__main__":
    unittest.main()
