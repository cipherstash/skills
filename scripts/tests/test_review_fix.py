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

    def test_holds_none_of_the_gates_it_had(self):
        # The waits the permission-waits audit found: asking before the checkout, a stop that asks for findings
        # or a check command, and committing on the user's go-ahead.
        for gate in (r"\bask (before|the user|for)", r"stop and ask", r"on approval", r"go-ahead", r"until approved",
                     r"when the user asks"):
            with self.subTest(gate=gate):
                self.assertIsNone(re.search(gate, self.skill, re.I))

    def test_checks_out_the_pull_request_itself(self):
        self.assertIn("gh pr checkout", self.skill)

    def test_never_commits_or_pushes_and_names_authoring_pull_requests_next(self):
        self.assertIn("never commits or pushes", self.skill)
        self.assertIn("authoring-pull-requests", self.skill)
        for action in (r"commit them by path", r"push only when", r"git commit", r"git push"):
            with self.subTest(action=action):
                self.assertIsNone(re.search(action, self.skill, re.I))

    def test_stops_and_never_stashes_resets_or_switches_over_work(self):
        self.assertRegex(self.skill, r"(?i)never stash, reset, or switch branches")
        self.assertNotRegex(self.skill, r"(?i)\bgit (stash|reset)\b")

    def test_stops_on_uncommitted_changes_on_every_run(self):
        # The clean-tree stop guards every run, not only the branch switch: on the PR head already, or with
        # findings not about a PR, dirty files would otherwise reach authoring-pull-requests' commit.
        inputs = self.skill[self.skill.index("## Inputs"):self.skill.index("## Steps")]
        stop = re.search(r"Every run starts on a clean tree[^.]*\.", inputs)
        self.assertIsNotNone(stop, "an unconditional clean-tree check in Inputs")
        self.assertLess(stop.start(), inputs.index("Findings about a pull request"))
        self.assertNotRegex(inputs, r"(?i)otherwise, with uncommitted changes")

    def test_says_which_handoff_file_shape_it_reads(self):
        self.assertIn("handoff file", self.skill)
        self.assertIn("JSON array", self.skill)

    def test_points_to_review_resolve_for_the_threads_its_fixes_address(self):
        self.assertIn("review-resolve", self.skill)
        self.assertNotIn("changes nothing until approved", self.skill)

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
