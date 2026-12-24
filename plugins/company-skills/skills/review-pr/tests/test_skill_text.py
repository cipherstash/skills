"""Tests that SKILL.md says what a run reviews and covers, when it posts, what it hands to review-post, which head a
verdict is for, and what it returns to a caller.

The coordinator is an agent that follows SKILL.md, so a rule the text leaves out is a step the run never takes. Each
test looks for a rule's parts in two neighbouring sentences of the step that needs it, not for one exact wording.

Run: python3 -m unittest discover -s <skill>/tests
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = (ROOT / "SKILL.md").read_text(encoding="utf-8")


def reference(name: str) -> str:
    """Return the text of a file in references/."""
    return (ROOT / "references" / name).read_text(encoding="utf-8")


def step(number: int) -> str:
    """Return the body of the `### <number>. …` step, without its bold marks, on one line."""
    found = re.search(rf"^### {number}\. .*?\n(.*?)(?=^### |\Z)", SKILL, re.MULTILINE | re.DOTALL)
    if not found:
        raise ValueError(f"SKILL.md has no step {number}")
    return re.sub(r"\s+", " ", found.group(1).replace("**", "")).strip()


def settings() -> str:
    """Return the body of the Settings section, without its bold marks, on one line."""
    found = re.search(r"^## Settings\n(.*?)(?=^## )", SKILL, re.MULTILINE | re.DOTALL)
    if not found:
        raise ValueError("SKILL.md has no Settings section")
    return re.sub(r"\s+", " ", found.group(1).replace("**", "")).strip()


def rules() -> str:
    """Return the body of the Rules for every step section, without its bold marks, on one line."""
    found = re.search(r"^## Rules for every step\n(.*?)(?=^## )", SKILL, re.MULTILINE | re.DOTALL)
    if not found:
        raise ValueError("SKILL.md has no Rules for every step section")
    return re.sub(r"\s+", " ", found.group(1).replace("**", "")).strip()


def assignment(reviewer: str) -> str:
    """Return a reviewer's entry in the Assignments list of references/reviewers.md, without its bold marks."""
    found = re.search(rf"^- \*\*{re.escape(reviewer)}\*\*: .*$", reference("reviewers.md"), re.MULTILINE)
    if not found:
        raise ValueError(f"references/reviewers.md has no assignment for {reviewer}")
    return found.group(0).replace("**", "")


def states(text: str, *parts: str) -> bool:
    """Say whether two neighbouring sentences of the text match every pattern in parts, in any order."""
    sentences = re.split(r"(?<=\.)\s+", text)
    pairs = [" ".join(sentences[i:i + 2]) for i in range(len(sentences))]
    return any(all(re.search(part, pair, re.IGNORECASE) for part in parts) for pair in pairs)


class WhetherToPostTest(unittest.TestCase):
    def test_a_run_where_no_reviewer_completed_stops_before_posting(self):
        # `only go` on a Go change can pick one reviewer whose skill is missing. The empty ledger reconciles,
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

    def test_the_attestation_names_the_reviewers_that_only_left_out(self):
        # A later run or a caller's resume reads a posted review with no Left out by request section as a whole one.
        self.assertRegex(step(9), r"- the left out by request: [^;]*`only`[^;]*`dimension` of each `excluded` entry")
        deviations = re.search(r"- the deviations from step 8, (.*?)(?= - | \d\. )", step(9)).group(1)
        self.assertNotIn("`only`", deviations, "the reviewers `only` left out are handed over as deviations")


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


class CallerPinsTheCommitsTest(unittest.TestCase):
    """implement-tickets passes the ticket PR's base and head, so its report and the review name the same commits."""

    def test_a_caller_can_pass_both_commits(self):
        self.assertRegex(settings(), r"- `base <sha>` and `head <sha>`")
        self.assertTrue(
            states(settings(), r"\bbase\b", r"\bhead\b", r"\bwithout\b", r"\bstops?\b"),
            "Settings accepts half a comparison",
        )

    def test_the_passed_head_stays_pinned_when_the_pull_request_moved_on(self):
        self.assertTrue(
            states(step(2), r"\bgiven\b", r"\bpinned head\b", r"\b(moved|current head)\b", r"\bnever\b"),
            "step 2 does not keep the caller's head when the pull request's head is already another commit",
        )

    def test_correctness_can_review_a_pinned_head_that_is_no_longer_the_current_one(self):
        for role in ("correctness", "security"):
            self.assertIn("company-skills:review-" + role, assignment(role))
            self.assertIn("`<base>` and `<head>`", assignment(role))
            self.assertIn("failed assignment", assignment(role))
            self.assertNotIn("<PR URL>", assignment(role))
        self.assertNotRegex(step(4) + step(5), r"(?i)head (?:has )?moved|moved head")

    def test_ambiguous_merge_bases_stop_before_dispatch(self):
        self.assertTrue(states(step(3), r"merge-base --all", r"stop", r"mergeBase"))

    def test_unlisted_shared_skills_are_final_failures(self):
        self.assertIn("failed", step(4).split("Completion:")[-1])
        self.assertTrue(states(step(5), "unlisted", "retry", "start"))

    def test_listed_shared_skills_load_in_the_reviewer(self):
        self.assertIn("Leave loading to the reviewer", step(4))
        self.assertTrue(states(step(5), "listed correctness or security", "cannot load", "retry", "once"))

    def test_reviewer_verifies_head_once_and_can_cite_deletions(self):
        brief = reference("reviewer-brief.md")
        self.assertEqual(brief.count("git rev-parse --verify HEAD"), 1)
        self.assertIn("deleted", brief)


class SharedBudgetTest(unittest.TestCase):
    """The agents a run starts itself never exceed the number its caller set aside for it."""

    def test_the_cap_counts_cross_check_delegates(self):
        self.assertRegex(settings(), r"`agents <n>`: [^.]*\breviewers, verifiers, and [^.]*cross-check")

    def test_cross_check_is_given_the_cap(self):
        self.assertTrue(
            states(step(7), r"\breview-cross-check\b", r"\bagent limit\b", r"`agents`"),
            "step 7 starts cross-check without telling it how many delegates it may run",
        )

    def test_gap_work_finishes_before_cross_check(self):
        for number in (5, 7):
            with self.subTest(step=number):
                self.assertTrue(states(step(number), r"queued", r"running", r"gap reviewer", r"verifier", r"finished"))

    def test_step_5_completion_states_a_condition_not_an_order(self):
        # Step 7 gives the order to wait; step 5's Completion line states what is true once the wait is over.
        completion = re.search(r"Completion:[^\n]*", step(5)).group(0)
        self.assertNotRegex(completion, r"^Completion:\s*Wait\b")
        self.assertTrue(states(completion, r"gap reviewer", r"verifier", r"finished", r"none is queued or running"))

    def test_waits_for_every_reviewer_and_verifier_before_going_on(self):
        # Issue 551: a coordinator ended its turn while its agents still ran, and findings were left with no verdict.
        self.assertTrue(
            states(step(5), r"\bWait for every reviewer, gap reviewer and verifier to return, retries included, "
                            r"before going on to step 7\.",
                   r"\bNever end your turn while one is running\."),
            "step 5 never says to wait for the agents it started",
        )

    def test_failed_gap_preserves_the_first_review(self):
        self.assertTrue(states(step(5), r"gap reviewer", r"retry", r"once"))
        self.assertTrue(states(step(5), r"gap reviewer", r"deviation", r"partial", r"outcome", r"coverage", r"unchanged"))

    def test_a_second_failure_makes_the_run_partial_only_when_a_reviewer_completed(self):
        # Step 8 defines `partial` as a run where at least one reviewer completed; `only spec` with two spec failures
        # completes no reviewer and stops, so step 5 cannot mark every second failure `partial`.
        sentences = re.split(r"(?<=\.)\s+", step(5))
        for sentence in sentences:
            if re.search(r"second failure", sentence) and re.search(r"`?partial`?", sentence):
                with self.subTest(sentence=sentence):
                    self.assertRegex(sentence, r"\b(complet|step 8)")

    def test_only_a_spec_skill_the_host_does_not_list_makes_the_spec_reviewer_unavailable(self):
        # A listed skill that fails to load is a failed assignment (the spec assignment), not an unavailable reviewer.
        text = re.sub(r"\s+", " ", reference("reviewers.md").replace("**", ""))
        paragraph = re.search(r"`spec` uses the [^\n]*?(?=Check that the assigned skill)", text).group(0)
        self.assertNotRegex(paragraph, r"cannot be loaded on the host, the `spec` reviewer is unavailable")
        self.assertTrue(states(paragraph, r"\bnot (listed|installed)\b", r"\bunavailable\b"))
        self.assertTrue(states(paragraph, r"\bfails? to load\b|\bcannot (be )?load\b", r"\bfailed assignment\b"))

    def test_spec_load_failure_is_a_failed_assignment(self):
        self.assertTrue(states(assignment("spec"), r"cannot be loaded", r"failed assignment", r"limits"))

    def test_the_spec_reviewer_starts_no_agents(self):
        # mattpocock-skills:code-review starts one sub-agent for each of its two axes unless it is told not to.
        self.assertTrue(
            states(assignment("spec"), r"\b(no|never|not|without)\b[^.]*\b(sub-?)?agents?\b"),
            "the spec reviewer can start two agents beyond the cap",
        )

class CoverageTest(unittest.TestCase):
    """A run that judged areas from the diff alone once read as a whole review (issue 327)."""

    def test_a_reviewer_returns_how_far_it_covered_each_area(self):
        returned = reference("reviewer-brief.md").split("## Return format", 1)[1]
        self.assertRegex(returned, r"- `coverage`: [^.]*\beach area\b[^.]*`full`, `part`, or `none`")
        self.assertTrue(
            states(returned, r"\bfrom the diff alone\b", r"`none`"),
            "an area judged without its checklist reference can be reported as covered",
        )

    def test_every_language_review_names_the_areas_the_brief_asks_about(self):
        areas = reference("reviewers.md").split("## Checklist areas", 1)[1].split("## ", 1)[0]
        self.assertIn("the **Areas** table", areas)
        for language in ("golang", "typescript", "rust"):
            with self.subTest(language=language):
                skill = (ROOT.parent / f"{language}-review/SKILL.md").read_text(encoding="utf-8")
                self.assertRegex(skill, r"(?m)^## Areas$")
                self.assertRegex(skill, r"(?m)^\| Order \| Area \|")

    def test_a_reviewer_that_is_not_installed_has_an_entry_for_its_coverage(self):
        # A language's areas are listed in its skill's own SKILL.md, which a host without that skill cannot read.
        areas = reference("reviewers.md").split("## Checklist areas", 1)[1].split("## ", 1)[0]
        self.assertTrue(
            states(areas, r"\b(unavailable|not installed)\b", r"\b(one|single) (entry|area|row|line)\b|\bnone\b"),
            "the coordinator has to invent the areas of a reviewer whose skill is not installed",
        )

    def test_a_gap_goes_to_another_reviewer_before_the_post(self):
        self.assertTrue(
            states(step(5), r"`part` or `none`", r"\bgap reviewer\b", r"\bonce\b"),
            "step 5 posts a review with a gap that another reviewer could have closed",
        )

    def test_the_final_message_lists_each_areas_coverage(self):
        self.assertTrue(states(step(10), r"\beach area\b", r"\bcoverage\b", r"\bfinal message\b"),
                        "a caller cannot tell which areas the review covered")


class RunLogTest(unittest.TestCase):
    def test_the_log_is_opened_before_the_reviewers_start(self):
        # A deviation logged only in the session is lost when a compaction comes before step 10.
        before = re.sub(r"\s+", " ", SKILL.split("\n### 5. ", 1)[0].split("\n## Settings\n", 1)[1].replace("**", ""))
        self.assertTrue(
            states(before, r"`company-skills:run-report`", r"\b(loads?|opens?|first step|step 1)\b", r"\blog\b"),
            "no step opens the run's log before the review, so its deviations have no file to go to",
        )


class RunDirectoryTest(unittest.TestCase):
    """CONTRIBUTING.md's authoring contract says where a run's files and checkouts go, and that the skill says which of
    them it removes."""

    def test_the_run_files_go_in_an_ignored_directory_of_the_working_tree(self):
        self.assertTrue(
            states(settings(), r"`\.scratch/review-pr/<run>/`", r"\bworking tree\b", r"`\*`", r"`\.gitignore`",
                   r"`<scratch>`"),
            "the run's handoff files and report have no place under the working tree's .scratch/",
        )
        self.assertTrue(states(settings(), r"\boutside a working tree\b", r"`mktemp -d`"),
                        "a run outside a working tree has no place for its files")

    def test_checkouts_stay_outside_the_working_tree(self):
        self.assertTrue(states(settings(), r"`<checkouts>`", r"\boutside every working tree\b", r"`mktemp -d`"))
        added = re.findall(r"`checkout\.py read <PR URL> --head <pinned head> --path (\S+)", SKILL)
        self.assertEqual(len(added), 2)
        for path in added:
            with self.subTest(path=path):
                self.assertTrue(path.startswith("<checkouts>/"), "a worktree is made inside the person's working tree")
        self.assertTrue(states(step(3), r"`git init`", r"`<checkouts>"),
                        "a scratch repository is made inside the person's working tree")

    def test_a_compacted_session_can_still_find_the_checkouts(self):
        self.assertTrue(states(settings(), r"`<checkouts>`", r"`<scratch>/run-log\.md`"))

    def test_the_skill_says_what_the_run_removes_and_what_it_keeps(self):
        self.assertTrue(states(rules(), r"\bremove\b", r"`<checkouts>`", r"\bevery exit\b"))
        self.assertTrue(states(rules(), r"\bkeeps?\b", r"`<scratch>`"))


class StatusTest(unittest.TestCase):
    """The caller learns whether the review is whole, and the pull request's readers do too."""

    def test_a_run_without_independent_verification_is_partial(self):
        self.assertTrue(
            states(step(8), r"`complete`", r"\bverifier\b", r"\bcovered? in full\b|`full`")
            and states(step(8), r"`partial`", r"\breasons?\b"),
            "step 8 can call a review complete when a verifier failed or an area was missed",
        )

    def test_a_missing_language_skill_leaves_a_coverage_limit(self):
        complete = re.search(r"- `complete`: (.*?) - `partial`: ", step(8)).group(1)
        self.assertRegex(complete, r"every picked reviewer that `only` did not leave out completed")
        reviewers = reference("reviewers.md")
        self.assertIn("record the reviewer as unavailable", reviewers)
        self.assertIn("name the missing skill in the coverage limits", reviewers)

    def test_a_timeline_that_was_not_read_makes_the_run_partial(self):
        # An issue linked only in the sidebar is then unknown, so "no linked issue" is not established.
        self.assertTrue(
            states(step(2), r"\btimeline\b[^.]*\b(cannot be|not) read\b", r"`partial`"),
            "step 2 makes an unread timeline a deviation only, so the posted review does not name it",
        )
        complete = re.search(r"- `complete`: (.*?) - `partial`: ", step(8)).group(1)
        self.assertRegex(complete, r"\btimeline was read\b")

    def test_a_scope_agent_whose_additions_were_lost_makes_the_run_partial(self):
        picks = re.search(r" 2\. (Make the scope agent's worktree.*?) 3\. ", step(4)).group(1)
        for case, parts in {
            "the scope agent fails": (r"\bscope agent that fails\b",),
            "one entry is rejected": (r"rejected_additions", r"keep every valid assignment"),
            "the script refuses the additions file": (r"\brefuses the additions file\b", r"\bwithout the file\b"),
        }.items():
            with self.subTest(case=case):
                self.assertTrue(states(picks, *parts, r"`partial`"))
        complete = re.search(r"- `complete`: (.*?) - `partial`: ", step(8)).group(1)
        self.assertRegex(complete, r"\bscope agent\b[^.]*\badditions\b")

    def test_a_found_review_that_lacks_a_finding_makes_the_run_partial(self):
        # The run posts nothing beside an earlier review, so a finding that review lacks never reaches the pull request.
        found = step(9).split("2. Check the head", 1)[0]
        self.assertTrue(
            states(found, r"\bpostable set is not empty\b", r"`partial`", r"\beach finding\b", r"\breason\b"),
            "a run that finds an earlier review reports `complete` for findings that nobody posted",
        )

    def test_the_attestation_gives_the_reasons_a_review_is_partial(self):
        self.assertTrue(
            states(step(9), r"\bdeviations\b", r"\breason\b", r"`partial`"),
            "the posted review hides that it is partial",
        )

    def test_a_reply_that_was_not_posted_makes_the_run_partial(self):
        # review-post posts its replies after the review, so a posted review does not mean every finding was published.
        self.assertTrue(
            states(f"{step(9)} {step(10)}", r"\brepl(y|ies)\b", r"\b(fail\w*|not posted|never posted|stop\w*)\b",
                   r"`partial`"),
            "a run is `complete` although a finding's reply never reached the pull request",
        )

    def test_a_found_review_with_a_reply_that_was_not_posted_makes_the_run_partial(self):
        # The run that hit the failure may have ended before it told anyone, and its review cannot record it.
        found = step(9).split("2. Check the head", 1)[0]
        self.assertIn("review.comments_error", found)
        self.assertTrue(states(found, r"`unposted_replies`", r"`partial`", r"\breasons?\b"),
                        "a later run reports `complete` for a review whose reply never reached the pull request")
        self.assertTrue(states(found, r"`unposted_replies`", r"\bposts? no(ne| missing reply)\b"))

    def test_a_found_review_is_judged_against_what_this_request_left_out(self):
        # A review narrowed with `only` was whole for its request, so only its Deviations are gaps (#446).
        found = step(9).split("2. Check the head", 1)[0]
        self.assertIn("--reviewers <kept dimensions>`, with the `dimension` of each `reviewers` entry", found)
        self.assertTrue(states(found, r"\bLeft out by request\b", r"\bnot (a gap|gaps)\b|\bonly\b[^.]*\bDeviations\b"),
                        "a reused review narrowed by the same request is `partial` for the reviewers it asked to leave out")

    def test_a_narrowed_request_passes_the_reviewers_it_kept(self):
        # The scope agent may add a different reviewer on each try, so what `only` left out changes between tries;
        # the reviewers it kept do not, and that list is never empty at this step.
        found = step(9).split("2. Check the head", 1)[0]
        self.assertNotIn("--left-out <excluded dimensions>", found,
                         "a retry whose scope agent adds fewer reviewers misses its own review and posts twice")
        self.assertRegex(found, r"`--reviewers <[^>]+>`[^.]*`dimension` of each `reviewers` entry from step 4")

    def test_a_comments_error_keeps_the_review(self):
        found = step(9).split("2. Check the head", 1)[0]
        self.assertLess(found.index("found: true"), found.index("review.comments_error"))
        self.assertTrue(states(found, r"\bcomments\b[^.]*\bfails\b", r"\bkeep\b[^.]*\breview\b", r"`partial`"),
                        "a failed read of the comments stops the run, or loses the review it found")

    def test_a_failure_after_the_post_keeps_what_identifies_the_review(self):
        self.assertTrue(
            states(step(10), r"\bfail\w*\b", r"\bafter the post\b", r"\bURL\b", r"\b(still|never)\b"),
            "a failed run report can lose the posted review's URL",
        )

    def test_the_spec_reviewer_accepts_a_stacks_closing_lines_on_its_bottom_pr(self):
        # The reviewer sees only its brief, so the rule has to be in the assignment that is pasted into it (#581).
        spec = assignment("spec")
        self.assertTrue(states(spec, r"\bbottom pull request\b", r"\bdefault branch\b", r"\bnot a defect\b"),
                        "the spec reviewer reports the stack's closing lines as closing issues the change does not fix")
        self.assertRegex(spec, r"(?<=\. )Do not report that issue's work as missing\b[^.]*\bdo not ask to move its closing line\b")
        self.assertRegex(spec, r"(?<=\. )Report a closing line for work that no pull request in the stack contains\.",
                         "a closing line for work that is nowhere in the stack goes unreported")

    def test_the_spec_reviewer_accepts_a_parent_spec_the_stack_delivers_together(self):
        self.assertRegex(assignment("spec"), r"\bparent spec\b[^.]*\bdeliver together\b")

    def test_the_spec_reviewer_reports_a_missing_note(self):
        # A stack built by hand can merge from the bottom, where the same closing lines do close issues early.
        self.assertRegex(assignment("spec"), r"(?<=\. )Report a missing note\b[^.]*\bmerges from its top\b")

    def test_the_spec_reviewer_checks_the_work_the_note_names(self):
        # The author writes the note, so it shows where to look and proves nothing.
        self.assertRegex(assignment("spec"), r"\bnote\b[^.]*\bonly to find the work\b[^.]*\bconfirm\b[^.]*"
                                             r"\bin the stack\b[^.]*\bchanges contain\b")

    def test_every_value_the_spec_assignment_needs_is_filled_in(self):
        fill = next(line for line in reference("reviewers.md").splitlines() if line.startswith("Each assignment names"))
        for value in sorted(set(re.findall(r"<[a-z][a-zA-Z ]*>", assignment("spec")))):
            with self.subTest(value=value):
                self.assertIn(f"`{value}`", fill)
        self.assertRegex(fill, r"Leave `<stack number>`")

    def test_step_8_defines_all_three_statuses(self):
        # A run that stopped before any reviewer completed is neither `complete` nor `partial`, which needs one.
        self.assertIn("`complete`:", step(8))
        self.assertIn("`partial`:", step(8))
        self.assertTrue(states(step(8), r"`not reviewed`:", r"\bstopped before any reviewer completed\b", r"\breason\b"),
                        "a run that stopped before any review has no status, so a caller can take it for `partial`")

    def test_every_stop_before_a_reviewer_completed_is_not_reviewed(self):
        intro = re.sub(r"\s+", " ", SKILL.split("## Invocation", 1)[0].replace("**", ""))
        self.assertTrue(states(intro, r"\bstop\b", r"\bbefore any reviewer completed\b", r"`not reviewed`"),
                        "a stop in step 2 or 3 reports no status")
        self.assertTrue(states(step(1), r"\bno review was run\b", r"`not reviewed`"))
        self.assertTrue(states(step(4), r"`only_not_picked`", r"`not reviewed`"))
        self.assertTrue(states(step(5), r"\bno reviewer completed\b", r"`not reviewed`"))

    def test_the_report_gives_all_three_statuses(self):
        for text in (step(10), reference("report.md")):
            self.assertRegex(text, r"`complete`, `partial`, or `not reviewed`")


class ReferencedIssueTest(unittest.TestCase):
    """implement-tickets opens every ticket's pull request with `Refs #N`, so its review once checked no ticket (#599)."""

    def test_linked_and_referenced_issues_are_checked_together(self):
        self.assertIn("Combine the linked and referenced issues", step(2))
        self.assertIn("mark it linked if it appears in both", step(2))

    def test_cross_repository_issue_requires_public_visibility(self):
        rule = step(2)
        self.assertLess(rule.index("Only an exact `true`"), rule.index("Read each eligible issue"))
        self.assertIn("A cross-repository spec issue could not be checked.", rule)
        self.assertIn("Use the same public deviation", rule)

    def test_a_referenced_pull_request_is_not_a_spec(self):
        self.assertTrue(states(step(2), r"`pull_request`", r"\bdrop\b"))

    def test_a_reference_is_read_from_the_repository_it_names(self):
        # `<owner>/<repo>` is the pull request's own repository, where the same number can be a pull request.
        rule = next(line for line in SKILL.splitlines() if line.startswith("- the **spec issues**"))
        self.assertNotIn("repos/<owner>/<repo>/issues/<n>", rule)
        self.assertRegex(rule, r"the repository that the reference names")

    def test_an_issue_on_another_host_is_never_read(self):
        # Anyone can write the body, and gh sends GH_ENTERPRISE_TOKEN to a host it does not know.
        rule = next(line for line in SKILL.splitlines() if line.startswith("- the **spec issues**"))
        self.assertEqual(set(re.findall(r"--hostname (<[^>]*>)", rule)), {"<host>"})
        self.assertRegex(rule, r"on a closing line or a `Refs` line[^.]*\banother host\b[^.]*\bnever a spec issue\b")
        self.assertTrue(states(rule, r"\bnever read it\b", r"\bnor pass it to a reviewer\b", r"\bdeviation\b", r"`partial`"))
        self.assertRegex(step(8), r"- `complete`: [^.]*\bno issue was left out because it is on another host\b")

    def test_an_issue_on_another_host_is_not_reported_as_no_issue(self):
        item = re.search(r"- the spec checked: (.*?)(?= - the )", step(9))
        for text in (item.group(1), reference("report.md"), reference("reviewers.md"), step(5)):
            with self.subTest(text=text[:40]):
                self.assertRegex(text, r"\bonly issues on another host\b")

    def test_the_reviewer_is_told_which_issues_are_only_referenced(self):
        fill = next(line for line in reference("reviewers.md").splitlines() if line.startswith("Each assignment names"))
        for text in (fill, reference("reviewer-brief.md")):
            with self.subTest(text=text[:40]):
                self.assertIn("(referenced, not closed)", text)
                self.assertIn('"none"', text)

    def test_an_unmet_criterion_of_a_referenced_issue_is_a_finding_only_when_claimed(self):
        spec = assignment("spec")
        self.assertRegex(spec, r"(?<=\. )Report an unmet criterion of a referenced issue as a finding only when "
                               r"the pull request claims to deliver it\b")
        self.assertRegex(spec, r"(?<=\. )List each other unmet criterion in `limits` as not covered\b")
        self.assertRegex(spec, r"A `Refs` line alone claims nothing\.")

    def test_wrong_behaviour_is_a_finding_whatever_the_pull_request_claims(self):
        self.assertTrue(states(assignment("spec"), r"\bAlways report\b", r"\bwrong\b", r"\bcontradicts\b"))

    def test_an_unclaimed_criterion_does_not_make_the_run_partial(self):
        # It is the pull request's scope, not a gap in the review.
        self.assertTrue(states(assignment("spec"), r"\bnot covered\b", r"\bspec` area\b[^.]*`full`"))

    def test_only_a_pull_request_with_no_issue_at_all_has_no_spec(self):
        for text in (step(5), step(8), reference("report.md"), reference("reviewers.md")):
            with self.subTest(text=text[:40]):
                self.assertIn("no linked or referenced issue", text)

    def test_the_handoff_says_which_issues_the_spec_reviewer_checked(self):
        # The run report said that no spec was checked, but the posted review did not (#599).
        item = re.search(r"- the spec checked: (.*?)(?= - the )", step(9))
        self.assertIsNotNone(item, "the posted review can hide that nobody checked the ticket")
        for text in ("each issue the `spec` reviewer or its gap reviewer named in `reviewed`", "`none`", "failed",
                     "left out by `only`", "no linked or referenced issue", "no spec issue could be read",
                     "named no spec issue"):
            with self.subTest(text=text):
                self.assertIn(text, item.group(1))

    def test_the_report_counts_the_issues_the_gap_reviewer_checked(self):
        self.assertIn("the issues the `spec` reviewer or its gap reviewer checked", reference("report.md"))

    def test_the_spec_reviewer_names_the_issues_it_checked(self):
        self.assertRegex(assignment("spec"), r"(?<=\. )In `reviewed`, name each issue you read and checked the change against")
        self.assertTrue(states(step(5), r"\bspec issue\b", r"\bneither the `spec` reviewer nor its gap reviewer names\b",
                               r"`part`"))


class StackRuleTest(unittest.TestCase):
    """The stack rule covers every pull request, not only a stack that merges from its top (#599)."""

    def test_a_pull_request_in_no_stack_skips_the_rule_without_a_limit(self):
        self.assertTrue(states(assignment("spec"), r"`stack` is null", r"\bskip\b", r"\bno limit\b"))

    def test_the_merge_order_comes_from_the_description(self):
        self.assertRegex(assignment("spec"), r"(?<=\. )Take the merge order only from the pull request's description")

    def test_a_stack_that_merges_from_the_bottom_can_move_a_closing_line(self):
        self.assertTrue(states(assignment("spec"), r"\bfrom the bottom\b", r"\bbase\b", r"\bdefault branch\b"))
        self.assertTrue(states(assignment("spec"), r"\bearly\b", r"\bsuggest moving it to the pull request that contains the work\b"))

    def test_the_bottom_pull_request_is_the_only_closer_until_it_merges(self):
        self.assertRegex(assignment("spec"), r"(?<=\. )Until the bottom pull request merges, it is the only one in the stack that can close issues")

    def test_a_missing_note_carries_a_trigger_a_verifier_can_check(self):
        # The verifier sees the finding and not this rule.
        self.assertRegex(assignment("spec"), r"(?<=\. )Give the early closing as that finding's trigger: merging the bottom pull request alone closes ")

    def test_a_missing_note_trigger_says_only_what_the_description_leaves_out(self):
        # A description that gives the merge order but not the pull request does warn of part of it.
        self.assertNotIn("nothing in the description warns of it", assignment("spec"))
        self.assertRegex(assignment("spec"), r"(?<=\. )End the trigger with what the description leaves out: "
                                             r"[^.]*\bpull request that contains\b[^.]*\bmerge order\b[^.]*\bboth\b")


if __name__ == "__main__":
    unittest.main()
