"""Tests that the version bump content check is in place in .github/workflows/validate.yml (ADR 0012).

scripts/tests/test_check_version_bump.py tests what the command decides. These tests check that CI runs it on every
pull request, against the pull request's base, and that a failure fails the `validate` job.
"""

from pathlib import Path
import re
import unittest

import yaml


REPO = Path(__file__).resolve().parents[2]
WORKFLOW = yaml.safe_load((REPO / ".github/workflows/validate.yml").read_text())
# PyYAML reads the bare key `on` as the boolean true.
TRIGGERS = WORKFLOW.get("on", WORKFLOW.get(True))
JOB = WORKFLOW["jobs"]["validate"]
STEPS = JOB["steps"]
COMMAND = 'python3 scripts/check_version_bump.py "$BASE"'
# Ways a shell step can carry on after a failing command.
ESCAPES = re.compile(r"\|\|\s*(true|:|exit 0)\b|\bset \+e\b|;\s*true\s*$", re.MULTILINE)


def version_bump_step():
    matches = [step for step in STEPS if COMMAND in step.get("run", "")]
    if len(matches) != 1:
        raise AssertionError(f"want one validate step that runs {COMMAND}, found {len(matches)}")
    return matches[0]


class VersionBumpWorkflowTests(unittest.TestCase):
    def test_runs_on_every_pull_request_with_no_path_or_branch_filter(self):
        self.assertIn("pull_request", TRIGGERS)
        for key in ("paths", "paths-ignore", "branches", "branches-ignore"):
            self.assertNotIn(key, TRIGGERS["pull_request"] or {}, msg=f"pull_request trigger has {key}")

    def test_runs_in_the_validate_job_on_pull_requests(self):
        step = version_bump_step()
        # On a push to main there is no base to compare with, so the step runs only for pull requests.
        self.assertIn("github.event_name == 'pull_request'", step.get("if") or "")
        self.assertNotIn("if", JOB)

    def test_passes_the_pull_requests_base_branch_through_the_environment(self):
        # Through env, not an expression in the script, so a branch name is never run as shell.
        step = version_bump_step()
        self.assertEqual(step.get("env"), {"BASE": "${{ github.base_ref }}"})
        self.assertNotIn("${{", step["run"])

    def test_fetches_the_base_before_running_the_command(self):
        run = version_bump_step()["run"]
        fetch = 'git fetch --no-tags origin "+refs/heads/$BASE:refs/remotes/origin/$BASE"'
        self.assertIn(fetch, run)
        self.assertLess(run.index(fetch), run.index(COMMAND))

    def test_checks_out_the_history_the_comparison_needs(self):
        # The command diffs from the merge base of the base and the pull request, so it needs their history.
        checkout = [step for step in STEPS if step.get("uses", "").startswith("actions/checkout@")]
        self.assertEqual(len(checkout), 1)
        self.assertEqual(checkout[0].get("with", {}).get("fetch-depth"), 0)
        self.assertLess(STEPS.index(checkout[0]), STEPS.index(version_bump_step()))

    def test_runs_after_every_other_step_so_a_missing_bump_hides_no_other_result(self):
        # A failed step skips the steps after it, so the check runs last.
        self.assertIs(STEPS[-1], version_bump_step())

    def test_does_not_ignore_its_exit_status(self):
        step = version_bump_step()
        self.assertNotIn("continue-on-error", step)
        self.assertNotIn("continue-on-error", JOB)
        self.assertNotIn("shell", step, msg="a custom shell could drop bash's -e")
        self.assertIsNone(ESCAPES.search(step["run"]), msg=step["run"])

    def test_contributing_releases_section_says_ci_enforces_the_bump(self):
        text = (REPO / "CONTRIBUTING.md").read_text(encoding="utf-8")
        releases = text.split("\n## Releases\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("`scripts/check_version_bump.py`", releases)
        self.assertIn("CI fails", releases)


if __name__ == "__main__":
    unittest.main()
