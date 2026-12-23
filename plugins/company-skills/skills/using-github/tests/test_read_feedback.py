"""Tests for `read.py feedback` against a fake `gh` on PATH.

Run: python3 -m unittest discover -s <skill>/tests
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "read.py"

FAKE_GH = textwrap.dedent(
    r'''
    #!/usr/bin/env python3
    import json, os, sys
    args = sys.argv[1:]
    with open(os.environ["FAKE_GH_LOG"], "a") as log:
        log.write(json.dumps(args) + "\n")
    if os.environ.get("FAKE_GH_FAIL"):
        sys.stderr.write("HTTP 404: Not Found\n")
        sys.exit(1)
    # FAKE_GH_PERMS maps a login to its permission, to "404", to "flaky" (fails once, then write),
    # or to "down" (always fails). A login it does not name has read.
    perm_path = next((a for a in args if "/collaborators/" in a), None)
    if perm_path:
        login = perm_path.split("/collaborators/")[1].split("/")[0]
        perm = json.loads(os.environ.get("FAKE_GH_PERMS", "{}")).get(login, "read")
        if perm == "flaky":
            seen = [json.loads(line) for line in open(os.environ["FAKE_GH_LOG"])]
            perm = "write" if sum(perm_path in c for c in seen) > 1 else "down"
        if perm == "404":
            sys.stderr.write("HTTP 404: Not Found\n")
            sys.exit(1)
        if perm == "down":
            sys.stderr.write("HTTP 502: Bad Gateway\n")
            sys.exit(1)
        print(json.dumps({"permission": perm, "user": {"login": login}}))
        sys.exit(0)
    if args[:2] == ["api", "graphql"] and os.environ.get("FAKE_GH_PROXY"):
        sys.stderr.write("HTTP 403: GitHub GraphQL is not available from Claude Code sessions; use the REST API\n")
        sys.exit(1)
    if args[:2] != ["api", "graphql"]:
        path = next(a for a in args if a.startswith("repos/"))
        route = path.partition("?")[0]
        more = []
        def u(login):
            return {"login": login} if login else None
        def rc(i, reply_to=None, review=100, line=5, login="alice"):
            return {"id": i, "in_reply_to_id": reply_to, "pull_request_review_id": review,
                    "path": "a.py", "line": line, "original_line": 5, "start_line": None,
                    "side": "RIGHT", "subject_type": "line", "diff_hunk": "@@ -1 +1 @@",
                    "original_commit_id": f"orig{i}", "user": u(login), "body": f"c{i}",
                    "html_url": f"u{i}", "created_at": f"2026-01-0{i % 9 + 1}T00:00:00Z"}
        if route.endswith("/pulls/7"):
            out = {"number": 7, "html_url": os.environ["FAKE_GH_URL"], "title": "T", "user": None,
                   "state": "open", "draft": True, "merged_at": None,
                   "head": {"ref": "feat", "sha": "abc123"}, "base": {"ref": "main"}}
        elif route.endswith("/pulls/comments/2"):
            out = rc(2, reply_to=1, login=os.environ["FAKE_GH_REPLY_AUTHOR"])
            out.update(html_url=os.environ["FAKE_GH_URL"] + "#discussion_r2",
                       body="The cache also omits the workspace ID.")
        elif route.endswith("/pulls/7/comments"):
            out = [rc(1000 + i, review=101) for i in range(100)]
            reply = rc(2, reply_to=1, login=os.environ.get("FAKE_GH_REPLY_AUTHOR"))
            root = rc(1)
            if os.environ.get("FAKE_GH_REPLY_AUTHOR"):
                reply["body"] = "The cache also omits the workspace ID."
            if os.environ.get("FAKE_GH_QUESTION"):
                root["body"] = "needs-decision — Should this use the shared cache?"
                reply["body"] = "Yes, use the shared cache."
            more = [[root, reply, rc(3, line=None), rc(4, review=999), rc(5, reply_to=2)]]
        elif route.endswith("/pulls/7/ccr/review_threads"):
            if os.environ.get("FAKE_GH_PROXY") == "broken":
                sys.stderr.write("HTTP 404: Not Found\n")
                sys.exit(1)
            def thread(ids, resolved=False, line=5):
                return {"resolved": resolved, "outdated": line is None, "path": "a.py",
                        "line": line, "comment_ids": ids}
            out = [thread([1, 2, 5], resolved=True), *(thread([1000 + i]) for i in range(100))]
            more = [[] if os.environ.get("FAKE_GH_OMIT") else [thread([3], line=None)]]
            shape = os.environ.get("FAKE_GH_PROXY")
            if shape == "wrapped":
                out = {"review_threads": out}
            elif shape == "legacy-keys":
                out[0] = {"is_resolved": True, "comments": [{"id": 1}, {"id": 2}, {"id": 5}]}
            elif shape == "string-state":
                out[0]["resolved"] = "false"
            elif shape == "boolean-id":
                out[0]["comment_ids"].append(True)
        elif route.endswith("/pulls/7/reviews"):
            out = [{"id": 10, "user": {"login": "coderabbitai[bot]", "type": "Bot"}, "state": "COMMENTED", "body": "Nitpicks",
                    "html_url": "r10", "submitted_at": "2026-01-01T00:00:00Z", "commit_id": "abc123"},
                   {"id": 11, "user": u("bob"), "state": "APPROVED", "body": "",
                    "html_url": "r11", "submitted_at": "2026-01-01T00:00:00Z", "commit_id": "abc123"},
                   {"id": 999, "user": u("me"), "state": "PENDING", "body": "draft",
                    "html_url": "r999", "submitted_at": None, "commit_id": None}]
            if os.environ.get("FAKE_GH_THREADLESS_QUESTION"):
                out[1].update(user=u("alice"), state="COMMENTED",
                              body="needs-decision — Should this use the shared cache?")
        elif route.endswith("/issues/7/comments"):
            out = [{"id": 20, "user": None, "body": "hi", "html_url": "u20",
                    "created_at": "2026-01-01T00:00:00Z"}]
            if os.environ.get("FAKE_GH_THREADLESS_QUESTION"):
                out.extend({"id": i, "user": u(login), "body": "Yes, see r11.",
                            "html_url": f"u{i}", "created_at": "2026-01-02T00:00:00Z"}
                           for i, login in ((21, "bob"), (22, "carol")))
        else:
            sys.stderr.write(f"HTTP 404: Not Found ({route})\n")
            sys.exit(1)
        print(json.dumps([out, *more] if "--slurp" in args else out))
        sys.exit(0)
    if os.environ.get("FAKE_GH_GRAPHQL_FAIL"):
        sys.stderr.write("HTTP 401: Bad credentials\n")
        sys.exit(1)
    cursor = next((a[7:] for a in args if a.startswith("cursor=")), None)
    def t(i, resolved=False):
        return {"id": f"T{i}", "isResolved": resolved, "resolvedBy": {"login": "bob"} if resolved else None,
                "comments": {"nodes": [{"databaseId": i}]}}
    last = [] if os.environ.get("FAKE_GH_OMIT") else [t(3)]
    nodes = last + [t(4)] if cursor else [t(1, resolved=True), *(t(1000 + i) for i in range(100))]
    print(json.dumps({"data": {"repository": {"pullRequest": {"reviewThreads": {
        "pageInfo": {"hasNextPage": cursor is None, "endCursor": "CUR1"}, "nodes": nodes}}}}}))
    '''
).lstrip()


class PrFeedbackTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        bin_dir = Path(self.tmp.name)
        gh = bin_dir / "gh"
        gh.write_text(FAKE_GH)
        gh.chmod(0o755)
        self.log = bin_dir / "log"
        self.env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
                    "FAKE_GH_LOG": str(self.log), "FAKE_GH_URL": "https://github.com/o/r/pull/7"}
        # A bare number means the repository at origin.
        self.clone = bin_dir / "clone"
        subprocess.run(["git", "init", "-q", str(self.clone)], check=True)
        self.set_origin("https://github.com/o/r.git")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_script(self, *args: str, **env: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-I", str(SCRIPT), "feedback", *args], capture_output=True,
                              text=True, env={**self.env, **env}, cwd=self.clone)

    def set_origin(self, url: str) -> None:
        subprocess.run(["git", "config", "remote.origin.url", url], cwd=self.clone, check=True)

    def calls(self) -> list[list[str]]:
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def test_help_describes_resolver_metadata_on_the_proxy(self) -> None:
        result = subprocess.run([sys.executable, "-I", str(SCRIPT), "--help"],
                                capture_output=True, text=True, cwd=self.clone)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("resolvedBy is null when the proxy answers", result.stdout)

    def test_the_feedback_differs_only_in_resolver_metadata_between_routes(self) -> None:
        found = {}
        for route, env in (("graphql", {}), ("refused", {"FAKE_GH_PROXY": "1"})):
            result = self.run_script("7", **env)
            self.assertEqual(result.returncode, 0, result.stderr)
            found[route] = json.loads(result.stdout)
            del found[route]["fetchedAt"]
        graphql_resolvers = {t["id"]: t.pop("resolvedBy") for t in found["graphql"]["threads"]}
        self.assertEqual(graphql_resolvers[1], "bob")
        self.assertIsNone(graphql_resolvers[3])
        for thread in found["refused"]["threads"]:
            self.assertIsNone(thread.pop("resolvedBy"), f"thread {thread['id']}")
        self.assertEqual(found["graphql"], found["refused"])
        data = found["refused"]
        self.assertEqual(set(data), {"pr", "threads", "reviews", "pendingReview", "comments"})
        pr = data["pr"]
        self.assertEqual((pr["headRefOid"], pr["author"], pr["state"], pr["isDraft"]), ("abc123", "ghost", "OPEN", True))
        threads = {t["id"]: t for t in data["threads"]}
        self.assertNotIn(4, threads, "a pending review's comment must be excluded")
        self.assertEqual(len(threads), 102, "comments and threads past the first page")
        one = threads[1]
        self.assertEqual([c["id"] for c in one["comments"]], [1, 2, 5], "replies, including nested, join the root thread")
        self.assertTrue(one["resolved"])
        self.assertEqual(one["comments"][1]["author"], "ghost")
        self.assertEqual((one["originalCommit"], one["side"], one["subject"], one["diffHunk"]),
                         ("orig1", "RIGHT", "LINE", "@@ -1 +1 @@"))
        self.assertFalse(one["truncated"])
        three = threads[3]
        self.assertEqual((three["resolved"], three["outdated"]), (False, True))
        self.assertEqual([(r["id"], r["commit"]) for r in data["reviews"]], [(10, "abc123")])
        self.assertTrue(data["pendingReview"])
        self.assertEqual(data["comments"][0]["author"], "ghost")

    def test_graphql_reads_only_the_threads_state(self) -> None:
        self.run_script("https://github.com/o/r/pull/7")
        graphql = [c for c in self.calls() if c[:2] == ["api", "graphql"]]
        self.assertEqual(len(graphql), 2, "one call per page of threads")
        for call in graphql:
            self.assertIn("reviewThreads(", next(a for a in call if a.startswith("query=")))
            self.assertEqual((call[call.index("owner=o") - 1], call[call.index("number=7") - 1]), ("-f", "-F"))
        self.assertIn("cursor=CUR1", graphql[1])

    def test_with_neither_route_it_fails_and_prints_no_thread_state(self) -> None:
        result = self.run_script("7", FAKE_GH_PROXY="broken")
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertIn("cannot read whether the review threads are resolved", result.stderr)
        self.assertIn("HTTP 404", result.stderr)

    def test_the_proxy_rejects_unsupported_response_shapes(self) -> None:
        for shape in ("wrapped", "legacy-keys", "string-state", "boolean-id"):
            with self.subTest(shape=shape):
                result = self.run_script("7", FAKE_GH_PROXY=shape)
                self.assertEqual((result.returncode, result.stdout), (1, ""))
                self.assertIn("cannot read whether the review threads are resolved", result.stderr)

    def test_a_thread_whose_state_is_missing_fails_the_read(self) -> None:
        for env in ({}, {"FAKE_GH_PROXY": "1"}):
            with self.subTest(env=env):
                result = self.run_script("7", FAKE_GH_OMIT="1", **env)
                self.assertEqual((result.returncode, result.stdout), (1, ""))
                self.assertIn("did not say whether the review thread u3 is resolved", result.stderr)

    def test_an_access_refusal_from_graphql_does_not_try_the_proxy(self) -> None:
        result = self.run_script("7", FAKE_GH_GRAPHQL_FAIL="1")
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertIn("HTTP 401", result.stderr)
        self.assertFalse(any("/ccr/" in a for c in self.calls() for a in c))

    def test_every_call_names_its_host(self) -> None:
        for env in ({}, {"FAKE_GH_PROXY": "1"}):
            with self.subTest(env=env):
                self.log.unlink(missing_ok=True)
                self.assertEqual(self.run_script("7", "--permissions", **env).returncode, 0)
                self.assertTrue(all(c[c.index("--hostname") + 1] == "github.com" for c in self.calls()))

    def test_a_number_where_origin_is_claude_codes_proxy_reads_github_com(self) -> None:
        for url in ("http://local_proxy@127.0.0.1:41729/git/o/r", "http://local_proxy@127.0.0.1:41729/git/o/r.git"):
            with self.subTest(url=url):
                self.log.unlink(missing_ok=True)
                self.set_origin(url)
                result = self.run_script("7", FAKE_GH_PROXY="1")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("repos/o/r/pulls/7", self.calls()[0])
                self.assertTrue(all(c[c.index("--hostname") + 1] == "github.com" for c in self.calls()))

    def test_enterprise_host_passes_hostname(self) -> None:
        self.set_origin("git@git.example.com:o/r.git")
        result = self.run_script("7", FAKE_GH_URL="https://git.example.com/o/r/pull/7")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(all(c[c.index("--hostname") + 1] == "git.example.com" for c in self.calls()))

    def test_gh_failure_exits_1_with_message(self) -> None:
        result = self.run_script("7", FAKE_GH_FAIL="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("HTTP 404", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_rest_fallback_from_url_on_enterprise_host(self) -> None:
        url = "https://git.example.com/o/r/pull/7"
        result = self.run_script(url, FAKE_GH_PROXY="1", FAKE_GH_URL=url, FAKE_GH_HOST="git.example.com")
        self.assertEqual(result.returncode, 0, result.stderr)
        rest = [c for c in self.calls() if c[:1] == ["api"] and "graphql" not in c]
        self.assertTrue(all(c[c.index("--hostname") + 1] == "git.example.com" for c in rest))
        self.assertTrue(any(any("repos/o/r/pulls/7/ccr/review_threads" in a for a in c) for c in rest))

    def test_rejects_branch_target(self) -> None:
        result = self.run_script("feat", FAKE_GH_PROXY="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("PR number or URL", result.stderr)

    def test_records_when_the_fetch_started_in_utc(self) -> None:
        # review-resolve compares each thread's replies with this time, so a reply posted after the audit
        # read the feedback keeps its thread open (ticket #384).
        before = datetime.now(timezone.utc).replace(microsecond=0)
        for env in ({}, {"FAKE_GH_PROXY": "1"}):
            with self.subTest(env=env):
                result = self.run_script("7", **env)
                self.assertEqual(result.returncode, 0, result.stderr)
                fetched = json.loads(result.stdout)["fetchedAt"]
                self.assertRegex(fetched, r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
                when = datetime.strptime(fetched, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                self.assertLessEqual(before, when)
                self.assertLessEqual(when, datetime.now(timezone.utc))

    def test_resolver_accepts_the_audit_fetch_time(self) -> None:
        resolver = SCRIPT.parent / "resolve_threads.py"
        result = self.run_script("7")
        self.assertEqual(result.returncode, 0, result.stderr)
        audit = json.loads(result.stdout)
        check = subprocess.run(
            [sys.executable, "-I", str(resolver), "7", "--head", audit["pr"]["headRefOid"],
             "--since", audit["fetchedAt"]],
            capture_output=True, text=True, env=self.env, cwd=self.clone,
        )
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertEqual(json.loads(check.stdout)["results"], [])

    def permission_calls(self) -> list[list[str]]:
        return [c for c in self.calls() if any("/collaborators/" in a for a in c)]

    def test_leaves_out_author_permissions_unless_asked(self) -> None:
        data = json.loads(self.run_script("7").stdout)
        self.assertNotIn("authors", data)
        self.assertEqual(self.permission_calls(), [])

    def test_permissions_reads_each_authors_permission_once_over_rest(self) -> None:
        # Ticket #384: the audit carries each source's provenance, so the loop decides trust from GitHub's
        # answer, not the comment's text. A deleted account or a GitHub App is never looked up.
        result = self.run_script("7", "--permissions", FAKE_GH_PERMS='{"alice": "admin"}')
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["authors"], {
            "alice": {"permission": "admin", "bot": False, "error": None},
            "coderabbitai[bot]": {"permission": "none", "bot": True, "error": None},
        })
        self.assertEqual(data["unverified"], [])
        paths = [c[-1] for c in self.permission_calls()]
        self.assertEqual(paths, ["repos/o/r/collaborators/alice/permission"])

    def audit_snapshot(self, operation, **request):
        script = SCRIPT.with_name("audit_snapshot.py")
        result = subprocess.run([sys.executable, str(script), operation],
                                input=json.dumps(request), capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_resolved_thread_finding_uses_only_the_reply_for_assignments(self):
        for permission in ("read", "write"):
            with self.subTest(permission=permission):
                result = self.run_script("7", "--permissions", FAKE_GH_REPLY_AUTHOR="bob",
                                         FAKE_GH_PERMS=json.dumps({"alice": "admin", "bob": permission}))
                self.assertEqual(result.returncode, 0, result.stderr)
                feedback = json.loads(result.stdout)
                sources = self.audit_snapshot("resolved-reply-sources", feedback=feedback, thread_id=1,
                                              reply_urls=["u1", "u2"])
                self.assertEqual(list(sources), ["u2"])
                self.assertEqual(sources["u2"]["body"], "The cache also omits the workspace ID.")
                self.assertEqual(sources["u2"]["author"], "bob")
                self.assertEqual(sources["u2"]["thread"], 1)
                self.assertEqual(sources["u2"]["permission"], permission)
                pr = feedback["pr"]["url"]
                url = f"{pr}#discussion_r2"
                direct_env = {**self.env, "FAKE_GH_REPLY_AUTHOR": "bob",
                              "FAKE_GH_PERMS": json.dumps({"bob": permission})}
                reply = subprocess.check_output(
                    ["gh", "api", "repos/o/r/pulls/comments/2", "--hostname", "github.com"],
                    env=direct_env, text=True,
                )
                permission_response = subprocess.check_output(
                    ["gh", "api", "repos/o/r/collaborators/bob/permission", "--hostname", "github.com"],
                    env=direct_env, text=True,
                )
                direct_reply = json.loads(reply)
                assigned = self.audit_snapshot(
                    "assignments", findings={"reply-claim": [url]}, sources={url: direct_reply},
                    pr=pr, permissions={"bob": json.loads(permission_response)["permission"]},
                    automated_reviewers=[],
                )
                expected = {"reply-claim": [{"url": url, "body": direct_reply["body"]}]} if permission == "write" else {}
                self.assertEqual(assigned, expected)

    def test_posted_question_requires_a_trusted_answer(self):
        for permission, expected in (("read", {"status": "needs-decision", "answers": []}),
                                     ("write", {"status": "has-trusted-answer", "answers": ["u2"]})):
            with self.subTest(permission=permission):
                result = self.run_script("7", "--permissions", FAKE_GH_REPLY_AUTHOR="bob", FAKE_GH_QUESTION="1",
                                         FAKE_GH_PERMS=json.dumps({"alice": "admin", "bob": permission}))
                self.assertEqual(result.returncode, 0, result.stderr)
                decision = self.audit_snapshot("question-answers", feedback=json.loads(result.stdout),
                                               question_url="u1", answer_urls=["u2"])
                self.assertEqual(decision, expected)

    def test_threadless_review_question_filters_conversation_answers(self):
        result = self.run_script("7", "--permissions", FAKE_GH_PROXY="1",
                                 FAKE_GH_THREADLESS_QUESTION="1",
                                 FAKE_GH_PERMS='{"alice": "admin", "bob": "read", "carol": "write"}')
        self.assertEqual(result.returncode, 0, result.stderr)
        feedback = json.loads(result.stdout)
        for candidates, expected in (
            (["u21"], {"status": "needs-decision", "answers": []}),
            (["u21", "u22"], {"status": "has-trusted-answer", "answers": ["u22"]}),
        ):
            with self.subTest(candidates=candidates):
                decision = self.audit_snapshot("question-answers", feedback=feedback,
                                               question_url="r11", answer_urls=candidates)
                self.assertEqual(decision, expected)

    def test_question_answer_boundaries(self):
        question = {"url": "question", "createdAt": "2026-09-02T00:00:00Z"}
        answer = {"url": "answer", "createdAt": "2026-09-03T00:00:00Z",
                  "author": "reviewer", "bot": False}
        feedback = {"threads": [{"comments": [question, answer]}], "reviews": [], "comments": [],
                    "authors": {"reviewer": {"permission": "admin"}}}
        for boundary in ("earlier", "equal", "other-thread", "conversation", "automated"):
            with self.subTest(boundary=boundary):
                candidate = dict(answer)
                snapshot = {**feedback, "threads": [{"comments": [question, candidate]}]}
                request = {"feedback": snapshot, "question_url": "question", "answer_urls": ["answer"]}
                if boundary in ("earlier", "equal"):
                    candidate["createdAt"] = ("2026-09-01T00:00:00Z" if boundary == "earlier"
                                              else question["createdAt"])
                elif boundary == "other-thread":
                    snapshot["threads"] = [{"comments": [question]}, {"comments": [candidate]}]
                elif boundary == "conversation":
                    snapshot["threads"] = [{"comments": [question]}]
                    snapshot["comments"] = [candidate]
                else:
                    request["automated_reviewers"] = ["reviewer"]
                self.assertEqual(self.audit_snapshot("question-answers", **request),
                                 {"status": "needs-decision", "answers": []})
        self.assert_snapshot_error("question-answers", "Question URL", feedback=feedback,
                                   question_url="unknown", answer_urls=["answer"])

    def assert_snapshot_error(self, operation, message, **request):
        result = subprocess.run([sys.executable, str(SCRIPT.with_name("audit_snapshot.py")), operation],
                                input=json.dumps(request), capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn(message, result.stderr)

    def test_invalid_resolved_reply_sources(self):
        for thread_id, resolved, urls, message in (
            ("1", True, ["reply"], "integer"),
            (True, True, ["reply"], "integer"),
            (2, True, ["reply"], "missing"),
            (1, False, ["reply"], "unresolved"),
            (1, True, ["reply", "unknown"], "Unknown reply URL"),
        ):
            with self.subTest(thread_id=thread_id, resolved=resolved, urls=urls):
                feedback = {"threads": [{"id": 1, "resolved": resolved, "comments": [
                    {"url": "root"}, {"url": "reply", "author": "bob", "bot": False},
                ]}]}
                self.assert_snapshot_error("resolved-reply-sources", message, feedback=feedback,
                                           thread_id=thread_id, reply_urls=urls)

    def test_snapshot_cli_runs_in_isolated_mode(self):
        result = subprocess.run([sys.executable, "-I", str(SCRIPT.with_name("audit_snapshot.py")), "--help"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_permissions_reports_a_404_as_no_access(self) -> None:
        result = self.run_script("7", "--permissions", FAKE_GH_PERMS='{"alice": "404"}')
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["authors"]["alice"], {"permission": "none", "bot": False, "error": None})
        self.assertEqual(data["unverified"], [])

    def test_permissions_retries_a_failed_lookup_once(self) -> None:
        result = self.run_script("7", "--permissions", FAKE_GH_PERMS='{"alice": "flaky"}')
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["authors"]["alice"], {"permission": "write", "bot": False, "error": None})
        self.assertEqual(len([c for c in self.permission_calls() if "alice" in c[-1]]), 2)

    def test_permissions_lists_an_author_it_still_cannot_read_as_unverified(self) -> None:
        # #321: an author whose permission was not read is unverified, never "unknown" or untrusted by default.
        result = self.run_script("7", "--permissions", FAKE_GH_PERMS='{"alice": "down"}')
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertIsNone(data["authors"]["alice"]["permission"])
        self.assertIn("502", data["authors"]["alice"]["error"])
        self.assertEqual(data["unverified"], ["alice"])
        self.assertEqual(len([c for c in self.permission_calls() if "alice" in c[-1]]), 2, "one retry, no more")

    def test_permissions_on_an_enterprise_host_passes_hostname(self) -> None:
        result = self.run_script("https://git.example.com/o/r/pull/7", "--permissions",
                                 FAKE_GH_URL="https://git.example.com/o/r/pull/7")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.permission_calls()
        self.assertTrue(calls)
        self.assertTrue(all(c[c.index("--hostname") + 1] == "git.example.com" for c in calls))

    def test_bad_usage_exits_2(self) -> None:
        self.assertEqual(self.run_script().returncode, 2)


if __name__ == "__main__":
    unittest.main()
