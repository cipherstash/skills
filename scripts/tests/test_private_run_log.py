from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest


SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "plugins/company-skills/skills/run-report/scripts/private_log.py"
)


class PrivateRunLogTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / "run-report/example.log.md"

    def run_log(self, operation, entry="entry\n", info=None):
        identity = [] if info is None else ["--identity", f"{info.st_dev}:{info.st_ino}"]
        return subprocess.run(
            [sys.executable, str(SCRIPT), operation, str(self.path), *identity],
            input=entry,
            text=True,
            capture_output=True,
            umask=0,
        )

    def test_create_empty_private_log_under_permissive_umask(self):
        result = self.run_log("create", "")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(self.path.read_bytes(), b"")

    def test_resume_refuses_replaced_private_file(self):
        self.assertEqual(self.run_log("create", "original\n").returncode, 0)
        original = self.path.stat()
        self.path.rename(self.path.with_suffix(".saved"))
        self.assertEqual(self.run_log("create", "unrelated\n").returncode, 0)
        result = self.run_log("append", "sensitive\n", original)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.path.read_text(), "unrelated\n")

    def test_resume_verified_owner_only_log(self):
        self.assertEqual(self.run_log("create", "header\n").returncode, 0)
        result = self.run_log("append", "entry\n", self.path.stat())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.path.read_text(), "header\nentry\n")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)

    def test_unsafe_destinations_are_preserved(self):
        self.assertEqual(self.run_log("create", "original\n").returncode, 0)
        self.path.chmod(0o644)
        result = self.run_log("append", "sensitive\n", self.path.stat())
        self.assertIn("Private run log unavailable", result.stderr)
        self.assertEqual(self.path.read_text(), "original\n")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o644)
        target = self.path.rename(self.path.with_suffix(".saved"))
        self.path.symlink_to(target)
        self.assertNotEqual(self.run_log("append", "sensitive\n", target.stat()).returncode, 0)
        self.assertNotEqual(self.run_log("create", "sensitive\n").returncode, 0)
        self.assertEqual(target.read_text(), "original\n")

    def test_missing_log_requires_exclusive_replacement(self):
        self.assertEqual(self.run_log("create", "header\n").returncode, 0)
        original = self.path.stat()
        self.path.unlink()
        self.assertNotEqual(self.run_log("append", "sensitive\n", original).returncode, 0)
        self.assertFalse(self.path.exists())
        self.path = self.path.with_name("replacement.log.md")
        self.assertEqual(self.run_log("create", "replacement\n").returncode, 0)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)

    def test_permission_refusal_does_not_write(self):
        self.assertEqual(self.run_log("create", "original\n").returncode, 0)
        original = self.path.stat()
        self.path.chmod(0o400)
        result = self.run_log("append", "sensitive\n", original)
        self.assertIn("Private run log unavailable", result.stderr)
        self.assertEqual(self.path.read_text(), "original\n")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o400)
