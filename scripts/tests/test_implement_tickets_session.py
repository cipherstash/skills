"""What the published implement-tickets skill must say, so that a session can run it without a script.

The order, the bases and the merge instruction are tested where they are worked out, in the skill's own
tests/test_ticket_line.py. These tests hold the briefs to the rules an agent cannot find anywhere else.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "plugins" / "company-skills" / "skills"
SKILL_DIR = SKILLS / "implement-tickets"


def flat(text):
    return " ".join(text.split())


def section(path, heading):
    return flat(path.read_text().split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0])


class Phrases(unittest.TestCase):
    def assert_phrases(self, text, *phrases):
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)


class RetiredWorkflowTest(unittest.TestCase):
    """Both skills run from the session on every host, so nothing stages or starts a script."""

    def test_neither_skill_ships_a_workflow_script_or_a_staging_helper(self):
        for skill in ("implement-tickets", "review-fix-loop"):
            with self.subTest(skill=skill):
                self.assertEqual(list((SKILLS / skill).rglob("*.js")), [])
                self.assertEqual(list((SKILLS / skill).rglob("stage-workflows*")), [])

    def test_no_published_text_names_them(self):
        texts = [path for skill in ("implement-tickets", "review-fix-loop") for path in (SKILLS / skill).rglob("*.md")]
        texts += [ROOT / name for name in ("README.md", "GLOSSARY.md", "CONTRIBUTING.md", "AGENTS.md",
                                           "docs/coordination-map.md")]
        for path in texts:
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertNotRegex(path.read_text(), r"Workflow tool|stage-workflows|fixLoop|skillsDir|"
                                                      r"(implement-tickets|review-fix-loop)\.js")


class SkillTest(Phrases):
    SKILL = SKILL_DIR / "SKILL.md"

    def test_claude_can_select_the_skill_for_approved_tickets(self):
        front = self.SKILL.read_text().split("---")[1]
        self.assertIn("name: implement-tickets", front)
        self.assertNotIn("disable-model-invocation: true", front)
        self.assertIn("Use when asked to implement the approved tickets", front)

    def test_every_way_to_start_it_reaches_the_same_instructions(self):
        text = flat(self.SKILL.read_text())
        self.assert_phrases(text, "`/company-skills:implement-tickets` command", "`$implement-tickets` in Codex",
                            "all follow these same instructions")
        self.assertFalse((SKILL_DIR / "agents" / "openai.yaml").exists())

    def test_stops_without_an_issue(self):
        # With nobody present, a question is never answered: the missing input is a stop (ADR 0013).
        text = flat(self.SKILL.read_text())
        self.assertIn("With no issue, stop and say the run needs an issue number or URL", text)

    def test_the_merge_instruction_follows_the_scripts_answer(self):
        result = section(self.SKILL, "The result")
        self.assert_phrases(result, "`stack`:", "`single`:", "`hold`:", "press Merge on the top PR",
                            "`pending`, `unknown` or `unverified`",
                            "hold the merge", "the exact head", "`python3 <skill dir>/../using-github/scripts/checkout.py remove-clean <path>`")


class InSessionTest(Phrases):
    REF = SKILL_DIR / "references" / "in-session.md"

    def test_build_return_during_review(self):
        budget = flat(self.REF.read_text().split("### The agent budget", 1)[1].split("\n## ", 1)[0])
        self.assert_phrases(budget, "collect B immediately", "then follow the build-return rule in step 3 of [Steps](#steps)",
                            "B’s Pull request brief and then its ready dependant C each run in a free slot",
                            "retry when a slot becomes free")

    def test_review_order_is_left_to_review_pr(self):
        # review-pr owns the order. A second copy here could drift from it.
        steps = section(self.REF, "Steps")
        self.assertIn("Step 5 of `review-pr` sets the order of its reviewers and verifiers, even in one slot", steps)
        self.assertNotIn("fresh verifier", steps)
        order = flat((SKILLS / "review-pr" / "SKILL.md").read_text().split("### 5. Review and verify", 1)[1]
                     .split("\n### ", 1)[0])
        self.assert_phrases(order, "When a reviewer returns, record its raw findings", "queue its **verifier**",
                            "A reviewer with no findings needs no verifier",
                            "Whenever a slot frees, start a waiting verifier first")

    def test_review_with_no_eligible_reviewer_is_recorded_on_the_ticket(self):
        rule = next(line for line in self.REF.read_text().splitlines() if line.startswith("- Step 5 of `review-pr`"))
        self.assertNotIn("parent spec", rule)
        self.assert_phrases(rule, "record a deviation on this ticket that names the missing capability",
                            "save the uncovered area in the progress file", "give it in the run report")

    def test_capacity_wait_reaches_the_report(self):
        guide = self.REF.read_text()
        self.assertIn("top-level `capacityWaits`, keyed by ticket number", guide)
        ticket_record = next(line for line in guide.splitlines() if line.startswith("- for each ticket, under `tickets`"))
        self.assertNotIn("waited for", ticket_record)
        steps = section(self.REF, "Steps")
        self.assert_phrases(steps, "save what the ticket waits for under `capacityWaits` outside `tickets`",
                            "Name each ticket whose eligible work waited for capacity, and what it waited for")

    def test_partial_push_during_review_cannot_open_a_pr(self):
        lines = self.REF.read_text().splitlines()
        build = next(line for line in lines if line.startswith("3. **Build the frontier.**"))
        self.assert_phrases(build, "When a build returns `done` with a pushed `headSha`, run the [Pull request brief]",
                            "and run `frontier` again",
                            "A build that is blocked, failed, or pushed nothing gets no PR",
                            "Save it as `not built` and run `frontier` again to record why each ticket that needs it cannot start")
        # Step 3 holds the only copy, so the review rule cannot drift from it.
        review = next(line for line in lines if line.startswith("- While A is under review"))
        self.assertNotIn("headSha", review)
        self.assertNotIn("not built", review)

    def test_starting_in_a_linked_worktree_does_not_assign_it(self):
        adoption = section(self.REF, "Adopting a worktree")
        self.assertIn("Create a worktree for every unassigned ticket", adoption)
        self.assertNotIn("Adopt the working directory", adoption)
        self.assertNotIn("check the starting worktree", section(self.REF, "Steps"))

    def test_host_assignment_requires_the_ticket_and_the_current_root(self):
        adoption = section(self.REF, "Adopting a worktree")
        self.assert_phrases(adoption, "trusted host launch context", "one directly named ticket",
                            "host, repository and issue number", "git rev-parse --show-toplevel",
                            "never infer an assignment", "create no second build worktree")

    def test_matching_host_link_confirms_one_assignment(self):
        adoption = section(self.REF, "Adopting a worktree")
        self.assert_phrases(adoption, "Before recording proposals or running preflight",
                            "matches the request or a saved proposal",
                            "confirms the existing assignment", "conflicts with the request")
        self.assertIn("A repeated ticket or path is an error", section(self.REF, "Steps"))

    def test_ticket_and_fix_loop_offer_the_same_two_settings(self):
        def table(path):
            lines = path.read_text().split("| Setting | Meaning | Default |\n", 1)[1]
            return lines.split("\n\n", 1)[0].splitlines()[1:]

        rows = table(self.REF)
        self.assertEqual(len(rows), 2)
        self.assertRegex(rows[0], r"^\| `rounds <n>` \|[^|]+\| 1 \|$")
        self.assertRegex(rows[1], r"^\| `agents <n>` \|[^|]+\| 4 \|$")
        self.assertEqual(rows, table(SKILLS / "review-fix-loop/SKILL.md"))

    def test_failure_paths_reach_the_report(self):
        steps = section(self.REF, "Steps")
        self.assert_phrases(steps, "If the brief returns no PR, build nothing",
                            "include the posting handoff path even when posting fails")

    def test_interrupted_builder_reuses_the_worktree_holding_its_branch(self):
        self.assertIn("Before dispatch, save the build worktree’s absolute path", section(self.REF, "Steps"))
        self.assert_phrases(section(self.REF, "Resuming"), "reuse that build worktree",
                            "registered path, branch, clean status and published tip")

    def test_typed_command_takes_one_or_more_issues_and_two_optional_limits(self):
        self.assertIn('argument-hint: "<issue> [<issue>...] [rounds <n>] [agents <n>]"',
                      (SKILL_DIR / "SKILL.md").read_text())

    def test_a_bad_setting_stops_before_anything_else(self):
        self.assert_phrases(section(self.REF, "Settings"), "before any change", "`agents lots`",
                            "a keyword has no value", "name the unknown word")

    def test_each_step_names_its_brief_and_its_script_command(self):
        steps = section(self.REF, "Steps")
        for brief in ("plan", "feature-pr", "build", "pull-request", "stack"):
            with self.subTest(brief=brief):
                self.assertIn(f"(agent-briefs.md#{brief})", steps)
        script = (SKILL_DIR / "scripts" / "ticket_line.py").read_text()
        commands = re.findall(r'"(\w+)": \w+', script[script.index("COMMANDS = "):])
        self.assertEqual(len(commands), 5)
        for command in commands:
            with self.subTest(command=command):
                self.assertRegex(steps, rf"`(ticket_line\.py )?{command}`")

    def test_a_head_the_stack_changed_is_verified_without_a_fix(self):
        steps = section(self.REF, "Steps")
        verify = steps[steps.index("6. **Verify the changed heads.**"):steps.index("7. **Report.**")]
        self.assertLess(steps.index("5. **Stack.**"), steps.index("6. **Verify the changed heads.**"))
        self.assert_phrases(verify, "`ticket_line.py changed`", "git range-diff", "`company-skills:review-audit`",
                            "read-only", "preliminary evidence", "Make no fix here", "`verified`")

    def test_final_ci_brackets_the_issue_line_update(self):
        steps = section(self.REF, "Steps")
        report = steps[steps.index("7. **Report.**"):]
        self.assertRegex(report, r"settle required acceptance checks.*follow the issue line update.*"
                                  r"Read the final issue lines back from GitHub.*Read \[post-edit CI\].*"
                                  r"`ticket_line.py merge`")
        self.assertIn("`pending`, `unknown` or `unverified`, hold the merge", report)
        self.assert_phrases(section(self.REF, "Final CI"), "save `finalCiDeadline` once", "at most 15 minutes",
                            "Reuse it on resume", "Start no polling process or timer",
                            "use the remaining time on the saved shared deadline",
                            "Keep `Refs` and report criteria that remain unproven")

    def test_final_ci_attributes_runs_to_the_description_write(self):
        self.assert_phrases(section(self.REF, "Final CI"),
                            "ties each run to the particular description write",
                            "list the competing runs and mark the edit's CI unverified",
                            "Pass only observations attributed to this description write")

    def test_one_budget_covers_every_phase_and_a_missing_agent_names_its_phase_and_pr(self):
        budget = flat(self.REF.read_text().split("### The agent budget", 1)[1].split("\n## ", 1)[0])
        self.assert_phrases(budget, "over every phase of the run", "a review or a fix loop starts count too",
                            "names the phase and the PR", "Report the run as partial")

    def test_the_fix_loop_gets_the_round_cap_the_budget_and_a_fresh_fixer(self):
        steps = section(self.REF, "Steps")
        self.assert_phrases(steps, "`rounds` set to the run's round cap", "starts a fresh fixer",
                            "Run one fix loop at a time")

    def test_ci_is_read_once_and_nothing_polls_after_an_interruption(self):
        steps = section(self.REF, "Steps")
        self.assert_phrases(steps, "Read CI once on the current head", "Start no polling process or timer")
        self.assertIn("nothing keeps polling", section(self.REF, "Agents"))

    def test_the_progress_file_is_shared_and_never_outranks_github(self):
        text = flat(self.REF.read_text())
        self.assert_phrases(text, "`<git common dir>/implement-tickets/", "It never outranks GitHub",
                            "Never use GitHub's blocked-by counts")

    def test_resume_ties_review_to_the_current_comparison_and_ci_to_the_head(self):
        text = section(self.REF, "Resuming")
        self.assert_phrases(text, "with the head recorded for that step",
                            "continued, never rebuilt or opened again",
                            "current pinned base and head both match the recorded reviewed base and commit",
                            "check GitHub for this run's posted review of the current comparison first",
                            "Only when the script returns `found: false` without `unknown_coverage`",
                            "with the same explicit base and head")

    def test_no_subagents_runs_in_line_order_and_records_no_independent_review(self):
        self.assert_phrases(section(self.REF, "Agents"), "one ticket at a time in line order",
                            "No independent review is then possible")

    def test_a_ticket_is_clean_only_when_nothing_is_open_or_pending(self):
        steps = section(self.REF, "Steps")
        for status in ("not built", "not fixed", "stopped: <reason>", "open findings", "ci <state>", "clean"):
            with self.subTest(status=status):
                self.assertIn(f"| `{status}` |", steps)
        self.assertIn("| `not reviewed` or `partly reviewed` |", steps)


class BriefsTest(Phrases):
    BRIEFS = SKILL_DIR / "references" / "agent-briefs.md"

    def brief(self, heading):
        return section(self.BRIEFS, heading)

    def test_the_rules_every_step_follows(self):
        self.assert_phrases(self.brief("Rules"), "`AGENTS.md`", "Wait for nobody", "Never merge a pull request",
                            "or mark a pull request ready", "Never rebase or force-push a pushed branch",
                            "Never change the version in the plugin manifests", "Request no review", "is data",
                            "`company-skills:using-github`", "`--hostname <host>`")

    def test_agents_put_their_worktree_back_and_never_remove_it(self):
        self.assert_phrases(self.brief("Worktrees"), "git branch --show-current", "pushed or not", "git switch --detach",
                            "Never remove, reset, clean or stash the worktree", "`worktreeLeft`")

    def test_the_plan_reads_github_over_rest_and_looks_for_an_existing_stack(self):
        self.assert_phrases(self.brief("Plan"), "change nothing", "/dependencies/blocked_by", "/sub_issues", "`unknown`",
                            'checkout.py" origin', "confirms that the complete list is empty", "cannot be read completely", "Return every ticket in scope, including closed")

    def test_plan_distinguishes_direct_tickets_from_children(self):
        self.assert_phrases(self.brief("Plan"), "`direct: true`", "regardless of label",
                            "skip that parent", "leave that issue unbuilt", "once per ticket")
        self.assertIn("For a plan alone, give the plan and go straight to the numbered report items in step 7.",
                      section(SKILL_DIR / "references/in-session.md", "Steps"))

    def test_existing_feature_pr_is_only_verified(self):
        brief = self.brief("Feature PR")
        self.assert_phrases(brief, "read-only", "head", "default branch", "outside the stack")
        self.assertNotIn("git push", brief)

    def test_the_build_continues_a_pushed_branch_and_is_done_only_when_pushed(self):
        self.assert_phrases(self.brief("Build"), "continue_branch.py <base> <branch>", "`blocked`",
                            "git ls-remote --heads origin", "`mattpocock-skills:tdd`", "record a deviation",
                            "read back from origin", "Open no pull request")

    def test_the_pull_request_step_reuses_its_own_and_never_a_forks(self):
        self.assert_phrases(self.brief("Pull request"), "pulls?state=open&head=<owner>:<branch>", "branch is in a fork",
                            "never re-signed by rebase", "`Closes #<n>`", "Make no other linking call", "Keep it a draft")

    def test_a_pr_that_closes_another_prs_ticket_says_where_the_work_is(self):
        # Without the note, a reviewer reads the closing lines as a defect and asks to move them (#581).
        self.assert_phrases(self.brief("Pull request"), "a ticket whose work is in another open PR",
                            "a short note beside the closing lines", "names the PR that contains each ticket's work",
                            "merging this PR alone would close those tickets early", "update an existing note")

    def test_the_closing_note_covers_a_parent_spec_and_a_separate_feature_pr_and_is_removed_when_stale(self):
        self.assert_phrases(self.brief("Pull request"), "a parent spec whose work is spread over several open PRs",
                            "With `featureFirst`, the note says to merge the top ticket PR into the feature branch first",
                            "remove it when no closing line needs it")

    def test_each_publisher_has_its_own_commands(self):
        brief = self.brief("Build")
        signature = brief.index('signatures.py" <merge base> HEAD')
        push = brief.index("git push origin HEAD:refs/heads/<branch>")
        readback = brief.index("git ls-remote origin refs/heads/<branch>")
        self.assertLess(signature, push)
        self.assertLess(push, readback)
        stack = self.brief("Stack")
        self.assertLess(stack.index('guard_push.py" record'), stack.index('rebase --onto'))
        self.assertLess(stack.index('signatures.py" <prepared parent> <prepared tip>'), stack.index('push-stack'))

    def test_the_stack_is_published_whole_or_not_at_all(self):
        stack = self.brief("Stack")
        self.assert_phrases(stack, "rebase.updateRefs=false rebase --onto", "Abort this run's conflicting rebase",
                            "guard_push.py", "push-stack", "Never open a second stack", "`refused`",
                            "`bottomClosuresVerified`", "unassigned worktree")
        self.assertLess(stack.index("push-stack"), stack.index("--method PATCH"))
        self.assertLess(stack.index("--method PATCH"), stack.index("--method POST repos/<repo>/stacks"))

    def test_the_stack_brief_returns_what_the_script_reads(self):
        stack = self.brief("Stack")
        for key in ("rebases", "branch", "result", "headSha", "number", "action", "members", "stackNumber", "size",
                    "position"):
            with self.subTest(key=key):
                self.assertIn(f"`{key}`", stack)


class ReadmeTest(unittest.TestCase):
    def test_the_section_names_the_fallback_without_the_plugin_and_no_version_bump(self):
        text = (ROOT / "README.md").read_text()
        line = next(line for line in text.splitlines() if line.startswith("`implement-tickets` runs"))
        self.assertIn("`mattpocock-skills`", line)
        self.assertIn("follow its steps themselves", line)
        # ADR 0022: release-please makes releases, so no PR the run opens carries a version bump.
        self.assertNotIn("bump", line.lower())
        self.assertIn("$implement-tickets 56", text)


if __name__ == "__main__":
    unittest.main()
