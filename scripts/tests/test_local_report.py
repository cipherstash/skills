import fcntl
import os
from pathlib import Path
import stat
import subprocess
import sys
import time
import tempfile
import unittest


WRITER = (Path(__file__).resolve().parents[2] /
          "plugins/company-skills/skills/run-report/scripts/local_report.py")


class LocalReportTest(unittest.TestCase):
    def write(self, path, *args):
        return subprocess.run(
            [sys.executable, str(WRITER), "write", str(path), *args],
            input=b"complete report\n", capture_output=True, umask=0,
        )

    def verify(self, path):
        return subprocess.run(
            [sys.executable, str(WRITER), "verify", str(path)],
            capture_output=True,
        )

    def attribute(self, path):
        return subprocess.run(
            [sys.executable, str(WRITER), "attribute", str(path)],
            capture_output=True,
        )

    def test_stale_attribution_preserves_replacement(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "report.md"
            path.write_bytes(b"previous report")
            path.chmod(0o644)
            attribution = self.attribute(path)
            self.assertEqual(attribution.returncode, 0, attribution.stderr)
            other = path.with_suffix(".other")
            other.write_bytes(b"unrelated")
            other.replace(path)
            self.assertNotEqual(
                self.write(path, "--replace-verified", attribution.stderr.decode().strip()).returncode, 0,
            )
            self.assertEqual(path.read_bytes(), b"unrelated")

    @unittest.skipUnless(sys.platform == "darwin", "macOS ACLs")
    def test_inherited_acl_refuses_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(
                ["chmod", "+a", "everyone allow read,file_inherit,only_inherit", str(root)],
                check=True,
            )
            path = root / "report.md"
            result = self.write(path)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"ACL", result.stderr)
            self.assertEqual(list(root.iterdir()), [])
            path.write_bytes(b"legacy")
            path.chmod(0o600)
            self.assertNotEqual(self.verify(path).returncode, 0)

    @unittest.skipUnless(sys.platform == "darwin", "macOS ACLs")
    def test_verify_refuses_file_acl_at_mode_0600(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "report.md"
            path.write_bytes(b"legacy")
            path.chmod(0o600)
            subprocess.run(["chmod", "+a", "everyone allow read", str(path)], check=True)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertIn(b"ACL", self.verify(path).stderr)

    def test_write_waits_for_competing_writer(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "report.md"
            lock = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                fcntl.flock(lock, fcntl.LOCK_EX)
                with tempfile.TemporaryFile() as report:
                    report.write(b"complete report")
                    report.seek(0)
                    with subprocess.Popen(
                        [sys.executable, str(WRITER), "write", str(path)],
                        stdin=report,
                    ) as process:
                        try:
                            with self.assertRaises(subprocess.TimeoutExpired):
                                process.wait(timeout=0.25)
                            self.assertEqual(list(path.parent.iterdir()), [])
                        finally:
                            fcntl.flock(lock, fcntl.LOCK_UN)
                        self.assertEqual(process.wait(timeout=5), 0)
                self.assertEqual(path.read_bytes(), b"complete report")
            finally:
                os.close(lock)

    def test_fresh_report_is_private(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "report.md"
            result = self.write(path)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(path.read_bytes(), b"complete report\n")
            verified = self.verify(path)
            self.assertEqual(verified.returncode, 0, verified.stderr)

    def test_interrupted_replacement_preserves_previous_report_until_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "report.md"
            path.write_bytes(b"previous report")
            path.chmod(0o644)
            attributed = self.attribute(path)
            self.assertEqual(attributed.returncode, 0, attributed.stderr)
            self.assertEqual(attributed.stdout, b"previous report")
            token = attributed.stderr.decode().strip()
            self.assertNotEqual(self.verify(path).returncode, 0)
            with subprocess.Popen(
                [sys.executable, str(WRITER), "write", str(path), "--replace-verified", token],
                stdin=subprocess.PIPE, umask=0,
            ) as process:
                try:
                    process.stdin.write(b"x" * 65536)
                    process.stdin.flush()
                    deadline = time.monotonic() + 5
                    while not list(Path(directory).glob(".report-*")):
                        self.assertLess(time.monotonic(), deadline)
                        time.sleep(0.01)
                    staged = next(Path(directory).glob(".report-*"))
                    self.assertEqual(stat.S_IMODE(staged.stat().st_mode), 0o600)
                finally:
                    process.kill()
                    process.wait()
                    process.stdin.close()
            self.assertEqual(path.read_bytes(), b"previous report")
            result = self.write(path, "--replace-verified", token)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(path.read_bytes(), b"complete report\n")
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            verified = self.verify(path)
            self.assertEqual(verified.returncode, 0, verified.stderr)
            self.assertTrue(staged.exists())
            staged.unlink()

    def test_permission_and_collision_refusals_preserve_existing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            path = root / "report.md"
            path.write_bytes(b"unrelated")
            path.chmod(0o644)
            result = subprocess.run(
                [sys.executable, str(WRITER), "verify", str(path)],
                capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"0600", result.stderr)
            self.assertNotEqual(self.write(path).returncode, 0)
            self.assertEqual(path.read_bytes(), b"unrelated")
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o644)
            denied = root / "denied"
            denied.mkdir(mode=0o500)
            try:
                self.assertNotEqual(self.write(denied / path.name).returncode, 0)
                self.assertFalse((denied / path.name).exists())
            finally:
                denied.chmod(0o700)
                denied.rmdir()
