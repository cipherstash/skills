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

    def test_progress_file_is_found_again_from_the_same_working_tree(self):
        # #350: the progress file moved from the git directory to the working tree's .scratch/ folder.
        # A command typed again in the same working tree, from any directory in it, finds the same file.
        text = REFERENCE.read_text()
        command = re.search(r"`(git rev-parse [^`]*--show-toplevel)`", text)[1].split()
        self.assertIn("`<root>/.scratch/implement-tickets/spec-<number>/progress.json`", text)
        self.assertNotIn("git-common-dir", text)
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory) / "repo"
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            (repo / "sub" / "deeper").mkdir(parents=True)
            first = subprocess.check_output(command, cwd=repo, text=True).strip()
            again = subprocess.check_output(command, cwd=repo / "sub" / "deeper", text=True).strip()
            self.assertTrue(Path(first).is_absolute())
            self.assertEqual(Path(first), repo.resolve())
            self.assertEqual(again, first)

    def test_progress_file_folder_is_ignored_and_kept(self):
        text = " ".join(REFERENCE.read_text().split())
        self.assertIn("printf '*\\n' > .scratch/implement-tickets/.gitignore", text)
        self.assertIn("run this command from `<root>`", text)
        self.assertIn("Leave the progress file and the findings files in place", text)

    def test_ticket_selector_scopes_the_ledger(self):
        text = REFERENCE.read_text()
        self.assertIn("`tickets-12-13/progress.json`", text)
        self.assertIn("`tickets-12-14/progress.json`", text)
        self.assertIn("Reuse the ledger only when the saved settings match", text)
