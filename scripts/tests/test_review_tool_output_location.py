"""Tests where typescript-review and golang-review keep their tool output (ticket #353, spec #334).

CONTRIBUTING.md's "Where a skill writes its files" rule puts a skill's temporary files under `.scratch/<skill>/`,
and lets a skill that must keep a file elsewhere say where and why. Ticket #353 checked each review tool against a
git-ignored `.scratch/` folder.

- Biome reads a git-ignored `.scratch/` unless the configuration turns on VCS integration (`vcs.enabled` with
  `vcs.clientKind` git) and `vcs.useIgnoreFile`, and it checks JSON as well as TypeScript. So typescript-review keeps
  its tool output outside the repository and says why.
- `gosec ./...` and `gofmt -l .` read `.scratch/`, but only its `.go` files, and the review's tool output holds none.
  Every other Go tool skips the folder. So golang-review writes its tool output under `.scratch/golang-review/`.

Both skills keep the temporary worktree outside the repository: a worktree nested under `.scratch/` takes the user's
`node_modules` or `go.work` from the directories above. These tests check that each skill says so, with the reason,
and says what to do when the host refuses a write there.
"""

from pathlib import Path
import unittest


REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "plugins/company-skills/skills"

# Per skill: what a worktree nested in the user's tree inherits from the directories above it.
INHERITS = {"typescript-review": "node_modules", "golang-review": "go.work"}


def paragraph_with(text, needle):
    """Return the line of a Markdown text, a paragraph or a list item, that contains needle, or an empty string."""
    for line in text.splitlines():
        if needle in line:
            return line
    return ""


def read(skill, name):
    return (SKILLS / skill / name).read_text(encoding="utf-8")


class TypescriptReviewOutputTest(unittest.TestCase):
    def test_checks_say_tool_output_stays_outside_scratch_and_why(self):
        text = read("typescript-review", "references/checks.md")
        block = paragraph_with(text, "Write every file")
        self.assertIn("outside the repository", block)
        self.assertIn("`.scratch/`", block, "names the folder CONTRIBUTING.md's rule would use")
        reason = paragraph_with(text, "Biome checks")
        for setting in ("vcs.enabled", "vcs.clientKind", "vcs.useIgnoreFile"):
            self.assertIn(setting, reason, f"names {setting} in the condition under which Biome skips .scratch/")

    def test_writes_nothing_under_scratch(self):
        for path in (SKILLS / "typescript-review").rglob("*.md"):
            if "tests" in path.relative_to(SKILLS / "typescript-review").parts:
                continue
            self.assertNotIn(".scratch/typescript-review", path.read_text(encoding="utf-8"), str(path))


class GolangReviewOutputTest(unittest.TestCase):
    RUN = "`.scratch/golang-review/<short head SHA>/`"

    def test_checks_put_tool_output_in_the_run_folder_and_say_why_it_is_safe(self):
        text = read("golang-review", "references/checks.md")
        block = paragraph_with(text, "Write every file")
        self.assertIn(self.RUN, block)
        self.assertIn("`*` to `.scratch/golang-review/.gitignore`", block)
        self.assertNotIn("outside the repository and outside the worktree", block)
        reason = paragraph_with(text, "read a git-ignored `.scratch/` folder")
        self.assertIn("only `.go` files", reason, "says why gosec and gofmt do not read the review's files")
        for tool in ("gosec", "gofmt"):
            self.assertIn(tool, reason)

    def test_target_removes_the_run_folder_with_the_worktree(self):
        block = paragraph_with(read("golang-review", "references/target.md"), "Remove it on every exit")
        self.assertIn(self.RUN, block)
        self.assertIn("`.scratch/golang-review/.gitignore`", block, "says the .gitignore stays")

    def test_read_only_section_names_the_run_folder(self):
        text = read("golang-review", "SKILL.md")
        self.assertIn(".scratch/golang-review/", paragraph_with(text, "does not edit, stage, stash"))
        self.assertIn(".scratch/golang-review/", paragraph_with(text, "**Report.**"))


class WorktreeLocationTest(unittest.TestCase):
    def test_target_says_the_worktree_stays_outside_scratch_and_why(self):
        for skill, inherits in INHERITS.items():
            with self.subTest(skill=skill):
                block = paragraph_with(read(skill, "references/target.md"), "Choose a directory outside the repository")
                self.assertIn("`.scratch/`", block)
                self.assertIn(inherits, block, "says what a worktree nested in the user's tree inherits")

    def test_target_says_what_to_do_when_a_write_outside_is_refused(self):
        for skill in INHERITS:
            with self.subTest(skill=skill):
                block = paragraph_with(read(skill, "references/target.md"), "Choose a directory outside the repository")
                self.assertIn("refuses", block)
                self.assertIn("reading alone", block)


if __name__ == "__main__":
    unittest.main()
