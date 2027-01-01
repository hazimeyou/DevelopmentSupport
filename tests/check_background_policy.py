"""Static documentation/template consistency checks only; no GUI or child processes."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8-sig")

class BackgroundPolicyTests(unittest.TestCase):
    def test_six_distinct_sections(self):
        policy = read("docs/background-testing.md")
        for number in range(1, 7):
            self.assertEqual(policy.count(f"## NT-{number:02d} "), 1)

    def test_required_technical_boundaries(self):
        policy = read("docs/background-testing.md")
        for token in ("UseShellExecute=false", "CreateNoWindow=true",
                      "RedirectStandardOutput=true", "RedirectStandardError=true",
                      "stdout/stderr", "mock/fake", "DI", "GUI", "FAIL",
                      "BLOCKED", "headless"):
            self.assertIn(token, policy)

    def test_each_checklist_gate_is_present(self):
        checklist = read("templates/standards-checklist.md")
        for number in range(1, 7):
            self.assertIn(f"- [ ] NT-{number:02d}:", checklist)

    def test_adoption_references(self):
        for path in ("README.md", "docs/coding-standard.md",
                     "docs/standards-adoption.md", "templates/csharp/README.md"):
            self.assertIn("background-testing.md", read(path))
        self.assertIn("NT-01 through NT-06", read("templates/release-build.ps1"))
        self.assertIn("throw 'Product release adapter not implemented.'",
                      read("templates/release-build.ps1"))

if __name__ == "__main__":
    unittest.main(verbosity=2)
