"""Tests for scripts/checkout.py through its command line, with a stand-in gh and real temporary git repositories.

Run: python3 -m unittest discover -s tests (from the skill directory)."""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "checkout.py"
FAKE_GH = """import os, sys
root = os.path.dirname(os.path.abspath(__file__))
path = next((a for a in sys.argv if a.startswith("repos/")), "")
if path != "repos/o/r/pulls/7":
    sys.exit("gh: Not Found (HTTP 404)")
print(open(os.path.join(root, "pull.json")).read())
"""
# Runs the real git. After each fetch it waits, up to 20 seconds, until the barrier directory holds a mark from
# every run, so both runs fetch before either reads what it fetched.
BARRIER_GIT = """import os, subprocess, sys, time
code = subprocess.run([os.environ["REAL_GIT"], *sys.argv[1:]]).returncode
if sys.argv[1:2] == ["fetch"] and code == 0:
    barrier = os.environ["FETCH_BARRIER"]
    open(os.path.join(barrier, str(os.getpid())), "w").close()
    deadline = time.monotonic() + 20
    while len(os.listdir(barrier)) < int(os.environ["FETCH_RUNS"]) and time.monotonic() < deadline:
        time.sleep(0.05)
sys.exit(code)
"""


def write_stub(path: Path, body: str) -> None:
    """An executable at path that runs body with this Python, whose path may hold spaces."""
    script = path.with_name(f"{path.name}.py")
    script.write_text(body)
    path.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(script))} "$@"\n')
    path.chmod(0o755)


class CheckoutTest(unittest.TestCase):
    """o/r is the repository at origin, and contributor/r is a fork of it. Both are bare repositories on disk that
    git reaches through https://github.com/ URLs."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        write_stub(self.root / "gh", FAKE_GH)
        (self.root / "gitconfig").write_text(f'[url "{self.root}/hub/"]\n\tinsteadOf = https://github.com/\n')
        self.env = {**os.environ, "PATH": f"{self.root}{os.pathsep}{os.environ['PATH']}", "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_GLOBAL": str(self.root / "gitconfig"), "GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@e.x",
                    "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@e.x"}
        for repo in ("o/r", "contributor/r"):
            subprocess.run(["git", "init", "-q", "--bare", "-b", "trunk", str(self.root / "hub" / f"{repo}.git")],
                           check=True, env=self.env)
        self.author = self.root / "author"
        self.git("init", "-q", "-b", "trunk", str(self.author), cwd=self.root)
        self.base = self.commit("base")
        self.push("o/r", "HEAD:refs/heads/trunk")
        self.clone = self.root / "clone"
        self.git("clone", "-q", "https://github.com/o/r.git", str(self.clone), cwd=self.root)
        self.path = self.root / "tree"

    def git(self, *args: str, cwd: Path | None = None) -> str:
        result = subprocess.run(["git", *args], cwd=cwd or self.clone, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def commit(self, message: str) -> str:
        self.git("commit", "-q", "--allow-empty", "-m", message, cwd=self.author)
        return self.git("rev-parse", "HEAD", cwd=self.author)

    def push(self, repo: str, refspec: str) -> None:
        self.git("push", "-q", f"https://github.com/{repo}.git", refspec, cwd=self.author)

    def pull(self, head_repo: str | None = "o/r", branch: str = "feat", head: str | None = None) -> str:
        """Publish the author's HEAD as pull request 7's head, and describe it as GitHub would."""
        sha = self.git("rev-parse", "HEAD", cwd=self.author)
        if head_repo:
            self.push(head_repo, f"+HEAD:refs/heads/{branch}")
        self.push("o/r", "+HEAD:refs/pull/7/head")
        (self.root / "pull.json").write_text(json.dumps({
            "number": 7, "html_url": "https://github.com/o/r/pull/7", "maintainer_can_modify": True,
            "head": {"ref": branch, "sha": head or sha, "repo": {"full_name": head_repo} if head_repo else None},
            "base": {"ref": "trunk"}}))
        return sha

    def run_script(self, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], cwd=cwd or self.clone, env=self.env,
                              capture_output=True, text=True)

    def data(self, *args: str) -> dict:
        result = self.run_script(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def assert_stops(self, result: subprocess.CompletedProcess, message: str) -> None:
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertIn(message, result.stderr)

    def worktrees(self) -> str:
        return self.git("worktree", "list", "--porcelain")

    def test_remove_clean_keeps_every_kind_of_change(self) -> None:
        self.git("worktree", "add", "--detach", str(self.path))
        file = self.path / "leftover"
        file.write_text("a change")
        self.git("config", "status.showUntrackedFiles", "no")
        self.assert_stops(self.run_script("remove-clean", str(self.path)), "?? leftover")
        self.git("config", "core.excludesFile", str(self.root / "ignore"))
        (self.root / "ignore").write_text("leftover\n")
        self.assert_stops(self.run_script("remove-clean", str(self.path)), "!! leftover")
        self.git("add", "-f", "leftover", cwd=self.path)
        self.assert_stops(self.run_script("remove-clean", str(self.path)), "A  leftover")
        self.git("commit", "-m", "track the file", cwd=self.path)
        file.write_text("another change")
        self.assert_stops(self.run_script("remove-clean", str(self.path)), "M leftover")
        self.assertTrue(file.is_file())

    def test_remove_clean_accepts_only_a_linked_worktree_of_this_clone(self) -> None:
        for invalid in (self.clone, self.author, self.root):
            self.assert_stops(self.run_script("remove-clean", str(invalid)), "not a linked worktree")
        self.git("worktree", "add", "--detach", str(self.path))
        self.assertEqual(self.data("remove-clean", str(self.path)), {"path": str(self.path), "removed": True})
        self.assertFalse(self.path.exists())
        self.assertNotIn(str(self.path), self.worktrees())

    def test_origin_resolves_claude_code_proxy_to_github(self) -> None:
        for host in ("localhost", "127.0.0.1"):
            with self.subTest(host=host):
                self.git("remote", "set-url", "origin", f"http://{host}:39571/git/o/r")
                self.assertEqual(self.data("origin"), {"host": "github.com", "owner": "o", "name": "r"})

    # Default branch and merge base

    def test_default_branch_comes_from_the_remote_when_origin_head_is_unset_or_old(self) -> None:
        self.git("remote", "set-head", "origin", "--delete")
        self.assertEqual(self.data("default-branch"), {"branch": "trunk", "commit": self.base})
        self.push("o/r", "HEAD:refs/heads/next")
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        self.git("symbolic-ref", "HEAD", "refs/heads/next", cwd=self.root / "hub" / "o" / "r.git")
        self.assertEqual(self.data("default-branch")["branch"], "next")

    def test_merge_base_of_a_pull_request_uses_the_remote_base_branch(self) -> None:
        self.commit("change")
        head = self.pull("contributor/r")
        self.assertEqual(self.data("merge-base", "7"), {"mergeBase": self.base, "base": "trunk", "baseCommit": self.base,
                                                        "head": head})

    def test_merge_base_of_a_local_commit_fetches_the_default_branch(self) -> None:
        moved = self.commit("trunk moved")
        self.push("o/r", "HEAD:refs/heads/trunk")
        self.git("fetch", "-q", "origin", "trunk")
        self.git("reset", "-q", "--hard", moved)
        self.git("update-ref", "refs/remotes/origin/trunk", self.base)
        self.assertEqual(self.data("merge-base", "--head", "HEAD")["mergeBase"], moved)

    def test_two_runs_fetching_at_once_in_one_clone_each_get_their_own_base(self) -> None:
        self.commit("other moved")
        self.push("o/r", "HEAD:refs/heads/other")
        other = self.git("rev-parse", "HEAD", cwd=self.author)
        wrapper = self.root / "barrier-bin"
        wrapper.mkdir()
        write_stub(wrapper / "git", BARRIER_GIT)
        (self.root / "barrier").mkdir()
        env = {**self.env, "PATH": f"{wrapper}{os.pathsep}{self.env['PATH']}", "REAL_GIT": shutil.which("git"),
               "FETCH_BARRIER": str(self.root / "barrier"), "FETCH_RUNS": "2"}
        runs = {base: subprocess.Popen([sys.executable, "-I", str(SCRIPT), "merge-base", "--base", base],
                                       cwd=self.clone, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                for base in ("trunk", "other")}
        results = {base: run.communicate(timeout=60) for base, run in runs.items()}
        for base, run in runs.items():
            self.assertEqual(run.returncode, 0, results[base][1])
        self.assertEqual(len(os.listdir(self.root / "barrier")), 2)
        self.assertEqual({base: json.loads(out)["baseCommit"] for base, (out, _) in results.items()},
                         {"trunk": self.base, "other": other})
        self.assertEqual(self.git("for-each-ref", "refs/company-skills"), "")

    def test_merge_base_warns_when_it_cannot_delete_its_fetch_ref(self) -> None:
        wrapper = self.root / "failing-delete-bin"
        wrapper.mkdir()
        (wrapper / "git").write_text('#!/bin/sh\n'
                                     'if [ "$1" = update-ref ] && [ "$2" = -d ]; then echo "fatal: cannot lock" >&2; exit 1; fi\n'
                                     'exec "$REAL_GIT" "$@"\n')
        (wrapper / "git").chmod(0o755)
        env = {**self.env, "PATH": f"{wrapper}{os.pathsep}{self.env['PATH']}", "REAL_GIT": shutil.which("git")}
        result = subprocess.run([sys.executable, "-I", str(SCRIPT), "merge-base", "--head", "HEAD"], cwd=self.clone,
                                env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["baseCommit"], self.base)
        leftover = self.git("for-each-ref", "--format=%(refname)", "refs/company-skills")
        self.assertRegex(leftover, r"^refs/company-skills/fetch/\S+$")
        self.assertIn(leftover, result.stderr)

    # Reading

    def test_a_pinned_review_reads_its_comparison_after_head_and_base_move(self) -> None:
        old_base = self.base
        old_head = self.commit("old head")
        self.pull("contributor/r")
        current_head = self.commit("new head")
        self.pull("contributor/r")
        self.push("o/r", "HEAD:refs/heads/trunk")
        data = self.data("merge-base", "7", "--head", old_head, "--base-commit", old_base)
        self.assertEqual(data, {"mergeBase": old_base, "base": "trunk", "baseCommit": old_base, "head": old_head})
        tree = self.data("read", "7", "--head", old_head, "--path", str(self.path))
        self.assertEqual(tree["head"], old_head)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=self.path), old_head)
        self.assertNotEqual(tree["head"], current_head)

    def test_read_does_not_run_checkout_hooks(self) -> None:
        self.commit("change")
        self.pull()
        hook = self.clone / ".git" / "hooks" / "post-checkout"
        hook.write_text("#!/bin/sh\nexit 42\n")
        hook.chmod(0o755)
        self.assertTrue(self.data("read", "7", "--path", str(self.path))["created"])

    def test_read_makes_a_detached_worktree_at_the_head_and_leaves_the_checkout_alone(self) -> None:
        for head_repo in ("o/r", "contributor/r"):
            with self.subTest(head_repo=head_repo):
                self.commit("change")
                head = self.pull(head_repo)
                (self.clone / "mine.txt").write_text("uncommitted")
                path = self.root / f"read-{head_repo.replace('/', '-')}"
                data = self.data("read", "7", "--path", str(path))
                self.assertEqual(data, {"path": str(path), "head": head, "created": True})
                self.assertEqual(self.git("rev-parse", "HEAD", cwd=path), head)
                self.assertEqual(self.git("rev-parse", "--abbrev-ref", "HEAD", cwd=path), "HEAD")
                self.assertEqual(self.git("rev-parse", "--abbrev-ref", "HEAD"), "trunk")
                self.assertEqual(self.git("status", "--porcelain"), "?? mine.txt")

    def test_read_works_after_the_fork_was_deleted(self) -> None:
        self.commit("change")
        head = self.pull(None)
        self.assertEqual(self.data("read", "7", "--path", str(self.path))["head"], head)

    def test_read_fetches_from_the_pull_requests_own_repository_when_origin_is_a_fork(self) -> None:
        self.commit("change")
        head = self.pull("contributor/r")
        self.git("remote", "set-url", "origin", "https://github.com/contributor/r.git")
        data = self.data("read", "https://github.com/o/r/pull/7", "--path", str(self.path))
        self.assertEqual(data["head"], head)

    def test_read_stops_when_the_head_moved_during_the_fetch(self) -> None:
        self.commit("change")
        self.pull(head="0" * 40)
        before = self.worktrees()
        self.assert_stops(self.run_script("read", "7", "--path", str(self.path)), "moved")
        self.assertEqual(self.worktrees(), before)
        self.assertEqual(self.git("for-each-ref", "refs/company-skills"), "")

    # Changing

    def test_change_checks_out_the_real_head_branch(self) -> None:
        self.commit("change")
        head = self.pull()
        data = self.data("change", "7", "--path", str(self.path))
        self.assertEqual(data, {"path": str(self.path), "head": head, "created": True, "branch": "feat",
                                "branchCreated": True, "pushRemote": "origin", "pushBranch": "feat", "fork": False, "maintainerCanModify": True})
        self.assertEqual(self.git("symbolic-ref", "--short", "HEAD", cwd=self.path), "feat")
        self.assertEqual(self.git("symbolic-ref", "--short", "HEAD"), "trunk")

    def test_change_stops_when_the_head_branch_moved_during_the_fetch(self) -> None:
        self.commit("change")
        self.pull(head="0" * 40)
        before = self.worktrees()
        self.assert_stops(self.run_script("change", "7", "--path", str(self.path)), "the head branch moved")
        self.assertEqual(self.worktrees(), before)
        self.assertEqual(self.git("for-each-ref", "refs/company-skills"), "")

    def test_change_on_a_fork_gives_what_pushes_to_the_fork(self) -> None:
        # The fork's branch has the name of origin's default branch, which must not move.
        self.commit("change")
        self.pull("contributor/r", branch="trunk")
        data = self.data("change", "7", "--path", str(self.path))
        self.assertEqual((data["branch"], data["pushRemote"], data["pushBranch"], data["fork"]),
                         ("fork-pr/7", "https://github.com/contributor/r.git", "trunk", True))
        self.git("commit", "-q", "--allow-empty", "-m", "fix", cwd=self.path)
        fixed = self.git("rev-parse", "HEAD", cwd=self.path)
        self.git("push", "-q", data["pushRemote"], f"HEAD:refs/heads/{data['pushBranch']}", cwd=self.path)
        self.assertEqual(self.git("ls-remote", data["pushRemote"], "refs/heads/trunk").split()[0], fixed)
        self.assertEqual(self.git("ls-remote", "origin", "refs/heads/trunk").split()[0], self.base)
        self.assertEqual(self.git("rev-parse", "trunk"), self.base)

    def test_change_brings_an_existing_local_branch_up_to_date(self) -> None:
        self.git("branch", "feat")
        self.commit("change")
        head = self.pull()
        data = self.data("change", "7", "--path", str(self.path))
        self.assertEqual(self.git("rev-parse", "feat"), head)
        self.assertEqual((data["created"], data["branchCreated"]), (True, False))

    def test_change_on_a_fork_is_not_stopped_by_a_local_branch_with_a_like_name(self) -> None:
        self.git("branch", "contributor/trunk")
        self.git("branch", "pr-7")
        self.commit("change")
        head = self.pull("contributor/r", branch="trunk")
        data = self.data("change", "7", "--path", str(self.path))
        self.assertEqual(self.git("rev-parse", "contributor/trunk"), self.base)
        self.assertEqual(self.git("rev-parse", data["branch"]), head)

    def test_change_never_moves_a_local_branch_with_commits_of_its_own(self) -> None:
        self.git("switch", "-q", "-c", "feat")
        self.git("commit", "-q", "--allow-empty", "-m", "unpushed")
        mine = self.git("rev-parse", "HEAD")
        self.git("switch", "-q", "trunk")
        self.commit("change")
        self.pull()
        self.assert_stops(self.run_script("change", "7", "--path", str(self.path)), "unpushed")
        self.assertEqual(self.git("rev-parse", "feat"), mine)
        self.assertFalse(self.path.exists())

    def test_change_stops_when_another_worktree_holds_the_branch_and_names_it(self) -> None:
        self.commit("change")
        self.pull()
        held = self.root / "held"
        self.git("worktree", "add", "-q", "-b", "feat", str(held))
        (held / "work.txt").write_text("in progress")
        before = self.worktrees()
        self.assert_stops(self.run_script("change", "7", "--path", str(self.path)), str(held))
        self.assertEqual(self.worktrees(), before)
        self.assertTrue((held / "work.txt").exists())

    def test_change_names_the_worktree_that_holds_the_branch_with_unpushed_commits(self) -> None:
        self.commit("change")
        self.pull()
        held = self.root / "held"
        self.git("worktree", "add", "-q", "-b", "feat", str(held))
        self.git("commit", "-q", "--allow-empty", "-m", "unpushed", cwd=held)
        before = self.worktrees()
        self.assert_stops(self.run_script("change", "7", "--path", str(self.path)), str(held))
        self.assertEqual(self.worktrees(), before)

    def test_change_stops_when_the_fork_was_deleted(self) -> None:
        self.commit("change")
        self.pull(None)
        self.assert_stops(self.run_script("change", "7", "--path", str(self.path)), "deleted")

    # A failure after Git made something

    def install_hook(self, name: str, script: str) -> None:
        hook = self.clone / ".git" / "hooks" / name
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(f"#!/bin/sh\n{script}\n")
        hook.chmod(0o755)

    def test_a_failed_hook_is_a_stop_that_names_what_this_run_made(self) -> None:
        self.commit("change")
        self.pull()
        self.install_hook("post-checkout", "echo hook says no >&2; exit 2")
        result = self.run_script("change", "7", "--path", str(self.path))
        self.assert_stops(result, "hook says no")
        self.assertIn(f"This run created the worktree {self.path}", result.stderr)
        self.assertIn("the local branch feat", result.stderr)
        self.assertTrue(self.path.is_dir())

    def test_a_failed_fast_forward_is_a_stop_that_names_the_worktree(self) -> None:
        self.git("branch", "feat")
        self.commit("change")
        head = self.pull()
        # Refuse only the move of the branch, after the worktree is made.
        self.install_hook("reference-transaction", f'if [ "$1" = prepared ] && grep -q " {head} refs/heads/feat$"; then exit 1; fi')
        result = self.run_script("change", "7", "--path", str(self.path))
        self.assert_stops(result, f"This run created the worktree {self.path}")
        self.assertNotIn("the local branch feat", result.stderr)

    def test_a_failure_that_made_nothing_claims_nothing(self) -> None:
        self.commit("change")
        self.pull()
        (self.root / "file").write_text("")
        result = self.run_script("read", "7", "--path", str(self.root / "file" / "tree"))
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("This run created", result.stderr)

    # Cleanup

    def test_cleanup_removes_only_a_worktree_with_no_file_left_in_it(self) -> None:
        self.commit("change")
        self.pull()
        (self.clone / ".git" / "info" / "exclude").write_text("config.local\n")
        data = self.data("change", "7", "--path", str(self.path))
        for name in ("config.local", "notes.txt"):
            with self.subTest(ignored=name == "config.local"):
                (self.path / name).write_text("theirs\n")
                self.assertNotEqual(self.run_script("remove-clean", data["path"]).returncode, 0)
                self.assertEqual((self.path / name).read_text(), "theirs\n")
                (self.path / name).unlink()
        self.assertEqual(self.run_script("remove-clean", data["path"]).returncode, 0)
        self.assertFalse(self.path.exists())

    def test_after_cleanup_the_author_can_rewrite_the_branch_and_a_later_change_works(self) -> None:
        self.commit("change")
        self.pull("contributor/r")
        data = self.data("change", "7", "--path", str(self.path))
        self.git("worktree", "remove", str(self.path))
        self.assertEqual(self.data("delete-branch", "7"), {"branch": data["branch"], "deleted": True})
        self.assertEqual(self.git("branch", "--list", data["branch"]), "")
        self.assertEqual(self.git("for-each-ref", "refs/company-skills"), "")
        self.git("commit", "-q", "--amend", "--allow-empty", "-m", "rewritten", cwd=self.author)
        head = self.pull("contributor/r")
        self.assertEqual(self.data("change", "7", "--path", str(self.path))["head"], head)

    def test_cleanup_keeps_a_branch_with_a_commit_the_remote_lacks(self) -> None:
        self.commit("change")
        self.pull("contributor/r")
        data = self.data("change", "7", "--path", str(self.path))
        self.git("commit", "-q", "--allow-empty", "-m", "unpushed", cwd=self.path)
        mine = self.git("rev-parse", "HEAD", cwd=self.path)
        self.git("worktree", "remove", str(self.path))
        self.assert_stops(self.run_script("delete-branch", "7"), "It was kept")
        self.assertEqual(self.git("rev-parse", data["branch"]), mine)
        self.assertEqual(self.git("for-each-ref", "refs/company-skills"), "")

    def test_delete_branch_passes_a_hostile_head_branch_name_to_git_as_an_argument(self) -> None:
        self.commit("change")
        hostile = "f$(touch${IFS}pwned)`touch${IFS}pwned`"
        self.pull("contributor/r", branch=hostile)
        data = self.data("change", "7", "--path", str(self.path))
        self.assertEqual(data["pushBranch"], hostile)
        self.git("worktree", "remove", str(self.path))
        self.assertEqual(self.data("delete-branch", "7"), {"branch": "fork-pr/7", "deleted": True})
        self.assertEqual(list(self.root.rglob("pwned")), [])

    def test_delete_branch_stops_on_a_head_branch_name_git_would_read_as_an_option(self) -> None:
        self.commit("change")
        self.pull("contributor/r", branch="-x")
        self.git("branch", "fork-pr/7", self.base)
        self.assert_stops(self.run_script("delete-branch", "7"), "not a usable branch name")
        self.assertNotEqual(self.git("branch", "--list", "fork-pr/7"), "")

    def test_delete_branch_keeps_a_branch_that_moves_during_the_fetch(self) -> None:
        self.commit("change")
        self.pull("contributor/r")
        data = self.data("change", "7", "--path", str(self.path))
        self.git("worktree", "remove", str(self.path))
        wrapper = self.root / "moving-bin"
        wrapper.mkdir()
        (wrapper / "git").write_text('#!/bin/sh\n'
                                     '"$REAL_GIT" "$@"; code=$?\n'
                                     'if [ "$1" = fetch ]; then "$REAL_GIT" update-ref refs/heads/fork-pr/7 "$MOVE_TO"; fi\n'
                                     'exit $code\n')
        (wrapper / "git").chmod(0o755)
        env = {**self.env, "PATH": f"{wrapper}{os.pathsep}{self.env['PATH']}", "REAL_GIT": shutil.which("git"),
               "MOVE_TO": self.base}
        result = subprocess.run([sys.executable, "-I", str(SCRIPT), "delete-branch", "7"], cwd=self.clone, env=env,
                                capture_output=True, text=True)
        self.assert_stops(result, "moved during the check")
        self.assertEqual(self.git("rev-parse", data["branch"]), self.base)

    def test_delete_branch_keeps_a_branch_checked_out_in_a_worktree(self) -> None:
        self.commit("change")
        self.pull()
        self.data("change", "7", "--path", str(self.path))
        self.assert_stops(self.run_script("delete-branch", "7"), "checked out")
        self.assertNotEqual(self.git("branch", "--list", "feat"), "")

    # Claude Code's proxy as origin

    def test_every_step_works_where_origin_is_claude_codes_proxy(self) -> None:
        proxy = "http://local_proxy@127.0.0.1:41729/git/"
        with (self.root / "gitconfig").open("a") as config:
            config.write(f"\tinsteadOf = {proxy}\n")
        self.git("config", "remote.origin.url", f"{proxy}o/r")
        self.commit("change")
        head = self.pull()
        self.assertEqual(self.data("merge-base", "7")["mergeBase"], self.base)
        self.assertEqual(self.data("read", "7", "--path", str(self.root / "reading"))["head"], head)
        data = self.data("change", "7", "--path", str(self.path))
        self.assertEqual((data["pushRemote"], data["fork"]), ("origin", False))

    # A path that already exists

    def test_read_does_not_take_a_worktree_that_is_on_a_branch(self) -> None:
        self.commit("change")
        self.pull()
        self.data("change", "7", "--path", str(self.path))
        self.assert_stops(self.run_script("read", "7", "--path", str(self.path)), "on feat at")
        self.assertEqual(self.git("rev-parse", "--abbrev-ref", "HEAD", cwd=self.path), "feat")

    def test_an_existing_worktree_in_the_right_state_is_reported_and_left_as_it_is(self) -> None:
        self.commit("change")
        self.pull()
        for command in ("read", "change"):
            with self.subTest(command=command):
                path = self.root / command
                first = self.data(command, "7", "--path", str(path))
                before = self.worktrees()
                self.assertEqual(self.data(command, "7", "--path", str(path)), {
                    **first, "created": False, **({"branchCreated": False} if command == "change" else {})})
                self.assertEqual(self.worktrees(), before)

    def test_an_existing_worktree_in_any_other_state_is_a_stop_and_is_left_as_it_is(self) -> None:
        self.commit("change")
        head = self.pull()
        self.git("worktree", "add", "-q", "--detach", str(self.path), self.base)
        for dirty in (False, True):
            if dirty:
                self.git("fetch", "-q", "origin", "refs/pull/7/head")
                self.git("checkout", "-q", head, cwd=self.path)
                (self.path / "work.txt").write_text("in progress")
            before = (self.worktrees(), self.git("status", "--porcelain", cwd=self.path))
            for command in ("read", "change"):
                with self.subTest(command=command, dirty=dirty):
                    self.assert_stops(self.run_script(command, "7", "--path", str(self.path)), str(self.path))
                    self.assertEqual((self.worktrees(), self.git("status", "--porcelain", cwd=self.path)), before)

    def test_a_directory_that_is_no_worktree_of_this_clone_is_a_stop(self) -> None:
        self.commit("change")
        self.pull()
        self.path.mkdir()
        (self.path / "keep.txt").write_text("mine")
        for command in ("read", "change"):
            self.assert_stops(self.run_script(command, "7", "--path", str(self.path)), "not a worktree")
        self.assertEqual([p.name for p in self.path.iterdir()], ["keep.txt"])

    def test_outside_a_clone_it_stops(self) -> None:
        self.commit("change")
        self.pull()
        self.assert_stops(self.run_script("read", "https://github.com/o/r/pull/7", "--path", str(self.path), cwd=self.root),
                          "not a git repository")

    def test_bad_usage(self) -> None:
        self.assertEqual(self.run_script("read", "7").returncode, 2)


if __name__ == "__main__":
    unittest.main()
