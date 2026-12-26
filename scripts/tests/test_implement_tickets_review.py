"""Tests that implement-tickets' in-session path hands each ticket's review and post to review-pr (#327).

The session follows references/in-session.md, so a rule the text leaves out is a step the run never takes. The review's
own rules live in review-pr, so this path states only what it passes, what it records, and what it does when a review
is missing or partial.
"""

from pathlib import Path
import re
import unittest


REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "plugins/company-skills/skills"
REFERENCE = (SKILLS / "implement-tickets/references/in-session.md").read_text(encoding="utf-8")
REVIEW_PR = (SKILLS / "review-pr/SKILL.md").read_text(encoding="utf-8")


def flat(text):
    """Join a Markdown text's lines and drop its bold marks, so a phrase that wraps still matches."""
    return re.sub(r"\s+", " ", text.replace("**", ""))


def section(heading):
    return REFERENCE.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]


def states(text, *parts):
    """Say whether two neighbouring sentences of the text match every pattern in parts, in any order."""
    sentences = re.split(r"(?<=\.)\s+", flat(text))
    pairs = [" ".join(sentences[i:i + 2]) for i in range(len(sentences))]
    return any(all(re.search(part, pair, re.IGNORECASE) for part in parts) for pair in pairs)


def review_step():
    """Return step 4's first sub-step, the review."""
    return flat(re.search(r"^   1\. .*?(?=^   2\. )", section("Steps"), re.MULTILINE | re.DOTALL).group(0))


class HandOffTest(unittest.TestCase):
    def test_the_review_step_calls_review_pr_with_settings_it_takes(self):
        step = review_step()
        self.assertIn("`company-skills:review-pr`", step)
        call = re.search(r"`(base <[^`]*)`", step).group(1)
        self.assertEqual(re.findall(r"\b(base|head|agents) <", call), ["base", "head", "agents"])
        hint = re.search(r"^argument-hint: (.*)$", REVIEW_PR, re.MULTILINE).group(1)
        for setting in ("base <", "head <", "agents <"):
            self.assertIn(setting, hint)

    def test_no_review_or_post_instructions_of_its_own_remain(self):
        steps = flat(section("Steps"))
        for retired in ("workflow's Review step", "workflow's Post step", "findings file"):
            self.assertNotIn(retired, steps)
        self.assertNotIn("findings file", flat(section("Resuming")))

    def test_the_fix_loop_gets_no_findings_and_the_trust_note_stays(self):
        steps = flat(section("Steps"))
        self.assertIn("reads the posted review from GitHub and applies its own trust rules", steps)
        self.assertRegex(steps, r"posting account is not one the loop trusts, record a deviation")


class RecordTest(unittest.TestCase):
    def test_the_result_is_saved_before_a_later_step_can_fail(self):
        step = review_step()
        saved = step[step.index("Save the result in the progress file before anything else"):]
        for field in ("reviewed base", "reviewed commit", "URL", "posting login", "status", "area not covered in full"):
            self.assertIn(field, saved.split(". ", 1)[0])
        self.assertIn("A later step that fails never removes it", step)

    def test_a_missing_or_partial_review_is_a_deviation_on_its_ticket_and_reaches_the_report(self):
        self.assertRegex(review_step(), r"`partial`.*`not reviewed`.*record a deviation on this ticket")
        report = flat(section("Steps")).split("7. Report.", 1)[1]
        self.assertRegex(report, r"give each ticket's review: its status[^.]*what was missing")

    def test_without_the_plugin_of_the_spec_reviewer_the_review_is_partial(self):
        # review-pr's spec reviewer is unavailable without mattpocock-skills, and no other reviewer takes its place.
        documents = {
            "in-session.md": REFERENCE,
            "tests/prompts.md": (SKILLS / "implement-tickets/tests/prompts.md").read_text(encoding="utf-8"),
            "README.md": next(line for line in (REPO / "README.md").read_text(encoding="utf-8").splitlines()
                              if line.startswith("`implement-tickets` runs")),
        }
        for name, text in documents.items():
            with self.subTest(file=name):
                self.assertTrue(
                    states(text, r"\bmattpocock-skills\b|\b(that|the) plugin\b|\bwithout it\b", r"\breview",
                           r"\bpartial\b"),
                    f"{name} does not say that the review is partial without the plugin",
                )
        self.assertNotIn("needs nothing from that plugin", flat(REFERENCE))

    def test_a_retry_after_the_post_reuses_the_review_on_github(self):
        resuming = flat(section("Resuming"))
        self.assertIn("check GitHub for this run's posted review of the current comparison first", resuming)
        found = resuming[resuming.index("Before repeating a review"):]
        self.assertLess(found.index("continue to CI"), found.index("run `review-pr` on the current head"))
        # The reply check and its status rules come before CI, so a reuse never records `complete` unchecked.
        self.assertLess(found.index("review.comments_error"), found.index("continue to CI"))
        self.assertLess(found.index("`complete` otherwise"), found.index("continue to CI"))
        lookup = "<skill dir>/../using-github/scripts/find_attestation.py"
        for caller in (found, REVIEW_PR):
            self.assertRegex(caller, re.escape(lookup) + r" --pr <PR URL> --reviewed <[^>]+> --base <[^>]+>")
            self.assertIn("unknown_coverage", caller)
        self.assertNotRegex(found, r"step [0-9.]+ of `review-pr`")
        self.assertIn("stop this ticket", found)
        self.assertIn("found: false", found)

    def test_a_resume_reuses_only_a_whole_review_and_counts_only_its_deviations(self):
        # implement-tickets asks for a whole review, so a review narrowed with `only` covers part of it (#446).
        found = flat(section("Resuming"))
        found = found[found.index("Before repeating a review"):]
        self.assertNotIn("--left-out", found)
        self.assertTrue(states(found, r"\bLeft out by request\b", r"`review-pr`", r"\bcurrent head\b"))
        self.assertTrue(states(found, r"\bonly\b[^.]*\bDeviations\b", r"`partial`"))

    def test_a_resume_keeps_the_review_on_a_comments_error(self):
        found = flat(section("Resuming"))
        found = found[found.index("Before repeating a review"):]
        self.assertLess(found.index("found: true"), found.index("review.comments_error"))
        self.assertTrue(states(found, r"\bcomments\b[^.]*\bfails\b", r"\bkeep\b", r"`partial`"))

    def test_a_resume_reads_the_replies_that_were_not_posted(self):
        self.assertTrue(
            states(section("Resuming"), r"`unposted_replies`", r"`partial`", r"`complete`"),
            "a resume reports `complete` for a review whose reply never reached the pull request",
        )

    def closing_status(self):
        """Return the sentence that ends a reused review's status rule with `complete` otherwise."""
        found = flat(section("Resuming"))
        found = found[found.index("Before repeating a review"):]
        return next(s for s in re.split(r"(?<=\.)\s+", found) if "`complete` otherwise" in s)

    def test_a_failed_comments_read_keeps_the_reused_review_partial(self):
        self.assertRegex(
            self.closing_status(), r"\bcomments\b[^.]*\bfail",
            "a review with no Deviations reads as `complete` after its comments could not be read",
        )

    def test_a_resume_keeps_the_status_the_progress_file_saved(self):
        self.assertIn(
            "progress file has no status", self.closing_status(),
            "a resume recomputes a reused review's status that the progress file already saved",
        )


class BudgetTest(unittest.TestCase):
    def setUp(self):
        self.budget = flat(section("Steps").split("### The agent budget", 1)[1])

    def test_the_review_holds_only_slots_that_are_free(self):
        self.assertIn("`agents` less the agents that are running when the review starts", self.budget)
        self.assertIn("Hold those slots until `review-pr` returns", self.budget)
        self.assertIn("Run one review at a time", self.budget)

    def test_the_fix_loop_keeps_to_the_same_cap(self):
        self.assertIn("`rounds` set to the run's round cap and `agents` to the number from", flat(section("Steps")))
        self.assertIn("after every build and review has returned", flat(section("Steps")))

    def test_every_agent_the_review_starts_counts(self):
        self.assertIn("scope agent, reviewers, verifiers and cross-check delegates all run in them", self.budget)

    def test_session_reserves_no_slot_for_itself_during_final_audits(self):
        self.assertNotIn("`agents` minus one", self.budget)
        self.assertNotIn("`agents` minus one", section("Steps"))

    def test_the_budget_also_applies_to_nested_builtin_delegates(self):
        self.assertIn("cannot fit within the budget", self.budget)
        self.assertRegex(self.budget, r"\bskill\b[^.]*\bstarts? agents of its own\b")

    def test_a_host_that_cannot_start_agents_records_no_review(self):
        agents = flat(section("Agents"))
        self.assertRegex(agents, r"`review-pr` stops before it reviews or posts")
        self.assertNotIn("Post it anyway", agents)


if __name__ == "__main__":
    unittest.main()
