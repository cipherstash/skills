"""Check the decision tables and filesystem command the in-session runner follows."""

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "plugins/company-skills/skills/implement-tickets"
REFERENCE = SKILL / "references/in-session.md"


def decision_rows():
    resuming = REFERENCE.read_text().split("\n## Resuming\n", 1)[1]
    return dict(tuple(cell.strip() for cell in line.strip("|").split("|"))
                for line in resuming.splitlines() if line.startswith("|"))


class InSessionResumeTests(unittest.TestCase):
    def test_fix_started_resume_decisions(self):
        rows = decision_rows()
        for condition, action in (
            ("Fix has no stop reason", "Resume Fix"),
            ("Current head equals `fixed`", "Keep the completed Fix"),
            ("Current head equals the verified head published by this run's Stack", "Keep the completed Fix and report the rebase"),
            ("Any other head", "Run Fix on the current head"),
        ):
            self.assertEqual(rows.get(condition), action, condition)
        self.assertIn("Once Fix has started, keep Review, Post and the CI read complete", REFERENCE.read_text())

    def test_stack_waits_for_all_ticket_results(self):
        self.assertIn("Wait until every ticket's fix loop has returned or failed", REFERENCE.read_text())

    def test_stack_skips_incomplete_and_single_pr_lines(self):
        text = REFERENCE.read_text()
        self.assertIn("A planned ticket has no pull request. The Stack phase cannot publish the complete line.", text)
        self.assertIn("With one entry, skip the rebase and publication", text)
        self.assertIn("Still do step 7", text)

    def test_old_layout_is_rebuilt_before_writing_issue_lines(self):
        text = REFERENCE.read_text().split("## Resuming", 1)[1]
        self.assertIn("saved layout has `closes` instead of `issueNumbers`", text)
        self.assertIn("rerun Plan and `ticket_line.py layout` before any write", text)
        self.assertIn("clear `stack.bottomClosuresVerified`", text)

    def test_common_directory_command_returns_an_absolute_shared_path(self):
        command = re.search(r"`(git rev-parse [^`]*--git-common-dir)`", REFERENCE.read_text())[1].split()
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory) / "repo"
            linked = Path(directory) / "linked"
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                            "-c", "commit.gpgSign=false", "commit", "--allow-empty", "-qm", "root"],
                           cwd=repo, check=True)
            subprocess.run(["git", "worktree", "add", "-q", "--detach", str(linked)], cwd=repo, check=True)
            for checkout in (repo, linked):
                path = subprocess.check_output(command, cwd=checkout, text=True).strip()
                self.assertEqual(Path(path), (repo / ".git").resolve())

    def test_ticket_selector_scopes_the_ledger(self):
        text = REFERENCE.read_text()
        self.assertIn("tickets-12-13.json", text)
        self.assertIn("tickets-12-14.json", text)
        self.assertIn("Reuse the ledger only when the saved settings match", text)
