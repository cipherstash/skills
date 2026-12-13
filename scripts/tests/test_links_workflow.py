"""Test the link and anchor check in .github/workflows/validate.yml.

ADR 0012 decides the check: remark-validate-links, run through remark-cli with remark-frontmatter and remark-gfm and
with --frail. ADR 0023 checks template links in their rendered guides instead of their source files. A
package-lock.json pins all four packages, and CI installs them with npm ci. The fixture tests run the workflow
step against a small Git checkout.
"""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

import yaml

import language_drift


REPO = language_drift.REPO
WORKFLOW = yaml.safe_load((REPO / ".github/workflows/validate.yml").read_text(encoding="utf-8"))
JOB = "validate"
PACKAGES = ("remark-cli", "remark-frontmatter", "remark-gfm", "remark-validate-links")
INCLUDE = re.compile(r"""\{%-?\s*include\s+["'](includes/[^"']+)["']""")
EXACT = re.compile(r"\d+\.\d+\.\d+")
LINK_CHECK_STEP = re.compile(r"setup-node|\bnpm\b|\bnpx\b|\bremark\b|ls-files")
# A repository that is not this one: remark-validate-links then reads no Git remote, and leaves every
# https://github.com/cipherstash/skills/blob/<ref>/... link alone instead of resolving it against the working tree.
VALIDATE_LINKS = "--use 'remark-validate-links=repository:\"none/none\"'"
REMARK_COMMAND = r"\bnpx --no-install remark\b"
REMARK_ARGS = re.compile(r"npx --no-install remark\b.*?(?= \"\$)")
CONTRIBUTING = REPO / "CONTRIBUTING.md"
MANIFEST = json.loads((REPO / "package.json").read_text(encoding="utf-8"))
# Wherever package.json lists a package, the pin and the lockfile tests read the same version.
PINS = {**MANIFEST.get("dependencies", {}), **MANIFEST.get("devDependencies", {})}


def commands():
    return [line for _, line in language_drift.run_lines(WORKFLOW, JOB)]


def index_of(pattern):
    """Return the index of the first command line of the validate job that matches pattern, or None."""
    return next((index for index, line in enumerate(commands()) if re.search(pattern, line)), None)


def find_step(pattern, command):
    """Return the required step's index and definition, or fail with its command."""
    steps = WORKFLOW["jobs"][JOB]["steps"]
    index = next(
        (index for index, step in enumerate(steps) if re.search(pattern, step.get("run") or "")),
        None,
    )
    if index is None:
        raise AssertionError(f"no step runs {command}")
    return index, steps[index]


def fixture_environment():
    # Git hooks can point at the caller's checkout, and Bash startup files or functions can replace commands.
    return {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("GIT_", "BASH_FUNC_")) and key not in {"BASH_ENV", "ENV"}
    }


class LinksWorkflowTests(unittest.TestCase):
    def test_runs_on_every_pull_request(self):
        self.assertEqual(language_drift.trigger_problems(WORKFLOW, JOB), [])

    def test_no_link_and_anchor_check_step_may_fail_without_failing_the_job(self):
        steps = [step for step in WORKFLOW["jobs"][JOB]["steps"] if LINK_CHECK_STEP.search(yaml.safe_dump(step))]
        self.assertTrue(steps, "no step sets up Node or runs npm or remark")
        # Only the link and anchor check's steps: the job's other steps are other checks' to test.
        only = {**WORKFLOW, "jobs": {JOB: {**WORKFLOW["jobs"][JOB], "steps": steps}}}
        self.assertEqual(language_drift.exit_problems(only, JOB), [])

    def test_package_json_pins_exactly_the_four_packages(self):
        self.assertEqual(set(PINS), set(PACKAGES))
        for package, version in PINS.items():
            with self.subTest(package=package):
                self.assertRegex(version, EXACT.pattern + "$", "pin an exact version, not a range")

    def test_lockfile_fixes_each_package_and_ci_installs_it_frozen(self):
        for package in PACKAGES:
            with self.subTest(package=package):
                pin = language_drift.Pin(PINS[package], package)
                self.assertEqual(
                    language_drift.lockfile_problems(WORKFLOW, JOB, package, pin, REPO, "package-lock.json"), []
                )

    def test_lists_tracked_markdown_files(self):
        # A git pathspec's * matches across directories, so '*.md' lists .claude/ and docs/ files too.
        self.assertIsNotNone(
            index_of(r"git ls-files\b.*'\*\.md'"), f"no step lists the tracked Markdown files: {commands()}"
        )

    def test_runs_remark_validate_links_with_frail_after_the_install(self):
        remark = index_of(REMARK_COMMAND)
        self.assertIsNotNone(remark, f"no step runs the installed remark-cli: {commands()}")
        line = commands()[remark]
        # Without --frail a broken link is only a warning and remark exits 0.
        for flag in ("--frail", "--use remark-frontmatter", "--use remark-gfm", VALIDATE_LINKS):
            with self.subTest(flag=flag):
                self.assertIn(flag, line)
        # repository:false would stop root-relative links such as /GLOSSARY.md#x being checked at all.
        self.assertNotIn("repository:false", line)
        install = index_of(r"^npm ci\b")
        self.assertIsNotNone(install, "no step runs npm ci")
        self.assertLess(install, remark, "remark runs before npm ci installs it")

    def test_a_broken_link_does_not_skip_the_later_steps(self):
        # From the validate.py step on, so that a validate.py or Claude Code validator failure skips neither the link
        # and anchor check, the setup it needs, nor the other validator.
        steps = WORKFLOW["jobs"][JOB]["steps"]
        validator, _ = find_step(r"scripts/validate\.py\b", "scripts/validate.py")
        remark, _ = find_step(REMARK_COMMAND, "npx --no-install remark")
        self.assertLess(validator, remark, "the link and anchor check runs before validate.py")
        later = steps[validator + 1:]
        self.assertTrue(steps[remark + 1:], "no step runs after the link and anchor check")
        for step in later:
            with self.subTest(step=language_drift.step_label(step)):
                # Without a condition, a step after a failed one is skipped, and hides its own failures.
                self.assertIn("!cancelled()", step.get("if") or "")

    def test_contributing_lists_the_files_ci_lists(self):
        listing = index_of(r"git ls-files\b")
        self.assertIsNotNone(listing, f"no step lists the tracked Markdown files: {commands()}")
        pathspec = re.search(r"git ls-files -z -- [^>|]*[^>| ]", commands()[listing])
        self.assertIsNotNone(pathspec, commands()[listing])
        self.assertIn(pathspec.group(0), CONTRIBUTING.read_text(encoding="utf-8"))

    def test_contributing_gives_the_command_ci_runs(self):
        remark = index_of(REMARK_COMMAND)
        self.assertIsNotNone(remark, f"no step runs the installed remark-cli: {commands()}")
        args = REMARK_ARGS.search(commands()[remark])
        self.assertIsNotNone(args, commands()[remark])
        self.assertIn(args.group(0), CONTRIBUTING.read_text(encoding="utf-8"))

    def test_lockfile_records_the_package_name(self):
        # Without a name in package.json, npm records the clone's directory name, and each install rewrites it.
        self.assertIn("name", MANIFEST)
        lockfile = json.loads((REPO / "package-lock.json").read_text(encoding="utf-8"))
        self.assertEqual(lockfile["name"], MANIFEST["name"])
        self.assertEqual(lockfile["packages"][""].get("name"), MANIFEST["name"])

    def test_node_modules_is_not_tracked(self):
        ignored = (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("node_modules/", ignored)


class LinksBehaviorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bash = shutil.which("bash")
        has_mapfile = bash and subprocess.run(
            [bash, "-c", "mapfile -d '' files </dev/null"],
            env=fixture_environment(),
            capture_output=True,
            timeout=10,
        ).returncode == 0
        if not (
            has_mapfile
            and shutil.which("git")
            and shutil.which("npx")
            and (REPO / "node_modules" / ".bin" / "remark").is_file()
        ):
            message = "Link fixtures need Git, Bash with mapfile, and the Node tools from npm ci"
            if os.environ.get("GITHUB_ACTIONS") == "true":
                raise AssertionError(message)
            raise unittest.SkipTest(message)
        cls.bash = bash
        _, step = find_step(REMARK_COMMAND, "npx --no-install remark")
        cls.link_command = step["run"]

    def run_check(self, markdown, extra=None):
        """Run the CI link check over a checkout with markdown tracked at .claude/fixture.md, and extra tracked files."""
        extra = extra or {}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            env = {
                **fixture_environment(),
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CONFIG_NOSYSTEM": "1",
                "RUNNER_TEMP": directory,
                "npm_config_loglevel": "error",
            }
            (root / "node_modules").symlink_to(REPO / "node_modules", target_is_directory=True)
            (root / "docs").mkdir()
            (root / "docs" / "guide.md").write_text("# Setup\n\n## Setup\n", encoding="utf-8")
            (root / ".claude").mkdir()
            (root / ".claude" / "fixture.md").write_text(markdown, encoding="utf-8")
            (root / "untracked.md").write_text("[Missing](missing.md)\n", encoding="utf-8")
            for name, text in extra.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text, encoding="utf-8")
            for args in (
                ["init", "--quiet"],
                ["remote", "add", "origin", "https://github.com/cipherstash/skills.git"],
                ["add", "--force", "--", "docs/guide.md", ".claude/fixture.md", *extra],
            ):
                subprocess.run(["git", *args], cwd=root, env=env, check=True, capture_output=True, timeout=10)
            return subprocess.run(
                [self.bash, "-e", "-c", self.link_command],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )

    def test_broken_links_in_hidden_tracked_markdown_fail(self):
        for target, diagnostic in (
            ("../docs/missing.md", "Cannot find file"),
            ("/docs/missing.md#setup", "Cannot find file"),
            ("../docs/guide.md#missing", "Cannot find heading for"),
            ("/docs/guide.md#missing", "Cannot find heading for"),
        ):
            with self.subTest(target=target):
                result = self.run_check(f"[Guide]({target})\n")
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode, 1, output)
                self.assertIn(".claude/fixture.md", output)
                self.assertIn(diagnostic, output)

    def test_valid_links_pass_and_out_of_scope_links_are_ignored(self):
        result = self.run_check(
            '---\ndescription: "[Ignore](missing.md)"\n---\n\n'
            "[Relative](../docs/guide.md#setup)\n\n"
            "[Root](/docs/guide.md#setup-1)\n\n"
            "[Full GitHub URL](https://github.com/cipherstash/skills/blob/main/missing.md)\n\n"
            "Note[^n].\n\n[^n]: Details.\n\n"
            "```md\n[Ignore](missing.md)\n```\n"
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_markdown_without_a_rendered_guide_is_still_checked(self):
        for path in ("templates/README.md", "templates/includes/unused.md"):
            with self.subTest(path=path):
                result = self.run_check("# Guide\n", {path: "[Missing](missing.md)\n"})
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode, 1, output)
                self.assertIn(path, output)
                self.assertIn("Cannot find file", output)

    def test_templates_are_left_to_their_rendered_guides(self):
        # A template's relative links resolve from the guide it renders to, under plugins/, so the check reads the
        # guide and skips the template. A broken link elsewhere still fails beside it.
        template = "templates/skills/golang-practices/references/checks.md"
        include = "templates/includes/check-suite-triggers.md"
        source_links = {path: "[Examples](../examples/go.mod)\n" for path in (template, include)}
        result = self.run_check("[Guide](../docs/guide.md#setup)\n", source_links)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        guide = "plugins/company-skills/skills/golang-practices/references/checks.md"
        result = self.run_check("# Guide\n", {**source_links, guide: source_links[template]})
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, output)
        self.assertIn(guide, output)
        self.assertNotIn(template, output)
        self.assertNotIn(include, output)

    def test_includes_used_by_rendered_guides_are_left_to_those_guides(self):
        # An include's relative links resolve from each guide that renders it, not from templates/includes/.
        includes = sorted({
            f"templates/{name}"
            for template in (REPO / "templates" / "skills").rglob("*.md")
            for name in INCLUDE.findall(template.read_text(encoding="utf-8"))
        })
        self.assertTrue(includes, "no template uses a shared include")
        for include in includes:
            with self.subTest(include=include):
                result = self.run_check("# Guide\n", {include: "[Tests](../tests/prompts.md)\n"})
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
