"""Stage the installed workflows from outside the project, as Claude Code must."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SKILLS = Path(__file__).resolve().parents[2] / "plugins/company-skills/skills"
LOOP = "review-fix-loop"
TICKETS = "implement-tickets"
HELPER = Path(LOOP, "scripts/stage-workflows.sh")


class InstalledWorkflowLaunchTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.install = Path(temp.name) / "installed plugin"
        self.project = Path(temp.name) / "user project"
        self.project.mkdir()
        for name in (LOOP, TICKETS):
            shutil.copytree(SKILLS / name, self.install / name)
            # An existing script in the project must never be selected or replaced.
            (self.project / (name + ".js")).write_text("stale checkout script")

    def stage(self, name):
        return subprocess.run(["sh", self.install / HELPER, name], cwd=self.project,
                              capture_output=True, text=True)

    def test_stages_installed_scripts_for_direct_and_nested_calls(self):
        for name, expected in [(LOOP, [LOOP]), (TICKETS, [LOOP, TICKETS])]:
            result = self.stage(name)
            self.assertEqual(result.returncode, 0, result.stderr)
            directory = Path(result.stdout.strip())
            self.assertEqual(directory.parent.resolve(), (self.project / ".scratch/workflows").resolve())
            self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
            self.assertEqual(sorted(p.stem for p in directory.glob("*.js")), sorted(expected))
            for workflow in expected:
                filename = workflow + ".js"
                source = self.install / workflow / "workflows" / filename
                self.assertEqual((directory / filename).read_bytes(), source.read_bytes())
                self.assertEqual((self.project / filename).read_text(), "stale checkout script")

    def test_staged_directory_is_ignored_by_git(self):
        def status():
            return subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"],
                                  cwd=self.project, capture_output=True, text=True, check=True).stdout

        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True)
        before = status()
        for name in (LOOP, TICKETS):
            result = self.stage(name)
            self.assertEqual(result.returncode, 0, result.stderr)
            directory = Path(result.stdout.strip())
            ignore = directory / ".gitignore"
            self.assertTrue(ignore.is_file(), "the ignore file must be in the staged run directory")
            self.assertEqual(ignore.read_text(), "*\n")
            self.assertFalse((self.project / ".scratch/.gitignore").exists())
            self.assertEqual(status(), before, "staged scripts must not show as untracked files")

    def test_preserves_an_existing_scratch_ignore_file(self):
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True)
        scratch = self.project / ".scratch"
        scratch.mkdir()
        ignore = scratch / ".gitignore"
        original = b"only-this-file"
        ignore.write_bytes(original)
        (scratch / "personal.txt").touch()
        subprocess.run(["git", "add", ".scratch/.gitignore"], cwd=self.project, check=True)

        result = self.stage(LOOP)
        self.assertEqual(result.returncode, 0, result.stderr)
        with self.subTest("the ignore file is untouched"):
            self.assertEqual(ignore.read_bytes(), original)
        with self.subTest("unrelated files remain visible"):
            ignored = subprocess.run(["git", "check-ignore", ".scratch/personal.txt"],
                                     cwd=self.project, capture_output=True)
            self.assertEqual(ignored.returncode, 1, ignored.stdout)

    def test_stages_under_the_launch_directory_inside_an_enclosing_working_tree(self):
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True)
        subdir = self.project / "nested"
        subdir.mkdir()
        result = subprocess.run(["sh", self.install / HELPER, LOOP], cwd=subdir,
                                capture_output=True, text=True, check=True)
        self.assertEqual(Path(result.stdout.strip()).parent.resolve(),
                         (subdir / ".scratch/workflows").resolve())

    def test_skill_commands_use_the_installed_helper_and_its_output(self):
        for name in (LOOP, TICKETS):
            body = (self.install / name / "SKILL.md").read_text()
            relative_helper = "scripts/stage-workflows.sh"
            if name == TICKETS:
                relative_helper = "../review-fix-loop/" + relative_helper
            self.assertIn(f'sh "${{CLAUDE_SKILL_DIR}}/{relative_helper}" {name}', body)
            self.assertIn(f"`scriptPath` set to `<printed directory>/{name}.js`", body)
            if name == TICKETS:
                self.assertIn("Set `args.fixLoop` to `<printed directory>/review-fix-loop.js`", body)

    def test_unknown_or_missing_workflow_name_is_refused_before_staging(self):
        before = set(self.project.iterdir())
        for args in (["review"], [""], []):
            result = subprocess.run(["sh", self.install / HELPER, *args], cwd=self.project,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, args)
            self.assertIn("Expected implement-tickets or review-fix-loop", result.stderr)
            self.assertEqual(result.stdout, "", args)
            self.assertEqual(set(self.project.iterdir()), before, args)

    def test_missing_installed_script_fails_without_leaving_partial_copies(self):
        missing = self.install / TICKETS / "workflows" / (TICKETS + ".js")
        missing.unlink()
        before = set(self.project.iterdir())
        result = self.stage(TICKETS)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(missing), result.stderr)
        self.assertEqual(set(self.project.iterdir()), before | {self.project / ".scratch"})
        self.assertEqual(list((self.project / ".scratch/workflows").iterdir()), [])
        self.assertFalse((self.project / ".scratch/.gitignore").exists())
