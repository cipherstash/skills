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

    def test_an_exit_1_with_no_json_is_a_stop_in_the_resolve_step(self):
        # The script exits 1 with empty stdout when it cannot read the head (F3 on PR #209).
        skill = flat((RESOLVE / "SKILL.md").read_text(encoding="utf-8"))
        step3 = skill[skill.index("3. **Resolve.**"):skill.index("4. **Reply")]
        self.assertRegex(step3, r"(?i)empty stdout|nothing on stdout")

    def test_review_audit_reports_the_full_head_sha(self):
        # resolve_threads.py compares the report's head with the PR's (F2 on PR #209).
        audit = flat((AUDIT / "SKILL.md").read_text(encoding="utf-8"))
        self.assertRegex(audit, r"full `(pr\.)?headRefOid`|full sha")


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
