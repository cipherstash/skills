"""Tests that review-post, review-cross-check and stacking-pull-requests keep their files under `.scratch/` (#351).

CONTRIBUTING.md's "Where a skill writes its files" rule: a skill writes its temporary and handoff files under
`.scratch/<skill>/` in the working tree it runs in, runs the section's command before it writes there and stops when the
command fails, says what a later run does with the files an earlier run left, and says which files it removes at the end
of a run and which it keeps.
"""

from pathlib import Path
import re
import unittest

from test_contributing_links import section


REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "plugins/company-skills/skills"
SCRATCH_SKILLS = ("review-post", "review-cross-check", "stacking-pull-requests")


def flat(text):
    """Join a Markdown text's lines, so a phrase that wraps still matches."""
    return re.sub(r"\s+", " ", text)


def read(path):
    return flat(path.read_text(encoding="utf-8"))


def scratch_command(skill, run):
    """CONTRIBUTING.md's command for a skill's run folder, with `<skill>` and `<run>` filled in."""
    rule = section((REPO / "CONTRIBUTING.md").read_text(encoding="utf-8"), "Where a skill writes its files")
    command = re.search(r"```sh\n(.*?)\n```", rule, re.S).group(1)
    return command.replace("<skill>", skill).replace("<run>", run)


def skill_texts(skill):
    """Every Markdown file the skill ships, keyed by its path relative to the skill directory."""
    root = SKILLS / skill
    return {str(path.relative_to(root)): read(path) for path in sorted(root.rglob("*.md"))}


class NoWriteOutsideTheWorkingTreeTest(unittest.TestCase):
    def test_no_scratch_skill_names_a_place_outside_the_working_tree(self):
        outside = ("/tmp", "outside the user's repository", "<scratch>", "temporary directory outside",
                   "scratch directory outside", "Create a private scratch directory for this run with `mktemp -d`",
                   "in a scratch directory,")
        for skill in SCRATCH_SKILLS:
            for name, text in skill_texts(skill).items():
                for phrase in outside:
                    with self.subTest(skill=skill, file=name, phrase=phrase):
                        self.assertNotIn(phrase, text)

    def test_handoff_examples_use_scratch_paths(self):
        for skill in ("review-post", "review-cross-check", "review-fix", "review-resolve"):
            with self.subTest(skill=skill):
                cases = read(SKILLS / skill / "tests/prompts.md")
                self.assertNotIn("/tmp/", cases)
                self.assertIn(".scratch/", cases)


class ScratchCommandTest(unittest.TestCase):
    RUNS = {"review-post": ("references/posting.md", "pr-<number>"),
            "review-cross-check": ("SKILL.md", "pr-<number>"),
            "stacking-pull-requests": ("SKILL.md", "<stack name>")}

    def test_each_skill_runs_the_contributing_command_and_stops_when_it_fails(self):
        for skill, (name, run) in self.RUNS.items():
            with self.subTest(skill=skill):
                text = skill_texts(skill)[name]
                self.assertIn(scratch_command(skill, run), text)
                self.assertIn("not safe to write in", text)
                self.assertIn("git rev-parse --show-toplevel", text)


class ReviewPostTest(unittest.TestCase):
    def setUp(self):
        self.posting = read(SKILLS / "review-post/references/posting.md")

    def test_builds_the_payload_under_its_own_scratch_folder(self):
        build = flat(section((SKILLS / "review-post/references/posting.md").read_text(encoding="utf-8"),
                             "2. Build the payload"))
        self.assertIn("`.scratch/review-post/pr-<number>/`", build)
        self.assertIn("nothing else in `.scratch/`", build)

    def test_a_later_run_clears_what_an_earlier_run_left(self):
        build = flat(section((SKILLS / "review-post/references/posting.md").read_text(encoding="utf-8"),
                             "2. Build the payload"))
        self.assertIn("removes every file an earlier run left in the run folder", build)
        self.assertNotIn("is written over", self.posting)
        self.assertNotIn("writes over it", self.posting)

    def test_commands_use_the_run_folder(self):
        self.assertIn("> .scratch/review-post/pr-<number>/reviews-before.txt", self.posting)
        self.assertIn("--input .scratch/review-post/pr-<number>/review.json", self.posting)
        self.assertIn("body=@.scratch/review-post/pr-<number>/reply-<n>.md", self.posting)

    def test_says_what_it_removes_and_keeps(self):
        files = flat(section((SKILLS / "review-post/references/posting.md").read_text(encoding="utf-8"),
                             "6. Remove the run's files"))
        self.assertIn("removes `.scratch/review-post/pr-<number>/`", files)
        self.assertIn("keeps the folder", files)
        self.assertIn("never removes a handoff file the request named", files)

    def test_run_folder_is_defined_outside_a_git_repository(self):
        build = flat(section((SKILLS / "review-post/references/posting.md").read_text(encoding="utf-8"),
                             "2. Build the payload"))
        self.assertIn("Outside a git repository, the run folder is under the current directory", build)

    def test_post_step_names_the_folder(self):
        self.assertIn("in `.scratch/review-post/pr-<number>/`", read(SKILLS / "review-post/SKILL.md"))

    def test_behavior_cases_cover_the_folder_and_its_gitignore(self):
        cases = read(SKILLS / "review-post/tests/prompts.md")
        self.assertIn("`.scratch/review-post/pr-<number>/`", cases)
        self.assertIn("`.scratch/review-post/.gitignore`", cases)
        self.assertIn("the folder stays", cases)


class ReviewCrossCheckTest(unittest.TestCase):
    def setUp(self):
        self.skill = read(SKILLS / "review-cross-check/SKILL.md")

    def test_fetch_saves_its_json_in_the_run_folder(self):
        self.assertIn("`.scratch/review-cross-check/pr-<number>/feedback.json`", self.skill)

    def test_removes_an_earlier_run_folder_before_saving_the_json(self):
        fetch = self.skill[self.skill.index("2. **Fetch.**"):self.skill.index("3. **Tree at head.**")]
        remove = fetch.index("remove what an earlier run left")
        save = fetch.index("save its JSON to `.scratch/review-cross-check/pr-<number>/feedback.json`")
        self.assertLess(remove, save)

    def test_delegates_do_not_read_the_scratch_folder_as_head_code(self):
        brief = read(SKILLS / "review-cross-check/references/verify-brief.md")
        self.assertNotIn("outside the tree", brief)
        self.assertNotIn("Nothing under `.scratch/` is head code", brief)
        self.assertNotIn("because it skips `.scratch/`", brief)
        self.assertIn("`git -C <tree> grep`", brief)
        self.assertIn("only tracked files", brief)
        self.assertIn("`.scratch/review-cross-check/` at the tree's root", brief)

    def test_an_earlier_run_folder_never_blocks_the_worktree(self):
        fetch = self.skill[self.skill.index("2. **Fetch.**"):self.skill.index("3. **Tree at head.**")]
        self.assertIn("git worktree prune", fetch)
        self.assertIn("git worktree remove --force .scratch/review-cross-check/pr-<number>/tree", fetch)

    def test_never_removes_a_handoff_file_the_request_named_in_the_run_folder(self):
        fetch = self.skill[self.skill.index("2. **Fetch.**"):self.skill.index("3. **Tree at head.**")]
        self.assertIn("except a handoff file the request named", fetch)

    def test_worktree_goes_under_its_scratch_folder(self):
        self.assertIn("git worktree add --detach .scratch/review-cross-check/pr-<number>/tree <head commit>",
                      self.skill)
        self.assertIn("nothing else in `.scratch/`", self.skill)

    def test_outside_a_repository_the_scratch_repository_is_in_the_run_folder(self):
        self.assertIn("`git init .scratch/review-cross-check/pr-<number>/repo`", self.skill)

    def test_removes_the_run_folder_on_every_exit_and_keeps_nothing(self):
        self.assertIn("Remove the worktree and then `.scratch/review-cross-check/pr-<number>/` on every exit",
                      self.skill)
        self.assertIn("keeps none of its own files", self.skill)
        self.assertIn("never removes a handoff file the request named", self.skill)

    def test_delegates_write_reproductions_in_the_run_folder(self):
        brief = read(SKILLS / "review-cross-check/references/verify-brief.md")
        self.assertIn("**Scratch folder:**", brief)
        self.assertIn("Reproductions and scratch tests go in the scratch folder", brief)

    def test_behavior_cases_cover_the_folder_and_its_gitignore(self):
        cases = read(SKILLS / "review-cross-check/tests/prompts.md")
        self.assertIn("`.scratch/review-cross-check/pr-<number>/tree`", cases)
        self.assertIn("`.scratch/review-cross-check/.gitignore`", cases)
        self.assertIn("no `.scratch/review-cross-check/pr-<number>/` is left", cases)


class StackingTest(unittest.TestCase):
    def setUp(self):
        self.skill = read(SKILLS / "stacking-pull-requests/SKILL.md")

    def test_lease_file_goes_under_its_scratch_folder(self):
        record = flat(section((SKILLS / "stacking-pull-requests/SKILL.md").read_text(encoding="utf-8"),
                              "2. Check before every rebase or push"))
        self.assertNotIn("mktemp", record)
        self.assertIn("`.scratch/stacking-pull-requests/<stack name>/lease`", record)
        self.assertIn("nothing else in `.scratch/`", record)

    def test_says_what_a_later_run_does_with_a_kept_lease_file(self):
        record = flat(section((SKILLS / "stacking-pull-requests/SKILL.md").read_text(encoding="utf-8"),
                              "2. Check before every rebase or push"))
        self.assertIn("A later run on the same stack", record)

    def test_says_what_it_removes_and_keeps(self):
        report = flat(section((SKILLS / "stacking-pull-requests/SKILL.md").read_text(encoding="utf-8"), "Report"))
        self.assertIn("removes its run folder", report)
        self.assertIn("keeps the run folder", report)

    def test_says_where_the_guard_keeps_its_hook_folder_and_why(self):
        self.assertIn("The guard keeps its own hook folder in the system temp directory", self.skill)
        self.assertIn("outside every checkout", self.skill)

    def test_behavior_cases_cover_the_folder_and_its_gitignore(self):
        cases = read(SKILLS / "stacking-pull-requests/tests/prompts.md")
        self.assertIn("`.scratch/stacking-pull-requests/<stack name>/`", cases)
        self.assertNotIn("mktemp", cases)
        self.assertIn("`.scratch/stacking-pull-requests/.gitignore`", cases)
        self.assertIn("the lease file stays", cases)


if __name__ == "__main__":
    unittest.main()
