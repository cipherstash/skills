"""Protection for stack commands that refresh their own leases before pushing."""

import os
from pathlib import Path
import subprocess
import shlex
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[2]
GUARD = ROOT / "plugins/company-skills/skills/stacking-pull-requests/scripts/guard_push.py"


class StackPushGuardTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.cwd = Path(scratch.name)
        self.env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_AUTHOR_NAME="Tester", GIT_AUTHOR_EMAIL="test@example.com",
                        GIT_COMMITTER_NAME="Tester", GIT_COMMITTER_EMAIL="test@example.com")
        self.git("init", "-q", "-b", "topic")
        self.git("init", "-q", "--bare", "remote.git")
        self.git("remote", "add", "origin", str(self.cwd / "remote.git"))
        self.commit("base")
        self.base = self.git("rev-parse", "HEAD")
        self.git("push", "origin", "topic")
        self.hooks = self.cwd / "hooks"
        self.hooks.mkdir()
        self.git("config", "core.hooksPath", "hooks")

    def command(self, *args):
        return subprocess.run(args, cwd=self.cwd, env=self.env, capture_output=True, text=True)

    def git(self, *args):
        result = self.command("git", *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def commit(self, message):
        self.git("commit", "-q", "--allow-empty", "-m", message)

    def fake_gh(self, script):
        path = self.cwd / "gh"
        path.write_text("#!/bin/sh\n" + script)
        path.chmod(0o755)
        self.env["PATH"] = str(self.cwd) + os.pathsep + os.environ["PATH"]

    def guarded(self, operation, leases, *options):
        lease_file = self.cwd / "stack leases"
        lease_file.write_text("\n".join(leases) + "\n")
        return self.command(sys.executable, GUARD, operation, lease_file, *options)

    def guard(self, expected, *command):
        self.fake_gh("exec " + shlex.join(command))
        return self.guarded("push", [expected])

    def test_submit_uses_fixed_command_and_persisted_lease(self):
        lease_file = self.cwd / "stack leases"
        result = self.command(sys.executable, GUARD, "record", "topic")
        self.assertEqual(result.returncode, 0, result.stderr)
        lease_file.write_text(result.stdout)
        self.fake_gh('printf "%s\\n" "$@"')
        result = self.command(sys.executable, GUARD, "submit", lease_file)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["stack", "submit", "--auto", "--remote", "origin"])

    def test_guard_refuses_generic_command_and_unrecognised_options(self):
        self.fake_gh("echo invoked > ran")
        result = self.command(sys.executable, GUARD, "topic=" + self.base, "--", "gh", "stack", "submit")
        self.assertNotEqual(result.returncode, 0)
        result = self.guarded("push", ["topic=" + self.base], "--no-atomic")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.cwd / "ran").exists())

    def test_empty_lease_file_stops_before_gh(self):
        self.fake_gh("echo invoked > ran")
        result = self.guarded("sync", [])
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.cwd / "ran").exists())

    def install_hook(self, name, script):
        path = self.hooks / name
        path.write_text("#!/bin/sh\n" + script)
        path.chmod(0o755)

    def test_record_checks_ancestry_before_accepting_first_remote_tip(self):
        self.commit("collaborator")
        self.git("push", "origin", "topic")
        self.git("switch", "-C", "topic", self.base)
        self.commit("unpublished")
        result = self.command(sys.executable, GUARD, "record", "topic", "new")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("must contain origin", result.stderr)
        self.git("rebase", "origin/topic")
        result = self.command(sys.executable, GUARD, "record", "topic", "new")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["topic=" + self.git("rev-parse", "origin/topic"), "new="])

    def test_swallowed_failure_of_hook_still_fails_outer_command(self):
        result = self.guard("new=", "sh", "-c", "git switch -c unexpected && git push origin unexpected || true")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unexpected ref", result.stderr)
        self.assertEqual(self.git("ls-remote", "origin", "refs/heads/unexpected"), "")

    def test_refuses_freshened_cli_lease_and_preserves_every_branch(self):
        self.commit("collaborator")
        remote_tip = self.git("rev-parse", "HEAD")
        self.git("push", "origin", "topic")
        self.git("switch", "-C", "topic", self.base)
        self.commit("rewrite")
        self.git("branch", "new")
        self.fake_gh(shlex.join(["git", "push", "--atomic", "origin",
                                 "--force-with-lease=topic:" + remote_tip, "topic", "new"]))
        result = self.guarded("push", ["topic=" + self.base, "new="])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("refs/heads/topic", result.stderr)
        self.assertEqual(self.git("ls-remote", "--heads", "origin"), remote_tip + "\trefs/heads/topic")

    def test_chains_relative_hook_with_input_and_propagates_rejection(self):
        self.commit("new")
        self.install_hook("pre-push", 'echo "$1" > seen-remote\ncat > seen-input\nexit 1\n')
        result = self.guard("topic=" + self.base, "git", "push", "origin", "topic")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.cwd / "seen-remote").read_text().strip(), "origin")
        self.assertIn("refs/heads/topic " + self.base, (self.cwd / "seen-input").read_text())
        self.assertEqual(self.git("ls-remote", "origin", "refs/heads/topic").split()[0], self.base)

    def test_allows_absent_branch_and_preserves_other_hooks(self):
        self.install_hook("post-checkout", 'echo called > saw-checkout\n')
        result = self.guard("new=", "sh", "-c", "git switch -c new && git push origin new")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.cwd / "saw-checkout").exists())
        self.assertEqual(self.git("ls-remote", "origin", "refs/heads/new").split()[0], self.base)


if __name__ == "__main__":
    unittest.main()
