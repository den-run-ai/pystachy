"""Relative Markdown links resolve to tracked paths and GitHub's heading anchors."""

import io
from pathlib import Path
import subprocess
import tempfile
import unittest

from check_doc_links import anchors, check, links, slug


class SlugTests(unittest.TestCase):
    def test_github_anchor_of_heading_text(self):
        cases = {
            "Library support at a glance": "library-support-at-a-glance",
            "Subclasses of `list` and `dict`": "subclasses-of-list-and-dict",
            "What's new?": "whats-new",
            "64-bit boundaries": "64-bit-boundaries",
            "`__getattr__` and *fallback*": "__getattr__-and-fallback",
            "[Linked](other.md) heading": "linked-heading",
            "🟢 Native": "-native",
            "Café, déjà vu": "café-déjà-vu",
            "importlib.metadata": "importlibmetadata",
        }
        for text, expected in cases.items():
            self.assertEqual(slug(text), expected, text)

    def test_repeated_headings_are_numbered_and_html_anchors_count(self):
        text = "# Usage\n\n## Usage\n\n### Usage\n\n<a id=\"kept-name\"></a>\n"
        self.assertEqual(anchors(text), {"usage", "usage-1", "usage-2", "kept-name"})

    def test_headings_in_fenced_code_define_nothing(self):
        text = "# Real\n\n```sh\n# not a heading\n```\n\n~~~~\n## nor this\n~~~~\n"
        self.assertEqual(anchors(text), {"real"})


class LinkTests(unittest.TestCase):
    def test_links_outside_code_on_the_lines_of_their_targets(self):
        text = ("See [a](a.md) and ![img](img.png \"title\").\n"
                "`[not](code.md)` and\n"
                "```\n[nor](fenced.md)\n```\n"
                "[wrapped\ntext](b.md#part) and [ref]: <c d.md>\n"
                "[ref2]: e.md\n")
        self.assertEqual(list(links(text)),
                         [(1, "a.md"), (1, "img.png"), (7, "b.md#part"), (8, "e.md")])


class CheckTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        subprocess.run(["git", "init", "--quiet", "--template="], cwd=self.root, check=True)

    def add(self, path, content):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        subprocess.run(["git", "add", path], cwd=self.root, check=True)

    def run_check(self):
        out, err = io.StringIO(), io.StringIO()
        return check(self.root, out=out, err=err), out.getvalue(), err.getvalue()

    def test_resolving_links_pass(self):
        self.add("README.md", "# Top\n\n[guide](docs/guide.md#a-section), [dir](docs/),"
                 " [self](#top), [root](/docs/guide.md), [lines](src/x.py#L3-L5),"
                 " [web](https://example.com/missing.md), [mail](mailto:a@example.com)\n")
        self.add("docs/guide.md", "# Guide\n\n## A section\n")
        self.add("src/x.py", "x = 1\n")
        status, out, err = self.run_check()
        self.assertEqual((status, err), (0, ""))
        self.assertIn("5 relative links in 2 Markdown files resolve", out)

    def test_missing_paths_and_anchors_are_reported_with_lines(self):
        self.add("docs/a.md", "# A\n\n[gone](../tests/errors/old.py)\n"
                 "[anchor](b.md#no-such-heading)\n[local](#nowhere)\n[up](../../outside.md)\n")
        self.add("docs/b.md", "# B\n")
        status, _, err = self.run_check()
        self.assertEqual(status, 1)
        self.assertIn("docs/a.md:3: ../tests/errors/old.py: no such tracked path", err)
        self.assertIn("docs/a.md:4: b.md#no-such-heading: no such anchor in docs/b.md", err)
        self.assertIn("docs/a.md:5: #nowhere: no such anchor in docs/a.md", err)
        self.assertIn("docs/a.md:6: ../../outside.md: no such tracked path", err)
        self.assertIn("4 of 4 relative links do not resolve", err)

    def test_untracked_files_do_not_satisfy_a_link(self):
        self.add("a.md", "[draft](draft.md)\n")
        (self.root / "draft.md").write_text("# Draft\n")
        status, _, err = self.run_check()
        self.assertEqual(status, 1)
        self.assertIn("draft.md: no such tracked path", err)

    def test_named_anchor_into_a_file_that_is_not_markdown_fails(self):
        self.add("a.md", "[code](x.py#helper)\n")
        self.add("x.py", "def helper(): pass\n")
        status, _, err = self.run_check()
        self.assertEqual(status, 1)
        self.assertIn("anchor into a file that is not Markdown", err)


if __name__ == "__main__":
    unittest.main()
