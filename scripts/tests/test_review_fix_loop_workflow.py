"""Tests for the review-fix-loop skill's workflows/review-fix-loop.js (ticket #197, spec #194).

The workflow is a Claude Code Workflow script. These tests run it under Node with a stub
agent() that returns canned results per agent label, and assert on the agents it starts and
what it returns. No model, git or GitHub call is made.
"""

import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "plugins" / "company-skills" / "skills" / "review-fix-loop"
SCRIPT = SKILL_DIR / "workflows" / "review-fix-loop.js"
NODE = shutil.which("node")

# The stub runtime. SCENARIO is a JSON object:
#   args       the workflow's args
#   overrides  {label: result}; a label mapped to null makes that agent fail
HARNESS = r"""
const SCENARIO = JSON.parse(process.env.SCENARIO);
const calls = [];
const args = SCENARIO.args;
const log = () => {};
const phase = () => {};
const round = label => Number((label.match(/r(\d+)/) || [])[1]);

function canned(label, prompt) {
  if (label in SCENARIO.overrides) return SCENARIO.overrides[label];
  if (label === 'pr') {
    return { number: 7, url: 'https://example.test/o/r/pull/7', repo: 'o/r', headBranch: 'feat/x',
             base: 'main', headSha: 'h0', draft: true, canPush: true, workingRepo: 'o/r', gitDir: '/clone/.git',
             decisions: [], deviations: [] };
  }
  if (label.startsWith('audit')) {
    return { headSha: 'h' + (round(label) - 1), unresolved: [], needsDecision: [], ci: 'passed',
             counts: { total: 0, unresolved: 0, addressed: 0, refuted: 0, needsDecision: 0 }, deviations: [] };
  }
  if (label.startsWith('fix')) {
    const ids = [...prompt.matchAll(/"id": "([^"]+)"/g)].map(m => m[1]);
    return { headSha: 'h' + round(label), pushed: true, fixed: ids, refuted: [], needsDecision: [],
             checks: [], decisions: [], deviations: [] };
  }
  if (label.startsWith('wait')) {
    return { headSha: 'h' + round(label), ci: 'passed', failingChecks: [], deviations: [] };
  }
  if (label === 'run report') return { status: 'ok', report: 'report' };
  throw new Error('no canned result for ' + label);
}

async function agent(prompt, opts) {
  calls.push({ label: opts.label, model: opts.model || null, isolation: opts.isolation || null, prompt });
  await new Promise(r => setTimeout(r, 1));
  return canned(opts.label, prompt);
}

(async () => {
  let out = null, error = null;
  try {
    out = await (async () => {
/*SCRIPT*/
    })();
  } catch (e) {
    error = e.message;
  }
  process.stdout.write(JSON.stringify({ out, error, calls }));
})();
"""


def run(overrides=None, **args):
    body = SCRIPT.read_text().replace("export const meta", "const meta", 1)
    source = HARNESS.replace("/*SCRIPT*/", body)
    scenario = {"args": {"pr": 7, **args}, "overrides": overrides or {}}
    result = subprocess.run(
        [NODE, "-"], input=source, capture_output=True, text=True, timeout=60,
        env={**os.environ, "SCENARIO": json.dumps(scenario)},
    )
    if result.returncode != 0:
        raise AssertionError(f"node failed:\n{result.stderr}")
    return json.loads(result.stdout)


def finding(id, key, severity="major", pre_existing=False, source="https://example.test/c/1"):
    return {"id": id, "key": key, "severity": severity, "location": "a.go:1", "claim": "claim " + id,
            "evidence": "e", "source": source, "preExisting": pre_existing}


def audit(head, *unresolved, ci="passed", failing=None):
    n = len(unresolved)
    return {"headSha": head, "unresolved": list(unresolved), "needsDecision": [], "ci": ci,
            "failingChecks": failing or [],
            "counts": {"total": n, "unresolved": n, "addressed": 0, "refuted": 0, "needsDecision": 0},
            "deviations": []}


def labels(result, prefix=""):
    return [c["label"] for c in result["calls"] if c["label"].startswith(prefix)]


def prompt(result, label):
    return " ".join(next(c["prompt"] for c in result["calls"] if c["label"] == label).split())


def texts(result, kind=None):
    return [e["text"] for e in result["out"]["ledger"] if kind is None or e["kind"] == kind]


@unittest.skipUnless(NODE or os.environ.get("CI"), "node is not installed")
class ReviewFixLoopWorkflowTest(unittest.TestCase):
    def setUp(self):
        if not NODE:
            self.fail("node is required in CI to test the review-fix-loop workflow")

    def test_a_clean_first_audit_ends_the_run_with_no_fix(self):
        r = run()
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r), ["pr", "audit r1", "run report"])
        self.assertEqual(r["out"]["stop"], "nothing open")
        self.assertEqual(r["out"]["rounds"], [])

    def test_one_round_that_fixes_everything_then_stops(self):
        r = run({"audit r1": audit("h0", finding("F1", "k1"))})
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r), ["pr", "audit r1", "fix r1", "wait r1", "audit r2", "run report"])
        self.assertIn('"F1"', prompt(r, "fix r1"))
        self.assertIn("head h1", prompt(r, "wait r1"))
        self.assertEqual(r["out"]["stop"], "nothing open")
        self.assertEqual(r["out"]["head"], "h1")
        self.assertEqual(len(r["out"]["rounds"]), 1)
        self.assertEqual(r["out"]["rounds"][0]["fixed"], ["F1"])

    def new_finding_every_audit(self, audits):
        return {f"audit r{n}": audit(f"h{n - 1}", finding(f"F{n}", f"k{n}")) for n in range(1, audits + 1)}

    def test_stops_at_three_rounds_and_says_to_rethink(self):
        r = run(self.new_finding_every_audit(5))
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r, "fix"), ["fix r1", "fix r2", "fix r3"])
        # The head round 3 pushed is audited once more, so the report lists what is open on it.
        self.assertEqual(labels(r, "audit"), ["audit r1", "audit r2", "audit r3", "audit r4"])
        self.assertEqual(r["out"]["stop"], "round cap")
        self.assertEqual([f["id"] for f in r["out"]["open"]], ["F4"])
        report = prompt(r, "run report")
        self.assertIn("rethink the approach", report)
        self.assertIn("claim F4", report)

    def test_rethinking_is_said_only_at_the_cap(self):
        r = run({"audit r1": audit("h0", finding("F1", "k1"))})
        self.assertNotIn("rethink the approach", prompt(r, "run report"))

    def test_a_rounds_override_changes_the_cap(self):
        r = run(self.new_finding_every_audit(5), rounds=1)
        self.assertEqual(labels(r, "fix"), ["fix r1"])
        self.assertEqual(r["out"]["stop"], "round cap")
        self.assertEqual([f["id"] for f in r["out"]["open"]], ["F2"])
        r = run(self.new_finding_every_audit(6), rounds=4)
        self.assertEqual(labels(r, "fix"), ["fix r1", "fix r2", "fix r3", "fix r4"])
        self.assertEqual(r["out"]["stop"], "round cap")

    def test_a_round_that_pushes_nothing_stops_the_run(self):
        unpushed = {"headSha": "h0", "pushed": False, "fixed": [], "refuted": ["F1"], "needsDecision": [],
                    "checks": [], "decisions": [], "deviations": []}
        r = run({**self.new_finding_every_audit(3), "fix r1": unpushed})
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r), ["pr", "audit r1", "fix r1", "run report"])
        self.assertEqual(r["out"]["stop"], "nothing pushed")
        self.assertEqual(r["out"]["head"], "h0")
        self.assertEqual([f["id"] for f in r["out"]["open"]], ["F1"])

    def test_a_fixed_finding_coming_back_open_stops_the_run(self):
        # The audit mints new ids each time; the finding's key is what stays the same.
        back = finding("F9", "k1")
        r = run({"audit r1": audit("h0", finding("F1", "k1")),
                 "audit r2": audit("h1", finding("F2", "k2"), back),
                 "audit r3": audit("h2", finding("F3", "k3"))})
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r, "fix"), ["fix r1"])
        self.assertEqual(r["out"]["stop"], "fixed finding came back")
        self.assertEqual([f["id"] for f in r["out"]["cameBack"]], ["F9"])
        report = prompt(r, "run report")
        self.assertIn("claim F9", report)
        self.assertIn("fixed in round 1", report)

    def test_minor_and_pre_existing_findings_never_reach_review_fix(self):
        minor = finding("M1", "km", severity="minor")
        old = finding("P1", "kp", severity="critical", pre_existing=True)
        r = run({"audit r1": audit("h0", finding("F1", "k1"), minor, old),
                 "audit r2": audit("h1", minor, old)})
        self.assertIsNone(r["error"])
        fix = prompt(r, "fix r1")
        self.assertIn('"F1"', fix)
        self.assertNotIn('"M1"', fix)
        self.assertNotIn('"P1"', fix)
        # With only report-only findings left, nothing keeps the run going.
        self.assertEqual(labels(r, "fix"), ["fix r1"])
        self.assertEqual(r["out"]["stop"], "nothing open")
        self.assertEqual(sorted(f["id"] for f in r["out"]["reportOnly"]), ["M1", "P1"])
        report = prompt(r, "run report")
        self.assertIn("claim M1", report)
        self.assertIn("claim P1", report)

    def test_only_report_only_findings_on_the_first_audit_start_no_fix(self):
        r = run({"audit r1": audit("h0", finding("M1", "km", severity="minor"))})
        self.assertEqual(labels(r, "fix"), [])
        self.assertEqual(r["out"]["stop"], "nothing open")

    def test_failing_ci_keeps_the_run_going(self):
        r = run({"audit r1": audit("h0", ci="failed")})
        self.assertEqual(labels(r, "fix"), ["fix r1"])
        self.assertIn('"source": "CI"', prompt(r, "fix r1"))
        self.assertTrue(any("listed no CI finding" in t for t in texts(r, "deviation")))

    def test_a_ci_finding_the_audit_listed_is_not_added_twice(self):
        ci = finding("C1", "ci:test", severity="major", source="CI")
        r = run({"audit r1": audit("h0", ci, ci="failed")})
        self.assertEqual(prompt(r, "fix r1").count('"source": "CI"'), 1)

    def test_each_failing_check_the_audit_did_not_list_is_added(self):
        lint = finding("C1", "ci:lint", severity="major", source="CI")
        r = run({"audit r1": audit("h0", lint, ci="failed", failing=["lint", "test"])})
        fix = prompt(r, "fix r1")
        self.assertEqual(fix.count('"source": "CI"'), 2)
        self.assertIn('"key": "ci:test"', fix)
        self.assertEqual(fix.count('"key": "ci:lint"'), 1)
        self.assertTrue(any("did not list this failing check; added ci:test" in t for t in texts(r, "deviation")))

    def test_an_added_ci_finding_never_reuses_an_audit_id(self):
        r = run({"audit r1": audit("h0", finding("CI", "k1"), ci="failed", failing=["test"])})
        ids = [f["id"] for f in r["out"]["rounds"][0]["findings"]]
        self.assertEqual(len(ids), len(set(ids)), ids)

    def test_each_round_keeps_its_findings_with_their_claims(self):
        r = run({"audit r1": audit("h0", finding("F1", "k1")), "audit r2": audit("h1", finding("F2", "k2")),
                 "audit r3": audit("h2")})
        self.assertEqual([[f["claim"] for f in x["findings"]] for x in r["out"]["rounds"]],
                         [["claim F1"], ["claim F2"]])

    def test_wait_rounds_must_be_a_whole_number_of_one_or_more(self):
        for bad in (0, -1, "x", 1.5):
            with self.subTest(bad=bad):
                r = run(waitRounds=bad)
                self.assertIn("waitRounds", r["error"] or "")

    def test_a_ci_finding_that_comes_back_stops_the_run(self):
        r = run({"audit r1": audit("h0", ci="failed"), "audit r2": audit("h1", ci="failed")})
        self.assertEqual(labels(r, "fix"), ["fix r1"])
        self.assertEqual(r["out"]["stop"], "fixed finding came back")

    def test_a_ci_finding_the_script_added_and_one_the_audit_listed_match(self):
        # Round 1: the audit names the failing check but lists no CI finding, so the script adds it.
        # Round 2: the audit lists the same check as a finding. The keys must match.
        listed = finding("C2", "ci:test", severity="major", source="CI")
        r = run({"audit r1": audit("h0", ci="failed", failing=["test"]),
                 "audit r2": audit("h1", listed, ci="failed", failing=["test"])})
        self.assertIn('"key": "ci:test"', prompt(r, "fix r1"))
        self.assertEqual(labels(r, "fix"), ["fix r1"])
        self.assertEqual(r["out"]["stop"], "fixed finding came back")
        self.assertEqual([f["id"] for f in r["out"]["cameBack"]], ["C2"])

    def test_a_different_failing_check_is_not_a_finding_that_came_back(self):
        r = run({"audit r1": audit("h0", ci="failed", failing=["A"]),
                 "audit r2": audit("h1", ci="failed", failing=["B"])})
        self.assertEqual(labels(r, "fix"), ["fix r1", "fix r2"])
        self.assertIn('"key": "ci:B"', prompt(r, "fix r2"))
        self.assertNotIn('"key": "ci:A"', prompt(r, "fix r2"))

    def test_the_script_adds_one_ci_finding_per_failing_check(self):
        r = run({"audit r1": audit("h0", ci="failed", failing=["lint", "test"])})
        fix = prompt(r, "fix r1")
        self.assertIn('"key": "ci:lint"', fix)
        self.assertIn('"key": "ci:test"', fix)
        self.assertEqual(fix.count('"source": "CI"'), 2)

    def test_ci_still_running_on_the_pushed_head_is_not_reported_clean(self):
        pending = {"headSha": "h1", "ci": "pending", "failingChecks": [], "deviations": []}
        r = run({"audit r1": audit("h0", finding("F1", "k1")),
                 "wait r1": pending, "wait r1.2": pending, "wait r1.3": pending,
                 "audit r2": audit("h1", ci="pending")})
        self.assertIsNone(r["error"])
        self.assertEqual(r["out"]["stop"], "CI still running")
        report = prompt(r, "run report")
        self.assertNotIn("no failing CI", report)
        self.assertIn("still running on h1", report)

    def test_a_pull_request_of_another_repository_is_not_pushed_from_this_clone(self):
        other = {"number": 12, "url": "https://example.test/o/y/pull/12", "repo": "o/y", "headBranch": "feat/x",
                 "base": "main", "headSha": "h0", "draft": False, "canPush": True, "workingRepo": "o/x",
                 "decisions": [], "deviations": []}
        r = run({"pr": other}, pr="https://example.test/o/y/pull/12")
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r), ["pr", "run report"])
        self.assertEqual(r["out"]["stop"], "cannot push")
        self.assertIn("o/x", prompt(r, "run report"))
        self.assertIn("o/y", prompt(r, "run report"))

    def test_the_same_repository_in_another_case_is_pushed_from_this_clone(self):
        same = {"number": 7, "url": "u", "repo": "O/R", "headBranch": "feat/x", "base": "main",
                "headSha": "h0", "draft": False, "canPush": True, "workingRepo": "o/r", "gitDir": "/clone/.git",
                "decisions": [], "deviations": []}
        r = run({"pr": same})
        self.assertEqual(r["out"]["stop"], "nothing open")

    def test_a_pull_request_read_without_the_working_repository_stops(self):
        unknown = {"number": 7, "url": "u", "repo": "o/r", "headBranch": "feat/x", "base": "main",
                   "headSha": "h0", "draft": False, "canPush": True, "decisions": [], "deviations": []}
        r = run({"pr": unknown})
        self.assertEqual(labels(r), ["pr", "run report"])
        self.assertEqual(r["out"]["stop"], "cannot push")

    def test_no_step_changes_the_draft_state_approves_or_merges(self):
        r = run(self.new_finding_every_audit(5))
        for c in r["calls"]:
            text = " ".join(c["prompt"].split())
            with self.subTest(label=c["label"]):
                if c["label"] != "run report":
                    self.assertIn("Never merge, approve, or close the pull request", text)
                    self.assertIn("leave its draft state as it is", text)
                    self.assertIn("Never request a review", text)
                    self.assertIn("Never force-push, rebase", text)
                for command in ("gh pr ready", "gh pr merge", "--approve", "ready_for_review",
                                "convert_to_draft", "gh pr review", "@cipherstash-agent review",
                                "--force", "git rebase"):
                    self.assertNotIn(command, text)
        report = prompt(r, "run report")
        self.assertIn("Do not change any code, pull request, or issue", report)
        self.assertIn("draft state was left as it was", report)

    def test_waits_never_request_a_review(self):
        r = run({"audit r1": audit("h0", finding("F1", "k1"))})
        self.assertIn("do not request a review", prompt(r, "wait r1"))

    def test_findings_pass_as_handoff_files_under_the_git_directory(self):
        r = run({"audit r1": audit("h0", finding("F1", "k1"))})
        dir = "/clone/.git/review-fix-loop/pr-7"
        self.assertIn(f"write its report to `{dir}/audit-r1.md`", prompt(r, "audit r1"))
        fix = prompt(r, "fix r1")
        self.assertIn(f"to the handoff file `{dir}/fix-r1.json`", fix)
        self.assertIn("never committed", fix)
        # review-fix's argument is a short value: the path, never the findings.
        self.assertIn("`company-skills:review-fix` with the handoff file's path as its only argument", fix)
        self.assertIn("by path", fix)
        self.assertIn("never committed", prompt(r, "audit r1"))
        # Only the step that reads the pull request runs the command; every other prompt gets its result.
        for c in r["calls"]:
            if c["label"] != "pr":
                self.assertNotIn("$(git rev-parse", c["prompt"], c["label"])
        self.assertIn("git rev-parse --git-common-dir", prompt(r, "pr"))

    def test_the_strongest_model_audits_and_fixes_and_the_smallest_waits(self):
        r = run({"audit r1": audit("h0", finding("F1", "k1"))})
        models = {c["label"].split(" ")[0]: c["model"] for c in r["calls"]}
        self.assertEqual(models["audit"], "opus")
        self.assertEqual(models["fix"], "opus")
        self.assertEqual(models["wait"], "haiku")
        # ADR 0014: only the fix step runs in its own worktree, which the runtime gives it.
        isolated = {c["label"] for c in r["calls"] if c["isolation"] == "worktree"}
        self.assertEqual(isolated, {"fix r1"})

    def test_fix_pushes_new_commits_to_the_head_branch_only(self):
        r = run({"audit r1": audit("h0", finding("F1", "k1"))})
        fix = prompt(r, "fix r1")
        self.assertIn("new signed commits", fix)
        self.assertIn("Push them to `feat/x` only", fix)
        fix_at = fix.index("`company-skills:review-fix` with")
        push_at = fix.index("Push them to")
        self.assertLess(fix_at, push_at)

    def test_waits_again_while_ci_is_pending(self):
        pending = {"headSha": "h1", "ci": "pending", "failingChecks": [], "deviations": []}
        r = run({"audit r1": audit("h0", finding("F1", "k1")), "wait r1": pending})
        self.assertEqual(labels(r, "wait"), ["wait r1", "wait r1.2"])

    def test_a_pull_request_the_run_cannot_push_to_stops_before_any_round(self):
        fork = {"number": 7, "url": "u", "repo": "o/r", "headBranch": "feat/x", "base": "main",
                "headSha": "h0", "draft": False, "canPush": False, "workingRepo": "o/r",
                "cannotPushReason": "a fork that does not allow maintainer edits",
                "decisions": [], "deviations": []}
        r = run({"pr": fork})
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r), ["pr", "run report"])
        self.assertEqual(r["out"]["stop"], "cannot push")
        self.assertIn("does not allow maintainer edits", prompt(r, "run report"))

    def test_a_failed_audit_stops_with_a_deviation(self):
        r = run({"audit r1": None})
        self.assertEqual(r["out"]["stop"], "audit failed")
        self.assertIn("The review-audit agent failed.", texts(r, "deviation"))
        self.assertEqual(labels(r, "run"), ["run report"])

    def test_the_fix_step_works_on_the_head_commit_detached(self):
        r = run({"audit r1": audit("h0", finding("F1", "k1"))})
        fix = prompt(r, "fix r1")
        self.assertIn("git switch --detach", fix)
        self.assertIn("HEAD:refs/heads/feat/x", fix)
        self.assertIn("Never check out `feat/x` itself", fix)
        self.assertNotIn("checks out the PR's head branch", fix)

    def test_a_finding_that_does_not_keep_the_run_going_is_not_a_finding_that_came_back(self):
        r = run({"audit r1": audit("h0", finding("F1", "k1")),
                 "audit r2": audit("h1", finding("F2", "k1", severity="minor"))})
        self.assertIsNone(r["error"])
        self.assertEqual(r["out"]["stop"], "nothing open")
        self.assertEqual(r["out"]["cameBack"], [])

    def test_later_audits_are_given_the_keys_already_used(self):
        r = run({"audit r1": audit("h0", finding("F1", "https://example.test/c/1#null-deref")),
                 "audit r2": audit("h1")})
        self.assertNotIn('"#2"', prompt(r, "audit r1"))
        audit2 = prompt(r, "audit r2")
        self.assertIn("https://example.test/c/1#null-deref", audit2)
        self.assertIn("claim F1", audit2)

    def test_a_refuted_finding_is_not_sent_to_review_fix_again(self):
        fix = {"headSha": "h1", "pushed": True, "fixed": ["F2"], "refuted": ["F1"], "needsDecision": ["F3"],
               "checks": [], "decisions": [], "deviations": []}
        r = run({"audit r1": audit("h0", finding("F1", "k1"), finding("F2", "k2"), finding("F3", "k3")),
                 "fix r1": fix,
                 "audit r2": audit("h1", finding("F7", "k1"), finding("F8", "k3"))})
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r, "fix"), ["fix r1"])
        self.assertEqual(r["out"]["stop"], "nothing open")
        self.assertEqual(sorted(f["id"] for f in r["out"]["settled"]), ["F7", "F8"])

    def test_a_fix_whose_ci_failed_is_not_counted_fixed(self):
        failed = {"headSha": "h1", "ci": "failed", "failingChecks": ["lint"], "deviations": []}
        r = run({"audit r1": audit("h0", ci="failed", failing=["lint"]), "wait r1": failed,
                 "audit r2": audit("h1", ci="failed", failing=["lint"]), "audit r3": audit("h2")})
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r, "fix"), ["fix r1", "fix r2"])
        self.assertEqual(r["out"]["stop"], "nothing open")
        self.assertEqual(r["out"]["rounds"][0]["fixed"], [])
        self.assertEqual(r["out"]["rounds"][0]["pushedNotFixed"], ["CI"])
        self.assertEqual(r["out"]["rounds"][1]["fixed"], ["CI"])

    def test_a_pull_request_read_without_its_git_directory_stops(self):
        nodir = {"number": 7, "url": "u", "repo": "o/r", "headBranch": "feat/x", "base": "main",
                 "headSha": "h0", "draft": False, "canPush": True, "workingRepo": "o/r",
                 "decisions": [], "deviations": []}
        r = run({"pr": nodir})
        self.assertEqual(labels(r), ["pr", "run report"])
        self.assertEqual(r["out"]["stop"], "git directory not read")

    def test_ci_keys_match_whatever_their_case(self):
        listed = finding("C2", "ci:test", source="CI")
        r = run({"audit r1": audit("h0", ci="failed", failing=["Test"]),
                 "audit r2": audit("h1", listed, ci="failed", failing=["test"])})
        self.assertEqual(r["out"]["stop"], "fixed finding came back")

    def test_a_check_failing_after_an_unnamed_ci_fix_came_back(self):
        r = run({"audit r1": audit("h0", ci="failed"),
                 "audit r2": audit("h1", ci="failed", failing=["lint"])})
        self.assertEqual(labels(r, "fix"), ["fix r1"])
        self.assertEqual(r["out"]["stop"], "fixed finding came back")

    def test_a_wait_that_saw_another_head_is_not_ci_on_the_pushed_commit(self):
        moved = {"headSha": "h9", "ci": "passed", "failingChecks": [], "deviations": []}
        r = run({"audit r1": audit("h0", finding("F1", "k1")), "wait r1": moved,
                 "audit r2": audit("h9")})
        self.assertIsNone(r["error"])
        self.assertTrue(any("h9" in t for t in texts(r, "deviation")))
        self.assertIn("No agent reported CI on the head", prompt(r, "audit r2"))
        self.assertIsNone(r["out"]["rounds"][0]["ciAfterPush"])

    def test_needs_decision_is_kept_across_rounds(self):
        fix = {"headSha": "h1", "pushed": True, "fixed": ["F2"], "refuted": [], "needsDecision": ["F1"],
               "checks": [], "decisions": [], "deviations": []}
        first = audit("h0", finding("F1", "k1"), finding("F2", "k2"))
        first["needsDecision"] = [{"id": "Q1", "question": "Keep the old API?"}]
        r = run({"audit r1": first, "fix r1": fix, "audit r2": audit("h1")})
        kept = r["out"]["needsDecision"]
        self.assertTrue(any(d.get("question") == "Keep the old API?" for d in kept), kept)
        self.assertTrue(any(d.get("key") == "k1" for d in kept), kept)

    def test_failing_ci_with_no_check_names_says_to_read_the_check_runs(self):
        failed = {"headSha": "h1", "ci": "failed", "failingChecks": [], "deviations": []}
        r = run({"audit r1": audit("h0", finding("F1", "k1")), "wait r1": failed})
        audit2 = prompt(r, "audit r2")
        self.assertNotIn("on the head: .", audit2)
        self.assertIn("read its check runs to find which", audit2)

    def test_needs_a_pull_request_and_a_whole_round_cap(self):
        r = run(pr=None)
        self.assertIn("needs args.pr", r["error"])
        self.assertEqual(r["calls"], [])
        for bad in (0, -1, 1.5, "3"):
            r = run(rounds=bad)
            self.assertIn("args.rounds", r["error"], bad)
            self.assertEqual(r["calls"], [])


class ReviewFixLoopSkillTest(unittest.TestCase):
    SKILL = SKILL_DIR / "SKILL.md"

    def test_only_a_person_can_start_the_skill(self):
        front = self.SKILL.read_text().split("---")[1]
        self.assertIn("name: review-fix-loop", front)
        self.assertIn("disable-model-invocation: true", front)
        yaml = (SKILL_DIR / "agents" / "openai.yaml").read_text()
        lines = [line.rstrip() for line in yaml.splitlines() if line.strip()]
        self.assertEqual(lines, ["policy:", "  allow_implicit_invocation: false"])

    def test_skill_starts_its_workflow_from_its_own_directory(self):
        text = self.SKILL.read_text()
        self.assertIn("${CLAUDE_SKILL_DIR}/workflows/review-fix-loop.js", text)
        self.assertNotIn("git rev-parse", text)
        self.assertNotIn(".claude/workflows", text)
        self.assertTrue(SCRIPT.is_file())

    def test_skill_passes_short_arguments_and_stops_without_a_pull_request(self):
        text = " ".join(self.SKILL.read_text().split())
        self.assertIn("`rounds <n>` sets `rounds`", text)
        self.assertIn("With no pull request number or URL, stop", text)
        self.assertIn("In Codex, say that and stop", text)

    def test_skill_names_the_steps_that_push_and_says_to_allow_them(self):
        text = " ".join(self.SKILL.read_text().split())
        self.assertIn("`git push`", text)
        self.assertIn("an unattended run needs them allowed", text)

    def test_readme_lists_the_skill_for_claude_code_only(self):
        text = (ROOT / "README.md").read_text()
        self.assertIn("| `review-fix-loop` |", text)
        self.assertIn("/company-skills:review-fix-loop <PR number>", text)


if __name__ == "__main__":
    unittest.main()
