"""Tests for scripts/prepared_inputs.py, which checks a caller's feedback snapshot and checkout against the PR's head.

Each test builds a throwaway Git repository with a base commit and a head commit, a detached worktree at the head,
and a snapshot shaped like using-github's `read.py feedback` output. Nothing reaches GitHub.

Run: python3 -m unittest discover -s <skill>/tests
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "prepared_inputs.py"
PR_URL = "https://github.com/org/repo/pull/42"


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=cwd, check=True, capture_output=True, text=True,
    ).stdout.strip()


class PreparedInputsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name).resolve()
        self.clone = root / "clone"
        self.clone.mkdir()
        git(self.clone, "init", "-q", "-b", "main")
        (self.clone / "a.txt").write_text("base\n")
        git(self.clone, "add", "a.txt")
        git(self.clone, "commit", "-q", "-m", "base")
        self.base = git(self.clone, "rev-parse", "HEAD")
        (self.clone / "a.txt").write_text("head\n")
        git(self.clone, "commit", "-q", "-am", "head")
        self.head = git(self.clone, "rev-parse", "HEAD")
        self.tree = root / "tree"
        git(self.clone, "worktree", "add", "-q", "--detach", str(self.tree), self.head)
        self.snapshot = root / "feedback.json"
        self.write_snapshot()

    def tearDown(self):
        self._tmp.cleanup()

    def write_snapshot(self, **changes):
        data = {
            "fetchedAt": "2026-12-10T04:05:06Z",
            "pr": {"number": 42, "url": PR_URL, "headRefOid": self.head},
            "threads": [], "reviews": [], "comments": [], "pendingReview": False,
            "authors": {}, "unverified": [],
        }
        data.update(changes)
        self.snapshot.write_text(json.dumps(data))

    def run_check(self, *extra: str, pr_head: str | None = None, merge_base: str | None = None,
                  tree: Path | None = None, pr: str = PR_URL, base_commit: str | None = None):
        args = [
            sys.executable, str(SCRIPT), "check", pr,
            "--snapshot", str(self.snapshot),
            "--tree", str(tree or self.tree),
            "--merge-base", merge_base or self.base,
            "--base-commit", base_commit or self.base,
            "--pr-head", pr_head or self.head,
            *extra,
        ]
        return subprocess.run(args, capture_output=True, text=True)

    def assert_stops(self, result, *named: str):
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, "")
        for text in named:
            self.assertIn(text, result.stderr)

    def test_matching_inputs_are_accepted_and_echoed(self):
        result = self.run_check("--permissions")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout),
            {"pr": PR_URL, "head": self.head, "fetchedAt": "2026-12-10T04:05:06Z",
             "tree": str(self.tree), "mergeBase": self.base, "baseCommit": self.base},
        )

    def test_any_url_form_read_py_accepts_names_the_same_pull_request(self):
        for form in (f"{PR_URL}/files", f"{PR_URL}#discussion_r1", f"{PR_URL}?w=1", f"{PR_URL}/",
                     "http://github.com/org/repo/pull/42", "https://GitHub.com/Org/Repo/pull/42", "42"):
            with self.subTest(form=form):
                result = self.run_check(pr=form)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["pr"], PR_URL)

    def test_a_url_for_another_repository_or_number_stops(self):
        for form in ("https://github.com/org/other/pull/42", "https://github.com/else/repo/pull/42",
                     "https://example.com/org/repo/pull/42", "https://github.com/org/repo/pull/420",
                     "https://github.com/org/repo/issues/42"):
            with self.subTest(form=form):
                self.assert_stops(self.run_check(pr=form), PR_URL)

    def test_a_base_commit_the_merge_base_is_not_an_ancestor_of_stops(self):
        other = git(self.clone, "commit-tree", "-m", "other", git(self.clone, "rev-parse", "HEAD^{tree}"))
        self.assert_stops(self.run_check(base_commit=other), self.base, other)

    def test_a_short_base_commit_is_bad_usage(self):
        self.assertEqual(self.run_check(base_commit="abc123").returncode, 2)

    def test_a_pr_that_moved_since_the_snapshot_stops_naming_both_commits(self):
        moved = "f" * 40
        self.assert_stops(self.run_check(pr_head=moved), self.head, moved)

    def test_a_checkout_at_another_commit_stops_naming_both_commits(self):
        git(self.tree, "checkout", "-q", "--detach", self.base)
        self.assert_stops(self.run_check(), self.head, self.base)

    def test_a_snapshot_for_another_head_stops_naming_both_commits(self):
        self.write_snapshot(pr={"number": 42, "url": PR_URL, "headRefOid": self.base})
        self.assert_stops(self.run_check(), self.base, self.head)

    def test_a_snapshot_for_another_pull_request_stops(self):
        self.write_snapshot(pr={"number": 7, "url": "https://github.com/org/repo/pull/7", "headRefOid": self.head})
        self.assert_stops(self.run_check(), "pull/7", PR_URL)

    def test_a_snapshot_without_permissions_stops_when_they_are_required(self):
        data = json.loads(self.snapshot.read_text())
        del data["authors"], data["unverified"]
        self.snapshot.write_text(json.dumps(data))
        self.assert_stops(self.run_check("--permissions"), "--permissions")
        self.assertEqual(self.run_check().returncode, 0)

    def test_a_checkout_on_a_branch_stops(self):
        git(self.tree, "switch", "-q", "-c", "work")
        self.assert_stops(self.run_check(), "detached")

    def test_a_checkout_with_changes_stops(self):
        (self.tree / "a.txt").write_text("edited\n")
        self.assert_stops(self.run_check(), "uncommitted")

    def test_an_untracked_file_stops(self):
        (self.tree / "new.txt").write_text("x\n")
        self.assert_stops(self.run_check(), "uncommitted")

    def test_an_ignored_file_stops(self):
        exclude = Path(git(self.clone, "rev-parse", "--git-common-dir"))
        exclude = (exclude if exclude.is_absolute() else self.clone / exclude) / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        exclude.write_text("*.log\n")
        (self.tree / "x.log").write_text("x\n")
        self.assertEqual(git(self.tree, "status", "--porcelain", "--untracked-files=all"), "")
        self.assert_stops(self.run_check(), "uncommitted")

    def test_a_merge_base_that_is_not_an_ancestor_stops(self):
        other = git(self.clone, "commit-tree", "-m", "other", git(self.clone, "rev-parse", "HEAD^{tree}"))
        self.assert_stops(self.run_check(merge_base=other), other, self.head)

    def test_a_missing_tree_stops(self):
        self.assert_stops(self.run_check(tree=self.tree.parent / "absent"), "absent")

    def test_an_unreadable_snapshot_stops(self):
        self.snapshot.write_text("{not json")
        self.assert_stops(self.run_check(), str(self.snapshot))

    def test_a_short_pr_head_is_bad_usage(self):
        result = self.run_check(pr_head="abc123")
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
