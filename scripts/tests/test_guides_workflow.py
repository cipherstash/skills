"""Tests that .github/workflows/validate.yml checks the generated guides are fresh before the repository validator.

scripts/build_guides.py renders the guides under plugins/company-skills/skills/ from templates/. Its --check mode
writes nothing and fails on a missing, stale, or orphaned guide. It needs Jinja2, pinned in CI's install line and in
CONTRIBUTING.md.
"""

from pathlib import Path
import re
import unittest

import yaml

import language_drift


REPO = Path(__file__).resolve().parents[2]
WORKFLOW = yaml.safe_load((REPO / ".github/workflows/validate.yml").read_text(encoding="utf-8"))
JOB = WORKFLOW["jobs"]["validate"]
CONTRIBUTING = (REPO / "CONTRIBUTING.md").read_text(encoding="utf-8")
CHECK = "python3 scripts/build_guides.py --check"


def step_index(pattern):
    indexes = [index for index, step in enumerate(JOB["steps"]) if re.search(pattern, step.get("run") or "")]
    if len(indexes) != 1:
        raise AssertionError(f"want one step that runs {pattern}, found {len(indexes)}")
    return indexes[0]


def jinja2_pins(text):
    return re.findall(r"jinja2==[\w.]+", text, flags=re.IGNORECASE)


def markupsafe_pins(text):
    return re.findall(r"markupsafe==[\w.]+", text, flags=re.IGNORECASE)


class FreshnessStepTests(unittest.TestCase):
    def test_runs_on_every_pull_request(self):
        self.assertEqual(language_drift.trigger_problems(WORKFLOW, "validate"), [])

    def test_runs_the_check_before_the_validator(self):
        check = step_index(re.escape(CHECK))
        validator = step_index(r"scripts/validate\.py")
        self.assertLess(check, validator)

    def test_cannot_pass_when_the_check_fails(self):
        step = JOB["steps"][step_index(re.escape(CHECK))]
        # It runs ahead of the content checks, so no condition may skip it.
        self.assertNotIn("if", step)
        only = {**WORKFLOW, "jobs": {"validate": {**JOB, "steps": [step]}}}
        self.assertEqual(language_drift.exit_problems(only, "validate"), [])

    def test_stale_guides_do_not_skip_the_validator_or_skill_test_setup(self):
        check = step_index(re.escape(CHECK))
        steps = JOB["steps"]
        required = {
            "repository validator": step_index(r"scripts/validate\.py"),
            "Go": next(i for i, step in enumerate(steps) if step.get("uses", "").startswith("actions/setup-go@")),
            "pnpm": next(i for i, step in enumerate(steps) if step.get("uses", "").startswith("pnpm/action-setup@")),
        }
        for name, index in required.items():
            with self.subTest(step=name):
                if index > check:
                    self.assertEqual(steps[index].get("if"), "${{ !cancelled() }}")

    def test_installs_an_exact_jinja2_before_the_check(self):
        install = step_index(r"pip install\b.*\bjinja2==")
        self.assertLess(install, step_index(re.escape(CHECK)))
        pins = jinja2_pins(JOB["steps"][install]["run"])
        self.assertEqual(len(pins), 1, pins)
        self.assertRegex(pins[0], r"^jinja2==\d+\.\d+\.\d+$")

    def test_contributing_and_the_script_name_ci_s_jinja2_pin(self):
        pin = jinja2_pins(JOB["steps"][step_index(r"pip install\b.*\bjinja2==")]["run"])[0]
        self.assertEqual(set(jinja2_pins(CONTRIBUTING)), {pin}, "CONTRIBUTING.md must pin CI's Jinja2")
        script = (REPO / "scripts/build_guides.py").read_text(encoding="utf-8")
        self.assertEqual(set(jinja2_pins(script)), {pin}, "build_guides.py's install hint must pin CI's Jinja2")

    def test_installs_an_exact_markupsafe_with_jinja2(self):
        # Jinja2 depends on MarkupSafe, and the check runs its code, so CI pins it too.
        run = JOB["steps"][step_index(r"pip install\b.*\bjinja2==")]["run"]
        pins = markupsafe_pins(run)
        self.assertEqual(len(pins), 1, pins)
        self.assertRegex(pins[0], r"^markupsafe==\d+\.\d+\.\d+$")
        self.assertEqual(set(markupsafe_pins(CONTRIBUTING)), {pins[0]}, "CONTRIBUTING.md must pin CI's MarkupSafe")

    def test_contributing_states_no_jinja2_version_outside_its_pins(self):
        self.assertEqual(re.findall(r"Jinja2 v?\d+\.\d+", CONTRIBUTING), [])

    def test_contributing_gives_the_build_and_check_commands(self):
        self.assertIn(CHECK, CONTRIBUTING)
        self.assertRegex(CONTRIBUTING, r"(?m)^python3 scripts/build_guides\.py$")


if __name__ == "__main__":
    unittest.main()
