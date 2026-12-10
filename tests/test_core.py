import json
import tempfile
import unittest
from pathlib import Path
from engkit.core import safe_path, snapshot, write_json, DEFAULT_POLICY, run_check
from engkit.analyze import scan
from engkit.verify import import_plan, approve, verify, report


class ToolkitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        write_json(self.root / ".engineering/policy.json", DEFAULT_POLICY)

    def tearDown(self):
        self.tmp.cleanup()

    def test_path_escape(self):
        with self.assertRaises(ValueError):
            safe_path(self.root, "../outside")

    def test_no_execution_by_default(self):
        self.assertEqual(run_check(self.root, ["not-a-command"], 1, False)["status"], "UNVERIFIED")

    def test_placeholder_and_complexity(self):
        (self.root / "a.py").write_text("def stub():\n    pass\n\ndef f(x):\n    if x:\n        return 1\n    return 0\n")
        r = scan(self.root)
        self.assertEqual(r["functions"][1]["cyclomatic_approx"], 2)
        self.assertIn("placeholder_candidate", [f["rule"] for f in r["findings"]])

    def test_plan_evidence_and_staleness(self):
        import sys
        (self.root / "a.py").write_text("def f():\n    return 1\n")
        (self.root / "PLAN.md").write_text("- Return one\n")
        data = import_plan(self.root, "PLAN.md")
        data["requirements"][0].update(source_paths=["a.py"], acceptance=[{"id":"test", "argv":[sys.executable,"-c","from a import f; assert f() == 1"]}])
        write_json(self.root / ".engineering/plan.json", data)
        approve(self.root)
        self.assertEqual(verify(self.root)["gate"], "FAIL")
        self.assertEqual(verify(self.root, True)["gate"], "PASS")
        self.assertTrue(report(self.root)["fresh"])
        (self.root / "a.py").write_text("def f():\n    return 2\n")
        self.assertFalse(report(self.root)["fresh"])
        self.assertEqual(verify(self.root, True)["gate"], "FAIL")

    def test_plan_change_invalidates_approval(self):
        import sys
        (self.root / "a.py").write_text("x=1\n")
        data = {"requirements":[{"id":"R","description":"x", "source_paths":["a.py"],"acceptance":[{"id":"a","argv":[sys.executable,"-c","pass"]}]}]}
        write_json(self.root / ".engineering/plan.json", data)
        approve(self.root)
        data["requirements"][0]["description"] = "changed"
        write_json(self.root / ".engineering/plan.json", data)
        self.assertEqual(verify(self.root, True)["gate"], "FAIL")


if __name__ == "__main__":
    unittest.main()
