"""Tests that the links and anchors content check is in place in .github/workflows/validate.yml.

ADR 0012 decides the check: remark-validate-links, run through remark-cli with remark-frontmatter and remark-gfm and
with --frail, over every tracked Markdown file. A package-lock.json pins all four packages, and CI installs them with
npm ci. CI running the check on this repository tests what it finds; these tests check that it stays in place.
"""

import json
import re
import unittest

import yaml

import language_drift


REPO = language_drift.REPO
WORKFLOW = yaml.safe_load((REPO / ".github/workflows/validate.yml").read_text(encoding="utf-8"))
JOB = "validate"
PACKAGES = ("remark-cli", "remark-frontmatter", "remark-gfm", "remark-validate-links")
EXACT = re.compile(r"\d+\.\d+\.\d+")
LINK_CHECK_STEP = re.compile(r"setup-node|\bnpm\b|\bnpx\b|\bremark\b|ls-files")


def commands():
    return [line for _, line in language_drift.run_lines(WORKFLOW, JOB)]


def index_of(pattern):
    """Return the index of the first command line of the validate job that matches pattern, or None."""
    return next((index for index, line in enumerate(commands()) if re.search(pattern, line)), None)


class LinksWorkflowTests(unittest.TestCase):
    def test_runs_on_every_pull_request(self):
        self.assertEqual(language_drift.trigger_problems(WORKFLOW, JOB), [])

    def test_no_link_check_step_may_fail_without_failing_the_job(self):
        steps = [step for step in WORKFLOW["jobs"][JOB]["steps"] if LINK_CHECK_STEP.search(yaml.safe_dump(step))]
        self.assertTrue(steps, "no step sets up Node or runs npm or remark")
        # Only the link check's steps: the job's other steps are other checks' to test.
        only = {**WORKFLOW, "jobs": {JOB: {**WORKFLOW["jobs"][JOB], "steps": steps}}}
        self.assertEqual(language_drift.exit_problems(only, JOB), [])

    def test_package_json_pins_exactly_the_four_packages(self):
        manifest = json.loads((REPO / "package.json").read_text(encoding="utf-8"))
        pins = {**manifest.get("dependencies", {}), **manifest.get("devDependencies", {})}
        self.assertEqual(set(pins), set(PACKAGES))
        for package, version in pins.items():
            with self.subTest(package=package):
                self.assertRegex(version, EXACT.pattern + "$", "pin an exact version, not a range")

    def test_lockfile_fixes_each_package_and_ci_installs_it_frozen(self):
        manifest = json.loads((REPO / "package.json").read_text(encoding="utf-8"))
        for package in PACKAGES:
            with self.subTest(package=package):
                pin = language_drift.Pin(manifest["devDependencies"][package], package)
                self.assertEqual(
                    language_drift.lockfile_problems(WORKFLOW, JOB, package, pin, REPO, "package-lock.json"), []
                )

    def test_checks_every_tracked_markdown_file(self):
        # A git pathspec's * matches across directories, so '*.md' lists .claude/ and docs/ files too.
        self.assertIsNotNone(
            index_of(r"git ls-files\b.*'\*\.md'"), f"no step lists the tracked Markdown files: {commands()}"
        )

    def test_runs_remark_validate_links_with_frail_after_the_install(self):
        remark = index_of(r"\bnpx --no-install remark\b")
        self.assertIsNotNone(remark, f"no step runs the installed remark-cli: {commands()}")
        line = commands()[remark]
        # Without --frail a broken link is only a warning and remark exits 0.
        for flag in ("--frail", "--use remark-frontmatter", "--use remark-gfm", "--use remark-validate-links"):
            with self.subTest(flag=flag):
                self.assertIn(flag, line.split(" #")[0])
        # repository:false would stop root-relative links such as /GLOSSARY.md#x being checked at all.
        self.assertNotIn("repository:false", line)
        install = index_of(r"^npm ci\b")
        self.assertIsNotNone(install, "no step runs npm ci")
        self.assertLess(install, remark, "remark runs before npm ci installs it")

    def test_node_modules_is_not_tracked(self):
        ignored = (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("node_modules/", ignored)


if __name__ == "__main__":
    unittest.main()
