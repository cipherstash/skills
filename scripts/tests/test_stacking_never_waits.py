"""Tests that stacking-pull-requests' text keeps the stops an unattended run needs (ticket #190).

stacking-pull-requests never waits for a person, so where going on would lose work or sign someone else's commits,
its text must stop and say what would let the run go on, and every retry must have a bound.
"""

from pathlib import Path
import re
import unittest

from test_contributing_links import section


REPO = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO / "plugins/company-skills/skills/stacking-pull-requests"


def flat(text):
    """Join a Markdown text's lines, so a phrase that wraps still matches."""
    return re.sub(r"\s+", " ", text)


def read(path):
    return path.read_text(encoding="utf-8")


def skill_section(heading):
    return flat(section(read(SKILL_DIR / "SKILL.md"), heading))


class OtherAuthorsCommitsTest(unittest.TestCase):
    def test_the_cherry_pick_path_stops_on_someone_elses_commits(self):
        text = skill_section("2. Check before every rebase or push")
        self.assertIn("git log --format='%h %an <%ae> %s' <recorded commit>..origin/<branch>", text)
        self.assertIn("If any of them is not the user's or yours, stop before the cherry-pick", text)

    def test_the_rebase_path_says_an_unsigned_commit_of_theirs_stops_at_the_signature_check(self):
        text = skill_section("2. Check before every rebase or push")
        self.assertIn("their commits keep their author and signature. If one is unsigned, the signature check", text)
        self.assertNotIn("git merge --no-edit", text)

    def test_the_signature_check_shows_authors(self):
        text = skill_section("2. Check before every rebase or push")
        self.assertIn("git log --format='%h %G? %an %s' origin/<base>..<top branch>", text)

    def test_reorder_checks_authors_before_it_rewrites(self):
        text = flat(section(read(SKILL_DIR / "references/restructuring.md"), "Reorder, rename, or remove a branch"))
        self.assertIn("every commit that the rewrite will copy is the user's or yours", text)


class ReorderConflictTest(unittest.TestCase):
    def setUp(self):
        self.text = flat(section(read(SKILL_DIR / "references/restructuring.md"), "Reorder, rename, or remove a branch"))

    def test_rewrites_the_branches_before_it_unstacks(self):
        self.assertLess(self.text.index("Change the branches with git"), self.text.index("Run `gh stack unstack`"))

    def test_a_conflict_restores_the_branches_and_stops_before_unstack(self):
        self.assertIn("If the rewrite conflicts", self.text)
        self.assertIn("stop before `gh stack unstack`", self.text)


class KeepGitHubsCommitsTest(unittest.TestCase):
    def setUp(self):
        self.text = skill_section("8. After the bottom pull request merges")

    def test_stops_on_any_other_worktree_holding_a_stack_branch(self):
        self.assertIn("If a worktree other than the current one has a stack branch checked out, stop before any reset",
                      self.text)

    def test_a_failed_switch_stops_before_the_reset(self):
        self.assertIn("git switch <branch> && git reset --keep origin/<branch>", self.text)
        self.assertIn("If either command fails, stop before the next branch", self.text)

    def test_the_new_session_record_accepts_the_commit_before_the_last_fetch(self):
        self.assertIn("origin/<branch>@{1}", self.text)

    def test_the_new_session_stop_says_what_would_let_the_run_go_on(self):
        self.assertIn("git log --oneline origin/<base>..<branch>", self.text)


class BoundedRetryTest(unittest.TestCase):
    def test_the_lock_retry_has_a_bound(self):
        self.assertNotIn("Wait, then try again.", skill_section("Boundaries"))
        self.assertIn("up to three times", skill_section("Boundaries"))

    def test_the_exit_code_table_bounds_every_retry(self):
        table = read(SKILL_DIR / "references/commands.md")
        row4 = next(line for line in table.splitlines() if line.startswith("| 4 |"))
        row8 = next(line for line in table.splitlines() if line.startswith("| 8 |"))
        self.assertIn("stop and report", row4)
        self.assertIn("stop and report", row8)


class StopWordingTest(unittest.TestCase):
    def test_behavior_cases_say_stop_and_report_not_tell_the_user(self):
        self.assertNotIn("tells the user", read(SKILL_DIR / "tests/prompts.md"))
        self.assertNotIn("without asking again", read(SKILL_DIR / "tests/prompts.md"))

    def test_github_behavior_does_not_address_the_user(self):
        self.assertNotIn("to the user", read(SKILL_DIR / "references/github-behavior.md"))
        self.assertNotIn("tell the user", read(SKILL_DIR / "references/github-behavior.md"))


class InputsTest(unittest.TestCase):
    def test_merge_method_input_states_the_default_and_the_stop(self):
        inputs = skill_section("Inputs")
        self.assertIn("With neither, the only method the repository allows", inputs)


class ReadmeTest(unittest.TestCase):
    def test_names_no_version_for_the_never_wait_rule(self):
        self.assertNotIn("From 0.22.0 it never waits", read(REPO / "README.md"))


if __name__ == "__main__":
    unittest.main()
