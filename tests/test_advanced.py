import tempfile
import unittest
from pathlib import Path
from engkit.core import write_json, DEFAULT_POLICY
from engkit.advanced import architecture, change_impact


class AdvancedTests(unittest.TestCase):
    def test_import_boundary_and_impact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for layer in ("domain", "db"):
                (root / layer).mkdir()
                (root / layer / "__init__.py").write_text("")
            (root / "domain/model.py").write_text("from db import access\n")
            (root / "db/access.py").write_text("x=1\n")
            write_json(root / ".engineering/policy.json", {**DEFAULT_POLICY, "architecture_rules": [{"id":"no-db","from":"domain/*","deny":"db/*"}]})
            self.assertIn("db/access.py", [f["symbol"] for f in architecture(root)["findings"]])
            self.assertIn("domain/model.py", change_impact(root, ["db/access.py"])["potentially_affected"])
