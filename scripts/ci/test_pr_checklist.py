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
