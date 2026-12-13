"""Tests for `read.py prs` against a stand-in gh that pages as the real one does.

Run: python3 -m unittest discover -s tests -p 'test_read_prs.py' (from the skill directory)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "read.py"
REPO = "cipherstash/stack"
FAKE_GH = f"""#!{sys.executable}
import json, os, sys
from urllib.parse import parse_qsl
args = sys.argv[1:]
root = os.path.dirname(os.path.abspath(__file__))
json.dump(args, open(os.path.join(root, "args.json"), "w"))
state = json.load(open(os.path.join(root, "state.json")))
if "--slurp" in args and {{"--jq", "-q", "--template", "-t"}} & set(args):
    sys.exit("the `--slurp` option is not supported with `--jq` or `--template`")
if state.get("stdout") is not None:
    print(state["stdout"]); sys.exit()
path = next(a for a in args if a.startswith("repos/"))
assert path.startswith("repos/cipherstash/stack/pulls?"), path
query = dict(parse_qsl(path.partition("?")[2]))
prs = [p for p in state["prs"] if query["state"] in ("all", p["state"])
       and query.get("base") in (None, p["base"]["ref"]) and query.get("head") in (None, "cipherstash:" + p["head"]["ref"])]
size = int(query.get("per_page", 30))
pages = [prs[i:i + size] for i in range(0, len(prs), size)] or [[]]
if "--paginate" not in args:
    pages = pages[:1]
for number, page in enumerate(pages, 1):
    if number == state.get("fail_page"):
        sys.exit("gh: " + state["error"])
    sys.stdout.write(("[" if number == 1 else ",") + json.dumps(page))
print("]")
"""


def pr(number, title="docs: notes", head="docs/notes", base="main", state="open", merged_at=None):
    return {"number": number, "title": title, "state": state, "merged_at": merged_at, "head": {"ref": head, "repo": {"full_name": REPO}}, "draft": False,
            "base": {"ref": base}, "user": {"login": "dev"}, "html_url": f"https://github.com/{REPO}/pull/{number}"}


class PrsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.bin = Path(tmp.name)

    def run_script(self, *args, gh=True, **state):
        if gh:
            (self.bin / "state.json").write_text(json.dumps(state))
            (self.bin / "gh").write_text(FAKE_GH)
            (self.bin / "gh").chmod(0o755)
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True,
                              env={**os.environ, "PATH": str(self.bin)})

    def open(self, prs, **state):
        return self.run_script("prs", "--repo", REPO, prs=prs, **state)

    def candidates(self, prs, package="lodash", **state):
        return self.run_script("prs", "--repo", REPO, "--base", "main", "--mentions", package, prs=prs, **state)

    def history(self, prs, **state):
        return self.run_script("prs", "--repo", REPO, "--state", "all", "--head", "fix/cip-1-lodash", prs=prs, **state)

    def numbers(self, proc):
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return [p["number"] for p in json.loads(proc.stdout)]

    def assert_failed(self, proc, message, status=1):
        self.assertEqual((proc.returncode, proc.stdout), (status, ""))
        self.assertIn(message, proc.stderr)

    def test_open_and_candidates_reach_the_second_page(self):
        bump = pr(101, "build(deps): bump lodash from 4.17.20 to 4.17.21", "dependabot/npm_and_yarn/lodash-4.17.21")
        prs = [*(pr(n) for n in range(1, 101)), bump]
        self.assertEqual(self.numbers(self.open(prs)), list(range(1, 102)))
        self.assertEqual(json.loads(self.candidates(prs).stdout), [
            {"number": 101, "state": "open", "merged_at": None, "title": bump["title"], "head": bump["head"]["ref"],
             "headRepo": REPO, "base": "main", "user": "dev", "draft": False,
             "url": f"https://github.com/{REPO}/pull/101"}])

    def test_no_prs(self):
        for lookup in (self.open, self.candidates, self.history):
            self.assertEqual(self.numbers(lookup([])), [])

    def test_a_pr_into_another_branch_is_open_but_not_a_candidate(self):
        prs = [pr(1, "bump lodash", base="release/1.x")]
        self.assertEqual((self.numbers(self.open(prs)), self.numbers(self.candidates(prs))), ([1], []))

    def test_candidates_name_the_package_in_the_title_or_head(self):
        for package, title, head in (
                ("lodash", "Bump Lodash", "x"),
                ("lodash", "x", "fix/cip-1-lodash"),
                ("@babel/traverse", "bump @babel/traverse from 7.1 to 7.2", "x"),
                ("@babel/traverse", "x", "dependabot/npm_and_yarn/babel/traverse-7.2"),
                ("@babel/traverse", "x", "fix/cip-1-babel-traverse"),
                ("github.com/jackc/pgx/v5", "x", "dependabot/go_modules/github.com/jackc/pgx/v5-5.5.4")):
            with self.subTest(package=package, title=title, head=head):
                self.assertEqual(self.numbers(self.candidates([pr(1, title, head)], package)), [1])

    def test_a_package_name_inside_another_word_is_not_a_match(self):
        self.assertEqual(self.numbers(self.candidates([pr(1, "docs: news page", "docs/news")], "ws")), [])

    def test_history_keeps_a_merged_pr_on_the_second_page(self):
        mine = [pr(n, head="fix/cip-1-lodash", state="closed") for n in range(1, 101)]
        mine.append(pr(101, head="fix/cip-1-lodash", state="closed", merged_at="2026-10-01T00:00:00Z"))
        proc = self.history([*mine, pr(102)])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        listed = json.loads(proc.stdout)
        self.assertEqual([p["number"] for p in listed], list(range(1, 102)))
        # The fields vanta-remediate's workspace.py --pr-json reads.
        self.assertEqual({k: listed[-1][k] for k in ("number", "state", "merged_at")},
                         {"number": 101, "state": "closed", "merged_at": "2026-10-01T00:00:00Z"})

    def test_a_failure_part_way_prints_none_of_the_pages_read(self):
        prs = [pr(n, "bump lodash", "fix/cip-1-lodash") for n in range(1, 251)]
        for lookup in (self.open, self.candidates, self.history):
            with self.subTest(lookup=lookup.__name__):
                self.assert_failed(lookup(prs, fail_page=3, error="Bad Gateway (HTTP 502)"), "HTTP 502")

    def test_a_refusal_is_reported(self):
        self.assert_failed(self.open([], fail_page=1, error="Resource not accessible (HTTP 403)"), "HTTP 403")

    def test_output_that_is_not_pages_of_prs_fails(self):
        for stdout in ("", "not json", "3"):
            with self.subTest(stdout=stdout):
                self.assert_failed(self.open([], stdout=stdout), "gh ")

    def test_gh_missing(self):
        self.assert_failed(self.run_script("prs", "--repo", REPO, gh=False), "gh (GitHub CLI) is not installed")

    def test_lookups_are_explicit_gets(self):
        """gh turns a call with fields into a POST unless the method is given."""
        self.open([])
        args = json.loads((self.bin / "args.json").read_text())
        self.assertEqual(args[args.index("--method") + 1], "GET")

    def test_bad_repo_is_usage(self):
        self.assert_failed(self.run_script("prs", "--repo", "stack", prs=[]), "OWNER/NAME", status=2)

    def test_the_host_is_named_and_github_com_when_the_repo_gives_none(self):
        for repo, host in ((REPO, "github.com"), ("git.example.com/" + REPO, "git.example.com")):
            with self.subTest(repo=repo):
                self.assertEqual(self.numbers(self.run_script("prs", "--repo", repo, prs=[pr(1)])), [1])
                args = json.loads((self.bin / "args.json").read_text())
                self.assertEqual(args[args.index("--hostname") + 1], host)


if __name__ == "__main__":
    unittest.main()
