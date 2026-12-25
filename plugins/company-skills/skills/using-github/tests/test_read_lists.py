"""Tests for read.py's pr, reviews, comments, checks and feedback reads against a stand-in gh that pages as the real
one does: every list is read past its first page, and a failure part way prints no result.

Run: python3 -m unittest discover -s tests (from the skill directory)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "read.py"
# state.json: rest maps a path to its object or its list of pages; threads is GraphQL's pages of review threads;
# fail is {at: "<path, or reviewThreads>:<page>", error, times}. As gh does, pages read before a failure are printed.
FAKE_GH = f"""#!{sys.executable}
import json, os, sys
args = sys.argv[1:]
root = os.path.dirname(os.path.abspath(__file__))
state = json.load(open(os.path.join(root, "state.json")))
with open(os.path.join(root, "log"), "a") as log:
    log.write(json.dumps(args) + "\\n")
def fail_at(where):
    fail = state.get("fail") or {{}}
    if fail.get("at") == where:
        count = os.path.join(root, "failures")
        seen = os.path.getsize(count) if os.path.exists(count) else 0
        if seen < fail.get("times", 99):
            open(count, "a").write("x")
            sys.stdout.flush()
            sys.exit("gh: " + fail["error"])
if args[:2] == ["api", "graphql"]:
    if state.get("refuse"):
        sys.exit("gh: GitHub GraphQL is not available from Claude Code sessions (HTTP 403)")
    cursor = int(next((a[7:] for a in args if a.startswith("cursor=")), 1))
    fail_at(f"reviewThreads:{{cursor}}")
    pages = state["threads"]
    print(json.dumps({{"data": {{"repository": {{"pullRequest": {{"reviewThreads": {{"nodes": pages[cursor - 1],
        "pageInfo": {{"hasNextPage": cursor < len(pages), "endCursor": str(cursor + 1)}}}}}}}}}}}}))
    sys.exit()
assert args[args.index("--method") + 1] == "GET", args
path = next(a for a in args if a.startswith("repos/")).partition("?")[0]
if path not in state["rest"]:
    sys.exit("gh: Not Found (HTTP 404)")
value = state["rest"][path]
if "--paginate" not in args:
    fail_at(f"{{path}}:1")
    sequence = state.get("sequence", {{}}).get(path)
    if sequence:
        calls = [json.loads(line) for line in open(os.path.join(root, "log"))]
        index = sum(path in call for call in calls) - 1
        value = sequence[index]
    print(json.dumps(value))
    sys.exit()
for number, page in enumerate(value, 1):
    fail_at(f"{{path}}:{{number}}")
    sys.stdout.write(("[" if number == 1 else ",") + json.dumps(page))
print("]")
"""
USER = {"login": "alice", "type": "User"}
WHEN = "2026-01-01T00:00:00Z"
PR = "repos/o/r/pulls/7"
TALK = "repos/o/r/issues/7/comments"
CHECKS = "repos/o/r/commits/abc123/check-runs"
CCR = f"{PR}/ccr/review_threads"


def review(number, state="COMMENTED", body="text"):
    return {"id": number, "user": USER, "state": state, "body": body, "html_url": f"r{number}",
            "submitted_at": WHEN, "commit_id": "abc123"}


def talk(number):
    return {"id": number, "user": USER, "body": "hi", "html_url": f"u{number}", "created_at": WHEN}


def inline(number, reply_to=None, review_id=1):
    return {**talk(number), "in_reply_to_id": reply_to, "pull_request_review_id": review_id, "path": "a.py", "line": 5,
            "original_line": 5, "side": "RIGHT", "commit_id": "abc123", "original_commit_id": "abc000",
            "subject_type": "line", "diff_hunk": "@@"}


def run(number, total=2):
    return {"total_count": total, "check_runs": [{"id": number, "name": f"job{number}", "status": "completed",
            "conclusion": "success", "app": {"slug": "github-actions"}, "html_url": f"c{number}",
            "started_at": WHEN, "completed_at": WHEN}]}


REST = {
    PR: {"number": 7, "html_url": "https://github.com/o/r/pull/7", "title": "T", "body": "why", "user": USER,
         "state": "closed", "merged_at": WHEN, "draft": False,
         "head": {"ref": "feat", "sha": "abc123", "repo": {"full_name": "fork/r"}}, "base": {"ref": "main", "sha": "base123"}},
    f"{PR}/reviews": [[review(1)], [review(2, "APPROVED", ""), review(3, "PENDING")]],
    f"{PR}/comments": [[inline(11)], [inline(12, reply_to=11), inline(13, review_id=3)]],
    TALK: [[talk(21)], [talk(22)]],
    CHECKS: [run(31), run(32)],
    CCR: [[], [{"resolved": True, "outdated": False, "path": "a.py", "line": 8, "comment_ids": [11, 12]}]],
}
THREADS = [[], [{"id": "T11", "isResolved": True, "resolvedBy": None, "comments": {"nodes": [{"databaseId": 11}]}}]]


class ReadListsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "gh").write_text(FAKE_GH)
        (self.root / "gh").chmod(0o755)
        self.clone = self.root / "clone"
        subprocess.run(["git", "init", "-q", str(self.clone)], check=True)
        self.set_origin("https://github.com/o/r.git")

    def set_origin(self, url: str) -> None:
        subprocess.run(["git", "config", "remote.origin.url", url], cwd=self.clone, check=True)

    def read(self, *args: str, rest: dict | None = None, **state) -> subprocess.CompletedProcess:
        (self.root / "failures").unlink(missing_ok=True)
        (self.root / "log").write_text("")
        (self.root / "state.json").write_text(json.dumps({"rest": {**REST, **(rest or {})}, "threads": THREADS, **state}))
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True, cwd=self.clone,
                              env={**os.environ, "PATH": f"{self.root}{os.pathsep}{os.environ['PATH']}"})

    def data(self, *args: str, **state) -> dict:
        result = self.read(*args, **state)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def calls(self) -> list[list[str]]:
        return [json.loads(line) for line in (self.root / "log").read_text().splitlines()]

    def test_pr(self) -> None:
        self.assertEqual(self.data("pr", "7"), {"pr": {
            "number": 7, "url": "https://github.com/o/r/pull/7", "title": "T", "author": "alice", "state": "MERGED",
            "isDraft": False, "headRefName": "feat", "headRefOid": "abc123", "baseRefName": "main",
            "headRepo": "fork/r", "baseRefOid": "base123", "body": "why"}})

    def test_fresh_base_keeps_the_pr_head_and_reads_the_base_branch_tip(self) -> None:
        pr = {**REST[PR], "state": "open", "merged_at": None,
              "base": {"ref": "fix/lower", "sha": "a" * 40}}
        base_ref = "repos/o/r/git/ref/heads/fix/lower"
        live_base = {"object": {"sha": "b" * 40, "type": "commit"}}
        rest = {PR: pr, base_ref: live_base}
        data = self.data("pr", "7", "--fresh-base", rest=rest)["pr"]
        self.assertEqual((data["headRefOid"], data["baseRefOid"], data["baseBranchOid"]),
                         ("abc123", "a" * 40, "b" * 40))
        endpoints = [next(arg for arg in call if arg.startswith("repos/")) for call in self.calls()]
        self.assertEqual(endpoints, [PR, base_ref, PR])
        missing = self.read("pr", "7", "--fresh-base", rest={PR: pr})
        self.assertEqual((missing.returncode, missing.stdout), (1, ""))

    def test_fresh_base_escapes_the_base_branch_name(self) -> None:
        pr = {**REST[PR], "state": "open", "merged_at": None, "base": {"ref": "fix#2", "sha": "a" * 40}}
        base_ref = "repos/o/r/git/ref/heads/fix%232"
        rest = {PR: pr, base_ref: {"object": {"sha": "b" * 40, "type": "commit"}}}
        self.assertEqual(self.data("pr", "7", "--fresh-base", rest=rest)["pr"]["baseBranchOid"], "b" * 40)
        endpoints = [next(arg for arg in call if arg.startswith("repos/")) for call in self.calls()]
        self.assertEqual(endpoints, [PR, base_ref, PR])

    def test_fresh_base_omits_the_branch_tip_for_inactive_prs(self) -> None:
        for state, merged_at in (("CLOSED", None), ("MERGED", WHEN)):
            with self.subTest(state=state):
                pr = {**REST[PR], "merged_at": merged_at}
                data = self.data("pr", "7", "--fresh-base", rest={PR: pr})["pr"]
                self.assertEqual(data["state"], state)
                self.assertNotIn("baseBranchOid", data)
                self.assertEqual(len(self.calls()), 1)

    def test_fresh_base_rejects_pr_drift(self) -> None:
        pr = {**REST[PR], "state": "open", "merged_at": None}
        base_ref = "repos/o/r/git/ref/heads/main"
        rest = {PR: pr, base_ref: {"object": {"sha": "b" * 40, "type": "commit"}}}
        changes = {
            "base branch": {"base": {**pr["base"], "ref": "other"}},
            "head commit": {"head": {**pr["head"], "sha": "c" * 40}},
            "PR state": {"state": "closed"},
        }
        for field, change in changes.items():
            with self.subTest(field=field):
                result = self.read("pr", "7", "--fresh-base", rest=rest, sequence={PR: [pr, {**pr, **change}]})
                self.assertEqual((result.returncode, result.stdout), (1, ""))
                self.assertIn("Pull request changed while reading the current base branch", result.stderr)

    def test_fresh_base_rejects_an_invalid_ref_target(self) -> None:
        pr = {**REST[PR], "state": "open", "merged_at": None}
        base_ref = "repos/o/r/git/ref/heads/main"
        for target in ({"sha": "a" * 40, "type": "tag"}, {"sha": "abc123", "type": "commit"}):
            with self.subTest(target=target):
                result = self.read("pr", "7", "--fresh-base", rest={PR: pr, base_ref: {"object": target}})
                self.assertEqual((result.returncode, result.stdout), (1, ""))
                self.assertIn("Expected a full commit SHA from the current base branch", result.stderr)

    def test_reviews_reach_the_second_page_and_leave_out_the_pending_one(self) -> None:
        data = self.data("reviews", "7")
        self.assertEqual([(r["id"], r["state"]) for r in data["reviews"]], [(1, "COMMENTED"), (2, "APPROVED")])
        self.assertTrue(data["pendingReview"])

    def test_comments_reach_the_second_page_of_both_lists(self) -> None:
        data = self.data("comments", "7")
        self.assertEqual([c["id"] for c in data["conversation"]], [21, 22])
        self.assertEqual([(c["id"], c["inReplyTo"]) for c in data["inline"]], [(11, None), (12, 11)])

    def test_checks_reach_the_second_page(self) -> None:
        data = self.data("checks", "7")
        self.assertEqual((data["commit"], [r["name"] for r in data["checkRuns"]]), ("abc123", ["job31", "job32"]))

    def test_checks_on_another_commit(self) -> None:
        data = self.data("checks", "7", "--commit", "def456", rest={"repos/o/r/commits/def456/check-runs": [run(9, 1)]})
        self.assertEqual((data["commit"], [r["id"] for r in data["checkRuns"]]), ("def456", [9]))

    def test_check_runs_github_counted_but_did_not_list_are_a_failure(self) -> None:
        result = self.read("checks", "7", rest={CHECKS: [run(31, total=5)]})
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertIn("1 of 5", result.stderr)

    def test_feedback_reaches_the_last_page_of_every_list(self) -> None:
        for refuse in (False, True):
            with self.subTest(graphql_refused=refuse):
                data = self.data("feedback", "7", refuse=refuse)
                self.assertEqual([([c["id"] for c in t["comments"]], t["resolved"]) for t in data["threads"]],
                                 [([11, 12], True)])
                self.assertEqual([r["id"] for r in data["reviews"]], [1])
                self.assertEqual([c["id"] for c in data["comments"]], [21, 22])

    def test_a_failure_part_way_prints_no_result(self) -> None:
        reads = [("reviews", f"{PR}/reviews", {}), ("comments", f"{PR}/comments", {}), ("comments", TALK, {}),
                 ("checks", CHECKS, {})]
        reads += [("feedback", where, {}) for where in (f"{PR}/reviews", f"{PR}/comments", TALK, "reviewThreads")]
        reads += [("feedback", CCR, {"refuse": True})]
        for command, where, state in reads:
            for error in ("Bad Gateway (HTTP 502)", "Resource not accessible by integration (HTTP 403)"):
                with self.subTest(command=command, where=where, error=error):
                    result = self.read(command, "7", fail={"at": f"{where}:2", "error": error}, **state)
                    self.assertEqual((result.returncode, result.stdout), (1, ""))
                    self.assertIn(error, result.stderr)

    def test_a_temporary_failure_is_tried_once_more_and_a_refusal_is_not(self) -> None:
        fail = {"at": f"{PR}/reviews:2", "error": "Bad Gateway (HTTP 502)", "times": 1}
        self.assertEqual([r["id"] for r in self.data("reviews", "7", fail=fail)["reviews"]], [1, 2])
        for error, tries in (("Bad Gateway (HTTP 502)", 2), ("Forbidden (HTTP 403)", 1), ("Not Found (HTTP 404)", 1)):
            with self.subTest(error=error):
                self.read("reviews", "7", fail={"at": f"{PR}/reviews:2", "error": error})
                self.assertEqual(len([c for c in self.calls() if any("/reviews" in a for a in c)]), tries)

    def test_no_call_can_write(self) -> None:
        # Every REST call is an explicit GET, since gh turns a call with fields into a POST, and no query mutates.
        for args in (("pr", "7"), ("prs",), ("feedback", "7", "--permissions"), ("reviews", "7"), ("comments", "7"),
                     ("checks", "7")):
            self.read(*args, rest={"repos/o/r/pulls": [[]]})
            for call in self.calls():
                with self.subTest(call=call):
                    self.assertTrue("GET" in call or any(a.startswith("query=query(") for a in call))

    def test_a_number_means_origin_whatever_shape_its_url_has(self) -> None:
        (self.root / "ssh").write_text('#!/bin/sh\n[ "$2" = work ] && echo "hostname ssh.github.com" || echo "hostname $2"\n')
        (self.root / "ssh").chmod(0o755)
        for url, host in (("git@github.com:o/r.git", "github.com"), ("ssh://git@git.example.com:22/o/r", "git.example.com"),
                          ("https://token@github.com/o/r.git", "github.com"), ("work:o/r.git", "github.com")):
            with self.subTest(url=url):
                self.set_origin(url)
                self.data("pr", "7")
                call = self.calls()[0]
                self.assertEqual(call[call.index("--hostname") + 1], host)
                self.assertIn(PR, call)

    def test_a_number_means_the_github_repository_origin_names_where_insteadof_rewrites_it(self) -> None:
        (self.root / "ssh").write_text('#!/bin/sh\n[ "$2" = work ] && echo "hostname ssh.github.com" || echo "hostname $2"\n')
        (self.root / "ssh").chmod(0o755)
        hub, proxy = "https://github.com/", "http://local_proxy@127.0.0.1:41729/git/"
        # What origin's URL is in the config, the prefix insteadOf replaces and what it puts there, and the host to call.
        rows = {
            "https, not rewritten": (f"{hub}o/r", None, None, "github.com"),
            "https to a mirror": (f"{hub}o/r", hub, "https://mirror.corp/", "github.com"),
            "https to a mirror over ssh": (f"{hub}o/r.git", hub, "git@mirror.corp:", "github.com"),
            "https to github.com over ssh": (f"{hub}o/r", hub, "git@github.com:", "github.com"),
            "https to a local path": (f"{hub}o/r", hub, "/srv/hub/", "github.com"),
            "https to the proxy": (f"{hub}o/r", hub, proxy, "github.com"),
            "a shorthand to https": ("gh:o/r", "gh:", hub, "github.com"),
            "a shorthand to ssh": ("gh:o/r", "gh:", "git@github.com:", "github.com"),
            "a shorthand to an enterprise host": ("corp:o/r", "corp:", "https://git.example.com/", "git.example.com"),
            "scp, not rewritten": ("git@github.com:o/r.git", None, None, "github.com"),
            "scp to a mirror": ("git@github.com:o/r.git", "git@github.com:", "https://mirror.corp/", "github.com"),
            "an ssh alias, not rewritten": ("work:o/r.git", None, None, "github.com"),
            "ssh, not rewritten": ("ssh://git@github.com/o/r.git", None, None, "github.com"),
            "ssh to a mirror": ("ssh://git@github.com/o/r.git", "ssh://git@github.com/", "https://mirror.corp/", "github.com"),
            "the proxy, not rewritten": (f"{proxy}o/r", None, None, "github.com"),
            "the proxy to a local path": (f"{proxy}o/r", proxy, "/srv/hub/", "github.com"),
            "another host to github.com": ("https://old.corp/o/r", "https://old.corp/", hub, "github.com"),
            "an enterprise host, not rewritten": ("https://git.example.com/o/r", None, None, "git.example.com"),
        }
        for number, (name, (url, prefix, replacement, host)) in enumerate(rows.items()):
            with self.subTest(name):
                self.clone = self.root / f"clone{number}"
                subprocess.run(["git", "init", "-q", str(self.clone)], check=True)
                self.set_origin(url)
                if prefix:
                    subprocess.run(["git", "config", f"url.{replacement}.insteadOf", prefix], cwd=self.clone, check=True)
                self.data("pr", "7")
                call = self.calls()[0]
                self.assertEqual(call[call.index("--hostname") + 1], host)
                self.assertIn(PR, call)

    def test_a_number_means_the_first_of_the_urls_origin_has(self) -> None:
        self.set_origin("https://git.example.com/o/r")
        subprocess.run(["git", "remote", "set-url", "--add", "origin", "https://github.com/backup/r"], cwd=self.clone, check=True)
        self.data("pr", "7")
        call = self.calls()[0]
        self.assertEqual(call[call.index("--hostname") + 1], "git.example.com")
        self.assertIn(PR, call)

    def test_a_url_overrides_origin(self) -> None:
        self.set_origin("git@github.com:someone/else.git")
        self.data("pr", "https://git.example.com/o/r/pull/7/files")
        call = self.calls()[0]
        self.assertEqual((call[call.index("--hostname") + 1], call[-1]), ("git.example.com", PR))

    def test_a_number_with_no_github_origin_stops_before_any_call(self) -> None:
        for url in ("/srv/mirror.git", ""):
            with self.subTest(url=url):
                self.set_origin(url)
                result = self.read("pr", "7")
                self.assertEqual((result.returncode, result.stdout), (1, ""))
                self.assertIn("origin", result.stderr)
                self.assertEqual(self.calls(), [])

    def test_bad_usage(self) -> None:
        for args in ((), ("pr",), ("review", "7")):
            self.assertEqual(self.read(*args).returncode, 2)


if __name__ == "__main__":
    unittest.main()
