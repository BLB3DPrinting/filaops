"""Tests for scripts/ci/check-provenance.sh, the clean-room provenance gate.

The blocked strings are read from the pattern file at run time, so this file
holds none of them and can itself be scanned by the gate.
"""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "ci" / "check-provenance.sh"
PATTERN_FILE = ROOT / "scripts" / "ci" / "provenance-patterns.txt"


def load_patterns() -> list[str]:
    lines = PATTERN_FILE.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.lstrip().startswith("#")]


class ProvenanceGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.patterns = load_patterns()
        self.tmp = Path(tempfile.mkdtemp())
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "ci@example.invalid")
        self.git("config", "user.name", "ci")
        self.git("config", "commit.gpgsign", "false")
        ci_dir = self.tmp / "scripts" / "ci"
        ci_dir.mkdir(parents=True)
        shutil.copy(SCRIPT, ci_dir / SCRIPT.name)
        shutil.copy(PATTERN_FILE, ci_dir / PATTERN_FILE.name)
        self.write("backend/app/ok.py", "x = 1\n")
        self.commit("base")
        self.git("checkout", "-q", "-b", "feature")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def git(self, *args: str) -> None:
        subprocess.run(["git", *args], cwd=self.tmp, check=True, capture_output=True)

    def write(self, rel: str, text: str) -> None:
        path = self.tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def run_gate(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["bash", "scripts/ci/check-provenance.sh", *(args or ("main",))],
            cwd=self.tmp,
            capture_output=True,
            text=True,
        )

    def test_pattern_file_lists_the_rule_two_strings(self) -> None:
        self.assertEqual(6, len(self.patterns))
        self.assertTrue(all(p == p.lower() for p in self.patterns))

    def test_clean_change_passes(self) -> None:
        self.write("frontend/src/clean.js", "export const a = 1;\n")
        self.commit("clean")
        result = self.run_gate()
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_every_pattern_fails_in_every_scanned_directory(self) -> None:
        for top in ("backend", "frontend", "install", "scripts"):
            for pattern in self.patterns:
                with self.subTest(top=top, pattern=pattern):
                    self.write(f"{top}/hit.txt", f"see {pattern} here\n")
                    self.commit(f"hit {top}")
                    result = self.run_gate()
                    self.assertEqual(1, result.returncode, result.stdout)
                    self.assertIn(f"{top}/hit.txt:1", result.stdout)
                    self.git("rm", "-q", f"{top}/hit.txt")
                    self.commit("remove")

    def test_match_ignores_case(self) -> None:
        self.write("backend/app/upper.py", f"# {self.patterns[0].upper()}\n")
        self.commit("upper")
        self.assertEqual(1, self.run_gate().returncode)

    def test_blocked_string_in_path_fails(self) -> None:
        self.write(f"frontend/src/{self.patterns[0]}/index.js", "export {};\n")
        self.commit("path")
        result = self.run_gate()
        self.assertEqual(1, result.returncode)
        self.assertIn("in file path", result.stdout)

    def test_paths_outside_scope_are_not_scanned(self) -> None:
        for rel in ("docs/kickoffs/k.md", "docs/reports/r.md", "README.md"):
            self.write(rel, f"{self.patterns[0]}\n")
        self.commit("docs")
        result = self.run_gate()
        self.assertEqual(0, result.returncode, result.stdout)

    def test_pattern_file_itself_is_skipped(self) -> None:
        with (self.tmp / "scripts/ci/provenance-patterns.txt").open("a", encoding="utf-8") as fh:
            fh.write("# edited\n")
        self.commit("edit patterns")
        self.assertEqual(0, self.run_gate().returncode)

    def test_deleted_file_does_not_fail(self) -> None:
        self.git("checkout", "-q", "main")
        self.write("backend/old.py", f"{self.patterns[0]}\n")
        self.commit("old hit on main")
        self.git("checkout", "-q", "feature")
        self.git("merge", "-q", "main")
        self.git("rm", "-q", "backend/old.py")
        self.commit("delete")
        self.assertEqual(0, self.run_gate().returncode)

    def test_all_mode_scans_the_whole_tree(self) -> None:
        self.git("checkout", "-q", "main")
        self.write("backend/old.py", f"{self.patterns[0]}\n")
        self.commit("old hit on main")
        self.assertEqual(1, self.run_gate("--all").returncode)

    def test_bad_base_fails_closed(self) -> None:
        self.assertEqual(2, self.run_gate("no-such-ref").returncode)

    def test_selected_file_missing_from_worktree_fails_closed(self) -> None:
        self.git("checkout", "-q", "main")
        self.write("backend/old.py", f"{self.patterns[0]}\n")
        self.commit("old hit on main")
        (self.tmp / "backend/old.py").unlink()
        result = self.run_gate("--all")
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)

    def test_pattern_file_with_only_comments_fails_closed(self) -> None:
        (self.tmp / "scripts/ci/provenance-patterns.txt").write_text("# none\n\n", encoding="utf-8")
        self.assertEqual(2, self.run_gate().returncode)

    def test_missing_pattern_file_fails_closed(self) -> None:
        (self.tmp / "scripts/ci/provenance-patterns.txt").unlink()
        self.assertEqual(2, self.run_gate().returncode)

    def test_this_repository_is_clean(self) -> None:
        result = subprocess.run(
            ["bash", str(SCRIPT), "--all"], cwd=ROOT, capture_output=True, text=True
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
