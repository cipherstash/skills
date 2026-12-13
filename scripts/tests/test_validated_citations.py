"""Check public citations against the audited Git tree, including after the checkout changes."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = (Path(__file__).resolve().parents[2] / "plugins/company-skills/skills/review-resolve"
          / "scripts/validated_citations.py")


class ValidatedCitationsTest(unittest.TestCase):
    def test_only_real_text_lines_at_the_given_commit_are_emitted(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()

            git("init", "-q")
            (repo / "src").mkdir()
            path = repo / "src/foo_key"
            path.write_bytes(b"one\r\ntwo")
            (repo / "empty").touch()
            (repo / "binary").write_bytes(b"a\0b\n")
            (repo / "link").symlink_to("src/foo_key")
            (repo / "lines").write_bytes(b"text\n" * 12)
            git("add", ".")
            git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
            head = git("rev-parse", "HEAD")
            path.write_text("only one line")
            (repo / "untracked").write_text("outside commit")
            candidates = [
                "link:1", "empty:1", "binary:1", "untracked:1", "src/foo_key:3",
                "../src/foo_key:1", "/src/foo_key:1", "src//foo_key:1", "src/foo_key:01",
                "src/foo_key:2", "src/foo_key:2", "src/foo_key:1", "https://example.org:1",
                "src/foo_key:2 additional prose", *(f"lines:{n}" for n in range(1, 14)),
            ]
            result = subprocess.run([sys.executable, SCRIPT, head], cwd=repo / "src", check=True,
                                    input="\n".join(candidates), text=True, capture_output=True)
            self.assertEqual(result.stdout.splitlines(),
                             ["src/foo_key:2", "src/foo_key:1", *(f"lines:{n}" for n in range(1, 7))])
            for invalid in ("HEAD", "aaaaaaa"):
                result = subprocess.run([sys.executable, SCRIPT, invalid], cwd=repo,
                                        input="src/foo_key:1", text=True, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
