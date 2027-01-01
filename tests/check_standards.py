"""Offline tests for the public CLI and its safety limits."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
CHECKER = REPO / "tools" / "project_check.py"
SPEC = importlib.util.spec_from_file_location("project_check", CHECKER)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)

FIXED = "1" * 40


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        subprocess.run(
            ["git", "-C", str(self.root), "init", "--quiet"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.put("README.md", "Fixture usage.\n")
        self.put("LICENSE", "Test fixture license placeholder.\n")
        self.put(".editorconfig", "root = true\n")
        self.put("Directory.Build.props", "<Project><PropertyGroup><Nullable>enable</Nullable></PropertyGroup></Project>")
        self.put("src/Example.csproj", '<Project Sdk="Microsoft.NET.Sdk" />\n')
        self.put("src/Example.cs", "//CSJ,class=Example,例\npublic class Example { }\n")
        self.put(".github/workflows/release.yml", f"jobs:\n  build:\n    uses: owner/action@{FIXED}\n")

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def check(self, expected):
        executed = subprocess.run(
            [sys.executable, str(CHECKER), "--root", str(self.root), "--format", "json"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=30,
        )
        result = json.loads(executed.stdout)
        self.assertEqual(executed.returncode, expected)
        self.assertEqual(result["exitCode"], expected)
        self.assertEqual(result["schemaVersion"], 1)
        self.assertEqual(result["scope"], "static-policy")
        self.assertEqual(executed.stderr, b"")
        self.assertNotIn(str(self.root), json.dumps(result))
        return result

    def rules(self, result):
        return {entry["ruleId"] for entry in result["findings"]}

    def test_clean_fixture(self):
        result = self.check(0)
        self.assertEqual(result["outcome"], "PASS")
        self.assertGreaterEqual(result["counts"]["scanned"], 5)

    def test_readme_missing(self):
        (self.root / "README.md").unlink()
        self.assertIn("DS001", self.rules(self.check(2)))

    def test_license_existing_alternative(self):
        (self.root / "LICENSE").rename(self.root / "COPYING")
        self.assertEqual(self.check(0)["outcome"], "PASS")

    def test_license_missing(self):
        (self.root / "LICENSE").unlink()
        self.assertIn("DS002", self.rules(self.check(2)))

    def test_cs_project_missing_style(self):
        (self.root / ".editorconfig").unlink()
        (self.root / "Directory.Build.props").unlink()
        self.assertEqual(self.rules(self.check(2)), {"DS003", "DS004"})

    def test_action_unpinned_release(self):
        self.put(".github/workflows/release.yml", "jobs:\n  build:\n    uses: owner/action@v1\n")
        self.assertIn("DS005", self.rules(self.check(1)))

    def test_action_unpinned_ci_advisory(self):
        self.put(".github/workflows/ci.yml", "jobs:\n  build:\n    uses: owner/action@v1\n")
        self.assertIn("DS005", self.rules(self.check(2)))

    def test_action_local(self):
        self.put(".github/workflows/release.yml", "jobs:\n  build:\n    uses: ./.github/workflows/local.yml\n")
        self.check(0)

    def test_local_action_traversal_rejected(self):
        self.put(".github/workflows/release.yml", "jobs:\n  build:\n    uses: ./../other/action\n")
        self.assertIn("DS005", self.rules(self.check(1)))

    def test_dynamic_action_requires_review(self):
        self.put(".github/workflows/release.yml", "jobs:\n  build:\n    uses: owner/action@\u0024{{ inputs.revision }}\n")
        self.assertIn("DS005", self.rules(self.check(1)))

    def test_unc_rejected_without_filesystem_access(self):
        with patch.object(MODULE.Path, "resolve", side_effect=AssertionError("Must reject before resolve")):
            result = MODULE.run(r"\\unavailable\share")
        self.assertEqual(result["outcome"], "BLOCKED")

    def test_docker_digest(self):
        self.put(".github/workflows/release.yml", f"steps:\n  - uses: docker://example/image@sha256:{'0' * 64}\n")
        self.check(0)

    def test_draft_false(self):
        self.put(".github/workflows/release.yml", "steps:\n  - name: Release\n    with:\n      draft: false\n")
        self.assertIn("DS006", self.rules(self.check(1)))

    def test_invalid_csj(self):
        self.put("src/Example.cs", "//CSJ,class=Example\nclass Example{}\n")
        self.assertIn("DS008", self.rules(self.check(2)))

    def test_nullable_disabled(self):
        self.put("src/Example.csproj", "<Project><Nullable>disable</Nullable></Project>")
        self.assertIn("DS010", self.rules(self.check(2)))

    def test_personal_path_pattern_does_not_flag_itself(self):
        self.assertIsNone(MODULE.PERSONAL_PATH.search(MODULE.PERSONAL_PATH.pattern))
        self.assertIsNotNone(MODULE.PERSONAL_PATH.search("/" + "home/" + "fixture/file"))

    def test_personal_path_redacted(self):
        secret = "PrivateName" + "PrivateAssetName"
        # Deliberately construct the synthetic path to avoid a literal in this test source.
        self.put("src/Example.cs", 'string value = @"C:' + "\\Users\\" + secret + '";')
        result = self.check(2)
        self.assertIn("DS007", self.rules(result))
        self.assertNotIn(secret, json.dumps(result))

    def test_key_header_redacted(self):
        header = "-----BEGIN " + "PRIVATE KEY-----"
        data = "synthetic-key-payload-DO-NOT-PRINT"
        self.put("src/Example.cs", f"{header}\n{data}\n")
        result = self.check(1)
        self.assertIn("DS009", self.rules(result))
        self.assertNotIn(data, json.dumps(result))
        self.assertNotIn(header, json.dumps(result))

    def test_size_bound(self):
        (self.root / "src/Example.cs").write_bytes(b"x" * (MODULE.MAX_FILE + 1))
        result = self.check(2)
        self.assertIn("DS011", self.rules(result))
        self.assertEqual(result["counts"]["skipped"], 1)

    def test_invalid_utf8(self):
        (self.root / "src/Example.cs").write_bytes(b"\xff\xfe\xff")
        result = self.check(2)
        self.assertIn("DS011", self.rules(result))

    def test_generated_and_ignored_exclusions(self):
        self.put("obj/Generated.cs", "-----BEGIN " + "PRIVATE KEY-----")
        self.put(".gitignore", "ignored.cs\n")
        self.put("ignored.cs", "-----BEGIN " + "PRIVATE KEY-----")
        self.check(0)

    def test_invalid_git_root(self):
        self.root = self.root / "src"
        self.assertEqual(self.check(3)["outcome"], "BLOCKED")

    def test_unverified_no_candidates(self):
        for name in (".editorconfig", "Directory.Build.props", "src/Example.csproj",
                     "src/Example.cs", ".github/workflows/release.yml"):
            (self.root / name).unlink()
        self.assertEqual(self.check(4)["outcome"], "UNVERIFIED")

    def test_limits_report_partial(self):
        with patch.object(MODULE, "MAX_FILES", 1):
            result = MODULE.run(str(self.root))
        self.assertGreater(result["counts"]["skipped"], 0)
        self.assertEqual(result["outcome"], "PARTIAL")

    def test_finding_limit(self):
        self.put("src/Example.cs", ("//CSJ,class=Example\n") * 1000)
        result = self.check(2)
        self.assertEqual(len(result["findings"]), MODULE.MAX_FINDINGS)

    def test_read_only(self):
        status = subprocess.check_output(["git", "-C", str(self.root), "status", "--porcelain=v1"])
        snapshot = {path: path.read_bytes() for path in self.root.rglob("*")
                    if path.is_file() and ".git" not in path.parts}
        self.check(0)
        self.assertEqual(status, subprocess.check_output(["git", "-C", str(self.root), "status", "--porcelain=v1"]))
        self.assertEqual(snapshot, {path: path.read_bytes() for path in self.root.rglob("*")
                                    if path.is_file() and ".git" not in path.parts})

    def test_link_is_not_read(self):
        # Mock the OS failure deterministically; actual symlink creation on Windows
        # can require privileges and is intentionally not attempted by this suite.
        with patch.object(MODULE, "reparse_or_symlink", return_value=True):
            result = MODULE.run(str(self.root))
        self.assertEqual(result["outcome"], "UNVERIFIED")
        self.assertEqual(result["counts"]["scanned"], 0)
        self.assertIn("DS011", self.rules(result))


if __name__ == "__main__":
    unittest.main(verbosity=2)
