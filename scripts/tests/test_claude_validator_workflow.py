"""Tests that Claude Code's plugin validator gates pull requests in .github/workflows/validate.yml.

ADR 0012 decides this content check: a pinned Claude Code runs `claude plugin validate --strict` on the marketplace
root and on plugins/company-skills. Spec #181, seam 3, asks that the check is proven in place by a test of the
workflow: it runs on `pull_request`, pins its version, has no `continue-on-error` or exit-status escape, and has no
path filter. Each step fails unless the validator exits 0 and prints its JSON report, so a run that starts a Claude
session and prints prose fails. Each step also fails on a directory finding, which the validator reports without
failing, because ADR 0012 accepts no baseline.
"""

import json
import re
import shlex
import shutil
import subprocess
import unittest

import yaml

import language_drift


REPO = language_drift.REPO
WORKFLOW = yaml.safe_load((REPO / ".github/workflows/validate.yml").read_text())
JOB = "validate"
STEPS = WORKFLOW["jobs"][JOB]["steps"]
# The first Claude Code release whose validator the spec accepts.
MINIMUM_VERSION = (2, 1, 259)
PACKAGE = "@anthropic-ai/claude-code"
# Any npm install line that names Claude Code, pinned or not. Group 1 is the version written after the package, if any.
INSTALL = re.compile(rf"npm (?:install|i|add)\b.*?(?<![\w./-]){re.escape(PACKAGE)}(?:@(\S+))?(?:\s|$)")
# Each validator target, with the manifest type its report must name.
TARGETS = {".": "marketplace", "plugins/company-skills": "plugin"}


def report_conditions(manifest_type):
    """Return the conditions, joined by `and`, that the jq check of the report for manifest_type must make."""
    return [
        ".success == true",
        ".strict == true",
        f'.manifest.type == "{manifest_type}"',
        '(.manifest.errors | type == "array")',
        '(.manifest.warnings | type == "array")',
        "((.directory // {findings: []}).findings | length == 0)",
    ]


def lines_of(step):
    return list(language_drift.shell_lines(step.get("run") or ""))


def install_steps():
    """Return (index, match) for every line of every step that installs Claude Code with npm."""
    return [(index, match) for index, step in enumerate(STEPS) for line in lines_of(step) if (match := INSTALL.search(line))]


def setup_node_steps():
    return [step for step in STEPS if (step.get("uses") or "").startswith("actions/setup-node@")]


def validator_step(target):
    """Return (index, step) of the one step that runs the validator on target."""
    command = re.compile(rf"claude plugin validate {re.escape(target)}(?:\s|$)")
    matches = [(index, step) for index, step in enumerate(STEPS) if any(command.match(line) for line in lines_of(step))]
    if len(matches) != 1:
        raise AssertionError(f"want one step that runs the validator on {target}, found {len(matches)}")
    return matches[0]


def validator_command(step):
    return next(line for line in lines_of(step) if line.startswith("claude plugin validate"))


def check_steps():
    """Return this check's steps: the Node setup, the Claude Code install, and the validator on each target."""
    installs = sorted({index for index, _ in install_steps()})
    return setup_node_steps() + [STEPS[index] for index in installs] + [validator_step(target)[1] for target in TARGETS]


def report_check(target):
    """Return the jq filter that checks the saved report of the validator on target."""
    _, step = validator_step(target)
    report = re.search(r"\| tee (\S+)$", validator_command(step))
    if report is None:
        raise AssertionError(f"the validator's report on {target} must be saved to a file and shown in the log")
    checks = [line for line in lines_of(step) if line.startswith("jq -e ") and line.endswith(report.group(1))]
    if len(checks) != 1:
        raise AssertionError(f"want one jq -e check of the saved report on {target}, found {len(checks)}")
    words = shlex.split(checks[0])
    if len(words) != 4:
        raise AssertionError(f"want `jq -e '<filter>' <report>`, found {checks[0]}")
    return words[2]


class ClaudeValidatorWorkflowTests(unittest.TestCase):
    def test_runs_on_every_pull_request(self):
        self.assertEqual(language_drift.trigger_problems(WORKFLOW, JOB), [])

    def test_no_check_may_fail_without_failing_the_job(self):
        # Only this check's steps, under the job and workflow settings they run with. The job's other steps belong to
        # other checks.
        workflow = {**WORKFLOW, "jobs": {JOB: {**WORKFLOW["jobs"][JOB], "steps": check_steps()}}}
        self.assertEqual(language_drift.exit_problems(workflow, JOB), [])

    def test_sets_up_node_once(self):
        self.assertEqual(len(setup_node_steps()), 1, "want one actions/setup-node step for Claude Code")

    def test_installs_one_exact_claude_code_at_or_after_the_minimum(self):
        installs = install_steps()
        self.assertEqual(len(installs), 1, "want one npm install of Claude Code, pinned")
        version = installs[0][1].group(1)
        self.assertIsNotNone(version, "Claude Code must be pinned to an exact version")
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
                words = validator_command(validator_step(target)[1]).split()
                self.assertIn("--strict", words)
                self.assertIn("--json", words)

    def test_fails_unless_the_output_parses_as_the_report_for_its_target(self):
        # jq -e exits non-zero when its input is not JSON, such as a session's prose, or when the filter is false.
        for target, manifest_type in TARGETS.items():
            with self.subTest(target=target):
                _, step = validator_step(target)
                self.assertIn(
                    "set -o pipefail", lines_of(step), "the validator's exit status must survive the pipe to tee"
                )
                self.assertEqual(report_check(target).split(" and "), report_conditions(manifest_type))

    @unittest.skipUnless(shutil.which("jq"), "jq is not installed")
    def test_report_check_fails_on_any_finding(self):
        # Runs each step's own filter on reports shaped like the validator's, so a filter that reads right but does
        # not hold, such as one joined by `or`, fails here.
        for target, manifest_type in TARGETS.items():
            clean = {
                "success": True,
                "strict": True,
                "manifest": {"type": manifest_type, "errors": [], "warnings": []},
                "directory": None,
            }
            finding = {"code": "ICON_MISSING", "severity": "warning", "blocking": False}
            cases = {
                "clean, with no directory report": (clean, True),
                "clean, with an empty directory report": ({**clean, "directory": {"findings": []}}, True),
                "a directory finding": ({**clean, "directory": {"findings": [finding]}}, False),
                "not a success": ({**clean, "success": False}, False),
                "not strict": ({**clean, "strict": False}, False),
                "another manifest type": ({**clean, "manifest": {**clean["manifest"], "type": "other"}}, False),
                "no errors list": ({**clean, "manifest": {"type": manifest_type, "warnings": []}}, False),
                "no warnings list": ({**clean, "manifest": {"type": manifest_type, "errors": []}}, False),
            }
            for case, (report, passes) in cases.items():
                with self.subTest(target=target, case=case):
                    run = subprocess.run(
                        ["jq", "-e", report_check(target)], input=json.dumps(report), capture_output=True, text=True
                    )
                    self.assertEqual(run.returncode == 0, passes, run.stdout + run.stderr)

    def test_gives_the_validator_no_secret(self):
        # The validator needs no credentials, so pull requests from forks run it the same way. No expression is
        # allowed, because `${{ toJSON(secrets) }}`, `secrets['X']` and `github.token` each pass a secret.
        # The steps also inherit the workflow's and the job's env, so those are checked with them.
        inherited = {"workflow env": WORKFLOW.get("env"), "job env": WORKFLOW["jobs"][JOB].get("env")}
        # The one expression allowed is the condition that runs a step after an earlier failure, which reads no secret.
        steps = [
            {key: value for key, value in step.items() if (key, value) != ("if", language_drift.NOT_CANCELLED)}
            for step in check_steps()
        ]
        sources = [*((f"step {index}", step) for index, step in enumerate(steps)), *inherited.items()]
        for name, source in sources:
            with self.subTest(source=name):
                text = yaml.safe_dump(source)
                self.assertNotIn("${{", text)
                self.assertNotIn("secrets", text)
                self.assertNotIn("ANTHROPIC", text)


if __name__ == "__main__":
    unittest.main()
