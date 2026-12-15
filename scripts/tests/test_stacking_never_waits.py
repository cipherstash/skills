"""Tests that authoring-pull-requests' text keeps the stops an unattended run needs (ticket #190).

authoring-pull-requests never waits for a person, so where going on would lose work or sign someone else's commits,
its text must stop and say what would let the run go on, and every retry must have a bound.
"""

from pathlib import Path
import re
import subprocess
import sys
import unittest

from test_contributing_links import section


REPO = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO / "plugins/company-skills/skills/authoring-pull-requests"


def flat(text):
    """Join a Markdown text's lines, so a phrase that wraps still matches."""
    return re.sub(r"\s+", " ", text)


def read(path):
    return path.read_text(encoding="utf-8")


def skill_section(heading):
    return flat(section(read(SKILL_DIR / "references/stack.md"), heading))


class RewriteSafetyTest(unittest.TestCase):
    def test_rebase_checks_original_tips_and_author(self):
        text = skill_section("2. Check before every rebase or push")
        self.assertRegex(text, r"(?i)before the first edit or rewrite, record the remote tips")
        self.assertIn("Stop on another author's unsigned commit", text)

    def test_reorder_prepares_the_replacement_before_unstacking(self):
        text = flat(section(read(SKILL_DIR / "references/restructuring.md"), "Reorder, rename, or remove a branch"))
        self.assertLess(text.index("Prepare the new line"), text.index("After the new line is prepared"))
        self.assertIn("stop before modifying GitHub", text)

    def test_github_commits_are_preserved_after_merge(self):
        text = skill_section("8. After the bottom pull request merges")
        self.assertIn("If a local branch has unpublished work, keep it", text)
        self.assertIn("Preserve the old tip", text)
        self.assertIn("until the new branch and diff have been verified", text)

    def test_a_concurrent_stack_change_stops(self):
        text = read(SKILL_DIR / "references/rest.md")
        for heading in ("Add pull requests to the top", "Unstack"):
            with self.subTest(heading=heading):
                self.assertIn("On HTTP 409, stop", section(text, heading))


class StopWordingTest(unittest.TestCase):
    def test_behavior_cases_say_stop_and_report_not_tell_the_user(self):
        self.assertNotIn("tells the user", read(SKILL_DIR / "tests/prompts.md"))
        self.assertNotIn("without asking again", read(SKILL_DIR / "tests/prompts.md"))

    def test_github_behavior_does_not_address_the_user(self):
        self.assertNotIn("to the user", read(SKILL_DIR / "references/github-behavior.md"))
        self.assertNotIn("tell the user", read(SKILL_DIR / "references/github-behavior.md"))


class ReadmeTest(unittest.TestCase):
    def test_names_no_version_for_the_never_wait_rule(self):
        self.assertNotIn("From 0.22.0 it never waits", read(REPO / "README.md"))


class WorktreesThatAreYoursTest(unittest.TestCase):
    """An agent that made worktrees for its own subagents stopped on them, then re-cloned to get past the stop.

    Its own worktrees are detached, which loses nothing. Anyone else's is still a stop, and a fresh clone is no way
    round it.
    """

    def setUp(self):
        self.text = skill_section("Worktrees that are yours")

    def test_direct_invocation_runs_the_worktree_cases(self):
        result = subprocess.run(
            [sys.executable, __file__, "WorktreesThatAreYoursTest.test_the_report_names_each_worktree_it_detached"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_yours_includes_a_record_from_an_earlier_run_in_this_session(self):
        self.assertIn("an earlier run in this session", self.text)
        self.assertIn("worktreesLeft", self.text)
        self.assertIn("Every other worktree is someone else's", self.text)
        self.assertIn("one an earlier session created, even under `.claude/worktrees/`", self.text)
        self.assertIn("A worktree's path or branch name never makes it yours", self.text)

    def test_a_worktree_an_agent_still_works_in_is_not_yours_to_change(self):
        self.assertIn("While an agent still works in a worktree, treat the worktree as someone else's", self.text)

    def test_your_own_worktree_is_detached_and_never_removed(self):
        self.assertIn("git -C <path> status --porcelain", self.text)
        self.assertIn("git -C <path> switch --detach", self.text)
        self.assertLess(self.text.index("status --porcelain"), self.text.index("switch --detach"))
        self.assertIn("Never remove, reset, clean, or stash it", self.text)
        self.assertNotIn("git worktree remove --force", self.text)

    def test_a_failed_detach_is_a_stop(self):
        self.assertIn("If it fails, such as during a cherry-pick or a rebase in that worktree, stop", self.text)
        self.assertIn("Never abort that cherry-pick or rebase", self.text)

    def test_a_branch_held_by_a_rebase_or_bisect_counts_as_checked_out(self):
        self.assertIn("run `git -C <path> status` in each other worktree that shows `(detached HEAD)`", self.text)
        self.assertIn("A stack branch that it names as rebasing or bisecting counts as checked out there", self.text)

    def test_someone_elses_worktree_is_a_stop_that_says_what_lets_the_run_go_on(self):
        self.assertIn("When someone else's worktree has a stack branch checked out, stop before you rebase, sync, push, "
                      "or reset any branch", self.text)
        self.assertIn("Report the worktree's path, its branch, and `git -C <path> status --porcelain`", self.text)
        self.assertIn("The run can go on once whoever works there detaches or removes it, or the request says the "
                      "worktree is yours to detach", self.text)

    def test_a_fresh_clone_is_no_way_round_the_stop(self):
        self.assertIn("Do not get past this stop by working from a fresh clone or another directory", self.text)

    def test_every_worktree_check_uses_the_one_rule(self):
        step2 = skill_section("2. Check before every rebase or push")
        self.assertIn("[Worktrees that are yours](#worktrees-that-are-yours)", step2)
        rest = flat(section(read(SKILL_DIR / "references/rest.md"), "Before changing branches"))
        self.assertIn("detach it when it is yours, and stop when it is someone else's", rest)
        self.assertIn("stack.md#worktrees-that-are-yours", rest)

    def test_the_report_names_each_worktree_it_detached(self):
        self.assertIn("retained worktree", skill_section("Report"))


if __name__ == "__main__":
    unittest.main()
