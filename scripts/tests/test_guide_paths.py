"""Exercise guide discovery and freshness across filenames and Git checkout settings."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_build_guides import Checkout, OUTPUT, TEMPLATE


class GuidePathTests(unittest.TestCase):
    def test_check_finds_orphans_at_every_path_the_build_accepts(self):
        for path in ("references/plain.md", "references/check suite.md", ".hidden/checks.md", "node_modules/checks.md"):
            with self.subTest(path=path):
                checkout = Checkout(self)
                template = f"templates/skills/golang-practices/{path}"
                output = f"plugins/company-skills/skills/golang-practices/{path}"
                checkout.write({template: "# Check suite\n"})
                result = checkout.run()
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                rendered = (checkout.root / output).read_bytes()
                (checkout.root / template).unlink()

                result = checkout.run("--check")

                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(f"orphaned: {output} names {template}", result.stderr)
                self.assertEqual((checkout.root / output).read_bytes(), rendered)

    def test_clean_checkout_with_autocrlf_enabled_is_fresh(self):
        checkout = Checkout(self)
        checkout.write({TEMPLATE: "# Check suite\n"})
        built = checkout.run()
        self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        self.git(checkout.root, "init", "-q")
        self.git(checkout.root, "-c", "core.autocrlf=false", "add", ".")
        self.git(
            checkout.root,
            "-c", "user.name=Guide Test", "-c", "user.email=guides@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-qm", "Add guides",
        )
        with tempfile.TemporaryDirectory() as directory:
            clone = Path(directory) / "clone"
            self.git(Path(directory), "clone", "-q", "-c", "core.autocrlf=true", str(checkout.root), str(clone))
            self.assertEqual(self.git(clone, "status", "--porcelain"), "")
            guide = clone / OUTPUT
            before = guide.read_bytes()
            self.assertIn(b"\r\n", before, "Git did not convert the fixture's line endings")
            result = self.run_build(clone, "--check")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(guide.read_bytes(), before, "check changed the checkout")

            guide.write_bytes(before.replace(b"# Check suite", b"# Edited suite"))
            result = self.run_build(clone, "--check")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn(f"stale: {OUTPUT}", result.stderr)

            result = self.run_build(clone)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(guide.read_bytes(), before.replace(b"\r\n", b"\n"))

    def run_build(self, root, *args):
        return subprocess.run(
            [sys.executable, "scripts/build_guides.py", *args],
            cwd=root, capture_output=True, text=True, timeout=60,
        )

    def git(self, root, *args):
        result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout
