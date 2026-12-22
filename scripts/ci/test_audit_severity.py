"""Tests for dependency-audit severity gating."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.ci import check_audit_severity


class AuditSeverityTests(unittest.TestCase):
    def run_report(self, kind: str, document: dict) -> int:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.json"
            path.write_text(json.dumps(document), encoding="utf-8")
            with patch("sys.argv", ["check_audit_severity.py", kind, str(path)]):
                return check_audit_severity.main(__import__("sys").argv)

    def test_pip_high_finding_blocks(self) -> None:
        report = {"vulnerabilities": [{"ratings": [{"severity": "high"}]}]}
        self.assertEqual(1, self.run_report("pip", report))

    def test_npm_severity_policy(self) -> None:
        for rating, expected in (("info", 0), ("low", 0), ("high", 1), ("critical", 1), ("other", 1)):
            with self.subTest(rating=rating):
                report = {"vulnerabilities": {"example": {"severity": rating}}}
                self.assertEqual(expected, self.run_report("npm", report))

    def test_npm_medium_finding_does_not_block(self) -> None:
        report = {"vulnerabilities": {"example": {"severity": "moderate"}}}
        self.assertEqual(0, self.run_report("npm", report))

    def test_unclassified_finding_fails_closed(self) -> None:
        report = {"vulnerabilities": [{"ratings": [{}]}]}
        self.assertEqual(1, self.run_report("pip", report))

    def test_pip_finding_without_ratings_fails_closed(self) -> None:
        report = {"vulnerabilities": [{}]}
        self.assertEqual(1, self.run_report("pip", report))

    def run_report_output(self, kind: str, document: dict) -> tuple[int, str]:
        import contextlib
        import io

        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = self.run_report(kind, document)
        return code, buffer.getvalue()

    def test_pip_findings_name_the_package(self) -> None:
        # Shape of a real pip-audit --format cyclonedx-json report: no ratings,
        # and the package is reached through the affects bom-ref.
        report = {
            "components": [
                {"bom-ref": "BomRef.1", "name": "requests", "version": "2.19.0"},
                {"bom-ref": "BomRef.2", "name": "certifi", "version": "2026.7.22"},
            ],
            "vulnerabilities": [
                {
                    "id": "PYSEC-2018-28",
                    "affects": [{"ref": "BomRef.1"}],
                    "recommendation": "Upgrade",
                }
            ],
        }
        code, output = self.run_report_output("pip", report)
        self.assertEqual(1, code)  # unrated, so it still fails closed
        self.assertIn("  PYSEC-2018-28: requests 2.19.0\n", output)
        self.assertIn("pip audit: 1 finding(s)", output)

    def test_pip_finding_with_unknown_ref_still_reports(self) -> None:
        report = {"vulnerabilities": [{"id": "GHSA-xxxx", "affects": [{"ref": "BomRef.9"}]}]}
        code, output = self.run_report_output("pip", report)
        self.assertEqual(1, code)
        self.assertIn("GHSA-xxxx: BomRef.9", output)

    def test_npm_findings_name_the_package(self) -> None:
        report = {"vulnerabilities": {"source-map-js": {"severity": "high", "range": "<1.2.2"}}}
        code, output = self.run_report_output("npm", report)
        self.assertEqual(1, code)
        self.assertIn("source-map-js: high (<1.2.2)", output)

    def test_clean_report_prints_no_findings(self) -> None:
        code, output = self.run_report_output("pip", {"components": [], "vulnerabilities": []})
        self.assertEqual(0, code)
        self.assertEqual("pip audit: 0 finding(s); blocking=[]; informational=[]; unknown=0\n", output)

    def test_npm_clean_report_passes(self) -> None:
        self.assertEqual(0, self.run_report("npm", {"vulnerabilities": {}}))

    def test_npm_error_body_without_vulnerabilities_fails(self) -> None:
        # npm prints an error body like this when the registry request fails.
        report = {"error": {"code": "ENOAUDIT", "summary": "audit endpoint returned an error"}}
        self.assertEqual(2, self.run_report("npm", report))

    def test_npm_vulnerabilities_not_an_object_fails(self) -> None:
        self.assertEqual(2, self.run_report("npm", {"vulnerabilities": []}))


class ReviewedAdvisoryTests(unittest.TestCase):
    def setUp(self):
        self.identifier = "CVE-2026-137940"
        self.component = {"bom-ref": "component", "name": "Pillow", "version": "13.0.0"}
        self.finding = {"id": self.identifier, "affects": [{"ref": "component"}]}
        self.report = {"components": [self.component], "vulnerabilities": [self.finding]}
        self.entry = {"package": {"ecosystem": "pip", "name": "pillow"},
                      "vulnerable_version_range": "<= 13.0.0"}
        self.advisory = {"cve_id": self.identifier, "ghsa_id": "GHSA-rr9w-vmjp-9cg9",
                         "type": "reviewed", "withdrawn_at": None, "severity": "medium",
                         "vulnerabilities": [self.entry]}
        request = patch("urllib.request.urlopen")
        self.open = request.start()
        self.addCleanup(request.stop)

    def check(self, payload, expected, *, enabled=True):
        import io

        def respond(request, timeout):
            self.assertEqual(timeout, 8)
            self.assertFalse(request.has_header("Authorization"))
            response = io.BytesIO(json.dumps(payload).encode())
            response.geturl = lambda: request.full_url
            response.headers = {}
            return response

        self.open.side_effect = respond
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.json"
            path.write_text(json.dumps(self.report), encoding="utf-8")
            args = ["audit", "pip", str(path)]
            if enabled:
                args.append("--github-reviewed")
            self.assertEqual(check_audit_severity.main(args), expected)

    def test_cve_matches_once_per_report(self):
        self.report["vulnerabilities"].append(self.finding)
        self.check([self.advisory], 0)
        self.open.assert_called_once()
        self.assertIn("?cve_id=CVE-2026-137940&type=reviewed", self.open.call_args.args[0].full_url)

    def test_direct_ghsa_and_severity_policy(self):
        self.finding["id"] = self.advisory["ghsa_id"]
        for severity in ("low", "medium", "moderate", "high", "critical", "info", "unknown", None):
            with self.subTest(severity=severity):
                self.check(dict(self.advisory, severity=severity),
                           0 if severity in ("low", "medium", "moderate") else 1)

    def test_unverified_results_block(self):
        for payload in ([], [self.advisory] * 2, {}, [None],
                        [dict(self.advisory, cve_id="CVE-2000-0001")],
                        [dict(self.advisory, type="unreviewed")],
                        [dict(self.advisory, withdrawn_at="2026-12-21")],
                        [dict(self.advisory, vulnerabilities=[])]):
            with self.subTest(payload=payload):
                self.check(payload, 1)

    def test_requires_matching_package_and_range(self):
        for ecosystem, name, constraint in (
            ("npm", "Pillow", "<= 13.0.0"), ("pip", "other", "<= 13.0.0"),
            ("pip", "pillow", "< 13.0.0"), ("pip", "pillow", ""),
            ("pip", "pillow", "unparseable"),
        ):
            self.entry.update(package={"ecosystem": ecosystem, "name": name},
                              vulnerable_version_range=constraint)
            self.check([self.advisory], 1)

    def test_all_target_refs_must_resolve_uniquely(self):
        self.report["components"].append(dict(self.component))
        self.check([self.advisory], 1)
        self.report["components"][1].update({"bom-ref": "other", "version": "13.1.0"})
        self.finding["affects"].append({"ref": "other"})
        self.check([self.advisory], 1)

    def test_no_lookup_for_disabled_or_already_rated_findings(self):
        self.check([self.advisory], 1, enabled=False)
        self.finding["ratings"] = [{"severity": "low"}, {"severity": "critical"}]
        self.check([self.advisory], 1)
        self.finding["ratings"] = [{"severity": "unknown"}]
        self.check([self.advisory], 1)
        self.open.assert_not_called()

    def test_unsupported_id_never_makes_request(self):
        self.finding["id"] = "CVE-2026-137940&extra=true"
        self.check([self.advisory], 1)
        self.open.assert_not_called()

    def test_unavailable_service_blocks_and_caches_failure(self):
        self.open.side_effect = TimeoutError()
        self.report["vulnerabilities"].append(self.finding)
        self.assertEqual([None, None], check_audit_severity.pip_severities(self.report, verify=True))
        self.open.assert_called_once()


if __name__ == "__main__":
    unittest.main()
