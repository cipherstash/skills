"""Check the outgoing range, including when HEAD is detached or supplied explicitly."""

from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/signatures.py"


class SignatureRangeTest(unittest.TestCase):
    def test_unsigned_commit_is_reported_only_when_in_range(self):
        with tempfile.TemporaryDirectory() as directory:
            env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                       GIT_AUTHOR_NAME="Test", GIT_COMMITTER_NAME="Test",
                       GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_EMAIL="test@example.org")

            def run(*args):
                return subprocess.run(args, cwd=directory, env=env, text=True, capture_output=True)

            run("git", "init").check_returncode()
            run("git", "commit", "--allow-empty", "-m", "base").check_returncode()
            run("git", "switch", "--detach").check_returncode()
            run("git", "commit", "--allow-empty", "-m", "unsigned change").check_returncode()
            result = run(sys.executable, SCRIPT, "HEAD^")
            self.assertEqual(result.returncode, 1)
            self.assertRegex(result.stdout, r"^N [0-9a-f]+ Test unsigned change\n$")
            self.assertEqual(run(sys.executable, SCRIPT, "HEAD^", "HEAD^").returncode, 0)
            self.assertNotEqual(run(sys.executable, SCRIPT, "missing-revision").returncode, 0)
