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

    def test_fresh_parent_and_child_reports_are_private(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ("parent", "child"):
                with self.subTest(name=name):
                    path = Path(directory) / f"{name}.report.md"
                    result = self.write(path)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
                    self.assertEqual(path.read_bytes(), b"complete report\n")

    def test_interrupted_replacement_preserves_previous_report_until_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ("parent", "child"):
                with self.subTest(name=name):
                    path = Path(directory) / f"{name}.report.md"
                    path.write_bytes(b"previous report")
                    path.chmod(0o600)
                    with subprocess.Popen(
                        [sys.executable, str(WRITER), "write", str(path), "--replace-verified"],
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
                    self.assertEqual(path.read_bytes(), b"previous report")
                    result = self.write(path, "--replace-verified")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(path.read_bytes(), b"complete report\n")
                    self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
                    self.assertTrue(staged.exists())
                    staged.unlink()

    def test_permission_and_collision_refusals_preserve_existing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("parent", "child"):
                with self.subTest(name=name):
                    path = root / f"{name}.report.md"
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
