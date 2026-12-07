"""Tests that stacking-pull-requests can build a stack over GitHub's REST API (ticket #250).

Where `gh stack` cannot run, such as a cloud session that refuses GraphQL, the skill must still build a real
GitHub stack, not only set each pull request's base. These tests read the skill's text, as
test_stacking_never_waits.py does.
"""

import re
import unittest

from test_contributing_links import section
from test_skills_never_wait import REPO, flat, read


SKILL_DIR = "plugins/company-skills/skills/stacking-pull-requests"


def rest():
    return flat(read(f"{SKILL_DIR}/references/rest.md"))


def skill():
    return flat(read(f"{SKILL_DIR}/SKILL.md"))


def description():
    return re.search(r"^description: (.*)$", read(f"{SKILL_DIR}/SKILL.md"), re.M).group(1)


class RestCallsTest(unittest.TestCase):
    def test_skill_links_the_rest_reference(self):
        self.assertIn("](references/rest.md", skill())

    def test_creates_a_stack_bottom_first(self):
        text = rest()
        self.assertIn("gh api --method POST repos/{owner}/{repo}/stacks", text)
        self.assertIn("from the bottom of the stack to the top", text)

    def test_adds_to_the_top_of_a_stack(self):
        self.assertIn("gh api --method POST repos/{owner}/{repo}/stacks/<stack number>/add", rest())

    def test_unstacks(self):
        self.assertIn("gh api --method POST repos/{owner}/{repo}/stacks/<stack number>/unstack", rest())

    def test_reads_a_stack_back(self):
        text = rest()
        self.assertIn("gh api repos/{owner}/{repo}/stacks/<stack number>", text)
        self.assertIn("gh api repos/{owner}/{repo}/pulls/<number> --hostname \"$origin_host\" --jq .stack", text)


class BasesTest(unittest.TestCase):
    def test_each_base_must_match_the_head_below_before_stacking(self):
        self.assertIn("Each pull request's base must be the head branch of the pull request below it", rest())

    def test_github_refuses_a_base_change_in_a_stack(self):
        text = rest()
        self.assertIn("GitHub refuses to change the base of a pull request that is in a stack", text)
        self.assertIn("set every base before you create the stack", text)

    def test_bases_are_set_before_the_create_call(self):
        text = rest()
        self.assertLess(text.index("gh api --method PATCH repos/{owner}/{repo}/pulls/<number> --hostname \"$origin_host\" -f base="),
                        text.index("gh api --method POST repos/{owner}/{repo}/stacks "))


class ChoosingTest(unittest.TestCase):
    def test_submit_and_merge_need_graphql(self):
        self.assertIn("`gh stack submit` and `gh stack merge` need GitHub's GraphQL API", skill())

    def test_chooses_gh_stack_only_where_it_runs(self):
        text = skill()
        self.assertIn("Use `gh stack` where it is installed, or installs, and GraphQL works", text)
        self.assertIn("Otherwise use GitHub's REST API", text)

    def test_checks_graphql_before_installing(self):
        text = flat(section(read(f"{SKILL_DIR}/SKILL.md"), "1. Check the tools"))
        self.assertLess(text.index("gh api graphql"), text.index("gh extension install github/gh-stack"))


class NoChainTest(unittest.TestCase):
    def test_no_boundary_excludes_implement_tickets(self):
        self.assertNotIn("implement-tickets", description())
        self.assertNotIn("implement-tickets", flat(section(read(f"{SKILL_DIR}/SKILL.md"), "Boundaries")))

    def test_the_skill_never_says_chain(self):
        root = REPO
        for path in (root / SKILL_DIR).rglob("*.md"):
            with self.subTest(path=path.name):
                self.assertNotRegex(read(path.relative_to(root)), r"(?i)\bchains?\b")

    def test_uses_the_glossary_terms(self):
        text = skill()
        for term in ("feature branch", "feature PR", "trunk"):
            with self.subTest(term=term):
                self.assertIn(term, text)


def rest_section(heading):
    return flat(section(read(f"{SKILL_DIR}/references/rest.md"), heading))


def skill_section(heading):
    return flat(section(read(f"{SKILL_DIR}/SKILL.md"), heading))


class RestPathSafetyTest(unittest.TestCase):
    """The REST path stops before it changes anything it cannot put back, and reports what it changed."""

    def test_every_stack_is_read_before_any_base_changes(self):
        # A pull request already in a stack stops the run before any change, so every pull request's stack is read
        # in an item of its own, before the item that changes bases and rebases branches.
        text = rest_section("Create a stack")
        read_all = text.index("before you change anything, read every pull request's base, head, and stack")
        self.assertLess(read_all, text.index("If `stack` is not `null`"))
        self.assertLess(text.index("If `stack` is not `null`"),
                        text.index("gh api --method PATCH repos/{owner}/{repo}/pulls/<number> --hostname \"$origin_host\" -f base="))
        self.assertLess(text.index("Stop before any change"), text.index("Line up the bases"))

    def test_existing_pull_requests_skip_branch_and_pull_request_creation(self):
        self.assertIn("When the pull requests already exist, skip items 1 and 2", rest_section("Create a stack"))

    def test_the_signing_check_runs_on_the_rest_path(self):
        text = skill_section("1. Check the tools")
        self.assertNotIn("Skip items 2 and 3", text)
        self.assertIn("Skip item 2", text)
        self.assertIn("stop before any rebase and report it", text)
        self.assertNotIn("git merge", text)

    def test_unstack_handles_409_and_422(self):
        text = rest_section("Unstack")
        self.assertIn("GitHub answers 409", text)
        self.assertIn("On 422 or any other refusal, stop and report GitHub's message", text)

    def test_the_spec_stack_is_not_tied_to_this_repository(self):
        text = skill_section("What a stack is")
        self.assertNotIn("into `main`", text)
        self.assertNotIn("repository's glossary", text)
        self.assertIn("into the default branch", text)


    def test_a_refused_push_stops(self):
        text = rest_section("Push rebased branches")
        self.assertIn("someone else pushed to a branch, and nothing was pushed", text)
        self.assertIn("Never push again over their commits", text)

    def test_existing_pull_requests_keep_their_trunk(self):
        self.assertIn("the trunk is the bottom one's current base, not the default branch", rest_section("Create a stack"))
        self.assertIn("For pull requests that exist but are not in a stack, it is the bottom one's current base",
                      skill_section("Inputs"))

    def test_every_pair_is_checked_before_the_first_base_change(self):
        text = rest_section("Create a stack")
        self.assertLess(text.index("First check every pair"),
                        text.index("gh api --method PATCH repos/{owner}/{repo}/pulls/<number> --hostname \"$origin_host\" -f base="))
        self.assertNotIn("Nothing has changed on GitHub", text)
        self.assertIn("report every base you changed and branch you pushed in item 4", text)

    def test_remote_branches_are_fetched_before_they_are_read(self):
        self.assertIn("3. Run `git fetch origin`", rest_section("Create a stack"))
        self.assertIn("Run `git fetch origin`", rest_section("Update the stack after a change lower down"))

    def test_only_a_removal_from_the_top_unstacks(self):
        text = rest_section("Unstack")
        self.assertNotIn("A request to reorder, rename, or remove a pull request is the request to unstack", text)
        self.assertIn("remove pull requests from the top of the stack is the request to unstack", text)

    def test_merge_report_says_one_press_can_stop_partway(self):
        self.assertIn("unless a required check fails partway or a merge queue splits them", rest_section("Merge"))


class RebaseNotMergeTest(unittest.TestCase):
    """A change lower down moves up by rebase and a leased push, as GitHub documents (#284)."""

    def test_no_rule_forbids_rebase_or_force_push(self):
        text = rest()
        self.assertNotIn("Never rebase or force-push", text)
        self.assertNotIn("never rewrites", text)
        self.assertNotIn("git merge --no-edit", text)

    def test_never_merges_one_stack_branch_into_another(self):
        self.assertIn("never merge one stack branch into another", rest_section("What changes without `gh stack`"))

    def test_update_rebases_from_the_top_with_update_refs(self):
        text = rest_section("Update the stack after a change lower down")
        self.assertIn("git rebase --update-refs <fixed branch>", text)
        self.assertIn("git rebase --update-refs origin/<base>", text)
        self.assertLess(text.index("Record each branch's `git rev-parse origin/<branch>`"), text.index("git rebase --update-refs"))

    def test_push_is_atomic_with_a_recorded_lease(self):
        text = rest_section("Push rebased branches")
        self.assertIn("git push --atomic origin --force-with-lease=refs/heads/<branch>:<recorded commit>", text)
        self.assertLess(text.index("signature check"), text.index("git push --atomic"))

    def test_a_conflict_aborts_and_stops(self):
        text = rest_section("What changes without `gh stack`")
        self.assertIn("run `git rebase --abort` and stop", text)
        self.assertIn("Never resolve the conflict yourself", text)

    def test_lining_up_rebases_only_each_branchs_own_commits(self):
        text = rest_section("Create a stack")
        self.assertIn("git merge-base <recorded tip below> <branch>", text)
        self.assertIn("git rebase --onto <branch below> <fork>", text)
        self.assertLess(text.index("same author and subject"), text.index("git rebase --onto <branch below> <fork>"))

    def test_update_creates_missing_local_branches(self):
        self.assertIn("git branch <branch> <recorded commit>", rest_section("Update the stack after a change lower down"))

    def test_needs_update_refs_and_free_worktrees(self):
        text = rest_section("What changes without `gh stack`")
        self.assertIn("Git 2.38 or later", text)
        self.assertIn("git worktree list", text)


class BehaviorCasesTest(unittest.TestCase):
    def setUp(self):
        self.cases = flat(read(f"{SKILL_DIR}/tests/prompts.md"))

    def test_a_cloud_thread_stacks_over_rest(self):
        self.assertIn("A cloud thread, where `gh api graphql --hostname \"$origin_host\"` is refused", self.cases)

    def test_bases_that_do_not_line_up(self):
        self.assertIn("whose bases do not line up", self.cases)


if __name__ == "__main__":
    unittest.main()
