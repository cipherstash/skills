"""Stage the installed workflows from outside the project, as Claude Code must."""

import os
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
        # PR #358 F8: a TMPDIR inside a git repository made the helper and git find that repository.
        self.env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(Path(temp.name).resolve())}
        self.install = Path(temp.name) / "installed plugin"
        self.project = Path(temp.name) / "user project"
        self.project.mkdir()
        for name in (LOOP, TICKETS):
            shutil.copytree(SKILLS / name, self.install / name)
            # An existing script in the project must never be selected or replaced.
            (self.project / (name + ".js")).write_text("stale checkout script")

    def stage(self, name):
        return subprocess.run(["sh", self.install / HELPER, name], cwd=self.project,
                              capture_output=True, text=True, env=self.env)

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.project, check=True, capture_output=True, env=self.env)

    def test_stages_installed_scripts_for_direct_and_nested_calls(self):
        for name, expected in [(LOOP, [LOOP]), (TICKETS, [LOOP, TICKETS])]:
            result = self.stage(name)
            self.assertEqual(result.returncode, 0, result.stderr)
            directory = Path(result.stdout.strip())
            self.assertTrue(directory.is_absolute())
            self.assertEqual(directory.parent.resolve(), (self.project / ".scratch/workflows").resolve())
            self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
            self.assertEqual(sorted(p.name for p in directory.iterdir()), sorted(w + ".js" for w in expected))
            for workflow in expected:
                filename = workflow + ".js"
                source = self.install / workflow / "workflows" / filename
                self.assertEqual((directory / filename).read_bytes(), source.read_bytes())
                self.assertEqual((self.project / filename).read_text(), "stale checkout script")

    def test_staged_directory_is_ignored_by_git(self):
        def status():
            return subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"],
                                  cwd=self.project, capture_output=True, text=True, check=True, env=self.env).stdout

        self.git("init", "-q")
        before = status()
        for name in (LOOP, TICKETS):
            result = self.stage(name)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(status(), before, "staged scripts must not show as untracked files")

    def test_stages_under_the_scratch_workflows_folder_with_its_ignore_file(self):
        # #350: the scripts were staged in .company-workflows.* beside the person's files.
        scratch = self.project / ".scratch"
        scratch.mkdir()
        (scratch / "notes.txt").write_text("the person's own file")
        runs = []
        for name in (LOOP, TICKETS):
            result = self.stage(name)
            self.assertEqual(result.returncode, 0, result.stderr)
            runs.append(Path(result.stdout.strip()))
        self.assertNotEqual(runs[0], runs[1], "each run stages in a folder of its own")
        self.assertEqual((scratch / "workflows/.gitignore").read_text(), "*\n")
        # The helper owns only .scratch/workflows/ and writes nothing else in .scratch/.
        self.assertEqual(sorted(p.name for p in scratch.iterdir()), ["notes.txt", "workflows"])
        self.assertEqual((scratch / "notes.txt").read_text(), "the person's own file")
        self.assertEqual(sorted(p.name for p in self.project.iterdir()),
                         sorted([".scratch", LOOP + ".js", TICKETS + ".js"]))

    def test_stages_at_the_root_of_the_working_tree_from_a_subdirectory(self):
        self.git("init", "-q")
        subdirectory = self.project / "src" / "nested"
        subdirectory.mkdir(parents=True)
        result = subprocess.run(["sh", self.install / HELPER, LOOP], cwd=subdirectory,
                                capture_output=True, text=True, env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        directory = Path(result.stdout.strip())
        self.assertEqual(directory.parent.resolve(), (self.project / ".scratch/workflows").resolve())
        self.assertEqual((self.project / ".scratch/workflows/.gitignore").read_text(), "*\n")
        self.assertEqual(sorted(p.name for p in subdirectory.iterdir()), [])
        self.assertFalse((self.project / "src" / ".scratch").exists())

    def test_ignore_file_is_rewritten_when_the_folder_already_exists(self):
        workflows = self.project / ".scratch/workflows"
        workflows.mkdir(parents=True)
        (workflows / ".gitignore").write_text("something else\n")
        result = self.stage(LOOP)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((workflows / ".gitignore").read_text(), "*\n")

    def test_cleanup_the_skills_describe_leaves_only_the_ignore_file(self):
        self.git("init", "-q")
        for name in (LOOP, TICKETS):
            result = self.stage(name)
            self.assertEqual(result.returncode, 0, result.stderr)
            directory = Path(result.stdout.strip())
            for script in directory.iterdir():
                script.unlink()
            directory.rmdir()
        workflows = self.project / ".scratch/workflows"
        self.assertEqual([p.name for p in workflows.iterdir()], [".gitignore"])
        for name in (LOOP, TICKETS):
            body = " ".join((self.install / name / "SKILL.md").read_text().split())
            self.assertRegex(body, r"remove the (two )?staged files? and then (its|their) empty directory")
            self.assertIn("Keep `.scratch/workflows/.gitignore`", body)
            self.assertNotIn("the directory's `.gitignore`", body)

    def test_failure_keeps_an_existing_scratch_folder_and_its_ignore_file(self):
        first = self.stage(LOOP)
        self.assertEqual(first.returncode, 0, first.stderr)
        (self.install / TICKETS / "workflows" / (TICKETS + ".js")).unlink()
        workflows = self.project / ".scratch/workflows"
        before = sorted(p.name for p in workflows.iterdir())
        result = self.stage(TICKETS)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertEqual(sorted(p.name for p in workflows.iterdir()), before)
        self.assertEqual((workflows / ".gitignore").read_text(), "*\n")

    def test_failure_never_removes_the_ignore_file_a_concurrent_run_relies_on(self):
        # PR #358 F2: a failed run that made .scratch/workflows/ checked it held only
        # .gitignore, then removed it. A run staged in between lost its ignore file.
        (self.install / TICKETS / "workflows" / (TICKETS + ".js")).unlink()
        workflows = self.project / ".scratch/workflows"
        shims = self.project.parent / "shims"
        shims.mkdir()
        shim = shims / "rm"
        # Before the failing run deletes the ignore file, another run stages beside it.
        shim.write_text('#!/bin/sh\nfor a; do case "$a" in */workflows/.gitignore) '
                        f'mkdir "{workflows}/concurrent" ;; esac; done\nexec /bin/rm "$@"\n')
        shim.chmod(0o755)
        env = {**self.env, "PATH": f"{shims}:/usr/bin:/bin"}
        result = subprocess.run(["sh", self.install / HELPER, TICKETS], cwd=self.project,
                                capture_output=True, text=True, env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertEqual((workflows / ".gitignore").read_text(), "*\n")
        self.assertEqual([p.name for p in workflows.iterdir()], [".gitignore"])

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
                                    capture_output=True, text=True, env=self.env)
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
        # Only the shared ignore file stays, which a run staged at the same time needs.
        self.assertEqual(set(self.project.iterdir()), before | {self.project / ".scratch"})
        self.assertEqual([p.name for p in (self.project / ".scratch").iterdir()], ["workflows"])
        workflows = self.project / ".scratch/workflows"
        self.assertEqual([p.name for p in workflows.iterdir()], [".gitignore"])
        self.assertEqual((workflows / ".gitignore").read_text(), "*\n")

    def test_refuses_a_symlinked_or_tracked_scratch_folder_and_writes_nothing(self):
        # PR #358 F5: a committed .scratch symlink turned the ignore-file write into one outside the
        # working tree, and a tracked .gitignore was overwritten.
        outside = self.project.parent / "outside"

        def folder_link():
            (self.project / ".scratch").mkdir()
            (self.project / ".scratch/workflows").symlink_to(outside)

        def scratch_link():
            (self.project / ".scratch").symlink_to(outside)

        def ignore_link():
            (self.project / ".scratch/workflows").mkdir(parents=True)
            (self.project / ".scratch/workflows/.gitignore").symlink_to(outside / ".gitignore")

        def tracked():
            (self.project / ".scratch/workflows").mkdir(parents=True)
            (self.project / ".scratch/workflows/.gitignore").write_text("tracked\n")
            self.git("add", "-f", ".scratch/workflows/.gitignore")

        for setup in (folder_link, scratch_link, ignore_link, tracked):
            with self.subTest(setup.__name__):
                shutil.rmtree(self.project / ".git", ignore_errors=True)
                for path in (self.project / ".scratch", outside):
                    if path.is_symlink():
                        path.unlink()
                    elif path.exists():
                        shutil.rmtree(path)
                outside.mkdir()
                (outside / ".gitignore").write_text("keep\n")
                self.git("init", "-q")
                setup()
                result = self.stage(LOOP)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertEqual(sorted(p.name for p in outside.iterdir()), [".gitignore"])
                self.assertEqual((outside / ".gitignore").read_text(), "keep\n")
                if setup is tracked:
                    workflows = self.project / ".scratch/workflows"
                    self.assertEqual((workflows / ".gitignore").read_text(), "tracked\n")
                    self.assertEqual([p.name for p in workflows.iterdir()], [".gitignore"])

    def test_a_signal_while_the_stage_directory_is_made_leaves_no_directory(self):
        # PR #358 F6: HUP, INT or TERM during mktemp -d left an empty stage directory behind.
        real = shutil.which("mktemp")
        shims = self.project.parent / "shims"
        shims.mkdir()
        shim = shims / "mktemp"
        # Make the directory, then interrupt the whole process group before printing it, as a Ctrl-C
        # while mktemp runs does.
        shim.write_text(f'#!/bin/sh\nd=$("{real}" "$@") || exit 1\nkill -TERM 0\nprintf \'%s\\n\' "$d"\n')
        shim.chmod(0o755)
        env = {**self.env, "PATH": f"{shims}:/usr/bin:/bin"}
        result = subprocess.run(["sh", self.install / HELPER, LOOP], cwd=self.project,
                                capture_output=True, text=True, env=env, start_new_session=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        workflows = self.project / ".scratch/workflows"
        self.assertEqual([p.name for p in workflows.iterdir()], [".gitignore"])
