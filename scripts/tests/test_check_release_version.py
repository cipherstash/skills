"""Tests for scripts/check_release_version.py, the check that only the Release PR changes the version (ADR 0022).

Each test builds a temporary git repository with a `main` branch and a pull request branch, runs the command in that
repository as CI does, and asserts its exit status and what it prints.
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
COMMAND = REPO / "scripts/check_release_version.py"
spec = importlib.util.spec_from_file_location("validate", REPO / "scripts/validate.py")
validate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validate)
PLUGIN = validate.PLUGIN_PATH
MANIFESTS = validate.MANIFESTS
RELEASE_BRANCH = "release-please--branches--main"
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

    def check(self, base="main", head="feat/12-example"):
        return self.run(base, head)


class FixtureTestCase(unittest.TestCase):
    """Each test starts from a fresh Fixture with main at 0.21.0."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = Fixture(scratch.name, "0.21.0")

    def change_skill(self):
        self.repo.write(f"{PLUGIN}/skills/example/SKILL.md", "---\nname: example\n---\n\nNew text.\n")

    def assertPasses(self, result):
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        return result

    def assertFails(self, result, *expected):
        self.assertEqual(result.returncode, 1, msg=result.stdout + result.stderr)
        for text in expected:
            self.assertIn(text, result.stdout)
        return result


class ReleaseVersionTests(FixtureTestCase):
    def test_passes_a_plugin_change_that_leaves_the_version_alone(self):
        self.change_skill()
        self.repo.commit("docs(example): add text")
        self.assertPasses(self.repo.check())

    def test_fails_a_raised_version_from_a_normal_branch(self):
        self.change_skill()
        self.repo.set_versions("0.22.0")
        self.repo.commit("feat(example): add text")
        self.assertFails(
            self.repo.check(),
            f"{MANIFESTS[0]} is at 0.22.0, not main's 0.21.0",
            "Only the Release PR changes the version",
        )

    def test_passes_a_raised_version_from_the_release_please_branch(self):
        self.change_skill()
        self.repo.set_versions("0.22.0")
        self.repo.commit("chore(main): release 0.22.0")
        result = self.assertPasses(self.repo.check(head=RELEASE_BRANCH))
        self.assertIn("release-please", result.stdout)

    def test_fails_a_lowered_version(self):
        self.repo.set_versions("0.20.9")
        self.repo.commit("chore: lower the version")
        self.assertFails(self.repo.check(), f"{MANIFESTS[0]} is at 0.20.9, not main's 0.21.0")

    def test_fails_a_change_to_one_manifest_and_names_only_that_one(self):
        self.repo.set_versions("0.21.0", "0.22.0", "0.21.0")
        self.repo.commit("chore: bump one manifest")
        result = self.assertFails(self.repo.check(), f"{MANIFESTS[1]} is at 0.22.0, not main's 0.21.0")
        self.assertNotIn(f"{MANIFESTS[0]} is at", result.stdout)
        self.assertNotIn(f"{MANIFESTS[2]} is at", result.stdout)

    def test_a_branch_that_only_contains_the_release_please_prefix_is_not_the_release_pr(self):
        self.repo.set_versions("0.22.0")
        self.repo.commit("chore: bump")
        for head in ("feat/release-please--branches--main", "release-please-branches--main", "Release-please--main"):
            with self.subTest(head=head):
                self.assertFails(self.repo.check(head=head), "Only the Release PR changes the version")

    def test_passes_without_checking_for_a_base_other_than_main(self):
        self.repo.git("branch", "feat/341-release-please", "main")
        self.repo.set_versions("0.22.0")
        self.repo.commit("chore: bump")
        result = self.assertPasses(self.repo.check(base="feat/341-release-please"))
        self.assertIn("not checked", result.stdout)

    def test_ignores_a_release_merged_into_main_after_the_branch_started(self):
        # A stale branch still holds the old version. It did not change the version, so it passes.
        self.repo.git("checkout", "-q", "main")
        self.repo.set_versions("0.22.0")
        self.repo.commit("chore(main): release 0.22.0")
        self.repo.git("checkout", "-q", "pr")
        self.change_skill()
        self.repo.commit("docs(example): add text")
        self.assertPasses(self.repo.check())

    def test_passes_a_branch_that_merged_in_a_release_from_main(self):
        self.change_skill()
        self.repo.commit("docs(example): add text")
        self.repo.git("checkout", "-q", "main")
        self.repo.set_versions("0.22.0")
        self.repo.commit("chore(main): release 0.22.0")
        self.repo.git("checkout", "-q", "pr")
        self.repo.git("merge", "-q", "--no-edit", "main")
        self.assertPasses(self.repo.check())

    def test_reads_the_base_from_origin_when_it_was_fetched(self):
        # In CI the base is fetched as origin/main, and no local main branch is up to date.
        self.repo.git("checkout", "-q", "main")
        self.repo.set_versions("0.22.0")
        self.repo.commit("chore(main): release 0.22.0")
        self.repo.git("update-ref", "refs/remotes/origin/main", "main")
        self.repo.git("checkout", "-q", "pr")
        self.repo.git("merge", "-q", "--no-edit", "main")
        self.repo.git("branch", "-f", "main", "main~1")
        # Against the stale local main, the merged-in release would look like this branch's change.
        self.assertPasses(self.repo.check())


class ReleaseVersionErrorTests(FixtureTestCase):
    """Exit status 2: the check stops before it can decide, and says why on stderr."""

    def assertStops(self, result, *expected):
        self.assertEqual(result.returncode, 2, msg=result.stdout + result.stderr)
        for text in expected:
            self.assertIn(text, result.stderr)

    def test_stops_without_both_arguments(self):
        usage = "usage: check_release_version.py <base branch> <head branch>"
        for args in ((), ("main",), ("main", ""), ("", "feat/x"), ("main", "feat/x", "extra")):
            with self.subTest(args=args):
                self.assertStops(self.repo.run(*args), usage)

    def test_stops_when_a_manifest_is_deleted_on_the_branch(self):
        Path(self.repo.root, MANIFESTS[1]).unlink()
        self.repo.commit("chore: delete a manifest")
        self.assertStops(self.repo.check(), "Release version: ", f"HEAD:{MANIFESTS[1]}")

    def test_stops_when_a_manifest_has_no_version(self):
        self.repo.write(MANIFESTS[2], json.dumps({"name": "company-skills"}) + "\n")
        self.repo.commit("chore: drop a version")
        self.assertStops(self.repo.check(), f"cannot read the version in {MANIFESTS[2]} at HEAD")

    def test_stops_on_a_git_error_when_the_base_does_not_exist(self):
        self.repo.git("branch", "-D", "main")
        self.assertStops(self.repo.check(), "Release version: git ")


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
        self.assertIn("usage: check_release_version.py", result.stderr)
        self.assertNotIn("PyYAML", result.stderr)


if __name__ == "__main__":
    unittest.main()
