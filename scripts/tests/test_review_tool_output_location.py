"""Tests that typescript-review and golang-review say why their tool output stays outside `.scratch/` (ticket #353, spec #334).

CONTRIBUTING.md's "Where a skill writes its files" rule puts a skill's temporary files under `.scratch/<skill>/`,
and lets a skill that must keep a file elsewhere say where and why. Ticket #353 checked each review tool against a
git-ignored `.scratch/` folder. Some tools read it (Biome with no `vcs.useIgnoreFile`, `gosec ./...`, `gofmt -l .`),
and a temporary worktree nested under it takes the user's `node_modules` or `go.work` from the directories above.
So both skills keep the temporary worktree and tool output outside the repository. These tests check that each
skill says so, with the reason, and says what to do when the host refuses a write there.
"""

from pathlib import Path
import unittest


REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "plugins/company-skills/skills"

# Per skill: the tools the ticket found reading a git-ignored `.scratch/`, and what a nested worktree inherits.
SKILL_FACTS = {
    "typescript-review": {"readers": ["Biome", "vcs.useIgnoreFile"], "inherits": "node_modules"},
    "golang-review": {"readers": ["gosec", "gofmt"], "inherits": "go.work"},
}


def paragraph_with(text, needle):
    """Return the line of a Markdown text, a paragraph or a list item, that contains needle, or an empty string."""
    for line in text.splitlines():
        if needle in line:
            return line
    return ""


class ToolOutputLocationTest(unittest.TestCase):
    def read(self, skill, name):
        return (SKILLS / skill / "references" / name).read_text(encoding="utf-8")

    def test_checks_say_tool_output_stays_outside_scratch_and_why(self):
        for skill, facts in SKILL_FACTS.items():
            with self.subTest(skill=skill):
                block = paragraph_with(self.read(skill, "checks.md"), "Write every file")
                self.assertIn("outside the repository", block)
                self.assertIn("`.scratch/`", block, "names the folder CONTRIBUTING.md's rule would use")
                for reader in facts["readers"]:
                    self.assertIn(reader, block, f"names {reader} as a tool that reads a git-ignored .scratch/")

    def test_target_says_the_worktree_stays_outside_scratch_and_why(self):
        for skill, facts in SKILL_FACTS.items():
            with self.subTest(skill=skill):
                block = paragraph_with(self.read(skill, "target.md"), "Choose a directory outside the repository")
                self.assertIn("`.scratch/`", block)
                self.assertIn(facts["inherits"], block, "says what a worktree nested in the user's tree inherits")

    def test_target_says_what_to_do_when_a_write_outside_is_refused(self):
        for skill in SKILL_FACTS:
            with self.subTest(skill=skill):
                block = paragraph_with(self.read(skill, "target.md"), "Choose a directory outside the repository")
                self.assertIn("refuses", block)
                self.assertIn("reading alone", block)

    def test_neither_skill_writes_under_scratch(self):
        for skill in SKILL_FACTS:
            with self.subTest(skill=skill):
                for path in (SKILLS / skill).rglob("*.md"):
                    if "tests" in path.relative_to(SKILLS / skill).parts:
                        continue
                    self.assertNotIn(f".scratch/{skill}", path.read_text(encoding="utf-8"), str(path))


if __name__ == "__main__":
    unittest.main()
