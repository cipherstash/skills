"""Tests for scripts/checkout.py through its command line, with a stand-in gh and real temporary git repositories.

Run: python3 -m unittest discover -s tests (from the skill directory)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "checkout.py"
FAKE_GH = f"""#!{sys.executable}
import os, sys
root = os.path.dirname(os.path.abspath(__file__))
path = next((a for a in sys.argv if a.startswith("repos/")), "")
if path != "repos/o/r/pulls/7":
    sys.exit("gh: Not Found (HTTP 404)")
print(open(os.path.join(root, "pull.json")).read())
"""


class CheckoutTest(unittest.TestCase):
    """o/r is the repository at origin, and contributor/r is a fork of it. Both are bare repositories on disk that
    git reaches through https://github.com/ URLs."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / "gh").write_text(FAKE_GH)
        (self.root / "gh").chmod(0o755)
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

    # Reading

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

    # Changing

    def test_change_checks_out_the_real_head_branch(self) -> None:
        self.commit("change")
        head = self.pull()
        data = self.data("change", "7", "--path", str(self.path))
        self.assertEqual(data, {"path": str(self.path), "head": head, "created": True, "branch": "feat",
                                "pushRemote": "origin", "pushBranch": "feat", "fork": False, "maintainerCanModify": True})
        self.assertEqual(self.git("symbolic-ref", "--short", "HEAD", cwd=self.path), "feat")
        self.assertEqual(self.git("symbolic-ref", "--short", "HEAD"), "trunk")

    def test_change_on_a_fork_gives_what_pushes_to_the_fork(self) -> None:
        # The fork's branch has the name of origin's default branch, which must not move.
        self.commit("change")
        self.pull("contributor/r", branch="trunk")
        data = self.data("change", "7", "--path", str(self.path))
        self.assertEqual((data["branch"], data["pushRemote"], data["pushBranch"], data["fork"]),
                         ("contributor/trunk", "https://github.com/contributor/r.git", "trunk", True))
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
        self.data("change", "7", "--path", str(self.path))
        self.assertEqual(self.git("rev-parse", "feat"), head)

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

    def test_change_stops_when_the_fork_was_deleted(self) -> None:
        self.commit("change")
        self.pull(None)
        self.assert_stops(self.run_script("change", "7", "--path", str(self.path)), "deleted")

    # A path that already exists

    def test_an_existing_worktree_in_the_right_state_is_reported_and_left_as_it_is(self) -> None:
        self.commit("change")
        self.pull()
        for command in ("read", "change"):
            with self.subTest(command=command):
                path = self.root / command
                first = self.data(command, "7", "--path", str(path))
                before = self.worktrees()
                self.assertEqual(self.data(command, "7", "--path", str(path)), {**first, "created": False})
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
