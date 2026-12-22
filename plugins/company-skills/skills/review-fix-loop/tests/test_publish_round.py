"""Publish a fix round through publish_round.py against real Git repositories and bare remotes.

Signing uses a stand-in gpg program, so the tests need no keys. FAKE_GPG_VERIFY=bad makes it
report every signature as bad, and FAKE_GPG_VERIFY=none makes it print no status, so Git reads
the commit as unsigned.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "publish_round.py"

# A git that fails the second `git ls-remote` it runs and passes every other command to Git.
FLAKY_GIT = textwrap.dedent("""\
    #!{python}
    import os, subprocess, sys
    if "ls-remote" in sys.argv[1:]:
        counter = {counter!r}
        calls = int(open(counter).read()) + 1 if os.path.exists(counter) else 1
        open(counter, "w").write(str(calls))
        if calls == 2:
            sys.stderr.write("fatal: the remote hung up\\n")
            sys.exit(128)
    sys.exit(subprocess.call([{git!r}, *sys.argv[1:]]))
""")

FAKE_GPG = textwrap.dedent("""\
    #!{python}
    import os, sys
    args = sys.argv[1:]
    sys.stdin.buffer.read()
    if "--verify" in args:
        if os.environ.get("FAKE_GPG_VERIFY") == "bad":
            print("[GNUPG:] BADSIG ABCDEF0123456789 Test")
            sys.exit(1)
        if os.environ.get("FAKE_GPG_VERIFY") == "none":
            sys.exit(0)
        print("[GNUPG:] GOODSIG ABCDEF0123456789 Test")
        print("[GNUPG:] TRUST_ULTIMATE 0 pgp")
        sys.exit(0)
    if os.environ.get("FAKE_GPG_SIGN") == "fail":
        sys.exit(2)
    sys.stderr.write("[GNUPG:] SIG_CREATED D 1 8 00 0 ABCDEF0123456789\\n")
    print("-----BEGIN PGP SIGNATURE-----\\n\\nZmFrZQ==\\n-----END PGP SIGNATURE-----")
""")


class PublishRoundTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        gpg = self.root / "fake-gpg"
        gpg.write_text(FAKE_GPG.format(python=sys.executable))
        gpg.chmod(0o755)
        self.env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        GIT_AUTHOR_NAME="Test", GIT_COMMITTER_NAME="Test",
                        GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_EMAIL="test@example.org")
        self.env.pop("FAKE_GPG_VERIFY", None)
        self.env.pop("FAKE_GPG_SIGN", None)
        self.remote = self.root / "remote.git"
        self.git(self.root, "init", "--bare", "-b", "main", str(self.remote))
        self.clone = self.root / "clone"
        self.git(self.root, "init", "-b", "main", str(self.clone))
        for key, value in (("user.signingkey", "ABCDEF0123456789"), ("gpg.program", str(gpg)),
                           ("commit.gpgsign", "false")):
            self.git(self.clone, "config", key, value)
        (self.clone / "a.txt").write_text("a\n")
        (self.clone / "b.txt").write_text("b\n")
        self.git(self.clone, "add", ".")
        self.git(self.clone, "commit", "-m", "base")
        self.git(self.clone, "remote", "add", "origin", str(self.remote))
        self.git(self.clone, "push", "origin", "HEAD:refs/heads/feature")
        self.audited = self.git(self.clone, "rev-parse", "HEAD")
        self.worktree = self.root / "round"
        self.git(self.clone, "worktree", "add", "--detach", str(self.worktree), self.audited)

    def git(self, cwd, *args, check=True):
        result = subprocess.run(["git", *args], cwd=cwd, env=self.env, capture_output=True, text=True)
        if check and result.returncode:
            self.fail(f"git {' '.join(args)} failed: {result.stderr}")
        return result.stdout.strip()

    def remote_tip(self, remote=None, branch="feature"):
        return self.git(self.root, "--git-dir", str(remote or self.remote), "rev-parse", f"refs/heads/{branch}")

    def publish(self, *extra, files=("a.txt",), remote="origin", audited=None, branch="feature", worktree=None):
        args = [sys.executable, str(SCRIPT), "publish", "--worktree", str(worktree or self.worktree),
                "--audited-head", audited or self.audited, "--remote", remote, "--branch", branch,
                "--message", "fix: round 1", "--recovery-branch", "review-fix-loop/pr-1-r1-run"]
        for name in files:
            args += ["--file", name]
        result = subprocess.run([*args, *extra], cwd=self.root, env=self.env, capture_output=True, text=True)
        try:
            output = json.loads(result.stdout)
        except ValueError:
            self.fail(f"no JSON on stdout: {result.stdout!r} {result.stderr!r}")
        return result.returncode, output

    def recovery_tip(self):
        return self.git(self.clone, "rev-parse", "--verify", "--quiet", "refs/heads/review-fix-loop/pr-1-r1-run",
                        check=False)

    def assert_kept_not_pushed(self, output, remote_tip):
        self.assertIsNone(output["pushed"])
        self.assertEqual(self.remote_tip(), remote_tip)
        self.assertEqual(output["recoveryBranch"], "review-fix-loop/pr-1-r1-run")
        self.assertEqual(self.recovery_tip(), output["head"])
        self.assertNotEqual(output["head"], self.audited)

    def test_publishes_listed_file_and_prints_remote_tip(self):
        (self.worktree / "a.txt").write_text("fixed\n")
        code, output = self.publish()
        self.assertEqual(code, 0, output)
        self.assertEqual(output["result"], "pushed")
        tip = self.remote_tip()
        self.assertEqual(output["pushed"], tip)
        self.assertEqual(self.git(self.worktree, "rev-parse", "HEAD^"), self.audited)
        self.assertEqual(self.git(self.worktree, "show", "-s", "--format=%G? %s", tip), "G fix: round 1")
        self.assertIsNone(output["recoveryBranch"])
        self.assertEqual(self.recovery_tip(), "")

    def test_staged_but_unlisted_file_stays_out_of_the_commit(self):
        (self.worktree / "a.txt").write_text("fixed\n")
        (self.worktree / "b.txt").write_text("unrelated\n")
        self.git(self.worktree, "add", "b.txt")
        code, output = self.publish()
        self.assertEqual(code, 0, output)
        self.assertEqual(self.git(self.worktree, "show", "--format=", "--name-only", output["pushed"]), "a.txt")
        self.assertEqual(self.git(self.worktree, "diff", "--cached", "--name-only"), "b.txt")

    def test_new_and_deleted_listed_files_are_committed(self):
        (self.worktree / "new.txt").write_text("new\n")
        (self.worktree / "b.txt").unlink()
        code, output = self.publish(files=("new.txt", "b.txt"))
        self.assertEqual(code, 0, output)
        self.assertEqual(self.git(self.worktree, "show", "--format=", "--name-status", output["pushed"]),
                         "D\tb.txt\nA\tnew.txt")

    def test_wrong_head_stops_before_committing_and_names_both_commits(self):
        (self.worktree / "a.txt").write_text("fixed\n")
        self.git(self.worktree, "commit", "-am", "someone else's work")
        moved = self.git(self.worktree, "rev-parse", "HEAD")
        code, output = self.publish()
        self.assertEqual((code, output["result"]), (1, "wrong-head"))
        self.assertIn(moved, output["error"])
        self.assertIn(self.audited, output["error"])
        self.assertEqual(self.git(self.worktree, "rev-parse", "HEAD"), moved)
        self.assertEqual(self.remote_tip(), self.audited)
        self.assertEqual(output["commits"], [])
        self.assertIsNone(output["recoveryBranch"])

    def test_bad_signature_keeps_commit_on_recovery_branch(self):
        self.env["FAKE_GPG_VERIFY"] = "bad"
        (self.worktree / "a.txt").write_text("fixed\n")
        code, output = self.publish()
        self.assertEqual((code, output["result"]), (1, "signature-failed"))
        self.assertEqual(output["signatures"][0]["status"], "B")
        self.assert_kept_not_pushed(output, self.audited)

    def test_unsigned_commit_keeps_commit_on_recovery_branch(self):
        self.env["FAKE_GPG_VERIFY"] = "none"
        (self.worktree / "a.txt").write_text("fixed\n")
        code, output = self.publish()
        self.assertEqual((code, output["result"]), (1, "signature-failed"))
        self.assertEqual([row["status"] for row in output["signatures"]], ["N"])
        self.assertIn("Unsigned", output["error"])
        self.assert_kept_not_pushed(output, self.audited)

    def test_failed_signing_makes_no_commit(self):
        self.env["FAKE_GPG_SIGN"] = "fail"
        (self.worktree / "a.txt").write_text("fixed\n")
        code, output = self.publish()
        self.assertEqual((code, output["result"]), (1, "commit-failed"))
        self.assertEqual(self.git(self.worktree, "rev-parse", "HEAD"), self.audited)
        self.assertEqual(self.remote_tip(), self.audited)

    def test_nothing_to_commit(self):
        code, output = self.publish()
        self.assertEqual((code, output["result"]), (1, "nothing-to-commit"))
        self.assertEqual(self.remote_tip(), self.audited)

    def other_push(self):
        other = self.root / "other"
        self.git(self.root, "clone", "-q", "-b", "feature", str(self.remote), str(other))
        (other / "b.txt").write_text("theirs\n")
        self.git(other, "-c", "commit.gpgsign=false", "commit", "-qam", "their push")
        self.git(other, "push", "-q", "origin", "HEAD:refs/heads/feature")
        return self.remote_tip()

    def test_moved_branch_pushes_nothing_and_returns_branch_moved(self):
        theirs = self.other_push()
        (self.worktree / "a.txt").write_text("fixed\n")
        code, output = self.publish()
        self.assertEqual((code, output["result"]), (3, "branch-moved"))
        self.assertEqual(output["observedTip"], theirs)
        self.assert_kept_not_pushed(output, theirs)
        self.assertEqual(self.git(self.root, "--git-dir", str(self.remote), "log", "--format=%s", "feature"),
                         "their push\nbase")

    def test_refused_push_keeps_commits_and_returns_push_refused(self):
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\necho refused by policy >&2\nexit 1\n")
        hook.chmod(0o755)
        (self.worktree / "a.txt").write_text("fixed\n")
        code, output = self.publish()
        self.assertEqual((code, output["result"]), (3, "push-refused"))
        self.assertIn("refused by policy", output["error"])
        self.assert_kept_not_pushed(output, self.audited)

    def test_descendant_tip_confirms_push(self):
        hook = self.remote / "hooks" / "post-receive"
        hook.write_text("#!/bin/sh\nref=refs/heads/feature\n"
                        "child=$(git commit-tree $ref^{tree} -p $ref -m concurrent) || exit 1\n"
                        "git update-ref $ref $child\n")
        hook.chmod(0o755)
        (self.worktree / "a.txt").write_text("fixed")
        code, output = self.publish()
        self.assertNotEqual(output["head"], self.remote_tip())
        self.assertEqual((code, output["pushed"]), (0, self.remote_tip()))

    def test_failed_recovery_names_worktree(self):
        self.git(self.clone, "branch", "review-fix-loop/pr-1-r1-run/child")
        self.other_push()
        (self.worktree / "a.txt").write_text("fixed")
        code, output = self.publish()
        self.assertEqual((code, output["result"]), (1, "error"))
        self.assertIn(str(self.worktree), output["error"])
        self.assertIsNone(output["recoveryBranch"])

    def test_bad_arguments_print_usage_json(self):
        for args in (["publish"], ["unknown"]):
            with self.subTest(args=args):
                result = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(json.loads(result.stdout)["result"], "usage")

    def test_unverified_tip_keeps_commits_and_reports_the_tip(self):
        # The push lands, then a hook moves the branch back, so the read-back differs.
        hook = self.remote / "hooks" / "post-receive"
        hook.write_text(f"#!/bin/sh\ngit update-ref refs/heads/feature {self.audited}\n")
        hook.chmod(0o755)
        (self.worktree / "a.txt").write_text("fixed\n")
        code, output = self.publish()
        self.assertEqual((code, output["result"]), (1, "unverified"))
        self.assertEqual(output["observedTip"], self.audited)
        self.assert_kept_not_pushed(output, self.audited)

    def test_missing_branch_returns_branch_missing(self):
        (self.worktree / "a.txt").write_text("fixed\n")
        code, output = self.publish(branch="gone")
        self.assertEqual((code, output["result"]), (1, "branch-missing"))
        self.assertIsNone(output["observedTip"])
        self.assertIn("gone", output["error"])
        self.assert_kept_not_pushed(output, self.audited)
        self.assertEqual(self.git(self.root, "--git-dir", str(self.remote), "branch", "--list", "gone"), "")

    def test_failed_read_back_is_retried_once(self):
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        flaky = bin_dir / "git"
        flaky.write_text(FLAKY_GIT.format(python=sys.executable, counter=str(self.root / "ls-remote-calls"),
                                          git=shutil.which("git")))
        flaky.chmod(0o755)
        self.env["PATH"] = f"{bin_dir}{os.pathsep}{self.env['PATH']}"
        (self.worktree / "a.txt").write_text("fixed\n")
        code, output = self.publish()
        self.assertEqual((code, output["result"]), (0, "pushed"), output)
        self.assertEqual(output["pushed"], self.remote_tip())
        self.assertEqual((self.root / "ls-remote-calls").read_text(), "3")

    def test_separate_push_url_is_read_and_pushed_alike(self):
        # origin fetches from the base repository and pushes to the fork, as fix-round.md allows.
        fork = self.root / "fork.git"
        self.git(self.root, "clone", "-q", "--bare", str(self.remote), str(fork))
        self.git(self.clone, "remote", "set-url", "--push", "origin", str(fork))
        self.other_push()  # The base repository's branch moves; the fork's does not.
        base_tip = self.remote_tip()
        (self.worktree / "a.txt").write_text("fixed\n")
        code, output = self.publish()
        self.assertEqual((code, output["result"]), (0, "pushed"), output)
        self.assertEqual(self.remote_tip(fork), output["pushed"])
        self.assertEqual(self.remote_tip(), base_tip)

    def test_fork_pushes_to_the_forks_head_branch(self):
        fork = self.root / "fork.git"
        self.git(self.root, "clone", "-q", "--bare", str(self.remote), str(fork))
        (self.worktree / "a.txt").write_text("fixed\n")
        code, output = self.publish(remote=str(fork))
        self.assertEqual(code, 0, output)
        self.assertEqual(self.remote_tip(fork), output["pushed"])
        self.assertEqual(self.remote_tip(), self.audited)

    def test_failing_check_stops_before_pushing(self):
        (self.worktree / "a.txt").write_text("fixed\n")
        failing = f"{sys.executable} -c 'import sys; sys.exit(4)'"
        code, output = self.publish("--check", f"{sys.executable} -c pass", "--check", failing)
        self.assertEqual((code, output["result"]), (1, "check-failed"))
        self.assertEqual([check["status"] for check in output["checks"]], ["passed", "failed"])
        self.assertEqual(output["checks"][1]["exit"], 4)
        self.assert_kept_not_pushed(output, self.audited)

    def test_checks_run_in_a_shell(self):
        (self.worktree / "a.txt").write_text("fixed\n")
        code, output = self.publish("--check", "true && exit 5")
        self.assertEqual((code, output["result"]), (1, "check-failed"))
        self.assertEqual(output["checks"], [{"command": "true && exit 5", "status": "failed", "exit": 5}])
        code, output = self.publish("--check", 'CHECK_VAR=1 sh -c \'test "$CHECK_VAR" = 1\'',
                                    worktree=self.second_worktree())
        self.assertEqual(code, 0, output)

    def second_worktree(self):
        worktree = self.root / "round2"
        self.git(self.clone, "branch", "-D", "review-fix-loop/pr-1-r1-run")
        self.git(self.clone, "worktree", "add", "--detach", str(worktree), self.audited)
        (worktree / "a.txt").write_text("fixed\n")
        return worktree

    def test_unlisted_change_stops_named_checks(self):
        (self.worktree / "a.txt").write_text("fixed\n")
        (self.worktree / "helper.txt").write_text("needed by a.txt\n")
        code, output = self.publish("--check", f"{sys.executable} -c pass")
        self.assertEqual((code, output["result"]), (1, "unlisted-changes"))
        self.assertIn("helper.txt", output["error"])
        self.assertEqual(output["checks"], [])
        self.assert_kept_not_pushed(output, self.audited)

    def test_unlisted_change_stops_accepted_checks(self):
        (self.worktree / "a.txt").write_text("fixed\n")
        tree = subprocess.run([sys.executable, str(SCRIPT), "tree", "--worktree", str(self.worktree),
                               "--file", "a.txt"], env=self.env, capture_output=True, text=True, check=True)
        (self.worktree / "b.txt").write_text("unlisted edit\n")
        code, output = self.publish("--check", f"{sys.executable} -c pass", "--passed-tree", tree.stdout.strip())
        self.assertEqual((code, output["result"]), (1, "unlisted-changes"))
        self.assertIn("b.txt", output["error"])
        self.assert_kept_not_pushed(output, self.audited)

    def test_unreadable_message_file_prints_usage_json(self):
        (self.worktree / "a.txt").write_text("fixed\n")
        args = [sys.executable, str(SCRIPT), "publish", "--worktree", str(self.worktree), "--audited-head",
                self.audited, "--remote", "origin", "--branch", "feature", "--file", "a.txt",
                "--recovery-branch", "review-fix-loop/pr-1-r1-run", "--message-file"]
        binary = self.root / "binary-message"
        binary.write_bytes(b"\xff\xfe fix")
        for message_file in (self.root / "missing-message", binary):
            result = subprocess.run([*args, str(message_file)], env=self.env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(json.loads(result.stdout)["result"], "usage")
        self.assertEqual(self.remote_tip(), self.audited)

    def test_missing_worktree_prints_usage_json(self):
        code, output = self.publish(worktree=self.root / "no-such-worktree")
        self.assertEqual((code, output["result"]), (2, "usage"))
        self.assertIn("no-such-worktree", output["error"])

    def test_checks_passed_on_the_same_tree_are_accepted(self):
        (self.worktree / "a.txt").write_text("fixed\n")
        tree = subprocess.run([sys.executable, str(SCRIPT), "tree", "--worktree", str(self.worktree),
                               "--file", "a.txt"], env=self.env, capture_output=True, text=True, check=True)
        failing = f"{sys.executable} -c 'import sys; sys.exit(4)'"
        code, output = self.publish("--check", failing, "--passed-tree", tree.stdout.strip())
        self.assertEqual(code, 0, output)
        self.assertEqual(output["checks"][0]["status"], "accepted")
        self.assertEqual(self.git(self.worktree, "rev-parse", "HEAD^{tree}"), tree.stdout.strip())
        self.assertEqual(self.git(self.worktree, "diff", "--cached", "--name-only"), "")

    def test_checks_passed_on_another_tree_run_again(self):
        (self.worktree / "a.txt").write_text("fixed\n")
        failing = f"{sys.executable} -c 'import sys; sys.exit(4)'"
        code, output = self.publish("--check", failing, "--passed-tree", self.audited)
        self.assertEqual((code, output["result"]), (1, "check-failed"))

    def test_existing_recovery_branch_is_a_usage_error(self):
        self.git(self.clone, "branch", "review-fix-loop/pr-1-r1-run")
        (self.worktree / "a.txt").write_text("fixed\n")
        code, output = self.publish()
        self.assertEqual((code, output["result"]), (2, "usage"))
        self.assertEqual(self.git(self.worktree, "rev-parse", "HEAD"), self.audited)

    def test_help_documents_output_fields_and_exit_status(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "publish", "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        for field in ("result", "pushed", "observedTip", "recoveryBranch", "commits", "signatures", "checks",
                      "Exit status", "branch-moved", "push-refused", "branch-missing", "unlisted-changes",
                      "sh -c"):
            self.assertIn(field, result.stdout)


if __name__ == "__main__":
    unittest.main()
