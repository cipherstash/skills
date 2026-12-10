"""Tests that the repository validator gates pull requests in .github/workflows/validate.yml.

scripts/validate.py runs the agent instructions and descriptions content checks (ADR 0012), and prints the total size
of all skill descriptions. These tests check that its step is in place, and that the step writes that total to the job
summary.
"""

from pathlib import Path
import unittest

import yaml

import language_drift


REPO = Path(__file__).resolve().parents[2]
WORKFLOW = yaml.safe_load((REPO / ".github/workflows/validate.yml").read_text())
JOB = WORKFLOW["jobs"]["validate"]


def validator_step():
    steps = [step for step in JOB["steps"] if "scripts/validate.py" in step.get("run", "")]
    if len(steps) != 1:
        raise AssertionError(f"want one step that runs scripts/validate.py, found {len(steps)}")
    return steps[0]


class ValidatorStepTests(unittest.TestCase):
    def test_runs_on_every_pull_request(self):
        self.assertEqual(language_drift.trigger_problems(WORKFLOW, "validate"), [])

    def test_cannot_pass_when_the_validator_fails(self):
        step = validator_step()
        # A failed freshness check must not skip the validator.
        self.assertEqual(step.get("if"), language_drift.NOT_CANCELLED)
        # Only this step: the job's other steps are other checks' to test.
        only = {**WORKFLOW, "jobs": {"validate": {**JOB, "steps": [step]}}}
        self.assertEqual(language_drift.exit_problems(only, "validate"), [])
        # Piped into tee, the step takes the validator's exit status only with pipefail.
        self.assertRegex(step["run"], r"(?m)^set -o pipefail$")

    def test_writes_the_description_total_to_the_job_summary(self):
        run = validator_step()["run"]
        self.assertRegex(run, r'python3 scripts/validate\.py \| tee -a "\$GITHUB_STEP_SUMMARY"')


if __name__ == "__main__":
    unittest.main()
