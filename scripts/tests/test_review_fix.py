"""Tests that review-fix runs without asking and hands off to authoring-pull-requests (ticket #189, spec #188).

ADR 0013 makes invoking review-fix the request for its outcome: verified fixes in the working tree, with the checks
passing. So the skill holds no approval gate, never commits or pushes, and names authoring-pull-requests as the next
step. It takes findings from a handoff file whose path is its argument, and says which shape that file has.
"""

from pathlib import Path
import re
import unittest


REPO = Path(__file__).resolve().parents[2]
FIX = REPO / "plugins" / "company-skills" / "skills" / "review-fix"


def flat(text):
    return re.sub(r"\s+", " ", text)


class ReviewFixTest(unittest.TestCase):
    def setUp(self):
        self.skill = flat((FIX / "SKILL.md").read_text(encoding="utf-8"))

    def test_baseline_covers_empty_pending_and_expanded_checks(self):
        checks = flat((FIX / "references" / "checks.md").read_text(encoding="utf-8"))
        for rule in (
            "stop and report where you looked",
            "compare that test on the pre-fix tree",
            "report the unfinished checks",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, checks)

    def test_holds_none_of_the_gates_it_had(self):
        # The waits the permission-waits audit found: asking before the checkout, a stop that asks for findings
        # or a check command, and committing on the user's go-ahead.
        for gate in (r"\bask (before|the user|for)", r"stop and ask", r"on approval", r"go-ahead", r"until approved",
                     r"when the user asks"):
            with self.subTest(gate=gate):
                self.assertIsNone(re.search(gate, self.skill, re.I))

    def test_checks_out_the_pull_request_itself(self):
        self.assertIn("Keep the caller’s checkout", self.skill)

    def test_never_commits_or_pushes_and_names_authoring_pull_requests_next(self):
        self.assertIn("never commits or pushes", self.skill)
        self.assertIn("authoring-pull-requests", self.skill)
        for action in (r"commit them by path", r"push only when", r"git commit", r"git push"):
            with self.subTest(action=action):
                self.assertIsNone(re.search(action, self.skill, re.I))

    def test_stops_and_never_stashes_resets_or_switches_over_work(self):
        self.assertRegex(self.skill, r"(?i)never stash, reset, or switch branches")
        self.assertNotRegex(self.skill, r"(?i)\bgit (stash|reset)\b")

    def test_works_findings_about_uncommitted_files_without_stopping(self):
        # /code-review reviews the working tree, so its findings are about uncommitted files: a stop on any
        # uncommitted change would leave the skill's first behaviour case unable to fix anything (PR 239 review).
        inputs = self.skill[self.skill.index("## Inputs"):self.skill.index("## Steps")]
        self.assertNotRegex(inputs, r"(?i)every run starts on a clean tree")
        self.assertNotRegex(inputs, r"(?i)any output is a stop")

    def test_standalone_pr_handoff_must_leave_status_clean_for_reuse(self):
        inputs = self.skill.split("## An assignment", 1)[0]
        self.assertIn("outside the worktree or in an ignored directory", inputs)
        self.assertIn("If the handoff appears in the status output, stop before checkout", inputs)

    def test_pr_checkout_cases_distinguish_dirty_main_from_a_held_pr_branch(self):
        cases = flat((FIX / "tests" / "prompts.md").read_text(encoding="utf-8"))
        self.assertIn("leave the edits on `main` untouched and work in a new worktree", cases)
        self.assertIn("report the worktree and branch from the refusal", cases)
        self.assertNotIn("With uncommitted changes on a PR-targeted run", cases)
        self.assertNotIn("lists the file and branches", cases)

    def test_pr_fixes_reuse_only_a_clean_checkout_on_the_expected_branch_and_head(self):
        inputs = self.skill.split("## An assignment", 1)[0]
        for check in ("git branch --show-current", "git rev-parse HEAD", "git status --porcelain", "fork-pr/<number>"):
            self.assertIn(check, inputs)
        reuse = 'checkout.py change <PR> --path "$(git rev-parse --show-toplevel)"'
        create = "checkout.py change <PR> --path <new worktree>"
        self.assertIn(reuse, inputs)
        self.assertIn(create, inputs)
        self.assertLess(inputs.index(reuse), inputs.index(create))
        self.assertIn("outside the working tree", inputs)
        self.assertIn("Never switch branches or clean the current checkout to make it match", inputs)
        self.assertIn("If either command refuses, report the diagnostic and stop before editing", inputs)
        self.assertIn("Work only in the returned worktree", inputs)
        self.assertIn("`pushRemote`, and `pushBranch`", inputs)

    def test_empty_merged_inputs_stop_before_checking_the_worktree(self):
        inputs = self.skill.split("git status --porcelain", 1)[0]
        self.assertIn("If the merged inputs contain no findings to verify, stop", inputs)
        self.assertIn("report any Needs decision entries", inputs)

    def test_records_files_already_changed_and_flags_them_in_the_commit_list(self):
        steps = self.skill[self.skill.index("## Steps"):]
        baseline = steps[steps.index("**Baseline.**"):steps.index("**Delegate.**")]
        self.assertIn("git status --porcelain", baseline)
        verify = steps[steps.index("**Verify the tree.**"):steps.index("**Report.**")]
        self.assertRegex(verify, r"(?i)flag")

    def test_a_handoff_file_in_the_repository_is_not_a_change(self):
        # An untracked findings.md in the repository shows in git status; it is input, not work to commit.
        self.assertRegex(self.skill, r"(?i)leav\w* out the handoff file")

    def test_says_which_handoff_file_shape_it_reads(self):
        self.assertIn("handoff file", self.skill)
        self.assertIn("JSON array", self.skill)

    def test_points_to_review_resolve_for_the_threads_its_fixes_address(self):
        self.assertIn("review-resolve", self.skill)
        self.assertNotIn("changes nothing until approved", self.skill)
        # Review of #392: a thread is resolved once an audit of the pushed head finds it addressed, not on the push.
        self.assertNotIn("after the push `review-resolve` resolves", self.skill)
        self.assertIn("an audit of the pushed head finds", self.skill)

    def test_assignment_writer_and_reader_embed_the_shared_handoff(self):
        include = "includes/review-fix-handoff.md"
        contract = (REPO / "templates" / include).read_text().strip()
        for guide in ("review-fix/SKILL.md", "review-fix-loop/references/fix-round.md"):
            with self.subTest(guide=guide):
                template = (REPO / "templates/skills" / guide).read_text()
                installed = (REPO / "plugins/company-skills/skills" / guide).read_text()
                self.assertIn('{% include "' + include + '" %}', template.splitlines())
                self.assertIn(contract, installed)

    def test_takes_an_assignment_and_keeps_the_callers_ids(self):
        # Ticket #385: the fix loop sends one assignment per round and follows each finding by its stable id.
        self.assertIn("## An assignment", self.skill)
        ledger = flat((FIX / "references" / "ledger.md").read_text(encoding="utf-8"))
        self.assertIn("keeps the caller's id", ledger)

    def test_accepts_a_detached_checkout_at_the_assigned_sha(self):
        # Ticket #385: the loop prepares a detached worktree at the audited head; a standalone PR still checks out.
        self.assertIn("detached at the assigned commit", self.skill)
        self.assertIn("`git rev-parse --verify HEAD` in the target worktree with the assignment’s `sha`", self.skill)
        self.assertIn("Keep the caller’s checkout", self.skill)

    def test_every_assignment_gets_an_outcome_and_an_omitted_one_is_recovered(self):
        report = self.skill[self.skill.index("**Report.**"):]
        self.assertIn("`blocked`", report)
        self.assertIn("every assigned id", report)
        self.assertRegex(self.skill, r"(?i)missing from a delegate's return goes back to it once")

    def test_keeps_within_the_callers_agent_budget(self):
        # Ticket #386: the fix lead holds one of the caller's slots, so its delegates take at most the rest.
        # With one slot it works alone, and its refutations are provisional until someone else checks them.
        assignment = flat(self.skill[self.skill.index("## An assignment"):self.skill.index("## Steps")])
        self.assertIn("`agents`", assignment)
        self.assertIn("`agents` minus one", assignment)
        self.assertIn("`provisional`", assignment)
        report = flat(self.skill[self.skill.index("**Report.**"):])
        self.assertIn("`provisional`", report)

    def test_verifies_the_defect_apart_from_its_suggested_remedy(self):
        brief = flat((FIX / "references" / "delegate-brief.md").read_text(encoding="utf-8"))
        self.assertIn("Verify the defect, not the suggested fix", brief)
        self.assertIn("a different fix", brief)

    def test_behaviour_cases_include_a_run_with_nobody_present_and_no_wait(self):
        cases = flat((FIX / "tests" / "prompts.md").read_text(encoding="utf-8"))
        self.assertIn("nobody present", cases)
        self.assertNotRegex(cases, r"(?i)waits? for|asks? (the user|for|before)|after asking|go-ahead")


class ReadmeTest(unittest.TestCase):
    def test_review_fix_row_names_authoring_pull_requests_as_the_next_step(self):
        text = (REPO / "README.md").read_text(encoding="utf-8")
        row = re.search(r"^\| `review-fix` \| (.+?) \|", text, re.M)
        self.assertIsNotNone(row)
        self.assertIn("authoring-pull-requests", row.group(1))


if __name__ == "__main__":
    unittest.main()
