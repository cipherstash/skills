"""Tests that Claude Code's plugin validator gates pull requests in .github/workflows/validate.yml.

ADR 0012 decides this content check: a pinned Claude Code runs `claude plugin validate --strict` on the marketplace
root and on plugins/company-skills. Spec #181, seam 3, asks that the check is proven in place by a test of the
workflow: it runs on `pull_request`, pins its version, has no `continue-on-error` or exit-status escape, and has no
path filter. Each step fails unless the validator exits 0 and prints its JSON report, so a run that starts a Claude
session and prints prose fails.
"""

import re
import unittest

import yaml

import language_drift


REPO = language_drift.REPO
WORKFLOW = yaml.safe_load((REPO / ".github/workflows/validate.yml").read_text())
JOB = "validate"
STEPS = WORKFLOW["jobs"][JOB]["steps"]
# The first Claude Code release whose validator the spec accepts.
MINIMUM_VERSION = (2, 1, 259)
INSTALL = re.compile(r"npm (?:install|i) (?:-g|--global) @anthropic-ai/claude-code@(\S+)$")
# Each validator target, with the manifest type its report must name.
TARGETS = {".": "marketplace", "plugins/company-skills": "plugin"}


def lines_of(step):
    return list(language_drift.shell_lines(step.get("run") or ""))


def install_steps():
    return [(index, match) for index, step in enumerate(STEPS) for line in lines_of(step) if (match := INSTALL.match(line))]


def validator_step(target):
    """Return (index, step) of the one step that runs the validator on target."""
    command = re.compile(rf"claude plugin validate {re.escape(target)}(?:\s|$)")
    matches = [(index, step) for index, step in enumerate(STEPS) if any(command.match(line) for line in lines_of(step))]
    if len(matches) != 1:
        raise AssertionError(f"want one step that runs the validator on {target}, found {len(matches)}")
    return matches[0]


class ClaudeValidatorWorkflowTests(unittest.TestCase):
    def test_runs_on_every_pull_request(self):
        self.assertEqual(language_drift.trigger_problems(WORKFLOW, JOB), [])

    def test_no_check_may_fail_without_failing_the_job(self):
        # Only this check's steps, under the job and workflow settings they run with. The job's other steps belong to
        # other checks.
        steps = [STEPS[index] for index, _ in install_steps()] + [validator_step(target)[1] for target in TARGETS]
        workflow = {**WORKFLOW, "jobs": {JOB: {**WORKFLOW["jobs"][JOB], "steps": steps}}}
        self.assertEqual(language_drift.exit_problems(workflow, JOB), [])

    def test_installs_one_exact_claude_code_at_or_after_the_minimum(self):
        installs = install_steps()
        self.assertEqual(len(installs), 1, "want one step that installs Claude Code")
        version = installs[0][1].group(1)
        self.assertRegex(version, r"^\d+\.\d+\.\d+$", "Claude Code must be pinned to an exact version")
        self.assertGreaterEqual(tuple(int(part) for part in version.split(".")), MINIMUM_VERSION)

    def test_validates_the_marketplace_and_the_plugin_after_the_install(self):
        install = install_steps()[0][0]
        for target in TARGETS:
            with self.subTest(target=target):
                index, _ = validator_step(target)
                self.assertGreater(index, install, f"the validator runs on {target} before Claude Code is installed")

    def test_runs_the_validator_in_strict_mode_with_json_output(self):
        for target in TARGETS:
            with self.subTest(target=target):
                _, step = validator_step(target)
                command = next(line for line in lines_of(step) if line.startswith("claude plugin validate"))
                words = command.split()
                self.assertIn("--strict", words)
                self.assertIn("--json", words)

    def test_fails_unless_the_output_parses_as_the_report_for_its_target(self):
        # jq -e exits non-zero when its input is not JSON, such as a session's prose, or when the filter is false.
        for target, manifest_type in TARGETS.items():
            with self.subTest(target=target):
                _, step = validator_step(target)
                lines = lines_of(step)
                self.assertIn("set -o pipefail", lines, "the validator's exit status must survive the pipe to tee")
                command = next(line for line in lines if line.startswith("claude plugin validate"))
                report = re.search(r"\| tee (\S+)$", command)
                self.assertIsNotNone(report, "the validator's report must be saved to a file and shown in the log")
                checks = [line for line in lines if line.startswith("jq -e ") and line.endswith(report.group(1))]
                self.assertEqual(len(checks), 1, "want one jq -e check of the saved report")
                for condition in (
                    '.success == true',
                    '.strict == true',
                    f'.manifest.type == "{manifest_type}"',
                    '(.manifest.errors | type == "array")',
                    '(.manifest.warnings | type == "array")',
                ):
                    self.assertIn(condition, checks[0])

    def test_gives_the_validator_no_secret(self):
        # The validator needs no credentials, so pull requests from forks run it the same way.
        # The steps also inherit the workflow's and the job's env, so those are checked with them.
        steps = [STEPS[index] for index, _ in install_steps()] + [validator_step(target)[1] for target in TARGETS]
        inherited = {"workflow env": WORKFLOW.get("env"), "job env": WORKFLOW["jobs"][JOB].get("env")}
        for name, part in [*((f"step {index}", step) for index, step in enumerate(steps)), *inherited.items()]:
            with self.subTest(part=name):
                text = yaml.safe_dump(part)
                self.assertNotIn("secrets.", text)
                self.assertNotIn("ANTHROPIC", text)


if __name__ == "__main__":
    unittest.main()
