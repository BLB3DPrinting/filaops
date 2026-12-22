"""Validate PR declarations on CircleCI. Rerun after description-only edits."""

import json
import os
import re
import urllib.request

from markdown_it import MarkdownIt


def _item_text(children) -> str:
    """Match visible first-line text without turning code examples into checks."""
    parts = []
    for child in children:
        if child.type in ("softbreak", "hardbreak"):
            break
        if child.type == "text":
            parts.append(child.content)
        elif child.type == "code_inline":
            parts.append(f"`{child.content}`")
    return "".join(parts).strip()


def _sections(body: str) -> dict[str, list[str]]:
    """Use Markdown block structure to separate list items from examples."""
    sections: dict[str, list[str]] = {}
    current = None
    quoted = 0
    tokens = MarkdownIt("commonmark").parse(body)
    for index, token in enumerate(tokens):
        if token.type == "blockquote_open":
            quoted += 1
        elif token.type == "blockquote_close":
            quoted -= 1
        if quoted or token.type != "inline":
            continue

        parent = tokens[index - 1]
        if parent.type == "heading_open" and parent.level == 0:
            if parent.tag in ("h1", "h2"):
                current = None
            if parent.tag == "h2":
                current = token.content.strip().casefold()
                sections.setdefault(current, [])
            continue
        if not current or parent.type != "paragraph_open":
            continue

        # Only the first paragraph of a real list item can declare a check.
        if current in ("testing", "checklist"):
            # GitHub task markers must be literal source, before HTML or inline formatting.
            if not re.match(r"^\[[ xX]\] ", token.content):
                continue
            if index >= 2 and tokens[index - 2].type == "list_item_open":
                sections[current].append(_item_text(token.children or []))
        elif any(child.type in ("text", "code_inline") and child.content.strip()
                 for child in token.children or []):
            sections[current].append(token.content)
    return sections


def incomplete(body: str) -> list[str]:
    """Check declarations only. Reviewers verify whether they are accurate."""
    sections = _sections(body)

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
        item = r"^\[([ xX])\] " + re.escape(label) + r"(?:\s+(.*))?$"
        matches = [m for line in sections.get(section, [])
                   if (m := re.fullmatch(item, line))]
        if len(matches) == 1:
            mark, note = matches[0].groups()
            if mark.lower() == "x":
                continue
            if label in tests and re.fullmatch(r"- N/A:\s+\S.*", note or "", re.I):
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
