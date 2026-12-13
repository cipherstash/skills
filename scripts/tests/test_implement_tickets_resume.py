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
        self.assertIn("Once Fix has started, keep Review, Post and the CI read complete", REFERENCE.read_text())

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

class AdoptedWorktreeTests(unittest.TestCase):
    """Run the reference's own Git commands against real worktrees (#420)."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.text = REFERENCE.read_text()
        self.section = self.text.split("\n## Adopting a worktree\n", 1)[1].split("\n## ", 1)[0]
        self.repo = self.root / "repo"
        self.linked = self.root / "linked"
        self.git(self.root, "init", "-q", "--bare", "-b", "main", "origin.git")
        self.git(self.root, "clone", "-q", "origin.git", "repo")
        self.git(self.repo, "switch", "-q", "-c", "main")
        self.commit(self.repo, "root")
        self.git(self.repo, "push", "-q", "origin", "main")
        self.git(self.repo, "worktree", "add", "-q", "-b", "ticket", str(self.linked), "origin/main")

    def git(self, cwd, *args, check=True):
        result = subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                                 "-c", "commit.gpgSign=false", *args],
                                cwd=cwd, text=True, capture_output=True)
        if check:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def commit(self, cwd, message):
        self.git(cwd, "commit", "--allow-empty", "-qm", message)

    def command(self, prefix, **names):
        """Return the arguments of the one documented command that starts with prefix."""
        found = {c for c in re.findall(r"`(git [^`]+)`", self.section) if c.startswith(prefix)}
        self.assertEqual(len(found), 1, (prefix, found))
        command = found.pop()
        for name, value in names.items():
            command = command.replace(f"<{name}>", value)
        return command.split()[1:]

    def starts_from_base(self, base="main"):
        args = self.command("git merge-base", base=base)
        return self.git(self.linked, *args, check=False).returncode == 0

    def own_commits(self):
        return self.git(self.linked, *self.command("git rev-list", branch="ticket")).stdout.split()

    def test_git_dirs_tell_the_main_checkout_from_a_linked_worktree(self):
        args = self.command("git rev-parse --path-format")
        main = self.git(self.repo, *args).stdout.split("\n")[:2]
        linked = self.git(self.linked, *args).stdout.split("\n")[:2]
        self.assertEqual(main[0], main[1])
        self.assertNotEqual(linked[0], linked[1])

    def test_branch_behind_its_base_is_fast_forwarded(self):
        self.commit(self.repo, "later")
        self.git(self.repo, "push", "-q", "origin", "main")
        self.assertEqual(self.own_commits(), [])
        self.assertTrue(self.starts_from_base())
        self.git(self.linked, *self.command("git merge --ff-only origin/<base>", base="main"))
        self.assertEqual(self.git(self.linked, "rev-parse", "HEAD").stdout,
                         self.git(self.repo, "rev-parse", "main").stdout)

    def test_branch_from_another_origin_branch_has_no_own_commits_and_the_wrong_base(self):
        self.git(self.repo, "switch", "-q", "-c", "other")
        self.commit(self.repo, "other work")
        self.git(self.repo, "push", "-q", "origin", "other")
        self.git(self.linked, "merge", "-q", "--ff-only", "origin/other")
        self.assertEqual(self.own_commits(), [])
        self.assertFalse(self.starts_from_base())

    def test_own_commits_are_found_before_and_after_their_push(self):
        self.commit(self.linked, "mine")
        self.assertEqual(len(self.own_commits()), 1)
        self.git(self.linked, *self.command("git push", branch="ticket"))
        self.assertEqual(len(self.own_commits()), 1)

    def test_published_head_reaches_a_clean_worktree_and_never_replaces_commits(self):
        merge = self.command("git merge --ff-only origin/<branch>", branch="ticket")
        self.git(self.linked, *self.command("git push", branch="ticket"))
        fix = self.root / "fix"
        self.git(self.repo, "worktree", "add", "-q", "--detach", str(fix), "origin/ticket")
        self.commit(fix, "fix")
        self.git(fix, "push", "-q", "origin", "HEAD:refs/heads/ticket")
        self.git(self.linked, *merge)
        self.assertEqual(self.git(self.linked, "rev-parse", "HEAD").stdout, self.git(fix, "rev-parse", "HEAD").stdout)
        self.assertEqual(self.git(self.linked, "branch", "--show-current").stdout.strip(), "ticket")
        self.commit(self.linked, "local only")
        self.commit(fix, "second fix")
        self.git(fix, "push", "-q", "origin", "HEAD:refs/heads/ticket")
        head = self.git(self.linked, "rev-parse", "HEAD").stdout
        self.assertNotEqual(self.git(self.linked, *merge, check=False).returncode, 0)
        self.assertEqual(self.git(self.linked, "rev-parse", "HEAD").stdout, head)

    def test_fallback_progress_file_leaves_the_worktree_clean(self):
        self.assertIn("`<adopted worktree>/.scratch/implement-tickets/<the same file name>`", self.text)
        self.assertIn("Put `*` in `.scratch/implement-tickets/.gitignore` there", self.text)
        folder = self.linked / ".scratch/implement-tickets"
        folder.mkdir(parents=True)
        (folder / ".gitignore").write_text("*\n")
        (folder / "tickets-57.json").write_text("{}")
        self.assertEqual(self.git(self.linked, "status", "--porcelain").stdout, "")

    def test_log_opens_before_plan_and_the_worktree_is_chosen_after_it(self):
        order = ["load `company-skills:run-report` now", "**Plan.**", "Then choose the worktree", "**Feature PR.**"]
        self.assertEqual(sorted(order, key=self.text.index), order)

    def test_adopted_worktree_is_never_given_up_for_removal(self):
        self.assertIn("Never remove, reset, clean or stash the worktree", self.section)
        self.assertIn("Keep it out of `worktreesLeft`, and never advise anyone to remove it", self.section)
        self.assertNotIn("git worktree remove", self.section)
