"""Tests for scripts/resolve_threads.py against a fake `gh` on PATH.

Run: python3 -m unittest discover -s <skill>/tests
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "resolve_threads.py"

# FAKE_GH_HEAD: the PR's current head. FAKE_GH_PROXY: refuse GraphQL, as Claude Code cloud sessions do.
# FAKE_GH_FAIL_ID: a thread id whose resolve call fails. FAKE_GH_URL: the PR's URL.
# FAKE_GH_HOST: an enterprise host; an `api` call without `--hostname <host>` reaches github.com and gets a 404.
# FAKE_GH_NEWEST: JSON map of a thread id to its newest comment's createdAt (default 2026-01-01T00:00:00Z).
# FAKE_GH_READ_FAIL_ID: a thread whose comments cannot be read (under REST, the whole comment list fails).
FAKE_GH = textwrap.dedent(
    r'''
    #!/usr/bin/env python3
    import json, os, sys
    args = sys.argv[1:]
    with open(os.environ["FAKE_GH_LOG"], "a") as log:
        log.write(json.dumps(args) + "\n")
    head = os.environ.get("FAKE_GH_HEAD", "abc123")
    url = os.environ["FAKE_GH_URL"]
    fail_id = os.environ.get("FAKE_GH_FAIL_ID")
    def state(field, thread):
        if thread == os.environ.get("FAKE_GH_UNKNOWN_ID"):
            return {}
        return {field: thread != os.environ.get("FAKE_GH_OPEN_ID")}

    refused = "HTTP 403: GitHub GraphQL is not available from Claude Code sessions; use the REST API\n"
    host = os.environ.get("FAKE_GH_HOST")
    if host and args[:1] == ["api"] and not any(a == "--hostname" and b == host for a, b in zip(args, args[1:])):
        sys.stderr.write("HTTP 404: Not Found (github.com)\n")
        sys.exit(1)
    newest = json.loads(os.environ.get("FAKE_GH_NEWEST", "{}"))
    read_fail = os.environ.get("FAKE_GH_READ_FAIL_ID")
    if args[:2] == ["api", "graphql"]:
        if os.environ.get("FAKE_GH_PROXY"):
            sys.stderr.write(refused)
            sys.exit(1)
        if any("reviewThreads { totalCount }" in a for a in args):
            print(json.dumps({"data": {"repository": {"pullRequest": {"reviewThreads": {"totalCount": 3}}}}}))
            sys.exit(0)
        thread = next(a[3:] for a in args if a.startswith("id="))
        if not any("resolveReviewThread" in a for a in args):
            if thread == read_fail:
                sys.stderr.write("HTTP 502: Bad Gateway\n")
                sys.exit(1)
            raw = newest.get(thread, "2026-01-01T00:00:00Z")
            items = raw if isinstance(raw, list) else [{"when": raw}]
            nodes = [{"createdAt": item["when"], "url": "https://github.com/o/r/pull/7#reply-" + thread,
                      "body": item.get("body", ""), "viewerDidAuthor": item.get("author") == "runner"} for item in items]
            print(json.dumps({"data": {"node": {"comments": {"nodes": nodes, "pageInfo": {"hasPreviousPage": False}}}}}))
            sys.exit(0)
        if thread == fail_id:
            sys.stderr.write(os.environ.get("FAKE_GH_FAIL_WITH", "GraphQL: Could not resolve to a node with the global id of '%s'\n" % thread))
            sys.exit(1)
        print(json.dumps({"data": {"resolveReviewThread": {"thread": state("isResolved", thread)}}}))
        sys.exit(0)
    path = next(a for a in args if a == "user" or a.startswith("repos/"))
    if path == "user":
        print(json.dumps({"login": "runner"}))
        sys.exit(0)
    if "/pulls/7/comments?" in path:
        if read_fail:
            sys.stderr.write("HTTP 502: Bad Gateway\n")
            sys.exit(1)
        roots = [{"id": int(t), "in_reply_to_id": None, "created_at": "2026-01-01T00:00:00Z",
                  "html_url": "https://github.com/o/r/pull/7#discussion_r" + t} for t in ("101", "202", "303")]
        replies = [{"id": 9000 + i, "in_reply_to_id": int(t), "created_at": item["when"],
                    "html_url": "https://github.com/o/r/pull/7#reply-" + t,
                    "user": {"login": item.get("author", "reviewer")}, "body": item.get("body", "")}
                   for t, raw in newest.items()
                   for i, item in enumerate(raw if isinstance(raw, list) else [{"when": raw}])]
        print(json.dumps([roots, replies]))
        sys.exit(0)
    if path.endswith("/pulls/7"):
        print(json.dumps({"html_url": url, "head": {"sha": head}}))
        sys.exit(0)
    if "/ccr/comments/" in path and path.endswith("/resolve"):
        thread = path.split("/ccr/comments/")[1].split("/")[0]
        if thread == fail_id:
            sys.stderr.write("HTTP 404: Not Found\n")
            sys.exit(1)
        print(json.dumps(state("is_resolved", thread)))
        sys.exit(0)
    sys.stderr.write("HTTP 404: Not Found (%s)\n" % path)
    sys.exit(1)
    '''
).lstrip()


class ResolveThreadsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        bin_dir = Path(self.tmp.name)
        gh = bin_dir / "gh"
        gh.write_text(FAKE_GH)
        gh.chmod(0o755)
        self.log = bin_dir / "log"
        self.log.touch()
        self.env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
                    "FAKE_GH_LOG": str(self.log), "FAKE_GH_URL": "https://github.com/o/r/pull/7"}
        # A bare number means the repository at origin.
        self.clone = str(bin_dir / "origin-clone")
        subprocess.run(["git", "init", "-q", self.clone], check=True)
        subprocess.run(["git", "config", "remote.origin.url", "https://github.com/o/r.git"], cwd=self.clone, check=True)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_script(self, *args: str, python: str = sys.executable, cwd: str | None = None,
                   **env: str) -> subprocess.CompletedProcess:
        return subprocess.run([python, "-I", str(SCRIPT), *args], capture_output=True,
                              text=True, env={**self.env, **env}, cwd=cwd or self.clone)

    def calls(self) -> list[list[str]]:
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def resolve_calls(self) -> list[list[str]]:
        return [c for c in self.calls()
                if any("resolveReviewThread" in a or a.endswith("/resolve") for a in c)]

    def test_resolves_each_thread_over_graphql_and_reports_each_call(self) -> None:
        result = self.run_script("7", "--head", "abc123", "--api", "graphql", "PRRT_a", "PRRT_b")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual((data["api"], data["head"], data["stale"]), ("graphql", "abc123", False))
        self.assertEqual(data["results"], [
            {"thread": "PRRT_a", "route": "graphql", "ok": True, "resolved": True, "error": None, "new_reply": None},
            {"thread": "PRRT_b", "route": "graphql", "ok": True, "resolved": True, "error": None, "new_reply": None},
        ])
        self.assertEqual(len(self.resolve_calls()), 2, "one call per thread")

    def test_since_leaves_open_a_thread_with_a_reply_after_the_audit(self) -> None:
        # Ticket #384: a reviewer who objects on the same head after the audit read the thread keeps it open.
        for api, threads, env in [("graphql", ["PRRT_a", "PRRT_b"], {}),
                                  ("rest", ["101", "202"], {"FAKE_GH_PROXY": "1"})]:
            with self.subTest(api=api):
                self.log.write_text("")
                newest = {threads[0]: "2026-03-01T09:59:50Z", threads[1]: "2026-03-01T10:00:01Z"}
                result = self.run_script("7", "--head", "abc123", "--api", api, "--since", "2026-03-01T10:00:00Z",
                                         *threads, FAKE_GH_NEWEST=json.dumps(newest), **env)
                self.assertEqual(result.returncode, 0, result.stderr)
                first, second = json.loads(result.stdout)["results"]
                self.assertEqual((first["ok"], first["resolved"], first["new_reply"]), (True, True, None))
                self.assertEqual((second["ok"], second["resolved"], second["error"]), (True, False, None))
                self.assertEqual(second["new_reply"], "https://github.com/o/r/pull/7#reply-" + threads[1])
                self.assertEqual(len(self.resolve_calls()), 1, "only the thread with no new reply is resolved")

    def test_clock_uncertainty_and_automation_reply_markers(self) -> None:
        marker = "<!-- review-fix-loop:resolved discussion_r12/thing -->\nFixed."
        for api, thread, env in [("graphql", "PRRT_a", {}), ("rest", "101", {"FAKE_GH_PROXY": "1"})]:
            scenarios = [
                ([{"when": "2026-03-01T10:00:00Z"}], False),
                ([{"when": "2026-03-01T09:59:59Z"}], False),
                ([{"when": "2026-03-01T10:00:01Z", "author": "runner", "body": marker}], True),
                ([{"when": "2026-03-01T10:00:01Z", "author": "reviewer", "body": marker}], False),
                ([{"when": "2026-03-01T10:00:01Z", "author": "runner", "body": "Wait"}], False),
                ([{"when": "2026-03-01T10:00:00Z"},
                  {"when": "2026-03-01T10:00:01Z", "author": "runner", "body": marker}], False),
            ]
            for replies, resolves in scenarios:
                with self.subTest(api=api, replies=replies):
                    self.log.write_text("")
                    result = self.run_script("7", "--head", "abc123", "--api", api, "--since",
                                             "2026-03-01T10:00:00Z", thread,
                                             FAKE_GH_NEWEST=json.dumps({thread: replies}), **env)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    [only] = json.loads(result.stdout)["results"]
                    self.assertEqual(only["resolved"], resolves)
                    self.assertEqual(len(self.resolve_calls()), int(resolves))

    def test_since_resolves_nothing_whose_replies_cannot_be_read(self) -> None:
        for api, thread, env in [("graphql", "PRRT_a", {}), ("rest", "101", {"FAKE_GH_PROXY": "1"})]:
            with self.subTest(api=api):
                self.log.write_text("")
                result = self.run_script("7", "--head", "abc123", "--api", api, "--since", "2026-03-01T10:00:00Z",
                                         thread, FAKE_GH_READ_FAIL_ID=thread, **env)
                self.assertEqual(result.returncode, 1, result.stderr)
                [only] = json.loads(result.stdout)["results"]
                self.assertEqual((only["ok"], only["resolved"], only["new_reply"]), (False, None, None))
                self.assertIn("502", only["error"])
                self.assertEqual(self.resolve_calls(), [])

    def test_since_that_is_not_a_utc_time_is_bad_usage(self) -> None:
        result = self.run_script("7", "--head", "abc123", "--api", "graphql", "--since", "yesterday", "PRRT_a")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.calls(), [])

    def test_a_stale_head_resolves_nothing_and_exits_3(self) -> None:
        result = self.run_script("7", "--head", "old999", "--api", "graphql", "PRRT_a", FAKE_GH_HEAD="new456")
        self.assertEqual(result.returncode, 3, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual((data["head"], data["stale"], data["api_mismatch"], data["results"]),
                         ("new456", True, False, []))
        self.assertEqual(self.resolve_calls(), [], "no thread is resolved against a head the audit did not read")

    def test_with_no_thread_ids_it_only_checks_the_head(self) -> None:
        result = self.run_script("7", "--head", "abc123", "--api", "graphql")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual((data["stale"], data["results"]), (False, []))
        self.assertEqual(self.resolve_calls(), [])

    def test_resolves_through_the_ccr_route_where_graphql_is_refused(self) -> None:
        result = self.run_script("7", "--head", "abc123", "--api", "rest", "101", "202", FAKE_GH_PROXY="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["api"], "rest")
        self.assertEqual([(r["thread"], r["route"], r["ok"], r["resolved"]) for r in data["results"]],
                         [("101", "ccr", True, True), ("202", "ccr", True, True)])
        posts = [c for c in self.calls() if any(a.endswith("/resolve") for a in c)]
        self.assertEqual([c[-1] for c in posts], ["repos/o/r/pulls/7/ccr/comments/101/resolve",
                                                  "repos/o/r/pulls/7/ccr/comments/202/resolve"])
        self.assertTrue(all(c[c.index("--method") + 1] == "POST" for c in posts))
        self.assertEqual(len([c for c in self.calls() if c[:2] == ["api", "graphql"]]), 1, "no GraphQL call after refusal")

    def test_ccr_route_on_an_enterprise_host_passes_hostname(self) -> None:
        url = "https://git.example.com/o/r/pull/7"
        result = self.run_script(url, "--head", "abc123", "--api", "rest", "101", FAKE_GH_PROXY="1", FAKE_GH_URL=url,
                                 FAKE_GH_HOST="git.example.com")
        self.assertEqual(result.returncode, 0, result.stderr)
        rest = [c for c in self.calls() if c[:1] == ["api"]]
        self.assertTrue(rest)
        self.assertTrue(all(c[c.index("--hostname") + 1] == "git.example.com" for c in rest))

    def test_a_bare_number_on_an_enterprise_clone_passes_hostname_where_graphql_is_refused(self) -> None:
        clone = Path(self.tmp.name) / "clone"
        clone.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=clone, check=True)
        subprocess.run(["git", "remote", "add", "origin", "git@git.example.com:o/r.git"], cwd=clone, check=True)
        result = self.run_script("7", "--head", "abc123", "--api", "rest", "101", cwd=str(clone), FAKE_GH_PROXY="1",
                                 FAKE_GH_URL="https://git.example.com/o/r/pull/7", FAKE_GH_HOST="git.example.com")
        self.assertEqual(result.returncode, 0, result.stderr)
        rest = [c for c in self.calls() if c[:1] == ["api"]]
        self.assertEqual(len(rest), 3, "the head read, the GraphQL check, and one resolve")
        self.assertTrue(all(c[c.index("--hostname") + 1] == "git.example.com" for c in rest))

    def test_thread_ids_follow_the_options_on_every_python_installed(self) -> None:
        pythons = sorted({p for p in (shutil.which(f"python3.{minor}") for minor in range(9, 14)) if p})
        if not pythons:
            self.skipTest("no python3.9 to python3.13 on PATH")
        for python in pythons:
            with self.subTest(python=python):
                self.log.write_text("")
                result = self.run_script("7", "--head", "abc123", "--api", "graphql", "PRRT_a", python=python)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual([r["thread"] for r in json.loads(result.stdout)["results"]], ["PRRT_a"])

    def test_an_id_of_the_other_apis_shape_is_bad_usage_and_calls_nothing(self) -> None:
        self.assertEqual(self.run_script("7", "--head", "abc123", "--api", "graphql", "PRRT_a", "12345").returncode, 2)
        self.assertEqual(self.run_script("7", "--head", "abc123", "--api", "rest", "101", "PRRT_a",
                                         FAKE_GH_PROXY="1").returncode, 2)
        self.assertEqual(self.calls(), [], "nothing is read or resolved on bad usage")

    def test_explicit_false_fails_the_batch_and_an_absent_state_stays_unknown(self) -> None:
        for api, threads, env in [
            ("graphql", ["PRRT_open", "PRRT_missing", "PRRT_done"], {}),
            ("rest", ["303", "202", "101"], {"FAKE_GH_PROXY": "1"}),
        ]:
            with self.subTest(api=api):
                result = self.run_script("7", "--head", "abc123", "--api", api, *threads, **env,
                                         FAKE_GH_OPEN_ID=threads[0], FAKE_GH_UNKNOWN_ID=threads[1])
                self.assertEqual(result.returncode, 1, result.stdout)
                results = json.loads(result.stdout)["results"]
                self.assertEqual([r["thread"] for r in results], threads)
                self.assertEqual([(r["ok"], r["resolved"]) for r in results],
                                 [(False, False), (True, None), (True, True)])
                self.assertTrue(results[0]["error"])

    def test_a_failed_call_is_reported_and_the_rest_still_run(self) -> None:
        result = self.run_script("7", "--head", "abc123", "--api", "graphql", "PRRT_a", "PRRT_bad", "PRRT_c", FAKE_GH_FAIL_ID="PRRT_bad")
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertEqual([(r["thread"], r["ok"]) for r in data["results"]],
                         [("PRRT_a", True), ("PRRT_bad", False), ("PRRT_c", True)])
        bad = data["results"][1]
        self.assertIsNone(bad["resolved"])
        self.assertIn("Could not resolve to a node", bad["error"])

    def test_an_unreadable_head_exits_1_and_resolves_nothing(self) -> None:
        result = self.run_script("8", "--head", "abc123", "--api", "rest", "101", FAKE_GH_PROXY="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot read the PR's head", result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(self.resolve_calls(), [])

    def test_graphql_ids_from_a_report_where_graphql_worked_are_not_used_where_it_is_refused(self) -> None:
        result = self.run_script("7", "--head", "abc123", "--api", "graphql", "PRRT_a", FAKE_GH_PROXY="1")
        self.assertEqual(result.returncode, 3, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual((data["api"], data["api_mismatch"], data["stale"], data["results"]),
                         ("rest", True, False, []))
        self.assertEqual(self.resolve_calls(), [], "the report's thread ids do not work on this API")

    def test_rest_ids_from_a_report_where_graphql_was_refused_are_not_used_where_it_works(self) -> None:
        result = self.run_script("7", "--head", "abc123", "--api", "rest", "101")
        self.assertEqual(result.returncode, 3, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual((data["api"], data["api_mismatch"], data["results"]), ("graphql", True, []))
        self.assertEqual(self.resolve_calls(), [])

    def test_a_number_reads_origin_and_every_call_names_its_host(self) -> None:
        for env, api, thread in (({}, "graphql", "PRRT_a"), ({"FAKE_GH_PROXY": "1"}, "rest", "101")):
            with self.subTest(api=api):
                self.log.write_text("")
                result = self.run_script("7", "--head", "abc123", "--api", api, "--since", "2026-01-02T00:00:00Z",
                                         thread, **env)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("repos/o/r/pulls/7", self.calls()[0])
                self.assertTrue(all(c[c.index("--hostname") + 1] == "github.com" for c in self.calls()))

    def test_a_failed_resolve_call_is_never_repeated(self) -> None:
        self.run_script("7", "--head", "abc123", "--api", "graphql", "PRRT_down", FAKE_GH_FAIL_ID="PRRT_down",
                        FAKE_GH_FAIL_WITH="HTTP 502: Bad Gateway")
        self.assertEqual(len(self.resolve_calls()), 1, "the first try may have landed")

    def test_an_unknown_api_is_bad_usage(self) -> None:
        self.assertEqual(self.run_script("7", "--head", "abc123", "--api", "soap").returncode, 2)

    def test_a_short_sha_that_starts_the_head_is_current(self) -> None:
        full = "d65850c0b1a2c3d4e5f60718293a4b5c6d7e8f90"
        result = self.run_script("7", "--head", "d65850c", "--api", "graphql", "PRRT_a", FAKE_GH_HEAD=full)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual((data["head"], data["stale"]), (full, False))
        self.assertEqual(len(self.resolve_calls()), 1)

    def test_a_short_sha_that_does_not_start_the_head_is_stale(self) -> None:
        full = "d65850c0b1a2c3d4e5f60718293a4b5c6d7e8f90"
        result = self.run_script("7", "--head", "78615dc", "--api", "graphql", "PRRT_a", FAKE_GH_HEAD=full)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(self.resolve_calls(), [])

    def test_a_prefix_under_7_characters_is_stale(self) -> None:
        full = "d65850c0b1a2c3d4e5f60718293a4b5c6d7e8f90"
        result = self.run_script("7", "--head", "d658", "--api", "graphql", "PRRT_a", FAKE_GH_HEAD=full)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(self.resolve_calls(), [])

    def test_missing_pr_head_or_api_is_bad_usage(self) -> None:
        self.assertEqual(self.run_script().returncode, 2)
        self.assertEqual(self.run_script("7", "PRRT_a").returncode, 2)
        self.assertEqual(self.run_script("7", "--head", "abc123", "PRRT_a").returncode, 2, "--api is required")


if __name__ == "__main__":
    unittest.main()
