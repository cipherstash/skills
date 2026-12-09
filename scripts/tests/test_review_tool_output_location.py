"""Tests where typescript-review and golang-review keep their tool output (ticket #353, spec #334).

CONTRIBUTING.md's "Where a skill writes its files" rule puts a skill's temporary files under `.scratch/<skill>/`,
and lets a skill that must keep a file elsewhere say where and why. Ticket #353 checked each review tool against a
git-ignored `.scratch/` folder.

- Biome reads a git-ignored `.scratch/` unless the configuration turns on VCS integration (`vcs.enabled` with
  `vcs.clientKind` git) and `vcs.useIgnoreFile`, and it checks JSON as well as TypeScript. So typescript-review keeps
  its tool output outside the repository and says why.
- A person's own `gofmt -l .` reads `.scratch/`, but only its `.go` files, and the review's tool output holds none.
  `./...` skips a directory whose name starts with `.`, so every other Go tool skips the folder. So golang-review
  writes its tool output under `.scratch/golang-review/`, after the command CONTRIBUTING.md gives.

Both skills keep the temporary worktree outside the repository: a worktree nested under `.scratch/` takes the user's
`node_modules` or `go.work` from the directories above. These tests check that each skill says so, with the reason,
and says what to do when the host refuses a write there.
"""

from pathlib import Path
import re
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


def flat(text):
    """Join a Markdown text's lines, so a phrase that wraps still matches."""
    return re.sub(r"\s+", " ", text)


# The command CONTRIBUTING.md's "Where a skill writes its files" has every skill run before it writes in its folder.
GOLANG_SCRATCH_COMMAND = (
    "test ! -L .scratch && test ! -L .scratch/golang-review && test ! -L .scratch/golang-review/.gitignore"
    " && test -z \"$(git ls-files -- .scratch/golang-review)\""
    " && mkdir -p .scratch/golang-review/<short head SHA> && printf '*\\n' > .scratch/golang-review/.gitignore"
)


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
        # Any path below .scratch/, not only .scratch/typescript-review, would be tool output in the user's tree.
        for path in (SKILLS / "typescript-review").rglob("*.md"):
            if "tests" in path.relative_to(SKILLS / "typescript-review").parts:
                continue
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"\.scratch/[^\s`]", str(path))

    def test_status_check_sees_ignored_and_untracked_files(self):
        # Plain --porcelain hides ignored files, and --ignored alone shows a new file in .scratch/ only as .scratch/.
        full = "git status --porcelain --ignored --untracked-files=all"
        texts = {name: read("typescript-review", name) for name in ("SKILL.md", "references/target.md", "tests/prompts.md")}
        for name, text in texts.items():
            for match in re.finditer(r"git status --porcelain[^`]*", text):
                self.assertEqual(full, match.group(0), name)
        self.assertIn(full, texts["tests/prompts.md"])


class GolangReviewOutputTest(unittest.TestCase):
    RUN = "`.scratch/golang-review/<short head SHA>/`"

    def test_checks_put_tool_output_in_the_run_folder_and_say_why_it_is_safe(self):
        text = read("golang-review", "references/checks.md")
        block = paragraph_with(text, "Write every file")
        self.assertIn(self.RUN, block)
        self.assertIn("`*` to `.scratch/golang-review/.gitignore`", paragraph_with(text, "It writes `*`"))
        self.assertNotIn("outside the repository and outside the worktree", block)
        reason = paragraph_with(text, "Give no output file a `.go` name.")
        self.assertIn("`.go` files", reason, "says why gofmt does not read the review's files")

    def test_target_removes_the_run_folder_with_the_worktree(self):
        block = paragraph_with(read("golang-review", "references/target.md"), "Remove it on every exit")
        self.assertIn(self.RUN, block)
        self.assertIn("`.scratch/golang-review/.gitignore`", block, "says the .gitignore stays")

    def test_read_only_section_names_the_run_folder(self):
        text = read("golang-review", "SKILL.md")
        self.assertIn(".scratch/golang-review/", paragraph_with(text, "does not edit, stage, stash"))
        self.assertIn(".scratch/golang-review/", paragraph_with(text, "**Report.**"))

    def test_read_only_section_names_every_write_and_every_removal(self):
        block = paragraph_with(read("golang-review", "SKILL.md"), "does not edit, stage, stash")
        self.assertNotIn("The one thing it writes there", block)
        self.assertIn("`.scratch/golang-review/.gitignore`", block)
        self.assertIn("including a stop", block)

    def test_checks_run_the_contributing_command_and_stop_when_it_fails(self):
        text = read("golang-review", "references/checks.md")
        self.assertIn(GOLANG_SCRATCH_COMMAND, text)
        self.assertIn(GOLANG_SCRATCH_COMMAND, (REPO / "CONTRIBUTING.md").read_text(encoding="utf-8").replace(
            "<skill>", "golang-review").replace("<run>", "<short head SHA>"), "matches CONTRIBUTING.md's command")
        block = flat(paragraph_with(text, "When the command fails"))
        self.assertIn("stop", block)
        self.assertIn("symbolic link", block)

    def test_checks_say_what_a_later_run_does_with_an_earlier_runs_files(self):
        block = paragraph_with(read("golang-review", "references/checks.md"), "A later review of the same head")
        self.assertIn("removes", block)
        self.assertIn("earlier run", block)
        prompts = read("golang-review", "tests/prompts.md")
        self.assertIn("an earlier run's", prompts)
        self.assertIn("`.scratch/golang-review/<short head SHA>/`", paragraph_with(prompts, "an earlier run's"))

    def test_checks_allow_only_the_tool_folder_in_the_temporary_worktree(self):
        block = paragraph_with(read("golang-review", "references/checks.md"), "Write every file")
        self.assertNotIn("Change no file in the temporary worktree.", block)
        self.assertIn("`.golang-review-tools/`", block)

    def test_checks_keep_go_names_out_of_the_run_folder(self):
        # gofmt -l . reads .go files in a git-ignored .scratch/, so a .go output file would show in a person's run.
        text = read("golang-review", "references/checks.md")
        self.assertIn("Give no output file a `.go` name.", text)
        reason = paragraph_with(text, "Give no output file a `.go` name.")
        self.assertIn("`gofmt -l .`", reason)
        self.assertIn("skips", reason, "says ./... skips dot-directories, so gosec ./... does not read .scratch/")
        self.assertNotIn("Of the tools the review runs", reason)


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
