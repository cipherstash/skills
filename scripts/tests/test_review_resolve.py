"""Tests that review-audit only reads and reports, and review-resolve resolves (ticket #52, spec #188).

ADR 0013 gives each skill one outcome. review-audit's is a report, so it holds no command that changes a pull
request. review-resolve's is resolved threads, so it exists, has a run with nobody present, and is the skill
other skills name for resolving.
"""

from pathlib import Path
import re
import unittest


REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "plugins" / "company-skills" / "skills"
AUDIT = SKILLS / "review-audit"
RESOLVE = SKILLS / "review-resolve"

# Commands that change a pull request: resolving a thread, replying, commenting, or reviewing.
PR_WRITES = (
    r"resolveReviewThread",
    r"ccr/comments/[^ ]*/resolve",
    r"/replies\b",
    r"-X\s+POST",
    r"gh pr (comment|review|edit|merge|close)",
)


def flat(text):
    return re.sub(r"\s+", " ", text)


class ReviewAuditIsReadOnlyTest(unittest.TestCase):
    def setUp(self):
        self.skill = (AUDIT / "SKILL.md").read_text(encoding="utf-8")

    def test_holds_no_command_that_changes_the_pull_request(self):
        for pattern in PR_WRITES:
            with self.subTest(pattern=pattern):
                self.assertIsNone(re.search(pattern, self.skill))

    def test_its_report_names_review_resolve_and_review_fix_as_next_steps(self):
        self.assertIn("review-resolve", self.skill)
        self.assertIn("review-fix", self.skill)

    def test_holds_none_of_the_gates_it_had(self):
        # The waits the permission-waits audit found: a stop that asks for the PR, a question for a clone's path,
        # and resolving or replying on the user's go-ahead.
        for gate in (r"stop and ask", r"ask for a local clone", r"go-ahead", r"on approval", r"user approved"):
            with self.subTest(gate=gate):
                self.assertIsNone(re.search(gate, flat(self.skill), re.I))


class ReviewResolveTest(unittest.TestCase):
    def test_the_skill_ships_its_script_and_behaviour_cases(self):
        skill = (RESOLVE / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill.startswith("---\nname: review-resolve\n"))
        self.assertIn("scripts/resolve_threads.py", skill)
        self.assertIn("review-audit", skill)
        self.assertTrue((RESOLVE / "scripts" / "resolve_threads.py").is_file())
        self.assertTrue((RESOLVE / "tests" / "test_resolve_threads.py").is_file())

    def test_behaviour_cases_include_a_run_with_nobody_present(self):
        cases = flat((RESOLVE / "tests" / "prompts.md").read_text(encoding="utf-8"))
        self.assertIn("nobody present", cases)
        self.assertNotRegex(cases, r"(?i)waits? for|asks? (the user|for)")

    def test_every_script_run_passes_the_reports_head_and_api(self):
        # The thread ids only work on the API that produced them (F1 on PR #209).
        skill = (RESOLVE / "SKILL.md").read_text(encoding="utf-8")
        runs = re.findall(r"`python3 [^`]*resolve_threads\.py[^`]*`", skill)
        self.assertEqual(len(runs), 2, runs)
        for run in runs:
            with self.subTest(run=run):
                self.assertIn("--head", run)
                self.assertIn("--api", run)

    def test_every_script_run_passes_the_audits_fetch_time(self):
        # Ticket #384: a reply posted after the audit read a thread keeps the thread open.
        skill = (RESOLVE / "SKILL.md").read_text(encoding="utf-8")
        runs = re.findall(r"`python3 [^`]*resolve_threads\.py[^`]*`", skill)
        for run in runs:
            with self.subTest(run=run):
                self.assertIn("--since <report's fetched at>", run)
        flat_skill = flat(skill)
        self.assertIn("**Left open, new reply**", flat_skill)
        self.assertIn("`new_reply`", flat_skill)

    def test_an_exit_1_with_no_json_is_a_stop_in_the_resolve_step(self):
        # The script exits 1 with empty stdout when it cannot read the head (F3 on PR #209).
        skill = flat((RESOLVE / "SKILL.md").read_text(encoding="utf-8"))
        step3 = skill[skill.index("3. **Resolve.**"):skill.index("4. **Reply")]
        self.assertRegex(step3, r"(?i)empty stdout|nothing on stdout")

    def test_steps_1_and_3_say_what_exit_2_means(self):
        # The script exits 2 on bad usage; an unattended run needs a rule for it.
        skill = flat((RESOLVE / "SKILL.md").read_text(encoding="utf-8"))
        step1 = skill[skill.index("1. **A current report.**"):skill.index("2. **Pick the threads.**")]
        step3 = skill[skill.index("3. **Resolve.**"):skill.index("4. **Reply")]
        for step in (step1, step3):
            with self.subTest(step=step[:25]):
                self.assertRegex(step, r"Exit 2|- 2:")

    def test_a_refuted_entry_with_no_thread_gets_no_reply(self):
        skill = flat((RESOLVE / "SKILL.md").read_text(encoding="utf-8"))
        step4 = skill[skill.index("4. **Reply"):skill.index("5. **Report.**")]
        self.assertRegex(step4, r"(?i)no thread")
        # The report's sections live in review-audit's references/sections.md, which its step 5 names.
        audit = flat((AUDIT / "references" / "sections.md").read_text(encoding="utf-8"))
        refuted = audit[audit.index("- **Refuted**"):audit.index("## Next steps")]
        self.assertRegex(refuted, r"(?i)no thread")

    def test_the_reply_posts_a_body_file_with_method_post_first(self):
        # README's ask rule matches `gh api --method POST ...`, and a file keeps the evidence out of the shell.
        skill = (RESOLVE / "SKILL.md").read_text(encoding="utf-8")
        replies = re.findall(r"`gh api [^`]*/replies[^`]*`", skill)
        self.assertEqual(len(replies), 1, replies)
        self.assertTrue(replies[0].startswith("`gh api --method POST repos/"), replies[0])
        self.assertIn("-F body=@", replies[0])

    def test_a_refuted_thread_gets_one_reply_until_someone_else_comments(self):
        # Ticket #386 (#347): an audit words its evidence differently each round, so a text match cannot stop
        # a repeat reply. A marker with the entry's stable id does, and a newer comment from anyone else lets
        # the next reply through.
        skill = flat((RESOLVE / "SKILL.md").read_text(encoding="utf-8"))
        step4 = skill[skill.index("4. **Reply"):skill.index("5. **Report.**")]
        self.assertIn("<!-- review-resolve:refuted <entry id> -->", step4)
        self.assertIn("gh api user --jq .login", step4)
        self.assertIn("in_reply_to_id", step4)
        self.assertIn("newer than", step4)
        report = skill[skill.index("5. **Report.**"):]
        self.assertIn("already replied", report)

    def test_public_refutation_replies_use_fixed_wording_and_checked_citations(self):
        skill = flat((RESOLVE / "SKILL.md").read_text(encoding="utf-8"))
        replies = skill[skill.index("4. **Reply"):skill.index("5. **Report.**")]
        self.assertIn("The audit refuted this finding.", replies)
        self.assertIn("No verified citation is available.", replies)
        self.assertNotIn("in the audit's words", replies)

    def test_readme_has_ask_rules_for_resolving(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        self.assertIn("Bash(python3 *resolve_threads.py*)", readme)

    def test_review_skill_hints_name_the_handoff_file(self):
        for name in ("review-audit", "review-cross-check", "review-post", "review-resolve"):
            with self.subTest(skill=name):
                skill = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn('argument-hint: "<PR number or URL> [handoff file path]"', skill)

    def test_the_graphql_refusal_match_and_url_pattern_match_across_scripts(self):
        # The three scripts are self-contained copies; a change to one must reach the others.
        scripts = [AUDIT / "scripts" / "pr_feedback.py", SKILLS / "review-cross-check" / "scripts" / "pr_feedback.py",
                   RESOLVE / "scripts" / "resolve_threads.py"]
        for name in ("URL_RE", "GRAPHQL_REFUSED"):
            lines = {re.search(rf"^{name} = .*$", p.read_text(encoding="utf-8"), re.M)[0] for p in scripts}
            with self.subTest(name=name):
                self.assertEqual(len(lines), 1, lines)

    def test_review_audit_reports_the_full_head_sha(self):
        # resolve_threads.py compares the report's head with the PR's (F2 on PR #209).
        audit = flat((AUDIT / "references" / "sections.md").read_text(encoding="utf-8"))
        self.assertRegex(audit, r"full `(pr\.)?headRefOid`|full sha")


class ReviewAuditFindingRecordTest(unittest.TestCase):
    """Ticket #384: a caller gets the audited head, stable ids, source links, provenance, scope, evidence and
    every thread for each distinct claim."""

    def setUp(self):
        self.skill = flat((AUDIT / "SKILL.md").read_text(encoding="utf-8"))
        self.collate = flat((AUDIT / "references" / "collate.md").read_text(encoding="utf-8"))
        self.sections = flat((AUDIT / "references" / "sections.md").read_text(encoding="utf-8"))
        self.brief = flat((AUDIT / "references" / "verify-brief.md").read_text(encoding="utf-8"))

    def test_ids_are_stable_across_runs(self):
        self.assertNotIn("(F1, F2, …)", self.collate)
        self.assertIn("reuse the prior id", self.collate)
        self.assertIn("Never key by position", self.collate)
        self.assertIn("URL fragment", self.collate)

    def test_permissions_are_read_when_the_request_asks_for_provenance(self):
        self.assertIn("--permissions", self.skill)
        self.assertIn("**Unverified authors**", self.sections)

    def test_every_entry_carries_its_scope(self):
        self.assertIn("`pre-existing`", self.brief)
        self.assertIn("`change`", self.brief)
        self.assertIn("scope", self.sections)

    def test_the_report_opens_with_the_fetch_time(self):
        self.assertIn("`fetchedAt`", self.sections)


class ReviewAuditAgentBudgetTest(unittest.TestCase):
    def test_keeps_its_verify_delegates_within_an_agent_limit_the_request_names(self):
        # Ticket #386: a fix loop's budget covers the agents the skills it runs start, the audit's included.
        skill = flat((AUDIT / "SKILL.md").read_text(encoding="utf-8"))
        verify = skill[skill.index("4. **Verify.**"):skill.index("5. **Report.**")]
        self.assertIn("agent limit", verify)
        self.assertIn("never more than that many", verify)


class OtherSkillsNameReviewResolveForResolvingTest(unittest.TestCase):
    def test_no_skill_names_review_audit_as_the_one_that_resolves(self):
        offenders = []
        for path in sorted(SKILLS.glob("*/SKILL.md")) + sorted(SKILLS.glob("*/tests/prompts.md")):
            if path.is_relative_to(AUDIT) or path.is_relative_to(RESOLVE):
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if "review-audit" in line and re.search(r"(?i)\bresolv(e|es|ing)\b", line) and "review-resolve" not in line:
                    offenders.append(f"{path.relative_to(REPO)}:{number}")
        self.assertEqual(offenders, [])


class ReadmeTest(unittest.TestCase):
    def setUp(self):
        text = (REPO / "README.md").read_text(encoding="utf-8")
        self.rows = {m[1]: m[2] for m in re.finditer(r"^\| `([a-z-]+)` \| (.+?) \|", text, re.M)}

    def test_lists_review_resolve(self):
        self.assertIn("review-resolve", self.rows)

    def test_describes_review_audit_as_read_only(self):
        self.assertIn("read-only", self.rows["review-audit"].lower())


if __name__ == "__main__":
    unittest.main()
