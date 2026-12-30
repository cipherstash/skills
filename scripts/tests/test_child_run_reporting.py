"""Check the published reporting instructions at the child-run handoffs."""

import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2] / "plugins/company-skills/skills"


class ChildRunReportingTests(unittest.TestCase):
    def skill(self, name, path="SKILL.md"):
        return (SKILLS / name / path).read_text(encoding="utf-8")

    def test_reconciliation_requires_explicit_run_attribution(self):
        report = self.skill("run-report")
        self.assertIn("positive attribution to this run", report)
        self.assertIn("session ID and time overlap do not establish ownership", report)

    def test_attempt_identity_survives_preflight_stop_and_compaction(self):
        tickets = self.skill("implement-tickets", "references/in-session.md")
        self.assertIn("Save the child attempt before dispatch", tickets)
        self.assertIn("before a child scratch directory exists", tickets)
        self.assertIn("child attempts keyed by ticket, step and unique run ID", tickets)
        self.assertIn("Never select a candidate only because it is the newest log for the PR", tickets)

    def test_caller_supplies_run_identity_in_plain_language(self):
        tickets = self.skill("implement-tickets", "references/in-session.md")
        self.assertIn("pass it in plain language with the PR URL", tickets)
        self.assertIn("pass the original run ID and saved log identity in plain language", tickets)

    def test_fix_loop_distinguishes_continuation_from_fresh_preflight(self):
        loop = self.skill("review-fix-loop")
        self.assertIn("verify the run ID, canonical PR target, start time and absolute log path", loop)
        self.assertIn("For a verified ready continuation, skip directory-creating preflight", loop)
        self.assertIn("pass `--run <id>` to preflight", loop)
        self.assertIn("hand them to the caller immediately, even on a preflight stop", loop)
        self.assertIn("reconcile and finish the previous report from its own log", loop)

    def test_review_returns_the_callers_identity_and_report(self):
        review = self.skill("review-pr")
        self.assertIn("Accept a caller's run ID from its request", review)
        self.assertIn("to the caller as soon as the log opens", review)
        self.assertIn("verify its identity under run-report step 1 before continuing", review)
        self.assertIn("with the report location or its delivery errors", review)

    def test_parent_verifies_child_reports_and_counts_partial_work(self):
        tickets = self.skill("implement-tickets", "references/in-session.md")
        self.assertIn("Read the contents of every linked child report", tickets)
        self.assertIn("missing, unreadable or unattributable report separately in **Unverified**", tickets)
        self.assertIn("partial or blocked PR, record the gap and its impact as a parent deviation", tickets)
        self.assertIn("any child problem remains unresolved", tickets)

    def test_child_evidence_gaps_depend_on_impact(self):
        tickets = self.skill("implement-tickets", "references/in-session.md")
        self.assertIn("only if it leaves the child's outcome or a claim the parent relies on unverified", tickets)
        self.assertIn("List other evidence gaps without changing the parent status", tickets)

    def test_outputs_enumerate_saved_attempts_even_after_a_successor(self):
        tickets = self.skill("implement-tickets", "references/in-session.md")
        self.assertIn("one Outputs entry for every in-scope child attempt", tickets)
        self.assertIn("ticket, phase, unique run ID and outcome", tickets)
        self.assertIn("verified report link or absolute fallback path", tickets)
        self.assertIn("A newer attempt cannot replace an earlier entry", tickets)
        self.assertIn("including every in-scope child attempt, before accepting a recovered artifact", tickets)
        self.assertIn("check its Outputs against every reconciled child attempt entry", tickets)

    def test_each_attempt_controls_parent_status(self):
        tickets = self.skill("implement-tickets", "references/in-session.md")
        self.assertIn("ticket, PR, phase, run ID, reason and any known link or path, even if unreadable", tickets)
        self.assertIn("any in-scope attempt or PR is partial or blocked", tickets)
        self.assertIn("even when a later attempt completes", tickets)
        self.assertIn("required evidence is missing or unverified", tickets)
        rules = tickets.split("## Report delivery", 1)[1].split("The delivery status", 1)[0]
        self.assertEqual(rules.count("`DEGRADED`"), 1)
        self.assertEqual(rules.count("**Unverified**"), 1)
        self.assertIn("Keep an existing `FAILED` status", tickets)

    def test_attempt_scope_covers_current_continued_and_reused_work(self):
        tickets = self.skill("implement-tickets", "references/in-session.md")
        self.assertIn("attempts made by this run", tickets)
        self.assertIn("attempts from any unfinished predecessor it continues", tickets)
        self.assertIn("earlier attempts whose saved results this run reuses", tickets)

    def test_partial_or_blocked_attempt_requires_a_deviation(self):
        tickets = self.skill("implement-tickets", "references/in-session.md")
        self.assertIn("For each in-scope partial or blocked attempt, record a parent deviation of at least `degraded` severity", tickets)
