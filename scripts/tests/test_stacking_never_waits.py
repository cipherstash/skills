"""Tests that stacking-pull-requests' text keeps the stops an unattended run needs (ticket #190).

stacking-pull-requests never waits for a person, so where going on would lose work or sign someone else's commits,
its text must stop and say what would let the run go on, and every retry must have a bound.
"""

from pathlib import Path
import re
import subprocess
import sys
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
        self.assertIn("git log --format='%h %an <%ae> %s' <recorded commit>..<fetched commit>", text)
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

    def test_detaches_its_own_worktree_and_stops_on_anyone_elses_before_any_reset(self):
        self.assertIn("If a worktree other than the current one has a stack branch checked out, clean or not, detach it "
                      "when it is yours, or stop before any reset when it is someone else's", self.text)
        self.assertIn("(#worktrees-that-are-yours)", self.text)

    def test_a_failed_switch_stops_before_the_reset(self):
        self.assertIn("git switch <branch> && git reset --keep <fetched tip>", self.text)
        self.assertIn("If either command fails, stop before the next branch", self.text)

    def test_the_new_session_record_accepts_the_commit_before_the_last_fetch(self):
        self.assertIn("origin/<branch>@{1}", self.text)

    def test_only_verified_resets_advance_post_merge_leases(self):
        reset = self.text.index("git reset --keep <fetched tip>")
        verify = self.text.index("verify that `git rev-parse HEAD` equals the fetched tip", reset)
        self.assertIn("update only that branch's lease to that exact OID", self.text[verify:])

    def test_rewritten_branches_use_the_repeatable_checks(self):
        checks = "#checks-before-each-rebase-or-push"
        procedure = skill_section("2. Check before every rebase or push")
        record, repeated = procedure.split("### Checks before each rebase or push")
        self.assertIn("### Record the starting tips once", record)
        self.assertIn("git ls-remote --refs origin", repeated)
        for heading in ("5. Push and open the pull requests", "6. Update the stack after a change lower down",
                        "7. Sync when the trunk moves", "8. After the bottom pull request merges"):
            with self.subTest(heading=heading):
                self.assertIn(checks, skill_section(heading))
        restructure = read(SKILL_DIR / "references/restructuring.md")
        for heading in ("Re-sign a branch in a stack", "Reorder, rename, or remove a branch"):
            with self.subTest(heading=heading):
                self.assertIn(checks, section(restructure, heading))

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
        self.assertIn("detach it when it is yours, and stop when it is someone else's", step2)
        step3 = skill_section("3. Create the stack")
        self.assertIn("neither the current one nor [yours](#worktrees-that-are-yours)", step3)
        self.assertNotIn("one you created in this run", step3)
        rest = flat(section(read(SKILL_DIR / "references/rest.md"), "What changes without `gh stack`"))
        self.assertIn("detach it when it is yours, and stop when it is someone else's", rest)
        self.assertIn("../SKILL.md#worktrees-that-are-yours", rest)

    def test_the_report_names_each_worktree_it_detached(self):
        self.assertIn("each worktree of yours that you detached", skill_section("Report"))


if __name__ == "__main__":
    unittest.main()
