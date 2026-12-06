import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP_PATH = ROOT / "app.py"


class PaperStateExportSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = APP_PATH.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)

    def test_export_uses_persisted_state_file(self):
        self.assertIn("if STATE_FILE.is_file():", self.source)
        self.assertIn('data=STATE_FILE.read_text(encoding="utf-8")', self.source)
        self.assertIn('file_name="paper_state.json"', self.source)

    def test_missing_file_warns_instead_of_exporting_defaults(self):
        self.assertIn("No persisted paper_state.json file was found.", self.source)
        self.assertIn("default £50 account values are not an exported account backup.", self.source)

    def test_export_section_does_not_call_account_writer(self):
        start = self.source.index("# EXPORT CURRENT PAPER ACCOUNT (READ-ONLY)")
        end = self.source.index("# SIDEBAR SETTINGS", start)
        export_section = ast.parse(self.source[start:end])
        calls = [
            node.func.id
            for node in ast.walk(export_section)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        ]
        self.assertNotIn("save_state", calls)

    def test_export_section_does_not_serialize_in_memory_state(self):
        start = self.source.index("# EXPORT CURRENT PAPER ACCOUNT (READ-ONLY)")
        end = self.source.index("# SIDEBAR SETTINGS", start)
        section = self.source[start:end]
        self.assertNotIn("json.dumps(state", section)
        self.assertNotIn("json.dump(state", section)


if __name__ == "__main__":
    unittest.main()
