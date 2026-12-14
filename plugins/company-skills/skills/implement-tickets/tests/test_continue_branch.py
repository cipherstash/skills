import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "continue_branch.py"


class ContinueBranchTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.org")
        self.git("config", "commit.gpgsign", "false")
        self.git("commit", "--allow-empty", "-m", "base")
        self.git("init", "--bare", str(self.root / ".git" / "remote"))
        self.git("remote", "add", "origin", str(self.root / ".git" / "remote"))
        self.git("push", "origin", "HEAD:main", "HEAD:ticket")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, check=True,
                              capture_output=True, text=True).stdout.strip()

    def resume(self):
        return subprocess.run([sys.executable, str(SCRIPT), "main", "ticket"],
                              cwd=self.root, capture_output=True, text=True)

    def test_creates_then_fast_forwards_local_branch(self):
        result = self.resume()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), self.git("rev-parse", "HEAD"))
        self.git("switch", "main")
        self.git("commit", "--allow-empty", "-m", "next")
        self.git("push", "origin", "HEAD:ticket")
        result = self.resume()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git("branch", "--show-current"), "ticket")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.git("rev-parse", "main"))

    def test_fast_forward_preserves_colliding_ignored_file(self):
        self.git("switch", "-c", "ticket")
        self.git("switch", "main")
        private = self.root / "local.env"
        private.write_text("upstream")
        self.git("add", "local.env")
        self.git("commit", "-m", "track config")
        self.git("push", "origin", "HEAD:ticket")
        self.git("switch", "ticket")
        (self.root / ".git/info/exclude").write_text("local.env\n")
        private.write_text("local")
        before = self.git("rev-parse", "HEAD")
        self.assertNotEqual(self.resume().returncode, 0)
        self.assertEqual(self.git("rev-parse", "HEAD"), before)
        self.assertEqual(private.read_text(), "local")

    def test_unpublished_commits_and_dirty_tree_are_preserved(self):
        self.git("switch", "-c", "ticket")
        self.git("commit", "--allow-empty", "-m", "local")
        tip = self.git("rev-parse", "HEAD")
        self.git("switch", "main")
        self.assertNotEqual(self.resume().returncode, 0)
        self.assertEqual(self.git("branch", "--show-current"), "main")
        self.assertEqual(self.git("rev-parse", "ticket"), tip)
        (self.root / "notes").write_text("keep")
        self.assertIn("uncommitted changes", self.resume().stderr)
        self.assertEqual((self.root / "notes").read_text(), "keep")
