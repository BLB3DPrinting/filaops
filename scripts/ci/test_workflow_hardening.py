"""Regression tests for repository and workflow guardrails."""

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
FORBIDDEN_BYPASS_TEXT = "--" + "no-verify"


class WorkflowHardeningTests(unittest.TestCase):
    def test_all_actions_are_pinned_to_commit_shas(self) -> None:
        mutable = []
        for path in WORKFLOWS.glob("*.yml"):
            for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                match = re.search(r"\buses:\s*([^\s#]+)", line)
                if match and not re.fullmatch(r".+@[0-9a-f]{40}", match.group(1)):
                    mutable.append(f"{path.relative_to(ROOT)}:{line_number}")
        self.assertEqual([], mutable, f"mutable workflow actions found at: {mutable}")

    def test_bypass_guidance_is_absent(self) -> None:
        files = [ROOT / ".githooks" / "pre-push", ROOT / "AGENT_POLICY.md"]
        offenders = [str(path.relative_to(ROOT)) for path in files
                     if FORBIDDEN_BYPASS_TEXT in path.read_text(encoding="utf-8")]
        self.assertEqual([], offenders, f"bypass guidance found in: {offenders}")

    def test_security_workflows_run_for_pull_requests(self) -> None:
        for name in ("codeql.yml", "pro-guard.yml"):
            content = (WORKFLOWS / name).read_text(encoding="utf-8")
            self.assertRegex(content, r"(?m)^\s*pull_request:\s*$", name)

    def test_review_council_workflow_is_absent(self) -> None:
        self.assertFalse((WORKFLOWS / "review-council.yml").exists())

    def test_dependency_audit_is_in_core_ci(self) -> None:
        content = (WORKFLOWS / "core-ci.yml").read_text(encoding="utf-8")
        self.assertIn("core-dependency-audit:", content)
        self.assertIn("check_audit_severity.py", content)

    def test_blocked_strings_gate_is_wired_into_core_ci(self) -> None:
        circleci = (ROOT / ".circleci" / "config.yml").read_text(encoding="utf-8")
        actions = (WORKFLOWS / "core-ci.yml").read_text(encoding="utf-8")
        for name, content in (("circleci", circleci), ("core-ci.yml", actions)):
            self.assertIn("core-blocked-strings:", content, name)
            self.assertIn('check-blocked-strings.sh --patterns "$list" origin/main', content, name)
            self.assertIn('check-blocked-strings.sh --patterns "$list" --all', content, name)
            self.assertIn("scripts.ci.test_check_blocked_strings", content, name)
        self.assertIn("context: blocked-strings", circleci)
        # The list must never be committed.
        self.assertEqual([], list((ROOT / "scripts" / "ci").glob("*blocked*.txt")))

    def test_pro_guard_fetches_and_compares_the_event_base(self) -> None:
        content = (WORKFLOWS / "pro-guard.yml").read_text(encoding="utf-8")
        self.assertRegex(content, r"(?m)^\s+fetch-depth:\s*0\s*$")
        self.assertIn("${GITHUB_BASE_REF}", content)
        self.assertIn('git diff --name-only "$diff_base...HEAD"', content)

    def test_pro_guard_does_not_suppress_diff_failures(self) -> None:
        content = (WORKFLOWS / "pro-guard.yml").read_text(encoding="utf-8")
        self.assertNotRegex(content, r"git diff[^\n]*\|\|\s*true")

    def test_codecov_pin_is_the_v7_commit_not_its_tag_object(self) -> None:
        # v7 is an annotated tag: pin the commit it points to (v7.1.1,
        # 303a32d7), never the tag object's own SHA.
        content = (WORKFLOWS / "test.yml").read_text(encoding="utf-8")
        self.assertIn(
            "codecov/codecov-action@303a32d7a59b442fa8d48b6a1cc6825c09c847a5",
            content,
        )
        for tag_object in (
            "f9fe539f5290016afa014f8ef31597d3a61c2dea",  # v7 tag object (v7.1.1)
            "a99c28d3f0da835de33ff2feb2e15691c7b9641f",  # earlier v7 tag object
        ):
            self.assertNotIn(f"codecov/codecov-action@{tag_object}", content)

    def test_dependabot_auto_merge_stays_narrow(self) -> None:
        # Auto-merge is limited to minor/patch pip and npm updates. Widening it
        # (majors, Docker images, Actions) or running it with secrets on fork
        # PRs (pull_request_target) must be a deliberate, reviewed change.
        content = (WORKFLOWS / "dependabot-auto-merge.yml").read_text(encoding="utf-8")
        self.assertNotIn("pull_request_target", content)
        self.assertIn("pip|npm) ;;", content)
        self.assertIn(
            "version-update:semver-minor|version-update:semver-patch) ;;", content
        )
        self.assertIn('MAINTAINER_CHANGES" = "true"', content)
        self.assertIn('select(.type == "required_status_checks")', content)
        # Adding "no-auto-merge" later must switch auto-merge back off.
        self.assertIn("labeled, unlabeled", content)
        self.assertIn("gh pr merge --disable-auto", content)


if __name__ == "__main__":
    unittest.main()
