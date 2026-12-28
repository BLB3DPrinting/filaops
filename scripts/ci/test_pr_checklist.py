"""Exercise the live PR template without network access."""

import io
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.ci.check_pr_checklist import incomplete, main


class ChecklistTests(unittest.TestCase):
    def setUp(self):
        template = Path(__file__).resolve().parents[2] / ".github/pull_request_template.md"
        self.blank = template.read_text(encoding="utf-8")
        self.body = self.blank.replace("[ ]", "[x]")
        for heading in ("Summary", "Related Issues", "Changes"):
            self.body = self.body.replace(f"## {heading}", f"## {heading}\nExample")

    def test_template(self):
        self.assertEqual(incomplete(self.body), [])
        self.assertTrue(incomplete(self.blank))
        self.assertFalse(incomplete(self.body.replace("## Summary", "## Summary\n~~~\n<!--\n~~~")))
        for hidden in ("<!--\n{}\n-->", "~~~\n{}\n~~~"):
            self.assertEqual(incomplete(hidden.format("## Summary\nExample")), incomplete(""))

    def test_markdown_examples(self):
        import textwrap

        for indent in ("    ", "\t"):
            self.assertEqual(incomplete(textwrap.indent(self.body, indent)), incomplete(""))
        for span in ("`<!--`", "``<!--``"):
            self.assertFalse(incomplete(self.body.replace("Example", "Handle " + span)))

    def test_nested_items_and_indented_code(self):
        item = "- [x] API endpoint tested"
        for prefix in ("- API checks", "1. API checks"):
            nested = self.body.replace(item, prefix + "\n    " + item)
            self.assertEqual(incomplete(nested), [])
            unchecked = nested.replace(item, item.replace("[x]", "[ ]"))
            self.assertEqual(incomplete(unchecked), ["API endpoint tested"])
        for example in ("\n    " + item + "\n", "> " + item, "- `[x] API endpoint tested`"):
            body = self.body.replace(item, "").replace("## Testing", "## Testing\n" + example)
            self.assertEqual(incomplete(body), ["API endpoint tested"])

    def test_comment_and_code_span_boundaries(self):
        for example in ("<!-- See `notes --> Use `details` below.",
                        "See <!-- `notes --> Use `details` below.",
                        "Handle `<!--` and <!-- ` --> continue."):
            body = self.body.replace("## Testing", example + "\n\n## Testing")
            self.assertEqual(incomplete(body), [])

    def test_comment_marker_in_fence_info(self):
        for fence in ("```", "~~~"):
            block = f"{fence}html <!-- example\n## Testing\n- [x] API endpoint tested\n{fence}"
            body = self.body.replace("## Testing", block + "\n\n## Testing")
            self.assertEqual(incomplete(body), [])

    def test_visible_checklist_text(self):
        item = "[x] API endpoint tested"
        for replacement, valid in (
            (item + "<!-- note -->", True),
            ("[ ] API endpoint tested - N/A: <!-- explain here -->", False),
            ("[ ] API endpoint tested - N/A: <!-- note --> no API changes", True),
            ("`[x] API endpoint tested`<!-- note -->", False),
            ("[ ] API endpoint tested - N/A: <span></span>", False),
        ):
            with self.subTest(replacement=replacement):
                body = self.body.replace(item, replacement)
                self.assertEqual(incomplete(body), [] if valid else ["API endpoint tested"])

    def test_checkbox_requires_literal_marker(self):
        item = "[x] API endpoint tested"
        for example in ("<code>" + item + "</code>", "<CODE>" + item + "</CODE>",
                        "<span>" + item + "</span>", "`" + item + "`",
                        r"\[x\] API endpoint tested", "&#91;x&#93; API endpoint tested"):
            with self.subTest(example=example):
                body = self.body.replace(item, example)
                self.assertEqual(incomplete(body), ["API endpoint tested"])

    def test_applicability(self):
        for label in ("API endpoint tested", "No PRO code in core changes"):
            for suffix in ("", " - N/A:", " - N/A: documentation only"):
                body = self.body.replace(f"[x] {label}", f"[ ] {label}{suffix}")
                valid = label.startswith("API") and suffix.endswith("only")
                self.assertEqual(incomplete(body), [] if valid else [label])

    @patch.dict(os.environ, {"CIRCLE_SHA1": "a" * 40, "CIRCLE_PULL_REQUEST": "pr"})
    @patch("urllib.request.urlopen")
    def test_current_pr(self, request):
        for revision, body, valid in (("a", self.body, True), ("b", self.body, False),
                                      ("a", None, False)):
            pr = dict(number=1, state="open", head=dict(sha=revision * 40),
                      user=dict(login="contributor"), body=body)
            request.return_value = io.BytesIO(json.dumps([pr]).encode())
            if valid:
                main()
            else:
                with self.assertRaises(SystemExit):
                    main()

    @patch.dict(os.environ, {"CIRCLE_SHA1": "a" * 40, "CIRCLE_PULL_REQUEST": "pr"})
    @patch("urllib.request.urlopen")
    def test_fork_pr_on_a_later_page(self, request):
        def pull(number, revision, body):
            return dict(number=number, state="open", head=dict(sha=revision * 40),
                        user=dict(login="contributor"), body=body)

        def respond(url, timeout):
            # GitHub links no PR to a fork commit, so only the open-PR list finds it.
            if "/commits/" in url:
                pulls = []
            elif url.endswith("&page=1"):
                pulls = [pull(number, "b", "") for number in range(100)]
            else:
                pulls = [pull(100, "a", body)]
            return io.BytesIO(json.dumps(pulls).encode())

        request.side_effect = respond
        body = self.body
        main()
        body = ""
        with self.assertRaisesRegex(SystemExit, "Update the PR description"):
            main()
