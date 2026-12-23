"""Tests for preflight.py against a real Git clone and a stand-in gh that answers REST reads from a fixture.

Every stop before round 1 prints its named result, exits 1, writes nothing in the clone, and sends GitHub nothing but
GET requests. Run: python3 -m unittest discover -s tests (from the skill directory)."""

from __future__ import annotations

import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "preflight.py"
# state.json maps a REST path to the object gh prints for it. A path that is missing answers 404, and one listed in
# "fail" answers that error. Every call is logged, so a test can check that none of them wrote to GitHub.
FAKE_GH = f"""#!{sys.executable}
import json, os, sys
args = sys.argv[1:]
root = os.path.dirname(os.path.abspath(__file__))
state = json.load(open(os.path.join(root, "state.json")))
with open(os.path.join(root, "log"), "a") as log:
    log.write(json.dumps(args) + "\\n")
path = next(a for a in args if a.startswith("repos/"))
if path in state.get("fail", {{}}):
    sys.exit("gh: " + state["fail"][path])
if path not in state["rest"]:
    sys.exit("gh: Not Found (HTTP 404)")
print(json.dumps(state["rest"][path]))
"""
BASE = "org/repo"
FORK = "someone/repo"
HEAD_SHA = "a" * 40
BASE_SHA = "b" * 40


def repo(full_name, push=True):
    return {"full_name": full_name, "permissions": {"admin": False, "maintain": False, "push": push,
                                                    "triage": push, "pull": True}}


def pull(number=7, state="open", merged=False, head_repo=BASE, maintainer_can_modify=False, draft=False):
    return {"number": number, "state": state, "merged": merged, "draft": draft,
            "merged_at": "2026-01-01T00:00:00Z" if merged else None,
            "html_url": f"https://github.com/{BASE}/pull/{number}",
            "maintainer_can_modify": maintainer_can_modify,
            "head": {"ref": "feature", "sha": HEAD_SHA,
                     "repo": {"full_name": head_repo} if head_repo else None},
            "base": {"ref": "main", "sha": BASE_SHA, "repo": {"full_name": BASE}}}


class PreflightTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.clone = self.tmp / "clone"
        self.clone.mkdir()
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        gh = self.bin / "gh"
        gh.write_text(FAKE_GH)
        gh.chmod(0o755)
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", f"https://github.com/{BASE}.git")
        self.state = {"rest": {f"repos/{BASE}": repo(BASE), f"repos/{BASE}/pulls/7": pull()}}

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.clone, check=True, capture_output=True, text=True).stdout

    def run_preflight(self, *args, cwd=None):
        (self.bin / "state.json").write_text(json.dumps(self.state))
        env = {**os.environ, "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}"}
        env.pop("GH_HOST", None)
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd or self.clone, env=env,
                              capture_output=True, text=True)

    def gh_calls(self):
        log = self.bin / "log"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def assert_only_reads(self):
        for call in self.gh_calls():
            with self.subTest(call=call):
                self.assertEqual(call[:3], ["api", "--method", "GET"])
                self.assertNotIn("-f", call)
                self.assertNotIn("-F", call)

    def assert_stop(self, result, name, *phrases):
        self.assertEqual(result.returncode, 1, result.stderr)
        out = json.loads(result.stdout)
        self.assertEqual(out["result"], name)
        for phrase in phrases:
            self.assertIn(phrase, out["reason"])
        self.assertRegex(out.get("runId", ""), r"^[A-Za-z0-9._-]+$")
        self.assertRegex(out.get("startedAt", ""), r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(self.git("status", "--porcelain", "--ignored"), "")
        self.assertFalse((self.clone / ".scratch").exists())
        self.assert_only_reads()
        return out

    def test_ready_returns_paths_commits_and_state_and_creates_the_ignored_run_directory(self):
        result = self.run_preflight("7")
        self.assertEqual(result.returncode, 0, result.stderr)
        out = json.loads(result.stdout)
        self.assertEqual(out["result"], "ready")
        self.assertEqual(out["pull"], {"host": "github.com", "owner": "org", "name": "repo", "number": 7,
                                       "url": f"https://github.com/{BASE}/pull/7", "state": "open", "draft": False})
        self.assertEqual(out["head"], {"repository": BASE, "ref": "feature", "sha": HEAD_SHA})
        self.assertEqual(out["base"], {"repository": BASE, "ref": "main", "sha": BASE_SHA})
        self.assertEqual(out["clone"]["repository"], BASE)
        self.assertEqual(Path(out["clone"]["root"]).resolve(), self.clone.resolve())
        self.assertFalse(out["fork"])
        self.assertEqual(out["pushAccess"], "write")
        run_dir = Path(out["runDir"])
        self.assertTrue(run_dir.is_dir())
        self.assertEqual(run_dir.resolve(),
                         (self.clone / ".scratch/review-fix-loop/pr-7" / out["runId"]).resolve())
        self.assertEqual((self.clone / ".scratch/review-fix-loop/.gitignore").read_text(), "*\n")
        run_log = Path(out["runLog"])
        self.assertEqual(run_log, run_dir / "run-log.md")
        self.assertIn(out["pull"]["url"], run_log.read_text())
        self.assertIn(out["startedAt"], run_log.read_text())
        # The run directory is ignored, so the clone shows no change.
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assert_only_reads()

    def test_existing_ignore_rule_with_non_utf8_comment(self):
        directory = self.clone / ".scratch/review-fix-loop"
        directory.mkdir(parents=True)
        ignore = directory / ".gitignore"
        contents = b"# \xff\n*\n"
        ignore.write_bytes(contents)
        result = self.run_preflight("7")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(ignore.read_bytes(), contents)

    def test_each_run_gets_a_fresh_run_id_and_a_given_one_is_used(self):
        first = json.loads(self.run_preflight("7").stdout)
        second = json.loads(self.run_preflight("7").stdout)
        self.assertNotEqual(first["runId"], second["runId"])
        given = json.loads(self.run_preflight("7", "--run", "r-1").stdout)
        self.assertEqual(given["runId"], "r-1")

    def test_a_run_id_already_used_is_a_stop_and_its_files_are_left_alone(self):
        self.assertEqual(self.run_preflight("7", "--run", "r-1").returncode, 0)
        log = self.clone / ".scratch/review-fix-loop/pr-7/r-1/run-log.md"
        log.write_text("earlier run\n")
        result = self.run_preflight("7", "--run", "r-1")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["result"], "runExists")
        self.assertEqual(log.read_text(), "earlier run\n")

    def test_a_bad_run_id_is_bad_usage(self):
        result = self.run_preflight("7", "--run", "../x")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def test_a_malformed_pull_request_is_bad_usage(self):
        for target in ("abc", "#7", "7a", f"https://github.com/{BASE}/issues/7", ""):
            with self.subTest(target=target):
                result = self.run_preflight(target)
                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertEqual(result.stdout, "")
                self.assertIn("pull request", result.stderr)
        self.assertEqual(self.gh_calls(), [])
        self.assertFalse((self.clone / ".scratch").exists())

    def test_a_url_selects_its_repository(self):
        result = self.run_preflight(f"https://github.com/{BASE}/pull/7")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["pull"]["number"], 7)

    def test_unavailable_working_directory_is_reported_as_not_a_clone(self):
        helper = SCRIPT.parents[2] / "using-github" / "scripts" / "check_push.py"
        with patch.object(sys, "path", [str(helper.parent), *sys.path]):
            helpers = runpy.run_path(str(helper))
        with patch("subprocess.run") as git, patch.object(Path, "cwd", side_effect=FileNotFoundError):
            git.return_value.returncode = 1
            with self.assertRaises(helpers["Stop"]) as raised:
                helpers["check"]("7", {})
        self.assertEqual(raised.exception.result, "notAClone")

    def test_outside_a_clone_is_a_stop_that_names_the_path(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        result = self.run_preflight("7", cwd=outside)
        self.assertEqual(result.returncode, 1)
        out = json.loads(result.stdout)
        self.assertEqual(out["result"], "notAClone")
        self.assertIn(str(outside.resolve()), out["reason"])
        self.assertEqual(list(outside.iterdir()), [])
        self.assertEqual(self.gh_calls(), [])

    def test_a_clone_without_a_github_origin_is_a_stop(self):
        self.git("remote", "remove", "origin")
        result = self.run_preflight("7")
        self.assert_stop(result, "repositoryUnresolved", "origin")
        self.assertEqual(self.gh_calls(), [])

    def test_a_url_still_needs_a_github_origin_and_the_reason_says_so(self):
        self.git("remote", "set-url", "origin", str(self.tmp / "local-mirror"))
        out = self.assert_stop(self.run_preflight(f"https://github.com/{BASE}/pull/7"), "repositoryUnresolved",
                               "origin")
        self.assertNotIn("pass the pull request's URL", out["reason"])
        self.assertIn("even with a pull request URL", out["reason"])
        self.assertEqual(self.gh_calls(), [])

    def test_a_run_directory_that_cannot_be_made_is_a_stop_with_the_run_id_and_start_time(self):
        (self.clone / ".scratch").write_text("not a directory\n")
        result = self.run_preflight("7", "--run", "r-1")
        self.assertEqual(result.returncode, 1, result.stderr)
        out = json.loads(result.stdout)
        self.assertEqual(out["result"], "runDirUnwritable")
        self.assertEqual(out["runId"], "r-1")
        self.assertRegex(out.get("startedAt", ""), r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual((self.clone / ".scratch").read_text(), "not a directory\n")

    def test_an_unreadable_pull_request_is_a_stop(self):
        self.state["rest"].pop(f"repos/{BASE}/pulls/7")
        self.assert_stop(self.run_preflight("7"), "pullUnreadable", "404")

    def test_a_closed_pull_request_is_a_stop(self):
        self.state["rest"][f"repos/{BASE}/pulls/7"] = pull(state="closed")
        self.assert_stop(self.run_preflight("7"), "closed", "closed")

    def test_a_merged_pull_request_is_a_stop(self):
        self.state["rest"][f"repos/{BASE}/pulls/7"] = pull(state="closed", merged=True)
        self.assert_stop(self.run_preflight("7"), "merged", "merged")

    def test_a_clone_of_another_repository_is_a_stop_that_names_both(self):
        self.git("remote", "set-url", "origin", "https://github.com/other/thing.git")
        out = self.assert_stop(self.run_preflight(f"https://github.com/{BASE}/pull/7"), "wrongClone",
                               "other/thing", BASE)
        self.assertEqual(out["clone"]["repository"], "other/thing")

    def test_a_clone_of_the_head_repository_is_accepted(self):
        self.git("remote", "set-url", "origin", f"https://github.com/{FORK}.git")
        self.state["rest"][f"repos/{BASE}/pulls/7"] = pull(head_repo=FORK)
        self.state["rest"][f"repos/{FORK}"] = repo(FORK)
        result = self.run_preflight(f"https://github.com/{BASE}/pull/7")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["fork"])

    def test_a_deleted_head_repository_is_a_stop(self):
        self.state["rest"][f"repos/{BASE}/pulls/7"] = pull(head_repo=None)
        self.assert_stop(self.run_preflight("7"), "headGone", "gone")

    def test_an_unreadable_head_repository_is_a_stop(self):
        self.state["rest"][f"repos/{BASE}/pulls/7"] = pull(head_repo=FORK)
        self.assert_stop(self.run_preflight("7"), "headGone", FORK)

    def test_no_write_access_to_the_head_repository_is_a_stop(self):
        self.state["rest"][f"repos/{BASE}"] = repo(BASE, push=False)
        self.assert_stop(self.run_preflight("7"), "noPushAccess", BASE)

    def test_a_repository_read_without_permissions_is_a_stop(self):
        self.state["rest"][f"repos/{BASE}"] = {"full_name": BASE}
        self.assert_stop(self.run_preflight("7"), "pushAccessUnknown", BASE)

    def test_a_fork_without_maintainer_can_modify_is_a_stop(self):
        self.state["rest"][f"repos/{BASE}/pulls/7"] = pull(head_repo=FORK, maintainer_can_modify=False)
        self.state["rest"][f"repos/{FORK}"] = repo(FORK, push=False)
        out = self.assert_stop(self.run_preflight("7"), "noPushAccess", FORK, "maintainer_can_modify")
        self.assertTrue(out["fork"])
        self.assertFalse(out["maintainerCanModify"])

    def test_a_fork_with_maintainer_can_modify_is_ready(self):
        self.state["rest"][f"repos/{BASE}/pulls/7"] = pull(head_repo=FORK, maintainer_can_modify=True)
        self.state["rest"][f"repos/{FORK}"] = repo(FORK, push=False)
        result = self.run_preflight("7")
        self.assertEqual(result.returncode, 0, result.stderr)
        out = json.loads(result.stdout)
        self.assertTrue(out["fork"])
        self.assertTrue(out["maintainerCanModify"])
        self.assertEqual(out["pushAccess"], "maintainerCanModify")
        self.assertEqual(out["head"]["repository"], FORK)
        self.assert_only_reads()

    def test_maintainer_can_modify_needs_write_access_to_the_base_repository(self):
        self.state["rest"][f"repos/{BASE}/pulls/7"] = pull(head_repo=FORK, maintainer_can_modify=True)
        self.state["rest"][f"repos/{FORK}"] = repo(FORK, push=False)
        self.state["rest"][f"repos/{BASE}"] = repo(BASE, push=False)
        self.assert_stop(self.run_preflight("7"), "noPushAccess", BASE)

    def test_a_fork_with_write_access_to_the_fork_is_ready(self):
        self.state["rest"][f"repos/{BASE}/pulls/7"] = pull(head_repo=FORK, maintainer_can_modify=False)
        self.state["rest"][f"repos/{FORK}"] = repo(FORK, push=True)
        result = self.run_preflight("7")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["pushAccess"], "write")

    def test_a_temporary_read_failure_is_read_once_more_then_reported(self):
        self.state["fail"] = {f"repos/{BASE}/pulls/7": "HTTP 502: Bad Gateway"}
        out = self.assert_stop(self.run_preflight("7"), "pullUnreadable", "502")
        self.assertEqual(len([c for c in self.gh_calls() if f"repos/{BASE}/pulls/7" in c]), 2)
        self.assertNotIn("Traceback", out["reason"])

    def test_help_documents_the_output_fields_and_exit_status(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        text = " ".join(result.stdout.split())
        for phrase in ("Exits 0 when ready", "1 on a stop", "2 on bad usage"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        # Each result and field has a table line of its own, so a name that also appears in other help text still
        # fails the test when its line is gone.
        for name in ("ready", "notAClone", "repositoryUnresolved", "pullUnreadable", "closed", "merged", "headGone",
                     "wrongClone", "noPushAccess", "pushAccessUnknown", "runExists", "runDirUnwritable", "pull",
                     "clone", "head, base", "fork", "maintainerCanModify", "pushAccess", "runId", "runDir", "runLog",
                     "startedAt"):
            with self.subTest(name=name):
                self.assertRegex(result.stdout, rf"(?m)^  {re.escape(name)}\s")


if __name__ == "__main__":
    unittest.main()
