"""Check the decision tables and filesystem command the in-session runner follows."""

import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "plugins/company-skills/skills/implement-tickets"
REFERENCE = SKILL / "references/in-session.md"
CHECKS = SKILL.parent / "review-fix/references/checks.md"


ROOT = Path(__file__).resolve().parents[2]


def reference_section(heading):
    body = REFERENCE.read_text().split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
    return " ".join(body.split())


def decision_rows():
    resuming = REFERENCE.read_text().split("\n## Resuming\n", 1)[1]
    return dict(tuple(cell.strip() for cell in line.strip("|").split("|"))
                for line in resuming.splitlines() if line.startswith("|"))


class InSessionResumeTests(unittest.TestCase):
    def test_restricted_pre_adoption_exploration_defers_scratch_writes(self):
        scratch = REFERENCE.read_text().split("## Run scratch\n", 1)[1].split("## Steps", 1)[0]
        self.assertIn("keep exploration notes in the session until adoption", scratch)
        self.assertIn("until both the owner and progress file are writable", scratch)

    def test_fresh_checkpoint_clears_scratch_and_resume_keeps_it(self):
        text = REFERENCE.read_text()
        fresh = next(line for line in text.splitlines() if line.startswith("- For a fresh run"))
        self.assertIn("scratch owner and run directory", fresh)
        self.assertIn("Reuse the saved directory through later adoptions and resumes", text)

    def test_restricted_run_that_will_adopt_none_has_an_owner_or_stops(self):
        scratch = reference_section("Run scratch")
        self.assertRegex(scratch, r"no assigned or host-prepared worktree[^.]*adopts? none")
        self.assertRegex(scratch, r"starting checkout[^.]*linked worktree[^.]*progress file")
        self.assertRegex(scratch, r"Otherwise stop after Plan, before any build")

    def test_only_a_fresh_run_clears_the_scratch_values(self):
        fresh = next(line for line in REFERENCE.read_text().splitlines() if line.startswith("- For a fresh run"))
        self.assertRegex(fresh, r"For a fresh run only[^.]*clear the scratch owner and run directory")
        self.assertRegex(fresh, r"resumes unfinished steps keeps (them|both)")

    def test_contents_list_every_top_level_section(self):
        text = REFERENCE.read_text()
        contents = reference_section("Contents")
        for heading in re.findall(r"^## (.+)$", text, re.MULTILINE):
            if heading != "Contents":
                with self.subTest(heading=heading):
                    self.assertIn(f"[{heading}](#", contents)

    def test_report_cleans_run_scratch_before_it_names_what_is_left(self):
        report = reference_section("Steps").split("**Report.**", 1)[1]
        self.assertIn("remove the run's remaining temporary files", report)
        self.assertLess(report.index("remove the run's remaining temporary files"),
                        report.index("Name each directory under `.scratch/implement-tickets/`"))
        self.assertNotIn("Once the run has closed", reference_section("Run scratch"))

    def test_unavailable_scratch_directory_has_an_outcome(self):
        scratch = reference_section("Run scratch")
        after = scratch.split("saved directory is unavailable", 1)[1]
        self.assertRegex(after, r"choose a new owner[^.]*save")

    def test_fallback_progress_path_is_chosen_once(self):
        contributing = (ROOT / "CONTRIBUTING.md").read_text()
        for text in (reference_section("The progress file"),
                     next(line for line in contributing.splitlines() if "For `implement-tickets`" in line)):
            self.assertRegex(text, r"(?i)chosen once|chooses? (this|that) path once")

    def test_worktree_choice_allows_run_scratch_writes_before_it(self):
        adoption = reference_section("Adopting a worktree")
        self.assertRegex(adoption, r"Only the run log[^.]*run scratch[^.]*come earlier")

    def test_issue_lines_use_final_head_evidence_on_resume(self):
        briefs = (SKILL / "references/agent-briefs.md").read_text()
        opening = briefs.split("## Pull request\n", 1)[1].split("## Stack\n", 1)[0]
        self.assertIn("Open the draft with `Refs #<n>`", opening)
        self.assertIn("after verification of the final published heads", opening)
        self.assertIn("Keep references for partial tickets and their parent spec", opening)
        self.assertIn("A saved closing line is never acceptance evidence", REFERENCE.read_text())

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

    def test_plan_only_uses_an_independent_report_before_ledger_lookup(self):
        start = REFERENCE.read_text().split("Before Plan, read the progress file", 1)[0]
        self.assertIn("If asked only for a plan", start)
        self.assertIn("separate progress file", start)
        self.assertIn("Report delivery", start)

    def test_single_number_also_discovers_legacy_ticket_ledgers(self):
        lookup = REFERENCE.read_text().split("## The progress file", 1)[1].split("Write the file", 1)[0]
        self.assertIn("tickets-<number>.json", lookup)

    def test_issue_set_scopes_the_ledger(self):
        text = REFERENCE.read_text()
        self.assertIn("spec-<number>.json", text)
        self.assertIn("tickets-12-13.json", text)
        self.assertIn("tickets-12-14.json", text)
        self.assertIn("Reuse the ledger only when the saved settings match", text)

    def test_discovery_runs_with_or_without_a_ledger(self):
        text = REFERENCE.read_text()
        self.assertIn("With or without a progress file", text)
        self.assertIn("preserve the trunk, PRs and bases", text)

    def test_uninstalled_pinned_version_stops_the_run(self):
        section = CHECKS.read_text().split("\n## A new worktree\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("if it cannot be made to run, stop and say why", section)
        self.assertIn("never use another version in its place", section)
        with self.subTest("stop"):
            self.assertIn("stop and name the missing version", section)
        for exception in ("as not run", "does not stop the run"):
            with self.subTest(exception):
                self.assertNotIn(exception, section)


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
        args = self.command("git merge-base --is-ancestor HEAD", base=base)
        return self.git(self.linked, *args, check=False).returncode == 0

    def merge(self, name, value):
        """Return the documented fast-forward from origin/<name>, whatever options it has."""
        found = set(re.findall(rf"`git (merge --ff-only [^`]*origin/<{name}>)`", self.section))
        self.assertEqual(len(found), 1, found)
        return found.pop().replace(f"<{name}>", value).split()

    def same_name_branch_is_harmless(self):
        args = self.command("git merge-base --is-ancestor origin/<branch>", branch="ticket", base="main")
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
        self.git(self.linked, *self.merge("base", "main"))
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
        merge = self.merge("branch", "ticket")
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

    def test_pushed_build_of_the_open_pr_is_adopted_again(self):
        self.commit(self.linked, "build")
        self.git(self.linked, *self.command("git push", branch="ticket"))
        self.assertEqual(len(self.own_commits()), 1)
        self.assertTrue(self.starts_from_base("ticket"))
        self.commit(self.linked, "never pushed")
        self.assertFalse(self.starts_from_base("ticket"))
        self.assertIn("Its branch is the head of the ticket's open PR, or has no commits of its own", self.section)

    def test_same_name_branch_on_origin_with_commits_is_found_before_the_build(self):
        self.git(self.linked, *self.command("git push", branch="ticket"))
        self.commit(self.repo, "later")
        self.git(self.repo, "push", "-q", "origin", "main")
        self.assertTrue(self.same_name_branch_is_harmless())
        earlier = self.root / "earlier"
        self.git(self.repo, "worktree", "add", "-q", "--detach", str(earlier), "origin/ticket")
        self.commit(earlier, "earlier try")
        self.git(earlier, "push", "-q", "origin", "HEAD:refs/heads/ticket")
        self.assertEqual(self.own_commits(), [])
        self.assertTrue(self.starts_from_base())
        self.assertFalse(self.same_name_branch_is_harmless())
        self.commit(self.linked, "build")
        push = self.git(self.linked, *self.command("git push", branch="ticket"), check=False)
        self.assertNotEqual(push.returncode, 0)

    def test_fast_forward_never_replaces_an_ignored_file(self):
        (self.repo / ".git/info/exclude").write_text(".env\n")
        (self.linked / ".env").write_text("mine\n")
        (self.repo / ".env").write_text("theirs\n")
        self.git(self.repo, "add", "-f", ".env")
        self.commit(self.repo, "track .env")
        self.git(self.repo, "push", "-q", "origin", "main", "main:ticket")
        self.assertEqual(self.git(self.linked, "status", "--porcelain").stdout, "")
        head = self.git(self.linked, "rev-parse", "HEAD").stdout
        for name, value in (("base", "main"), ("branch", "ticket")):
            with self.subTest(name):
                self.assertNotEqual(self.git(self.linked, *self.merge(name, value), check=False).returncode, 0)
                self.assertEqual((self.linked / ".env").read_text(), "mine\n")
                self.assertEqual(self.git(self.linked, "rev-parse", "HEAD").stdout, head)

    def test_resume_that_keeps_a_fix_still_updates_the_worktree(self):
        self.assertIn("When the fix loop returns, for whatever reason, or a resume keeps its completed Fix", self.section)

    def test_progress_and_handoff_files_stay_in_the_adopted_worktree(self):
        self.assertIn("read the one written last", self.text)
        self.assertIn("Resume from any worktree by updating the selected file at its existing absolute path.", self.text)
        self.assertIn("Run the review, CI and Fix steps from its root", self.section)

    def test_fallback_progress_file_leaves_the_worktree_clean(self):
        self.assertIn("`<lowest-numbered adopted ticket’s worktree>/.scratch/implement-tickets/<the same file name>`", self.text)
        self.assertIn("Before the first scratch write in a worktree, create `.scratch/implement-tickets/` and ensure its `.gitignore` contains `*` on its own line.", self.text)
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

    def make_read_only(self, folder):
        """Take write permission off a folder, and give it back before the cleanup."""
        for path in (folder, *folder.rglob("*")):
            mode = path.stat().st_mode
            self.addCleanup(path.chmod, mode)
            path.chmod(mode & ~0o222)

    @unittest.skipIf(os.geteuid() == 0, "root can write a read-only directory")
    def test_metadata_denial_allows_planning_but_blocks_build_until_retry(self):
        fetch = self.command("git fetch origin")
        self.git(self.linked, *fetch)
        (self.linked / "code").write_text("build\n")
        self.make_read_only(self.repo / ".git")
        for args in (fetch, ["add", "code"], ["commit", "--allow-empty", "-qm", "build"]):
            self.assertNotEqual(self.git(self.linked, *args, check=False).returncode, 0, args)
        self.assertEqual(self.git(self.linked, "branch", "--show-current").stdout.strip(), "ticket")
        self.assertEqual((self.linked / "code").read_text(), "build\n")
        settings = self.text.split("## Settings", 1)[1].split("## The progress file", 1)[0]
        order = ["read-only Plan", "retry `git fetch origin`", "host’s approval mechanism",
                 "stop before writing", "To resume", "repeat Plan"]
        self.assertEqual(sorted(order, key=settings.index), order)
        self.assertIn("absolute progress file path", settings)
        with self.subTest("fallback"):
            self.assertIn("while Git can still write there", self.text)
            self.assertNotIn("a sandbox puts the shared git directory off limits", self.text)

    def test_progress_file_is_found_from_any_worktree(self):
        section = self.text.split("\n## The progress file\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("read the one written last", section)
        commands = set(re.findall(r"`git (worktree list[^`]*)`", section))
        self.assertEqual(len(commands), 1, "the lookup does not read the paths of `git worktree list`")
        self.assertIn("under every path", section)
        command = commands.pop().split()
        other = self.root / "other"
        self.git(self.repo, "worktree", "add", "-q", "--detach", str(other))
        for start in (self.repo, other, self.linked):
            self.assertIn(str(self.linked), self.git(start, *command).stdout)

    def test_uncommitted_changes_are_continued_only_when_the_run_made_them(self):
        self.commit(self.linked, "build")
        head = self.git(self.linked, "rev-parse", "HEAD").stdout
        (self.linked / "owner").write_text("mine\n")
        self.assertEqual(self.git(self.linked, "rev-parse", "HEAD").stdout, head)
        self.assertEqual(self.git(self.linked, "status", "--porcelain").stdout, "?? owner\n")
        rule = next(line for line in self.text.splitlines()
                    if line.startswith("- A recorded adopted worktree is used again"))
        self.assertIn("with its own commits", rule)
        self.assertIn("Until the ticket's build is recorded", rule)
        for fragment in ("this session or its own build agent made them",
                         "the request says to continue from them",
                         "stop before writing", "change nothing", "name the files",
                         "name its commits in the report"):
            with self.subTest(fragment):
                self.assertIn(fragment, rule)
        with self.subTest("assumed to be the build's"):
            self.assertNotIn("uncommitted changes there are the interrupted build's", rule)
