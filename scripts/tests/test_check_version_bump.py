"""Tests for scripts/check_version_bump.py, the version bump content check (ADR 0012).

Each test builds a temporary git repository with a `main` branch and a pull request branch, runs the command in
that repository as CI does, and asserts its exit status and what it prints.
"""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[2]
COMMAND = REPO / "scripts/check_version_bump.py"
spec = importlib.util.spec_from_file_location("validate", REPO / "scripts/validate.py")
validate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validate)
PLUGIN = validate.PLUGIN_PATH
MANIFESTS = validate.MANIFESTS
# An isolated git: no global or system config, so no signing, hooks or default branch from the machine. No GIT_*
# variable comes through from the caller either: GIT_DIR or GIT_WORK_TREE, set by a hook or a linked worktree, would
# point every command at the caller's repository instead of the fixture's.
GIT_ENV = {
    **{key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}


class Fixture:
    """A repository whose `main` holds the plugin at a version, with a branch `pr` checked out from it."""

    def __init__(self, root, version):
        self.root = root
        self.git("init", "-q", "-b", "main")
        self.write("README.md", "# Skills\n")
        self.write(f"{PLUGIN}/skills/example/SKILL.md", "---\nname: example\n---\n")
        self.set_versions(version)
        self.commit("main at " + version)
        self.git("checkout", "-q", "-b", "pr")

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.root, env=GIT_ENV, check=True, capture_output=True, text=True
        ).stdout

    def write(self, path, text):
        target = Path(self.root, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def set_versions(self, *versions):
        """Set each manifest's version, in MANIFESTS order. One version sets all three."""
        if len(versions) == 1:
            versions = versions * len(MANIFESTS)
        for path, version in zip(MANIFESTS, versions):
            self.write(path, json.dumps({"name": "company-skills", "version": version}, indent=2) + "\n")

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def run(self, *args):
        """Run the command in this repository with exactly these arguments."""
        return subprocess.run(
            [sys.executable, str(COMMAND), *args], cwd=self.root, env=GIT_ENV, capture_output=True, text=True
        )

    def check(self, base="main"):
        return self.run(base)


class FixtureTestCase(unittest.TestCase):
    """Each test starts from a fresh Fixture with main at 0.21.0."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = Fixture(scratch.name, "0.21.0")

    def change_skill(self):
        self.repo.write(f"{PLUGIN}/skills/example/SKILL.md", "---\nname: example\n---\n\nNew text.\n")


class VersionBumpTests(FixtureTestCase):
    def assertPasses(self, result):
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

    def assertFails(self, result, *expected):
        self.assertEqual(result.returncode, 1, msg=result.stdout + result.stderr)
        for text in expected:
            self.assertIn(text, result.stdout + result.stderr)

    def test_passes_when_the_plugin_is_unchanged(self):
        self.repo.write("README.md", "# Skills\n\nMore.\n")
        self.repo.commit("docs: change the README")
        self.assertPasses(self.repo.check())

    def test_fails_when_the_plugin_changes_without_a_bump(self):
        self.change_skill()
        self.repo.commit("docs(example): add text")
        self.assertFails(self.repo.check(), "main's version is 0.21.0", f"{MANIFESTS[0]} is at 0.21.0")

    def test_passes_when_the_plugin_changes_with_a_bump_in_all_three_manifests(self):
        self.change_skill()
        self.repo.set_versions("0.21.1")
        self.repo.commit("docs(example): add text")
        self.assertPasses(self.repo.check())

    def test_fails_when_only_one_manifest_is_bumped(self):
        self.change_skill()
        self.repo.set_versions("0.22.0", "0.21.0", "0.21.0")
        self.repo.commit("docs(example): add text")
        result = self.repo.check()
        self.assertFails(result, f"{MANIFESTS[1]} is at 0.21.0", f"{MANIFESTS[2]} is at 0.21.0")
        self.assertNotIn(f"{MANIFESTS[0]} is at", result.stdout)

    def test_fails_when_the_version_is_lowered(self):
        self.change_skill()
        self.repo.set_versions("0.20.9")
        self.repo.commit("docs(example): add text")
        self.assertFails(self.repo.check(), "main's version is 0.21.0", f"{MANIFESTS[0]} is at 0.20.9")

    def test_counts_a_change_to_tests_inside_the_plugin(self):
        self.repo.write(f"{PLUGIN}/skills/example/tests/prompts.md", "# Cases\n")
        self.repo.commit("test(example): add cases")
        self.assertFails(self.repo.check(), "main's version is 0.21.0")

    def test_passes_without_checking_for_a_base_other_than_main(self):
        self.repo.git("branch", "python-skills", "main")
        self.change_skill()
        self.repo.commit("docs(example): add text")
        result = self.repo.check(base="python-skills")
        self.assertPasses(result)
        self.assertIn("not checked", result.stdout)

    def test_compares_versions_as_numbers_so_0_10_0_is_above_0_9_0(self):
        repo = self.repo
        repo.git("checkout", "-q", "main")
        repo.set_versions("0.9.0")
        repo.commit("chore: release 0.9.0")
        repo.git("checkout", "-q", "-B", "pr")
        self.change_skill()
        repo.set_versions("0.10.0")
        repo.commit("docs(example): add text")
        self.assertPasses(repo.check())

    def test_orders_pre_releases_as_semver_does(self):
        self.change_skill()
        self.repo.set_versions("0.22.0-rc.1")
        self.repo.commit("docs(example): add text")
        self.assertPasses(self.repo.check())
        # A pre-release of main's own version comes before it.
        self.repo.set_versions("0.21.0-rc.1")
        self.repo.commit("chore: try a pre-release of 0.21.0")
        self.assertFails(self.repo.check(), f"{MANIFESTS[0]} is at 0.21.0-rc.1, not above 0.21.0")

    def test_compares_numeric_pre_release_identifiers_as_numbers(self):
        self.repo.git("checkout", "-q", "main")
        self.repo.set_versions("0.22.0-rc.2")
        self.repo.commit("chore: release 0.22.0-rc.2")
        self.repo.git("checkout", "-q", "-B", "pr")
        self.change_skill()
        self.repo.set_versions("0.22.0-rc.10")
        self.repo.commit("docs(example): add text")
        self.assertPasses(self.repo.check())

    def test_compares_against_the_latest_main(self):
        # Two pull requests claim 0.22.0; the first merges, so the second must bump again.
        self.change_skill()
        self.repo.set_versions("0.22.0")
        self.repo.commit("docs(example): add text")
        self.repo.git("checkout", "-q", "main")
        self.repo.write(f"{PLUGIN}/skills/other/SKILL.md", "---\nname: other\n---\n")
        self.repo.set_versions("0.22.0")
        self.repo.commit("feat(other): add a skill")
        self.repo.git("checkout", "-q", "pr")
        self.assertFails(self.repo.check(), "main's version is 0.22.0", f"{MANIFESTS[0]} is at 0.22.0")

    def test_ignores_plugin_changes_made_on_main_after_the_branch_started(self):
        self.repo.git("checkout", "-q", "main")
        self.change_skill()
        self.repo.set_versions("0.21.1")
        self.repo.commit("docs(example): add text")
        self.repo.git("checkout", "-q", "pr")
        self.repo.write("README.md", "# Skills\n\nMore.\n")
        self.repo.commit("docs: change the README")
        self.assertPasses(self.repo.check())

    def test_reads_the_base_from_origin_when_it_was_fetched(self):
        # In CI the base is fetched as origin/main, and no local main branch is up to date.
        self.change_skill()
        self.repo.set_versions("0.21.1")
        self.repo.commit("docs(example): add text")
        self.repo.git("update-ref", "refs/remotes/origin/main", "main")
        self.repo.git("checkout", "-q", "main")
        self.repo.set_versions("0.21.1")
        self.repo.commit("chore: release 0.21.1")
        self.repo.git("update-ref", "refs/remotes/origin/main", "main")
        self.repo.git("checkout", "-q", "pr")
        self.repo.git("branch", "-f", "main", "main~1")
        self.assertFails(self.repo.check(), "main's version is 0.21.1")

    def test_fails_on_a_version_that_is_not_semantic(self):
        self.change_skill()
        self.repo.set_versions("0.22")
        self.repo.commit("docs(example): add text")
        self.assertFails(self.repo.check(), f"{MANIFESTS[0]} is at 0.22, which is not a semantic version")

    def test_fails_on_a_version_with_digits_that_are_not_ascii(self):
        self.change_skill()
        for version in ("0.2\u0662.0", "0.22.0-\u0662"):
            with self.subTest(version=version):
                self.repo.set_versions(version)
                self.repo.commit("docs(example): add text")
                self.assertFails(self.repo.check(), f"{MANIFESTS[0]} is at {version}, which is not a semantic version")


class VersionBumpErrorTests(FixtureTestCase):
    """Exit status 2: the check stops before it can decide, and says why on stderr."""

    def assertStops(self, result, *expected):
        self.assertEqual(result.returncode, 2, msg=result.stdout + result.stderr)
        for text in expected:
            self.assertIn(text, result.stderr)

    def test_stops_without_a_base_argument(self):
        self.assertStops(self.repo.run(), "usage: check_version_bump.py <base branch>")

    def test_stops_with_an_empty_base_argument(self):
        self.assertStops(self.repo.run(""), "usage: check_version_bump.py <base branch>")

    def test_stops_when_a_manifest_is_deleted_on_the_branch(self):
        self.change_skill()
        self.repo.set_versions("0.21.1")
        Path(self.repo.root, MANIFESTS[1]).unlink()
        self.repo.commit("docs(example): add text")
        self.assertStops(self.repo.check(), "Version bump: ", f"HEAD:{MANIFESTS[1]}", "does not exist")

    def test_stops_when_a_manifest_has_no_version(self):
        self.change_skill()
        self.repo.set_versions("0.21.1")
        self.repo.write(MANIFESTS[2], json.dumps({"name": "company-skills"}) + "\n")
        self.repo.commit("docs(example): add text")
        self.assertStops(self.repo.check(), f"cannot read the version in {MANIFESTS[2]} at HEAD")

    def test_stops_when_mains_manifests_disagree(self):
        self.repo.git("checkout", "-q", "main")
        self.repo.set_versions("0.21.0", "0.21.1", "0.21.0")
        self.repo.commit("chore: half a release")
        self.repo.git("checkout", "-q", "-B", "pr")
        self.change_skill()
        self.repo.set_versions("0.22.0")
        self.repo.commit("docs(example): add text")
        self.assertStops(
            self.repo.check(), "main's manifests do not hold one semantic version: ['0.21.0', '0.21.1']"
        )

    def test_stops_when_mains_version_is_not_semantic(self):
        self.repo.git("checkout", "-q", "main")
        self.repo.set_versions("0.21")
        self.repo.commit("chore: a bad release")
        self.repo.git("checkout", "-q", "-B", "pr")
        self.change_skill()
        self.repo.set_versions("0.22.0")
        self.repo.commit("docs(example): add text")
        self.assertStops(self.repo.check(), "main's manifests do not hold one semantic version: ['0.21']")

    def test_stops_on_a_git_error_when_the_base_does_not_exist(self):
        self.change_skill()
        self.repo.commit("docs(example): add text")
        self.repo.git("branch", "-D", "main")
        self.assertStops(self.repo.check(), "Version bump: git diff")


class MissingPyYAMLTests(unittest.TestCase):
    def test_usage_error_exits_2_without_pyyaml(self):
        # The check reads no YAML, so a machine without PyYAML still gets its own exit statuses. A None entry in
        # sys.modules makes `import yaml` raise ImportError.
        code = (
            "import runpy, sys; sys.modules['yaml'] = None; "
            f"sys.path.insert(0, {str(COMMAND.parent)!r}); sys.argv = [{str(COMMAND)!r}]; "
            f"runpy.run_path({str(COMMAND)!r}, run_name='__main__')"
        )
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("usage: check_version_bump.py <base branch>", result.stderr)
        self.assertNotIn("PyYAML", result.stderr)


class GitEnvironmentTests(unittest.TestCase):
    def test_leaves_the_repository_in_git_dir_alone(self):
        # A git hook, or a linked worktree, exports GIT_DIR; the fixture must still use its own repository.
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        outer = Fixture(scratch.name, "1.0.0")
        refs = outer.git("for-each-ref")
        env = {**GIT_ENV, "GIT_DIR": str(Path(scratch.name, ".git")), "GIT_WORK_TREE": scratch.name}
        result = subprocess.run(
            [sys.executable, "-m", "unittest", f"{Path(__file__).stem}.VersionBumpTests.test_compares_against_the_latest_main"],
            cwd=Path(__file__).parent, env=env, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assertEqual(outer.git("for-each-ref"), refs)


if __name__ == "__main__":
    unittest.main()
