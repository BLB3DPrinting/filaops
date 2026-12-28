"""Apply the repository's high/critical dependency-audit merge policy."""

from __future__ import annotations

import json
import re
import sys
import urllib.request
from http.client import HTTPException
from pathlib import Path


BLOCKING = {"high", "critical"}
GITHUB_SEVERITIES = BLOCKING | {"low", "medium", "moderate"}
REPORT_SEVERITIES = GITHUB_SEVERITIES | {"info"}
ADVISORIES = "https://api.github.com/advisories"
MAX_LOOKUPS = 12


def fetch_reviewed(identifier: str) -> dict:
    """Send only a validated public advisory ID. Never send repository credentials."""
    if re.fullmatch(r"CVE-\d{4}-\d{4,}", identifier, re.ASCII):
        url = f"{ADVISORIES}?cve_id={identifier}&type=reviewed"
        key = "cve_id"
    elif re.fullmatch(r"GHSA-[a-z0-9]{4}(?:-[a-z0-9]{4}){2}", identifier):
        url = f"{ADVISORIES}/{identifier}"
        key = "ghsa_id"
    else:
        raise ValueError("unsupported advisory ID")

    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=8) as response:
        if response.geturl() != url or response.headers.get("Link"):
            raise ValueError("redirected or paginated response")
        result = json.load(response)
    if key == "cve_id":
        if not isinstance(result, list) or len(result) != 1:
            raise ValueError("expected one reviewed advisory")
        result = result[0]
    if (not isinstance(result, dict) or result.get(key) != identifier
            or result.get("type") != "reviewed" or result.get("withdrawn_at", True) is not None
            or result.get("severity") not in GITHUB_SEVERITIES):
        raise ValueError("unverified advisory")
    return result


def matches_package(advisory: dict, component: dict) -> bool:
    """Use PyPI normalization and PEP 440, never lexical version comparisons."""
    from packaging.specifiers import SpecifierSet
    from packaging.utils import canonicalize_name
    from packaging.version import Version

    name = canonicalize_name(component["name"], validate=True)
    version = Version(component["version"])
    for entry in advisory["vulnerabilities"]:
        package = entry["package"]
        if package["ecosystem"] != "pip" or canonicalize_name(package["name"], validate=True) != name:
            continue
        affected = entry["vulnerable_version_range"]
        if not isinstance(affected, str) or not affected.strip():
            raise ValueError("missing affected range")
        if SpecifierSet(affected).contains(version, prereleases=True):
            return True
    return False


def verified_rating(finding: dict, components: list, cache: dict) -> str | None:
    identifier = finding.get("id")
    targets = finding.get("affects")
    if not isinstance(identifier, str) or not isinstance(targets, list) or not targets:
        return None
    try:
        packages = []
        for target in targets:
            ref = target["ref"]
            if not isinstance(ref, str) or not ref.strip():
                return None
            # Missing and ambiguous component links must both block.
            component, = [c for c in components if c.get("bom-ref") == ref]
            packages.append(component)
        if identifier not in cache:
            if len(cache) >= MAX_LOOKUPS:
                return None
            cache[identifier] = None  # Do not retry a failed ID during this run.
            cache[identifier] = fetch_reviewed(identifier)
        advisory = cache[identifier]
        if advisory and all(matches_package(advisory, c) for c in packages):
            rating = advisory["severity"]
            print(f"  {identifier}: {rating} (GitHub reviewed, package and version verified)")
            return rating
    except (OSError, HTTPException, ValueError, KeyError, AttributeError, TypeError, ImportError) as error:
        print(f"  Advisory verification failed ({type(error).__name__})", file=sys.stderr)
    return None


def pip_severities(document: dict, *, verify: bool = False) -> list[str | None]:
    severities: list[str | None] = []
    cache = {}
    for vulnerability in document.get("vulnerabilities", []):
        ratings = vulnerability.get("ratings")
        if ratings is None or ratings == []:
            rating = verified_rating(vulnerability, document.get("components", []), cache) if verify else None
            severities.append(rating)
            continue
        if not isinstance(ratings, list):
            raise ValueError("invalid ratings")
        # Never replace an existing rating with a lower external severity.
        severities.extend(rating.get("severity", "").lower() or None for rating in ratings)
    return severities


def pip_findings(document: dict) -> list[str]:
    """One line per pip-audit finding: advisory id, package and version.

    pip-audit's CycloneDX report links each vulnerability to its package
    through a bom-ref and carries no severity ratings, so without this the
    CI log only says how many findings there were.
    """
    components = {
        component.get("bom-ref"): component
        for component in document.get("components") or []
        if isinstance(component, dict)
    }
    lines = []
    for vulnerability in document.get("vulnerabilities") or []:
        refs = [affected.get("ref") for affected in vulnerability.get("affects") or [] if isinstance(affected, dict)]
        packages = [
            f"{components[ref].get('name')} {components[ref].get('version')}" if ref in components else str(ref)
            for ref in refs
        ] or ["unknown package"]
        lines.append(f"{vulnerability.get('id', 'unknown id')}: {', '.join(packages)}")
    return lines


def npm_findings(document: dict) -> list[str]:
    """One line per npm audit finding: package, severity, affected range."""
    return [
        f"{name}: {(entry.get('severity') or 'unknown severity')} ({entry.get('range') or 'unknown range'})"
        for name, entry in sorted((document.get("vulnerabilities") or {}).items())
        if isinstance(entry, dict)
    ]


def npm_severities(document: dict) -> list[str | None]:
    return [
        (entry.get("severity") or "").lower() or None
        for entry in (document.get("vulnerabilities") or {}).values()
    ]


def main(argv: list[str]) -> int:
    verify = argv[3:] == ["--github-reviewed"] and argv[1] == "pip"
    if (len(argv) != 3 and not verify) or argv[1] not in {"pip", "npm"}:
        print("usage: check_audit_severity.py pip|npm REPORT.json [--github-reviewed]", file=sys.stderr)
        return 2

    kind = argv[1]
    report_path = Path(argv[2])
    try:
        document = json.loads(report_path.read_text(encoding="utf-8"))
        # A real npm audit report always carries a vulnerabilities object, even
        # an empty one. When the registry request fails npm prints an error
        # body instead; reading that as "no findings" would pass the gate
        # without an audit, so fail closed.
        if kind == "npm" and not isinstance(document.get("vulnerabilities"), dict):
            print("npm audit report has no vulnerabilities object; the audit did not complete", file=sys.stderr)
            return 2
        if kind == "pip" and not isinstance(document.get("vulnerabilities", []), list):
            raise ValueError("invalid vulnerability list")
        severities = pip_severities(document, verify=verify) if kind == "pip" else npm_severities(document)
        findings = pip_findings(document) if kind == "pip" else npm_findings(document)
    except (OSError, ValueError, AttributeError, TypeError) as error:
        print(f"dependency audit report is invalid: {error}", file=sys.stderr)
        return 2

    unknown = sum(severity not in REPORT_SEVERITIES for severity in severities)
    blocking = sorted({severity for severity in severities if severity in BLOCKING})
    informational = sorted({severity for severity in severities if severity in REPORT_SEVERITIES - BLOCKING})

    for finding in findings:
        print(f"  {finding}")
    print(f"{kind} audit: {len(severities)} finding(s); blocking={blocking}; informational={informational}; unknown={unknown}")
    if unknown:
        print("dependency audit contains unclassified findings; failing closed", file=sys.stderr)
        return 1
    return 1 if blocking else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
