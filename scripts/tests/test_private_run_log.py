import os
import runpy
from types import SimpleNamespace
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "plugins/company-skills/skills/run-report/scripts/private_log.py"
)


class PrivateRunLogTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / "run-report/example.log.md"

    def run_log(self, operation, entry="entry\n", info=None, umask=0):
        identity = [] if info is None else ["--identity", f"{info.st_dev}:{info.st_ino}"]
        return subprocess.run(
            [sys.executable, str(SCRIPT), operation, str(self.path), *identity],
            input=entry,
            text=True,
            capture_output=True,
            umask=umask,
            timeout=3,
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

    def test_create_under_restrictive_umask(self):
        result = self.run_log("create", umask=0o777)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)

    def test_refuses_unsafe_log_directory(self):
        self.path.parent.mkdir(mode=0o755)
        result = self.run_log("create")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.path.exists())
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o755)

    def test_inspect_returns_only_header_with_identity(self):
        header = "Run: example\nStart: today"
        self.assertEqual(self.run_log("create", header + "\n\nsensitive\n").returncode, 0)
        info = self.path.stat()
        result = self.run_log("inspect", "", info)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, f"{info.st_dev}:{info.st_ino}\n{header}\n")

    def test_inspect_refuses_fifo(self):
        self.path.parent.mkdir(mode=0o700)
        os.mkfifo(self.path, mode=0o600)
        result = self.run_log("inspect", "")
        self.assertIn("Private run log unavailable", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_resume_refuses_wrong_owner(self):
        self.assertEqual(self.run_log("create", "original\n").returncode, 0)
        original = self.path.stat()
        open_log = runpy.run_path(str(SCRIPT))["open_log"]
        real_fstat = os.fstat

        def wrong_file_owner(fd):
            info = real_fstat(fd)
            if stat.S_ISREG(info.st_mode):
                return SimpleNamespace(st_mode=info.st_mode, st_uid=info.st_uid + 1)
            return info

        with patch("os.fstat", side_effect=wrong_file_owner):
            with self.assertRaises(PermissionError):
                open_log(self.path, False, f"{original.st_dev}:{original.st_ino}")
        self.assertEqual(self.path.read_text(), "original\n")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)

    def test_resume_refuses_multiple_hard_links(self):
        self.assertEqual(self.run_log("create", "original\n").returncode, 0)
        alias = self.path.with_suffix(".alias")
        os.link(self.path, alias)
        result = self.run_log("append", "sensitive\n", self.path.stat())
        self.assertIn("Private run log unavailable", result.stderr)
        self.assertEqual(alias.read_text(), "original\n")
        self.assertEqual(stat.S_IMODE(alias.stat().st_mode), 0o600)
