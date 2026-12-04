"""Tests that the validate workflow keeps typescript-review's seeded-defect fixture working.

Moved from typescript-review's tests/test_fixture.py (cipherstash/skills#287), because they read the validate workflow,
not the skill. The fixture holds planted defects, so CI's TypeScript check suite must never run over it. Its own tests
need Node and pnpm, so the job that runs the skill script tests must set them up.
"""

import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


class TypescriptReviewFixtureWorkflowTest(unittest.TestCase):
    def test_the_fixture_is_excluded_from_the_check_suite(self):
        # The fixture holds planted defects, so CI's TypeScript check suite must never run over it: the job works in
        # typescript-practices' examples package, and no step names this skill's directory.
        workflow = (REPO / ".github" / "workflows" / "validate.yml").read_text(encoding="utf-8")
        job = re.search(r"(?ms)^  typescript-check-suite:\n(.*?)(?=^  [\w-]+:\n|\Z)", workflow)
        self.assertIsNotNone(job, "validate.yml has no typescript-check-suite job")
        self.assertIn("working-directory: plugins/company-skills/skills/typescript-practices/examples", job.group(1))
        self.assertNotIn("typescript-review", job.group(1))
        self.assertNotIn("-r plugins", job.group(1))

    def test_the_skill_test_job_installs_node_and_pnpm(self):
        # typescript-review's fixture tests fail in CI without them, so the job that runs skill script tests must set
        # them up.
        workflow = (REPO / ".github" / "workflows" / "validate.yml").read_text(encoding="utf-8")
        job = re.search(r"(?ms)^  validate:\n(.*?)(?=^  [\w-]+:\n|\Z)", workflow)
        self.assertIsNotNone(job, "validate.yml has no validate job")
        steps = job.group(1).split("- name: Run skill script tests", 1)[0]
        self.assertIn("uses: actions/setup-node@", steps)
        self.assertIn("uses: pnpm/action-setup@", steps)
        self.assertIn("package_json_file: plugins/company-skills/skills/typescript-practices/examples/package.json",
                      steps)


if __name__ == "__main__":
    unittest.main()
