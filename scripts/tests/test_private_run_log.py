import io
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

    def test_create_refuses_invalid_header_without_reserving_path(self):
        for header in ("", "header\n", "\n\nbody", "x" * 16_383 + "\n\n"):
            with self.subTest(header=repr(header[:20])):
                result = self.run_log("create", header)
                self.assertFalse(self.path.exists())
                self.assertIn("log needs a header", result.stderr)
        result = self.run_log("create", "header\n\n")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_setgid_directory_remains_owner_only(self):
        if sys.platform == "linux":
            self.path.parent.parent.chmod(0o2700)
            result = self.run_log("create", "header\n\n")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o2700)
        else:
            # Hosts without setgid inheritance may also clear the bit on chmod.
            open_log = runpy.run_path(str(SCRIPT))["open_log"]
            real_fstat = os.fstat

            def setgid_directory(fd):
                info = real_fstat(fd)
                if stat.S_ISDIR(info.st_mode):
                    return SimpleNamespace(st_mode=info.st_mode | stat.S_ISGID, st_uid=info.st_uid)
                return info

            with patch("os.fstat", side_effect=setgid_directory):
                with patch("sys.stdin", SimpleNamespace(buffer=io.BytesIO(b"header\n\n"))):
                    open_log(self.path, True, None)
        info = self.path.stat()
        for operation in ("inspect", "append"):
            result = self.run_log(operation, "entry\n", info)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.path.read_text(), "header\n\nentry\n")

    def test_refuses_symlinked_log_directory(self):
        target = self.path.parent.with_name("target")
        target.mkdir(mode=0o700)
        self.path.parent.symlink_to(target, target_is_directory=True)
        result = self.run_log("create", "header\n\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(list(target.iterdir()), [])

    def test_refuses_wrong_owner_directory(self):
        self.path.parent.mkdir(mode=0o700)
        open_log = runpy.run_path(str(SCRIPT))["open_log"]
        info = self.path.parent.stat()
        wrong_owner = SimpleNamespace(st_mode=info.st_mode, st_uid=info.st_uid + 1)
        with patch("os.fstat", return_value=wrong_owner):
            with patch("sys.stdin", SimpleNamespace(buffer=io.BytesIO(b"header\n\n"))):
                with self.assertRaisesRegex(PermissionError, "log directory must be private"):
                    open_log(self.path, True, None)
        self.assertFalse(self.path.exists())

    def test_inspect_refuses_unbounded_header(self):
        self.path.parent.mkdir(mode=0o700)
        self.path.touch(mode=0o600)
        self.path.write_bytes(b"x" * 16_383 + b"\n\n")
        result = self.run_log("inspect", "")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_inspect_refuses_symlinked_log(self):
        self.assertEqual(self.run_log("create", "header\n\n").returncode, 0)
        target = self.path.rename(self.path.with_suffix(".saved"))
        self.path.symlink_to(target)
        result = self.run_log("inspect", "")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_inspect_refuses_replaced_private_file(self):
        self.assertEqual(self.run_log("create", "original\n\n").returncode, 0)
        original = self.path.stat()
        self.path.rename(self.path.with_suffix(".saved"))
        self.assertEqual(self.run_log("create", "replacement\n\n").returncode, 0)
        result = self.run_log("inspect", "", original)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_create_private_log_under_permissive_umask(self):
        result = self.run_log("create", "header\n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(self.path.read_bytes(), b"header\n\n")

    def test_resume_refuses_replaced_private_file(self):
        self.assertEqual(self.run_log("create", "original\n\n").returncode, 0)
        original = self.path.stat()
        self.path.rename(self.path.with_suffix(".saved"))
        self.assertEqual(self.run_log("create", "unrelated\n\n").returncode, 0)
        result = self.run_log("append", "sensitive\n", original)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.path.read_text(), "unrelated\n\n")

    def test_resume_verified_owner_only_log(self):
        self.assertEqual(self.run_log("create", "header\n\n").returncode, 0)
        result = self.run_log("append", "entry\n", self.path.stat())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.path.read_text(), "header\n\nentry\n")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)

    def test_unsafe_destinations_are_preserved(self):
        self.assertEqual(self.run_log("create", "original\n\n").returncode, 0)
        self.path.chmod(0o644)
        result = self.run_log("append", "sensitive\n", self.path.stat())
        self.assertIn("Private run log unavailable", result.stderr)
        self.assertEqual(self.path.read_text(), "original\n\n")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o644)
        target = self.path.rename(self.path.with_suffix(".saved"))
        self.path.symlink_to(target)
        self.assertNotEqual(self.run_log("append", "sensitive\n", target.stat()).returncode, 0)
        self.assertNotEqual(self.run_log("create", "sensitive\n\n").returncode, 0)
        self.assertEqual(target.read_text(), "original\n\n")

    def test_missing_log_requires_exclusive_replacement(self):
        self.assertEqual(self.run_log("create", "header\n\n").returncode, 0)
        original = self.path.stat()
        self.path.unlink()
        self.assertNotEqual(self.run_log("append", "sensitive\n", original).returncode, 0)
        self.assertFalse(self.path.exists())
        self.path = self.path.with_name("replacement.log.md")
        self.assertEqual(self.run_log("create", "replacement\n\n").returncode, 0)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)

    def test_permission_refusal_does_not_write(self):
        self.assertEqual(self.run_log("create", "original\n\n").returncode, 0)
        original = self.path.stat()
        self.path.chmod(0o400)
        result = self.run_log("append", "sensitive\n", original)
        self.assertIn("Private run log unavailable", result.stderr)
        self.assertEqual(self.path.read_text(), "original\n\n")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o400)

    def test_create_under_restrictive_umask(self):
        result = self.run_log("create", "header\n\n", umask=0o777)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)

    def test_refuses_unsafe_log_directory(self):
        self.path.parent.mkdir(mode=0o755)
        self.path.parent.chmod(0o755)
        result = self.run_log("create", "header\n\n")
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
        self.assertEqual(self.run_log("create", "original\n\n").returncode, 0)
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
        self.assertEqual(self.path.read_text(), "original\n\n")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)

    def test_resume_refuses_multiple_hard_links(self):
        self.assertEqual(self.run_log("create", "original\n\n").returncode, 0)
        alias = self.path.with_suffix(".alias")
        os.link(self.path, alias)
        result = self.run_log("append", "sensitive\n", self.path.stat())
        self.assertIn("Private run log unavailable", result.stderr)
        self.assertEqual(alias.read_text(), "original\n\n")
        self.assertEqual(stat.S_IMODE(alias.stat().st_mode), 0o600)
