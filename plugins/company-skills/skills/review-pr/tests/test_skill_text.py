"""Tests that SKILL.md says when a run posts, what it hands to review-post, and which head a verdict is for.

The coordinator is an agent that follows SKILL.md, so a rule the text leaves out is a step the run never takes. Each
test looks for a rule's parts in two neighbouring sentences of the step that needs it, not for one exact wording.

Run: python3 -m unittest discover -s <skill>/tests
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

SKILL = (Path(__file__).resolve().parents[1] / "SKILL.md").read_text(encoding="utf-8")


def step(number: int) -> str:
    """Return the body of the `### <number>. …` step, without its bold marks, on one line."""
    found = re.search(rf"^### {number}\. .*?\n(.*?)(?=^### |\Z)", SKILL, re.MULTILINE | re.DOTALL)
    if not found:
        raise ValueError(f"SKILL.md has no step {number}")
    return re.sub(r"\s+", " ", found.group(1).replace("**", "")).strip()


def states(text: str, *parts: str) -> bool:
    """Say whether two neighbouring sentences of the text match every pattern in parts, in any order."""
    sentences = re.split(r"(?<=\.)\s+", text)
    pairs = [" ".join(sentences[i:i + 2]) for i in range(len(sentences))]
    return any(all(re.search(part, pair, re.IGNORECASE) for part in parts) for pair in pairs)


class WhetherToPostTest(unittest.TestCase):
    def test_a_run_where_no_reviewer_completed_stops_before_posting(self):
        # `only python` on a Python change picks one reviewer, whose skill does not ship. The empty ledger reconciles,
        # so nothing but a rule of its own keeps "No findings." off a commit that nobody reviewed.
        text = " ".join(step(n) for n in (5, 6, 7, 8, 9))
        self.assertTrue(
            states(text,
                   r"\b(no|every|all|none of the)\b[^.]*\breviewers?\b[^.]*\b(complet|finish|return|fail|unavailable)",
                   r"\b(stops?|posts? nothing|never posts?|(do|does) not post)\b"),
            "no step stops the run before review-post when every picked reviewer failed or is unavailable",
        )

    def test_a_completed_review_with_no_findings_still_posts(self):
        self.assertIn("even with no findings", step(9))

    def test_a_retry_finds_its_own_attestation_of_the_pinned_head_and_posts_nothing_more(self):
        # ADR 0019: review-post tells its own retry from an earlier review, but never looks for an earlier run's.
        self.assertTrue(
            states(step(9), r"\battestation\b", r"\bpinned (head|commit)\b", r"\b(earlier|already|existing)\b",
                   r"\b(posts? nothing|never posts?|(do|does) not post)\b"),
            "step 9 posts without looking for this skill's own attestation of the pinned head",
        )


class WhatToPostTest(unittest.TestCase):
    def test_a_moved_head_asks_for_the_summary_only_attestation_of_the_pinned_head(self):
        # ADR 0019: review-post stops on a moved head unless the request asks for this attestation explicitly.
        self.assertTrue(
            states(step(9), r"\bhead\b[^.]*\b(moved|moves|differs|is not)\b", r"\b(ask|asks|request|requests)\b",
                   r"\bsummary-only attestation\b", r"\bpinned (head|commit)\b"),
            "step 9 does not ask review-post for its summary-only attestation when the head moved",
        )

    def test_the_handoff_names_a_source_when_there_are_no_findings_to_carry_one(self):
        # review-post posts a no-findings attestation only with a stated source: a skill or agent, and its model.
        self.assertTrue(
            states(step(9), r"\b(sources?|provenance)\b", r"\bmodels?\b",
                   r"\b(no findings|empty|completed reviewers?|reviewers? that (completed|finished|returned))\b"),
            "step 9 takes sources only from findings, so an empty postable set reaches review-post with none",
        )

    def test_the_handoff_lists_the_skills_used_and_the_deviations_apart_from_the_findings(self):
        # review-post prints both, but never in its Findings count. Step 9.1 finds the attestation by its Skills line.
        self.assertRegex(step(9), r"- the skills used, [^;]*`Skills:` line: `review-pr` first")
        self.assertRegex(step(9), r"- the deviations from step 8, [^.]*never counts as findings")


class CrossCheckAtAnotherHeadTest(unittest.TestCase):
    def test_a_refutation_at_another_head_does_not_replace_the_verdict_at_the_pinned_head(self):
        # review-cross-check verifies the pull request's current head. A commit pushed during the run can fix a defect
        # that the pinned head still has.
        text = " ".join(step(n) for n in (7, 8))
        self.assertTrue(
            states(text, r"\bpinned head\b", r"\b(not|another|different|other than|differs?|moved)\b",
                   r"\b(refut\w+|verdicts?)\b",
                   r"\b(keeps?|stands?|preserves?|never|(do|does) not|cannot)\b"),
            "a finding refuted at a head other than the pinned one ends as refuted at cross-check",
        )


if __name__ == "__main__":
    unittest.main()
