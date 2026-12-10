import tempfile
import unittest
from pathlib import Path
from engkit.analyze import scan
from engkit.analysis_view import AnalysisSession, page, summary
from engkit.install import is_managed_hook


class AnalysisViewTests(unittest.TestCase):
    def test_large_file_all_functions_and_pages(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "large.py").write_text("\n" * 15000 + "\n".join(f"def f{i}():\n    return {i}\n" for i in range(237)))
            session = AnalysisSession(root, scan)
            meta = session.refresh()
            self.assertEqual(meta["summary"]["functions_total"], 237)
            self.assertIsNone(meta["summary"]["source_line_limit"])
            offset, records = 0, []
            while offset is not None:
                p = session.get_page(meta["scan_id"], "functions", offset, 25)
                records.extend(p["records"])
                offset = p["next_offset"]
            self.assertEqual(len(records), 237)
            self.assertGreater(records[-1]["line"], 15000)
            session.refresh()
            with self.assertRaises(ValueError):
                session.get_page(meta["scan_id"], "functions")

    def test_parse_failure_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "bad.py").write_text("def :")
            r = scan(root)
            self.assertEqual(summary(r)["files_incomplete_count"], 1)
            self.assertEqual(page(r, "findings")["total_records"], 1)

    def test_recognize_only_managed_hook(self):
        root = Path("/tmp/project with space")
        import shlex
        suffix = ["--root", str(root), "hook", "--event", "stop"]
        self.assertTrue(is_managed_hook(shlex.join(["/old/bin/engkit", *suffix]), root))
        self.assertTrue(is_managed_hook(shlex.join(["/new/bin/python", "-I", "-m", "engkit.cli", *suffix]), root))
        self.assertFalse(is_managed_hook(shlex.join(["/old/bin/engkit", *suffix, "--extra"]), root))
        self.assertFalse(is_managed_hook("echo test", root))
