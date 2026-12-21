"""Validate PR declarations on CircleCI. Rerun after description-only edits."""

import json
import os
import re
import urllib.request


def incomplete(body: str) -> list[str]:
    """Check declarations only. Reviewers verify whether they are accurate."""
    comment = False
    sections = {}
    current = None
    fence = None
    for line in body.splitlines():
        if line.expandtabs(4).startswith("    ") and not comment:
            continue
        line = line.strip()
        if fence:
            if line.startswith(fence) and not line.strip(fence[0]):
                fence = None
            continue
        # Keep literal comment delimiters inside single-line code spans inert.
        if not comment and not line.startswith(("```", "~~~")):
            line = re.sub(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)", "CODE", line)
        visible = ""
        while line:
            if comment:
                _, end, line = line.partition("-->")
                comment = not end
            else:
                prefix, start, line = line.partition("<!--")
                visible += prefix
                comment = bool(start)
        line = visible.strip()
        marker = re.match(r"^`{3,}|^~{3,}", line)
        if marker:
            fence = marker.group()
        elif line.startswith("## "):
            current = line[3:].strip().casefold()
            sections.setdefault(current, [])
        elif current and line.strip("-* "):
            sections[current].append(line)

    missing = []
    for heading in ("Summary", "Related Issues", "Changes"):
        if not sections.get(heading.casefold()):
            missing.append(heading)

    tests = [
        "Manual browser validation (eyes and mouse)",
        "API endpoint tested",
        "Fresh database tested",
        "Tested on Windows (if backend/seed changes)",
    ]
    declarations = [
        "No secrets or business data committed",
        "No PRO code in core changes",
        "No code copied from outside sources",
    ]
    for label in tests + declarations:
        section = "testing" if label in tests[:3] else "checklist"
        item = r"^[-*] \[([ xX])\] " + re.escape(label) + r"(?:\s+(.*))?$"
        matches = [m for line in sections.get(section, [])
                   if (m := re.fullmatch(item, line))]
        if len(matches) == 1:
            mark, note = matches[0].groups()
            if mark.lower() == "x":
                continue
            if label in tests and re.fullmatch(r"- N/A: \S.*", note or "", re.I):
                continue
        missing.append(label)

    return missing


def main():
    sha = os.environ["CIRCLE_SHA1"]
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise SystemExit("Invalid CircleCI revision")
    # Query the public Core repository without a token, including fork PRs.
    url = f"https://api.github.com/repos/BLB3DPrinting/filaops/commits/{sha}/pulls"
    with urllib.request.urlopen(url, timeout=20) as response:
        pulls = json.load(response)
    if not isinstance(pulls, list):
        raise SystemExit("Unexpected GitHub response")
    current = [pr for pr in pulls if pr["state"] == "open" and pr["head"]["sha"] == sha]
    if not current:
        if os.environ.get("CIRCLE_PULL_REQUEST") or os.environ.get("CIRCLE_PULL_REQUESTS"):
            raise SystemExit("No matching open PR. Rerun for the current head.")
        print("No open PR found for this revision. Rerun after opening the PR.")
        return
    failed = False
    for pr in current:
        if pr["user"]["login"] == "dependabot[bot]":
            continue
        for label in incomplete(pr["body"] or ""):
            print(f"PR #{pr['number']} needs a completed template item: {label}")
            failed = True
    if failed:
        raise SystemExit("Update the PR description and rerun this job.")
    print("PR template check complete. Reviewers must verify the evidence.")


if __name__ == "__main__":
    main()
