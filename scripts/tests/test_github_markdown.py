"""Exercise the published recipe for writing literal GitHub Markdown."""

from pathlib import Path
import re
import subprocess
import tempfile
import unittest


SKILLS = Path(__file__).resolve().parents[2] / "plugins" / "company-skills" / "skills"


class GitHubMarkdownTest(unittest.TestCase):
    def test_documented_writer_preserves_markdown_without_running_commands(self):
        guide = (SKILLS / "using-github" / "SKILL.md").read_text()
        section = re.search(r"(?ms)^## Write GitHub Markdown\n(.*?)(?=^## |\Z)", guide)
        self.assertIsNotNone(section, "using-github needs a literal Markdown recipe")
        example = re.search(r"(?ms)^```sh\n([^\n]+)\n.*?\n([^\n]+)\n```$", section[1])
        self.assertIsNotNone(example, "the recipe needs a runnable shell example")
        opening, closing = example.groups()
        markdown = (
            "<!-- review-fix-loop:summary -->\n"
            "Fix `ee567b324bbcd9a2d7c88c5cced8c560ac318aae` in `src/price table.py:42`.\n"
            "Literal shell examples: $(touch dollar-command-ran) and `touch backtick-command-ran`.\n"
            "\n```sh\n"
            "price=$PRICE\n"
            "```\n"
        )

        with tempfile.TemporaryDirectory() as directory:
            subprocess.run(
                ["/bin/sh", "-eu", "-c", f"{opening}\n{markdown}{closing}\n"],
                cwd=directory,
                env={"body_file": "comment body.md", "PATH": "/bin:/usr/bin", "PRICE": "499"},
                check=True,
            )
            self.assertEqual({path.name for path in Path(directory).iterdir()}, {"comment body.md"})
            self.assertEqual((Path(directory) / "comment body.md").read_bytes(), markdown.encode())

    def test_summary_checks_intended_evidence_before_either_write(self):
        guide = (SKILLS / "review-fix-loop" / "references" / "recovery-and-summary.md").read_text()
        summary = guide.split("## The summary comment", 1)[1].split("## A write with no clear answer", 1)[0]
        before, writes = summary.split("--method PATCH", 1)
        for phrase in ("Write GitHub Markdown", "check the file", "marker", "commit hashes", "verified citations"):
            self.assertIn(phrase, before)
        self.assertIn("--method POST", writes)
        self.assertIn("Read it back", writes.split("--method POST", 1)[1])

    def test_resolved_and_refuted_replies_check_their_evidence_before_posting(self):
        for skill, evidence in (("review-fix-loop", "fixing commit"), ("review-resolve", "verified citations")):
            with self.subTest(skill=skill):
                guide = (SKILLS / skill / "SKILL.md").read_text()
                before, after = guide.split("/replies -F body=@", 1)
                self.assertRegex(before, rf"Write GitHub Markdown[^\n]+check the file[^\n]+marker[^\n]+{evidence}")
                self.assertIn("read the reply back", after.lower())
