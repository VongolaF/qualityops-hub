import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
CONFCLI_SRC = REPO_ROOT / ".github" / "tools" / "confcli" / "src"
if str(CONFCLI_SRC) not in sys.path:
    sys.path.insert(0, str(CONFCLI_SRC))

import confcli.main as confcli_main


class ConfcliMarkdownConversionTests(unittest.TestCase):
    def test_heading_generates_anchor_and_slug(self):
        result = confcli_main._markdown_to_storage("## Release Notes")

        self.assertIn('ac:name="anchor"', result)
        self.assertIn('<ac:parameter ac:name="">release-notes</ac:parameter>', result)
        self.assertIn('<h2>Release Notes</h2>', result)

    def test_anchor_links_convert_to_confluence_link_macro(self):
        result = confcli_main._inline_md("See [details](#release-notes)")

        self.assertIn('<ac:link ac:anchor="release-notes">', result)
        self.assertIn('<ac:plain-text-link-body><![CDATA[details]]>', result)

    def test_plain_text_html_chars_are_escaped(self):
        result = confcli_main._markdown_to_storage("Threshold < 1% & stable")

        self.assertIn('<p>Threshold &lt; 1% &amp; stable</p>', result)


if __name__ == "__main__":
    unittest.main()