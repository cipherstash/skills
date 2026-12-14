"""Protection for force-pushes: stack commands that refresh their own leases, and a single branch."""

import os
from pathlib import Path
import subprocess
import shlex
import sys
from tempfile import TemporaryDirectory
import unittest


GUARD = Path(__file__).resolve().parents[1] / "scripts" / "guard_push.py"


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

    def test_the_lease_holds_where_origin_is_claude_codes_proxy(self):
        proxy = "http://local_proxy@127.0.0.1:41729/git/o/r"
        self.git("config", f"url.{self.cwd / 'remote.git'}.insteadOf", proxy)
        self.git("config", "remote.origin.url", proxy)
        lease_file = self.cwd / "lease"
        lease_file.write_text(self.command(sys.executable, GUARD, "record", "topic").stdout)
        self.git("commit", "-q", "--amend", "--allow-empty", "-m", "rewritten")
        result = self.command(sys.executable, GUARD, "push-branch", lease_file)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git("ls-remote", "origin", "refs/heads/topic").split()[0], self.git("rev-parse", "HEAD"))
        self.git("commit", "-q", "--amend", "--allow-empty", "-m", "rewritten again")
        self.assertNotEqual(self.command(sys.executable, GUARD, "push-branch", lease_file).returncode, 0)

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

    def record(self, *args):
        result = self.command(sys.executable, GUARD, "record", *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.splitlines()

    def remote_tip(self, branch="topic", remote="origin"):
        return self.git("ls-remote", remote, "refs/heads/" + branch).partition("\t")[0]

    def rewrite(self, message="rewrite"):
        self.git("commit", "-q", "--amend", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def test_single_branch_force_push_replaces_the_recorded_commit(self):
        lease = self.record("topic")
        new = self.rewrite()
        result = self.guarded("push-branch", lease)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.remote_tip(), new)
        self.assertEqual(result.stdout.splitlines(), ["topic=" + new], "stdout is the lease for the next push")

    def test_single_branch_force_push_is_refused_after_someone_else_pushed(self):
        lease = self.record("topic")
        self.commit("collaborator")
        theirs = self.git("rev-parse", "HEAD")
        # The push also refreshes origin/topic, which a bare --force-with-lease would compare with.
        self.git("push", "origin", "topic")
        self.git("reset", "-q", "--hard", self.base)
        self.rewrite()
        result = self.guarded("push-branch", lease)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("stale info", result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(self.remote_tip(), theirs)

    def test_single_new_branch_is_refused_once_someone_else_created_it(self):
        self.git("branch", "new")
        lease = self.record("new")
        self.assertEqual(lease, ["new="])
        self.git("push", "origin", "topic:new")
        self.commit("mine")
        self.git("branch", "-f", "new", "topic")
        result = self.guarded("push-branch", lease)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.remote_tip("new"), self.base)

    def test_single_branch_on_a_fork_under_another_local_name(self):
        self.git("init", "-q", "--bare", "fork.git")
        fork = str(self.cwd / "fork.git")
        self.git("push", fork, "topic:main")
        self.git("switch", "-c", "contributor/main")
        options = ("--remote", fork, "--source", "contributor/main")
        lease = self.record("main", *options)
        self.assertEqual(lease, ["main=" + self.base])
        new = self.rewrite()
        result = self.guarded("push-branch", lease, *options)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.remote_tip("main", fork), new)
        self.assertEqual(self.git("ls-remote", "--heads", "origin"), self.base + "\trefs/heads/topic", "origin is untouched")

    def test_single_branch_runs_the_repository_hook(self):
        lease = self.record("topic")
        self.rewrite()
        self.install_hook("pre-push", "exit 1\n")
        self.assertNotEqual(self.guarded("push-branch", lease).returncode, 0)
        self.assertEqual(self.remote_tip(), self.base)

    def test_hook_output_stays_out_of_the_next_lease(self):
        lease = self.record("topic")
        self.install_hook("pre-push", "echo running checks\n")
        for message in ("first rewrite", "second rewrite"):
            new = self.rewrite(message)
            result = self.guarded("push-branch", lease)
            self.assertEqual(result.returncode, 0, result.stderr)
            lease = result.stdout.splitlines()
            self.assertEqual(lease, ["topic=" + new])
            self.assertIn("running checks", result.stderr)
        self.assertEqual(self.remote_tip(), new)

    def test_push_branch_takes_exactly_one_lease(self):
        self.git("branch", "other")
        result = self.guarded("push-branch", ["topic=" + self.base, "other="])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("one branch", result.stderr)


if __name__ == "__main__":
    unittest.main()
