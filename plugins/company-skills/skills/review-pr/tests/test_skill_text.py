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

    def test_the_attestation_names_the_reviewers_that_only_left_out(self):
        # A later run or a caller's resume reads a posted review with no Deviations section as a complete one.
        self.assertTrue(
            states(f"{step(8)} {step(9)}", r"`only`", r"\breviewers?\b", r"\b(left|leaves?|leaving) out\b|\bexclud\w+",
                   r"\bdeviations?\b"),
            "a review narrowed by `only` is posted with nothing that tells it from a whole one",
        )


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
        # The pull request's URL gives `/code-review` the current head, so both tries would review the wrong commit.
        names_the_commit = re.search(r"`/code-review medium [^`]*<head>", assignment("correctness, Claude Code"))
        moved = r"\b(moved|no longer|current head|not the pull request's head)\b"
        handles_the_move = states(assignment("correctness, Claude Code"), moved) or any(
            states(step(n), moved, r"\bcorrectness\b|/code-review") for n in (2, 4, 5))
        self.assertTrue(
            names_the_commit or handles_the_move,
            "the correctness reviewer is sent to the pull request's URL even when its head is not the pinned head",
        )


class SharedBudgetTest(unittest.TestCase):
    """The agents a run starts itself never exceed the number its caller set aside for it."""

    def test_the_cap_counts_cross_check_delegates(self):
        self.assertRegex(settings(), r"`agents <n>`: [^.]*\breviewers, verifiers, and [^.]*cross-check")

    def test_cross_check_is_given_the_cap(self):
        self.assertTrue(
            states(step(7), r"\breview-cross-check\b", r"\bagent limit\b", r"`agents`"),
            "step 7 starts cross-check without telling it how many delegates it may run",
        )

    def test_the_spec_reviewer_starts_no_agents(self):
        # mattpocock-skills:code-review starts one sub-agent for each of its two axes unless it is told not to.
        self.assertTrue(
            states(assignment("spec"), r"\b(no|never|not|without)\b[^.]*\b(sub-?)?agents?\b"),
            "the spec reviewer can start two agents beyond the cap",
        )

    def test_agents_started_beyond_the_cap_are_reported_for_a_skill_as_for_a_command(self):
        # Codex's built-in review is a skill, and Claude Code's is a command.
        for name, text in (("SKILL.md", settings()), ("report.md", reference("report.md"))):
            with self.subTest(file=name):
                self.assertRegex(text, r"\bskill\b[^.]*\bstart(s|ed)? agents of its own\b")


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

    def test_an_unshipped_python_reviewer_does_not_make_the_run_partial(self):
        # Python is outside the v1.0.0 release, so the correctness reviewer covers Python files until python-review ships.
        complete = re.search(r"- `complete`: (.*?) - `partial`: ", step(8)).group(1)
        self.assertRegex(complete, r"`python`[^.]*\bnot (yet )?shipped\b[^.]*\bdoes not count against\b")
        partial = re.search(r"- `partial`: (.*?)(?= Completion:)", step(8)).group(1)
        self.assertNotRegex(partial, r"\bPython\b")
        planned = reference("reviewers.md")
        self.assertRegex(re.sub(r"\s+", " ", planned), r"`python-review` is not yet shipped, because [^`]*? release, so [^`]*?\. That alone does not make the run `partial`")

    def test_a_timeline_that_was_not_read_makes_the_run_partial(self):
        # An issue linked only in the sidebar is then unknown, so "no linked issue" is not established.
        self.assertTrue(
            states(step(2), r"\btimeline\b[^.]*\b(cannot be|not) read\b", r"`partial`"),
            "step 2 makes an unread timeline a deviation only, so the posted review does not name it",
        )
        complete = re.search(r"- `complete`: (.*?) - `partial`: ", step(8)).group(1)
        self.assertRegex(complete, r"\btimeline was read\b")

    def test_a_scope_agent_whose_additions_were_lost_makes_the_run_partial(self):
        # One bad entry makes select_reviewers.py refuse the whole file, so a valid addition beside it never runs.
        picks = re.search(r" 2\. (Make the scope agent's worktree.*?) 3\. ", step(4)).group(1)
        for case, parts in {
            "the scope agent fails": (r"\bscope agent that fails\b",),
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
        self.assertIn("--comments", found)
        self.assertTrue(states(found, r"`unposted_replies`", r"`partial`", r"\breasons?\b"),
                        "a later run reports `complete` for a review whose reply never reached the pull request")
        self.assertTrue(states(found, r"`unposted_replies`", r"\bposts? no(ne| missing reply)\b"))

    def test_a_failure_after_the_post_keeps_what_identifies_the_review(self):
        self.assertTrue(
            states(step(10), r"\bfail\w*\b", r"\bafter the post\b", r"\bURL\b", r"\b(still|never)\b"),
            "a failed run report can lose the posted review's URL",
        )


class BuiltInCommandTest(unittest.TestCase):
    """Issue #545: Claude Code's built-in `/security-review` and `/code-review` read the session's working directory,
    not the worktree the brief names, and `/security-review` diffs against `origin/HEAD`."""

    def test_reviewers_md_says_why_the_built_in_commands_need_an_isolated_agent(self):
        self.assertTrue(
            states(reference("reviewers.md"), r"\bbuilt-in\b", r"\bsession'?s? (own )?working directory\b",
                   r"\bnot\b[^.]*\bworktree\b"),
            "reviewers.md does not say the built-in commands read the session's working directory",
        )

    def test_the_command_agents_start_in_the_hosts_worktree_isolation_at_the_pinned_head(self):
        for reviewer in ("correctness, Claude Code", "security, Claude Code"):
            with self.subTest(reviewer=reviewer):
                text = assignment(reviewer)
                self.assertRegex(text, r"worktree isolation")
                self.assertRegex(text, r"git rev-parse HEAD")
                self.assertNotRegex(text, r"from your worktree at `<head>`")

    def test_security_checks_origin_head_and_names_the_fix_for_a_person(self):
        text = assignment("security, Claude Code")
        self.assertIn("git rev-parse --verify origin/HEAD", text)
        self.assertIn("git remote set-head origin --auto", text)
        self.assertTrue(states(text, r"\bperson\b", r"\b(shared|every worktree|all worktrees)\b"),
                        "the security assignment does not leave the ref change to a person")
        self.assertTrue(states(text, r"\bbefore\b[^.]*`/security-review`|`/security-review`[^.]*\bbefore\b",
                               r"\bfailed assignment\b"),
                        "the security assignment runs the command before its checks")

    def test_a_session_outside_a_clone_leaves_the_command_reviewers_unavailable(self):
        text = step(4) + " " + reference("reviewers.md")
        self.assertTrue(
            states(text, r"\b(not (a|in a) (git repository|clone)|outside (a|the) clone|no clone)\b",
                   r"\bunavailable\b"),
            "a session whose directory is not a clone of the PR's repository still starts the command reviewers",
        )

    def test_a_failure_a_retry_cannot_fix_is_not_retried_and_the_report_says_so(self):
        self.assertTrue(
            states(step(5), r"`origin/HEAD`", r"\bnot (a git repository|started again|retried)\b"),
            "step 5 retries a reviewer that failed on a missing origin/HEAD",
        )
        self.assertTrue(
            states(step(5), r"\bnot started again\b|\bno retry\b", r"\b(report|limits?)\b"),
            "step 5 does not say the skipped retry is reported",
        )

    def test_the_run_removes_what_the_hosts_isolation_leaves(self):
        self.assertTrue(
            states(step(5), r"\bisolat\w*\b", r"\bremove\w*\b", r"\bbranch\b"),
            "step 5 leaves the isolated worktree and its branch in the person's clone",
        )

    def test_the_command_agents_detach_with_hooks_and_lfs_smudge_off(self):
        # Review of #555: a bare `git checkout --detach` runs the clone's hooks, and a relative `core.hooksPath` can
        # name a directory the pull request changes, so its `post-checkout` would run on the reviewer's machine.
        safe = "GIT_LFS_SKIP_SMUDGE=1 git -c core.hooksPath=/dev/null checkout --detach"
        for reviewer in ("correctness, Claude Code", "security, Claude Code"):
            with self.subTest(reviewer=reviewer):
                text = assignment(reviewer)
                self.assertIn(safe, text)
                self.assertNotRegex(text, r"(?<!core\.hooksPath=/dev/null )`?git checkout --detach")
        self.assertIn(safe.replace("<head>", ""), step(5))
        self.assertNotRegex(step(5), r"(?<!core\.hooksPath=/dev/null )git checkout --detach")

    def test_the_branch_guard_uses_the_commit_the_agent_started_at(self):
        # Review of #555: the host may branch an isolated worktree from the remote default branch, not from the
        # session's commit, so a guard on the session's commit never deletes the branch.
        for reviewer in ("correctness, Claude Code", "security, Claude Code"):
            with self.subTest(reviewer=reviewer):
                text = assignment(reviewer)
                self.assertRegex(text, r"before\b[^.]*\bdetach|`git rev-parse HEAD`[^.]*`git branch --show-current`")
                self.assertIn("git branch --show-current", text)
        self.assertNotRegex(step(5), r"record the commit the session's checkout is at")
        self.assertTrue(states(step(5), r"git branch -D", r"\b(reported|start(ed)? (at|commit))\b"),
                        "step 5 does not guard the branch deletion on the commit the agent reported")

    def test_the_rules_name_the_hosts_worktrees_in_the_persons_checkout(self):
        self.assertTrue(states(rules(), r"`\.claude/worktrees/`", r"\bstep 5\b[^.]*\bremoves?\b"),
                        "the rules say only .scratch/ is written in the person's checkout")

    def test_an_isolated_worktree_with_copied_ignored_files_is_left_and_named(self):
        self.assertTrue(states(step(5), r"`\.worktreeinclude`", r"\bignored\b"),
                        "step 5 does not say what happens when remove-clean refuses copied ignored files")
        self.assertTrue(states(step(5), r"`\.worktreeinclude`|\bignored files?\b", r"\b(leave|left)\b[^.]*\b(report|name)"),
                        "step 5 does not say a refused isolated worktree is left in place and named")


if __name__ == "__main__":
    unittest.main()
