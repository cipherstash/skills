"""Check the decision tables and filesystem command the in-session runner follows."""

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "plugins/company-skills/skills/implement-tickets"
REFERENCE = SKILL / "references/in-session.md"
SCRIPT = SKILL / "workflows/implement-tickets.js"


def decision_rows():
    return dict(tuple(cell.strip() for cell in line.strip("|").split("|"))
                for line in REFERENCE.read_text().splitlines() if line.startswith("|"))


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
        self.assertIn("Once Fix has started, keep Review, Post and the CI wait complete", REFERENCE.read_text())

    def test_stack_waits_for_all_ticket_results(self):
        self.assertIn("await Promise.all(inScope.map(t => finishTicket", SCRIPT.read_text())
        self.assertIn("Wait until every ticket's fix loop has returned or failed", REFERENCE.read_text())

    def test_stack_skips_incomplete_and_single_pr_lines(self):
        source = SCRIPT.read_text()
        deviation = re.search(r"note\(null, 'stack', 'deviation', \['(A planned ticket[^']+)'", source)[1]
        text = REFERENCE.read_text()
        self.assertIn(deviation, text)
        self.assertIn("For a complete line of one PR, skip Stack", text)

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
