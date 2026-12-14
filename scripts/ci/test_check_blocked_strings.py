"""Tests for scripts/ci/check-blocked-strings.sh.

The real list lives outside the repository, so these tests use made-up
strings written to a temporary list file.
"""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "ci" / "check-blocked-strings.sh"
SAMPLE = ["zq-sample-alpha", "sample-beta.invalid"]


class BlockedStringsGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.list_file = self.tmp / "list.txt"
        self.list_file.write_text("# sample list\n\n" + "\n".join(SAMPLE) + "\n", encoding="utf-8")
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "ci@example.invalid")
        self.git("config", "user.name", "ci")
        self.git("config", "commit.gpgsign", "false")
        self.write("backend/app/ok.py", "x = 1\n")
        self.commit("base")
        self.git("checkout", "-q", "-b", "feature")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def git(self, *args: str) -> None:
        subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True)

    def write(self, rel: str, text: str) -> None:
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def run_gate(self, *args: str, list_file: Path | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["bash", str(SCRIPT), "--patterns", str(list_file or self.list_file), *(args or ("main",))],
            cwd=self.repo,
            capture_output=True,
            text=True,
        )

    def test_clean_change_passes(self) -> None:
        self.write("frontend/src/clean.js", "export const a = 1;\n")
        self.commit("clean")
        result = self.run_gate()
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_every_string_fails_in_every_scanned_directory(self) -> None:
        for top in ("backend", "frontend", "install", "scripts"):
            for blocked in SAMPLE:
                with self.subTest(top=top, blocked=blocked):
                    self.write(f"{top}/hit.txt", f"see {blocked} here\n")
                    self.commit(f"hit {top}")
                    result = self.run_gate()
                    self.assertEqual(1, result.returncode, result.stdout)
                    self.assertIn(f"{top}/hit.txt:1", result.stdout)
                    self.assertNotIn(blocked, result.stdout)
                    self.git("rm", "-q", f"{top}/hit.txt")
                    self.commit("remove")

    def test_match_ignores_case(self) -> None:
        self.write("backend/app/upper.py", f"# {SAMPLE[0].upper()}\n")
        self.commit("upper")
        self.assertEqual(1, self.run_gate().returncode)

    def test_crlf_list_still_matches(self) -> None:
        crlf = self.tmp / "crlf.txt"
        crlf.write_bytes(("\r\n".join(SAMPLE) + "\r\n").encode())
        self.write("backend/app/x.py", f"{SAMPLE[1]}\n")
        self.commit("hit")
        self.assertEqual(1, self.run_gate(list_file=crlf).returncode)

    def test_blocked_string_in_path_fails(self) -> None:
        self.write(f"frontend/src/{SAMPLE[0]}/index.js", "export {};\n")
        self.commit("path")
        result = self.run_gate()
        self.assertEqual(1, result.returncode)
        self.assertIn("in a file path", result.stdout)

    def test_blocked_string_in_symlink_target_fails(self) -> None:
        (self.repo / "backend").mkdir(exist_ok=True)
        (self.repo / "backend" / "link").symlink_to(f"../{SAMPLE[0]}")
        self.commit("link")
        result = self.run_gate()
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("symlink target", result.stdout)

    def test_paths_outside_scope_are_not_scanned(self) -> None:
        for rel in ("docs/kickoffs/k.md", "docs/reports/r.md", "README.md"):
            self.write(rel, f"{SAMPLE[0]}\n")
        self.commit("docs")
        result = self.run_gate()
        self.assertEqual(0, result.returncode, result.stdout)

    def test_deleted_file_does_not_fail(self) -> None:
        self.git("checkout", "-q", "main")
        self.write("backend/old.py", f"{SAMPLE[0]}\n")
        self.commit("old hit on main")
        self.git("checkout", "-q", "feature")
        self.git("merge", "-q", "main")
        self.git("rm", "-q", "backend/old.py")
        self.commit("delete")
        self.assertEqual(0, self.run_gate().returncode)

    def test_all_mode_scans_the_whole_tree(self) -> None:
        self.git("checkout", "-q", "main")
        self.write("backend/old.py", f"{SAMPLE[0]}\n")
        self.commit("old hit on main")
        self.assertEqual(1, self.run_gate("--all").returncode)

    def test_selected_file_missing_from_worktree_fails_closed(self) -> None:
        self.git("checkout", "-q", "main")
        self.write("backend/old.py", f"{SAMPLE[0]}\n")
        self.commit("old hit on main")
        (self.repo / "backend/old.py").unlink()
        result = self.run_gate("--all")
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)

    def test_bad_base_fails_closed(self) -> None:
        self.assertEqual(2, self.run_gate("no-such-ref").returncode)

    def test_missing_list_fails_closed(self) -> None:
        self.assertEqual(2, self.run_gate(list_file=self.tmp / "none.txt").returncode)

    def test_list_with_only_comments_fails_closed(self) -> None:
        empty = self.tmp / "empty.txt"
        empty.write_text("# none\n\n", encoding="utf-8")
        self.assertEqual(2, self.run_gate(list_file=empty).returncode)

    def test_no_list_argument_fails_closed(self) -> None:
        result = subprocess.run(["bash", str(SCRIPT), "main"], cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(2, result.returncode)


if __name__ == "__main__":
    unittest.main()
